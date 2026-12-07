"""Synthetic inline code tests. No provider data or transport."""

import json

import pytest

from test_engineering_ticket_jira_readback import (
    Approval, Coordinator, Fallback, NATIVE, RawFake, encode, project_raw_issue, raw_response,
    readback,
)

DESCRIPTION = (
    "## Evidence\n\n"
    "- Preserve ```  x  ` y ``  ``` beside [artifact](https://example.invalid/exact)\n"
    "- Preserve `   ` and `[literal](https://example.invalid/raw)`\n"
)


def code_node(doc):
    return doc["content"][1]["content"][0]["content"][0]["content"][1]


def test_split_code_readback_is_noop_with_exact_whitespace_and_link(tmp_path):
    doc = encode(DESCRIPTION)
    node = code_node(doc)
    assert node == {"type": "text", "text": " x  ` y `` ", "marks": [{"type": "code"}]}
    runs = doc["content"][1]["content"][0]["content"][0]["content"]
    runs[1:2] = [dict(node, text=node["text"][:5]), dict(node, text=node["text"][5:])]
    raw = json.dumps(raw_response(doc), sort_keys=True).encode()
    assert project_raw_issue(raw, response_site=NATIVE.site, expected=NATIVE) == DESCRIPTION
    tracker = RawFake(doc)
    tracker.payload = raw
    request = Approval(tracker.destination, "synthetic/work", DESCRIPTION, NATIVE.key, True)
    assert Coordinator(tmp_path / "journal").upkeep(request, tracker, enabled=True) == NATIVE.key
    assert tracker.writes == 0


@pytest.mark.parametrize("case", ["changed_code", "wrong_identity", "mixed_marks", "multiline"])
def test_changed_or_unverified_code_cannot_retire_fallback(tmp_path, case):
    doc = encode(DESCRIPTION)
    tracker = RawFake(doc, discovery=False)
    fallback = Fallback()
    coordinator = Coordinator(tmp_path / "journal")
    request = Approval(tracker.destination, "synthetic/work", DESCRIPTION)
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"

    different = raw_response(doc)
    if case == "changed_code":
        code_node(doc)["text"] += "extra"
        assert readback(doc) != DESCRIPTION
    elif case == "wrong_identity":
        different["id"] = "99999"
    elif case == "mixed_marks":
        code_node(doc)["marks"].append({"type": "link", "attrs": {"href": "https://example.invalid/x"}})
    else:
        code_node(doc)["text"] += "\nnext line"
    tracker.payload = json.dumps(different).encode()
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == "pending"
    assert fallback.retained and fallback.removals == 0 and tracker.writes == 0

    tracker.payload = json.dumps(raw_response(encode(DESCRIPTION))).encode()
    assert coordinator.upkeep(request, tracker, enabled=True, fallback=fallback) == NATIVE.key
    assert fallback.removals == 1
