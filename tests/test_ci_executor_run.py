"""The executor-run command proves its inputs, admits one run and leaves nothing behind.

No engine, sudo or CI user is involved: the CI side is driven through injected
probe, runner and home, exactly as the installer's own tests work.
"""

import hashlib
import importlib.util
import io
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "private_dot_config/dotfiles-ai/continuous_validation/ci_executor_run.py"
MODULE_FILES = {
    ".github/ci/dagger/dagger.json": '{"name": "dotfiles-ci"}\n',
    ".github/ci/dagger/pyproject.toml": '[project]\nname = "dotfiles-ci"\n',
    ".github/ci/dagger/uv.lock": "version = 1\n",
    ".github/ci/dagger/.dagger/lock": '[["version","1"]]\n',
    ".github/ci/dagger/src/dotfiles_ci/__init__.py": '"""Native checks."""\n',
    ".github/ci/dagger/src/dotfiles_ci/main.py": "MAIN = True\n",
    "tests/ci_shard.py": "# the real helper is not needed to compose a stage\n",
    "pyproject.toml": '[project]\nname = "fixture"\n',
    "dot_local/bin/executable_sample": "#!/bin/sh\nexit 0\n",
}


@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("ci_executor_run_under_test", SOURCE)
    assert spec is not None and spec.loader is not None, "Executor-run command must load"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def executor_floor(tool, monkeypatch, tmp_path):
    """Give the two sides a disposable runtime and synthetic free space."""
    import contextlib
    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    home = tmp_path / "account"
    home.mkdir(mode=0o700)
    account = SimpleNamespace(pw_uid=os.getuid(), pw_dir=str(home))
    monkeypatch.setattr(tool, "pwd", SimpleNamespace(getpwnam=lambda name: account, getpwuid=tool.pwd.getpwuid))
    monkeypatch.setattr(tool, "runtime_directory", lambda uid: runtime)
    monkeypatch.setattr(tool.shutil, "disk_usage", lambda path: SimpleNamespace(free=40 << 30))
    tool._STOP.clear()
    tool._STOP_REASON.clear()
    monkeypatch.setattr(tool, "shared_admission", lambda: contextlib.nullcontext(SimpleNamespace()))
    yield
    tool.FREE_FLOOR = 8 << 30
    tool.RUNTIME_FLOOR = 512 << 20
    tool._STOP.clear()
    tool._STOP_REASON.clear()


@pytest.fixture
def committed(tmp_path):
    repository = tmp_path / "repository"
    for name, content in MODULE_FILES.items():
        (repository / name).parent.mkdir(parents=True, exist_ok=True)
        (repository / name).write_text(content)
    (repository / "dot_local/bin/executable_sample").chmod(0o755)
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def git(*arguments):
        return subprocess.run(["git", *arguments], cwd=repository, env=environment, check=True,
                              capture_output=True, text=True, timeout=60).stdout.strip()

    git("init", "-b", "main")
    git("config", "user.name", "Synthetic CI")
    git("config", "user.email", "synthetic@example.invalid")
    git("config", "commit.gpgsign", "false")
    git("remote", "add", "origin", "https://github.com/example/project.git")
    git("add", ".")
    git("commit", "-m", "A committed module")
    return SimpleNamespace(path=repository, git=git, environment=environment, head=git("rev-parse", "HEAD"))


def snapshot_of(repository, output):
    """Export a fixture commit with the repository's real snapshot producer."""
    exported = subprocess.run([
        sys.executable, str(ROOT / "tests/ci_shard.py"), "snapshot",
        "--repository", "example/project", "--commit", "HEAD", "--output", str(output),
    ], cwd=repository, capture_output=True, text=True, timeout=60)
    assert exported.returncode == 0, exported.stdout + exported.stderr
    return json.loads(exported.stdout)


def stage_for(tool, tmp_path, committed, *, attempt="1", run_id="987654"):
    report = snapshot_of(committed.path, tmp_path / "snapshot")
    stage = tmp_path / "stage"
    composed = tool.compose_stage(tmp_path / "snapshot", stage, run_id, attempt, report["snapshot_sha256"])
    archive = tmp_path / "stage.tar"
    return stage, composed, archive, tool.write_stage(stage, archive)


# What the pinned CLI printed for this module on its first real load.
LISTING = ("Name  Description\n"
           "dotfiles-ci:aggregate  All partition receipts.\n"
           "dotfiles-ci:contracts  Publication and instruction contracts.\n"
           "dotfiles-ci:dependency-audit  Dependency audit.\n"
           "dotfiles-ci:full  Nightly checks.\n"
           "dotfiles-ci:full-hosted  Hosted nightly checks.\n"
           "dotfiles-ci:lane-isolation  Workstation lane isolation.\n"
           "dotfiles-ci:lane-isolation-hosted  Hosted lane isolation.\n"
           "dotfiles-ci:rhel-smoke  UBI 10 RHEL smoke.\n"
           "dotfiles-ci:shard-0  Partition 0.\n"
           "dotfiles-ci:shard-1  Partition 1.\n"
           "dotfiles-ci:shard-2  Partition 2.\n"
           "dotfiles-ci:shard-3  Partition 3.\n"
           "dotfiles-ci:shard-4  Partition 4.\n"
           "dotfiles-ci:shard-5  Partition 5.\n"
           "dotfiles-ci:shard-6  Partition 6.\n"
           "dotfiles-ci:shard-7  Partition 7.\n")


# Step lines as the pinned CLI prints them; the first real run showed that the older
# `#12 CACHED` form never appears, and the cache observation had counted nothing.
PROGRESS_LOG = ("1   : load module: dotfiles-ci DONE [1.0s]\n"
                "12  : \u2506 \u2506 ModuleSource.contextDirectory CACHED [0.0s]\n"
                "\x1b[95m85  : \x1b[0m\x1b[90;2m\u2506 \u2506 \x1b[0m\x1b[1mContainer.\x1b[0m\x1b[1mwithExec\x1b[0m"
                "\x1b[32m DONE\x1b[0m\x1b[90m [23.4s]\x1b[0m\n"
                "3   : \u2506 DotfilesCi.shard-0 ERROR [24.7s]\n")


def fake_runner(tool, *, check_exit=0, listing=LISTING, log=PROGRESS_LOG, storage=None):
    calls = []

    def run(command, **options):
        if command[:2] == ["podman", "unshare"]:
            if storage is not None:
                return storage(command, **options)
            return tool.Outcome(0, f"4096\t{options['env']['HOME']}\n", "")
        calls.append((list(command), options))
        if command[1:] == ["version"]:
            return SimpleNamespace(returncode=0, stdout="dagger v0.21.10 (image://registry.dagger.io/engine:v0.21.10) linux/arm64/v8\n", stderr="")
        if command[1:] == ["-I", "-c", tool.PROBE]:
            return SimpleNamespace(returncode=0, stdout="0.21.10 linux/arm64\n", stderr="")
        if "check" in command and "--list" in command:
            return SimpleNamespace(returncode=0, stdout=listing, stderr="")
        if "check" in command:
            return SimpleNamespace(returncode=check_exit, stdout=log, stderr="")
        if "call" in command:
            # The pinned CLI writes the directory's contents into --output and adds no directory
            # of its own (engine census, 2026-12-17).
            output = Path(command[command.index("--output") + 1])
            output.mkdir(parents=True)
            if "lane-isolation-proof" in command:
                profile = command[command.index("--profile") + 1]
                (output / "lane-isolation-proof.json").write_text(
                    json.dumps({"schema_version": 1, "profile": profile, "ok": True}, sort_keys=True) + "\n"
                )
            else:
                (output / "manifest.json").write_text('{"schema_version": 2}\n')
                (output / "junit.xml").write_text("<testsuites/>\n")
            return SimpleNamespace(returncode=0, stdout="Exported to ci-results\n", stderr="")
        raise AssertionError(f"unexpected command {command}")

    return run, calls


def probe_pinned(home, *, run):
    return {"cli": "0.21.10", "sdk": "0.21.10", "engine": "0.21.10", "platform": "linux/arm64"}


def options_for(tool, digest, check="shard-0", stage="1700000000-4242", **extra):
    return {"stage": stage, "stage_sha256": digest, "check": check, **extra}


def test_compose_stage_builds_the_module_root_from_one_commit(tool, tmp_path, committed):
    stage, composed, archive, digest = stage_for(tool, tmp_path, committed, attempt="7")
    assert json.loads((stage / "snapshot/run.json").read_bytes()) == {
        "run_id": "987654", "attempt": "7", "snapshot_sha256": composed["snapshot_sha256"]}
    assert composed["commit"] == committed.head and composed["repository"] == "example/project"
    for name in ("dagger.json", "pyproject.toml", "uv.lock", ".dagger/lock", "src/dotfiles_ci/main.py"):
        assert (stage / name).read_bytes() == (committed.path / ".github/ci/dagger" / name).read_bytes()
    assert (stage / "source/pyproject.toml").is_file() and (stage / "snapshot/snapshot.json").is_file()
    assert not (stage / "source/.git").exists() and not (tmp_path / "snapshot/source").exists()
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    assert tool.tree_files(stage)[0] == ".dagger/lock"


def test_compose_stage_refuses_module_bytes_that_differ_from_the_commit(tool, tmp_path, committed):
    report = snapshot_of(committed.path, tmp_path / "snapshot")
    (tmp_path / "snapshot/source/.github/ci/dagger/uv.lock").write_text("version = 2\n")
    with pytest.raises(tool.Refused, match="module_files_differ_from_commit"):
        tool.compose_stage(tmp_path / "snapshot", tmp_path / "stage", "987654", "1", report["snapshot_sha256"])


def test_compose_stage_refuses_a_commit_without_the_module(tool, tmp_path, committed):
    for name in list(MODULE_FILES):
        if name.startswith(".github/"):
            (committed.path / name).unlink()
    committed.git("add", "-A")
    committed.git("commit", "-m", "Remove the module")
    report = snapshot_of(committed.path, tmp_path / "snapshot")
    with pytest.raises(tool.Refused, match="module_missing_from_commit"):
        tool.compose_stage(tmp_path / "snapshot", tmp_path / "stage", "987654", "1", report["snapshot_sha256"])


def test_stage_archive_round_trip_preserves_files_and_modes(tool, tmp_path, committed):
    stage, _, archive, digest = stage_for(tool, tmp_path, committed)
    unpacked = tmp_path / "unpacked"
    names = tool.read_stage(archive.read_bytes(), digest, unpacked)
    assert names == tool.tree_files(unpacked) == tool.tree_files(stage)
    assert (unpacked / "source/dot_local/bin/executable_sample").stat().st_mode & 0o111
    assert not (unpacked / "source/pyproject.toml").stat().st_mode & 0o111


def test_stage_limit_includes_long_headers_and_record_padding_before_copy(tool, tmp_path, monkeypatch):
    stage = tmp_path / "stage"
    stage.mkdir()
    payload = stage / "short"
    payload.write_bytes(b"x" * (tarfile.RECORDSIZE - 3 * tarfile.BLOCKSIZE))
    monkeypatch.setattr(tool, "MAX_STAGE", tarfile.RECORDSIZE)
    archive = tmp_path / "fits.tar"
    assert tool.write_stage(stage, archive) == hashlib.sha256(archive.read_bytes()).hexdigest()
    assert archive.stat().st_size == tool.MAX_STAGE
    payload.rename(stage / ("long" * 30))
    monkeypatch.setattr(tarfile, "copyfileobj", lambda *a, **kw: pytest.fail("copied oversize data"))
    with pytest.raises(tool.Refused, match="^stage_too_large$"):
        tool.write_stage(stage, tmp_path / "oversized.tar")


def archive_with(members: list[tuple[str, bytes, Any]], *, repeat: bool = False) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name, data, kind in members + (members if repeat else []):
            info = tarfile.TarInfo(name)
            if kind == tarfile.SYMTYPE:
                info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
            elif kind == tarfile.LNKTYPE:
                info.type, info.linkname = tarfile.LNKTYPE, "dagger.json"
            else:
                info.type, info.size = tarfile.REGTYPE, len(data)
            tar.addfile(info, io.BytesIO(data) if info.isfile() else None)
    return buffer.getvalue()


def test_read_stage_refuses_unsafe_or_untrusted_archives(tool, tmp_path):
    good = [("dagger.json", b"{}", tarfile.REGTYPE), ("src/a.py", b"x = 1\n", tarfile.REGTYPE)]
    data = archive_with(good)
    tool.read_stage(data, hashlib.sha256(data).hexdigest(), tmp_path / "ok")
    assert (tmp_path / "ok/src/a.py").read_bytes() == b"x = 1\n"
    cases = {
        "unsafe_stage_path": [("/etc/passwd", b"", tarfile.REGTYPE), ("../escape", b"", tarfile.REGTYPE),
                              ("a/../b", b"", tarfile.REGTYPE), ("./here", b"", tarfile.REGTYPE)],
        "unsafe_stage_member": [("link", b"", tarfile.SYMTYPE), ("hard", b"", tarfile.LNKTYPE)],
    }
    for reason, members in cases.items():
        for index, member in enumerate(members):
            data = archive_with([member])
            with pytest.raises(tool.Refused, match=reason):
                tool.read_stage(data, hashlib.sha256(data).hexdigest(), tmp_path / reason / str(index))
    data = archive_with([("b", b"", tarfile.REGTYPE), ("a", b"", tarfile.REGTYPE)])
    with pytest.raises(tool.Refused, match="stage_inventory_not_ordered"):
        tool.read_stage(data, hashlib.sha256(data).hexdigest(), tmp_path / "unordered")
    duplicate = archive_with(good, repeat=True)
    with pytest.raises(tool.Refused, match="stage_inventory_not_ordered"):
        tool.read_stage(duplicate, hashlib.sha256(duplicate).hexdigest(), tmp_path / "duplicate")
    data = archive_with(good)
    with pytest.raises(tool.Refused, match="stage_digest_mismatch"):
        tool.read_stage(data, "0" * 64, tmp_path / "digest")
    with pytest.raises(tool.Refused, match="stage_digest_required"):
        tool.read_stage(data, None, tmp_path / "nodigest")
    with pytest.raises(tool.Refused, match="stage_too_large"):
        tool.read_stage(b"x" * 9, hashlib.sha256(b"x" * 9).hexdigest(), tmp_path / "large", limit=8)
    (tmp_path / "exists").mkdir()
    with pytest.raises(tool.Refused, match="stage_destination_exists"):
        tool.read_stage(data, hashlib.sha256(data).hexdigest(), tmp_path / "exists")
    assert not (tmp_path / "escape").exists() and not (tmp_path / "link").exists()


def test_admission_admits_one_run_and_reclaims_a_dead_holder(tool, tmp_path):
    lock = tmp_path / "runs/active.lock"
    with tool.Admission(lock, alive=lambda path: True) as first:
        assert first.held and lock.is_file()
        with pytest.raises(tool.Refused, match="executor_busy"):
            with tool.Admission(lock, alive=lambda path: True):
                pytest.fail("a second run was admitted")
    with tool.Admission(lock, alive=lambda path: True) as second:
        assert second.held
    assert not lock.exists()
    lock.write_text(f"{os.getpid()} 1700000000\n")
    with tool.Admission(lock, alive=lambda path: False) as reclaimed:
        assert reclaimed.held, "a lock left by a dead holder is reclaimed"
    assert not lock.exists()


@pytest.mark.parametrize("record", [b"", b"not-a-pid\n", b"123", b"123 1", b"0 1\n", b"123 1\nunknown\n",
                                    b"\xff\n", b"1" * 128])
def test_admission_preserves_unknown_ownership(tool, tmp_path, record):
    lock = tmp_path / "active.lock"
    lock.write_bytes(record)
    before = lock.stat()
    with pytest.raises(tool.Refused, match="^admission_unavailable$"):
        with tool.Admission(lock, alive=lambda path: False):
            pytest.fail("an incomplete owner record cannot establish a dead holder")
    assert os.path.samestat(before, lock.stat()) and lock.read_bytes() == record


def competing_executor(lock):
    """A separate process tries to reclaim even a PID its namespace can't see."""
    script = """
import runpy, sys
from pathlib import Path
tool = runpy.run_path(sys.argv[1])
try:
    with tool["Admission"](Path(sys.argv[2]), alive=lambda path: False):
        print("entered")
except tool["Refused"] as error:
    print(error.reason)
"""
    return subprocess.run([sys.executable, "-IB", "-c", script, str(SOURCE), str(lock)],
                          check=True, capture_output=True, text=True, timeout=10).stdout.strip()


def test_admission_excludes_contenders_before_pid_write_and_while_held(tool, tmp_path, monkeypatch):
    lock = tmp_path / "active.lock"
    real_open = os.open
    results = []

    def open_during_creation(name, flags, *args, **kwargs):
        fd = real_open(name, flags, *args, **kwargs)
        if flags & os.O_EXCL and Path(name).name == lock.name:
            assert lock.stat().st_size == 0
            results.append(competing_executor(lock))
        return fd

    with monkeypatch.context() as patch:
        patch.setattr(tool.os, "open", open_during_creation)
        with tool.Admission(lock):
            assert results == ["executor_busy"]
            assert competing_executor(lock) == "executor_busy"
            assert lock.read_text().split()[0] == str(os.getpid())
    assert not lock.exists() and competing_executor(lock) == "entered"


def test_admission_serializes_stale_recovery(tool, tmp_path):
    lock = tmp_path / "active.lock"
    lock.write_text("123 1700000000\n")
    observations = []

    def dead(path):
        assert path == "/proc/123"
        observations.append(competing_executor(lock))
        return False

    with tool.Admission(lock, alive=dead):
        assert observations == ["executor_busy"]
        assert lock.read_text().split()[0] == str(os.getpid())
    assert not lock.exists()


def test_admission_excludes_contenders_through_release(tool, tmp_path, monkeypatch):
    lock = tmp_path / "active.lock"
    real_unlink = os.unlink
    observed = []

    def unlink_then_contend(name, **kwargs):
        real_unlink(name, **kwargs)
        if Path(name).name == lock.name:
            observed.append(competing_executor(lock))

    with monkeypatch.context() as patch:
        patch.setattr(tool.os, "unlink", unlink_then_contend)
        with tool.Admission(lock):
            assert lock.is_file()
    assert observed == ["executor_busy"] and competing_executor(lock) == "entered"


def test_admission_preserves_a_live_legacy_holder(tool, tmp_path):
    lock = tmp_path / "active.lock"
    content = f"{os.getpid()} 1700000000\n"
    lock.write_text(content)
    with pytest.raises(tool.Refused, match="^executor_busy$"):
        with tool.Admission(lock):
            pytest.fail("the previous executor still owns its record")
    assert lock.read_text() == content


def test_admission_crash_during_work_cannot_be_reclaimed_by_pid(tool, tmp_path):
    """Simulate a controller exiting during its first child. Never invoke that child."""
    home = tmp_path / "home"
    script = """
import os, runpy, sys
from pathlib import Path
tool = runpy.run_path(sys.argv[1])
run = tool["ci_run"]
run.__globals__["check_runtime_space"] = lambda uid: None
run.__globals__["require_space"] = lambda *args, **kwargs: None
def crash(*args, **kwargs):
    os._exit(42)
run({"stage": "1700000000-123", "check": "contracts"}, b"", user=tool["CI_USER"],
    home=Path(sys.argv[2]), run=crash, probe=crash)
"""
    child = subprocess.run([sys.executable, "-IB", "-c", script, str(SOURCE), str(home)],
                           capture_output=True, timeout=10)
    assert child.returncode == 42 and not child.stderr
    lock = home / tool.RUNS / "active.lock"
    record = lock.read_bytes()
    assert competing_executor(lock) == "admission_unavailable"
    assert lock.read_bytes() == record and b"1700000000-123" in record


@pytest.mark.parametrize("when", ["reclaim", "release"])
@pytest.mark.parametrize("change", ["replace", "rewrite"])
def test_admission_never_removes_a_changed_holder(tool, tmp_path, when, change):
    lock = tmp_path / "active.lock"
    lock.write_text("123 1700000000\n")
    saved = []

    def change_holder():
        if change == "replace":
            replacement = tmp_path / "next"
            replacement.write_bytes(lock.read_bytes())  # same PID and timestamp, distinct file
            replacement.replace(lock)
        else:
            lock.write_text("999 1700000001\n")
        saved.append((lock.stat(), lock.read_bytes()))

    def dead(path):
        if when == "reclaim":
            change_holder()
        return False

    with pytest.raises(tool.Refused, match="^admission_unavailable$"):
        with tool.Admission(lock, alive=dead):
            assert when == "release"
            change_holder()
    (info, contents), = saved
    assert os.path.samestat(lock.stat(), info) and lock.read_bytes() == contents


@pytest.mark.parametrize("kind", ["link", "hardlink", "special", "writable", "unreadable"])
def test_admission_refuses_unsafe_or_unreadable_records(tool, tmp_path, monkeypatch, kind):
    lock = tmp_path / "active.lock"
    outside = tmp_path / "other"
    outside.write_text("123 1700000000\n")
    if kind == "link":
        lock.symlink_to(outside)
    elif kind == "hardlink":
        lock.hardlink_to(outside)
    elif kind == "special":
        lock.mkdir()
    else:
        lock.write_bytes(outside.read_bytes())
        if kind == "writable":
            lock.chmod(0o666)
        else:
            def denied(*args):
                raise PermissionError("private diagnostic")
            monkeypatch.setattr(tool.os, "pread", denied)
    before = lock.lstat()
    with pytest.raises(tool.Refused, match="^admission_unavailable$") as problem:
        with tool.Admission(lock, alive=lambda path: False):
            pytest.fail("an unsafe record was reclaimed")
    assert problem.value.detail is None
    assert os.path.samestat(before, lock.lstat()) and outside.read_text() == "123 1700000000\n"


def test_admission_exits_after_failed_probe_without_losing_the_holder(tool, tmp_path):
    lock = tmp_path / "active.lock"
    lock.write_text("123 1700000000\n")

    def unavailable(path):
        raise PermissionError("private diagnostic")

    with pytest.raises(tool.Refused, match="^admission_unavailable$"):
        with tool.Admission(lock, alive=unavailable):
            pytest.fail("the PID probe was inconclusive")
    assert lock.read_text() == "123 1700000000\n"
    with tool.Admission(lock, alive=lambda path: False):
        assert lock.read_text().split()[0] == str(os.getpid())


def test_admission_unsettled_stop_preserves_stage_and_prevents_sweep(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    options = options_for(tool, digest)
    runs = home / tool.RUNS
    marker = runs / "active.lock"
    stage = runs / options["stage"]
    delegate, _ = fake_runner(tool)
    unsettled = False

    def uncertain(command, **kwargs):
        nonlocal unsettled
        assert not unsettled, "no inventory or other child may start before the last one settles"
        if "check" in command and "--list" not in command:
            unsettled = True
            raise tool.Refused("cancellation_unsettled")
        return delegate(command, **kwargs)

    with pytest.raises(tool.Refused, match="^cancellation_unsettled$"):
        tool.ci_run(options, archive.read_bytes(), probe=probe_pinned, run=uncertain, user=tool.CI_USER, home=home)
    assert (stage / "stage/snapshot/run.json").is_file()
    record = marker.read_bytes()
    with pytest.raises(tool.Refused, match="^admission_unavailable$"):
        tool.ci_run(dict(options, stage="1700000000-4243"), archive.read_bytes(), alive=lambda path: False,
                    probe=probe_pinned, run=lambda *a, **kw: pytest.fail("retried unresolved work"),
                    user=tool.CI_USER, home=home)
    assert marker.read_bytes() == record and stage.exists()


def test_home_inventory_counts_allocated_blocks_once_in_the_executor_namespace(tool, tmp_path):
    home = tmp_path / "CI home"
    home.mkdir()
    sparse = home / "sparse"
    with sparse.open("wb") as stream:
        stream.seek(32 << 20)
        stream.write(b"x")
        os.fsync(stream.fileno())
    (home / "alias").hardlink_to(sparse)
    outside = tmp_path / "outside"
    outside.write_bytes(b"x" * 8192)
    link = home / "link"
    link.symlink_to(outside)
    expected = sum(path.lstat().st_blocks * 512 for path in (home, sparse, link))
    assert expected < sparse.stat().st_size
    probes = []

    def unshared(command, *, env, timeout):
        assert command[:2] == ["podman", "unshare"] and env == tool.ci_environment(home)
        assert 0 < timeout <= 600
        probes.append(command)
        # Run the real measurement on the disposable tree, omitting only namespace entry.
        return subprocess.run(command[2:], env=env, timeout=timeout, text=True, capture_output=True)

    assert tool.directory_bytes(home, run=unshared) == expected
    assert len(probes) == 1
    redirected = tmp_path / "redirected"
    redirected.symlink_to(home, target_is_directory=True)
    assert tool.directory_bytes(redirected, run=unshared) is None
    assert len(probes) == 1


def test_home_inventory_rejects_failed_partial_or_ambiguous_totals(tool, tmp_path):
    total = f"4096\t{tmp_path}\n"
    for answer in (
        tool.Outcome(1, total, "partial walk"),
        tool.Outcome(125, total, ""),
        tool.Outcome(0, total, "warning"),
        tool.Outcome(0, total + total, ""),
        tool.Outcome(0, "4096\t/other\n", ""),
        tool.Outcome(0, "-" + total, ""),
        tool.Outcome(0, "9" * 5000 + total, ""),
        tool.Outcome(0, "", ""),
    ):
        assert tool.directory_bytes(tmp_path, run=lambda *a, **kw: answer) is None

    def missing(*args, **kwargs):
        raise FileNotFoundError("private path")

    def timeout(*args, **kwargs):
        raise tool.Refused("check_timed_out")

    def unsettled(*args, **kwargs):
        raise tool.Refused("cancellation_unsettled")

    assert tool.directory_bytes(tmp_path, run=missing) is None
    assert tool.directory_bytes(tmp_path, run=timeout) is None
    with pytest.raises(tool.Refused, match="^cancellation_unsettled$"):
        tool.directory_bytes(tmp_path, run=unsettled)


def test_home_inventory_requires_a_stable_single_mount_inside_unshare(tool, tmp_path):
    home = tmp_path / "CI home"
    home.mkdir()
    root = b"1 0 8:1 / / rw - ext4 /dev/root rw\n"
    nested = os.fsencode(home / "overlay").replace(b" ", b"\\040")
    child = b"2 1 8:1 /other " + nested + b" rw - ext4 /dev/root rw\n"

    def unshared(command, *, env, timeout):
        assert command[:2] == ["podman", "unshare"]
        # Exercise the namespace probe with synthetic /proc views, without any mounts.
        assert command[2:5] == [tool.SYSTEM_PYTHON, "-IB", "-c"]
        prefix = f"from unittest.mock import patch\npatch('pathlib.Path.read_bytes', side_effect={views!r}).start()\n"
        return subprocess.run([*command[2:5], prefix + command[5], *command[6:]],
                              env=env, timeout=timeout, text=True, capture_output=True)

    views = [root, root]
    assert tool.directory_bytes(home, run=unshared) == home.stat().st_blocks * 512
    for views in ([b""], [b"invalid\n"], [root + child], [root, root + child],
                  [root, root.replace(b"1 0 ", b"3 0 ")]):
        assert tool.directory_bytes(home, run=unshared) is None


def test_home_inventory_admits_live_rootless_podman_engine_mounts_without_hiding_storage(tool, tmp_path):
    home = tmp_path / "ci-executor"
    storage = home / ".local/share/containers/storage"
    (storage / "overlay/4a63bf/diff").mkdir(parents=True)
    (storage / "overlay/4a63bf/diff/layer").write_bytes(b"x" * 4096)
    enc = lambda p: os.fsencode(p).replace(b" ", b"\\040")
    subvol_home = b"/@" + enc(home)
    root = b"1 0 0:32 /@ / rw - btrfs /dev/vda2 rw,subvol=/@\n"
    self_bind = (
        b"2 1 0:32 " + subvol_home + b"/.local/share/containers/storage/overlay "
        + enc(storage / "overlay") + b" rw - btrfs /dev/vda2 rw,subvol=/@\n"
    )
    shm = (
        b"3 1 0:91 / "
        + enc(storage / "overlay-containers/1a04e6/userdata/shm")
        + b" rw - tmpfs shm rw,size=64000k\n"
    )
    merged = (
        b"4 2 0:112 / "
        + enc(storage / "overlay/4a63bf/merged")
        + b" rw - overlay overlay rw,upperdir=/diff\n"
    )
    spoofed_bind = (
        b"2 1 0:32 /@/other "
        + enc(storage / "overlay") + b" rw - btrfs /dev/vda2 rw,subvol=/@\n"
    )

    def unshared(command, *, env, timeout):
        prefix = f"from unittest.mock import patch\npatch('pathlib.Path.read_bytes', side_effect={views!r}).start()\n"
        return subprocess.run([*command[2:5], prefix + command[5], *command[6:]],
                              env=env, timeout=timeout, text=True, capture_output=True)

    live_view = root + self_bind + shm + merged
    views = [live_view, live_view]
    measured = tool.directory_bytes(home, run=unshared)
    assert measured is not None and measured >= 4096
    views = [root + spoofed_bind, root + spoofed_bind]
    assert tool.directory_bytes(home, run=unshared) is None


def test_home_inventory_rejects_a_redirected_run_directory_before_locking(tool, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "target"
    target.mkdir()
    (home / ".local").symlink_to(target, target_is_directory=True)
    run, calls = fake_runner(tool)
    with pytest.raises(tool.Refused, match="^capacity_unavailable$"):
        tool.ci_run(options_for(tool, "0" * 64), b"", probe=probe_pinned, run=run, user=tool.CI_USER, home=home)
    assert not calls and not list(target.iterdir())


@pytest.mark.parametrize("root", ["runtime", "/tmp", "/var/tmp", "home"])
@pytest.mark.parametrize("fault", ["low", "unknown"])
def test_capacity_precedes_even_the_namespace_probe(tool, tmp_path, monkeypatch, root, fault):
    home = tmp_path / "home"
    earlier = home / tool.RUNS / "earlier"
    earlier.mkdir(parents=True)
    blocked = tmp_path / root

    def usage(path):
        if path == blocked:
            if fault == "unknown":
                raise OSError("private storage details")
            floor = tool.RUNTIME_FLOOR if root == "runtime" else (
                tool.tmp_floor() if root == "/tmp" else tool.FREE_FLOOR
            )
            return SimpleNamespace(free=floor - 1)
        return SimpleNamespace(free=40 << 30)

    monkeypatch.setattr(tool.shutil, "disk_usage", usage)
    reason = "insufficient_free_space" if fault == "low" else "capacity_unavailable"
    with pytest.raises(tool.Refused, match=f"^{reason}$") as failure:
        tool.ci_run(options_for(tool, "0" * 64), b"", user=tool.CI_USER, home=home,
                    run=lambda *a, **kw: pytest.fail("started a child before checking free space"))
    assert failure.value.detail is None and list(earlier.parent.iterdir()) == [earlier]


def test_tmp_floor_uses_runtime_floor_only_for_tmpfs(tool, tmp_path):
    assert tool.ci_environment(tmp_path)["TMPDIR"] == "/var/tmp"
    mountinfo = tmp_path / "mountinfo"
    mountinfo.write_bytes(
        b"35 2 0:32 /@ / rw - btrfs /dev/mapper/root rw\n"
        b"62 35 0:56 / /tmp rw,nosuid,nodev - tmpfs tmpfs rw\n"
    )
    assert tool.tmp_floor(Path("/tmp"), mountinfo=mountinfo) == tool.RUNTIME_FLOOR
    assert tool.tmp_floor(Path("/var/tmp"), mountinfo=mountinfo) == tool.FREE_FLOOR
    mountinfo.write_bytes(b"35 2 0:32 /@ / rw - btrfs /dev/mapper/root rw\n")
    assert tool.tmp_floor(Path("/tmp"), mountinfo=mountinfo) == tool.FREE_FLOOR


def test_runtime_tmpfs_uses_its_own_floor_and_samples_growth(tool, tmp_path, monkeypatch, committed):
    home = tmp_path / "home"
    runtime = tmp_path / "runtime"
    _, _, archive_path, digest = stage_for(tool, tmp_path, committed)
    archive = archive_path.read_bytes()
    reads = [3 << 30, 3 << 30, 3 << 30, (3 << 30) - 4096]

    def usage(path):
        if path == runtime:
            return SimpleNamespace(free=reads.pop(0) if reads else (3 << 30) - 4096)
        return SimpleNamespace(free=40 << 30)

    monkeypatch.setattr(tool.shutil, "disk_usage", usage)
    run, _ = fake_runner(tool)
    result, _ = tool.ci_run(options_for(tool, digest, check="contracts"), archive,
                            probe=probe_pinned, run=run, user=tool.CI_USER, home=home)
    assert result["status"] == "completed"
    assert result["resources"]["runtime_free_bytes_before"] == 3 << 30
    assert result["resources"]["runtime_free_bytes_after"] == (3 << 30) - 4096


@pytest.mark.parametrize("fault", ["missing", "alias", "public"])
def test_capacity_requires_the_actual_private_runtime(tool, tmp_path, fault):
    runtime = tmp_path / "runtime"
    if fault == "public":
        runtime.chmod(0o755)
    else:
        runtime.rmdir()
        if fault == "alias":
            runtime.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(tool.Refused, match="^capacity_unavailable$"):
        tool.ci_run(options_for(tool, "0" * 64), b"", user=tool.CI_USER, home=tmp_path / "home",
                    run=lambda *a, **kw: pytest.fail("used an unverified runtime"))


@pytest.mark.parametrize("root", ["runtime", "account", "output", "unknown_account"])
def test_capacity_precedes_owner_snapshot(tool, tmp_path, committed, monkeypatch, root):
    output = tmp_path / "new-parent/out"
    account = tool.pwd.getpwnam(tool.CI_USER)

    def lookup(name):
        assert name == tool.CI_USER
        if root == "unknown_account":
            raise KeyError(name)
        return account

    monkeypatch.setattr(tool.pwd, "getpwnam", lookup)

    def directory(uid):
        assert uid == account.pw_uid, "the executor runtime belongs to the target account"
        return tmp_path / "runtime"

    if root == "runtime":
        account.pw_uid += 1
        monkeypatch.setattr(tool, "runtime_directory", directory)

    def usage(path):
        if path == tmp_path and root == "output":
            return SimpleNamespace(free=tool.FREE_FLOOR + 2 * tool.MAX_STAGE + tool.MAX_OUTPUT - 1)
        if path == Path(account.pw_dir) and root == "account":
            return SimpleNamespace(free=tool.FREE_FLOOR - 1)
        return SimpleNamespace(free=40 << 30)

    def git_only(command, **kwargs):
        assert command[0] == "git", "staging began before checking the destination and runtime"
        return subprocess.run(command, **kwargs)

    monkeypatch.setattr(tool.shutil, "disk_usage", usage)
    args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(output), check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    reason = "capacity_unavailable" if root in ("runtime", "unknown_account") else "insufficient_free_space"
    with pytest.raises(tool.Refused, match=f"^{reason}$"):
        tool.owner(args, run=git_only)
    assert not output.parent.exists()


def test_capacity_rechecks_after_owner_staging_before_handoff(tool, tmp_path, committed, monkeypatch):
    output = tmp_path / "out"

    def usage(path):
        staged = path == output and any(output.glob(".stage-*/stage.tar"))
        return SimpleNamespace(free=tool.FREE_FLOOR + tool.MAX_OUTPUT - 1 if staged else 40 << 30)

    def snapshot(command, **kwargs):
        if command[0] == "uv":
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **kwargs)

    monkeypatch.setattr(tool.shutil, "disk_usage", usage)
    args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(output), check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    with pytest.raises(tool.Refused, match="^insufficient_free_space$"):
        tool.owner(args, run=snapshot, popen=lambda *a, **kw: pytest.fail("handed off with no space for evidence"))
    assert output.is_dir() and not list(output.iterdir())


@pytest.mark.parametrize("fault", ["duplicate_blob", "module_copy", "small_files", "unknown_size", "failed_git"])
def test_peak_preflight_precedes_snapshot_writes(tool, tmp_path, committed, monkeypatch, fault):
    monkeypatch.setattr(tool, "MAX_STAGE", 16 * tarfile.RECORDSIZE)
    if fault == "duplicate_blob":
        for name in ("first", "second"):
            (committed.path / name).write_bytes(b"a" * (tool.MAX_STAGE // 2))
    elif fault == "module_copy":
        (committed.path / ".github/ci/dagger/uv.lock").write_bytes(b"a" * (tool.MAX_STAGE // 2))
    elif fault == "small_files":
        for i in range(50):
            (committed.path / str(i)).write_bytes(b"a")
        monkeypatch.setattr(tool.os, "statvfs", lambda path: SimpleNamespace(f_frsize=4096, f_bsize=4096))
    committed.git("add", ".")
    committed.git("commit", "--allow-empty", "-m", "Size fixture")
    head = committed.git("rev-parse", "HEAD")
    output = tmp_path / "out"

    def git_only(command, **kwargs):
        assert command[0] == "git", "started exporting an unpriced snapshot"
        answer = subprocess.run(command, **kwargs)
        if "ls-tree" in command:
            assert head in command
            if fault == "failed_git":
                answer.returncode = 1  # a plausible partial listing is insufficient
            if fault == "unknown_size":
                answer.stdout = re.sub(rb"[0-9]+\t", b"-\t", answer.stdout, count=1)
        return answer

    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=output, check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    reason = "capacity_unavailable" if fault in ("unknown_size", "failed_git") else "stage_too_large"
    with pytest.raises(tool.Refused, match=f"^{reason}$"):
        tool.owner(args, run=git_only)
    assert not output.exists()


@pytest.mark.parametrize("root", ["account", "output"])
def test_peak_charges_both_writers_before_owner_export(tool, tmp_path, committed, monkeypatch, root):
    output = tmp_path / "out"
    constrained = tmp_path / "account" if root == "account" else tmp_path
    # Each writer fits alone, but their stage, archive, export and result can coexist.
    peak = 3 * tool.MAX_STAGE + 2 * tool.MAX_OUTPUT + 3 * tool.MAX_LOG + 2 * tool.MAX_RECEIPT
    monkeypatch.setattr(tool.shutil, "disk_usage", lambda path: SimpleNamespace(
        free=tool.FREE_FLOOR + peak - 1 if path == constrained else 40 << 30))

    def git_only(command, **kwargs):
        assert command[0] == "git", "two independent space checks admitted a shared overrun"
        return subprocess.run(command, **kwargs)

    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=output, check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    with pytest.raises(tool.Refused, match="^insufficient_free_space$"):
        tool.owner(args, run=git_only)
    assert not output.exists()


def test_peak_checks_expanded_blocks_before_extracting(tool, tmp_path, monkeypatch):
    data = archive_with([(str(i), b"x", tarfile.REGTYPE) for i in range(8)])
    assert len(data) == tarfile.RECORDSIZE
    monkeypatch.setattr(tool.os, "statvfs", lambda path: SimpleNamespace(f_frsize=4096, f_bsize=4096))
    with pytest.raises(tool.Refused, match="^stage_too_large$"):
        tool.read_stage(data, tool.digest_bytes(data), tmp_path / "new", limit=len(data))
    assert not (tmp_path / "new").exists()


def test_peak_matches_the_snapshot_producer_and_gnu_archive(tool, committed, tmp_path, monkeypatch):
    # Include a base, multiple parents, a long UTF-8 name and a repeated object.
    committed.git("checkout", "-b", "side")
    (committed.path / ("é" * 60)).write_text(MODULE_FILES["pyproject.toml"])
    committed.git("add", ".")
    committed.git("commit", "-m", "Extra path")
    committed.git("checkout", "main")
    committed.git("merge", "--no-ff", "-m", "Fixture merge", "side")
    head = committed.git("rev-parse", "HEAD")
    args = SimpleNamespace(base=committed.head, run_id="12345", attempt="2")
    snapshot = tmp_path / "snapshot"
    result = subprocess.run([
        sys.executable, str(ROOT / "tests/ci_shard.py"), "snapshot", "--repository", "example/project",
        "--commit", head, "--base", args.base, "--output", str(snapshot),
    ], cwd=committed.path, capture_output=True, check=True, timeout=60)
    report = json.loads(result.stdout)
    assert len(report["parents"]) == 2
    length = (snapshot / "snapshot.json").stat().st_size
    plan = tool.snapshot_budget(committed.path, head, "example/project", tmp_path, args, run=subprocess.run)
    assert tool.verified_export(snapshot, plan, result.stdout) == report["snapshot_sha256"]
    tool.compose_stage(snapshot, tmp_path / "stage", args.run_id, args.attempt, report["snapshot_sha256"])
    archive = tmp_path / "stage.tar"
    tool.write_stage(tmp_path / "stage", archive)
    # Isolate archive padding from the filesystem's larger block allowance.
    monkeypatch.setattr(tool.os, "statvfs", lambda path: SimpleNamespace(f_frsize=512, f_bsize=512))
    monkeypatch.setattr(tool, "MAX_STAGE", archive.stat().st_size)
    plan = tool.snapshot_budget(committed.path, head, "example/project", tmp_path, args, run=subprocess.run)
    assert plan.manifest_size == length
    monkeypatch.setattr(tool, "MAX_STAGE", archive.stat().st_size - 1)
    with pytest.raises(tool.Refused, match="^stage_too_large$"):
        tool.snapshot_budget(committed.path, head, "example/project", tmp_path, args, run=subprocess.run)


@pytest.mark.parametrize("fault", ["unknown_unit", "manifest_changed", "allocation", "pressure"])
def test_peak_refuses_unpriced_scratch_before_packing(tool, tmp_path, committed, monkeypatch, fault):
    output = tmp_path / "out"
    if fault == "unknown_unit":
        monkeypatch.setattr(tool.os, "statvfs", lambda path: SimpleNamespace(f_frsize=0, f_bsize=4096))
    if fault == "allocation":
        monkeypatch.setattr(tool, "scratch_bytes", lambda path: tool.MAX_STAGE + 1)
    monkeypatch.setattr(tool, "write_stage", lambda *a: pytest.fail("packed an unpriced workspace"))

    def snapshot(command, **kwargs):
        if command[0] != "uv":
            return subprocess.run(command, **kwargs)
        assert fault != "unknown_unit"
        answer = subprocess.run([sys.executable, str(ROOT / "tests/ci_shard.py"),
                                 *command[command.index("snapshot"):]], **kwargs)
        if fault == "manifest_changed":
            with (Path(command[-1]) / "snapshot.json").open("ab") as stream:
                stream.write(b" ")
        if fault == "pressure":
            monkeypatch.setattr(tool.shutil, "disk_usage", lambda path: SimpleNamespace(free=tool.FREE_FLOOR))
        return answer

    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=output, check="full",
                           run_id="987654", attempt="1", base=None, keep=False)
    reasons = {"unknown_unit": "capacity_unavailable", "manifest_changed": "snapshot_failed",
               "allocation": "stage_too_large", "pressure": "insufficient_free_space"}
    with pytest.raises(tool.Refused, match=f"^{reasons[fault]}$"):
        tool.owner(args, run=snapshot)
    assert not output.exists() or not list(output.iterdir())


def test_peak_counts_owner_blocks_and_refuses_incomplete_walk(tool, tmp_path, monkeypatch):
    output = tmp_path / "output"
    stage = output / "stage"
    stage.mkdir(parents=True)
    file = stage / "sample"
    file.write_bytes(b"x")
    assert tool.scratch_bytes(output) == sum(p.lstat().st_blocks * 512 for p in (output, stage, file))
    (output / "alias").symlink_to(file)
    with pytest.raises(tool.Refused, match="^capacity_unavailable$"):
        tool.scratch_bytes(output)
    (output / "alias").unlink()
    scandir = os.scandir

    def partial(path):
        if path == stage:
            raise OSError("private path")
        return scandir(path)

    monkeypatch.setattr(tool.os, "scandir", partial)
    with pytest.raises(tool.Refused, match="^capacity_unavailable$") as refused:
        tool.scratch_bytes(output)
    assert refused.value.detail is None


@pytest.mark.parametrize("name", ["logs/check.log", "unexpected"])
def test_peak_checks_returned_members_before_writing_any_file(tool, tmp_path, monkeypatch, name):
    monkeypatch.setattr(tool, "MAX_LOG", 16)
    members = [("logs/list.log", b"ok", tarfile.REGTYPE), (name, b"x" * 17, tarfile.REGTYPE)]
    data = archive_with(sorted(members))
    target = tmp_path / "return"
    with pytest.raises(tool.Refused, match="^incomplete_evidence$"):
        tool.read_stage(data, tool.digest_bytes(data), target, limit=tool.MAX_OUTPUT,
                        limits=tool.export_limits("contracts"))
    assert not target.exists()


def test_capacity_rechecks_runtime_after_inventory_before_sweep(tool, tmp_path, monkeypatch):
    home = tmp_path / "home"
    orphan = home / tool.RUNS / "earlier"
    orphan.mkdir(parents=True)

    def storage(*args, **kwargs):
        (tmp_path / "runtime").rmdir()
        return tool.Outcome(0, f"4096\t{home}\n", "")

    run, calls = fake_runner(tool, storage=storage)
    with pytest.raises(tool.Refused, match="^capacity_unavailable$"):
        tool.ci_run(options_for(tool, "0" * 64), b"", user=tool.CI_USER, home=home, run=run)
    assert not calls and list(orphan.parent.iterdir()) == [orphan]


@pytest.mark.parametrize("resource", ["budget", "free"])
def test_capacity_reserves_stage_and_export_together_before_sweep(
        tool, tmp_path, committed, monkeypatch, resource):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    orphan = home / tool.RUNS / "earlier"
    orphan.mkdir(parents=True)
    required = tool.MAX_STAGE + 3 * tool.MAX_LOG + 2 * tool.MAX_RECEIPT + 2 * tool.MAX_OUTPUT
    # Owner scratch already occupies disk but still counts against the managed budget.
    used = tool.CI_BUDGET_BYTES - 2 * tool.MAX_STAGE - required + int(resource == "budget")
    free = tool.FREE_FLOOR + required - int(resource == "free")
    monkeypatch.setattr(tool.shutil, "disk_usage", lambda path: SimpleNamespace(free=free if path == home else 40 << 30))
    run, calls = fake_runner(tool, storage=lambda *a, **kw: tool.Outcome(0, f"{used}\t{home}\n", ""))
    reason = "ci_storage_exceeded" if resource == "budget" else "insufficient_free_space"
    with pytest.raises(tool.Refused, match=f"^{reason}$"):
        tool.ci_run(options_for(tool, digest), archive.read_bytes(), user=tool.CI_USER, home=home,
                    run=run, probe=probe_pinned)
    assert not calls and list(orphan.parent.iterdir()) == [orphan]


def test_capacity_reserves_only_remaining_output_after_staging(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    stage = home / tool.RUNS / "1700000000-4242/stage"
    remaining = 2 * tool.MAX_STAGE + 2 * tool.MAX_OUTPUT + 2 * tool.MAX_LOG

    def storage(*args, **kwargs):
        growth = remaining if stage.exists() else remaining + tool.MAX_STAGE
        return tool.Outcome(0, f"{tool.CI_BUDGET_BYTES - growth}\t{home}\n", "")

    run, calls = fake_runner(tool, storage=storage)
    result, _ = tool.ci_run(options_for(tool, digest, check="contracts"), archive.read_bytes(),
                            user=tool.CI_USER, home=home, run=run, probe=probe_pinned)
    assert result["check_result"]["exit_code"] == 0 and len(calls) == 2


@pytest.mark.parametrize("excess", [0, 1])
def test_peak_final_inventory_includes_owner_storage(tool, monkeypatch, capsys, excess):
    total = tool.CI_BUDGET_BYTES - 2 * (tool.MAX_STAGE + tool.MAX_OUTPUT) + excess
    result = {"check_result": {"exit_code": 0}, "resources": {"ci_home_bytes_after": total}}
    monkeypatch.setattr(tool, "owner", lambda args: result)
    assert tool.main(["--check", "contracts", "--run-id", "1", "--output", "out"]) == excess
    assert json.loads(capsys.readouterr().err) == result


@pytest.mark.parametrize("stop", [False, True])
def test_capacity_loss_during_export_preserves_the_result_and_blocks_success(
        tool, tmp_path, committed, monkeypatch, capsys, stop):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    samples = []

    def storage(*args, **kwargs):
        samples.append(True)
        return tool.Outcome(0, f"4096\t{home}\n", "")

    run, _ = fake_runner(tool, storage=storage)

    def export(command, **kwargs):
        outcome = run(command, **kwargs)
        if "call" in command:
            monkeypatch.setattr(tool.shutil, "disk_usage", lambda path: SimpleNamespace(free=1))
            if stop:
                tool.request_stop(signal.SIGTERM)
        return outcome

    result, data = tool.ci_run(options_for(tool, digest), archive.read_bytes(), user=tool.CI_USER,
                               home=home, run=export, probe=probe_pinned)
    assert data and result["check_result"]["exit_code"] == 0
    assert result["cancelled"] == ("SIGTERM" if stop else None)
    assert result["resources"]["ci_home_bytes_after"] is None and len(samples) == 2
    assert not (home / tool.RUNS / "active.lock").exists()
    monkeypatch.setattr(tool, "owner", lambda args: result)
    assert tool.main(["--check", "shard-0", "--run-id", "1", "--output", "out"]) == 1
    assert json.loads(capsys.readouterr().err) == result


@pytest.mark.parametrize("failure,reason", [
    ("partial", "capacity_unavailable"),
    ("over", "ci_storage_exceeded"),
    ("free_unknown", "capacity_unavailable"),
    ("below_floor", "insufficient_free_space"),
])
def test_home_inventory_refuses_before_sweep_or_stage(tool, tmp_path, monkeypatch, failure, reason):
    home = tmp_path / "home"
    orphan = home / tool.RUNS / "earlier"
    orphan.mkdir(parents=True)
    marker = orphan / "keep-this"
    marker.write_bytes(b"original")
    tool.FREE_FLOOR = 8 << 30

    def usage(path):
        if path != home:
            return SimpleNamespace(free=40 << 30)
        if failure == "free_unknown":
            raise OSError(f"private {home}")
        return SimpleNamespace(free=(8 << 30) - int(failure == "below_floor"))

    def storage(command, **options):
        total = (25 << 30) + int(failure == "over")
        return tool.Outcome(int(failure == "partial"), f"{total}\t{home}\n", "")

    monkeypatch.setattr(tool.shutil, "disk_usage", usage)
    run, calls = fake_runner(tool, storage=storage)
    options = options_for(tool, "0" * 64, keep=True)
    with pytest.raises(tool.Refused, match=f"^{reason}$") as refused:
        tool.ci_run(options, b"invalid archive", probe=probe_pinned, run=run, user=tool.CI_USER, home=home)
    assert refused.value.detail is None and not calls
    assert marker.read_bytes() == b"original" and list((home / tool.RUNS).iterdir()) == [orphan]


def test_home_inventory_rechecks_after_staging_before_engine_access(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    options = options_for(tool, digest)
    stage = home / tool.RUNS / options["stage"]
    samples = []

    def storage(command, **kwargs):
        samples.append((stage / "stage/dagger.json").is_file())
        total = (25 << 30) + 1 if samples[-1] else 12 << 30
        return tool.Outcome(0, f"{total}\t{home}\n", "")

    def unexpected(*args, **kwargs):
        pytest.fail("a staged executor over budget reached its engine")

    run, calls = fake_runner(tool, storage=storage)
    with pytest.raises(tool.Refused, match="^ci_storage_exceeded$"):
        tool.ci_run(options, archive.read_bytes(), probe=unexpected, run=run, user=tool.CI_USER, home=home)
    assert samples == [False, True] and not calls
    assert not stage.exists() and not (stage.parent / "active.lock").exists()


@pytest.mark.parametrize("stop", [False, True])
def test_final_home_inventory_never_credits_a_partial_walk_or_loses_a_stop(
        tool, tmp_path, committed, monkeypatch, capsys, stop):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    samples = []

    def storage(command, **kwargs):
        samples.append(command[0])
        if len(samples) == 3:
            if stop:
                tool.request_stop(signal.SIGTERM)
            return tool.Outcome(1, f"4096\t{home}\n", "private storage diagnostic")
        return tool.Outcome(0, f"4096\t{home}\n", "")

    run, _ = fake_runner(tool, storage=storage)
    result, data = tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                               run=run, user=tool.CI_USER, home=home)
    assert len(samples) == 3 and result["resources"]["ci_home_bytes_after"] is None
    assert data and "private storage diagnostic" not in json.dumps(result)
    assert result["cancelled"] == ("SIGTERM" if stop else None)
    assert not (home / tool.RUNS / "active.lock").exists()
    monkeypatch.setattr(tool, "owner", lambda args: result)
    assert tool.main(["--check", "shard-0", "--run-id", "1", "--output", "out"]) == 1
    assert json.loads(capsys.readouterr().err)["cancelled"] == result["cancelled"]


@pytest.mark.parametrize("step", ["list", "check", "export"])
def test_log_limit_counts_bytes_and_never_credits_a_truncated_log(tool, tmp_path, committed, monkeypatch, step):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    monkeypatch.setattr(tool, "MAX_LOG", 1024)
    run, calls = fake_runner(tool)

    def verbose(command, **kwargs):
        answer = run(command, **kwargs)
        if command[0] != "podman" and len(calls) == ("list", "check", "export").index(step) + 1:
            return tool.Outcome(0, answer.stdout, "界" * 342)
        return answer

    with pytest.raises(tool.Refused, match="^evidence_too_large$"):
        tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                    run=verbose, user=tool.CI_USER, home=home)
    assert len(calls) == ("list", "check", "export").index(step) + 1
    assert not list((home / tool.RUNS).iterdir())


def test_child_output_limit_is_shared_across_pipes(tool, tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "MAX_LOG", 4096)
    monkeypatch.setattr(tool, "GRACE_SECONDS", 0.1)

    def emit(n):
        return tool.spawn([sys.executable, "-IB", "-c",
                           f"import os; os.write(1, b'x'*2048); os.write(2, b'y'*{n})"],
                          cwd=tmp_path, env={}, timeout=10)

    assert emit(2048) == tool.Outcome(0, "x" * 2048, "y" * 2048)
    with pytest.raises(tool.Refused, match="^evidence_too_large$"):
        emit(2049)
    assert tool._ACTIVE is None and not tool._STOP.is_set()


def test_evidence_archive_refuses_oversize_before_copying_file_data(tool, tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "MAX_OUTPUT", tarfile.RECORDSIZE)
    log = tmp_path / "log"
    log.write_bytes(b"x")
    assert len(tool.evidence_archive(tmp_path)) == tool.MAX_OUTPUT
    log.write_bytes(b"x" * (tool.MAX_OUTPUT + 1))
    monkeypatch.setattr(tarfile, "copyfileobj", lambda *a, **kw: pytest.fail("copied oversize data"))
    with pytest.raises(tool.Refused, match="^evidence_too_large$"):
        tool.evidence_archive(tmp_path)


def test_ci_run_uses_the_frozen_lock_and_hands_back_the_evidence(tool, tmp_path, committed):
    _, composed, archive, digest = stage_for(tool, tmp_path, committed)
    run, calls = fake_runner(tool)
    home = tmp_path / "home"
    result, evidence = tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                                   run=run, user=tool.CI_USER, home=home)
    log = PROGRESS_LOG  # color codes included; an ERROR line counts as neither cached nor executed
    assert result["status"] == "completed" and result["check"] == "shard-0"
    assert result["resources"]["ci_home_bytes_after"] == 4096
    assert result["check_result"] == {"exit_code": 0, "wall_seconds": result["check_result"]["wall_seconds"],
                                      "cached_lines": 1, "executed_lines": 2, "log_bytes": len(log.encode())}
    assert result["evidence"] == {"exit_code": 0, "files": result["evidence"]["files"]}
    assert sorted(result["evidence"]["files"]) == sorted([
        "ci-results/pytest-3.14-0.83.0-0/junit.xml", "ci-results/pytest-3.14-0.83.0-0/manifest.json",
        "logs/check.log", "logs/export.log", "logs/list.log"])
    assert result["listed_check"] == "dotfiles-ci:shard-0"
    assert result["run"] == {"run_id": "987654", "attempt": "1",
                             "snapshot_sha256": composed["snapshot_sha256"]}
    assert composed["snapshot_sha256"] != digest, "the manifest digest is not the archive digest"
    run_dir = home / tool.RUNS / "1700000000-4242"
    commands = [command for command, _ in calls]
    assert [command[1:4] for command in commands] == [["--lock=frozen", "--progress", "plain"]] * 3
    assert [command[-2:] for command in commands] == [
        ["check", "--list"], ["check", "dotfiles-ci:shard-0"],
        ["--output", str(run_dir / "export/ci-results/pytest-3.14-0.83.0-0")]]
    assert commands[2][4:6] == ["call", "partition"] and commands[2][6:8] == ["--shard", "0"]
    for command, options in calls:
        assert options["cwd"] == run_dir / "stage"
        assert options["env"]["_EXPERIMENTAL_DAGGER_RUNNER_HOST"] == "unix://" + str(home / tool.SOCKET)
        assert options["env"]["_EXPERIMENTAL_DAGGER_CLI_BIN"] == str(home / tool.CLI)
        assert options["env"]["DAGGER_NO_UPDATE_CHECK"] == "1" and options["env"]["DO_NOT_TRACK"] == "1"
        assert "PATH" in options["env"] and options["env"]["HOME"] == str(home)
    assert result["engine"] == probe_pinned(home, run=run)
    unpacked = tmp_path / "evidence"
    tool.read_stage(evidence, hashlib.sha256(evidence).hexdigest(), unpacked)
    assert (unpacked / "ci-results/pytest-3.14-0.83.0-0/junit.xml").is_file()
    assert (unpacked / "logs/check.log").read_text() == log
    assert not run_dir.exists(), "nothing of the run stays on the executor"
    assert not (home / tool.RUNS / "active.lock").exists()


STUBBORN = """import os, signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
child = subprocess.Popen([sys.executable, "-c",
    "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(120)"])
open(sys.argv[1], "w").write(f"{os.getpid()} {child.pid}")
time.sleep(120)
"""


def running(pid: int) -> bool:
    try:
        return (Path(f"/proc/{pid}/stat").read_text().split(") ", 1)[1].split()[0] != "Z")
    except (OSError, IndexError):
        return False


def test_an_explicit_stop_settles_the_runs_own_processes_and_nothing_else(tool, tmp_path, monkeypatch):
    # The child and its grandchild both ignore the request: only the grace period ends them.
    monkeypatch.setattr(tool, "GRACE_SECONDS", 1)
    pids = tmp_path / "pids"
    script = tmp_path / "stubborn.py"
    script.write_text(STUBBORN)
    results = []
    thread = threading.Thread(target=lambda: results.append(tool.spawn(
        [sys.executable, "-B", str(script), str(pids)], cwd=tmp_path, env={"PATH": os.environ["PATH"]},
        timeout=120)))
    thread.start()
    deadline = time.monotonic() + 30
    while not pids.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    child, grandchild = map(int, pids.read_text().split())
    assert running(child) and running(grandchild), "the run is live before the stop"
    tool.request_stop(signal.SIGTERM)
    thread.join(timeout=tool.GRACE_SECONDS + tool.SETTLE_SECONDS + 30)
    assert not thread.is_alive(), "a stop always returns"
    assert results[0].returncode == -signal.SIGKILL, "a run that ignores the request is killed after the grace period"
    assert not running(child) and not running(grandchild), "the whole run is gone before the stop returns"
    assert tool._STOP_REASON == ["SIGTERM"]
    with pytest.raises(tool.Refused, match="cancelled"):
        tool.spawn(["true"], cwd="/tmp", env={}, timeout=5)


def test_a_timed_out_run_is_settled_and_named(tool, tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "GRACE_SECONDS", 1)
    pids = tmp_path / "pids"
    script = tmp_path / "stubborn.py"
    script.write_text(STUBBORN)
    with pytest.raises(tool.Refused, match="check_timed_out"):
        tool.spawn([sys.executable, "-B", str(script), str(pids)], cwd=tmp_path,
                   env={"PATH": os.environ["PATH"]}, timeout=1)
    child, grandchild = map(int, pids.read_text().split())
    assert not running(child) and not running(grandchild), "a timed-out run leaves nothing running"
    assert tool._STOP.is_set() is False


@pytest.mark.parametrize("exit_code", [0, 1])
def test_group_exit_requires_more_than_leader_exit_and_pipe_eof(tool, tmp_path, committed, monkeypatch, exit_code):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    marker = home / tool.RUNS / "active.lock"
    stage = marker.parent / "1700000000-4242"
    identities = tmp_path / "group"
    release = tmp_path / "release"
    monkeypatch.setattr(tool, "SETTLE_SECONDS", 0.2)
    # A helper in the same group no longer owns either output pipe.
    helper = """import pathlib, sys, time
deadline = time.monotonic() + 10
while not pathlib.Path(sys.argv[1]).exists() and time.monotonic() < deadline:
    time.sleep(0.02)
"""
    leader = """import os, pathlib, subprocess, sys
child = subprocess.Popen([sys.executable, "-IB", "-c", sys.argv[1], sys.argv[2]],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
pathlib.Path(sys.argv[3]).write_text(f"{os.getpid()} {child.pid}")
sys.exit(int(sys.argv[4]))
"""
    delegate, calls = fake_runner(tool)

    def run(cmd, **options):
        if "check" in cmd and "--list" not in cmd:
            return tool.spawn([sys.executable, "-IB", "-c", leader, helper, str(release), str(identities),
                               str(exit_code)], cwd=options["cwd"], env={}, timeout=5)
        return delegate(cmd, **options)

    try:
        with pytest.raises(tool.Refused, match="^cancellation_unsettled$"):
            tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned, run=run,
                        user=tool.CI_USER, home=home)
        parent, child = map(int, identities.read_text().split())
        assert not running(parent) and running(child) and os.getpgid(child) == parent
        assert len(calls) == 1 and (stage / "stage").is_dir() and marker.is_file()
        assert competing_executor(marker) == "admission_unavailable"
    finally:
        release.touch()
        if identities.exists():
            child = int(identities.read_text().split()[1])
            deadline = time.monotonic() + 5
            while running(child) and time.monotonic() < deadline:
                time.sleep(0.02)
            assert not running(child)
    assert marker.is_file() and competing_executor(marker) == "admission_unavailable"


@pytest.mark.parametrize("phase", ["before", "after"])
def test_group_exit_unknown_during_inventory_keeps_the_marker(tool, tmp_path, committed, monkeypatch, phase):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    marker = home / tool.RUNS / "active.lock"
    observations = []

    def denied(pid, number):
        assert number == 0, "a reaped group leader cannot authorize a signal"
        raise PermissionError("private diagnostic")

    def storage(command, **options):
        observations.append(True)
        if len(observations) == (1 if phase == "before" else 3):
            with monkeypatch.context() as patch:
                patch.setattr(tool.os, "killpg", denied)
                return tool.spawn([sys.executable, "-IB", "-c", "import sys; print('4096\\t' + sys.argv[1])",
                                   str(home)], env={}, timeout=5)
        return tool.Outcome(0, f"4096\t{home}\n", "")

    run, calls = fake_runner(tool, storage=storage)
    with pytest.raises(tool.Refused, match="^cancellation_unsettled$") as refused:
        tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned, run=run,
                    user=tool.CI_USER, home=home)
    assert refused.value.detail is None and len(calls) == (0 if phase == "before" else 3)
    assert (marker.parent / "1700000000-4242").exists() == (phase == "after")
    assert marker.is_file() and competing_executor(marker) == "admission_unavailable"


@pytest.mark.parametrize("close_pipes", [False, True])
def test_group_exit_stop_during_spawn_reaches_even_a_silent_child(tool, tmp_path, monkeypatch, close_pipes):
    original = subprocess.Popen
    monkeypatch.setattr(tool, "GRACE_SECONDS", 0.1)
    ready = tmp_path / "ready"

    def start(*args, **kwargs):
        process = original(*args, **kwargs)
        deadline = time.monotonic() + 5
        while not ready.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert ready.exists()
        assert tool._ACTIVE is None
        tool.request_stop(signal.SIGHUP)
        return process

    monkeypatch.setattr(tool.subprocess, "Popen", start)
    script = ("import os, time\n" + ("os.close(1); os.close(2)\n" if close_pipes else "")
              + "open('ready', 'x').close()\ntime.sleep(8)")
    result = tool.spawn([sys.executable, "-IB", "-c", script], env={}, cwd=tmp_path, timeout=2)
    assert result.returncode == -signal.SIGTERM and tool._STOP_REASON == ["SIGHUP"]
    assert tool._ACTIVE is None


def test_group_exit_timeout_escalates_after_the_leader_stops(tool, tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "GRACE_SECONDS", 0.2)
    monkeypatch.setattr(tool, "SETTLE_SECONDS", 1)
    identities = tmp_path / "group"
    script = """import os, pathlib, signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
child = subprocess.Popen([sys.executable, "-IB", "-c", "import time; time.sleep(8)"])
signal.signal(signal.SIGTERM, signal.SIG_DFL)
pathlib.Path(sys.argv[1]).write_text(f"{os.getpid()} {child.pid}")
time.sleep(8)
"""
    try:
        with pytest.raises(tool.Refused, match="^check_timed_out$"):
            tool.spawn([sys.executable, "-IB", "-c", script, str(identities)], env={}, cwd=tmp_path, timeout=1)
        parent, child = map(int, identities.read_text().split())
        assert not running(parent) and not running(child)
    finally:
        if identities.exists():
            child = int(identities.read_text().split()[1])
            deadline = time.monotonic() + 10
            while running(child) and time.monotonic() < deadline:
                time.sleep(0.02)
            assert not running(child)


def test_group_exit_stop_handler_never_schedules_a_late_group_signal(tool, monkeypatch):
    calls = []
    monkeypatch.setattr(tool, "_ACTIVE", SimpleNamespace(pid=12345, returncode=0))
    monkeypatch.setattr(tool.os, "killpg", lambda *args: calls.append(args))
    monkeypatch.setattr(tool.threading, "Thread", lambda **kw: SimpleNamespace(start=lambda: calls.append("thread")))
    tool.request_stop(signal.SIGINT)
    assert not calls and tool._STOP_REASON == ["SIGINT"]


def test_group_exit_cooperative_stop_drains_the_final_log(tool, tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "GRACE_SECONDS", 1)
    ready = tmp_path / "ready"
    script = """import signal, sys, time
def stop(*_):
    sys.stdout.buffer.write(b'x' * (2 << 20))
    sys.stdout.buffer.flush()
    sys.exit(0)
signal.signal(signal.SIGTERM, stop)
open('ready', 'x').close()
time.sleep(8)
"""

    def stop_when_ready():
        deadline = time.monotonic() + 5
        while not ready.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        tool.request_stop(signal.SIGTERM)

    stopper = threading.Thread(target=stop_when_ready)
    stopper.start()
    try:
        result = tool.spawn([sys.executable, "-IB", "-c", script], env={}, cwd=tmp_path, timeout=6)
    finally:
        stopper.join(timeout=6)
    assert ready.exists() and not stopper.is_alive() and tool._STOP_REASON == ["SIGTERM"]
    assert result.returncode == 0 and len(result.stdout) == 2 << 20 and not result.stderr


def test_group_exit_lost_inventory_handle_cannot_release_admission(tool, tmp_path, monkeypatch):
    home = tmp_path / "home"
    marker = home / tool.RUNS / "active.lock"

    def lose_handle(*args, **kwargs):
        raise OSError("no handle returned")

    with monkeypatch.context() as patch:
        patch.setattr(tool.subprocess, "Popen", lose_handle)
        with pytest.raises(tool.Refused, match="^cancellation_unsettled$"):
            tool.ci_run(options_for(tool, "0" * 64), b"", run=tool.spawn, user=tool.CI_USER, home=home)
    assert marker.is_file() and competing_executor(marker) == "admission_unavailable"


@pytest.mark.parametrize("error", [ChildProcessError, ProcessLookupError, PermissionError])
def test_group_exit_lost_leader_identity_never_signals_a_reused_number(tool, monkeypatch, error):
    def lost(which, pid, flags):
        assert (which, pid, flags) == (os.P_PID, 12345, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        raise error("private diagnostic")

    monkeypatch.setattr(tool.os, "waitid", lost)
    monkeypatch.setattr(tool.os, "killpg", lambda *_: pytest.fail("signalled an unverified group"))
    with pytest.raises(tool.Refused, match="^cancellation_unsettled$") as refused:
        tool.signal_group(SimpleNamespace(pid=12345, returncode=None), signal.SIGKILL)
    assert refused.value.detail is None


def test_group_exit_failed_pipe_close_does_not_hide_an_unsettled_inventory(tool, tmp_path, monkeypatch):
    closed = []

    def fail_close():
        closed.append("stdout")
        raise OSError("private diagnostic")

    def uncertain(*args):
        raise tool.Refused("cancellation_unsettled")

    process = SimpleNamespace(stdout=SimpleNamespace(close=fail_close),
                              stderr=SimpleNamespace(close=lambda: closed.append("stderr")))
    monkeypatch.setattr(tool.subprocess, "Popen", lambda *a, **kw: process)
    monkeypatch.setattr(tool, "capture_output", uncertain)
    with pytest.raises(tool.Refused, match="^cancellation_unsettled$"):
        tool.directory_bytes(tmp_path)
    assert closed == ["stdout", "stderr"] and tool._ACTIVE is None


def test_ci_run_records_an_explicit_stop_and_sweeps_only_orphans(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    run, calls = fake_runner(tool)
    home = tmp_path / "home"
    orphan = home / tool.RUNS / "1700000000-0001/stage"
    kept = home / tool.RUNS / "1700000000-0002/stage"
    for directory in (orphan, kept):
        directory.mkdir(parents=True)
        (directory / "left.txt").write_text("from an earlier run")
    (kept.parent / ".keep").write_text("")

    def stopped(*arguments, **options):
        assert not tool._STOP.is_set(), "an explicit stop starts no further probe"
        outcome = run(*arguments, **options)
        if "check" in arguments[0] and "--list" not in arguments[0]:
            tool._STOP_REASON.append("SIGTERM")
            tool._STOP.set()
            return SimpleNamespace(returncode=-signal.SIGTERM, stdout="", stderr="session cancelled")
        return outcome

    result, evidence = tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                                   run=stopped, user=tool.CI_USER, home=home)
    assert result["cancelled"] == "SIGTERM" and result["check_result"]["exit_code"] == -signal.SIGTERM
    assert result["resources"]["ci_home_bytes_after"] is None
    assert "evidence" not in result and evidence != b"" and evidence.count(b"ci-results") == 0
    assert result["swept_orphans"] == ["1700000000-0001"]
    assert not orphan.exists() and kept.is_dir(), "a stage the owner kept is never swept"
    assert not (home / tool.RUNS / "1700000000-4242").exists()
    assert not (home / tool.RUNS / "active.lock").exists()


def test_ci_run_keeps_the_stage_only_when_asked(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    run, _ = fake_runner(tool)
    _, _ = tool.ci_run(options_for(tool, digest, keep=True), archive.read_bytes(), probe=probe_pinned,
                       run=run, user=tool.CI_USER, home=tmp_path / "home")
    kept = tmp_path / f"home/{tool.RUNS}/1700000000-4242"
    assert (kept / "stage").is_dir() and (kept / ".keep").is_file()
    assert not (kept / "export").exists() and not list(kept.glob("*.log")), "only the stage is kept"


@pytest.mark.parametrize("fault", [
    "success", "failed", "stopped", "refused", "denied", "renamed", "replaced", "orphan", "kept_export",
])
def test_cleanup_requires_verified_removal_before_admission_release(tool, tmp_path, committed, monkeypatch, fault):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    runs = home / tool.RUNS
    options = options_for(tool, digest, keep=fault == "kept_export")
    stage = runs / options["stage"]
    marker = runs / "active.lock"
    orphan = runs / "1700000000-0001"
    if fault == "orphan":
        orphan.mkdir(parents=True)
    target = orphan if fault == "orphan" else stage / "export" if options["keep"] else stage
    delegate, calls = fake_runner(tool, check_exit=int(fault == "failed"), listing="" if fault == "refused" else LISTING)
    moved = tmp_path / "moved"

    def run(command, **kwargs):
        result = delegate(command, **kwargs)
        if "call" in command and fault == "stopped":
            tool.request_stop(signal.SIGTERM)
        return result

    pack = tool.evidence_archive

    def replace_after_export(directory):
        evidence = pack(directory)
        stage.rename(moved)
        stage.mkdir()
        (stage / "unrelated").write_text("preserve")
        return evidence

    def unsuccessful(path, parent, fd):
        assert Path(path) == target and marker.is_file()
        assert fault != "replaced", "attempted to remove a replacement directory"
        assert os.path.samestat(os.fstat(parent), target.parent.lstat())
        assert os.path.samestat(os.fstat(fd), target.lstat())
        if fault == "denied":
            raise PermissionError("private diagnostic")
        if fault == "renamed":
            target.rename(moved)
        # Otherwise simulate silent failure, including a caller that suppresses removal errors.

    with monkeypatch.context() as patch:
        patch.setattr(tool, "remove_open_workspace", unsuccessful)
        if fault == "replaced":
            patch.setattr(tool, "evidence_archive", replace_after_export)
        with pytest.raises(tool.Refused, match="^admission_unavailable$") as problem:
            tool.ci_run(options, archive.read_bytes(), probe=probe_pinned, run=run, user=tool.CI_USER, home=home)
    assert problem.value.detail.startswith("cleanup_unsettled") and "private" not in problem.value.detail
    if fault == "stopped":
        assert "SIGTERM" in problem.value.detail
    if fault == "refused":
        assert "check_not_discovered" in problem.value.detail
    if fault == "orphan":
        assert not calls and not stage.exists()
    if options["keep"]:
        assert (stage / ".keep").is_file() and (stage / "stage").is_dir()
    if fault == "replaced":
        assert (stage / "unrelated").read_text() == "preserve" and (moved / "stage").is_dir()
    assert (moved if fault == "renamed" else target).is_dir()
    record = marker.read_bytes()
    assert record.splitlines()[1] == options["stage"].encode()
    assert competing_executor(marker) == "admission_unavailable" and marker.read_bytes() == record


def test_cleanup_sweep_preserves_unrelated_directories_and_all_keep_markers(tool, tmp_path):
    owned = tmp_path / "100-1"
    kept = tmp_path / "100-2"
    unknown = tmp_path / "unrelated"
    for directory in (owned, kept, unknown):
        directory.mkdir()
    (kept / ".keep").symlink_to("absent")
    assert tool.sweep_orphans(tmp_path, current="100-3") == [owned.name]
    assert not owned.exists() and (kept / ".keep").is_symlink() and unknown.is_dir()


@pytest.mark.parametrize("change", ["replace", "mark"])
def test_cleanup_late_change_preserves_the_replacement_or_keep_marker(tool, tmp_path, monkeypatch, change):
    stage = tmp_path / "100-1"
    stage.mkdir(mode=0o700)
    (stage / "source").mkdir()
    (stage / "source/input").write_text("original")
    changed = []
    exists = tool.entry_exists

    def change_after_check(path):
        present = exists(path)
        if path == stage / ".keep" and not changed:
            changed.append(True)
            if change == "replace":
                stage.rename(tmp_path / "moved")
                stage.mkdir()
                (stage / "source").mkdir()
                (stage / "source/input").write_text("unrelated")
            else:
                path.symlink_to("absent")
        return present

    identity = stage.lstat()
    monkeypatch.setattr(tool, "entry_exists", change_after_check)
    with pytest.raises(OSError):
        tool.remove_workspace(stage, identity)
    assert changed
    if change == "replace":
        assert (stage / "source/input").read_text() == "unrelated"
        assert (tmp_path / "moved/source/input").read_text() == "original"
    else:
        assert (stage / ".keep").is_symlink() and (stage / "source/input").read_text() == "original"


@pytest.mark.parametrize("change", ["replace", "mark"])
def test_cleanup_late_change_during_recursive_removal_stays_inside_the_open_root(tool, tmp_path, monkeypatch, change):
    stage = tmp_path / "100-1"
    (stage / "source").mkdir(parents=True)
    identity = stage.lstat()
    original = tool.shutil.rmtree

    def change_during_removal(name, *, dir_fd):
        assert name == "source" and os.path.samestat(os.fstat(dir_fd), identity)
        if change == "replace":
            stage.rename(tmp_path / "moved")
            (stage / "source").mkdir(parents=True)
            (stage / "source/input").write_text("unrelated")
        else:
            (stage / ".keep").touch()
        original(name, dir_fd=dir_fd)

    setattr(change_during_removal, "avoids_symlink_attacks", original.avoids_symlink_attacks)
    monkeypatch.setattr(tool.shutil, "rmtree", change_during_removal)
    with pytest.raises(OSError):
        tool.remove_workspace(stage, identity)
    if change == "replace":
        assert (stage / "source/input").read_text() == "unrelated" and (tmp_path / "moved").is_dir()
    else:
        assert (stage / ".keep").is_file()


def test_cleanup_covers_a_partial_stage_before_the_engine_probe(tool, tmp_path, committed, monkeypatch):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    run, calls = fake_runner(tool)

    def partial(data, expected, destination):
        destination.mkdir(parents=True)
        (destination / "first").write_bytes(b"partial")
        raise tool.Refused("unsafe_stage_member")

    monkeypatch.setattr(tool, "read_stage", partial)
    with pytest.raises(tool.Refused, match="^unsafe_stage_member$"):
        tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                    run=run, user=tool.CI_USER, home=home)
    assert not calls and not list((home / tool.RUNS).iterdir())


@pytest.mark.parametrize("silent", [False, True])
def test_cleanup_marker_failure_overrides_a_settled_refusal(tool, tmp_path, monkeypatch, silent):
    marker = tmp_path / "active.lock"

    def fail(name, *, dir_fd):
        assert name == marker.name
        if not silent:
            raise PermissionError("private diagnostic")

    with monkeypatch.context() as patch:
        patch.setattr(tool.os, "unlink", fail)
        with pytest.raises(tool.Refused, match="^admission_unavailable$") as problem:
            with tool.Admission(marker, stage="123-4"):
                raise tool.Refused("check_not_discovered")
    assert "private" not in str(problem.value.detail)
    assert marker.is_file() and competing_executor(marker) == "admission_unavailable"


def test_ci_run_refuses_below_the_free_space_floor(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    run, calls = fake_runner(tool)
    tool.FREE_FLOOR = 1 << 60
    home = tmp_path / "home"
    with pytest.raises(tool.Refused, match="insufficient_free_space"):
        tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned, run=run,
                    user=tool.CI_USER, home=home)
    assert not calls, "nothing reaches the engine below the floor"
    assert not (home / tool.RUNS / "1700000000-4242").exists()


def test_ci_run_refusals_clean_up_and_release_the_executor(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    home = tmp_path / "home"
    run, _ = fake_runner(tool)
    stage_bytes = archive.read_bytes()

    def wrong_engine(home, *, run):
        raise tool.Refused("engine_identity_mismatch", "0.21.12 linux/arm64")

    with tool.Admission(home / tool.RUNS / "active.lock", alive=lambda path: True):
        with pytest.raises(tool.Refused, match="executor_busy"):
            tool.ci_run(options_for(tool, digest), stage_bytes, probe=probe_pinned, run=run,
                        user=tool.CI_USER, home=home)
    assert not (home / tool.RUNS / "1700000000-4242").exists(), "a busy executor starts nothing"
    with pytest.raises(tool.Refused, match="not_ci_user"):
        tool.ci_run(options_for(tool, digest), stage_bytes, probe=probe_pinned, run=run,
                    user="someone-else", home=home)
    with pytest.raises(tool.Refused, match="stage_digest_mismatch"):
        tool.ci_run(options_for(tool, "0" * 64), stage_bytes, probe=probe_pinned, run=run,
                    user=tool.CI_USER, home=home)
    incomplete = archive_with([("dagger.json", b"{}", tarfile.REGTYPE)])
    with pytest.raises(tool.Refused, match="stage_layout_invalid"):
        tool.ci_run(options_for(tool, hashlib.sha256(incomplete).hexdigest()), incomplete,
                    probe=probe_pinned, run=run, user=tool.CI_USER, home=home)
    with pytest.raises(tool.Refused, match="engine_identity_mismatch"):
        tool.ci_run(options_for(tool, digest), stage_bytes, probe=wrong_engine, run=run,
                    user=tool.CI_USER, home=home)
    with pytest.raises(tool.Refused, match="invalid_request"):
        tool.ci_run(options_for(tool, digest, check="shard-9"), stage_bytes, probe=probe_pinned, run=run,
                    user=tool.CI_USER, home=home)
    (home / tool.RUNS / "1700000000-4242").mkdir(parents=True)
    with pytest.raises(tool.Refused, match="stage_id_reused"):
        tool.ci_run(options_for(tool, digest), stage_bytes, probe=probe_pinned, run=run,
                    user=tool.CI_USER, home=home)
    assert not (home / tool.RUNS / "active.lock").exists(), "every refusal releases admission"
    assert not list((home / tool.RUNS / "1700000000-4242").iterdir()), "a refused run keeps no staged files"


def test_ci_run_reports_a_failed_check_without_exporting_evidence(tool, tmp_path, committed):
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    run, calls = fake_runner(tool, check_exit=1, log="#1 ERROR shard-0 exited 1\n")
    result, evidence = tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                                   run=run, user=tool.CI_USER, home=tmp_path / "home")
    assert result["check_result"]["exit_code"] == 1 and "evidence" not in result
    assert result["check_log_tail"].endswith("shard-0 exited 1\n")
    tool.read_stage(evidence, hashlib.sha256(evidence).hexdigest(), tmp_path / "evidence")
    assert tool.tree_files(tmp_path / "evidence") == ["logs/check.log", "logs/list.log"]
    assert not any("call" in command for command, _ in calls)
    run, _ = fake_runner(tool, listing="Name                    Description\n"
                                  "dotfiles-ci:contracts   Publication and instruction contracts on the committed tree.\n"
                                  "dotfiles-ci:aggregate   runs shard-0 first, then the rest\n")
    with pytest.raises(tool.Refused, match="check_not_discovered"):
        tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned, run=run,
                    user=tool.CI_USER, home=tmp_path / "home")


def fake_lstat(tool, *, socket_mode=stat.S_IFSOCK | 0o600, home_mode=stat.S_IFDIR | 0o700,
              state_mode=stat.S_IFDIR | 0o700, run_mode=stat.S_IFDIR | 0o700, missing=False):
    """A private CI home seen through lstat: no real socket is needed to prove the policy."""
    home = Path("h")
    modes = {home: home_mode, home / tool.STATE: state_mode, home / tool.SOCKET: socket_mode}

    def lstat(path):
        path = Path(path)
        if path == home / tool.SOCKET and missing:
            raise FileNotFoundError(path)
        return os.stat_result((modes.get(path, run_mode), 1, 1, 1, os.getuid(), os.getgid(), 0, 0, 0, 0))

    return lstat


def test_engine_probe_requires_the_pinned_cli_sdk_engine_and_a_private_socket(tool):
    home = Path("h")
    pinned = "dagger v0.21.10 (image://x) linux/arm64/v8\n", "0.21.10 linux/arm64\n"

    def answering(cli: str, sdk: str):
        def run(command, **options):
            if command[1:] == ["version"]:
                return SimpleNamespace(returncode=0, stdout=cli, stderr="")
            return SimpleNamespace(returncode=0, stdout=sdk, stderr="")
        return run

    run, calls = fake_runner(tool)
    assert tool.probe_engine(home, run=run, lstat=fake_lstat(tool)) == {
        "cli": "0.21.10", "sdk": "0.21.10", "engine": "0.21.10", "platform": "linux/arm64"}
    assert [command[:2] for command, _ in calls] == [[str(home / tool.CLI), "version"],
                                                     [str(home / tool.SDK_PYTHON), "-I"]]
    assert calls[1][0][2:] == ["-c", tool.PROBE] and calls[1][1]["env"]["HOME"] == str(home)
    for reason, run in [
        ("cli_identity_mismatch", answering("dagger v0.21.12 (image://x) linux/arm64/v8\n", pinned[1])),
        ("cli_platform_mismatch", answering("dagger v0.21.10 (image://x) linux/amd64/v8\n", pinned[1])),
        ("engine_identity_mismatch", answering(pinned[0], "0.21.12 linux/arm64\n")),
        ("engine_identity_mismatch", answering(pinned[0], "0.21.10 linux/amd64\n")),
    ]:
        with pytest.raises(tool.Refused, match=reason):
            tool.probe_engine(home, run=run, lstat=fake_lstat(tool))
    # The socket policy is proved on its own: nothing about it reaches the engine.
    private = fake_lstat(tool)
    for reason, view in [
        ("engine_socket_missing", fake_lstat(tool, missing=True)),
        ("engine_socket_missing", fake_lstat(tool, socket_mode=stat.S_IFREG | 0o600)),
        ("engine_socket_missing", fake_lstat(tool, socket_mode=stat.S_IFLNK | 0o777)),
        ("engine_socket_exposed", fake_lstat(tool, state_mode=stat.S_IFDIR | 0o750)),
        ("engine_socket_exposed", fake_lstat(tool, home_mode=stat.S_IFDIR | 0o755)),
        ("engine_socket_exposed", fake_lstat(tool, run_mode=stat.S_IFDIR | 0o705)),
        ("engine_socket_exposed", fake_lstat(tool, state_mode=stat.S_IFLNK | 0o777)),
    ]:
        with pytest.raises(tool.Refused, match=reason):
            tool.probe_engine(home, run=run, lstat=view)
    assert tool.verify_socket(home, lstat=private) is None


@pytest.mark.parametrize("listing, target", [
    (LISTING, "dotfiles-ci:shard-0"),
    ("Name        Description\nshard-0     Partition 0 of the full suite on the committed tree\n", "shard-0"),
    ("\x1b[1mName\x1b[0m                    \x1b[1mDescription\x1b[0m\n" + LISTING.split("\n", 1)[1], "dotfiles-ci:shard-0"),
    ("Name   Description\nshard-03   other\nshard-0   Partition 0\n", "shard-0"),
])
def test_the_run_targets_the_name_the_cli_lists(tool, listing, target):
    assert tool.listed_check(listing, "shard-0") == target


@pytest.mark.parametrize("listing", [
    "",
    "Name   Description\n",
    "Name        Description\naggregate   runs shard-0 first, then the rest\n",  # a mention is not a row
    "Name   Description\nshard-03   Partition 3\n",  # a longer name is another check
    "Name   Description\nshard-0   Partition 0\ndotfiles-ci:shard-0   Partition 0\n",  # ambiguous
])
def test_nothing_runs_when_the_check_is_not_listed_once(tool, tmp_path, committed, listing):
    with pytest.raises(tool.Refused, match="check_not_discovered"):
        tool.listed_check(listing, "shard-0")
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    run, calls = fake_runner(tool, listing=listing)
    with pytest.raises(tool.Refused, match="check_not_discovered"):
        tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned, run=run,
                    user=tool.CI_USER, home=tmp_path / "home")
    runs = [command for command, _ in calls if command[4:5] == ["check"] and "--list" not in command]
    assert runs == [], "a check that was not discovered never runs"
    assert not (tmp_path / "home" / tool.RUNS / "active.lock").exists()


class HandoffStdout:
    """What the CI side writes: one line of text, then raw bytes."""

    def __init__(self):
        self.buffer = io.BytesIO()

    def write(self, text):
        self.buffer.write(text.encode())
        return len(text)

    def flush(self):
        pass


@pytest.mark.parametrize("fault", [None, "export_failed", "no_output", "empty_junit", "missing_manifest",
                                    "extra_file", "lost_archive", "changed_archive", "failed_handoff", "refused",
                                    "stop_export", "oversize_receipt", "pressure_on_return", "stop_under_pressure",
                                    "handoff_timeout", "stop_during_wait"])
def test_owner_and_ci_sides_agree_on_the_handoff_argument_vector(
        tool, tmp_path, committed, monkeypatch, capsys, fault):
    """Join both sides in one process: the argv the owner builds is the argv the CI side parses."""
    real_ci_run, real_stdin, real_stdout = tool.ci_run, sys.stdin, sys.stdout
    handlers = {number: signal.getsignal(number) for number in tool.SIGNAL_NAMES}
    seen = {}
    if fault == "oversize_receipt":
        monkeypatch.setattr(tool, "MAX_RECEIPT", 8192)

    class Handoff:
        """Stands in for `sudo -n -H -u ci-executor -- python3 -I -c <source> ...`."""

        def __init__(self, command, *, stdin, **options):
            assert command[:9] == ["sudo", "-n", "-H", "-u", tool.CI_USER, "--", tool.SYSTEM_PYTHON, "-I", "-c"], command[:9]
            source, ci_argv = command[9], command[10:]
            seen["source_is_this_file"] = source == SOURCE.read_text()
            seen["argv"] = ci_argv
            delegate, _ = fake_runner(tool)

            def run(argv, **kwargs):
                if fault == "refused" and "--list" in argv:
                    return tool.Outcome(1, "", "fixture")
                answer = delegate(argv, **kwargs)
                if "call" in argv:
                    output = Path(argv[-1])
                    if fault == "export_failed":
                        return tool.Outcome(1, "", "export failed")
                    if fault in ("missing_manifest", "no_output"):
                        (output / "manifest.json").unlink()
                    if fault == "no_output":
                        (output / "junit.xml").unlink()
                    if fault == "empty_junit":
                        (output / "junit.xml").write_bytes(b"")
                    if fault == "extra_file":
                        (output / "extra").write_bytes(b"unexpected")
                    if fault == "oversize_receipt":
                        (output / "manifest.json").write_bytes(b"x" * (tool.MAX_RECEIPT + 1))
                    if fault in ("stop_export", "stop_under_pressure"):
                        tool.request_stop(signal.SIGTERM)
                return answer
            home = tmp_path / "ci-home"
            monkeypatch.setattr(tool, "ci_run", lambda options, data: real_ci_run(
                options, data, probe=probe_pinned, run=run, user=tool.CI_USER, home=home))
            monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(stdin.read())))
            out = HandoffStdout()
            monkeypatch.setattr(sys, "stdout", out)
            self.owner_stop = signal.getsignal(signal.SIGHUP)
            seen["exit"] = tool.main(ci_argv)
            data = out.buffer.getvalue()
            if fault == "lost_archive":
                data = data.partition(b"\n")[0] + b"\n"
            if fault == "changed_archive":
                assert b"<testsuites/>" in data
                data = data.replace(b"<testsuites/>", b"<changedata/>")
            if fault in ("pressure_on_return", "stop_under_pressure"):
                # The result still fits. The owner can no longer accept the full export.
                unit = max(8192, tool.allocation_unit(tmp_path))
                monkeypatch.setattr(tool.shutil, "disk_usage", lambda path: SimpleNamespace(
                    free=tool.FREE_FLOOR + unit if path == tmp_path / "out" else 40 << 30))
            self.stdout, self.stderr = reply_stream(data), reply_stream()
            seen["home"] = home
            if fault == "handoff_timeout":
                monkeypatch.setattr(tool, "CHECK_TIMEOUT", 0)

        def send_signal(self, number):
            seen.setdefault("forwarded", []).append(number)

        def wait(self, *, timeout=None):
            if fault == "stop_during_wait":
                assert callable(self.owner_stop)
                self.owner_stop(signal.SIGHUP, None)
            return 1 if fault == "failed_handoff" else seen["exit"]

    def owner_run(command, **options):
        if command[0] == "uv":  # the fixture repository has no lockfile: export with the interpreter directly
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **options)

    try:
        args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(tmp_path / "out"), check="shard-0",
                               run_id="987654", attempt="1", base=None, keep=False)
        if fault == "refused":
            with pytest.raises(tool.Refused, match="^check_not_discovered$"):
                tool.owner(args, run=owner_run, popen=Handoff)
            assert seen["exit"] == 1 and not (seen["home"] / tool.RUNS / "active.lock").exists()
            return
        result = tool.owner(args, run=owner_run, popen=Handoff)
    finally:
        monkeypatch.setattr(sys, "stdin", real_stdin)
        monkeypatch.setattr(sys, "stdout", real_stdout)
        for number, handler in handlers.items():
            signal.signal(number, handler)

    argv = seen["argv"]
    assert seen["source_is_this_file"] and seen["exit"] == 0
    assert argv[:2] == ["--as-ci", "run"] and argv[2] == "--stage" and argv[4] == "--stage-sha256"
    assert re.fullmatch(r"[0-9]+-[0-9]+", argv[3]) and re.fullmatch(r"[0-9a-f]{64}", argv[5])
    assert argv[6:] == ["--check", "shard-0"]
    assert result["status"] == "completed" and result["check_result"]["exit_code"] == 0
    assert result["engine"]["platform"] == "linux/arm64" and result["run"]["run_id"] == "987654"
    assert result["composed"]["commit"] == committed.head
    assert json.loads((tmp_path / "out/result.json").read_bytes()) == result
    assert not (seen["home"] / tool.RUNS / argv[3]).exists(), "the CI side left nothing behind"
    monkeypatch.setattr(tool, "owner", lambda args: result)
    assert tool.main(["--check", "shard-0", "--run-id", "987654", "--output", "out"]) == int(fault is not None)
    assert json.loads(capsys.readouterr().err) == result
    if fault:
        if fault == "handoff_timeout":
            assert seen["forwarded"] == [signal.SIGTERM]
            assert result["evidence_error"] == "check_timed_out" and result["cancelled"] is None
        elif fault == "stop_during_wait":
            assert result["evidence_error"] == "incomplete_evidence" and result["cancelled"] is None
        elif fault in ("pressure_on_return", "stop_under_pressure"):
            assert result["evidence_error"] == "insufficient_free_space"
            assert result["cancelled"] == ("SIGTERM" if fault == "stop_under_pressure" else None)
        elif fault == "stop_export":
            assert result["cancelled"] == "SIGTERM"
        elif fault == "export_failed":
            assert result["evidence"]["exit_code"] == 1
        else:
            assert result["evidence_error"] == "incomplete_evidence"
        if fault in ("changed_archive", "extra_file", "oversize_receipt", "pressure_on_return", "stop_under_pressure"):
            assert not (tmp_path / "out/evidence").exists()
        return
    assert stat.S_IMODE((tmp_path / "out").stat().st_mode) == 0o700
    assert tool.tree_files(tmp_path / "out/evidence") == [
        "ci-results/pytest-3.14-0.83.0-0/junit.xml", "ci-results/pytest-3.14-0.83.0-0/manifest.json",
        "logs/check.log", "logs/export.log", "logs/list.log"]
    # The CI side refuses its own missing arguments before touching anything.
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(b"")))
    with pytest.raises(SystemExit) as stopped:
        tool.main(["--as-ci", "run", "--check", "shard-0"])
    assert stopped.value.code == 2


@pytest.mark.parametrize("layout", ["existing", "alias", "parent_alias"])
def test_owner_requires_a_new_private_output_before_snapshot(tool, committed, tmp_path, layout):
    parent = tmp_path / "results"
    parent.mkdir()
    output = parent
    if layout != "existing":
        output = tmp_path / "redirect"
        output.symlink_to(parent, target_is_directory=True)
        if layout == "parent_alias":
            output = output / "run"

    def git_only(command, **kwargs):
        assert command[0] == "git", "started preparing a snapshot outside the new private output"
        return subprocess.run(command, **kwargs)

    args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(output), check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    with pytest.raises(tool.Refused, match="^output_exists$"):
        tool.owner(args, run=git_only)
    assert not list(parent.iterdir())


def test_owner_shares_the_runner_budget_admission_before_starting(tool, committed, tmp_path, monkeypatch):
    """The executor owner queues behind the runner's host-wide Budget: one admission owner."""
    from continuous_validation import runner
    root = tmp_path / "shared-budget"
    monkeypatch.setattr(tool, "admission_root", lambda: root)
    monkeypatch.setattr(tool, "shared_admission", lambda: tool._SharedAdmission(tool.admission_root()))
    monkeypatch.setattr(tool, "ADMISSION_TIMEOUT_SECONDS", 0.1)
    started = []
    monkeypatch.setattr(tool, "_owner_admitted", lambda *args, **kwargs: started.append(True))
    args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(tmp_path / "out"), check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    with runner.Budget(root).slot("expensive"):
        with pytest.raises(tool.Refused, match="executor_busy"):
            tool.owner(args, run=subprocess.run)
    assert started == []
    tool.owner(args, run=subprocess.run)
    assert started == [True]
    with runner.Budget(root).slot("expensive", timeout=0.1):
        pass  # released admission is reusable by the next owner
    with tool._SharedAdmission(root):
        with pytest.raises(runner.Deferred):
            with runner.Budget(root).slot("expensive", timeout=0.1):
                raise AssertionError("one host-wide expensive slot is already held")


@pytest.mark.parametrize("change,reason", [
    ("head", "checkout_head_differs"), ("helper", "checkout_not_clean"),
    ("origin", "checkout_origin_differs"), ("base", "checkout_base_differs"),
    ("missing_base", "commit_unresolved"),
])
def test_queued_candidate_refuses_drift_before_export(tool, committed, tmp_path, monkeypatch, change, reason):
    from contextlib import contextmanager

    committed.git("branch", "baseline")
    committed.git("commit", "--allow-empty", "-m", "Candidate")
    entered = []

    @contextmanager
    def waiting():
        entered.append(True)
        if change == "head":
            committed.git("commit", "--allow-empty", "-m", "Later demand")
        elif change == "helper":
            (committed.path / "tests/ci_shard.py").write_text("# edited while queued\n")
        elif change == "origin":
            committed.git("remote", "set-url", "origin", "https://github.com/example/other.git")
        elif change == "base":
            committed.git("update-ref", "refs/heads/baseline", "HEAD", committed.head)
        yield SimpleNamespace()

    def git_only(command, **kwargs):
        assert command[0] == "git", "the candidate changed while queued"
        return subprocess.run(command, **kwargs)

    monkeypatch.setattr(tool, "shared_admission", waiting)
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="full",
                           run_id="987654", attempt="1", base="absent" if change == "missing_base" else "baseline",
                           keep=False)
    with pytest.raises(tool.Refused, match=f"^{reason}$"):
        tool.owner(args, run=git_only, popen=lambda *a, **kw: pytest.fail("unexpected handoff"))
    assert entered == ([] if change == "missing_base" else [True])
    assert not args.output.exists()


def test_queued_candidate_pins_base_and_keeps_late_result_on_original_attempt(tool, committed, tmp_path, monkeypatch):
    from contextlib import contextmanager

    committed.git("branch", "baseline")
    committed.git("commit", "--allow-empty", "-m", "Candidate")
    head = committed.git("rev-parse", "HEAD")
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base="baseline", keep=False)
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "unrelated"))
    monkeypatch.setenv("GIT_NO_REPLACE_OBJECTS", "0")
    program = tmp_path / "executor.py"
    program.write_text("# original owner\n")
    monkeypatch.setattr(tool, "__file__", str(program))

    @contextmanager
    def waiting():
        program.write_text("# later owner\n")
        yield SimpleNamespace()

    monkeypatch.setattr(tool, "shared_admission", waiting)

    def export(command, **kwargs):
        assert "GIT_DIR" not in kwargs["env"] and kwargs["env"]["GIT_NO_REPLACE_OBJECTS"] == "1"
        if command[0] != "uv":
            return subprocess.run(command, **kwargs)
        assert command[command.index("--commit") + 1] == head
        assert command[command.index("--base") + 1] == committed.head
        committed.git("update-ref", "refs/heads/baseline", head, committed.head)
        return subprocess.run([sys.executable, str(ROOT / "tests/ci_shard.py"),
                               *command[command.index("snapshot"):]], **kwargs)

    class Reply:
        def __init__(self, command, *, stdin, **_):
            assert command[command.index("-c") + 1] == "# original owner\n"
            with tarfile.open(fileobj=stdin) as archive:
                stream = archive.extractfile("snapshot/snapshot.json")
                assert stream is not None
                exported = json.load(stream)
                assert exported["base"] == committed.head and exported["commit"] == head
            stdin.seek(0)
            answer = completed_answer(command, stdin)
            answer["cancelled"] = None
            answer["check_result"]["exit_code"] = 1
            committed.git("commit", "--allow-empty", "-m", "Newer demand")
            self.stdout, self.stderr = reply_stream(tool.canonical(answer)), reply_stream()

        def wait(self, *, timeout=None):
            return 0

    result = tool.owner(args, run=export, popen=Reply)
    assert args.base == "baseline" and committed.git("rev-parse", "HEAD") != head
    assert result["commit"] == head and result["run"]["attempt"] == "1"
    assert result["check_result"]["exit_code"] == 1 and result["cancelled"] is None
    assert result["composed"]["base"] == committed.head
    assert json.loads((args.output / "result.json").read_bytes()) == result


@pytest.mark.parametrize("change", [
    "repository", "commit", "tree", "parents", "base", "base_tree", "manifest_digest", "report_tree",
    "report_files", "missing_digest", "duplicate", "extra_path", "source_bytes", "mode", "rewritten_source", "module",
])
def test_queued_candidate_verifies_export_against_git_before_handoff(tool, committed, tmp_path, change):
    committed.git("commit", "--allow-empty", "-m", "Candidate")
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=committed.head, keep=False)

    def export(command, **kwargs):
        if command[0] != "uv":
            return subprocess.run(command, **kwargs)
        response = subprocess.run([sys.executable, str(ROOT / "tests/ci_shard.py"),
                                   *command[command.index("snapshot"):]], **kwargs)
        assert response.returncode == 0
        report = json.loads(response.stdout)
        path = Path(report["snapshot"])
        manifest = json.loads(path.read_bytes())
        original_size = path.stat().st_size
        source = path.parent / "source"
        name = ".github/ci/dagger/uv.lock" if change == "module" else "pyproject.toml"
        file = source / name
        if change == "repository":
            manifest[change] = "example/another"
        elif change in ("commit", "tree", "base", "base_tree"):
            manifest[change] = "f" * 40
        elif change == "parents":
            manifest["parents"] = ["f" * 40]
        elif change == "extra_path":
            (source / "unexpected").write_bytes(b"x")
        elif change == "mode":
            file.chmod(0o755)
        elif change in ("source_bytes", "rewritten_source", "module"):
            file.write_bytes(b"x" * file.stat().st_size)
            if change != "source_bytes":
                entry, = [row for row in manifest["files"] if row["path"] == name]
                entry["sha256"] = tool.digest_bytes(file.read_bytes())
        path.write_bytes(tool.canonical(manifest))
        assert path.stat().st_size == original_size
        report["snapshot_sha256"] = tool.digest_bytes(path.read_bytes())
        if change == "manifest_digest":
            report["snapshot_sha256"] = "f" * 64
        if change == "report_tree":
            report["tree"] = "f" * 40
        if change == "report_files":
            report["files"] += 1
        if change == "missing_digest":
            del report["snapshot_sha256"]
        response.stdout = json.dumps(report)
        if change == "duplicate":
            response.stdout = '{"files":0,' + response.stdout[1:]
        return response

    with pytest.raises(tool.Refused, match="^snapshot_failed$"):
        tool.owner(args, run=export, popen=lambda *a, **kw: pytest.fail("unproven candidate reached handoff"))
    assert not list(args.output.iterdir())


def test_queued_candidate_checks_the_helper_before_running_it(tool, committed, tmp_path):
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out",
                           check="full", run_id="987654", attempt="1", base=None, keep=False)

    def git_only(command, **kwargs):
        assert command[0] == "git", "ran a helper changed during the capacity check"
        response = subprocess.run(command, **kwargs)
        if "ls-tree" in command:
            helper = committed.path / "tests/ci_shard.py"
            helper.write_bytes(b"#" * helper.stat().st_size)
        return response

    with pytest.raises(tool.Refused, match="^checkout_not_clean$"):
        tool.owner(args, run=git_only)
    assert not args.output.exists()


def test_queued_candidate_requires_the_checkout_root(tool, committed):
    with pytest.raises(tool.Refused, match="^checkout_unreadable$"):
        tool.owner_checkout(committed.path / "tests", committed.head)
    with pytest.raises(tool.Refused, match="^checkout_unreadable$"):
        tool.owner(SimpleNamespace(checkout=committed.path / "missing"))


def test_queued_candidate_refuses_a_changed_manifest_at_composition(tool, committed, tmp_path):
    snapshot = tmp_path / "snapshot"
    report = snapshot_of(committed.path, snapshot)
    path = snapshot / "snapshot.json"
    path.write_bytes(path.read_bytes().replace(b"example/project", b"example/another"))
    with pytest.raises(tool.Refused, match="^snapshot_failed$"):
        tool.compose_stage(snapshot, tmp_path / "stage", "987654", "1", report["snapshot_sha256"])
    assert not (tmp_path / "stage").exists()


def test_missing_budget_owner_refuses_admission(tool, tmp_path, monkeypatch):
    for spec in (None, SimpleNamespace(loader=None)):
        monkeypatch.setattr(importlib.util, "spec_from_file_location", lambda *args: spec)
        with pytest.raises(tool.Refused, match="^admission_unavailable$"):
            with tool._SharedAdmission(tmp_path):
                pytest.fail("missing admission owner")


@pytest.mark.parametrize("phase", ["price", "export", "verified", "pack", "handoff", "unreadable", "indeterminate"])
def test_owner_preparation_cancel_prevents_handoff(tool, tmp_path, committed, monkeypatch, phase):
    """A controller may withdraw a request, including while the owner is staging it."""
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    events = []
    handlers = {n: signal.getsignal(n) for n in tool.SIGNAL_NAMES}

    def cancel():
        if not events or events[-1] != phase:
            return False
        if phase == "unreadable":
            raise OSError("private controller failure")
        return None if phase == "indeterminate" else True

    def follow(name, label):
        original = getattr(tool, name)

        def observe(*a, **kw):
            answer = original(*a, **kw)
            events.append(label)
            return answer

        monkeypatch.setattr(tool, name, observe)

    follow("snapshot_budget", "price")
    follow("verified_export", "verified")
    follow("write_stage", "pack")
    check = tool.check_runtime_space

    def capacity(uid):
        check(uid)
        if "pack" in events:
            events.append("handoff")

    monkeypatch.setattr(tool, "check_runtime_space", capacity)

    def run(command, **kw):
        if command[0] == "git":
            return subprocess.run(command, **kw)
        assert command[0] == "uv"
        answer = subprocess.run([sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]], **kw)
        assert not answer.returncode
        events.append(phase if phase in ("unreadable", "indeterminate") else "export")
        return answer

    with pytest.raises(tool.Refused, match="^cancelled$") as stopped:
        tool.owner(args, run=run, cancel=cancel, popen=lambda *a, **kw: pytest.fail("revoked request reached transport"))
    assert stopped.value.detail is None and events[-1] == phase
    assert not args.output.exists() or not list(args.output.iterdir())
    assert handlers == {n: signal.getsignal(n) for n in tool.SIGNAL_NAMES}


@pytest.mark.parametrize("phase", ["price", "launch", "pack", "opening_archive"])
def test_owner_preparation_signal_stops_before_handoff(tool, tmp_path, committed, monkeypatch, phase):
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    handlers = {n: signal.getsignal(n) for n in tool.SIGNAL_NAMES}
    stops = []

    def stop():
        assert isinstance(signal.getsignal(signal.SIGHUP), tool.StopRequest)
        stops.append(phase)
        os.kill(os.getpid(), signal.SIGHUP)

    def run(command, **kw):
        if phase == "price" and "ls-tree" in command:
            stop()
        if command[0] == "uv":
            if phase == "launch":
                stop()
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **kw)

    write = tool.write_stage

    def pack(*a, **kw):
        digest = write(*a, **kw)
        if phase == "pack":
            stop()
        return digest

    def opening(path, mode, *a, **kw):
        if phase == "opening_archive" and Path(path).name == "stage.tar" and mode == "rb":
            stop()
        return open(path, mode, *a, **kw)

    monkeypatch.setattr(tool, "write_stage", pack)
    monkeypatch.setattr(tool, "open", opening, raising=False)
    with pytest.raises(tool.Refused, match="^cancelled$") as stopped:
        tool.owner(args, run=run, popen=lambda *a, **kw: pytest.fail("launched after a stop"))
    assert stops == [phase] and stopped.value.detail == "SIGHUP"
    assert not args.output.exists() or not list(args.output.iterdir())
    assert handlers == {n: signal.getsignal(n) for n in tool.SIGNAL_NAMES}


@pytest.mark.parametrize("fault", ["lost_handle", "survivor", "startup_stop", "revoked", "timeout", "overflow", "invalid_output"])
def test_owner_preparation_tracks_the_export_process_group(tool, tmp_path, committed, monkeypatch, fault):
    """Only a confirmed exit allows removal of the workspace the exporter was using."""
    from contextlib import nullcontext

    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    admission = SimpleNamespace()
    monkeypatch.setattr(tool, "shared_admission", lambda: nullcontext(admission))
    monkeypatch.setattr(tool, "GRACE_SECONDS", 0.1)
    monkeypatch.setattr(tool, "SETTLE_SECONDS", 0.3)
    monkeypatch.setattr(tool, "MAX_LOG", 256)
    original = subprocess.Popen
    release, child_id = tmp_path / "release", tmp_path / "child"
    handlers = {n: signal.getsignal(n) for n in tool.SIGNAL_NAMES}
    started = []
    helper = """import pathlib, sys, time
deadline = time.monotonic() + 8
while not pathlib.Path(sys.argv[1]).exists() and time.monotonic() < deadline:
    time.sleep(0.02)
"""
    leader = """import os, pathlib, subprocess, sys, time
case, source, release, child_id = sys.argv[1:]
if case == 'survivor':
    child = subprocess.Popen([sys.executable, '-IB', '-c', source, release],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pathlib.Path(child_id).write_text(str(child.pid))
if case in ('startup_stop', 'revoked', 'timeout'):
    os.close(1)
    os.close(2)
    time.sleep(6)
if case == 'overflow':
    os.write(2, b'x' * 257)
if case == 'invalid_output':
    os.write(1, b'\\xff')
"""

    def start(command, **kw):
        if command[0] == "git":
            return original(command, **kw)
        assert command[0] == "uv" and not started
        if fault == "lost_handle":
            raise OSError("private launch detail")
        assert kw.get("start_new_session") and Path(kw["cwd"]) == committed.path
        process = original([sys.executable, "-IB", "-c", leader, fault, helper, str(release), str(child_id)], **kw)
        started.append(process)
        if fault == "startup_stop":
            assert isinstance(signal.getsignal(signal.SIGINT), tool.StopRequest)
            os.kill(os.getpid(), signal.SIGINT)
        return process

    monkeypatch.setattr(subprocess, "Popen", start)
    if fault == "timeout":
        capture = tool.capture_output

        def shortened(process, timeout, cancel):
            assert timeout == 1800
            return capture(process, 0.2, cancel)

        monkeypatch.setattr(tool, "capture_output", shortened)
    uncertain = fault in ("lost_handle", "survivor")
    reason = {"startup_stop": "cancelled", "revoked": "cancelled", "overflow": "evidence_too_large",
              "invalid_output": "snapshot_failed", "timeout": "check_timed_out"}.get(fault, "cancellation_unsettled")
    options = {"cancel": lambda: bool(started)} if fault == "revoked" else {}
    try:
        with pytest.raises(tool.Refused, match=f"^{reason}$") as refused:
            tool.owner(args, popen=lambda *a, **kw: pytest.fail("invalid export reached transport"), **options)
        assert refused.value.detail == ("SIGINT" if fault == "startup_stop" else None)
        assert len(started) == int(fault != "lost_handle")
        assert all(p.returncode is not None and p.stdout.closed and p.stderr.closed for p in started)
        assert not (args.output / "result.json").exists() and admission.scratch_pending == uncertain
        assert len(list(args.output.glob(".stage-*"))) == int(uncertain)
        if fault == "survivor":
            assert running(int(child_id.read_text())) and os.getpgid(int(child_id.read_text())) == started[0].pid
        assert handlers == {n: signal.getsignal(n) for n in tool.SIGNAL_NAMES}
    finally:
        release.touch()
        for process in started:
            process.wait(timeout=8)
        if child_id.exists():
            deadline = time.monotonic() + 4
            while running(int(child_id.read_text())) and time.monotonic() < deadline:
                time.sleep(0.02)
            assert not running(int(child_id.read_text()))


@pytest.mark.parametrize("fault", ["unexpected", "cancelled", "timeout"])
def test_owner_preparation_unconfirmed_producer_keeps_scratch(tool, tmp_path, committed, monkeypatch, fault):
    from contextlib import nullcontext

    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    admission = SimpleNamespace()
    monkeypatch.setattr(tool, "shared_admission", lambda: nullcontext(admission))
    failure = {"unexpected": RuntimeError("export failed"), "timeout": subprocess.TimeoutExpired("uv", 1800),
               "cancelled": tool.Refused("cancelled")}[fault]

    def export(command, **kwargs):
        if command[0] == "uv":
            raise failure
        return subprocess.run(command, **kwargs)

    with pytest.raises(RuntimeError if fault == "unexpected" else tool.Refused) as raised:
        tool.owner(args, run=export, popen=lambda *a, **kw: pytest.fail("unsettled producer reached transport"))
    if fault == "timeout":
        assert str(raised.value) == "cancellation_unsettled"
    else:
        assert raised.value is failure
    assert admission.export_pending and admission.scratch_pending
    assert len(list(args.output.glob(".stage-*"))) == 1 and not (args.output / "result.json").exists()


@pytest.mark.parametrize("change,reason", [("head", "checkout_head_differs"), ("origin", "checkout_origin_differs"),
                                           ("helper", "checkout_not_clean"), ("archive", "stage_digest_mismatch")])
def test_owner_preparation_rechecks_staged_inputs_before_handoff(tool, tmp_path, committed, monkeypatch, change, reason):
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    write = tool.write_stage

    def pack(stage, archive):
        digest = write(stage, archive)
        if change == "head":
            committed.git("commit", "--allow-empty", "-m", "A newer candidate")
        elif change == "origin":
            committed.git("remote", "set-url", "origin", "https://github.com/example/other.git")
        elif change == "helper":
            (committed.path / "tests/ci_shard.py").write_text("# replaced during export\n")
        else:
            with archive.open("r+b") as stream:
                stream.write(b"!")
        return digest

    def run(command, **kwargs):
        if command[0] == "uv":
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **kwargs)

    monkeypatch.setattr(tool, "write_stage", pack)
    with pytest.raises(tool.Refused, match=f"^{reason}$"):
        tool.owner(args, run=run, popen=lambda *a, **kw: pytest.fail("transferred a changed candidate"))
    assert not list(args.output.iterdir())


@pytest.mark.parametrize("change", [
    "module", "module_source", "source", "mode", "module_mode", "manifest", "run", "extra", "missing",
    "during_copy", "header", "padding", "trailer", "truncated", "appended",
])
def test_immutable_stage_checks_the_actual_archive_against_the_admitted_commit(
        tool, tmp_path, committed, monkeypatch, change):
    """A digest of the packed file alone cannot establish which commit or attempt it contains."""
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=committed.head, keep=False)
    original = tool.write_stage
    changed = []

    def pack(stage, archive):
        module = stage / "src/dotfiles_ci/main.py"
        source = stage / "source/dot_local/bin/executable_sample"
        if change in ("module", "module_source", "source"):
            target = {"module": module, "module_source": stage / "source/.github/ci/dagger/src/dotfiles_ci/main.py",
                      "source": source}[change]
            target.write_bytes(b"!" * target.stat().st_size)
        elif change == "mode":
            source.chmod(0o644)
        elif change == "module_mode":
            module.chmod(0o755)
        elif change == "manifest":
            path = stage / "snapshot/snapshot.json"
            path.write_bytes(path.read_bytes().replace(b"example/project", b"example/another"))
        elif change == "run":
            path = stage / "snapshot/run.json"
            path.write_bytes(tool.canonical(dict(json.loads(path.read_bytes()), attempt="2")))
        elif change == "extra":
            (stage / "source/untracked").touch()
        elif change == "missing":
            source.unlink()
        elif change == "during_copy":
            add = tarfile.TarFile.addfile

            def substitute(tar, info, fileobj=None):
                if info.name == "src/dotfiles_ci/main.py":
                    # Only the bytes in the archive change. Both surrounding tree walks see the original.
                    fileobj = io.BytesIO(b"!" * info.size)
                    changed.append(info.name)
                return add(tar, info, fileobj)

            monkeypatch.setattr(tarfile.TarFile, "addfile", substitute)
        original(stage, archive)
        if change in ("header", "padding", "trailer", "truncated", "appended"):
            data = bytearray(archive.read_bytes())
            with tarfile.open(archive, "r:") as tar:
                member = tar.getmember("src/dotfiles_ci/main.py")
            if change == "header":
                # A valid GNU header, including its checksum, with an unexpected executable bit.
                member.mode = 0o755
                data[member.offset:member.offset_data] = member.tobuf(tarfile.GNU_FORMAT)
            elif change == "truncated":
                data.pop()
            elif change == "appended":
                data.extend(bytes(tarfile.RECORDSIZE))
            else:
                data[member.offset_data + member.size if change == "padding" else -1] = 1
            archive.write_bytes(data)
        changed.append(change)
        return hashlib.sha256(archive.read_bytes()).hexdigest()

    def export(command, **kwargs):
        if command[0] == "uv":
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **kwargs)

    monkeypatch.setattr(tool, "write_stage", pack)
    with pytest.raises(tool.Refused, match="^stage_digest_mismatch$") as failure:
        tool.owner(args, run=export, popen=lambda *a, **kw: pytest.fail("changed bytes reached transport"))
    assert changed == (["src/dotfiles_ci/main.py", change] if change == "during_copy" else [change])
    assert failure.value.detail is None and not list(args.output.iterdir())


def test_immutable_stage_streams_the_priced_gnu_archive_and_rewinds_for_transport(tool, tmp_path, committed):
    # Exercise empty files, long GNU headers and cancellation inside a multi-chunk payload.
    (committed.path / "empty").touch()
    (committed.path / ("é" * 60)).write_bytes(b"x" * ((1 << 20) + 1))
    committed.git("add", ".")
    committed.git("commit", "-m", "Long name and empty blob")
    args = SimpleNamespace(run_id="987654", attempt="1", base=None)
    head = committed.git("rev-parse", "HEAD")
    plan = tool.snapshot_budget(committed.path, head, "example/project", tmp_path, args, run=subprocess.run)
    _, composed, archive, digest = stage_for(tool, tmp_path, committed)
    run = {"run_id": args.run_id, "attempt": args.attempt, "snapshot_sha256": composed["snapshot_sha256"]}
    with archive.open("rb", buffering=0) as stream:
        tool.verify_handoff_stream(stream, digest, tool.StopRequest(), plan, run)
        assert stream.tell() == 0 and hashlib.file_digest(stream, "sha256").hexdigest() == digest
        stream.seek(0)
        with pytest.raises(tool.Refused, match="^cancelled$"):
            tool.verify_handoff_stream(stream, digest, tool.StopRequest(lambda: stream.tell() >= 1 << 20), plan, run)
        assert 1 << 20 <= stream.tell() < archive.stat().st_size


@pytest.mark.parametrize("change", ["existing", "archive_link", "member_link", "hardlink"])
def test_immutable_stage_refuses_replacement_paths(tool, tmp_path, monkeypatch, change):
    stage = tmp_path / "stage"
    stage.mkdir()
    member = stage / "file"
    member.write_bytes(b"expected")
    other = tmp_path / "other"
    other.write_bytes(b"retained")
    archive = tmp_path / "stage.tar"
    if change == "existing":
        archive.write_bytes(b"retained")
    elif change == "archive_link":
        archive.symlink_to(other)
    else:
        scan = tool.tree_files

        def replaced(root):
            names = scan(root)
            member.unlink()
            if change == "member_link":
                member.symlink_to(other)
            else:
                member.hardlink_to(other)
            return names

        monkeypatch.setattr(tool, "tree_files", replaced)
    with pytest.raises(tool.Refused, match="^unsafe_stage_path$"):
        tool.write_stage(stage, archive)
    assert other.read_bytes() == b"retained"
    if change in ("existing", "archive_link"):
        assert archive.read_bytes() == b"retained"


@pytest.mark.parametrize("change", ["extra", "size", "mode", "alias"])
def test_immutable_stage_composes_only_verified_module_entries(tool, committed, tmp_path, change):
    snapshot = tmp_path / "snapshot"
    report = snapshot_of(committed.path, snapshot)
    module = snapshot / "source/.github/ci/dagger/src/dotfiles_ci/main.py"
    if change == "extra":
        module.with_name("another.py").touch()
    elif change == "size":
        module.write_bytes(b"x" * 4096)
    elif change == "mode":
        module.chmod(0o755)
    else:
        module.unlink()
        module.symlink_to(committed.path / ".github/ci/dagger/src/dotfiles_ci/main.py")
    stage = tmp_path / "stage"
    with pytest.raises(tool.Refused, match="^(module_files_differ_from_commit|stage_contains_link)$"):
        tool.compose_stage(snapshot, stage, "987654", "1", report["snapshot_sha256"])
    assert not (stage / "src/dotfiles_ci/main.py").exists()
    assert not (stage / "src/dotfiles_ci/another.py").exists()


@pytest.mark.parametrize("reply", ["cancellation_unsettled", "cancelled", "check_timed_out",
                                   "admission_unavailable", "new_unclassified", "check_not_discovered",
                                   "missing", "truncated", "unexpected", "read_error", "duplicate", "stderr_overflow",
                                   "interrupted_wait",
                                   "refused_stage", "refused_check", "refused_digest", "refused_tail", "refused_exit",
                                   "stage", "check", "run_id", "attempt", "snapshot_sha256"])
def test_shared_budget_keeps_unknown_completions_charged(tool, tmp_path, committed, monkeypatch, reply):
    from continuous_validation import runner
    root = tmp_path / "budget"
    monkeypatch.setattr(tool, "shared_admission", lambda: tool._SharedAdmission(root))
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    refusals = {"cancellation_unsettled", "cancelled", "check_timed_out", "admission_unavailable",
                "new_unclassified", "check_not_discovered"}

    def owner_run(command, **options):
        if command[0] == "uv":
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **options)

    class Handoff:
        def __init__(self, command, *, stdin, **kwargs):
            response = {"schema_version": 1, "status": "refused", "reason": "cancelled", "detail": None,
                        "stage": command[command.index("--stage") + 1], "check": args.check,
                        "stage_sha256": command[command.index("--stage-sha256") + 1]}
            if reply in refusals:
                response["reason"] = reply
            if reply in ("refused_stage", "refused_check", "refused_digest"):
                response[{"refused_stage": "stage", "refused_check": "check",
                          "refused_digest": "stage_sha256"}[reply]] = "different"
            if reply in ("stage", "check", "run_id", "attempt", "snapshot_sha256"):
                response = completed_answer(command, stdin)
                target = response if reply in ("stage", "check") else response["run"]
                target[reply] = "different"
            if reply == "unexpected":
                response.update(status="failed", reason="RuntimeError")
            data = json.dumps(response).encode() + b"\n"
            if reply == "duplicate":
                data = b'{"reason":"cancellation_unsettled",' + data[1:]
            if reply == "refused_tail":
                data += b'{"status":"failed"}\n'
            if reply == "stderr_overflow":
                monkeypatch.setattr(tool, "MAX_LOG", 16)
            self.stdout = reply_stream({"missing": b"", "truncated": b'{"status":'}.get(reply, data))
            self.stderr = reply_stream(b"x" * 17 if reply == "stderr_overflow" else b"")

        def send_signal(self, number):
            assert number == signal.SIGTERM

        def wait(self, *, timeout=None):
            if reply == "interrupted_wait":
                raise KeyboardInterrupt
            if reply == "read_error":
                raise OSError("unconfirmed handoff")
            return 0 if reply == "refused_exit" else 1

    reason = reply if reply in refusals else "ci_phase_refused"
    refusal = pytest.raises(KeyboardInterrupt) if reply == "interrupted_wait" else pytest.raises(
        tool.Refused, match=f"^{reason}$")
    with refusal:
        tool.owner(args, run=owner_run, popen=Handoff)
    assert not (args.output / "result.json").exists()
    entries = runner.read_private(root / "index.json")["entries"]
    if reason in ("cancellation_unsettled", "ci_phase_refused", "admission_unavailable", "new_unclassified"):
        entry, = entries
        assert (entry["target"], entry["class"], entry["state"]) == ("local", "expensive", "unknown")
        with pytest.raises(runner.ValidationError, match="^admission_completion_unknown$"):
            with runner.Budget(root).slot("expensive", timeout=0.1):
                pytest.fail("the unknown execution lost its slot")
        with pytest.raises(tool.Refused, match="^executor_busy$") as busy:
            with tool._SharedAdmission(root):
                pytest.fail("the executor bypassed an unknown completion")
        assert busy.value.detail is not None and "admission_completion_unknown" in busy.value.detail
        assert str(root) not in busy.value.detail
        assert runner.read_private(root / "index.json")["entries"] == entries
        assert (root / (entry["token"] + ".lease")).is_file()
    else:
        assert not entries
        with runner.Budget(root).slot("expensive", timeout=0.1):
            pass


@pytest.mark.parametrize("fault", ["proxy", "scratch", "scratch_before_launch"])
def test_shared_budget_cleanup_uncertainty_holds_the_original_lease(tool, tmp_path, committed, monkeypatch, fault):
    from continuous_validation import runner
    root = tmp_path / "budget"
    monkeypatch.setattr(tool, "shared_admission", lambda: tool._SharedAdmission(root))
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    starts = []
    reservations = []

    def export(command, **kwargs):
        if command[0] == "uv":
            reservations.extend(runner.read_private(root / "index.json")["entries"])
            if fault == "scratch_before_launch":
                return tool.Outcome(1, "", "")
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **kwargs)

    def start(command, *, stdin, **kwargs):
        starts.append(True)
        return tool.canonical(completed_answer(command, stdin))

    def leave_scratch(path, parent, fd):
        assert Path(path).parent == args.output and Path(path).name.startswith(".stage-")
        assert os.path.samestat(os.fstat(parent), args.output.lstat())
        assert os.path.samestat(os.fstat(fd), path.lstat())

    monkeypatch.setattr(tool, "read_handoff", lambda header, request: (header, b"", int(fault == "proxy")))
    if fault == "proxy":
        result = tool.owner(args, run=export, popen=start)
        assert result["evidence_error"] == "incomplete_evidence" and result["cancelled"] == "SIGINT"
        assert not list(args.output.glob(".stage-*"))
    else:
        with monkeypatch.context() as patch:
            patch.setattr(tool, "remove_open_workspace", leave_scratch)
            with pytest.raises(tool.Refused, match="^admission_unavailable$"):
                tool.owner(args, run=export, popen=start)
        assert len(list(args.output.glob(".stage-*"))) == 1
        assert not (args.output / "result.json").exists(), "an unsettled workspace cannot publish a terminal record"
    assert len(starts) == int(fault != "scratch_before_launch")
    reservation, = reservations
    assert runner.read_private(root / "index.json")["entries"] == [dict(reservation, state="unknown")]
    assert (root / (reservation["token"] + ".lease")).is_file()
    with pytest.raises(runner.ValidationError, match="^admission_completion_unknown$"):
        with runner.Budget(root).slot("expensive", timeout=0.1):
            pytest.fail("uncertain cleanup cannot free the slot")


@pytest.mark.parametrize("phase,error,unknown", [
    ("snapshot", RuntimeError("export failed"), False),
    ("start", RuntimeError("no handle"), True),
    ("start", SystemExit(3), True),
    ("read", RuntimeError("lost answer"), True),
    ("read", SystemExit(4), True),
    ("read", KeyboardInterrupt(), True),
    ("read", "cancelled", True),
    ("restore", OSError("handler restore failed"), True),
    ("verify", RuntimeError("invalid answer"), True),
    ("record", RuntimeError("record failed"), False),
])
def test_shared_budget_handoff_faults(tool, tmp_path, committed, monkeypatch, phase, error, unknown):
    """Only the matching terminal answer settles a potentially started handoff."""
    from continuous_validation import runner
    root = tmp_path / "budget"
    monkeypatch.setattr(tool, "shared_admission", lambda: tool._SharedAdmission(root))
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    failure = tool.Refused(error) if isinstance(error, str) else error
    starts = []

    def fail(*args, **kwargs):
        raise failure

    if phase == "snapshot":
        # Fail before invoking the producer. Once invoked, an exception alone cannot prove it never started.
        monkeypatch.setattr(tool, "export_snapshot", fail)

    def export(command, **kwargs):
        if command[0] == "uv":
            assert phase != "snapshot"
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **kwargs)

    def start(command, *, stdin, **kwargs):
        entry, = runner.read_private(root / "index.json")["entries"]
        assert entry["state"] == "running" and entry["class"] == "expensive"
        starts.append(entry["token"])
        if phase == "start":
            fail()
        return json.dumps(completed_answer(command, stdin)).encode() + b"\n"

    def read(header, request):
        if phase == "read":
            fail()
        if phase == "restore":
            request.restore()
            monkeypatch.setattr(request, "restore", fail)
        if phase == "verify":
            monkeypatch.setattr(tool, "handoff_result", fail)
        if phase == "record":
            monkeypatch.setattr(tool, "canonical", fail)
        return header, b"", 0

    monkeypatch.setattr(tool, "read_handoff", read)
    with pytest.raises(type(failure)) as raised:
        tool.owner(args, run=export, popen=start)
    assert raised.value is failure
    assert len(starts) == int(phase != "snapshot")
    assert not (args.output / "result.json").exists()
    entries = runner.read_private(root / "index.json")["entries"]
    if unknown:
        entry, = entries
        assert entry["token"] == starts[0] and entry["state"] == "unknown"
        assert (root / (entry["token"] + ".lease")).is_file()
        with pytest.raises(runner.ValidationError, match="^admission_completion_unknown$"):
            with runner.Budget(root).slot("expensive", timeout=0.1):
                pytest.fail("a second check started before settlement")
        assert runner.read_private(root / "index.json")["entries"] == entries
    else:
        assert not entries and not list(root.glob("*.lease"))
        with runner.Budget(root).slot("expensive", timeout=0.1):
            pass


def test_owner_checkout_must_be_the_requested_clean_commit_with_a_github_origin(tool, committed):
    head, repository = tool.owner_checkout(committed.path, "HEAD")
    assert head == committed.head and repository == "example/project"
    (committed.path / "pyproject.toml").write_text("[project]\nname = 'edited'\n")
    with pytest.raises(tool.Refused, match="checkout_not_clean"):
        tool.owner_checkout(committed.path, "HEAD")
    (committed.path / "pyproject.toml").write_text(MODULE_FILES["pyproject.toml"])
    committed.git("commit", "--allow-empty", "-m", "A later commit")
    with pytest.raises(tool.Refused, match="checkout_head_differs"):
        tool.owner_checkout(committed.path, committed.head)
    committed.git("remote", "set-url", "origin", "https://gitlab.com/example/project.git")
    with pytest.raises(tool.Refused, match="origin_is_not_github"):
        tool.owner_checkout(committed.path, "HEAD")


@pytest.mark.parametrize("remote, slug", [
    ("git@github.com:Saltiola7/dotfiles-ai.git", "Saltiola7/dotfiles-ai"),
    ("https://github.com/Saltiola7/dotfiles-ai", "Saltiola7/dotfiles-ai"),
    ("https://github.com/Saltiola7/dotfiles-ai.git", "Saltiola7/dotfiles-ai"),
])
def test_repository_slug(tool, remote, slug):
    assert tool.repository_slug(remote) == slug


def test_owner_refuses_before_any_sudo_when_the_checkout_cannot_be_proven(tool, tmp_path, committed):
    (committed.path / "pyproject.toml").write_text("[project]\nname = 'edited'\n")
    asked = []

    def run(command, **options):
        asked.append(list(command))
        return subprocess.run(command, **options)

    args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(tmp_path / "out"),
                           check="shard-0", run_id="987654", attempt="1", base=None, keep=False)
    with pytest.raises(tool.Refused, match="checkout_not_clean"):
        tool.owner(args, run=run)
    assert all(command[0] == "git" for command in asked), "only Git is consulted before the checkout is proven"
    args.output, args.run_id = str(tmp_path / "out2"), "0"
    with pytest.raises(tool.Refused, match="invalid_run_identity"):
        tool.owner(args, run=run)
    (tmp_path / "taken").mkdir()
    (tmp_path / "taken/earlier.json").write_text("{}")
    args.output, args.run_id = str(tmp_path / "taken"), "987654"
    with pytest.raises(tool.Refused, match="output_exists"):
        tool.owner(args, run=run)


def test_main_reports_refusals_as_typed_json(tool, capsys, tmp_path):
    args = ["--run", "--checkout", str(tmp_path), "--check", "shard-0", "--run-id", "1", "--attempt", "1",
            "--output", str(tmp_path / "missing")]
    assert tool.main(args) == 2
    report = json.loads(capsys.readouterr().err)
    assert report["status"] == "refused" and report["reason"] in {"checkout_unreadable", "output_exists"}
    assert str(tmp_path) not in json.dumps(report), "refusals carry a reason, not private paths"


def completed_answer(command, stdin):
    """Read the identity that the owner actually handed off."""
    with tarfile.open(fileobj=stdin, mode="r:") as archive:
        run = archive.extractfile("snapshot/run.json")
        assert run is not None
        return {"schema_version": 1, "status": "completed", "stage": command[command.index("--stage") + 1],
                "check": command[command.index("--check") + 1], "run": json.loads(run.read()),
                "cancelled": "SIGINT", "check_result": {"exit_code": 143, "wall_seconds": 3.0,
                                                        "cached_lines": 1, "executed_lines": 1, "log_bytes": 1}}


def reply_stream(data=b""):
    """A seekable descriptor for the in-process handoff fixtures."""
    stream = tempfile.TemporaryFile()
    stream.write(data)
    stream.seek(0)
    return stream


@pytest.mark.parametrize("case", ["boundary", "header", "archive", "diagnostics", "blocked_stdout",
                                  "blocked_stderr", "silent", "closed", "no_header", "ignores_stop"])
def test_owner_pipe_bounds_include_exit_and_both_streams(tool, tmp_path, committed, monkeypatch, case):
    """A real writer may block in either pipe, or close both pipes and never exit."""
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="shard-0",
                           run_id="987654", attempt="1", base=None, keep=False)
    children = []
    logs = tmp_path / "export/logs"
    logs.mkdir(parents=True)
    payload = b"\x00\n\xff" * 3072
    (logs / "check.log").write_bytes(payload)
    archive = tool.evidence_archive(logs.parent)
    assert len(archive) == 2 * tarfile.RECORDSIZE  # includes room for unpacked directory blocks

    def owner_run(command, **options):
        if command[0] == "uv":
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **options)

    def handoff(command, *, stdin, stdout, stderr, **_):
        monkeypatch.setattr(tool, "MAX_OUTPUT", len(archive))
        monkeypatch.setattr(tool, "allocation_unit", lambda _: 4096)
        monkeypatch.setattr(tool, "MAX_LOG", 1024)
        monkeypatch.setattr(tool, "CHECK_TIMEOUT", 0.5 if case in ("silent", "closed") else 10)
        if case == "ignores_stop":
            monkeypatch.setattr(tool, "GRACE_SECONDS", 0.1)
            monkeypatch.setattr(tool, "SETTLE_SECONDS", 0.2)
        response = completed_answer(command, stdin)
        response["evidence_sha256"] = tool.digest_bytes(archive)
        header = json.dumps(response).encode().ljust(tool.MAX_OUTPUT - 1 + int(case == "header")) + b"\n"
        (tmp_path / "reply").write_bytes(header + archive + (b"!" if case == "archive" else b""))
        script = """
import os, signal, sys
signal.alarm(4)  # guard this fixture against an unbounded reader
case = sys.argv[1]
if case == "ignores_stop":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    if os.getppid() != int(sys.argv[2]):
        sys.exit(2)
    os.kill(int(sys.argv[2]), signal.SIGINT)
    signal.pause()
if case == "closed":
    os.close(1)
    os.close(2)
if case in ("silent", "closed"):
    signal.pause()
if case == "no_header":
    os.write(2, b"private diagnostic")
    sys.exit(1)
if case == "blocked_stderr":
    os.write(2, b"x" * (2 << 20))
os.write(2, b"x" * (1024 + int(case == "diagnostics")))
with open("reply", "rb") as stream:
    os.write(1, stream.read())
if case == "blocked_stdout":
    os.write(1, b"x" * (2 << 20))
"""
        child = subprocess.Popen([sys.executable, "-IB", "-c", script, case, str(os.getpid())], cwd=tmp_path,
                                 stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
        children.append(child)
        return child

    try:
        if case == "boundary":
            result = tool.owner(args, run=owner_run, popen=handoff)
            assert result["cancelled"] == "SIGINT" and "evidence_error" not in result
            assert (args.output / "evidence/logs/check.log").read_bytes() == payload
        else:
            reason = "cancellation_unsettled" if case == "ignores_stop" else "ci_phase_refused"
            with pytest.raises(tool.Refused, match=f"^{reason}$") as problem:
                tool.owner(args, run=owner_run, popen=handoff)
            assert problem.value.detail is None
            assert not (args.output / "result.json").exists()
            assert not (args.output / "evidence").exists()
        child, = children
        assert child.returncode != -signal.SIGALRM
        assert (child.poll() is None) == (case == "ignores_stop")
        assert child.stdout.closed and child.stderr.closed
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)
            child.stdout.close()
            child.stderr.close()


@pytest.mark.parametrize("during_launch", [False, True])
def test_the_owner_records_an_explicit_stop_instead_of_dying_first(tool, tmp_path, committed, during_launch):
    """Found by simulation before the first live stop (2026-12-17): under Ctrl-C the owner died
    with a KeyboardInterrupt before the CI side's answer arrived, so a stop was never recorded.
    A real signal reaches the owner while it waits; the stand-in for `sudo` gets the forwarded
    request, settles, answers as the CI side does, and the owner writes the record. The CI side's
    own settling is tested above."""
    handlers = {number: signal.getsignal(number) for number in tool.SIGNAL_NAMES}
    forwarded = []
    settled = threading.Event()

    class Stopped:
        """Stands in for `sudo ...`: the forwarded stop arrives, the run settles, then it answers."""

        def __init__(self, command, *, stdin, **options):
            self.answer = json.dumps(completed_answer(command, stdin))
            read_end, write_end = os.pipe()
            self.stdout = os.fdopen(read_end, "rb")
            self.stderr = reply_stream()
            threading.Thread(target=self.settle, args=(write_end,), daemon=True).start()
            if during_launch:
                os.kill(os.getpid(), signal.SIGINT)
            else:
                threading.Thread(target=knock, daemon=True).start()

        def settle(self, write_end):
            settled.wait(2 if during_launch else 30)
            os.write(write_end, self.answer.encode() + b"\n")
            os.close(write_end)

        def send_signal(self, number):
            forwarded.append(number)
            settled.set()

        def wait(self, *, timeout=None):
            return 0

    def knock():
        time.sleep(0.5)  # the owner is waiting on the answer by then
        os.kill(os.getpid(), signal.SIGINT)

    def owner_run(command, **options):
        if command[0] == "uv":  # the fixture repository has no lockfile: export with the interpreter directly
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **options)

    try:
        args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(tmp_path / "out"),
                               check="shard-0", run_id="987654", attempt="1", keep=False, base=None)
        try:
            result = tool.owner(args, run=owner_run, popen=Stopped)
        except KeyboardInterrupt:
            pytest.fail("the owner died from the stop request before recording it")
        assert forwarded == [signal.SIGINT], "the request reaches the run the owner started, once"
        assert result["cancelled"] == "SIGINT" and result["check"] == "shard-0"
        recorded = json.loads((tmp_path / "out" / "result.json").read_bytes())
        assert recorded["cancelled"] == "SIGINT" and recorded["commit"] == result["commit"]
        assert not (tmp_path / "out" / "evidence").exists(), "a stopped run hands back no evidence"
        assert all(signal.getsignal(number) is handlers[number] for number in tool.SIGNAL_NAMES), (
            "the owner leaves the signals as it found them")
    finally:
        for number, handler in handlers.items():
            signal.signal(number, handler)


def test_a_second_stop_request_restores_the_signals_default(tool, monkeypatch):
    """One request is forwarded and recorded; a second means the person insisted, and the signal
    keeps its default meaning from then on."""
    delivered = []
    monkeypatch.setattr(tool.os, "kill", lambda pid, number: delivered.append(number))
    request = tool.StopRequest()
    request(signal.SIGINT)
    request(signal.SIGINT)
    assert request.reasons == ["SIGINT"] and delivered == [signal.SIGINT]


@pytest.mark.parametrize("check, profile", [
    ("lane-isolation", "workstation"),
    ("lane-isolation-hosted", "hosted"),
])
def test_ci_run_exports_lane_isolation_proof_record(tool, tmp_path, committed, check, profile):
    assert check in tool.CHECKS and "full-hosted" in tool.CHECKS
    _, _, archive, digest = stage_for(tool, tmp_path, committed)
    run, calls = fake_runner(tool)
    home = tmp_path / "home"
    result, evidence = tool.ci_run(
        options_for(tool, digest, check=check), archive.read_bytes(),
        probe=probe_pinned, run=run, user=tool.CI_USER, home=home,
    )
    assert result["status"] == "completed" and result["check"] == check
    assert result["listed_check"] == f"dotfiles-ci:{check}"
    expected_proof = f"ci-results/{check}/lane-isolation-proof.json"
    assert sorted(result["evidence"]["files"]) == sorted([
        expected_proof, "logs/check.log", "logs/export.log", "logs/list.log",
    ])
    commands = [command for command, _ in calls]
    assert commands[2][4:8] == ["call", "lane-isolation-proof", "--profile", profile]
    unpacked = tmp_path / f"evidence-{check}"
    files = tool.read_stage(evidence, result["evidence_sha256"], unpacked, limits=tool.export_limits(check))
    assert tool.complete_export(check, result, unpacked, files) is True
    assert json.loads((unpacked / expected_proof).read_text())["profile"] == profile
    # Missing or empty proof record fails complete_export.
    (unpacked / expected_proof).write_bytes(b"")
    assert tool.complete_export(check, result, unpacked, files) is False


@pytest.mark.parametrize("stderr_bytes, exit_code, stdout_bytes, expected_reason, settled", [
    (b"sudo: a password is required\n", 1, b"", "ci_credential_required", True),
    (
        b"sudo: a terminal is required to read the password; either use the -S option to read from standard input or configure an askpass helper\n"
        b"sudo: a password is required\n",
        1, b"", "ci_credential_required", True,
    ),
    (b"sudo: sorry, you are not allowed to execute '/usr/bin/python3' as ci-executor on host.example.\n", 1, b"", "ci_sudo_refused", True),
    # A non-sudo diagnostic, mixed output, non-1 exit, or partial stdout is NEVER settled.
    (b"private child diagnostic\n", 1, b"", "ci_phase_refused", False),
    (b"child started\nsudo: a password is required\n", 1, b"", "ci_phase_refused", False),
    (b"sudo: a password is required\n", 2, b"", "ci_phase_refused", False),
    (b"sudo: a password is required\n", 1, b"partial-stdout", "ci_phase_refused", False),
])
def test_sudo_refusal_is_settled_while_child_failures_remain_unknown(
        tool, tmp_path, committed, monkeypatch, stderr_bytes, exit_code, stdout_bytes, expected_reason, settled):
    from continuous_validation import runner
    root = tmp_path / "budget"
    monkeypatch.setattr(tool, "shared_admission", lambda: tool._SharedAdmission(root))
    args = SimpleNamespace(checkout=committed.path, commit="HEAD", output=tmp_path / "out", check="lane-isolation",
                           run_id="987654", attempt="1", base=None, keep=False)

    def owner_run(command, **options):
        if command[0] == "uv":
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **options)

    class SudoProxy:
        def __init__(self, command, *, stdin, **kwargs):
            self.stdout = reply_stream(stdout_bytes)
            self.stderr = reply_stream(stderr_bytes)

        def send_signal(self, number):
            pass

        def wait(self, *, timeout=None):
            return exit_code

    with pytest.raises(tool.Refused, match=f"^{expected_reason}$") as raised:
        tool.owner(args, run=owner_run, popen=SudoProxy)
    assert raised.value.detail is None, "never leak raw sudo stderr (hostnames/accounts) into refusal detail"
    entries = runner.read_private(root / "index.json")["entries"]
    if settled:
        assert not entries, "a sudo refusal before child exec must release the admission slot"
        with runner.Budget(root).slot("expensive", timeout=0.1):
            pass
    else:
        entry, = entries
        assert entry["state"] == "unknown"
        with pytest.raises(tool.Refused, match="^executor_busy$") as busy:
            with tool._SharedAdmission(root):
                pytest.fail("unknown completion must remain blocked")
        assert busy.value.detail is not None and "admission_completion_unknown" in busy.value.detail


def test_ordinary_busy_contention_keeps_executor_busy_detail_none(tool, tmp_path, monkeypatch):
    from continuous_validation import runner
    root = tmp_path / "budget"
    monkeypatch.setattr(tool, "ADMISSION_TIMEOUT_SECONDS", 0.05)
    with runner.Budget(root).slot("expensive", timeout=0.5):
        with pytest.raises(tool.Refused, match="^executor_busy$") as busy:
            with tool._SharedAdmission(root):
                pytest.fail("second expensive slot should be refused")
        assert busy.value.detail is None
