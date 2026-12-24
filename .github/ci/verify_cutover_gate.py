"""Standalone stdlib thin-wrapper verifier CLI and library for Dagger CI cutover.

Composes ``continuous_validation.ci_decision_records`` (#530) and
``integration_coordinator.dagger_ci_verifier`` (#532) to evaluate the required
``test (3.14)`` (``app_id: 15368``) execution plan across whole-wave reuse,
selective uncovered-obligation execution, settled hosted fallback, held
integration windows, and instant ``CI_DAGGER_CUTOVER_DISABLED`` rollback.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
_DOTFILES_AI_SRC = REPO_ROOT / "private_dot_config" / "dotfiles-ai"
if _DOTFILES_AI_SRC.is_dir() and str(_DOTFILES_AI_SRC) not in sys.path:
    sys.path.insert(0, str(_DOTFILES_AI_SRC))

from continuous_validation import ci_decision_records as cdr  # noqa: E402
from integration_coordinator import dagger_ci_verifier as dcv  # noqa: E402

SCHEMA_VERSION = 1
REQUIRED_CONTEXT = dcv.REQUIRED_CHECK_CONTEXT
PRODUCER_APP_ID = dcv.GITHUB_ACTIONS_APP_ID
ROLLBACK_ENV_VAR = dcv.ROLLBACK_ENV_VAR
HOSTED_SHARD_COUNT = 16
ALL_HOSTED_SHARDS: tuple[int, ...] = tuple(range(HOSTED_SHARD_COUNT))

VALID_MODES: frozenset[str] = frozenset(
    {
        "cold_hosted_full",
        "verified_zero_execution",
        "selective_hosted_uncovered",
        "hosted_dagger_full",
        "refused",
    }
)
EXECUTABLE_MODES: frozenset[str] = VALID_MODES - {"refused"}

_SHARD_CHECK_RE = re.compile(r"shard-([0-9]|1[0-5])\Z")
_DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")
_REASON_RE = re.compile(r"[a-z][a-z0-9_]{0,127}\Z")

_DCV_POLICY_KEYS: frozenset[str] = frozenset(
    {
        "owner_actors",
        "ci_engine_user",
        "publisher_user",
        "coordinator_user",
        "trusted_producers",
        "required_checks",
        ROLLBACK_ENV_VAR,
        "required_context",
        "schema_version",
    }
)
_POLICY_ALLOWED_KEYS: frozenset[str] = _DCV_POLICY_KEYS | frozenset(
    {
        "hold_integration",
        "allow_selective_uncovered",
        "check_to_hosted_shards",
        "base_full_check_id",
        "trusted_executor_trusts",
    }
)

_DCV_CANDIDATE_KEYS: frozenset[str] = frozenset(
    {
        "repository",
        "target_ref",
        "actor",
        "is_fork",
        "predecessor_commit",
        "head_commit",
        "tested_commit",
        "tested_tree",
        "ordered_parents",
        "authority_binding",
        "current_attempt",
        "local_ownership_settled",
        "local_unavailable",
        "schema_version",
    }
)
_CANDIDATE_ALLOWED_KEYS: frozenset[str] = _DCV_CANDIDATE_KEYS | frozenset(
    {
        "policy_digest",
        "plan_digest",
        "required_checks",
        "check_contexts",
        "base_full_check_id",
        "min_attempts",
        "trusted_executor_trusts",
    }
)

_BUNDLE_ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "executions",
        "proofs",
        "decision",
        "candidate_contexts_by_check",
        "privilege_receipt",
        "base_full_execution_digest",
        "local_unavailable",
        "local_ownership_settled",
        "producer_app_id",
    }
)


def _canonical_json(payload: Mapping[str, object]) -> str:
    return json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _validate_check_tuple(value: object, name: str) -> tuple[str, ...]:
    if not isinstance(value, tuple):
        raise ValueError(f"invalid_{name}")
    seen: set[str] = set()
    for item in value:
        if type(item) is not str or not item or item != item.strip() or item in seen:
            raise ValueError(f"invalid_{name}")
        seen.add(item)
    return value


def _validate_shard_tuple(value: object) -> tuple[int, ...]:
    if not isinstance(value, tuple):
        raise ValueError("invalid_hosted_shards_to_run")
    seen: set[int] = set()
    for item in value:
        if type(item) is not int or not (0 <= item < HOSTED_SHARD_COUNT) or item in seen:
            raise ValueError("invalid_hosted_shards_to_run")
        seen.add(item)
    return value


@dataclass(frozen=True, slots=True)
class CutoverExecutionPlan:
    """Closed immutable execution plan for the required ``test (3.14)`` gate."""

    mode: str
    reason: str
    verified_checks: tuple[str, ...] = ()
    uncovered_checks: tuple[str, ...] = ()
    hosted_shards_to_run: tuple[int, ...] = ()
    hold_integration: bool = False
    decision_digest: str | None = None
    required_context: str = REQUIRED_CONTEXT
    producer_app_id: int = PRODUCER_APP_ID
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != SCHEMA_VERSION:
            raise ValueError("invalid_schema_version")
        if type(self.required_context) is not str or self.required_context != REQUIRED_CONTEXT:
            raise ValueError("invalid_required_context")
        if type(self.producer_app_id) is not int or self.producer_app_id != PRODUCER_APP_ID:
            raise ValueError("invalid_producer_app_id")
        if type(self.mode) is not str or self.mode not in VALID_MODES:
            raise ValueError("invalid_mode")
        if type(self.reason) is not str or _REASON_RE.fullmatch(self.reason) is None:
            raise ValueError("invalid_reason")
        verified = _validate_check_tuple(self.verified_checks, "verified_checks")
        uncovered = _validate_check_tuple(self.uncovered_checks, "uncovered_checks")
        if set(verified) & set(uncovered):
            raise ValueError("overlapping_checks")
        _validate_shard_tuple(self.hosted_shards_to_run)
        if type(self.hold_integration) is not bool:
            raise ValueError("invalid_hold_integration")
        if self.decision_digest is not None and (
            type(self.decision_digest) is not str
            or _DIGEST_RE.fullmatch(self.decision_digest) is None
        ):
            raise ValueError("invalid_decision_digest")

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "required_context": self.required_context,
            "producer_app_id": self.producer_app_id,
            "mode": self.mode,
            "reason": self.reason,
            "verified_checks": list(self.verified_checks),
            "uncovered_checks": list(self.uncovered_checks),
            "hosted_shards_to_run": list(self.hosted_shards_to_run),
            "hold_integration": self.hold_integration,
            "decision_digest": self.decision_digest,
        }

    def to_json(self) -> str:
        return _canonical_json(self.to_dict())

    def exit_code(self) -> int:
        return 1 if self.mode == "refused" else 0


def _refused(reason: str, *, hold_integration: bool = False) -> CutoverExecutionPlan:
    return CutoverExecutionPlan(
        mode="refused",
        reason=reason,
        hold_integration=hold_integration,
    )


def _check_rollback(
    policy: Mapping[str, Any] | object,
    env: Mapping[str, object] | None,
) -> CutoverExecutionPlan | None:
    probe_policy: dict[str, object] = {}
    if isinstance(policy, Mapping) and ROLLBACK_ENV_VAR in policy:
        probe_policy[ROLLBACK_ENV_VAR] = policy[ROLLBACK_ENV_VAR]
    probe = dcv.evaluate_cutover_gate(probe_policy, {}, None, env=env)
    if probe.disposition == "cold_hosted_rollback":
        return CutoverExecutionPlan(
            mode="cold_hosted_full",
            reason=probe.reason,
            hosted_shards_to_run=ALL_HOSTED_SHARDS,
        )
    if probe.disposition == "refused" and probe.reason == "invalid_rollback_toggle":
        return _refused(probe.reason)
    return None


def _parse_ordered_required_checks(value: object) -> tuple[str, ...] | None:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence) or not value:
        return None
    checks: list[str] = []
    seen: set[str] = set()
    for item in value:
        if type(item) is not str or not item or item != item.strip() or item in seen:
            return None
        seen.add(item)
        checks.append(item)
    return tuple(checks)


def _parse_shard_mapping(value: object) -> dict[str, tuple[int, ...]] | None:
    if not isinstance(value, Mapping):
        return None
    result: dict[str, tuple[int, ...]] = {}
    for key, raw_shards in value.items():
        if type(key) is not str or not key:
            return None
        if isinstance(raw_shards, (str, bytes)) or not isinstance(raw_shards, Sequence):
            return None
        shards: list[int] = []
        seen: set[int] = set()
        for shard in raw_shards:
            if type(shard) is not int or not (0 <= shard < HOSTED_SHARD_COUNT) or shard in seen:
                return None
            seen.add(shard)
            shards.append(shard)
        result[key] = tuple(sorted(shards))
    return result


def _parse_executor_trusts(value: object) -> frozenset[str] | None:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence) or not value:
        return None
    trusts: set[str] = set()
    for item in value:
        if type(item) is not str or item not in cdr.EXECUTOR_TRUST_LEVELS:
            return None
        trusts.add(item)
    return frozenset(trusts)


def _parse_records_collection(
    raw: object,
    validator: Any,
) -> tuple[list[Any], dict[str, Any]]:
    records: list[Any] = []
    by_digest: dict[str, Any] = {}
    if isinstance(raw, Mapping):
        for claimed_digest, item in raw.items():
            if type(claimed_digest) is not str or _DIGEST_RE.fullmatch(claimed_digest) is None:
                raise cdr.DecisionRefused("invalid_digest")
            rec = validator(item)
            actual_digest = rec.digest()
            if actual_digest != claimed_digest:
                raise cdr.DecisionRefused("digest_mismatch")
            records.append(rec)
            by_digest[actual_digest] = rec
        return records, by_digest
    if isinstance(raw, (list, tuple)):
        for item in raw:
            rec = validator(item)
            records.append(rec)
            by_digest[rec.digest()] = rec
        return records, by_digest
    raise cdr.DecisionRefused("invalid_schema")


def _compute_selective_shards(
    uncovered_checks: tuple[str, ...],
    check_to_hosted_shards: Mapping[str, tuple[int, ...]] | None,
) -> tuple[int, ...]:
    shards: set[int] = set()
    for check_id in uncovered_checks:
        if check_to_hosted_shards is not None and check_id in check_to_hosted_shards:
            shards.update(check_to_hosted_shards[check_id])
            continue
        match = _SHARD_CHECK_RE.fullmatch(check_id)
        if match is not None:
            shards.add(int(match.group(1)))
            continue
        return ALL_HOSTED_SHARDS
    return tuple(sorted(shards))


def _max_trusted_attempts(
    executions: Sequence[cdr.ImmutableExecution],
    trusted_producers: frozenset[str],
) -> dict[tuple[str, str, str, str], int]:
    highest: dict[tuple[str, str, str, str], int] = {}
    for rec in executions:
        if rec.producer not in trusted_producers:
            continue
        slot = (rec.repository, rec.check_id, rec.run_id, rec.job_id)
        if rec.attempt > highest.get(slot, 0):
            highest[slot] = rec.attempt
    return highest


def _check_attempt_freshness(
    exec_rec: cdr.ImmutableExecution,
    *,
    highest_trusted: Mapping[tuple[str, str, str, str], int],
    min_attempts: Mapping[str, int] | None,
) -> None:
    slot = (exec_rec.repository, exec_rec.check_id, exec_rec.run_id, exec_rec.job_id)
    if highest_trusted.get(slot, exec_rec.attempt) > exec_rec.attempt:
        raise cdr.DecisionRefused("stale_attempt")
    if min_attempts is not None and exec_rec.check_id in min_attempts:
        if exec_rec.attempt < min_attempts[exec_rec.check_id]:
            raise cdr.DecisionRefused("stale_attempt")


def _build_selective_context(
    raw_ctx: object,
    *,
    candidate: Mapping[str, Any],
    check_id: str,
    trusted_executor_trusts: frozenset[str] | None,
) -> dict[str, Any]:
    if not isinstance(raw_ctx, Mapping):
        raise cdr.DecisionRefused("invalid_schema")
    merged: dict[str, Any] = dict(raw_ctx)
    if "check_id" in merged and merged["check_id"] != check_id:
        raise cdr.DecisionRefused("check_mismatch")
    if "candidate_tree" in merged and merged["candidate_tree"] != candidate["tested_tree"]:
        raise cdr.DecisionRefused("candidate_mismatch")
    if "candidate_base" in merged and merged["candidate_base"] != candidate["predecessor_commit"]:
        raise cdr.DecisionRefused("candidate_mismatch")
    if "plan_digest" in merged and merged["plan_digest"] != candidate["plan_digest"]:
        raise cdr.DecisionRefused("plan_mismatch")
    if "repository" in merged and merged["repository"] != candidate["repository"]:
        raise cdr.DecisionRefused("repository_mismatch")

    merged.setdefault("check_id", check_id)
    merged.setdefault("candidate_tree", candidate["tested_tree"])
    merged.setdefault("candidate_base", candidate["predecessor_commit"])
    merged.setdefault("plan_digest", candidate["plan_digest"])
    merged.setdefault("repository", candidate["repository"])

    if trusted_executor_trusts is not None:
        if "trusted_executor_trusts" in merged:
            existing = _parse_executor_trusts(merged["trusted_executor_trusts"])
            if existing is None:
                raise cdr.DecisionRefused("invalid_executor_trust")
            merged["trusted_executor_trusts"] = existing & trusted_executor_trusts
            if not merged["trusted_executor_trusts"]:
                raise cdr.DecisionRefused("executor_trust_mismatch")
        else:
            merged["trusted_executor_trusts"] = trusted_executor_trusts
    return merged


def _verify_direct_context_overrides(
    exec_rec: cdr.ImmutableExecution,
    raw_ctx: object,
) -> None:
    if not isinstance(raw_ctx, Mapping):
        raise cdr.DecisionRefused("invalid_schema")
    allowed = {
        "check_id",
        "candidate_tree",
        "candidate_base",
        "input_closure_digest",
        "relevant_base_digest",
        "selection_rules_digest",
        "definition_digest",
        "plan_digest",
        "toolchain_pins_digest",
        "platform",
        "repository",
        "comparison_policy",
        "executor_trust",
        "trusted_executor_trusts",
    }
    if set(raw_ctx.keys()) - allowed:
        raise cdr.DecisionRefused("invalid_schema")
    for field, reason in (
        ("input_closure_digest", "input_closure_mismatch"),
        ("selection_rules_digest", "selection_rules_mismatch"),
        ("definition_digest", "definition_mismatch"),
        ("toolchain_pins_digest", "toolchain_pins_mismatch"),
    ):
        if field in raw_ctx and getattr(exec_rec, field) != raw_ctx[field]:
            raise cdr.DecisionRefused(reason)
    if "platform" in raw_ctx and exec_rec.platform != raw_ctx["platform"]:
        raise cdr.DecisionRefused("platform_mismatch")
    if "executor_trust" in raw_ctx and exec_rec.executor_trust != raw_ctx["executor_trust"]:
        raise cdr.DecisionRefused("executor_trust_mismatch")
    if "trusted_executor_trusts" in raw_ctx:
        allowed_trusts = _parse_executor_trusts(raw_ctx["trusted_executor_trusts"])
        if allowed_trusts is None:
            raise cdr.DecisionRefused("invalid_executor_trust")
        if exec_rec.executor_trust not in allowed_trusts:
            raise cdr.DecisionRefused("executor_trust_mismatch")


def _extract_min_attempts(candidate: Mapping[str, Any]) -> dict[str, int] | None:
    if "min_attempts" not in candidate:
        return None
    raw = candidate["min_attempts"]
    if not isinstance(raw, Mapping):
        raise cdr.DecisionRefused("invalid_schema")
    parsed: dict[str, int] = {}
    for key, val in raw.items():
        if type(key) is not str or not key or type(val) is not int or val < 1:
            raise cdr.DecisionRefused("invalid_attempt")
        parsed[key] = val
    return parsed


def _ownership_is_settled(
    candidate: Mapping[str, Any],
    bundle: Mapping[str, Any] | None,
) -> bool:
    has_flag = False
    if "local_ownership_settled" in candidate:
        has_flag = True
        if candidate["local_ownership_settled"] is not True:
            return False
    if bundle is not None and "local_ownership_settled" in bundle:
        has_flag = True
        if bundle["local_ownership_settled"] is not True:
            return False
    return has_flag


def _evaluate_whole_wave(
    *,
    decision_raw: object,
    dcv_policy: Mapping[str, object],
    candidate: Mapping[str, Any],
    dcv_candidate: Mapping[str, object],
    bundle: Mapping[str, Any],
    executions: Sequence[cdr.ImmutableExecution],
    executions_by_digest: Mapping[str, cdr.ImmutableExecution],
    proofs: Sequence[cdr.EquivalenceProof],
    proofs_by_digest: Mapping[str, cdr.EquivalenceProof],
    required_checks: tuple[str, ...],
    trusted_producers_map: Mapping[str, int | None],
    trusted_executor_trusts: frozenset[str] | None,
    base_full_check_id: str,
    privilege_receipt: Mapping[str, object] | None,
    env: Mapping[str, object] | None,
) -> CutoverExecutionPlan:
    if "policy_digest" not in candidate or "plan_digest" not in candidate:
        return _refused("invalid_candidate")
    if not isinstance(decision_raw, Mapping):
        return _refused("invalid_schema")

    try:
        dec = cdr.validate_fresh_decision(decision_raw)
    except cdr.DecisionRefused as exc:
        return _refused(exc.reason)

    cdr_candidate: dict[str, Any] = {
        "repository": candidate["repository"],
        "target_ref": candidate["target_ref"],
        "predecessor_commit": candidate["predecessor_commit"],
        "head_commit": candidate["head_commit"],
        "tested_commit": candidate["tested_commit"],
        "tested_tree": candidate["tested_tree"],
        "ordered_parents": candidate["ordered_parents"],
        "authority_binding": candidate["authority_binding"],
        "policy_digest": candidate["policy_digest"],
        "plan_digest": candidate["plan_digest"],
        "required_checks": list(required_checks),
        "base_full_check_id": base_full_check_id,
    }
    raw_contexts = bundle.get("candidate_contexts_by_check")
    if raw_contexts is None and "check_contexts" in candidate:
        raw_contexts = candidate["check_contexts"]
    if raw_contexts is not None:
        cdr_candidate["check_contexts"] = raw_contexts
    if "min_attempts" in candidate:
        cdr_candidate["min_attempts"] = candidate["min_attempts"]
    if trusted_executor_trusts is not None:
        cdr_candidate["trusted_executor_trusts"] = sorted(trusted_executor_trusts)

    # Preserve digest_mismatch detection when a list-supplied record was mutated in place.
    exec_store: dict[str, cdr.ImmutableExecution] = dict(executions_by_digest)
    proof_store: dict[str, cdr.EquivalenceProof] = dict(proofs_by_digest)
    if dec.base_full_execution_digest not in exec_store:
        for ex in executions:
            if ex.check_id == base_full_check_id:
                exec_store[dec.base_full_execution_digest] = ex
                break
    for check_id, obligation in dec.obligations.items():
        ex_dig = obligation["execution_digest"]
        if isinstance(ex_dig, str) and ex_dig not in exec_store:
            for ex in executions:
                if ex.check_id == check_id:
                    exec_store[ex_dig] = ex
                    break
        pr_dig = obligation["equivalence_proof_digest"]
        if isinstance(pr_dig, str) and pr_dig not in proof_store:
            for pr in proofs:
                if pr.check_id == check_id:
                    proof_store[pr_dig] = pr
                    break

    trusted_producer_ids = tuple(trusted_producers_map.keys())
    try:
        verified = cdr.verify_fresh_decision(
            dec,
            candidate=cdr_candidate,
            executions_by_digest=exec_store,
            proofs_by_digest=proof_store,
            trusted_producers=trusted_producer_ids,
        )
    except cdr.DecisionRefused as exc:
        return _refused(exc.reason)

    base_exec = exec_store[dec.base_full_execution_digest]
    used_execs = [base_exec] + [
        exec_store[str(dec.obligations[check_id]["execution_digest"])]
        for check_id in dec.required_checks
    ]
    uses_local = any(
        ex.executor_trust == dcv.LOCAL_OWNER_EXECUTOR_TRUST for ex in used_execs
    )
    primary_exec = used_execs[1] if len(used_execs) > 1 else base_exec

    if privilege_receipt is not None and "producer_id" in privilege_receipt:
        producer_id = privilege_receipt["producer_id"]
    else:
        producer_id = primary_exec.producer

    if privilege_receipt is not None and "producer_app_id" in privilege_receipt:
        producer_app_id = privilege_receipt["producer_app_id"]
    elif "producer_app_id" in bundle:
        producer_app_id = bundle["producer_app_id"]
    elif type(producer_id) is str and producer_id in trusted_producers_map:
        producer_app_id = trusted_producers_map[producer_id]
    else:
        producer_app_id = None

    current_attempt = (
        privilege_receipt["current_attempt"]
        if privilege_receipt is not None and "current_attempt" in privilege_receipt
        else candidate["current_attempt"]
    )
    dcv_decision: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "executor_trust": (
            dcv.LOCAL_OWNER_EXECUTOR_TRUST
            if uses_local
            else dcv.HOSTED_EXECUTOR_TRUST
        ),
        "producer_id": producer_id,
        "producer_app_id": producer_app_id,
        "repository": dec.repository,
        "target_ref": dec.target_ref,
        "predecessor_commit": dec.predecessor_commit,
        "head_commit": dec.head_commit,
        "tested_commit": dec.tested_commit,
        "tested_tree": dec.tested_tree,
        "ordered_parents": list(dec.ordered_parents),
        "authority_binding": dict(dec.authority_binding),
        "current_attempt": current_attempt,
        "base_full_passed": True,
        "base_full_commit": base_exec.source_commit,
        "status": "passed",
        "checks": {check_id: "passed" for check_id in required_checks},
    }
    if uses_local and privilege_receipt is not None:
        for lane_key in (
            "lane_capabilities_dropped",
            "sandbox_probe_passed",
            "staged_without_git",
        ):
            if lane_key in privilege_receipt:
                dcv_decision[lane_key] = privilege_receipt[lane_key]

    gate_eval = dcv.evaluate_cutover_gate(
        dcv_policy, dcv_candidate, dcv_decision, env=env
    )
    if gate_eval.disposition != "verified_dagger_decision":
        return _refused(gate_eval.reason)

    return CutoverExecutionPlan(
        mode="verified_zero_execution",
        reason="all_obligations_verified",
        verified_checks=required_checks,
        uncovered_checks=(),
        hosted_shards_to_run=(),
        hold_integration=False,
        decision_digest=str(verified["decision_digest"]),
    )


def _evaluate_selective_reuse(
    *,
    policy: Mapping[str, Any],
    candidate: Mapping[str, Any],
    bundle: Mapping[str, Any],
    executions: Sequence[cdr.ImmutableExecution],
    executions_by_digest: Mapping[str, cdr.ImmutableExecution],
    proofs: Sequence[cdr.EquivalenceProof],
    required_checks: tuple[str, ...],
    trusted_producers_map: Mapping[str, int | None],
    trusted_executor_trusts: frozenset[str] | None,
    base_full_check_id: str,
    check_to_hosted_shards: Mapping[str, tuple[int, ...]] | None,
) -> CutoverExecutionPlan:
    if policy.get("allow_selective_uncovered") is not True:
        return _refused("obligation_missing")
    plan_digest = candidate.get("plan_digest")
    if type(plan_digest) is not str or _DIGEST_RE.fullmatch(plan_digest) is None:
        return _refused("invalid_candidate")

    trusted_ids = frozenset(trusted_producers_map.keys())
    highest_trusted = _max_trusted_attempts(executions, trusted_ids)
    try:
        min_attempts = _extract_min_attempts(candidate)
    except cdr.DecisionRefused as exc:
        return _refused(exc.reason)

    # 1. Verify current-base full execution on candidate["predecessor_commit"].
    base_exec: cdr.ImmutableExecution | None = None
    claimed_base_digest = bundle.get("base_full_execution_digest")
    if claimed_base_digest is not None:
        if (
            type(claimed_base_digest) is not str
            or _DIGEST_RE.fullmatch(claimed_base_digest) is None
        ):
            return _refused("invalid_digest")
        base_exec = executions_by_digest.get(claimed_base_digest)
        if base_exec is None:
            if any(ex.check_id == base_full_check_id for ex in executions):
                return _refused("digest_mismatch")
            return _refused("base_full_unqualified")
    else:
        for ex in executions:
            if (
                ex.check_id == base_full_check_id
                and ex.source_commit == candidate["predecessor_commit"]
            ):
                base_exec = ex
                break

    if (
        base_exec is None
        or base_exec.producer not in trusted_ids
        or base_exec.status != "passed"
        or base_exec.repository != candidate["repository"]
        or base_exec.source_commit != candidate["predecessor_commit"]
        or base_exec.check_id != base_full_check_id
        or (
            trusted_executor_trusts is not None
            and base_exec.executor_trust not in trusted_executor_trusts
        )
    ):
        return _refused("base_full_unqualified")

    try:
        _check_attempt_freshness(
            base_exec, highest_trusted=highest_trusted, min_attempts=min_attempts
        )
    except cdr.DecisionRefused as exc:
        return _refused(exc.reason)

    # 2. Cryptographically verify every supplied EquivalenceProof.
    raw_contexts = bundle.get("candidate_contexts_by_check")
    if raw_contexts is None:
        raw_contexts = candidate.get("check_contexts", {})
    if not isinstance(raw_contexts, Mapping):
        return _refused("invalid_bundle")

    required_set = set(required_checks)
    verified_set: set[str] = set()
    used_exec_digests: set[str] = {base_exec.digest()}

    for proof_rec in proofs:
        if proof_rec.check_id not in required_set:
            return _refused("obligation_extra")
        if proof_rec.check_id in verified_set:
            return _refused("invalid_bundle")
        exec_rec = executions_by_digest.get(proof_rec.execution_digest)
        if exec_rec is None:
            for ex in executions:
                if ex.check_id == proof_rec.check_id:
                    exec_rec = ex
                    break
        if exec_rec is None:
            return _refused("execution_missing")
        if proof_rec.check_id not in raw_contexts:
            return _refused("candidate_mismatch")

        try:
            ctx = _build_selective_context(
                raw_contexts[proof_rec.check_id],
                candidate=candidate,
                check_id=proof_rec.check_id,
                trusted_executor_trusts=trusted_executor_trusts,
            )
            cdr.verify_equivalence_proof(
                exec_rec,
                proof_rec,
                candidate_context=ctx,
                trusted_producers=trusted_ids,
            )
            _check_attempt_freshness(
                exec_rec, highest_trusted=highest_trusted, min_attempts=min_attempts
            )
        except cdr.DecisionRefused as exc:
            return _refused(exc.reason)

        verified_set.add(proof_rec.check_id)
        used_exec_digests.add(exec_rec.digest())

    # 3. Verify any direct executions targeting the current candidate.
    for exec_rec in executions:
        if exec_rec.digest() in used_exec_digests or exec_rec.check_id == base_full_check_id:
            continue
        if exec_rec.producer not in trusted_ids:
            return _refused("untrusted_producer")
        if (
            exec_rec.check_id in required_set
            and exec_rec.source_commit == candidate["tested_commit"]
            and exec_rec.check_id not in verified_set
        ):
            if exec_rec.status != "passed":
                return _refused("execution_not_passed")
            if exec_rec.repository != candidate["repository"]:
                return _refused("repository_mismatch")
            if exec_rec.base_commit != candidate["predecessor_commit"]:
                return _refused("predecessor_mismatch")
            if exec_rec.tested_tree != candidate["tested_tree"]:
                return _refused("tested_tree_mismatch")
            if exec_rec.plan_digest != candidate["plan_digest"]:
                return _refused("plan_mismatch")
            if (
                trusted_executor_trusts is not None
                and exec_rec.executor_trust not in trusted_executor_trusts
            ):
                return _refused("executor_trust_mismatch")
            try:
                if exec_rec.check_id in raw_contexts:
                    _verify_direct_context_overrides(
                        exec_rec, raw_contexts[exec_rec.check_id]
                    )
                _check_attempt_freshness(
                    exec_rec, highest_trusted=highest_trusted, min_attempts=min_attempts
                )
            except cdr.DecisionRefused as exc:
                return _refused(exc.reason)
            verified_set.add(exec_rec.check_id)

    verified_checks = tuple(c for c in required_checks if c in verified_set)
    uncovered_checks = tuple(c for c in required_checks if c not in verified_set)
    if not uncovered_checks:
        return _refused("invalid_decision")

    hosted_shards = _compute_selective_shards(uncovered_checks, check_to_hosted_shards)
    return CutoverExecutionPlan(
        mode="selective_hosted_uncovered",
        reason="selective_reuse_uncovered_obligations",
        verified_checks=verified_checks,
        uncovered_checks=uncovered_checks,
        hosted_shards_to_run=hosted_shards,
        hold_integration=False,
        decision_digest=None,
    )


def plan_cutover_execution(
    policy: Mapping[str, Any],
    candidate: Mapping[str, Any],
    bundle: Mapping[str, Any] | None = None,
    *,
    env: Mapping[str, object] | None = None,
) -> CutoverExecutionPlan:
    """Evaluate the ``test (3.14)`` cutover gate fail-closed without mutating inputs."""
    # 1. Instant rollback toggle takes highest precedence.
    rollback_plan = _check_rollback(policy, env)
    if rollback_plan is not None:
        return rollback_plan

    # 2. Validate policy envelope and honor held integration windows immediately.
    if not isinstance(policy, Mapping):
        return _refused("invalid_policy")
    if "hold_integration" in policy:
        if type(policy["hold_integration"]) is not bool:
            return _refused("invalid_policy")
        if policy["hold_integration"] is True:
            return _refused("integration_window_held", hold_integration=True)

    if set(policy.keys()) - _POLICY_ALLOWED_KEYS:
        return _refused("invalid_policy")
    if "allow_selective_uncovered" in policy and (
        type(policy["allow_selective_uncovered"]) is not bool
    ):
        return _refused("invalid_policy")

    check_to_hosted_shards: dict[str, tuple[int, ...]] | None = None
    if "check_to_hosted_shards" in policy:
        check_to_hosted_shards = _parse_shard_mapping(policy["check_to_hosted_shards"])
        if check_to_hosted_shards is None:
            return _refused("invalid_policy")

    policy_trusts: frozenset[str] | None = None
    if "trusted_executor_trusts" in policy:
        policy_trusts = _parse_executor_trusts(policy["trusted_executor_trusts"])
        if policy_trusts is None:
            return _refused("invalid_policy")

    if "base_full_check_id" in policy and (
        type(policy["base_full_check_id"]) is not str or not policy["base_full_check_id"]
    ):
        return _refused("invalid_policy")

    required_checks = _parse_ordered_required_checks(policy.get("required_checks"))
    if required_checks is None:
        return _refused("invalid_policy")

    if not isinstance(candidate, Mapping) or set(candidate.keys()) - _CANDIDATE_ALLOWED_KEYS:
        return _refused("invalid_candidate")
    if "required_checks" in candidate:
        cand_checks = _parse_ordered_required_checks(candidate["required_checks"])
        if cand_checks is None:
            return _refused("invalid_candidate")
        if set(cand_checks) != set(required_checks):
            return _refused("policy_mismatch")

    dcv_policy = {k: v for k, v in policy.items() if k in _DCV_POLICY_KEYS}
    dcv_candidate = {k: v for k, v in candidate.items() if k in _DCV_CANDIDATE_KEYS}

    # Validate policy/candidate and resolve no-bundle routing directly via #532.
    baseline_eval = dcv.evaluate_cutover_gate(dcv_policy, dcv_candidate, None, env={})
    if baseline_eval.disposition == "refused" and baseline_eval.reason in {
        "invalid_policy",
        "credential_isolation_violation",
        "invalid_candidate",
    }:
        return _refused(baseline_eval.reason)

    owner_actors = set(policy["owner_actors"])
    is_owner_same_repo = (
        candidate["is_fork"] is False and candidate["actor"] in owner_actors
    )

    # 3 & 4 (no-bundle path): delegate fork/non-owner and settled/unsettled routing.
    if bundle is None:
        if baseline_eval.disposition == "hosted_dagger_fallback":
            return CutoverExecutionPlan(
                mode="hosted_dagger_full",
                reason=baseline_eval.reason,
                verified_checks=(),
                uncovered_checks=required_checks,
                hosted_shards_to_run=ALL_HOSTED_SHARDS,
                hold_integration=False,
                decision_digest=None,
            )
        return _refused(
            baseline_eval.reason,
            hold_integration=(baseline_eval.reason == "ownership_unsettled"),
        )

    # Validate closed bundle schema.
    if not isinstance(bundle, Mapping) or set(bundle.keys()) - _BUNDLE_ALLOWED_KEYS:
        return _refused("invalid_bundle")
    if "schema_version" in bundle and (
        type(bundle["schema_version"]) is not int
        or bundle["schema_version"] != SCHEMA_VERSION
    ):
        return _refused("invalid_bundle")
    for bool_key in ("local_unavailable", "local_ownership_settled"):
        if bool_key in bundle and type(bundle[bool_key]) is not bool:
            return _refused("invalid_bundle")

    raw_executions = bundle.get("executions", [])
    raw_proofs = bundle.get("proofs", [])
    try:
        executions, executions_by_digest = _parse_records_collection(
            raw_executions, cdr.validate_immutable_execution
        )
        proofs, proofs_by_digest = _parse_records_collection(
            raw_proofs, cdr.validate_equivalence_proof
        )
    except cdr.DecisionRefused as exc:
        return _refused(exc.reason)

    privilege_receipt_raw = bundle.get("privilege_receipt")
    privilege_receipt: Mapping[str, object] | None = None
    if privilege_receipt_raw is not None:
        if not isinstance(privilege_receipt_raw, Mapping):
            return _refused("invalid_decision")
        privilege_receipt = privilege_receipt_raw

    has_local_exec = any(
        ex.executor_trust == dcv.LOCAL_OWNER_EXECUTOR_TRUST for ex in executions
    )
    has_local_receipt = (
        privilege_receipt is not None
        and privilege_receipt.get("executor_trust") == dcv.LOCAL_OWNER_EXECUTOR_TRUST
    )

    # 3 (with bundle): Fork/non-owner presenting any local-owner-podman record fails closed.
    if not is_owner_same_repo and (has_local_exec or has_local_receipt):
        return _refused("non_owner_local_privileged_forbidden")

    # 4 (anti-shopping): Any failed execution forbids fallback and immediately refuses.
    if any(ex.status == "failed" for ex in executions):
        return _refused("check_failed")

    # 4 (owner unavailable with bundle): settled fallback vs unsettled hold.
    if candidate.get("local_unavailable") is True or bundle.get("local_unavailable") is True:
        if _ownership_is_settled(candidate, bundle):
            return CutoverExecutionPlan(
                mode="hosted_dagger_full",
                reason="local_unavailable_ownership_settled",
                verified_checks=(),
                uncovered_checks=required_checks,
                hosted_shards_to_run=ALL_HOSTED_SHARDS,
                hold_integration=False,
                decision_digest=None,
            )
        return _refused("ownership_unsettled", hold_integration=True)

    # 5a. Enforce privilege boundary whenever local-owner-podman or a receipt is used.
    if has_local_exec:
        receipt_to_check: Mapping[str, object]
        if privilege_receipt is None:
            receipt_to_check = {"executor_trust": dcv.LOCAL_OWNER_EXECUTOR_TRUST}
        elif privilege_receipt.get("executor_trust") != dcv.LOCAL_OWNER_EXECUTOR_TRUST:
            return _refused("privileged_lane_unqualified")
        else:
            receipt_to_check = privilege_receipt
        verdict = dcv.verify_privilege_boundary(
            dcv_policy, dcv_candidate, receipt_to_check
        )
        if not verdict.ok:
            return _refused(verdict.reason)
    elif privilege_receipt is not None:
        verdict = dcv.verify_privilege_boundary(
            dcv_policy, dcv_candidate, privilege_receipt
        )
        if not verdict.ok:
            return _refused(verdict.reason)

    # Effective executor trust restrictions (fork/non-owner cannot use local trust).
    effective_trusts: frozenset[str] | None = policy_trusts
    if "trusted_executor_trusts" in candidate:
        cand_trusts = _parse_executor_trusts(candidate["trusted_executor_trusts"])
        if cand_trusts is None:
            return _refused("invalid_executor_trust")
        effective_trusts = (
            cand_trusts if effective_trusts is None else effective_trusts & cand_trusts
        )
    if not is_owner_same_repo:
        hosted_only = frozenset({dcv.HOSTED_EXECUTOR_TRUST})
        effective_trusts = (
            hosted_only if effective_trusts is None else effective_trusts & hosted_only
        )
    if effective_trusts is not None and not effective_trusts:
        return _refused("executor_trust_mismatch")

    base_full_check_id = str(
        candidate.get("base_full_check_id", policy.get("base_full_check_id", "full"))
    )
    trusted_producers_map: Mapping[str, int | None] = policy["trusted_producers"]

    # 5b. Whole-wave FreshDecision verification vs selective reuse evaluation.
    decision_raw = bundle.get("decision")
    if decision_raw is not None:
        return _evaluate_whole_wave(
            decision_raw=decision_raw,
            dcv_policy=dcv_policy,
            candidate=candidate,
            dcv_candidate=dcv_candidate,
            bundle=bundle,
            executions=executions,
            executions_by_digest=executions_by_digest,
            proofs=proofs,
            proofs_by_digest=proofs_by_digest,
            required_checks=required_checks,
            trusted_producers_map=trusted_producers_map,
            trusted_executor_trusts=effective_trusts,
            base_full_check_id=base_full_check_id,
            privilege_receipt=privilege_receipt,
            env=env,
        )

    return _evaluate_selective_reuse(
        policy=policy,
        candidate=candidate,
        bundle=bundle,
        executions=executions,
        executions_by_digest=executions_by_digest,
        proofs=proofs,
        required_checks=required_checks,
        trusted_producers_map=trusted_producers_map,
        trusted_executor_trusts=effective_trusts,
        base_full_check_id=base_full_check_id,
        check_to_hosted_shards=check_to_hosted_shards,
    )


def _read_json_file(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    return cdr.parse_json_record(raw)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate the required test (3.14) Dagger CI cutover gate and emit "
            "a canonical JSON CutoverExecutionPlan."
        )
    )
    parser.add_argument("--policy", type=Path, required=True, help="Policy JSON path")
    parser.add_argument(
        "--candidate", type=Path, required=True, help="Candidate JSON path"
    )
    parser.add_argument(
        "--bundle", type=Path, default=None, help="Optional #453 decision bundle JSON path"
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    env_rollback = _check_rollback({}, os.environ)
    if env_rollback is not None:
        print(env_rollback.to_json())
        return env_rollback.exit_code()

    try:
        policy = _read_json_file(args.policy)
        policy_rollback = _check_rollback(policy, os.environ)
        if policy_rollback is not None:
            print(policy_rollback.to_json())
            return policy_rollback.exit_code()
        candidate = _read_json_file(args.candidate)
        bundle = _read_json_file(args.bundle) if args.bundle is not None else None
    except OSError:
        plan = _refused("input_unreadable")
        print(plan.to_json())
        return plan.exit_code()
    except cdr.DecisionRefused as exc:
        plan = _refused(exc.reason)
        print(plan.to_json())
        return plan.exit_code()

    plan = plan_cutover_execution(policy, candidate, bundle, env=os.environ)
    print(plan.to_json())
    return plan.exit_code()


if __name__ == "__main__":
    raise SystemExit(main())
