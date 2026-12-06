"""Discovery fixture only. The supported Markdown subset is deliberately narrow."""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.core import Approval, Coordinator, Coverage, Issue, TrackerUnavailable

MARKDOWN = (
    "## Evidence\n\n"
    "- Verify approved source\n"
    "- Read [artifact](https://example.invalid/artifact)\n"
)
from engineering_ticket_upkeep.jira_readback import (
    NativeIssue, encode, project_raw_issue, readback, text,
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


def raw_response(description):
    return {"id": NATIVE.issue_id, "key": NATIVE.key, "fields": {
        "project": {"id": NATIVE.project_id}, "description": description,
    }}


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
