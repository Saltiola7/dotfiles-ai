"""Offline Jira projection against synthetic native responses and saved Story events."""
from dataclasses import dataclass, replace
import json
from pathlib import Path
import sys

import pytest
from hypothesis import example, given, strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.core import Approval, Coordinator, Coverage, Issue, TrackerUnavailable
from engineering_ticket_upkeep.event_preview import preview
from engineering_ticket_upkeep.jira_readback import (
    NativeIssue, encode, project_raw_issue, readback, text,
)
from test_engineering_ticket_guarded_upkeep import Case

MARKDOWN = (
    "## Evidence\n\n"
    "- Verify approved source\n"
    "- Read [artifact](https://example.invalid/artifact)\n"
)


def equivalent():
    doc = encode(MARKDOWN)
    nodes = doc["content"][1]["content"][1]["content"][0]["content"]
    href = nodes[-1]["marks"][0]["attrs"]["href"]
    nodes[:] = [text("Re"), text("ad "), text("arti", href), text("fact", href)]
    return json.loads(json.dumps(doc, sort_keys=True))


@dataclass
class Fake:
    document: dict
    destination: str = "synthetic-jira-project"
    key: str = "FAKE-1"
    verified: bool = True
    discovery: bool = True
    writes: int = 0

    def search(self, work_id):
        return Coverage(True, (Issue("FAKE-1", "r1", ""),) if self.discovery else ())

    def read(self, key):
        # A native adapter would independently verify provider/site/project/issue ID.
        if not self.verified:
            raise TrackerUnavailable("unverified native identity")
        try:
            canonical = readback(self.document)
        except ValueError as error:
            raise TrackerUnavailable("unrepresentable readback") from error
        return Issue(self.key, "r1", canonical)

    def replace_description(self, key, revision, description):
        self.writes += 1
        return False  # No synthetic grant of conditional-write capability here.

    def create(self, work_id, description):
        assert readback(encode(description)) == description
        self.discovery = True
        raise TimeoutError("synthetic lost response")


@dataclass
class Fallback:
    retained: bool = False
    removals: int = 0

    def retain(self, approval):
        self.retained = True

    def remove(self, approval):
        assert self.retained
        self.removals += 1


def change_href(doc):
    runs = doc["content"][1]["content"][1]["content"][0]["content"]
    for run in runs[2:]:
        run["marks"][0]["attrs"]["href"] = "https://example.invalid/different"


def test_equivalent_adf_avoids_rewrite(tmp_path):
    fake = Fake(equivalent())
    assert readback(fake.document) == MARKDOWN
    request = Approval(fake.destination, "synthetic/work", MARKDOWN, "FAKE-1", True)
    assert Coordinator(tmp_path / "journal").upkeep(request, fake, enabled=True) == "FAKE-1"
    assert fake.writes == 0


@pytest.mark.parametrize("case", ["same", "different_href", "unknown_node", "unsupported_mark",
                                  "wrong_key", "unverified_identity", "wrong_destination"])
def test_fallback_clears_only_for_verified_equivalent_readback(tmp_path, case):
    fake = Fake(equivalent(), discovery=False)
    fallback = Fallback()
    coordinator = Coordinator(tmp_path / "journal")
    request = Approval(fake.destination, "synthetic/work", MARKDOWN)
    assert coordinator.upkeep(request, fake, enabled=True, fallback=fallback) == "pending"
    assert fallback.retained
    if case == "different_href":
        change_href(fake.document)
        assert "[artifact](https://example.invalid/different)" in readback(fake.document)
    elif case == "unknown_node":
        fake.document["content"][1]["content"].append({"type": "inlineCard"})
    elif case == "unsupported_mark":
        fake.document["content"][1]["content"][1]["content"][0]["content"][2]["marks"][0]["attrs"]["title"] = "Extra"
    elif case == "wrong_key":
        fake.key = "FAKE-2"
    elif case == "unverified_identity":
        fake.verified = False
    elif case == "wrong_destination":
        fake.destination = "different-project"
    coordinator.upkeep(request, fake, enabled=True, fallback=fallback)
    assert fallback.removals == (1 if case == "same" else 0)
    assert fake.writes == 0


@pytest.mark.parametrize("markdown", [MARKDOWN.replace("Evidence", "**Evidence**"),
                                      MARKDOWN.replace("artifact)", "artifact?x=1)")])
def test_unsupported_markdown_fails_closed(markdown):
    with pytest.raises(ValueError):
        encode(markdown)


def test_multiple_sections_and_same_label_links_keep_exact_targets(tmp_path):
    links = " ".join(f"[artifact](https://example.invalid/item-{n})" for n in range(13))
    markdown = (
        "## Summary\n\nSynthetic work only\n\n"
        f"## Evidence\n\nRead {links} before review\n\n"
        "## Steps\n\n- Check source\n- Verify scope\n- Read result\n\n"
        "## Outcome\n\nLeave remote state untouched\n"
    )
    encoded = encode(markdown)
    returned = json.loads(json.dumps(encoded, sort_keys=True))
    counts = {"heading": 0, "listItem": 0, "link": 0}

    def count(node):
        kind = node["type"]
        if kind in counts:
            counts[kind] += 1
        for child in node.get("content", []) + node.get("marks", []):
            count(child)

    count(returned)
    assert counts == {"heading": 4, "listItem": 3, "link": 13}
    assert readback(returned) == markdown
    fake = Fake(returned)
    request = Approval(fake.destination, "synthetic/work", markdown, "FAKE-1", True)
    assert Coordinator(tmp_path / "journal").upkeep(request, fake, enabled=True) == "FAKE-1"
    assert fake.writes == 0


NATIVE = NativeIssue("https://jira.example.invalid", "10001", "10042", "FAKE-1")
STORY = NativeIssue("https://jira.example.invalid", "10001", "102", "FAKE-2")


def raw_response(description, identity=NATIVE):
    return {"id": identity.issue_id, "key": identity.key, "fields": {
        "project": {"id": identity.project_id}, "description": description,
    }}


def project(response, expected=NATIVE):
    payload = json.dumps(response, sort_keys=True).encode()
    return project_raw_issue(payload, response_site=expected.site, expected=expected)


def paragraph_runs(item):
    paragraph, = item["content"]
    return paragraph["content"]


@pytest.mark.parametrize(("stage", "rows"), [
    pytest.param("approval", "- [ ] slice: awaiting evidence\n", id="approval"),
    pytest.param("standalone", "- [ ] slice: awaiting evidence\n", id="standalone"),
    pytest.param("partial", "- [ ] A_2.3-4: awaiting evidence\n- [x] slice: delivered\n", id="partial"),
    pytest.param("verified", "- [x] slice: delivered\n", id="verified"),
])
def test_jira_round_trips_preview_and_guarded_story(tmp_path, stage, rows):
    case = Case(tmp_path)
    if stage == "standalone":
        case.save(replace(case.item, work=replace(case.item.work, kind="standalone")),
                  kind="standalone_registered", evidence="registration")
        case.facts.enrollment = (replace(case.facts.enrollment[0], allow_standalone=True),)
    elif stage in {"partial", "verified"}:
        case.adopt()
        case.done()
        if stage == "partial":
            work = replace(case.item.work, members=frozenset({"slice", "A_2.3-4"}))
            case.save(replace(case.item, work=work), kind="verified_delivery", evidence="verified_delivery")
        case.facts.issue = case.service.inventory(case.key)

    proposal, = preview(case.notice, case.facts, enabled=True).decisions
    body = dict(proposal.changes)["description"]
    assert body.endswith("## Progress\n\n" + rows)
    assert case.sync().status == "verified"
    written = dict(case.native.issue.fields)["description"]
    assert project(raw_response(encode(written), STORY), STORY) == body


@given(member=st.from_regex(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", fullmatch=True),
       state=st.sampled_from(["awaiting evidence", "planned", "active", "review", "retired", "delivered"]))
@example(member="0" + "_" * 127, state="retired")
@example(member="Z", state="delivered")
def test_progress_is_literal_even_when_split_at_every_character(member, state):
    row = f"[{'x' if state == 'delivered' else ' '}] {member}: {state}"
    body = f"{MARKDOWN}\n## Progress\n\n- {row}\n"
    doc = encode(body)
    bullets = doc["content"][-1]
    assert bullets["type"] == "bulletList"
    item, = bullets["content"]
    assert item == {"type": "listItem", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": row}]},
    ]}
    paragraph_runs(item)[:] = [text(char) for char in row]
    assert project(raw_response(doc)) == body


PROGRESS = "## Progress\n\n- [ ] slice: review\n"


def test_progress_keeps_the_raw_issue_size_bound():
    payload = json.dumps(raw_response(encode(PROGRESS))).encode().ljust(256 * 1024)
    assert project_raw_issue(payload, response_site=NATIVE.site, expected=NATIVE) == PROGRESS
    with pytest.raises(ValueError, match="jira_raw_json_required"):
        project_raw_issue(payload + b" ", response_site=NATIVE.site, expected=NATIVE)


@pytest.mark.parametrize("row", [
    "[X] slice: delivered", "[x] slice: active", "[ ] slice: delivered", "[] slice: review",
    "[ ]  slice: review", "[ ] slice:review", "[ ] slice: review ", "[ ] slice: unknown",
    "[ ] _slice: review", "[ ] slïce: review", "[ ] a/b: review", f"[ ] {'s' * 129}: review",
    "[ ] `slice`: review", "[ ] other [label]: review",
])
def test_invalid_progress_refused_in_both_directions(row):
    with pytest.raises(ValueError):
        encode(f"## Progress\n\n- {row}\n")
    doc = encode(PROGRESS)
    paragraph_runs(doc["content"][-1]["content"][0])[:] = [text(row)]
    with pytest.raises(ValueError, match="jira_unsupported_adf"):
        project(raw_response(doc))


@pytest.mark.parametrize("body", [
    PROGRESS.rstrip("\n"), PROGRESS.replace("Progress", "Evidence"),
    PROGRESS.replace("- ", ""), PROGRESS.replace("- ", "Intervening paragraph\n\n- "),
    PROGRESS + "\n- [x] other: delivered\n", "## Progress\n\n- [arbitrary]\n",
])
def test_checklist_syntax_is_local_to_the_immediate_progress_list(body):
    with pytest.raises(ValueError):
        encode(body)


@pytest.mark.parametrize("change", ["heading", "task", "attrs", "code", "link", "empty"])
def test_native_progress_requires_unmarked_text_in_context(change):
    doc = encode(PROGRESS)
    heading, bullets = doc["content"]
    item, = bullets["content"]
    runs = paragraph_runs(item)
    if change == "heading":
        heading["content"] = [text("Evidence")]
    elif change == "task":
        bullets["type"] = "taskList"
        item["type"] = "taskItem"
    elif change == "attrs":
        runs[0]["attrs"] = {}
    elif change == "code":
        runs[0]["marks"] = [{"type": "code"}]
    elif change == "link":
        runs[:] = [text("[ ] "), text("slice", "https://example.invalid/a"), text(": review")]
    else:
        runs.append(text(""))
    with pytest.raises(ValueError, match="jira_unsupported_adf"):
        project(raw_response(doc))


@pytest.mark.parametrize("change", ["checked", "missing", "repeated", "reordered", "identity", "marked"])
def test_lost_create_stays_pending_until_exact_progress_is_observed(tmp_path, monkeypatch, change):
    case = Case(tmp_path)
    case.save(replace(case.item, work=replace(case.item.work, members=frozenset({"one", "two"}))))
    service = case.service
    service.lose_reply = True
    assert case.sync().status == "pending"
    service.visible = True
    service.lose_reply = False
    body = dict(case.native.issue.fields)["description"]
    response = raw_response(encode(body), STORY)
    rows = response["fields"]["description"]["content"][-1]["content"]
    if change == "checked":
        paragraph_runs(rows[0])[:] = [text("[x] one: delivered")]
    elif change == "missing":
        rows.pop()
    elif change == "repeated":
        rows.append(rows[0])
    elif change == "reordered":
        rows.reverse()
    elif change == "identity":
        response["id"] = "99999"
    else:
        paragraph_runs(rows[0])[0]["marks"] = [{"type": "strong"}]

    def observe(intent):
        fields = dict(case.native.issue.fields) | {"description": project(response, STORY)}
        issue = replace(case.native.issue, fields=frozenset(fields.items()))
        return replace(service.receipts[intent.attempt], native=replace(case.native, issue=issue))

    monkeypatch.setattr(service, "observe", observe)
    assert case.sync().status == "pending"
    assert case.attempts() == [("create", "pending")]
    response = raw_response(encode(body), STORY)
    assert case.sync().status == "verified"
    assert service.operations == ["create"]
    assert case.native.lifecycle(service.workflow) == "To Do"


class RawFake(Fake):
    site = NATIVE.site
    payload = b""

    def read(self, key):
        try:
            markdown = project_raw_issue(self.payload, response_site=self.site, expected=NATIVE)
        except ValueError as error:
            raise TrackerUnavailable(str(error)) from error
        return Issue(key, "unqualified-revision", markdown)


def test_raw_equivalent_response_reaches_coordinator_without_rewrite(tmp_path):
    tracker = RawFake(equivalent())
    tracker.payload = json.dumps(raw_response(tracker.document), sort_keys=True).encode()
    request = Approval(tracker.destination, "synthetic/work", MARKDOWN, NATIVE.key, True)
    assert Coordinator(tmp_path / "journal").upkeep(request, tracker, enabled=True) == NATIVE.key
    assert tracker.writes == 0


@pytest.mark.parametrize(("variant", "reason"), [
    ("markdown", "jira_raw_adf_required"), ("html", "jira_raw_adf_required"),
    ("wrong_site", "jira_issue_identity_mismatch"), ("wrong_id", "jira_issue_identity_mismatch"),
    ("wrong_key", "jira_issue_identity_mismatch"), ("wrong_project", "jira_issue_identity_mismatch"),
    ("duplicate", "jira_invalid_raw_json"), ("version", "jira_unsupported_adf"),
    ("unknown", "jira_unsupported_adf"), ("envelope", "jira_invalid_issue_shape"),
])
def test_invalid_raw_read_never_rewrites_or_retires_fallback(tmp_path, variant, reason):
    tracker = RawFake(equivalent(), discovery=False)
    response = raw_response(tracker.document)
    if variant in {"markdown", "html"}:
        response["fields"]["description"] = MARKDOWN if variant == "markdown" else "<h2>Evidence</h2>"
    elif variant == "wrong_site":
        tracker.site = "https://other.example.invalid"
    elif variant == "wrong_id":
        response["id"] = "99999"
    elif variant == "wrong_key":
        response["key"] = "FAKE-2"
    elif variant == "wrong_project":
        response["fields"]["project"]["id"] = "99999"
    elif variant == "version":
        tracker.document["version"] = 2
    elif variant == "unknown":
        tracker.document["content"][1]["content"].append({"type": "inlineCard"})
    elif variant == "envelope":
        response = {"issue": response, "appliedContentFormat": "markdown"}
    tracker.payload = json.dumps(response).encode()
    if variant == "duplicate":
        tracker.payload = b'{"id":"ambiguous",' + tracker.payload[1:]
    with pytest.raises(ValueError, match=reason):
        project_raw_issue(tracker.payload, response_site=tracker.site, expected=NATIVE)

    coordinator = Coordinator(tmp_path / "journal")
    fallback = Fallback()
    request = Approval(tracker.destination, "synthetic/work", MARKDOWN)
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    managed = Approval(tracker.destination, "synthetic/work", MARKDOWN, NATIVE.key, True)
    assert coordinator.upkeep(managed, tracker, enabled=True) == "pending"
    assert fallback.retained and fallback.removals == 0
    assert tracker.writes == 0

    tracker.site = NATIVE.site
    tracker.payload = json.dumps(raw_response(equivalent())).encode()
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == NATIVE.key
    assert fallback.removals == 1


def test_raw_link_mismatch_does_not_retire_fallback(tmp_path):
    tracker = RawFake(equivalent(), discovery=False)
    coordinator = Coordinator(tmp_path / "journal")
    fallback = Fallback()
    request = Approval(tracker.destination, "synthetic/work", MARKDOWN)
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    change_href(tracker.document)
    tracker.payload = json.dumps(raw_response(tracker.document)).encode()
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    assert fallback.retained and fallback.removals == 0
