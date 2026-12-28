"""The launch decision: supervised mode never inherits a remembered allow, and a grant ends it."""
from dataclasses import asdict, replace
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
from integration_coordinator import core, initiative_authority, lifecycle as l, relay_cli, relay_view as view  # noqa: E402
from integration_coordinator import draft_worker_batch, initiative_service  # noqa: E402
from integration_coordinator.relay_native import Native  # noqa: E402
from test_integration_initiative_authority import INITIAL_PROOF, proposal, selected_snapshot, wave  # noqa: E402
from test_session_relay import A, B, RememberingService, saved, session  # noqa: E402

NOTHING = {"matched": [], "unrecognized": []}
GRANT = "a" * 64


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


@pytest.fixture
def grant_custody(monkeypatch, tmp_path):
    def unexpected(*args, **kwargs):
        pytest.fail("the CLI must pass retained grant authority to permission cleanup")

    monkeypatch.setattr(relay_cli, "forget_dispatch_allows", unexpected)
    return l.Custody(tmp_path)


def test_a_grant_that_has_not_ended_leaves_remembered_allows_alone(helper, monkeypatch, grant_custody):
    def unexpected(*args, **kwargs):
        pytest.fail("a grant that is still running must keep its remembered allow")

    monkeypatch.setattr(relay_cli, "forget_grant_dispatch_allows", unexpected)
    assert helper.end_launch_decision(False, custody=grant_custody, grant=GRANT) is None


def test_an_ended_grant_removes_remembered_allows_and_reports_each_outcome(helper, monkeypatch, grant_custody):
    report = {"removed": [{"id": "s1", "status": 200}], "failed": [{"id": "s2", "status": 500}],
              "remaining": [{"id": "s2"}], "unrecognized": []}

    def forget(custody, grant):
        assert custody is grant_custody and grant == GRANT
        return report

    monkeypatch.setattr(relay_cli, "forget_grant_dispatch_allows", forget)
    assert helper.end_launch_decision(True, custody=grant_custody, grant=GRANT) == report


def test_a_removal_that_cannot_run_is_reported_and_never_claimed(helper, monkeypatch, grant_custody):
    def unreachable(custody, grant):
        assert custody is grant_custody and grant == GRANT
        raise OSError("offline")

    monkeypatch.setattr(relay_cli, "forget_grant_dispatch_allows", unreachable)
    report = helper.end_launch_decision(True, custody=grant_custody, grant=GRANT)
    assert report["removed"] == [] and report["remaining"] == [] and "error" in report


@pytest.mark.parametrize("command", ("build", "resume"))
def test_terminal_dispatch_passes_its_retained_grant_to_cleanup(helper, monkeypatch, grant_custody, command):
    calls = []

    def forget(custody, grant):
        assert custody is grant_custody and grant == GRANT
        calls.append(grant)
        return {"removed": [], "failed": [], "remaining": [], "unrecognized": []}

    monkeypatch.setattr(relay_cli, "forget_grant_dispatch_allows", forget)
    monkeypatch.setattr(helper, "root_dir", lambda: grant_custody.common)
    if command == "build":
        monkeypatch.setattr(helper, "DraftWorkerRuntime", lambda root, request: SimpleNamespace(custody=grant_custody))
        monkeypatch.setattr(draft_worker_batch, "build", lambda runtime, grant, clock: {"a": {"state": "delivered"}})
        args = helper.parser().parse_args(["draft-worker-batch", "build", "--grant", GRANT])
        helper.command_draft_worker_batch(args)
    else:
        result = SimpleNamespace(state="complete", slice_id=None, activation_id=None, reason=None)
        service = SimpleNamespace(custody=grant_custody, resume=lambda grant: result)
        monkeypatch.setattr(helper, "initiative_managed_service", lambda root: (service, None))
        args = helper.parser().parse_args(["initiative-auto", "resume", GRANT])
        helper.command_initiative_auto(args)
    assert calls == [GRANT]


def retain_grant(custody, decision=None):
    snapshot = selected_snapshot()
    grant = proposal(snapshot, wave=decision)
    return initiative_authority.store_grant(custody, snapshot, grant, expected_approval_digest=l.digest(grant))


@pytest.fixture
def wave_cleanup(tmp_path, home_state):
    service = RememberingService()
    remember_coordinator(service)
    service.saved["s1"] = saved("s1", "dbsctrctl *")
    service.other_saved["s2"] = saved("s2", "dbsctrctl *")
    home = json.loads(home_state.read_text()) | {"service": service.client.service}
    home_state.write_text(json.dumps(home))
    custody = l.Custody(tmp_path)
    decision = wave()
    witness = {"schema_version": 2, **asdict(service.witness), **INITIAL_PROOF,
               "common_digest": l.digest(str(custody.common)), "controller_digest": "3" * 64,
               **{key: decision[key] for key in ("project", "native_capacity", "resource_limit")}}
    path = custody.directory / "initiative-native-qualification.json"
    custody._write(path, l.canonical(witness))
    # Match the reviewed witness representation independently of the cleanup implementation.
    decision["witness_digest"] = l.digest({key: value for key, value in witness.items() if key not in INITIAL_PROOF})
    return service, custody, retain_grant(custody, decision), home, path


def test_ended_wave_removes_only_its_project_allow_with_the_same_live_service(wave_cleanup):
    service, custody, grant, _, path = wave_cleanup
    # Renewed evidence does not change the approved subject; its clock is for launching only.
    witness = json.loads(path.read_bytes()) | {"evidence_digest": "b" * 64, "valid_until": "2026-11-24T21:00:00Z"}
    path.write_bytes(l.canonical(witness))
    report = relay_cli.forget_grant_dispatch_allows(custody, grant, view.Reader(service.client))
    assert report == {"removed": [saved("s1", "dbsctrctl *") | {"status": 200}],
                      "failed": [], "remaining": [], "unrecognized": []}
    assert service.deletes == ["s1"] and list(service.other_saved) == ["s2"]


@pytest.mark.parametrize("when", ("before", "coordinator read", "saved read"))
def test_ended_wave_refuses_switch_to_another_project(wave_cleanup, home_state, monkeypatch, when):
    service, custody, grant, home, _ = wave_cleanup
    service.sessions[B] = session(B, agent="swarm", projectID="other")
    other = home | {"project": "other", "session": B}
    original = service.request

    def switching(method, path, payload=None):
        response = original(method, path, payload)
        if ((when == "coordinator read" and path == "/api/session/" + home["session"])
                or (when == "saved read" and path.endswith("?projectID=fixture"))):
            home_state.write_text(json.dumps(other))
        return response

    if when == "before":
        home_state.write_text(json.dumps(other))
    monkeypatch.setattr(service, "request", switching)
    with pytest.raises(core.Invalid, match="relay_wave_coordinator_(mismatch|changed)"):
        relay_cli.forget_grant_dispatch_allows(custody, grant, view.Reader(service.client))
    assert service.deletes == [] and list(service.saved) == ["s1"] and list(service.other_saved) == ["s2"]
    assert not any(path.endswith("?projectID=other") for path in service.saved_reads)


def test_ended_wave_refuses_a_new_coordinator_in_the_same_project_during_saved_read(wave_cleanup, home_state, monkeypatch):
    service, custody, grant, home, _ = wave_cleanup
    service.sessions[B] = session(B, agent="swarm")
    original = service.request

    def switching(method, path, payload=None):
        response = original(method, path, payload)
        if path.endswith("?projectID=fixture"):
            home_state.write_text(json.dumps(home | {"session": B}))
        return response

    monkeypatch.setattr(service, "request", switching)
    with pytest.raises(core.Invalid, match="relay_wave_coordinator_changed"):
        relay_cli.forget_grant_dispatch_allows(custody, grant, view.Reader(service.client))
    assert service.deletes == []


def test_ended_wave_rechecks_the_coordinator_before_each_delete(wave_cleanup, home_state, monkeypatch):
    service, custody, grant, home, _ = wave_cleanup
    service.saved["s3"] = saved("s3", "dbsctrctl *")
    service.sessions[B] = session(B, agent="swarm", projectID="other")
    original = service.request

    def switching(method, path, payload=None):
        response = original(method, path, payload)
        if method == "DELETE":
            home_state.write_text(json.dumps(home | {"project": "other", "session": B}))
        return response

    monkeypatch.setattr(service, "request", switching)
    with pytest.raises(core.Invalid, match="relay_wave_coordinator_mismatch"):
        relay_cli.forget_grant_dispatch_allows(custody, grant, view.Reader(service.client))
    assert service.deletes == ["s1"] and list(service.saved) == ["s3"] and list(service.other_saved) == ["s2"]


@pytest.mark.parametrize("change", ("new live service", "new qualification", "missing recorded service", "missing grant"))
def test_ended_wave_refuses_missing_or_changed_authority(wave_cleanup, home_state, change):
    service, custody, grant, home, path = wave_cleanup
    if change in {"new live service", "new qualification"}:
        service.witness = replace(service.witness, pid=service.witness.pid + 1)
        service.client = Native(service.client.host, service.witness, service)
        home_state.write_text(json.dumps(home | {"service": service.client.service}))
        if change == "new qualification":
            path.write_bytes(l.canonical(json.loads(path.read_bytes()) | asdict(service.witness)))
    elif change == "missing recorded service":
        del home["service"]
        home_state.write_text(json.dumps(home))
    else:
        grant = "0" * 64
    with pytest.raises((core.Invalid, FileNotFoundError)):
        relay_cli.forget_grant_dispatch_allows(custody, grant, view.Reader(service.client))
    assert service.saved_reads == [] and service.deletes == []


def test_non_wave_grant_keeps_legacy_cleanup_without_a_recorded_service(wave_cleanup, home_state):
    service, custody, _, home, _ = wave_cleanup
    del home["service"]
    home_state.write_text(json.dumps(home))
    relay_cli.forget_grant_dispatch_allows(custody, retain_grant(custody), view.Reader(service.client))
    assert service.deletes == ["s1"]


@pytest.mark.parametrize("selection", ("switched wave", "matching wave", "legacy"))
def test_ended_auto_status_cleans_up_only_with_its_retained_authority(
        helper, monkeypatch, capsys, wave_cleanup, home_state, selection):
    service, custody, grant, home, _ = wave_cleanup
    if selection == "switched wave":
        service.sessions[B] = session(B, agent="swarm", projectID="other")
        home_state.write_text(json.dumps(home | {"project": "other", "session": B}))
    elif selection == "legacy":
        grant = retain_grant(custody)
        del home["service"]
        home_state.write_text(json.dumps(home))
    report = {"selected_total": 1, "delivered_total": 0, "slices": [{"reason": "grant_revoked"}]}

    def read_status(selected_custody, selected_grant, *, clock):
        assert selected_custody is custody and selected_grant == grant
        return report

    def open_custody(common):
        assert common == custody.common
        return custody

    monkeypatch.setattr(helper, "root_dir", lambda: custody.common)
    monkeypatch.setattr(helper, "common_git_dir", lambda root: custody.common)
    monkeypatch.setattr(helper, "integration_lifecycle_owner", lambda: SimpleNamespace(Custody=open_custody))
    monkeypatch.setattr(initiative_service, "read_status", read_status)
    monkeypatch.setattr(relay_cli, "_local_reader", lambda: view.Reader(service.client))
    args = helper.parser().parse_args(["initiative-auto", "status", grant, "--json"])
    helper.command_initiative_auto(args)

    output = capsys.readouterr()
    assert json.loads(output.out) == report
    cleanup = json.loads(output.err.removeprefix("remembered allows: "))
    if selection == "switched wave":
        assert service.deletes == [] and service.saved_reads == []
        assert cleanup["removed"] == [] and "error" in cleanup
    else:
        assert service.deletes == ["s1"]
        assert [row["id"] for row in cleanup["removed"]] == ["s1"]
    assert list(service.other_saved) == ["s2"]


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
