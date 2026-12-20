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
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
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
CHECKS = ("contracts", "shard-0", "shard-1", "shard-2", "shard-3", "aggregate", "full")
MAX_STAGE, MAX_OUTPUT, MAX_LOG = 512 * 2 ** 20, 256 * 2 ** 20, 64 * 2 ** 20
FREE_FLOOR = 8 * 2 ** 30          # the bootstrap contract's free-space floor
CHECK_TIMEOUT = 6 * 3600
SAMPLE_SECONDS = 2.0
# An explicit stop must settle the stopped run's own processes before admission is released.
GRACE_SECONDS, SETTLE_SECONDS = 20, 30
SIGNAL_NAMES = {signal.SIGTERM: "SIGTERM", signal.SIGINT: "SIGINT", signal.SIGHUP: "SIGHUP"}
_ACTIVE: subprocess.Popen | None = None
_STOP = threading.Event()
_STOP_REASON: list[str] = []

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


def write_stage(stage: Path, archive: Path) -> str:
    """Pack the staged workspace deterministically and return the archive digest."""
    with tarfile.open(archive, "w", format=tarfile.GNU_FORMAT) as tar:
        for name in tree_files(stage):
            info = tar.gettarinfo(str(stage / name), arcname=name)
            info.uid = info.gid = info.mtime = 0
            info.uname = info.gname = ""
            info.mode = 0o755 if info.mode & 0o111 else 0o644
            with open(stage / name, "rb") as stream:
                tar.addfile(info, stream)
    return digest_bytes(archive.read_bytes())


def read_stage(data: bytes, expected_sha256: str, destination: Path, *, limit: int = MAX_STAGE) -> list[str]:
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
        names = checked_members([member.name for member in members if not member.isdir()])
        for member in members:
            if not (member.isfile() or member.isdir()) or member.size > MAX_STAGE:
                raise Refused("unsafe_stage_member")
        for member in members:
            target = destination / member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            stream = tar.extractfile(member)
            if stream is None:
                raise Refused("unsafe_stage_member")
            with open(target, "xb") as output:
                shutil.copyfileobj(stream, output, MAX_STAGE + 1)
            target.chmod(0o755 if member.mode & 0o111 else 0o644)
    return names


def compose_stage(snapshot: Path, stage: Path, run_id: str, attempt: str, snapshot_sha256: str) -> dict:
    """Assemble the module root from one committed tree and bind the run record to it."""
    source = snapshot / "source"
    manifest = json.loads((snapshot / "snapshot.json").read_bytes())
    entries = {entry["path"]: entry for entry in manifest["files"]}
    if any(not (source / MODULE_DIRECTORY / name).exists() for name in MODULE_FILES):
        raise Refused("module_missing_from_commit")
    stage.mkdir()
    copied = []
    for name in MODULE_FILES:
        origin = source / MODULE_DIRECTORY / name
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        if origin.is_dir():
            shutil.copytree(origin, stage / name, copy_function=shutil.copy2)
            copied.extend(f"{name}/{path}" for path in tree_files(origin))
        else:
            shutil.copy2(origin, stage / name)
            copied.append(name)
    # The module root holds exactly the committed module files, byte for byte.
    committed = sorted(path.removeprefix(MODULE_DIRECTORY + "/") for path in entries
                       if path.startswith(MODULE_DIRECTORY + "/"))
    if sorted(copied) != committed:
        raise Refused("module_files_differ_from_commit")
    for name in copied:
        if digest_bytes((stage / name).read_bytes()) != entries[f"{MODULE_DIRECTORY}/{name}"]["sha256"]:
            raise Refused("module_files_differ_from_commit")
    os.rename(source, stage / "source")
    (stage / "snapshot").mkdir()
    os.rename(snapshot / "snapshot.json", stage / "snapshot" / "snapshot.json")
    (stage / "snapshot" / "run.json").write_bytes(
        canonical({"run_id": run_id, "attempt": attempt, "snapshot_sha256": snapshot_sha256}))
    return {"files": len(tree_files(stage)), "snapshot_sha256": snapshot_sha256,
            "commit": manifest["commit"], "repository": manifest["repository"]}


class Admission:
    """One run at a time on this executor; a dead holder's lock is reclaimed."""

    def __init__(self, path: Path, *, alive=os.path.exists):
        self.path, self.alive, self.held = path, alive, False

    def __enter__(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        for _ in range(2):
            try:
                descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                with os.fdopen(descriptor, "w") as stream:
                    stream.write(f"{os.getpid()} {time.time():.0f}\n")
                self.held = True
                return self
            except FileExistsError:
                # A live holder keeps the executor, whoever it is; an unreadable
                # lock or one left by a dead process is reclaimed.
                try:
                    pid = int(self.path.read_text().split()[0])
                except (OSError, ValueError, IndexError):
                    pid = None
                if pid is not None and self.alive(f"/proc/{pid}"):
                    raise Refused("executor_busy") from None
                self.path.unlink(missing_ok=True)
        raise Refused("admission_unavailable")

    def __exit__(self, *_):
        if self.held:
            self.path.unlink(missing_ok=True)
            self.held = False


# ---- CI side ----


def ci_environment(home: Path) -> dict[str, str]:
    uid = os.getuid()
    return {
        "HOME": str(home), "PATH": SYSTEM_PATH, "LANG": "C.UTF-8",
        "XDG_RUNTIME_DIR": f"/run/user/{uid}",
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


def directory_bytes(path: Path) -> int | None:
    """Allocated bytes below a directory; `du` still prints its total when some entries are unreadable."""
    result = subprocess.run(["du", "-sb", str(path)], capture_output=True, text=True, timeout=300)
    try:
        return int(result.stdout.split()[0])
    except (ValueError, IndexError):
        return None


def terminate_group(process: subprocess.Popen) -> None:
    """Stop a run's whole process group and prove it is gone before returning."""
    for number, grace in ((signal.SIGTERM, GRACE_SECONDS), (signal.SIGKILL, SETTLE_SECONDS)):
        try:
            os.killpg(process.pid, number)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            continue
        break
    deadline = time.monotonic() + SETTLE_SECONDS
    while time.monotonic() < deadline:
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.2)
    raise Refused("cancellation_unsettled")


def spawn(command: list[str], *, env, timeout: int, cwd: Path | None = None) -> Outcome:
    """Run one child in its own process group so an explicit stop can settle exactly that run."""
    global _ACTIVE
    if _STOP.is_set():
        raise Refused("cancelled")
    process = subprocess.Popen(command, cwd=None if cwd is None else str(cwd), env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, start_new_session=True)
    _ACTIVE = process
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        if _STOP.is_set():
            terminate_group(process)
        return Outcome(process.returncode, stdout, stderr)
    except subprocess.TimeoutExpired:
        terminate_group(process)
        raise Refused("check_timed_out") from None
    finally:
        _ACTIVE = None


def request_stop(number, _frame=None) -> None:
    """Record an explicit stop and settle the run's child; the engine is never signalled."""
    if number not in SIGNAL_NAMES:
        return
    _STOP_REASON.append(SIGNAL_NAMES[number])
    _STOP.set()
    process = _ACTIVE
    if process is None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return

    def escalate():
        # A child that ignores the request is killed once the grace period passes.
        time.sleep(GRACE_SECONDS)
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    threading.Thread(target=escalate, daemon=True).start()


def sweep_orphans(runs: Path, *, current: str) -> list[str]:
    """Holding admission means no other run is active: remove stages left by killed runs."""
    swept = []
    for directory in sorted(runs.iterdir()) if runs.is_dir() else []:
        if not directory.is_dir() or directory.name == current or (directory / ".keep").exists():
            continue
        shutil.rmtree(directory, ignore_errors=True)
        swept.append(directory.name)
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
    """Where a partition's evidence is written.

    The pinned CLI writes a directory's contents into --output and adds no directory of its
    own (engine census, 2026-12-17), so the artifact directory is named here: the layout the
    hosted workflow uploads and tests/ci_shard.py's verifier reads.
    """
    if not re.fullmatch(r"shard-[0-3]", check):
        raise Refused("invalid_request")
    return export / "ci-results" / f"pytest-{LANE_PYTHON}-{WORKTRUNK}-{check.rsplit('-', 1)[1]}"


def ci_run(options: dict, archive: bytes, *, probe=probe_engine, run=spawn,
           alive=os.path.exists, user: str | None = None,
           home: Path | None = None) -> tuple[dict, bytes]:
    """One admitted run of one check: its result, and the evidence archive to hand back."""
    account = pwd.getpwuid(os.getuid())
    if (user or account.pw_name) != CI_USER:
        raise Refused("not_ci_user")
    home = home or Path(account.pw_dir)
    check = options["check"]
    if check not in CHECKS or not re.fullmatch(r"[0-9]{1,20}-[0-9]{1,10}", options["stage"]):
        raise Refused("invalid_request")
    stage_dir = home / RUNS / options["stage"]
    with Admission(home / RUNS / "active.lock", alive=alive):
        if stage_dir.exists():
            raise Refused("stage_id_reused")
        orphans = sweep_orphans(home / RUNS, current=options["stage"])
        if options.get("keep"):
            stage_dir.mkdir(parents=True)
            (stage_dir / ".keep").write_text("")
        names = read_stage(archive, options["stage_sha256"], stage_dir / "stage")
        try:
            present = set(names)
            if (not {"dagger.json", "pyproject.toml", "uv.lock", ".dagger/lock",
                     "snapshot/snapshot.json", "snapshot/run.json"} <= present
                    or not any(name.startswith("source/") for name in names)
                    or not any(name.startswith("src/") for name in names)):
                raise Refused("stage_layout_invalid")
            run_record = json.loads((stage_dir / "stage/snapshot/run.json").read_bytes())
            if shutil.disk_usage(home).free < FREE_FLOOR:
                raise Refused("insufficient_free_space")
            engine = probe(home, run=run)
            environment = engine_environment(home)
            dagger = [str(home / CLI), "--lock=frozen", "--progress", "plain"]
            workspace = stage_dir / "stage"
            result = {"schema_version": 1, "status": "completed", "stage": options["stage"],
                      "check": check, "engine": engine, "stage_files": len(names), "run": run_record}
            with Sampler(Path(f"/sys/fs/cgroup/user.slice/user-{os.getuid()}.slice/memory.current")) as sampler:
                logs = stage_dir / "export/logs"
                logs.mkdir(parents=True)
                started = time.monotonic()
                try:
                    listing = run([*dagger, "check", "--list"], cwd=workspace, env=environment, timeout=600)
                    if listing.returncode:
                        raise Refused("check_not_discovered", _tail(listing.stdout + listing.stderr, 2000))
                    (logs / "list.log").write_text(listing.stdout + listing.stderr)
                    # The CLI lists `dotfiles-ci:shard-0`; run exactly the name it listed.
                    target = listed_check(listing.stdout, check)
                    result["listed_check"] = target
                    outcome = run([*dagger, "check", target], cwd=workspace, env=environment, timeout=CHECK_TIMEOUT)
                    log = outcome.stdout + outcome.stderr
                    (logs / "check.log").write_text(log[-MAX_LOG:])
                    result["cancelled"] = _STOP_REASON[-1] if _STOP_REASON else None
                    if orphans:
                        result["swept_orphans"] = orphans
                    result["check_log_tail"] = log[-8192:]
                    result["check_result"] = {
                        "exit_code": outcome.returncode, "wall_seconds": round(time.monotonic() - started, 1),
                        **cache_counts(log),
                    }
                    if (outcome.returncode == 0 and not _STOP.is_set()
                            and re.fullmatch(r"shard-[0-3]", check)):
                        export = run([*dagger, "call", "partition", "--shard", check.rsplit("-", 1)[1],
                                      "--output", str(evidence_directory(stage_dir / "export", check))],
                                     cwd=workspace,
                                     env=environment, timeout=CHECK_TIMEOUT)
                        (logs / "export.log").write_text((export.stdout + export.stderr)[-MAX_LOG:])
                        result["evidence"] = {
                            "exit_code": export.returncode,
                            "files": tree_files(stage_dir / "export") if export.returncode == 0 else [],
                        }
                finally:
                    result["resources"] = {**sampler.report(), "ci_home_bytes_after": directory_bytes(home)}
            return result, evidence_archive(stage_dir / "export")
        finally:
            # Nothing of this run stays on the executor unless the owner asked to keep it;
            # a kept run keeps its stage for inspection, never its export or logs.
            if not options.get("keep"):
                shutil.rmtree(stage_dir, ignore_errors=True)
            else:
                shutil.rmtree(stage_dir / "export", ignore_errors=True)


def evidence_archive(evidence: Path) -> bytes:
    if not evidence.is_dir():
        return b""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name in tree_files(evidence):
            info = tar.gettarinfo(str(evidence / name), arcname=name)
            info.uid, info.gid, info.uname, info.gname = os.getuid(), os.getgid(), "", ""
            with open(evidence / name, "rb") as stream:
                tar.addfile(info, stream)
    data = buffer.getvalue()
    if len(data) > MAX_OUTPUT:
        raise Refused("evidence_too_large")
    return data


# ---- Owner side ----


def owner_checkout(checkout: Path, commit: str, *, run=subprocess.run) -> tuple[str, str]:
    """The checkout must be exactly the requested commit, clean, with a GitHub origin."""
    def git(*arguments: str) -> str:
        result = run(["git", *arguments], cwd=checkout, capture_output=True, text=True, timeout=120)
        if result.returncode:
            raise Refused("checkout_unreadable", _tail(result.stderr))
        return result.stdout.strip()

    try:
        head = git("rev-parse", "--verify", "--end-of-options", f"{commit}^{{commit}}")
        if not re.fullmatch(r"[0-9a-f]{40}", head):
            raise Refused("commit_unresolved")
        if git("rev-parse", "HEAD") != head:
            raise Refused("checkout_head_differs")
        if git("status", "--porcelain=v1", "--untracked-files=normal"):
            raise Refused("checkout_not_clean")
        repository = repository_slug(git("remote", "get-url", "origin"))
    except Refused:
        raise
    except (OSError, subprocess.SubprocessError) as error:
        raise Refused("checkout_unreadable") from error
    return head, repository


class StopRequest:
    """The owner's side of an explicit stop: forward it, then stay to record the CI side's answer.

    The CI side settles the run's own processes and answers with its record. Without this a stop
    request ended the owner first, with a KeyboardInterrupt, and the record was lost (found by
    simulation before the first live stop, 2026-12-17). A second request restores the signal's
    default: the person at the terminal insisted.
    """

    def __init__(self):
        self.reasons: list[str] = []
        self.process = None
        self.previous: dict[int, object] = {}

    def install(self):
        for number in SIGNAL_NAMES:
            self.previous[number] = signal.signal(number, self)
        return self

    def restore(self):
        for number, handler in self.previous.items():
            signal.signal(number, handler)

    def __call__(self, number, _frame=None):
        if self.reasons:
            self.restore()
            os.kill(os.getpid(), number)
            return
        self.reasons.append(SIGNAL_NAMES[number])
        forward = getattr(self.process, "send_signal", None)
        if forward is not None:
            try:
                forward(number)
            except OSError:
                pass  # the run has already ended; its answer is what is recorded


ADMISSION_TIMEOUT_SECONDS = 30


def admission_root() -> Path:
    """The host-wide admission directory the developer runner also uses."""
    return Path.home() / ".local/state/dotfiles-ai/continuous-validation/admission"


class _SharedAdmission:
    """One expensive slot from the runner's Budget owner before any staging or run starts."""

    def __init__(self, root: Path):
        self.root = root
        self.context = None
        self.owner = None

    def __enter__(self):
        import importlib.util
        path = Path(__file__).resolve().parents[1] / "continuous_validation/runner.py"
        spec = importlib.util.spec_from_file_location("dotfiles_admission_owner", path)
        self.owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.owner)
        try:
            self.context = self.owner.Budget(self.root).slot("expensive", timeout=ADMISSION_TIMEOUT_SECONDS)
            self.context.__enter__()
        except (self.owner.Deferred, self.owner.Interrupted, self.owner.ValidationError):
            raise Refused("executor_busy") from None
        return self

    def __exit__(self, kind, value, traceback):
        return self.context.__exit__(kind, value, traceback)


def shared_admission():
    """The one admission owner: the developer runner's Budget, shared by both entry points."""
    return _SharedAdmission(admission_root())


def owner(args, *, run=subprocess.run, popen=subprocess.Popen) -> dict:
    checkout = Path(args.checkout).resolve(strict=True)
    output = Path(args.output).absolute()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise Refused("output_exists")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", args.run_id) or not re.fullmatch(r"[1-9][0-9]{0,5}", args.attempt):
        raise Refused("invalid_run_identity")
    head, repository = owner_checkout(checkout, args.commit, run=run)
    with shared_admission():
        return _owner_admitted(args, checkout, output, head, repository, run=run, popen=popen)


def _owner_admitted(args, checkout: Path, output: Path, head: str, repository: str, *, run, popen) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-", dir=output) as scratch:
        scratch = Path(scratch)
        snapshot = scratch / "snapshot"
        command = ["uv", "run", "--project", str(checkout), "--frozen", "--group", "test", "--python", LANE_PYTHON,
                   "python", str(checkout / "tests/ci_shard.py"), "snapshot", "--repository", repository,
                   "--commit", head, "--output", str(snapshot)]
        if args.base:
            command += ["--base", args.base]
        exported = run(command, cwd=checkout, capture_output=True, text=True, timeout=1800)
        if exported.returncode:
            raise Refused("snapshot_failed", _tail(exported.stdout + exported.stderr, 1200))
        report = json.loads(exported.stdout)
        composed = compose_stage(snapshot, scratch / "stage", args.run_id, args.attempt, report["snapshot_sha256"])
        archive = scratch / "stage.tar"
        digest = write_stage(scratch / "stage", archive)
        stage = f"{int(time.time())}-{os.getpid()}"
        command = ["sudo", "-n", "-H", "-u", CI_USER, "--", SYSTEM_PYTHON, "-I", "-c", Path(__file__).read_text(),
                   "--as-ci", "run", "--stage", stage, "--stage-sha256", digest, "--check", args.check]
        if args.keep:
            command.append("--keep")
        environment = {"PATH": SYSTEM_PATH, "HOME": str(Path.home()), "LANG": "C.UTF-8"}
        errors: list[str] = []
        with open(archive, "rb") as stream:
            request = StopRequest().install()
            try:
                process = popen(command, stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd="/", env=environment)
                request.process = process
                stdout, stderr = process.stdout, process.stderr
                assert stdout is not None and stderr is not None, "pipes were requested"
                reader = threading.Thread(target=lambda: errors.append(stderr.read(MAX_LOG).decode(errors="replace")))
                reader.start()
                # The CI side answers with one JSON line and then, when it completed, an evidence archive.
                # An explicit stop reaches that side through the request above; its answer still comes.
                header = stdout.readline(MAX_OUTPUT)
                tail = stdout.read(MAX_OUTPUT + 1)
                process.wait()
                reader.join()
            finally:
                request.restore()
        if not header.startswith(b"{"):
            raise Refused("ci_phase_refused", _tail("".join(errors)))
        result = json.loads(header)
        if result.get("status") != "completed":
            raise Refused(result.get("reason", "ci_phase_failed"), result.get("detail"))
        if tail:
            read_stage(tail, digest_bytes(tail), output / "evidence")
        result.update(composed=composed, checkout=str(checkout), commit=head)
        (output / "result.json").write_bytes(canonical(result))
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
        result = {"schema_version": 1, "status": "refused", "reason": error.reason, "detail": error.detail}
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
    return 0 if result.get("check_result", {}).get("exit_code") == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
