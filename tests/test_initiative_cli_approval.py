"""Digest-bound approval provenance is independent of native permissions."""
import hashlib
import importlib.machinery
import importlib.util
import io
import json

import pytest
import test_dbsctrctl as harness
from test_worktrunk_registration import fixture, git, task


class Operator(io.StringIO):
    def isatty(self):
        return True


@pytest.mark.parametrize(("option", "value"), [
    ("--initiative-slice", None),
    ("--initiative-manifest", "invalid-manifest"),
    ("--initiative-digest", "invalid-digest"),
    ("--initiative-slice", "invalid/slice"),
    ("--expected-plan-digest", None),
    ("--expected-plan-digest", "invalid-plan"),
    ("--expected-repository", None),
    ("--expected-repository", "invalid-repository"),
    ("--expected-launch-digest", None),
    ("--expected-launch-digest", "invalid-launch"),
])
def test_begin_names_missing_or_malformed_pin(initiative, option, value):
    _, target, path, argv, _, _ = initiative
    before = git(target, "show-ref")
    index = argv.index(option)
    modified = [*argv[:index], *([option, value] if value is not None else []), *argv[index + 2:]]
    result = harness.run(target, *modified, "--json", "--approval", "agent-confirmed", ok=False)
    assert option in result.stderr
    if value is not None:
        assert value not in result.stderr
    assert not result.stdout and not path.exists()
    assert git(target, "show-ref") == before


def test_initiative_begin_json_preserves_preflight_and_separates_notice(initiative):
    _, target, path, argv, prepared, _ = initiative
    preview = harness.run(target, *argv[:-2], "--preflight", "--json")
    assert json.loads(preview.stdout) == prepared
    assert not path.exists()
    result = harness.run(target, *argv, "--approval", "agent-confirmed", "--json")
    assert json.loads(result.stdout)["cycle_id"] == "cycle-1"
    assert "Approval: agent-confirmed" in result.stderr
    assert path.exists()


@pytest.fixture
def initiative(fixture, monkeypatch, capsys):
    manifest = fixture.write_initiative()
    git(fixture.repo, "add", str(manifest.relative_to(fixture.repo)))
    git(fixture.repo, "commit", "-m", "initiative")
    remote = fixture.repo.parent / "remote.git"
    git(fixture.repo, "init", "--bare", str(remote))
    git(fixture.repo, "remote", "add", "origin", "https://github.com/example/test.git")
    git(fixture.repo, "remote", "add", "upstream", str(remote))
    git(fixture.repo, "push", "upstream", "HEAD:refs/heads/base")
    target = task(fixture)
    git(target, "branch", "--set-upstream-to", "upstream/base")
    plan = fixture.plan_path()
    checked = json.loads(harness.run(target, "initiative-check", "--manifest",
                                   "docs/initiatives/test/MANIFEST.json", "--json").stdout)
    argv = ["begin", "--cycle-id", "cycle-1", "--context", "test", "--risk", "routine",
            "--delivery-intent", "local", "--base-branch", "protected", "--plan", str(plan),
            "--initiative-manifest", "docs/initiatives/test/MANIFEST.json", "--initiative-slice", "slice-a",
            "--initiative-digest", checked["manifest_digest"], "--expected-repository", "example/test",
            "--expected-plan-digest", hashlib.sha256(plan.read_bytes()).hexdigest()]
    loader = importlib.machinery.SourceFileLoader("initiative_cli_approval", str(harness.SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    core = importlib.util.module_from_spec(spec)
    loader.exec_module(core)
    monkeypatch.chdir(target)
    core.command_begin(core.parser().parse_args([*argv, "--preflight"]))
    prepared = json.loads(capsys.readouterr().out)
    assert not fixture.record_path().exists()
    argv += ["--expected-launch-digest", prepared["launch_digest"]]
    return core, target, fixture.record_path(), argv, prepared, plan


@pytest.mark.parametrize("inside_checkout", [False, True])
def test_record_evidence_requires_linux_before_cli_dispatch(
        initiative, monkeypatch, capsys, tmp_path, inside_checkout):
    core, target, path, argv, _, _ = initiative
    core.command_begin(core.parser().parse_args([*argv, "--approval", "agent-confirmed"]))
    capsys.readouterr()
    original = path.read_bytes()
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.chdir(target if inside_checkout else outside)

    def unexpected(*_args, **_kwargs):
        pytest.fail("unsupported evidence capture reached dispatch or telemetry")

    monkeypatch.setattr(core, "local_dispatch_selection", unexpected)
    monkeypatch.setattr(core, "command_record_evidence", unexpected)
    monkeypatch.setattr(core, "workflow_operation_finish", unexpected)
    with monkeypatch.context() as platform:
        platform.setattr(core.sys, "platform", "darwin")
        platform.setattr(core.sys, "argv", ["dbsctrctl", "record-evidence", "domain",
                                           "--authority", "fixture", "--", "true"])
        result = core.main()
    output = capsys.readouterr()
    assert result == 1
    assert not output.out
    assert output.err == "dbsctrctl: record-evidence requires Linux checkout isolation\n"
    assert path.read_bytes() == original


def test_initiative_check_still_validates_on_macos(initiative, monkeypatch, capsys):
    core, target, *_ = initiative
    manifest = target / "docs/initiatives/test/MANIFEST.json"
    with monkeypatch.context() as platform:
        platform.setattr(core.sys, "platform", "darwin")
        platform.setattr(core.sys, "argv", ["dbsctrctl", "initiative-check", "--manifest",
                                           str(manifest), "--json"])
        result = core.main()
    output = capsys.readouterr()
    assert result == 0
    assert json.loads(output.out)["state"] == "discovering"
    assert not output.err


def test_legacy_explicit_intent_keeps_launch_plan_and_digest(initiative, monkeypatch, capsys):
    core, _, path, argv, legacy, _ = initiative

    def unexpected_preference(_root):
        pytest.fail("Legacy explicit delivery consulted the new preference")

    monkeypatch.setattr(core, "initiative_delivery_preference", unexpected_preference, raising=False)
    core.command_begin(core.parser().parse_args([*argv[:-2], "--preflight"]))
    current = json.loads(capsys.readouterr().out)
    assert current == legacy
    assert set(current["plan"]) == {
        "artifacts", "base_branch", "base_head", "checkout", "context", "cycle_id",
        "delivery_digest", "delivery_intent", "plan_digest", "receipt", "repository",
        "risk", "source_commit",
    }
    assert current["plan"]["delivery_intent"] == "local"
    assert not path.exists()


def test_non_initiative_begin_requires_explicit_intent(initiative, monkeypatch):
    core, _, path, _, _, plan = initiative

    def unexpected_remote(*_args, **_kwargs):
        pytest.fail("Omitted non-Initiative intent reached GitHub credentials")

    monkeypatch.setattr(core, "github_environment", unexpected_remote)
    args = core.parser().parse_args([
        "begin", "--cycle-id", "cycle-1", "--context", "test", "--risk", "routine",
        "--base-branch", "protected", "--plan", str(plan),
    ])
    with pytest.raises(RuntimeError, match=r"--delivery-intent"):
        core.command_begin(args)
    assert not path.exists()


@pytest.mark.parametrize("input_kind", ["noninteractive", "wrong", "eof", "resume_missing"])
def test_unconfirmed_initiative_refuses_without_mutation(initiative, monkeypatch, input_kind):
    core, target, path, argv, prepared, _ = initiative
    before = git(target, "status", "--porcelain")
    line = f"BEGIN cycle-1 {prepared['launch_digest']}\n"
    stream = io.StringIO(line) if input_kind in {"noninteractive", "resume_missing"} else Operator(
        "WRONG\n" if input_kind == "wrong" else "")
    monkeypatch.setattr(core.sys, "stdin", stream)
    if input_kind == "resume_missing":
        argv = [*argv, "--resume-existing"]
    with pytest.raises(RuntimeError, match="confirmation|interactive"):
        core.command_begin(core.parser().parse_args(argv))
    assert not path.exists()
    assert git(target, "status", "--porcelain") == before


def test_confirmed_registration_records_truthful_provenance(initiative, monkeypatch):
    core, _, path, argv, prepared, _ = initiative
    monkeypatch.setattr(core.sys, "stdin", Operator(f"BEGIN cycle-1 {prepared['launch_digest']}\n"))
    core.command_begin(core.parser().parse_args(argv))
    record = json.loads(path.read_text())
    assert record["initiative_approval"]["method"] == "interactive_cli"
    assert record["initiative_approval"]["launch_digest"] == prepared["launch_digest"]
    assert record["execution"]["attribution"]["status"] == "unavailable"
    assert record["runtime"] == {"adapters": {}}


def test_agent_confirmed_registration_does_not_read_stdin_or_claim_identity(initiative, monkeypatch, capsys):
    core, target, path, argv, prepared, _ = initiative

    class NoInput(io.StringIO):
        def readline(self, *_):
            raise AssertionError("agent-confirmed must not consume terminal input")

    monkeypatch.setattr(core.sys, "stdin", NoInput())
    core.command_begin(core.parser().parse_args([*argv, "--approval", "agent-confirmed"]))
    record = core.read_cycle_record(target, path)
    assert record["initiative_approval"]["method"] == "agent_confirmed"
    assert record["initiative_approval"]["launch_digest"] == prepared["launch_digest"]
    assert record["execution"]["attribution"]["status"] == "unavailable"
    assert record["runtime"] == {"adapters": {}}
    before = path.read_bytes()
    core.command_begin(core.parser().parse_args([*argv, "--resume-existing"]))
    assert path.read_bytes() == before


@pytest.mark.parametrize("change", ["digest", "plan", "branch", "head", "target"])
def test_agent_approval_does_not_accept_stale_launch(initiative, fixture, monkeypatch, change):
    core, target, path, argv, _, plan = initiative
    monkeypatch.setattr(core.sys, "stdin", io.StringIO(""))
    if change == "digest":
        argv = [*argv[:-1], "0" * 64]
    elif change == "plan":
        plan.write_text(plan.read_text() + "\n")
    elif change == "branch":
        git(target, "switch", "-c", "changed-task")
        git(target, "branch", "--set-upstream-to", "upstream/base")
    elif change == "head":
        git(target, "commit", "--allow-empty", "-m", "intervening commit")
    else:
        git(fixture.repo, "commit", "--allow-empty", "-m", "target advance")
        git(fixture.repo, "push", "upstream", "HEAD:refs/heads/base")
    with pytest.raises(RuntimeError):
        core.command_begin(core.parser().parse_args([*argv, "--approval", "agent-confirmed"]))
    assert not path.exists()


def test_agent_approval_rechecks_target_after_initial_preflight(initiative, fixture, monkeypatch):
    core, target, path, argv, _, _ = initiative
    initial_now = core.now

    def advance_target():
        git(fixture.repo, "commit", "--allow-empty", "-m", "advance after initial validation")
        git(fixture.repo, "push", "upstream", "HEAD:refs/heads/base")
        return initial_now()

    monkeypatch.setattr(core, "now", advance_target)
    with pytest.raises(RuntimeError, match="changed"):
        core.command_begin(core.parser().parse_args([*argv, "--approval", "agent-confirmed"]))
    assert not path.exists()


@pytest.mark.parametrize(("pin", "message"), [
    ([], "begin requires --expected-launch-digest"),
    (["--expected-launch-digest", "0" * 64], "launch plan changed"),
])
def test_agent_approval_requires_exact_digest(initiative, pin, message):
    core, _, path, argv, _, _ = initiative
    with pytest.raises(RuntimeError, match=message):
        core.command_begin(core.parser().parse_args([*argv[:-2], *pin, "--approval", "agent-confirmed"]))
    assert not path.exists()


def test_agent_approval_is_not_an_ordinary_registration_option(initiative):
    core, _, path, argv, _, _ = initiative
    args = core.parser().parse_args([*argv, "--approval", "agent-confirmed"])
    args.initiative_manifest = args.initiative_slice = args.initiative_digest = None
    with pytest.raises(RuntimeError, match="requires Initiative"):
        core.command_begin(args)
    assert not path.exists()


def test_changed_plan_during_confirmation_refuses(initiative, monkeypatch):
    core, _, path, argv, prepared, plan = initiative

    class Changed(Operator):
        def readline(self, *_):
            plan.write_text(plan.read_text() + "\n")
            return f"BEGIN cycle-1 {prepared['launch_digest']}\n"

    monkeypatch.setattr(core.sys, "stdin", Changed())
    with pytest.raises(RuntimeError, match="changed"):
        core.command_begin(core.parser().parse_args(argv))
    assert not path.exists()


@pytest.mark.parametrize("change", ["branch", "head", "target", "tracking"])
def test_changed_git_state_during_confirmation_refuses(initiative, fixture, monkeypatch, change):
    core, target, path, argv, prepared, _ = initiative

    class Changed(Operator):
        def readline(self, *_):
            if change == "branch":
                git(target, "switch", "-c", "other-task")
                git(target, "branch", "--set-upstream-to", "upstream/base")
            elif change == "head":
                git(target, "commit", "--allow-empty", "-m", "intervening commit")
            elif change == "tracking":
                git(target, "branch", "--unset-upstream")
            else:
                git(fixture.repo, "commit", "--allow-empty", "-m", "target advance")
                git(fixture.repo, "push", "upstream", "HEAD:refs/heads/base")
            return f"BEGIN cycle-1 {prepared['launch_digest']}\n"

    monkeypatch.setattr(core.sys, "stdin", Changed())
    with pytest.raises(RuntimeError, match="changed"):
        core.command_begin(core.parser().parse_args(argv))
    assert not path.exists()
    if change == "tracking":
        assert core.configured_upstream(target) == (None, None)


def test_stale_digest_is_rejected_before_prompt(initiative, monkeypatch):
    core, _, path, argv, _, _ = initiative

    class Unreadable(Operator):
        def readline(self, *_):
            raise AssertionError("stale plan must not request confirmation")

    monkeypatch.setattr(core.sys, "stdin", Unreadable())
    with pytest.raises(RuntimeError, match="changed"):
        core.command_begin(core.parser().parse_args([*argv[:-1], "0" * 64]))
    assert not path.exists()


def test_concurrent_registration_is_blocked_while_operator_confirms(initiative, monkeypatch):
    core, target, path, argv, prepared, plan = initiative

    class Contended(Operator):
        def readline(self, *_):
            result = harness.run(target, "start", "--cycle-id", "other-cycle", "--context", "test",
                                 "--risk", "routine", "--delivery-intent", "local", "--plan", str(plan), ok=False)
            assert "busy" in result.stderr
            return f"BEGIN cycle-1 {prepared['launch_digest']}\n"

    monkeypatch.setattr(core.sys, "stdin", Contended())
    core.command_begin(core.parser().parse_args(argv))
    assert path.exists()
    assert not path.with_name("other-cycle.json").exists()


def test_exact_existing_cycle_resumes_without_rewriting_approval(initiative, monkeypatch, capsys):
    core, _, path, argv, prepared, _ = initiative
    monkeypatch.setattr(core.sys, "stdin", Operator(f"BEGIN cycle-1 {prepared['launch_digest']}\n"))
    core.command_begin(core.parser().parse_args(argv))
    capsys.readouterr()
    before = path.read_bytes()
    monkeypatch.setattr(core.sys, "stdin", io.StringIO(""))
    core.command_begin(core.parser().parse_args([*argv, "--resume-existing"]))
    assert json.loads(capsys.readouterr().out)["resumed"] is True
    assert path.read_bytes() == before


@pytest.mark.parametrize("field,value", [("schema_version", True), ("method", "caller_assertion"),
                                         ("launch_digest", "bad"), ("confirmed_at", "2026-10-02")])
def test_malformed_approval_provenance_refuses(initiative, monkeypatch, field, value):
    core, target, path, argv, prepared, _ = initiative
    monkeypatch.setattr(core.sys, "stdin", Operator(f"BEGIN cycle-1 {prepared['launch_digest']}\n"))
    core.command_begin(core.parser().parse_args(argv))
    record = json.loads(path.read_text())
    record["initiative_approval"][field] = value
    path.write_text(json.dumps(record))
    with pytest.raises(RuntimeError, match="Initiative confirmation"):
        core.read_cycle_record(target, path)
