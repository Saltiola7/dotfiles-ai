"""End-to-end synthetic Discovery custody to one read-only GET callback."""
from dataclasses import replace
from hashlib import sha256
import hmac
import json
import stat

import pytest

from test_engineering_ticket_github_link_read import LINK, SCOPE, URL
from engineering_ticket_upkeep.github_link_read import ReadResult, Receipt, link_read
from engineering_ticket_upkeep import github_public_link as public
from integration_coordinator.discovery_approval import _write
from integration_coordinator.discovery_link_receipt import (
    CurrentLinkSelection, LinkVerifier, consume_public_link, issue_link,
)
from integration_coordinator.lifecycle import Custody

ISSUER = "a" * 64


def test_issuance_refuses_unapproved_scope_before_custody_write(tmp_path):
    store = Custody(tmp_path)
    with pytest.raises(ValueError, match="link_discovery_approval_unavailable"):
        issue_link(store, LINK, ISSUER, approve_exact=lambda *_: False)
    assert not store.directory.exists()


@pytest.mark.parametrize("case", [
    "valid", "duplicate_selection", "revoked", "stale_issuer", "wrong_kind",
    "corrupt", "public_mode", "different_work", "different_issue", "forged_digest", "wrong_readback",
])
def test_synthetic_custody_to_exact_get(tmp_path, case):
    store = Custody(tmp_path)
    receipt = issue_link(
        store, LINK, ISSUER, approve_exact=lambda payload, issuer: (
            payload == LINK.signed_bytes() and issuer == ISSUER
        ),
    )
    identity = receipt.proof.decode()
    record = store.object_path(identity)
    assert stat.S_IMODE(record.stat().st_mode) == 0o600
    selected = (identity,)
    revision = ISSUER
    request = LINK
    if case == "duplicate_selection":
        selected = (identity, identity)
    elif case == "revoked":
        selected = ()
    elif case == "stale_issuer":
        revision = "b" * 64
    elif case == "wrong_kind":
        identity = _write(store, "discovery_scope_approval", {
            "issuer_revision": ISSUER, "canonical_link": LINK.signed_bytes().decode(),
        })
        receipt = Receipt(LINK, identity.encode())
        selected = (identity,)
    elif case == "corrupt":
        record.write_bytes(b"{}")
    elif case == "public_mode":
        record.chmod(0o644)
    elif case == "different_work":
        request = replace(LINK, work_id="synthetic/other")
        receipt = replace(receipt, link=request)
    elif case == "different_issue":
        request = replace(LINK, native=replace(LINK.native, issue_id=43))
        receipt = replace(receipt, link=request)
    elif case == "forged_digest":
        receipt = replace(receipt, proof=b"0" * 64)
    calls = []

    def get(url):
        calls.append(url)
        raw = {"url": URL, "repository_url": URL.rsplit("/issues/", 1)[0],
               "id": 42, "number": 17, "node_id": "I_example", "body": "synthetic"}
        return ReadResult(200, URL, 99 if case == "wrong_readback" else 31, json.dumps(raw).encode())

    result = link_read(request, SCOPE, (receipt,), verify_discovery=LinkVerifier(store, revision, selected),
                       get_issue=get, enabled=True)
    expected = {"valid": "verified_link_read", "wrong_readback": "held_readback"}
    assert result == expected.get(case, "held_authority")
    assert calls == ([URL] if case in expected else [])


@pytest.mark.parametrize("case", [
    "valid_twice", "default_off", "absent", "forged_selection", "revoked",
    "stale_issuer", "stale_scope", "duplicate", "wrong_work", "wrong_native", "launch_kind",
])
def test_authenticated_selection_to_public_wire_twice(tmp_path, monkeypatch, case):
    store = Custody(tmp_path)
    receipt = issue_link(store, LINK, ISSUER, approve_exact=lambda *_: True)
    selected = (receipt.proof.decode(),)
    request = LINK
    scope = LINK
    revision = ISSUER
    if case == "revoked":
        selected = ()
    elif case == "duplicate":
        selected *= 2
    elif case == "stale_issuer":
        revision = "b" * 64
    elif case == "stale_scope":
        scope = request = replace(LINK, scope_sha256="1" * 64)
    elif case == "wrong_work":
        request = replace(LINK, work_id="synthetic/not_adopted")
    elif case == "wrong_native":
        request = replace(LINK, native=replace(LINK.native, number=18))
    elif case == "launch_kind":
        selected = (_write(store, "discovery_scope_approval", {
            "issuer_revision": ISSUER, "canonical_link": LINK.signed_bytes().decode(),
        }),)
    selection = CurrentLinkSelection(scope, revision, selected)
    key = b"synthetic selection authority only"
    message = json.dumps([scope.signed_bytes().decode(), revision, selected]).encode()
    signature = hmac.digest(key, message, "sha256")
    if case == "forged_selection":
        signature = b"invalid"
    selections = []
    calls = []

    def current():
        selections.append(True)
        if case == "absent" or not hmac.compare_digest(hmac.digest(key, message, "sha256"), signature):
            return None
        return selection

    def get(path):
        calls.append(path)
        repo_url = URL.rsplit("/issues/", 1)[0]
        if path == "/repos/synthetic/fixture":
            return json.dumps({"full_name": "synthetic/fixture", "id": 31, "url": repo_url,
                               "private": False, "visibility": "public"}).encode()
        assert path == "/repos/synthetic/fixture/issues/17"
        return json.dumps({"url": URL, "repository_url": repo_url, "id": 42, "number": 17,
                           "node_id": "I_example", "body": "Synthetic approved read"}).encode()

    monkeypatch.setattr(public, "_get", get)
    result = "verified_link_read" if case == "valid_twice" else "held_authority"
    for _ in range(2):
        assert consume_public_link(store, request, select_current=current,
                                   enabled=case != "default_off") == result
    assert len(selections) == (0 if case == "default_off" else 2)
    assert calls == (["/repos/synthetic/fixture", "/repos/synthetic/fixture/issues/17"] * 2
                     if case == "valid_twice" else [])
