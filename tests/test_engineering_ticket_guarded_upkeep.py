"""Source-only Story writes against pinned Git, shared SQLite and a synthetic native service."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from threading import Event

import pytest
from hypothesis import given, strategies as st

from test_dbsctr_external_completion import REPOSITORY, cycle, record_evidence  # noqa: F401
from test_engineering_ticket_declaration import ISSUES, SOURCE, WORK, write
from test_engineering_ticket_event_preview import ReadFacts, story, write_story
from test_engineering_ticket_offline_entry import git
from engineering_ticket_upkeep.core import Coordinator
from engineering_ticket_upkeep.declaration import Repository, VerifiedTarget, load_declaration
from engineering_ticket_upkeep.event_preview import Enrollment, Notice, SavedEvent, preview
from engineering_ticket_upkeep.reconciliation import (
    Inventory, Issue, MANAGED_FIELDS, Member, Progress, Refinement, Status, StoryKey,
)
from engineering_ticket_upkeep.render import ArtifactPin
from engineering_ticket_upkeep.story_effects import (
    Effect, Grant, Intent, NativeStory, Observation, Operation, Qualification, Result, Summary, Workflow,
)
from engineering_ticket_upkeep.story_journal import Journal


STATES: tuple[Status, ...] = ("To Do", "In Progress", "In Review", "Done", "Won't Do")
OPERATIONS: frozenset[Operation] = frozenset({
    "create", "title", "description", "status", "labels", "link", "comment", "close",
})


class Service:
    def __init__(self, target: VerifiedTarget):
        self.target = target
        self.workflow: Workflow = tuple((name, f"state-{i}") for i, name in enumerate(STATES))
        self.calls: list[Effect] = []
        self.receipts: dict[str, Observation] = {}
        self.issues: dict[StoryKey, NativeStory] = {}
        self.reads: list[StoryKey] = []
        self.qualification = Qualification(self.target, "robot", OPERATIONS, self.workflow, timeout_seconds=5,
                                           single_attempt=True, lossless=True, exact_readback=True, conditional=True)
        self.visible = True
        self.entered = Event()
        self.release = Event()
        self.release.set()
        self.lose_reply = False

    @property
    def operations(self):
        return [call.intent.operation for call in self.calls]

    def inventory(self, key: StoryKey) -> Inventory:
        self.reads.append(key)
        item = self.issues.get(key)
        issues = frozenset({item.issue}) if item and self.visible else frozenset()
        return Inventory(key, True, issues)

    def read(self, key: StoryKey, reference: str) -> NativeStory | None:
        self.reads.append(key)
        item = self.issues.get(key)
        return item if self.visible and item and item.issue.reference == reference else None

    def apply(self, effect: Effect) -> None:
        self.calls.append(effect)
        self.entered.set()
        assert self.release.wait(10)
        intent, fields = effect.intent, dict(effect.changes)
        key = intent.key
        receipt = f"receipt-{len(self.calls)}"
        if intent.operation == "create":
            issue = Issue(key, "FAKE-2", "1", False, True,
                          frozenset((name, fields[name]) for name in ("title", "description")))
            if self.target.destination.provider == "jira":
                item = NativeStory(issue, "102", fields["type"], status=fields["status"])
            else:
                item = NativeStory(issue, "102", "issue", labels=frozenset({fields["kind"], fields["label"]}))
        else:
            item = self.issues[key]
            assert not item.issue.closed and item.native_id == intent.native_id
            if self.qualification.conditional and item.issue.revision != intent.revision:
                self.receipts[intent.attempt] = Observation("rejected", key, intent.attempt, "robot", receipt)
                return
            issue = replace(item.issue, revision=str(int(item.issue.revision) + 1))
            match intent.operation:
                case "title" | "description":
                    issue = replace(issue, fields=frozenset((dict(issue.fields) | fields).items()))
                case "labels":
                    item = replace(item, labels=(item.labels - set(dict(self.workflow).values()))
                                   | {fields["kind"], fields["label"]})
                case "link":
                    item = replace(item, predecessor=fields["link"])
                case "comment":
                    assert intent.proof
                    comment = Summary(receipt, "robot", fields["comment"], intent.proof)
                    item = replace(item, summaries=(*item.summaries, comment))
                case "close":
                    assert fields["close"] in item.labels
                    issue = replace(issue, closed=True)
                case "status":
                    item = replace(item, status=fields["status"], resolution_id=fields.get("resolution"))
                    issue = replace(issue, closed=item.status in {"state-3", "state-4", "13"})
            item = replace(item, issue=issue)
        self.issues[key] = item
        self.receipts[intent.attempt] = Observation("applied", key, intent.attempt, "robot", receipt, item)
        if self.lose_reply:
            self.visible = False
            raise TimeoutError("private payload")

    def observe(self, intent: Intent) -> Observation | None:
        return self.receipts.get(intent.attempt) if self.visible else None


REPORT = {
    "delivered": "Outcome verified at merge.",
    "deployment": "Source only; not deployed.",
    "validation": "Fixture suite passed.",
    "deviations_and_risks": "No deviations evidenced.",
    "blockers_and_follow_up": "None evidenced.",
}


class Case:
    def __init__(self, root: Path, provider: str = "jira"):
        write_story(root)
        report = json.dumps({"schema_version": 1, "work_id": WORK.work_id, "sections": REPORT}).encode()
        (root / "completion.json").write_bytes(report)
        self.pin = ArtifactPin("completion.json", sha256(report).hexdigest())
        target = f'provider = "{provider}"\norigin = "https://{provider}.example.invalid"\n'
        target += 'project_id = "10001"' if provider == "jira" else 'repository = "synthetic/target"'
        source = (root / "dbsctr-tracker.toml").read_text().split("[tracker]")[0]
        write(root, source + "[tracker]\n" + target + """
[capabilities]
issues = true
planning = false
[managed_fields]
description = "full"
title = "title"
status = "state"
""")
        git(root, "init", "-q")
        git(root, "remote", "add", "origin", f"{SOURCE.origin}/{SOURCE.repository}.git")
        git(root, "add", "AGENTS.md", "dbsctr-tracker.toml", "approved.json", "completion.json")
        git(root, "commit", "-qm", "Approved Story")
        head = git(root, "rev-parse", "HEAD")
        destination = VerifiedTarget("issues", load_declaration(root).destination)
        item = story(root, head)
        self.key = replace(item.work.key, destination=destination.destination.issue_identity())
        scope = replace(WORK, issue_key=None, fields=MANAGED_FIELDS)
        work = replace(item.work, key=self.key, fields=frozenset({("title", "Track delivery")}))
        self.item = replace(item, work=work, request=scope, approval=replace(item.approval, scope=(scope,)))
        self.notice = Notice("initiative_approved", root, "group", "a" * 64)
        self.facts = ReadFacts(Enrollment(root, SOURCE, (destination,), True),
                               SavedEvent(self.notice, head, "approved_grouping", (self.item,)))
        self.service = Service(destination)
        self.path = root / "journal.sqlite"
        self.grant = Grant(self.item, "robot", OPERATIONS, self.service.workflow)

    @property
    def native(self) -> NativeStory:
        return self.service.issues[self.key]

    def save(self, item, *, kind="initiative_approved", evidence="approved_grouping"):
        assert self.facts.event
        self.item = item
        self.notice = replace(self.notice, kind=kind)
        self.facts.event = replace(self.facts.event, notice=self.notice, evidence=evidence, stories=(item,))
        self.grant = replace(self.grant, story=item)

    def adopt(self):
        scope = replace(self.item.request, issue_key="FAKE-2")
        self.save(replace(self.item, request=scope, approval=replace(self.item.approval, scope=(scope,))))
        self.grant = replace(self.grant, native_id="102")
        issue = Issue(self.key, "FAKE-2", "1", False, True,
                      frozenset({("title", "Track delivery"), ("description", "Outdated")}))
        if self.service.target.destination.provider == "jira":
            item = NativeStory(issue, "102", "Story", status="state-0")
        else:
            item = NativeStory(issue, "102", "issue", labels=frozenset({"human", "kind/story", "state-0"}))
        self.service.issues[self.key] = item

    def done(self, ref="merge-1"):
        progress = Progress(self.key, frozenset({Member("slice", "review", True, frozenset({ref}))}),
                            True, True, False)
        self.save(replace(self.item, progress=progress, verified_members=frozenset({"slice"})),
                  kind="verified_delivery", evidence="verified_delivery")
        self.grant = replace(self.grant, completion=self.pin)

    def follow_up(self):
        parent = replace(self.key, work_id="earlier")
        issue = Issue(parent, "FAKE-1", "8", True, True,
                      frozenset({("title", "Old Story"), ("description", "History")}))
        self.service.issues[parent] = NativeStory(issue, "101", "Story", status="state-3")
        self.save(replace(self.item, work=replace(self.item.work, predecessor=issue)))
        self.grant = replace(self.grant, predecessor_id="101")
        return parent

    def grants(self) -> tuple[Grant, ...]:
        return (self.grant,)

    def sync(self) -> Result:
        result, = Coordinator(self.path).sync_stories(
            self.notice, self.facts, self.grants, self.service, enabled=True,
        )
        return result

    def attempts(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT operation, disposition FROM story_attempt ORDER BY sequence").fetchall()


SHARED: Workflow = tuple(zip(STATES, ("10", "11", "12", "13", "13")))
RESOLUTIONS = (("Done", "81"), ("Won't Do", "82"))


def shared_case(root, outcome="Done", provider="jira"):
    case = Case(root, provider)
    case.adopt()
    if outcome == "Done":
        case.done()
    else:
        case.save(replace(case.item, progress=Progress(case.key, rejected=True), verified_members=frozenset()))
    service = case.service
    service.issues[case.key] = replace(case.native, status="10")
    service.qualification = replace(service.qualification, workflow=SHARED, terminal_resolutions=RESOLUTIONS)
    case.grant = replace(case.grant, workflow=SHARED, terminal_resolutions=RESOLUTIONS)
    return case


@pytest.mark.parametrize("outcome,expected", RESOLUTIONS)
@pytest.mark.parametrize("drift", ["receipt", "current", "scope"])
def test_shared_status_requires_exact_resolution_on_recovery(tmp_path, monkeypatch, outcome, expected, drift):
    case = shared_case(tmp_path, outcome)
    service = case.service
    send = service.apply

    def interrupt(effect):
        service.lose_reply = effect.intent.operation == "status"
        send(effect)

    monkeypatch.setattr(service, "apply", interrupt)
    assert case.sync().status == "pending"
    transition = service.calls[-1]
    assert transition.changes == (("status", "13"), ("resolution", expected))
    assert service.operations.count("comment") == int(outcome == "Done")
    assert service.operations.count("status") == 1
    service.visible = True
    original = case.native
    attempt = transition.intent.attempt
    receipt = service.receipts[attempt]
    sent = service.operations
    if drift == "scope":
        swapped = (("Done", "82"), ("Won't Do", "81"))
        grant, port = case.grant, service.qualification
        case.grant = replace(grant, terminal_resolutions=swapped)
        service.qualification = replace(port, terminal_resolutions=swapped)
        assert case.sync().reason == "recovery_authority_changed"
        case.grant, service.qualification = grant, port
    else:
        for wrong in (None, "99", "82" if expected == "81" else "81"):
            changed = replace(original, resolution_id=wrong)
            if drift == "receipt":
                service.receipts[attempt] = replace(receipt, native=changed)
            else:
                service.issues[case.key] = changed
            assert case.sync().status == "pending"
            assert case.attempts()[-1] == ("status", "pending")
    service.receipts[attempt] = receipt
    service.issues[case.key] = original
    assert case.sync().status == "verified"
    assert case.sync().status == "unchanged"
    assert service.operations == sent


@pytest.mark.parametrize("problem", [
    "missing", "reversed", "same", "invalid", "adapter", "open_collision", "terminal_collision",
    "open_resolution", "invalid_status", "github", "forgejo",
])
def test_shared_status_holds_before_dispatch(tmp_path, problem):
    case = shared_case(tmp_path, provider=problem if problem in ("github", "forgejo") else "jira")
    service = case.service
    if problem == "open_resolution":
        service.issues[case.key] = replace(case.native, resolution_id="81")
    elif problem == "adapter":
        service.qualification = replace(service.qualification, terminal_resolutions=None)
    else:
        workflow = SHARED
        if problem == "invalid_status":
            workflow = (("To Do", "010"), *SHARED[1:])
        if problem in ("open_collision", "terminal_collision"):
            workflow = (("To Do", "11" if problem == "open_collision" else "13"), *SHARED[1:])
        pair = {"missing": None, "reversed": RESOLUTIONS[::-1], "same": (("Done", "81"), ("Won't Do", "81")),
                "invalid": (("Done", "081"), ("Won't Do", "82"))}.get(problem, RESOLUTIONS)
        service.qualification = replace(service.qualification, workflow=workflow, terminal_resolutions=pair)
        case.grant = replace(case.grant, workflow=workflow, terminal_resolutions=pair)
    assert case.sync().status == "held"
    assert not service.calls


@pytest.mark.parametrize("provider", ["jira", "github", "forgejo"])
def test_lost_create_is_not_repeated_by_competitor_or_restart(tmp_path, provider):
    case = Case(tmp_path, provider)
    service = case.service
    service.release.clear()
    service.lose_reply = True
    with ThreadPoolExecutor(max_workers=1) as pool:
        winner = pool.submit(case.sync)
        try:
            if not service.entered.wait(2):
                pytest.fail(f"create never reached the service: {winner.result(timeout=2)}")
            with closing(sqlite3.connect(case.path, timeout=0)) as db:
                db.execute("BEGIN IMMEDIATE")
                assert db.execute("SELECT operation, disposition FROM story_attempt").fetchall() == [
                    ("create", "pending"),
                ]
            assert case.sync().status == "pending"
        finally:
            service.release.set()
        assert winner.result(timeout=5).status == "pending"
    assert case.sync().status == "pending"
    assert not service.visible
    service.visible = True
    assert case.sync().status == "verified"
    assert case.sync().status == "unchanged"
    assert len(service.calls) == 1
    assert b"Approved outcome" not in case.path.read_bytes()


@pytest.mark.parametrize("provider", ["jira", "github", "forgejo"])
def test_standalone_progress_and_verified_closure(tmp_path, provider):
    case = Case(tmp_path, provider)
    case.save(replace(case.item, work=replace(case.item.work, kind="standalone")),
              kind="standalone_registered", evidence="registration")
    assert case.sync().status == "held"
    case.facts.enrollment = (replace(case.facts.enrollment[0], allow_standalone=True),)
    assert case.sync().status == "verified"
    service = case.service
    assert case.native.lifecycle(service.workflow) == "In Progress"
    assert case.sync().status == "unchanged"
    progress = Progress(case.key, frozenset({Member("slice", "review", True)}), True, True, False)
    case.save(replace(case.item, progress=progress), kind="publication", evidence="frozen_publication")
    assert case.sync().status == "verified"
    assert case.native.lifecycle(service.workflow) == "In Review"
    assert "[ ] slice: review" in dict(case.native.issue.fields)["description"]
    assert not case.native.summaries
    case.done()
    assert case.sync().status == "verified"
    assert case.native.lifecycle(service.workflow) == "Done" and case.native.issue.closed
    assert "[x] slice: delivered" in dict(case.native.issue.fields)["description"]
    summary, = case.native.summaries
    assert all(section in summary.body for section in REPORT.values())
    assert summary.body.startswith("## Status\n\nCompleted")
    assert "## Deviations And Risks" in summary.body and "## Blockers And Follow-up" in summary.body
    ending = ["status"] if provider == "jira" else ["labels", "close"]
    assert service.operations == [
        "create", "description", "status" if provider == "jira" else "labels",
        "description", "comment", *ending,
    ]
    assert case.sync().status == "unchanged"
    assert case.attempts() == [(op, "verified") for op in service.operations]
    assert not any(text.encode() in case.path.read_bytes() for text in REPORT.values())


@pytest.mark.parametrize("mode", ["restart", "grant_revoked", "closed", "already_linked", "conflict"])
def test_interrupted_follow_up_with_already_current_fields(tmp_path, mode):
    case = Case(tmp_path)
    parent = case.follow_up()
    service = case.service
    history = service.issues[parent]
    service.lose_reply = True
    assert case.sync().status == "pending"
    service.visible = True
    service.lose_reply = False
    if mode == "grant_revoked":
        case.grant = replace(case.grant, operations=OPERATIONS - {"link"})
    elif mode == "closed":
        service.issues[case.key] = replace(case.native, issue=replace(case.native.issue, closed=True))
    elif mode in {"already_linked", "conflict"}:
        service.issues[case.key] = replace(case.native, predecessor="FAKE-1" if mode == "already_linked" else "other")
    result = case.sync()
    if mode == "restart":
        assert result.status == "verified" and case.native.predecessor == "FAKE-1"
        assert case.sync().status == "unchanged" and service.operations == ["create", "link"]
    else:
        assert service.operations == ["create"]
        if mode == "conflict":
            assert result.status == "held"
    assert service.issues[parent] == history


@pytest.mark.parametrize("problem", [
    "disabled", "opted_out", "missing_grant", "wrong_story", "actor", "board", "field", "no_status",
    "no_labels", "unsupported", "lossy", "unbounded", "hidden_retry", "no_readback", "bad_pin",
    "bad_title", "wrong_workflow", "wrong_origin", "missing_predecessor", "missing_link_grant",
])
def test_denied_authority_never_dispatches(tmp_path, problem, monkeypatch):
    case = Case(tmp_path, "github")
    service = case.service
    if problem == "disabled":
        assert Coordinator(case.path).sync_stories(case.notice, case.facts, case.grants, service)[0].status == "skipped"
        case.facts.enrollment = (replace(case.facts.enrollment[0], enabled=False),)
    elif problem == "opted_out":
        case.save(replace(case.item, work=replace(case.item.work, opted_out=True)))
    elif problem == "missing_grant":
        monkeypatch.setattr(case, "grants", lambda: ())
    elif problem == "wrong_story":
        case.grant = replace(case.grant, story=replace(case.item, work=replace(case.item.work, approved=False)))
    elif problem == "actor":
        service.qualification = replace(service.qualification, actor="someone-else")
    elif problem == "board":
        service.qualification = replace(service.qualification, target=replace(service.target, capability="planning"))
    elif problem == "field":
        case.save(replace(case.item, request=replace(case.item.request, fields=frozenset({"title", "description"}))))
    elif problem in {"no_status", "no_labels"}:
        case.grant = replace(case.grant, operations=OPERATIONS - {problem[3:]})
    elif problem == "unsupported":
        service.qualification = replace(service.qualification, operations=OPERATIONS - {"create"})
    elif problem == "lossy":
        service.qualification = replace(service.qualification, lossless=False)
    elif problem == "unbounded":
        service.qualification = replace(service.qualification, timeout_seconds=0)
    elif problem == "hidden_retry":
        service.qualification = replace(service.qualification, single_attempt=False)
    elif problem == "no_readback":
        service.qualification = replace(service.qualification, exact_readback=False)
    elif problem == "bad_pin":
        case.save(replace(case.item, paths=(("spec", "completion.json"),)))
    elif problem == "bad_title":
        case.save(replace(case.item, work=replace(case.item.work, fields=frozenset({("title", "Not\nplain")}))))
    elif problem == "wrong_workflow":
        service.qualification = replace(service.qualification, workflow=service.workflow[:-1])
    elif problem == "wrong_origin":
        git(tmp_path, "remote", "set-url", "origin", "https://elsewhere.example.invalid/repo/source")
    else:
        parent = case.follow_up()
        if problem == "missing_predecessor":
            del service.issues[parent]
        else:
            service.issues[parent] = replace(service.issues[parent], kind="issue")
            case.grant = replace(case.grant, operations=OPERATIONS - {"link"})
    assert case.sync().status in {"skipped", "held"}
    assert service.calls == []
    if problem in {"disabled", "opted_out", "missing_grant", "wrong_story", "wrong_origin", "board", "bad_pin"}:
        assert service.reads == []


@pytest.mark.parametrize("problem", ["partial", "stale", "plausible", "adoption", "injected_pin",
                                     "wrong_consumer", "pr", "wrong_id", "missing", "changed_revision"])
def test_only_complete_consistent_coverage_can_write(tmp_path, monkeypatch, problem):
    case = Case(tmp_path, "forgejo")
    service = case.service
    if problem in {"pr", "wrong_id", "missing", "changed_revision"}:
        case.adopt()
        if problem == "pr":
            service.issues[case.key] = replace(case.native, kind="pull_request")
        elif problem == "wrong_id":
            case.grant = replace(case.grant, native_id="12")
        elif problem == "missing":
            service.issues.clear()
        else:
            monkeypatch.setattr(service, "read", lambda *_: replace(
                case.native, issue=replace(case.native.issue, revision="2"),
            ))
    else:
        issue = Issue(case.key, "FAKE-2", "1", False, problem != "plausible")
        coverage = Inventory(case.key, problem != "partial", fresh=problem != "stale")
        if problem == "wrong_consumer":
            coverage = replace(coverage, key=replace(case.key, consumer="another"))
        elif problem in {"adoption", "injected_pin", "plausible"}:
            coverage = replace(coverage, issues=frozenset({issue}),
                               approved_issue=issue.reference if problem == "injected_pin" else None)
        monkeypatch.setattr(service, "inventory", lambda *_: coverage)
    assert case.sync().status == "held" and not service.calls


@pytest.mark.parametrize("problem", ["lost_reply", "proof_changed", "edited", "correction", "closed", "attribution"])
def test_comment_is_durable_and_never_reposted(tmp_path, monkeypatch, problem):
    case = Case(tmp_path, "github")
    case.adopt()
    case.done()
    service = case.service
    send = service.apply

    def interrupt(effect):
        service.lose_reply = effect.intent.operation == "comment"
        send(effect)

    monkeypatch.setattr(service, "apply", interrupt)
    assert case.sync().status == "pending"
    before = case.native
    assert service.operations == ["description", "comment"] and not before.issue.closed
    service.visible = True
    if problem == "proof_changed":
        case.done("different-merge")
    elif problem == "correction":
        assert case.item.progress
        case.save(replace(case.item, progress=replace(case.item.progress, pending_follow_up=True)))
    elif problem == "closed":
        service.issues[case.key] = replace(case.native, issue=replace(case.native.issue, closed=True))
    elif problem == "edited":
        service.issues[case.key] = replace(case.native, summaries=(replace(case.native.summaries[0], body="other"),))
    elif problem == "attribution":
        attempt = service.calls[-1].intent.attempt
        service.receipts[attempt] = replace(service.receipts[attempt], actor="someone-else")
    result = case.sync()
    case.sync()
    assert len(case.native.summaries) == 1
    if problem == "lost_reply":
        assert result.status == "verified" and case.native.issue.closed
        assert service.operations == ["description", "comment", "labels", "close"]
    else:
        assert service.operations == ["description", "comment"]
        assert case.native.issue.closed == (problem == "closed")


@pytest.mark.parametrize("provider", ["jira", "github", "forgejo"])
@pytest.mark.parametrize("drift", ["edited_comment", "changed_proof", "correction"])
def test_lost_close_reply_cannot_certify_changed_completion(tmp_path, monkeypatch, provider, drift):
    case = Case(tmp_path, provider)
    case.adopt()
    case.done()
    service = case.service
    send = service.apply

    def interrupt(effect):
        service.lose_reply = effect.intent.operation in {"status", "close"}
        send(effect)

    monkeypatch.setattr(service, "apply", interrupt)
    assert case.sync().status == "pending" and case.native.issue.closed
    sent = service.operations
    service.visible = True
    if drift == "edited_comment":
        summary, = case.native.summaries
        service.issues[case.key] = replace(case.native, summaries=(replace(summary, body="Edited"),))
    elif drift == "changed_proof":
        case.done("different-merge")
    else:
        assert case.item.progress
        case.save(replace(case.item, progress=replace(case.item.progress, pending_follow_up=True)),
                  kind="verified_delivery", evidence="verified_delivery")
    result = case.sync()
    assert result.status == "held" and result.reason == "completion_changed"
    assert case.sync().status == "held"
    assert case.native.issue.closed and service.operations == sent


@pytest.mark.parametrize("problem", [
    "missing_comment", "missing_evidence", "missing_report", "wrong_pin", "wrong_member", "correction",
    "incomplete", "unknown_acceptance", "retirement", "rejected",
])
def test_only_complete_delivery_or_explicit_rejection_is_terminal(tmp_path, problem):
    case = Case(tmp_path, "forgejo")
    case.adopt()
    case.done()
    progress = case.item.progress
    assert progress
    if problem == "missing_comment":
        case.grant = replace(case.grant, operations=OPERATIONS - {"comment"})
    elif problem == "missing_evidence":
        case.done("")
    elif problem == "missing_report":
        case.grant = replace(case.grant, completion=None)
    elif problem == "wrong_pin":
        case.grant = replace(case.grant, completion=replace(case.pin, digest="0" * 64))
    elif problem == "wrong_member":
        case.save(replace(case.item, verified_members=frozenset({"unknown"})))
    elif problem == "correction":
        case.save(replace(case.item, progress=replace(progress, pending_follow_up=True)))
    elif problem == "incomplete":
        case.save(replace(case.item, work=replace(case.item.work, members=frozenset({"slice", "other"}))))
    elif problem == "unknown_acceptance":
        case.save(replace(case.item, progress=replace(progress, accepted=None)))
    elif problem == "retirement":
        progress = Progress(case.key, frozenset({Member("slice", "retired", False)}))
        case.save(replace(case.item, progress=progress, verified_members=frozenset()))
    else:
        case.save(replace(case.item, progress=Progress(case.key, rejected=True), verified_members=frozenset()))
    result = case.sync()
    assert not case.native.summaries
    assert case.native.issue.closed == (problem == "rejected")
    if problem == "rejected":
        assert result.status == "verified"
        assert case.native.lifecycle(case.service.workflow) == "Won't Do"
        assert "human" in case.native.labels


@pytest.mark.parametrize("conditional", [False, True])
def test_preserve_unrelated_edits_and_converge_only_on_new_sync(tmp_path, monkeypatch, conditional):
    case = Case(tmp_path, "github")
    case.adopt()
    service = case.service
    service.qualification = replace(service.qualification, conditional=conditional)
    send = service.apply

    def edit():
        issue = replace(case.native.issue, revision=str(int(case.native.issue.revision) + 1),
                        fields=frozenset({("title", "Track delivery"), ("description", "Human revision")}))
        service.issues[case.key] = replace(case.native, issue=issue, labels=case.native.labels | {"new-human"})

    def competing(effect):
        if conditional:
            edit()
        send(effect)
        if not conditional:
            edit()

    monkeypatch.setattr(service, "apply", competing)
    assert case.sync().status == "held"
    assert dict(case.native.issue.fields)["description"] == "Human revision"
    assert case.attempts() == [("description", "rejected" if conditional else "verified")]
    monkeypatch.setattr(service, "apply", send)
    assert case.sync().status == "verified"
    assert "Approved outcome" in dict(case.native.issue.fields)["description"]
    assert case.native.labels == {"new-human", "human", "kind/story", "state-0"}
    assert all(dict(effect.changes).keys() == {"description"} for effect in service.calls)
    assert len({effect.intent.attempt for effect in service.calls}) == 2


@pytest.mark.parametrize("failure", ["version", "damaged", "legacy", "gone", "in_memory"])
def test_no_dispatch_with_unsupported_storage_or_legacy_claim(tmp_path, failure):
    case = Case(tmp_path)
    writer = Coordinator(case.path)
    if failure == "version":
        with closing(sqlite3.connect(case.path)) as db:
            db.execute("PRAGMA user_version=99")
    elif failure == "damaged":
        case.path.write_bytes(b"This is not SQLite.")
    elif failure == "gone":
        case.path.unlink()
    elif failure == "in_memory":
        writer = Coordinator(Path(":memory:"))
    else:
        with closing(sqlite3.connect(case.path)) as db, db:
            db.execute("INSERT INTO intent VALUES (?,?,?)", (case.key.destination, case.key.work_id, "0" * 64))
    result, = writer.sync_stories(case.notice, case.facts, case.grants, case.service, enabled=True)
    assert result.status in {"held", "pending"} and not case.service.calls


def test_outage_retains_work_not_authority_and_preview_has_no_side_effect(tmp_path, monkeypatch):
    case = Case(tmp_path)
    service = case.service
    read = service.inventory

    def outage(key):
        raise TimeoutError("private payload")

    monkeypatch.setattr(service, "inventory", outage)
    result = case.sync()
    assert result.status == "pending" and "private" not in repr(result)
    assert case.attempts() == []
    with closing(sqlite3.connect(case.path)) as db:
        assert db.execute("SELECT waiting FROM story_owner").fetchall() == [(1,)]
    before = case.path.read_bytes()
    assert preview(case.notice, case.facts, enabled=True).decisions[0].action == "create"
    assert case.path.read_bytes() == before
    monkeypatch.setattr(service, "inventory", read)
    case.save(replace(case.item, work=replace(case.item.work, opted_out=True)))
    assert case.sync().status == "skipped" and not service.calls
    case.save(replace(case.item, work=replace(case.item.work, opted_out=False)))
    assert case.sync().status == "verified" and service.operations == ["create"]
    with closing(sqlite3.connect(case.path)) as db:
        assert db.execute("SELECT waiting FROM story_owner").fetchall() == [(0,)]


@pytest.mark.parametrize("drift", ["revoke", "coverage", "approval", "outage"])
def test_recheck_after_reservation_can_abandon_only_unsent_work(tmp_path, monkeypatch, drift):
    case = Case(tmp_path)
    service = case.service
    read = service.inventory
    grant = case.grant
    saved = case.facts.event

    def change(key):
        if case.attempts():
            if drift == "revoke":
                case.grant = replace(grant, operations=OPERATIONS - {"create"})
            elif drift == "approval":
                case.facts.event = None
            elif drift == "outage":
                raise TimeoutError
            else:
                return Inventory(key, False)
        return read(key)

    monkeypatch.setattr(service, "inventory", change)
    assert case.sync().status in {"held", "pending"}
    assert case.attempts() == [("create", "unsent")] and not service.calls
    monkeypatch.setattr(service, "inventory", read)
    case.grant = grant
    case.facts.event = saved
    assert case.sync().status == "verified"
    assert case.attempts() == [("create", "unsent"), ("create", "verified")]


def test_stale_gap_cannot_reclaim_after_other_worker_proves_creation(tmp_path, monkeypatch):
    case = Case(tmp_path)
    service = case.service
    read = service.inventory
    entered, release = Event(), Event()

    def delayed(key):
        coverage = read(key)
        if not entered.is_set():
            entered.set()
            assert release.wait(10)
        return coverage

    monkeypatch.setattr(service, "inventory", delayed)
    with ThreadPoolExecutor(max_workers=1) as pool:
        stale = pool.submit(case.sync)
        try:
            assert entered.wait(5)
            assert case.sync().status == "verified"
        finally:
            release.set()
        assert stale.result(timeout=5).status == "pending"
    assert service.operations == ["create"]


def test_definitive_rejection_must_name_the_attempt_and_never_retries_in_place(tmp_path):
    case = Case(tmp_path)
    service = case.service
    service.lose_reply = True
    assert case.sync().status == "pending"
    original = service.calls[0].intent
    service.issues.clear()
    service.visible = True
    service.lose_reply = False
    rejected = Observation("rejected", case.key, original.attempt, "robot", "denial-1")
    service.receipts[original.attempt] = replace(rejected, attempt="a-different-call")
    case.save(replace(case.item, work=replace(case.item.work, fields=frozenset({("title", "New title")}))))
    assert case.sync().status == "pending"
    service.receipts[original.attempt] = rejected
    assert case.sync().reason == "definitively_rejected"
    assert service.operations == ["create"]
    assert case.sync().status == "verified"
    assert dict(case.native.issue.fields)["title"] == "New title"
    assert case.attempts() == [("create", "rejected"), ("create", "verified")]


@pytest.mark.parametrize("boundary", ["reserved", "applied", "proof"])
@pytest.mark.parametrize("operation", ["create", "link", "title", "description", "status", "comment", "labels", "close"])
def test_crash_at_each_effect_boundary(tmp_path, monkeypatch, operation, boundary):
    class Crash(BaseException):
        pass

    case = Case(tmp_path, "jira" if operation in {"status", "link"} else "forgejo")
    service = case.service
    if operation == "link":
        case.follow_up()
    elif operation != "create":
        case.adopt()
        if operation == "title":
            case.save(replace(case.item, work=replace(case.item.work, fields=frozenset({("title", "Open Story")}))))
        elif operation != "description":
            case.done()
    reserve, finish, apply = Journal.reserve, Journal.finish, service.apply

    def after_reservation(journal, state, intent, remaining, members):
        result = reserve(journal, state, intent, remaining, members)
        if intent.operation == operation:
            raise Crash
        return result

    def after_send(effect):
        apply(effect)
        if effect.intent.operation == operation:
            raise Crash

    def before_proof(journal, state, *args, **kwargs):
        if state.pending.operation == operation:
            raise Crash
        finish(journal, state, *args, **kwargs)

    with monkeypatch.context() as patch:
        if boundary == "reserved":
            patch.setattr(Journal, "reserve", after_reservation)
        elif boundary == "applied":
            patch.setattr(service, "apply", after_send)
        else:
            patch.setattr(Journal, "finish", before_proof)
        with pytest.raises(Crash):
            case.sync()
    assert case.attempts()[-1] == (operation, "pending")
    result = case.sync()
    if boundary == "reserved":
        assert result.status == "pending" and result.step == operation
        assert operation not in service.operations
    else:
        assert result.status == "verified"
        assert service.operations.count(operation) == 1
        assert (operation, "verified") in case.attempts()
        assert case.sync().status == "unchanged"
        if operation in {"labels", "close", "status", "comment"}:
            assert case.native.issue.closed and len(case.native.summaries) == 1


@pytest.mark.parametrize("problem", ["missing", "moved", "altered_proof", "conflicting_pin"])
def test_unavailable_or_inconsistent_mapping_never_falls_back_to_creation(tmp_path, problem):
    case = Case(tmp_path)
    assert case.sync().status == "verified"
    if problem == "missing":
        case.service.issues.clear()
    elif problem == "moved":
        case.service.issues[case.key] = replace(case.native, native_id="103")
    elif problem == "altered_proof":
        with closing(sqlite3.connect(case.path)) as db, db:
            db.execute("UPDATE story_owner SET native_id=NULL, reference=NULL")
        case.service.issues.clear()
    else:
        case.adopt()
        case.grant = replace(case.grant, native_id="another")
    assert case.sync().status == "held" and case.service.operations == ["create"]


def test_remember_explicit_mapping_even_if_nothing_needed_updating(tmp_path):
    case = Case(tmp_path)
    unpinned = case.item
    proposal, = preview(case.notice, case.facts, enabled=True).decisions
    case.adopt()
    case.service.issues[case.key] = replace(case.native, issue=replace(
        case.native.issue, fields=frozenset((k, v) for k, v in proposal.changes if k != "status"),
    ))
    assert case.sync().status == "unchanged"
    case.save(unpinned)
    case.grant = replace(case.grant, native_id=None)
    case.service.issues.clear()
    assert case.sync().status == "held" and not case.service.calls


def test_do_not_rewrite_previously_closed_history(tmp_path):
    case = Case(tmp_path)
    case.adopt()
    case.done()
    assert case.sync().status == "verified"
    calls = len(case.service.calls)
    case.service.issues[case.key] = replace(case.native, issue=replace(case.native.issue, closed=False))
    assert case.sync().status == "held"
    assert len(case.service.calls) == calls


def test_preview_and_sync_agree_on_attributed_progress(tmp_path):
    case = Case(tmp_path)
    case.adopt()
    case.done()
    case.save(replace(case.item, work=replace(case.item.work, members=frozenset({"slice", "further"}))))
    assert case.sync().status == "verified"
    current = case.native.issue
    body = dict(current.fields)["description"]
    assert "[x] slice: delivered" in body and "[ ] further:" in body
    projected = replace(current, fields=current.fields | {("status", "In Progress")})
    case.facts.issue = Inventory(case.key, True, frozenset({projected}))
    assert preview(case.notice, case.facts, enabled=True).decisions[0].action == "noop"


def test_live_reservation_stays_pending_until_winner_is_allowed_to_send(tmp_path, monkeypatch):
    case = Case(tmp_path)
    entered, release = Event(), Event()
    reserve = Journal.reserve

    def pause(journal, *args):
        reserved = reserve(journal, *args)
        entered.set()
        assert release.wait(10)
        return reserved

    monkeypatch.setattr(Journal, "reserve", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        winner = pool.submit(case.sync)
        try:
            assert entered.wait(5)
            assert case.sync().status == "pending"
            assert case.attempts() == [("create", "pending")] and not case.service.calls
        finally:
            release.set()
        assert winner.result(timeout=5).status == "verified"
    assert case.service.operations == ["create"]


def test_proof_commit_error_reports_unknown_and_recovers_on_restart(tmp_path, monkeypatch):
    case = Case(tmp_path)

    def full_disk(*args, **kwargs):
        raise sqlite3.OperationalError("private storage failure")

    with monkeypatch.context() as patch:
        patch.setattr(Journal, "finish", full_disk)
        result = case.sync()
    assert result.status == "pending" and result.step == "create"
    assert "private" not in repr(result)
    assert case.attempts() == [("create", "pending")]
    assert case.sync().status == "verified"
    assert case.service.operations == ["create"]


def test_unresolved_claim_blocks_a_regrouped_member_but_not_independent_work(tmp_path):
    case = Case(tmp_path)
    service = case.service
    service.lose_reply = True
    assert case.sync().status == "pending"
    service.lose_reply = False
    service.visible = True
    other = replace(case.key, work_id="different-group")
    request = replace(case.item.request, work_id=other.work_id, issue_key="FAKE-3", fields=frozenset({"title"}))
    case.save(replace(case.item, work=replace(case.item.work, key=other),
                      approval=replace(case.item.approval, scope=(request,)), request=request, rendering=None, paths=()))
    case.grant = replace(case.grant, native_id="103")
    issue = Issue(other, "FAKE-3", "1", False, True,
                  frozenset({("title", "Previous title"), ("description", "Existing description")}))
    service.issues[other] = NativeStory(issue, "103", "Story", status="state-0")
    assert case.sync().status == "pending"
    assert service.operations == ["create"]
    case.save(replace(case.item, work=replace(case.item.work, members=frozenset({"independent"}))))
    assert case.sync().status == "verified"
    assert service.operations == ["create", "title"]


def test_namespaced_lifecycle_labels_preserve_unrelated_labels(tmp_path):
    case = Case(tmp_path, "forgejo")
    case.adopt()
    workflow: Workflow = tuple((name, f"status/{name}") for name in STATES)
    case.service.workflow = workflow
    case.service.qualification = replace(case.service.qualification, workflow=workflow)
    case.grant = replace(case.grant, workflow=workflow)
    case.service.issues[case.key] = replace(case.native, labels=frozenset({"human", "status/In Progress"}))
    assert case.sync().status == "verified"
    assert case.native.labels == {"kind/story", "status/To Do", "human"}


@pytest.mark.parametrize("change", ["partial", "unknown_actor", "wrong_work", "unattributed", "missing_kind"])
def test_create_requires_unique_native_proof_beyond_matching_text(tmp_path, change):
    case = Case(tmp_path, "github")
    service = case.service
    service.lose_reply = True
    assert case.sync().status == "pending"
    service.visible = True
    attempt = service.calls[0].intent.attempt
    receipt = service.receipts[attempt]
    if change == "unknown_actor":
        service.receipts[attempt] = replace(receipt, actor="someone-else")
    elif change == "wrong_work":
        service.receipts[attempt] = replace(receipt, key=replace(case.key, work_id="another"))
    elif change == "unattributed":
        service.receipts.clear()
    else:
        labels = {"state-0"} if change == "missing_kind" else {"kind/story", "state-0", "state-1"}
        service.receipts[attempt] = replace(receipt, native=replace(case.native, labels=frozenset(labels)))
    assert case.sync().status == "pending"
    assert case.attempts() == [("create", "pending")]
    service.receipts[attempt] = receipt
    assert case.sync().status == "verified"
    assert service.operations == ["create"]


def test_one_writer_cannot_acquire_another_outcomes_native_identity(tmp_path):
    case = Case(tmp_path)
    case.adopt()
    assert case.sync().status == "verified"
    old = case.native
    other = replace(case.key, work_id="other")
    request = replace(case.item.request, work_id="other", fields=frozenset({"title"}))
    moved = replace(case.item.work, key=other, fields=frozenset({("title", "Another title")}))
    case.save(replace(case.item, work=moved, request=request, approval=replace(case.item.approval, scope=(request,)),
                      rendering=None, paths=()))
    case.service.issues[other] = replace(old, issue=replace(old.issue, key=other))
    assert case.sync().status == "held"
    assert case.service.operations == ["description"]


def test_unqualified_current_jira_status_cannot_be_transitioned(tmp_path):
    case = Case(tmp_path)
    case.adopt()
    case.done()
    case.service.issues[case.key] = replace(case.native, status="unqualified")
    assert case.sync().status == "held" and not case.service.calls


def test_invalid_story_does_not_prevent_independent_work_or_get_a_lookup(tmp_path):
    case = Case(tmp_path)
    item = case.item
    invalid = replace(item, work=replace(item.work, key=replace(case.key, work_id="another")))
    assert case.facts.event
    case.facts.event = replace(case.facts.event, stories=(item, invalid, item))
    results = Coordinator(case.path).sync_stories(case.notice, case.facts, case.grants, case.service, enabled=True)
    assert [(result.key, result.status) for result in results] == [(invalid.work.key, "held"), (case.key, "verified")]
    assert set(case.service.reads) == {case.key}


def test_two_approved_keys_cannot_both_claim_one_native_issue(tmp_path):
    case = Case(tmp_path)
    case.adopt()
    item = case.item
    key = replace(case.key, work_id="another")
    request = replace(item.request, work_id=key.work_id, fields=frozenset({"status"}))
    other = replace(item, work=replace(item.work, key=key, members=frozenset({"sibling"}), fields=frozenset()),
                    approval=replace(item.approval, scope=(request,)), request=request, rendering=None, paths=())
    case.service.issues[key] = replace(case.native, issue=replace(case.native.issue, key=key))
    assert case.facts.event
    case.facts.event = replace(case.facts.event, stories=(item, other))
    grants = (case.grant, replace(case.grant, story=other))
    results = Coordinator(case.path).sync_stories(case.notice, case.facts, lambda: grants, case.service, enabled=True)
    assert [result.status for result in results] == ["held", "held"] and not case.service.calls


@pytest.mark.parametrize("proposal", ["carry", "split", "outside", "missing_remainder", "linked_remainder"])
def test_rollover_cannot_lose_outstanding_scope(tmp_path, proposal):
    case = Case(tmp_path)
    remainder = replace(case.key, work_id="later")
    if proposal == "outside":
        item = replace(case.item, work=replace(case.item.work, kind="outside", approved=False))
        refinement = Refinement(case.key, "period", changes=frozenset({"uncovered"}))
    else:
        case.adopt()
        case.done()
        item = case.item
        if proposal == "split":
            item = replace(item, work=replace(item.work, members=frozenset({"slice", "other"})))
        accepted = frozenset() if proposal == "carry" else frozenset({"slice"})
        refinement = Refinement(case.key, "period", accepted, remainder)
        if proposal == "linked_remainder":
            successor = replace(case.native.issue, key=remainder, reference="FAKE-3")
            case.grant = replace(case.grant, remainder=(successor, "103"))
            case.service.issues[remainder] = NativeStory(successor, "103", "Story", status="state-0",
                                                        predecessor=case.native.issue.reference)
    case.save(replace(item, refinement=refinement), kind="refinement", evidence="approved_period")
    result = case.sync()
    if proposal == "linked_remainder":
        assert result.status == "verified" and case.native.issue.closed
    else:
        assert result.status == "held" and not case.service.calls


@given(st.sets(st.sampled_from(["kind/story", "state-0", "state-1", "state-2", "state-3", "state-4"])),
       st.booleans(), st.sets(st.text(max_size=16), max_size=5))
def test_status_is_recognized_only_as_a_complete_native_representation(managed, closed, unrelated):
    workflow: Workflow = tuple((state, f"state-{i}") for i, state in enumerate(STATES))
    issue = Issue(StoryKey("consumer", "destination", "work"), "1", "1", closed, True)
    labels = frozenset(managed | {f"team/{name}" for name in unrelated})
    native = NativeStory(issue, "101", "issue", labels=labels)
    expected = [state for state, label in workflow if managed == {"kind/story", label}
                and closed == (state in {"Done", "Won't Do"})]
    assert native.lifecycle(workflow) == (expected[0] if expected else None)


def test_gate_checkpoint_still_succeeds_on_tracker_timeout(cycle, capsys, monkeypatch, tmp_path):
    root, core = cycle.root, cycle.core
    source = Repository("github", "https://github.com", REPOSITORY)
    write_story(root, source)
    paths = ("AGENTS.md", "dbsctr-tracker.toml", "approved.json")
    record_evidence(cycle, "domain", paths=paths)
    capsys.readouterr()
    results = []

    def capture(*, worktree, cycle, head, gates):
        item = story(worktree, head, source)
        item = replace(item, request=WORK, approval=replace(item.approval, scope=(WORK,)))
        service = Service(ISSUES)
        service.lose_reply = True
        issue = Issue(item.work.key, "FAKE-1", "1", False, True,
                      frozenset({("title", "Human"), ("description", "Old")}))
        service.issues[item.work.key] = NativeStory(issue, "101", "Story", status="state-0")
        notice = Notice("gate_commit", worktree, cycle, head, frozenset(gates))
        facts = ReadFacts(Enrollment(worktree, source, (ISSUES,), True),
                          SavedEvent(notice, head, "saved_gate_commit", (item,)))
        grant = Grant(item, "robot", frozenset({"description"}), service.workflow, native_id="101")
        results.extend(Coordinator(tmp_path / "journal").sync_stories(
            notice, facts, lambda: (grant,), service, enabled=True,
        ))

    monkeypatch.setattr(core.sys, "argv", ["dbsctrctl", "gate-commit", "--message", "Synthetic change",
                                          "--gates", "domain", "--paths", *paths])
    assert core.main(tracker_checkpoint=capture) == 0
    output = capsys.readouterr()
    assert output.out.strip() == git(root, "rev-parse", "HEAD")
    assert "private payload" not in output.err
    assert results[0].status == "pending" and results[0].step == "description"
    assert json.loads(cycle.path.read_text())["gates"]["domain"]["result"] == "passed"
