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
def executor_floor(tool, monkeypatch):
    """The host's temporary filesystem owes the tests no 8 GiB; one test raises the floor again."""
    import contextlib
    tool.FREE_FLOOR = 0
    tool._STOP.clear()
    tool._STOP_REASON.clear()
    monkeypatch.setattr(tool, "shared_admission", lambda: contextlib.nullcontext())
    yield
    tool.FREE_FLOOR = 8 << 30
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
LISTING = ("Name                    Description\n"
           "dotfiles-ci:aggregate   The four partition receipts cover the whole collection exactly once.\n"
           "dotfiles-ci:contracts   Publication and instruction contracts on the committed tree.\n"
           "dotfiles-ci:full        Every check, for the nightly run.\n"
           "dotfiles-ci:shard-0     Partition 0 of the full suite on the committed tree.\n"
           "dotfiles-ci:shard-1     Partition 1 of the full suite on the committed tree.\n"
           "dotfiles-ci:shard-2     Partition 2 of the full suite on the committed tree.\n"
           "dotfiles-ci:shard-3     Partition 3 of the full suite on the committed tree.\n")


# Step lines as the pinned CLI prints them; the first real run showed that the older
# `#12 CACHED` form never appears, and the cache observation had counted nothing.
PROGRESS_LOG = ("1   : load module: dotfiles-ci DONE [1.0s]\n"
                "12  : \u2506 \u2506 ModuleSource.contextDirectory CACHED [0.0s]\n"
                "\x1b[95m85  : \x1b[0m\x1b[90;2m\u2506 \u2506 \x1b[0m\x1b[1mContainer.\x1b[0m\x1b[1mwithExec\x1b[0m"
                "\x1b[32m DONE\x1b[0m\x1b[90m [23.4s]\x1b[0m\n"
                "3   : \u2506 DotfilesCi.shard-0 ERROR [24.7s]\n")


def fake_runner(tool, *, check_exit=0, listing=LISTING, log=PROGRESS_LOG):
    calls = []

    def run(command, **options):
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
    lock.write_text("not-a-pid\n")
    with tool.Admission(lock, alive=lambda path: True) as unreadable:
        assert unreadable.held, "an unreadable holder cannot keep the executor busy"
    assert not lock.exists()


def test_ci_run_uses_the_frozen_lock_and_hands_back_the_evidence(tool, tmp_path, committed):
    _, composed, archive, digest = stage_for(tool, tmp_path, committed)
    run, calls = fake_runner(tool)
    home = tmp_path / "home"
    result, evidence = tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                                   run=run, user=tool.CI_USER, home=home)
    log = PROGRESS_LOG  # color codes included; an ERROR line counts as neither cached nor executed
    assert result["status"] == "completed" and result["check"] == "shard-0"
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
        outcome = run(*arguments, **options)
        if "check" in arguments[0] and "--list" not in arguments[0]:
            tool._STOP_REASON.append("SIGTERM")
            tool._STOP.set()
            return SimpleNamespace(returncode=-signal.SIGTERM, stdout="", stderr="session cancelled")
        return outcome

    result, evidence = tool.ci_run(options_for(tool, digest), archive.read_bytes(), probe=probe_pinned,
                                   run=stopped, user=tool.CI_USER, home=home)
    assert result["cancelled"] == "SIGTERM" and result["check_result"]["exit_code"] == -signal.SIGTERM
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


def test_owner_and_ci_sides_agree_on_the_handoff_argument_vector(tool, tmp_path, committed, monkeypatch):
    """Join both sides in one process: the argv the owner builds is the argv the CI side parses."""
    real_ci_run, real_stdin, real_stdout = tool.ci_run, sys.stdin, sys.stdout
    handlers = {number: signal.getsignal(number) for number in tool.SIGNAL_NAMES}
    seen = {}

    class Handoff:
        """Stands in for `sudo -n -H -u ci-executor -- python3 -I -c <source> ...`."""

        def __init__(self, command, *, stdin, **options):
            assert command[:9] == ["sudo", "-n", "-H", "-u", tool.CI_USER, "--", tool.SYSTEM_PYTHON, "-I", "-c"], command[:9]
            source, ci_argv = command[9], command[10:]
            seen["source_is_this_file"] = source == SOURCE.read_text()
            seen["argv"] = ci_argv
            run, _ = fake_runner(tool)
            home = tmp_path / "ci-home"
            monkeypatch.setattr(tool, "ci_run", lambda options, data: real_ci_run(
                options, data, probe=probe_pinned, run=run, user=tool.CI_USER, home=home))
            monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(stdin.read())))
            out = HandoffStdout()
            monkeypatch.setattr(sys, "stdout", out)
            seen["exit"] = tool.main(ci_argv)
            self.stdout, self.stderr = io.BytesIO(out.buffer.getvalue()), io.BytesIO(b"")
            seen["home"] = home

        def wait(self):
            return seen["exit"]

    def owner_run(command, **options):
        if command[0] == "uv":  # the fixture repository has no lockfile: export with the interpreter directly
            command = [sys.executable, str(ROOT / "tests/ci_shard.py"), *command[command.index("snapshot"):]]
        return subprocess.run(command, **options)

    try:
        args = SimpleNamespace(checkout=str(committed.path), commit="HEAD", output=str(tmp_path / "out"), check="shard-0",
                               run_id="987654", attempt="1", base=None, keep=False)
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
    assert tool.tree_files(tmp_path / "out/evidence") == [
        "ci-results/pytest-3.14-0.83.0-0/junit.xml", "ci-results/pytest-3.14-0.83.0-0/manifest.json",
        "logs/check.log", "logs/export.log", "logs/list.log"]
    assert not (seen["home"] / tool.RUNS / argv[3]).exists(), "the CI side left nothing behind"
    # The CI side refuses its own missing arguments before touching anything.
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(b"")))
    with pytest.raises(SystemExit) as stopped:
        tool.main(["--as-ci", "run", "--check", "shard-0"])
    assert stopped.value.code == 2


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


def test_the_owner_records_an_explicit_stop_instead_of_dying_first(tool, tmp_path, committed):
    """Found by simulation before the first live stop (2026-12-17): under Ctrl-C the owner died
    with a KeyboardInterrupt before the CI side's answer arrived, so a stop was never recorded.
    A real signal reaches the owner while it waits; the stand-in for `sudo` gets the forwarded
    request, settles, answers as the CI side does, and the owner writes the record. The CI side's
    own settling is tested above."""
    handlers = {number: signal.getsignal(number) for number in tool.SIGNAL_NAMES}
    forwarded = []
    answer = json.dumps({"schema_version": 1, "status": "completed", "stage": "1700000000-4242", "check": "shard-0",
                         "cancelled": "SIGINT", "check_result": {"exit_code": 143, "wall_seconds": 3.0,
                                                                  "cached_lines": 1, "executed_lines": 1, "log_bytes": 1}})
    settled = threading.Event()

    class Stopped:
        """Stands in for `sudo ...`: the forwarded stop arrives, the run settles, then it answers."""

        def __init__(self, command, *, stdin, **options):
            read_end, write_end = os.pipe()
            self.stdout = os.fdopen(read_end, "rb")
            self.stderr = io.BytesIO(b"")
            threading.Thread(target=self.settle, args=(write_end,), daemon=True).start()
            threading.Thread(target=knock, daemon=True).start()

        def settle(self, write_end):
            settled.wait(30)
            os.write(write_end, answer.encode() + b"\n")
            os.close(write_end)

        def send_signal(self, number):
            forwarded.append(number)
            settled.set()

        def wait(self):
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
