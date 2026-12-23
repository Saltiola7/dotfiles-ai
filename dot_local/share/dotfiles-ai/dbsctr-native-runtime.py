"""Private, opt-in OpenCode execution observations for DBSCTR phase accounting."""

import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import stat
import time
import uuid


EXECUTION = (
    "session.execution.started", "session.execution.succeeded",
    "session.execution.failed", "session.execution.interrupted",
)
ASK = ("permission.asked", "form.created")
REPLY = ("permission.replied", "form.replied")
KINDS = (*EXECUTION, *ASK, *REPLY, "form.cancelled")
FIELDS = {"schema_version", "stream", "type", "session", "event", "created", "sequence", "request"}
OPAQUE = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
HASH = re.compile(r"[a-f0-9]{64}")
TABLE = """CREATE TABLE dbsctr_native_phase_v1 (
    cycle_id TEXT NOT NULL, binding TEXT NOT NULL, ordinal INTEGER NOT NULL,
    event_key TEXT NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY (cycle_id, ordinal), UNIQUE (cycle_id, event_key)
)"""
LIMIT = 512
MAX_AGE_MS = 30_000


def validate(value):
    if (not isinstance(value, dict) or set(value) != FIELDS
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["type"] not in KINDS or not isinstance(value["stream"], str)
            or str(uuid.UUID(value["stream"], version=4)) != value["stream"]
            or any(not isinstance(value[key], str) or OPAQUE.fullmatch(value[key]) is None
                   for key in ("session", "event"))
            or not re.fullmatch(r"ses_[A-Za-z0-9]{1,100}", value["session"])
            or type(value["created"]) is not int or not 0 < value["created"] < 2**53):
        raise ValueError("invalid native runtime event")
    if value["type"] in EXECUTION:
        if (type(value["sequence"]) is not int or not 0 <= value["sequence"] < 2**53
                or value["request"] is not None):
            raise ValueError("invalid execution ordering")
    elif (value["sequence"] is not None or not isinstance(value["request"], str)
          or OPAQUE.fullmatch(value["request"]) is None):
        raise ValueError("invalid request identity")


def service_ancestor(pid, proc=Path("/proc"), parent=None):
    """The plugin host must descend from the registered OpenCode server."""
    parent = os.getppid() if parent is None else parent
    for _ in range(8):
        if parent <= 1:
            return False
        path = proc / str(parent) / "stat"
        with path.open("rb") as stream:
            if os.fstat(stream.fileno()).st_uid != os.getuid():
                return False
            fields = stream.read(8192).rpartition(b") ")[2].split()
        if parent == pid:
            return True
        parent = int(fields[1])
    return False


def observe(event, registration):
    """Authenticate the local peer and resolve just the event's named session."""
    if not registration.is_absolute() or registration.name != "service.json":
        raise ValueError("invalid registration path")
    native = runpy.run_path(str(Path(__file__).with_name("remote-agent-hold.py")))
    with native["owned_file"](registration, max_bytes=65_536) as stream:
        if stat.S_IMODE(os.fstat(stream.fileno()).st_mode) != 0o600:
            raise ValueError("unsafe registration mode")
    service = native["registered_service"](registration)
    if not service_ancestor(service.pid):
        raise ValueError("foreign service process")
    generation = native["service_generation"](service.pid, Path("/proc"))
    send = native["send_local"]
    read = native["authenticated_reader"](service, send)
    route = f"/api/session/{event['session']}"
    response = send(service.target, service.pid, "GET", route, service.authorization, 3)
    session = response.get("data") if isinstance(response, dict) else None
    location = session.get("location") if isinstance(session, dict) else None
    directory = location.get("directory") if isinstance(location, dict) else None
    if (not isinstance(session, dict) or session.get("id") != event["session"]
            or not isinstance(directory, str) or not Path(directory).is_absolute()):
        raise ValueError("session location unavailable")
    # Delegated child sessions cannot contribute another interval to a primary.
    # A real fork may contribute only from its own subsequently verified start.
    if session.get("parentID") and not session.get("fork"):
        raise ValueError("delegated session")
    waiting = False
    if event["type"] in ASK:
        lane = "permission" if event["type"] == ASK[0] else "form"
        other = "form" if lane == "permission" else "permission"
        requests = native["response_data"](read(f"{route}/{lane}", None))
        alternatives = native["response_data"](read(f"{route}/{other}", None))
        if not isinstance(requests, list) or not isinstance(alternatives, list):
            raise ValueError("request state unavailable")
        if (len(requests) == 1 and isinstance(requests[0], dict)
                and requests[0].get("id") == event["request"] and alternatives == []):
            activity = native["session_activity"](read, event["session"])
            if activity == "unknown":
                raise ValueError("blocking state unavailable")
            waiting = activity == "idle"
    if (not service_ancestor(service.pid) or native["registered_service"](registration) != service
            or native["service_generation"](service.pid, Path("/proc")) != generation):
        raise ValueError("service changed")
    return Path(directory).resolve(strict=True), waiting


def digest(*values):
    return hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def rows(connection, cycle, binding, *, create=False):
    known = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='dbsctr_native_phase_v1'").fetchone()
    if known is None:
        if not create:
            return []
        connection.execute(TABLE)
    elif known != (TABLE,):
        raise ValueError("native runtime ledger schema")
    selected = connection.execute(
        "SELECT binding,ordinal,event_key,CASE WHEN length(payload)<=1024 THEN payload END "
        "FROM dbsctr_native_phase_v1 WHERE cycle_id=? ORDER BY ordinal LIMIT ?", (cycle, LIMIT + 1)).fetchall()
    if len(selected) > LIMIT or any(
            owner != binding or ordinal != index or value is None
            for index, (owner, ordinal, _, value) in enumerate(selected, 1)):
        raise ValueError("native runtime ledger identity")
    values = []
    for _, _, key, value in selected:
        row = json.loads(value)
        if not isinstance(row, list) or len(row) != 7:
            raise ValueError("native runtime receipt shape")
        session, stream, kind, stamp, sequence, request, created = row
        if (any(not isinstance(item, str) or HASH.fullmatch(item) is None for item in (key, session, stream))
                or kind not in ("start", "end", "wait", "resume", "gap")
                or any(type(item) is not int or not 0 < item < 2**53 for item in (stamp, created))
                or sequence is not None and (type(sequence) is not int or not 0 <= sequence < 2**53)
                or request is not None and (not isinstance(request, str) or HASH.fullmatch(request) is None)):
            raise ValueError("native runtime receipt invalid")
        values.append((key, row))
    return values


def summarize(values):
    """Only closed, explicit session intervals contribute; primary accounting is separate."""
    state = None
    intervals = []
    sequences = {}
    previous = 0
    gap = False
    for _, row in values:
        session, stream, kind, at, sequence, request, _ = row
        if (at < previous or kind == "gap"
                or sequence is not None and sequence <= sequences.get(session, -1)):
            gap = True
            state = None
            continue
        previous = at
        if sequence is not None:
            sequences[session] = sequence
        if kind == "start":
            gap |= state is not None
            state = (session, stream, "implementation", at, None)
            continue
        if state is None or state[:2] != (session, stream):
            gap = True
            state = None
            continue
        _, _, phase, started, pending = state
        if kind == "wait" and phase == "implementation":
            intervals.append((phase, started, at))
            state = (session, stream, "operator_wait", at, request)
        elif kind == "resume" and phase == "operator_wait" and pending == request:
            intervals.append((phase, started, at))
            state = (session, stream, "implementation", at, None)
        elif kind == "end":
            intervals.append((phase, started, at))
            state = None
        else:
            gap = True
            state = None
    return intervals, state, gap


def append(connection, cycle, binding, event, waiting, now):
    values = rows(connection, cycle, binding, create=True)
    key = digest(event["session"], cycle, event["type"], event["event"])
    session, stream = digest(event["session"]), digest(event["stream"])
    request = digest(event["type"].split(".", 1)[0], event["request"]) if event["request"] else None
    source = event["type"]
    _, state, _ = summarize(values)
    kind = ("start" if source == EXECUTION[0] else "end" if source in EXECUTION
            else "wait" if source in ASK else "resume" if source in REPLY else "gap")
    at = now if kind == "wait" else event["created"]
    payload = [session, stream, kind, at, event["sequence"], request, event["created"]]
    for prior, previous in values:
        if prior == key:
            # Receipts are stable across retry-time changes, but not changed events.
            if previous[0] == session and previous[2] == kind and previous[4:] == payload[4:]:
                return "replayed"
            key = digest(key, "conflict")
            if any(existing == key for existing, _ in values):
                return "unavailable"
            payload = [session, stream, "gap", now, None, None, event["created"]]
            break
    else:
        if source in ASK and not waiting:
            # A request that cannot be proven to be the sole blocker confers no pause.
            return "unavailable"
        if source in REPLY and (state is None or state[-1] != request):
            return "unavailable"
    if len(values) >= LIMIT - 1:
        if len(values) == LIMIT:
            return "unavailable"
        payload = [session, stream, "gap", now, None, None, event["created"]]
    connection.execute("INSERT INTO dbsctr_native_phase_v1 VALUES (?,?,?,?,?)",
                       (cycle, binding, len(values) + 1, key, json.dumps(payload, separators=(",", ":"))))
    return "unavailable" if payload[2] == "gap" else "recorded"


def report(connection, cycle, binding, primary):
    values = rows(connection, cycle, binding)
    if not values:
        return None
    intervals, open_state, gap = summarize(values)
    totals = {"implementation_ms": 0, "operator_wait_ms": 0}
    # A primary marker owns subsequent time. Do not overlay or double-count it.
    cutoff = min(primary, default=None)
    if not gap:
        for phase, start, end in intervals:
            if cutoff is None or end <= cutoff:
                totals[phase + "_ms"] += end - start
    status = "partial" if gap or open_state is not None or cutoff is not None else "complete"
    return {"schema_version": 1, "status": status, **totals} if not gap else {
        "schema_version": 1, "status": "partial", "implementation_ms": None, "operator_wait_ms": None}


def prune(connection, cutoff):
    if connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='dbsctr_native_phase_v1'").fetchone():
        connection.execute(
            "DELETE FROM dbsctr_native_phase_v1 WHERE cycle_id IN ("
            "SELECT cycle_id FROM dbsctr_native_phase_v1 GROUP BY cycle_id "
            "HAVING max(json_extract(payload, '$[3]'))<=?)", (cutoff,))
