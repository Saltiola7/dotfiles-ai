"""Run the repository's native Dagger checks on the managed executor.

Owner side: prove a clean checkout is the requested commit, export that commit
with ``tests/ci_shard.py snapshot``, compose the staged workspace and hand it to
the CI user. CI side (``--as-ci run``): verify the handoff, admit one run, prove
the pinned engine, run the named check under ``--lock=frozen`` and return a result
followed by the partition's evidence.

Nothing here installs, upgrades, starts, stops or reconfigures the executor.
Both sides use only the standard library; the CI side runs from this file's own
source through ``sudo -n -H -u ci-executor``, as the executor's installer does.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from collections.abc import Callable
from contextlib import ExitStack, contextmanager
from types import FrameType
from typing import NamedTuple

CI_USER = "ci-executor"
DAGGER_VERSION = "0.21.10"
PLATFORM = "linux/arm64"
LANE_PYTHON = "3.14"
# The hosted lane's Worktrunk pin. With the Python pin it names each partition's evidence
# directory, as the hosted artifact and the shard verifier's receipt search do;
# tests/test_dagger_ci_module.py ties both to the module's pins.
WORKTRUNK = "0.83.0"
SYSTEM_PYTHON, SYSTEM_PATH = "/usr/bin/python3", "/usr/bin:/bin"
# Paths inside the CI user's home directory; they are the installer's layout.
STATE = PurePosixPath(".local/share/dagger-ci")
RUNS = STATE / "runs"
CLI = PurePosixPath(".local/bin/dagger")
SOCKET = STATE / "run/engine.sock"
SDK_PYTHON = STATE / "sdk/.venv/bin/python"
# Copied from the committed tree to the module root of the staged workspace.
MODULE_FILES = ("dagger.json", "pyproject.toml", "uv.lock", ".dagger/lock", "src")
MODULE_DIRECTORY = ".github/ci/dagger"
CHECKS = (
    "contracts", "dependency-audit", "lane-isolation", "lane-isolation-hosted", "rhel-smoke",
    "shard-0", "shard-1", "shard-2", "shard-3",
    "shard-4", "shard-5", "shard-6", "shard-7",
    "aggregate", "full", "full-hosted",
)
LANE_ISOLATION_CHECKS = frozenset({"lane-isolation", "lane-isolation-hosted"})
LANE_ISOLATION_PROOF_FILE = "lane-isolation-proof.json"
STAGE_ID = re.compile(r"[0-9]{1,20}-[0-9]{1,10}")
MAX_STAGE, MAX_OUTPUT, MAX_LOG = 512 * 2 ** 20, 256 * 2 ** 20, 64 * 2 ** 20
MAX_RECEIPT = 32 << 20  # tests/ci_shard.py verifies each partition file within this limit
# Reserve the full workspace, tar, evidence and result together without relying on cleanup.
OWNER_SCRATCH = 2 * MAX_STAGE
OWNER_RETURN = 2 * MAX_OUTPUT
OWNER_PEAK = OWNER_SCRATCH + OWNER_RETURN
FREE_FLOOR = 8 * 2 ** 30          # the bootstrap contract's free-space floor
RUNTIME_FLOOR = 512 * 2 ** 20     # XDG_RUNTIME_DIR tmpfs floor (10% of guest RAM)
CI_BUDGET_BYTES = 25 * 2 ** 30    # the whole executor, including the engine cache
CHECK_TIMEOUT = 6 * 3600
SAMPLE_SECONDS = 2.0
# An explicit stop must settle the stopped run's own processes before admission is released.
GRACE_SECONDS, SETTLE_SECONDS = 20, 30
SIGNAL_NAMES = {signal.SIGTERM: "SIGTERM", signal.SIGINT: "SIGINT", signal.SIGHUP: "SIGHUP"}
_ACTIVE: subprocess.Popen | None = None
_STOP = threading.Event()
_STOP_REASON: list[str] = []

# Only these CI refusals prove that no child started or all work settled.
# A new reason, uncertain cancellation or lost admission must retain both reservations.
SETTLED_CI_REFUSALS = frozenset({
    "not_ci_user", "invalid_request", "stage_id_reused", "stage_digest_required", "stage_digest_mismatch",
    "stage_too_large", "stage_destination_exists", "unsafe_stage_path", "unsafe_stage_member",
    "stage_inventory_not_ordered", "stage_layout_invalid", "stage_contains_link", "stage_contains_special_file",
    "executor_busy", "insufficient_free_space", "capacity_unavailable", "ci_storage_exceeded",
    "engine_socket_missing", "engine_socket_exposed", "cli_identity_mismatch", "cli_platform_mismatch",
    "engine_identity_mismatch", "check_not_discovered", "check_timed_out", "evidence_too_large", "cancelled",
})

PROBE = """
import asyncio

import dagger


async def main():
    async with dagger.Connection(dagger.Config(log_output=None)) as client:
        print((await client.version()).lstrip("v"), await client.default_platform())


asyncio.run(main())
"""


class Outcome(NamedTuple):
    """How one child ended: its real exit status and what it wrote."""

    returncode: int
    stdout: str
    stderr: str


class Refused(Exception):
    """A typed, non-secret reason that stopped the run."""

    def __init__(self, reason: str, detail: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def unique_object(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError
    return record


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def repository_slug(remote: str) -> str:
    """The owner/repository of a GitHub remote, exactly as the manifest records it."""
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?", remote.strip())
    if match is None:
        raise Refused("origin_is_not_github")
    return match[1]


# ---- Shared staging helpers (pure; exercised on both sides and by tests) ----


def checked_members(names: list[str]) -> list[str]:
    """Accept only relative, normal, link-free regular paths, sorted and unique."""
    for name in names:
        path = PurePosixPath(name)
        if (not name or "\\" in name or "\0" in name or path.is_absolute()
                or path.as_posix() != name or {"..", "."} & set(path.parts)):
            raise Refused("unsafe_stage_path")
    if names != sorted(set(names)):
        raise Refused("stage_inventory_not_ordered")
    return names


def tree_files(root: Path) -> list[str]:
    """Regular files below ``root`` as sorted relative paths; links and specials refuse."""
    found = []
    pending = [root]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                if entry.is_symlink():
                    raise Refused("stage_contains_link")
                if entry.is_dir(follow_symlinks=False):
                    pending.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    found.append(Path(entry.path).relative_to(root).as_posix())
                else:
                    raise Refused("stage_contains_special_file")
    return checked_members(sorted(found))


def rounded(size: int, unit: int) -> int:
    return ((size + unit - 1) // unit) * unit


def allocation_unit(directory: Path) -> int:
    try:
        fs = os.statvfs(directory)
        if any(type(n) is not int or n <= 0 for n in (fs.f_frsize, fs.f_bsize)):
            raise Refused("capacity_unavailable")
        return max(fs.f_frsize, fs.f_bsize)
    except OSError:
        raise Refused("capacity_unavailable") from None


def check_expansion(files: dict[str, int], directory: Path, limit: int) -> None:
    """Allow whole blocks for each file and a block for each new directory before copying."""
    unit = allocation_unit(directory)
    directories: set[PurePosixPath] = set()
    remaining = limit
    for name, size in files.items():
        remaining -= rounded(size, unit)
        for parent in PurePosixPath(name).parents:
            if parent in directories:
                break
            directories.add(parent)
            remaining -= unit
        if remaining < 0:
            raise Refused("stage_too_large")


def archive_offset(offset: int, info: tarfile.TarInfo, limit: int, reason: str) -> int:
    """Fit the GNU header, padded payload, two end markers and final record before copying."""
    end = offset + len(info.tobuf(tarfile.GNU_FORMAT)) + rounded(info.size, tarfile.BLOCKSIZE)
    if rounded(end + 2 * tarfile.BLOCKSIZE, tarfile.RECORDSIZE) > limit:
        raise Refused(reason)
    return end


def stage_header(name: str, size: int, executable: bool) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.size = size
    info.mode = 0o755 if executable else 0o644
    return info


@contextmanager
def stage_input(path: Path, reason: str):
    """Use one regular file descriptor for both metadata and content."""
    try:
        if path.resolve() != path:
            raise Refused(reason)
        with open(path, "rb", opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
                raise Refused(reason)
            yield stream, info
    except (OSError, RuntimeError):
        raise Refused(reason) from None


def write_stage(stage: Path, archive: Path) -> str:
    """Pack the staged workspace deterministically without reopening a mutable output path."""
    try:
        with archive.open("x+b") as output:
            with tarfile.open(fileobj=output, mode="w", format=tarfile.GNU_FORMAT) as tar:
                for name in tree_files(stage):
                    with stage_input(stage / name, "unsafe_stage_path") as (stream, file):
                        info = stage_header(name, file.st_size, bool(file.st_mode & 0o111))
                        archive_offset(tar.offset, info, MAX_STAGE, "stage_too_large")
                        tar.addfile(info, stream)
            # A concurrent append must not turn the digest pass into an unbounded read.
            remaining = output.tell()
            output.seek(0)
            digest = hashlib.sha256()
            while remaining:
                chunk = output.read(min(remaining, 1 << 20))
                if not chunk:
                    raise Refused("stage_digest_mismatch")
                digest.update(chunk)
                remaining -= len(chunk)
            if output.read(1):
                raise Refused("stage_digest_mismatch")
            return digest.hexdigest()
    except OSError:
        raise Refused("unsafe_stage_path") from None


def read_stage(data: bytes, expected_sha256: str, destination: Path, *, limit: int = MAX_STAGE,
               limits: dict[str, int] | None = None) -> list[str]:
    """Verify a handed-off archive against the caller's digest and unpack it safely."""
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise Refused("stage_digest_required")
    if len(data) > limit:
        raise Refused("stage_too_large")
    if digest_bytes(data) != expected_sha256:
        raise Refused("stage_digest_mismatch")
    if destination.exists():
        raise Refused("stage_destination_exists")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
        members = tar.getmembers()
        # Both producers write regular files only. Keep the expanded byte bound
        # independent of the wire length and validate before creating any paths.
        names = checked_members([member.name for member in members])
        remaining = limit
        for member in members:
            if not member.isfile() or member.issparse() or not 0 <= member.size <= remaining:
                raise Refused("unsafe_stage_member")
            if limits is not None and member.size > limits.get(member.name, -1):
                raise Refused("incomplete_evidence")
            remaining -= member.size
        check_expansion({m.name: m.size for m in members}, creation_parent(destination), limit)
        for member in members:
            target = destination / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            stream = tar.extractfile(member)
            if stream is None:
                raise Refused("unsafe_stage_member")
            with open(target, "xb") as output:
                shutil.copyfileobj(stream, output, 1 << 20)
            target.chmod(0o755 if member.mode & 0o111 else 0o644)
    return names


def compose_stage(snapshot: Path, stage: Path, run_id: str, attempt: str, snapshot_sha256: str) -> dict:
    """Assemble the module root from one committed tree and bind the run record to it."""
    source = snapshot / "source"
    try:
        path = snapshot / "snapshot.json"
        with stage_input(path, "snapshot_failed") as (stream, _):
            raw = stream.read(MAX_RECEIPT + 1)
        if len(raw) > MAX_RECEIPT or digest_bytes(raw) != snapshot_sha256:
            raise Refused("snapshot_failed")
        manifest = json.loads(raw, object_pairs_hook=unique_object)
    except (OSError, ValueError, RecursionError):
        raise Refused("snapshot_failed") from None
    module = source / MODULE_DIRECTORY
    if any(not (module / name).exists() for name in MODULE_FILES):
        raise Refused("module_missing_from_commit")
    entries = {e["path"].removeprefix(MODULE_DIRECTORY + "/"): e for e in manifest["files"]
               if e["path"].startswith(MODULE_DIRECTORY + "/")}
    reason = "module_files_differ_from_commit"
    if (tree_files(module) != sorted(entries)
            or any(name not in MODULE_FILES and not name.startswith("src/") for name in entries)):
        raise Refused(reason)
    stage.mkdir()
    for name, entry in entries.items():
        data = read_input(module / name, entry["size"], entry["mode"], reason)
        if digest_bytes(data) != entry["sha256"]:
            raise Refused(reason)
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as copied:
            copied.write(data)
            os.fchmod(copied.fileno(), 0o755 if entry["mode"] == "100755" else 0o644)
    os.rename(source, stage / "source")
    (stage / "snapshot").mkdir()
    os.rename(snapshot / "snapshot.json", stage / "snapshot" / "snapshot.json")
    with (stage / "snapshot" / "run.json").open("xb") as record:
        record.write(canonical({"run_id": run_id, "attempt": attempt, "snapshot_sha256": snapshot_sha256}))
    return {"files": len(tree_files(stage)), "snapshot_sha256": snapshot_sha256,
            "commit": manifest["commit"], "repository": manifest["repository"], "base": manifest["base"]}


def holder_alive(path: str) -> bool:
    """Only a missing PID on a visible procfs establishes absence."""
    try:
        os.stat(path)
    except FileNotFoundError:
        os.stat("/proc/self")
        return False
    return True


class Admission:
    """Lock the stable runs directory for the full lifetime of the replaceable PID record."""

    def __init__(self, path: Path, *, alive=holder_alive, stage: str | None = None):
        self.path, self.alive, self.held = path, alive, False
        self.stage = stage
        self._files = ExitStack()

    def _read(self, fd: int) -> bytes:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o022 or not 0 < info.st_size <= 64):
            raise Refused("admission_unavailable")
        data = os.pread(fd, 65, 0)
        if (len(data) != info.st_size or not os.path.samestat(info, self.path.lstat())
                or not os.path.samestat(os.fstat(self._directory), self.path.parent.lstat())):
            raise Refused("admission_unavailable")
        return data

    def _reclaim(self) -> None:
        try:
            fd = os.open(self.path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._directory)
        except FileNotFoundError:
            return
        try:
            previous = self._read(fd)
            # Only a complete PID-only reservation can be reclaimed. A stage
            # on the second line needs settlement even after its controller dies.
            match = re.fullmatch(rb"([1-9][0-9]{0,9}) [0-9]{1,20}\n", previous)
            if match is None:
                raise Refused("admission_unavailable")
            if self.alive("/proc/" + match[1].decode()) is not False:
                raise Refused("executor_busy")
            if self._read(fd) != previous:
                raise Refused("admission_unavailable")
            os.unlink(self.path.name, dir_fd=self._directory)
        finally:
            os.close(fd)

    def __enter__(self):
        if self.held:
            raise Refused("executor_busy")
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            self._directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self._files.callback(os.close, self._directory)
            parent = os.fstat(self._directory)
            if parent.st_uid != os.getuid() or parent.st_mode & 0o022:
                raise Refused("admission_unavailable")
            try:
                fcntl.flock(self._directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Refused("executor_busy") from None
            self._reclaim()
            self._marker = os.open(self.path.name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                   0o600, dir_fd=self._directory)
            self._files.callback(os.close, self._marker)
            self._record = f"{os.getpid()} {time.time():.0f}\n".encode()
            if self.stage is not None:
                self._record += self.stage.encode() + b"\n"
            if os.write(self._marker, self._record) != len(self._record) or self._read(self._marker) != self._record:
                raise Refused("admission_unavailable")
            self.held = True
            return self
        except OSError:
            raise Refused("admission_unavailable") from None
        finally:
            if not self.held:
                self._files.close()

    def __exit__(self, kind, error, traceback):
        try:
            if error is not None and (not isinstance(error, Refused) or error.reason not in SETTLED_CI_REFUSALS):
                return  # keep the exact stage for reconciliation
            if self._read(self._marker) != self._record:
                raise Refused("admission_unavailable")
            os.unlink(self.path.name, dir_fd=self._directory)
            if os.fstat(self._marker).st_nlink or entry_exists(self.path):
                raise Refused("admission_unavailable")
        except (OSError, Refused):
            # A prior refusal cannot certify release if its marker survived.
            raise Refused("admission_unavailable") from None
        finally:
            self.held = False
            self._files.close()


# ---- CI side ----


def runtime_directory(uid: int) -> Path:
    return Path("/run/user") / str(uid)


def ci_environment(home: Path) -> dict[str, str]:
    return {
        "HOME": str(home), "PATH": SYSTEM_PATH, "LANG": "C.UTF-8",
        "TMPDIR": "/var/tmp",
        "XDG_RUNTIME_DIR": str(runtime_directory(os.getuid())),
        "XDG_CONFIG_HOME": str(home / ".config"), "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CACHE_HOME": str(home / ".cache"),
    }


def engine_environment(home: Path) -> dict[str, str]:
    return {
        **ci_environment(home),
        # Point the CLI at the provisioned engine; without this it would try to
        # start one of its own.
        "_EXPERIMENTAL_DAGGER_RUNNER_HOST": "unix://" + str(home / SOCKET),
        "_EXPERIMENTAL_DAGGER_CLI_BIN": str(home / CLI),
        "DAGGER_NO_UPDATE_CHECK": "1", "DO_NOT_TRACK": "1", "DAGGER_NO_NAG": "1",
    }


def verify_socket(home: Path, *, lstat=os.lstat) -> None:
    """The engine socket exists and only the CI user's private directories lead to it."""
    sock = home / SOCKET
    try:
        details = lstat(sock)
        for directory in (home, home / STATE, sock.parent):
            info = lstat(directory)
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
                raise Refused("engine_socket_exposed")
    except OSError:
        raise Refused("engine_socket_missing") from None
    if stat.S_ISLNK(details.st_mode) or not stat.S_ISSOCK(details.st_mode):
        raise Refused("engine_socket_missing")


def _tail(text: str, limit: int = 400) -> str | None:
    return text.strip()[-limit:] or None


def probe_engine(home: Path, *, run: Callable[..., Outcome] | None = None,
                 lstat=os.lstat) -> dict:
    """CLI, SDK and engine must each report the pinned version and native platform."""
    run = run or spawn
    verify_socket(home, lstat=lstat)
    environment = engine_environment(home)
    cli = run([str(home / CLI), "version"], env=environment, timeout=120)
    if cli.returncode or f"dagger v{DAGGER_VERSION}" not in cli.stdout:
        raise Refused("cli_identity_mismatch", _tail(cli.stdout + cli.stderr))
    sdk = run([str(home / SDK_PYTHON), "-I", "-c", PROBE], env=environment, timeout=300)
    version, _, machine = sdk.stdout.strip().rpartition(" ")
    if sdk.returncode or version != DAGGER_VERSION or machine != PLATFORM:
        raise Refused("engine_identity_mismatch", _tail(sdk.stdout + sdk.stderr))
    if not re.search(r"\b" + re.escape(PLATFORM) + r"/v?\d+\s*$", cli.stdout.strip()):
        raise Refused("cli_platform_mismatch", _tail(cli.stdout))
    return {"cli": DAGGER_VERSION, "sdk": version, "engine": version, "platform": machine}


class Sampler:
    """Lowest available host memory and highest CI-slice memory seen while a check runs."""

    def __init__(self, slice_file: Path, meminfo: Path = Path("/proc/meminfo")):
        self.slice_file, self.meminfo = slice_file, meminfo
        self.available_min: int | None = None
        self.slice_peak: int | None = None
        self.samples = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self._stop.is_set():
            try:
                for line in self.meminfo.read_text().splitlines():
                    if line.startswith("MemAvailable:"):
                        available = int(line.split()[1]) * 1024
                        self.available_min = available if self.available_min is None else min(self.available_min, available)
                current = int(self.slice_file.read_text())
                self.slice_peak = current if self.slice_peak is None else max(self.slice_peak, current)
            except (OSError, ValueError):
                pass
            self.samples += 1
            self._stop.wait(SAMPLE_SECONDS)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self._thread.join()

    def report(self) -> dict:
        return {"samples": self.samples, "host_available_min_bytes": self.available_min,
                "slice_peak_bytes": self.slice_peak}


# Check mounts in the same namespace as the walk. Even a bind mount on the
# same device can hide charged storage. A different home cannot supply a total.
HOME_USAGE = r"""
import os
from pathlib import Path
import re
import subprocess
import sys

home = Path(sys.argv[1])


def decode_path(raw: bytes) -> Path:
    return Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), os.fsdecode(raw)))


def layout():
    identity = home.lstat()
    if (home.resolve(strict=True) != home or not home.is_dir()
            or (identity.st_dev, identity.st_ino) != (int(sys.argv[2]), int(sys.argv[3]))):
        sys.exit(1)
    rows = []
    covering = []
    for line in Path("/proc/self/mountinfo").read_bytes().splitlines():
        fields = line.split()
        if len(fields) < 10 or fields[-4] != b"-":
            sys.exit(1)
        mount = decode_path(fields[4])
        rows.append((mount, fields, line))
        if home.is_relative_to(mount):
            covering.append((mount, fields, line))
    if not covering:
        sys.exit(1)
    base_mount, base_fields, _ = max(covering, key=lambda item: len(item[0].parts))
    base_dev = base_fields[2]
    base_root = decode_path(base_fields[3])
    expected_overlay = base_root / home.relative_to(base_mount) / ".local/share/containers/storage/overlay"
    submounts = []
    for mount, fields, line in rows:
        if mount == home or not mount.is_relative_to(home):
            continue
        rel = mount.relative_to(home).parts
        fstype = fields[-3]
        if (rel == (".local", "share", "containers", "storage", "overlay")
                and fields[2] == base_dev and decode_path(fields[3]) == expected_overlay):
            submounts.append(line)
        elif (len(rel) == 7 and rel[:5] == (".local", "share", "containers", "storage", "overlay")
                and rel[6] == "merged" and fstype == b"overlay"):
            submounts.append(line)
        elif (len(rel) == 8 and rel[:5] == (".local", "share", "containers", "storage", "overlay-containers")
                and rel[6:] == ("userdata", "shm") and fstype == b"tmpfs"):
            submounts.append(line)
        else:
            sys.exit(1)
    return [line for _, _, line in covering] + submounts


before = layout()
subprocess.run(["/usr/bin/du", "-s", "-x", "-B1", "--", str(home)], check=True)
if layout() != before:
    sys.exit(1)
"""


def directory_bytes(path: Path, *, run: Callable[..., Outcome] | None = None) -> int | None:
    """Count allocated blocks once, including files owned by rootless Podman's subordinate IDs."""
    if _STOP.is_set():
        return None
    run = run or spawn
    try:
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or path.resolve(strict=True) != path:
            return None
        result = run(["podman", "unshare", SYSTEM_PYTHON, "-IB", "-c", HOME_USAGE,
                      str(path), str(info.st_dev), str(info.st_ino)], env=ci_environment(path), timeout=600)
        # du can print a plausible partial total even after a failed walk.
        if (result.returncode or result.stderr or _STOP.is_set()
                or not os.path.samestat(info, path.lstat())):
            return None
        size, _, name = result.stdout.partition("\t")
        if name != f"{path}\n" or not re.fullmatch(r"[0-9]{1,20}", size):
            return None
        return int(size)
    except Refused as error:
        if error.reason not in ("check_timed_out", "cancelled", "evidence_too_large"):
            raise
        return None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def require_space(directory: Path, growth: int = 0, *, private_uid: int | None = None,
                  floor: int | None = None) -> int:
    """Check the actual directory, without falling back to a different filesystem."""
    try:
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or directory.resolve(strict=True) != directory:
            raise Refused("capacity_unavailable")
        if private_uid is not None and (info.st_uid != private_uid or info.st_mode & 0o077):
            raise Refused("capacity_unavailable")
        free = shutil.disk_usage(directory).free
        if type(free) is not int or not os.path.samestat(info, directory.lstat()):
            raise Refused("capacity_unavailable")
    except (OSError, RuntimeError):
        raise Refused("capacity_unavailable") from None
    if free - growth < (FREE_FLOOR if floor is None else floor):
        raise Refused("insufficient_free_space")
    return free


def creation_parent(path: Path) -> Path:
    """Find the filesystem for a new directory. Only genuinely absent parents may be skipped."""
    for parent in path.parents:
        try:
            parent.lstat()
            return parent
        except FileNotFoundError:
            continue
        except OSError:
            break
    raise Refused("capacity_unavailable")


def tmp_floor(path: Path = Path("/tmp"), *, mountinfo: Path = Path("/proc/self/mountinfo")) -> int:
    """Apply the runtime tmpfs floor when /tmp is RAM-backed tmpfs; keep 8 GiB on persistent disk."""
    try:
        target = path.resolve(strict=True)
        covering = []
        for line in mountinfo.read_bytes().splitlines():
            fields = line.split()
            if len(fields) < 10 or fields[-4] != b"-":
                continue
            mount = Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), os.fsdecode(fields[4])))
            if target.is_relative_to(mount):
                covering.append((len(mount.parts), fields[-3]))
        if covering and max(covering, key=lambda item: item[0])[1] == b"tmpfs":
            return RUNTIME_FLOOR
    except OSError:
        pass
    return FREE_FLOOR


def check_runtime_space(uid: int) -> int:
    # Even `podman unshare` can need rootless runtime state. ci_environment pins
    # TMPDIR=/var/tmp so bulk temporary writes use persistent storage.
    runtime_free = require_space(runtime_directory(uid), private_uid=uid, floor=RUNTIME_FLOOR)
    require_space(Path("/tmp"), floor=tmp_floor(Path("/tmp")))
    require_space(Path("/var/tmp"))
    return runtime_free


def final_runtime_free(uid: int) -> int | None:
    if _STOP.is_set():
        return None
    try:
        return require_space(runtime_directory(uid), private_uid=uid, floor=RUNTIME_FLOOR)
    except Refused as error:
        if error.reason not in ("insufficient_free_space", "capacity_unavailable"):
            raise
        return None


def measure_home(home: Path, *, run: Callable[..., Outcome]) -> int | None:
    """Check all local floors on both sides of the rootless storage walk."""
    if _STOP.is_set():
        return None
    check_runtime_space(os.getuid())
    require_space(home)
    used = directory_bytes(home, run=run)
    require_space(home)
    check_runtime_space(os.getuid())
    return used


def check_home_capacity(home: Path, *, run: Callable[..., Outcome], growth: int) -> None:
    """Account for both writers. Images, caches and filesystem overhead still need qualification."""
    used = measure_home(home, run=run)
    if _STOP.is_set():
        raise Refused("cancelled")
    if used is None:
        raise Refused("capacity_unavailable")
    if used + growth + OWNER_PEAK > CI_BUDGET_BYTES:
        raise Refused("ci_storage_exceeded")
    # The owner's scratch is already on disk. Its return files are still to come.
    require_space(home, growth + OWNER_RETURN)


def final_home_bytes(home: Path, *, run: Callable[..., Outcome]) -> int | None:
    """Keep the completed result and cancellation if capacity becomes unavailable."""
    try:
        return measure_home(home, run=run)
    except Refused as error:
        if error.reason not in ("insufficient_free_space", "capacity_unavailable"):
            raise
        return None


def confirm_group_exit(process: subprocess.Popen) -> None:
    """Reap the leader and verify group disappearance, even after a normal exit and pipe EOF."""
    deadline = time.monotonic() + SETTLE_SECONDS
    try:
        process.wait(timeout=SETTLE_SECONDS)
    except (OSError, subprocess.SubprocessError):
        raise Refused("cancellation_unsettled") from None
    while True:
        try:
            # The leader has been reaped. Never send a signal to this number again.
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return
        except OSError:
            raise Refused("cancellation_unsettled") from None
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise Refused("cancellation_unsettled")
        time.sleep(min(0.2, remaining))


def signal_group(process: subprocess.Popen, number: int) -> None:
    """Verify that the unreaped group leader is still our child before each signal."""
    try:
        os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except OSError:
        raise Refused("cancellation_unsettled") from None
    try:
        os.killpg(process.pid, number)
    except ProcessLookupError:
        return
    except OSError:
        raise Refused("cancellation_unsettled") from None


def terminate_group(process: subprocess.Popen, drain: Callable[[float], None] | None = None) -> None:
    """Keep the group ID pinned by the unreaped child through the last possible signal."""
    if process.returncode is None:
        signal_group(process, signal.SIGTERM)
        until = time.monotonic() + GRACE_SECONDS
        try:
            if drain is not None:
                drain(until)
        finally:
            # Reaping the leader early could release its PID while a helper ignores TERM.
            time.sleep(max(0, until - time.monotonic()))
            signal_group(process, signal.SIGKILL)
            confirm_group_exit(process)
        return
    confirm_group_exit(process)


def capture_output(process: subprocess.Popen, timeout: int, cancel: Callable[[], bool]) -> Outcome:
    """Drain both pipes within a single byte budget and one deadline, including child exit."""
    deadline = time.monotonic() + timeout

    def next_wait() -> float:
        nonlocal deadline
        if process.returncode is None and cancel():
            terminate_group(process, drain if pipes.get_map() else None)
            deadline = time.monotonic() + SETTLE_SECONDS
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(process.args, timeout)
        # A stop may arrive inside Popen, during a restarted select or after both pipes close.
        return min(remaining, 0.2)

    def read_ready(interval: float) -> None:
        for key, _ in pipes.select(interval):
            space = MAX_LOG - len(stdout) - len(stderr)
            chunk = os.read(key.fd, min(65536, space + 1))
            if len(chunk) > space:
                raise Refused("evidence_too_large")
            if chunk:
                key.data.extend(chunk)
            else:
                pipes.unregister(key.fd)

    def drain(until: float) -> None:
        # A cooperative child can write more than one pipe buffer from its TERM handler.
        while pipes.get_map() and (remaining := until - time.monotonic()) > 0:
            read_ready(remaining)

    assert process.stdout is not None and process.stderr is not None
    stdout, stderr = bytearray(), bytearray()
    with selectors.DefaultSelector() as pipes:
        pipes.register(process.stdout, selectors.EVENT_READ, stdout)
        pipes.register(process.stderr, selectors.EVENT_READ, stderr)
        while pipes.get_map():
            interval = next_wait()
            if pipes.get_map():
                read_ready(interval)
        while True:
            interval = next_wait()
            try:
                code = process.wait(timeout=interval)
                break
            except subprocess.TimeoutExpired:
                continue
    return Outcome(code, stdout.decode(), stderr.decode())


def spawn(command: list[str], *, env, timeout: int, cwd: Path | None = None,
          cancel: Callable[[], bool] = _STOP.is_set) -> Outcome:
    """Run one child in its own process group so an explicit stop can settle exactly that run."""
    global _ACTIVE
    if cancel():
        raise Refused("cancelled")
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise Refused("cancellation_unsettled")
    try:
        process = subprocess.Popen(command, cwd=None if cwd is None else str(cwd), env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        # Without a handle the inventory caller cannot distinguish a lost child from a failed launch.
        raise Refused("cancellation_unsettled") from None
    _ACTIVE = process
    try:
        outcome = capture_output(process, timeout, cancel)
    except subprocess.TimeoutExpired:
        terminate_group(process)
        raise Refused("check_timed_out") from None
    except (Refused, OSError, ValueError, subprocess.SubprocessError) as error:
        if not isinstance(error, Refused) or error.reason != "cancellation_unsettled":
            terminate_group(process)
        raise
    else:
        confirm_group_exit(process)
        return outcome
    finally:
        _ACTIVE = None
        # A close error must not turn uncertain termination into an ordinary failed inventory.
        close_failed = False
        for pipe in (process.stdout, process.stderr):
            if pipe is not None:
                try:
                    pipe.close()
                except OSError:
                    close_failed = True
        if close_failed:
            raise Refused("cancellation_unsettled")


def request_stop(number, _frame=None) -> None:
    """The capture loop owns all group signals, including stops requested during launch."""
    if number not in SIGNAL_NAMES:
        return
    _STOP_REASON.append(SIGNAL_NAMES[number])
    _STOP.set()


def entry_exists(path: Path) -> bool:
    """A dangling link is present. Only ENOENT establishes absence."""
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def remove_open_workspace(path: Path, parent: int, fd: int) -> None:
    """Remove children relative to the verified directory, never through a replacement path."""
    def require_original() -> None:
        if (not os.path.samestat(os.fstat(parent), path.parent.lstat())
                or not os.path.samestat(os.fstat(fd), path.lstat()) or entry_exists(path / ".keep")):
            raise OSError

    names = os.listdir(fd)
    if ".keep" in names or not shutil.rmtree.avoids_symlink_attacks:
        raise OSError
    for name in names:
        require_original()
        if stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
            shutil.rmtree(name, dir_fd=fd)
        else:
            os.unlink(name, dir_fd=fd)
    require_original()
    # Refuse a late addition, including a retention marker, instead of sweeping it.
    os.rmdir(path.name, dir_fd=parent)


def remove_workspace(path: Path, expected: os.stat_result) -> None:
    """Verify removal of the original directory, including when its name disappears."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as files:
        parent = os.open(path.parent, flags)
        files.callback(os.close, parent)
        fd = os.open(path.name, flags, dir_fd=parent)
        files.callback(os.close, fd)
        info = os.fstat(fd)
        if (not os.path.samestat(info, expected) or info.st_uid != os.getuid() or info.st_mode & 0o022
                or path.resolve(strict=True) != path or entry_exists(path / ".keep")):
            raise OSError
        remove_open_workspace(path, parent, fd)
        if os.fstat(fd).st_nlink or entry_exists(path):
            raise OSError


def sweep_orphans(runs: Path, *, current: str) -> list[str]:
    """Under admission, report only confirmed removals of unmarked executor stages."""
    swept = []
    try:
        for directory in sorted(runs.iterdir()):
            if directory.name == current or not STAGE_ID.fullmatch(directory.name):
                continue
            info = directory.lstat()
            if not stat.S_ISDIR(info.st_mode) or entry_exists(directory / ".keep"):
                continue
            remove_workspace(directory, info)
            swept.append(directory.name)
    except (OSError, RuntimeError):
        raise Refused("admission_unavailable", "cleanup_unsettled: orphan") from None
    return swept


def listed_check(listing: str, check: str) -> str:
    """The name the CLI lists for a check, to run exactly that.

    `check --list` prints `Name  Description` rows, and in a workspace the
    name is the module-qualified path, `dotfiles-ci:shard-0`. A bare name is
    accepted where a single-module listing shows one; anything else, including
    a check that only a description mentions, is not a discovery.
    """
    rows = re.findall(rf"(?m)^([A-Za-z0-9_.-]+:)?{re.escape(check)}(?=\s)", listing)
    names = sorted({f"{module}{check}" for module in rows})
    if len(names) != 1:
        raise Refused("check_not_discovered", _tail(listing, 2000))
    return names[0]


def cache_counts(log: str) -> dict:
    """What the plain progress log says about reused steps (a count, not a claim).

    A step line reads `<number> : <tree> <name> CACHED|DONE|ERROR [duration]`, with color
    codes around the words. The first real run showed that the older `#<number> CACHED`
    form never appears; it is still counted where a CLI prints it.
    """
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", log)
    step = r"(?m)^(?:\d+\s*:\s.*\s|#\d+\s+){}(?=\s|$)"
    return {"cached_lines": len(re.findall(step.format("CACHED"), text)),
            "executed_lines": len(re.findall(step.format("DONE"), text)),
            "log_bytes": len(log.encode())}


def evidence_directory(export: Path, check: str) -> Path:
    """Where a check's exported evidence is written.

    The pinned CLI writes a directory's contents into --output and adds no directory of its
    own (engine census, 2026-12-17), so the artifact directory is named here: the layout the
    hosted workflow uploads and tests/ci_shard.py's verifier reads, plus the lane-isolation
    proof directory.
    """
    if re.fullmatch(r"shard-[0-7]", check):
        return export / "ci-results" / f"pytest-{LANE_PYTHON}-{WORKTRUNK}-{check.rsplit('-', 1)[1]}"
    if check in LANE_ISOLATION_CHECKS:
        return export / "ci-results" / check
    raise Refused("invalid_request")


def export_limits(check: str) -> dict[str, int]:
    """One inventory for CI growth, returned archive members and successful handoff."""
    limits = {"logs/list.log": MAX_LOG, "logs/check.log": MAX_LOG}
    if check.startswith("shard-"):
        limits["logs/export.log"] = MAX_LOG
        directory = evidence_directory(Path(), check)
        for name in ("manifest.json", "junit.xml"):
            limits[(directory / name).as_posix()] = MAX_RECEIPT
    elif check in LANE_ISOLATION_CHECKS:
        limits["logs/export.log"] = MAX_LOG
        directory = evidence_directory(Path(), check)
        limits[(directory / LANE_ISOLATION_PROOF_FILE).as_posix()] = MAX_RECEIPT
    return limits


def write_log(path: Path, text: str) -> None:
    """Retain a complete log or refuse it; character counts do not bound disk use."""
    data = text.encode()
    if len(data) > MAX_LOG:
        raise Refused("evidence_too_large")
    path.write_bytes(data)


def ci_run(options: dict, archive: bytes, *, probe=probe_engine, run=spawn,
           alive=holder_alive, user: str | None = None,
           home: Path | None = None) -> tuple[dict, bytes]:
    """One admitted run of one check: its result, and the evidence archive to hand back."""
    account = pwd.getpwuid(os.getuid())
    if (user or account.pw_name) != CI_USER:
        raise Refused("not_ci_user")
    home = home or Path(account.pw_dir)
    check = options["check"]
    if check not in CHECKS or not STAGE_ID.fullmatch(options["stage"]):
        raise Refused("invalid_request")
    runs = home / RUNS
    try:
        if runs.resolve() != runs:
            raise Refused("capacity_unavailable")
    except (OSError, RuntimeError):
        raise Refused("capacity_unavailable") from None
    stage_dir = runs / options["stage"]
    export_bytes = sum(export_limits(check).values())
    runtime_free_before = check_runtime_space(os.getuid())
    require_space(creation_parent(runs / "active.lock"))
    with Admission(runs / "active.lock", alive=alive, stage=options["stage"]):
        if entry_exists(stage_dir):
            raise Refused("stage_id_reused")
        # Small files can occupy more blocks than their packed representation.
        check_home_capacity(home, run=run, growth=MAX_STAGE + export_bytes)
        orphans = sweep_orphans(runs, current=options["stage"])
        stage_dir.mkdir(mode=0o700)
        stage_info = stage_dir.lstat()
        kept = stage_dir / ".keep"
        export_dir = stage_dir / "export"
        export_info = None
        if options.get("keep"):
            kept.touch(exist_ok=False)
        settled = None
        try:
            names = read_stage(archive, options["stage_sha256"], stage_dir / "stage")
            present = set(names)
            if (not {"dagger.json", "pyproject.toml", "uv.lock", ".dagger/lock",
                     "snapshot/snapshot.json", "snapshot/run.json"} <= present
                    or not any(name.startswith("source/") for name in names)
                    or not any(name.startswith("src/") for name in names)):
                raise Refused("stage_layout_invalid")
            run_record = json.loads((stage_dir / "stage/snapshot/run.json").read_bytes())
            # The second allocated-byte inventory already includes the stage.
            check_home_capacity(home, run=run, growth=export_bytes)
            engine = probe(home, run=run)
            environment = engine_environment(home)
            dagger = [str(home / CLI), "--lock=frozen", "--progress", "plain"]
            workspace = stage_dir / "stage"
            result = {"schema_version": 1, "status": "completed", "stage": options["stage"],
                      "check": check, "engine": engine, "stage_files": len(names), "run": run_record}
            with Sampler(Path(f"/sys/fs/cgroup/user.slice/user-{os.getuid()}.slice/memory.current")) as sampler:
                export_dir.mkdir(mode=0o700)
                export_info = export_dir.lstat()
                logs = export_dir / "logs"
                logs.mkdir()
                started = time.monotonic()
                listing = run([*dagger, "check", "--list"], cwd=workspace, env=environment, timeout=600)
                if listing.returncode:
                    raise Refused("check_not_discovered", _tail(listing.stdout + listing.stderr, 2000))
                write_log(logs / "list.log", listing.stdout + listing.stderr)
                # The CLI lists `dotfiles-ci:shard-0`; run exactly the name it listed.
                target = listed_check(listing.stdout, check)
                result["listed_check"] = target
                outcome = run([*dagger, "check", target], cwd=workspace, env=environment, timeout=CHECK_TIMEOUT)
                log = outcome.stdout + outcome.stderr
                write_log(logs / "check.log", log)
                if orphans:
                    result["swept_orphans"] = orphans
                result["check_log_tail"] = log[-8192:]
                result["check_result"] = {
                    "exit_code": outcome.returncode, "wall_seconds": round(time.monotonic() - started, 1),
                    **cache_counts(log),
                }
                if outcome.returncode == 0 and not _STOP.is_set() and re.fullmatch(r"shard-[0-7]", check):
                    export = run([*dagger, "call", "partition", "--shard", check.rsplit("-", 1)[1],
                                  "--output", str(evidence_directory(export_dir, check))],
                                 cwd=workspace, env=environment, timeout=CHECK_TIMEOUT)
                    write_log(logs / "export.log", export.stdout + export.stderr)
                    result["evidence"] = {
                        "exit_code": export.returncode,
                        "files": tree_files(export_dir) if export.returncode == 0 else [],
                    }
                elif outcome.returncode == 0 and not _STOP.is_set() and check in LANE_ISOLATION_CHECKS:
                    profile = "workstation" if check == "lane-isolation" else "hosted"
                    export = run([*dagger, "call", "lane-isolation-proof", "--profile", profile,
                                  "--output", str(evidence_directory(export_dir, check))],
                                 cwd=workspace, env=environment, timeout=CHECK_TIMEOUT)
                    write_log(logs / "export.log", export.stdout + export.stderr)
                    result["evidence"] = {
                        "exit_code": export.returncode,
                        "files": tree_files(export_dir) if export.returncode == 0 else [],
                    }
                # The inventory starts another child. Only run it after a settled check and export.
                result["resources"] = {
                    **sampler.report(),
                    "ci_home_bytes_after": final_home_bytes(home, run=run),
                    "runtime_free_bytes_before": runtime_free_before,
                    "runtime_free_bytes_after": final_runtime_free(os.getuid()),
                }
            evidence = evidence_archive(export_dir)
            result["evidence_sha256"] = digest_bytes(evidence)
            # A stop can also arrive during export or the final storage walk.
            result["cancelled"] = _STOP_REASON[-1] if _STOP_REASON else None
            settled = result["cancelled"] or f"exit {outcome.returncode}"
            return result, evidence
        except Refused as error:
            if error.reason in SETTLED_CI_REFUSALS:
                settled = error.reason
            raise
        finally:
            # Never remove a workspace a child may still be using.
            if settled is not None:
                try:
                    if not options.get("keep"):
                        remove_workspace(stage_dir, stage_info)
                    else:
                        if not os.path.samestat(stage_info, stage_dir.lstat()) or not stat.S_ISREG(kept.lstat().st_mode):
                            raise OSError
                        if export_info is not None:
                            remove_workspace(export_dir, export_info)
                        elif entry_exists(export_dir):
                            raise OSError
                except (OSError, RuntimeError):
                    raise Refused("admission_unavailable", f"cleanup_unsettled: {settled}") from None


def evidence_archive(evidence: Path) -> bytes:
    if not evidence.is_dir():
        return b""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name in tree_files(evidence):
            info = tar.gettarinfo(str(evidence / name), arcname=name)
            info.uid, info.gid, info.uname, info.gname = os.getuid(), os.getgid(), "", ""
            archive_offset(tar.offset, info, MAX_OUTPUT, "evidence_too_large")
            with open(evidence / name, "rb") as stream:
                tar.addfile(info, stream)
    data = buffer.getvalue()
    if len(data) > MAX_OUTPUT:
        raise Refused("evidence_too_large")
    return data


# ---- Owner side ----


def snapshot_environment() -> dict[str, str]:
    """Use the same local Git objects for selection, pricing and export."""
    return {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "file"}


def checkout_git(checkout: Path, *arguments: str, run, reason: str = "checkout_unreadable") -> str:
    try:
        result = run(["git", *arguments], cwd=checkout, capture_output=True, text=True, timeout=120,
                     env=snapshot_environment())
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise Refused(reason) from None
    if result.returncode or result.stderr:
        raise Refused(reason)
    return result.stdout.strip()


def resolve_object(checkout: Path, revision: str, kind: str, *, run) -> str:
    if not revision:
        raise Refused("commit_unresolved")
    oid = checkout_git(checkout, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{{kind}}}",
                       run=run, reason="commit_unresolved")
    if not re.fullmatch(r"[0-9a-f]{40}", oid):
        raise Refused("commit_unresolved")
    return oid


def owner_checkout(checkout: Path, commit: str, *, run=subprocess.run) -> tuple[str, str]:
    """The checkout must be exactly the requested commit, clean, with a GitHub origin."""
    if checkout_git(checkout, "rev-parse", "--show-toplevel", run=run) != str(checkout):
        raise Refused("checkout_unreadable")
    head = resolve_object(checkout, commit, "commit", run=run)
    if checkout_git(checkout, "rev-parse", "HEAD", run=run) != head:
        raise Refused("checkout_head_differs")
    if checkout_git(checkout, "status", "--porcelain=v1", "--untracked-files=normal", run=run):
        raise Refused("checkout_not_clean")
    return head, repository_slug(checkout_git(checkout, "remote", "get-url", "origin", run=run))


class SnapshotBlob(NamedTuple):
    mode: str
    size: int
    oid: str


class SnapshotPlan(NamedTuple):
    identity: dict
    blobs: dict[str, SnapshotBlob]
    manifest_size: int


def staged_blobs(blobs: dict[str, SnapshotBlob]) -> dict[str, SnapshotBlob]:
    """The source and the second copy of the module must come from the same Git objects."""
    files = {"source/" + name: blob for name, blob in blobs.items()}
    for name, blob in blobs.items():
        if name.startswith(MODULE_DIRECTORY + "/"):
            relative = name.removeprefix(MODULE_DIRECTORY + "/")
            if relative not in MODULE_FILES and not relative.startswith("src/"):
                raise Refused("module_files_differ_from_commit")
            files[relative] = blob
    return files


def snapshot_budget(checkout: Path, head: str, repository: str, destination: Path, args, *, run) -> SnapshotPlan:
    """Check disk demand by committed path before the shard helper exports any blob."""
    def git(*arguments: str) -> bytes:
        try:
            result = run(["git", *arguments], cwd=checkout, capture_output=True, timeout=120,
                         env=snapshot_environment())
        except (OSError, subprocess.SubprocessError):
            raise Refused("capacity_unavailable") from None
        if result.returncode or result.stderr or not result.stdout:
            raise Refused("capacity_unavailable")
        return result.stdout

    # Match the shard helper's v1 limits on parents, paths, inventory and individual blobs.
    lineage = git("rev-list", "--parents", "-n", "1", head).split()
    if (not 1 <= len(lineage) <= 65 or lineage[0] != head.encode()
            or any(not re.fullmatch(rb"[0-9a-f]{40}", oid) for oid in lineage)):
        raise Refused("capacity_unavailable")
    records = git("ls-tree", "-rlz", "--full-tree", head).split(b"\0")
    if records.pop() or not 0 < len(records) <= 20_000:
        raise Refused("capacity_unavailable")
    paths: list[str] = []
    entries = []
    blobs = {}
    # Price the manifest before export. Retain the actual Git identities for verification.
    digest = "0" * 64
    for record in records:
        meta, _, raw = record.partition(b"\t")
        match = re.fullmatch(rb"(100644|100755) blob ([0-9a-f]{40}) +([0-9]{1,20})", meta)
        if match is None or not raw:
            raise Refused("capacity_unavailable")
        try:
            name = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise Refused("capacity_unavailable") from None
        if len(name) > 4096 or any(ord(c) < 32 for c in name):
            raise Refused("unsafe_stage_path")
        size = int(match[3])
        if size > MAX_RECEIPT:
            raise Refused("stage_too_large")
        paths.append(name)
        blobs[name] = SnapshotBlob(match[1].decode(), size, match[2].decode())
        entries.append({"path": name, "mode": blobs[name].mode, "size": size, "sha256": digest})
    checked_members(paths)
    files = {name: blob.size for name, blob in staged_blobs(blobs).items()}
    identity = {
        "schema_version": 1, "repository": repository, "commit": head,
        "tree": resolve_object(checkout, head, "tree", run=run),
        "parents": [oid.decode() for oid in lineage[1:]], "base": args.base,
        "base_tree": resolve_object(checkout, args.base, "tree", run=run) if args.base else None,
    }
    manifest_size = len(canonical({**identity, "files": entries}))
    if manifest_size > MAX_RECEIPT:
        raise Refused("stage_too_large")
    files["snapshot/snapshot.json"] = manifest_size
    files["snapshot/run.json"] = len(canonical({
        "run_id": args.run_id, "attempt": args.attempt, "snapshot_sha256": digest,
    }))
    check_expansion(files, destination, MAX_STAGE)
    offset = 0
    for name, size in files.items():
        info = stage_header(name, size, False)
        offset = archive_offset(offset, info, MAX_STAGE, "stage_too_large")
    return SnapshotPlan(identity, blobs, manifest_size)


def read_input(path: Path, size: int, mode: str, reason: str) -> bytes:
    """Read no more than the approved size plus one byte to detect growth."""
    with stage_input(path, reason) as (stream, info):
        if (not 0 <= size <= MAX_RECEIPT or info.st_size != size
                or bool(info.st_mode & 0o111) != (mode == "100755")):
            raise Refused(reason)
        data = stream.read(size + 1)
    if len(data) != size:
        raise Refused(reason)
    return data


def checked_blob(path: Path, expected: SnapshotBlob, reason: str) -> bytes:
    """Compare the file to the Git object priced for this path."""
    mode, size, oid = expected
    data = read_input(path, size, mode, reason)
    blob = git_blob_hash(size)
    blob.update(data)
    if blob.hexdigest() != oid:
        raise Refused(reason)
    return data


def git_blob_hash(size: int):
    # Git's SHA-1 repository format identifies blobs. The manifest and wire digests use SHA-256.
    return hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)


def verified_export(snapshot: Path, plan: SnapshotPlan, response: str) -> str:
    """Reconstruct the producer's exact manifest from the admitted tree and exported bytes."""
    source, manifest = snapshot / "source", snapshot / "snapshot.json"
    try:
        info = manifest.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_size != plan.manifest_size
                or not stat.S_ISDIR(source.lstat().st_mode) or tree_files(source) != list(plan.blobs)):
            raise Refused("snapshot_failed")
        entries = []
        for name, blob in plan.blobs.items():
            data = checked_blob(source / name, blob, "snapshot_failed")
            entries.append({"path": name, "mode": blob.mode, "size": len(data), "sha256": digest_bytes(data)})
        expected = canonical({**plan.identity, "files": entries})
        with stage_input(manifest, "snapshot_failed") as (stream, _):
            if stream.read(plan.manifest_size + 1) != expected:
                raise Refused("snapshot_failed")
        digest = digest_bytes(expected)
        report = json.loads(response, object_pairs_hook=unique_object)
        if (not isinstance(report, dict) or type(report.get("files")) is not int
                or report != {"snapshot": str(manifest), "snapshot_sha256": digest, "files": len(entries),
                              **{k: plan.identity[k] for k in ("commit", "tree", "parents")}}):
            raise Refused("snapshot_failed")
        return digest
    except (OSError, ValueError, RecursionError):
        raise Refused("snapshot_failed") from None


def scratch_bytes(output: Path) -> int:
    """Charge the newly created private output, including directories and the staged tar."""
    try:
        total = output.lstat().st_blocks * 512
        pending = [output]
        while pending:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(Path(entry.path))
                    elif not stat.S_ISREG(info.st_mode):
                        raise Refused("capacity_unavailable")
                    total += info.st_blocks * 512
        return total
    except OSError:
        raise Refused("capacity_unavailable") from None


class StopRequest:
    """The owner's side of an explicit stop: forward it, then stay to record the CI side's answer.

    The CI side settles the run's own processes and answers with its record. Without this a stop
    request ended the owner first, with a KeyboardInterrupt, and the record was lost (found by
    simulation before the first live stop, 2026-12-17). A second request restores the signal's
    default: the person at the terminal insisted.
    """

    def __init__(self, cancel: Callable[[], bool] | None = None):
        self.cancel = cancel
        self.withdrawn = False
        self.reasons: list[str] = []
        self.number: int | None = None
        self.settle_by: float | None = None
        self.previous: dict[int, Callable[[int, FrameType | None], object] | int | None] = {}

    def install(self):
        for number in SIGNAL_NAMES:
            self.previous[number] = signal.signal(number, self)
        return self

    def restore(self):
        for number, handler in self.previous.items():
            signal.signal(number, handler)

    def stopped(self) -> bool:
        """A controller can stop this attempt. An unreadable decision cannot resume it."""
        if self.cancel is not None and not self.withdrawn and not self.reasons:
            try:
                self.withdrawn = self.cancel() is not False
            except Exception:
                self.withdrawn = True
        return self.withdrawn or bool(self.reasons)

    def require_active(self) -> None:
        if self.stopped():
            raise Refused("cancelled", self.reasons[0] if self.reasons else None)

    def __call__(self, number, _frame=None):
        if self.reasons:
            self.restore()
            os.kill(os.getpid(), number)
            return
        self.reasons.append(SIGNAL_NAMES[number])
        # A signal can arrive inside Popen. Forward from the reader once the handle exists.
        self.number = number

    def forward(self, process: subprocess.Popen) -> float:
        """Ask only this handoff to stop, once. The CI side owns its process groups."""
        if self.settle_by is None:
            self.settle_by = time.monotonic() + GRACE_SECONDS + SETTLE_SECONDS
            try:
                process.send_signal(self.number or signal.SIGTERM)
            except OSError:
                pass  # Only the terminal answer can establish completion.
        return self.settle_by


MAX_SUDO_STDERR = 4096
SETTLED_HANDOFF_REFUSALS = frozenset({"ci_credential_required", "ci_sudo_refused"})


def sudo_refusal(stderr_head: bytes, returncode: int) -> str | None:
    """Classify a refusal emitted by sudo itself before any CI-side child can start.

    Only exit 1 with bounded stderr whose every non-empty line is a sudo diagnostic
    matching sudo's own non-interactive credential or policy refusal contract counts
    as settled. Any child diagnostic or unknown exit stays unsettled.
    """
    if returncode != 1 or not stderr_head:
        return None
    try:
        text = stderr_head.decode("utf-8")
    except UnicodeDecodeError:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or any(not line.startswith("sudo:") for line in lines):
        return None
    lowered = "\n".join(lines).lower()
    if any(
        phrase in lowered
        for phrase in (
            "a password is required",
            "a terminal is required to read the password",
            "no tty present and no askpass program specified",
        )
    ):
        return "ci_credential_required"
    if any(
        phrase in lowered
        for phrase in (
            "is not allowed to execute",
            "sorry, you are not allowed to execute",
            "unknown user",
        )
    ):
        return "ci_sudo_refused"
    return None


def read_handoff(process: subprocess.Popen, request: StopRequest) -> tuple[bytes, bytes, int]:
    """Drain the JSON line, binary archive and diagnostics through one bounded wait."""
    deadline = time.monotonic() + CHECK_TIMEOUT

    def next_wait() -> float:
        now = time.monotonic()
        end = request.forward(process) if request.stopped() or now >= deadline else deadline
        if now >= end:
            raise TimeoutError  # Close the pipes and try to reap the proxy without extending the deadline.
        # select and wait can restart after a signal. Revisit queued stops even on silent pipes.
        return min(0.25, end - now)

    header, archive, stderr_head = io.BytesIO(), io.BytesIO(), bytearray()
    framed = False
    diagnostics = 0
    stdout, stderr = process.stdout, process.stderr
    assert stdout is not None and stderr is not None, "pipes were requested"
    try:
        with stdout, stderr, selectors.PollSelector() as pipes:
            pipes.register(stdout, selectors.EVENT_READ)
            pipes.register(stderr, selectors.EVENT_READ)
            while pipes.get_map():
                for key, _ in pipes.select(next_wait()):
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        pipes.unregister(key.fd)
                        continue
                    if key.fileobj is stderr:
                        # Bound diagnostics without copying private stderr into a refusal.
                        diagnostics += len(chunk)
                        if diagnostics > MAX_LOG:
                            raise ValueError
                        if len(stderr_head) < MAX_SUDO_STDERR:
                            stderr_head.extend(chunk[: MAX_SUDO_STDERR - len(stderr_head)])
                        continue
                    if not framed:
                        line, newline, chunk = chunk.partition(b"\n")
                        if header.tell() + len(line) + len(newline) > MAX_OUTPUT:
                            raise ValueError
                        header.write(line)
                        header.write(newline)
                        framed = bool(newline)
                    if archive.tell() + len(chunk) > MAX_OUTPUT:
                        raise ValueError
                    archive.write(chunk)
        while True:
            try:
                code = process.wait(timeout=next_wait())
                head_bytes, archive_bytes = header.getvalue(), archive.getvalue()
                if (
                    not head_bytes
                    and not archive_bytes
                    and diagnostics <= MAX_SUDO_STDERR
                    and not request.stopped()
                    and request.settle_by is None
                ):
                    reason = sudo_refusal(bytes(stderr_head), code)
                    if reason is not None:
                        raise Refused(reason)
                return head_bytes, archive_bytes, code
            except subprocess.TimeoutExpired:
                continue
    except Refused:
        raise
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        # Closing both readers frees a blocked writer. Reaping the proxy alone cannot
        # release the expensive slot when we lost part of the answer.
        end = request.forward(process)
        try:
            process.wait(timeout=max(0, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise Refused("cancellation_unsettled") from None
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            pass
        raise Refused("ci_phase_refused") from None


ADMISSION_TIMEOUT_SECONDS = 30
UNSETTLED_REFUSALS = ("cancellation_unsettled", "ci_phase_refused")


def admission_root() -> Path:
    """The host-wide admission directory the developer runner also uses."""
    return Path.home() / ".local/state/dotfiles-ai/continuous-validation/admission"


class _SharedAdmission:
    """One expensive slot from the runner's Budget owner before any staging or run starts."""

    def __init__(self, root: Path):
        self.root = root
        self.context = None
        self.owner = None
        self.handoff_pending = False
        self.scratch_pending = False
        self.export_pending = False

    def __enter__(self):
        import importlib.util
        path = Path(__file__).resolve().parents[1] / "continuous_validation/runner.py"
        spec = importlib.util.spec_from_file_location("dotfiles_admission_owner", path)
        if spec is None or spec.loader is None:
            raise Refused("admission_unavailable")
        self.owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.owner)
        try:
            self.context = self.owner.Budget(self.root).slot("expensive", timeout=ADMISSION_TIMEOUT_SECONDS)
            self.context.__enter__()
        except (self.owner.Deferred, self.owner.Interrupted, self.owner.ValidationError) as error:
            detail = (
                "admission_completion_unknown: a prior run completion is unknown; "
                "reconcile and release the admission slot before retrying"
                if isinstance(error, self.owner.ValidationError) and str(error) == "admission_completion_unknown"
                else None
            )
            raise Refused("executor_busy", detail) from None
        return self

    def __exit__(self, kind, value, traceback):
        if self.context is None or self.owner is None:
            raise Refused("admission_unavailable")
        if self.handoff_pending or self.scratch_pending or self.export_pending or isinstance(value, KeyboardInterrupt) or (
                isinstance(value, Refused) and value.reason in UNSETTLED_REFUSALS):
            # Keep the exact lease even if an unrelated exception hid the handoff failure.
            uncertain = self.owner.UncertainTermination("termination_unconfirmed")
            self.context.__exit__(type(uncertain), uncertain, traceback)
            return False
        return self.context.__exit__(kind, value, traceback)


def shared_admission():
    """The one admission owner: the developer runner's Budget, shared by both entry points."""
    return _SharedAdmission(admission_root())


@contextmanager
def owner_scratch(output: Path, admission: _SharedAdmission):
    """Charge the owner's staging area until its removal is confirmed, even before handoff."""
    scratch = Path(tempfile.mkdtemp(prefix=".stage-", dir=output))
    admission.scratch_pending = True
    admission.export_pending = False
    identity = scratch.lstat()
    try:
        yield scratch
    finally:
        # An exporter may still be writing here even after its leader exits.
        if not admission.export_pending:
            try:
                remove_workspace(scratch, identity)
            except (OSError, RuntimeError):
                raise Refused("admission_unavailable", "cleanup_unsettled: owner") from None
            admission.scratch_pending = False


def owner(args, *, run=subprocess.run, popen=subprocess.Popen, cancel: Callable[[], bool] | None = None) -> dict:
    args = argparse.Namespace(**vars(args))
    try:
        checkout = Path(args.checkout).resolve(strict=True)
    except (OSError, RuntimeError):
        raise Refused("checkout_unreadable") from None
    output = Path(args.output).absolute()
    if os.path.lexists(output) or output.resolve() != output:
        raise Refused("output_exists")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", args.run_id) or not re.fullmatch(r"[1-9][0-9]{0,5}", args.attempt):
        raise Refused("invalid_run_identity")
    head, repository = owner_checkout(checkout, args.commit, run=run)
    base = resolve_object(checkout, args.base, "commit", run=run) if args.base is not None else None
    try:
        ci_program = Path(__file__).read_text()
    except (OSError, UnicodeError):
        raise Refused("checkout_unreadable") from None
    with shared_admission() as admission, ExitStack() as handlers:
        request = StopRequest(cancel)
        handlers.callback(lambda: request.restore())
        request.install()
        request.require_active()
        # A queued request must not execute a replacement checkout, helper or base.
        current, origin = owner_checkout(checkout, args.commit, run=run)
        if current != head:
            raise Refused("checkout_head_differs")
        if origin != repository:
            raise Refused("checkout_origin_differs")
        if base is not None and resolve_object(checkout, args.base, "commit", run=run) != base:
            raise Refused("checkout_base_differs")
        args.base = base
        return _owner_admitted(args, checkout, output, head, repository, admission=admission,
                               ci_program=ci_program, run=run, popen=popen, request=request, handlers=handlers)


def complete_export(check: str, result: dict, root: Path, files: list[str]) -> bool:
    """Check transport completeness. The shard verifier still owns receipt and JUnit validation."""
    expected = export_limits(check)
    if set(files) != expected.keys():
        return False
    if check.startswith("shard-") or check in LANE_ISOLATION_CHECKS:
        evidence = result.get("evidence") or {}
        if evidence.get("exit_code") != 0 or evidence.get("files") != files:
            return False
    return all((0 if name.startswith("logs/") else 1) <= (root / name).stat().st_size <= limit
               for name, limit in expected.items())


def handoff_result(header: bytes, stage: str, check: str, run: dict, *,
                   stage_sha256: str, returncode: int, has_evidence: bool) -> dict:
    """Return a validated completion or refusal for this exact handoff."""
    try:
        result = json.loads(header, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise Refused("ci_phase_refused") from None
    if (not header.endswith(b"\n") or not isinstance(result, dict)
            or type(result.get("schema_version")) is not int or result["schema_version"] != 1
            or result.get("stage") != stage or result.get("check") != check):
        raise Refused("ci_phase_refused")
    if result.get("status") == "refused":
        # Refusals can precede unpacking run.json. Bind them to the staged archive instead.
        if (returncode != 1 or has_evidence or result.get("stage_sha256") != stage_sha256
                or set(result) != {"schema_version", "stage", "stage_sha256", "check", "status", "reason", "detail"}
                or not isinstance(result["reason"], str) or not re.fullmatch("[a-z_]{1,64}", result["reason"])
                or (result["detail"] is not None and not isinstance(result["detail"], str))):
            raise Refused("ci_phase_refused")
        return result
    if (result.get("status") != "completed" or result.get("run") != run
            or not isinstance(result.get("check_result"), dict)
            or type(result["check_result"].get("exit_code")) is not int):
        raise Refused("ci_phase_refused")
    return result


def export_snapshot(command: list[str], checkout: Path, admission: _SharedAdmission, request: StopRequest, run) -> str:
    """Charge the export until the entire process group has settled, including on timeout."""
    environment = snapshot_environment()
    request.require_active()
    managed = run is subprocess.run
    admission.export_pending = True
    try:
        if managed:
            exported = spawn(command, cwd=checkout, env=environment, timeout=1800, cancel=request.stopped)
        else:
            # A synchronous test producer has no group handle. Only a return proves it finished.
            exported = run(command, cwd=checkout, env=environment, timeout=1800, capture_output=True, text=True)
    except Refused as error:
        if managed and error.reason in ("cancelled", "check_timed_out", "evidence_too_large"):
            admission.export_pending = False
            if error.reason == "cancelled":
                request.require_active()
        raise
    except UnicodeError:
        # The bounded reader decodes only after exit and confirms the group before re-raising.
        admission.export_pending = not managed
        raise Refused("snapshot_failed") from None
    except (OSError, subprocess.SubprocessError):
        raise Refused("cancellation_unsettled") from None
    admission.export_pending = False
    request.require_active()
    if exported.returncode:
        raise Refused("snapshot_failed")
    return exported.stdout


def verify_handoff_stream(stream, expected: str, request: StopRequest, plan: SnapshotPlan, run: dict) -> None:
    """Verify exactly one canonical archive against the admitted tree and original attempt.

    A writer can change the stage between composition and packing. Take names, lengths and
    modes from the plan, never from an archive header. Hash the very bytes we compare;
    the receiver rechecks that wire digest before unpacking.
    """
    info = os.fstat(stream.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
        raise Refused("unsafe_stage_path")
    if info.st_size > MAX_STAGE:
        raise Refused("stage_too_large")
    digest = hashlib.sha256()
    mismatch = "stage_digest_mismatch"

    def consume(size: int) -> bytes:
        data = stream.read(size)
        if len(data) != size:
            raise Refused(mismatch)
        digest.update(data)
        return data

    files = staged_blobs(plan.blobs)
    record = canonical(run)
    metadata = {"snapshot/snapshot.json": (plan.manifest_size, run["snapshot_sha256"]),
                "snapshot/run.json": (len(record), digest_bytes(record))}
    offset = 0
    for name in sorted(files.keys() | metadata.keys()):
        blob = files.get(name)
        if blob is None:
            size, identity = metadata[name]
        else:
            size, identity = blob.size, blob.oid
        header = stage_header(name, size, blob is not None and blob.mode == "100755")
        encoded = header.tobuf(tarfile.GNU_FORMAT)
        if consume(len(encoded)) != encoded:
            raise Refused(mismatch)
        payload = hashlib.sha256() if blob is None else git_blob_hash(size)
        remaining = size
        while remaining:
            request.require_active()
            chunk = consume(min(remaining, 1 << 20))
            payload.update(chunk)
            remaining -= len(chunk)
        padded = rounded(size, tarfile.BLOCKSIZE)
        if payload.hexdigest() != identity or any(consume(padded - size)):
            raise Refused(mismatch)
        offset += len(encoded) + padded
    end = rounded(offset + 2 * tarfile.BLOCKSIZE, tarfile.RECORDSIZE)
    if info.st_size != end or any(consume(end - offset)) or stream.read(1) or digest.hexdigest() != expected:
        raise Refused(mismatch)
    stream.seek(0)


def _owner_admitted(args, checkout: Path, output: Path, head: str, repository: str, *,
                    admission: _SharedAdmission, ci_program: str, run, popen,
                    request: StopRequest, handlers: ExitStack) -> dict:
    request.require_active()
    # Admission may have queued us. Recheck the destination and claim it exclusively.
    try:
        if os.path.lexists(output) or output.resolve() != output:
            raise Refused("output_exists")
        account = pwd.getpwnam(CI_USER)
    except (KeyError, OSError, RuntimeError):
        raise Refused("capacity_unavailable") from None
    check_runtime_space(account.pw_uid)
    # Different mount or device IDs do not prove independent free space.
    # Charge simultaneous writes on both sides, without relying on cleanup.
    limits = export_limits(args.check)
    pending = OWNER_RETURN + MAX_STAGE + sum(limits.values())
    peak = OWNER_SCRATCH + pending
    home = Path(account.pw_dir)
    parent = creation_parent(output)
    require_space(home, peak, private_uid=account.pw_uid)
    require_space(parent, peak)
    plan = snapshot_budget(checkout, head, repository, parent, args, run=run)
    request.require_active()
    # These are the live checkout inputs used before the committed snapshot exists.
    if "tests/ci_shard.py" not in plan.blobs:
        raise Refused("snapshot_failed")
    for name in ("tests/ci_shard.py", "pyproject.toml", "uv.lock"):
        if name in plan.blobs:
            checked_blob(checkout / name, plan.blobs[name], "checkout_not_clean")
        elif os.path.lexists(checkout / name):
            raise Refused("checkout_not_clean")
    try:
        output.mkdir(mode=0o700, parents=True)
    except OSError:
        raise Refused("output_exists") from None
    require_space(output, peak, private_uid=os.getuid())
    with owner_scratch(output, admission) as scratch:
        snapshot = scratch / "snapshot"
        command = ["uv", "run", "--project", str(checkout), "--frozen", "--group", "test", "--python", LANE_PYTHON,
                   "python", str(checkout / "tests/ci_shard.py"), "snapshot", "--repository", repository,
                   "--commit", head, "--output", str(snapshot)]
        if args.base:
            command += ["--base", args.base]
        response = export_snapshot(command, checkout, admission, request, run)
        snapshot_sha256 = verified_export(snapshot, plan, response)
        run_record = {"run_id": args.run_id, "attempt": args.attempt, "snapshot_sha256": snapshot_sha256}
        request.require_active()
        composed = compose_stage(snapshot, scratch / "stage", args.run_id, args.attempt, snapshot_sha256)
        if scratch_bytes(output) > MAX_STAGE:
            raise Refused("stage_too_large")
        require_space(output, MAX_STAGE + pending, private_uid=os.getuid())
        archive = scratch / "stage.tar"
        request.require_active()
        digest = write_stage(scratch / "stage", archive)
        request.require_active()
        if scratch_bytes(output) > OWNER_SCRATCH:
            raise Refused("stage_too_large")
        require_space(output, pending, private_uid=os.getuid())
        require_space(home, pending, private_uid=account.pw_uid)
        check_runtime_space(account.pw_uid)
        stage = f"{int(time.time())}-{os.getpid()}"
        command = ["sudo", "-n", "-H", "-u", CI_USER, "--", SYSTEM_PYTHON, "-I", "-c", ci_program,
                   "--as-ci", "run", "--stage", stage, "--stage-sha256", digest, "--check", args.check]
        if args.keep:
            command.append("--keep")
        environment = {"PATH": SYSTEM_PATH, "HOME": str(Path.home()), "LANG": "C.UTF-8"}
        with open(archive, "rb", buffering=0,
                  opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
            verify_handoff_stream(stream, digest, request, plan, run_record)
            # Keep the original resolved base and reject a change of checkout during export.
            current, origin = owner_checkout(checkout, args.commit, run=run)
            if current != head:
                raise Refused("checkout_head_differs")
            if origin != repository:
                raise Refused("checkout_origin_differs")
            request.require_active()
            # A child may have started even if Popen never returned its handle.
            admission.handoff_pending = True
            process = popen(command, stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            cwd="/", env=environment)
            try:
                header, tail, returncode = read_handoff(process, request)
            except Refused as error:
                if error.reason in SETTLED_HANDOFF_REFUSALS:
                    admission.handoff_pending = False
                raise
            handlers.close()
        if not header.startswith(b"{"):
            raise Refused("ci_phase_refused")
        result = handoff_result(header, stage, args.check, run_record, stage_sha256=digest,
                                returncode=returncode, has_evidence=bool(tail))
        if result["status"] == "refused":
            admission.handoff_pending = result["reason"] not in SETTLED_CI_REFUSALS
            raise Refused(result["reason"], result["detail"])
        # Preserve the answer for this attempt, but a contradictory proxy exit cannot release its lease.
        admission.handoff_pending = returncode != 0
        # A stop can race the last wait, after the CI side has already serialized its result.
        if (request.stopped() or request.settle_by is not None) and not result.get("cancelled"):
            result["evidence_error"] = "incomplete_evidence" if request.reasons or request.withdrawn else "check_timed_out"
        evidence = output / "evidence"
        files = []
        if tail and digest_bytes(tail) == result.get("evidence_sha256"):
            try:
                require_space(output, OWNER_RETURN, private_uid=os.getuid())
                files = read_stage(tail, result["evidence_sha256"], evidence, limit=MAX_OUTPUT, limits=limits)
            except Refused as error:
                result["evidence_error"] = error.reason
            except (OSError, tarfile.TarError):
                result["evidence_error"] = "incomplete_evidence"
        if (returncode != 0 or (tail and not files)
                or (not result.get("cancelled") and result.get("check_result", {}).get("exit_code") == 0
                    and not complete_export(args.check, result, evidence, files))):
            result.setdefault("evidence_error", "incomplete_evidence")
    # Expose the result only after verified scratch removal. Preserve a recorded stop even if the export failed.
    result.update(composed=composed, checkout=str(checkout), commit=head)
    record = canonical(result)
    try:
        size = rounded(len(record), allocation_unit(output))
        if size > MAX_OUTPUT:
            raise Refused("evidence_too_large")
        require_space(output, size, private_uid=os.getuid())
        (output / "result.json").write_bytes(record)
    except Refused as error:
        result["evidence_error"] = error.reason
    except OSError:
        result["evidence_error"] = "capacity_unavailable"
    return result


def ci_main(argv: list[str]) -> int:
    """The CI side: its own small contract, reached only through the owner's sudo call.

    It reads the staged archive on standard input and answers with one JSON line,
    followed by the evidence archive when the run completed.
    """
    parser = argparse.ArgumentParser(prog="ci_executor_run.py --as-ci")
    parser.add_argument("mode", choices=("run",))
    parser.add_argument("--stage", required=True)
    parser.add_argument("--stage-sha256", required=True)
    parser.add_argument("--check", choices=CHECKS, required=True)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args(argv)
    for number in SIGNAL_NAMES:
        signal.signal(number, request_stop)
    data = sys.stdin.buffer.read(MAX_STAGE + 1)
    evidence = b""
    try:
        result, evidence = ci_run({"stage": args.stage, "stage_sha256": args.stage_sha256,
                                   "check": args.check, "keep": args.keep}, data)
    except Refused as error:
        result = {"schema_version": 1, "status": "refused", "reason": error.reason, "detail": error.detail,
                  "stage": args.stage, "stage_sha256": args.stage_sha256, "check": args.check}
    except Exception as error:  # a typed failure, never a traceback with private paths
        result = {"schema_version": 1, "status": "failed", "reason": type(error).__name__}
    sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")
    sys.stdout.flush()
    if result["status"] == "completed":
        sys.stdout.buffer.write(evidence)
        sys.stdout.buffer.flush()
        return 0
    return 1


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] == "--as-ci":
        return ci_main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="store_true",
                        help="stage the checkout and run one check on the executor (the default and only action)")
    parser.add_argument("--checkout", default=".")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--base")
    parser.add_argument("--check", choices=CHECKS, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", default="1")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = owner(args)
    except Refused as error:
        print(json.dumps({"status": "refused", "reason": error.reason, "detail": error.detail}), file=sys.stderr)
        return 2
    sys.stderr.write(json.dumps(result, sort_keys=True) + "\n")
    used = result.get("resources", {}).get("ci_home_bytes_after")
    passed = (not result.get("cancelled") and not result.get("evidence_error")
              and result.get("check_result", {}).get("exit_code") == 0
              and type(used) is int and 0 <= used <= CI_BUDGET_BYTES - OWNER_PEAK)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
