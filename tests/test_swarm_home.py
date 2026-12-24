"""The Swarm home helper against a fake Herdr and a fake service reader."""
import fcntl
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import shutil
import socket
import stat
import sys

import pytest

from test_opencode_control_plane import ROOT

HELPER = ROOT / "dot_local/bin/executable_swarm-home"

FAKE = '''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
state_path, calls_path = Path(os.environ["FAKE_HERDR_STATE"]), Path(os.environ["FAKE_HERDR_CALLS"])
state = json.loads(state_path.read_text())
calls = json.loads(calls_path.read_text()) if calls_path.exists() else []
a = sys.argv[1:]
calls.append(a)
calls_path.write_text(json.dumps(calls))
if os.environ.get("FAKE_GARBAGE"): print("not json"); sys.exit(0)
if os.environ.get("FAKE_FAIL") and a[0] == os.environ["FAKE_FAIL"]: fail("simulated failure")
def save(): state_path.write_text(json.dumps(state))
def out(value): print(json.dumps({"result": value}))
def fail(message): print(message, file=sys.stderr); sys.exit(1)
def pane_by(pid): return next((p for p in state["panes"] if p["pane_id"] == pid), None)
def session_of(pane): return pane["agent_session"]["value"] if pane and pane.get("agent_session") else None
def pane_row(pane): return dict(pane, agent_session=pane.get("agent_session"), agent=pane.get("agent"),
                                agent_status="idle" if pane.get("agent_session") else None)
if os.environ.get("FAKE_SLEEP"): time.sleep(float(os.environ["FAKE_SLEEP"]))
if a[:2] == ["workspace", "list"]:
    out({"workspaces": [] if os.environ.get("FAKE_BLIND") else state["workspaces"]})
elif a[:2] == ["workspace", "create"]:
    label, cwd = a[a.index("--label") + 1], a[a.index("--cwd") + 1]
    state["created_with"].append(a)
    state["workspaces"].append({"workspace_id": "w1", "label": label, "cwd": cwd})
    state["tabs"].append({"tab_id": "w1:t1", "label": "", "workspace": "w1"})
    state["panes"].append({"pane_id": "w1:p1", "tab_id": "w1:t1", "workspace_id": "w1", "cwd": cwd,
                           "foreground_cwd": cwd, "agent": None, "agent_session": None})
    save(); out({"workspace_id": "w1"} if os.environ.get("FAKE_CREATE_ID") else {"ok": True})
elif a[:2] == ["tab", "list"]:
    out({"tabs": [t for t in state["tabs"] if t["workspace"] == a[a.index("--workspace") + 1]]})
elif a[:2] == ["tab", "rename"]:
    for t in state["tabs"]:
        if t["tab_id"] == a[2]: t["label"] = " ".join(a[3:])
    save(); out({"ok": True})
elif a[:2] == ["pane", "list"]:
    out({"panes": [pane_row(p) for p in state["panes"] if p["workspace_id"] == a[a.index("--workspace") + 1]]})
elif a[:2] == ["pane", "get"]:
    pane = pane_by(a[2])
    pane is None and fail("no such pane")
    out({"pane": pane_row(pane)})
elif a[:2] == ["pane", "process-info"]:
    pane = pane_by(a[a.index("--pane") + 1])
    pane is None and fail("no such pane")
    if pane.get("agent_session"):
        pid = int(os.environ["FAKE_OWNER_PID"])
        processes = [{"pid": pid, "argv": [str(Path.home() / ".local/bin/opencode"), "--session", pane["agent_session"]["value"]],
                      "cwd": pane["cwd"], "name": "opencode"}]
        if os.environ.get("FAKE_FOREGROUND") == "two":
            processes = processes * 2
    else:
        pid = int(os.environ["FAKE_OWNER_PID"])
        processes = [{"pid": pid, "argv": ["/bin/bash"], "cwd": pane["cwd"], "name": "bash"}]
    out({"process_info": {"pane_id": pane["pane_id"], "shell_pid": int(os.environ["FAKE_OWNER_PID"]),
                          "foreground_process_group_id": pid, "foreground_processes": processes}})
elif a[:2] == ["pane", "read"]:
    print("user@host:~\\n❯")
elif a[:2] == ["agent", "list"]:
    rows = [pane_row(p) for p in state["panes"] if p.get("agent_session")]
    rows += [dict(pane_row(pane_by(n["pane_id"]) or {}), name=n["name"], agent_status=n.get("agent_status", "idle"),
                  agent_session={"agent": "opencode", "kind": "id", "source": "herdr:opencode", "value": n["session"]})
             for n in state["named"]]
    out({"agents": rows})
elif a[:2] == ["agent", "start"]:
    pane = pane_by(a[a.index("--pane") + 1])
    pane is None and fail("no such pane")
    if os.environ.get("FAKE_ACK") == "foreign":
        # Another session appears in the pane while the start's answer is lost.
        pane.update(agent="opencode", agent_session={"agent": "opencode", "kind": "id", "source": "herdr:opencode", "value": "ses_foreign"})
        save(); fail("connection lost")
    if os.environ.get("FAKE_ACK") == "fail": fail("not ready")
    state["record_at_start"] = json.loads(Path(os.environ["SWARM_HOME_STATE"]).read_text())
    state["seq"] += 1
    session = "ses_%04d" % state["seq"]
    identity = {"agent": "opencode", "kind": "id", "source": "herdr:opencode", "value": session}
    pane.update(agent=a[a.index("--kind") + 1], agent_session=identity)
    state["named"].append({"name": a[2], "pane_id": pane["pane_id"], "session": session})
    save()
    if os.environ.get("FAKE_ACK") == "lost": fail("connection lost after the start")
    out({"ok": True})
else:
    fail("unexpected herdr call: " + " ".join(a))
'''


class Home:
    def __init__(self, tmp_path, monkeypatch):
        self.root = tmp_path
        self.project = tmp_path / "project"
        self.project_id = "fixture"
        self.project.mkdir(parents=True)
        fake = tmp_path / "herdr"
        fake.write_text(FAKE)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.state, self.calls = tmp_path / "herdr.json", tmp_path / "calls.json"
        self.state.write_text(json.dumps({"seq": 0, "workspaces": [], "tabs": [], "panes": [], "named": [],
                                          "created_with": [], "record_at_start": None}))
        self.record = tmp_path / "state/dbsctr/swarm-home.json"
        home = tmp_path / "home"
        (home / ".local/bin").mkdir(parents=True)
        opencode = home / ".local/bin/opencode"
        opencode.write_text("#!/bin/sh\necho 'opencode v2.5.1'\n")
        opencode.chmod(0o755)
        for name, value in {"HERDR_BIN": str(fake), "FAKE_HERDR_STATE": str(self.state), "FAKE_HERDR_CALLS": str(self.calls),
                            "FAKE_OWNER_PID": str(os.getpid()), "SWARM_HOME_STATE": str(self.record),
                            "HERDR_HOST_BIN": str(tmp_path / "no-herdr-host"), "HOME": str(home),
                            "FAKE_ACK": "ok"}.items():
            monkeypatch.setenv(name, value)
        loader = importlib.machinery.SourceFileLoader("swarm_home", str(HELPER))
        spec = importlib.util.spec_from_loader("swarm_home", loader)
        assert spec is not None
        self.home = importlib.util.module_from_spec(spec)
        loader.exec_module(self.home)
        self.routes = {}
        self.reader = lambda session: dict(self.routes.get(session, {"service": "svc_1", "agent": "swarm",
                                                                    "directory": str(self.project),
                                                                    "project": self.project_id}))
        monkeypatch.setattr(self.home, "service_route", lambda session: self.reader(session))

    def run(self, *arguments):
        return self.home.main(["open", "--project", self.project_id, *arguments])

    def made(self):
        return json.loads(self.calls.read_text()) if self.calls.exists() else []

    def data(self):
        return json.loads(self.state.read_text())

    def saved(self):
        return json.loads(self.record.read_text())

    def started(self, count=1):
        for _ in range(count):
            assert self.run(str(self.project))[0] == 0
        self.calls.unlink()
        return self.saved()


@pytest.fixture
def home(tmp_path, monkeypatch):
    return Home(tmp_path, monkeypatch)


def kinds(calls):
    return [tuple(call[:2]) for call in calls]


def test_absent_home_is_opened_once_with_a_verified_binding(home):
    code, report = home.run(str(home.project))
    assert code == 0 and report["status"] == "opened"
    assert (report["session"], report["pane"], report["tab"], report["service"], report["project"]) == (
        "ses_0001", "w1:p1", "w1:t1", "svc_1", "fixture")
    assert report["directory"] == str(home.project) and report["host"] == socket.gethostname()
    made = home.made()
    assert home.data()["created_with"] == [["workspace", "create", "--label", "Swarm", "--cwd", str(home.project), "--no-focus"]]
    assert [call for call in made if call[:2] == ["tab", "rename"]] == [["tab", "rename", "w1:t1", "Coordinator"]]
    starts = [call for call in made if call[:2] == ["agent", "start"]]
    assert len(starts) == 1 and starts[0][-3:] == ["--", "--agent", "swarm"] and "--timeout" in starts[0]
    saved = home.saved()
    assert saved["agent"] == starts[0][2] and saved["agent"].startswith("coordinator-")
    # The launch name is on record before anything starts, so a lost acknowledgement can be recognised.
    assert home.data()["record_at_start"]["agent"] == saved["agent"]
    assert home.data()["record_at_start"]["project"] == "fixture"
    assert (saved["host"], saved["pane"], saved["session"], saved["service"], saved["directory"], saved["project"]) == (
        socket.gethostname(), "w1:p1", "ses_0001", "svc_1", str(home.project), "fixture")


def test_second_run_reuses_the_live_coordinator_and_creates_nothing(home):
    home.started()
    code, report = home.run()
    assert code == 0 and report["status"] == "reused" and report["session"] == "ses_0001"
    assert not [call for call in home.made() if call[1] in ("create", "start", "rename", "run")]


def test_a_lost_acknowledgement_is_settled_by_reading_not_by_a_second_start(home):
    home.started()
    saved = home.saved()
    # The helper ended between the start and its own record: the launch name is all it kept.
    for key in ("session", "service"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    code, report = home.run()
    assert code == 0 and report["status"] == "opened" and report["session"] == "ses_0001"
    assert not [call for call in home.made() if call[1] in ("create", "start", "rename", "run")]
    assert home.saved()["session"] == "ses_0001" and home.saved()["service"] == "svc_1"


def test_a_start_whose_answer_is_lost_is_still_the_same_launch(home, monkeypatch):
    monkeypatch.setenv("FAKE_ACK", "lost")
    code, report = home.run(str(home.project))
    assert code == 0 and report["status"] == "opened" and report["session"] == "ses_0001"
    assert len([call for call in home.made() if call[:2] == ["agent", "start"]]) == 1


def test_an_ended_recorded_session_holds_coordinator_missing_without_owner(home):
    saved = ended(home)
    before = home.record.read_text()
    code, report = home.run()
    assert code == 3 and report == {"status": "held", "reason": "coordinator_missing", "detail": None}
    made = home.made()
    assert not [call for call in made if call[:2] in (["agent", "start"], ["pane", "run"], ["workspace", "create"])]
    assert home.record.read_text() == before and home.saved()["session"] == saved["session"]


def test_an_exact_recorded_session_live_again_is_reused(home):
    saved = ended(home)
    data = home.data()
    data["panes"][0].update(agent="opencode", agent_session={
        "agent": "opencode", "kind": "id", "source": "herdr:opencode", "value": saved["session"]})
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 0 and report["status"] == "reused" and report["session"] == saved["session"]
    made = home.made()
    assert not [call for call in made if call[:2] in (["agent", "start"], ["pane", "run"], ["workspace", "create"])]


def test_existing_state_root_records_remain_readable(home):
    saved = ended(home)
    saved.pop("project", None)
    saved["state_root"] = str(home.root / "legacy-owner-root")
    home.record.write_text(json.dumps(saved))
    before = home.record.read_text()
    code, report = home.run()
    assert code == 3 and report["reason"] == "coordinator_missing"
    assert home.record.read_text() == before
    assert home.saved()["state_root"] == str(home.root / "legacy-owner-root")
    assert "project" not in home.saved()


def test_legacy_record_without_project_reuses_after_readback_and_preserves_fields(home):
    saved = home.started()
    saved.pop("project", None)
    saved["state_root"] = str(home.root / "legacy-owner-root")
    saved["legacy_field"] = {"keep": True}
    home.record.write_text(json.dumps(saved))
    code, report = home.run()
    assert code == 0 and report["status"] == "reused" and report["project"] == "fixture"
    after = home.saved()
    assert after["project"] == "fixture"
    assert after["state_root"] == str(home.root / "legacy-owner-root")
    assert after["legacy_field"] == {"keep": True}
    assert not [call for call in home.made() if call[1] in ("create", "start", "rename", "run")]


def test_legacy_record_project_mismatch_holds_without_writes(home):
    saved = home.started()
    saved.pop("project", None)
    saved["state_root"] = str(home.root / "legacy-owner-root")
    home.record.write_text(json.dumps(saved))
    before = home.record.read_text()
    home.reader = lambda session: {"service": "svc_1", "agent": "swarm", "directory": str(home.project),
                                   "project": "other"}
    code, report = home.run()
    assert code == 3 and report == {"status": "held", "reason": "project_mismatch", "detail": None}
    assert home.record.read_text() == before and home.made() == []


def test_helper_has_no_restore_owner_dependency(home):
    text = HELPER.read_text()
    assert "herdr-opencode-restore" not in text
    assert "herdr-server-owner" not in text
    assert "reattach" not in text
    assert "DOTFILES_AI_STATE_ROOT" not in text
    assert "importlib" not in text
    assert not hasattr(home.home, "reattach")


def test_an_unexpected_occupant_is_held_without_starting(home):
    home.started()
    saved = home.saved()
    for key in ("session", "service", "agent"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    data = home.data()
    data["panes"][0]["agent_session"]["value"] = "ses_other"
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["status"] == "held" and report["reason"] == "occupant_mismatch"
    assert not [call for call in home.made() if call[1] in ("create", "start", "rename", "run")]
    assert home.saved() == saved


def test_a_foreign_agent_on_the_pane_is_held(home):
    home.started()
    saved = home.saved()
    for key in ("session", "service", "agent"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    data = home.data()
    data["panes"][0].update(agent="claude", agent_session={"kind": "id", "value": "ses_x"})
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "occupant_unreadable"
    assert not [call for call in home.made() if call[1] == "start"]


def test_a_record_of_another_host_is_not_reused(home):
    home.started()
    saved = home.saved()
    saved["host"] = "another-host"
    home.record.write_text(json.dumps(saved))
    code, report = home.run()
    assert code == 3 and report["reason"] == "record_of_another_host"
    assert home.made() == []


def test_a_home_this_helper_did_not_open_is_held(home):
    data = home.data()
    data["workspaces"].append({"workspace_id": "w9", "label": "Swarm", "cwd": "/tmp"})
    data["tabs"].append({"tab_id": "w9:t1", "label": "", "workspace": "w9"})
    data["panes"].append({"pane_id": "w9:p1", "tab_id": "w9:t1", "workspace_id": "w9", "cwd": "/tmp",
                          "foreground_cwd": "/tmp", "agent": None, "agent_session": None})
    home.state.write_text(json.dumps(data))
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "home_without_record"
    assert not [call for call in home.made() if call[1] in ("create", "start", "rename", "run")]
    assert not home.record.exists()


def test_an_interrupted_launch_names_only_its_own_first_tab(home):
    home.started()
    saved = home.saved()
    # Herdr created the home and the helper ended before it named the tab.
    for key in ("tab", "pane", "agent", "session", "service"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    data = home.data()
    data["tabs"][0]["label"] = ""
    data["panes"][0].update(agent=None, agent_session=None)
    data["named"] = []
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 0 and report["status"] == "opened" and report["tab"] == "w1:t1"
    assert [call for call in home.made() if call[:2] == ["tab", "rename"]] == [["tab", "rename", "w1:t1", "Coordinator"]]


def test_a_home_without_a_coordinator_tab_is_held_and_nothing_is_renamed(home):
    home.started()
    saved = home.saved()
    for key in ("tab", "pane", "agent", "session", "service"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    data = home.data()
    data["tabs"][0]["label"] = ""
    data["tabs"].append({"tab_id": "w1:t2", "label": "other", "workspace": "w1"})
    data["panes"][0].update(agent=None, agent_session=None)
    data["named"] = []
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "coordinator_tab_absent"
    assert not [call for call in home.made() if call[1] in ("create", "start", "rename", "run")]


def test_two_homes_are_held(home):
    data = home.data()
    for number in ("w8", "w9"):
        data["workspaces"].append({"workspace_id": number, "label": "Swarm", "cwd": "/tmp"})
    home.state.write_text(json.dumps(data))
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "multiple_homes"
    assert kinds(home.made()) == [("workspace", "list")]


def test_herdr_absent_reports_references_or_nothing(home, monkeypatch):
    home.started()
    monkeypatch.setenv("HERDR_BIN", str(home.root / "absent-herdr"))
    code, report = home.run(str(home.project))
    assert code == 0 and report["status"] == "references" and report["session"] == "ses_0001"
    assert home.made() == []
    home.record.unlink()
    code, report = home.run(str(home.project))
    assert code == 0 and report == {"status": "no_coordinator", "reason": "herdr_absent"}
    assert home.made() == [] and not home.record.exists()


def test_a_slow_herdr_call_is_a_held_report(home, monkeypatch):
    monkeypatch.setenv("FAKE_SLEEP", "3")
    home.home.HERDR_TIMEOUT = 0.5
    code, report = home.run(str(home.project))
    assert code == 3 and report == {"status": "held", "reason": "herdr_workspace_timeout", "detail": None}
    assert not home.record.exists()


def test_a_concurrent_open_is_held_by_the_lock(home):
    home.record.parent.mkdir(parents=True)
    descriptor = os.open(home.record.with_suffix(".lock"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        code, report = home.run(str(home.project))
    finally:
        os.close(descriptor)
    assert code == 3 and report["reason"] == "home_busy"
    assert home.made() == []


@pytest.mark.parametrize("route, reason, detail", [
    ({"agent": "plan"}, "role_mismatch", "the session runs as plan"),
    ({"directory": "/elsewhere"}, "directory_mismatch", None),
    ({"service": "svc_2"}, "service_changed", None),
    ({"project": "other"}, "project_mismatch", None),
])
def test_a_binding_that_does_not_read_back_is_held(home, route, reason, detail):
    home.started()
    home.reader = lambda session: {**route, "service": route.get("service", "svc_1"), "agent": route.get("agent", "swarm"),
                                   "directory": route.get("directory", str(home.project)),
                                   "project": route.get("project", "fixture")}
    code, report = home.run()
    assert code == 3 and (report["reason"], report["detail"]) == (reason, detail)
    assert not [call for call in home.made() if call[1] in ("start", "create", "run")]


def test_an_unreadable_service_holds_after_the_start_and_the_next_run_reuses(home):
    def unavailable(session):
        raise home.home.Gap("service_unavailable")
    home.reader = unavailable
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "service_unavailable"
    assert len([call for call in home.made() if call[:2] == ["agent", "start"]]) == 1
    assert home.saved()["session"] == "ses_0001" and "service" not in home.saved()
    home.reader = lambda session: {"service": "svc_1", "agent": "swarm", "directory": str(home.project),
                                   "project": "fixture"}
    code, report = home.run()
    assert code == 0 and report["status"] == "reused"
    assert len([call for call in home.made() if call[:2] == ["agent", "start"]]) == 1


@pytest.mark.parametrize("owner", [None, "unreadable"])
def test_a_session_another_user_runs_is_held(home, monkeypatch, owner):
    def lookup(pid):
        if owner == "unreadable":
            raise OSError("no such process")
        return os.getuid() + 1
    monkeypatch.setattr(home.home, "process_owner", lookup)
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == ("operator_unreadable" if owner else "operator_mismatch")
    assert home.saved()["session"] == "ses_0001" and "service" not in home.saved()


def test_a_finished_launch_is_not_a_live_coordinator(home):
    home.started()
    saved = home.saved()
    for key in ("session", "service"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    data = home.data()
    data["panes"][0].update(agent=None, agent_session=None)
    data["named"][0]["agent_status"] = "done"
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 0 and report["status"] == "opened" and report["session"] == "ses_0002"
    assert home.saved()["agent"] != saved["agent"]  # the new launch has a name of its own


def test_the_service_reader_is_the_relay_s_own(home, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "private_dot_config/dotfiles-ai"))
    relay = pytest.importorskip("integration_coordinator.relay_cli")
    reads = []
    fresh = unpatched()
    project = "fixture"
    row = {"location": {"directory": "/home/tis/Projects/x"}, "projectID": project}

    class Client:
        def _session(self, session):
            reads.append(session)
            route = type("Route", (), {"service": "svc_9", "agent": "swarm"})()
            return route, row
    monkeypatch.setattr(relay, "_local_reader", lambda: type("Reader", (), {"client": Client()})())
    assert fresh.service_route("ses_1") == {
        "service": "svc_9", "agent": "swarm", "directory": "/home/tis/Projects/x", "project": project}
    assert reads == ["ses_1"]
    for project in (None, "bad/project", "a" * 129):
        reads.clear()
        row.clear()
        row.update({"location": {"directory": "/home/tis/Projects/x"}, "projectID": project})
        with pytest.raises(fresh.Gap, match="project_invalid"):
            fresh.service_route("ses_1")
        assert reads == ["ses_1"]

    def broken():
        raise RuntimeError("native_service_unavailable")
    monkeypatch.setattr(relay, "_local_reader", broken)
    with pytest.raises(fresh.Gap, match="service_unavailable"):
        fresh.service_route("ses_1")


def test_an_unusable_directory_is_a_held_report(home):
    code, report = home.home.main(["open", "--project", home.project_id, str(home.root / "does-not-exist")])
    assert code == 3 and report == {"status": "held", "reason": "directory_unusable", "detail": None}
    assert home.made() == [] and not home.record.exists()


def test_missing_or_malformed_project_never_changes_host_state(home):
    with pytest.raises(SystemExit) as stopped:
        home.home.main(["open", str(home.project)])
    assert stopped.value.code == 2
    assert home.made() == [] and not home.record.exists()
    for project in ("", "../bad", "bad/project", "a b", "a" * 129):
        code, report = home.home.main(["open", "--project", project, str(home.project)])
        assert code == 3 and report == {"status": "held", "reason": "project_invalid", "detail": None}
        assert home.made() == [] and not home.record.exists()


def test_existing_record_project_mismatch_holds_without_writes(home):
    home.started()
    saved = home.saved()
    saved["state_root"] = str(home.root / "legacy-owner-root")
    home.record.write_text(json.dumps(saved))
    before = home.record.read_text()
    code, report = home.home.main(["open", "--project", "other", str(home.project)])
    assert code == 3 and report == {"status": "held", "reason": "project_mismatch", "detail": None}
    assert home.record.read_text() == before and home.made() == []


def test_first_open_project_mismatch_holds_after_start_without_success(home):
    home.reader = lambda session: {"service": "svc_1", "agent": "swarm", "directory": str(home.project),
                                   "project": "other"}
    code, report = home.run(str(home.project))
    assert code == 3 and report == {"status": "held", "reason": "project_mismatch", "detail": None}
    assert home.saved()["project"] == "fixture" and "service" not in home.saved()
    assert len([call for call in home.made() if call[:2] == ["agent", "start"]]) == 1


def test_open_is_the_only_command(home):
    with pytest.raises(SystemExit) as stopped:
        home.home.main(["status"])
    assert stopped.value.code == 2
    assert home.made() == []


def unpatched():
    """A second copy of the helper module, with none of the fixture's replacements."""
    loader = importlib.machinery.SourceFileLoader("swarm_home_unpatched", str(HELPER))
    spec = importlib.util.spec_from_loader("swarm_home_unpatched", loader)
    assert spec is not None
    fresh = importlib.util.module_from_spec(spec)
    loader.exec_module(fresh)
    return fresh


def ended(home):
    """The coordinator's session has ended: a shell pane, and Herdr no longer lists the launch."""
    saved = home.started()
    data = home.data()
    data["panes"][0].update(agent=None, agent_session=None)
    data["named"] = []
    home.state.write_text(json.dumps(data))
    return saved


def test_a_record_that_cannot_be_read_is_held_before_anything(home):
    home.record.parent.mkdir(parents=True)
    home.record.write_text("{not json")
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "record_unreadable"
    assert home.made() == [] and home.record.read_text() == "{not json"


def test_a_recorded_home_herdr_no_longer_has_is_held(home):
    home.started()
    data = home.data()
    data["workspaces"] = []
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "home_missing"
    assert not [call for call in home.made() if call[1] == "create"]


def test_a_changed_home_tab_or_pane_is_held(home):
    home.started()
    original = home.saved()
    for key, value, reason in (("workspace", "w0", "home_changed"), ("tab", "w1:t9", "tab_changed"),
                               ("pane", "w1:p9", "pane_changed")):
        saved = {**original, key: value}
        home.record.write_text(json.dumps(saved))
        code, report = home.run()
        assert code == 3 and report["reason"] == reason, (key, report)
        assert home.saved() == saved


def test_a_renamed_coordinator_tab_is_held_and_not_renamed_back(home):
    home.started()
    data = home.data()
    data["tabs"][0]["label"] = "elsewhere"
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "coordinator_tab_absent"
    assert not [call for call in home.made() if call[1] in ("rename", "create", "start", "run")]


def test_two_coordinator_tabs_and_two_panes_are_held(home):
    home.started()
    data = home.data()
    data["tabs"].append({"tab_id": "w1:t2", "label": "Coordinator", "workspace": "w1"})
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "multiple_coordinator_tabs"
    data["tabs"].pop()
    data["panes"].append(dict(data["panes"][0], pane_id="w1:p2", agent=None, agent_session=None))
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "home_shape_unexpected"
    assert not [call for call in home.made() if call[1] in ("start", "run")]


def test_a_launch_that_is_ambiguous_elsewhere_or_in_conflict_is_held(home):
    home.started()
    saved = home.saved()
    for key in ("session", "service"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    data = home.data()
    data["named"].append(dict(data["named"][0]))
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "launch_ambiguous"
    data["named"].pop()
    data["named"][0]["pane_id"] = "w1:p9"
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "launch_elsewhere"
    data["named"][0]["pane_id"] = "w1:p1"
    home.state.write_text(json.dumps(data))
    saved["session"] = "ses_other"
    home.record.write_text(json.dumps(saved))
    code, report = home.run()
    assert code == 3 and report["reason"] == "launch_conflict"
    assert not [call for call in home.made() if call[1] == "start"]


def test_a_foreign_session_during_a_lost_start_is_not_confirmed(home, monkeypatch):
    monkeypatch.setenv("FAKE_ACK", "foreign")
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "start_unconfirmed"
    saved = home.saved()
    assert "session" not in saved and saved["agent"].startswith("coordinator-")
    code, report = home.run()
    assert code == 3 and report["reason"] == "occupant_mismatch"
    assert len([call for call in home.made() if call[:2] == ["agent", "start"]]) == 1


def test_a_failed_start_is_held_and_the_next_run_starts_once(home, monkeypatch):
    monkeypatch.setenv("FAKE_ACK", "fail")
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "start_unconfirmed" and "session" not in home.saved()
    monkeypatch.setenv("FAKE_ACK", "ok")
    code, report = home.run()
    assert code == 0 and report["status"] == "opened"
    assert len([call for call in home.made() if call[:2] == ["agent", "start"]]) == 2


def test_two_foreground_processes_are_not_an_operator(home, monkeypatch):
    monkeypatch.setenv("FAKE_FOREGROUND", "two")
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "operator_unreadable"


@pytest.mark.parametrize("change", [{"source": "other"}, {"kind": "name"}, {"agent": "claude"}])
def test_a_session_herdr_reports_with_another_source_kind_or_agent_is_not_ours(home, change):
    home.started()
    saved = home.saved()
    for key in ("session", "service", "agent"):
        saved.pop(key)
    home.record.write_text(json.dumps(saved))
    data = home.data()
    data["panes"][0]["agent_session"].update(change)
    data["named"] = []
    home.state.write_text(json.dumps(data))
    code, report = home.run()
    assert code == 3 and report["reason"] == "occupant_unreadable"
    assert not [call for call in home.made() if call[1] == "start"]


def test_owner_absence_or_configuration_does_not_affect_missing_hold(home, monkeypatch):
    saved = ended(home)
    monkeypatch.delenv("DOTFILES_AI_STATE_ROOT", raising=False)
    saved.pop("state_root", None)
    home.record.write_text(json.dumps(saved))
    config = pathlib.Path.home() / ".config/herdr"
    config.mkdir(parents=True, exist_ok=True)
    (config / "config.toml").write_text("[session]\nresume_agents_on_restore = false\n")
    code, report = home.run()
    assert code == 3 and report["reason"] == "coordinator_missing"
    assert not [call for call in home.made() if call[:2] in (["agent", "start"], ["pane", "run"])]


def test_a_herdr_failure_or_unreadable_answer_is_held(home, monkeypatch):
    monkeypatch.setenv("FAKE_FAIL", "tab")
    code, report = home.run(str(home.project))
    assert code == 3 and report["reason"] == "herdr_tab_failed"
    assert home.saved()["workspace"] == "w1" and "pane" not in home.saved()
    home.calls.unlink()
    monkeypatch.setenv("FAKE_FAIL", "")
    monkeypatch.setenv("FAKE_GARBAGE", "1")
    code, report = home.run()
    assert code == 3 and report["reason"] == "herdr_unreadable"


def test_a_home_whose_create_cannot_be_read_back_is_kept_from_herdr_s_answer_or_orphaned(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_BLIND", "1")
    monkeypatch.setenv("FAKE_CREATE_ID", "1")
    kept = Home(tmp_path / "kept", monkeypatch)
    code, report = kept.run(str(kept.project))
    assert code == 0 and report["status"] == "opened" and report["workspace"] == "w1"
    monkeypatch.setenv("FAKE_CREATE_ID", "")
    orphaned = Home(tmp_path / "orphaned", monkeypatch)
    code, report = orphaned.run(str(orphaned.project))
    assert code == 3 and report["reason"] == "home_create_unreadable"
    assert not orphaned.record.exists() and [w["label"] for w in orphaned.data()["workspaces"]] == ["Swarm"]


def test_a_shared_lock_on_the_home_still_holds_a_second_open(home):
    home.record.parent.mkdir(parents=True)
    descriptor = os.open(home.record.with_suffix(".lock"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        code, report = home.run(str(home.project))
    finally:
        os.close(descriptor)
    assert code == 3 and report["reason"] == "home_busy" and home.made() == []


def test_a_copy_run_from_an_unmanaged_location_holds_before_any_change(home, tmp_path, monkeypatch):
    copy = tmp_path / "elsewhere/swarm-home"
    copy.parent.mkdir()
    shutil.copyfile(HELPER, copy)
    loader = importlib.machinery.SourceFileLoader("swarm_home_copy", str(copy))
    spec = importlib.util.spec_from_loader("swarm_home_copy", loader)
    assert spec is not None
    fresh = importlib.util.module_from_spec(spec)
    loader.exec_module(fresh)
    monkeypatch.setattr(fresh, "service_route", home.reader)
    assert fresh.main(["open", "--project", "fixture", str(home.project)]) == (
        3, {"status": "held", "reason": "helper_location_unmanaged", "detail": None})
    assert home.made() == [] and not home.record.exists()
    assert not home.record.with_suffix(".lock").exists()  # not even the lock file is made


def test_a_missing_relay_package_and_an_unexpected_error_are_held_reports(home, tmp_path, monkeypatch):
    fresh = unpatched()
    # A package that cannot be imported, first on the path: the test process may import the real one.
    broken_package = tmp_path / "broken-package/integration_coordinator"
    broken_package.mkdir(parents=True)
    (broken_package / "__init__.py").write_text("raise ImportError('simulated absent package')\n")
    monkeypatch.setattr(fresh, "relay_package", lambda: broken_package.parent)
    for name in [name for name in sys.modules if name.split(".")[0] == "integration_coordinator"]:
        monkeypatch.delitem(sys.modules, name)
    code, report = fresh.main(["open", "--project", "fixture", str(home.project)])
    assert code == 3 and report["reason"] == "service_reader_unavailable" and home.saved()["session"] == "ses_0001"

    def unexpected(session):
        raise RuntimeError("unexpected")
    monkeypatch.setattr(home.home, "service_route", unexpected)
    code, report = home.run()
    assert code == 3 and report == {"status": "held", "reason": "internal_error", "detail": "RuntimeError: unexpected"}
