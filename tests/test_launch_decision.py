"""The launch decision: supervised mode never inherits a remembered allow, and a grant ends it."""
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

import test_dbsctrctl as harness

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import relay_cli, relay_view as view  # noqa: E402
from test_session_relay import A, RememberingService, saved, session  # noqa: E402

NOTHING = {"matched": [], "unrecognized": []}


@pytest.fixture
def home_state(monkeypatch, tmp_path):
    path = tmp_path / "swarm-home.json"
    path.write_text(json.dumps({"project": "fixture", "session": "ses_Coordinator",
                                "directory": "/private/checkout"}))
    monkeypatch.setenv("SWARM_HOME_STATE", str(path))
    return path


def remember_coordinator(service):
    service.sessions["ses_Coordinator"] = session(
        "ses_Coordinator", agent="swarm", projectID="fixture",
        location={"directory": "/private/checkout"})


@pytest.fixture
def helper(monkeypatch):
    loader = importlib.machinery.SourceFileLoader("launch_decision_helper", str(harness.SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    # No activated policy means supervised mode, the default for an unconfigured host.
    monkeypatch.setattr(module, "activated_workflow_policy", lambda root, validator_timeout=None: None)
    monkeypatch.setattr(relay_cli, "dispatch_allows", lambda reader=None: dict(NOTHING))
    return module


def remembered(*rows, unrecognized=()):
    return {"matched": list(rows), "unrecognized": list(unrecognized)}


def test_supervised_launch_refuses_a_remembered_allow_and_names_it(helper, monkeypatch, tmp_path):
    monkeypatch.setattr(relay_cli, "dispatch_allows",
                        lambda reader=None: remembered(saved("s1", "dbsctrctl initiative-auto start *")))
    with pytest.raises(RuntimeError, match=r"supervised launch is blocked .*s1.*permission\.saved\.remove"):
        helper.require_fresh_launch_decision(tmp_path)


def test_supervised_launch_refuses_a_saved_permission_it_cannot_read(helper, monkeypatch, tmp_path):
    monkeypatch.setattr(relay_cli, "dispatch_allows",
                        lambda reader=None: remembered(unrecognized=[{"action": "shell"}]))
    with pytest.raises(RuntimeError, match="supervised launch is blocked .*unrecognized"):
        helper.require_fresh_launch_decision(tmp_path)


def test_supervised_launch_refuses_when_the_answer_is_unreadable(helper, monkeypatch, tmp_path):
    def unreachable(reader=None):
        raise OSError("offline")

    monkeypatch.setattr(relay_cli, "dispatch_allows", unreachable)
    with pytest.raises(RuntimeError, match="unreadable; no session was started in supervised mode"):
        helper.require_fresh_launch_decision(tmp_path)


def test_launch_proceeds_when_nothing_is_remembered(helper, tmp_path):
    assert helper.require_fresh_launch_decision(tmp_path) is None


def test_yolo_launch_leaves_the_decision_to_the_prompt(helper, monkeypatch, tmp_path):
    monkeypatch.setattr(helper, "activated_workflow_policy", lambda root, validator_timeout=None: {})
    monkeypatch.setattr(helper, "workflow_policy_yolo", lambda policy: True)

    def unexpected(reader=None):
        pytest.fail("YOLO mode has no use for remembered allows; the prompt decides")

    monkeypatch.setattr(relay_cli, "dispatch_allows", unexpected)
    assert helper.require_fresh_launch_decision(tmp_path) is None


def test_grant_finished_needs_terminal_workers_or_an_ended_grant(helper):
    assert not helper.grant_finished({})
    assert not helper.grant_finished({"a": {"state": "waiting"}})
    assert not helper.grant_finished({"a": {"state": "delivered"}, "b": {"state": "dispatched"}})
    assert helper.grant_finished({"a": {"state": "delivered"}, "b": {"state": "stopped"}})
    assert helper.grant_finished({"a": {"state": "superseded"}})
    for reason in sorted(helper.GRANT_ENDED):
        assert helper.grant_finished({"a": {"state": "uncertain", "reason": reason}})


def test_status_finished_needs_every_slice_delivered_or_an_authority_stop(helper):
    assert not helper.status_finished({"slices": [], "selected_total": 0, "delivered_total": 0})
    running = {"selected_total": 2, "delivered_total": 1,
               "slices": [{"reason": None}, {"reason": "waiting_ci"}]}
    assert not helper.status_finished(running)
    assert helper.status_finished({**running, "delivered_total": 2})
    for reason in ("grant_revoked", "grant_expired"):
        assert helper.status_finished({**running, "slices": [{"reason": reason}, {"reason": reason}]})
        # A revoked or expired grant is over even when a slice was delivered first.
        assert helper.status_finished({**running, "slices": [{"reason": None, "state": "delivered"}, {"reason": reason}]})
        assert helper.status_finished({**running, "slices": [{"reason": reason}, {"reason": None}]})
    assert not helper.status_finished({**running, "slices": [{"reason": None}, {"reason": "waiting_ci"}]})


def test_a_grant_that_has_not_ended_leaves_remembered_allows_alone(helper, monkeypatch):
    def unexpected(reader=None):
        pytest.fail("a grant that is still running must keep its remembered allow")

    monkeypatch.setattr(relay_cli, "forget_dispatch_allows", unexpected)
    assert helper.end_launch_decision(False) is None


def test_an_ended_grant_removes_remembered_allows_and_reports_each_outcome(helper, monkeypatch):
    report = {"removed": [{"id": "s1", "status": 200}], "failed": [{"id": "s2", "status": 500}],
              "remaining": [{"id": "s2"}], "unrecognized": []}
    monkeypatch.setattr(relay_cli, "forget_dispatch_allows", lambda reader=None: report)
    assert helper.end_launch_decision(True) == report


def test_a_removal_that_cannot_run_is_reported_and_never_claimed(helper, monkeypatch):
    def unreachable(reader=None):
        raise OSError("offline")

    monkeypatch.setattr(relay_cli, "forget_dispatch_allows", unreachable)
    report = helper.end_launch_decision(True)
    assert report["removed"] == [] and report["remaining"] == [] and "error" in report


def test_send_command_prints_one_receipt(helper, monkeypatch, capsys, home_state):
    service = RememberingService()
    remember_coordinator(service)
    monkeypatch.setattr(relay_cli, "_local_reader", lambda recipe=None: view.Reader(service.client))
    monkeypatch.setattr(helper.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(b"Review head abc.")))
    args = helper.parser().parse_args(["session-relay", "send", "--to", A, "--request", "r1",
                                       "--purpose", "review-request"])
    helper.command_session_relay(args)
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "sent" and report["session"] == A and report["delivery"] == "queued"
    assert [payload["text"] for _, payload in service.posts] == ["Review head abc."]


def test_send_command_refusal_keeps_its_reason(helper, monkeypatch, capsys, home_state):
    service = RememberingService()
    remember_coordinator(service)
    service.busy = {A: {"since": 1}}
    monkeypatch.setattr(relay_cli, "_local_reader", lambda recipe=None: view.Reader(service.client))
    monkeypatch.setattr(helper.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(b"busy?")))
    args = helper.parser().parse_args(["session-relay", "send", "--to", A, "--request", "r1",
                                       "--purpose", "review-request"])
    with pytest.raises(RuntimeError, match=r"send refused: relay_send_unavailable .*busy\": true"):
        helper.command_session_relay(args)
    assert service.posts == [] and capsys.readouterr().out == ""


def test_each_dispatch_command_consults_the_launch_decision_before_it_steps(helper):
    """Read the helper's own structure: a removed or relocated call fails here."""
    import ast

    functions = {node.name: node for node in ast.parse(harness.CORE_SCRIPT.read_text()).body
                 if isinstance(node, ast.FunctionDef)}

    def calls(name):
        nodes = sorted((node for node in ast.walk(functions[name]) if isinstance(node, ast.Call)),
                       key=lambda node: (node.lineno, node.col_offset))

        def callee(node):
            target = node.func
            if isinstance(target, ast.Name):
                return target.id
            assert isinstance(target, ast.Attribute)
            return target.attr

        return [callee(node) for node in nodes]

    build = calls("command_draft_worker_batch")
    assert build.index("require_fresh_launch_decision") < build.index("build") < build.index("end_launch_decision")
    auto = calls("command_initiative_auto")
    first, last = auto.index("require_fresh_launch_decision"), len(auto) - 1 - auto[::-1].index("require_fresh_launch_decision")
    confirm, resume = auto.index("confirm"), auto.index("resume")
    assert auto.index("end_launch_decision") < confirm, "a revoked or expired status must forget the allow"
    assert first < confirm < last < resume < len(auto) - 1 - auto[::-1].index("end_launch_decision")
