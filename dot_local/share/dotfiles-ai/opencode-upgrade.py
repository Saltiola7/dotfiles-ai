"""Install the native update and restart only the verified, quiet user service."""

from dataclasses import dataclass
import fcntl
from http.client import HTTPException, HTTPResponse
from io import BufferedReader, RawIOBase
import json
import os
from pathlib import Path
import re
import runpy
import socket
import stat
import subprocess
import sys
import time
from typing import NamedTuple
from urllib.parse import urlencode


UNIT = "opencode-shared.service"
SYSTEMCTL = ("/usr/bin/systemctl", "--user")
REMOTE_UNITS = ("opencode-client-watchdog.service", "opencode-idle-hold.timer")
PROC = Path("/proc")
Version = tuple[int, int, int]
ERRORS = (OSError, ValueError, TypeError, KeyError, IndexError, HTTPException, subprocess.SubprocessError)
SERVICE_FIELDS = (
    "ActiveState", "SubState", "MainPID", "ControlGroup", "FragmentPath",
    "DropInPaths", "NeedDaemonReload", "ExecMainStartTimestampMonotonic", "ExecStart",
)


class Refusal(ValueError):
    """A fixed diagnostic safe to display."""


class Client(NamedTuple):
    pid: int
    start: int
    terminal: int


@dataclass(frozen=True, repr=False)
class Generation:
    pid: int
    start: int
    port: int
    authorization: str
    version: Version
    unit: tuple[str, ...]


def remaining(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise Refusal("activity observation timed out")
    return left


class DeadlineReader(RawIOBase):
    """Keep the request deadline across all HTTP header and body reads."""

    def __init__(self, sock: socket.socket, deadline: float):
        super().__init__()
        self.sock = sock
        self.deadline = deadline

    def readable(self) -> bool:
        return True

    def readinto(self, buffer, /):
        self.sock.settimeout(remaining(self.deadline))
        return self.sock.recv_into(buffer)


def version(text: str) -> Version:
    match = re.fullmatch(r"(?:opencode v)?(2)\.([0-9]{1,5})\.([0-9]{1,5})", text)
    if match is None:
        raise Refusal("unqualified native version")
    return int(match[1]), int(match[2]), int(match[3])


def run(*argv: str, timeout: float = 5) -> str:
    return subprocess.check_output(argv, text=True, stdin=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=timeout).strip()


class Upgrade:
    def __init__(self, home: Path):
        helper = Path(__file__).parent
        self.activity = runpy.run_path(str(helper / "remote-agent-hold.py"))
        self.process = runpy.run_path(str(helper / "remote-agent-watchdog.py"))
        self.desktop_port = runpy.run_path(str(helper / "opencode-shared-client.py"))["desktop_port"]
        self.home = home
        self.wrapper = str(home / ".local/bin/opencode")
        self.native = home / ".opencode/bin/opencode"
        self.unit_path = home / ".config/systemd/user" / UNIT
        self.desktop_dropin = self.unit_path.with_suffix(".service.d") / "desktop.conf"
        self.runtime = Path("/run/user") / str(os.getuid())
        self.registration: Path
        self.data: Path
        self.desktop: bool

    def installed(self) -> Version:
        return version(run(self.wrapper, "--version"))

    def fingerprint(self) -> tuple[str, ...]:
        result = run(*SYSTEMCTL, "show", UNIT, *(f"--property={name}" for name in SERVICE_FIELDS))
        values = dict(line.split("=", 1) for line in result.splitlines())
        if (values.get("ActiveState"), values.get("SubState"), values.get("NeedDaemonReload")) != (
            "active", "running", "no",
        ):
            raise Refusal("the user unit is not active and current")
        if values.get("FragmentPath") != str(self.unit_path):
            raise Refusal("unexpected unit fragment")
        dropin = values.get("DropInPaths")
        if dropin not in ("", str(self.desktop_dropin)):
            raise Refusal("unexpected unit drop-in")
        self.desktop = dropin == str(self.desktop_dropin)
        if self.desktop:
            start = self.wrapper + " serve --service --hostname 127.0.0.1"
        else:
            start = f"/usr/bin/python3 -I {self.native_path('opencode-shared-server.py')} {self.wrapper}"
        if f"argv[]={start} ;" not in values["ExecStart"]:
            raise Refusal("unexpected unit start command")
        return tuple(values[name] for name in SERVICE_FIELDS)

    def native_path(self, name: str) -> Path:
        return self.home / ".local/share/dotfiles-ai" / name

    def configured_port(self, env: dict[bytes, bytes], unit_started: str) -> int:
        if self.desktop:
            return self.desktop_port(self.wrapper, time.monotonic() + 5)
        else:
            # systemd rereads the optional environment file on every restart.
            # Refuse edits made during this generation, including unstaged port changes.
            path = self.home / ".config/dotfiles-ai/opencode-shared.env"
            try:
                metadata = path.lstat()
            except FileNotFoundError:
                metadata = None
                if any(key.startswith(b"DOTFILES_AI_IDLE_") or key == b"DOTFILES_AI_OPENCODE_SHARED_PORT"
                       for key in env):
                    raise Refusal("the running service environment is unavailable on disk")
            clock = time.clock_gettime(time.CLOCK_MONOTONIC)
            start = time.time() - (clock - int(unit_started) / 1_000_000)
            if metadata and (
                not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
                or metadata.st_mode & 0o022 or metadata.st_ctime >= start
            ):
                raise Refusal("service environment changed since startup")
            configured = env.get(b"DOTFILES_AI_OPENCODE_SHARED_PORT")
            value = configured.decode("ascii") if configured is not None else str(20_000 + os.getuid() % 10_000)
        if not re.fullmatch(r"[0-9]{1,5}", value) or not 1024 <= int(value) <= 65535:
            raise Refusal("unsafe or dynamic service port")
        return int(value)

    def running_integrations(self) -> frozenset[str]:
        if self.desktop:
            return frozenset()
        running = set()
        for unit in REMOTE_UNITS:
            state = run(*SYSTEMCTL, "show", "--property=ActiveState", "--value", unit)
            if state == "active":
                running.add(unit)
            elif state != "inactive":
                raise Refusal("remote integration state is unverified")
        return frozenset(running)

    def request(self, service: Generation, deadline: float, route: str,
                query: dict[str, str] | None = None) -> object:
        deadline = min(deadline, time.monotonic() + 3)
        path = route + ("?" + urlencode(query) if query else "")
        with socket.create_connection(("127.0.0.1", service.port), timeout=remaining(deadline)) as sock:
            # The native listener needs the fixed method token before accepting.
            sock.sendall(b"GET ")
            self.activity["verify_connected_peer"](sock, service.pid, deadline)
            if self.process["start_time"](PROC / str(service.pid)) != service.start:
                raise Refusal("service process identity changed")
            sock.settimeout(remaining(deadline))
            sock.sendall(
                f"{path} HTTP/1.1\r\nHost: 127.0.0.1:{service.port}\r\n"
                f"Authorization: {service.authorization}\r\nAccept: application/json\r\n"
                "Accept-Encoding: identity\r\nConnection: close\r\n\r\n".encode("ascii"))
            with HTTPResponse(sock, method="GET") as response:
                if response.fp is not None:
                    response.fp.close()
                response.fp = BufferedReader(DeadlineReader(sock, deadline))
                response.begin()
                if response.status != 200:
                    raise Refusal("local OpenCode API response is unavailable")
                body = response.read(1_048_577)
        if len(body) > 1_048_576:
            raise Refusal("local OpenCode API response exceeded its bound")
        return json.loads(body)

    def sockets(self, service: Generation) -> list[tuple[str, str]]:
        listeners, pairs = self.process["network"](PROC)
        owners = self.process["sockets"](PROC / str(service.pid))
        if not listeners.get(service.port) or any(
            address != "0100007F" or uid != os.getuid() or inode not in owners
            for address, uid, inode in listeners[service.port]
        ):
            raise Refusal("the service does not own the expected listener")
        return [(client, peer) for client, peer in pairs.get(service.port, ()) if peer in owners]

    def generation(self) -> Generation:
        unit = self.fingerprint()
        _, _, pid_text, group, _, _, _, unit_started, _ = unit
        pid = int(pid_text)
        process = PROC / pid_text
        executable = process / "exe"
        if (pid <= 1 or process.stat().st_uid != os.getuid() or not group
                or f"0::{group}" not in (process / "cgroup").read_text().splitlines()
                or os.readlink(executable) not in (str(self.native), f"{self.native} (deleted)")):
            raise Refusal("unit process identity is unverified")
        started = self.process["start_time"](process)
        with (process / "environ").open("rb") as stream:
            raw = stream.read(131_073)
        if len(raw) > 131_072:
            raise Refusal("process environment is unverified")
        env = dict(entry.split(b"=", 1) for entry in raw.split(b"\0") if b"=" in entry)
        defaults = {b"XDG_STATE_HOME": self.home / ".local/state", b"XDG_DATA_HOME": self.home / ".local/share"}
        expected = {b"XDG_STATE_HOME": self.registration.parent.parent, b"XDG_DATA_HOME": self.data.parent}
        if any(Path(os.fsdecode(env.get(key, os.fsencode(default)))) != expected[key]
               for key, default in defaults.items()) or env.get(b"OPENCODE_DB"):
            raise Refusal("native state routing is unverified")
        configured = self.configured_port(env, unit_started)
        registration = self.activity["registered_service"](self.registration)
        if registration.pid != pid or registration.target != ("127.0.0.1", configured):
            raise Refusal("registration does not match the stable unit endpoint")
        native_version = version(run(str(executable), "--version"))
        service = Generation(pid, started, configured, registration.authorization, native_version, unit)
        self.sockets(service)
        info = self.request(service, time.monotonic() + 4, "/api/info")
        if (not isinstance(info, dict) or info.get("pid") != pid
                or version(info.get("version", "")) != native_version
                or self.process["start_time"](process) != started
                or self.fingerprint() != unit):
            raise Refusal("the authenticated service generation changed")
        return service

    def clients(self, service: Generation) -> frozenset[Client]:
        sockets = {client for client, _ in self.sockets(service)}
        found: set[Client] = set()
        endpoint = f"http://127.0.0.1:{service.port}".encode()
        for process in PROC.iterdir():
            if not process.name.isdecimal():
                continue
            try:
                if process.stat().st_uid != os.getuid():
                    continue
                try:
                    executable = os.readlink(process / "exe")
                except PermissionError:
                    if self.process["possible_launcher"](process, self.native):
                        raise Refusal("a potential terminal cannot be inspected")
                    continue
                if executable not in (str(self.native), f"{self.native} (deleted)"):
                    continue
                role = self.process["endpoint_arg"](process)
                if role not in (endpoint, b""):
                    continue
                connected = self.process["sockets"](process) & sockets
                if role == b"" and not connected:
                    continue
                if not connected:
                    raise Refusal("a terminal at the current endpoint is unverified")
                stdin = process / "fd/0"
                terminal = stdin.stat()
                if not stat.S_ISCHR(terminal.st_mode) or not os.readlink(stdin).startswith("/dev/pts/"):
                    raise Refusal("an OpenCode attachment is not a terminal")
                found.add(Client(int(process.name), self.process["start_time"](process), terminal.st_rdev))
                sockets -= connected
            except (FileNotFoundError, ProcessLookupError):
                continue
        if sockets:
            raise Refusal("a connection belongs to an unverified client")
        return frozenset(found)

    def quiet(self, service: Generation) -> None:
        deadline = time.monotonic() + 15
        read = lambda route, query=None: self.request(service, deadline, route, query)
        data = self.activity["response_data"]
        locations = self.activity["loaded_locations"]

        def global_work() -> None:
            active = data(read("/api/session/active"))
            jobs = data(read("/api/experimental/job"))
            if not isinstance(active, dict) or not isinstance(jobs, list):
                raise Refusal("global activity is unverified")
            if active:
                raise Refusal("an active session or unanswered prompt is present")
            for job in jobs:
                if not isinstance(job, dict) or job.get("status") not in {"running", "completed", "error", "cancelled"}:
                    raise Refusal("background job activity is unverified")
                if job["status"] == "running":
                    raise Refusal("a background job is running")

        global_work()
        scope = locations(read("/api/debug/location"))
        for directory in sorted(scope):
            for route in ("/api/shell", "/api/pty", "/api/permission/request", "/api/form"):
                result = read(route, {"location[directory]": directory})
                if not isinstance(result, dict) or result.get("location") != {"directory": directory}:
                    raise Refusal("activity location is unverified")
                items = data(result)
                if not isinstance(items, list):
                    raise Refusal("location activity is unverified")
                if route == "/api/shell":
                    if any(not isinstance(item, dict) or item.get("status") not in
                           {"running", "exited", "timeout", "killed"} for item in items):
                        raise Refusal("shell activity is unverified")
                    if any(item["status"] == "running" for item in items):
                        raise Refusal("a shell is running")
                elif route == "/api/pty":
                    if any(not isinstance(item, dict) or item.get("status") not in {"running", "exited"}
                           for item in items):
                        raise Refusal("PTY activity is unverified")
                    if any(item["status"] == "running" for item in items):
                        raise Refusal("a PTY is running")
                elif items:
                    raise Refusal("a PTY or unanswered prompt is present")
        if locations(read("/api/debug/location")) != scope:
            raise Refusal("the loaded locations changed")
        global_work()

    def lock(self) -> int:
        self.process["private_dir"](self.runtime)
        fd = os.open(self.runtime / "dotfiles-ai-opencode-upgrade.lock",
                     os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise Refusal("unsafe upgrade lock")
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise Refusal("another managed transition is in progress") from error
        except BaseException:
            os.close(fd)
            raise
        return fd

    def activate(self, previous: Generation, installed: Version, clients: frozenset[Client],
                 integrations: frozenset[str]) -> None:
        run(*SYSTEMCTL, "restart", UNIT, timeout=80)
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            try:
                current = self.generation()
                if (current.pid, current.start) == (previous.pid, previous.start):
                    raise Refusal("no new service generation")
                if (current.port, current.authorization, current.version) != (
                    previous.port, previous.authorization, installed,
                ):
                    raise Refusal("the replacement endpoint, credentials or version changed")
                if clients <= self.clients(current) and integrations <= self.running_integrations():
                    return
            except ERRORS:
                pass
            time.sleep(0.25)
        raise Refusal("replacement readiness or original terminal connections could not be verified")

    def upgrade(self) -> int:
        phase = "preflight"
        remedy = "Verify the unit owner and quiet service before retrying."
        installed = running = None
        try:
            lock = self.lock()
            try:
                installed = self.installed()
                self.registration = Path(run(self.wrapper, "debug", "paths", "state")) / "service.json"
                self.data = Path(run(self.wrapper, "debug", "paths", "data"))
                previous = self.generation()
                running = previous.version
                if installed < running or installed[:2] != running[:2]:
                    raise Refusal("the installed binary does not have a qualified running-version match")
                clients = self.clients(previous)
                integrations = self.running_integrations()
                self.quiet(previous)
                if self.generation() != previous or self.clients(previous) != clients:
                    raise Refusal("the service or terminal cohort changed")

                phase = "native installation"
                remedy = "Installation may have changed. Verify the running and installed versions."
                installed = None
                run(self.wrapper, "upgrade", timeout=240)
                installed = self.installed()
                phase = "activation preflight"
                remedy = "An installed update may be awaiting activation. Keep the existing service running."
                current = self.generation()
                running = current.version
                if current != previous:
                    raise Refusal("the original service changed during installation")
                if installed == previous.version:
                    print("OpenCode is current; the healthy service was left running.")
                    return 0
                if installed < previous.version or installed[:2] != previous.version[:2]:
                    raise Refusal("the native version transition is not qualified")
                if self.clients(previous) != clients:
                    raise Refusal("the terminal cohort changed during installation")
                self.quiet(previous)
                if self.generation() != previous or self.clients(previous) != clients:
                    raise Refusal("the service or terminal cohort changed")
                if self.running_integrations() != integrations:
                    raise Refusal("remote integration state changed")
                phase = "service activation"
                remedy = "Inspect the user unit and keep existing terminals open for recovery."
                running = None
                self.activate(previous, installed, clients, integrations)
                print(f"OpenCode upgraded; verified {len(clients)} retained terminal connection(s).")
                return 0
            finally:
                os.close(lock)
        except ERRORS as error:
            reason = str(error) if isinstance(error, Refusal) else "required evidence is unavailable"
            versions = ", ".join(f"{name} {'.'.join(map(str, value)) if value else 'unknown'}"
                                 for name, value in (("installed", installed), ("running", running)))
            print(f"OpenCode upgrade stopped during {phase}: {reason} ({versions}). {remedy}", file=sys.stderr)
            return 75


if __name__ == "__main__":
    try:
        command = Upgrade(Path.home())
    except (OSError, ImportError, ValueError, KeyError):
        print("OpenCode upgrade stopped during preflight: managed helpers are unavailable.", file=sys.stderr)
        sys.exit(75)
    sys.exit(command.upgrade())
