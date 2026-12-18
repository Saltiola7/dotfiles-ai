import fcntl
import json
import os
import runpy
import shlex
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_herdr_launchagent import ROOT, _render_herdr_script


SCRIPT = ROOT / "dot_local/bin/executable_herdr-opencode-restore"
# The signals a paced start defers across its lock acquisition; all cancel it with an owner-checked cleanup.
PACE_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)


@pytest.fixture(autouse=True)
def isolated_recovery_home(tmp_path, monkeypatch):
    home = tmp_path / 'recovery-home'
    home.mkdir()
    monkeypatch.setenv('HOME', str(home))


def entry(tmp_path, state=None):
    value = {"pane_id": "w1:p1", "directory": str(tmp_path), "session_id": "ses_saved"}
    if state:
        value["recovery_state"] = state
    return value


def seed(tmp_path, state=None):
    manifest = tmp_path / "opencode-sessions.json"
    manifest.write_text(json.dumps({"schema_version": 2 if state else 1,
                                    "sessions": [entry(tmp_path, state)]}))
    return manifest


def inventory(monkeypatch, script, entries):
    def run(*args):
        if args == ("pane", "list"):
            return {"result": {"panes": [{"pane_id": item["pane_id"]} for item in entries]}}
        item = next(item for item in entries if item["pane_id"] == args[-1])
        return {"result": {"process_info": {"foreground_processes": [{
            "argv": ["opencode", "--session", item["session_id"]], "cwd": item["directory"],
        }]}}}
    monkeypatch.setitem(script["capture"].__globals__, "run", run)


def test_pending_survives_capture_restart_and_manual_reopen(monkeypatch, tmp_path):
    manifest = seed(tmp_path)
    for _ in range(2):
        script = runpy.run_path(str(SCRIPT))
        inventory(monkeypatch, script, [])
        script["capture"](manifest)
        assert json.loads(manifest.read_text()) == {
            "schema_version": 3, "sessions": [entry(tmp_path, "pending")],
        }
    reopened = {**entry(tmp_path), "pane_id": "w1:p2"}
    inventory(monkeypatch, script, [reopened])
    script["capture"](manifest)
    assert json.loads(manifest.read_text())["sessions"] == [
        entry(tmp_path, "pending"), {**reopened, "recovery_state": "observed"},
    ]
    inventory(monkeypatch, script, [])
    script["capture"](manifest)
    assert json.loads(manifest.read_text())["sessions"] == [
        entry(tmp_path, "pending"), {**reopened, "recovery_state": "uncertain"},
    ]
    assert manifest.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("explicit", [False, True])
def test_native_identity_covers_capture_and_restore_observation(monkeypatch, tmp_path, explicit):
    script = runpy.run_path(str(SCRIPT))
    pane = {"pane_id": "w1:p1", "agent": "opencode", "agent_session": {
        "agent": "opencode", "kind": "id", "source": "herdr:opencode", "value": "ses_saved",
    }}
    def run(*args):
        if args == ("pane", "list"):
            return {"result": {"panes": [pane]}}
        if args[:2] == ("pane", "get"):
            return {"result": {"pane": pane}}
        return {"result": {"process_info": {"foreground_processes": [{"argv": []}, {
            "argv": ["opencode"] + (["--session", "ses_saved"] if explicit else []),
            "cwd": str(tmp_path),
        }]}}}
    monkeypatch.setitem(script["capture"].__globals__, "run", run)
    manifest = seed(tmp_path, "pending")
    script["capture"](manifest)
    assert json.loads(manifest.read_text())["sessions"] == [entry(tmp_path, "observed")]
    assert script["pane_state"]("w1:p1") == ("ses_saved", True)


@pytest.mark.parametrize("fault", ["conflict", "invalid", "kind", "source", "agent", "unrelated"])
def test_native_identity_never_overrides_conflicting_or_unrelated_processes(monkeypatch, tmp_path, fault):
    script = runpy.run_path(str(SCRIPT))
    native = {"agent": "opencode", "kind": "id", "source": "herdr:opencode", "value": "ses_saved"}
    if fault in ("invalid", "conflict"):
        native["value"] = "bad id" if fault == "invalid" else "ses_other"
    if fault in ("kind", "source", "agent"):
        native[fault] = "wrong"
    pane = {"pane_id": "w1:p1", "agent": "opencode", "agent_session": native}
    def run(*args):
        if args == ("pane", "list"):
            return {"result": {"panes": [pane]}}
        if args[:2] == ("pane", "get"):
            return {"result": {"pane": pane}}
        return {"result": {"process_info": {"foreground_processes": [{
            "argv": ["vim"] if fault == "unrelated" else ["opencode", "--session", "ses_saved"],
            "cwd": str(tmp_path),
        }]}}}
    monkeypatch.setitem(script["capture"].__globals__, "run", run)
    manifest = seed(tmp_path, "pending")
    before = manifest.read_bytes()
    if fault == "unrelated":
        script["capture"](manifest)
        assert script["pane_state"]("w1:p1") == (None, True)
        assert json.loads(manifest.read_text())["sessions"] == [entry(tmp_path, "pending")]
    else:
        with pytest.raises(ValueError):
            script["capture"](manifest)
        assert manifest.read_bytes() == before


def test_pending_collision_retains_identity_as_uncertain(monkeypatch, tmp_path):
    manifest = seed(tmp_path, "pending")
    script = runpy.run_path(str(SCRIPT))
    inventory(monkeypatch, script, [{**entry(tmp_path), "session_id": "ses_other"}])
    script["capture"](manifest)
    assert json.loads(manifest.read_text())["sessions"] == [entry(tmp_path, "uncertain")]


@pytest.mark.parametrize("foreground", [None, [], {}, {"argv": "opencode"}, {"argv": ["opencode"]}])
def test_incomplete_process_inventory_does_not_erase_observed_session(monkeypatch, tmp_path, foreground):
    manifest = seed(tmp_path, "observed")
    before = manifest.read_bytes()
    script = runpy.run_path(str(SCRIPT))
    def run(*args):
        if args == ("pane", "list"):
            return {"result": {"panes": [{"pane_id": "w1:p1"}]}}
        return {"result": {"process_info": {"foreground_processes": [foreground]}}}
    monkeypatch.setitem(script["capture"].__globals__, "run", run)
    with pytest.raises(ValueError):
        script["capture"](manifest)
    assert json.loads(manifest.read_text())["sessions"] == [entry(tmp_path, "uncertain")]


@pytest.mark.parametrize("fault", ["partial", "replace", "invalid", "symlink"])
def test_failed_capture_never_overwrites_intent(monkeypatch, tmp_path, fault):
    manifest = seed(tmp_path, "pending")
    script = runpy.run_path(str(SCRIPT))
    inventory(monkeypatch, script, [entry(tmp_path)])
    if fault == "partial":
        original = script["capture"].__globals__["run"]
        def failing(*args):
            if args[:2] == ("pane", "process-info"):
                raise OSError("private failure")
            return original(*args)
        monkeypatch.setitem(script["capture"].__globals__, "run", failing)
    elif fault == "replace":
        def failing(*args, **kwargs):
            raise OSError("interrupted atomic replacement")
        monkeypatch.setattr(os, "replace", failing)
    elif fault == "invalid":
        manifest.write_text('{"schema_version":2,"sessions":[{}]}')
    else:
        target = tmp_path / "outside.json"
        manifest.rename(target)
        manifest.symlink_to(target)
    before = manifest.read_bytes()
    with pytest.raises((OSError, ValueError)):
        script["capture"](manifest)
    assert manifest.read_bytes() == before


def test_restore_failure_marks_intent_pending_before_capture(monkeypatch, tmp_path):
    root = tmp_path / "state"
    parent = root / "herdr"
    parent.mkdir(parents=True)
    manifest = seed(parent, "observed")
    script = runpy.run_path(str(SCRIPT))
    monkeypatch.setenv("DOTFILES_AI_STATE_ROOT", str(root))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "missing-data"))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT)])
    monkeypatch.setitem(script["main"].__globals__, "preflight_host", lambda **_: None)
    with pytest.raises((OSError, RuntimeError)):
        script["main"]()
    inventory(monkeypatch, script, [])
    script["capture"](manifest)
    assert json.loads(manifest.read_text())["sessions"] == [entry(parent, "pending")]


@pytest.mark.parametrize("fault", [None, "occupied", "directory", "unknown"])
@pytest.mark.parametrize("central_default", [False, True])
def test_check_is_read_only_and_refuses_wrong_targets(monkeypatch, tmp_path, fault, central_default):
    parent = tmp_path / "state/herdr"
    parent.mkdir(parents=True)
    manifest = seed(parent)
    before = manifest.read_bytes()
    data_home = tmp_path / ("state/xdg/data" if central_default else "data")
    database = data_home / "opencode/opencode.db"
    database.parent.mkdir(parents=True)
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE session (id TEXT PRIMARY KEY,directory TEXT)")
        if fault != "unknown":
            connection.execute("INSERT INTO session VALUES ('ses_saved',?)", (str(parent),))
    wrapper = tmp_path / "home/.local/bin/opencode"
    wrapper.parent.mkdir(parents=True)
    wrapper.write_text("#!/bin/sh\nprintf '1.18.31\\n'\n")
    wrapper.chmod(0o700)
    script = runpy.run_path(str(SCRIPT))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("DOTFILES_AI_STATE_ROOT", str(tmp_path / "state"))
    if central_default:
        monkeypatch.delenv("XDG_DATA_HOME", raising=False)
        legacy = tmp_path / "home/.local/share/opencode/opencode.db"
        legacy.parent.mkdir(parents=True)
        with sqlite3.connect(legacy) as connection:
            connection.execute("CREATE TABLE session (id TEXT PRIMARY KEY)")
    else:
        monkeypatch.setenv("XDG_DATA_HOME", str(data_home))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--check"])
    monkeypatch.setitem(script["main"].__globals__, "preflight_host", lambda **_: None)
    def run(*args):
        if args == ("agent", "list"):
            return {"result": {"agents": []}}
        if args[:2] == ("pane", "get"):
            return {"result": {"pane": {"cwd": str(tmp_path if fault == "directory" else parent)}}}
        if args[:2] == ("pane", "process-info"):
            return {"result": {"process_info": {"foreground_processes": (
                [{"argv": ["vim"]}] if fault == "occupied" else []
            )}}}
        raise AssertionError("check must not launch a process")
    monkeypatch.setitem(script["restore"].__globals__, "run", run)
    assert script["main"]() == (1 if fault else 0)
    assert manifest.read_bytes() == before


def test_capture_cannot_race_restore_lock(monkeypatch, tmp_path):
    import fcntl
    manifest = seed(tmp_path, "pending")
    before = manifest.read_bytes()
    script = runpy.run_path(str(SCRIPT))
    inventory(monkeypatch, script, [])
    with (tmp_path / "opencode-restore.lock").open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with pytest.raises(RuntimeError, match="busy"):
            script["capture"](manifest)
        assert manifest.read_bytes() == before
    script["capture"](manifest)
    assert json.loads(manifest.read_text())["sessions"] == [entry(tmp_path, "pending")]


def test_progress_does_not_remove_total_admission_deadline(monkeypatch, tmp_path, capsys):
    from types import SimpleNamespace
    script = runpy.run_path(str(SCRIPT))
    root = tmp_path / "herdr"
    root.mkdir()
    lock = root / "opencode-startup.lock"
    lock.write_text(f"{os.getpid()}\n")
    stamp = root / "opencode-startup.timestamp"
    stamp.write_text("0")
    clock = [0]
    calls = [0]
    def sleep(_):
        calls[0] += 1
        assert calls[0] <= 1000, "the admission deadline did not stop the wait"
        clock[0] += 10
        stamp.write_text(str(clock[0]))
    monkeypatch.setenv("DOTFILES_AI_STATE_ROOT", str(tmp_path))
    monkeypatch.setitem(script["pace_start"].__globals__, "time", SimpleNamespace(
        monotonic=lambda: clock[0], sleep=sleep,
    ))
    monkeypatch.setitem(script["pace_start"].__globals__, "signal", SimpleNamespace(
        SIGINT=2, SIGTERM=15, signal=lambda *_: None,
        SIG_BLOCK=signal.SIG_BLOCK, SIG_SETMASK=signal.SIG_SETMASK,
        pthread_sigmask=lambda *_: set(),
    ))
    # Model a lock that is never acquirable at its native seam.
    import fcntl as fcntl_module
    def refused(*_args, **_kwargs):
        raise BlockingIOError()
    monkeypatch.setattr(fcntl_module, "flock", refused)
    assert script["pace_start"](["never-launch"]) == 75
    assert clock[0] == 600
    assert "ten minutes" in capsys.readouterr().err
    assert lock.read_text() == f"{os.getpid()}\n"


@pytest.mark.parametrize('qualified,group,argv,prompt,occupied', [
    ({'pane': 123}, 123, ['-zsh'], '❯\n', False),
    (None, 123, ['-zsh'], '❯\n', True),
    ({'pane': 456}, 123, ['-zsh'], '❯\n', True),
    ({'pane': 123}, 456, ['-zsh'], '❯\n', True),
    ({'pane': 123}, 123, ['zsh', '-c', 'read'], '❯\n', True),
    ({'pane': 123}, 123, ['-zsh'], 'Password:\n', True),
])
def test_preserved_live_shell_qualification(monkeypatch, qualified, group, argv, prompt, occupied):
    from types import SimpleNamespace
    script = runpy.run_path(str(SCRIPT))
    info = {'shell_pid': 123, 'foreground_process_group_id': group,
            'foreground_processes': [{'pid': 123, 'name': 'zsh', 'argv': argv}]}
    def run(*args):
        if args == ('pane', 'get', 'pane'):
            return {'result': {'pane': {}}}
        assert args == ('pane', 'process-info', '--pane', 'pane')
        return {'result': {'process_info': info}}
    monkeypatch.setitem(script['pane_state'].__globals__, 'run', run)
    monkeypatch.setattr(subprocess, 'run', lambda *a, **kw: SimpleNamespace(stdout=prompt))
    assert script['pane_state']('pane', qualified_shells=qualified) == (None, occupied)


def test_preserved_recovery_failure_messages_remain_bounded():
    script = runpy.run_path(str(SCRIPT))
    message = script['capture_failure_message']
    assert message(RuntimeError('pane is occupied')) == 'pane is occupied'
    assert 'private fixture detail' not in message(RuntimeError('private fixture detail'))


def wrapper_fixture(tmp_path, *, explicit_recovery=True, stall=None):
    # stall="first": the first handover to the started program is held back 3.5 seconds, as a stalled
    # runner would delay it, whichever session it is.
    held = tmp_path / "first-handover-held" if stall == "first" else None
    state = tmp_path / "state"
    state.mkdir()
    (state / ".dotfiles-ai-state").touch()
    registration = state / 'xdg/state/opencode/service.json'
    registration.parent.mkdir(parents=True)
    registration.write_text(json.dumps({'url': 'http://127.0.0.1:12345', 'pid': 123,
                                       'password': 'synthetic-private'}))
    registration.chmod(0o600)
    target = tmp_path / "home/.opencode/bin/opencode"
    target.parent.mkdir(parents=True)
    target.write_text(f'''#!{sys.executable}
import json, sys, time
args = sys.argv[1:]
if args == ["--version"]:
    print("opencode v2.0.24")
elif args == ["service", "status"]:
    print("http://127.0.0.1:12345")
elif args == ["debug", "paths", "state"]:
    print({str(state / 'xdg/state/opencode')!r})
elif args == ["api", "--server", "http://127.0.0.1:12345", "get", "/api/info"]:
    print(json.dumps({{"version": "2.0.24", "pid": 123}}))
else:
    print(json.dumps([args, time.monotonic()]))
''')
    target.chmod(0o755)
    shared_client = tmp_path / 'home/.local/share/dotfiles-ai/opencode-shared-client.py'
    shared_client.parent.mkdir(parents=True)
    shared_client.write_bytes((ROOT / 'dot_local/share/dotfiles-ai/opencode-shared-client.py').read_bytes())
    wrapper = tmp_path / "wrapper"
    wrapper.write_text(_render_herdr_script(".local/bin/opencode", {
        "chezmoi": {"os": "darwin", "arch": "arm64"},
        "dotfiles_ai": {"state": {"root": str(state)}, "herdr": {"host_enabled": True}},
    }).replace("python3 -", f'"{sys.executable}" -'))
    wrapper.chmod(0o755)
    helper = tmp_path / "home/.local/bin/herdr-opencode-restore"
    helper.parent.mkdir(parents=True)
    helper.write_text(f'''#!{sys.executable}
import runpy, sys, time
def trace(event, args):
    if event == "os.exec":
        if {str(bool(held))}:
            try:
                open({str(held)!r}, "x").close()
            except FileExistsError:
                pass
            else:
                time.sleep(3.5)
        print("pacing-exec:", time.monotonic(), file=sys.stderr, flush=True)
    elif event == "os.rename" and str(args[1]).endswith("opencode-startup.timestamp"):
        print("pacing-admit:", time.monotonic(), file=sys.stderr, flush=True)
sys.addaudithook(trace)
runpy.run_path({str(SCRIPT)!r}, run_name="__main__")
''')
    helper.chmod(0o755)
    if explicit_recovery:
        ordinary_wrapper = wrapper
        wrapper = tmp_path / "recovery-launch"
        wrapper.write_text('#!/bin/bash\nexec ' + shlex.join([
            'env', f'DOTFILES_AI_STATE_ROOT={state}', str(helper), '--pace-start',
            str(ordinary_wrapper)]) + ' "$@"\n')
        wrapper.chmod(0o755)
    env = {"HOME": str(tmp_path / "home"), "PATH": "/usr/bin:/bin", "HERDR_ENV": "1"}
    return wrapper, state / "herdr", env


@pytest.mark.parametrize("herdr", [False, True])
@pytest.mark.parametrize("helper_state", ["missing", "failing"])
@pytest.mark.parametrize("route", ["standalone", "shared", "administrative"])
def test_ordinary_resume_ignores_herdr_health_and_recovery_helpers(tmp_path, herdr, helper_state, route):
    wrapper, _, env = wrapper_fixture(tmp_path, explicit_recovery=False)
    if not herdr:
        env.pop("HERDR_ENV")
    home = Path(env["HOME"])
    helper = home / ".local/bin/herdr-opencode-restore"
    host = home / ".local/bin/herdr-host"
    calls = tmp_path / "herdr-calls"
    helper.unlink()
    if helper_state == "failing":
        for path in (helper, host):
            path.write_text(f'#!/bin/bash\necho called >> {shlex.quote(str(calls))}\nexit 75\n')
            path.chmod(0o755)
    arguments = ["--session", "ses_exact", "--model", "literal/model"]
    if route == "standalone":
        arguments.append("--standalone")
    if route == "administrative":
        arguments = ["service", "status"]
    result = subprocess.run([wrapper, *arguments], env=env, capture_output=True,
                            text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    if route == "administrative":
        assert result.stdout.strip() == "http://127.0.0.1:12345"
    else:
        expected = arguments + (["--auto"] if herdr else [])
        if route == "shared":
            expected = ["--server", "http://127.0.0.1:12345", *expected]
        assert json.loads(result.stdout)[0] == expected
    assert not calls.exists()


def test_explicit_restore_owns_pacing_and_exact_arguments(tmp_path, monkeypatch):
    directory = tmp_path / "state ; 'literal'" / "herdr"
    directory.mkdir(parents=True)
    manifest = seed(directory)
    script = runpy.run_path(str(SCRIPT))
    globals_ = script["restore"].__globals__
    monkeypatch.setitem(globals_, "runtime_major", lambda _: 2)
    monkeypatch.setitem(globals_, "recovery_sessions", lambda *_: {"ses_saved": str(directory)})
    monkeypatch.setitem(globals_, "pane_state", lambda *_ , **__: (None, False))
    monkeypatch.setitem(globals_, "pane_session", lambda _: "ses_saved")
    def run(*args):
        if args == ("agent", "list"):
            return {"result": {"agents": []}}
        assert args == ("pane", "get", "w1:p1")
        return {"result": {"pane": {"cwd": str(directory)}}}
    monkeypatch.setitem(globals_, "run", run)
    launches = []
    monkeypatch.setattr(subprocess, "run", lambda args, **kwargs: launches.append((args, kwargs)))
    opencode = tmp_path / "opencode ; 'literal'"
    assert script["restore"](manifest, [entry(directory)], tmp_path / "unused.db", opencode, False) == 0
    assert len(launches) == 1
    args, kwargs = launches[0]
    assert args[:4] == [globals_["HERDR"], "pane", "run", "w1:p1"]
    assert shlex.split(args[4]) == ["exec", "env", f"DOTFILES_AI_STATE_ROOT={directory.parent}",
                                    str(SCRIPT.resolve()), "--pace-start", str(opencode),
                                    "--session", "ses_saved", "--auto"]
    assert kwargs["cwd"] == directory


def test_explicit_restore_still_requires_host_preflight(tmp_path, monkeypatch, capsys):
    script = runpy.run_path(str(SCRIPT))
    monkeypatch.setenv("DOTFILES_AI_STATE_ROOT", str(tmp_path))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT)])
    def blocked(**_):
        raise script["HostPreflightError"](75, "Host recovery blocked")
    monkeypatch.setitem(script["main"].__globals__, "preflight_host", blocked)
    assert script["main"]() == 75
    assert "Host recovery blocked" in capsys.readouterr().err


@pytest.mark.parametrize("fault", ["missing_state", "unsafe_service"])
def test_ordinary_resume_retains_native_admission(tmp_path, fault):
    wrapper, _, env = wrapper_fixture(tmp_path, explicit_recovery=False)
    state = tmp_path / "state"
    if fault == "missing_state":
        (state / ".dotfiles-ai-state").unlink()
    else:
        (state / "xdg/state/opencode/service.json").chmod(0o644)
    result = subprocess.run([wrapper, "--session", "ses_exact"], env=env,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 75
    assert ("centralized state root" if fault == "missing_state" else "shared service") in result.stderr


def pacing_times(results):
    """For each finished start, when it was admitted and when it handed over, soonest admission first."""
    return sorted((float(next(line.removeprefix("pacing-admit:") for line in output[1].splitlines()
                               if line.startswith("pacing-admit:"))),
                   float(next(line.removeprefix("pacing-exec:") for line in output[1].splitlines()
                               if line.startswith("pacing-exec:")))) for output, _ in results)


def test_held_handover_holds_back_the_next_start(tmp_path):
    wrapper, _, env = wrapper_fixture(tmp_path, stall="first")
    processes = [subprocess.Popen([wrapper, "--session", f"ses_{index}"], env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                 for index in range(4)]
    try:
        results = [(process.communicate(timeout=120), process.returncode) for process in processes]
        assert all(code == 0 for _, code in results), results
        paced = pacing_times(results)
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
    admission_gaps = [right[0] - left[0] for left, right in zip(paced, paced[1:])]
    handover_gaps = [right[1] - left[1] for left, right in zip(paced, paced[1:])]
    # The lock lasts until the handover, so the held one holds back the next start.
    assert all(gap >= 4.8 for gap in admission_gaps), admission_gaps
    assert paced[0][1] - paced[0][0] >= 3.5 and all(gap >= 4.8 for gap in handover_gaps), handover_gaps


def test_eighty_concurrent_resumes_drain_with_spacing(tmp_path):
    wrapper, _, env = wrapper_fixture(tmp_path)
    processes = [subprocess.Popen([wrapper, "--session", f"ses_{index}"], env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                 for index in range(80)]
    try:
        results = [(process.communicate(timeout=600), process.returncode) for process in processes]
        assert all(code == 0 for _, code in results), results
        starts = sorted(json.loads(output[0]) for output, _ in results)
        assert {row[0][row[0].index('--session') + 1] for row in starts} == {f"ses_{index}" for index in range(80)}
        assert all(row[0][-1] == "--auto" for row in starts)
        times = sorted(row[1] for row in starts)
        gaps = [right - left for left, right in zip(times, times[1:])]
        paced = pacing_times(results)
        assert all(admission <= handover for admission, handover in paced)
        admission_gaps = [right[0] - left[0] for left, right in zip(paced, paced[1:])]
        handover_gaps = [right[1] - left[1] for left, right in zip(paced, paced[1:])]
        # The lock lasts until the handover, so a start delayed after its admission holds back the
        # next one: handovers keep their spacing.
        assert all(gap >= 4.8 for gap in handover_gaps), {
            "minimum_gap": min(gaps), "minimum_admission_gap": min(admission_gaps),
            "minimum_handover_gap": min(handover_gaps), "first_client_gaps": gaps[:3],
            "first_admission_gaps": admission_gaps[:3], "first_handover_gaps": handover_gaps[:3],
        }
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)


def test_stalled_startup_is_reported_as_contention(tmp_path):
    wrapper, state, env = wrapper_fixture(tmp_path)
    state.mkdir()
    lock = state / "opencode-startup.lock"
    with open(lock, "w") as holder:
        fcntl.flock(holder, fcntl.LOCK_EX)
        result = subprocess.run([wrapper, "--session", "ses_wait"], env=env,
                                capture_output=True, text=True, timeout=35)
    assert result.returncode == 75
    assert "pacing queue stalled" in result.stderr
    assert not (state / "opencode-startup.timestamp").exists()


@pytest.mark.parametrize("filename", ["opencode-startup.lock", "opencode-startup.timestamp"])
def test_startup_rejects_links_without_touching_target(tmp_path, filename):
    wrapper, state, env = wrapper_fixture(tmp_path)
    state.mkdir()
    outside = tmp_path / "outside"
    outside.write_text("preserve\n")
    (state / filename).symlink_to(outside)
    result = subprocess.run([wrapper, "--session", "ses_bad"], env=env,
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == 75
    assert "unsafe" in result.stderr
    assert outside.read_text() == "preserve\n"


@pytest.mark.parametrize("signum", PACE_SIGNALS)
def test_cancelled_pacing_releases_its_lock(tmp_path, signum):
    wrapper, state, env = wrapper_fixture(tmp_path)
    state.mkdir()
    (state / "opencode-startup.timestamp").write_text(str(int(time.time())))
    process = subprocess.Popen([wrapper, "--session", "ses_cancel"], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lock = state / "opencode-startup.lock"
    try:
        deadline = time.monotonic() + 3
        while not lock.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert lock.exists()
        process.send_signal(signum)
        process.communicate(timeout=10)
        assert process.returncode == 128 + signum
        with open(lock, "r+") as released:
            fcntl.flock(released, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


@pytest.mark.parametrize("signum", PACE_SIGNALS)
@pytest.mark.parametrize("acquired", [True, False])
def test_pacing_cancellation_during_native_lock_acquisition(tmp_path, monkeypatch, signum, acquired):
    script = runpy.run_path(str(SCRIPT))
    monkeypatch.setenv("DOTFILES_AI_STATE_ROOT", str(tmp_path))
    lock = tmp_path / "herdr/opencode-startup.lock"
    previous = {number: signal.getsignal(number) for number in PACE_SIGNALS}
    original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    real_flock = fcntl.flock

    def flock(*args, **kwargs):
        # Model a cancel arriving after the lock file exists and before this owner is recorded.
        assert lock.exists()
        blocked = signal.pthread_sigmask(signal.SIG_BLOCK, set())
        assert set(PACE_SIGNALS) <= blocked, "signals are not deferred across the acquisition"
        lock.write_text(str(os.getpid()) if acquired else "other-owner")
        assert signal.getsignal(signum) is not signal.SIG_DFL, f"no handler for signal {signum}"
        os.kill(os.getpid(), signum)
        if not acquired:
            raise BlockingIOError()
        return real_flock(*args, **kwargs)

    monkeypatch.setattr(fcntl, "flock", flock)
    try:
        with pytest.raises(SystemExit) as caught:
            script["pace_start"](["must-not-launch"])
        assert caught.value.code == 128 + signum
        assert signal.pthread_sigmask(signal.SIG_BLOCK, []) == original_mask
        if acquired:
            with open(lock, "r+") as released:
                real_flock(released, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            assert lock.read_text() == "other-owner"
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
        signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)


def test_future_handover_timestamp_waits_as_recent(tmp_path):
    wrapper, state, env = wrapper_fixture(tmp_path)
    state.mkdir()
    (state / "opencode-startup.timestamp").write_text(str(int(time.time()) + 3600) + "\n")
    began = time.monotonic()
    result = subprocess.run([wrapper, "--session", "ses_future"], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr[-300:]
    admit = float(next(line.removeprefix("pacing-admit:") for line in result.stderr.splitlines()
                       if line.startswith("pacing-admit:")))
    # A step back of the clock leaves a timestamp ahead of it: the next start waits as for a recent one.
    assert admit - began >= 5.5, admit - began


def test_old_handover_timestamp_hands_over_at_once(tmp_path):
    wrapper, state, env = wrapper_fixture(tmp_path)
    state.mkdir()
    (state / "opencode-startup.timestamp").write_text(str(int(time.time()) - 3600) + "\n")
    began = time.monotonic()
    result = subprocess.run([wrapper, "--session", "ses_old"], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr[-300:]
    admit = float(next(line.removeprefix("pacing-admit:") for line in result.stderr.splitlines()
                       if line.startswith("pacing-admit:")))
    assert 0 <= admit - began < 3, admit - began


def test_lock_file_is_never_written(tmp_path):
    wrapper, state, env = wrapper_fixture(tmp_path)
    state.mkdir()
    (state / "opencode-startup.timestamp").write_text(str(int(time.time()) - 3600) + "\n")
    result = subprocess.run([wrapper, "--session", "ses_lock"], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr[-300:]
    lock = state / "opencode-startup.lock"
    assert lock.is_file() and lock.read_bytes() == b""


def test_lock_replaced_during_the_wait_queues_again(tmp_path):
    wrapper, state, env = wrapper_fixture(tmp_path)
    state.mkdir()
    (state / "opencode-startup.timestamp").write_text(str(int(time.time())) + "\n")
    lock = state / "opencode-startup.lock"
    began = time.monotonic()
    process = subprocess.Popen([wrapper, "--session", "ses_relock"], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        deadline = time.monotonic() + 5
        while not lock.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert lock.exists(), "the start did not take the lock"
        lock.unlink()  # an older wrapper removes the lock file while this start waits
        _, err = process.communicate(timeout=40)
        assert process.returncode == 0, err[-300:]
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    admit = float(next(line.removeprefix("pacing-admit:") for line in err.splitlines()
                       if line.startswith("pacing-admit:")))
    # The unlinked lock is no longer the path's: the start queues again on the new file and waits again.
    assert admit - began >= 11, admit - began


def test_capture_retains_missing_observed_as_uncertain(monkeypatch, tmp_path):
    script = runpy.run_path(str(SCRIPT))
    manifest = seed(tmp_path, 'observed')
    inventory(monkeypatch, script, [])
    script['capture'](manifest)
    assert json.loads(manifest.read_text()) == {
        'schema_version': 3, 'sessions': [entry(tmp_path, 'uncertain')]}


def test_v3_duplicate_views_and_short_session_argument(tmp_path):
    script = runpy.run_path(str(SCRIPT))
    assert script['session_argument'](['opencode', '-s', 'ses_saved']) == 'ses_saved'
    entries = [entry(tmp_path, 'observed'), {**entry(tmp_path, 'observed'), 'pane_id': 'w1:p2'}]
    assert script['validate_entries']({'schema_version': 3, 'sessions': entries}) == entries


def test_uncertain_restore_refuses_before_any_runtime_access(monkeypatch, tmp_path):
    script = runpy.run_path(str(SCRIPT))
    def forbidden(*args, **kwargs):
        pytest.fail('uncertain mapping must not reach runtime')
    monkeypatch.setitem(script['restore'].__globals__, 'runtime_major', forbidden)
    assert script['restore'](tmp_path / 'manifest', [entry(tmp_path, 'uncertain')],
                             tmp_path / 'database', tmp_path / 'opencode', False) == 1
