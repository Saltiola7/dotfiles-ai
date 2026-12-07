"""No network or credential access. Verify the one-shot proof boundary."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json

import pytest

from test_engineering_ticket_forgejo_readback import ISSUE_URL, NATIVE, response
from engineering_ticket_upkeep import forgejo_issue_proof as proof

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
BINDING = proof.Enrollment(NATIVE, "synthetic")
PERMIT = proof.Permit(BINDING, NOW + timedelta(minutes=1))
TOKEN = "synthetic-sentinel"


@pytest.mark.parametrize(("enrollments", "permits", "now", "enabled"), [
    ((BINDING,), (PERMIT,), NOW, False),
    ((), (PERMIT,), NOW, True),
    ((BINDING, BINDING), (PERMIT,), NOW, True),
    ((BINDING,), (), NOW, True),
    ((BINDING,), (PERMIT, PERMIT), NOW, True),
    ((BINDING,), (replace(PERMIT, expires_at=NOW),), NOW, True),
    ((BINDING,), (replace(PERMIT, enrollment=replace(BINDING, account="wrong")),), NOW, True),
    ((BINDING,), (PERMIT,), NOW.replace(tzinfo=None), True),
])
def test_authority_before_loading_or_dispatch(enrollments, permits, now, enabled):
    def forbidden(_):
        pytest.fail("no secret load or network allowed")
    assert proof.prove(enrollments, permits, now=now, enabled=enabled,
                       load=forbidden, send=forbidden) == "held_authority"


@pytest.mark.parametrize("case", ["ok", "redirect", "401", "403", "404", "429", "timeout",
                                  "too_big", "duplicate", "wrong_id", "wrong_url"])
def test_exact_get_once_and_redacted_result(case, capsys):
    calls = []
    def send(request):
        calls.append(request)
        assert request.method == "GET" and request.url == ISSUE_URL
        assert request.authorization == "token " + TOKEN
        assert TOKEN not in repr(request)
        if case == "timeout":
            raise TimeoutError(TOKEN)
        data = response()
        if case == "wrong_id":
            data["id"] += 1
        body = json.dumps(data).encode()
        if case == "too_big":
            body = b"x" * (proof.MAX_BODY + 1)
        if case == "duplicate":
            body = b'{"id":142,' + body[1:]
        status = 302 if case == "redirect" else int(case) if case.isdecimal() else 200
        return proof.Response(status, ISSUE_URL + "?redirect" if case == "wrong_url" else ISSUE_URL, body)
    result = proof.prove((BINDING,), (PERMIT,), now=NOW,
                         load=lambda b: proof.Credential(b, TOKEN), send=send, enabled=True)
    assert len(calls) == 1
    assert (result == "verified") == (case == "ok")
    assert TOKEN not in result
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("token", ["", "x\r\ny", "x y"])
def test_unsafe_secret_never_reaches_sender(token):
    def forbidden(_):
        pytest.fail("must not dispatch")
    assert proof.prove((BINDING,), (PERMIT,), now=NOW, load=lambda b: proof.Credential(b, token),
                       send=forbidden, enabled=True) == "held_credential"


def test_credential_envelope_has_exact_binding_and_no_ambient_fallback(monkeypatch):
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", "/tmp/not-the-dedicated-unit")
    assert proof.load_systemd(BINDING) is None
    fields = dict(schema_version=1, operation=proof.OPERATION, account=BINDING.account,
                  origin=NATIVE.origin, repository=NATIVE.repository, repository_id=NATIVE.repository_id,
                  number=NATIVE.number, issue_id=NATIVE.issue_id, token=TOKEN)
    assert proof._decode_credential(json.dumps(fields).encode(), BINDING) == proof.Credential(BINDING, TOKEN)
    for key, altered in (("schema_version", True), ("operation", "write"), ("account", "other"),
                         ("origin", "https://other.invalid"), ("repository", "other/repo"),
                         ("repository_id", 999), ("number", 12), ("issue_id", 999), ("token", None)):
        assert proof._decode_credential(json.dumps({**fields, key: altered}).encode(), BINDING) is None


def test_direct_https_does_not_follow_redirect(monkeypatch):
    calls = []
    class Connection:
        def __init__(self, host, port, timeout):
            calls.append((host, port, timeout))
        def request(self, method, path, *, headers):
            calls.append((method, path))
            assert headers["Authorization"] == "token " + TOKEN
        def getresponse(self):
            return self
        status = 302
        def close(self):
            calls.append("closed")
    monkeypatch.setattr(proof, "HTTPSConnection", Connection)
    result = proof.send_direct(proof.Request(ISSUE_URL, "token " + TOKEN))
    assert result.status == 302
    assert calls == [("forge.example.invalid", None, 5),
                     ("GET", "/api/v1/repos/synthetic/consumer/issues/17"), "closed"]
