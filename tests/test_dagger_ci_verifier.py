"""Contract and security-boundary tests for Dagger CI cutover verification."""
from __future__ import annotations

from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import dagger_ci_verifier as v


def _oid(seed: int) -> str:
    return f"{seed:040x}"


def _policy(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "owner_actors": ["repo-owner"],
        "ci_engine_user": "ci-executor",
        "publisher_user": "ci-publisher",
        "coordinator_user": "merge-coordinator",
        "trusted_producers": {
            "local-ci-publisher": None,
            "github-actions": v.GITHUB_ACTIONS_APP_ID,
        },
        "required_checks": ["pytest", "ty", "publication"],
        "required_context": v.REQUIRED_CHECK_CONTEXT,
    }
    base.update(overrides)
    return base


def _candidate(**overrides: Any) -> dict[str, Any]:
    predecessor = _oid(1)
    head = _oid(2)
    tested = _oid(3)
    tree = _oid(4)
    base: dict[str, Any] = {
        "repository": "example/dotfiles",
        "target_ref": "refs/heads/main",
        "actor": "repo-owner",
        "is_fork": False,
        "predecessor_commit": predecessor,
        "head_commit": head,
        "tested_commit": tested,
        "tested_tree": tree,
        "ordered_parents": [predecessor, head],
        "authority_binding": {
            "kind": "claim",
            "id": "claim-001",
            "generation": 2,
        },
        "current_attempt": 1,
    }
    base.update(overrides)
    return base


def _local_decision(candidate: dict[str, Any] | None = None, **overrides: Any) -> dict[str, Any]:
    cand = _candidate() if candidate is None else candidate
    base: dict[str, Any] = {
        "executor_trust": v.LOCAL_OWNER_EXECUTOR_TRUST,
        "producer_id": "local-ci-publisher",
        "producer_app_id": None,
        "repository": cand["repository"],
        "target_ref": cand["target_ref"],
        "predecessor_commit": cand["predecessor_commit"],
        "head_commit": cand["head_commit"],
        "tested_commit": cand["tested_commit"],
        "tested_tree": cand["tested_tree"],
        "ordered_parents": list(cand["ordered_parents"]),
        "authority_binding": dict(cand["authority_binding"]),
        "current_attempt": cand["current_attempt"],
        "base_full_passed": True,
        "base_full_commit": cand["predecessor_commit"],
        "status": "passed",
        "checks": {
            "pytest": "passed",
            "ty": "passed",
            "publication": "passed",
        },
        "lane_capabilities_dropped": True,
        "sandbox_probe_passed": True,
        "staged_without_git": True,
    }
    base.update(overrides)
    return base


def _hosted_decision(candidate: dict[str, Any] | None = None, **overrides: Any) -> dict[str, Any]:
    cand = _candidate() if candidate is None else candidate
    base: dict[str, Any] = {
        "executor_trust": v.HOSTED_EXECUTOR_TRUST,
        "producer_id": "github-actions",
        "producer_app_id": v.GITHUB_ACTIONS_APP_ID,
        "repository": cand["repository"],
        "target_ref": cand["target_ref"],
        "predecessor_commit": cand["predecessor_commit"],
        "head_commit": cand["head_commit"],
        "tested_commit": cand["tested_commit"],
        "tested_tree": cand["tested_tree"],
        "ordered_parents": list(cand["ordered_parents"]),
        "authority_binding": dict(cand["authority_binding"]),
        "current_attempt": cand["current_attempt"],
        "base_full_passed": True,
        "base_full_commit": cand["predecessor_commit"],
        "status": "passed",
        "checks": {
            "pytest": "passed",
            "ty": "passed",
            "publication": "passed",
        },
    }
    base.update(overrides)
    return base


class TestConstantsAndTypes:
    def test_closed_constants(self) -> None:
        assert v.REQUIRED_CHECK_CONTEXT == "test (3.14)"
        assert v.GITHUB_ACTIONS_APP_ID == 15368
        assert v.ROLLBACK_ENV_VAR == "CI_DAGGER_CUTOVER_DISABLED"

    def test_gate_evaluation_immutable_and_closed(self) -> None:
        ev = v.GateEvaluation("verified_dagger_decision", "all_obligations_verified")
        assert ev.required_context == "test (3.14)"
        with pytest.raises(FrozenInstanceError):
            setattr(ev, "disposition", "refused")
        with pytest.raises(ValueError, match="invalid_disposition"):
            v.GateEvaluation("unknown_disposition", "reason")
        with pytest.raises(ValueError, match="invalid_reason"):
            v.GateEvaluation("refused", "")
        with pytest.raises(ValueError, match="invalid_required_context"):
            v.GateEvaluation("refused", "check_failed", required_context="other")


class TestPrivilegeBoundary:
    def test_local_owner_privileged_happy_path(self) -> None:
        policy = _policy()
        candidate = _candidate()
        receipt = _local_decision(candidate)
        result = v.verify_privilege_boundary(policy, candidate, receipt)
        assert result == v.PrivilegeVerdict(True, "privilege_boundary_verified")

    def test_hosted_receipt_allowed_for_fork_and_non_owner(self) -> None:
        policy = _policy()
        candidate = _candidate(actor="external-contributor", is_fork=True)
        receipt = _hosted_decision(candidate)
        result = v.verify_privilege_boundary(policy, candidate, receipt)
        assert result == v.PrivilegeVerdict(True, "privilege_boundary_verified")

    @pytest.mark.parametrize(
        "overrides",
        [
            {"ci_engine_user": "shared", "publisher_user": "shared"},
            {"ci_engine_user": "shared", "coordinator_user": "shared"},
            {"publisher_user": "shared", "coordinator_user": "shared"},
            {"ci_engine_user": ""},
            {"publisher_user": "   "},
            {"coordinator_user": ""},
        ],
    )
    def test_credential_isolation_enforced(self, overrides: dict[str, Any]) -> None:
        policy = _policy(**overrides)
        candidate = _candidate()
        receipt = _local_decision(candidate)
        result = v.verify_privilege_boundary(policy, candidate, receipt)
        assert result == v.PrivilegeVerdict(False, "credential_isolation_violation")

    @pytest.mark.parametrize(
        "field,bad_value",
        [
            ("lane_capabilities_dropped", False),
            ("lane_capabilities_dropped", None),
            ("sandbox_probe_passed", False),
            ("sandbox_probe_passed", None),
            ("staged_without_git", False),
            ("staged_without_git", None),
        ],
    )
    def test_local_lane_proofs_required(self, field: str, bad_value: Any) -> None:
        policy = _policy()
        candidate = _candidate()
        receipt = _local_decision(candidate)
        if bad_value is None:
            receipt.pop(field)
        else:
            receipt[field] = bad_value
        result = v.verify_privilege_boundary(policy, candidate, receipt)
        assert result == v.PrivilegeVerdict(False, "privileged_lane_unqualified")

    @pytest.mark.parametrize(
        "candidate_overrides",
        [
            {"is_fork": True, "actor": "repo-owner"},
            {"is_fork": False, "actor": "external-contributor"},
            {"is_fork": True, "actor": "external-contributor"},
        ],
    )
    def test_non_owner_or_fork_local_privileged_forbidden(
        self, candidate_overrides: dict[str, Any]
    ) -> None:
        policy = _policy()
        candidate = _candidate(**candidate_overrides)
        receipt = _local_decision(candidate)
        result = v.verify_privilege_boundary(policy, candidate, receipt)
        assert result == v.PrivilegeVerdict(False, "non_owner_local_privileged_forbidden")

    def test_unknown_executor_trust_rejected(self) -> None:
        policy = _policy()
        candidate = _candidate()
        receipt = _local_decision(candidate, executor_trust="self-hosted-custom")
        result = v.verify_privilege_boundary(policy, candidate, receipt)
        assert result == v.PrivilegeVerdict(False, "invalid_executor_trust")


class TestColdHostedRollback:
    @pytest.mark.parametrize("raw_toggle", ["1", "true", "TRUE", "True", "yes", "YES"])
    def test_env_rollback_toggle_immediate(self, raw_toggle: str) -> None:
        result = v.evaluate_cutover_gate(
            _policy(),
            _candidate(),
            decision=None,
            env={v.ROLLBACK_ENV_VAR: raw_toggle},
        )
        assert result == v.GateEvaluation(
            "cold_hosted_rollback",
            "cutover_disabled_by_operator",
            v.REQUIRED_CHECK_CONTEXT,
        )

    @pytest.mark.parametrize("raw_toggle", [True, "1", "true", "yes"])
    def test_policy_rollback_toggle_immediate(self, raw_toggle: Any) -> None:
        result = v.evaluate_cutover_gate(
            _policy(**{v.ROLLBACK_ENV_VAR: raw_toggle}),
            _candidate(is_fork=True, actor="external-contributor"),
            decision=None,
            env={},
        )
        assert result == v.GateEvaluation(
            "cold_hosted_rollback",
            "cutover_disabled_by_operator",
            v.REQUIRED_CHECK_CONTEXT,
        )

    def test_process_env_rollback_when_env_arg_omitted(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(v.ROLLBACK_ENV_VAR, "true")
        result = v.evaluate_cutover_gate(_policy(), _candidate(), decision=None)
        assert result == v.GateEvaluation(
            "cold_hosted_rollback",
            "cutover_disabled_by_operator",
            v.REQUIRED_CHECK_CONTEXT,
        )

    @pytest.mark.parametrize("raw_toggle", ["", "0", "false", "FALSE", "no", "NO"])
    def test_explicit_false_env_toggle_keeps_cutover_enabled(self, raw_toggle: str) -> None:
        candidate = _candidate()
        decision = _local_decision(candidate)
        result = v.evaluate_cutover_gate(
            _policy(),
            candidate,
            decision,
            env={v.ROLLBACK_ENV_VAR: raw_toggle},
        )
        assert result == v.GateEvaluation(
            "verified_dagger_decision",
            "all_obligations_verified",
            v.REQUIRED_CHECK_CONTEXT,
        )

    @pytest.mark.parametrize("bad_toggle", ["maybe", "2", "enabled", "   ", "true "])
    def test_unrecognized_env_toggle_fails_closed(self, bad_toggle: str) -> None:
        result = v.evaluate_cutover_gate(
            _policy(),
            _candidate(),
            _local_decision(),
            env={v.ROLLBACK_ENV_VAR: bad_toggle},
        )
        assert result == v.GateEvaluation("refused", "invalid_rollback_toggle")

    @pytest.mark.parametrize("bad_toggle", ["off", "2", 1, ["true"]])
    def test_unrecognized_policy_toggle_fails_closed(self, bad_toggle: Any) -> None:
        result = v.evaluate_cutover_gate(
            _policy(**{v.ROLLBACK_ENV_VAR: bad_toggle}),
            _candidate(),
            _local_decision(),
            env={},
        )
        assert result == v.GateEvaluation("refused", "invalid_rollback_toggle")


class TestRoutingAndFallback:
    @pytest.mark.parametrize(
        "candidate_overrides",
        [
            {"is_fork": True, "actor": "repo-owner"},
            {"is_fork": False, "actor": "external-contributor"},
            {"is_fork": True, "actor": "external-contributor"},
        ],
    )
    def test_fork_and_non_owner_route_to_hosted_when_no_decision(
        self, candidate_overrides: dict[str, Any]
    ) -> None:
        result = v.evaluate_cutover_gate(
            _policy(),
            _candidate(**candidate_overrides),
            decision=None,
            env={},
        )
        assert result == v.GateEvaluation(
            "hosted_dagger_fallback",
            "non_owner_requires_hosted",
        )

    @pytest.mark.parametrize(
        "candidate_overrides",
        [
            {"is_fork": True, "actor": "repo-owner"},
            {"is_fork": False, "actor": "external-contributor"},
        ],
    )
    def test_forged_local_receipt_for_fork_or_non_owner_refused(
        self, candidate_overrides: dict[str, Any]
    ) -> None:
        candidate = _candidate(**candidate_overrides)
        decision = _local_decision(candidate)
        result = v.evaluate_cutover_gate(_policy(), candidate, decision, env={})
        assert result == v.GateEvaluation(
            "refused",
            "non_owner_local_privileged_forbidden",
        )

    def test_fork_with_verified_hosted_decision_succeeds(self) -> None:
        candidate = _candidate(
            is_fork=True,
            actor="external-contributor",
            authority_binding={"kind": "ticket", "id": "ticket-42", "generation": 3},
        )
        decision = _hosted_decision(candidate)
        result = v.evaluate_cutover_gate(_policy(), candidate, decision, env={})
        assert result == v.GateEvaluation(
            "verified_dagger_decision",
            "all_obligations_verified",
        )

    def test_owner_unavailable_with_settled_ownership_falls_back(self) -> None:
        candidate = _candidate(local_ownership_settled=True)
        assert v.evaluate_cutover_gate(_policy(), candidate, decision=None, env={}) == (
            v.GateEvaluation(
                "hosted_dagger_fallback",
                "local_unavailable_ownership_settled",
            )
        )

    def test_owner_unavailable_decision_with_settled_ownership_falls_back(self) -> None:
        candidate = _candidate()
        decision = {
            "executor_trust": v.LOCAL_OWNER_EXECUTOR_TRUST,
            "local_unavailable": True,
            "local_ownership_settled": True,
        }
        assert v.evaluate_cutover_gate(_policy(), candidate, decision, env={}) == (
            v.GateEvaluation(
                "hosted_dagger_fallback",
                "local_unavailable_ownership_settled",
            )
        )

    def test_owner_unavailable_without_settled_ownership_refused(self) -> None:
        assert v.evaluate_cutover_gate(_policy(), _candidate(), decision=None, env={}) == (
            v.GateEvaluation("refused", "ownership_unsettled")
        )
        assert v.evaluate_cutover_gate(
            _policy(),
            _candidate(local_ownership_settled=False),
            decision=None,
            env={},
        ) == v.GateEvaluation("refused", "ownership_unsettled")
        assert v.evaluate_cutover_gate(
            _policy(),
            _candidate(local_ownership_settled=False),
            {"local_unavailable": True, "local_ownership_settled": True},
            env={},
        ) == v.GateEvaluation("refused", "ownership_unsettled")

    def test_failed_check_never_falls_back_to_hosted(self) -> None:
        candidate = _candidate(local_ownership_settled=True)
        failed_overall = _local_decision(
            candidate,
            status="failed",
            local_unavailable=True,
            local_ownership_settled=True,
        )
        assert v.evaluate_cutover_gate(_policy(), candidate, failed_overall, env={}) == (
            v.GateEvaluation("refused", "check_failed")
        )

        failed_obligation = _local_decision(
            candidate,
            status="passed",
            checks={"pytest": "passed", "ty": "failed", "publication": "passed"},
            local_unavailable=True,
            local_ownership_settled=True,
        )
        assert v.evaluate_cutover_gate(_policy(), candidate, failed_obligation, env={}) == (
            v.GateEvaluation("refused", "check_failed")
        )


class TestVerificationAndCoordinatorRefusals:
    def test_owner_local_verified_decision_happy_path(self) -> None:
        candidate = _candidate()
        decision = _local_decision(candidate)
        result = v.evaluate_cutover_gate(_policy(), candidate, decision, env={})
        assert result == v.GateEvaluation(
            "verified_dagger_decision",
            "all_obligations_verified",
            v.REQUIRED_CHECK_CONTEXT,
        )

    @pytest.mark.parametrize(
        "overrides",
        [
            {"producer_id": "rogue-publisher"},
            {"producer_id": "github-actions", "producer_app_id": 99999},
            {"producer_id": "github-actions", "producer_app_id": None},
            {"producer_id": "github-actions", "producer_app_id": True},
            {"producer_id": "local-ci-publisher", "producer_app_id": v.GITHUB_ACTIONS_APP_ID},
        ],
    )
    def test_untrusted_producer_refused(self, overrides: dict[str, Any]) -> None:
        candidate = _candidate()
        decision = _local_decision(candidate, **overrides)
        assert v.evaluate_cutover_gate(_policy(), candidate, decision, env={}) == (
            v.GateEvaluation("refused", "untrusted_producer")
        )

    def test_repository_and_ref_mismatches_refused(self) -> None:
        candidate = _candidate()
        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, repository="other/repo"),
            env={},
        ) == v.GateEvaluation("refused", "repository_mismatch")

        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, target_ref="refs/heads/release"),
            env={},
        ) == v.GateEvaluation("refused", "target_ref_mismatch")

    def test_commit_tree_and_ordered_parent_mismatches_refused(self) -> None:
        candidate = _candidate()
        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, predecessor_commit=_oid(99)),
            env={},
        ) == v.GateEvaluation("refused", "predecessor_mismatch")

        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, head_commit=_oid(99)),
            env={},
        ) == v.GateEvaluation("refused", "head_commit_mismatch")

        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, tested_commit=_oid(99)),
            env={},
        ) == v.GateEvaluation("refused", "tested_commit_mismatch")

        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, tested_tree=_oid(99)),
            env={},
        ) == v.GateEvaluation("refused", "tested_tree_mismatch")

        # Reversed parent order must fail closed.
        swapped = list(reversed(candidate["ordered_parents"]))
        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, ordered_parents=swapped),
            env={},
        ) == v.GateEvaluation("refused", "ordered_parents_mismatch")

    @pytest.mark.parametrize(
        "binding",
        [
            {"kind": "claim", "id": "claim-002", "generation": 2},
            {"kind": "claim", "id": "claim-001", "generation": 1},
            {"kind": "ticket", "id": "claim-001", "generation": 2},
        ],
    )
    def test_authority_binding_mismatch_refused(self, binding: dict[str, Any]) -> None:
        candidate = _candidate()
        decision = _local_decision(candidate, authority_binding=binding)
        assert v.evaluate_cutover_gate(_policy(), candidate, decision, env={}) == (
            v.GateEvaluation("refused", "authority_binding_mismatch")
        )

    @pytest.mark.parametrize("bad_attempt", [2, 0, True])
    def test_stale_attempt_refused(self, bad_attempt: Any) -> None:
        candidate = _candidate(current_attempt=1)
        decision = _local_decision(candidate, current_attempt=bad_attempt)
        assert v.evaluate_cutover_gate(_policy(), candidate, decision, env={}) == (
            v.GateEvaluation("refused", "stale_attempt")
        )

    def test_base_full_unqualified_refused(self) -> None:
        candidate = _candidate()
        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, base_full_passed=False),
            env={},
        ) == v.GateEvaluation("refused", "base_full_unqualified")

        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, base_full_commit=_oid(88)),
            env={},
        ) == v.GateEvaluation("refused", "base_full_unqualified")

    def test_credential_isolation_and_lane_refusals_in_gate(self) -> None:
        candidate = _candidate()
        assert v.evaluate_cutover_gate(
            _policy(ci_engine_user="same", coordinator_user="same"),
            candidate,
            _local_decision(candidate),
            env={},
        ) == v.GateEvaluation("refused", "credential_isolation_violation")

        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, sandbox_probe_passed=False),
            env={},
        ) == v.GateEvaluation("refused", "privileged_lane_unqualified")

    @pytest.mark.parametrize(
        "decision_overrides",
        [
            {"checks": {"pytest": "passed", "ty": "passed"}},
            {"checks": {"pytest": "passed", "ty": "pending", "publication": "passed"}},
            {"checks": {"pytest": "passed", "ty": "skipped", "publication": "passed"}},
            {"status": "pending"},
        ],
    )
    def test_missing_or_incomplete_obligations_refused(
        self, decision_overrides: dict[str, Any]
    ) -> None:
        candidate = _candidate()
        decision = _local_decision(candidate, **decision_overrides)
        assert v.evaluate_cutover_gate(_policy(), candidate, decision, env={}) == (
            v.GateEvaluation("refused", "obligation_missing")
        )

    def test_closed_schema_rejects_unknown_keys(self) -> None:
        candidate = _candidate()
        assert v.evaluate_cutover_gate(
            _policy(unexpected_key=True),
            candidate,
            _local_decision(candidate),
            env={},
        ) == v.GateEvaluation("refused", "invalid_policy")

        assert v.evaluate_cutover_gate(
            _policy(),
            _candidate(unexpected_key="x"),
            _local_decision(candidate),
            env={},
        ) == v.GateEvaluation("refused", "invalid_candidate")

        assert v.evaluate_cutover_gate(
            _policy(),
            candidate,
            _local_decision(candidate, unexpected_key="x"),
            env={},
        ) == v.GateEvaluation("refused", "invalid_decision")


class TestJsonSerializationAndDecoding:
    def test_gate_evaluation_json_roundtrip(self) -> None:
        ev = v.GateEvaluation("verified_dagger_decision", "all_obligations_verified")
        encoded = ev.to_json()
        parsed = json.loads(encoded)
        assert parsed == {
            "disposition": "verified_dagger_decision",
            "reason": "all_obligations_verified",
            "required_context": "test (3.14)",
        }
        assert v.GateEvaluation.from_json(encoded) == ev

    def test_privilege_verdict_json_roundtrip(self) -> None:
        verdict = v.PrivilegeVerdict(False, "credential_isolation_violation")
        encoded = verdict.to_json()
        assert json.loads(encoded) == {
            "ok": False,
            "reason": "credential_isolation_violation",
        }

    def test_decode_json_object_rejects_duplicate_keys_and_nonfinite(self) -> None:
        assert v.decode_json_object('{"a": 1}') == {"a": 1}
        assert v.decode_json_object(b'{"a": "ok"}') == {"a": "ok"}
        with pytest.raises(ValueError, match="duplicate_json_key"):
            v.decode_json_object('{"a": 1, "a": 2}')
        with pytest.raises(ValueError, match="nonfinite_json"):
            v.decode_json_object('{"a": NaN}')
        with pytest.raises(ValueError, match="invalid_json_object"):
            v.decode_json_object("[1, 2, 3]")
        with pytest.raises(ValueError, match="json_size_limit"):
            v.decode_json_object('{"x":"' + ("a" * v.MAX_JSON_BYTES) + '"}')

    def test_sha256_oids_and_mixed_oid_rejection(self) -> None:
        p64 = f"{1:064x}"
        h64 = f"{2:064x}"
        t64 = f"{3:064x}"
        tree64 = f"{4:064x}"
        candidate = _candidate(
            predecessor_commit=p64,
            head_commit=h64,
            tested_commit=t64,
            tested_tree=tree64,
            ordered_parents=[p64, h64],
        )
        decision = _local_decision(candidate)
        decision.pop("base_full_commit")
        assert v.evaluate_cutover_gate(_policy(), candidate, decision, env={}) == (
            v.GateEvaluation("verified_dagger_decision", "all_obligations_verified")
        )

        mixed = _candidate(predecessor_commit=p64)
        assert v.evaluate_cutover_gate(_policy(), mixed, decision, env={}) == (
            v.GateEvaluation("refused", "invalid_candidate")
        )
