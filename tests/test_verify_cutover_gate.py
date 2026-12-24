"""Bidirectional cutover rehearsal and contract tests for .github/ci/verify_cutover_gate.py."""

from __future__ import annotations

import copy
from dataclasses import FrozenInstanceError
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / ".github" / "ci" / "verify_cutover_gate.py"
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from continuous_validation import ci_decision_records as cdr


def _load_gate_module() -> Any:
    spec = importlib.util.spec_from_file_location("verify_cutover_gate", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _oid(tag: str) -> str:
    return hashlib.sha1(tag.encode("utf-8")).hexdigest()


def _sha(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


REPO = "Saltiola7/dotfiles-ai"
LOCAL_PRODUCER = "local-owner-podman:ci-executor"
HOSTED_PRODUCER = "github-actions/dotfiles-ai"

BASE_B1 = _oid("rehearsal-base-b1")
BASE_B2 = _oid("rehearsal-base-b2")
HEAD_H1 = _oid("rehearsal-head-h1")
MERGE_M1 = _oid("rehearsal-merge-m1")
MERGE_M2 = _oid("rehearsal-merge-m2")
TREE_T1 = _oid("rehearsal-tree-t1")
TREE_T2 = _oid("rehearsal-tree-t2")
TREE_BASE_B1 = _oid("rehearsal-tree-base-b1")
TREE_BASE_B2 = _oid("rehearsal-tree-base-b2")

POLICY_DIGEST = _sha("rehearsal-policy-v1")
PLAN_DIGEST = _sha("rehearsal-plan-v1")
SELECTION_RULES_DIGEST = _sha("rehearsal-selection-rules-v1")
TOOLCHAIN_PINS_DIGEST = _sha("rehearsal-toolchain-pins-v1")


def _policy(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": 1,
        "required_context": "test (3.14)",
        "owner_actors": ["repo-owner"],
        "ci_engine_user": "ci-executor",
        "publisher_user": "ci-publisher",
        "coordinator_user": "merge-coordinator",
        "trusted_producers": {
            LOCAL_PRODUCER: None,
            HOSTED_PRODUCER: 15368,
        },
        "required_checks": ["shard-0", "shard-1", "shard-2", "shard-3"],
    }
    base.update(overrides)
    return base


def _candidate(
    *,
    predecessor: str = BASE_B1,
    head: str = HEAD_H1,
    tested_commit: str = MERGE_M1,
    tested_tree: str = TREE_T1,
    **overrides: Any,
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": 1,
        "repository": REPO,
        "target_ref": "refs/heads/main",
        "actor": "repo-owner",
        "is_fork": False,
        "predecessor_commit": predecessor,
        "head_commit": head,
        "tested_commit": tested_commit,
        "tested_tree": tested_tree,
        "ordered_parents": [predecessor, head],
        "authority_binding": {
            "kind": "claim",
            "id": "CI-CUTOVER-REHEARSAL-001",
            "generation": 1,
        },
        "current_attempt": 1,
        "policy_digest": POLICY_DIGEST,
        "plan_digest": PLAN_DIGEST,
    }
    base.update(overrides)
    return base


def _privilege_receipt(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "executor_trust": "local-owner-podman",
        "producer_id": LOCAL_PRODUCER,
        "producer_app_id": None,
        "lane_capabilities_dropped": True,
        "sandbox_probe_passed": True,
        "staged_without_git": True,
    }
    base.update(overrides)
    return base


def _execution(
    check_id: str,
    *,
    source_commit: str = MERGE_M1,
    base_commit: str = BASE_B1,
    tested_tree: str = TREE_T1,
    executor_trust: str = "local-owner-podman",
    producer: str = LOCAL_PRODUCER,
    platform: str = "linux/arm64",
    status: str = "passed",
    **overrides: Any,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-immutable-execution-v1",
        "repository": REPO,
        "source_commit": source_commit,
        "base_commit": base_commit,
        "tested_tree": tested_tree,
        "check_id": check_id,
        "input_closure_digest": _sha(f"closure-{check_id}"),
        "selection_rules_digest": SELECTION_RULES_DIGEST,
        "definition_digest": _sha(f"definition-{check_id}"),
        "plan_digest": PLAN_DIGEST,
        "toolchain_pins_digest": TOOLCHAIN_PINS_DIGEST,
        "executor_trust": executor_trust,
        "platform": platform,
        "producer": producer,
        "run_id": f"run-{source_commit[:8]}",
        "job_id": f"job-{check_id}",
        "attempt": 1,
        "status": status,
        "evidence_digest": _sha(f"evidence-{check_id}-{source_commit[:8]}"),
    }
    record.update(overrides)
    return record


def _base_full(
    predecessor: str = BASE_B1,
    *,
    executor_trust: str = "local-owner-podman",
    producer: str = LOCAL_PRODUCER,
    status: str = "passed",
    **overrides: Any,
) -> dict[str, Any]:
    tree = TREE_BASE_B1 if predecessor == BASE_B1 else TREE_BASE_B2
    return _execution(
        "full",
        source_commit=predecessor,
        base_commit=predecessor,
        tested_tree=tree,
        executor_trust=executor_trust,
        producer=producer,
        status=status,
        run_id=f"run-base-{predecessor[:8]}",
        **overrides,
    )


def _proof(
    execution: dict[str, Any],
    *,
    candidate_tree: str = TREE_T2,
    candidate_base: str = BASE_B2,
    **overrides: Any,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-equivalence-proof-v1",
        "execution_digest": cdr.record_digest(execution),
        "check_id": execution["check_id"],
        "candidate_tree": candidate_tree,
        "candidate_base": candidate_base,
        "input_closure_digest": execution["input_closure_digest"],
        "relevant_base_digest": _sha(f"relevant-base-{execution['check_id']}"),
        "selection_rules_digest": execution["selection_rules_digest"],
        "definition_digest": execution["definition_digest"],
        "plan_digest": execution["plan_digest"],
        "toolchain_pins_digest": execution["toolchain_pins_digest"],
        "platform": execution["platform"],
        "comparison_policy": "strict-positive-v1",
    }
    record.update(overrides)
    return record


def _check_context(proof: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    ctx: dict[str, Any] = {
        "check_id": proof["check_id"],
        "candidate_tree": proof["candidate_tree"],
        "candidate_base": proof["candidate_base"],
        "input_closure_digest": proof["input_closure_digest"],
        "relevant_base_digest": proof["relevant_base_digest"],
        "selection_rules_digest": proof["selection_rules_digest"],
        "definition_digest": proof["definition_digest"],
        "plan_digest": proof["plan_digest"],
        "toolchain_pins_digest": proof["toolchain_pins_digest"],
        "platform": proof["platform"],
    }
    ctx.update(overrides)
    return ctx


def _direct_wave_bundle(
    candidate: dict[str, Any],
    checks: list[str] | None = None,
    *,
    executor_trust: str = "local-owner-podman",
    producer: str = LOCAL_PRODUCER,
) -> dict[str, Any]:
    check_ids = ["shard-0", "shard-1", "shard-2", "shard-3"] if checks is None else checks
    base_exec = _base_full(
        candidate["predecessor_commit"],
        executor_trust=executor_trust,
        producer=producer,
    )
    executions = [base_exec]
    obligations: dict[str, dict[str, str | None]] = {}
    for check_id in check_ids:
        ex = _execution(
            check_id,
            source_commit=candidate["tested_commit"],
            base_commit=candidate["predecessor_commit"],
            tested_tree=candidate["tested_tree"],
            executor_trust=executor_trust,
            producer=producer,
        )
        executions.append(ex)
        obligations[check_id] = {
            "execution_digest": cdr.record_digest(ex),
            "equivalence_proof_digest": None,
        }
    decision: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-fresh-decision-v1",
        "repository": candidate["repository"],
        "target_ref": candidate["target_ref"],
        "predecessor_commit": candidate["predecessor_commit"],
        "head_commit": candidate["head_commit"],
        "tested_commit": candidate["tested_commit"],
        "tested_tree": candidate["tested_tree"],
        "ordered_parents": list(candidate["ordered_parents"]),
        "authority_binding": dict(candidate["authority_binding"]),
        "policy_digest": candidate["policy_digest"],
        "plan_digest": candidate["plan_digest"],
        "base_full_execution_digest": cdr.record_digest(base_exec),
        "required_checks": list(check_ids),
        "obligations": obligations,
    }
    bundle: dict[str, Any] = {
        "schema_version": 1,
        "executions": executions,
        "proofs": [],
        "decision": decision,
        "candidate_contexts_by_check": {},
    }
    if executor_trust == "local-owner-podman":
        bundle["privilege_receipt"] = _privilege_receipt(producer_id=producer)
    return bundle


def _equivalence_wave_bundle(
    candidate: dict[str, Any],
    checks: list[str] | None = None,
    *,
    prior_base: str = BASE_B1,
    prior_commit: str = MERGE_M1,
    prior_tree: str = TREE_T1,
) -> dict[str, Any]:
    check_ids = ["shard-0", "shard-1", "shard-2", "shard-3"] if checks is None else checks
    base_exec = _base_full(candidate["predecessor_commit"])
    executions = [base_exec]
    proofs: list[dict[str, Any]] = []
    contexts: dict[str, dict[str, Any]] = {}
    obligations: dict[str, dict[str, str | None]] = {}
    for check_id in check_ids:
        ex = _execution(
            check_id,
            source_commit=prior_commit,
            base_commit=prior_base,
            tested_tree=prior_tree,
        )
        pr = _proof(
            ex,
            candidate_tree=candidate["tested_tree"],
            candidate_base=candidate["predecessor_commit"],
        )
        executions.append(ex)
        proofs.append(pr)
        contexts[check_id] = _check_context(pr)
        obligations[check_id] = {
            "execution_digest": cdr.record_digest(ex),
            "equivalence_proof_digest": cdr.record_digest(pr),
        }
    decision: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-fresh-decision-v1",
        "repository": candidate["repository"],
        "target_ref": candidate["target_ref"],
        "predecessor_commit": candidate["predecessor_commit"],
        "head_commit": candidate["head_commit"],
        "tested_commit": candidate["tested_commit"],
        "tested_tree": candidate["tested_tree"],
        "ordered_parents": list(candidate["ordered_parents"]),
        "authority_binding": dict(candidate["authority_binding"]),
        "policy_digest": candidate["policy_digest"],
        "plan_digest": candidate["plan_digest"],
        "base_full_execution_digest": cdr.record_digest(base_exec),
        "required_checks": list(check_ids),
        "obligations": obligations,
    }
    return {
        "schema_version": 1,
        "executions": executions,
        "proofs": proofs,
        "decision": decision,
        "candidate_contexts_by_check": contexts,
        "privilege_receipt": _privilege_receipt(),
    }


def _selective_reuse_bundle(
    candidate: dict[str, Any],
    *,
    equivalent_checks: list[str],
    all_checks: list[str] | None = None,
) -> dict[str, Any]:
    del all_checks
    base_exec = _base_full(candidate["predecessor_commit"])
    executions = [base_exec]
    proofs: list[dict[str, Any]] = []
    contexts: dict[str, dict[str, Any]] = {}
    for check_id in equivalent_checks:
        ex = _execution(
            check_id,
            source_commit=MERGE_M1,
            base_commit=BASE_B1,
            tested_tree=TREE_T1,
        )
        pr = _proof(
            ex,
            candidate_tree=candidate["tested_tree"],
            candidate_base=candidate["predecessor_commit"],
        )
        executions.append(ex)
        proofs.append(pr)
        contexts[check_id] = _check_context(pr)
    return {
        "schema_version": 1,
        "executions": executions,
        "proofs": proofs,
        "candidate_contexts_by_check": contexts,
        "privilege_receipt": _privilege_receipt(),
    }


class TestCutoverExecutionPlanType:
    def test_plan_is_immutable_closed_and_canonical(self) -> None:
        gate = _load_gate_module()
        plan = gate.CutoverExecutionPlan(
            mode="verified_zero_execution",
            reason="all_obligations_verified",
            verified_checks=("shard-0", "shard-1"),
            uncovered_checks=(),
            hosted_shards_to_run=(),
            hold_integration=False,
            decision_digest=_sha("decision-1"),
        )
        assert plan.schema_version == 1
        assert plan.required_context == "test (3.14)"
        assert plan.producer_app_id == 15368
        assert plan.exit_code() == 0

        with pytest.raises(FrozenInstanceError):
            setattr(plan, "mode", "refused")

        parsed = json.loads(plan.to_json())
        assert parsed == {
            "decision_digest": _sha("decision-1"),
            "hold_integration": False,
            "hosted_shards_to_run": [],
            "mode": "verified_zero_execution",
            "producer_app_id": 15368,
            "reason": "all_obligations_verified",
            "required_context": "test (3.14)",
            "schema_version": 1,
            "uncovered_checks": [],
            "verified_checks": ["shard-0", "shard-1"],
        }

    def test_plan_rejects_invalid_fields(self) -> None:
        gate = _load_gate_module()
        with pytest.raises(ValueError):
            gate.CutoverExecutionPlan(mode="unknown", reason="bad")
        with pytest.raises(ValueError):
            gate.CutoverExecutionPlan(
                mode="refused", reason="bad", required_context="other"
            )
        with pytest.raises(ValueError):
            gate.CutoverExecutionPlan(
                mode="refused", reason="bad", producer_app_id=999
            )
        with pytest.raises(ValueError):
            gate.CutoverExecutionPlan(
                mode="selective_hosted_uncovered",
                reason="overlap",
                verified_checks=("shard-0",),
                uncovered_checks=("shard-0",),
            )
        with pytest.raises(ValueError):
            gate.CutoverExecutionPlan(
                mode="cold_hosted_full",
                reason="bad_shard",
                hosted_shards_to_run=(16,),
            )


class TestBidirectionalCMXVRehearsal:
    def test_full_c_m_x_v_sequence_with_unchanged_required_context(self) -> None:
        gate = _load_gate_module()
        policy = _policy()

        # Stage C: Whole-wave direct verification on BASE_B1 -> 0 hosted shards.
        cand_c = _candidate(
            predecessor=BASE_B1,
            head=HEAD_H1,
            tested_commit=MERGE_M1,
            tested_tree=TREE_T1,
        )
        bundle_c = _direct_wave_bundle(cand_c)
        plan_c = gate.plan_cutover_execution(policy, cand_c, bundle_c, env={})
        assert plan_c.mode == "verified_zero_execution"
        assert plan_c.reason == "all_obligations_verified"
        assert plan_c.required_context == "test (3.14)"
        assert plan_c.producer_app_id == 15368
        assert plan_c.verified_checks == ("shard-0", "shard-1", "shard-2", "shard-3")
        assert plan_c.uncovered_checks == ()
        assert plan_c.hosted_shards_to_run == ()
        assert plan_c.hold_integration is False
        assert plan_c.decision_digest == cdr.record_digest(bundle_c["decision"])
        assert plan_c.exit_code() == 0

        # Stage M: Unrelated base movement BASE_B1 -> BASE_B2 with EquivalenceProofs.
        cand_m = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )
        # Stale decision from BASE_B1 must be rejected on predecessor drift.
        stale_plan = gate.plan_cutover_execution(policy, cand_m, bundle_c, env={})
        assert stale_plan.mode == "refused"
        assert stale_plan.reason == "predecessor_mismatch"
        assert stale_plan.exit_code() == 1

        # Wrong ordered parents must be rejected.
        bundle_m = _equivalence_wave_bundle(cand_m)
        bad_parents_cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
            ordered_parents=[HEAD_H1, BASE_B2],
        )
        parent_plan = gate.plan_cutover_execution(
            policy, bad_parents_cand, bundle_m, env={}
        )
        assert parent_plan.mode == "refused"
        assert parent_plan.reason == "parent_mismatch"
        assert parent_plan.exit_code() == 1

        # Fresh EquivalenceProof wave on BASE_B2 succeeds with zero hosted shards.
        plan_m = gate.plan_cutover_execution(policy, cand_m, bundle_m, env={})
        assert plan_m.mode == "verified_zero_execution"
        assert plan_m.reason == "all_obligations_verified"
        assert plan_m.hosted_shards_to_run == ()
        assert plan_m.decision_digest == cdr.record_digest(bundle_m["decision"])

        # Stage X: Instant rollback toggle switches directly to cold hosted 0..15 even with bundle=None.
        for toggle in ("true", "1", "yes", "TRUE"):
            plan_x = gate.plan_cutover_execution(
                policy,
                cand_m,
                None,
                env={"CI_DAGGER_CUTOVER_DISABLED": toggle},
            )
            assert plan_x.mode == "cold_hosted_full"
            assert plan_x.reason == "cutover_disabled_by_operator"
            assert plan_x.required_context == "test (3.14)"
            assert plan_x.producer_app_id == 15368
            assert plan_x.hosted_shards_to_run == tuple(range(16))
            assert plan_x.hold_integration is False
            assert plan_x.decision_digest is None
            assert plan_x.exit_code() == 0

        # Stage V: Clearing toggle restores verified_zero_execution immediately.
        for cleared in ("", "0", "false", "no"):
            plan_v = gate.plan_cutover_execution(
                policy,
                cand_m,
                bundle_m,
                env={"CI_DAGGER_CUTOVER_DISABLED": cleared},
            )
            assert plan_v.mode == "verified_zero_execution"
            assert plan_v.reason == "all_obligations_verified"
            assert plan_v.hosted_shards_to_run == ()
            assert plan_v.decision_digest == cdr.record_digest(bundle_m["decision"])

    @pytest.mark.parametrize("bad_toggle", ["maybe", "2", "on", "off", "   "])
    def test_invalid_rollback_toggle_refuses_fail_closed(self, bad_toggle: str) -> None:
        gate = _load_gate_module()
        plan = gate.plan_cutover_execution(
            _policy(),
            _candidate(),
            None,
            env={"CI_DAGGER_CUTOVER_DISABLED": bad_toggle},
        )
        assert plan.mode == "refused"
        assert plan.reason == "invalid_rollback_toggle"
        assert plan.exit_code() == 1

    def test_inputs_are_never_mutated(self) -> None:
        gate = _load_gate_module()
        policy = _policy()
        cand = _candidate()
        bundle = _direct_wave_bundle(cand)
        before = (copy.deepcopy(policy), copy.deepcopy(cand), copy.deepcopy(bundle))

        plan = gate.plan_cutover_execution(policy, cand, bundle, env={})
        assert plan.mode == "verified_zero_execution"
        assert (policy, cand, bundle) == before


class TestSelectiveReuse:
    def test_selective_reuse_runs_only_uncovered_obligation(self) -> None:
        gate = _load_gate_module()
        policy = _policy(allow_selective_uncovered=True)
        cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )
        # Base movement invalidated shard-2 while shard-0, shard-1, shard-3 remain equivalent.
        bundle = _selective_reuse_bundle(
            cand, equivalent_checks=["shard-0", "shard-1", "shard-3"]
        )
        plan = gate.plan_cutover_execution(policy, cand, bundle, env={})
        assert plan.mode == "selective_hosted_uncovered"
        assert plan.reason == "selective_reuse_uncovered_obligations"
        assert plan.verified_checks == ("shard-0", "shard-1", "shard-3")
        assert plan.uncovered_checks == ("shard-2",)
        assert plan.hosted_shards_to_run == (2,)
        assert plan.hold_integration is False
        assert plan.decision_digest is None
        assert plan.exit_code() == 0

    def test_selective_reuse_uses_explicit_mapping_and_broad_fallback(self) -> None:
        gate = _load_gate_module()
        cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )
        mapped_policy = _policy(
            required_checks=["contracts", "ty", "publication"],
            allow_selective_uncovered=True,
            check_to_hosted_shards={
                "contracts": [0, 1],
                "ty": [14],
                "publication": [15],
            },
        )
        mapped_bundle = _selective_reuse_bundle(
            cand, equivalent_checks=["contracts", "publication"]
        )
        mapped_plan = gate.plan_cutover_execution(
            mapped_policy, cand, mapped_bundle, env={}
        )
        assert mapped_plan.mode == "selective_hosted_uncovered"
        assert mapped_plan.verified_checks == ("contracts", "publication")
        assert mapped_plan.uncovered_checks == ("ty",)
        assert mapped_plan.hosted_shards_to_run == (14,)

        # Unmapped broad check falls back conservatively to shards 0..15.
        broad_policy = _policy(
            required_checks=["contracts", "pytest"],
            allow_selective_uncovered=True,
        )
        broad_bundle = _selective_reuse_bundle(cand, equivalent_checks=["contracts"])
        broad_plan = gate.plan_cutover_execution(
            broad_policy, cand, broad_bundle, env={}
        )
        assert broad_plan.mode == "selective_hosted_uncovered"
        assert broad_plan.uncovered_checks == ("pytest",)
        assert broad_plan.hosted_shards_to_run == tuple(range(16))

    def test_selective_reuse_refuses_when_disabled_in_policy(self) -> None:
        gate = _load_gate_module()
        policy = _policy()  # allow_selective_uncovered omitted/False
        cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )
        bundle = _selective_reuse_bundle(
            cand, equivalent_checks=["shard-0", "shard-1", "shard-3"]
        )
        plan = gate.plan_cutover_execution(policy, cand, bundle, env={})
        assert plan.mode == "refused"
        assert plan.reason == "obligation_missing"
        assert plan.exit_code() == 1

    def test_selective_reuse_refuses_tampered_equivalence_proof(self) -> None:
        gate = _load_gate_module()
        policy = _policy(allow_selective_uncovered=True)
        cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )

        # 1. Input closure mismatch (tampered proof vs candidate context).
        bundle_closure = _selective_reuse_bundle(
            cand, equivalent_checks=["shard-0", "shard-1"]
        )
        bundle_closure["candidate_contexts_by_check"]["shard-1"][
            "input_closure_digest"
        ] = _sha("changed-closure-shard-1")
        plan_closure = gate.plan_cutover_execution(policy, cand, bundle_closure, env={})
        assert plan_closure.mode == "refused"
        assert plan_closure.reason == "input_closure_mismatch"
        assert plan_closure.exit_code() == 1

        # 2. Tampered execution digest in proof.
        bundle_digest = _selective_reuse_bundle(
            cand, equivalent_checks=["shard-0", "shard-1"]
        )
        bundle_digest["proofs"][0]["execution_digest"] = _sha("forged-exec-digest")
        plan_digest = gate.plan_cutover_execution(policy, cand, bundle_digest, env={})
        assert plan_digest.mode == "refused"
        assert plan_digest.reason == "digest_mismatch"
        assert plan_digest.exit_code() == 1

        # 3. Platform mismatch.
        bundle_platform = _selective_reuse_bundle(
            cand, equivalent_checks=["shard-0"]
        )
        bundle_platform["candidate_contexts_by_check"]["shard-0"]["platform"] = (
            "linux/amd64"
        )
        plan_platform = gate.plan_cutover_execution(
            policy, cand, bundle_platform, env={}
        )
        assert plan_platform.mode == "refused"
        assert plan_platform.reason == "platform_mismatch"

        # 4. Untrusted producer.
        bundle_producer = _selective_reuse_bundle(
            cand, equivalent_checks=["shard-0"]
        )
        untrusted_exec = _execution(
            "shard-0",
            source_commit=MERGE_M1,
            base_commit=BASE_B1,
            tested_tree=TREE_T1,
            producer="rogue-ci/untrusted",
        )
        untrusted_proof = _proof(
            untrusted_exec, candidate_tree=TREE_T2, candidate_base=BASE_B2
        )
        bundle_producer["executions"][1] = untrusted_exec
        bundle_producer["proofs"][0] = untrusted_proof
        bundle_producer["candidate_contexts_by_check"]["shard-0"] = _check_context(
            untrusted_proof
        )
        plan_producer = gate.plan_cutover_execution(
            policy, cand, bundle_producer, env={}
        )
        assert plan_producer.mode == "refused"
        assert plan_producer.reason == "untrusted_producer"

        # 5. Missing base full execution on predecessor_commit.
        bundle_no_base = _selective_reuse_bundle(cand, equivalent_checks=["shard-0"])
        bundle_no_base["executions"] = bundle_no_base["executions"][1:]
        plan_no_base = gate.plan_cutover_execution(policy, cand, bundle_no_base, env={})
        assert plan_no_base.mode == "refused"
        assert plan_no_base.reason == "base_full_unqualified"

    def test_selective_reuse_combines_direct_and_proof_and_requires_decision_for_zero_exec(
        self,
    ) -> None:
        gate = _load_gate_module()
        policy = _policy(allow_selective_uncovered=True)
        cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )
        bundle = _selective_reuse_bundle(cand, equivalent_checks=["shard-0", "shard-1"])
        # Add direct passing execution on current candidate for shard-3 -> only shard-2 uncovered.
        bundle["executions"].append(
            _execution(
                "shard-3",
                source_commit=MERGE_M2,
                base_commit=BASE_B2,
                tested_tree=TREE_T2,
            )
        )
        plan = gate.plan_cutover_execution(policy, cand, bundle, env={})
        assert plan.mode == "selective_hosted_uncovered"
        assert plan.verified_checks == ("shard-0", "shard-1", "shard-3")
        assert plan.uncovered_checks == ("shard-2",)
        assert plan.hosted_shards_to_run == (2,)

        # Covering every check without a FreshDecision must not bypass FreshDecision checks.
        full_without_decision = _selective_reuse_bundle(
            cand, equivalent_checks=["shard-0", "shard-1", "shard-2", "shard-3"]
        )
        refused = gate.plan_cutover_execution(
            policy, cand, full_without_decision, env={}
        )
        assert refused.mode == "refused"
        assert refused.reason == "invalid_decision"
        assert refused.exit_code() == 1


class TestHoldsFallbacksAndSecurityBoundaries:
    def test_held_integration_window_refuses_even_with_valid_bundle(self) -> None:
        gate = _load_gate_module()
        policy = _policy(hold_integration=True)
        cand = _candidate()
        bundle = _direct_wave_bundle(cand)
        plan = gate.plan_cutover_execution(policy, cand, bundle, env={})
        assert plan.mode == "refused"
        assert plan.reason == "integration_window_held"
        assert plan.hold_integration is True
        assert plan.exit_code() == 1

    def test_fork_and_non_owner_routing_and_forged_local_receipt(self) -> None:
        gate = _load_gate_module()
        policy = _policy()
        fork_cand = _candidate(actor="external-contributor", is_fork=True)

        # Fork without bundle -> hosted_dagger_full.
        hosted_plan = gate.plan_cutover_execution(policy, fork_cand, None, env={})
        assert hosted_plan.mode == "hosted_dagger_full"
        assert hosted_plan.reason == "non_owner_requires_hosted"
        assert hosted_plan.uncovered_checks == (
            "shard-0",
            "shard-1",
            "shard-2",
            "shard-3",
        )
        assert hosted_plan.hosted_shards_to_run == tuple(range(16))
        assert hosted_plan.exit_code() == 0

        # Fork presenting local-owner-podman execution/receipt -> refused.
        forged_bundle = _direct_wave_bundle(fork_cand)
        forged_plan = gate.plan_cutover_execution(
            policy, fork_cand, forged_bundle, env={}
        )
        assert forged_plan.mode == "refused"
        assert forged_plan.reason == "non_owner_local_privileged_forbidden"
        assert forged_plan.exit_code() == 1

        # Fork with legitimate hosted-github-actions decision -> verified_zero_execution.
        hosted_bundle = _direct_wave_bundle(
            fork_cand,
            executor_trust="hosted-github-actions",
            producer=HOSTED_PRODUCER,
        )
        verified_fork = gate.plan_cutover_execution(
            policy, fork_cand, hosted_bundle, env={}
        )
        assert verified_fork.mode == "verified_zero_execution"
        assert verified_fork.reason == "all_obligations_verified"
        assert verified_fork.hosted_shards_to_run == ()

    def test_owner_settled_fallback_vs_unsettled_ownership(self) -> None:
        gate = _load_gate_module()
        policy = _policy()

        settled_cand = _candidate(local_unavailable=True, local_ownership_settled=True)
        settled_plan = gate.plan_cutover_execution(policy, settled_cand, None, env={})
        assert settled_plan.mode == "hosted_dagger_full"
        assert settled_plan.reason == "local_unavailable_ownership_settled"
        assert settled_plan.uncovered_checks == (
            "shard-0",
            "shard-1",
            "shard-2",
            "shard-3",
        )
        assert settled_plan.hosted_shards_to_run == tuple(range(16))
        assert settled_plan.hold_integration is False
        assert settled_plan.exit_code() == 0

        unsettled_cand = _candidate(
            local_unavailable=True, local_ownership_settled=False
        )
        unsettled_plan = gate.plan_cutover_execution(
            policy, unsettled_cand, None, env={}
        )
        assert unsettled_plan.mode == "refused"
        assert unsettled_plan.reason == "ownership_unsettled"
        assert unsettled_plan.hold_integration is True
        assert unsettled_plan.exit_code() == 1

        missing_flag_plan = gate.plan_cutover_execution(
            policy, _candidate(), None, env={}
        )
        assert missing_flag_plan.mode == "refused"
        assert missing_flag_plan.reason == "ownership_unsettled"
        assert missing_flag_plan.hold_integration is True

    def test_failed_check_blocks_fallback_anti_shopping(self) -> None:
        gate = _load_gate_module()
        policy = _policy()
        cand = _candidate(local_unavailable=True, local_ownership_settled=True)
        bundle = {
            "schema_version": 1,
            "executions": [
                _base_full(BASE_B1),
                _execution("shard-0", status="failed"),
            ],
            "proofs": [],
            "privilege_receipt": _privilege_receipt(),
        }
        plan = gate.plan_cutover_execution(policy, cand, bundle, env={})
        assert plan.mode == "refused"
        assert plan.reason == "check_failed"
        assert plan.exit_code() == 1

    def test_credential_isolation_and_local_lane_proofs_enforced(self) -> None:
        gate = _load_gate_module()
        cand = _candidate()
        bundle = _direct_wave_bundle(cand)

        colliding_policy = _policy(
            ci_engine_user="shared-user", publisher_user="shared-user"
        )
        collision_plan = gate.plan_cutover_execution(
            colliding_policy, cand, bundle, env={}
        )
        assert collision_plan.mode == "refused"
        assert collision_plan.reason == "credential_isolation_violation"

        # Missing privilege_receipt for local-owner-podman executions.
        no_receipt_bundle = copy.deepcopy(bundle)
        no_receipt_bundle.pop("privilege_receipt")
        no_receipt_plan = gate.plan_cutover_execution(
            _policy(), cand, no_receipt_bundle, env={}
        )
        assert no_receipt_plan.mode == "refused"
        assert no_receipt_plan.reason == "privileged_lane_unqualified"

        # Unqualified lane proof (staged_without_git=False).
        bad_lane_bundle = copy.deepcopy(bundle)
        bad_lane_bundle["privilege_receipt"]["staged_without_git"] = False
        bad_lane_plan = gate.plan_cutover_execution(
            _policy(), cand, bad_lane_bundle, env={}
        )
        assert bad_lane_plan.mode == "refused"
        assert bad_lane_plan.reason == "privileged_lane_unqualified"

    def test_whole_wave_tampered_proof_refuses_digest_mismatch(self) -> None:
        gate = _load_gate_module()
        policy = _policy()
        cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )
        bundle = _equivalence_wave_bundle(cand)
        bundle["proofs"][0]["relevant_base_digest"] = _sha("tampered-base")
        plan = gate.plan_cutover_execution(policy, cand, bundle, env={})
        assert plan.mode == "refused"
        assert plan.reason == "digest_mismatch"
        assert plan.exit_code() == 1


class TestCutoverGateCLI:
    def _run_cli(
        self,
        args: list[str],
        *,
        env_overrides: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = {k: v for k, v in os.environ.items() if k != "CI_DAGGER_CUTOVER_DISABLED"}
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT_PATH), *args],
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    def test_cli_verified_selective_rollback_and_refusal_exit_codes(
        self, tmp_path: Path
    ) -> None:
        policy_path = tmp_path / "policy.json"
        cand_path = tmp_path / "candidate.json"
        bundle_path = tmp_path / "bundle.json"

        cand = _candidate(
            predecessor=BASE_B2,
            head=HEAD_H1,
            tested_commit=MERGE_M2,
            tested_tree=TREE_T2,
        )
        policy_path.write_text(json.dumps(_policy()), encoding="utf-8")
        cand_path.write_text(json.dumps(cand), encoding="utf-8")
        bundle_path.write_text(
            json.dumps(_equivalence_wave_bundle(cand)), encoding="utf-8"
        )

        # 1. Whole-wave verified -> exit 0.
        ok = self._run_cli(
            [
                "--policy",
                str(policy_path),
                "--candidate",
                str(cand_path),
                "--bundle",
                str(bundle_path),
            ]
        )
        assert ok.returncode == 0, ok.stderr
        ok_data = json.loads(ok.stdout)
        assert ok_data["mode"] == "verified_zero_execution"
        assert ok_data["hosted_shards_to_run"] == []
        assert ok_data["required_context"] == "test (3.14)"
        assert ok_data["producer_app_id"] == 15368

        # 2. Instant rollback toggle without --bundle -> exit 0, cold_hosted_full.
        rollback = self._run_cli(
            ["--policy", str(policy_path), "--candidate", str(cand_path)],
            env_overrides={"CI_DAGGER_CUTOVER_DISABLED": "true"},
        )
        assert rollback.returncode == 0, rollback.stderr
        rb_data = json.loads(rollback.stdout)
        assert rb_data["mode"] == "cold_hosted_full"
        assert rb_data["reason"] == "cutover_disabled_by_operator"
        assert rb_data["hosted_shards_to_run"] == list(range(16))

        # 3. Selective reuse -> exit 0, only uncovered shard 2.
        sel_policy_path = tmp_path / "sel_policy.json"
        sel_bundle_path = tmp_path / "sel_bundle.json"
        sel_policy_path.write_text(
            json.dumps(_policy(allow_selective_uncovered=True)), encoding="utf-8"
        )
        sel_bundle_path.write_text(
            json.dumps(
                _selective_reuse_bundle(
                    cand, equivalent_checks=["shard-0", "shard-1", "shard-3"]
                )
            ),
            encoding="utf-8",
        )
        sel = self._run_cli(
            [
                "--policy",
                str(sel_policy_path),
                "--candidate",
                str(cand_path),
                "--bundle",
                str(sel_bundle_path),
            ]
        )
        assert sel.returncode == 0, sel.stderr
        sel_data = json.loads(sel.stdout)
        assert sel_data["mode"] == "selective_hosted_uncovered"
        assert sel_data["uncovered_checks"] == ["shard-2"]
        assert sel_data["hosted_shards_to_run"] == [2]

        # 4. Held integration window -> exit 1, refused.
        held_policy_path = tmp_path / "held_policy.json"
        held_policy_path.write_text(
            json.dumps(_policy(hold_integration=True)), encoding="utf-8"
        )
        held = self._run_cli(
            [
                "--policy",
                str(held_policy_path),
                "--candidate",
                str(cand_path),
                "--bundle",
                str(bundle_path),
            ]
        )
        assert held.returncode == 1
        held_data = json.loads(held.stdout)
        assert held_data["mode"] == "refused"
        assert held_data["reason"] == "integration_window_held"
        assert held_data["hold_integration"] is True

        # 5. Duplicate JSON key in input -> exit 1, refused.
        dup_path = tmp_path / "dup.json"
        dup_path.write_text('{"a": 1, "a": 2}', encoding="utf-8")
        dup = self._run_cli(
            ["--policy", str(dup_path), "--candidate", str(cand_path)]
        )
        assert dup.returncode == 1
        dup_data = json.loads(dup.stdout)
        assert dup_data["mode"] == "refused"
        assert dup_data["reason"] == "duplicate_json_key"

        # 6. Policy-level rollback toggle without --bundle -> exit 0, cold_hosted_full.
        pol_rb_path = tmp_path / "policy_rollback.json"
        pol_rb_path.write_text(
            json.dumps(_policy(CI_DAGGER_CUTOVER_DISABLED="true")), encoding="utf-8"
        )
        pol_rb = self._run_cli(
            ["--policy", str(pol_rb_path), "--candidate", str(cand_path)]
        )
        assert pol_rb.returncode == 0, pol_rb.stderr
        assert json.loads(pol_rb.stdout)["mode"] == "cold_hosted_full"

        # 7. Missing file -> exit 1, input_unreadable.
        missing = self._run_cli(
            [
                "--policy",
                str(tmp_path / "missing.json"),
                "--candidate",
                str(cand_path),
            ]
        )
        assert missing.returncode == 1
        assert json.loads(missing.stdout)["reason"] == "input_unreadable"
