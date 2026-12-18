"""The /swarm home helper against a fake Herdr: open once, reuse, reattach, hold."""
import json
import os
import stat
import subprocess
import sys

import pytest

from test_opencode_control_plane import ROOT

HELPER = ROOT / "dot_local/bin/executable_swarm-home"

FAKE = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
state_path, calls_path = Path(os.environ["FAKE_HERDR_STATE"]), Path(os.environ["FAKE_HERDR_CALLS"])
state = json.loads(state_path.read_text())
calls = json.loads(calls_path.read_text()) if calls_path.exists() else []
calls.append(sys.argv[1:])
calls_path.write_text(json.dumps(calls))
a = sys.argv[1:]
def save(): state_path.write_text(json.dumps(state))
if a[:2] == ["workspace", "list"]:
    out = {"workspaces": state["workspaces"]}
elif a[:2] == ["workspace", "create"]:
    label = a[a.index("--label") + 1]; cwd = a[a.index("--cwd") + 1]
    state["workspaces"].append({"workspace_id": "w1", "label": label})
    state["tabs"].append({"tab_id": "w1:t1", "label": "main", "workspace": "w1"})
    state["panes"].append({"pane_id": "p1", "tab_id": "w1:t1", "workspace": "w1", "cwd": cwd, "agent_session": None})
    save(); out = {"ok": True}
elif a[:2] == ["tab", "list"]:
    ws = a[a.index("--workspace") + 1]
    out = {"tabs": [t for t in state["tabs"] if t["workspace"] == ws]}
elif a[:2] == ["tab", "rename"]:
    for t in state["tabs"]:
        if t["tab_id"] == a[2]: t["label"] = " ".join(a[3:])
    save(); out = {"ok": True}
elif a[:2] == ["tab", "create"]:
    ws = a[a.index("--workspace") + 1]; label = a[a.index("--label") + 1]
    state["tabs"].append({"tab_id": f"{ws}:t2", "label": label, "workspace": ws})
    save(); out = {"ok": True}
elif a[:2] == ["pane", "list"]:
    ws = a[a.index("--workspace") + 1]
    out = {"panes": [p for p in state["panes"] if p["workspace"] == ws]}
elif a[:2] == ["agent", "list"]:
    out = {"agents": state["agents"]}
elif a[:2] == ["agent", "start"]:
    pane = a[a.index("--pane") + 1]
    tail = a[a.index("--") + 1:]
    session = tail[tail.index("--session") + 1] if "--session" in tail else "ses_new"
    row = {"name": a[2], "kind": a[a.index("--kind") + 1], "pane_id": pane, "cwd": state["panes"][0]["cwd"],
           "agent_session": {"kind": "id", "value": session}}
    state["agents"].append(row)
    for p in state["panes"]:
        if p["pane_id"] == pane: p["agent_session"] = row["agent_session"]
    save(); out = {"ok": True}
else:
    sys.exit("unexpected herdr call: " + " ".join(a))
print(json.dumps({"result": out}))
'''


def setup(tmp_path):
    fake = tmp_path / "herdr"
    fake.write_text(FAKE)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    state = tmp_path / "herdr.json"
    state.write_text(json.dumps({"workspaces": [], "tabs": [], "panes": [], "agents": []}))
    return fake, state, tmp_path / "calls.json", tmp_path / "state.json"


def run(fake, state, calls, record, command="open", herdr=True):
    env = {**os.environ, "HERDR_BIN": str(fake) if herdr else str(fake) + "-absent",
           "FAKE_HERDR_STATE": str(state), "FAKE_HERDR_CALLS": str(calls),
           "SWARM_HOME_STATE": str(record)}
    done = subprocess.run([sys.executable, "-B", str(HELPER), command], capture_output=True, text=True, env=env, timeout=60)
    return done.returncode, json.loads(done.stdout), json.loads(calls.read_text()) if calls.exists() else []


def test_absent_home_is_created_once_and_then_reused(tmp_path):
    fake, state, calls, record = setup(tmp_path)
    code, report, made = run(fake, state, calls, record)
    assert code == 0 and report["status"] == "opened" and report["session"] == "ses_new"
    assert ["workspace", "create", "--label", "Swarm", "--cwd", str(os.path.expanduser("~"))] in made
    assert any(c[:2] == ["tab", "rename"] and c[-1] == "Coordinator" for c in made)
    assert any(c[:2] == ["agent", "start"] and c[-4:] == ["--", "--agent", "swarm"] or c[-3:] == ["--", "--agent", "swarm"] for c in made)
    saved = json.loads(record.read_text())
    assert saved["pane"] == "p1" and saved["tab"] == "w1:t1" and saved["session"] == "ses_new" and saved["workspace"] == "w1"
    before = len(made)
    code, again, made = run(fake, state, calls, record)
    assert code == 0 and again["status"] == "reused" and again["session"] == "ses_new"
    assert not any(c[1] in ("create", "start", "rename") for c in made[before:])


def test_restorable_coordinator_is_reattached_with_its_session(tmp_path):
    fake, state, calls, record = setup(tmp_path)
    run(fake, state, calls, record)
    data = json.loads(state.read_text())
    data["agents"] = []
    for pane in data["panes"]:
        pane["agent_session"] = None
    state.write_text(json.dumps(data))
    code, report, made = run(fake, state, calls, record)
    assert code == 0 and report["status"] == "reattached" and report["session"] == "ses_new"
    assert any(c[:2] == ["agent", "start"] and "--session" in c and c[-1] == "ses_new" for c in made)


def test_unexpected_occupant_is_held_without_starting(tmp_path):
    fake, state, calls, record = setup(tmp_path)
    run(fake, state, calls, record)
    data = json.loads(state.read_text())
    data["agents"] = []
    data["panes"][0]["agent_session"] = {"kind": "id", "value": "ses_other"}
    state.write_text(json.dumps(data))
    before = len(json.loads(calls.read_text()))
    code, report, made = run(fake, state, calls, record)
    assert code == 3 and report["status"] == "held" and report["reason"] == "occupant_mismatch"
    assert not any(c[:2] == ["agent", "start"] for c in made[before:])


def test_herdr_absent_reports_references_or_nothing(tmp_path):
    fake, state, calls, record = setup(tmp_path)
    code, report, made = run(fake, state, calls, record, herdr=False)
    assert code == 0 and report == {"status": "no_coordinator", "reason": "herdr_absent"} and made == []
    record.write_text(json.dumps({"host": os.uname().nodename, "workspace": "w1", "pane": "p1", "session": "ses_kept"}))
    code, report, made = run(fake, state, calls, record, herdr=False)
    assert code == 0 and report["status"] == "references" and report["session"] == "ses_kept" and made == []


def test_status_changes_nothing(tmp_path):
    fake, state, calls, record = setup(tmp_path)
    run(fake, state, calls, record)
    before = json.loads(calls.read_text())
    code, report, made = run(fake, state, calls, record, command="status")
    assert code == 0 and report["record"]["session"] == "ses_new" and report["panes"] == [{"pane_id": "p1", "session": "ses_new"}]
    assert made[len(before):] == [["pane", "list", "--workspace", "w1"]]
