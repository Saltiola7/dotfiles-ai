"""Pinned Git facts and an injected, read-only lifecycle and issue fixture."""
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.declaration import DiscoveryApproval, Repository, load_declaration
from engineering_ticket_upkeep.event_preview import Enrollment, Notice, SavedEvent, Story, preview
from engineering_ticket_upkeep.reconciliation import Inventory, Issue, Member, Progress, Refinement, StoryKey, Work
from engineering_ticket_upkeep.render import ArtifactPin, RenderApproval
from test_dbsctr_external_completion import REPOSITORY, cycle, record_evidence  # noqa: F401
from test_engineering_ticket_declaration import ISSUES, JIRA_DECLARATION, SOURCE, WORK, write
from test_engineering_ticket_offline_entry import git


def story(root: Path, head: str, source: Repository = SOURCE) -> Story:
    key = StoryKey(f"{source.origin}/{source.repository}", ISSUES.destination.issue_identity(), WORK.work_id)
    request = replace(WORK, issue_key=None)
    approval = DiscoveryApproval(load_declaration(root), (request,))
    pin = ArtifactPin("spec", sha256((root / "approved.json").read_bytes()).hexdigest())
    return Story(Work(key, head, "initiative", frozenset({"slice"})), request, approval,
                 RenderApproval(key.work_id, "Story", (pin,)), (("spec", "approved.json"),))


def write_story(root: Path, source: Repository = SOURCE) -> None:
    write(root, JIRA_DECLARATION.replace(SOURCE.origin, source.origin).replace(SOURCE.repository, source.repository))
    (root / "approved.json").write_text(json.dumps({
        "schema_version": 1, "work_id": WORK.work_id,
        "sections": {
            "context": "Approved outcome.",
            "acceptance_criteria": "Observe the preview.",
            "evidence_and_constraints": "Fixture only.",
        },
    }))


class ReadFacts:
    def __init__(self, enrollment: Enrollment, event: SavedEvent) -> None:
        self.enrollment = (enrollment,)
        self.event: SavedEvent | None = event
        self.issue: Inventory | None = None
        self.lookups: list[StoryKey] = []

    def enrollments(self, worktree: Path) -> tuple[Enrollment, ...]:
        return self.enrollment

    def saved_event(self, notice: Notice) -> SavedEvent | None:
        return self.event

    def inventory(self, key: StoryKey) -> Inventory:
        self.lookups.append(key)
        return self.issue if self.issue is not None else Inventory(key, complete=True)


@pytest.fixture
def projected(tmp_path):
    root = tmp_path.resolve()
    write_story(root)
    git(root, "init", "-q")
    git(root, "remote", "add", "origin", f"{SOURCE.origin}/{SOURCE.repository}.git")
    git(root, "add", "AGENTS.md", "dbsctr-tracker.toml", "approved.json")
    git(root, "commit", "-qm", "Synthetic approved input")
    head = git(root, "rev-parse", "HEAD")
    notice = Notice("initiative_approved", root, "sample-group", "a" * 64)
    facts = ReadFacts(Enrollment(root, SOURCE, (ISSUES,), enabled=True),
                      SavedEvent(notice, head, "approved_grouping", (story(root, head),)))
    return notice, facts


def test_approval_uses_pinned_blobs_and_is_idempotent(projected):
    notice, facts = projected
    for filename in ("AGENTS.md", "dbsctr-tracker.toml", "approved.json"):
        (notice.worktree / filename).write_text("Unapproved dirty content.")
    assert preview(notice, facts).status == "skip"
    assert facts.lookups == []
    result = preview(notice, facts, enabled=True)
    decision, = result.decisions
    assert result == preview(notice, facts, enabled=True)
    assert (decision.action, decision.status) == ("create", "To Do")
    assert "Approved outcome." in dict(decision.changes)["description"]


@pytest.mark.parametrize("problem", [
    "disabled", "duplicate_enrollment", "wrong_origin", "rewritten_origin", "wrong_worktree",
    "wrong_target", "missing_record", "wrong_revision", "wrong_event_proof", "wrong_issue",
    "wrong_pin", "unsafe_path", "symlink_blob", "opted_out",
])
def test_invalid_authority_never_reaches_issue_read(projected, problem):
    notice, facts = projected
    event = facts.event
    assert event is not None
    item, = event.stories
    enrollment, = facts.enrollment
    root = notice.worktree
    if problem == "disabled":
        facts.enrollment = (replace(enrollment, enabled=False),)
    elif problem == "duplicate_enrollment":
        facts.enrollment *= 2
    elif problem == "wrong_origin":
        git(root, "remote", "set-url", "origin", "https://unrelated.example.invalid/other/repo")
    elif problem == "rewritten_origin":
        git(root, "config", "url.https://unrelated.example.invalid/.insteadOf", f"{SOURCE.origin}/")
    elif problem == "wrong_worktree":
        facts.enrollment = (replace(enrollment, worktree=root / "elsewhere"),)
    elif problem == "wrong_target":
        facts.enrollment = (replace(enrollment, targets=(replace(ISSUES, destination=replace(
            ISSUES.destination, project_id="10002",
        )),)),)
    elif problem == "missing_record":
        facts.event = None
    elif problem == "wrong_revision":
        notice = replace(notice, revision="b" * 64)
    elif problem == "wrong_event_proof":
        facts.event = replace(event, evidence="registration")
    elif problem == "wrong_issue":
        facts.event = replace(event, stories=(replace(item, request=WORK),))
    elif problem == "wrong_pin":
        assert item.rendering is not None
        facts.event = replace(event, stories=(replace(
            item, rendering=replace(item.rendering, artifacts=(ArtifactPin("spec", "0" * 64),)),
        ),))
    elif problem == "unsafe_path":
        facts.event = replace(event, stories=(replace(item, paths=(("spec", "../approved.json"),)),))
    elif problem == "symlink_blob":
        path = root / "approved.json"
        path.unlink()
        path.symlink_to("AGENTS.md")
        git(root, "add", path.name)
        git(root, "commit", "-qm", "Changed projection")
        head = git(root, "rev-parse", "HEAD")
        facts.event = replace(event, head=head, stories=(replace(item, work=replace(item.work, source_revision=head)),))
    else:
        facts.event = replace(event, stories=(replace(item, work=replace(item.work, opted_out=True)),))
    result = preview(notice, facts, enabled=True)
    assert result.status in {"hold", "skip"} or result.decisions[0].action in {"hold", "skip"}
    assert facts.lookups == []


def test_standalone_refinement_and_delivery_are_distinct(projected):
    notice, facts = projected
    event = facts.event
    assert event is not None
    item, = event.stories
    key = item.work.key
    standalone = replace(notice, kind="standalone_registered")
    facts.event = replace(event, notice=standalone, evidence="registration", stories=(
        replace(item, work=replace(item.work, kind="standalone")),
    ))
    assert preview(standalone, facts, enabled=True).decisions[0].action == "hold"
    facts.enrollment = (replace(facts.enrollment[0], allow_standalone=True),)
    assert preview(standalone, facts, enabled=True).decisions[0].status == "In Progress"

    refine = replace(notice, kind="refinement")
    facts.event = replace(event, notice=refine, evidence="approved_period", stories=(
        replace(item, work=replace(item.work, kind="outside", approved=False),
                refinement=Refinement(key, "period-1", changes=frozenset({"change"}))),
    ))
    assert preview(refine, facts, enabled=True).decisions[0].action == "missing_work"
    # Publication is an open review state, not a verified delivery receipt.
    publish = replace(notice, kind="publication")
    progress = Progress(key, frozenset({Member("slice", "review", True)}), True, True, False)
    linked = replace(item, request=WORK, approval=replace(item.approval, scope=(WORK,)), progress=progress)
    facts.issue = Inventory(key, complete=True, issues=frozenset({Issue(
        key, "FAKE-1", "rev", False, True,
    )}))
    facts.event = replace(event, notice=publish, evidence="frozen_publication", stories=(linked,))
    assert preview(publish, facts, enabled=True).decisions[0].status == "In Review"
    review = replace(notice, kind="review")
    facts.event = replace(facts.event, notice=review, evidence="saved_review")
    assert preview(review, facts, enabled=True).decisions[0].status == "In Review"
    deliver = replace(notice, kind="verified_delivery")
    facts.event = replace(facts.event, notice=deliver)
    assert preview(deliver, facts, enabled=True).status == "hold"
    facts.event = replace(facts.event, evidence="verified_delivery", stories=(
        replace(linked, verified_members=frozenset({"slice"})),
    ))
    assert preview(deliver, facts, enabled=True).decisions[0].status == "Done"
    # A delayed publication notice cannot re-project the older saved state.
    assert preview(publish, facts, enabled=True).status == "hold"


def test_inventory_cannot_adopt_an_issue(projected):
    notice, facts = projected
    assert facts.event is not None
    key = facts.event.stories[0].work.key
    issue = Issue(key, "FAKE-1", "rev", closed=False, exact=True)
    facts.issue = Inventory(key, complete=True, issues=frozenset({issue}), approved_issue=issue.reference)
    assert preview(notice, facts, enabled=True).decisions[0].action == "hold"
    facts.issue = replace(facts.issue, approved_issue=None)
    assert preview(notice, facts, enabled=True).decisions[0].action == "adopt"


@pytest.mark.parametrize("failure", ["none", "timeout", "drift"])
def test_inventory_failures_and_changed_pins_are_bounded(projected, monkeypatch, failure):
    notice, facts = projected
    original = facts.inventory

    def read(key):
        if failure == "timeout":
            raise TimeoutError("private adapter payload")
        if failure == "drift":
            facts.event = None
        return original(key)

    monkeypatch.setattr(facts, "inventory", read)
    result = preview(notice, facts, enabled=True)
    if failure == "drift":
        assert result.status == "hold" and not result.decisions
    else:
        assert result.decisions[0].action == ("pending" if failure == "timeout" else "create")


@pytest.mark.parametrize("validation", ["disabled", "unavailable"])
def test_real_gate_commit_dispatches_after_save_and_lock_release(cycle, capsys, monkeypatch, validation):
    root, core = cycle.root, cycle.core
    source = Repository("github", "https://github.com", REPOSITORY)
    write_story(root, source)
    paths = ("AGENTS.md", "dbsctr-tracker.toml", "approved.json")
    record_evidence(cycle, "domain", paths=paths)
    capsys.readouterr()
    inside = False
    guard = core.local_cli_mutation_guard
    observations = []

    @contextmanager
    def checked_guard(*args):
        nonlocal inside
        with guard(*args):
            inside = True
            try:
                yield
            finally:
                inside = False

    def capture(*, worktree, cycle, head, gates):
        assert not inside
        assert worktree == root and cycle == "cycle-1"
        assert root.joinpath("approved.json").exists()
        record = json.loads(record_path.read_text())
        assert record["commits"][-1] == {"id": head, "gates": list(gates)}
        notice = Notice("gate_commit", root, cycle, head, frozenset(gates))
        facts = ReadFacts(Enrollment(root, source, (ISSUES,), enabled=True),
                          SavedEvent(notice, head, "saved_gate_commit", (story(root, head, source),)))
        observations.append(preview(notice, facts, enabled=True))
        raise TimeoutError("private diagnostics must not escape")

    record_path = cycle.path
    monkeypatch.setattr(core, "local_cli_mutation_guard", checked_guard)

    def shadow(_checkpoint):
        if validation == "unavailable":
            # Existing validation owner reports its own failures as diagnostics.
            print("continuous_validation_checkpoint_unavailable", file=sys.stderr)

    monkeypatch.setattr(core, "optional_shadow_checkpoint", shadow)
    monkeypatch.setattr(core.sys, "argv", ["dbsctrctl", "gate-commit", "--message", "Synthetic result",
                                          "--gates", "domain", "--paths", "missing.txt"])
    assert core.main(tracker_checkpoint=capture) == 1
    assert not observations
    capsys.readouterr()
    monkeypatch.setattr(core.sys, "argv", ["dbsctrctl", "gate-commit", "--message", "Synthetic result",
                                          "--gates", "domain", "--paths", *paths])
    assert core.main(tracker_checkpoint=capture) == 0
    output = capsys.readouterr()
    assert output.out.strip() == git(root, "rev-parse", "HEAD")
    assert "private diagnostics" not in output.err
    assert observations[0].decisions[0].action == "create"
    files_before = json.loads(record_path.read_text())
    monkeypatch.setattr(core, "command_begin", lambda args: None if args.preflight else pytest.fail("unexpected begin"))
    monkeypatch.setattr(core.sys, "argv", ["dbsctrctl", "begin", "--preflight", "--cycle-id", "unlaunched",
                                          "--context", "test", "--risk", "routine", "--plan", "unused.json"])
    assert core.main(tracker_checkpoint=capture) == 0
    assert len(observations) == 1
    assert json.loads(record_path.read_text()) == files_before
