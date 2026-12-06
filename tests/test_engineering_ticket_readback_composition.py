"""Provider isolation with identical work IDs and canonical descriptions."""

import json

import pytest

import test_engineering_ticket_forgejo_readback as forgejo
import test_engineering_ticket_github_readback as github
import test_engineering_ticket_jira_readback as jira
from test_engineering_ticket_offline_entry import FixtureGitFallback, git
from engineering_ticket_upkeep.core import Approval, Coordinator, Coverage
from engineering_ticket_upkeep.declaration import Destination


@pytest.mark.parametrize(("expected", "foreign"), [
    ("jira", "github"), ("jira", "forgejo"),
    ("github", "jira"), ("github", "forgejo"),
    ("forgejo", "jira"), ("forgejo", "github"),
])
def test_foreign_destination_and_raw_response_cannot_retire_fallback(tmp_path, expected, foreign):
    markdown = jira.MARKDOWN
    trackers = {
        "jira": jira.RawFake(jira.equivalent(), discovery=False),
        "github": github.ReadbackTracker(),
        "forgejo": forgejo.ReadbackTracker(),
    }
    destinations = {
        "jira": Destination("jira", jira.NATIVE.site, project_id=jira.NATIVE.project_id),
        "github": Destination("github", "https://github.com", repository=github.NATIVE.repository),
        "forgejo": Destination("forgejo", forgejo.NATIVE.origin, repository=forgejo.NATIVE.repository),
    }
    payloads = {
        "jira": jira.raw_response(jira.equivalent()),
        "github": {**github.response(), "body": markdown},
        "forgejo": {**forgejo.response(), "body": markdown},
    }
    for provider, adapter in trackers.items():
        adapter.destination = destinations[provider].issue_identity()
        if isinstance(adapter, (github.ReadbackTracker, forgejo.ReadbackTracker)):
            adapter.coverage = Coverage(True)

    git(tmp_path, "init", "-q")
    git(tmp_path, "commit", "--allow-empty", "-qm", "Synthetic base")
    coordinator = Coordinator(tmp_path / "journal")
    fallback = FixtureGitFallback(tmp_path, tmp_path / "pending")
    tracker = trackers[expected]
    request = Approval(tracker.destination, "synthetic/shared", markdown)
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    if not isinstance(tracker, jira.RawFake):
        tracker.coverage = Coverage(True, (tracker.issue,))
    pending_head = git(tmp_path, "rev-parse", "HEAD")
    assert fallback.file(request).is_file()

    assert coordinator.upkeep(request, trackers[foreign], enabled=True, fallback=fallback) == "held"
    tracker.payload = json.dumps(payloads[foreign]).encode()
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    assert git(tmp_path, "rev-parse", "HEAD") == pending_head
    assert fallback.file(request).is_file()

    tracker.payload = json.dumps(payloads[expected]).encode()
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "FAKE-1"
    assert not fallback.file(request).exists()
    if isinstance(tracker, jira.RawFake):
        assert tracker.writes == 0
    else:
        assert tracker.calls.count(("create", request.work_id)) == 1
