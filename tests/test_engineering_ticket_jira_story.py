"""One synthetic Jira Story read, with coverage and decisions owned by the planner."""
from dataclasses import replace
import json

import pytest
from hypothesis import given, strategies as st

from test_engineering_ticket_jira_readback import NATIVE, paragraph_runs, raw_response
from engineering_ticket_upkeep import jira_readback as jira
from engineering_ticket_upkeep.declaration import Destination
from engineering_ticket_upkeep.reconciliation import (
    Binding, Decision, Inventory, Issue, MANAGED_FIELDS, StoryKey, Work, plan,
)
from engineering_ticket_upkeep.story_effects import Workflow


KEY = StoryKey("consumer", Destination("jira", NATIVE.site, project_id=NATIVE.project_id).issue_identity(), "outcome")
WORKFLOW: Workflow = (
    ("To Do", "11"), ("In Progress", "12"), ("In Review", "13"), ("Done", "14"), ("Won't Do", "15"),
)
TITLE = "Track delivery"
ROW = "[ ] slice: awaiting evidence"
BODY = f"## Context\n\nSynthetic Story\n\n## Progress\n\n- {ROW}\n"
WORK = Work(KEY, "source", "initiative", frozenset({"slice"}),
            frozenset({("title", TITLE), ("description", BODY)}))
BINDING = Binding(KEY, WORK.source_revision, MANAGED_FIELDS)


def response(**changes: object) -> dict:
    issue = raw_response(jira.encode(BODY))
    issue["fields"].update({
        "summary": TITLE, "issuetype": {"id": "10", "name": "Story", "subtask": False},
        "status": {"id": "11"}, "resolution": None, "updated": "2026-01-02T03:04:05.000+0000",
    })
    issue["fields"].update(changes)
    return issue


def project(payload: bytes, *, key: StoryKey = KEY, expected: jira.NativeIssue = NATIVE,
            workflow: Workflow = WORKFLOW, site: str = NATIVE.site,
            terminal_resolutions: jira.TerminalResolutions | None = None) -> Issue:
    return jira.project_mapped_story(payload, response_site=site, expected=expected, key=key,
                                     story_type_id="10", workflow=workflow,
                                     terminal_resolutions=terminal_resolutions)


def read(**changes: object) -> Issue:
    return project(json.dumps(response(**changes)).encode())


def decide(issue: Issue) -> Decision:
    inventory = Inventory(KEY, complete=True, issues=frozenset({issue}), approved_issue=NATIVE.key)
    result, = plan([WORK], [BINDING], [inventory])
    return result


@pytest.mark.parametrize(("changes", "correction"), [
    ({"summary": " Track delivery "}, ("title", TITLE)),
    ({"description": jira.encode(BODY.replace(ROW, "[x] slice: delivered"))}, ("description", BODY)),
    ({"status": {"id": "13", "name": "To Do"}}, ("status", "To Do")),
])
def test_planner_detects_only_the_changed_field(changes, correction):
    current = read()
    assert decide(current).reason == "already_current"
    changed = read(**changes)
    assert changed.revision != current.revision
    result = decide(changed)
    assert result.action == "update" and result.changes == (correction,)
    assert result.issue == NATIVE.key and result.issue_revision == changed.revision
    assert result.status == "To Do" and not result.evidence


@pytest.mark.parametrize(("state", "native_id"), WORKFLOW)
def test_mapping_controls_status_and_closed_history(state, native_id):
    closed = state in {"Done", "Won't Do"}
    status = {"id": native_id, "statusCategory": {"key": "done" if closed else "indeterminate"}}
    issue = read(summary="Historical title", status=status, resolution={"id": "7"} if closed else None)
    assert issue.key == KEY and issue.reference == NATIVE.key and issue.exact is True
    assert issue.closed is closed
    assert issue.fields == {("title", "Historical title"), ("description", BODY), ("status", state)}
    result = decide(issue)
    if closed:
        assert result.action == "noop" and result.reason == "preserve_closed_story"
        assert not result.changes and not result.evidence
        assert read(summary="Historical title", status=status, resolution={"id": "8"}).revision != issue.revision
    else:
        assert result.action == "update"


def test_snapshot_revision_detects_new_observation_without_manufacturing_edits():
    before = read()
    after = read(updated="2026-01-02T03:04:05.001+0000")
    assert len(before.revision) == 64 and before.revision != after.revision
    assert decide(after).reason == "already_current"
    assert decide(after).issue_revision == after.revision
    assert read(labels=["human"], comment={"total": 1}) == before


def test_native_identity_is_part_of_the_revision():
    another = replace(NATIVE, issue_id="10101")
    raw = json.dumps(response() | {"id": another.issue_id}).encode()
    assert project(raw, expected=another).revision != read().revision
    with pytest.raises(ValueError, match="jira_issue_identity_mismatch"):
        project(raw)


@given(split=st.integers(1, len(ROW) - 1), order=st.permutations(WORKFLOW))
def test_equivalent_read_preserves_observation_across_order_and_text_runs(split, order):
    issue = response()
    runs = paragraph_runs(issue["fields"]["description"]["content"][-1]["content"][0])
    runs[:] = [jira.text(ROW[:split]), jira.text(ROW[split:])]
    assert project(json.dumps(issue, sort_keys=True).encode(), workflow=tuple(order)) == read()


def test_one_read_cannot_prove_coverage_adoption_or_resolve_an_attempt():
    issue = read()
    base = Inventory(KEY, complete=True, issues=frozenset({issue}), approved_issue=NATIVE.key)
    for inventory, expected in (
        (replace(base, complete=False), "hold"),
        (replace(base, fresh=False), "hold"),
        (replace(base, issues=base.issues | {read(summary="Second observation")}), "hold"),
        (replace(base, approved_issue=None), "adopt"),
        (replace(base, uncertain_intent=True), "pending"),
    ):
        result, = plan([WORK], [BINDING], [inventory])
        assert result.action == expected and not result.changes


@pytest.mark.parametrize("workflow", [
    WORKFLOW[:-1], WORKFLOW + WORKFLOW[:1], WORKFLOW[:-1] + (("Done", "15"),),
    WORKFLOW[:-1] + (("Won't Do", "14"),), WORKFLOW[:-1] + (("Won't Do", "014"),),
    WORKFLOW[:-1] + (("Other", "15"),), WORKFLOW[:-1] + (("Won't Do", 15),),
])
def test_whole_workflow_must_be_unambiguous_even_for_an_open_story(workflow):
    with pytest.raises(ValueError):
        project(json.dumps(response()).encode(), workflow=workflow)


@pytest.mark.parametrize("changes", [
    {"project": {"id": "99"}},
    {"summary": ""}, {"summary": "  "}, {"summary": "private\ntext"}, {"summary": None},
    {"issuetype": {"id": "10", "name": "Task"}}, {"issuetype": {"id": "11", "name": "Story"}},
    {"issuetype": {"id": "10", "name": "Story", "subtask": True}},
    {"status": {"id": "17", "name": "To Do"}}, {"status": {"id": 11}},
    {"status": {"id": "11", "statusCategory": {"key": "done"}}},
    {"status": {"id": "14", "statusCategory": {"key": "new"}}, "resolution": {"id": "7"}},
    {"status": {"id": "14"}}, {"status": {"id": "15"}, "resolution": {}},
    {"status": {"id": "14"}, "resolution": {"id": "７"}},
    {"resolution": {"id": "7"}}, {"status": []}, {"issuetype": None},
    {"updated": "2026-02-30T12:00:00.000+0000"}, {"updated": "2026-01-02T03:04:05.000"},
    {"updated": True}, {"description": "rendered"}, {"description": jira.encode(BODY) | {"version": True}},
])
def test_invalid_or_inconsistent_fields_refuse_the_entire_observation(changes):
    with pytest.raises(ValueError, match=r"^jira_[a-z_]+$"):
        read(**changes)


@pytest.mark.parametrize("missing", list(response()["fields"]))
def test_missing_fields_do_not_gain_defaults(missing):
    issue = response()
    del issue["fields"][missing]
    payload = json.dumps(issue).encode()
    with pytest.raises(ValueError):
        project(payload)
    if missing not in {"project", "description"}:
        assert jira.project_raw_issue(payload, response_site=NATIVE.site, expected=NATIVE) == BODY


@pytest.mark.parametrize("override", [
    {"expected": None}, {"key": None},
    {"site": "https://other.example.invalid"}, {"expected": replace(NATIVE, issue_id="42")},
    {"expected": replace(NATIVE, key="FAKE-2")}, {"expected": replace(NATIVE, project_id="99")},
    {"key": replace(KEY, consumer="")}, {"key": replace(KEY, work_id=" ")},
    {"key": replace(KEY, destination=Destination("jira", NATIVE.site, project_id="99").issue_identity())},
])
def test_binding_must_match_the_exact_issue(override):
    with pytest.raises(ValueError, match=r"^jira_[a-z_]+$"):
        project(json.dumps(response()).encode(), **override)


def test_bounded_unambiguous_raw_response_required():
    raw = json.dumps(response()).encode()
    assert project(raw.ljust(256 * 1024)) == project(raw)
    for bad in (
        raw.ljust(256 * 1024 + 1), b"\xff", b"[]", raw[:-1],
        raw.replace(b'"id": "11"', b'"id": "12", "id": "11"'),
        raw.replace(b"Synthetic Story", b"\\ud800"), raw[:-1] + b', "extra": NaN}',
    ):
        with pytest.raises(ValueError, match=r"^jira_[a-z_]+$"):
            project(bad)


SHARED: Workflow = (
    ("To Do", "11"), ("In Progress", "12"), ("In Review", "13"), ("Done", "14"), ("Won't Do", "14"),
)
RESOLUTIONS: jira.TerminalResolutions = (("Done", "7"), ("Won't Do", "8"))


def shared(**changes: object) -> Issue:
    return project(json.dumps(response(**changes)).encode(),
                   workflow=SHARED, terminal_resolutions=RESOLUTIONS)


@pytest.mark.parametrize(("resolution", "state"), [("7", "Done"), ("8", "Won't Do")])
def test_shared_terminal_status_selects_the_outcome_by_approved_resolution(resolution, state):
    issue = shared(status={"id": "14", "statusCategory": {"key": "done"}}, resolution={"id": resolution})
    assert issue.closed and issue.fields == {("title", TITLE), ("description", BODY), ("status", state)}
    result = decide(issue)
    assert result.action == "noop" and result.reason == "preserve_closed_story"
    assert not result.changes and not result.evidence


def test_shared_terminal_status_changes_only_how_the_outcome_is_selected():
    current = read()
    open_issue = shared()
    assert not open_issue.closed and open_issue == current
    assert decide(open_issue).reason == "already_current"
    for state, separate, resolution in (("Done", "14", "7"), ("Won't Do", "15", "8")):
        # The shared and the separate bindings differ only in the native status ID.
        changes = {"status": {"id": "14"}, "resolution": {"id": resolution}}
        assert dict(shared(**changes).fields)["status"] == state
        assert dict(read(status={"id": separate}, resolution=changes["resolution"]).fields)["status"] == state
    assert shared(status={"id": "14"}, resolution={"id": "7"}).revision != shared(
        status={"id": "14"}, resolution={"id": "8"}).revision


@pytest.mark.parametrize("resolution", [None, {}, {"id": None}, {"id": "9"}, {"id": "07"}, {"id": "７"}, {"id": 7}, "7"])
def test_shared_terminal_status_refuses_any_resolution_the_consumer_did_not_approve(resolution):
    with pytest.raises(ValueError, match="^jira_unapproved_terminal_resolution$"):
        shared(status={"id": "14"}, resolution=resolution)


@pytest.mark.parametrize("binding", [
    (("Done", "7"),), (("Done", "7"), ("Done", "8")), (("Done", "7"), ("Won't Do", "7")),
    (("Done", "7"), ("To Do", "8")), (("Done", 7), ("Won't Do", "8")), (("Done", "7"), ("Won't Do", " 8")),
    (("Won't Do", "8"), ("Done", "7")), [("Done", "7"), ("Won't Do", "8")], "78",
])
def test_terminal_resolution_binding_must_name_each_terminal_state_once_in_order(binding):
    with pytest.raises(ValueError, match="^jira_invalid_terminal_resolutions$"):
        project(json.dumps(response()).encode(), terminal_resolutions=binding)


@pytest.mark.parametrize("workflow", [
    (("To Do", "11"), ("In Progress", "11"), ("In Review", "13"), ("Done", "14"), ("Won't Do", "14")),
    (("To Do", "11"), ("In Progress", "11"), ("In Review", "13"), ("Done", "14"), ("Won't Do", "15")),
    (("To Do", "11"), ("In Progress", "12"), ("In Review", "14"), ("Done", "14"), ("Won't Do", "14")),
    (("To Do", "11"), ("In Progress", "12"), ("In Review", "13"), ("Done", "11"), ("Won't Do", "15")),
])
@pytest.mark.parametrize(("status", "resolution"), [
    ("13", None), ("14", {"id": "7"}), ("14", {"id": "8"}), ("11", None), ("11", {}), ("11", {"id": None}),
])
def test_entire_map_is_validated_before_any_read(workflow, status, resolution):
    # Session B's r1 finding: a duplicate among the open states must not slip
    # through beside a shared terminal status, whatever status is then read.
    with pytest.raises(ValueError, match="^jira_invalid_workflow$"):
        project(json.dumps(response(status={"id": status}, resolution=resolution)).encode(),
                workflow=workflow, terminal_resolutions=RESOLUTIONS)


@pytest.mark.parametrize("workflow", [
    (("To Do", "11"), ("In Progress", "11"), ("In Review", "13"), ("Done", "14"), ("Won't Do", "15")),
    (("To Do", "14"), ("In Progress", "12"), ("In Review", "13"), ("Done", "14"), ("Won't Do", "14")),
])
def test_states_outside_the_terminal_pair_never_share_a_status(workflow):
    with pytest.raises(ValueError, match="^jira_invalid_workflow$"):
        project(json.dumps(response()).encode(), workflow=workflow, terminal_resolutions=RESOLUTIONS)


def test_shared_terminal_status_without_approved_resolutions_is_an_ambiguous_workflow():
    with pytest.raises(ValueError, match="^jira_invalid_workflow$"):
        project(json.dumps(response()).encode(), workflow=SHARED)


@pytest.mark.parametrize(("state", "native_id", "resolution"), [
    ("Done", "14", "9"), ("Done", "14", "7"), ("Won't Do", "15", "8"), ("Won't Do", "15", "7"),
])
def test_separate_terminal_statuses_keep_the_resolution_as_consistency_only(state, native_id, resolution):
    changes = {"status": {"id": native_id, "statusCategory": {"key": "done"}}, "resolution": {"id": resolution}}
    assert project(json.dumps(response(**changes)).encode(), terminal_resolutions=RESOLUTIONS) == read(**changes)


def test_shared_terminal_status_still_requires_a_consistent_category_and_resolution():
    with pytest.raises(ValueError, match="^jira_inconsistent_status$"):
        shared(status={"id": "14", "statusCategory": {"key": "new"}}, resolution={"id": "7"})
    with pytest.raises(ValueError, match="^jira_inconsistent_resolution$"):
        shared(resolution={"id": "7"})


@given(order=st.permutations(SHARED))
def test_equivalent_shared_terminal_workflow_preserves_the_observation(order):
    changes = {"status": {"id": "14"}, "resolution": {"id": "8"}}
    assert project(json.dumps(response(**changes)).encode(), workflow=tuple(order),
                   terminal_resolutions=RESOLUTIONS) == shared(**changes)
