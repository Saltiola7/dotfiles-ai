"""Arbitrate bounded keep-awake holds for an explicitly enrolled runtime.

The caller must supply boot-scoped private state and spool directories. The
spool must support rename into the host request directory and must not be
scanned by the host evaluator. Before first use, every writer for this UID
must have switched to this presenter. Importing this module has no effects.
"""
import argparse
from base64 import b64encode
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
from http.client import HTTPException, HTTPResponse
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys
import tempfile
import time
from typing import BinaryIO, Literal
from urllib.parse import urlencode, urlsplit

CAPS = {"manual": 86_400, "sequence": 86_400, "agent": 600}
Activity = Literal["busy", "idle", "unknown"]
ReadActivity = Callable[[str, dict[str, str] | None], object]
SHELL_STATES = {"running", "exited", "timeout", "killed"}
Send = Callable[[tuple[str, int], int, str, str, str, float], object]
ACTIVITY_ROUTES = {"/api/session/active", "/api/experimental/job", "/api/debug/location", "/api/shell"}
SESSION_ID = re.compile(r"ses_[A-Za-z0-9]+")
SESSION_ROUTE = re.compile(r"/api/session/(ses_[A-Za-z0-9]+)/(inbox|permission|form|message)")
MAX_ACTIVE_SESSIONS = 64
IDLE_RECORD = re.compile(rb"idle-v1 [0-9a-f]{32} (?:0|[1-9][0-9]{0,15})\n")
MAX_OBSERVATION_MS = 90_000


@dataclass(frozen=True, repr=False)
class Service:
    target: tuple[str, int]
    pid: int
    authorization: str


class PeerUnverified(ValueError):
    """The connected endpoint is not proven to be the registered service."""


class IdentityMismatch(ValueError):
    """The authenticated service reported another process identity."""


def verify_connected_peer(sock: socket.socket, pid: int, deadline: float) -> None:
    """Prove this TCP connection terminates in the registered same-user process.

    Checking a listening port before connect races service replacement. Verify
    the server end of this established connection before writing anything but
    the fixed method token. The managed RHEL target is Linux x86-64 on IPv4 loopback.
    """
    client, client_port = sock.getsockname()
    server, server_port = sock.getpeername()
    if server != "127.0.0.1" or client != server:
        raise PeerUnverified("connected peer is not loopback")
    pair = [f"0100007F:{server_port:04X}", f"0100007F:{client_port:04X}"]
    proc = Path("/proc") / str(pid)
    uid = os.getuid()
    if proc.stat().st_uid != uid:
        raise PeerUnverified("registered process has wrong owner")
    while time.monotonic() < deadline:
        with Path("/proc/net/tcp").open() as table:
            expected = {f"socket:[{f[9]}]" for line in table if len(f := line.split()) >= 10
                        and f[1:3] == pair and f[3] == "01" and f[7] == str(uid) and f[9] != "0"}
        if expected:
            for fd in (proc / "fd").iterdir():
                try:
                    if os.readlink(fd) in expected:
                        return
                except FileNotFoundError:
                    continue
        # connect() may complete before the service's accept(). Never credit a
        # listening socket, another user's socket or an unobservable peer.
        time.sleep(0.01)
    raise PeerUnverified("connected peer identity unavailable")


def send_local(target: tuple[str, int], pid: int, method: str, path: str, auth: str, timeout: float) -> object:
    """GET one activity route from the verified local service.

    The native listener defers accept() until client data arrives, so proving
    the peer before writing cost about a second per request. Only the constant
    method token precedes the proof; path, query and credentials follow it.
    """
    if method != "GET":
        raise ValueError("unsupported activity method")
    deadline = time.monotonic() + timeout
    with socket.create_connection(target, timeout=timeout) as sock:
        sock.sendall(b"GET ")
        verify_connected_peer(sock, pid, deadline)
        sock.sendall(
            f"{path} HTTP/1.1\r\nHost: {target[0]}:{target[1]}\r\nAccept-Encoding: identity\r\n"
            f"Authorization: {auth}\r\nAccept: application/json\r\nConnection: close\r\n\r\n".encode("ascii"))
        response = HTTPResponse(sock, method=method)
        try:
            response.begin()
            if response.status != 200:
                raise OSError("local OpenCode response unavailable")
            data = response.read(1_048_577)
        except HTTPException as exc:
            raise OSError("invalid local OpenCode response") from exc
        finally:
            response.close()
    if len(data) > 1_048_576:
        raise ValueError("oversized activity response")
    return json.loads(data)


def failure_reason(error: BaseException) -> str:
    """Bounded class of an observation failure; never its message."""
    if isinstance(error, TimeoutError):
        return "deadline"
    if isinstance(error, (PeerUnverified, ConnectionError)):
        return "peer"
    return "identity" if isinstance(error, IdentityMismatch) else "response"


def registered_service(registration: Path) -> Service:
    with owned_file(registration, max_bytes=65536) as stream:
        server = json.loads(stream.read(65537))
    if not isinstance(server, dict):
        raise ValueError("invalid service registration")
    url, pid, password = server.get("url"), server.get("pid"), server.get("password")
    if (
        not isinstance(url, str) or type(pid) is not int or pid <= 1
        or not isinstance(password, str) or not 0 < len(password) <= 4096
    ):
        raise ValueError("invalid service registration")
    endpoint = urlsplit(url)
    if (endpoint.scheme != "http" or endpoint.hostname != "127.0.0.1" or not endpoint.port
            or endpoint.username is not None or endpoint.path or endpoint.query or endpoint.fragment):
        raise ValueError("not a managed loopback endpoint")
    auth = "Basic " + b64encode(f"opencode:{password}".encode()).decode("ascii")
    return Service(("127.0.0.1", endpoint.port), pid, auth)


def allowed_activity_route(route: str, query: dict[str, str] | None) -> bool:
    if route in ACTIVITY_ROUTES:
        return True
    match = SESSION_ROUTE.fullmatch(route)
    if match is None:
        return False
    return query == {"limit": "1"} if match.group(2) == "message" else query is None


def authenticated_reader(service: Service, send: Send) -> ReadActivity:
    """Authenticate directly to the registered loopback service without proxy or redirect."""
    deadline = time.monotonic() + 15

    def get(route: str, query: dict[str, str] | None) -> object:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("activity observation deadline exceeded")
        path = route + ("?" + urlencode(query) if query else "")
        return send(service.target, service.pid, "GET", path, service.authorization, min(left, 3))

    info = get("/api/info", None)
    if not isinstance(info, dict) or info.get("pid") != service.pid or not isinstance(info.get("version"), str):
        raise IdentityMismatch("native service identity mismatch")

    def read(route: str, query: dict[str, str] | None) -> object:
        if not allowed_activity_route(route, query):
            raise ValueError("not an activity route")
        return get(route, query)

    return read


def runtime_reader(registration: Path, *, send: Send = send_local) -> ReadActivity:
    return authenticated_reader(registered_service(registration), send)


def service_generation(pid: int, proc: Path) -> str:
    """Public process-instance tag; credentials and endpoint never enter the preimage."""
    uid = os.getuid()
    boot = (proc / "sys/kernel/random/boot_id").read_bytes().removesuffix(b"\n")
    if not re.fullmatch(rb"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot):
        raise ValueError("boot identity unavailable")
    with (proc / str(pid) / "stat").open("rb") as stream:
        if os.fstat(stream.fileno()).st_uid != uid:
            raise ValueError("service ownership changed")
        row = stream.read(8192)
    # Kernel comm may contain spaces and parentheses. Field 3 follows its final ') '.
    fields = row.rpartition(b") ")[2].split()
    if not row.startswith(f"{pid} (".encode("ascii")) or len(fields) <= 19 or not fields[19].isdigit():
        raise ValueError("service start time unavailable")
    data = (b"opencode-idle-v1", boot, str(uid).encode(), str(pid).encode(), str(int(fields[19])).encode())
    return hashlib.sha256(b"\0".join(data)).hexdigest()[:32]


def response_data(value: object) -> object:
    if not isinstance(value, dict) or "data" not in value:
        raise ValueError("incomplete runtime response")
    return value["data"]


def loaded_locations(value: object) -> frozenset[str]:
    if not isinstance(value, list) or len(value) > 256:
        raise ValueError("invalid location inventory")
    directories: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("invalid location")
        directory = item.get("directory")
        if not isinstance(directory, str) or not directory.startswith("/") or "\0" in directory:
            raise ValueError("invalid location")
        directories.add(directory)
    return frozenset(directories)


def session_activity(read: ReadActivity, session_id: str) -> Activity:
    """Classify one active session: idle only when solely blocked on permission/form prompts."""
    inbox = response_data(read(f"/api/session/{session_id}/inbox", None))
    if not isinstance(inbox, list):
        return "unknown"
    if inbox:
        return "busy"
    permissions = response_data(read(f"/api/session/{session_id}/permission", None))
    forms = response_data(read(f"/api/session/{session_id}/form", None))
    if not isinstance(permissions, list) or not isinstance(forms, list):
        return "unknown"
    blockers: set[tuple[str, str]] = set()
    for item in permissions:
        if not isinstance(item, dict):
            return "busy"
        source = item.get("source")
        if isinstance(source, dict) and source.get("type") == "tool":
            msg_id, call_id = source.get("messageID"), source.get("id")
            if isinstance(msg_id, str) and msg_id and isinstance(call_id, str) and call_id:
                blockers.add((msg_id, call_id))
    for item in forms:
        if not isinstance(item, dict):
            return "busy"
        metadata = item.get("metadata")
        tool = metadata.get("tool") if isinstance(metadata, dict) else None
        if isinstance(tool, dict):
            msg_id, call_id = tool.get("messageID"), tool.get("id")
            if isinstance(msg_id, str) and msg_id and isinstance(call_id, str) and call_id:
                blockers.add((msg_id, call_id))
    if not blockers:
        return "busy"
    messages = response_data(read(f"/api/session/{session_id}/message", {"limit": "1"}))
    if not isinstance(messages, list) or not messages or not isinstance(messages[0], dict):
        return "unknown"
    message = messages[0]
    msg_id = message.get("id")
    msg_time = message.get("time")
    if (
        message.get("type") != "assistant"
        or not isinstance(msg_id, str)
        or not msg_id
        or not isinstance(msg_time, dict)
    ):
        return "busy"
    streamed = msg_time.get("streamed")
    if (
        not isinstance(streamed, (int, float))
        or isinstance(streamed, bool)
        or msg_time.get("completed") is not None
    ):
        return "busy"
    content = message.get("content")
    if not isinstance(content, list):
        return "unknown"
    running: list[dict[str, object]] = []
    for item in content:
        if not isinstance(item, dict):
            return "unknown"
        state = item.get("state")
        if isinstance(state, dict) and state.get("status") == "running":
            running.append(item)
    if not running:
        return "busy"
    for item in running:
        call_id = item.get("id")
        if item.get("type") != "tool" or not isinstance(call_id, str) or not call_id:
            return "busy"
        if (msg_id, call_id) not in blockers:
            return "busy"
    return "idle"


def global_activity(read: ReadActivity) -> Activity:
    sessions = response_data(read("/api/session/active", None))
    if (
        not isinstance(sessions, dict)
        or len(sessions) > MAX_ACTIVE_SESSIONS
        or any(
            not isinstance(sid, str)
            or SESSION_ID.fullmatch(sid) is None
            or not isinstance(entry, dict)
            or entry.get("type") != "running"
            for sid, entry in sessions.items()
        )
    ):
        return "unknown"
    for sid in sorted(sessions):
        state = session_activity(read, sid)
        if state != "idle":
            return state
    jobs = response_data(read("/api/experimental/job", {"status": "running"}))
    if not isinstance(jobs, list) or any(
        not isinstance(entry, dict) or entry.get("status") != "running" for entry in jobs
    ):
        return "unknown"
    return "busy" if jobs else "idle"


def unknown(note: dict, reason: str) -> Activity:
    note["reason"] = reason
    return "unknown"


def observe_activity(read: ReadActivity, note: dict | None = None) -> Activity:
    """Read native activity metadata only; missing scope is not evidence of idle.

    `note` receives the bounded failure reason and the loaded-location count.
    """
    note = {} if note is None else note
    try:
        activity = global_activity(read)
        if activity != "idle":
            return unknown(note, "response") if activity == "unknown" else activity
        locations = loaded_locations(read("/api/debug/location", None))
        note["locations"] = len(locations)
        for directory in sorted(locations):
            result = read("/api/shell", {"location[directory]": directory})
            if not isinstance(result, dict) or result.get("location") != {"directory": directory}:
                return unknown(note, "response")
            shells = response_data(result)
            if not isinstance(shells, list):
                return unknown(note, "response")
            for shell in shells:
                if not isinstance(shell, dict) or shell.get("status") not in SHELL_STATES:
                    return unknown(note, "response")
                if shell["status"] == "running":
                    return "busy"
        if loaded_locations(read("/api/debug/location", None)) != locations:
            return unknown(note, "location_changed")
        # Recheck global work after reading location-scoped shells. This is a
        # bounded snapshot, not proof that no work can start after it returns.
        activity = global_activity(read)
        return unknown(note, "response") if activity == "unknown" else activity
    except (OSError, ValueError, TypeError) as error:
        return unknown(note, failure_reason(error))


def refresh_activity(state: Path, spool: Path, request: Path, read: ReadActivity, now: int) -> Activity:
    activity = observe_activity(read)
    if activity == "busy":
        present(state, spool, request, "agent", CAPS["agent"], now)
    return activity


def owned_file(path: Path, flags: int = os.O_RDONLY, *, max_bytes: int = 256) -> BinaryIO:
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_nlink != 1
            or info.st_size > max_bytes
        ):
            raise ValueError("unsafe hold file")
        return os.fdopen(fd, "r+b" if flags & os.O_RDWR else "rb")
    except BaseException:
        os.close(fd)
        raise


def read_request(path: Path) -> tuple[bytes | None, int]:
    try:
        with owned_file(path) as stream:
            data = stream.read(65)
            if IDLE_RECORD.fullmatch(data):
                return data, 0  # A marker never contributes a deadline, even during writer recovery.
            value = data.removesuffix(b"\n")
            if not (len(value) <= 16 and value.isdigit()):
                raise ValueError("invalid existing hold")
            return data, min(int(value), int(os.fstat(stream.fileno()).st_ctime) + CAPS["manual"])
    except FileNotFoundError:
        return None, 0


def load_sources(path: Path, legacy: int) -> dict[str, int]:
    try:
        with owned_file(path) as stream:
            data = json.loads(stream.read(257))
    except FileNotFoundError:
        return {"manual": legacy}
    if not isinstance(data, dict) or any(
        key not in CAPS or type(value) is not int or not 0 <= value < 10**16
        for key, value in data.items()
    ):
        raise ValueError("invalid hold state")
    return data


def replace(path: Path, content: bytes, staging: Path) -> None:
    fd, name = tempfile.mkstemp(dir=staging)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def check_paths(state: Path, spool: Path, request: Path) -> None:
    for directory in (state, spool):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("hold directories must be private and user-owned")
    if spool.resolve().is_relative_to(request.parent.resolve()) or spool.stat().st_dev != request.parent.stat().st_dev:
        raise ValueError("hold spool must be outside the scan and support atomic publication")


@contextmanager
def locked(path: Path) -> Generator[None, None, None]:
    with owned_file(path, os.O_RDWR | os.O_CREAT) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def publish_locked(state: Path, spool: Path, request: Path, now: int, *,
                   source: str | None = None, seconds: int = 0, idle: bytes | None = None) -> int:
    """Under the writer lock, update only the selected source; any live hold wins."""
    if type(now) is not int or not 0 <= now < 10**16 - max(CAPS.values()):
        raise ValueError("invalid hold time")
    state_file = state / "deadlines.json"
    previous, legacy = read_request(request)
    saved = load_sources(state_file, legacy)
    deadlines = {name: end for name, end in saved.items() if end > now}
    if source is not None:
        if seconds:
            deadline = now + seconds
            deadlines[source] = max(deadlines.get(source, 0), deadline) if source == "agent" else deadline
        else:
            deadlines.pop(source, None)
    if source is not None or deadlines != saved:
        replace(state_file, json.dumps(deadlines, sort_keys=True).encode(), state)
    expires = max(deadlines.values(), default=0)
    content = idle if idle is not None and not expires else f"{expires}\n".encode("ascii")
    # Idle or unknown must not appear to renew a live numeric hold, even by touching its inode.
    if source is not None or previous != content:
        replace(request, content, spool)
    return expires


def present(state: Path, spool: Path, request: Path, source: str, seconds: int, now: int) -> int:
    """Update one source; publish the maximum, including any migrated manual hold."""
    if source not in CAPS or type(seconds) is not int or not 0 <= seconds <= CAPS[source]:
        raise ValueError("invalid hold update")
    check_paths(state, spool, request)
    with locked(state / "lock"):
        return publish_locked(state, spool, request, now, source=source, seconds=seconds)


def sample_registered(state: Path, spool: Path, request: Path, registration: Path, *,
                      proc: Path = Path("/proc"), send: Send = send_local,
                      wall: Callable[[], float] = time.time,
                      monotonic_ns: Callable[[], int] = time.monotonic_ns,
                      note: dict | None = None) -> Activity:
    """The opted-in observer. Serialize samples, but never hold the writer lock during HTTP."""
    note = {} if note is None else note
    check_paths(state, spool, request)
    with locked(state / "observer.lock"):
        started = monotonic_ns() // 1_000_000
        service = None
        generation = None
        try:
            service = registered_service(registration)
            generation = service_generation(service.pid, proc)
        except (OSError, ValueError, TypeError, RecursionError):
            activity = unknown(note, "registration")
        else:
            try:
                activity = observe_activity(authenticated_reader(service, send), note)
            except (OSError, ValueError, TypeError, RecursionError) as error:
                activity = unknown(note, failure_reason(error))
        with locked(state / "lock"):
            if activity != "unknown" and service is not None:
                try:
                    age = monotonic_ns() // 1_000_000 - started
                    if (not 0 <= started < 10**16 or not 0 <= age <= MAX_OBSERVATION_MS
                            or registered_service(registration) != service
                            or service_generation(service.pid, proc) != generation):
                        activity = unknown(note, "generation_changed")
                except (OSError, ValueError, TypeError, RecursionError):
                    activity = unknown(note, "generation_changed")
            now = int(wall())
            if activity == "busy":
                publish_locked(state, spool, request, now, source="agent", seconds=CAPS["agent"])
            else:
                marker = f"idle-v1 {generation} {started}\n".encode("ascii") if activity == "idle" else None
                publish_locked(state, spool, request, now, idle=marker)
            return activity


def diagnosed_sample(state: Path, spool: Path, request: Path, registration: Path) -> Activity:
    """Enrolled sample plus one bounded stderr line; stdout and exit status are unchanged."""
    note = {"reason": "none", "locations": 0}
    started = time.monotonic()
    try:
        activity = sample_registered(state, spool, request, registration, note=note)
    except (OSError, ValueError, TypeError, RecursionError):
        activity = unknown(note, "publication")
    elapsed = round((time.monotonic() - started) * 1000)
    print(f"observation={activity} reason={note['reason']} elapsed_ms={elapsed} "
          f"locations={note['locations']}", file=sys.stderr)
    return activity


def main() -> int:
    """Sample runtime work, or update one explicit source through the same presenter."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--spool", type=Path, required=True)
    parser.add_argument("--requests", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--registration", type=Path, help="sample the managed local OpenCode service")
    mode.add_argument("--manual", type=int, metavar="SECONDS", help="set a manual hold; zero cancels only this hold")
    mode.add_argument("--sequence", type=int, metavar="SECONDS", help="set or cancel the sequence hold for this UID")
    args = parser.parse_args()
    request = args.requests / str(os.getuid())
    try:
        if args.registration is None:
            source = "manual" if args.manual is not None else "sequence"
            seconds = args.manual if args.manual is not None else args.sequence
            print(present(args.state, args.spool, request, source, seconds, int(time.time())))
            return 0
        if (os.environ.get("DOTFILES_AI_IDLE_HOLD_ENABLED") == "1"
                and os.environ.get("DOTFILES_AI_IDLE_OBSERVATION_V1") == "1"):
            activity = diagnosed_sample(args.state, args.spool, request, args.registration)
        else:
            activity = refresh_activity(
                args.state, args.spool, request,
                runtime_reader(args.registration), int(time.time()),
            )
    except (OSError, ValueError, TypeError):
        activity = "unknown"
    print(activity)
    return 75 if activity == "unknown" else 0


if __name__ == "__main__":
    sys.exit(main())
