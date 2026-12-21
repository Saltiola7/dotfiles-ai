import os
from pathlib import Path
import runpy
import subprocess

import pytest


ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "dot_local/share/dotfiles-ai/opencode-upgrade.py"
MODULE = runpy.run_path(str(SCRIPT))
Generation = MODULE["Generation"]
Refusal = MODULE["Refusal"]


@pytest.mark.parametrize(("change", "error"), [
    (None, None),
    ("active", "active session"),
    ("jobs", "background job"),
    ("shell", "shell is running"),
    ("pty", "PTY"),
    ("permission", "unanswered prompt"),
    ("form", "unanswered prompt"),
    ("churn", "loaded locations changed"),
    ("bad_scope", "activity location is unverified"),
    ("unknown_job", "job activity is unverified"),
])
def test_quiet_requires_all_loaded_locations(tmp_path, monkeypatch, change, error):
    upgrade = MODULE["Upgrade"](tmp_path)
    first, second = "/one", "/second workspace"
    visits = []
    location_checks = 0

    def read(service, deadline, route, query=None):
        nonlocal location_checks
        if route == "/api/session/active":
            return {"data": {"ses_fixture": {"type": "running"}} if change == "active" else {}}
        if route == "/api/experimental/job":
            status = "running" if change == "jobs" else "unexpected" if change == "unknown_job" else "completed"
            return {"data": [{"status": status}]}
        if route == "/api/debug/location":
            location_checks += 1
            return [{"directory": directory} for directory in
                    ([first] if change == "churn" and location_checks > 1 else [first, second])]
        assert query is not None
        directory = query["location[directory]"]
        visits.append((directory, route))
        active_route = {
            "shell": "/api/shell", "pty": "/api/pty",
            "permission": "/api/permission/request", "form": "/api/form",
        }.get(change)
        return {"location": {"directory": first if change == "bad_scope" else directory},
                "data": [{"status": "running"}] if directory == second and route == active_route else []}

    monkeypatch.setattr(upgrade, "request", read)
    if error is None:
        upgrade.quiet(None)
        assert visits == [
            (directory, route) for directory in (first, second)
            for route in ("/api/shell", "/api/pty", "/api/permission/request", "/api/form")
        ]
    else:
        with pytest.raises(Refusal, match=error):
            upgrade.quiet(None)


@pytest.mark.parametrize(("case", "status", "actions", "diagnostic"), [
    ("current", 0, ["quiet", "install"], "is current"),
    ("update", 0, ["quiet", "install", "quiet", "restart"], "OpenCode upgraded"),
    ("already_installed", 0, ["quiet", "install", "quiet", "restart"], "OpenCode upgraded"),
    ("busy", 75, ["quiet"], "preflight"),
    ("new_work", 75, ["quiet", "install", "quiet"], "awaiting activation"),
    ("failed_install", 75, ["quiet", "install"], "Installation may have changed"),
    ("wrong_owner", 75, [], "preflight"),
    ("downgrade", 75, ["quiet", "install"], "transition is not qualified"),
    ("new_minor", 75, ["quiet", "install"], "transition is not qualified"),
    ("activation_failure", 75, ["quiet", "install", "quiet", "restart"], "service activation"),
])
def test_upgrade_mutation_order(tmp_path, monkeypatch, capsys, case, status, actions, diagnostic):
    start, update = (2, 6, 5), (2, 6, 6)
    upgrade = MODULE["Upgrade"](tmp_path)
    original = Generation(123, 456, 49374, "fixture private credential", start, ())
    observed = []
    versions = iter([
        update if case == "already_installed" else start,
        ({"current": start, "downgrade": (2, 6, 4), "new_minor": (2, 7, 0)}).get(case, update),
    ])
    monkeypatch.setattr(upgrade, "lock", lambda: os.open(os.devnull, os.O_RDONLY))
    monkeypatch.setattr(upgrade, "installed", lambda: next(versions))
    monkeypatch.setattr(upgrade, "clients", lambda _: frozenset())
    monkeypatch.setattr(upgrade, "running_integrations", frozenset)

    def generation():
        if case == "wrong_owner":
            raise ValueError("private path")
        return original

    def quiet(service):
        assert service is original
        observed.append("quiet")
        if case == "busy" or (case == "new_work" and "install" in observed):
            raise Refusal("active work")

    def native(*argv, timeout=5):
        if argv[-1] in {"state", "data"}:
            return str(tmp_path / argv[-1] / "opencode")
        assert argv == (upgrade.wrapper, "upgrade")
        observed.append("install")
        if case == "failed_install":
            raise subprocess.CalledProcessError(23, argv, stderr="synthetic private updater error")
        return ""

    def activate(previous, installed, clients, integrations):
        assert previous is original and installed == update and not clients and not integrations
        observed.append("restart")
        if case == "activation_failure":
            raise Refusal("terminal connections could not be verified")

    monkeypatch.setattr(upgrade, "generation", generation)
    monkeypatch.setattr(upgrade, "quiet", quiet)
    monkeypatch.setattr(upgrade, "activate", activate)
    monkeypatch.setitem(MODULE["Upgrade"].upgrade.__globals__, "run", native)

    assert upgrade.upgrade() == status
    assert observed == actions
    capture = capsys.readouterr()
    output = capture.out + capture.err
    assert diagnostic in output
    assert "private" not in output


def test_upgrade_rejects_arguments_without_invoking_the_helper(tmp_path):
    command = ROOT / "dot_local/bin/executable_opencode-upgrade"
    result = subprocess.run(["/bin/bash", str(command), "--force"], env={"HOME": str(tmp_path)},
                            text=True, capture_output=True, check=False)
    assert result.returncode == 64
    assert result.stderr == "Usage: opencode-upgrade\n"


def test_missing_upgrade_helper_does_not_disclose_its_path(tmp_path):
    command = ROOT / "dot_local/bin/executable_opencode-upgrade"
    result = subprocess.run(["/bin/bash", str(command)], env={"HOME": str(tmp_path)},
                            text=True, capture_output=True, check=False)
    assert result.returncode == 75
    assert "managed helper is unavailable" in result.stderr
    assert str(tmp_path) not in result.stderr


def test_upgrade_lock_is_exclusive_and_refuses_links(tmp_path):
    upgrade = MODULE["Upgrade"](tmp_path)
    upgrade.runtime = tmp_path
    tmp_path.chmod(0o700)
    lock = upgrade.lock()
    try:
        with pytest.raises(Refusal, match="another managed transition"):
            upgrade.lock()
    finally:
        os.close(lock)
    lock_path = tmp_path / "dotfiles-ai-opencode-upgrade.lock"
    lock_path.unlink()
    unrelated = tmp_path / "unrelated"
    unrelated.write_text("unchanged")
    lock_path.symlink_to(unrelated)
    with pytest.raises(OSError):
        upgrade.lock()
    assert unrelated.read_text() == "unchanged"


def test_unverified_generation_does_not_receive_credentials(tmp_path, monkeypatch):
    upgrade = MODULE["Upgrade"](tmp_path)
    service = Generation(123, 456, 49374, "synthetic private credential", (2, 6, 5), ())
    writes = []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def sendall(self, content):
            writes.append(content)

    monkeypatch.setattr(MODULE["socket"], "create_connection", lambda *_args, **_kwargs: Connection())
    monkeypatch.setitem(upgrade.activity, "verify_connected_peer", lambda *_: None)
    monkeypatch.setitem(upgrade.process, "start_time", lambda _: 457)
    with pytest.raises(Refusal, match="process identity changed"):
        upgrade.request(service, MODULE["time"].monotonic() + 1, "/api/info")
    assert writes == [b"GET "]


@pytest.mark.parametrize("change", ["endpoint", "credentials", "client"])
def test_replacement_verification_never_retries_the_restart(tmp_path, monkeypatch, change):
    upgrade = MODULE["Upgrade"](tmp_path)
    old = Generation(1, 11, 49374, "old", (2, 6, 5), ())
    installed = (2, 6, 6)
    replacement = Generation(2, 22, 49375 if change == "endpoint" else old.port,
                             "new" if change == "credentials" else old.authorization, installed, ())
    restart = []
    clients = frozenset([MODULE["Client"](3, 33, 1)])

    def run(*argv, timeout):
        restart.append(argv)

    monkeypatch.setitem(MODULE["Upgrade"].activate.__globals__, "run", run)
    monkeypatch.setattr(upgrade, "generation", lambda: replacement)
    monkeypatch.setattr(upgrade, "clients", lambda _: frozenset())
    clock = iter([0.0, 0.1, 36.0])
    monkeypatch.setattr(MODULE["time"], "monotonic", lambda: next(clock))
    monkeypatch.setattr(MODULE["time"], "sleep", lambda _: None)
    with pytest.raises(Refusal, match="replacement readiness or original terminal connections"):
        upgrade.activate(old, installed, clients, frozenset())
    assert restart == [("/usr/bin/systemctl", "--user", "restart", "opencode-shared.service")]
