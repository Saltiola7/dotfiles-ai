"""No network or real credentials. Exercise the coordinator with a v3 wire fixture."""
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
from time import time
from urllib.parse import parse_qs, urlsplit

import pytest

from test_engineering_ticket_jira_writer import ROUTE, setup_case
from engineering_ticket_upkeep import jira_transport as rest
from engineering_ticket_upkeep import jira_https, jira_pilot
from engineering_ticket_upkeep.core import Coordinator
from engineering_ticket_upkeep.host import Host


TARGET = rest.Target("11111111-2222-3333-4444-555555555555", ROUTE.native.site, "robot", "10001", "10",
                     "dbsctr-pilot-fixture")


class Wire:
    def __init__(self, server):
        self.server = server
        self.calls = []
        self.actor = TARGET.actor
        self.site = TARGET.site
        self.rows = [{"key": "FAKE-1", "id": "101", "fields": {
            "project": {"id": "10001"}, "issuetype": {"id": "10"}, "summary": "Historical",
            "labels": [], "updated": "2026-01-02T03:04:05.000+0000"}}]
        fields = server.issue["fields"]
        fields.update(labels=["synthetic-test", TARGET.marker], summary="[TEST] " + TARGET.marker,
                      creator={"accountId": TARGET.actor})
        self.rows.append({"key": "FAKE-2", "id": "102", "fields": fields})

    def __call__(self, cloud, token, method, path, body, timeout):
        assert cloud == TARGET.cloud and token == "fixture" and 0 < timeout <= 30
        self.calls.append((method, path))
        if path == "/rest/api/3/myself":
            return json.dumps({"accountId": self.actor, "active": True}).encode()
        if path == "/rest/api/3/serverInfo":
            return json.dumps({"baseUrl": self.site}).encode()
        if path.startswith("/rest/api/3/search/jql?"):
            query = parse_qs(urlsplit(path).query)
            assert query["jql"] == ["project = 10001 AND issuetype = 10 ORDER BY key ASC"]
            if "nextPageToken" not in query:
                if len(self.rows) == 1:
                    return json.dumps({"issues": self.rows, "isLast": True}).encode()
                return json.dumps({"issues": self.rows[:1], "isLast": False, "nextPageToken": "next"}).encode()
            assert query["nextPageToken"] == ["next"]
            return json.dumps({"issues": self.rows[1:], "isLast": True}).encode()
        return self.server.request(method, path, body, 5)


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    case, server = setup_case(tmp_path)
    wire = Wire(server)
    monkeypatch.setattr(rest, "_exchange", wire)
    monkeypatch.setattr(rest, "read_host", lambda: Host(True, "verified"))
    Coordinator(case.path)
    permit = rest.binding(TARGET, ROUTE, case.grant, case.path)
    credential = {"schema_version": 1, "binding": permit, "expires_at": int(time()) + 600, "token": "fixture"}
    monkeypatch.setattr(rest, "_credential_bytes", lambda: json.dumps(credential).encode())
    return case, wire, credential


def sync(case, enabled=True):
    result, = rest.sync(case.path, case.notice, case.facts, case.grants, TARGET, ROUTE,
                        timeout=5, enabled=enabled)
    return result.status


def test_live_shape_recovery(pilot):
    case, wire, _ = pilot
    wire.server.failure = "timeout"
    assert sync(case) == "pending"
    assert sync(case) == "verified"
    assert sync(case) == "unchanged"
    assert len(wire.server.calls) == 1
    assert case.attempts() == [("status", "verified")]
    wire.server.issue["fields"]["status"]["id"] = "10"
    assert sync(case) == "pending"
    assert len(wire.server.calls) == 1


def exercise(root, monkeypatch):
    consumer = root / "consumer"
    consumer.mkdir()
    case, server = setup_case(consumer)
    journal = root / "exercise.sqlite"
    Coordinator(journal)
    head = case.item.work.source_revision
    registration = {"worktree": str(consumer), "head": head, "journal": str(journal),
                    "key": "FAKE-2", "id": "102", "transition": "51",
                    "workflow": ["10", "11", "12", "13"], "resolutions": ["81", "82"]}
    raw = json.dumps({"target": asdict(TARGET), "registration": registration}).encode()
    credential = {"schema_version": 1, "binding": jira_pilot.scope_digest(raw),
                  "expires_at": int(time()) + 600, "token": "fixture"}
    inputs = {"jira-scope": raw, "jira-pilot": json.dumps(credential).encode()}
    monkeypatch.setattr(rest, "_credential_bytes", lambda name="jira-pilot": inputs[name])
    wire = Wire(server)
    monkeypatch.setattr(rest, "_exchange", wire)
    server.path = journal
    server.key = jira_pilot._parse(raw)[1].grant.story.work.key
    assert jira_pilot.run() == "pending"
    assert len(server.calls) == 1
    assert jira_pilot.run() == "verified"
    assert jira_pilot.run() == "unchanged"
    inputs.clear()
    assert jira_pilot.run() == "held"
    assert len(server.calls) == 1


def test_service_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(rest, "read_host", lambda: Host(True, "not_selected"))
    exercise(tmp_path, monkeypatch)


@pytest.mark.parametrize("profile,arch", [("omarchy", "arm64"), ("remote-user", "amd64")])
def test_installed_service(tmp_path, profile, arch):
    from test_tracker_distribution import PACKAGE, RECEIPT, SETTING, environment, profile_data, project, select

    data = profile_data(profile, "linux", arch)
    select(data, True, False)
    targets = [str(tmp_path / p) for p in (SETTING, PACKAGE, RECEIPT.parent)]
    project(tmp_path, data, "apply", "--parent-dirs", *targets)
    subprocess.run([sys.executable, "-IB", "-c", """
from pathlib import Path
import sys, pytest
home = Path.home()
sys.path.insert(0, str(home / '.config/dotfiles-ai'))
from engineering_ticket_upkeep import jira_pilot, jira_transport, jira_https
assert all(Path(m.__file__).is_relative_to(home) for m in (jira_pilot, jira_transport, jira_https))
sys.path.append(sys.argv[1])
from test_engineering_ticket_jira_transport import exercise
from test_engineering_ticket_jira_writer import test_last_read_before_dispatch
drift = home / 'drift'
drift.mkdir()
with pytest.MonkeyPatch.context() as patch:
    test_last_read_before_dispatch(drift, patch, 'revision')
with pytest.MonkeyPatch.context() as patch:
    exercise(home, patch)
""", str(Path(__file__).parent)], env=environment(tmp_path), cwd=tmp_path, check=True, timeout=40)
    journal = tmp_path / "exercise.sqlite"
    saved = journal.read_bytes()
    select(data, False, False)
    project(tmp_path, data, "apply", str(tmp_path / SETTING))
    assert journal.read_bytes() == saved


@pytest.mark.parametrize("fault", ["rotate", "truncated", "page_loop", "drift", "non_json", "journal", "lag"])
def test_reject_conflicts(pilot, monkeypatch, fault):
    case, wire, credential = pilot
    if fault == "journal":
        case.path.chmod(0o644)
    if fault == "lag":
        wire.rows[1]["fields"] = dict(wire.rows[1]["fields"], updated="2025-01-02T03:04:05.000+0000")

    def corrupt(*args):
        raw = wire(*args)
        if fault == "rotate":
            credential["token"] = "changed"
        if "/search/jql?" in args[3]:
            if fault == "truncated":
                return raw[:-1]
            if fault == "page_loop":
                return json.dumps({"issues": wire.rows[:1], "isLast": False, "nextPageToken": "repeat"}).encode()
            if fault == "drift":
                wire.rows[0]["fields"]["updated"] = "2026-01-02T03:04:05.333+0000"
            if fault == "non_json":
                return b"<html>"
        return raw

    monkeypatch.setattr(rest, "_exchange", corrupt)
    assert sync(case) in {"held", "pending"}
    assert not wire.server.calls


@pytest.mark.parametrize("problem", ["disabled", "expired", "binding", "actor", "site", "duplicate",
                                     "unmarked", "host", "token", "missing", "wrong_id", "probe", "creator"])
def test_fail_closed(pilot, problem, monkeypatch):
    case, wire, credential = pilot
    if problem == "expired":
        credential["expires_at"] = int(time()) - 1
    elif problem == "binding":
        credential["binding"] = "0" * 64
    elif problem == "actor":
        wire.actor = "other"
    elif problem == "site":
        wire.site = "https://another.invalid"
    elif problem == "duplicate":
        wire.rows[0]["fields"]["labels"] = [TARGET.marker]
    elif problem == "unmarked":
        wire.rows[1]["fields"]["labels"] = []
    elif problem == "host":
        monkeypatch.setattr(rest, "read_host", lambda: Host(False, "not_selected"))
    elif problem == "token":
        credential["token"] = "bad\nvalue"
    elif problem == "missing":
        wire.rows.pop()
    elif problem == "wrong_id":
        wire.rows[1]["id"] = "999"
    elif problem == "probe":
        credential["binding"] = rest.binding(TARGET)
    elif problem == "creator":
        wire.server.issue["fields"]["creator"]["accountId"] = "other"
    assert sync(case, problem != "disabled") in {"held", "skipped", "pending"}
    assert not wire.server.calls
    if problem in {"disabled", "expired", "binding", "host", "token", "probe"}:
        assert not wire.calls


def test_read_only_probe(pilot):
    _, wire, credential = pilot
    credential["binding"] = rest.binding(TARGET)
    assert not rest.probe(TARGET, timeout=5)
    wire.rows.pop()
    assert rest.probe(TARGET, timeout=5)
    assert all(method == "GET" for method, _ in wire.calls)


def test_timeout_is_single_and_redacted(monkeypatch):
    calls = []

    def timeout(argv, **kwargs):
        calls.append(argv)
        assert "fixture-secret" not in repr(argv) and not kwargs["env"]
        assert kwargs["timeout"] == 2 and kwargs["stderr"] == subprocess.DEVNULL
        raise subprocess.TimeoutExpired(argv, 2, output=b"fixture-secret")

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(rest.Unavailable) as failure:
        rest._exchange(TARGET.cloud, "fixture-secret", "GET", "/rest/api/3/myself", None, 2)
    assert len(calls) == 1 and "fixture-secret" not in repr(failure.value)
    assert failure.value.__context__ is None


def test_no_external_credential_fallback(monkeypatch):
    monkeypatch.delenv("CREDENTIALS_DIRECTORY", raising=False)
    with pytest.raises(rest.Unavailable):
        rest._credential_bytes()


def test_worker_rejects_invalid_route_without_diagnostics():
    with pytest.raises(rest.Unavailable):
        rest._exchange(TARGET.cloud, "fixture", "POST", "/rest/api/3/issue/102", {}, 5)


def test_private_credential_modes(tmp_path, monkeypatch):
    import os
    directory = f"/run/user/{os.getuid()}/credentials/dbsctr-jira-pilot.service"
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", directory)
    opened = os.open

    def redirect(path, flags, *args, **kwargs):
        return opened(tmp_path if path == directory else path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", redirect)
    private = tmp_path / "jira-pilot"
    private.write_bytes(b"fixture")
    private.chmod(0o400)
    assert rest._credential_bytes() == b"fixture"
    private.chmod(0o600)
    with pytest.raises(ValueError):
        rest._credential_bytes()
    private.rename(tmp_path / "other")
    private.symlink_to(tmp_path / "other")
    with pytest.raises(OSError):
        rest._credential_bytes()


@pytest.mark.parametrize("status", [200, 301, 307, 401, 429, 503])
def test_direct_https(monkeypatch, status):
    calls = []

    class Connection:
        def __init__(self, host, *, timeout):
            assert host == "api.atlassian.com" and timeout == 5

        def request(self, method, path, body, headers):
            calls.append(path)
            assert method == "GET" and body is None
            assert headers["Authorization"] == "Bearer fixture"

        def getresponse(self):
            self.status = status
            return self

        def getheader(self, name):
            return "application/json" if name == "Content-Type" else None

        def read(self, limit):
            assert limit == 1024 * 1024 + 1
            return b"{}"

        def close(self):
            pass

    monkeypatch.setattr(jira_https, "HTTPSConnection", Connection)
    result = jira_https.send(TARGET.cloud, "fixture", "GET", "/rest/api/3/myself", None, 5)
    assert result == (b"{}" if status == 200 else None)
    assert calls == [f"/ex/jira/{TARGET.cloud}/rest/api/3/myself"]
