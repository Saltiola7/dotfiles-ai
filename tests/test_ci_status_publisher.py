"""Contract, behavior, and security tests for the Wave-2 CI status publisher."""

from __future__ import annotations

import copy
import email.message
import hashlib
import importlib.util
import io
import json
import os
import stat
import sys
import urllib.error
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from continuous_validation import ci_decision_records as cdr
from continuous_validation import ci_status_publisher as pub


def _oid(tag: str) -> str:
    return hashlib.sha1(tag.encode("utf-8")).hexdigest()


def _sha(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


def _load_repo_ownership() -> dict[str, Any]:
    return json.loads((ROOT / ".github/validation-ownership.json").read_text(encoding="utf-8"))


def _load_repo_check_definitions() -> dict[str, dict[str, Any]]:
    spec = importlib.util.spec_from_file_location(
        "repo_cv_adapter", ROOT / ".github/continuous_validation.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    described = module.describe()
    return {item["id"]: item for item in described["checks"]}


def _load_repo_toolchain_pins() -> dict[str, Any]:
    spec = importlib.util.spec_from_file_location(
        "repo_dagger_toolchain", ROOT / ".github/ci/dagger/src/dotfiles_ci/toolchain.py"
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


REPO = "example-org/dotfiles-ai"
OWNER_ACTOR = "owner-dev"
OTHER_ACTOR = "external-contributor"
PRODUCER_LOCAL = "github-app:dotfiles-ci"
PRODUCER_HOSTED = "github-actions/dotfiles-ai"
SECRET_TOKEN = "ghs_super_secret_publisher_token_9988776655"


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


def _make_config(
    tmp_path: Path,
    *,
    token_file: Path | None = None,
    forge: str = "github",
    producer_binding: dict[str, Any] | None = None,
    permitted_lanes: list[str] | None = None,
    base_full_check_id: str = "dotfiles.full",
    status_context: str = "dotfiles-ci/decision",
) -> pub.CIIdentityConfig:
    if producer_binding is None:
        producer_binding = {
            "kind": "github_app" if forge == "github" else "forgejo_machine_account",
            "producer_id": PRODUCER_LOCAL,
            **({"app_id": 424242} if forge == "github" else {}),
        }
    data: dict[str, Any] = {
        "schema_version": 1,
        "repository": REPO,
        "forge": forge,
        "api_base_url": "https://api.github.com" if forge == "github" else "https://forge.example.test",
        "owner_actors": [OWNER_ACTOR],
        "permitted_lanes": permitted_lanes or ["local-owner-podman", "hosted-github-actions"],
        "producer_binding": producer_binding,
        "status_context": status_context,
        "base_full_check_id": base_full_check_id,
        "trusted_execution_producers": [PRODUCER_LOCAL, PRODUCER_HOSTED],
    }
    if token_file is not None:
        data["token_file"] = str(token_file)
    return pub.CIIdentityConfig.from_dict(data)


def _make_execution(
    closure: pub.CheckClosure,
    *,
    source_commit: str,
    base_commit: str,
    tested_tree: str,
    status: str = "passed",
    attempt: int = 1,
    executor_trust: str = "local-owner-podman",
    platform: str = "linux/arm64",
    producer: str = PRODUCER_LOCAL,
    run_id: str = "run-1",
    job_id: str | None = None,
) -> cdr.ImmutableExecution:
    return cdr.ImmutableExecution(
        repository=REPO,
        source_commit=source_commit,
        base_commit=base_commit,
        tested_tree=tested_tree,
        check_id=closure.check_id,
        input_closure_digest=closure.input_closure_digest,
        selection_rules_digest=closure.selection_rules_digest,
        definition_digest=closure.definition_digest,
        plan_digest=closure.plan_digest,
        toolchain_pins_digest=closure.toolchain_pins_digest,
        executor_trust=executor_trust,
        platform=platform,
        producer=producer,
        run_id=run_id,
        job_id=job_id or f"job-{closure.check_id}",
        attempt=attempt,
        status=status,
        evidence_digest=_sha(f"evidence-{closure.check_id}-{source_commit}-{attempt}-{status}"),
    )


def _make_candidate(
    *,
    number: int = 101,
    actor: str = OWNER_ACTOR,
    is_fork: bool = False,
    base_commit: str,
    head_commit: str,
    tested_commit: str,
    tested_tree: str,
    snapshot_files: dict[str, str],
    base_files: dict[str, str],
    attempt: int = 1,
    generation: int = 1,
    local_execution_available: bool = True,
    local_ownership_settled: bool = True,
    changed_paths: tuple[str, ...] | None = None,
) -> pub.PullRequestCandidate:
    return pub.PullRequestCandidate(
        number=number,
        actor=actor,
        is_fork=is_fork,
        target_ref="refs/heads/main",
        base_commit=base_commit,
        head_commit=head_commit,
        tested_commit=tested_commit,
        tested_tree=tested_tree,
        ordered_parents=(base_commit, head_commit),
        authority_binding={"kind": "ticket", "id": f"PR-{number}", "generation": generation},
        attempt=attempt,
        changed_paths=changed_paths,
        snapshot_files=snapshot_files,
        base_files=base_files,
        local_execution_available=local_execution_available,
        local_ownership_settled=local_ownership_settled,
    )


def _make_publisher(
    tmp_path: Path,
    *,
    config: pub.CIIdentityConfig | None = None,
    transport: pub.InMemoryForgeTransport | None = None,
    toolchain_pins: dict[str, Any] | None = None,
    local_execution_available: bool = True,
    dry_run: bool = False,
) -> tuple[pub.StatusPublisher, pub.PublisherJournal, pub.InMemoryForgeTransport, dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
    ownership = _load_repo_ownership()
    checks = _load_repo_check_definitions()
    pins = _load_repo_toolchain_pins() if toolchain_pins is None else toolchain_pins
    cfg = _make_config(tmp_path) if config is None else config
    journal = pub.PublisherJournal.load(tmp_path / "publisher-journal.json")
    tx = pub.InMemoryForgeTransport() if transport is None else transport
    publisher = pub.StatusPublisher(
        config=cfg,
        journal=journal,
        transport=tx,
        ownership_table=ownership,
        check_definitions=checks,
        toolchain_pins=pins,
        local_execution_available=local_execution_available,
        dry_run=dry_run,
    )
    return publisher, journal, tx, ownership, checks, pins


# ---------------------------------------------------------------------------
# 1. Unrelated base movement -> EquivalenceProof + 0 new check executions
# ---------------------------------------------------------------------------


def test_unrelated_base_movement_reuses_via_equivalence_proof_with_zero_executions(
    tmp_path: Path,
) -> None:
    publisher, journal, tx, ownership, checks, pins = _make_publisher(tmp_path)

    base_b1 = _oid("base-b1")
    base_b2 = _oid("base-b2")
    head_h1 = _oid("head-h1")
    merge_m1 = _oid("merge-m1")
    merge_m2 = _oid("merge-m2")
    tree_m1 = _oid("tree-m1")
    tree_m2 = _oid("tree-m2")

    base1_files = _base_files_v1()
    snap1_files = {**base1_files, "tests/test_codex_control_plane.py": _sha("codex-test-pr")}

    # Base moves on an unrelated docs file (docs-governance), outside codex-control-plane.
    base2_files = {**base1_files, "docs/specs/continuous_validation/README.md": _sha("docs-readme-v2")}
    snap2_files = {**base2_files, "tests/test_codex_control_plane.py": _sha("codex-test-pr")}

    plan1 = pub.compute_check_closure(snap1_files, base1_files, ownership, checks, pins)
    plan2 = pub.compute_check_closure(snap2_files, base2_files, ownership, checks, pins)

    # Codex check closure and relevant base are invariant across unrelated docs movement.
    assert plan1.checks["dotfiles.codex"].input_closure_digest == plan2.checks["dotfiles.codex"].input_closure_digest
    assert plan1.checks["dotfiles.codex"].relevant_base_digest == plan2.checks["dotfiles.codex"].relevant_base_digest
    # Docs check closure MUST change.
    assert plan1.checks["dotfiles.docs"].input_closure_digest != plan2.checks["dotfiles.docs"].input_closure_digest
    assert plan1.checks["dotfiles.docs"].relevant_base_digest != plan2.checks["dotfiles.docs"].relevant_base_digest

    # Record earlier passing codex execution on base_b1 AND green base full on base_b2.
    exec_codex_b1 = _make_execution(
        plan1.checks["dotfiles.codex"],
        source_commit=merge_m1,
        base_commit=base_b1,
        tested_tree=tree_m1,
        run_id="run-b1",
    )
    exec_codex_before = copy.deepcopy(exec_codex_b1.to_dict())
    base2_full_plan = pub.compute_check_closure(base2_files, base2_files, ownership, checks, pins)
    exec_base2_full = _make_execution(
        base2_full_plan.checks["dotfiles.full"],
        source_commit=base_b2,
        base_commit=base_b2,
        tested_tree=_oid("tree-base-b2"),
        run_id="run-base-b2",
    )
    journal.record_execution(exec_codex_b1)
    journal.record_execution(exec_base2_full)

    tx.set_open_pulls(
        REPO,
        [
            _make_candidate(
                number=101,
                base_commit=base_b2,
                head_commit=head_h1,
                tested_commit=merge_m2,
                tested_tree=tree_m2,
                snapshot_files=snap2_files,
                base_files=base2_files,
            )
        ],
    )

    summary = publisher.poll_once()

    assert summary["telemetry"]["zero_execution_prs"] == 1
    assert summary["telemetry"]["reused_checks"] == 1
    assert summary["telemetry"]["executed_checks"] == 0
    assert len(journal.check_demands) == 0

    # Original ImmutableExecution was never mutated.
    assert journal.executions[exec_codex_b1.digest()] == exec_codex_before

    # Verified FreshDecision and EquivalenceProof were persisted and published.
    statuses = tx.read_commit_statuses(REPO, head_h1)
    assert len(statuses) == 1
    assert statuses[0].state == "success"
    assert statuses[0].context == "dotfiles-ci/decision"
    assert statuses[0].decision_digest is not None
    decision_digest = statuses[0].decision_digest
    decision = cdr.FreshDecision.from_dict(journal.decisions_by_digest[decision_digest])
    assert decision.required_checks == ("dotfiles.codex",)
    proof_digest = decision.obligations["dotfiles.codex"]["equivalence_proof_digest"]
    assert proof_digest is not None
    assert proof_digest in journal.equivalence_proofs

    # Independently verify the published FreshDecision using ci_decision_records.
    verified = cdr.verify_fresh_decision(
        decision,
        candidate={
            "repository": REPO,
            "target_ref": "refs/heads/main",
            "predecessor_commit": base_b2,
            "head_commit": head_h1,
            "tested_commit": merge_m2,
            "tested_tree": tree_m2,
            "ordered_parents": (base_b2, head_h1),
            "authority_binding": {"kind": "ticket", "id": "PR-101", "generation": 1},
            "policy_digest": publisher.config.effective_policy_digest(),
            "plan_digest": plan2.plan_digest,
            "required_checks": ("dotfiles.codex",),
            "base_full_check_id": "dotfiles.full",
            "check_contexts": {
                "dotfiles.codex": plan2.checks["dotfiles.codex"].to_equivalence_context(
                    candidate_tree=tree_m2,
                    candidate_base=base_b2,
                    platform="linux/arm64",
                    repository=REPO,
                )
            },
        },
        executions_by_digest=journal.executions,
        proofs_by_digest=journal.equivalence_proofs,
        trusted_producers=publisher.config.trusted_producers,
    )
    assert verified["decision_digest"] == decision_digest
    assert verified["obligations"]["dotfiles.codex"]["mode"] == "equivalence_proof"


# ---------------------------------------------------------------------------
# 2. Relevant base movement & transitive dependency -> selective rerun only
# ---------------------------------------------------------------------------


def test_relevant_base_movement_reuses_unaffected_and_schedules_only_impacted(
    tmp_path: Path,
) -> None:
    publisher, journal, tx, ownership, checks, pins = _make_publisher(tmp_path)

    base_b1 = _oid("base-b1")
    base_b2 = _oid("base-b2")
    head_h1 = _oid("head-h1")
    merge_m1 = _oid("merge-m1")
    merge_m2 = _oid("merge-m2")
    tree_m1 = _oid("tree-m1")
    tree_m2 = _oid("tree-m2")

    base1_files = _base_files_v1()
    snap1_files = {
        **base1_files,
        "tests/test_codex_control_plane.py": _sha("codex-pr"),
        "docs/specs/continuous_validation/README.md": _sha("docs-pr"),
    }
    # Base moves modifying another docs file owned by docs-governance.
    base2_files = {**base1_files, "README.md": _sha("root-readme-v2")}
    snap2_files = {
        **base2_files,
        "tests/test_codex_control_plane.py": _sha("codex-pr"),
        "docs/specs/continuous_validation/README.md": _sha("docs-pr"),
    }

    plan1 = pub.compute_check_closure(snap1_files, base1_files, ownership, checks, pins)
    plan2 = pub.compute_check_closure(snap2_files, base2_files, ownership, checks, pins)

    # Both checks passed on base_b1; base_b2 has green full.
    journal.record_execution(
        _make_execution(plan1.checks["dotfiles.codex"], source_commit=merge_m1, base_commit=base_b1, tested_tree=tree_m1)
    )
    journal.record_execution(
        _make_execution(plan1.checks["dotfiles.docs"], source_commit=merge_m1, base_commit=base_b1, tested_tree=tree_m1)
    )
    base2_full_plan = pub.compute_check_closure(base2_files, base2_files, ownership, checks, pins)
    journal.record_execution(
        _make_execution(base2_full_plan.checks["dotfiles.full"], source_commit=base_b2, base_commit=base_b2, tested_tree=_oid("t-b2"))
    )

    tx.set_open_pulls(
        REPO,
        [
            _make_candidate(
                number=102,
                base_commit=base_b2,
                head_commit=head_h1,
                tested_commit=merge_m2,
                tested_tree=tree_m2,
                snapshot_files=snap2_files,
                base_files=base2_files,
            )
        ],
    )

    poll1 = publisher.poll_once()
    assert poll1["results"][0]["state"] == "pending"
    # Only dotfiles.docs was scheduled; dotfiles.codex reused!
    scheduled_checks = [d["check_id"] for d in journal.check_demands.values()]
    assert scheduled_checks == ["dotfiles.docs"]
    assert poll1["telemetry"]["executed_checks"] == 1

    # Complete dotfiles.docs on base_b2 and poll again -> FreshDecision published!
    demand_key = next(iter(journal.check_demands))
    exec_docs_b2 = _make_execution(
        plan2.checks["dotfiles.docs"],
        source_commit=merge_m2,
        base_commit=base_b2,
        tested_tree=tree_m2,
        run_id="run-b2",
    )
    publisher.complete_demand(demand_key, exec_docs_b2)

    poll2 = publisher.poll_once()
    assert poll2["results"][0]["state"] == "success"
    assert poll2["telemetry"]["zero_execution_prs"] == 0
    assert poll2["telemetry"]["reused_checks"] == 1
    assert poll2["telemetry"]["executed_checks"] == 1


def test_transitive_dependency_and_always_broad_changes_invalidate_closure() -> None:
    ownership = _load_repo_ownership()
    checks = _load_repo_check_definitions()
    pins = _load_repo_toolchain_pins()

    base1 = _base_files_v1()
    plan1 = pub.compute_check_closure(base1, base1, ownership, checks, pins)

    # validation-adapter depends on continuous-validation-runtime (runner.py).
    base_runtime_changed = {
        **base1,
        "private_dot_config/dotfiles-ai/continuous_validation/runner.py": _sha("runner-v2"),
    }
    plan_runtime = pub.compute_check_closure(base_runtime_changed, base_runtime_changed, ownership, checks, pins)
    assert plan1.checks["dotfiles.adapter"].input_closure_digest != plan_runtime.checks["dotfiles.adapter"].input_closure_digest
    assert plan1.checks["dotfiles.codex"].input_closure_digest == plan_runtime.checks["dotfiles.codex"].input_closure_digest

    # ALWAYS_BROAD file (pyproject.toml) invalidates EVERY check closure.
    base_broad_changed = {**base1, "pyproject.toml": _sha("pyproject-v2")}
    plan_broad = pub.compute_check_closure(base_broad_changed, base_broad_changed, ownership, checks, pins)
    for check_id in ("dotfiles.codex", "dotfiles.docs", "dotfiles.adapter"):
        assert plan1.checks[check_id].input_closure_digest != plan_broad.checks[check_id].input_closure_digest


# ---------------------------------------------------------------------------
# 3. Fixed head supersession (base advance, plan change, authority, attempt)
# ---------------------------------------------------------------------------


def test_fixed_head_supersedes_stale_green_on_base_plan_authority_and_attempt_change(
    tmp_path: Path,
) -> None:
    publisher, journal, tx, ownership, checks, pins = _make_publisher(tmp_path)

    base_b1 = _oid("base-b1")
    base_b2 = _oid("base-b2")
    head_h1 = _oid("head-h1")
    merge_m1 = _oid("merge-m1")
    merge_m2 = _oid("merge-m2")
    tree_m1 = _oid("tree-m1")
    tree_m2 = _oid("tree-m2")

    base1 = _base_files_v1()
    snap1 = {**base1, "tests/test_codex_control_plane.py": _sha("codex-pr")}
    plan1 = pub.compute_check_closure(snap1, base1, ownership, checks, pins)

    journal.record_execution(
        _make_execution(plan1.checks["dotfiles.codex"], source_commit=merge_m1, base_commit=base_b1, tested_tree=tree_m1)
    )
    base1_full = pub.compute_check_closure(base1, base1, ownership, checks, pins)
    journal.record_execution(
        _make_execution(base1_full.checks["dotfiles.full"], source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("t-b1"))
    )

    cand1 = _make_candidate(
        number=201,
        base_commit=base_b1,
        head_commit=head_h1,
        tested_commit=merge_m1,
        tested_tree=tree_m1,
        snapshot_files=snap1,
        base_files=base1,
        attempt=1,
        generation=1,
    )
    tx.set_open_pulls(REPO, [cand1])
    publisher.poll_once()
    first_status = tx.read_commit_statuses(REPO, head_h1)[-1]
    assert first_status.state == "success"
    first_digest = first_status.decision_digest
    assert first_digest is not None

    # A. Authority binding generation changes at the SAME fixed head_h1 -> new FreshDecision supersedes green!
    cand_gen2 = _make_candidate(
        number=201,
        base_commit=base_b1,
        head_commit=head_h1,
        tested_commit=merge_m1,
        tested_tree=tree_m1,
        snapshot_files=snap1,
        base_files=base1,
        attempt=1,
        generation=2,
    )
    tx.set_open_pulls(REPO, [cand_gen2])
    summary_gen = publisher.poll_once()
    gen_status = tx.read_commit_statuses(REPO, head_h1)[-1]
    assert gen_status.state == "success"
    assert gen_status.decision_digest != first_digest
    assert summary_gen["telemetry"]["superseded_decisions"] == 1

    # B. Attempt bumps 1 -> 2 at the SAME fixed head_h1 -> attempt-1 execution rejected, supersedes green with pending!
    cand_attempt2 = _make_candidate(
        number=201,
        base_commit=base_b1,
        head_commit=head_h1,
        tested_commit=merge_m1,
        tested_tree=tree_m1,
        snapshot_files=snap1,
        base_files=base1,
        attempt=2,
        generation=2,
    )
    tx.set_open_pulls(REPO, [cand_attempt2])
    summary_att = publisher.poll_once()
    assert tx.read_commit_statuses(REPO, head_h1)[-1].state == "pending"
    assert summary_att["telemetry"]["superseded_decisions"] == 2

    # Restore green at attempt 2, then change base_commit (relevant) at fixed head_h1.
    journal.record_execution(
        _make_execution(
            plan1.checks["dotfiles.codex"],
            source_commit=merge_m1,
            base_commit=base_b1,
            tested_tree=tree_m1,
            attempt=2,
        )
    )
    publisher.poll_once()
    assert tx.read_commit_statuses(REPO, head_h1)[-1].state == "success"

    # C. Base advances with relevant codex change at fixed head_h1 -> supersedes green with pending!
    base2 = {**base1, "private_dot_config/dotfiles-ai/codex-managed/config.toml": _sha("codex-cfg-v2")}
    snap2 = {**base2, "tests/test_codex_control_plane.py": _sha("codex-pr")}
    tx.set_open_pulls(
        REPO,
        [
            _make_candidate(
                number=201,
                base_commit=base_b2,
                head_commit=head_h1,
                tested_commit=merge_m2,
                tested_tree=tree_m2,
                snapshot_files=snap2,
                base_files=base2,
                attempt=2,
                generation=2,
            )
        ],
    )
    summary_base = publisher.poll_once()
    assert tx.read_commit_statuses(REPO, head_h1)[-1].state == "pending"
    assert summary_base["telemetry"]["superseded_decisions"] == 3

    # D. Plan digest changes (toolchain pin updated) at fixed head_h1 after green -> supersedes green!
    pins_v2 = {**pins, "python": "3.14.11"}
    plan2 = pub.compute_check_closure(snap2, base2, ownership, checks, pins)
    base2_full = pub.compute_check_closure(base2, base2, ownership, checks, pins)
    journal.record_execution(
        _make_execution(plan2.checks["dotfiles.codex"], source_commit=merge_m2, base_commit=base_b2, tested_tree=tree_m2, attempt=2)
    )
    journal.record_execution(
        _make_execution(base2_full.checks["dotfiles.full"], source_commit=base_b2, base_commit=base_b2, tested_tree=_oid("t-b2"))
    )
    publisher.poll_once()
    assert tx.read_commit_statuses(REPO, head_h1)[-1].state == "success"

    publisher_v2 = pub.StatusPublisher(
        config=publisher.config,
        journal=journal,
        transport=tx,
        ownership_table=ownership,
        check_definitions=checks,
        toolchain_pins=pins_v2,
    )
    summary_plan = publisher_v2.poll_once()
    assert tx.read_commit_statuses(REPO, head_h1)[-1].state == "pending"
    assert summary_plan["telemetry"]["superseded_decisions"] == 4


# ---------------------------------------------------------------------------
# 4. Red base nightly blocks & multiple PRs share ONE base full demand
# ---------------------------------------------------------------------------


def test_shared_base_full_demand_and_red_nightly_blocks_until_cleared(tmp_path: Path) -> None:
    publisher, journal, tx, ownership, checks, pins = _make_publisher(tmp_path)

    base_b1 = _oid("base-b1")
    base1 = _base_files_v1()
    snap_pr1 = {**base1, "tests/test_codex_control_plane.py": _sha("codex-pr1")}
    snap_pr2 = {**base1, "docs/specs/continuous_validation/README.md": _sha("docs-pr2")}

    plan_pr1 = pub.compute_check_closure(snap_pr1, base1, ownership, checks, pins)
    plan_pr2 = pub.compute_check_closure(snap_pr2, base1, ownership, checks, pins)

    # Both PRs already passed their affected checks, but base_b1 has NO full execution yet.
    journal.record_execution(
        _make_execution(plan_pr1.checks["dotfiles.codex"], source_commit=_oid("m1"), base_commit=base_b1, tested_tree=_oid("t1"))
    )
    journal.record_execution(
        _make_execution(plan_pr2.checks["dotfiles.docs"], source_commit=_oid("m2"), base_commit=base_b1, tested_tree=_oid("t2"))
    )

    tx.set_open_pulls(
        REPO,
        [
            _make_candidate(
                number=301, base_commit=base_b1, head_commit=_oid("h1"),
                tested_commit=_oid("m1"), tested_tree=_oid("t1"),
                snapshot_files=snap_pr1, base_files=base1,
            ),
            _make_candidate(
                number=302, base_commit=base_b1, head_commit=_oid("h2"),
                tested_commit=_oid("m2"), tested_tree=_oid("t2"),
                snapshot_files=snap_pr2, base_files=base1,
            ),
        ],
    )

    summary = publisher.poll_once()
    assert all(r["state"] == "pending" for r in summary["results"])
    # Both waiting PRs share ONE base full demand!
    assert len(journal.base_full_demands) == 1
    assert summary["telemetry"]["base_full_runs"] == 1
    demand = next(iter(journal.base_full_demands.values()))
    assert sorted(demand["waiting_prs"]) == [301, 302]

    # Record an older passing full (attempt 1) followed by a RED nightly (attempt 2).
    base_full_closure = pub.compute_check_closure(base1, base1, ownership, checks, pins).checks["dotfiles.full"]
    journal.record_execution(
        _make_execution(base_full_closure, source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("tb1"), run_id="nightly", attempt=1, status="passed")
    )
    journal.record_execution(
        _make_execution(base_full_closure, source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("tb1"), run_id="nightly", attempt=2, status="failed")
    )
    # Advisory/untrusted x86 execution cannot clear the red nightly.
    journal.record_execution(
        _make_execution(
            base_full_closure,
            source_commit=base_b1,
            base_commit=base_b1,
            tested_tree=_oid("tb1"),
            run_id="x86-advisory",
            attempt=3,
            status="passed",
            platform="linux/amd64",
            producer="advisory-x86-untrusted",
        )
    )

    blocked = publisher.poll_once()
    assert all(r["state"] == "pending" for r in blocked["results"])
    assert all(r["reason"] == "base_full_failed" for r in blocked["results"])

    # Newer trusted passing full (attempt 3) clears the red nightly!
    journal.record_execution(
        _make_execution(base_full_closure, source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("tb1"), run_id="nightly", attempt=3, status="passed")
    )
    cleared = publisher.poll_once()
    assert all(r["state"] == "success" for r in cleared["results"])


# ---------------------------------------------------------------------------
# 5. Coalescing equivalent commit/PR/session demands without cancelling running
# ---------------------------------------------------------------------------


def test_coalesces_equivalent_commit_pr_session_demands_without_cancelling_running(
    tmp_path: Path,
) -> None:
    publisher, journal, _tx, ownership, checks, pins = _make_publisher(tmp_path)
    base1 = _base_files_v1()
    snap1 = {**base1, "tests/test_codex_control_plane.py": _sha("codex-pr")}
    closure = pub.compute_check_closure(snap1, base1, ownership, checks, pins).checks["dotfiles.codex"]
    tree1 = _oid("tree-1")

    demand_commit, joined1 = publisher.request_check_demand(
        tested_tree=tree1,
        check_id="dotfiles.codex",
        closure=closure,
        platform="linux/arm64",
        lane="local-owner-podman",
        requester="commit:" + _oid("c1"),
    )
    assert joined1 is False
    publisher.mark_demand_running(demand_commit["demand_key"])

    # Equivalent PR and session requests join the SAME running demand.
    demand_pr, joined2 = publisher.request_check_demand(
        tested_tree=tree1,
        check_id="dotfiles.codex",
        closure=closure,
        platform="linux/arm64",
        lane="local-owner-podman",
        requester="pr:401",
    )
    demand_session, joined3 = publisher.request_check_demand(
        tested_tree=tree1,
        check_id="dotfiles.codex",
        closure=closure,
        platform="linux/arm64",
        lane="local-owner-podman",
        requester="session:ses-abc",
    )
    assert joined2 is True
    assert joined3 is True
    assert demand_pr["demand_key"] == demand_commit["demand_key"]
    assert demand_session["demand_key"] == demand_commit["demand_key"]
    assert journal.check_demands[demand_commit["demand_key"]]["status"] == "running"
    assert sorted(journal.check_demands[demand_commit["demand_key"]]["observers"]) == sorted(
        ["commit:" + _oid("c1"), "pr:401", "session:ses-abc"]
    )
    assert journal.telemetry["executed_checks"] == 1

    # Different demand queues separately and NEVER cancels the running demand.
    other_demand, joined4 = publisher.request_check_demand(
        tested_tree=_oid("tree-2"),
        check_id="dotfiles.codex",
        closure=closure,
        platform="linux/arm64",
        lane="local-owner-podman",
        requester="pr:402",
    )
    assert joined4 is False
    assert other_demand["demand_key"] != demand_commit["demand_key"]
    assert journal.check_demands[demand_commit["demand_key"]]["status"] == "running"
    assert journal.check_demands[other_demand["demand_key"]]["status"] == "queued"


# ---------------------------------------------------------------------------
# 6. Duplicate suppression, uncertain-write recovery across restart, freshness
# ---------------------------------------------------------------------------


def test_duplicate_polls_suppressed_and_uncertain_writes_reconcile_across_restart(
    tmp_path: Path,
) -> None:
    journal_path = tmp_path / "publisher-journal.json"
    ownership = _load_repo_ownership()
    checks = _load_repo_check_definitions()
    pins = _load_repo_toolchain_pins()
    cfg = _make_config(tmp_path)

    base_b1 = _oid("base-b1")
    head_h1 = _oid("head-h1")
    merge_m1 = _oid("merge-m1")
    tree_m1 = _oid("tree-m1")
    base1 = _base_files_v1()
    snap1 = {**base1, "tests/test_codex_control_plane.py": _sha("codex-pr")}
    plan1 = pub.compute_check_closure(snap1, base1, ownership, checks, pins)
    base1_full = pub.compute_check_closure(base1, base1, ownership, checks, pins)

    # --- Scenario A: Write actually landed at forge BEFORE raising UncertainWriteError ---
    tx_landed = pub.InMemoryForgeTransport(fail_next_write="landed_then_uncertain")
    journal1 = pub.PublisherJournal.load(journal_path)
    journal1.record_execution(_make_execution(plan1.checks["dotfiles.codex"], source_commit=merge_m1, base_commit=base_b1, tested_tree=tree_m1))
    journal1.record_execution(_make_execution(base1_full.checks["dotfiles.full"], source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("tb1")))
    cand = _make_candidate(
        number=501, base_commit=base_b1, head_commit=head_h1,
        tested_commit=merge_m1, tested_tree=tree_m1,
        snapshot_files=snap1, base_files=base1,
    )
    tx_landed.set_open_pulls(REPO, [cand])

    pub1 = pub.StatusPublisher(cfg, journal1, tx_landed, ownership, checks, pins)
    res1 = pub1.poll_once()
    assert res1["results"][0]["action"] == "uncertain_write"
    assert len(tx_landed.write_log) == 1

    # Simulate restart by reloading journal from disk.
    reloaded = pub.PublisherJournal.load(journal_path)
    assert len(reloaded.uncertain_writes) == 1
    pub2 = pub.StatusPublisher(cfg, reloaded, tx_landed, ownership, checks, pins)
    res2 = pub2.poll_once()
    # Readback saw the exact decision already landed -> NO second write!
    assert len(tx_landed.write_log) == 1
    assert len(reloaded.uncertain_writes) == 0
    assert res2["telemetry"]["uncertain_write_recoveries"] == 1

    # Duplicate poll suppresses write and does not double-count telemetry.
    res3 = pub2.poll_once()
    assert len(tx_landed.write_log) == 1
    assert res3["results"][0]["action"] == "suppressed_duplicate"
    assert res3["telemetry"] == res2["telemetry"]

    # --- Scenario B: Write did NOT land at forge before raising UncertainWriteError ---
    journal_path_b = tmp_path / "publisher-journal-b.json"
    tx_dropped = pub.InMemoryForgeTransport(fail_next_write="dropped_uncertain")
    journal_b = pub.PublisherJournal.load(journal_path_b)
    journal_b.record_execution(_make_execution(plan1.checks["dotfiles.codex"], source_commit=merge_m1, base_commit=base_b1, tested_tree=tree_m1))
    journal_b.record_execution(_make_execution(base1_full.checks["dotfiles.full"], source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("tb1")))
    tx_dropped.set_open_pulls(REPO, [cand])

    pub_b1 = pub.StatusPublisher(cfg, journal_b, tx_dropped, ownership, checks, pins)
    assert pub_b1.poll_once()["results"][0]["action"] == "uncertain_write"
    assert len(tx_dropped.read_commit_statuses(REPO, head_h1)) == 0

    # Reload from disk -> reconciles absence at forge and retries safely!
    reloaded_b = pub.PublisherJournal.load(journal_path_b)
    pub_b2 = pub.StatusPublisher(cfg, reloaded_b, tx_dropped, ownership, checks, pins)
    res_b2 = pub_b2.poll_once()
    assert res_b2["results"][0]["action"] == "published"
    assert res_b2["telemetry"]["uncertain_write_recoveries"] == 1
    assert len(tx_dropped.read_commit_statuses(REPO, head_h1)) == 1
    assert tx_dropped.read_commit_statuses(REPO, head_h1)[0].state == "success"


def test_mid_poll_candidate_movement_aborts_stale_publication(tmp_path: Path) -> None:
    tx = pub.InMemoryForgeTransport()
    publisher, journal, tx, ownership, checks, pins = _make_publisher(tmp_path, transport=tx)

    base_b1 = _oid("base-b1")
    head_h1 = _oid("head-h1")
    head_h2 = _oid("head-h2")
    merge_m1 = _oid("merge-m1")
    tree_m1 = _oid("tree-m1")
    base1 = _base_files_v1()
    snap1 = {**base1, "tests/test_codex_control_plane.py": _sha("codex-pr")}
    plan1 = pub.compute_check_closure(snap1, base1, ownership, checks, pins)
    base1_full = pub.compute_check_closure(base1, base1, ownership, checks, pins)

    journal.record_execution(_make_execution(plan1.checks["dotfiles.codex"], source_commit=merge_m1, base_commit=base_b1, tested_tree=tree_m1))
    journal.record_execution(_make_execution(base1_full.checks["dotfiles.full"], source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("tb1")))

    cand1 = _make_candidate(
        number=505, base_commit=base_b1, head_commit=head_h1,
        tested_commit=merge_m1, tested_tree=tree_m1,
        snapshot_files=snap1, base_files=base1,
    )
    cand2 = _make_candidate(
        number=505, base_commit=base_b1, head_commit=head_h2,
        tested_commit=_oid("merge-m2"), tested_tree=_oid("tree-m2"),
        snapshot_files=snap1, base_files=base1,
    )
    tx.set_open_pulls(REPO, [cand1])
    # Mutate open PRs on the second list_open_pulls call (the freshness recheck).
    tx.queue_next_pulls(REPO, [cand2])

    res = publisher.poll_once()
    assert res["results"][0]["action"] == "aborted_stale_candidate"
    assert len(tx.write_log) == 0


# ---------------------------------------------------------------------------
# 7. Fork/non-owner routing, settled fallback, unsettled hold, anti-shopping
# ---------------------------------------------------------------------------


def test_fork_non_owner_hosted_routing_settled_fallback_unsettled_hold_and_anti_shopping(
    tmp_path: Path,
) -> None:
    publisher, journal, tx, ownership, checks, pins = _make_publisher(tmp_path)
    base_b1 = _oid("base-b1")
    base1 = _base_files_v1()
    base1_full = pub.compute_check_closure(base1, base1, ownership, checks, pins)
    journal.record_execution(
        _make_execution(
            base1_full.checks["dotfiles.full"],
            source_commit=base_b1,
            base_commit=base_b1,
            tested_tree=_oid("tb1"),
            executor_trust="hosted-github-actions",
            platform="linux/amd64",
            producer=PRODUCER_HOSTED,
        )
    )

    snap_fork = {**base1, "tests/test_codex_control_plane.py": _sha("fork-pr")}
    snap_unsettled = {**base1, "tests/test_codex_control_plane.py": _sha("unsettled-pr")}
    snap_settled = {**base1, "tests/test_codex_control_plane.py": _sha("settled-pr")}
    snap_failed = {**base1, "tests/test_codex_control_plane.py": _sha("failed-pr")}

    plan_failed = pub.compute_check_closure(snap_failed, base1, ownership, checks, pins)
    # Record a genuine local check failure for PR 604.
    journal.record_execution(
        _make_execution(
            plan_failed.checks["dotfiles.codex"],
            source_commit=_oid("m-fail"),
            base_commit=base_b1,
            tested_tree=_oid("t-fail"),
            status="failed",
        )
    )

    tx.set_open_pulls(
        REPO,
        [
            # 601: Fork / non-owner -> routes directly to hosted-github-actions
            _make_candidate(
                number=601, actor=OTHER_ACTOR, is_fork=True,
                base_commit=base_b1, head_commit=_oid("h-fork"),
                tested_commit=_oid("m-fork"), tested_tree=_oid("t-fork"),
                snapshot_files=snap_fork, base_files=base1,
            ),
            # 602: Owner PR, local unavailable, ownership UNSETTLED -> hold pending, NO hosted demand
            _make_candidate(
                number=602, actor=OWNER_ACTOR, is_fork=False,
                base_commit=base_b1, head_commit=_oid("h-unset"),
                tested_commit=_oid("m-unset"), tested_tree=_oid("t-unset"),
                snapshot_files=snap_unsettled, base_files=base1,
                local_execution_available=False, local_ownership_settled=False,
            ),
            # 603: Owner PR, local unavailable, ownership SETTLED -> route to hosted-github-actions
            _make_candidate(
                number=603, actor=OWNER_ACTOR, is_fork=False,
                base_commit=base_b1, head_commit=_oid("h-set"),
                tested_commit=_oid("m-set"), tested_tree=_oid("t-set"),
                snapshot_files=snap_settled, base_files=base1,
                local_execution_available=False, local_ownership_settled=True,
            ),
            # 604: Owner PR with GENUINE check failure + local unavailable + settled -> failure, NO hosted shopping!
            _make_candidate(
                number=604, actor=OWNER_ACTOR, is_fork=False,
                base_commit=base_b1, head_commit=_oid("h-fail"),
                tested_commit=_oid("m-fail"), tested_tree=_oid("t-fail"),
                snapshot_files=snap_failed, base_files=base1,
                local_execution_available=False, local_ownership_settled=True,
            ),
        ],
    )

    summary = publisher.poll_once()
    by_pr = {item["pr_number"]: item for item in summary["results"]}

    assert by_pr[601]["state"] == "pending"
    assert by_pr[602]["state"] == "pending"
    assert by_pr[602]["reason"] == "local_ownership_unsettled"
    assert by_pr[603]["state"] == "pending"
    assert by_pr[604]["state"] == "failure"
    assert by_pr[604]["reason"] == "check_failed"

    # Verify exact demands created: ONLY PR 601 and PR 603 on hosted-github-actions;
    # ZERO demands for PR 602 (unsettled) and ZERO demands for PR 604 (anti-shopping)!
    demands_by_observer = {
        obs: d["lane"]
        for d in journal.check_demands.values()
        for obs in d["observers"]
    }
    assert demands_by_observer == {
        "pr:601": "hosted-github-actions",
        "pr:603": "hosted-github-actions",
    }
    assert summary["telemetry"]["hosted_fallbacks"] == 2
    assert tx.read_commit_statuses(REPO, _oid("h-fail"))[-1].state == "failure"


# ---------------------------------------------------------------------------
# 8. CIIdentityConfig, 0600 token_file enforcement, secret isolation, CLI
# ---------------------------------------------------------------------------


def test_token_file_permissions_isolation_and_zero_secret_leakage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GH_TOKEN", "ghp_ambient_must_never_be_read")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_ambient_must_never_be_read_2")

    # Config without token_file NEVER falls back to ambient GH_TOKEN / GITHUB_TOKEN.
    cfg_no_token = _make_config(tmp_path)
    assert cfg_no_token.load_token() is None

    # World/group-readable token file (0644) is rejected on load.
    bad_token = tmp_path / "bad.token"
    bad_token.write_text(SECRET_TOKEN + "\n", encoding="utf-8")
    os.chmod(bad_token, 0o644)
    with pytest.raises(pub.ConfigError, match="token_file_permissions"):
        _make_config(tmp_path, token_file=bad_token)

    # Symlink token file is rejected on load.
    good_token = tmp_path / "ci.token"
    good_token.write_text(SECRET_TOKEN + "\n", encoding="utf-8")
    os.chmod(good_token, 0o600)
    link_token = tmp_path / "link.token"
    link_token.symlink_to(good_token)
    with pytest.raises(pub.ConfigError, match="token_file_invalid"):
        _make_config(tmp_path, token_file=link_token)

    # Valid 0600 token file succeeds and never leaks into repr / sanitized dict / CLI output.
    cfg = _make_config(tmp_path, token_file=good_token)
    assert cfg.load_token() == SECRET_TOKEN
    assert SECRET_TOKEN not in repr(cfg)
    assert SECRET_TOKEN not in json.dumps(cfg.to_sanitized_dict())
    assert str(good_token) not in json.dumps(cfg.to_sanitized_dict())

    # Unknown config field rejected (closed schema).
    with pytest.raises(pub.ConfigError, match="invalid_config_schema"):
        pub.CIIdentityConfig.from_dict({
            "schema_version": 1,
            "repository": REPO,
            "forge": "github",
            "api_base_url": "https://api.github.com",
            "owner_actors": [OWNER_ACTOR],
            "permitted_lanes": ["local-owner-podman"],
            "producer_binding": {"kind": "github_app", "producer_id": PRODUCER_LOCAL, "app_id": 1},
            "unexpected_field": True,
        })

    # HTTP (non-HTTPS) or embedded credentials in api_base_url rejected.
    with pytest.raises(pub.ConfigError, match="invalid_api_base_url"):
        pub.CIIdentityConfig.from_dict({
            "schema_version": 1,
            "repository": REPO,
            "forge": "github",
            "api_base_url": f"https://user:{SECRET_TOKEN}@api.github.com",
            "owner_actors": [OWNER_ACTOR],
            "permitted_lanes": ["local-owner-podman"],
            "producer_binding": {"kind": "github_app", "producer_id": PRODUCER_LOCAL, "app_id": 1},
        })

    # Forge / producer kind mismatch rejected.
    with pytest.raises(pub.ConfigError, match="invalid_producer_binding"):
        _make_config(
            tmp_path,
            forge="forgejo",
            producer_binding={"kind": "github_app", "producer_id": PRODUCER_LOCAL, "app_id": 1},
        )

    # Atomic 0600 journal file creation & CLI --once --dry-run sanitized output.
    cfg_path = tmp_path / "identity.json"
    cfg_path.write_text(
        json.dumps(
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
                    "app_id": 424242,
                },
                "token_file": str(good_token),
            }
        ),
        encoding="utf-8",
    )
    journal_path = tmp_path / "journal.json"
    exit_code = pub.main(
        ["--config", str(cfg_path), "--journal", str(journal_path), "--dry-run", "--once"]
    )
    assert exit_code == 0
    captured = capsys.readouterr()
    assert SECRET_TOKEN not in captured.out
    assert SECRET_TOKEN not in captured.err
    assert "api.github.com" not in captured.out
    payload = json.loads(captured.out)
    assert payload["ok"] is True
    assert payload["dry_run"] is True
    assert payload["repository"] == REPO
    assert set(payload["telemetry"]) == {
        "zero_execution_prs",
        "reused_checks",
        "executed_checks",
        "base_full_runs",
        "superseded_decisions",
        "hosted_fallbacks",
        "uncertain_write_recoveries",
    }
    mode = stat.S_IMODE(journal_path.stat().st_mode)
    assert mode == 0o600
    assert SECRET_TOKEN not in journal_path.read_text(encoding="utf-8")


def test_urllib_forge_transport_maps_5xx_to_uncertain_write_without_leaking_token(
    tmp_path: Path,
) -> None:
    token_path = tmp_path / "ci.token"
    token_path.write_text(SECRET_TOKEN + "\n", encoding="utf-8")
    os.chmod(token_path, 0o600)
    cfg = _make_config(tmp_path, token_file=token_path)

    captured_headers: dict[str, str] = {}

    def fake_opener(request: Any, timeout: float = 15.0) -> Any:
        captured_headers.update(dict(request.header_items()))
        raise urllib.error.HTTPError(
            request.full_url,
            503,
            f"Service Unavailable token={SECRET_TOKEN}",
            hdrs=email.message.Message(),
            fp=io.BytesIO(b"upstream timeout"),
        )

    transport = pub.UrllibForgeTransport(cfg, opener=fake_opener)
    with pytest.raises(pub.UncertainWriteError) as exc_info:
        transport.create_commit_status(
            REPO,
            _oid("h1"),
            pub.StatusPayload(
                context="dotfiles-ci/decision",
                state="success",
                description=f"cv-decision:{_sha('d1')} verified",
                decision_digest=_sha("d1"),
            ),
        )
    assert SECRET_TOKEN not in str(exc_info.value)
    assert captured_headers.get("Authorization") == f"Bearer {SECRET_TOKEN}"


def test_forgejo_urllib_transport_readback_and_status_creation(tmp_path: Path) -> None:
    token_path = tmp_path / "forgejo.token"
    token_path.write_text(SECRET_TOKEN + "\n", encoding="utf-8")
    os.chmod(token_path, 0o600)
    cfg = _make_config(
        tmp_path,
        forge="forgejo",
        token_file=token_path,
        producer_binding={
            "kind": "forgejo_machine_account",
            "producer_id": "ci-bot",
        },
    )
    digest = _sha("forgejo-decision")
    seen_requests: list[tuple[str, str, str | None]] = []

    class _FakeResp:
        def __init__(self, payload: Any) -> None:
            self._raw = json.dumps(payload).encode("utf-8")

        def read(self, _n: int = -1) -> bytes:
            return self._raw

        def __enter__(self) -> _FakeResp:
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    def fake_opener(request: Any, timeout: float = 15.0) -> _FakeResp:
        headers = dict(request.header_items())
        seen_requests.append((request.get_method(), request.full_url, headers.get("Authorization")))
        if request.get_method() == "GET" and "/statuses" in request.full_url:
            return _FakeResp(
                [
                    {
                        "context": "dotfiles-ci/decision",
                        "status": "success",
                        "description": f"cv-decision:{digest} verified",
                        "creator": {"login": "ci-bot"},
                    }
                ]
            )
        return _FakeResp({"status": "success", "description": f"cv-decision:{digest} verified"})

    tx = pub.UrllibForgeTransport(cfg, opener=fake_opener)
    statuses = tx.read_commit_statuses(REPO, _oid("h-fj"))
    assert len(statuses) == 1
    assert statuses[0].state == "success"
    assert statuses[0].producer_id == "ci-bot"
    assert statuses[0].decision_digest == digest
    assert seen_requests[0][1].endswith(f"/api/v1/repos/{REPO}/commits/{_oid('h-fj')}/statuses")
    assert seen_requests[0][2] == f"token {SECRET_TOKEN}"

    created = tx.create_commit_status(
        REPO,
        _oid("h-fj"),
        pub.StatusPayload(
            context="dotfiles-ci/decision",
            state="success",
            description=f"cv-decision:{digest} verified",
            decision_digest=digest,
        ),
    )
    assert created.decision_digest == digest
    assert seen_requests[1][0] == "POST"


def test_uncertain_write_holds_when_readback_unavailable_and_fork_rejects_local_exec(
    tmp_path: Path,
) -> None:
    class _FlakyReadTransport(pub.InMemoryForgeTransport):
        def __init__(self) -> None:
            super().__init__(fail_next_write="dropped_uncertain")
            self.fail_reads = False

        def read_commit_statuses(
            self, repository: str, commit_sha: str
        ) -> list[pub.CommitStatusRecord]:
            if self.fail_reads:
                raise pub.TransportError("forge_network_error")
            return super().read_commit_statuses(repository, commit_sha)

    tx = _FlakyReadTransport()
    publisher, journal, tx_ref, ownership, checks, pins = _make_publisher(tmp_path, transport=tx)
    assert tx_ref is tx

    base_b1 = _oid("base-b1")
    head_h1 = _oid("head-h1")
    merge_m1 = _oid("merge-m1")
    tree_m1 = _oid("tree-m1")
    base1 = _base_files_v1()
    snap1 = {**base1, "tests/test_codex_control_plane.py": _sha("codex-pr")}
    plan1 = pub.compute_check_closure(snap1, base1, ownership, checks, pins)
    base1_full = pub.compute_check_closure(base1, base1, ownership, checks, pins)

    journal.record_execution(_make_execution(plan1.checks["dotfiles.codex"], source_commit=merge_m1, base_commit=base_b1, tested_tree=tree_m1))
    journal.record_execution(_make_execution(base1_full.checks["dotfiles.full"], source_commit=base_b1, base_commit=base_b1, tested_tree=_oid("tb1")))

    tx.set_open_pulls(
        REPO,
        [
            _make_candidate(
                number=701,
                base_commit=base_b1,
                head_commit=head_h1,
                tested_commit=merge_m1,
                tested_tree=tree_m1,
                snapshot_files=snap1,
                base_files=base1,
            )
        ],
    )
    assert publisher.poll_once()["results"][0]["action"] == "uncertain_write"
    assert len(tx.write_log) == 1

    # Readback unavailable -> MUST hold uncertain write without retrying!
    tx.fail_reads = True
    held = publisher.poll_once()
    assert held["results"][0]["action"] == "held_uncertain_write"
    assert len(tx.write_log) == 1
    assert len(journal.uncertain_writes) == 1

    # Fork PR MUST ignore local-owner-podman PR execution and accept hosted-github-actions execution.
    tx.fail_reads = False
    snap_fork = {**base1, "tests/test_codex_control_plane.py": _sha("fork-only")}
    plan_fork = pub.compute_check_closure(snap_fork, base1, ownership, checks, pins)
    # Local execution on the fork commit must NOT qualify it.
    journal.record_execution(
        _make_execution(
            plan_fork.checks["dotfiles.codex"],
            source_commit=_oid("m-fork2"),
            base_commit=base_b1,
            tested_tree=_oid("t-fork2"),
            executor_trust="local-owner-podman",
            platform="linux/arm64",
        )
    )
    tx.set_open_pulls(
        REPO,
        [
            _make_candidate(
                number=702,
                actor=OTHER_ACTOR,
                is_fork=True,
                base_commit=base_b1,
                head_commit=_oid("h-fork2"),
                tested_commit=_oid("m-fork2"),
                tested_tree=_oid("t-fork2"),
                snapshot_files=snap_fork,
                base_files=base1,
            )
        ],
    )
    fork_pending = publisher.poll_once()
    assert fork_pending["results"][0]["state"] == "pending"

    # Once hosted execution passes, fork PR qualifies (even with local base full on main).
    journal.record_execution(
        _make_execution(
            plan_fork.checks["dotfiles.codex"],
            source_commit=_oid("m-fork2"),
            base_commit=base_b1,
            tested_tree=_oid("t-fork2"),
            executor_trust="hosted-github-actions",
            platform="linux/amd64",
            producer=PRODUCER_HOSTED,
            run_id="run-hosted",
        )
    )
    fork_green = publisher.poll_once()
    assert fork_green["results"][0]["state"] == "success"


def test_equivalence_proof_refusals_and_journal_security_guards(tmp_path: Path) -> None:
    ownership = _load_repo_ownership()
    checks = _load_repo_check_definitions()
    pins = _load_repo_toolchain_pins()
    base1 = _base_files_v1()
    snap1 = {**base1, "tests/test_codex_control_plane.py": _sha("codex-pr")}
    plan1 = pub.compute_check_closure(snap1, base1, ownership, checks, pins)
    closure = plan1.checks["dotfiles.codex"]

    passing_exec = _make_execution(
        closure,
        source_commit=_oid("m1"),
        base_commit=_oid("b1"),
        tested_tree=_oid("t1"),
        platform="linux/arm64",
    )

    # Platform mismatch (arm64 vs amd64) refuses equivalence proof.
    with pytest.raises(cdr.DecisionRefused, match="platform_mismatch"):
        pub.build_equivalence_proof(
            passing_exec,
            closure,
            candidate_tree=_oid("t2"),
            candidate_base=_oid("b2"),
            platform="linux/amd64",
            trusted_producers=(PRODUCER_LOCAL,),
        )

    # Untrusted producer refuses equivalence proof.
    with pytest.raises(cdr.DecisionRefused, match="untrusted_producer"):
        pub.build_equivalence_proof(
            passing_exec,
            closure,
            candidate_tree=_oid("t2"),
            candidate_base=_oid("b2"),
            platform="linux/arm64",
            trusted_producers=("other-producer",),
        )

    # Journal rejects world-readable file, symlink, duplicate keys, and bad schema version.
    bad_perm = tmp_path / "bad-perm.json"
    bad_perm.write_text('{"schema_version":1}\n', encoding="utf-8")
    os.chmod(bad_perm, 0o644)
    with pytest.raises(pub.JournalError, match="journal_permissions"):
        pub.PublisherJournal.load(bad_perm)

    good_j = tmp_path / "good.json"
    good_j.write_text('{"schema_version":1}\n', encoding="utf-8")
    os.chmod(good_j, 0o600)
    link_j = tmp_path / "link.json"
    link_j.symlink_to(good_j)
    with pytest.raises(pub.JournalError, match="journal_invalid_file"):
        pub.PublisherJournal.load(link_j)

    dup_j = tmp_path / "dup.json"
    dup_j.write_text('{"schema_version":1,"schema_version":1}\n', encoding="utf-8")
    os.chmod(dup_j, 0o600)
    with pytest.raises(pub.JournalError, match="journal_corrupt_json"):
        pub.PublisherJournal.load(dup_j)

    bad_schema_j = tmp_path / "bad-schema.json"
    bad_schema_j.write_text('{"schema_version":99}\n', encoding="utf-8")
    os.chmod(bad_schema_j, 0o600)
    with pytest.raises(pub.JournalError, match="journal_unsupported_schema"):
        pub.PublisherJournal.load(bad_schema_j)
