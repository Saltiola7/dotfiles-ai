"""Synthetic wire contract for receipt-gated public GitHub reads."""
from dataclasses import replace
import json

import pytest

from test_engineering_ticket_github_link_read import LINK, SCOPE, URL, sign, verify
from engineering_ticket_upkeep import github_public_link as public

REPO = "/repos/synthetic/fixture"
ISSUE = REPO + "/issues/17"


@pytest.mark.parametrize("case", ["off", "invalid_receipt", "unbound_issue", "invalid_scope"])
def test_no_network_before_valid_receipt(monkeypatch, case):
    monkeypatch.setattr(public, "HTTPSConnection",
                        lambda *_a, **_k: pytest.fail("network must not be attempted"))
    request = replace(LINK, native=replace(LINK.native, number=18)) if case == "unbound_issue" else LINK
    receipt = sign(LINK)
    if case == "invalid_receipt":
        receipt = replace(receipt, proof=b"forged")
    assert public.read_public_link(
        request, "0" * 64 if case == "invalid_scope" else SCOPE, (receipt,),
        verify_discovery=verify, enabled=case != "off",
    ) == "held_authority"


@pytest.mark.parametrize("case", [
    "ok", "private", "internal", "wrong_repo", "wrong_repo_url", "wrong_repo_id",
    "repo_403", "repo_429", "repo_302", "repo_non_json", "repo_duplicate",
    "issue_403", "issue_429", "issue_302", "issue_id", "pr", "timeout", "oversize",
])
def test_exact_get_sequence_and_failure_boundary(monkeypatch, case):
    calls = []
    closed = []
    repo = {"full_name": "synthetic/fixture", "id": 31, "url": public.ORIGIN + REPO,
            "private": False, "visibility": "public"}
    issue = {"url": URL, "repository_url": public.ORIGIN + REPO, "id": 42, "number": 17,
             "node_id": "I_example", "body": "Redacted fixture"}
    if case == "private":
        repo["private"] = True
    elif case == "internal":
        repo["visibility"] = "internal"
    elif case == "wrong_repo":
        repo["full_name"] = "synthetic/other"
    elif case == "wrong_repo_url":
        repo["url"] += "/other"
    elif case == "wrong_repo_id":
        repo["id"] = 32
    elif case == "issue_id":
        issue["id"] = 43
    elif case == "pr":
        issue["pull_request"] = {}

    class Connection:
        def __init__(self, host, timeout):
            assert host == "api.github.com" and timeout == 5

        def request(self, method, path, headers):
            assert method == "GET" and path in {REPO, ISSUE}
            assert set(headers) == {"Accept", "X-GitHub-Api-Version", "User-Agent"}
            calls.append(path)
            self.path = path

        def getresponse(self):
            if case == "timeout":
                raise TimeoutError()
            self.status = 200
            if case in {"repo_403", "repo_429", "repo_302"} and self.path == REPO:
                self.status = int(case.split("_")[1])
            if case in {"issue_403", "issue_429", "issue_302"} and self.path == ISSUE:
                self.status = int(case.split("_")[1])
            return self

        def getheader(self, name, default):
            assert self.status == 200 and name == "Content-Type"
            return "text/html" if case == "repo_non_json" else "application/json; charset=utf-8"

        def read(self, limit):
            assert self.status == 200 and limit == public._MAX_BODY + 1
            if case == "oversize":
                return b"x" * limit
            data = json.dumps(repo if self.path == REPO else issue).encode()
            return b'{"id":31,' + data[1:] if case == "repo_duplicate" else data

        def close(self):
            closed.append(True)

    monkeypatch.setattr(public, "HTTPSConnection", Connection)
    monkeypatch.setenv("GH_TOKEN", "synthetic_environment_token_not_for_transport")
    monkeypatch.setenv("HTTPS_PROXY", "https://untrusted.example.invalid")
    result = public.read_public_link(LINK, SCOPE, (sign(LINK),), verify_discovery=verify, enabled=True)
    assert result == ("verified_link_read" if case == "ok" else "held_readback")
    assert calls == ([REPO, ISSUE] if case in {"ok", "issue_403", "issue_429", "issue_302", "issue_id", "pr"}
                     else [REPO])
    assert len(closed) == len(calls)
