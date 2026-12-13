"""Synthetic signature verification and native issue ID binding. No transport."""

from dataclasses import replace
from hashlib import sha256
import hmac
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.github_link_read import Link, ReadResult, Receipt, link_read
from engineering_ticket_upkeep.github_readback import NativeIssue

KEY = b"synthetic issuer key, never used outside tests"
SCOPE = sha256(b"synthetic Discovery approval").hexdigest()
LINK = Link("synthetic/rollout", SCOPE, NativeIssue("synthetic/fixture", 31, 17, 42, "I_example"))
URL = "https://api.github.com/repos/synthetic/fixture/issues/17"


def sign(link):
    return Receipt(link, hmac.digest(KEY, link.signed_bytes(), "sha256"))


def verify(payload, proof):
    return hmac.compare_digest(hmac.digest(KEY, payload, "sha256"), proof)


@pytest.mark.parametrize("case", [
    "default", "absent", "duplicate", "another_work", "another_issue", "stale_scope",
    "forged", "tampered_pins", "unavailable_verifier",
])
def test_authority_holds_before_get(case):
    request = LINK
    scope = SCOPE
    receipt = sign(LINK)
    if case == "another_work":
        request = replace(LINK, work_id="synthetic/other")
    elif case in {"another_issue", "tampered_pins"}:
        request = replace(LINK, native=replace(LINK.native, number=18))
        if case == "tampered_pins":
            receipt = replace(receipt, link=request)
    elif case == "stale_scope":
        scope = "1" * 64
    elif case == "forged":
        receipt = replace(receipt, proof=b"not registered")
    receipts = () if case == "absent" else (receipt, receipt) if case == "duplicate" else (receipt,)

    def verify_or_fail(payload, proof):
        if case == "unavailable_verifier":
            raise OSError("not available")
        return verify(payload, proof)

    def get(_url):
        pytest.fail("unapproved link must never dispatch")

    kwargs = {} if case == "default" else {"enabled": True}
    assert link_read(request, scope, receipts, verify_discovery=verify_or_fail, get_issue=get,
                     **kwargs) == "held_authority"


@pytest.mark.parametrize("case", ["exact", "closed", "pr", "wrong_id", "wrong_node", "wrong_repo", "redirect", "403"])
def test_only_exact_matching_non_pr_read_is_verified(case, capsys):
    calls = []
    issue = {"url": URL, "repository_url": URL.rsplit("/issues/", 1)[0], "id": 42, "number": 17,
             "node_id": "I_example", "body": "redacted synthetic body",
             "title": "Unrelated title", "state": "closed" if case == "closed" else "open"}
    if case == "pr":
        issue["pull_request"] = {}
    elif case == "wrong_id":
        issue["id"] += 1
    elif case == "wrong_node":
        issue["node_id"] = "I_unrelated"

    def get(url):
        calls.append(url)
        return ReadResult(403 if case == "403" else 200, URL + "?changed" if case == "redirect" else URL,
                          99 if case == "wrong_repo" else 31, json.dumps(issue).encode())

    assert link_read(LINK, SCOPE, (sign(LINK),), verify_discovery=verify, get_issue=get,
                     enabled=True) == ("verified_link_read" if case in {"exact", "closed"} else "held_readback")
    assert calls == [URL]
    assert capsys.readouterr() == ("", "")
