"""Fixture-only checks for the OpenCode v2 writer adapter.

Parked, released and delivered are proven from the session inbox and exact
message, so these checks script native resources rather than an event log.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from dataclasses import replace
import json
from pathlib import Path
import sys
from threading import Barrier
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import core, initiative_controller as controller, initiative_opencode as native


CHECKOUT = "/fixture/qualified/checkout"
AGENT = "build-gpt"
DIGEST = "a" * 64
SERVICE = "http://127.0.0.1:43822"
VERSION = "2.3.2"
TARGET = controller.Target("https://forge.example.invalid", "example/fixture", "refs/heads/main")
APPROVAL = controller.Approval("b" * 64, TARGET, "c" * 64, DIGEST, (controller.Slice("fixture"),))
LAUNCH = controller.Launch("d" * 64, "e" * 40, CHECKOUT, "fixture-cycle", AGENT)
ACTIVATION = controller.Activation.from_launch(APPROVAL, "fixture", LAUNCH)
SID, MID, AID = ACTIVATION.session_id, ACTIVATION.message_id, ACTIVATION.activation_id
SESSION = f"/api/session/{SID}"
MANAGED = controller.Activation.from_launch(APPROVAL, "fixture", LAUNCH, managed=True)
TEXT = f"Continue the approved DBSCTR Initiative activation {AID}. Resolve its exact launch and scope from the private coordinator."
META = {"dbsctrInitiativeActivation": AID}


@pytest.fixture
def activation():
    return ACTIVATION


def session(**changes):
    return native.Response(200, {"data": {"id": SID, "agent": AGENT,
        "location": {"directory": CHECKOUT}, **changes}})


def inbox(**changes):
    return {"type": "user", "delivery": "queue", "payload": {"text": TEXT, "metadata": META}, **changes}


class ScriptedTransport:
    def __init__(self, *steps):
        self.steps = list(steps)
        self.calls = []
        self.witness = native.Qualification(SERVICE, 4100, VERSION, DIGEST)

    def qualification(self):
        return self.witness

    def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        assert self.steps, f"unexpected request: {method} {path}"
        expected_method, expected_path, response = self.steps.pop(0)
        assert (method, path) == (expected_method, expected_path)
        if isinstance(response, Exception):
            raise response
        return response


def writer(transport):
    return native.OpenCodeWriter(native.Qualification(SERVICE, 4100, VERSION, DIGEST), transport)


def managed(transport):
    return native.OpenCodeWriter(transport.witness, transport, managed=True)


def session_for(activation, **changes):
    return native.Response(200, {"data": {"id": activation.session_id, "agent": AGENT,
        "location": {"directory": CHECKOUT}, **changes}})


def location_route(directory):
    return "/api/location?" + urlencode({"location[directory]": directory})


def location(directory, project):
    return native.Response(200, {
        "directory": directory,
        "project": {"id": project, "directory": "/fixture/repo", "canonical": "/fixture/repo"},
    })


def item_for(activation, **changes):
    text, metadata = native._prompt(activation)
    return {"id": activation.message_id, "sessionID": activation.session_id, "type": "user", "delivery": "queue",
            "payload": {"text": text, "metadata": metadata}, **changes}


def parked(activation, waiting=None):
    """Session readback, the only waiting item, and an inactive session."""
    waiting = [item_for(activation)] if waiting is None else waiting
    return [("GET", f"/api/session/{activation.session_id}", session_for(activation)),
            ("GET", f"/api/session/{activation.session_id}/inbox", native.Response(200, {"data": waiting})),
            ("GET", "/api/session/active", native.Response(200, {"data": {}}))]


def released(activation, started):
    """Session.Message.User is scoped by its GET path, not an inbox sessionID."""
    item = {"id": activation.message_id, "type": "user", "time": {"created": 1000},
            **item_for(activation)["payload"]}
    return [("GET", f"/api/session/{activation.session_id}", session_for(activation)),
            ("GET", f"/api/session/{activation.session_id}/inbox", native.Response(200, {"data": []})),
            ("GET", f"/api/session/{activation.session_id}/message/{activation.message_id}",
             native.Response(200, {"data": item}) if started else native.Response(404, {}))]


@pytest.mark.parametrize("field,wrong", [
    ("id", None), ("id", "msg_unrelated"), ("sessionID", None),
])
def test_park_needs_reserved_id_even_with_exact_payload(field, wrong):
    item = item_for(MANAGED)
    if wrong is None:
        del item[field]
    else:
        item[field] = wrong
    with pytest.raises(core.Ambiguous):
        managed(ScriptedTransport(*parked(MANAGED, [item]))).observe_dispatch(MANAGED)


@pytest.mark.parametrize("change", [
    {"id": "msg_other"}, {"sessionID": "ses_other"}, {"sessionID": None}, {"type": "assistant"},
    {"delivery": "steer"},
    {"metadata": None}, {"text": "unrelated"}, {"files": ["unexpected"]},
    [], [{}], {"id": MANAGED.message_id, "type": "user", "payload": item_for(MANAGED)["payload"]},
])
def test_release_cannot_be_proved_by_wrong_or_malformed_history(change):
    steps = released(MANAGED, True)
    response = steps[-1][2].value
    if isinstance(change, dict) and "payload" not in change:
        response["data"].update(change)
    else:
        response["data"] = change
    transport = ScriptedTransport(*steps, *released(MANAGED, True))
    writer = managed(transport)
    with pytest.raises(core.Ambiguous):
        writer.observe_release(MANAGED)
    assert writer.observe_release(MANAGED).delivered
    assert all(method == "GET" for method, _, _ in transport.calls)


def test_writer_qualification_binds_native_service_process():
    service = native.Qualification(SERVICE, 4100, VERSION, DIGEST)
    assert service != replace(service, pid=4101)


@pytest.mark.parametrize("project", [None, "other"])
def test_wave_writer_refuses_a_wrong_project_before_parking(project):
    transport = ScriptedTransport(("GET", f"/api/session/{MANAGED.session_id}", session_for(MANAGED, projectID=project)))
    agent = native.OpenCodeWriter(transport.witness, transport, managed=True, session_project=lambda _: "project1")
    with pytest.raises(core.Ambiguous, match="project_changed"):
        agent.dispatch(MANAGED)
    assert [method for method, *_ in transport.calls] == ["GET"]


def test_wave_missing_message_after_release_requires_readback():
    steps = list(released(MANAGED, started=False))
    steps[0] = ("GET", steps[0][1], session_for(MANAGED, projectID="project1"))
    transport = ScriptedTransport(*steps)
    agent = native.OpenCodeWriter(transport.witness, transport, managed=True, session_project=lambda _: "project1")
    with pytest.raises(core.Ambiguous, match="release_unconfirmed"):
        agent.observe_release(MANAGED)
    assert [method for method, *_ in transport.calls] == ["GET"] * 3


def test_numeric_loopback_transport_allows_only_the_exact_release_route(monkeypatch):
    calls = []

    class EmptyResponse:
        status = 204

        def read1(self, _size):
            return b""

    class Connection:
        def __init__(self, host, port, *, timeout):
            assert (host, port) == ("127.0.0.1", 43822)
            assert timeout > 0

        def request(self, method, path, *, body, headers):
            calls.append((method, path, json.loads(body)))
            assert headers["Authorization"].startswith("Basic ")

        def getresponse(self):
            return EmptyResponse()

        def close(self):
            pass

    monkeypatch.setattr(native.http.client, "HTTPConnection", Connection)
    transport = native.LoopbackTransport(native.Qualification(SERVICE, 4100, VERSION, DIGEST), "fixture-only")
    path = f"{SESSION}/inbox/{MID}"
    assert transport.request("PATCH", path, {"delivery": "steer"}) == native.Response(204, None)
    with pytest.raises(core.Invalid):
        transport.request("PATCH", SESSION + "/inbox/invalid", {"delivery": "steer"})
    assert calls == [("PATCH", path, {"delivery": "steer"})]


@pytest.mark.parametrize("change", [{"pid": 4211}, {"version": "2.3.3"}, {"writer_digest": "b" * 64}])
def test_witness_drift_blocks_all_native_requests(activation, change):
    transport = ScriptedTransport()
    transport.witness = replace(transport.witness, **change)
    with pytest.raises((core.Conflict, core.Unavailable)):
        writer(transport).create_session(activation)
    assert transport.calls == []


def test_activation_is_bound_to_the_qualified_writer_before_transport(activation):
    other = controller.Activation.from_launch(replace(APPROVAL, writer_digest="9" * 64), "fixture", LAUNCH)
    transport = ScriptedTransport()
    with pytest.raises(core.Conflict, match="opencode_writer_activation_drift"):
        writer(transport).create_session(other)
    assert transport.calls == []


@pytest.mark.parametrize("managed_activation", [False, True])
def test_create_uses_bound_id_directory_agent_and_independent_readback(activation, managed_activation):
    if managed_activation:
        activation = MANAGED
    sid = activation.session_id
    path = f"/api/session/{sid}"
    row = session_for(activation)
    transport = ScriptedTransport(("POST", "/api/session", row), ("GET", path, row))
    agent = native.OpenCodeWriter(transport.witness, transport, managed=managed_activation,
                                  session_project=(lambda _: None) if managed_activation else None)
    result = agent.create_session(activation)
    assert (result.session_id, result.checkout, result.agent) == (sid, CHECKOUT, AGENT)
    assert transport.calls == [
        ("POST", "/api/session", {"id": sid, "agent": AGENT, "location": {"directory": CHECKOUT}}),
        ("GET", path, None),
    ]


@pytest.mark.parametrize(("directory", "project", "reason"), [
    (CHECKOUT, "other", "opencode_worker_project_changed"),
    ("/wrong", "project1", "opencode_worker_location_unconfirmed"),
])
def test_wave_create_refuses_worker_location_or_project_mismatch(directory, project, reason):
    path = location_route(CHECKOUT)
    transport = ScriptedTransport(("GET", path, location(directory, project)))
    writer = native.OpenCodeWriter(transport.witness, transport, managed=True, session_project=lambda _: "project1")
    with pytest.raises(core.Ambiguous, match=reason):
        writer.create_session(MANAGED)
    assert transport.calls == [("GET", path, None)]


def test_wave_location_is_last_remote_read_and_local_guard_runs_before_create():
    path = location_route(CHECKOUT)
    session_path = f"/api/session/{MANAGED.session_id}"
    row = session_for(MANAGED, projectID="project1")
    transport = ScriptedTransport(("GET", "/api/model", native.Response(200, {"data": []})),
                                  ("GET", path, location(CHECKOUT, "project1")),
                                  ("POST", "/api/session", row), ("GET", session_path, row))
    checks = []

    def before_issue(activation):
        assert activation == MANAGED
        transport.request("GET", "/api/model")
        return lambda: checks.append(list(transport.calls))

    writer = native.OpenCodeWriter(transport.witness, transport, managed=True,
                                   session_project=lambda _: "project1", before_issue=before_issue)
    assert writer.create_session(MANAGED).session_id == MANAGED.session_id
    assert checks == [[("GET", "/api/model", None), ("GET", path, None)]]
    assert transport.calls == [
        ("GET", "/api/model", None),
        ("GET", path, None),
        ("POST", "/api/session", {"id": MANAGED.session_id, "agent": AGENT, "location": {"directory": CHECKOUT}}),
        ("GET", session_path, None),
    ]


def test_worker_remapped_during_remote_issue_guard_is_never_created():
    path = location_route(CHECKOUT)
    transport = ScriptedTransport(("GET", "/api/model", native.Response(200, {"data": []})),
                                  ("GET", path, location(CHECKOUT, "other")))

    def before_issue(_):
        transport.request("GET", "/api/model")

    writer = native.OpenCodeWriter(transport.witness, transport, managed=True,
                                   session_project=lambda _: "project1", before_issue=before_issue)
    with pytest.raises(core.Ambiguous, match="opencode_worker_project_changed"):
        writer.create_session(MANAGED)
    assert transport.calls == [("GET", "/api/model", None), ("GET", path, None)]


@pytest.mark.parametrize("wrong_at", ["create", "readback"])
@pytest.mark.parametrize("project", [None, "other"])
def test_matching_wave_location_cannot_replace_created_session_project(wrong_at, project):
    path = location_route(CHECKOUT)
    session_path = f"/api/session/{MANAGED.session_id}"
    good = session_for(MANAGED, projectID="project1")
    bad = session_for(MANAGED, **({} if project is None else {"projectID": project}))
    steps = [("GET", path, location(CHECKOUT, "project1")),
             ("POST", "/api/session", bad if wrong_at == "create" else good)]
    if wrong_at == "readback":
        steps.append(("GET", session_path, bad))
    transport = ScriptedTransport(*steps)
    writer = native.OpenCodeWriter(transport.witness, transport, managed=True, session_project=lambda _: "project1")
    with pytest.raises(core.Ambiguous, match="opencode_session_create_unconfirmed"):
        writer.create_session(MANAGED)
    assert [(method, path) for method, path, _ in transport.calls] == [(method, path) for method, path, _ in steps]


@pytest.mark.parametrize("changed", [{"id": "ses_foreign"}, {"location": {"directory": "/wrong"}},
                                      {"agent": "plan"}, {"parentID": "ses_parent"}, {"subpath": "nested"}])
def test_create_acknowledgement_cannot_replace_exact_native_readback(activation, changed):
    transport = ScriptedTransport(("POST", "/api/session", session()), ("GET", SESSION, session(**changed)))
    with pytest.raises(core.Ambiguous):
        writer(transport).create_session(activation)
    assert [method for method, _, _ in transport.calls] == ["POST", "GET"]


def test_only_exact_tagged_native_session_absence_is_observed(activation):
    record = native.Response(404, {"_tag": "SessionNotFoundError", "sessionID": SID, "message": "missing"})
    transport = ScriptedTransport(("GET", SESSION, record))
    assert writer(transport).observe_session(activation) is None
    for malformed in (native.Response(404, {}), native.Response(404, {"_tag": "SessionNotFoundError",
        "sessionID": "ses_foreign"}), native.Response(500, {}), TimeoutError()):
        transport = ScriptedTransport(("GET", SESSION, malformed))
        with pytest.raises((core.Ambiguous, core.Unavailable)):
            writer(transport).observe_session(activation)
        assert len(transport.calls) == 1


def test_dispatch_admits_one_fixed_native_queue_prompt(activation):
    transport = ScriptedTransport(("GET", SESSION, session()), ("POST", SESSION + "/prompt",
        native.Response(200, {"data": {"id": MID, "sessionID": SID, **inbox()}})), *parked(activation)[:2])
    result = writer(transport).dispatch(activation)
    assert (result.session_id, result.message_id, result.activation_id) == (SID, MID, AID)
    assert transport.calls[1] == ("POST", SESSION + "/prompt", {
        "id": MID, "text": TEXT, "metadata": META, "delivery": "queue", "resume": True,
    })
    assert not transport.steps


@pytest.mark.parametrize("change", [{"id": "msg_foreign"}, {"sessionID": "ses_foreign"},
                                     {"delivery": "steer"}, {"payload": {"text": "modified", "metadata": META}}])
def test_dispatch_ack_mismatch_remains_ambiguous_without_second_post(activation, change):
    record = {"id": MID, "sessionID": SID, **inbox(), **change}
    transport = ScriptedTransport(("GET", SESSION, session()),
                                  ("POST", SESSION + "/prompt", native.Response(200, {"data": record})))
    with pytest.raises(core.Ambiguous):
        writer(transport).dispatch(activation)
    assert [method for method, _, _ in transport.calls] == ["GET", "POST"]


def test_lost_dispatch_response_requires_the_reserved_message(activation):
    transport = ScriptedTransport(("GET", SESSION, session()), ("POST", SESSION + "/prompt", TimeoutError()),
                                  *released(activation, False), *released(activation, True))
    adapter = writer(transport)
    with pytest.raises(core.Ambiguous):
        adapter.dispatch(activation)
    with pytest.raises(core.Ambiguous):
        adapter.observe_dispatch(activation)
    result = adapter.observe_dispatch(activation)
    assert (result.session_id, result.message_id, result.activation_id) == (SID, MID, AID)
    assert [method for method, _, _ in transport.calls if method != "GET"] == ["POST"]
    assert not transport.steps


def test_managed_dispatch_observation_requires_only_the_parked_prompt():
    transport = ScriptedTransport(*parked(MANAGED))
    assert managed(transport).observe_dispatch(MANAGED) == controller.NativeDispatch(
        MANAGED.session_id, MANAGED.message_id, MANAGED.activation_id)
    assert all(method == "GET" for method, _, _ in transport.calls)


@pytest.mark.parametrize("case", ["second_item", "altered", "steered", "foreign_session", "malformed", "active"])
def test_managed_dispatch_observation_refuses_anything_but_parked(case):
    waiting = [item_for(MANAGED)]
    steps = parked(MANAGED, waiting)
    if case == "second_item":
        waiting.append({"id": "msg_other", "type": "user", "delivery": "queue"})
    elif case == "altered":
        assert isinstance(waiting[0]["payload"], dict)
        waiting[0]["payload"]["text"] += " extra"
    elif case == "steered":
        waiting[0]["delivery"] = "steer"
    elif case == "foreign_session":
        waiting[0]["sessionID"] = "ses_foreign"
    elif case == "malformed":
        steps[1] = (steps[1][0], steps[1][1], native.Response(200, {"data": {"unexpected": True}}))
    else:
        steps[2] = ("GET", "/api/session/active", native.Response(200, {"data": {MANAGED.session_id: {}}}))
    transport = ScriptedTransport(*steps[:3 if case == "active" else 2])
    with pytest.raises(core.Ambiguous):
        managed(transport).observe_dispatch(MANAGED)
    assert all(method == "GET" for method, _, _ in transport.calls)


def test_release_observation_reports_queued_steering_left_and_taken():
    path = f"/api/session/{MANAGED.session_id}"
    queued = [("GET", path, session_for(MANAGED)),
              ("GET", path + "/inbox", native.Response(200, {"data": [item_for(MANAGED)]}))]
    assert managed(ScriptedTransport(*queued)).observe_release(MANAGED) is None
    steering = [("GET", path, session_for(MANAGED)),
                ("GET", path + "/inbox", native.Response(200, {"data": [item_for(MANAGED, delivery="steer")]}))]
    left = controller.NativeRelease(MANAGED.session_id, MANAGED.message_id, MANAGED.activation_id, False)
    assert managed(ScriptedTransport(*steering)).observe_release(MANAGED) == left
    # An item that merely left, cancelled or still in flight, is never delivery.
    assert managed(ScriptedTransport(*released(MANAGED, started=False))).observe_release(MANAGED) == left
    assert managed(ScriptedTransport(*released(MANAGED, started=True))).observe_release(MANAGED) == replace(
        left, delivered=True)


def test_release_observation_refuses_an_altered_item():
    path = f"/api/session/{MANAGED.session_id}"
    altered = item_for(MANAGED)
    altered["payload"]["text"] += " extra"
    transport = ScriptedTransport(("GET", path, session_for(MANAGED)),
                                  ("GET", path + "/inbox", native.Response(200, {"data": [altered]})))
    with pytest.raises(core.Ambiguous):
        managed(transport).observe_release(MANAGED)
    assert all(method == "GET" for method, _, _ in transport.calls)


def test_release_switches_the_exact_item_once_and_reports_delivery(monkeypatch):
    path = f"/api/session/{MANAGED.session_id}/inbox/{MANAGED.message_id}"
    monkeypatch.setattr(native.time, "sleep", lambda seconds: None)
    transport = ScriptedTransport(*parked(MANAGED), ("PATCH", path, native.Response(204, None)),
                                  *released(MANAGED, started=False), *released(MANAGED, started=True))
    assert managed(transport).release(MANAGED) == controller.NativeRelease(
        MANAGED.session_id, MANAGED.message_id, MANAGED.activation_id, True)
    assert [call for call in transport.calls if call[0] != "GET"] == [("PATCH", path, {"delivery": "steer"})]


def test_release_stops_waiting_and_reports_not_delivered(monkeypatch):
    path = f"/api/session/{MANAGED.session_id}/inbox/{MANAGED.message_id}"
    monkeypatch.setattr(native.time, "sleep", lambda seconds: None)
    clock = iter([0.0, 1.0, 100.0, 100.0, 100.0])
    monkeypatch.setattr(native.time, "monotonic", lambda: next(clock))
    transport = ScriptedTransport(*parked(MANAGED), ("PATCH", path, native.Response(204, None)),
                                  *released(MANAGED, started=False), *released(MANAGED, started=False))
    assert managed(transport).release(MANAGED) == controller.NativeRelease(
        MANAGED.session_id, MANAGED.message_id, MANAGED.activation_id, False)
    assert [call[0] for call in transport.calls].count("PATCH") == 1


@pytest.mark.parametrize("answered", [204, 200])
def test_release_needs_the_native_acknowledgement_and_a_leaving_item(monkeypatch, answered):
    path = f"/api/session/{MANAGED.session_id}/inbox/{MANAGED.message_id}"
    monkeypatch.setattr(native.time, "sleep", lambda seconds: None)
    answer = native.Response(answered, None if answered == 204 else {"data": {}})
    transport = ScriptedTransport(*parked(MANAGED), ("PATCH", path, answer),
                                  ("GET", f"/api/session/{MANAGED.session_id}", session_for(MANAGED)),
                                  ("GET", f"/api/session/{MANAGED.session_id}/inbox",
                                   native.Response(200, {"data": [item_for(MANAGED)]})))
    with pytest.raises(core.Ambiguous):
        managed(transport).release(MANAGED)
    assert [call for call in transport.calls if call[0] != "GET"] == [("PATCH", path, {"delivery": "steer"})]


def test_managed_writer_is_not_pinned_to_an_opencode_release():
    for version in ("2.3.2", "2.4.2", "2.99.0"):
        transport = ScriptedTransport()
        transport.witness = native.Qualification(SERVICE, 4100, version, DIGEST)
        native.OpenCodeWriter(transport.witness, transport, managed=True)
    with pytest.raises(core.Invalid):
        native.Qualification(SERVICE, 4100, "latest", DIGEST)


def test_loopback_transport_checks_real_metadata_and_does_not_follow_redirects(monkeypatch):
    witnesses = []
    class FakeConnection:
        def __init__(self, host, port, *, timeout):
            assert (host, port) == ("127.0.0.1", 43822)
        def request(self, method, path, *, body=None, headers):
            assert headers["Authorization"].startswith("Basic ")
            witnesses.append((method, path))
        def getresponse(self):
            if witnesses[-1][1] == "/api/info":
                raw = json.dumps({"pid": 4100, "version": VERSION}).encode()
                return FakeHTTP(200, raw, "application/json")
            return FakeHTTP(302, b"", "application/json")
        def close(self):
            pass
    monkeypatch.setattr(native.http.client, "HTTPConnection", FakeConnection)
    expected = native.Qualification(SERVICE, 4100, VERSION, DIGEST)
    transport = native.LoopbackTransport(expected, "synthetic-fixture-password")
    assert transport.qualification() == expected
    assert transport.request("GET", SESSION).status == 302
    with pytest.raises(core.Invalid):
        transport.request("GET", "https://outside.example.invalid/")
    assert witnesses == [("GET", "/api/info"), ("GET", SESSION)]


@pytest.mark.parametrize("wrong_info", [{"pid": 4101}, {"version": "2.3.3"}])
def test_loopback_live_metadata_drift_fails_before_session_route(monkeypatch, wrong_info):
    class FakeConnection:
        def __init__(self, host, port, *, timeout):
            pass
        def request(self, method, path, *, body=None, headers):
            assert (method, path) == ("GET", "/api/info")
        def getresponse(self):
            info = {"pid": 4100, "version": VERSION, **wrong_info}
            return FakeHTTP(200, json.dumps(info).encode(), "application/json")
        def close(self):
            pass
    monkeypatch.setattr(native.http.client, "HTTPConnection", FakeConnection)
    transport = native.LoopbackTransport(native.Qualification(SERVICE, 4100, VERSION, DIGEST), "fixture")
    with pytest.raises(core.Unavailable, match="opencode_service_binding_changed"):
        writer(transport).create_session(ACTIVATION)


def test_loopback_reads_only_the_exact_message_and_never_an_event_log(monkeypatch):
    paths = []

    class FakeConnection:
        def __init__(self, host, port, *, timeout):
            pass

        def request(self, method, path, *, body=None, headers):
            assert (method, headers["Accept"]) == ("GET", "application/json")
            paths.append(path)

        def getresponse(self):
            return FakeHTTP(200, b'{"data":[]}', "application/json")

        def close(self):
            pass

    monkeypatch.setattr(native.http.client, "HTTPConnection", FakeConnection)
    transport = native.LoopbackTransport(native.Qualification(SERVICE, 4100, VERSION, DIGEST), "fixture")
    assert transport.request("GET", f"{SESSION}/message/{MID}") == native.Response(200, {"data": []})
    for refused in (f"{SESSION}/message", f"{SESSION}/message?limit=1", f"{SESSION}/message?limit=5",
                    f"{SESSION}/message/{MID}/part", f"{SESSION}/message/not-an-id",
                    f"/api/experimental/session/{SID}/log?follow=false"):
        with pytest.raises(core.Invalid):
            transport.request("GET", refused)
    assert paths == [f"{SESSION}/message/{MID}"]


def test_loopback_location_allows_only_one_bounded_canonically_encoded_directory(monkeypatch):
    directory = "/fixture/space & café"
    expected = location(directory, "project1")
    path = "/api/location?location%5Bdirectory%5D=%2Ffixture%2Fspace+%26+caf%C3%A9"
    calls = []

    class FakeConnection:
        def __init__(self, host, port, *, timeout):
            pass

        def request(self, method, path, *, body=None, headers):
            calls.append((method, path, body))

        def getresponse(self):
            return FakeHTTP(200, json.dumps(expected.value).encode(), "application/json")

        def close(self):
            pass

    monkeypatch.setattr(native.http.client, "HTTPConnection", FakeConnection)
    transport = native.LoopbackTransport(native.Qualification(SERVICE, 4100, VERSION, DIGEST), "fixture")
    assert transport.request("GET", path) == expected
    for refused in (
        "/api/location", path + "&extra=1", path + "&location%5Bdirectory%5D=%2Fother",
        path.replace("%2F", "/"), path.replace("+", "%20"), path + "#fragment", path + "%FF",
        location_route("relative"), location_route("/fixture/../other"), location_route("/x\n"),
        location_route("/" + "x" * 4096),
    ):
        with pytest.raises(core.Invalid):
            transport.request("GET", refused)
    with pytest.raises(core.Invalid):
        transport.request("GET", path, {})
    with pytest.raises(core.Invalid):
        transport.request("POST", path, {})
    assert calls == [("GET", path, None)]


def test_approved_wave_overlaps_and_recovers_exact_native_delivery(monkeypatch, tmp_path):
    # Import here because the registration fixture uses this module's writer fixtures.
    from test_draft_worker_batch import NOW, batch
    from test_initiative_managed_registration import Registration
    from test_worker_continuation import approved_wave

    runtime = approved_wave(tmp_path, monkeypatch, capacity=3, limit=2)
    grant = runtime.grant
    graph = batch.read_graph(runtime, grant)
    proposal, scope = batch.authority.read_grant(runtime.custody, grant)
    project = proposal["wave"]["project"]
    approval = batch.authority.CustodyAuthority._review(grant, proposal, scope, None)
    activations = {
        key: controller.Activation.from_launch(approval, key, runtime.launch(grant, graph, key), managed=True)
        for key in ("first", "independent")
    }
    by_session = {activation.session_id: activation for activation in activations.values()}
    identities = {(activation.session_id, activation.message_id) for activation in activations.values()}
    missing = activations["independent"].session_id
    qualification = native.Qualification(SERVICE, 4100, VERSION, approval.writer_digest)
    sessions, waiting, consumed, jobs = {}, {}, {}, {}
    mutations = Counter()
    readbacks = set()
    locations = {location_route(a.launch.checkout): a.launch.checkout for a in activations.values()}
    location_reads = Counter()
    overlap = Barrier(2, timeout=5)

    def work(activation, message):
        output = Path(activation.launch.checkout) / "src" / activation.slice_id
        output.parent.mkdir(parents=True)
        overlap.wait()
        output.write_text(message["id"])

    def exchange(method, path, body):
        if (method, path) == ("GET", "/api/info"):
            return 200, {"pid": qualification.pid, "version": qualification.version}
        if method == "GET" and path in locations:
            directory = locations[path]
            location_reads[directory] += 1
            return 200, location(directory, project).value
        if (method, path) == ("POST", "/api/session"):
            sid = body["id"]
            activation = by_session[sid]
            assert body == {"id": sid, "agent": activation.launch.agent,
                            "location": {"directory": activation.launch.checkout}}
            assert location_reads[activation.launch.checkout] == 1
            mutations[sid, "create"] += 1
            sessions[sid] = {**body, "projectID": project}
            return 200, {"data": sessions[sid]}
        if (method, path) == ("GET", "/api/session/active"):
            return 200, {"data": {sid: {} for sid, job in jobs.items() if not job.done()}}

        sid, *tail = path.removeprefix("/api/session/").split("/")
        activation = by_session[sid]
        mid = activation.message_id
        if method == "GET" and not tail:
            if sid not in sessions:
                return 404, {"_tag": "SessionNotFoundError", "sessionID": sid, "message": "missing"}
            return 200, {"data": sessions[sid]}
        if method == "GET" and tail == ["inbox"]:
            return 200, {"data": [waiting[sid]] if sid in waiting else []}
        if method == "POST" and tail == ["prompt"]:
            assert body["id"] == mid and body["delivery"] == "queue" and body["resume"] is False
            assert body["metadata"] == {"dbsctrInitiativeActivation": activation.activation_id}
            mutations[sid, "park"] += 1
            waiting[sid] = {"id": mid, "sessionID": sid, "type": "user", "delivery": "queue",
                            "payload": {"text": body["text"], "metadata": body["metadata"]}}
            return 200, {"data": waiting[sid]}
        if method == "PATCH" and tail == ["inbox", mid]:
            assert body == {"delivery": "steer"}
            mutations[sid, "release"] += 1
            item = waiting.pop(sid)
            message = {"id": item["id"], "type": item["type"], "time": {"created": 1000}, **item["payload"]}
            consumed[sid, mid] = message
            jobs[sid] = pool.submit(work, activation, message)
            return 204, None
        if method == "GET" and tail == ["message", mid]:
            readbacks.add((sid, mid))
            if sid == missing:
                return 404, {"_tag": "MessageNotFoundError"}
            return 200, {"data": consumed[sid, mid]}
        raise AssertionError((method, path))

    class Connection:
        def __init__(self, host, port, *, timeout):
            assert (host, port) == ("127.0.0.1", 43822)

        def request(self, method, path, *, body=None, headers):
            self.pending = method, path, json.loads(body) if body is not None else None

        def getresponse(self):
            status, value = exchange(*self.pending)
            return FakeHTTP(status, b"" if value is None else json.dumps(value).encode(), "application/json")

        def close(self):
            pass

    monkeypatch.setattr(native.http.client, "HTTPConnection", Connection)

    def wave_writer(_item=None):
        return native.OpenCodeWriter(qualification, native.LoopbackTransport(qualification, "fixture-only"),
                                     managed=True, session_project=lambda _: project)

    runtime.worker_writer = wave_writer
    runtime.registrars = {key: Registration(wave_writer()) for key in activations}

    def restart():
        readbacks.clear()
        return batch.build(copy(runtime), grant, lambda: NOW)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = restart()
        assert first["second"]["reason"] == "worker_capacity"
        assert first["independent"]["state"] == "uncertain"
        assert not waiting and set(jobs) == set(by_session)
        for job in jobs.values():
            job.result(timeout=6)

        store = batch.journal(runtime.custody, grant, "independent")
        activation = activations["independent"]
        before = store.history(activation.activation_id)
        assert before[-1].state == "release_claimed"
        held = restart()
        assert readbacks == identities
        assert held["first"]["state"] == "dispatched"
        assert held["independent"]["state"] == "uncertain"
        assert held["second"]["reason"] == "wave_uncertain"
        assert store.history(activation.activation_id) == before

        missing = None
        recovered = restart()
        assert readbacks == identities
        assert recovered["second"]["reason"] == "worker_capacity"
        assert restart() == recovered
        assert readbacks == identities

    assert batch.journal(runtime.custody, grant, "second").execution(grant, "second") is None
    assert location_reads == Counter({a.launch.checkout: 1 for a in by_session.values()})
    assert mutations == Counter({(sid, stage): 1 for sid in by_session for stage in ("create", "park", "release")})
    for key, activation in activations.items():
        assert recovered[key] == {"state": "dispatched", "session_id": activation.session_id}
        assert runtime.registrars[key].calls == [activation]
        execution = batch.journal(runtime.custody, grant, key).execution(grant, key)
        assert execution.activation == activation and execution.state == "dispatched"
        assert (tmp_path / key / "src" / key).read_text() == activation.message_id


class FakeHTTP:
    def __init__(self, status, raw, content_type):
        self.status, self.raw, self.content_type = status, raw, content_type
    def read1(self, size):
        part, self.raw = self.raw[:size], self.raw[size:]
        return part
    def getheader(self, key, default=None):
        return self.content_type if key == "Content-Type" else default
