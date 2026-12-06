"""Exercise the post-lock lifecycle event as an offline fixture."""

from dataclasses import replace
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.checkpoint import CheckpointApproval, GateCommit, consume_gate_commit
from engineering_ticket_upkeep.core import ApprovedDescription, Coordinator
from engineering_ticket_upkeep.declaration import DiscoveryApproval, load_declaration
from test_engineering_ticket_declaration import ISSUES, SOURCE, WORK, write
from test_engineering_ticket_offline_entry import FakeTracker, git
from test_engineering_ticket_render import TASK, approval, artifact


@pytest.fixture
def checkpoint(tmp_path):
    root = tmp_path / "consumer"
    root.mkdir()
    write(root)
    payload = artifact(TASK)
    artifact_file = root / "approved.json"
    artifact_file.write_bytes(payload)
    git(root, "init", "-q")
    git(root, "add", "AGENTS.md", "dbsctr-tracker.toml", "approved.json")
    git(root, "commit", "-qm", "Synthetic Gate Commit")
    event = GateCommit(root, "synthetic-cycle", git(root, "rev-parse", "HEAD"), ("review_integrate",))
    auth = CheckpointApproval(
        event.cycle,
        ApprovedDescription(DiscoveryApproval(load_declaration(root), (WORK,)), approval({"spec": payload})),
        (("spec", "approved.json"),),
    )
    return event, auth, Coordinator(tmp_path / "journal.sqlite"), FakeTracker()


def test_post_lock_event_uses_committed_bytes_and_only_the_injected_fake(checkpoint):
    event, auth, coordinator, tracker = checkpoint
    # A working-copy artifact is outside the Gate Commit's evidence.
    (event.worktree / "approved.json").write_bytes(artifact({**TASK, "scope": "Dirty content"}))
    for _ in range(2):
        assert consume_gate_commit(
            event, auth, WORK, SOURCE, (ISSUES,), coordinator, tracker, enabled=True,
        ) == WORK.issue_key
    assert tracker.calls == [
        ("search", WORK.work_id), ("read", "FAKE-1"), ("replace_description", "FAKE-1"),
        ("search", WORK.work_id), ("read", "FAKE-1"),
    ]
    assert "Only the fixture." in tracker.issue.description
    assert "Dirty content" not in tracker.issue.description
    assert (tracker.comments, tracker.status, tracker.labels) == (["Human feedback"], "Open", ["unrelated"])


@pytest.mark.parametrize("case", [
    "disabled", "ambiguous", "unapproved", "wrong_cycle", "wrong_work", "changed_blob",
    "stale_checkpoint", "duplicate_mapping", "unsafe_path", "symlink_blob",
])
def test_checkpoint_refusal_makes_no_tracker_calls(checkpoint, case):
    event, auth, coordinator, tracker = checkpoint
    request = WORK
    targets = (ISSUES,)
    if case == "ambiguous":
        targets = (ISSUES, ISSUES)
    elif case == "unapproved":
        auth = None
    elif case == "wrong_cycle":
        event = replace(event, cycle="unapproved-cycle")
    elif case == "wrong_work":
        request = replace(request, work_id="synthetic/other-work")
    elif case in {"changed_blob", "stale_checkpoint", "symlink_blob"}:
        path = event.worktree / "approved.json"
        if case == "symlink_blob":
            path.unlink()
            path.symlink_to("AGENTS.md")
        else:
            path.write_bytes(artifact({**TASK, "scope": "Changed content"}))
        git(event.worktree, "add", "approved.json")
        git(event.worktree, "commit", "-qm", "Synthetic successor")
        if case != "stale_checkpoint":
            event = replace(event, head=git(event.worktree, "rev-parse", "HEAD"))
    elif case == "duplicate_mapping":
        auth = replace(auth, artifact_paths=auth.artifact_paths * 2)
    elif case == "unsafe_path":
        auth = replace(auth, artifact_paths=(("spec", "../approved.json"),))
    assert consume_gate_commit(
        event, auth, request, SOURCE, targets, coordinator, tracker, enabled=case != "disabled",
    ) == "held"
    assert tracker.calls == []
