"""Exercise approval, rendering and reconciliation through one coordinator."""

from collections.abc import Callable, Mapping
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from typing import TypedDict

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.core import (
    Approval, ApprovedDescription, Coordinator, Coverage, Fallback, Issue, TrackerUnavailable,
)
from engineering_ticket_upkeep.declaration import (
    DiscoveryApproval, Repository, VerifiedTarget, WorkScope, load_declaration,
)
from test_engineering_ticket_declaration import ISSUES, SOURCE, WORK, write
from test_engineering_ticket_render import TASK, approval, artifact


class FakeTracker:
    def __init__(self):
        self.destination = ISSUES.destination.issue_identity()
        self.issue = Issue("FAKE-1", "1", "Human description")
        self.comments = ["Human feedback"]
        self.status = "Open"
        self.labels = ["unrelated"]
        self.calls = []
        self.coverage = None
        self.outage = False
        self.stale_once = False

    def search(self, work_id):
        self.calls.append(("search", work_id))
        if self.outage:
            raise TrackerUnavailable
        if self.coverage is not None:
            return self.coverage
        return Coverage(True, (self.issue,) if self.issue else ())

    def create(self, work_id, description):
        self.calls.append(("create", work_id))
        self.issue = Issue("FAKE-1", "1", description)
        raise TimeoutError

    def read(self, key):
        self.calls.append(("read", key))
        assert self.issue is not None
        return self.issue

    def replace_description(self, key, revision, description):
        self.calls.append(("replace_description", key))
        assert self.issue and self.issue.key == key and self.issue.revision == revision
        if self.stale_once:
            self.issue = replace(self.issue, revision="2", description="Concurrent hand edit")
            self.stale_once = False
            return False
        self.issue = replace(self.issue, revision="3", description=description)
        return True


def git(root, *args):
    return subprocess.check_output(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
        cwd=root, text=True,
        env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
    ).strip()


class FixtureGitFallback:
    """Test port using real commits inside a disposable repository."""

    def __init__(self, root, directory):
        self.root = root
        self.directory = directory

    def file(self, approval: Approval) -> Path:
        # A stable filename includes the destination, without exposing it.
        identity = sha256(f"{approval.destination}\x00{approval.work_id}".encode()).hexdigest()
        return self.directory / f"{identity}.md"

    def retain(self, approval):
        path = self.file(approval)
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Pending Jira reconciliation\n", encoding="utf-8")
        relative = str(path.relative_to(self.root))
        git(self.root, "add", "--", relative)
        git(self.root, "commit", "--only", "-qm", "Retain synthetic fallback", "--", relative)

    def remove(self, approval):
        path = self.file(approval)
        if not path.exists():
            return
        relative = str(path.relative_to(self.root))
        git(self.root, "rm", "--", relative)
        git(self.root, "commit", "--only", "-qm", "Remove verified synthetic fallback", "--", relative)


@pytest.fixture
def entry(tmp_path):
    root = tmp_path / "consumer"
    root.mkdir()
    write(root)
    request = replace(WORK, work_id="synthetic/work")
    artifacts = {"spec": artifact(TASK)}
    authorization = ApprovedDescription(
        DiscoveryApproval(load_declaration(root), (request,)), approval(artifacts),
    )
    journal = tmp_path / "intent.sqlite"
    tracker = FakeTracker()

    def invoke(
        *, repository: Repository = SOURCE, verified_targets: tuple[VerifiedTarget, ...] = (ISSUES,),
        authorization: ApprovedDescription | None = authorization, request: WorkScope = request,
        artifacts: Mapping[str, bytes] = artifacts,
        fallback_factory: Callable[[Path], Fallback] | None = None,
    ):
        return Coordinator(journal).upkeep_approved_description(
            root, repository, verified_targets, authorization, request, artifacts, tracker,
            enabled=True, fallback_factory=fallback_factory,
        )

    return root, authorization, request, artifacts, tracker, invoke


def test_coordinator_updates_full_description_idempotently_after_base_movement(entry):
    root, _, request, _, tracker, invoke = entry
    git(root, "init", "-q")
    git(root, "add", "AGENTS.md", "dbsctr-tracker.toml")
    git(root, "commit", "-qm", "Synthetic approval base")
    before = git(root, "rev-parse", "HEAD")
    assert invoke() == request.issue_key
    git(root, "commit", "--allow-empty", "-qm", "Synthetic base advances")
    assert git(root, "rev-parse", "HEAD") != before
    assert invoke() == request.issue_key
    assert tracker.issue.description == (
        "## Outcome\n\nProject the approved work.\n\n"
        "## Scope\n\nOnly the fixture.\n\n"
        "## Acceptance criteria\n\n- Given approved input, render it.\n\n"
        "## Dependencies and risks\n\nNo synthetic dependencies.\n"
    )
    assert tracker.calls.count(("replace_description", "FAKE-1")) == 1
    assert (tracker.comments, tracker.status, tracker.labels) == (["Human feedback"], "Open", ["unrelated"])


def test_default_off_calls_no_adapter(entry):
    root, authorization, request, artifacts, tracker, _ = entry
    coordinator = Coordinator(root.parent / "intent.sqlite")
    assert coordinator.upkeep_approved_description(
        root, SOURCE, (ISSUES,), authorization, request, artifacts, tracker,
    ) == "held"
    assert tracker.calls == []


class InvalidOverrides(TypedDict, total=False):
    authorization: ApprovedDescription | None
    repository: Repository
    verified_targets: tuple[VerifiedTarget, ...]
    request: WorkScope
    artifacts: Mapping[str, bytes]


@pytest.mark.parametrize("invalid", [
    "missing_approval", "wrong_repo", "ambiguous_target", "wrong_adapter", "wrong_work",
    "wrong_issue", "wrong_field", "stale_artifact", "wrong_render_work", "bad_declaration",
])
def test_invalid_or_mismatched_inputs_make_zero_adapter_calls(entry, invalid):
    root, authorization, request, _, tracker, invoke = entry
    options: dict[str, InvalidOverrides] = {
        "missing_approval": {"authorization": None},
        "wrong_repo": {"repository": replace(SOURCE, repository="synthetic/elsewhere")},
        "ambiguous_target": {"verified_targets": (ISSUES, ISSUES)},
        "wrong_work": {"request": replace(request, work_id="different/work")},
        "wrong_issue": {"request": replace(request, issue_key="FAKE-2")},
        "wrong_field": {"request": replace(request, fields=frozenset({"status"}))},
        "stale_artifact": {"artifacts": {"spec": artifact({**TASK, "scope": "Unapproved revision"})}},
        "wrong_render_work": {"authorization": replace(
            authorization, rendering=replace(authorization.rendering, work_id="different/work"),
        )},
    }
    if invalid == "wrong_adapter":
        tracker.destination = "synthetic wrong adapter"
    if invalid == "bad_declaration":
        (root / "dbsctr-tracker.toml").write_text("broken =", encoding="utf-8")

    def forbidden_fallback(_):
        pytest.fail("unbound request prepared a fallback")

    assert invoke(**options.get(invalid, {}), fallback_factory=forbidden_fallback) == "held"
    assert tracker.calls == []


@pytest.mark.parametrize("coverage", [
    Coverage(False), Coverage(True), Coverage(True, ambiguous=True),
    Coverage(True, (Issue("FAKE-2", "1", ""),)),
    Coverage(True, (Issue("FAKE-1", "1", ""), Issue("FAKE-2", "1", ""))),
])
def test_coordinator_does_not_guess_a_linked_item(entry, coverage):
    _, _, request, _, tracker, invoke = entry
    tracker.coverage = coverage
    assert invoke() == "held"
    assert tracker.calls == [("search", request.work_id)]


def test_conflicting_read_cannot_redirect_guarded_update(entry):
    _, _, request, _, tracker, invoke = entry
    tracker.coverage = Coverage(True, (tracker.issue,))
    tracker.issue = Issue("FAKE-2", "1", "Other issue")
    assert invoke() == "held"
    assert tracker.calls == [("search", request.work_id), ("read", "FAKE-1")]


def test_stale_description_requires_fresh_guard_and_preserves_comments(entry):
    _, _, _, _, tracker, invoke = entry
    tracker.stale_once = True
    assert invoke() == "held"
    assert tracker.issue.description == "Concurrent hand edit"
    assert invoke() == "FAKE-1"
    assert invoke() == "FAKE-1"
    assert tracker.calls.count(("replace_description", "FAKE-1")) == 2
    assert tracker.comments == ["Human feedback"]


def test_git_fallback_commits_once_and_only_cleans_up_after_verified_write(entry):
    root, authorization, request, _, tracker, invoke = entry
    request = replace(request, issue_key=None, full_description=False)
    authorization = replace(authorization, discovery=replace(authorization.discovery, scope=(request,)))
    git(root, "init", "-q")
    git(root, "add", "AGENTS.md", "dbsctr-tracker.toml")
    git(root, "commit", "-qm", "Synthetic base")
    base = git(root, "rev-parse", "HEAD")
    fallback_dir = root / "docs" / "tracker-pending"

    def factory(location):
        assert location == fallback_dir
        return FixtureGitFallback(root, location)

    def replay():
        return invoke(authorization=authorization, request=request, fallback_factory=factory)

    tracker.issue = None
    tracker.outage = True
    assert replay() == "pending"
    files = list(fallback_dir.glob("*.md"))
    assert len(files) == 1
    assert git(root, "ls-files", "docs/tracker-pending") == str(files[0].relative_to(root))
    assert replay() == "pending"
    assert git(root, "rev-list", "--count", f"{base}..HEAD") == "1"

    tracker.outage = False
    assert replay() == "pending"  # Simulated create accepted with a lost response.
    assert tracker.issue is not None
    created = tracker.issue
    tracker.coverage = Coverage(True)  # Delayed search visibility.
    assert replay() == "pending"
    tracker.coverage = None
    tracker.issue = replace(created, description="Write has yet to be verified")
    assert replay() == "pending"
    assert files[0].exists()
    tracker.issue = created
    assert replay() == "FAKE-1"
    assert replay() == "FAKE-1"
    assert tracker.calls.count(("create", request.work_id)) == 1
    assert git(root, "rev-list", "--count", f"{base}..HEAD") == "2"
    assert git(root, "ls-files", "docs/tracker-pending") == ""
    assert git(root, "status", "--porcelain") == ""


def test_out_of_tree_fallback_holds_before_adapter_calls(entry):
    root, authorization, request, _, tracker, invoke = entry
    request = replace(request, issue_key=None, full_description=False)
    authorization = replace(authorization, discovery=replace(authorization.discovery, scope=(request,)))
    (root / "docs").symlink_to(root.parent, target_is_directory=True)
    assert invoke(authorization=authorization, request=request, fallback_factory=pytest.fail) == "held"
    assert tracker.calls == []
