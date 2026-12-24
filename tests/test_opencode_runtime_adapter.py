"""Verify native observation without activating a plugin or contacting OpenCode."""

import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "dot_local/share/dotfiles-ai/dbsctr-native-runtime.py"
PLUGIN = ROOT / "private_dot_config/dotfiles-ai/opencode-runtime-adapter/index.ts"
STREAM = "3a469ea5-b82f-42c8-9a6f-e530eed1b1f6"
START = 1_799_000_000_000


def event(kind, index, *, session="ses_private", stream=STREAM, request=None, sequence=None):
    return {"schema_version": 1, "stream": stream, "type": kind, "session": session,
            "event": f"event-{index}", "created": START + index * 100, "sequence": sequence, "request": request}


@pytest.fixture
def ledger():
    owner = runpy.run_path(str(ADAPTER))
    with sqlite3.connect(":memory:") as connection:
        def append(item, waiting=False, lag=0):
            owner["validate"](item)
            return owner["append"](connection, "test-cycle", "binding", item, waiting, item["created"] + lag)
        def read(primary=()):
            return owner["report"](connection, "test-cycle", "binding", primary)
        yield owner, connection, append, read


def test_verified_wait_is_exclusive_and_retry_preserves_time(ledger):
    _, connection, append, read = ledger
    assert append(event("session.execution.started", 0, sequence=5)) == "recorded"
    assert read()["status"] == "partial"
    ask = event("permission.asked", 1, request="permission-private")
    assert append(ask, waiting=True, lag=10) == "recorded"
    assert append(ask, waiting=False, lag=99) == "replayed"
    assert append(event("permission.replied", 2, request="permission-private")) == "recorded"
    assert append(event("session.execution.succeeded", 3, sequence=14)) == "recorded"
    assert read() == {"schema_version": 1, "status": "complete", "implementation_ms": 210, "operator_wait_ms": 90}
    assert read([START + 120]) == {
        "schema_version": 1, "status": "partial", "implementation_ms": 110, "operator_wait_ms": 0}
    raw = "\n".join(connection.iterdump())
    assert not any(value in raw for value in ("ses_private", "permission-private", "event-1", STREAM))


@pytest.mark.parametrize("defect", ["out_of_order", "different_stream", "duplicate_conflict", "overlap"])
def test_unreconciled_execution_never_gets_duration(ledger, defect):
    _, _, append, read = ledger
    start = event("session.execution.started", 0, sequence=7)
    append(start)
    if defect == "overlap":
        append(event("session.execution.started", 1, sequence=10, session="ses_other"))
    elif defect == "duplicate_conflict":
        append({**start, "sequence": 9})
    else:
        options = ({"sequence": 6} if defect == "out_of_order"
                   else {"sequence": 8, "stream": "6adbf20f-cbc7-4700-8edc-2b453076186f"})
        append(event("session.execution.failed", 2, **options))
    assert read() == {
        "schema_version": 1, "status": "partial", "implementation_ms": None, "operator_wait_ms": None}


def test_fork_has_no_wait_credit_before_its_own_start(ledger):
    _, _, append, read = ledger
    append(event("session.execution.started", 0, sequence=1))
    append(event("session.execution.succeeded", 1, sequence=2))
    append(event("permission.replied", 2, session="ses_fork", request="foreign"))
    assert read()["implementation_ms"] == 100
    append(event("session.execution.started", 3, session="ses_fork", sequence=10))
    assert append(event("form.created", 4, session="ses_fork", request="form"), waiting=False) == "unavailable"
    append(event("session.execution.interrupted", 5, session="ses_fork", sequence=14))
    assert read()["implementation_ms"] == 300 and read()["operator_wait_ms"] == 0


@pytest.mark.parametrize("defect", [None, "foreign_peer", "foreign_session", "unsafe_mode", "moved_service"])
def test_observation_needs_owned_registration_and_native_session_location(tmp_path, monkeypatch, defect):
    owner = runpy.run_path(str(ADAPTER))
    observe = owner["observe"]
    registration = tmp_path / "service.json"
    registration.touch()
    registration.chmod(0o644 if defect == "unsafe_mode" else 0o600)
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    requests = []
    service = SimpleNamespace(pid=1234, target=("127.0.0.1", 20000), authorization="fixture-auth")
    generations = iter(("initial", "changed" if defect == "moved_service" else "initial"))

    def send(target, pid, method, route, auth, timeout):
        assert (target, pid, method, auth, timeout) == (service.target, service.pid, "GET", service.authorization, 3)
        requests.append(route)
        return {"data": {"id": "ses_wrong" if defect == "foreign_session" else "ses_private",
                         "location": {"directory": str(checkout)}, "title": "never forwarded"}}

    native = {
        "owned_file": lambda path, **_: path.open("rb"),
        "registered_service": lambda _: service,
        "service_generation": lambda *_: next(generations),
        "send_local": send,
        "authenticated_reader": lambda *args: lambda route, _: (
            [{"id": "request"}] if route.endswith("/permission") else []),
        "response_data": lambda value: value,
        "session_activity": lambda *_: "idle",
    }
    monkeypatch.setattr(runpy, "run_path", lambda _: native)
    monkeypatch.setitem(observe.__globals__, "service_ancestor", lambda _: defect != "foreign_peer")
    incoming = event("permission.asked", 0, request="request")
    if defect:
        with pytest.raises(ValueError):
            observe(incoming, registration)
        if defect in {"unsafe_mode", "foreign_peer"}:
            assert not requests
    else:
        assert observe(incoming, registration) == (checkout, True)
        assert requests == ["/api/session/ses_private"]


def test_plugin_is_inert_by_default_and_projects_only_native_keys(tmp_path):
    bun = shutil.which("bun")
    assert bun is not None
    registration = tmp_path / "service.json"
    inbox = tmp_path / "inbox.jsonl"
    helper = tmp_path / ".local/bin/dbsctrctl"
    helper.parent.mkdir(parents=True)
    helper.write_text("#!/usr/bin/python3\nimport sys\n"
                      f"with open({str(inbox)!r}, 'a') as f: f.write(sys.stdin.read() + '\\n')\n")
    helper.chmod(0o700)
    script = f"""
import {{ mock }} from "bun:test"
const subscribed = []
mock.module("@opencode/plugin", () => ({{ Plugin: {{ define: value => value }} }}))
const plugin = (await import({json.dumps(str(PLUGIN))})).default
let drained
const finished = new Promise(resolve => drained = resolve)
const ctx = {{ event: {{ async *subscribe(options) {{
  subscribed.push(options.types)
  yield {{ type: "session.execution.started", id: "ev-1", created: {START},
           data: {{sessionID:"ses_private", secret:"never forward"}}, durable: {{aggregateID:"ses_private",version:1,seq:5}} }}
  yield {{ type: "form.created", id: "ev-2", created: {START},
           data: {{form: {{sessionID:"ses_private",id:"form",title:"never forward"}}}} }}
  yield {{ type: "session.execution.failed", id: "ev-3", created: {START},
           data: {{sessionID:"ses_private",error:"never forward"}}, durable: {{aggregateID:"ses_foreign",version:1,seq:6}} }}
  drained()
}} }} }}
delete process.env.DOTFILES_AI_DBSCTR_RUNTIME_ADAPTER_ENABLED
if (plugin.setup(ctx) !== undefined || subscribed.length) throw new Error("default activated")
process.env.DOTFILES_AI_DBSCTR_RUNTIME_ADAPTER_ENABLED = "1"
const stop = plugin.setup(ctx)
await finished
stop()
console.log(JSON.stringify(subscribed))
"""
    env = {**os.environ, "HOME": str(tmp_path),
           "DOTFILES_AI_DBSCTR_RUNTIME_ADAPTER_REGISTRATION": str(registration)}
    run = subprocess.run([bun, "--no-install", "-e", script], env=env, text=True, capture_output=True,
                         check=True, timeout=20)
    subscribed = json.loads(run.stdout)
    assert len(subscribed) == 1 and len(subscribed[0]) == 9
    stored = inbox.read_text()
    started, asked = map(json.loads, stored.splitlines())
    del started["stream"]
    del asked["stream"]
    assert started == {"schema_version": 1, "session": "ses_private", "event": "ev-1",
                       "created": START, "sequence": 5, "request": None, "type": "session.execution.started"}
    assert started["sequence"] == 5 and asked["request"] == "form"
    assert "never forward" not in stored + run.stdout + run.stderr


def test_runtime_adapter_package_manifest_resolves_directory_import_and_renders():
    manifest = PLUGIN.with_name("package.json")
    assert json.loads(manifest.read_text()) == {
        "name": "dotfiles-ai-opencode-runtime-adapter",
        "type": "module",
        "exports": "./index.ts",
    }
    bun = shutil.which("bun")
    assert bun is not None
    script = f"""
import {{ mock }} from "bun:test"
mock.module("@opencode/plugin", () => ({{ Plugin: {{ define: value => value }} }}))
const plugin = (await import({json.dumps(str(PLUGIN.parent))})).default
console.log(JSON.stringify({{ id: plugin.id, hasSetup: typeof plugin.setup === "function" }}))
"""
    resolved = subprocess.run([bun, "--no-install", "-e", script], text=True, capture_output=True,
                              check=True, timeout=20)
    assert json.loads(resolved.stdout) == {"id": "dotfiles-ai.dbsctr-runtime-adapter", "hasSetup": True}

    from test_rhel_target import managed, rhel_data

    targets = managed(rhel_data())
    assert ".config/dotfiles-ai/opencode-runtime-adapter/package.json" in targets
    assert ".config/dotfiles-ai/opencode-runtime-adapter/index.ts" in targets
