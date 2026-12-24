"""Explicit enrollment and one-shot checkpoint drain integration."""

import hashlib
import json
from pathlib import Path

import pytest

from test_continuous_validation import ADAPTER, configured, git, private_json, request, worktree
from continuous_validation import runner


def arguments(path, value):
    return ["enroll", "--enable-shadow", "--worktree", value["worktree"],
            "--adapter", value["adapter"], "--session-id", value["session_id"],
            "--cycle-id", value["cycle_id"], "--base", value["base"],
            "--state-dir", value["state_dir"], "--enrollment", str(path)]


def test_ordinary_enrollment_does_not_register_checkpoint_binding(configured, monkeypatch):
    from continuous_validation import checkpoints
    path, value = configured
    monkeypatch.setattr(checkpoints, "register", lambda *args: pytest.fail("checkpoint activation was not requested"))
    assert runner.main(arguments(path, value)) == 0
    assert runner.load_enrollment(path)["checkpoints_enabled"] is False


def test_explicit_enrollment_registers_exact_binding_and_client(configured, monkeypatch):
    from continuous_validation import checkpoints
    path, value = configured
    calls = []
    monkeypatch.setattr(checkpoints, "register", lambda *args: calls.append(args))
    assert runner.main([*arguments(path, value), "--checkpoints"]) == 0
    assert calls[0][0] == path
    assert calls[0][1]["checkpoints_enabled"] is True
    assert calls[0][1]["client"] == "codex"


def test_opencode_target_has_own_format_and_transport(configured, tmp_path):
    path, value = configured
    value = {**value, "session_id": "ses_fixture001"}
    qualification = private_json(tmp_path / "qualification.json", {
        "schema_version": 1, "transport": "opencode-prompt", "client_version": "2.1.2",
        "active_delivery": True, "idle_wake": True})
    assert runner.main([*arguments(path, value), "--client", "opencode",
                        "--feedback-qualification", str(qualification)]) == 0
    enabled = runner.load_enrollment(path)
    assert enabled["client"] == "opencode"
    assert enabled["feedback_enabled"] is True
    with pytest.raises(runner.ValidationError, match="invalid_session"):
        runner.validate_enrollment({**enabled, "client": "codex"})
    with pytest.raises(runner.ValidationError, match="invalid_feedback_qualification"):
        runner.validate_enrollment({**enabled, "feedback_qualification": {
            "transport": "codex-queue", "client_version": "0.164.0", "qualified": True}})


def test_one_shot_worker_is_disabled_without_checkpoint_opt_in(configured, monkeypatch, capsys):
    from continuous_validation import checkpoints
    path, value = configured
    monkeypatch.setattr(checkpoints, "drain_one", lambda *args: pytest.fail("no checkpoint opt-in"))
    assert runner.main(["worker", "--enrollment", str(path), "--once"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "disabled"


def test_one_shot_worker_uses_same_request_owner(configured, monkeypatch, capsys):
    from continuous_validation import checkpoints
    path, value = configured
    private_json(path, {**value, "checkpoints_enabled": True})
    calls = []
    def drain(enrollment, request_owner):
        calls.append((enrollment, request_owner))
        return {"schema_version": 1, "status": "pending", "checkpoint_event": "fixture-event"}
    monkeypatch.setattr(checkpoints, "drain_one", drain)
    assert runner.main(["worker", "--enrollment", str(path), "--once"]) == 2
    assert calls == [(path, runner.run_request)]
    assert json.loads(capsys.readouterr().out)["checkpoint_event"] == "fixture-event"


def test_watcher_drains_checkpoint_before_edit_request(configured, monkeypatch):
    from continuous_validation import checkpoints
    path, value = configured
    private_json(path, {**value, "checkpoints_enabled": True})
    monkeypatch.setattr(checkpoints, "drain_one", lambda *args: {"status": "passed", "checkpoint_event": "first"})
    monkeypatch.setattr(runner, "run_request", lambda *args: pytest.fail("checkpoint must take precedence"))
    assert runner.watch(path, once=True)["checkpoint_event"] == "first"


def test_watcher_requests_the_affected_set_when_a_local_commit_moves_head(configured, monkeypatch):
    path, value = configured
    calls = []
    original_git = runner.git
    heads = iter([b"a" * 40, b"b" * 40])

    def moved_head(root, *arguments, **kwargs):
        if arguments == ("rev-parse", "HEAD"):
            return next(heads)
        return original_git(root, *arguments, **kwargs)

    monkeypatch.setattr(runner, "git", moved_head)
    monkeypatch.setattr(runner, "run_request", lambda payload, **kwargs: calls.append(payload) or {"status": "passed"})
    assert runner.watch(path, once=True) == {"status": "passed"}
    assert len(calls) == 1
    assert calls[0]["trigger"] == "commit" and calls[0]["enrollment"] == str(path)
    assert calls[0]["request_id"] == "commit-" + runner.digest({
        "base": value["base"], "head": "b" * 40, "repository": value["repository_id"]})


@pytest.mark.parametrize("move", ["base", "head"])
def test_commit_snapshot_watcher_binds_observed_pair_before_dispatch(configured, monkeypatch, move):
    path, value = configured
    private_json(path, {**value, "base": "main", "debounce_seconds": 0})
    root = Path(value["worktree"])
    original = runner.run_request
    expected = {}

    def advance(_, binding=None):
        if not expected:
            if move == "base":
                git(root, "update-ref", "refs/heads/main", "HEAD")
            else:
                git(root, "commit", "--allow-empty", "-m", "observed")
            expected.update(head=git(root, "rev-parse", "HEAD"), base=git(root, "rev-parse", "main"))
        return True

    def dispatch(payload, **kwargs):
        assert payload["trigger"] == "commit"
        assert payload["request_id"] == "commit-" + runner.digest({**expected, "repository": value["repository_id"]})
        (root / "source.py").write_text("# fail: later commit\n")
        git(root, "commit", "-am", "after observation")
        git(root, "update-ref", "refs/heads/main", "HEAD")
        return original(payload, **kwargs)

    monkeypatch.setattr(runner, "cycle_open", advance)
    monkeypatch.setattr(runner, "run_request", dispatch)
    result = runner.watch(path, once=True)
    assert result["status"] == "passed"
    assert {k: result["receipt_context"][k] for k in expected} == expected


def test_commit_snapshot_watcher_keeps_movement_during_checkpoint_drain(configured, monkeypatch, capsys):
    from types import SimpleNamespace

    from continuous_validation import checkpoints
    path, value = configured
    private_json(path, {**value, "checkpoints_enabled": True, "debounce_seconds": 0})
    calls = []

    def drain(*args):
        if not calls:
            git(value["worktree"], "commit", "--allow-empty", "-m", "during checkpoint")
            return {"status": "passed", "checkpoint_event": "first"}

    monkeypatch.setattr(checkpoints, "drain_one", drain)
    monkeypatch.setattr(runner, "run_request",
                        lambda payload, **kw: calls.append(payload["trigger"]) or {"status": "passed"})
    monkeypatch.setattr(runner, "cycle_open", lambda _, binding=None: not calls)
    # Only the watch loop must dispatch immediately. Git's subprocess wait may sleep.
    monkeypatch.setattr(runner, "time", SimpleNamespace(
        monotonic=runner.time.monotonic, sleep=lambda _: pytest.fail("commit dispatch was deferred")))
    assert runner.watch(path) == {"schema_version": 1, "status": "stopped"}
    assert calls == ["commit"]
    assert json.loads(capsys.readouterr().out.splitlines()[0])["checkpoint_event"] == "first"


@pytest.mark.parametrize("change", ["missing_receipt", "malformed_receipt", "wrong_manifest"])
def test_native_cache_cannot_bypass_new_identity_contract(configured, change):
    path, value = configured
    source = ADAPTER.replace("'cacheable':False,'configuration':{}",
        "'cacheable':True,'configuration':{'hermetic':True,'test_identity':'not_applicable'}")
    source = source.replace("'test_ids':['fixture::case']", "'test_ids':[]")
    source = source.replace("'runtime':{'python':platform.python_version()}",
        "'runtime':{'python':platform.python_version(),'test_identity':{'schema_version':1,'kind':'not_applicable'}}")
    adapter = Path(value["worktree"]) / value["adapter"]
    adapter.write_text(source)
    private_json(path, {**value, "adapter_digest": hashlib.sha256(source.encode()).hexdigest()})
    first = runner.run_request(request(path))["observations"][0]
    assert first["status"] == "passed"
    cache = Path(value["state_dir"]) / "cache" / (first["cache_key"] + ".json")
    cached = runner.read_private(cache)
    if change == "missing_receipt":
        cached["runtime"].pop("test_identity")
    elif change == "malformed_receipt":
        cached["runtime"]["test_identity"]["schema_version"] = True
    else:
        cached["manifest_digest"] = "0" * 64
    private_json(cache, cached)
    second = runner.run_request(request(path))["observations"][0]
    assert second["status"] == "unavailable"
    assert second["cache_reused"] is False
