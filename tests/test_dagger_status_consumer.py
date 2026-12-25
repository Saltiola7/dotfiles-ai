"""Contract, behavior, and security tests for Wave-3 Dagger CI status consumption.

Covers all six normative coordinator decision rows (A), offline #452 frozen batch
claims, independent current-base full qualification (INT-006), pre-merge native
recheck, hosted fallback qualification (INT-031), end-to-end advisory round-trip
with ``StatusPublisher.poll_once()``, and single-writer fencing/relocation
(``SingleWriterCoordinatorFence``, INT-010).
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from continuous_validation import ci_decision_records as cdr
from continuous_validation import ci_status_publisher as csp
from integration_coordinator import dagger_ci_verifier as dcv
from integration_coordinator import dagger_status_consumer as consumer


REPO = "example-org/dotfiles-ai"
OWNER_ACTOR = "owner-dev"
OTHER_ACTOR = "external-contributor"
PRODUCER_LOCAL = "github-app:dotfiles-ci"
PRODUCER_HOSTED = "github-actions/dotfiles-ai"
PRODUCER_APP_ID = 424242
STATUS_CONTEXT = "dotfiles-ci/decision"
BASE_FULL_CHECK = "dotfiles.full"


def _oid(tag: str) -> str:
    return hashlib.sha1(tag.encode("utf-8")).hexdigest()


def _sha(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


def _load_repo_ownership() -> dict[str, Any]:
    return json.loads((ROOT / ".github/validation-ownership.json").read_text(encoding="utf-8"))


def _load_repo_check_definitions() -> dict[str, dict[str, Any]]:
    spec = importlib.util.spec_from_file_location(
        "repo_cv_adapter_w3", ROOT / ".github/continuous_validation.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    described = module.describe()
    return {item["id"]: item for item in described["checks"]}


def _load_repo_toolchain_pins() -> dict[str, Any]:
    spec = importlib.util.spec_from_file_location(
        "repo_dagger_toolchain_w3", ROOT / ".github/ci/dagger/src/dotfiles_ci/toolchain.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return {
        "ubi_image": module.UBI_IMAGE,
        "ubi_index_digest": module.UBI_INDEX_DIGEST,
        "uv_image": module.UV_IMAGE,
        "uv_index_digest": module.UV_INDEX_DIGEST,
        "python": module.PYTHON,
        "worktrunk": module.WORKTRUNK,
        "node": module.NODE,
        "bun": module.BUN,
        "chezmoi": module.CHEZMOI,
        "opencode": module.OPENCODE,
        "bubblewrap": module.BUBBLEWRAP,
        "git": module.GIT,
        "partitions": module.PARTITIONS,
    }


def _policy(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": 1,
        "repository": REPO,
        "status_context": STATUS_CONTEXT,
        "required_context": dcv.REQUIRED_CHECK_CONTEXT,
        "producer_binding": {
            "kind": "github_app",
            "producer_id": PRODUCER_LOCAL,
            "app_id": PRODUCER_APP_ID,
        },
        "trusted_execution_producers": [PRODUCER_LOCAL, PRODUCER_HOSTED],
        "owner_actors": [OWNER_ACTOR],
        "ci_engine_user": "ci-executor",
        "publisher_user": "ci-publisher",
        "coordinator_user": "merge-coordinator",
        "permitted_lanes": ["local-owner-podman", "hosted-github-actions"],
        "policy_digest": _sha("coordinator-policy-v1"),
        "base_full_check_id": BASE_FULL_CHECK,
    }
    base.update(overrides)
    return base


def _make_execution(
    *,
    check_id: str,
    source_commit: str,
    base_commit: str,
    tested_tree: str,
    plan_digest: str,
    definition_digest: str | None = None,
    input_closure_digest: str | None = None,
    selection_rules_digest: str | None = None,
    toolchain_pins_digest: str | None = None,
    executor_trust: str = "local-owner-podman",
    platform: str = "linux/arm64",
    producer: str = PRODUCER_LOCAL,
    run_id: str = "run-100",
    job_id: str | None = None,
    attempt: int = 1,
    status: str = "passed",
    evidence_digest: str | None = None,
) -> cdr.ImmutableExecution:
    return cdr.ImmutableExecution(
        repository=REPO,
        source_commit=source_commit,
        base_commit=base_commit,
        tested_tree=tested_tree,
        check_id=check_id,
        input_closure_digest=input_closure_digest or _sha(f"closure:{check_id}:{tested_tree}"),
        selection_rules_digest=selection_rules_digest or _sha("selection-rules-v1"),
        definition_digest=definition_digest or _sha(f"def:{check_id}"),
        plan_digest=plan_digest,
        toolchain_pins_digest=toolchain_pins_digest or _sha("toolchain-pins-v1"),
        executor_trust=executor_trust,
        platform=platform,
        producer=producer,
        run_id=run_id,
        job_id=job_id or f"job-{check_id}",
        attempt=attempt,
        status=status,
        evidence_digest=evidence_digest
        or _sha(f"evidence:{check_id}:{source_commit}:{attempt}:{status}"),
    )


def _valid_bundle(
    *,
    authority_kind: str = "ticket",
    actor: str = OWNER_ACTOR,
    is_fork: bool = False,
    executor_trust: str = "local-owner-podman",
    platform: str = "linux/arm64",
    producer: str = PRODUCER_LOCAL,
    local_ownership_settled: bool = True,
    claim_position: int = 0,
    generation: int = 1,
    attempt: int = 1,
) -> dict[str, Any]:
    predecessor = _oid("base-main-1")
    head = _oid("feature-head-1")
    tested = _oid("tested-merge-1")
    tree = _oid("tested-tree-1")
    plan_digest = _sha("plan-v1")
    pol = _policy()
    required_checks = ("dotfiles.contracts", "dotfiles.lifecycle")

    if authority_kind == "claim":
        claim_digest = _sha("frozen-claim-checkpoint-1")
        target_ref = "refs/heads/rnd/batch/batch-001"
        authority_binding: dict[str, Any] = {
            "kind": "claim",
            "id": f"{claim_digest}:{claim_position}",
            "generation": generation,
        }
        frozen_claim: dict[str, Any] | None = {
            "claim_digest": claim_digest,
            "generation": generation,
            "position": claim_position,
            "landing_ref": target_ref,
            "base": predecessor,
            "head": head,
            "tested_oid": tested,
            "tested_tree": tree,
            "tested_parents": [predecessor, head],
        }
    else:
        target_ref = "refs/heads/main"
        authority_binding = {"kind": "ticket", "id": "PR-537", "generation": generation}
        frozen_claim = None

    base_full_exec = _make_execution(
        check_id=BASE_FULL_CHECK,
        source_commit=predecessor,
        base_commit=predecessor,
        tested_tree=_oid("base-tree-1"),
        plan_digest=plan_digest,
        executor_trust=executor_trust,
        platform=platform,
        producer=producer,
        run_id="nightly-1",
        attempt=attempt,
    )
    executions: dict[str, cdr.ImmutableExecution] = {base_full_exec.digest(): base_full_exec}
    obligations: dict[str, dict[str, str | None]] = {}
    check_contexts: dict[str, dict[str, Any]] = {}
    expected_defs: dict[str, str] = {}

    for cid in required_checks:
        rec = _make_execution(
            check_id=cid,
            source_commit=tested,
            base_commit=predecessor,
            tested_tree=tree,
            plan_digest=plan_digest,
            executor_trust=executor_trust,
            platform=platform,
            producer=producer,
            attempt=attempt,
        )
        executions[rec.digest()] = rec
        obligations[cid] = {
            "execution_digest": rec.digest(),
            "equivalence_proof_digest": None,
        }
        expected_defs[cid] = rec.definition_digest
        check_contexts[cid] = {
            "check_id": cid,
            "candidate_tree": tree,
            "candidate_base": predecessor,
            "input_closure_digest": rec.input_closure_digest,
            "relevant_base_digest": _sha(f"relbase:{cid}:{predecessor}"),
            "selection_rules_digest": rec.selection_rules_digest,
            "definition_digest": rec.definition_digest,
            "plan_digest": plan_digest,
            "toolchain_pins_digest": rec.toolchain_pins_digest,
            "platform": platform,
            "repository": REPO,
        }

    decision = cdr.FreshDecision(
        repository=REPO,
        target_ref=target_ref,
        predecessor_commit=predecessor,
        head_commit=head,
        tested_commit=tested,
        tested_tree=tree,
        ordered_parents=(predecessor, head),
        authority_binding=authority_binding,
        policy_digest=pol["policy_digest"],
        plan_digest=plan_digest,
        base_full_execution_digest=base_full_exec.digest(),
        required_checks=required_checks,
        obligations=obligations,
    )
    decision_digest = decision.digest()

    status = csp.CommitStatusRecord(
        context=STATUS_CONTEXT,
        state="success",
        producer_id=PRODUCER_LOCAL,
        app_id=PRODUCER_APP_ID,
        decision_digest=decision_digest,
        description=csp.format_status_description("verified", decision_digest=decision_digest),
    )

    candidate: dict[str, Any] = {
        "repository": REPO,
        "target_ref": target_ref,
        "actor": actor,
        "is_fork": is_fork,
        "predecessor_commit": predecessor,
        "head_commit": head,
        "tested_commit": tested,
        "tested_tree": tree,
        "ordered_parents": [predecessor, head],
        "authority_binding": dict(authority_binding),
        "policy_digest": pol["policy_digest"],
        "plan_digest": plan_digest,
        "required_checks": list(required_checks),
        "current_attempt": attempt,
        "check_contexts": check_contexts,
        "expected_definition_digests": expected_defs,
        "local_ownership_settled": local_ownership_settled,
    }
    if frozen_claim is not None:
        candidate["frozen_claim"] = frozen_claim

    return {
        "policy": pol,
        "candidate": candidate,
        "commit_statuses": [status],
        "decisions_by_digest": {decision_digest: decision},
        "executions_by_digest": executions,
        "proofs_by_digest": {},
        "decision": decision,
        "decision_digest": decision_digest,
        "base_full_exec": base_full_exec,
        "lane_proof": {
            "lane_capabilities_dropped": True,
            "sandbox_probe_passed": True,
            "staged_without_git": True,
        },
    }


# ---------------------------------------------------------------------------
# Row 1: Current candidate verification & forge status authenticity
# ---------------------------------------------------------------------------


def test_row1_accepts_verified_current_candidate() -> None:
    b = _valid_bundle()
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
        proofs_by_digest=b["proofs_by_digest"],
        lane_proof=b["lane_proof"],
    )
    assert verdict.ok is True
    assert verdict.disposition == "accepted"
    assert verdict.reason == "verified_current_candidate"
    assert verdict.decision_digest == b["decision_digest"]
    assert verdict.base_full_execution_digest == b["base_full_exec"].digest()
    assert set(verdict.verified_obligations.keys()) == {"dotfiles.contracts", "dotfiles.lifecycle"}
    assert verdict.used_hosted_fallback is False


def test_row1_rejects_bare_success_status_without_decision_marker() -> None:
    b = _valid_bundle()
    bare_status = csp.CommitStatusRecord(
        context=STATUS_CONTEXT,
        state="success",
        producer_id=PRODUCER_LOCAL,
        app_id=PRODUCER_APP_ID,
        decision_digest=None,
        description="all green checks passed",
    )
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=[bare_status],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert verdict.ok is False
    assert verdict.disposition == "rejected"
    assert verdict.reason == "bare_status_untrusted"


def test_row1_holds_missing_forge_status() -> None:
    b = _valid_bundle()
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=[],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert verdict.ok is False
    assert verdict.disposition == "held"
    assert verdict.reason == "missing_forge_status"


def test_row1_rejects_wrong_producer_id_or_app_id() -> None:
    b = _valid_bundle()
    wrong_prod = csp.CommitStatusRecord(
        context=STATUS_CONTEXT,
        state="success",
        producer_id="github-app:impostor-bot",
        app_id=PRODUCER_APP_ID,
        decision_digest=b["decision_digest"],
        description=csp.format_status_description("ok", decision_digest=b["decision_digest"]),
    )
    v1 = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=[wrong_prod],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert v1.ok is False
    assert v1.disposition == "rejected"
    assert v1.reason == "wrong_producer"

    wrong_app = csp.CommitStatusRecord(
        context=STATUS_CONTEXT,
        state="success",
        producer_id=PRODUCER_LOCAL,
        app_id=999999,
        decision_digest=b["decision_digest"],
        description=csp.format_status_description("ok", decision_digest=b["decision_digest"]),
    )
    v2 = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=[wrong_app],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert v2.ok is False
    assert v2.disposition == "rejected"
    assert v2.reason == "wrong_producer"


def test_row1_rejects_tampered_decision_digest_mismatch() -> None:
    b = _valid_bundle()
    tampered = b["decision"].to_dict()
    tampered["policy_digest"] = _sha("tampered-policy")
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest={b["decision_digest"]: tampered},
        executions_by_digest=b["executions_by_digest"],
    )
    assert verdict.ok is False
    assert verdict.disposition == "rejected"
    assert verdict.reason == "decision_digest_mismatch"


# ---------------------------------------------------------------------------
# Row 2: Offline #452 frozen batch claim binding & pinned Git object
# ---------------------------------------------------------------------------


def test_row2_accepts_valid_offline_frozen_claim_and_continuity() -> None:
    b = _valid_bundle(authority_kind="claim", claim_position=1, generation=3)
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
        lane_proof=b["lane_proof"],
        claim_qualification={
            "claim_digest": b["candidate"]["frozen_claim"]["claim_digest"],
            "generation": 3,
            "position": 1,
            "landing_ref": b["candidate"]["target_ref"],
            "base": b["candidate"]["predecessor_commit"],
            "head": b["candidate"]["head_commit"],
            "tested_oid": b["candidate"]["tested_commit"],
            "tested_parents": list(b["candidate"]["ordered_parents"]),
        },
    )
    assert verdict.ok is True
    assert verdict.disposition == "accepted"

    # Identical pinned object survives poll/restart continuity check.
    continuity = consumer.verify_pinned_claim_continuity(
        b["candidate"]["frozen_claim"], copy.deepcopy(b["candidate"]["frozen_claim"])
    )
    assert continuity.ok is True

    # Shifted object OID with same tree/parents across polls is refused!
    shifted = copy.deepcopy(b["candidate"]["frozen_claim"])
    shifted["tested_oid"] = _oid("regenerated-merge-object-Y")
    bad_continuity = consumer.verify_pinned_claim_continuity(
        b["candidate"]["frozen_claim"], shifted
    )
    assert bad_continuity.ok is False
    assert bad_continuity.reason == "tested_object_mismatch"


def test_row2_refuses_matching_tree_on_different_tested_object() -> None:
    b = _valid_bundle(authority_kind="claim", claim_position=0, generation=2)
    # Coordinator expects pinned object X, but status/decision was issued on object Y
    # with the exact same tested_tree and ordered_parents!
    pinned_x = _oid("pinned-object-X")
    b["candidate"]["tested_commit"] = pinned_x
    b["candidate"]["frozen_claim"]["tested_oid"] = pinned_x

    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
        status_commit=b["decision"].tested_commit,
    )
    assert verdict.ok is False
    assert verdict.disposition == "rejected"
    assert verdict.reason == "tested_object_mismatch"


def test_row2_refuses_pr_status_or_wrong_claim_fields() -> None:
    # A PR status targeting refs/heads/main grants zero credit to an offline frozen claim.
    b = _valid_bundle(authority_kind="claim", claim_position=0, generation=2)
    b["candidate"]["frozen_claim"]["landing_ref"] = "refs/heads/rnd/batch/other-batch"
    v_ref = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert v_ref.ok is False
    assert v_ref.reason == "claim_binding_mismatch"

    # Wrong position in claim qualification
    b2 = _valid_bundle(authority_kind="claim", claim_position=0, generation=2)
    v_pos = consumer.verify_candidate_status_consumption(
        policy=b2["policy"],
        candidate=b2["candidate"],
        commit_statuses=b2["commit_statuses"],
        decisions_by_digest=b2["decisions_by_digest"],
        executions_by_digest=b2["executions_by_digest"],
        claim_qualification={
            "claim_digest": b2["candidate"]["frozen_claim"]["claim_digest"],
            "generation": 2,
            "position": 1,
            "landing_ref": b2["candidate"]["target_ref"],
            "base": b2["candidate"]["predecessor_commit"],
            "head": b2["candidate"]["head_commit"],
            "tested_oid": b2["candidate"]["tested_commit"],
            "tested_parents": list(b2["candidate"]["ordered_parents"]),
        },
    )
    assert v_pos.ok is False
    assert v_pos.reason == "claim_binding_mismatch"

    # PR head status cannot qualify a frozen claim even with allow_head_status_for_pr=True
    b3 = _valid_bundle(authority_kind="claim", claim_position=0, generation=2)
    v_pr_head = consumer.verify_candidate_status_consumption(
        policy=b3["policy"],
        candidate=b3["candidate"],
        commit_statuses=b3["commit_statuses"],
        decisions_by_digest=b3["decisions_by_digest"],
        executions_by_digest=b3["executions_by_digest"],
        status_commit=b3["candidate"]["head_commit"],
        allow_head_status_for_pr=True,
    )
    assert v_pr_head.ok is False
    assert v_pr_head.reason == "tested_object_mismatch"


def test_row2_refuses_wrong_ordered_parents() -> None:
    b = _valid_bundle(authority_kind="claim")
    # Reversed parents [head, predecessor]
    b["candidate"]["ordered_parents"] = [
        b["candidate"]["head_commit"],
        b["candidate"]["predecessor_commit"],
    ]
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert verdict.ok is False
    assert verdict.disposition == "rejected"
    assert verdict.reason == "parent_mismatch"


# ---------------------------------------------------------------------------
# Row 3: Complete evidence, attempts, proofs & independent base full health
# ---------------------------------------------------------------------------


def test_row3_rejects_missing_extra_and_duplicate_obligations() -> None:
    # Missing required check
    b = _valid_bundle()
    b["candidate"]["required_checks"].append("dotfiles.extra_required")
    v_missing = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert v_missing.ok is False
    assert v_missing.reason == "obligation_missing"

    # Extra check in decision not in coordinator plan
    b2 = _valid_bundle()
    b2["candidate"]["required_checks"] = ["dotfiles.contracts"]
    v_extra = consumer.verify_candidate_status_consumption(
        policy=b2["policy"],
        candidate=b2["candidate"],
        commit_statuses=b2["commit_statuses"],
        decisions_by_digest=b2["decisions_by_digest"],
        executions_by_digest=b2["executions_by_digest"],
    )
    assert v_extra.ok is False
    assert v_extra.reason == "obligation_extra"

    # Duplicate check in required plan
    b3 = _valid_bundle()
    b3["candidate"]["required_checks"] = ["dotfiles.contracts", "dotfiles.contracts"]
    v_dup = consumer.verify_candidate_status_consumption(
        policy=b3["policy"],
        candidate=b3["candidate"],
        commit_statuses=b3["commit_statuses"],
        decisions_by_digest=b3["decisions_by_digest"],
        executions_by_digest=b3["executions_by_digest"],
    )
    assert v_dup.ok is False
    assert v_dup.reason == "obligation_duplicate"


def test_row3_rejects_stale_attempt() -> None:
    b = _valid_bundle(attempt=1)
    # Candidate moved to attempt 2, decision still cites attempt 1
    b["candidate"]["current_attempt"] = 2
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert verdict.ok is False
    assert verdict.disposition == "rejected"
    assert verdict.reason == "stale_attempt"


def test_row3_holds_red_base_nightly_until_superseded_by_newer_passing_full() -> None:
    b = _valid_bundle(attempt=1)
    predecessor = b["candidate"]["predecessor_commit"]
    plan_digest = b["candidate"]["plan_digest"]

    # Newer nightly full run on the SAME predecessor_commit FAILED!
    red_nightly = _make_execution(
        check_id=BASE_FULL_CHECK,
        source_commit=predecessor,
        base_commit=predecessor,
        tested_tree=_oid("base-tree-1"),
        plan_digest=plan_digest,
        run_id="nightly-2",
        attempt=2,
        status="failed",
    )
    execs_with_red = dict(b["executions_by_digest"])
    execs_with_red[red_nightly.digest()] = red_nightly

    verdict_red = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=execs_with_red,
        base_full_history=[b["base_full_exec"], red_nightly],
        lane_proof=b["lane_proof"],
    )
    assert verdict_red.ok is False
    assert verdict_red.disposition == "held"
    assert verdict_red.reason == "red_base_nightly"

    # Now a newer passing full run supersedes the red nightly on predecessor_commit.
    green_superseding = _make_execution(
        check_id=BASE_FULL_CHECK,
        source_commit=predecessor,
        base_commit=predecessor,
        tested_tree=_oid("base-tree-1"),
        plan_digest=plan_digest,
        run_id="nightly-3",
        attempt=3,
        status="passed",
    )
    execs_with_recovery = dict(execs_with_red)
    execs_with_recovery[green_superseding.digest()] = green_superseding

    # Rebuild FreshDecision referencing the superseding passing base_full_exec.
    dec_dict = b["decision"].to_dict()
    dec_dict["base_full_execution_digest"] = green_superseding.digest()
    fresh_dec = cdr.FreshDecision.from_dict(dec_dict)
    fresh_digest = fresh_dec.digest()
    fresh_status = csp.CommitStatusRecord(
        context=STATUS_CONTEXT,
        state="success",
        producer_id=PRODUCER_LOCAL,
        app_id=PRODUCER_APP_ID,
        decision_digest=fresh_digest,
        description=csp.format_status_description("recovered", decision_digest=fresh_digest),
    )

    verdict_green = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=[fresh_status],
        decisions_by_digest={fresh_digest: fresh_dec},
        executions_by_digest=execs_with_recovery,
        base_full_history=[b["base_full_exec"], red_nightly, green_superseding],
        lane_proof=b["lane_proof"],
    )
    assert verdict_green.ok is True
    assert verdict_green.disposition == "accepted"
    assert verdict_green.base_full_execution_digest == green_superseding.digest()


def test_row3_holds_missing_base_full_qualification() -> None:
    b = _valid_bundle()
    # Remove base_full_exec from executions store
    execs_missing_base = {
        k: v for k, v in b["executions_by_digest"].items() if k != b["base_full_exec"].digest()
    }
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=execs_missing_base,
    )
    assert verdict.ok is False
    assert verdict.disposition == "held"
    assert verdict.reason == "base_full_unqualified"


# ---------------------------------------------------------------------------
# Row 4: Invalidation on candidate movement (same head, moved base/ref/gen/plan)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "mutation",
    ["predecessor_commit", "target_ref", "generation", "plan_digest"],
)
def test_row4_invalidates_stale_decision_when_candidate_moves_at_same_head(
    mutation: str,
) -> None:
    b = _valid_bundle()
    cand = copy.deepcopy(b["candidate"])
    if mutation == "predecessor_commit":
        new_base = _oid("moved-base-2")
        cand["predecessor_commit"] = new_base
        cand["ordered_parents"] = [new_base, cand["head_commit"]]
    elif mutation == "target_ref":
        cand["target_ref"] = "refs/heads/release-2"
    elif mutation == "generation":
        cand["authority_binding"]["generation"] = 2
    elif mutation == "plan_digest":
        cand["plan_digest"] = _sha("updated-plan-v2")

    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=cand,
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
        prior_decision_digest=b["decision_digest"],
    )
    assert verdict.ok is False
    assert verdict.disposition == "held"
    assert verdict.reason == "stale_candidate_decision"


# ---------------------------------------------------------------------------
# Row 5: Privilege boundary, OS isolation, and pre-merge native recheck
# ---------------------------------------------------------------------------


def test_row5_rejects_os_identity_collision_and_unqualified_local_lane() -> None:
    b = _valid_bundle()
    bad_policy = dict(b["policy"], publisher_user="merge-coordinator")
    v_iso = consumer.verify_candidate_status_consumption(
        policy=bad_policy,
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert v_iso.ok is False
    assert v_iso.disposition == "rejected"
    assert v_iso.reason == "credential_isolation_violation"

    # Non-owner / fork cannot use local-owner-podman receipts
    b_fork = _valid_bundle(actor=OTHER_ACTOR, is_fork=True, executor_trust="local-owner-podman")
    v_fork = consumer.verify_candidate_status_consumption(
        policy=b_fork["policy"],
        candidate=b_fork["candidate"],
        commit_statuses=b_fork["commit_statuses"],
        decisions_by_digest=b_fork["decisions_by_digest"],
        executions_by_digest=b_fork["executions_by_digest"],
        lane_proof=b_fork["lane_proof"],
    )
    assert v_fork.ok is False
    assert v_fork.disposition == "rejected"
    assert v_fork.reason == "non_owner_local_privileged_forbidden"

    # Missing sandbox probe on local lane
    v_lane = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
        lane_proof={
            "lane_capabilities_dropped": True,
            "sandbox_probe_passed": False,
            "staged_without_git": True,
        },
    )
    assert v_lane.ok is False
    assert v_lane.disposition == "rejected"
    assert v_lane.reason == "privileged_lane_unqualified"


def test_row5_pre_merge_recheck_guards_base_head_protections_and_reservation() -> None:
    predecessor = _oid("base-main-1")
    head = _oid("feature-head-1")
    snapshot = {
        "predecessor_commit": predecessor,
        "head_commit": head,
        "target_ref": "refs/heads/main",
        "decision_digest": _sha("dec-1"),
        "reservation_id": "res-001",
        "writer_generation": 4,
    }
    live_ok = {
        "live_base": predecessor,
        "live_head": head,
        "live_target_ref": "refs/heads/main",
        "native_protections_valid": True,
        "active_reservation_matches": True,
        "live_decision_digest": snapshot["decision_digest"],
        "live_reservation_id": "res-001",
        "live_writer_generation": 4,
    }
    ok_res = consumer.pre_merge_recheck(snapshot, live_ok)
    assert ok_res.ok is True
    assert ok_res.disposition == "proceed"
    assert ok_res.reason == "pre_merge_recheck_passed"

    # Concurrent base move right before merge
    moved_base = dict(live_ok, live_base=_oid("base-main-2"))
    r_base = consumer.pre_merge_recheck(snapshot, moved_base)
    assert r_base.ok is False
    assert r_base.disposition == "hold"
    assert r_base.reason == "base_moved_before_merge"

    # Concurrent head move right before merge
    moved_head = dict(live_ok, live_head=_oid("feature-head-2"))
    r_head = consumer.pre_merge_recheck(snapshot, moved_head)
    assert r_head.ok is False
    assert r_head.reason == "head_moved_before_merge"

    # Native protections drifted
    bad_prot = dict(live_ok, native_protections_valid=False)
    r_prot = consumer.pre_merge_recheck(snapshot, bad_prot)
    assert r_prot.ok is False
    assert r_prot.reason == "native_protections_invalid"

    # Merge reservation mismatch
    bad_res = dict(live_ok, active_reservation_matches=False)
    r_res = consumer.pre_merge_recheck(snapshot, bad_res)
    assert r_res.ok is False
    assert r_res.reason == "reservation_mismatch"

    # Stale writer generation at merge time
    stale_gen = dict(live_ok, live_writer_generation=5)
    r_gen = consumer.pre_merge_recheck(snapshot, stale_gen)
    assert r_gen.ok is False
    assert r_gen.reason == "fenced_stale_writer"


# ---------------------------------------------------------------------------
# Row 6: Hosted fallback qualification & anti-verdict-shopping (INT-031)
# ---------------------------------------------------------------------------


def test_row6_accepts_settled_hosted_fallback_and_blocks_unsettled_ownership() -> None:
    # Owner PR with settled local ownership falling back to hosted Dagger
    b_settled = _valid_bundle(
        actor=OWNER_ACTOR,
        is_fork=False,
        executor_trust="hosted-github-actions",
        platform="linux/amd64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=True,
    )
    v_ok = consumer.verify_candidate_status_consumption(
        policy=b_settled["policy"],
        candidate=b_settled["candidate"],
        commit_statuses=b_settled["commit_statuses"],
        decisions_by_digest=b_settled["decisions_by_digest"],
        executions_by_digest=b_settled["executions_by_digest"],
    )
    assert v_ok.ok is True
    assert v_ok.disposition == "accepted"
    assert v_ok.used_hosted_fallback is True

    # Unknown / unsettled local ownership MUST hold merging
    b_unsettled = _valid_bundle(
        actor=OWNER_ACTOR,
        is_fork=False,
        executor_trust="hosted-github-actions",
        platform="linux/amd64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=False,
    )
    v_hold = consumer.verify_candidate_status_consumption(
        policy=b_unsettled["policy"],
        candidate=b_unsettled["candidate"],
        commit_statuses=b_unsettled["commit_statuses"],
        decisions_by_digest=b_unsettled["decisions_by_digest"],
        executions_by_digest=b_unsettled["executions_by_digest"],
    )
    assert v_hold.ok is False
    assert v_hold.disposition == "held"
    assert v_hold.reason == "ownership_unsettled"


def test_row6_blocks_verdict_shopping_when_local_check_failed() -> None:
    b = _valid_bundle(
        actor=OWNER_ACTOR,
        is_fork=False,
        executor_trust="hosted-github-actions",
        platform="linux/amd64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=True,
    )
    # A prior local execution for the exact same candidate & check FAILED!
    failed_local = _make_execution(
        check_id="dotfiles.contracts",
        source_commit=b["candidate"]["tested_commit"],
        base_commit=b["candidate"]["predecessor_commit"],
        tested_tree=b["candidate"]["tested_tree"],
        plan_digest=b["candidate"]["plan_digest"],
        executor_trust="local-owner-podman",
        platform="linux/arm64",
        producer=PRODUCER_LOCAL,
        run_id="local-fail-run",
        attempt=1,
        status="failed",
    )
    execs = dict(b["executions_by_digest"])
    execs[failed_local.digest()] = failed_local

    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=execs,
    )
    assert verdict.ok is False
    assert verdict.disposition == "rejected"
    assert verdict.reason == "check_failed"


def test_row6_accepts_fork_pr_on_hosted_fallback() -> None:
    b = _valid_bundle(
        actor=OTHER_ACTOR,
        is_fork=True,
        executor_trust="hosted-github-actions",
        platform="linux/amd64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=True,
    )
    verdict = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert verdict.ok is True
    assert verdict.disposition == "accepted"
    assert verdict.used_hosted_fallback is True


# ---------------------------------------------------------------------------
# End-to-End Advisory Round-Trip: StatusPublisher -> ForgeTransport -> Consumer
# ---------------------------------------------------------------------------


def _base_files_v1() -> dict[str, str]:
    return {
        "pyproject.toml": _sha("pyproject-v1"),
        "uv.lock": _sha("uv-lock-v1"),
        "tests/conftest.py": _sha("conftest-v1"),
        "docs/specs/continuous_validation/README.md": _sha("docs-readme-v1"),
        "private_dot_config/dotfiles-ai/codex-managed/config.toml": _sha("codex-cfg-v1"),
        "tests/test_codex_control_plane.py": _sha("codex-test-v1"),
        "private_dot_config/dotfiles-ai/continuous_validation/runner.py": _sha("runner-v1"),
        ".github/continuous_validation.py": _sha("adapter-v1"),
        "tests/test_dotfiles_validation_adapter.py": _sha("adapter-test-v1"),
        "tests/test_ci_executor_bootstrap.py": _sha("docs-check-test-v1"),
    }


def test_advisory_round_trip_direct_and_cross_base_equivalence_proof(tmp_path: Path) -> None:
    ownership = _load_repo_ownership()
    check_defs = _load_repo_check_definitions()
    pins = _load_repo_toolchain_pins()

    pub_config = csp.CIIdentityConfig.from_dict(
        {
            "schema_version": 1,
            "repository": REPO,
            "forge": "github",
            "api_base_url": "https://api.github.com",
            "owner_actors": [OWNER_ACTOR],
            "permitted_lanes": ["local-owner-podman", "hosted-github-actions"],
            "producer_binding": {
                "kind": "github_app",
                "producer_id": PRODUCER_LOCAL,
                "app_id": PRODUCER_APP_ID,
            },
            "status_context": STATUS_CONTEXT,
            "base_full_check_id": BASE_FULL_CHECK,
            "trusted_execution_producers": [PRODUCER_LOCAL, PRODUCER_HOSTED],
        }
    )
    journal = csp.PublisherJournal.load(tmp_path / "publisher-journal.json")
    transport = csp.InMemoryForgeTransport(producer_id=PRODUCER_LOCAL, app_id=PRODUCER_APP_ID)
    publisher = csp.StatusPublisher(
        config=pub_config,
        journal=journal,
        transport=transport,
        ownership_table=ownership,
        check_definitions=check_defs,
        toolchain_pins=pins,
    )
    coord_policy = _policy(policy_digest=pub_config.effective_policy_digest())

    # 1) Direct execution on approved draft PR at base_1
    base_1 = _oid("main-base-1")
    head_1 = _oid("draft-pr-head-1")
    tested_1 = _oid("draft-pr-merge-1")
    tree_1 = _oid("draft-pr-tree-1")
    base_files_1 = _base_files_v1()
    snap_files_1 = dict(base_files_1)
    snap_files_1["private_dot_config/dotfiles-ai/codex-managed/config.toml"] = _sha("codex-cfg-pr")

    closure_1 = csp.compute_check_closure(snap_files_1, base_files_1, ownership, check_defs, pins)
    req_checks_1, _ = csp.select_required_checks(
        ["private_dot_config/dotfiles-ai/codex-managed/config.toml"], ownership, check_defs
    )
    assert req_checks_1

    # Record passing base_full on base_1 + passing required checks on tested_1
    base_full_1 = _make_execution(
        check_id=BASE_FULL_CHECK,
        source_commit=base_1,
        base_commit=base_1,
        tested_tree=_oid("base-tree-1"),
        plan_digest=closure_1.plan_digest,
        definition_digest=closure_1.checks[BASE_FULL_CHECK].definition_digest,
        input_closure_digest=closure_1.checks[BASE_FULL_CHECK].input_closure_digest,
        selection_rules_digest=closure_1.selection_rules_digest,
        toolchain_pins_digest=closure_1.toolchain_pins_digest,
        run_id="base-1-nightly",
    )
    journal.record_execution(base_full_1)
    for cid in req_checks_1:
        cl = closure_1.checks[cid]
        journal.record_execution(
            _make_execution(
                check_id=cid,
                source_commit=tested_1,
                base_commit=base_1,
                tested_tree=tree_1,
                plan_digest=cl.plan_digest,
                definition_digest=cl.definition_digest,
                input_closure_digest=cl.input_closure_digest,
                selection_rules_digest=cl.selection_rules_digest,
                toolchain_pins_digest=cl.toolchain_pins_digest,
                run_id="local-pr-1",
            )
        )

    pr_v1 = csp.PullRequestCandidate(
        number=540,
        actor=OWNER_ACTOR,
        is_fork=False,
        target_ref="refs/heads/main",
        base_commit=base_1,
        head_commit=head_1,
        tested_commit=tested_1,
        tested_tree=tree_1,
        ordered_parents=(base_1, head_1),
        authority_binding={"kind": "ticket", "id": "PR-540", "generation": 1},
        attempt=1,
        snapshot_files=snap_files_1,
        base_files=base_files_1,
    )
    transport.set_open_pulls(REPO, [pr_v1])

    rt_direct = consumer.run_advisory_round_trip(
        publisher=publisher,
        policy=coord_policy,
        pr_candidate=pr_v1,
        ownership_table=ownership,
        check_definitions=check_defs,
        toolchain_pins=pins,
        lane_proof={
            "lane_capabilities_dropped": True,
            "sandbox_probe_passed": True,
            "staged_without_git": True,
        },
        live_forge_view={
            "live_base": base_1,
            "live_head": head_1,
            "native_protections_valid": True,
            "active_reservation_matches": True,
        },
    )
    assert rt_direct["verdict"].ok is True
    assert rt_direct["verdict"].disposition == "accepted"
    assert rt_direct["pre_merge"] is not None and rt_direct["pre_merge"].ok is True
    for entry in rt_direct["verdict"].verified_obligations.values():
        assert entry["mode"] == "direct"

    # 2) Base moves with an UNRELATED docs change -> #453 EquivalenceProof reuse!
    base_2 = _oid("main-base-2")
    tested_2 = _oid("draft-pr-merge-2")
    tree_2 = _oid("draft-pr-tree-2")
    base_files_2 = dict(base_files_1)
    base_files_2["docs/specs/continuous_validation/README.md"] = _sha("docs-readme-v2-unrelated")
    snap_files_2 = dict(base_files_2)
    snap_files_2["private_dot_config/dotfiles-ai/codex-managed/config.toml"] = _sha("codex-cfg-pr")

    closure_2 = csp.compute_check_closure(snap_files_2, base_files_2, ownership, check_defs, pins)
    # Qualify base_2 with passing full run (NO new executions for PR checks!)
    base_full_2 = _make_execution(
        check_id=BASE_FULL_CHECK,
        source_commit=base_2,
        base_commit=base_2,
        tested_tree=_oid("base-tree-2"),
        plan_digest=closure_2.plan_digest,
        definition_digest=closure_2.checks[BASE_FULL_CHECK].definition_digest,
        input_closure_digest=closure_2.checks[BASE_FULL_CHECK].input_closure_digest,
        selection_rules_digest=closure_2.selection_rules_digest,
        toolchain_pins_digest=closure_2.toolchain_pins_digest,
        run_id="base-2-nightly",
    )
    journal.record_execution(base_full_2)

    pr_v2 = csp.PullRequestCandidate(
        number=540,
        actor=OWNER_ACTOR,
        is_fork=False,
        target_ref="refs/heads/main",
        base_commit=base_2,
        head_commit=head_1,
        tested_commit=tested_2,
        tested_tree=tree_2,
        ordered_parents=(base_2, head_1),
        authority_binding={"kind": "ticket", "id": "PR-540", "generation": 2},
        attempt=1,
        snapshot_files=snap_files_2,
        base_files=base_files_2,
    )
    transport.set_open_pulls(REPO, [pr_v2])

    rt_reused = consumer.run_advisory_round_trip(
        publisher=publisher,
        policy=coord_policy,
        pr_candidate=pr_v2,
        ownership_table=ownership,
        check_definitions=check_defs,
        toolchain_pins=pins,
        lane_proof={
            "lane_capabilities_dropped": True,
            "sandbox_probe_passed": True,
            "staged_without_git": True,
        },
        live_forge_view={
            "live_base": base_2,
            "live_head": head_1,
            "native_protections_valid": True,
            "active_reservation_matches": True,
        },
    )
    assert rt_reused["verdict"].ok is True
    assert rt_reused["verdict"].disposition == "accepted"
    assert rt_reused["verdict"].decision_digest != rt_direct["verdict"].decision_digest
    assert any(
        entry["mode"] == "equivalence_proof"
        for entry in rt_reused["verdict"].verified_obligations.values()
    )


# ---------------------------------------------------------------------------
# Part 2: SingleWriterCoordinatorFence — Relocation, Fencing & Swarm View
# ---------------------------------------------------------------------------


def _make_fence(**overrides: Any) -> consumer.SingleWriterCoordinatorFence:
    kwargs: dict[str, Any] = {
        "repository": REPO,
        "target_ref": "refs/heads/main",
        "ledger_id": "ledger-dotfiles-main",
        "ledger_root_oid": _oid("ledger-root-1"),
        "coordinator_user": "merge-coordinator",
        "publisher_user": "ci-publisher",
        "ci_engine_user": "ci-executor",
        "writer_id": "hosted-actions-writer",
        "enrolled": True,
        "writer_generation": 1,
        "fifo_queue": ("T-101", "T-102"),
        "leases": {"T-101": "lease-101"},
        "operation_receipts": {"op-1": {"status": "merged", "oid": _oid("merged-1")}},
        "active_work": {"T-101"},
        "pending_writes": {"write-1"},
    }
    kwargs.update(overrides)
    return consumer.SingleWriterCoordinatorFence(**kwargs)


def test_single_writer_enforces_distinct_os_identities_and_swarm_readonly_view() -> None:
    with pytest.raises(ValueError, match="credential_isolation_violation"):
        _make_fence(publisher_user="merge-coordinator")

    fence = _make_fence()
    assert fence.actor_capabilities("merge-coordinator") == {
        "can_enqueue": True,
        "can_publish_status": False,
        "can_merge": True,
    }
    assert fence.actor_capabilities("ci-publisher") == {
        "can_enqueue": False,
        "can_publish_status": True,
        "can_merge": False,
    }
    assert fence.actor_capabilities("ci-executor") == {
        "can_enqueue": False,
        "can_publish_status": False,
        "can_merge": False,
    }
    assert fence.actor_capabilities("swarm-observer") == {
        "can_enqueue": False,
        "can_publish_status": False,
        "can_merge": False,
    }

    swarm_view = consumer.project_swarm_view(fence, age_seconds=42)
    assert swarm_view.status == "active"
    assert swarm_view.scope == f"{REPO}:refs/heads/main"
    assert swarm_view.age_seconds == 42
    assert swarm_view.can_enqueue is False
    assert swarm_view.can_publish_status is False
    assert swarm_view.can_merge is False
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(swarm_view, "can_merge", True)

    # Non-coordinator OS identities cannot reserve merge slots.
    r_pub = fence.reserve_slot(
        handle="T-200",
        writer_id="hosted-actions-writer",
        writer_generation=1,
        os_user="ci-publisher",
    )
    assert r_pub.ok is False
    assert r_pub.reason == "credential_isolation_violation"

    # Unenrolled coordinator starts held_uncertain and refuses reservations.
    unenrolled = _make_fence(enrolled=False)
    assert unenrolled.state == "held_uncertain"
    assert unenrolled.accepting_reservations is False
    assert unenrolled.reserve_slot(
        handle="T-201",
        writer_id="hosted-actions-writer",
        writer_generation=1,
        os_user="merge-coordinator",
    ).reason == "coordinator_not_enrolled"


def test_single_writer_relocation_fencing_stale_callback_and_symmetric_reverse_recovery() -> None:
    fence = _make_fence()

    # 1. Begin relocation: pauses reservations while preserving FIFO, ledger, gen, leases, receipts.
    r_begin = fence.begin_relocation(target_writer_id="workstation-coordinator")
    assert r_begin.ok is True
    assert r_begin.state == "draining"
    assert r_begin.accepting_reservations is False
    assert fence.fifo_queue == ("T-101", "T-102")
    assert fence.writer_generation == 1
    assert fence.leases == {"T-101": "lease-101"}
    assert "op-1" in fence.operation_receipts

    # New reservations are blocked during draining.
    r_new = fence.reserve_slot(
        handle="T-103",
        writer_id="hosted-actions-writer",
        writer_generation=1,
        os_user="merge-coordinator",
    )
    assert r_new.ok is False
    assert r_new.reason == "reservations_paused"

    # 2. complete_drain refuses while active_work or pending_writes remain unsettled.
    r_drain_active = fence.complete_drain()
    assert r_drain_active.ok is False
    assert r_drain_active.reason == "active_work_unsettled"

    fence.settle_work("T-101")
    r_drain_writes = fence.complete_drain()
    assert r_drain_writes.ok is False
    assert r_drain_writes.reason == "pending_writes_unreconciled"

    fence.reconcile_pending_write("write-1", receipt={"status": "committed"})
    r_drain_ok = fence.complete_drain()
    assert r_drain_ok.ok is True
    assert r_drain_ok.state == "draining"

    # 3. fence_old_writer increments writer_generation and records fence_token.
    r_fence = fence.fence_old_writer()
    assert r_fence.ok is True
    assert r_fence.state == "fenced"
    assert r_fence.writer_generation == 2
    assert r_fence.fence_token is not None

    # Delayed callback or hosted trigger carrying old generation 1 is rejected!
    r_stale_cb = fence.validate_callback(
        writer_id="hosted-actions-writer",
        writer_generation=1,
        is_hosted_trigger=True,
    )
    assert r_stale_cb.ok is False
    assert r_stale_cb.reason == "fenced_stale_writer"

    # 4. verify_exclusive_recovery verifies enrollment, root, generation, FIFO, leases, receipts, ack.
    r_recover = fence.verify_exclusive_recovery(
        new_writer_id="workstation-coordinator",
        enrolled=True,
        observed_ledger_id=fence.ledger_id,
        observed_ledger_root_oid=fence.ledger_root_oid,
        observed_generation=2,
        observed_fifo_queue=fence.fifo_queue,
        observed_leases=fence.leases,
        observed_receipt_ids=set(fence.operation_receipts.keys()),
        contact_acknowledged=True,
        fence_token=r_fence.fence_token,
    )
    assert r_recover.ok is True
    assert r_recover.state == "recovered_exclusive"
    assert r_recover.accepting_reservations is True
    assert fence.active_writer_id == "workstation-coordinator"

    # Hosted trigger can NEVER become a second writer even after recovery!
    r_second_writer = fence.reserve_slot(
        handle="T-104",
        writer_id="hosted-actions-writer",
        writer_generation=2,
        os_user="merge-coordinator",
        is_hosted_trigger=True,
    )
    assert r_second_writer.ok is False
    assert r_second_writer.reason == "fenced_stale_writer"

    # Restart persistence preserves fenced generations, token, queue, leases, receipts.
    restored = consumer.SingleWriterCoordinatorFence.from_snapshot(fence.snapshot())
    assert restored.writer_generation == 2
    assert restored.active_writer_id == "workstation-coordinator"
    assert restored.validate_callback(
        writer_id="hosted-actions-writer", writer_generation=1
    ).reason == "fenced_stale_writer"

    # 5. Symmetric reverse recovery back to prior host/lane!
    r_rev_begin = restored.begin_reverse_recovery()
    assert r_rev_begin.ok is True
    assert r_rev_begin.state == "draining"
    assert restored.target_writer_id == "hosted-actions-writer"
    assert restored.complete_drain().ok is True
    r_rev_fence = restored.fence_old_writer()
    assert r_rev_fence.ok is True
    assert r_rev_fence.writer_generation == 3
    r_rev_ok = restored.verify_exclusive_recovery(
        new_writer_id="hosted-actions-writer",
        enrolled=True,
        observed_ledger_id=restored.ledger_id,
        observed_ledger_root_oid=restored.ledger_root_oid,
        observed_generation=3,
        observed_fifo_queue=restored.fifo_queue,
        observed_leases=restored.leases,
        observed_receipt_ids=set(restored.operation_receipts.keys()),
        contact_acknowledged=True,
        fence_token=r_rev_fence.fence_token,
    )
    assert r_rev_ok.ok is True
    assert r_rev_ok.state == "recovered_exclusive"
    assert restored.active_writer_id == "hosted-actions-writer"
    # Previous workstation writer at generation 2 is now fenced!
    assert restored.validate_callback(
        writer_id="workstation-coordinator", writer_generation=2
    ).reason == "fenced_stale_writer"


@pytest.mark.parametrize(
    "failure_mode",
    ["contact_loss", "unenrolled", "mismatched_ledger_root", "fifo_reordered", "lease_tampered"],
)
def test_single_writer_uncertain_recovery_holds_queue_until_reconciled(failure_mode: str) -> None:
    fence = _make_fence(active_work=(), pending_writes=())
    assert fence.begin_relocation(target_writer_id="workstation-coordinator").ok is True
    assert fence.complete_drain().ok is True
    r_fence = fence.fence_old_writer()
    assert r_fence.ok is True

    kwargs: dict[str, Any] = {
        "new_writer_id": "workstation-coordinator",
        "enrolled": True,
        "observed_ledger_id": fence.ledger_id,
        "observed_ledger_root_oid": fence.ledger_root_oid,
        "observed_generation": 2,
        "observed_fifo_queue": fence.fifo_queue,
        "observed_leases": fence.leases,
        "observed_receipt_ids": set(fence.operation_receipts.keys()),
        "contact_acknowledged": True,
        "fence_token": r_fence.fence_token,
    }
    if failure_mode == "contact_loss":
        kwargs["contact_acknowledged"] = False
    elif failure_mode == "unenrolled":
        kwargs["enrolled"] = False
    elif failure_mode == "mismatched_ledger_root":
        kwargs["observed_ledger_root_oid"] = _oid("rewritten-ledger-root")
    elif failure_mode == "fifo_reordered":
        kwargs["observed_fifo_queue"] = ("T-102", "T-101")
    elif failure_mode == "lease_tampered":
        kwargs["observed_leases"] = {"T-101": "stolen-lease"}

    res = fence.verify_exclusive_recovery(**kwargs)
    assert res.ok is False
    assert res.state == "held_uncertain"
    assert res.reason == "uncertain_ownership_holds_queue"
    assert res.accepting_reservations is False

    # Swarm view exposes sanitized held_uncertain state and blocker with zero write capabilities.
    view = fence.project_swarm_view(age_seconds=15)
    assert view.status == "held_uncertain"
    assert "uncertain_ownership_holds_queue" in view.blockers
    assert view.can_enqueue is False
    assert view.can_publish_status is False
    assert view.can_merge is False

    # Queue remains held until explicitly reconciled!
    rec = fence.reconcile_uncertain_ownership(
        reconciled_writer_id="workstation-coordinator",
        observed_ledger_id=fence.ledger_id,
        observed_ledger_root_oid=fence.ledger_root_oid,
        observed_fifo_queue=fence.fifo_queue,
        observed_leases=fence.leases,
        observed_receipt_ids=set(fence.operation_receipts.keys()),
        contact_acknowledged=True,
        enrolled=True,
    )
    assert rec.ok is True
    assert rec.state == "recovered_exclusive"
    assert rec.writer_generation == 3
    assert rec.accepting_reservations is True


def test_additional_security_edges_base_ordering_untrusted_override_and_fence_ack() -> None:
    # 1. Later distinct red nightly (attempt=1) blocks even after earlier attempt=2 pass!
    b = _valid_bundle(attempt=2)
    predecessor = b["candidate"]["predecessor_commit"]
    plan_digest = b["candidate"]["plan_digest"]
    later_red = _make_execution(
        check_id=BASE_FULL_CHECK,
        source_commit=predecessor,
        base_commit=predecessor,
        tested_tree=_oid("base-tree-1"),
        plan_digest=plan_digest,
        run_id="nightly-later",
        attempt=1,
        status="failed",
    )
    execs = dict(b["executions_by_digest"])
    execs[later_red.digest()] = later_red
    v_red = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=b["commit_statuses"],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=execs,
        execution_order=[*b["executions_by_digest"].keys(), later_red.digest()],
    )
    assert v_red.ok is False
    assert v_red.disposition == "held"
    assert v_red.reason == "red_base_nightly"

    # 2. Untrusted producer posting a later "success" cannot override trusted "pending".
    trusted_pending = csp.CommitStatusRecord(
        context=STATUS_CONTEXT,
        state="pending",
        producer_id=PRODUCER_LOCAL,
        app_id=PRODUCER_APP_ID,
        decision_digest=None,
        description="pending checks",
    )
    impostor_green = csp.CommitStatusRecord(
        context=STATUS_CONTEXT,
        state="success",
        producer_id="github-app:impostor",
        app_id=999,
        decision_digest=b["decision_digest"],
        description=csp.format_status_description("spoof", decision_digest=b["decision_digest"]),
    )
    v_spoof = consumer.verify_candidate_status_consumption(
        policy=b["policy"],
        candidate=b["candidate"],
        commit_statuses=[trusted_pending, impostor_green],
        decisions_by_digest=b["decisions_by_digest"],
        executions_by_digest=b["executions_by_digest"],
    )
    assert v_spoof.ok is False
    assert v_spoof.disposition == "held"
    assert v_spoof.reason == "status_pending"

    # 3. Mismatched definition_digest and rollback toggle via env.
    b_def = _valid_bundle()
    b_def["candidate"]["expected_definition_digests"]["dotfiles.contracts"] = _sha("other-def")
    v_def = consumer.verify_candidate_status_consumption(
        policy=b_def["policy"],
        candidate=b_def["candidate"],
        commit_statuses=b_def["commit_statuses"],
        decisions_by_digest=b_def["decisions_by_digest"],
        executions_by_digest=b_def["executions_by_digest"],
    )
    assert v_def.ok is False
    assert v_def.reason == "definition_mismatch"

    b_rb = _valid_bundle()
    v_rb = consumer.verify_candidate_status_consumption(
        policy=b_rb["policy"],
        candidate=b_rb["candidate"],
        commit_statuses=b_rb["commit_statuses"],
        decisions_by_digest=b_rb["decisions_by_digest"],
        executions_by_digest=b_rb["executions_by_digest"],
        lane_proof=b_rb["lane_proof"],
        env={dcv.ROLLBACK_ENV_VAR: "true"},
    )
    assert v_rb.ok is False
    assert v_rb.disposition == "held"
    assert v_rb.reason == "cutover_disabled_by_operator"

    # 4. Omitted local_ownership_settled on owner hosted fallback holds; wrong hosted_platform rejects.
    b_hosted = _valid_bundle(
        actor=OWNER_ACTOR,
        is_fork=False,
        executor_trust="hosted-github-actions",
        platform="linux/amd64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=True,
    )
    del b_hosted["candidate"]["local_ownership_settled"]
    v_omitted = consumer.verify_candidate_status_consumption(
        policy=b_hosted["policy"],
        candidate=b_hosted["candidate"],
        commit_statuses=b_hosted["commit_statuses"],
        decisions_by_digest=b_hosted["decisions_by_digest"],
        executions_by_digest=b_hosted["executions_by_digest"],
    )
    assert v_omitted.ok is False
    assert v_omitted.disposition == "held"
    assert v_omitted.reason == "ownership_unsettled"

    b_plat = _valid_bundle(
        actor=OWNER_ACTOR,
        is_fork=False,
        executor_trust="hosted-github-actions",
        platform="linux/arm64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=True,
    )
    b_plat["policy"]["hosted_platform"] = "linux/amd64"
    v_plat = consumer.verify_candidate_status_consumption(
        policy=b_plat["policy"],
        candidate=b_plat["candidate"],
        commit_statuses=b_plat["commit_statuses"],
        decisions_by_digest=b_plat["decisions_by_digest"],
        executions_by_digest=b_plat["executions_by_digest"],
    )
    assert v_plat.ok is False
    assert v_plat.disposition == "rejected"
    assert v_plat.reason == "hosted_fallback_unqualified"

    # 5. Missing fence ack during fence_old_writer holds queue uncertain.
    fence = _make_fence(active_work=(), pending_writes=())
    assert fence.begin_relocation(target_writer_id="workstation-coordinator").ok is True
    assert fence.complete_drain().ok is True
    r_no_ack = fence.fence_old_writer(ack_received=False)
    assert r_no_ack.ok is False
    assert r_no_ack.state == "held_uncertain"
    assert r_no_ack.reason == "uncertain_ownership_holds_queue"


# ---------------------------------------------------------------------------
# Fail-closed regressions (DAGGER-CI-CUTOVER-005R): omitted lane_proof & actor
# ---------------------------------------------------------------------------


def test_omitted_lane_proof_fails_closed_on_local_lane_and_accepts_hosted_lane() -> None:
    b_local = _valid_bundle(executor_trust="local-owner-podman")
    v_local = consumer.verify_candidate_status_consumption(
        policy=b_local["policy"],
        candidate=b_local["candidate"],
        commit_statuses=b_local["commit_statuses"],
        decisions_by_digest=b_local["decisions_by_digest"],
        executions_by_digest=b_local["executions_by_digest"],
    )
    assert v_local.ok is False
    assert v_local.disposition == "rejected"
    assert v_local.reason == "privileged_lane_unqualified"

    b_hosted = _valid_bundle(
        actor=OWNER_ACTOR,
        is_fork=False,
        executor_trust="hosted-github-actions",
        platform="linux/amd64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=True,
    )
    v_hosted = consumer.verify_candidate_status_consumption(
        policy=b_hosted["policy"],
        candidate=b_hosted["candidate"],
        commit_statuses=b_hosted["commit_statuses"],
        decisions_by_digest=b_hosted["decisions_by_digest"],
        executions_by_digest=b_hosted["executions_by_digest"],
    )
    assert v_hosted.ok is True
    assert v_hosted.disposition == "accepted"
    assert v_hosted.reason == "verified_current_candidate"


def test_omitted_or_none_actor_refused_invalid_candidate() -> None:
    b_local = _valid_bundle(executor_trust="local-owner-podman")

    cand_removed = dict(b_local["candidate"])
    del cand_removed["actor"]
    v_removed = consumer.verify_candidate_status_consumption(
        policy=b_local["policy"],
        candidate=cand_removed,
        commit_statuses=b_local["commit_statuses"],
        decisions_by_digest=b_local["decisions_by_digest"],
        executions_by_digest=b_local["executions_by_digest"],
        lane_proof=b_local["lane_proof"],
    )
    assert v_removed.ok is False
    assert v_removed.disposition == "rejected"
    assert v_removed.reason == "invalid_candidate"

    cand_none = dict(b_local["candidate"])
    cand_none["actor"] = None
    v_none = consumer.verify_candidate_status_consumption(
        policy=b_local["policy"],
        candidate=cand_none,
        commit_statuses=b_local["commit_statuses"],
        decisions_by_digest=b_local["decisions_by_digest"],
        executions_by_digest=b_local["executions_by_digest"],
        lane_proof=b_local["lane_proof"],
    )
    assert v_none.ok is False
    assert v_none.disposition == "rejected"
    assert v_none.reason == "invalid_candidate"

    b_hosted = _valid_bundle(
        actor=OWNER_ACTOR,
        is_fork=False,
        executor_trust="hosted-github-actions",
        platform="linux/amd64",
        producer=PRODUCER_HOSTED,
        local_ownership_settled=True,
    )
    cand_hosted_removed = dict(b_hosted["candidate"])
    del cand_hosted_removed["actor"]
    v_hosted_removed = consumer.verify_candidate_status_consumption(
        policy=b_hosted["policy"],
        candidate=cand_hosted_removed,
        commit_statuses=b_hosted["commit_statuses"],
        decisions_by_digest=b_hosted["decisions_by_digest"],
        executions_by_digest=b_hosted["executions_by_digest"],
    )
    assert v_hosted_removed.ok is False
    assert v_hosted_removed.disposition == "rejected"
    assert v_hosted_removed.reason == "invalid_candidate"


def test_advisory_round_trip_refuses_omitted_lane_proof_and_unusable_actor(
    tmp_path: Path,
) -> None:
    ownership = _load_repo_ownership()
    check_defs = _load_repo_check_definitions()
    pins = _load_repo_toolchain_pins()

    pub_config = csp.CIIdentityConfig.from_dict(
        {
            "schema_version": 1,
            "repository": REPO,
            "forge": "github",
            "api_base_url": "https://api.github.com",
            "owner_actors": [OWNER_ACTOR],
            "permitted_lanes": ["local-owner-podman", "hosted-github-actions"],
            "producer_binding": {
                "kind": "github_app",
                "producer_id": PRODUCER_LOCAL,
                "app_id": PRODUCER_APP_ID,
            },
            "status_context": STATUS_CONTEXT,
            "base_full_check_id": BASE_FULL_CHECK,
            "trusted_execution_producers": [PRODUCER_LOCAL, PRODUCER_HOSTED],
        }
    )
    journal = csp.PublisherJournal.load(tmp_path / "publisher-journal.json")
    transport = csp.InMemoryForgeTransport(producer_id=PRODUCER_LOCAL, app_id=PRODUCER_APP_ID)
    publisher = csp.StatusPublisher(
        config=pub_config,
        journal=journal,
        transport=transport,
        ownership_table=ownership,
        check_definitions=check_defs,
        toolchain_pins=pins,
    )
    coord_policy = _policy(policy_digest=pub_config.effective_policy_digest())

    base_1 = _oid("rt-base-1")
    head_1 = _oid("rt-head-1")
    tested_1 = _oid("rt-merge-1")
    tree_1 = _oid("rt-tree-1")
    base_files = _base_files_v1()
    snap_files = dict(base_files)
    snap_files["private_dot_config/dotfiles-ai/codex-managed/config.toml"] = _sha(
        "codex-cfg-pr-rt"
    )
    closure = csp.compute_check_closure(snap_files, base_files, ownership, check_defs, pins)
    req_checks, _ = csp.select_required_checks(
        ["private_dot_config/dotfiles-ai/codex-managed/config.toml"], ownership, check_defs
    )
    assert req_checks

    journal.record_execution(
        _make_execution(
            check_id=BASE_FULL_CHECK,
            source_commit=base_1,
            base_commit=base_1,
            tested_tree=_oid("rt-base-tree-1"),
            plan_digest=closure.plan_digest,
            definition_digest=closure.checks[BASE_FULL_CHECK].definition_digest,
            input_closure_digest=closure.checks[BASE_FULL_CHECK].input_closure_digest,
            selection_rules_digest=closure.selection_rules_digest,
            toolchain_pins_digest=closure.toolchain_pins_digest,
            run_id="rt-base-nightly",
        )
    )
    for cid in req_checks:
        cl = closure.checks[cid]
        journal.record_execution(
            _make_execution(
                check_id=cid,
                source_commit=tested_1,
                base_commit=base_1,
                tested_tree=tree_1,
                plan_digest=cl.plan_digest,
                definition_digest=cl.definition_digest,
                input_closure_digest=cl.input_closure_digest,
                selection_rules_digest=cl.selection_rules_digest,
                toolchain_pins_digest=cl.toolchain_pins_digest,
                run_id="rt-local-pr",
            )
        )

    pr_valid = csp.PullRequestCandidate(
        number=541,
        actor=OWNER_ACTOR,
        is_fork=False,
        target_ref="refs/heads/main",
        base_commit=base_1,
        head_commit=head_1,
        tested_commit=tested_1,
        tested_tree=tree_1,
        ordered_parents=(base_1, head_1),
        authority_binding={"kind": "ticket", "id": "PR-541", "generation": 1},
        attempt=1,
        snapshot_files=snap_files,
        base_files=base_files,
    )
    transport.set_open_pulls(REPO, [pr_valid])

    rt_missing_proof = consumer.run_advisory_round_trip(
        publisher=publisher,
        policy=coord_policy,
        pr_candidate=pr_valid,
        ownership_table=ownership,
        check_definitions=check_defs,
        toolchain_pins=pins,
    )
    assert rt_missing_proof["verdict"].ok is False
    assert rt_missing_proof["verdict"].disposition == "rejected"
    assert rt_missing_proof["verdict"].reason == "privileged_lane_unqualified"

    honest_proof = {
        "lane_capabilities_dropped": True,
        "sandbox_probe_passed": True,
        "staged_without_git": True,
    }
    rt_with_proof = consumer.run_advisory_round_trip(
        publisher=publisher,
        policy=coord_policy,
        pr_candidate=pr_valid,
        ownership_table=ownership,
        check_definitions=check_defs,
        toolchain_pins=pins,
        lane_proof=honest_proof,
    )
    assert rt_with_proof["verdict"].ok is True
    assert rt_with_proof["verdict"].disposition == "accepted"

    for bad_actor in ("", None):
        bad_actor_val: Any = bad_actor
        pr_bad_actor = csp.PullRequestCandidate(
            number=542,
            actor=bad_actor_val,
            is_fork=False,
            target_ref="refs/heads/main",
            base_commit=base_1,
            head_commit=head_1,
            tested_commit=tested_1,
            tested_tree=tree_1,
            ordered_parents=(base_1, head_1),
            authority_binding={"kind": "ticket", "id": "PR-542", "generation": 1},
            attempt=1,
            snapshot_files=snap_files,
            base_files=base_files,
        )
        transport.set_open_pulls(REPO, [pr_bad_actor])
        rt_bad = consumer.run_advisory_round_trip(
            publisher=publisher,
            policy=coord_policy,
            pr_candidate=pr_bad_actor,
            ownership_table=ownership,
            check_definitions=check_defs,
            toolchain_pins=pins,
            lane_proof=honest_proof,
        )
        assert rt_bad["verdict"].ok is False
        assert rt_bad["verdict"].disposition == "rejected"
        assert rt_bad["verdict"].reason == "invalid_candidate"
