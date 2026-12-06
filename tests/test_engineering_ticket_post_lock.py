"""Qualify the offline post-lock owner and provider capability contract."""

from dataclasses import replace
from pathlib import Path
import sys
from threading import Lock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.checkpoint import CheckpointApproval, GateCommit
from engineering_ticket_upkeep.core import ApprovedDescription
from engineering_ticket_upkeep.declaration import DiscoveryApproval, VerifiedTarget, load_declaration
from engineering_ticket_upkeep.post_lock import (
    Enrollment, IssueAdapterQualification, PostLockOwner, QualifiedAdapter, dispatch_after_gate_commit,
)
from test_engineering_ticket_checkpoint import checkpoint  # noqa: F401
from test_engineering_ticket_declaration import ISSUES, JIRA_DECLARATION, SOURCE, WORK
from test_engineering_ticket_offline_entry import git


@pytest.fixture
def owner_case(checkpoint):
    event, auth, coordinator, tracker = checkpoint
    git(event.worktree, "remote", "add", "origin", f"{SOURCE.origin}/{SOURCE.repository}.git")
    enrollment = Enrollment(event.worktree, SOURCE, (ISSUES,), enabled=True)
    adapter = QualifiedAdapter(IssueAdapterQualification(ISSUES, True, True, True), tracker)
    owner = PostLockOwner((enrollment,), (auth,), (adapter,), coordinator)
    return event, owner, tracker


def test_owner_runs_after_lock_and_uses_only_committed_approval_inputs(owner_case, monkeypatch):
    event, owner, tracker = owner_case
    lock = Lock()
    formal_result = object()
    observed = []
    search = tracker.search

    def checked_search(work_id):
        assert not lock.locked()
        return search(work_id)

    monkeypatch.setattr(tracker, "search", checked_search)
    (event.worktree / "AGENTS.md").write_text("Dirty instructions")
    (event.worktree / "dbsctr-tracker.toml").write_text("invalid =")
    (event.worktree / "approved.json").write_text("Dirty artifact")

    def commit():
        with lock:
            assert tracker.calls == [] or len(tracker.calls) == 3
            return formal_result, event

    def observe(candidate):
        assert not lock.locked()
        result = owner.consume(candidate, WORK)
        observed.append(result)
        return result

    assert dispatch_after_gate_commit(commit, observe) is formal_result
    assert dispatch_after_gate_commit(commit, observe) is formal_result
    assert observed == ["FAKE-1", "FAKE-1"]
    assert tracker.calls.count(("replace_description", "FAKE-1")) == 1
    assert "Only the fixture." in tracker.issue.description
    assert tracker.comments == ["Human feedback"] and tracker.status == "Open"


def test_advisory_failure_preserves_gate_commit_result(owner_case, monkeypatch):
    event, owner, tracker = owner_case
    lock = Lock()
    formal_result = {"head": event.head, "exit_code": 0}
    attempted = []

    def broken_search(work_id):
        assert not lock.locked()
        attempted.append(work_id)
        raise RuntimeError("synthetic adapter failure")

    monkeypatch.setattr(tracker, "search", broken_search)

    def commit():
        with lock:
            return formal_result, event

    assert dispatch_after_gate_commit(commit, lambda item: owner.consume(item, WORK)) is formal_result
    assert attempted == [WORK.work_id]
    assert formal_result == {"head": event.head, "exit_code": 0}


@pytest.mark.parametrize("failure", [
    "no_enrollment", "duplicate_enrollment", "disabled", "no_receipt", "duplicate_receipt",
    "wrong_origin", "duplicate_origin", "rewritten_origin", "receipt_repo_mismatch", "stale",
    "committed_declaration_changed", "ambiguous_target", "no_adapter", "duplicate_adapter",
    "no_exact_lookup", "no_guard", "broad_update", "adapter_identity_mismatch",
])
def test_owner_fails_closed_before_tracker_methods(owner_case, failure):
    event, owner, tracker = owner_case
    enrollment = owner.enrollments[0]
    receipt = owner.receipts[0]
    adapter = owner.adapters[0]
    root = event.worktree
    if failure == "wrong_origin":
        git(root, "remote", "set-url", "origin", f"{SOURCE.origin}/synthetic/elsewhere")
    elif failure == "duplicate_origin":
        git(root, "config", "--add", "remote.origin.url", f"{SOURCE.origin}/{SOURCE.repository}.git")
    elif failure == "rewritten_origin":
        git(root, "config", f"url.https://elsewhere.example.invalid/.insteadOf", f"{SOURCE.origin}/")
    elif failure in {"stale", "committed_declaration_changed"}:
        p = root / "dbsctr-tracker.toml"
        p.write_text(p.read_text().replace('project_id = "10001"', 'project_id = "10002"'))
        git(root, "add", p.name)
        git(root, "commit", "-qm", "Synthetic declaration drift")
        if failure != "stale":
            event = replace(event, head=git(root, "rev-parse", "HEAD"))
    elif failure == "adapter_identity_mismatch":
        tracker.destination = "untrusted adapter identity"

    replacements = {
        "no_enrollment": replace(owner, enrollments=()),
        "duplicate_enrollment": replace(owner, enrollments=(enrollment,) * 2),
        "disabled": replace(owner, enrollments=(replace(enrollment, enabled=False),)),
        "no_receipt": replace(owner, receipts=()),
        "duplicate_receipt": replace(owner, receipts=(receipt,) * 2),
        "receipt_repo_mismatch": replace(owner, enrollments=(
            replace(enrollment, repository=replace(SOURCE, repository="synthetic/elsewhere")),
        )),
        "ambiguous_target": replace(owner, enrollments=(replace(enrollment, targets=(ISSUES,) * 2),)),
        "no_adapter": replace(owner, adapters=()),
        "duplicate_adapter": replace(owner, adapters=(adapter,) * 2),
    }
    owner = replacements.get(failure, owner)
    capability = {
        "no_exact_lookup": "exact_lookup", "no_guard": "guarded_replace", "broad_update": "description_only",
    }.get(failure)
    if capability:
        owner = replace(owner, adapters=(replace(
            adapter, qualification=replace(adapter.qualification, **{capability: False}),
        ),))
    assert owner.consume(event, WORK) == "held"
    assert tracker.calls == []


@pytest.mark.parametrize("provider", ["jira", "github", "forgejo"])
def test_exact_issue_capability_contract_without_board_verification(owner_case, provider):
    event, owner, tracker = owner_case
    p = event.worktree / "dbsctr-tracker.toml"
    declaration = JIRA_DECLARATION
    if provider != "jira":
        declaration = declaration.split("[planning]")[0].replace(
            'provider = "jira"', f'provider = "{provider}"'
        ).replace('project_id = "10001"\nboard_id = "20001"', 'repository = "synthetic/target"\nboard_id = "20001"')
        p.write_text(declaration)
        git(event.worktree, "add", p.name)
        git(event.worktree, "commit", "-qm", "Synthetic provider declaration")
        event = replace(event, head=git(event.worktree, "rev-parse", "HEAD"))
    parsed = load_declaration(event.worktree)
    target = VerifiedTarget("issues", replace(parsed.destination, board_id=None))
    receipt = owner.receipts[0]
    rendering = receipt.description.rendering
    owner = replace(
        owner,
        enrollments=(replace(owner.enrollments[0], targets=(target,)),),
        receipts=(CheckpointApproval(event.cycle, ApprovedDescription(
            DiscoveryApproval(parsed, (WORK,)), rendering,
        ), receipt.artifact_paths),),
        adapters=(QualifiedAdapter(IssueAdapterQualification(target, True, True, True), tracker),),
    )
    tracker.destination = target.destination.issue_identity()
    assert owner.consume(event, WORK) == "FAKE-1"
    assert tracker.calls.count(("replace_description", "FAKE-1")) == 1


def test_post_lock_qualification_grants_no_create_capability(owner_case):
    event, owner, tracker = owner_case
    request = replace(WORK, issue_key=None)
    receipt = owner.receipts[0]
    description = replace(
        receipt.description, discovery=replace(receipt.description.discovery, scope=(request,)),
    )
    owner = replace(owner, receipts=(replace(receipt, description=description),))
    assert owner.consume(event, request) == "held"
    assert tracker.calls == []
