"""Offline HTTP-boundary double, not an OpenCode runtime qualification."""
from base64 import b64encode
from collections import Counter
from copy import copy
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
from threading import Barrier, Event, Lock

import pytest
from test_draft_worker_batch import APPROVED_AT, EXPIRES, NOW, Fixture, batch, selection
from test_initiative_managed_registration import Registration
from integration_coordinator import initiative_controller as ic, initiative_opencode as oc

PID, VERSION, PORT = 4242, "2.4.5", 41820
QUAL = oc.Qualification(f"http://127.0.0.1:{PORT}", PID, VERSION, "4" * 64)
PASSWORD = "synthetic-fixture-only"
AUTH = "Basic " + b64encode(("opencode:" + PASSWORD).encode()).decode()

class Response:
    def __init__(self, value):
        self.status = 204 if value is None else 200
        if isinstance(value, dict) and value.get("_tag") == "SessionNotFoundError":
            self.status = 404
        self.stream = BytesIO(b"" if value is None else json.dumps(value).encode())

    def read1(self, n):
        return self.stream.read(n)

    def getheader(self, name, default):
        return "application/json" if name.lower() == "content-type" else default

def test_managed_wire_recovery_and_two_fixture_jobs_overlap(monkeypatch, tmp_path):
    labels = ("first", "independent")
    runtime = Fixture(tmp_path)
    claims = {k: selection()[k] for k in labels}
    review = batch.prepare(runtime, claims, APPROVED_AT, EXPIRES)
    runtime.grant = batch.accept(runtime, claims, APPROVED_AT, EXPIRES,
                                review["approval_digest"], lambda: NOW)
    graph = review["graph"]
    approval = batch.authority.CustodyAuthority._review(
        runtime.grant, *batch.authority.read_grant(runtime.custody, runtime.grant), None)
    activations = {k: ic.Activation.from_launch(approval, k, runtime.launch(runtime.grant, graph, k),
                                             managed=True) for k in labels}
    by_session = {a.session_id: a for a in activations.values()}
    sessions, inbox, running = {}, {}, set()
    mutations = Counter()
    gate, lock = Barrier(2, timeout=4), Lock()
    overlapped = set()
    visible = Event()
    jobs = []
    def work(a):
        gate.wait()
        with lock:
            assert running == set(by_session)
            overlapped.add(a.session_id)
        checkout = Path(a.launch.checkout)
        checkout.mkdir()
        (checkout / (a.slice_id + ".txt")).write_text("fixture result\n")

    def handle(method, path, body):
        if method == "GET" and path == "/api/info":
            return {"version": VERSION, "pid": PID}
        if method == "POST" and path == "/api/session":
            sid = body["id"]
            a = by_session[sid]
            assert body == {"id": sid, "agent": a.launch.agent, "location": {"directory": a.launch.checkout}}
            with lock:
                assert sid not in sessions
                mutations[sid, "create"] += 1
                sessions[sid] = body
            return {"data": body}
        if method == "GET" and path == "/api/session/active":
            with lock:
                return {"data": dict.fromkeys(running, {})}
        fields = path.removeprefix("/api/session/").split("/")
        sid, *tail = fields
        a = by_session[sid]
        if method == "GET" and not tail and sid not in sessions:
            return {"_tag": "SessionNotFoundError", "sessionID": sid, "message": "missing"}
        assert sid in sessions
        if method == "GET":
            with lock:
                if not tail:
                    return {"data": sessions[sid]}
                if tail == ["inbox"]:
                    return {"data": [inbox[sid]] if sid in inbox and (a.slice_id != "first" or visible.is_set()) else []}
                if tail == ["message?limit=1"]:
                    return {"data": [{"id": a.message_id}] if sid in running else []}
        if method == "POST" and tail == ["prompt"]:
            assert body["id"] == a.message_id and body["delivery"] == "queue" and body["resume"] is False
            assert body["metadata"] == {"dbsctrInitiativeActivation": a.activation_id}
            with lock:
                assert sid not in inbox and sid not in running
                mutations[sid, "park"] += 1
                msg = {"id": a.message_id, "sessionID": sid, "type": "user", "delivery": "queue",
                       "payload": {"text": body["text"], "metadata": body["metadata"]}}
                inbox[sid] = msg
            if a.slice_id == "first":
                raise TimeoutError("effect committed; response lost")
            return {"data": msg}
        if method == "PATCH" and tail == ["inbox", a.message_id]:
            assert body == {"delivery": "steer"}
            with lock:
                assert sid in inbox and sid not in running
                mutations[sid, "release"] += 1
                del inbox[sid]
                running.add(sid)
            jobs.append(pool.submit(work, a))
            return None
        raise AssertionError((method, path))

    class Connection:
        def __init__(self, host, port, timeout):
            assert (host, port) == ("127.0.0.1", PORT) and timeout > 0
        def request(self, method, path, body, headers):
            assert headers["Authorization"] == AUTH and headers["Accept"] == "application/json"
            self.pending = method, path, json.loads(body) if body is not None else None
        def getresponse(self):
            return Response(handle(*self.pending))
        def close(self):
            pass

    monkeypatch.setattr(oc.http.client, "HTTPConnection", Connection)
    def writer():
        return oc.OpenCodeWriter(QUAL, oc.LoopbackTransport(QUAL, PASSWORD), managed=True)
    for key in labels:
        runtime.registrars[key] = Registration(writer())
    runtime.worker_writer = lambda _item: writer()
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert batch.build(runtime, runtime.grant, lambda: NOW)["first"]["state"] == "uncertain"
        assert not running
        # New controller/store handles over the same durable grant and SQLite journals.
        resumed = copy(runtime)
        assert batch.build(resumed, resumed.grant, lambda: NOW)["first"]["state"] == "uncertain"
        assert not running
        visible.set()
        result = batch.build(resumed, resumed.grant, lambda: NOW)
        assert {key: row["session_id"] for key, row in result.items()} == {
            key: act.session_id for key, act in activations.items()}
        assert {row["state"] for row in result.values()} == {"dispatched"}
        assert batch.build(copy(resumed), resumed.grant, lambda: NOW) == result
        for job in jobs:
            job.result(timeout=5)
    assert all(len(registration.calls) == 1 for registration in runtime.registrars.values())
    assert overlapped == set(by_session)
    assert mutations == Counter({(sid, stage): 1 for sid in by_session for stage in ("create", "park", "release")})
    for key in labels:
        assert [p.name for p in (tmp_path / key).iterdir()] == [key + ".txt"]
