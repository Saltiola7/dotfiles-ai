"""Forgejo issue readback qualification with an injected fake and no board port."""

from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.core import Approval, ApprovedDescription, Coordinator, Coverage, Issue, TrackerUnavailable
from engineering_ticket_upkeep.declaration import DiscoveryApproval, VerifiedTarget, load_declaration
from engineering_ticket_upkeep.forgejo_readback import NativeIssue, project_raw_issue
from test_engineering_ticket_declaration import JIRA_DECLARATION, SOURCE, WORK, write
from test_engineering_ticket_offline_entry import FakeTracker, FixtureGitFallback, git
from test_engineering_ticket_render import TASK, approval, artifact


NATIVE = NativeIssue("https://forge.example.invalid", "synthetic/consumer", 701, 17, 142)
REPO_URL = f"{NATIVE.origin}/api/v1/repos/{NATIVE.repository}"
ISSUE_URL = f"{REPO_URL}/issues/{NATIVE.number}"
BODY = (
    "## Outcome\n\nProject the approved work.\n\n"
    "## Scope\n\nOnly the fixture.\n\n"
    "## Acceptance criteria\n\n- Given approved input, render it.\n\n"
    "## Dependencies and risks\n\nSee [artifact](https://example.invalid/one) and `literal`.\n"
)


def response():
    return {
        "url": ISSUE_URL, "id": NATIVE.issue_id, "number": NATIVE.number,
        "repository": {"id": NATIVE.repository_id, "full_name": NATIVE.repository,
                       "owner": "synthetic", "name": "consumer"},
        "pull_request": None, "body": BODY,
    }


class ReadbackTracker(FakeTracker):
    def __init__(self):
        super().__init__()
        self.payload = json.dumps(response()).encode()
        self.response_url = ISSUE_URL
        self.response_status = 200
        self.repository_id = NATIVE.repository_id

    def read(self, key):
        self.calls.append(("read", key))
        if key != WORK.issue_key:
            raise TrackerUnavailable("unexpected synthetic key")
        try:
            body = project_raw_issue(
                self.payload, response_status=self.response_status, response_url=self.response_url,
                verified_repository_id=self.repository_id, expected=NATIVE,
            )
        except ValueError as error:
            raise TrackerUnavailable(str(error)) from error
        return Issue(key, "unqualified-revision", body)

    def replace_description(self, key, revision, description):
        pytest.fail("this readback fixture grants no edit capability")


@pytest.fixture
def binding(tmp_path):
    declaration = JIRA_DECLARATION.split("[planning]")[0].replace(
        'provider = "jira"', 'provider = "forgejo"'
    ).replace('project_id = "10001"', 'repository = "synthetic/consumer"')
    declaration = declaration.replace("https://jira.example.invalid", NATIVE.origin)
    root = tmp_path / "consumer"
    root.mkdir()
    write(root, declaration)
    parsed = load_declaration(root)
    issues = VerifiedTarget("issues", replace(parsed.destination, board_id=None))
    board = VerifiedTarget("planning", parsed.destination)
    tracker = ReadbackTracker()
    tracker.destination = issues.destination.issue_identity()
    return root, Coordinator(tmp_path / "journal"), parsed, issues, board, tracker


def test_exact_body_is_noop_and_board_identity_never_substitutes(binding):
    root, coordinator, declaration, issues, board, tracker = binding
    scope = replace(WORK, work_id="synthetic/work")
    artifacts = {"spec": artifact({
        **TASK, "dependencies_and_risks": "See [artifact](https://example.invalid/one) and `literal`.",
    })}
    authorization = ApprovedDescription(DiscoveryApproval(declaration, (scope,)), approval(artifacts))
    for targets in ((board,), (issues, issues), (replace(issues, destination=replace(
        issues.destination, repository="synthetic/other",
    )),)):
        assert coordinator.upkeep_approved_description(
            root, SOURCE, targets, authorization, scope, artifacts, tracker, enabled=True,
        ) == "held"
        assert tracker.calls == []
    for _ in range(2):
        assert coordinator.upkeep_approved_description(
            root, SOURCE, (issues,), authorization, scope, artifacts, tracker, enabled=True,
        ) == scope.issue_key
    assert tracker.calls == [("search", scope.work_id), ("read", scope.issue_key)] * 2
    assert tracker.comments == ["Human feedback"] and tracker.status == "Open"


@pytest.mark.parametrize("case", [
    "repo_id", "nested_repo_id", "repo_name", "repo_owner", "repo_full_name",
    "response_url", "issue_url", "number", "issue_id", "null_body", "duplicate_nested",
    "missing_pr_marker", "pull_request", "unavailable", "rendered_only", "duplicate", "coverage", "wrong_destination", "href",
])
def test_ambiguous_or_nonmatching_read_keeps_fallback(binding, case):
    root, coordinator, _, _, _, tracker = binding
    git(root, "init", "-q")
    git(root, "add", "AGENTS.md", "dbsctr-tracker.toml")
    git(root, "commit", "-qm", "Synthetic base")
    # Stress the shared recovery port only. Forgejo receives no production fallback grant.
    fallback = FixtureGitFallback(root, root / "pending")
    request = Approval(tracker.destination, "synthetic/work", BODY)
    tracker.issue = None
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    head = git(root, "rev-parse", "HEAD")
    payload = response()
    if case == "repo_id":
        tracker.repository_id += 1
    elif case == "unavailable":
        tracker.response_status = 404
    elif case == "nested_repo_id":
        payload["repository"]["id"] += 1
    elif case in {"repo_name", "repo_owner", "repo_full_name"}:
        payload["repository"][case.removeprefix("repo_")] = "other"
    elif case == "null_body":
        payload["body"] = None
    elif case == "response_url":
        tracker.response_url = ISSUE_URL.replace(NATIVE.origin, "https://other.example.invalid")
    elif case == "issue_url":
        payload["url"] = ISSUE_URL.replace(NATIVE.origin, "https://other.example.invalid")
    elif case in {"issue_id", "number"}:
        payload["id" if case == "issue_id" else "number"] = 42
    elif case == "missing_pr_marker":
        del payload["pull_request"]
    elif case == "pull_request":
        payload["pull_request"] = {}
    elif case == "rendered_only":
        payload["body_html"] = "<p>Rendered only</p>"
        del payload["body"]
    elif case == "coverage":
        tracker.coverage = Coverage(True, ambiguous=True)
    elif case == "wrong_destination":
        tracker.destination = "wrong-destination"
    elif case == "href":
        payload["body"] = BODY.replace("/one", "/different")
    tracker.payload = json.dumps(payload).encode()
    if case == "duplicate":
        tracker.payload = b'{"id":142,' + tracker.payload[1:]
    if case == "duplicate_nested":
        tracker.payload = tracker.payload.replace(b'"repository": {', b'"repository": {"id": 701,')
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) in {"held", "pending"}
    assert git(root, "rev-parse", "HEAD") == head
    assert len(list((root / "pending").glob("*.md"))) == 1
    assert tracker.calls.count(("create", request.work_id)) == 1

    tracker.destination = request.destination
    tracker.repository_id = NATIVE.repository_id
    tracker.response_url = ISSUE_URL
    tracker.response_status = 200
    tracker.coverage = None
    tracker.payload = json.dumps(response()).encode()
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "FAKE-1"
    assert list((root / "pending").glob("*.md")) == []
