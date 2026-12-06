"""Arbitrate bounded keep-awake holds for an explicitly enrolled runtime.

The caller must supply boot-scoped private state and spool directories. The
spool must support rename into the host request directory and must not be
scanned by the host evaluator. Before first use, every writer for this UID
must have switched to this presenter. Importing this module has no effects.
"""
import argparse
from base64 import b64encode
from collections.abc import Callable
import fcntl
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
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


def verify_connected_peer(sock: socket.socket, pid: int, deadline: float) -> None:
    """Prove this TCP connection terminates in the registered same-user process.

    Checking a listening port before connect races service replacement. Verify
    the server end of this established connection before writing any HTTP bytes.
    The managed RHEL target is Linux x86-64 on IPv4 loopback.
    """
    client, client_port = sock.getsockname()
    server, server_port = sock.getpeername()
    if server != "127.0.0.1" or client != server:
        raise ValueError("connected peer is not loopback")
    pair = [f"0100007F:{server_port:04X}", f"0100007F:{client_port:04X}"]
    proc = Path("/proc") / str(pid)
    uid = os.getuid()
    if proc.stat().st_uid != uid:
        raise ValueError("registered process has wrong owner")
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
    raise ValueError("connected peer identity unavailable")


def send_local(target: tuple[str, int], pid: int, method: str, path: str, auth: str, timeout: float) -> object:
    conn = HTTPConnection(*target, timeout=timeout)
    try:
        deadline = time.monotonic() + timeout
        conn.connect()
        if conn.sock is None:
            raise OSError("local OpenCode connection unavailable")
        verify_connected_peer(conn.sock, pid, deadline)
        conn.request(method, path, headers={"Authorization": auth, "Accept": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise OSError("local OpenCode response unavailable")
        data = response.read(1_048_577)
        if len(data) > 1_048_576:
            raise ValueError("oversized activity response")
        return json.loads(data)
    except HTTPException as exc:
        raise OSError("invalid local OpenCode response") from exc
    finally:
        conn.close()


def runtime_reader(registration: Path, *, send: Send = send_local) -> ReadActivity:
    """Authenticate directly to the registered loopback service without proxy or redirect."""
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
    target = ("127.0.0.1", endpoint.port)
    auth = "Basic " + b64encode(f"opencode:{password}".encode()).decode("ascii")
    deadline = time.monotonic() + 15

    def get(route: str, query: dict[str, str] | None) -> object:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("activity observation deadline exceeded")
        return send(target, pid, "GET", route + ("?" + urlencode(query) if query else ""), auth, min(left, 3))

    info = get("/api/info", None)
    if not isinstance(info, dict) or info.get("pid") != pid or not isinstance(info.get("version"), str):
        raise ValueError("native service identity mismatch")

    def read(route: str, query: dict[str, str] | None) -> object:
        if route not in ACTIVITY_ROUTES:
            raise ValueError("not an activity route")
        return get(route, query)

    return read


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


def global_activity(read: ReadActivity) -> Activity:
    sessions = response_data(read("/api/session/active", None))
    if not isinstance(sessions, dict) or any(
        not isinstance(entry, dict) or entry.get("type") != "running" for entry in sessions.values()
    ):
        return "unknown"
    if sessions:
        return "busy"
    jobs = response_data(read("/api/experimental/job", {"status": "running"}))
    if not isinstance(jobs, list) or any(
        not isinstance(entry, dict) or entry.get("status") != "running" for entry in jobs
    ):
        return "unknown"
    return "busy" if jobs else "idle"


def observe_activity(read: ReadActivity) -> Activity:
    """Read native activity metadata only; missing scope is not evidence of idle."""
    try:
        activity = global_activity(read)
        if activity != "idle":
            return activity
        locations = loaded_locations(read("/api/debug/location", None))
        for directory in sorted(locations):
            result = read("/api/shell", {"location[directory]": directory})
            if not isinstance(result, dict) or result.get("location") != {"directory": directory}:
                return "unknown"
            shells = response_data(result)
            if not isinstance(shells, list):
                return "unknown"
            for shell in shells:
                if not isinstance(shell, dict) or shell.get("status") not in SHELL_STATES:
                    return "unknown"
                if shell["status"] == "running":
                    return "busy"
        if loaded_locations(read("/api/debug/location", None)) != locations:
            return "unknown"
        # Recheck global work after reading location-scoped shells. This is a
        # bounded snapshot, not proof that no work can start after it returns.
        return global_activity(read)
    except (OSError, ValueError, TypeError):
        return "unknown"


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


def load_request(path: Path) -> int:
    try:
        with owned_file(path) as stream:
            data = stream.read(65)
            value = data.removesuffix(b"\n")
            if not (len(value) <= 16 and value.isdigit()):
                raise ValueError("invalid existing hold")
            return min(int(value), int(os.fstat(stream.fileno()).st_ctime) + CAPS["manual"])
    except FileNotFoundError:
        return 0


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


def present(state: Path, spool: Path, request: Path, source: str, seconds: int, now: int) -> int:
    """Update one source; publish the maximum, including any migrated manual hold."""
    if (
        source not in CAPS
        or type(seconds) is not int
        or not 0 <= seconds <= CAPS[source]
        or type(now) is not int
        or not 0 <= now < 10**16 - max(CAPS.values())
    ):
        raise ValueError("invalid hold update")
    for directory in (state, spool):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("hold directories must be private and user-owned")
    if spool.resolve().is_relative_to(request.parent.resolve()) or spool.stat().st_dev != request.parent.stat().st_dev:
        raise ValueError("hold spool must be outside the scan and support atomic publication")
    with owned_file(state / "lock", os.O_RDWR | os.O_CREAT) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_file = state / "deadlines.json"
        deadlines = {
            name: deadline for name, deadline in load_sources(state_file, load_request(request)).items()
            if deadline > now
        }
        if seconds:
            deadline = now + seconds
            deadlines[source] = max(deadlines.get(source, 0), deadline) if source == "agent" else deadline
        else:
            deadlines.pop(source, None)
        expires = max(deadlines.values(), default=0)
        replace(state_file, json.dumps(deadlines, sort_keys=True).encode(), state)
        replace(request, f"{expires}\n".encode("ascii"), spool)
    return expires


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
