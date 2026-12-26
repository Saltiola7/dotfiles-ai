"""Rehearsal-only fixture generator for Dagger CI cutover workflow verification.

Builds candidate/policy JSON from GitHub context and mints #453 decision bundles
(``ImmutableExecution``, ``EquivalenceProof``, ``FreshDecision``) for the
rehearsal workflow's ``verified``, ``selective``, and ``tampered`` scenarios.

Refuses to execute without ``--i-understand-this-is-rehearsal-only``, labels
every output line with ``[REHEARSAL-ONLY]``, and writes nothing when refused.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, NoReturn, Protocol

REPO_ROOT = Path(__file__).resolve().parents[2]
_DOTFILES_AI_SRC = REPO_ROOT / "private_dot_config" / "dotfiles-ai"
if _DOTFILES_AI_SRC.is_dir() and str(_DOTFILES_AI_SRC) not in sys.path:
    sys.path.insert(0, str(_DOTFILES_AI_SRC))

from continuous_validation import ci_decision_records as cdr  # noqa: E402

REHEARSAL_LABEL = "[REHEARSAL-ONLY]"
REQUIRED_CONTEXT = "test (3.14)"
HOSTED_SHARD_COUNT = 16
REQUIRED_CHECKS: tuple[str, ...] = tuple(f"shard-{i}" for i in range(HOSTED_SHARD_COUNT))
LOCAL_PRODUCER = "local-owner-podman:ci-executor"
HOSTED_PRODUCER = "github-actions/dotfiles-ai"
DEFAULT_UNCOVERED_SHARDS: tuple[int, int] = (0, 15)


class _TextWriter(Protocol):
    def write(self, s: str, /) -> object: ...


def _emit(message: str, *, stream: _TextWriter | None = None) -> None:
    target: _TextWriter = sys.stdout if stream is None else stream
    for line in message.splitlines() or [""]:
        target.write(f"{REHEARSAL_LABEL} {line}\n")
    flush = getattr(target, "flush", None)
    if callable(flush):
        flush()


class _LabeledArgumentParser(argparse.ArgumentParser):
    def _print_message(self, message: str, file: _TextWriter | None = None) -> None:
        if message:
            _emit(message, stream=sys.stderr if file is None else file)

    def error(self, message: str) -> NoReturn:
        self._print_message(f"error: {message}\n", sys.stderr)
        raise SystemExit(2)


def _sha256(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


def _sha1(tag: str) -> str:
    return hashlib.sha1(tag.encode("utf-8")).hexdigest()


def _git(repo_root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return proc.stdout.strip()


def _write_canonical_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    path.write_text(data + "\n", encoding="utf-8")


def _parse_bool_flag(raw: str) -> bool:
    lowered = raw.strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    raise ValueError(f"invalid boolean value: {raw!r}")


def _parse_uncovered_shards(raw: str) -> tuple[int, int]:
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if len(parts) != 2:
        raise ValueError("selective mode requires exactly two uncovered shards")
    shards: list[int] = []
    for part in parts:
        if not part.isdecimal():
            raise ValueError(f"invalid shard number: {part!r}")
        shard = int(part)
        if not (0 <= shard < HOSTED_SHARD_COUNT) or shard in shards:
            raise ValueError(f"invalid or duplicate shard number: {shard}")
        shards.append(shard)
    shards.sort()
    return (shards[0], shards[1])


def _resolve_predecessor_tree(repo_root: Path, predecessor_commit: str) -> str:
    try:
        tree = _git(repo_root, "rev-parse", "--verify", f"{predecessor_commit}^{{tree}}")
        if len(tree) == 40:
            return tree
    except (OSError, subprocess.SubprocessError):
        pass
    return _sha1(f"rehearsal-predecessor-tree:{predecessor_commit}")


def build_policy_and_candidate(
    *,
    repo_root: Path,
    repository: str,
    target_ref: str,
    actor: str,
    is_fork: bool,
    attempt: int,
    local_unavailable: bool = False,
    local_ownership_settled: bool = False,
    hold_integration: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    tested_commit = _git(repo_root, "rev-parse", "HEAD")
    tested_tree = _git(repo_root, "rev-parse", "HEAD^{tree}")
    rev_parents = _git(repo_root, "rev-list", "--parents", "-n", "1", "HEAD").split()
    parents = rev_parents[1:]
    if len(parents) == 2:
        predecessor_commit, head_commit = parents[0], parents[1]
        ordered_parents = [predecessor_commit, head_commit]
    elif len(parents) == 1:
        predecessor_commit = parents[0]
        head_commit = tested_commit
        ordered_parents = [predecessor_commit]
    else:
        raise ValueError(f"HEAD must have 1 or 2 parents for candidate construction, got {len(parents)}")

    policy: dict[str, Any] = {
        "schema_version": 1,
        "required_context": REQUIRED_CONTEXT,
        "owner_actors": [actor],
        "ci_engine_user": "ci-executor",
        "publisher_user": "ci-publisher",
        "coordinator_user": "merge-coordinator",
        "trusted_producers": {
            LOCAL_PRODUCER: None,
            HOSTED_PRODUCER: 15368,
        },
        "required_checks": list(REQUIRED_CHECKS),
        "allow_selective_uncovered": True,
        "hold_integration": hold_integration,
    }
    policy_digest = cdr.record_digest(policy)
    plan_digest = cdr.record_digest(
        {
            "required_checks": list(REQUIRED_CHECKS),
            "required_context": REQUIRED_CONTEXT,
            "schema_version": 1,
        }
    )

    candidate: dict[str, Any] = {
        "schema_version": 1,
        "repository": repository,
        "target_ref": target_ref,
        "actor": actor,
        "is_fork": is_fork,
        "predecessor_commit": predecessor_commit,
        "head_commit": head_commit,
        "tested_commit": tested_commit,
        "tested_tree": tested_tree,
        "ordered_parents": ordered_parents,
        "authority_binding": {
            "kind": "claim",
            "id": "CI-WORKFLOW-REHEARSAL-001",
            "generation": 1,
        },
        "current_attempt": attempt,
        "policy_digest": policy_digest,
        "plan_digest": plan_digest,
    }
    if local_unavailable:
        candidate["local_unavailable"] = True
    if local_ownership_settled:
        candidate["local_ownership_settled"] = True
    return policy, candidate


def _privilege_receipt() -> dict[str, Any]:
    return {
        "executor_trust": "local-owner-podman",
        "producer_id": LOCAL_PRODUCER,
        "producer_app_id": None,
        "lane_capabilities_dropped": True,
        "sandbox_probe_passed": True,
        "staged_without_git": True,
    }


def _execution_record(
    candidate: dict[str, Any],
    *,
    check_id: str,
    source_commit: str,
    base_commit: str,
    tested_tree: str,
    run_id: str,
) -> cdr.ImmutableExecution:
    return cdr.ImmutableExecution(
        repository=str(candidate["repository"]),
        source_commit=source_commit,
        base_commit=base_commit,
        tested_tree=tested_tree,
        check_id=check_id,
        input_closure_digest=_sha256(f"rehearsal-closure:{check_id}"),
        selection_rules_digest=_sha256("rehearsal-selection-rules-v1"),
        definition_digest=_sha256(f"rehearsal-definition:{check_id}"),
        plan_digest=str(candidate["plan_digest"]),
        toolchain_pins_digest=_sha256("rehearsal-toolchain-pins-v1"),
        executor_trust="local-owner-podman",
        platform="linux/arm64",
        producer=LOCAL_PRODUCER,
        run_id=run_id,
        job_id=f"rehearsal-job-{check_id}",
        attempt=int(candidate["current_attempt"]),
        status="passed",
        evidence_digest=_sha256(f"rehearsal-evidence:{check_id}:{source_commit[:8]}"),
    )


def _proof_record(
    execution: cdr.ImmutableExecution,
    *,
    candidate_tree: str,
    candidate_base: str,
) -> cdr.EquivalenceProof:
    return cdr.EquivalenceProof(
        execution_digest=execution.digest(),
        check_id=execution.check_id,
        candidate_tree=candidate_tree,
        candidate_base=candidate_base,
        input_closure_digest=execution.input_closure_digest,
        relevant_base_digest=_sha256(f"rehearsal-relevant-base:{execution.check_id}"),
        selection_rules_digest=execution.selection_rules_digest,
        definition_digest=execution.definition_digest,
        plan_digest=execution.plan_digest,
        toolchain_pins_digest=execution.toolchain_pins_digest,
        platform=execution.platform,
        comparison_policy="strict-positive-v1",
    )


def _check_context(proof: cdr.EquivalenceProof) -> dict[str, Any]:
    return {
        "check_id": proof.check_id,
        "candidate_tree": proof.candidate_tree,
        "candidate_base": proof.candidate_base,
        "input_closure_digest": proof.input_closure_digest,
        "relevant_base_digest": proof.relevant_base_digest,
        "selection_rules_digest": proof.selection_rules_digest,
        "definition_digest": proof.definition_digest,
        "plan_digest": proof.plan_digest,
        "toolchain_pins_digest": proof.toolchain_pins_digest,
        "platform": proof.platform,
    }


def mint_bundle(
    candidate: dict[str, Any],
    *,
    mode: str,
    repo_root: Path,
    uncovered_shards: tuple[int, int] = DEFAULT_UNCOVERED_SHARDS,
) -> dict[str, Any]:
    predecessor = str(candidate["predecessor_commit"])
    tested_commit = str(candidate["tested_commit"])
    tested_tree = str(candidate["tested_tree"])
    predecessor_tree = _resolve_predecessor_tree(repo_root, predecessor)

    base_exec = _execution_record(
        candidate,
        check_id="full",
        source_commit=predecessor,
        base_commit=predecessor,
        tested_tree=predecessor_tree,
        run_id=f"rehearsal-base-{predecessor[:8]}",
    )

    if mode == "verified":
        executions: list[dict[str, Any]] = [base_exec.to_dict()]
        obligations: dict[str, dict[str, str | None]] = {}
        for check_id in REQUIRED_CHECKS:
            exec_rec = _execution_record(
                candidate,
                check_id=check_id,
                source_commit=tested_commit,
                base_commit=predecessor,
                tested_tree=tested_tree,
                run_id=f"rehearsal-direct-{tested_commit[:8]}",
            )
            executions.append(exec_rec.to_dict())
            obligations[check_id] = {
                "execution_digest": exec_rec.digest(),
                "equivalence_proof_digest": None,
            }
        decision = cdr.FreshDecision(
            repository=str(candidate["repository"]),
            target_ref=str(candidate["target_ref"]),
            predecessor_commit=predecessor,
            head_commit=str(candidate["head_commit"]),
            tested_commit=tested_commit,
            tested_tree=tested_tree,
            ordered_parents=tuple(str(p) for p in candidate["ordered_parents"]),
            authority_binding=dict(candidate["authority_binding"]),
            policy_digest=str(candidate["policy_digest"]),
            plan_digest=str(candidate["plan_digest"]),
            base_full_execution_digest=base_exec.digest(),
            required_checks=REQUIRED_CHECKS,
            obligations=obligations,
        )
        return {
            "schema_version": 1,
            "executions": executions,
            "proofs": [],
            "decision": decision.to_dict(),
            "candidate_contexts_by_check": {},
            "privilege_receipt": _privilege_receipt(),
        }

    if mode in ("selective", "tampered"):
        uncovered_set = {f"shard-{s}" for s in uncovered_shards}
        covered_checks = [c for c in REQUIRED_CHECKS if c not in uncovered_set]
        executions = [base_exec.to_dict()]
        proofs: list[dict[str, Any]] = []
        contexts: dict[str, dict[str, Any]] = {}
        for check_id in covered_checks:
            prior_exec = _execution_record(
                candidate,
                check_id=check_id,
                source_commit=predecessor,
                base_commit=predecessor,
                tested_tree=predecessor_tree,
                run_id=f"rehearsal-prior-{predecessor[:8]}",
            )
            proof_rec = _proof_record(
                prior_exec,
                candidate_tree=tested_tree,
                candidate_base=predecessor,
            )
            executions.append(prior_exec.to_dict())
            proofs.append(proof_rec.to_dict())
            contexts[check_id] = _check_context(proof_rec)

        if mode == "tampered":
            forged = _sha256("rehearsal-tampered-execution-digest")
            if forged == proofs[0]["execution_digest"]:
                forged = _sha256("rehearsal-tampered-execution-digest-alt")
            proofs[0]["execution_digest"] = forged

        return {
            "schema_version": 1,
            "executions": executions,
            "proofs": proofs,
            "candidate_contexts_by_check": contexts,
            "privilege_receipt": _privilege_receipt(),
        }

    raise ValueError(f"unsupported rehearsal bundle mode: {mode!r}")


def _build_parser() -> _LabeledArgumentParser:
    parser = _LabeledArgumentParser(
        description="Rehearsal-only fixture tool for Dagger CI cutover workflow testing."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    cand = sub.add_parser("candidate", help="Build rehearsal policy and candidate JSON")
    cand.add_argument(
        "--i-understand-this-is-rehearsal-only",
        action="store_true",
        dest="acknowledged",
        help="Required explicit acknowledgement that this tool is rehearsal-only",
    )
    cand.add_argument("--repo-root", type=Path, default=Path("."))
    cand.add_argument("--repository", required=True)
    cand.add_argument("--target-ref", required=True)
    cand.add_argument("--actor", required=True)
    cand.add_argument("--is-fork", required=True)
    cand.add_argument("--attempt", type=int, required=True)
    cand.add_argument("--policy-out", type=Path, required=True)
    cand.add_argument("--candidate-out", type=Path, required=True)
    cand.add_argument("--local-unavailable", action="store_true")
    cand.add_argument("--local-ownership-settled", action="store_true")
    cand.add_argument("--hold-integration", action="store_true")

    bundle = sub.add_parser("bundle", help="Mint rehearsal #453 decision bundle JSON")
    bundle.add_argument(
        "--i-understand-this-is-rehearsal-only",
        action="store_true",
        dest="acknowledged",
        help="Required explicit acknowledgement that this tool is rehearsal-only",
    )
    bundle.add_argument("--repo-root", type=Path, default=Path("."))
    bundle.add_argument("--candidate", type=Path, required=True)
    bundle.add_argument("--mode", choices=("verified", "selective", "tampered"), required=True)
    bundle.add_argument("--output", type=Path, required=True)
    bundle.add_argument("--uncovered-shards", default="0,15")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if not args.acknowledged:
        _emit(
            "refused: --i-understand-this-is-rehearsal-only acknowledgement is required; nothing written",
            stream=sys.stderr,
        )
        return 1

    try:
        if args.command == "candidate":
            policy, candidate = build_policy_and_candidate(
                repo_root=args.repo_root,
                repository=args.repository,
                target_ref=args.target_ref,
                actor=args.actor,
                is_fork=_parse_bool_flag(args.is_fork),
                attempt=args.attempt,
                local_unavailable=args.local_unavailable,
                local_ownership_settled=args.local_ownership_settled,
                hold_integration=args.hold_integration,
            )
            _write_canonical_json(args.policy_out, policy)
            _write_canonical_json(args.candidate_out, candidate)
            _emit(
                f"wrote candidate and policy for {candidate['tested_commit'][:12]} "
                f"(hold_integration={policy['hold_integration']})"
            )
            return 0

        candidate = cdr.parse_json_record(args.candidate.read_bytes())
        uncovered = _parse_uncovered_shards(args.uncovered_shards)
        bundle = mint_bundle(
            candidate,
            mode=args.mode,
            repo_root=args.repo_root,
            uncovered_shards=uncovered,
        )
        _write_canonical_json(args.output, bundle)
        _emit(
            f"wrote {args.mode} bundle for {str(candidate['tested_commit'])[:12]} "
            f"(executions={len(bundle['executions'])}, proofs={len(bundle['proofs'])})"
        )
        return 0
    except (ValueError, OSError, subprocess.SubprocessError, cdr.DecisionRefused) as exc:
        _emit(f"error: {exc}", stream=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
