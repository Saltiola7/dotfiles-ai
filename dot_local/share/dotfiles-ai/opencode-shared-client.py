"""Prove the existing shared service, then exec one authenticated client."""
import fcntl
import json
import math
import os
from pathlib import Path
import runpy
import re
import stat
import subprocess
import sys
import time
from urllib.parse import SplitResult, urlsplit


def admit(deadline: float) -> int:
    root = "/run/user/" + str(os.getuid())
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        metadata = os.fstat(directory)
        if metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
            raise ValueError("unsafe TUI admission directory")
        fd = os.open("dotfiles-ai-herdr-start.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                     0o600, dir_fd=directory)
    finally:
        os.close(directory)
    try:
        metadata = os.fstat(fd)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
                or metadata.st_mode & 0o077 or metadata.st_nlink != 1 or metadata.st_size > 64):
            raise ValueError("unsafe TUI admission record")
        while time.monotonic() < deadline:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                time.sleep(0.2)
                continue
            prior = os.pread(fd, 64, 0)
            now = time.monotonic()
            stamp = float(prior) if prior else 0
            if not math.isfinite(stamp) or not 0 <= stamp <= now:
                raise ValueError("invalid TUI admission timestamp")
            delay = stamp + 2.5 - now
            if delay > 0:
                fcntl.flock(fd, fcntl.LOCK_UN)
                time.sleep(delay)
                continue
            return fd  # Closed by exec; not inherited by the native client.
        raise TimeoutError("TUI admission expired")
    except BaseException:
        os.close(fd)
        raise


SERVICE_ERRORS = (OSError, ValueError, AttributeError, subprocess.SubprocessError)


def read(target: str, deadline: float, *args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.check_output([target, *args], env=env, text=True,
                                   stderr=subprocess.DEVNULL,
                                   timeout=min(10, max(0.001, deadline - time.monotonic()))).strip()


def desktop_port(target: str, deadline: float) -> int:
    value = read(target, deadline, "service", "get", "port") or "49374"
    if not re.fullmatch(r"[0-9]{1,5}", value) or not 1024 <= int(value) <= 65535:
        raise ValueError("invalid desktop service port")
    return int(value)


def connection(
    target: str, deadline: float, server: str, expected_pid: int | None = None,
) -> tuple[SplitResult, int, dict[str, str]]:
    url = urlsplit(server)
    if url.scheme not in {"http", "https"} or url.hostname not in {"127.0.0.1", "localhost", "::1"} or not url.port:
        raise ValueError("shared service unavailable")
    registration = Path(read(target, deadline, "debug", "paths", "state")) / "service.json"
    with os.fdopen(os.open(registration, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
        metadata = os.fstat(stream.fileno())
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
                or metadata.st_mode & 0o077 or metadata.st_size > 65536):
            raise ValueError("unsafe native service registration")
        service = json.load(stream)
    if (service.get("url") != server or type(service.get("pid")) is not int
            or not isinstance(service.get("password"), str) or not service["password"]):
        raise ValueError("invalid native service registration")
    # Keep credentials in the child environment, never argv or output.
    environment = dict(os.environ, OPENCODE_PASSWORD=service["password"])
    info = json.loads(read(target, deadline, "api", "--server", server, "get", "/api/info", env=environment))
    version = read(target, deadline, "--version").removeprefix("opencode v")
    if (info.get("version") != version or info.get("pid") != service["pid"]
            or (expected_pid is not None and service["pid"] != expected_pid)):
        raise ValueError("shared service identity or version mismatch")
    return url, service["pid"], environment


def check_start(target: str, phase: str) -> int:
    if phase == "before-start":
        deadline = time.monotonic() + 10
        try:
            server = read(target, deadline, "service", "status")
            if server == "stopped":
                desktop_port(target, deadline)
                return 0
            connection(target, deadline, server)
        except SERVICE_ERRORS:
            print("OpenCode shared service state could not be verified; refusing to start a second service.",
                  file=sys.stderr)
            return 255  # ExecCondition: fail the unit, rather than skipping it.
        print("Compatible OpenCode shared service already running; leaving it in place.")
        return 1  # ExecCondition: skip owned startup; guarded clients can use this service.

    if not phase.isascii() or not phase.isdecimal() or int(phase) <= 1:
        print("OpenCode shared service readiness requires the managed process ID.", file=sys.stderr)
        return 75
    expected_pid = int(phase)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            server = read(target, deadline, "service", "status")
            if server != f"http://127.0.0.1:{desktop_port(target, deadline)}":
                raise ValueError("desktop service endpoint changed")
            connection(target, deadline, server, expected_pid)
            return 0
        except SERVICE_ERRORS:
            time.sleep(min(0.5, max(0, deadline - time.monotonic())))
    print("OpenCode shared service did not become ready for guarded clients.", file=sys.stderr)
    return 75


def main() -> int:
    target = sys.argv[1]
    if sys.argv[2] == "--check":
        return check_start(target, sys.argv[3])
    pace = os.environ.get("DOTFILES_AI_HERDR_PACE") == "1" and sys.platform == "linux"
    deadline = time.monotonic() + 280
    admission = None
    try:
        admission = admit(deadline) if pace else None
        server = read(target, deadline, "service", "status")
        url, service_pid, environment = connection(target, deadline, server)
        arguments = sys.argv[3:]
        index = int(sys.argv[2])
        arguments[index:index] = ["--server", server]
        if (sys.platform == "linux" and index == 0 and environment.get("DOTFILES_AI_TRACK_SHARED_TUI") == "1"
                and server == f"http://127.0.0.1:{url.port}"):
            try:
                watchdog = Path(__file__).with_name("remote-agent-watchdog.py")
                meta = watchdog.lstat()
                if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid()
                        or meta.st_mode & 0o022 or meta.st_nlink != 1):
                    raise ValueError("unsafe watchdog source")
                observer = runpy.run_path(str(watchdog))
                observer["register_attach"](observer["runtime_dir"](), Path(target), os.getpid(), service_pid, url.port)
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                # Still allow the owner's authenticated attach. Absent receipts
                # are reported as unverified and never qualify for idle stop.
                print("OpenCode attach tracking unavailable; retain for owner", file=sys.stderr)
        if admission is not None:
            if time.monotonic() >= deadline:
                raise TimeoutError("TUI admission expired")
            stamp = str(time.monotonic()).encode("ascii")
            os.ftruncate(admission, 0)
            os.pwrite(admission, stamp, 0)
        # An explicit authenticated endpoint cannot replace the shared service.
        os.execvpe(target, [target, *arguments], environment)
    except SERVICE_ERRORS:
        print("OpenCode start blocked: shared service unavailable or version mismatch; "
              "use a coordinated opencode service start/restart, or explicit --standalone/--server.",
              file=sys.stderr)
        return 75
    finally:
        if admission is not None:
            os.close(admission)


if __name__ == "__main__":
    sys.exit(main())
