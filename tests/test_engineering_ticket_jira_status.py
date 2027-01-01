"""Synthetic human-owned Jira documents; no provider or write adapter."""
from dataclasses import replace
import json

import pytest

from test_engineering_ticket_jira_story import KEY, NATIVE, WORKFLOW, jira, project, response
from engineering_ticket_upkeep.declaration import WorkScope
from engineering_ticket_upkeep.reconciliation import Issue


SCOPE = WorkScope(KEY.work_id, "issues", frozenset({"status"}), NATIVE.key)


def paragraph(value):
    return jira.block("paragraph", [jira.text(value)])


def bullets(*blocks):
    return jira.block("bulletList", [jira.block("listItem", [item]) for item in blocks])


def document():
    listing = bullets(paragraph("Owner"), paragraph("Next"))
    listing["content"][0]["content"].append(bullets(paragraph("[x] item: delivered")))
    return {"type": "doc", "version": 1, "content": [
        jira.block("heading", [jira.text("Context")], level=2),
        jira.block("paragraph", [
            {"type": "text", "text": "Private note:", "marks": [{"type": "strong"}]},
            jira.text(" compare A & B → "), jira.code_text("a_b"),
        ]),
        listing,
    ]}


def observe(payload, scope=SCOPE, workflow=WORKFLOW, resolutions=None):
    return jira.observe_status_only(payload, response_site=NATIVE.site, expected=NATIVE, key=KEY,
                                    story_type_id="10", workflow=workflow, scope=scope,
                                    terminal_resolutions=resolutions)


def wire(doc, **changes):
    return json.dumps(response(description=doc, **changes)).encode()


def test_preserves_document_without_exposing_an_editable_issue():
    doc = document()
    observed = observe(wire(doc))
    assert observed.key == KEY and observed.native == NATIVE and observed.status == "To Do"
    assert not isinstance(observed, Issue) and "Private note" not in repr(observed)
    assert json.loads(observed.adf) == doc
    assert observed == observe(json.dumps(response(description=doc), sort_keys=True, ensure_ascii=False).encode())
    with pytest.raises(ValueError, match="jira_unsupported_adf"):
        project(wire(doc))


@pytest.mark.parametrize("change", ["mark", "order", "depth", "text", "time", "status", "title"])
def test_observed_revision_detects_drift(change):
    doc = document()
    before = observe(wire(doc))
    heading, para, listing = doc["content"]
    changes = {}
    if change == "mark":
        para["content"][0]["marks"][0]["type"] = "code"
    elif change == "order":
        listing["content"].reverse()
    elif change == "depth":
        doc["content"].append(listing["content"][0]["content"].pop())
    elif change == "text":
        heading["content"][0]["text"] += "!"
    elif change == "time":
        changes["updated"] = "2026-01-02T03:04:05.001+0000"
    elif change == "title":
        changes["summary"] = "Edited title"
    else:
        changes["status"] = {"id": "12"}
    after = observe(wire(doc, **changes))
    assert after.revision != before.revision
    assert (after.adf == before.adf) == (change in {"time", "status", "title"})


@pytest.mark.parametrize("wrong", [None, replace(SCOPE, issue_key=None), replace(SCOPE, work_id="other"),
                                   replace(SCOPE, capability="planning"), replace(SCOPE, full_description=True),
                                   replace(SCOPE, fields=frozenset({"status", "description"}))])
def test_requires_exact_status_scope(wrong):
    with pytest.raises(ValueError, match="jira_status_scope_mismatch"):
        observe(wire(document()), wrong)


@pytest.mark.parametrize("fault", ["extra", "version", "mark", "block", "nesting", "empty", "surrogate",
                                   "duplicate", "size", "identity", "status", "type", "time", "level"])
def test_invalid_input_never_returns_partial_facts(fault):
    doc = document()
    heading, para, listing = doc["content"]
    if fault == "extra":
        para["attrs"] = {}
    elif fault == "version":
        doc["version"] = True
    elif fault == "level":
        heading["attrs"]["level"] = True
    elif fault == "mark":
        para["content"][0]["marks"] = [{"type": "strong", "attrs": {}}]
    elif fault == "block":
        heading["type"] = "media"
    elif fault == "nesting":
        for _ in range(20):
            listing = jira.block("bulletList", [jira.block("listItem", [paragraph("more"), listing])])
        doc["content"][-1] = listing
    elif fault == "empty":
        listing["content"] = []
    elif fault == "surrogate":
        heading["content"][0]["text"] = "\ud800"
    payload = wire(doc)
    if fault == "duplicate":
        payload = b'{"key":"duplicate",' + payload[1:]
    elif fault == "size":
        payload += b" " * (256 * 1024)
    elif fault == "identity":
        payload = payload.replace(NATIVE.key.encode(), b"OTHER")
    elif fault == "status":
        payload = wire(doc, status={"id": "unknown"})
    elif fault == "type":
        payload = wire(doc, issuetype={"id": "10", "name": "Task"})
    elif fault == "time":
        payload = wire(doc, updated="yesterday")
    with pytest.raises(ValueError, match="^jira_") as error:
        observe(payload)
    assert "Private note" not in str(error.value)


def test_list_depth_boundary():
    doc = document()
    for _ in range(6):
        doc["content"][-1] = jira.block("bulletList", [
            jira.block("listItem", [paragraph("parent"), doc["content"][-1]]),
        ])
    assert json.loads(observe(wire(doc)).adf) == doc
    doc["content"][-1] = jira.block("bulletList", [
        jira.block("listItem", [paragraph("parent"), doc["content"][-1]]),
    ])
    with pytest.raises(ValueError, match="jira_unsupported_adf"):
        observe(wire(doc))


def test_terminal_outcomes_preserve_identical_human_document():
    workflow = WORKFLOW[:-1] + (("Won't Do", "14"),)
    pair = (("Done", "7"), ("Won't Do", "8"))
    def terminal(resolution):
        return observe(wire(document(), status={"id": "14"}, resolution=resolution), SCOPE, workflow, pair)
    done, retired = terminal({"id": "7"}), terminal({"id": "8"})
    assert (done.status, retired.status) == ("Done", "Won't Do")
    assert done.adf == retired.adf and done.revision != retired.revision
    with pytest.raises(ValueError):
        terminal(None)
