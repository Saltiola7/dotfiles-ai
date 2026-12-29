"""OpenCode service doubles and the real, restartable Initiative journal."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import pwd
import sys
from threading import Barrier, Event
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import core, initiative_controller as ic, initiative_opencode as wire, lifecycle as l
from integration_coordinator import relay_cli, relay_native as native, session_relay as relay
from test_initiative_managed_registration import HeldWriter, Registration, managed
from test_initiative_service import managed as enrolled, preview
from test_draft_worker_batch import APPROVED_AT, EXPIRES, NOW, Fixture, batch, selection


MODEL = {"providerID": "fixture", "id": "test", "variant": "medium"}
HEAD = "f" * 40
ORIGIN, A, B = "ses_Origin", "ses_First", "ses_Second"


def session(sid, **extra):
    return {"id": sid, "agent": "build", "location": {"directory": "/private/checkout"},
            "model": MODEL, "projectID": "fixture", "time": {"created": 100, "updated": 200},
            "title": "Index documents", **extra}


class Service:
    def __init__(self, host="omarchy"):
        self.witness = wire.Qualification("http://127.0.0.1:4019", 172, "2.5.0", "a" * 64)
        self.client = native.Native(host, self.witness, self)
        self.sessions = {sid: session(sid) for sid in (ORIGIN, A, B)}
        self.busy = {}
        self.inbox = {}
        self.messages = {}
        self.posts = []
        self.reads = []
        self.lose_ack = False
        self.disconnected = set()
        self.next_page = None

    def qualification(self):
        return self.witness

    def request(self, method, path, payload=None):
        parts = path.split("?")[0].split("/")
        assert parts[:3] == ["", "api", "session"]
        if method == "GET":
            self.reads.append(path)
        if path == "/api/session/active":
            return wire.Response(200, {"data": self.busy})
        if len(parts) == 3:
            return wire.Response(200, {"data": list(self.sessions.values()), "cursor": {"next": self.next_page}})
        sid = parts[3]
        if sid in self.disconnected:
            raise OSError("unavailable")
        if method == "POST":
            assert payload is not None
            assert parts[4:] == ["prompt"] and payload["delivery"] == "queue" and payload["resume"] is True
            self.posts.append((sid, payload))
            self.inbox.setdefault(sid, []).append({
                "id": payload["id"], "type": "user", "sessionID": sid, "delivery": "queue",
                "payload": {"text": payload["text"], "metadata": payload["metadata"]},
            })
            if self.lose_ack:
                raise TimeoutError
            return wire.Response(200, {"data": self.inbox[sid][-1]})
        assert method == "GET"
        if len(parts) == 4:
            return wire.Response(200, {"data": self.sessions[sid]})
        if parts[4] == "inbox":
            return wire.Response(200, {"data": self.inbox.get(sid, [])})
        assert parts[4] == "message"
        if len(parts) == 5:
            rows = [v for (key, _), v in self.messages.items() if key == sid]
            return wire.Response(200, {"data": rows[::-1], "cursor": {"next": None}})
        if (sid, parts[5]) not in self.messages:
            return wire.Response(404, {"_tag": "MessageNotFoundError"})
        return wire.Response(200, {"data": self.messages[sid, parts[5]]})

    def consume(self, sid):
        item = self.inbox[sid].pop(0)
        result = {"type": "user", "id": item["id"], **item["payload"], "time": {"created": 1000}}
        self.messages[sid, item["id"]] = result
        return result

    def answer(self, sid, req, sequence=1, kind="result", summary="Ready", **changes):
        mid = "msg_Reply" + str(len(self.messages))
        body = dict(schema_version=1, request=req, revision=HEAD, sequence=sequence, kind=kind,
                    summary=summary, evidence="9" * 64)
        body.update(changes)
        result = {"id": mid, "type": "assistant", "agent": "build", "model": MODEL,
                  "time": {"created": 1000 + sequence, "completed": 2000 + sequence},
                  "finish": "stop", "content": [{"type": "reasoning", "text": "hidden"},
                                                  {"type": "text", "text": json.dumps(body)}]}
        self.messages[sid, mid] = result
        return result


WORKSTATION_ROLE = "[data.dotfiles_ai.linux_workstation]\nenabled = true\n"
REMOTE_ROLE = "[data.dotfiles_ai.remote_user_environment]\nenabled = true\n"


def managed_relay_platform(monkeypatch, tmp_path):
    root = tmp_path / "filesystem"
    home = root / "account"
    role = home / ".config/dotfiles-ai/chezmoi.toml"
    role.parent.mkdir(parents=True)
    release = tmp_path / "os-release"
    kernel = SimpleNamespace(sysname="Linux", machine="aarch64")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: SimpleNamespace(pw_dir=str(home)))
    monkeypatch.setattr(os, "uname", lambda: kernel)
    monkeypatch.setattr(relay_cli, "_ROLE_ROOT", root, raising=False)
    monkeypatch.setattr(relay_cli, "_OS_RELEASE_PATHS", (release,), raising=False)
    return home, role, release, kernel


def write_relay_role(role, contents):
    role.write_text(contents)
    role.chmod(0o600)


@pytest.fixture
def managed_relay_host(monkeypatch, tmp_path):
    home, role, release, kernel = managed_relay_platform(monkeypatch, tmp_path)
    release.write_text("ID=archarm\n")

    def cached_release():
        pytest.fail("relay must use fresh OS release evidence")

    monkeypatch.setattr("platform.freedesktop_os_release", cached_release)
    inventory = Service()
    lookups = []
    transports = []
    fixture = SimpleNamespace(home=home, role=role, release=release, kernel=kernel, inventory=inventory,
                              lookups=lookups, transports=transports, before_writer=None, on_connection=None,
                              connection_error=None, on_qualification=None, loopback_transport=wire.LoopbackTransport)

    def connection(worktree):
        lookups.append(("credential", worktree))
        if fixture.on_connection:
            fixture.on_connection()
        if fixture.connection_error:
            raise fixture.connection_error
        return {"endpoint": inventory.witness.origin, "pid": inventory.witness.pid,
                "version": inventory.witness.version, "environment": {"OPENCODE_PASSWORD": "fixture"}}

    def credential_owner(path):
        assert Path(path) == ROOT / "private_dot_config/dotfiles-ai/continuous_validation/feedback.py"
        lookups.append(("service", path))
        return {"_opencode_service": connection}

    def transport(approved, password):
        assert approved == inventory.witness and password == "fixture"
        transports.append(approved)
        return inventory

    def installed_writer(package):
        if fixture.before_writer:
            fixture.before_writer()
        return inventory.witness.writer_digest

    def qualification():
        if fixture.on_qualification:
            return fixture.on_qualification()
        return inventory.witness

    monkeypatch.setattr(inventory, "qualification", qualification)
    monkeypatch.setattr(relay_cli.runpy, "run_path", credential_owner)
    monkeypatch.setattr(wire, "LoopbackTransport", transport)
    monkeypatch.setattr(relay_cli.service, "installed_writer_digest", installed_writer)
    return fixture


@pytest.mark.parametrize("configured", [True, False], ids=["archarm", "unconfigured"])
def test_managed_relay_direct_requires_current_role(managed_relay_host, configured):
    host = managed_relay_host
    if configured:
        write_relay_role(host.role, WORKSTATION_ROLE)
        assert relay_cli._local_reader().client.host == "omarchy"
        assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    else:
        host.release.write_text("ID=omarchy\n")
        with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
            relay_cli._local_reader()
        assert host.lookups == []
    assert host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize(("role_text", "release", "machine", "expected"), [
    (WORKSTATION_ROLE, "ID=omarchy", "x86_64", "omarchy"),
    (WORKSTATION_ROLE, "ID=omarchy", "amd64", "omarchy"),
    (WORKSTATION_ROLE, "ID=omarchy", "arm64", "omarchy"),
    (WORKSTATION_ROLE, "ID=omarchy", "aarch64", "omarchy"),
    (WORKSTATION_ROLE, "ID=arch", "aarch64", "omarchy"),
    (WORKSTATION_ROLE, 'ID=arch\nVERSION_ID=""', "aarch64", "omarchy"),
    (WORKSTATION_ROLE, "ID=archarm", "arm64", "omarchy"),
    (REMOTE_ROLE, 'ID=rhel\nVERSION_ID="10.2"', "amd64", "rhel"),
    (REMOTE_ROLE, "ID=rhel\nVERSION_ID=10", "x86_64", "rhel"),
    (WORKSTATION_ROLE, "ID=arch", "x86_64", None),
    (WORKSTATION_ROLE, "ID=archarm", "amd64", None),
    (WORKSTATION_ROLE, "ID=omarchy", "i686", None),
    (REMOTE_ROLE, "ID=rhel\nVERSION_ID=10.1", "aarch64", None),
    (REMOTE_ROLE, "ID=rhel\nVERSION_ID=9.9", "x86_64", None),
    (REMOTE_ROLE, "ID=rhel\nVERSION_ID=100", "x86_64", None),
    (REMOTE_ROLE, "ID=rhel\nVERSION_ID=10.invalid", "x86_64", None),
    (REMOTE_ROLE, "ID=rhel", "x86_64", None),
    (REMOTE_ROLE, "ID=omarchy", "amd64", None),
    (WORKSTATION_ROLE, "ID=rhel\nVERSION_ID=10", "amd64", None),
    (WORKSTATION_ROLE, "ID=other\nID_LIKE=omarchy", "amd64", None),
    (WORKSTATION_ROLE, "NAME=omarchy", "amd64", None),
    (WORKSTATION_ROLE, 'ID="omarchy', "amd64", None),
    (WORKSTATION_ROLE, "ID=other\nID=omarchy", "amd64", None),
    (WORKSTATION_ROLE, None, "amd64", None),
    (WORKSTATION_ROLE, "ID=omarchy", "", None),
])
def test_managed_relay_platform_matrix(managed_relay_host, role_text, release, machine, expected):
    host = managed_relay_host
    write_relay_role(host.role, role_text)
    host.kernel.machine = machine
    if release is None:
        host.release.unlink()
    else:
        host.release.write_text(release + "\n")
    if expected is None:
        with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
            relay_cli._local_reader()
        assert host.lookups == []
    else:
        assert relay_cli._local_reader().client.host == expected
        assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("role_text", [
    "",
    "[data.dotfiles_ai]\n",
    "[data]\ndotfiles_ai = true\n",
    "[[data.dotfiles_ai.linux_workstation]]\nenabled = true\n",
    "[data.dotfiles_ai]\nlinux_workstation = true\n",
    "[data.dotfiles_ai.linux_workstation]\nenabled = 1\n",
    WORKSTATION_ROLE + "enabled = true\n",
    WORKSTATION_ROLE + REMOTE_ROLE,
    WORKSTATION_ROLE + "[data.dotfiles_ai.headless_server]\nenabled = true\n",
    WORKSTATION_ROLE + "[data.dotfiles_ai.remote_user_environment]\nenabled = 'false'\n",
    WORKSTATION_ROLE + "[data.dotfiles_ai.headless_server]\nenabled = 0\n",
])
def test_managed_relay_rejects_malformed_or_conflicting_roles(managed_relay_host, role_text):
    host = managed_relay_host
    host.release.write_text("ID=omarchy\n")
    write_relay_role(host.role, role_text)
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert host.lookups == host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("unsafe", ["mode", "owner", "parent-owner", "symlink", "hardlink", "directory",
                                   "fifo", "parent-link", "oversize", "encoding"])
def test_managed_relay_requires_private_regular_role(managed_relay_host, monkeypatch, unsafe):
    host = managed_relay_host
    role = host.role
    host.release.write_text("ID=omarchy\n")
    write_relay_role(role, WORKSTATION_ROLE)
    wrong_owner_reads = []
    if unsafe == "mode":
        role.chmod(0o640)
    elif unsafe in ("owner", "parent-owner"):
        target = (role if unsafe == "owner" else role.parent).stat()
        fstat = os.fstat

        def with_wrong_owner(fd):
            info = fstat(fd)
            if not os.path.samestat(info, target):
                return info
            wrong_owner_reads.append(fd)
            fields = list(info)
            fields[4] = os.getuid() + 1
            return os.stat_result(fields, {"st_mtime_ns": info.st_mtime_ns, "st_ctime_ns": info.st_ctime_ns})

        monkeypatch.setattr(os, "fstat", with_wrong_owner)
    elif unsafe in ("symlink", "hardlink"):
        target = role.with_name("other.toml")
        role.rename(target)
        if unsafe == "symlink":
            role.symlink_to(target)
        else:
            os.link(target, role)
    elif unsafe in ("directory", "fifo"):
        role.unlink()
        if unsafe == "directory":
            role.mkdir()
        else:
            os.mkfifo(role)
    elif unsafe == "parent-link":
        target = role.parent.with_name("other")
        role.parent.rename(target)
        role.parent.symlink_to(target, target_is_directory=True)
    elif unsafe == "oversize":
        role.write_text(WORKSTATION_ROLE + "#" * core.RECORD_LIMIT)
    else:
        role.write_bytes(b"\xff")
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    if unsafe in ("owner", "parent-owner"):
        assert len(wrong_owner_reads) == 1
    assert host.lookups == host.inventory.reads == host.inventory.posts == []


def test_managed_relay_uses_invoking_account_not_environment(managed_relay_host, monkeypatch, tmp_path):
    host = managed_relay_host
    override = tmp_path / "override"
    alternative_role = override / ".config/dotfiles-ai/chezmoi.toml"
    alternative_role.parent.mkdir(parents=True)
    write_relay_role(alternative_role, WORKSTATION_ROLE)
    monkeypatch.setenv("HOME", str(override))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(override / ".config"))
    monkeypatch.setenv("CHEZMOI_CONFIG_FILE", str(alternative_role))
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert host.lookups == []
    write_relay_role(host.role, WORKSTATION_ROLE + "[data.dotfiles_ai.headless_server]\nenabled = false\n")
    assert relay_cli._local_reader().client.host == "omarchy"
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert host.lookups[1] == ("credential", host.home)
    assert host.inventory.reads == host.inventory.posts == []


def test_managed_relay_reads_fresh_role_and_platform_each_operation(managed_relay_host):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    assert relay_cli._local_reader().client.host == "omarchy"
    write_relay_role(host.role, REMOTE_ROLE)
    host.release.write_text("ID=rhel\nVERSION_ID=10.3\n")
    host.kernel.machine = "x86_64"
    assert relay_cli._local_reader().client.host == "rhel"
    host.release.write_text("ID=rhel\nVERSION_ID=9.8\n")
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    host.release.write_text("ID=rhel\nVERSION_ID=10\n")
    host.kernel.sysname = "Darwin"
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert [kind for kind, _ in host.lookups] == ["service", "credential"] * 2
    assert host.inventory.reads == host.inventory.posts == []


def test_managed_relay_refuses_role_replaced_during_read(managed_relay_host, monkeypatch):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    original = os.fstat

    def replace_during_read(fd):
        info = original(fd)
        if info.st_ino == before.st_ino and info.st_dev == before.st_dev:
            replacement = host.role.with_suffix(".new")
            write_relay_role(replacement, WORKSTATION_ROLE)
            replacement.replace(host.role)
        return info

    before = host.role.stat()
    monkeypatch.setattr(os, "fstat", replace_during_read)
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert host.lookups == host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("comparison", [2, 3], ids=["before-service", "before-return"])
@pytest.mark.parametrize("change", ["role", "identity"])
def test_managed_relay_rechecks_role_after_os_read(managed_relay_host, monkeypatch, comparison, change):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    read_release = relay_cli._current_os_release
    samples = 0

    def os_read():
        nonlocal samples
        evidence = read_release()
        samples += 1
        if samples == comparison:
            replacement = host.role.with_suffix(".new")
            write_relay_role(replacement, REMOTE_ROLE if change == "role" else WORKSTATION_ROLE)
            replacement.replace(host.role)
        return evidence

    monkeypatch.setattr(relay_cli, "_current_os_release", os_read)
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert samples == comparison
    assert [kind for kind, _ in host.lookups] == ([] if comparison == 2 else ["service", "credential"])
    assert host.transports == host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("comparison", [2, 4], ids=["before-service", "before-return"])
@pytest.mark.parametrize("change", ["replacement", "higher-priority"])
def test_managed_relay_rechecks_release_after_role_walk(managed_relay_host, monkeypatch, comparison, change):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    primary = host.release.with_name("etc-os-release")
    monkeypatch.setattr(relay_cli, "_OS_RELEASE_PATHS", (primary, host.release))
    read_release, opening = relay_cli._current_os_release, os.open
    samples = 0
    changed = False

    def os_read():
        nonlocal samples
        result = read_release()
        samples += 1
        return result

    def open_path(path, flags, *args, dir_fd=None):
        nonlocal changed
        if not changed and samples == comparison and flags & os.O_DIRECTORY and dir_fd is None:
            assert Path(path) == host.home.parent
            if change == "replacement":
                replacement = host.release.with_suffix(".new")
                replacement.write_bytes(host.release.read_bytes())
                replacement.replace(host.release)
            else:
                primary.symlink_to(host.release)
            changed = True
        return opening(path, flags, *args, dir_fd=dir_fd)

    monkeypatch.setattr(relay_cli, "_current_os_release", os_read)
    monkeypatch.setattr(os, "open", open_path)
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert changed and samples == comparison
    assert [kind for kind, _ in host.lookups] == ([] if comparison == 2 else ["service", "credential"])
    assert len(host.transports) == int(comparison == 4)
    assert host.inventory.reads == host.inventory.posts == []


def test_managed_relay_refuses_parent_replaced_by_link_to_same_leaf(managed_relay_host, monkeypatch):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    before = host.role.stat()
    fstat = os.fstat
    moved = False

    def swap_parent(fd):
        nonlocal moved
        info = fstat(fd)
        if not moved and os.path.samestat(info, before):
            parent = host.role.parent
            target = parent.with_name("moved")
            parent.rename(target)
            parent.symlink_to(target, target_is_directory=True)
            assert os.path.samestat(host.role.lstat(), before)
            moved = True
        return info

    monkeypatch.setattr(os, "fstat", swap_parent)
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_host()
    assert moved
    assert host.lookups == host.transports == host.inventory.reads == host.inventory.posts == []


def test_managed_relay_role_walk_stays_in_fixture_root(managed_relay_host, monkeypatch):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    opening = os.open
    roots = []

    def open_directory(path, flags, *args, dir_fd=None):
        if flags & os.O_DIRECTORY and dir_fd is None:
            assert Path(path) == host.home.parent
            roots.append(path)
        return opening(path, flags, *args, dir_fd=dir_fd)

    monkeypatch.setattr(os, "open", open_directory)
    assert relay_cli._local_reader().client.host == "omarchy"
    assert roots
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("account_path", ["relative", "outside-root", "dot-dot"])
def test_managed_relay_rejects_home_outside_role_root(managed_relay_host, monkeypatch, account_path):
    host = managed_relay_host
    outside = host.home.parent.with_name("outside")
    outside_role = outside / ".config/dotfiles-ai/chezmoi.toml"
    outside_role.parent.mkdir(parents=True)
    write_relay_role(outside_role, WORKSTATION_ROLE)
    home = {"relative": Path("account"), "outside-root": outside, "dot-dot": host.home / ".." / "account"}
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: SimpleNamespace(pw_dir=str(home[account_path])))
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert host.lookups == host.transports == host.inventory.reads == host.inventory.posts == []


def test_managed_relay_direct_refuses_mismatched_service_witness(managed_relay_host):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    host.on_qualification = lambda: replace(host.inventory.witness, pid=host.inventory.witness.pid + 1)
    with pytest.raises(core.Unavailable, match="^relay_service_changed$"):
        relay_cli._local_reader()
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert len(host.transports) == 1 and host.inventory.reads == host.inventory.posts == []


def test_managed_relay_rechecks_role_after_qualifying_service(managed_relay_host):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)

    def switch_role():
        write_relay_role(host.role, REMOTE_ROLE)
        return host.inventory.witness

    host.on_qualification = switch_role
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert len(host.transports) == 1 and host.inventory.reads == host.inventory.posts == []


def test_managed_relay_direct_bounds_missing_service(managed_relay_host):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    host.connection_error = OSError("private fixture service failure")
    with pytest.raises(core.Unavailable, match="^native_service_unavailable$"):
        relay_cli._local_reader()
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert host.transports == host.inventory.reads == host.inventory.posts == []


def test_managed_relay_os_release_precedence_and_symlink(managed_relay_host, monkeypatch):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    primary = host.release.with_name("etc-os-release")
    monkeypatch.setattr(relay_cli, "_OS_RELEASE_PATHS", (primary, host.release))
    assert relay_cli._local_reader().client.host == "omarchy"
    primary.write_text("ID=other\n")
    with pytest.raises(core.Invalid, match="^relay_host_unavailable$"):
        relay_cli._local_reader()
    primary.unlink()
    primary.symlink_to(host.release)
    assert relay_cli._local_reader().client.host == "omarchy"
    assert [kind for kind, _ in host.lookups] == ["service", "credential"] * 2
    assert host.inventory.reads == host.inventory.posts == []


class Policy:
    """Native permissions and current task evidence live outside the journal."""
    allowed = None
    revision = HEAD
    stopped = False
    now = 10

    @contextmanager
    def guard(self, plan, operation):
        yield lambda: self.allowed if not self.stopped else None

    def current(self, plan, route):
        return self.revision == plan.revision


@pytest.fixture
def setup(tmp_path):
    service, policy = Service(), Policy()
    client = service.client
    plan = relay.Plan(1, client.route(ORIGIN), "msg_Turn", "index", HEAD, "ask",
                      (client.route(A), client.route(B)), "Check readiness", "Send status",
                      "public facts", "e" * 64, 3, 100)
    store = ic.ExecutionStore(tmp_path / "journal.sqlite")
    policy.allowed = plan.digest

    def reopen():
        return relay.Relay(ic.ExecutionStore(store.path, initialize=False),
                           {"omarchy": client}, policy, clock=lambda: policy.now)

    return reopen, plan, service, policy


def test_lost_ack_racing_recovery_and_one_consolidated_return(setup):
    reopen, plan, service, policy = setup
    service.lose_ack = True
    barrier = Barrier(2)

    def tick(_):
        runtime = reopen()
        barrier.wait()
        runtime.step(runtime.start(plan))

    with ThreadPoolExecutor(2) as workers:
        list(workers.map(tick, range(2)))
    assert sorted(sid for sid, _ in service.posts) == [A, B]
    runtime = reopen()
    key = runtime.start(plan)
    assert {r["state"] for r in runtime.step(key)["items"]} == {"queued"}
    req = {s: service.consume(s)["metadata"]["request"] for s in (A, B)}
    service.answer(A, req[B], summary="Unrelated")
    service.answer(A, req[A], kind="progress")
    service.answer(A, req[A], 2, "result", "Ready")
    service.answer(B, req[B], kind="question", summary="Approve deployment?")
    service.disconnected.add(ORIGIN)
    report = reopen().step(key)
    assert [i["kind"] for i in report["items"]] == ["result", "question"]
    assert len(service.posts) == 2 and report["decisions"] == 1
    service.disconnected.clear()
    reopen().step(key)
    assert [sid for sid, _ in service.posts].count(ORIGIN) == 1
    assert "Approve deployment" not in service.posts[-1][1]["text"]
    service.consume(ORIGIN)
    service.answer(B, req[B], 2)
    report = reopen().step(key)
    assert report["return"] == "consumed" and report["decisions"] == 0
    assert report["usage"]["wakes"] == 3 and report["usage"]["tokens"] is None
    assert report["items"][1]["late"] is True
    assert len(service.posts) == 3
    assert all(len(payload["text"].encode()) <= 1024 for _, payload in service.posts)
    assert "hidden" not in json.dumps(report)


@pytest.mark.parametrize("mutation", [
    {"purpose": "Different"}, {"wake_limit": 1}, {"revision": "4" * 40},
    {"data_scope": "different"}, {"response": "Other"},
])
def test_preview_denial_and_drift_have_no_effect(setup, mutation):
    reopen, plan, service, policy = setup
    assert plan.preview()["digest"] == plan.digest
    assert relay.parse_plan(json.loads(json.dumps(asdict(plan)))) == plan
    with pytest.raises(core.Conflict):
        reopen().start(replace(plan, **mutation))
    with pytest.raises(core.Conflict):
        reopen().start(replace(plan, recipients=plan.recipients[::-1]))
    policy.allowed = None
    with pytest.raises(core.Conflict):
        reopen().start(plan)
    assert not service.posts


@pytest.mark.parametrize("wrong", [
    {"sessionID": B}, {"id": "msg_Other"}, {"type": "assistant"}, {"metadata": {}},
    {"payload": {}}, {"text": "approved"}, {"files": [{}]},
])
def test_exact_consumed_readback_is_required_even_after_expiry(setup, wrong):
    reopen, plan, service, policy = setup
    key = reopen().start(plan)
    service.busy[B] = {"type": "running"}
    reopen().step(key)
    service.inbox[A][0].pop("sessionID")
    assert reopen().step(key)["items"][0]["state"] != "queued"
    actual = service.consume(A)
    original = actual.copy()
    actual.update(wrong)
    policy.now = plan.expires_at
    service.busy.clear()
    assert reopen().step(key)["items"][0]["state"] != "consumed"
    actual.clear()
    actual.update(original)
    service.disconnected.add(B)
    assert reopen().step(key)["items"][0]["state"] == "consumed"
    assert len(service.posts) == 1


@pytest.mark.parametrize("sid", [B, ORIGIN])
@pytest.mark.parametrize("consumed", [False, True])
@pytest.mark.parametrize("change", ["service", "checkout"])
def test_delivery_readback_binds_both_sides_of_the_get(setup, monkeypatch, sid, consumed, change):
    reopen, initial, local, policy = setup
    remote = Service("rhel")
    plan = replace(initial, recipients=(local.client.route(A), remote.client.route(B)))
    policy.allowed = plan.digest
    runtime = reopen()
    runtime.hosts = {"omarchy": local.client, "rhel": remote.client}
    key = runtime.start(plan)
    if sid == B and not consumed:
        remote.busy[B] = {"type": "running"}
    runtime.step(key)
    remote.busy.clear()
    local.answer(A, local.consume(A)["metadata"]["request"], kind="question")
    service = remote if sid == B else local
    if sid == ORIGIN:
        runtime.step(key)
    if consumed:
        service.consume(sid)
    get = service.request
    location = service.sessions[sid]["location"]

    def switch(method, path, payload=None):
        evidence = f"/api/session/{sid}/" + ("message/" if consumed else "inbox")
        if method == "GET" and path.startswith(evidence) and any(s == sid for s, _ in service.posts):
            if change == "service":
                service.witness = replace(service.witness, pid=service.witness.pid + 1)
            else:
                service.sessions[sid]["location"] = {"directory": "/other"}
        return get(method, path, payload)

    monkeypatch.setattr(service, "request", switch)
    held = runtime.step(key)
    if sid == B:
        assert held["items"][1]["state"] == "claimed" and held["items"][1]["hold"]
        assert held["return"] == "pending" and [s for s, _ in local.posts] == [A]
    else:
        assert held["return"] == "claimed" and held["return_hold"]
    monkeypatch.setattr(service, "request", get)
    service.sessions[sid]["location"] = location
    service.witness = service.client.witness
    resumed = reopen()
    resumed.hosts = runtime.hosts
    resumed.step(key)
    report = resumed.step(key)
    assert report["return"] == ("consumed" if sid == ORIGIN and consumed else "queued")
    assert report["items"][1]["state"] == ("consumed" if sid == B and consumed else "queued")
    assert [s for s, _ in local.posts + remote.posts] == [A, ORIGIN, B]


def test_replacement_service_cannot_supply_the_session_binding(setup, monkeypatch):
    _, plan, service, _ = setup
    get = service.request

    def replace_on_read(method, path, payload=None):
        assert path == f"/api/session/{A}"
        service.witness = replace(service.witness, pid=service.witness.pid + 1)
        return get(method, path, payload)

    monkeypatch.setattr(service, "request", replace_on_read)
    with pytest.raises(core.Unavailable):
        service.client.verify(plan.recipients[0])


@pytest.mark.parametrize("change", [
    {"parentID": ORIGIN}, {"time": {"created": 100, "archived": 300}},
    {"agent": "review"}, {"id": ORIGIN}, {"location": {"directory": "/moved"}},
    {"model": {**MODEL, "providerID": "other"}}, {"projectID": "other"},
])
def test_changed_destination_never_redirects_or_wakes(setup, change):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    service.sessions[A].update(change)
    service.busy[B] = {"type": "waiting"}
    report = reopen().step(key)
    assert not service.posts and all(row["state"] == "pending" for row in report["items"])


def test_conflicting_terminal_is_retained_and_not_forwarded(setup):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    req = service.consume(A)["metadata"]["request"]
    service.answer(A, req, summary="First")
    service.answer(A, req, summary="First")
    row = reopen().step(key)["items"][0]
    assert row["summary"] == "First" and not row["conflict"]
    service.answer(A, req, 2, summary="Replacement")
    service.answer(B, service.consume(B)["metadata"]["request"])
    report = reopen().step(key)
    assert report["items"][0]["summary"] == "First"
    assert report["items"][0]["conflict"] and len(service.posts) == 2
    assert report["usage"]["duplicates"] > 0


def test_newest_first_pages_recover_the_first_terminal_after_restart(setup, monkeypatch):
    reopen, initial, service, policy = setup
    plan = replace(initial, recipients=initial.recipients[:1], wake_limit=2)
    policy.allowed = plan.digest
    key = reopen().start(plan)
    reopen().step(key)
    prompt = service.consume(A)
    request = prompt["metadata"]["request"]
    first = service.answer(A, request, 1, summary="First")
    later = service.answer(A, request, 2, summary="Contradiction")
    unrelated = [{"id": f"msg_Other{i}", "type": "user", "text": "other work"} for i in range(15)]

    def page(sid, cursor):
        assert sid == A
        if cursor is None:
            return [later, *unrelated], "older"
        assert cursor == "older"
        return [first, prompt], None

    monkeypatch.setattr(service.client, "page", page)
    partial = reopen().step(key)
    assert partial["items"][0]["kind"] is None and partial["return"] == "pending"
    recovered = reopen().step(key)["items"][0]
    assert recovered["summary"] == "First" and recovered["conflict"]
    assert [sid for sid, _ in service.posts] == [A]


def long_history(service, sid):
    request = service.consume(sid)["metadata"]["request"]
    service.answer(sid, request)
    for n in range(16):
        mid = f"msg_Other{sid[4:]}{n}"
        service.messages[sid, mid] = {"id": mid, "type": "user", "text": "other work"}
    return request


def paginate(service, monkeypatch):
    def page(sid, cursor):
        rows = [item for (session_id, _), item in service.messages.items() if session_id == sid][::-1]
        start = int(cursor or 0)
        return rows[start:start + 16], str(start + 16) if start + 16 < len(rows) else None

    monkeypatch.setattr(service.client, "page", page)


def test_staggered_long_histories_converge_and_still_detect_new_conflicts(setup, monkeypatch):
    reopen, plan, service, _ = setup
    paginate(service, monkeypatch)
    key = reopen().start(plan)
    reopen().step(key)
    request = long_history(service, A)
    reopen().step(key)
    long_history(service, B)
    for _ in range(6):
        report = reopen().step(key)
    assert [row["kind"] for row in report["items"]] == ["result", "result"]
    assert report["return"] == "queued" and [sid for sid, _ in service.posts] == [A, B, ORIGIN]
    service.answer(A, request, 2, summary="Replacement")
    assert reopen().step(key)["items"][0]["conflict"]
    assert len(service.posts) == 3


def test_long_history_rescan_during_claim_does_not_reopen_a_proved_page(setup, monkeypatch):
    reopen, plan, service, _ = setup
    paginate(service, monkeypatch)
    key = reopen().start(plan)
    reopen().step(key)
    long_history(service, A)
    service.answer(B, service.consume(B)["metadata"]["request"])
    available, calls = service.client.available, []

    def interleave(route, mid):
        ready = available(route, mid)
        calls.append(mid)
        if len(calls) == 2:
            reopen().step(key)
        return ready

    monkeypatch.setattr(service.client, "available", interleave)
    for _ in range(5):
        report = reopen().step(key)
    assert len(calls) == 2 and report["return"] == "queued"
    assert [sid for sid, _ in service.posts] == [A, B, ORIGIN]


@pytest.mark.parametrize("legacy", [False, True])
def test_recheck_newer_messages_before_sending_after_a_multipage_scan(setup, monkeypatch, legacy):
    reopen, plan, service, _ = setup
    paginate(service, monkeypatch)
    key = reopen().start(plan)
    reopen().step(key)
    request = long_history(service, A)
    service.answer(B, service.consume(B)["metadata"]["request"])
    assert reopen().step(key)["items"][0]["kind"] is None
    if legacy:
        # The previous journal had cursors and staged IDs, but no checkpoint table.
        with reopen().store._connect(write=True) as db:
            db.execute("DROP TABLE relay_scan")
            db.execute("DROP TABLE relay_observation")
    service.answer(A, request, 2, summary="Replacement")
    assert reopen().step(key)["return"] == "pending"
    for _ in range(3):
        item = reopen().step(key)["items"][0]
    assert item["conflict"] and item["summary"] == "Ready"
    assert [sid for sid, _ in service.posts] == [A, B]


@pytest.mark.parametrize("newer_turns", [1, 16])
def test_user_turn_cannot_checkpoint_past_a_reply_still_being_written(setup, monkeypatch, newer_turns):
    reopen, plan, service, _ = setup
    paginate(service, monkeypatch)
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    first = service.answer(A, request, summary="First")
    del first["finish"]
    for n in range(newer_turns):
        mid = f"msg_Other{n}"
        service.messages[A, mid] = {"id": mid, "type": "user", "text": "other work"}
    service.answer(B, service.consume(B)["metadata"]["request"])
    for _ in range(3):
        pending, sibling = reopen().step(key)["items"]
    assert pending["kind"] is None and sibling["kind"] == "result"
    first["finish"] = "stop"
    service.answer(A, request, 2, summary="Replacement")
    for _ in range(5):
        item = reopen().step(key)["items"][0]
    assert item["summary"] == "First" and item["conflict"]
    assert [sid for sid, _ in service.posts] == [A, B]


def test_malformed_first_terminal_stays_at_verification_boundary_until_repaired(setup):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    first = service.answer(A, request, summary="First")
    first["time"]["completed"] = 100
    service.answer(A, request, 2, summary="Replacement")
    service.answer(B, service.consume(B)["metadata"]["request"])
    held, sibling = reopen().step(key)["items"]
    assert held["hold"] and held["kind"] is None and sibling["kind"] == "result"
    first["time"]["completed"] = 2001
    recovered = reopen().step(key)["items"][0]
    assert recovered["summary"] == "First" and recovered["conflict"]
    assert [sid for sid, _ in service.posts] == [A, B]


@pytest.mark.parametrize("contradiction", [True, False])
@pytest.mark.parametrize("interrupted", [True, False])
def test_resumed_verification_rechecks_the_head(setup, monkeypatch, contradiction, interrupted):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    first = service.answer(A, request, summary="First")
    service.answer(B, service.consume(B)["metadata"]["request"])
    if interrupted:
        with monkeypatch.context() as patch:
            def stop(*args):
                raise SystemExit
            patch.setattr(service.client, "answer", stop)
            with pytest.raises(SystemExit):
                reopen().step(key)
    else:
        first["time"]["completed"] = 100
        assert reopen().step(key)["items"][0]["hold"]
    if contradiction:
        service.answer(A, request, 2, summary="Replacement")
    first["time"]["completed"] = 2001
    for _ in range(3):
        report = reopen().step(key)
    assert report["items"][0]["summary"] == "First"
    assert report["items"][0]["conflict"] is contradiction
    assert [sid for sid, _ in service.posts] == ([A, B] if contradiction else [A, B, ORIGIN])


@pytest.mark.parametrize("resuming", [True, False])
@pytest.mark.parametrize("new_range", ["scanning", "interrupted"])
def test_stale_verifier_cannot_certify_a_new_range(setup, monkeypatch, resuming, new_range):
    reopen, plan, service, _ = setup
    paginate(service, monkeypatch)
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    progress = service.answer(A, request, kind="progress")
    service.answer(B, service.consume(B)["metadata"]["request"])

    def advance():
        assert reopen().step(key)["items"][0]["kind"] == "progress"
        first = service.answer(A, request, 2, summary="First")
        if new_range == "scanning":
            for n in range(16):
                mid = f"msg_Other{n}"
                service.messages[A, mid] = {"id": mid, "type": "user", "text": "other work"}
            service.answer(A, request, 3, summary="Replacement")
            assert reopen().step(key)["items"][0]["kind"] == "progress"
        else:
            first["time"]["completed"] = 100
            assert reopen().step(key)["items"][0]["hold"]
            service.answer(A, request, 3, summary="Replacement")
            first["time"]["completed"] = 2002

    paused = reopen()
    if resuming:
        progress["time"]["completed"] = 100
        assert reopen().step(key)["items"][0]["hold"]
        progress["time"]["completed"] = 2001
        verify = service.client.verify

        def interleave(route, worker):
            assert route.session == A
            monkeypatch.setattr(service.client, "verify", verify)
            advance()
            return verify(route, worker)

        monkeypatch.setattr(service.client, "verify", interleave)
    else:
        scan = paused._scan

        def interleave_scan(client, route, row):
            ready = scan(client, route, row)
            if ready and route.session == A:
                advance()
            return ready

        monkeypatch.setattr(paused, "_scan", interleave_scan)
    paused.step(key)
    for _ in range(3):
        report = reopen().step(key)
    assert report["items"][0]["summary"] == "First" and report["items"][0]["conflict"]
    assert [sid for sid, _ in service.posts] == [A, B]


@pytest.mark.parametrize("confirming", [False, True])
def test_old_clean_page_cannot_clear_a_newer_streaming_hold(setup, monkeypatch, confirming):
    reopen, plan, service, _ = setup
    paginate(service, monkeypatch)
    key = reopen().start(plan)
    reopen().step(key)
    service.busy[ORIGIN] = {"type": "running"}
    if confirming:
        request = long_history(service, A)
        reopen().step(key)
    else:
        request = service.consume(A)["metadata"]["request"]
        service.answer(A, request)
    service.answer(B, service.consume(B)["metadata"]["request"])
    assert reopen().step(key)["items"][0]["hold"] == ("confirming" if confirming else None)
    service.busy.clear()
    page = service.client.page
    later = []

    def pause(sid, cursor):
        captured = page(sid, cursor)
        assert sid == A and cursor is None
        monkeypatch.setattr(service.client, "page", page)
        reply = service.answer(A, request, 2, summary="Replacement")
        del reply["finish"]
        later.append(reply)
        assert reopen().step(key)["items"][0]["hold"] == "readback_unavailable"
        return captured

    monkeypatch.setattr(service.client, "page", pause)
    resumed = reopen().step(key)
    assert resumed["items"][0]["hold"] and resumed["return"] == "pending"
    later[0]["finish"] = "stop"
    assert reopen().step(key)["items"][0]["conflict"]
    assert [sid for sid, _ in service.posts] == [A, B]


@pytest.mark.parametrize("stale", ["stream", "timeout"])
def test_old_read_failure_cannot_block_a_newly_verified_digest(setup, monkeypatch, stale):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    first = service.answer(A, service.consume(A)["metadata"]["request"])
    del first["finish"]
    service.answer(B, service.consume(B)["metadata"]["request"])
    captured, release = Event(), Event()
    reader = native.Native("omarchy", service.witness, service)
    earlier = reopen()
    earlier.hosts = {"omarchy": reader}
    available, checks = service.client.available, []

    def delay(sid, cursor):
        rows, following = service.client.page(sid, cursor)
        if sid == A:
            rows = [dict(row) for row in rows]
            captured.set()
            assert release.wait(10)
            if stale == "timeout":
                raise TimeoutError
        return rows, following

    def after_claim(route, mid):
        ready = available(route, mid)
        checks.append(mid)
        if len(checks) == 2:
            release.set()
            delayed.result(timeout=10)
        return ready

    monkeypatch.setattr(reader, "page", delay)
    monkeypatch.setattr(service.client, "available", after_claim)
    with ThreadPoolExecutor(1) as pool:
        delayed = pool.submit(earlier.step, key)
        try:
            assert captured.wait(10)
            first["finish"] = "stop"
            report = reopen().step(key)
        finally:
            release.set()
    assert not report["items"][0]["hold"]
    recovered = reopen().step(key)
    assert recovered["return"] == "queued" and not recovered["return_hold"]
    assert [sid for sid, _ in service.posts] == [A, B, ORIGIN]


@pytest.mark.parametrize("contradiction", [False, True])
def test_interrupted_newer_reader_cannot_release_an_old_summary(setup, monkeypatch, contradiction):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    service.answer(A, request)
    service.answer(B, service.consume(B)["metadata"]["request"])
    service.busy[ORIGIN] = {"type": "waiting"}
    assert reopen().step(key)["return"] == "pending"
    service.busy.clear()
    if contradiction:
        service.answer(A, request, 2, summary="Contradiction")
    page = service.client.page

    def stop(*args):
        raise SystemExit

    def interleave(sid, cursor):
        captured = page(sid, cursor)
        monkeypatch.setattr(service.client, "page", stop)
        with pytest.raises(SystemExit):
            reopen().step(key)
        monkeypatch.setattr(service.client, "page", page)
        return captured

    monkeypatch.setattr(service.client, "page", interleave)
    assert reopen().step(key)["return"] == "pending"
    assert reopen().step(key)["items"][0]["conflict"] is contradiction
    assert [sid for sid, _ in service.posts] == ([A, B] if contradiction else [A, B, ORIGIN])


def test_missing_request_boundary_and_unrelated_mentions_do_not_complete_a_round(setup, monkeypatch):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    prompt = service.consume(A)
    request = prompt["metadata"]["request"]
    mention = service.answer(A, request)
    mention["content"][1]["text"] = f"Saw request {request}"
    answer = service.answer(A, request, 2)
    service.consume(B)
    page = service.client.page
    monkeypatch.setattr(service.client, "page", lambda sid, cursor: ([answer], None) if sid == A else page(sid, cursor))
    row = reopen().step(key)["items"][0]
    assert row["kind"] is None and row["hold"]
    monkeypatch.setattr(service.client, "page", page)
    row = reopen().step(key)["items"][0]
    assert row["kind"] == "result" and row["hold"] is None


def test_another_answer_referencing_this_request_does_not_block_recovery(setup):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    other = service.consume(B)["metadata"]["request"]
    service.answer(A, other, evidence=request)
    reopen().step(key)
    service.answer(A, request, summary="Recovered")
    row = reopen().step(key)["items"][0]
    assert row["summary"] == "Recovered" and not row["hold"]
    assert not reopen().step(key)["items"][0]["conflict"]


def test_decode_request_identity_before_matching_prose_and_escaped_json(setup):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    req = {sid: service.consume(sid)["metadata"]["request"] for sid in (A, B)}
    prose = service.answer(A, req[A])
    prose["content"][1]["text"] = "{draft} See " + req[A]
    service.answer(A, req[A], summary="First")
    service.answer(B, req[B], summary="Second")
    later = service.answer(B, req[B], 2, summary="Replacement")
    text = later["content"][1]["text"]
    later["content"][1]["text"] = text.replace(req[B], f"\\u{ord(req[B][0]):04x}" + req[B][1:])
    first, second = reopen().step(key)["items"]
    assert first["summary"] == "First" and first["hold"] is None
    assert second["summary"] == "Second" and second["conflict"]
    assert [sid for sid, _ in service.posts] == [A, B]


def test_earlier_sequence_cannot_finish_a_newer_round_of_progress(setup):
    reopen, initial, service, policy = setup
    plan = replace(initial, recipients=initial.recipients[:1], wake_limit=2)
    policy.allowed = plan.digest
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    service.answer(A, request, 5, "progress", "Rechecking")
    reopen().step(key)
    service.answer(A, request, 4, "result", "Obsolete")
    report = reopen().step(key)
    row, = report["items"]
    assert row["summary"] == "Rechecking" and row["conflict"]
    assert report["return"] == "pending" and [sid for sid, _ in service.posts] == [A]


def test_all_outstanding_decisions_remain_visible_across_status_pages(setup):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    service.answer(A, request, 1, "progress")
    for n in range(2, 11):
        service.answer(A, request, n, "question", f"Question {n}?")
    service.answer(A, request, 11, "finding", "See results")
    service.answer(A, request, 12, "progress")
    service.answer(B, service.consume(B)["metadata"]["request"], 1, "blocker", "Waiting")
    report = reopen().step(key)
    items = []
    while True:
        assert report["decisions"] == 10 and report["total"] == 11
        assert 0 < len(report["items"]) <= 8 and len(l.canonical(report)) <= 4096
        items.extend(report["items"])
        if report["cursor"] is None:
            break
        report = relay.status(reopen().store, key, report["cursor"])
    assert [row["summary"] for row in items] == [*(f"Question {n}?" for n in range(2, 11)), "See results", "Waiting"]
    assert [row["session"] for row in items] == [A] * 10 + [B]
    service.answer(A, request, 13, "result", "Done")
    closed = reopen().step(key)
    assert [row["kind"] for row in closed["items"]] == ["result", "blocker"]
    assert closed["decisions"] == 1 and [s for s, _ in service.posts].count(ORIGIN) == 1


def test_status_cursor_refuses_replaced_decisions_even_with_identical_counts(setup):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    req = {sid: service.consume(sid)["metadata"]["request"] for sid in (A, B)}
    service.answer(A, req[A], 1, "finding")
    for n in range(2, 5):
        service.answer(A, req[A], n, "question", f"A{n}")
    for n in range(1, 11):
        service.answer(B, req[B], n, "question", f"B{n}")
    first = reopen().step(key)
    assert first["cursor"] and relay.status(reopen().store, key, first["cursor"])["items"]
    service.answer(A, req[A], 5)
    for n in range(11, 14):
        service.answer(B, req[B], n, "question", f"B{n}")
    changed = reopen().step(key)
    assert changed["total"] == first["total"] == 14
    assert changed["decisions"] == first["decisions"] == 13
    with pytest.raises(core.Conflict):
        relay.status(reopen().store, key, first["cursor"])


def test_invalid_consumed_time_holds_only_its_worker_after_expiry(setup):
    reopen, plan, service, policy = setup
    key = reopen().start(plan)
    reopen().step(key)
    first = service.consume(A)
    first["time"]["created"] = 2**63
    service.answer(B, service.consume(B)["metadata"]["request"])
    policy.now = plan.expires_at
    held, other = reopen().step(key)["items"]
    assert held["hold"] and held["state"] != "consumed" and other["kind"] == "result"
    first["time"]["created"] = 1000
    service.answer(A, first["metadata"]["request"])
    assert reopen().step(key)["items"][0]["kind"] == "result"
    assert [s for s, _ in service.posts] == [A, B]


def test_out_of_range_usage_cannot_strand_another_recipient(setup):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    for sid, tokens in ((A, 2**63), (B, 10)):
        response = service.answer(sid, service.consume(sid)["metadata"]["request"])
        response["tokens"] = {"total": tokens}
    report = reopen().step(key)
    assert [item["kind"] for item in report["items"]] == ["result", "result"]
    assert report["usage"]["tokens"] is None


def test_changed_producer_during_exact_reply_read_is_not_accepted(setup, monkeypatch):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    reply = service.answer(A, service.consume(A)["metadata"]["request"])
    service.answer(B, service.consume(B)["metadata"]["request"])
    read = service.client.message

    def move(sid, mid):
        item = read(sid, mid)
        if mid == reply["id"]:
            service.sessions[A]["location"] = {"directory": "/other"}
        return item

    monkeypatch.setattr(service.client, "message", move)
    first, second = reopen().step(key)["items"]
    assert first["hold"] and first["kind"] is None
    assert second["kind"] == "result"
    assert [sid for sid, _ in service.posts] == [A, B]


def test_moved_session_cannot_confirm_an_empty_answer_page(setup, monkeypatch):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    service.answer(A, service.consume(A)["metadata"]["request"], kind="question")
    service.consume(B)
    page = service.client.page

    def move(sid, cursor):
        if sid == B:
            service.sessions[B]["location"] = {"directory": "/other"}
        return page(sid, cursor)

    monkeypatch.setattr(service.client, "page", move)
    waiting = reopen().step(key)
    assert waiting["items"][1]["hold"] and waiting["return"] == "pending"
    assert [sid for sid, _ in service.posts] == [A, B]


def test_progress_is_silent_and_a_stopped_authority_cannot_notify(setup):
    reopen, plan, service, policy = setup
    key = reopen().start(plan)
    reopen().step(key)
    req = service.consume(A)["metadata"]["request"]
    for i in range(1, 5):
        service.answer(A, req, i, "progress", f"Update {i}")
    assert reopen().step(key)["items"][0]["summary"] == "Update 4"
    assert len(service.posts) == 2
    policy.stopped = True
    service.answer(A, req, 5, "blocker", "Waiting on CI")
    service.answer(A, req, 6, "progress", "New base")
    assert reopen().step(key)["decisions"] == 1
    assert len(service.posts) == 2


@pytest.mark.parametrize("problem", ["producer", "role", "revision", "subject", "version", "sequence",
                                      "schema", "earlier", "timestamp", "tool", "finish", "approval"])
def test_stale_or_unbound_review_cannot_become_a_result(setup, problem):
    reopen, initial, service, policy = setup
    plan = replace(initial, recipients=initial.recipients[:1], operation="review", wake_limit=2)
    policy.allowed = plan.digest
    key = reopen().start(plan)
    reopen().step(key)
    req = service.consume(A)["metadata"]["request"]
    bad = {"subject": {"revision": "3" * 40}, "version": {"schema_version": 2},
           "schema": {"extra": True}, "approval": {"kind": "approved"}}
    answer = service.answer(A, req, **bad.get(problem, {}))
    if problem == "producer":
        answer["sessionID"] = B
    if problem == "role":
        answer["agent"] = "other"
    if problem == "revision":
        policy.revision = "4" * 40
    if problem == "sequence":
        answer["content"][1]["text"] = answer["content"][1]["text"].replace('"sequence": 1', '"sequence": true')
    if problem == "earlier":
        answer["time"]["created"] = 999
    if problem == "timestamp":
        answer["time"]["completed"] = 2**63
    if problem == "tool":
        answer["content"][1]["type"] = "tool"
    if problem == "finish":
        answer["finish"] = "tool-calls"
    assert reopen().step(key)["items"][0]["kind"] is None
    assert len(service.posts) == 1


def test_revocation_during_final_read_and_lower_wake_limit(setup, monkeypatch):
    reopen, plan, service, policy = setup
    plan = replace(plan, wake_limit=1)
    policy.allowed = plan.digest
    key = reopen().start(plan)
    check = service.client.available
    calls = []

    def revoke(route, message):
        calls.append(route)
        if len(calls) == 2:
            policy.stopped = True
        return check(route, message)

    monkeypatch.setattr(service.client, "available", revoke)
    report = reopen().step(key)
    assert not service.posts and report["items"][0]["state"] == "claimed"
    policy.stopped = False
    assert reopen().step(key)["usage"]["wakes"] == 1
    assert not service.posts


@pytest.mark.parametrize("returning", [False, True])
@pytest.mark.parametrize("sid", [ORIGIN, A])
@pytest.mark.parametrize("change", ["checkout", "role", "service"])
def test_identity_change_during_availability_preserves_the_wake(setup, monkeypatch, returning, sid, change):
    reopen, initial, local, policy = setup
    remote = Service("rhel")
    plan = replace(initial, recipients=(remote.client.route(A),), wake_limit=2)
    policy.allowed = plan.digest
    runtime = reopen()
    runtime.hosts = {"omarchy": local.client, "rhel": remote.client}
    key = runtime.start(plan)
    if returning:
        runtime.step(key)
        remote.answer(A, remote.consume(A)["metadata"]["request"])
    destination = local if returning else remote
    changing = local if sid == ORIGIN else remote
    get = destination.request

    def switch(method, path, payload=None):
        response = get(method, path, payload)
        if method == "GET" and response.status == 404:
            if change == "service":
                changing.witness = replace(changing.witness, pid=changing.witness.pid + 1)
            elif change == "role":
                changing.sessions[sid]["agent"] = "plan"
            else:
                changing.sessions[sid]["location"] = {"directory": "/other"}
        return response

    monkeypatch.setattr(destination, "request", switch)
    held = runtime.step(key)
    assert held["usage"]["wakes"] == int(returning) and not destination.posts
    if returning:
        assert held["return"] == "pending" and held["return_hold"]
    else:
        assert held["items"][0]["state"] == "pending" and held["items"][0]["hold"]
    monkeypatch.setattr(destination, "request", get)
    changing.sessions[sid] = session(sid)
    changing.witness = changing.client.witness
    resumed = reopen()
    resumed.hosts = runtime.hosts
    resumed.step(key)
    resumed.step(key)
    assert [who for who, _ in destination.posts] == [ORIGIN if returning else A]


@pytest.mark.parametrize("change", ["outstanding", "answer"])
def test_changed_digest_input_during_availability_keeps_return_pending(setup, monkeypatch, change):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    answer = service.answer(A, service.consume(A)["metadata"]["request"], kind="question")
    part = answer["content"][1]
    original = part["text"]
    available = service.client.available

    def change_input(route, mid):
        ready = available(route, mid)
        if change == "answer":
            part["text"] = original.replace("Ready", "Changed")
        else:
            service.sessions[B]["agent"] = "plan"
        return ready

    monkeypatch.setattr(service.client, "available", change_input)
    held = reopen().step(key)
    assert held["return"] == "pending" and held["usage"]["wakes"] == 2
    monkeypatch.setattr(service.client, "available", available)
    service.sessions[B]["agent"] = "build"
    part["text"] = original
    reopen().step(key)
    assert [sid for sid, _ in service.posts] == [A, B, ORIGIN]


@pytest.mark.parametrize("sid", [ORIGIN, A])
def test_changed_role_during_final_availability_read_holds_the_claim(setup, monkeypatch, sid):
    reopen, initial, service, policy = setup
    plan = replace(initial, recipients=initial.recipients[:1], wake_limit=2)
    policy.allowed = plan.digest
    key = reopen().start(plan)
    calls = []
    check = service.client.available

    def change(route, mid):
        available = check(route, mid)
        calls.append(mid)
        if len(calls) == 2:
            service.sessions[sid]["agent"] = "plan"
        return available

    monkeypatch.setattr(service.client, "available", change)
    row = reopen().step(key)["items"][0]
    assert not service.posts and row["state"] == "claimed" and row["hold"]


@pytest.mark.parametrize("change", ["conflict", "producer", "revision", "answer"])
def test_digest_rechecks_its_sources_after_claim_before_post(setup, monkeypatch, change):
    reopen, initial, service, policy = setup
    plan = replace(initial, recipients=initial.recipients[:1], wake_limit=2)
    policy.allowed = plan.digest
    key = reopen().start(plan)
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    reply = service.answer(A, request, summary="First")
    available = service.client.available
    reads = []

    def interleave(route, mid):
        assert route == plan.origin
        ready = available(route, mid)
        reads.append(mid)
        if len(reads) == 2:
            if change == "conflict":
                service.answer(A, request, 2, summary="Contradiction")
                assert reopen().step(key)["items"][0]["conflict"]
            elif change == "producer":
                service.sessions[A]["agent"] = "plan"
            elif change == "answer":
                part = reply["content"][1]
                part["text"] = part["text"].replace("First", "Changed")
            else:
                policy.revision = "a" * 40
        return ready

    monkeypatch.setattr(service.client, "available", interleave)
    report = reopen().step(key)
    assert report["return"] == "claimed" and report["return_hold"]
    assert report["items"][0]["summary"] == "First"
    service.sessions[A]["agent"] = "build"
    policy.revision = HEAD
    reopen().step(key)
    assert [sid for sid, _ in service.posts] == [A]


@pytest.mark.parametrize("state", ["pending", "claimed", "queued", "consumed"])
def test_recipient_hold_keeps_decision_visible_without_spending_return(setup, state):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    if state == "pending":
        service.busy[B] = {"type": "running"}
    reopen().step(key)
    if state in ("queued", "consumed"):
        if state == "consumed":
            service.consume(B)
        reopen().step(key)
    service.answer(A, service.consume(A)["metadata"]["request"], kind="question")
    service.disconnected.add(B)
    report = reopen().step(key)
    assert report["items"][1]["state"] == state and report["items"][1]["hold"]
    assert report["decisions"] == 1 and report["return"] == "pending"
    service.disconnected.clear()
    service.busy.clear()
    reopen().step(key)
    assert reopen().step(key)["return"] == "queued"
    assert [sid for sid, _ in service.posts] == [A, B, ORIGIN]


@pytest.mark.parametrize("consumed", [False, True])
@pytest.mark.parametrize("drift", [False, True])
def test_return_rechecks_an_outstanding_recipient_after_claim(setup, monkeypatch, consumed, drift):
    reopen, initial, local, policy = setup
    remote = Service("rhel")
    plan = replace(initial, recipients=(local.client.route(A), remote.client.route(B)))
    policy.allowed = plan.digest

    def runtime():
        observer = reopen()
        observer.hosts = {"omarchy": local.client, "rhel": remote.client}
        return observer

    key = runtime().start(plan)
    runtime().step(key)
    local.answer(A, local.consume(A)["metadata"]["request"], kind="question")
    if consumed:
        remote.consume(B)
    available, calls = local.client.available, []

    def interleave(route, mid):
        ready = available(route, mid)
        calls.append(mid)
        if len(calls) == 2:
            if drift:
                remote.witness = replace(remote.witness, writer_digest="b" * 64)
            competing = runtime().step(key)
            assert competing["return"] == "claimed"
            sibling = competing["items"][1]
            assert sibling["state"] == ("consumed" if consumed else "queued")
            assert sibling["hold"] == ("readback_unavailable" if drift else None)
        return ready

    monkeypatch.setattr(local.client, "available", interleave)
    report = runtime().step(key)
    assert len(calls) == 2 and report["decisions"] == 1
    remote.witness = remote.client.witness
    recovered = runtime().step(key)
    assert recovered["return"] == ("claimed" if drift else "queued")
    assert [sid for sid, _ in local.posts] == ([A] if drift else [A, ORIGIN])
    assert [sid for sid, _ in remote.posts] == [B]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("early_question", [False, True])
def test_stale_busy_check_cannot_hold_another_senders_claim(setup, monkeypatch, reverse, early_question):
    reopen, plan, service, policy = setup
    if reverse:
        plan = replace(plan, recipients=plan.recipients[::-1])
        policy.allowed = plan.digest
    key = reopen().start(plan)
    service.busy[B] = {"type": "running"}
    reopen().step(key)
    request = service.consume(A)["metadata"]["request"]
    if early_question:
        service.answer(A, request, kind="question")
    busy, release = Event(), Event()
    guard, available = policy.guard, service.client.available

    @contextmanager
    def pause_failure(plan, operation):
        try:
            with guard(plan, operation) as approved:
                yield approved
        except core.Unavailable:
            # Authority has been released, but the failed sender has not
            # yet recorded its pending delivery hold.
            if operation == "request":
                busy.set()
                assert release.wait(10)
            raise

    def after_claim(route, mid):
        ready = available(route, mid)
        if route == plan.origin and relay.status(reopen().store, key)["return"] == "claimed":
            release.set()
            delayed.result(timeout=10)
        return ready

    monkeypatch.setattr(policy, "guard", pause_failure)
    monkeypatch.setattr(service.client, "available", after_claim)
    with ThreadPoolExecutor(1) as pool:
        delayed = pool.submit(reopen().step, key)
        try:
            assert busy.wait(10)
            service.busy.clear()
            reopen().step(key)
            assert release.is_set() is early_question
        finally:
            release.set()
        snapshot = delayed.result(timeout=10)
    if not early_question:
        sibling = next(item for item in snapshot["items"] if item["session"] == B)
        assert sibling["state"] == "claimed" and not sibling["hold"]
        service.answer(A, request, kind="question")
    service.consume(B)
    reopen().step(key)
    recovered = reopen().step(key)
    assert recovered["decisions"] == 1 and recovered["return"] == "queued"
    assert [sid for sid, _ in service.posts] == [A, B, ORIGIN]


def test_missing_message_read_before_post_cannot_strand_a_later_return(setup, monkeypatch):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    service.busy[B] = {"type": "running"}
    reopen().step(key)
    service.answer(A, service.consume(A)["metadata"]["request"], kind="question")
    service.busy.clear()
    competing = reopen()
    reader = native.Native("omarchy", service.witness, service)
    competing.hosts = {"omarchy": reader}
    missing, release = Event(), Event()
    observe, post, available = reader.observe, service.client.post, service.client.available
    reads = []

    def pause_missing(route, prompt, worker):
        try:
            return observe(route, prompt, worker)
        except core.Unavailable:
            if route.session == B:
                missing.set()
                assert release.wait(10)
            raise

    def before_post(route, prompt):
        if route.session == B:
            reads.append(pool.submit(competing.step, key))
            assert missing.wait(10)
        post(route, prompt)

    def after_claim(route, mid):
        ready = available(route, mid)
        if route == plan.origin and relay.status(reopen().store, key)["return"] == "claimed":
            release.set()
            reads[0].result(timeout=10)
        return ready

    monkeypatch.setattr(reader, "observe", pause_missing)
    monkeypatch.setattr(service.client, "post", before_post)
    monkeypatch.setattr(service.client, "available", after_claim)
    with ThreadPoolExecutor(1) as pool:
        try:
            reopen().step(key)
        finally:
            release.set()
        reads[0].result(timeout=10)
    service.consume(B)
    reopen().step(key)
    assert reopen().step(key)["return"] == "queued"
    assert [sid for sid, _ in service.posts] == [A, B, ORIGIN]


@pytest.mark.parametrize("stale_page", [False, True])
def test_concurrent_unchanged_rescan_cannot_consume_the_return_budget(setup, monkeypatch, stale_page):
    reopen, plan, service, _ = setup
    key = reopen().start(plan)
    reopen().step(key)
    for sid in (A, B):
        service.answer(sid, service.consume(sid)["metadata"]["request"])
    competing = reopen()
    scanned, release = Event(), Event()
    fetched, resume = Event(), Event()
    scan, available = relay.Relay._scan, service.client.available
    reads, futures = [], []

    def delay_page(sid, cursor):
        result = service.client.page(sid, cursor)
        if sid == A:
            fetched.set()
            assert resume.wait(10)
        return result

    def pause(self, client, route, row):
        result = scan(self, client, route, row)
        if self is competing and route.session == A:
            scanned.set()
            assert release.wait(10)
        return result

    def interleave(route, mid):
        ready = available(route, mid)
        reads.append(mid)
        if len(reads) == 2:
            if stale_page:
                resume.set()
            else:
                futures.append(pool.submit(competing.step, key))
            assert scanned.wait(10)
        return ready

    monkeypatch.setattr(relay.Relay, "_scan", pause)
    monkeypatch.setattr(service.client, "available", interleave)
    with ThreadPoolExecutor(1) as pool:
        try:
            if stale_page:
                # A scan fetched the original page just before the sender
                # proved both answers. It resumes after the digest claim.
                reader = native.Native("omarchy", service.witness, service)
                monkeypatch.setattr(reader, "page", delay_page)
                competing.hosts = {"omarchy": reader}
                futures.append(pool.submit(competing.step, key))
                assert fetched.wait(10)
            reopen().step(key)
        finally:
            resume.set()
            release.set()
        futures[0].result()
    assert reopen().step(key)["return"] == "queued"
    assert [sid for sid, _ in service.posts] == [A, B, ORIGIN]


def test_direct_single_turn_and_bounded_preview(setup):
    reopen, initial, service, policy = setup
    plan = replace(initial, recipients=initial.recipients[:1], wake_limit=2)
    policy.allowed = plan.digest
    runtime = reopen()
    key = runtime.start(plan)
    runtime.step(key)
    answer = service.answer(A, service.consume(A)["metadata"]["request"], summary="Ready")
    answer["tokens"] = {"total": 23}
    runtime.step(key)
    assert [s for s, _ in service.posts] == [A, ORIGIN]
    assert relay.status(runtime.store, key)["usage"]["tokens"] == 23
    before = len(service.reads)
    assert relay.status(runtime.store, key)["items"][0]["summary"] == "Ready"
    assert len(service.reads) == before
    other = replace(plan, purpose="Another request")
    policy.allowed = other.digest
    with pytest.raises(core.Conflict):
        runtime.start(other)
    with pytest.raises(ValueError):
        relay.parse_plan({**asdict(plan), "approval": True})
    with pytest.raises(ValueError):
        replace(plan, recipients=(plan.origin,))


def test_managed_existing_activation_collects_without_reissuing_and_never_releases_dependency(managed):
    _, authority, writer, provider, registration, controller = managed
    grant = "a" * 64
    for expected in ("session_ready", "held", "registered", "release_accepted"):
        assert controller.advance(grant).state == expected
    activation, = writer.created
    writer.release_receipt = ic.NativeRelease(activation.session_id, activation.message_id,
                                               activation.activation_id, True)
    assert controller.advance(grant).state == "dispatched"
    original = controller.store.history(activation.activation_id)
    policy, service = Policy(), Service()
    service.witness = replace(service.witness, writer_digest=activation.writer_digest)
    client = native.Native("omarchy", service.witness, service)
    sid = activation.session_id
    service.sessions[sid] = session(sid, agent=activation.launch.agent,
                                    location={"directory": activation.launch.checkout})
    plan = relay.Plan(1, client.route(ORIGIN), "msg_Launch", activation.slice_id, HEAD, "assignment",
                      (client.route(sid),), "Summarize work", "Report outcome", "public facts",
                      "e" * 64, 1, 100, activation.activation_id)
    policy.allowed = plan.digest
    text, metadata = wire._prompt(activation)
    service.messages[sid, activation.message_id] = {"type": "user", "id": activation.message_id, "text": text,
                                                   "metadata": metadata, "time": {"created": 1000}}
    service.answer(sid, activation.activation_id)["agent"] = activation.launch.agent
    service.disconnected.add(ORIGIN)
    relay_tick = relay.WorkerHandoffs({"omarchy": client}, policy, lambda a: plan, clock=lambda: policy.now)
    relay_tick(controller.store, activation)
    assert not service.posts
    assert relay.status(controller.store, plan.key)["items"][0]["kind"] == "result"
    service.disconnected.clear()
    relay_tick(controller.store, activation)
    relay_tick(controller.store, activation)
    assert [s for s, _ in service.posts] == [ORIGIN]
    assert controller.store.history(activation.activation_id) == original
    assert len(writer.prompted) == len(registration.calls) == 1


def test_draft_controller_collects_once_per_dispatch_per_tick_and_never_creates_a_route(tmp_path):
    runtime = Fixture(tmp_path)
    spec = selection()
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    grant = runtime.grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    seen = []

    def collect(store, activation):
        assert store.activation(activation.activation_id).state == "dispatched"
        assert store.path == batch.journal(runtime.custody, grant, activation.slice_id).path
        seen.append(activation.session_id)

    batch.build(runtime, grant, lambda: NOW, handoffs=collect)
    assert not seen
    for writer in runtime.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    reports = batch.build(runtime, grant, lambda: NOW, handoffs=collect)
    assert sorted(seen) == sorted(row["session_id"] for row in reports.values())
    batch.build(runtime, grant, lambda: NOW)
    assert len(seen) == len(reports)
    assert all(len(writer.prompted) == 1 for writer in runtime.workers.values())

    def select(activation):
        seen.append(activation.session_id)
        if activation.slice_id == "first":
            raise core.Unavailable("route_unavailable")

    seen.clear()
    observer = relay.WorkerHandoffs({}, Policy(), select, clock=lambda: 10)
    assert batch.build(runtime, grant, lambda: NOW, handoffs=observer) == reports
    assert sorted(seen) == sorted(row["session_id"] for row in reports.values())
    assert observer.unavailable == {runtime.workers["first"].created[0].activation_id}


def test_auto_resumes_on_the_retained_activation_only_after_proved_release(enrolled):
    *_, build = enrolled
    writer = HeldWriter(None)
    registrar = Registration(writer)
    collected = []

    def connect(store):
        writer.store = store
        return writer

    def reopen():
        manager = build(connect, registration=registrar)
        manager.handoffs = lambda store, a: collected.append(store.activation(a.activation_id).activation)
        return manager

    manager = reopen()
    proposal = preview(manager)
    grant = manager.confirm(proposal, proposal.confirmation)
    for _ in range(4):
        reopen().resume(grant)
    assert not collected
    activation, = writer.created
    writer.release_receipt = ic.NativeRelease(activation.session_id, activation.message_id,
                                             activation.activation_id, True)
    reopen().resume(grant)
    assert collected == [activation]
    reopen().resume(grant)
    assert collected == [activation, activation]
    assert registrar.calls == writer.release_calls == [activation]


def test_cross_host_caller_budget_is_durable_and_read_only_role_cannot_send(setup):
    reopen, initial, local, policy = setup
    remote = Service("rhel")
    plan = replace(initial, recipients=(local.client.route(A), remote.client.route(B)), wake_limit=2)
    policy.allowed = plan.digest
    runtime = relay.Relay(reopen().store, {"omarchy": local.client, "rhel": remote.client},
                          policy, clock=lambda: policy.now)
    key = runtime.start(plan)
    runtime.step(key)
    for service, sid in ((local, A), (remote, B)):
        service.answer(sid, service.consume(sid)["metadata"]["request"])
    assert runtime.step(key)["usage"]["wakes"] == 2
    assert runtime.step(key)["return"] == "pending"
    assert [s for s, _ in local.posts + remote.posts] == [A, B]
    local.sessions[ORIGIN]["agent"] = "plan"
    denied = replace(plan, origin=local.client.route(ORIGIN), turn="msg_Readonly")
    policy.allowed = denied.digest
    with pytest.raises(core.Conflict):
        runtime.start(denied)


def test_exact_inbox_recovery_without_ack_or_duplicate_wakes(setup):
    reopen, plan, service, policy = setup
    key = reopen().start(plan)
    service.lose_ack = True
    reopen().step(key)
    parked = service.inbox.pop(B)
    assert reopen().step(key)["items"][1]["state"] == "claimed"
    service.inbox[B] = parked
    assert reopen().step(key)["items"][1]["state"] == "queued"
    assert len(service.posts) == 2


def test_native_inventory_route_stays_bounded_and_read_only():
    witness = wire.Qualification("http://127.0.0.1:4019", 172, "2.5.0", "a" * 64)
    transport = wire.LoopbackTransport(witness, "fixture")
    for suffix in ("?limit=100", "?limit=16&cursor=..", "?limit=16&origin=other", "/message?limit=16"):
        with pytest.raises(core.Invalid):
            transport.request("GET", "/api/session" + suffix)
    with pytest.raises(core.Invalid):
        transport.request("POST", "/api/session?limit=16", {})


class RememberingService(Service):
    """The service double, extended with permissions an operator answered always for."""

    def __init__(self, host="omarchy"):
        super().__init__(host)
        self.saved, self.other_saved = {}, {}
        self.deletes, self.saved_reads = [], []

    def request(self, method, path, payload=None):
        if path.startswith(wire.SAVED_ROUTE):
            if method == "GET":
                self.saved_reads.append(path)
                if path == wire.SAVED_ROUTE + "?projectID=fixture":
                    return wire.Response(200, {"data": list(self.saved.values())})
                if path == wire.SAVED_ROUTE + "?projectID=other":
                    return wire.Response(200, {"data": list(self.other_saved.values())})
                return wire.Response(400, {"_tag": "InvalidRequest"})
            if path.startswith(wire.SAVED_ROUTE + "/"):
                ident = path.rsplit("/", 1)[1]
                self.deletes.append(ident)
                for bucket in (self.saved, self.other_saved):
                    if ident in bucket:
                        del bucket[ident]
                        return wire.Response(200, {"data": {"id": ident}})
                return wire.Response(404, {"_tag": "PermissionNotFoundError"})
            return wire.Response(400, {"_tag": "InvalidRequest"})
        return super().request(method, path, payload)


def saved(ident, resource, action="shell"):
    return {"id": ident, "action": action, "resource": resource}


COORDINATOR = "ses_Coordinator"


def coordinator(service, *, project="fixture", agent="swarm", directory="/private/checkout"):
    service.sessions[COORDINATOR] = session(COORDINATOR, agent=agent, projectID=project,
                                            location={"directory": directory})


def write_home_record(monkeypatch, tmp_path, record):
    path = tmp_path / "swarm-home.json"
    path.write_text(json.dumps(record))
    monkeypatch.setenv("SWARM_HOME_STATE", str(path))
    return path


def ordinary_send(monkeypatch, service, text, to=A, request="r1", purpose="review-request",
                  sender=None, project="fixture"):
    import io
    from integration_coordinator import relay_cli, relay_view as view

    args = argparse.Namespace(to=to, request=request, purpose=purpose, sender=sender)
    monkeypatch.setattr(relay_cli.sys, "stdin", type("Input", (), {"buffer": io.BytesIO(text.encode())})())
    return relay_cli, relay_cli.send(args, view.Reader(service.client), project=project)


def test_ordinary_send_posts_once_and_reads_it_back(monkeypatch):
    import hashlib

    service = RememberingService()
    _, report = ordinary_send(monkeypatch, service, "Session A to Session B: review head abc.")
    assert report["status"] == "sent" and report["session"] == A and report["delivery"] == "queued"
    assert report["message"] == "msg_" + hashlib.sha256(b"msg_r1").hexdigest()
    sid, payload = service.posts[0]
    assert sid == A and payload["text"] == "Session A to Session B: review head abc."
    assert payload["metadata"]["purpose"] == "review-request" and payload["metadata"]["authority"] == "none"
    assert service.inbox[A][0]["id"] == report["message"] and service.deletes == []


def test_ordinary_send_refuses_a_busy_or_queued_recipient(monkeypatch):
    from integration_coordinator import relay_cli as cli

    service = RememberingService()

    service.busy = {A: {"since": 1}}
    with pytest.raises(cli.Refused, match="relay_send_unavailable") as refused:
        ordinary_send(monkeypatch, service, "busy")
    assert refused.value.detail is not None and refused.value.detail["busy"] is True
    service.busy, service.inbox[A] = {}, [{"id": "msg_other"}]
    with pytest.raises(cli.Refused, match="relay_send_unavailable") as refused:
        ordinary_send(monkeypatch, service, "queued")
    assert refused.value.detail is not None and refused.value.detail["busy"] is False
    assert service.posts == []


def test_ordinary_send_never_reuses_a_request_key(monkeypatch):
    from integration_coordinator import relay_cli as cli

    service = RememberingService()
    ordinary_send(monkeypatch, service, "first")
    with pytest.raises(cli.Refused, match="relay_send_unavailable"):
        ordinary_send(monkeypatch, service, "again while queued")
    service.consume(A)
    with pytest.raises(cli.Refused, match="relay_send_unavailable"):
        ordinary_send(monkeypatch, service, "again after consumption")
    assert [payload["text"] for _, payload in service.posts] == ["first"]


def test_ordinary_send_refuses_a_fork_and_a_remembered_allow(monkeypatch):
    from integration_coordinator import relay_cli as cli

    service = RememberingService()
    service.sessions[A]["fork"] = {"sessionID": ORIGIN}
    with pytest.raises(core.Invalid, match="relay_top_level"):
        ordinary_send(monkeypatch, service, "fork")
    del service.sessions[A]["fork"]
    for resource in ("dbsctrctl session-relay send *", "dbsctrctl *", "env *", "xargs *", "BAR=2 *"):
        service.saved["s1"] = saved("s1", resource)
        with pytest.raises(cli.Refused, match="relay_send_remembered") as refused:
            ordinary_send(monkeypatch, service, "remembered")
        assert refused.value.detail is not None
        assert [row["id"] for row in refused.value.detail["matched"]] == ["s1"]
        del service.saved["s1"]
    assert service.posts == []


def test_an_unrelated_remembered_allow_does_not_block_a_send(monkeypatch):
    service = RememberingService()
    service.saved["s7"] = saved("s7", "wt remove *")
    service.saved["s8"] = {"id": "s8", "action": "edit", "resource": "*"}
    _, report = ordinary_send(monkeypatch, service, "not covered")
    assert report["status"] == "sent"


def test_ordinary_send_reports_a_read_back_that_differs(monkeypatch):
    service, original = RememberingService(), RememberingService.request

    def altering(self, method, path, payload=None):
        response = original(self, method, path, payload)
        if method == "POST":
            self.inbox[A][-1]["payload"]["text"] = "changed in transit"
        return response

    monkeypatch.setattr(RememberingService, "request", altering)
    with pytest.raises(core.Invalid, match="relay_payload"):
        ordinary_send(monkeypatch, service, "exact")
    assert len(service.posts) == 1


def test_ordinary_send_bounds_text_and_selection(monkeypatch):
    from integration_coordinator import relay_cli as cli

    service = RememberingService()
    with pytest.raises(core.Invalid, match="relay_send_size"):
        ordinary_send(monkeypatch, service, "x" * (cli.SEND_LIMIT + 1))
    with pytest.raises(core.Invalid, match="relay_send_selection"):
        ordinary_send(monkeypatch, service, "fine", purpose="Not A Label")
    assert service.posts == []


def test_dispatch_allows_match_commands_and_report_unknown_shapes():
    from integration_coordinator import relay_view as view

    service = RememberingService()
    service.saved.update({
        "s1": saved("s1", "dbsctrctl initiative-auto start *"),
        "s2": saved("s2", '["dbsctrctl", "initiative-auto", "resume", "*"]'),
        "s3": saved("s3", "dbsctrctl initiative-auto status *"),
        "s4": saved("s4", "dbsctrctl session-relay send *"),
        "s5": {"action": "shell", "resource": "dbsctrctl draft-worker-batch build *"},
        # The runtime remembers a prompt as a command prefix, so this is what "always" saves.
        "s6": saved("s6", "dbsctrctl *"),
        "s7": saved("s7", "wt remove *"),
        # The runtime applies a remembered wrapper to a wrapped command.
        "s11": saved("s11", "env *"),
        "s12": saved("s12", "timeout *"),
        "s13": saved("s13", "git *"),
        "s14": saved("s14", "nohup *"),
        "s15": saved("s15", "uv *"),
        "s16": saved("s16", "FOO=1 *"),
        "s17": saved("s17", "systemd-run *"),
        "s18": saved("s18", "git push *"),
        # Shells wrap too.
        "s19": saved("s19", "bash *"),
        # An assignment word typed with quotes is a command name, which starts nothing. A double-quoted
        # one is still claimed, because its quotes become spaces when the list form is read.
        "s20": saved("s20", '"FOO=1" *'),
        # These cannot start the command written after them, so their pattern is not claimed.
        "s21": saved("s21", "go run *"),
        "s22": saved("s22", "builtin *"),
        "s23": saved("s23", "task -- *"),
        "s24": saved("s24", "cargo run *"),
        "s25": saved("s25", "pipx run *"),
        "s26": saved("s26", "'FOO=1' *"),
        "s27": saved("s27", 'FOO"="1 *'),
        # Another tool's remembered permission is not a launch decision.
        "s8": {"id": "s8", "action": "edit", "resource": "*"},
        "s9": {"id": "s9", "action": "mcp__fixture__tool", "resource": "*"},
        "s10": {"id": "s10", "action": ["shell"], "resource": "dbsctrctl *"},
    })
    from integration_coordinator import relay_cli as cli

    found = cli.dispatch_allows(view.Reader(service.client), project="fixture")
    assert [row["id"] for row in found["matched"]] == [
        "s1", "s2", "s6", "s11", "s12", "s14", "s15", "s16", "s17", "s19", "s20"]
    assert found["unrecognized"] == [service.saved["s5"], service.saved["s10"]]
    assert service.saved_reads == [wire.SAVED_ROUTE + "?projectID=fixture"]


def test_the_wrapper_list_is_pinned_by_a_literal_copy():
    """The list itself: a wrapper removed from the helper fails here, and an addition is deliberate."""
    from integration_coordinator import relay_cli as cli

    assert cli.WRAPPERS == (
        "", "env X=1 ", "sudo ", "timeout 60 ", "command ", "exec ", "nohup ", "nice ",
        "setsid ", "time ", "xargs ", "strace ", "stdbuf -oL ", "ionice ", "chrt ",
        "flock /tmp/fixture ", "script -qec ", "unbuffer ", "doas ", "pkexec ", "systemd-run ",
        "dbus-run-session ", "sh -c ", "bash -c ", "zsh -c ", "dash -c ", "ksh -c ", "fish -c ",
        "su -c ", "run0 ", "busybox ", "watch ", "chroot /mnt ", "chronic ",
        "kubectl exec pod -- ", "docker run img ", "podman run img ", "toolbox ",
        "distrobox enter ", "nix-shell --run ", "nix develop -c ", "uv run ", "conda run ",
        "micromamba run ", "pipenv run ", "poetry run ", "direnv exec . ", "just -- ")


def test_every_listed_wrapper_is_recognised_by_its_remembered_pattern():
    """Each wrapper is checked alone, so a failure names the one the matcher does not know."""
    from integration_coordinator import relay_cli as cli

    for wrapper in cli.WRAPPERS:
        if not wrapper:
            continue
        service = RememberingService()
        service.saved["w"] = saved("w", wrapper.split(" ")[0] + " *")
        for commands in (cli.DISPATCH_COMMANDS, cli.SEND_COMMANDS):
            found = cli._saved_allows(service.client, "fixture", commands)
            assert [row["id"] for row in found["matched"]] == ["w"], (wrapper, commands)
            assert service.saved_reads == [wire.SAVED_ROUTE + "?projectID=fixture"]
            service.saved_reads.clear()


def test_forget_dispatch_allows_removes_each_match_and_reports_failures(monkeypatch):
    from integration_coordinator import relay_cli as cli, relay_view as view

    service = RememberingService()
    service.saved.update({
        "s1": saved("s1", "dbsctrctl draft-worker-batch build *"),
        "s2": saved("s2", '["dbsctrctl", "initiative-auto", "resume", "*"]'),
        "s3": saved("s3", "dbsctrctl initiative-auto status *"),
        "s8": {"id": "s8", "action": "edit", "resource": "*"},
        "s11": saved("s11", "env *"),
    })
    service.other_saved["o1"] = saved("o1", "dbsctrctl draft-worker-batch build *")

    original = RememberingService.request

    def failing(self, method, path, payload=None):
        if method == "DELETE" and path.endswith("/s2"):
            service.deletes.append("s2")
            return wire.Response(500, {"_tag": "Internal"})
        return original(self, method, path, payload)

    monkeypatch.setattr(RememberingService, "request", failing)
    report = cli.forget_dispatch_allows(view.Reader(service.client), project="fixture")
    assert [row["id"] for row in report["removed"]] == ["s1", "s11"]
    assert [(row["id"], row["status"]) for row in report["failed"]] == [("s2", 500)]
    assert [row["id"] for row in report["remaining"]] == ["s2"]
    # Another project's and another tool's permissions are never removed.
    assert sorted(service.saved) == ["s2", "s3", "s8"] and sorted(service.other_saved) == ["o1"]
    assert service.posts == [] and "o1" not in service.deletes
    assert service.saved_reads and all(path == wire.SAVED_ROUTE + "?projectID=fixture" for path in service.saved_reads)


def test_saved_permission_routes_are_list_and_remove_only(monkeypatch):
    attempted = []

    class Offline:
        def __init__(self, *_args, **_kwargs):
            pass

        def request(self, method, path, body=None, headers=None):
            attempted.append((method, path))
            raise OSError("offline")

        def close(self):
            pass

    monkeypatch.setattr(wire.http.client, "HTTPConnection", Offline)
    witness = wire.Qualification("http://127.0.0.1:8400", 4321, "2.3.2", "a" * 64)
    transport = wire.LoopbackTransport(witness, "fixture", project="fixture")
    exact = wire.SAVED_ROUTE + "?projectID=fixture"
    for method, path in (("GET", exact), ("DELETE", wire.SAVED_ROUTE + "/perm_1")):
        with pytest.raises(core.Unavailable):
            transport.request(method, path)
    assert attempted == [("GET", exact), ("DELETE", wire.SAVED_ROUTE + "/perm_1")]
    refused_routes: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", wire.SAVED_ROUTE, None),
        ("GET", exact + "&x=1", None),
        ("GET", exact + "&projectID=fixture", None),
        ("GET", wire.SAVED_ROUTE + "?projectID=", None),
        ("GET", wire.SAVED_ROUTE + "?projectID=bad/project", None),
        ("GET", wire.SAVED_ROUTE + "?projectID=fixture%20x", None),
        ("GET", wire.SAVED_ROUTE + "?projectID=other", None),
        ("GET", wire.SAVED_ROUTE + "/perm_1", None),
        ("DELETE", wire.SAVED_ROUTE, None),
        ("DELETE", exact, None),
        ("DELETE", wire.SAVED_ROUTE + "/../x", None),
        ("DELETE", "/api/session/" + A, None),
        ("DELETE", wire.SAVED_ROUTE + "/p", {"x": 1}),
    ]
    for method, path, payload in refused_routes:
        with pytest.raises(core.Invalid, match="opencode_writer_route"):
            transport.request(method, path, payload)
    assert len(attempted) == 2
    with pytest.raises(core.Invalid, match="opencode_writer_route"):
        wire.LoopbackTransport(witness, "fixture").request("GET", exact)


def test_saved_permission_delete_requires_a_bound_project(monkeypatch):
    attempted = []

    class Offline:
        def __init__(self, *_args, **_kwargs):
            pass

        def request(self, method, path, body=None, headers=None):
            attempted.append((method, path))
            raise OSError("offline")

        def close(self):
            pass

    monkeypatch.setattr(wire.http.client, "HTTPConnection", Offline)
    witness = wire.Qualification("http://127.0.0.1:8400", 4321, "2.3.2", "a" * 64)
    path = wire.SAVED_ROUTE + "/perm_1"
    transport = wire.LoopbackTransport(witness, "fixture", project=None)
    with pytest.raises(core.Invalid, match="opencode_writer_route"):
        transport.request("DELETE", path)
    assert attempted == []
    transport.bind_project("fixture")
    with pytest.raises(core.Unavailable):
        transport.request("DELETE", path)
    assert attempted == [("DELETE", path)]


@pytest.mark.parametrize("change, reason", [
    ({"record": {"project": "other", "session": COORDINATOR, "directory": "/private/checkout"}},
     "relay_project_mismatch"),
    ({"record": {"project": "fixture", "session": COORDINATOR, "directory": "/elsewhere"}},
     "relay_project_mismatch"),
    ({"record": {"project": "bad/project", "session": COORDINATOR, "directory": "/private/checkout"}},
     "opencode_project_id"),
    ({"record": {"session": COORDINATOR, "directory": "/private/checkout"}},
     "opencode_project_id"),
    ({"session": {"projectID": "other"}}, "relay_project_mismatch"),
    ({"session": {"projectID": None}}, "opencode_project_id"),
    ({"session": {"projectID": "bad/project"}}, "opencode_project_id"),
    ({"session": {"agent": "build"}}, "relay_project_mismatch"),
])
def test_dispatch_allows_requires_verified_project_binding(monkeypatch, tmp_path, change, reason):
    from integration_coordinator import relay_cli as cli, relay_view as view

    service = RememberingService()
    coordinator(service)
    service.saved["s1"] = saved("s1", "dbsctrctl initiative-auto start *")
    record = {"project": "fixture", "session": COORDINATOR, "directory": "/private/checkout"}
    if "session" in change:
        service.sessions[COORDINATOR].update(change["session"])
    write_home_record(monkeypatch, tmp_path, change.get("record", record))
    with pytest.raises(core.Invalid, match=reason):
        cli.dispatch_allows(view.Reader(service.client))
    assert service.saved_reads == [] and service.deletes == []


def test_dispatch_allows_refuses_missing_or_unreadable_project_binding(monkeypatch, tmp_path):
    from integration_coordinator import relay_cli as cli, relay_view as view

    service = RememberingService()
    service.saved["s1"] = saved("s1", "dbsctrctl initiative-auto start *")
    path = tmp_path / "swarm-home.json"
    monkeypatch.setenv("SWARM_HOME_STATE", str(path))
    with pytest.raises(core.Invalid, match="relay_project_unavailable"):
        cli.dispatch_allows(view.Reader(service.client))
    path.write_text("{not json")
    with pytest.raises(core.Invalid, match="relay_project_invalid"):
        cli.dispatch_allows(view.Reader(service.client))
    assert service.saved_reads == [] and service.deletes == []


def test_dispatch_allows_uses_verified_persisted_project_binding(monkeypatch, tmp_path):
    from integration_coordinator import relay_cli as cli, relay_view as view

    service = RememberingService()
    coordinator(service)
    service.saved["s1"] = saved("s1", "dbsctrctl initiative-auto start *")
    service.other_saved["o1"] = saved("o1", "dbsctrctl initiative-auto start *")
    write_home_record(monkeypatch, tmp_path, {
        "project": "fixture", "session": COORDINATOR, "directory": "/private/checkout"})
    found = cli.dispatch_allows(view.Reader(service.client))
    assert [row["id"] for row in found["matched"]] == ["s1"]
    assert service.saved_reads == [wire.SAVED_ROUTE + "?projectID=fixture"]
    assert service.deletes == []


def test_ordinary_send_uses_explicit_project_and_preserves_other_projects(monkeypatch):
    from integration_coordinator import relay_cli as cli

    service = RememberingService()
    service.other_saved["o1"] = saved("o1", "dbsctrctl session-relay send *")
    _, report = ordinary_send(monkeypatch, service, "other project allow is inert")
    assert report["status"] == "sent"
    assert service.saved_reads == [wire.SAVED_ROUTE + "?projectID=fixture"]
    service.saved["s1"] = saved("s1", "dbsctrctl session-relay send *")
    with pytest.raises(cli.Refused, match="relay_send_remembered") as refused:
        ordinary_send(monkeypatch, service, "blocked", request="r2")
    assert refused.value.detail is not None
    assert [row["id"] for row in refused.value.detail["matched"]] == ["s1"]
    assert sorted(service.other_saved) == ["o1"] and service.deletes == []


def test_ordinary_send_refuses_recipient_project_mismatch_without_permission_read(monkeypatch):
    from integration_coordinator import relay_cli as cli

    service = RememberingService()
    service.sessions[A]["projectID"] = "other"
    service.saved["s1"] = saved("s1", "dbsctrctl *")
    with pytest.raises(cli.Refused, match="relay_project_mismatch"):
        ordinary_send(monkeypatch, service, "mismatch")
    assert service.saved_reads == [] and service.deletes == [] and service.posts == []


def test_ordinary_send_uses_verified_persisted_project_binding(monkeypatch, tmp_path):
    service = RememberingService()
    coordinator(service)
    write_home_record(monkeypatch, tmp_path, {
        "project": "fixture", "session": COORDINATOR, "directory": "/private/checkout"})
    service.saved["s1"] = saved("s1", "dbsctrctl session-relay send *")
    from integration_coordinator import relay_cli as cli

    with pytest.raises(cli.Refused, match="relay_send_remembered"):
        ordinary_send(monkeypatch, service, "remembered", project=None)
    assert service.saved_reads == [wire.SAVED_ROUTE + "?projectID=fixture"]


def test_ordinary_send_refuses_missing_project_binding_without_effects(monkeypatch, tmp_path):
    monkeypatch.setenv("SWARM_HOME_STATE", str(tmp_path / "missing.json"))
    service = RememberingService()
    with pytest.raises(core.Invalid, match="relay_project_unavailable"):
        ordinary_send(monkeypatch, service, "no binding", project=None)
    assert service.saved_reads == [] and service.deletes == [] and service.posts == []


def test_native_session_binding_requires_a_valid_project_id():
    service = Service()
    original = service.sessions[A]["projectID"]
    try:
        for project in (None, "", "bad/project", "a" * 129):
            service.sessions[A]["projectID"] = project
            with pytest.raises(core.Invalid, match="opencode_project_id"):
                service.client.route(A)
    finally:
        service.sessions[A]["projectID"] = original
