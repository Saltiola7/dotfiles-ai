"""Published-feature follow-up through real Git and synthetic native transport.

Fixture consent and GitHub observations do not authenticate a production actor.
"""
import copy
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_dbsctrctl as fixtures
from test_initiative_local_launch import launch


@pytest.fixture
def followup(launch, monkeypatch):
    core, fixture, args = launch
    root = fixture.native_task
    branch = core.branch(root)
    original = core.git(root, "rev-parse", "HEAD").stdout.strip()
    (root / "tracked.txt").write_text("Published feature.\n")
    core.git(root, "commit", "-am", "Published feature")
    core.git(root, "push", "-u", "origin", branch)
    published = core.git(root, "rev-parse", "HEAD").stdout.strip()
    published_head = {"ref": branch, "sha": published, "repo": {"full_name": "example/test"}}
    pull = {
        "number": 17, "state": "open", "draft": False,
        "html_url": "https://github.com/example/test/pull/17",
        "head": published_head,
        # Deliberately stale: current native default must be observed separately.
        "base": {"ref": "main", "sha": "0" * 40, "repo": {"full_name": "example/test"}},
    }
    remote = core.git(root, "remote", "get-url", "origin").stdout.strip()

    def remote_head(_root, url, ref, _env):
        return core.git(root, "ls-remote", "--heads", url, ref).stdout.split()

    def native(_root, _env, endpoint):
        if endpoint == "user":
            return {"login": "example"}
        if endpoint == "repos/example/test/pulls/17":
            return copy.deepcopy(pull)
        if endpoint == "repos/example/test/git/ref/heads/main":
            sha = remote_head(root, remote, "refs/heads/main", {})[0]
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": sha}}
        raise AssertionError("Unexpected native read: " + endpoint)

    def push(_root, url, selected, _env, head, before_issue):
        assert selected == branch
        # As the production function does: the one hook is called immediately before the push.
        assert callable(before_issue)
        before_issue()
        core.git(root, "push", url, f"{head}:refs/heads/{selected}")
        published_head["sha"] = head

    monkeypatch.setattr(core, "github_remote_head", remote_head)
    monkeypatch.setattr(core, "external_github", native)
    monkeypatch.setattr(core, "push_github_branch", push)
    args.follow_up_pr = 17
    return SimpleNamespace(core=core, fixture=fixture, args=args, root=root,
                           pull=pull, original=original, published=published)


def register(case, capsys):
    case.args.preflight = True
    case.core.command_begin(case.args)
    preview = json.loads(capsys.readouterr().out)
    case.args.expected_launch_digest = preview["launch_digest"]
    case.args.preflight = False
    case.args.approval = "agent-confirmed"
    case.core.command_begin(case.args)
    capsys.readouterr()
    return case.core.load(case.root)


def test_followup_cannot_omit_enrolled_tree_proof(followup, monkeypatch, capsys):
    from test_draft_merge_completion import configure_tree_proof

    core = followup.core
    path = Path(followup.args.plan)
    original = path.read_bytes()
    configure_tree_proof(core, followup.root, path, monkeypatch, repository="example/test")
    selected = path.read_bytes()
    path.write_bytes(original)
    followup.args.preflight = True
    with pytest.raises(RuntimeError, match="tree proof"):
        core.command_begin(followup.args)
    assert not core.resolved_active_path(followup.root).exists()
    path.write_bytes(selected)
    followup.args.expected_plan_digest = hashlib.sha256(selected).hexdigest()
    core.command_begin(followup.args)
    launch = json.loads(capsys.readouterr().out)
    assert launch["plan"]["tree_proof"]["plan_digest"] == followup.args.expected_plan_digest
    policy = core.TREE_PROOF_POLICY
    policy.write_bytes(policy.read_bytes().replace(b'"fixture"', b'"changed"'))
    followup.args.preflight = False
    followup.args.expected_launch_digest = launch["launch_digest"]
    followup.args.approval = "agent-confirmed"
    with pytest.raises(RuntimeError, match="launch plan changed"):
        core.command_begin(followup.args)
    assert not core.resolved_active_path(followup.root).exists()


def advance_default(case, content="Accepted default.\n"):
    core, source = case.core, case.fixture.repo
    current = core.branch(source)
    core.git(source, "switch", "main")
    (source / "accepted.txt").write_text(content)
    core.git(source, "add", "accepted.txt")
    core.git(source, "commit", "-m", "Accepted default")
    core.git(source, "push", "origin", "main")
    core.git(source, "switch", current)
    return core.git(source, "rev-parse", "main").stdout.strip()


def qualify(case, selectors, gates=fixtures.GATES):
    """Disposable synthetic gate executions, never production qualification."""
    for gate in gates:
        if gate == "release":
            continue
        argv = ["record-evidence", gate, "--authority", "fixture-follow-up"]
        for path in selectors:
            argv += ["--path", path]
        fixtures.run(case.root, *argv, "--", sys.executable, "-c", "print('passed')")


def commit_and_close(case, selectors, gates=fixtures.GATES):
    case.core.git(case.root, "add", "--", *selectors)
    qualify(case, selectors, gates)
    fixtures.run(case.root, "gate-commit", "--message", "Reviewed follow-up",
                 "--gates", *[gate for gate in gates if gate != "release"],
                 "--paths", *selectors)
    for name in ("README", "BACKLOG"):
        fixtures.run(case.root, "review-artifact", name, "--result", "unchanged", "--reason", "Verified")
    fixtures.run(case.root, "review-artifact", "CHANGELOG", "--result", "changed",
                 "--reason", "Recorded", "--path", "docs/specs/test/CHANGELOG.md")


@pytest.mark.parametrize("tracking", ["missing", "wrong"])
def test_followup_preflight_diagnoses_feature_upstream(followup, capsys, monkeypatch, tracking):
    case = followup
    core, root = case.core, case.root
    feature = core.branch(root)
    if tracking == "missing":
        core.git(root, "branch", "--unset-upstream")
        expected = f"missing published feature upstream; expected a verified remote's {feature} branch"
    else:
        core.git(root, "branch", "--set-upstream-to=origin/main")
        expected = f"wrong published feature upstream; expected origin/{feature}"
    before = core.git(root, "config", "--local", "--list").stdout
    monkeypatch.setattr(core, "fetch_github_branch", lambda *_: pytest.fail("invalid checkout reached fetch"))
    case.args.preflight = True
    with pytest.raises(RuntimeError) as error:
        core.command_begin(case.args)
    assert expected in str(error.value)
    assert capsys.readouterr() == ("", "")
    assert core.git(root, "config", "--local", "--list").stdout == before
    assert core.git(root, "rev-parse", "HEAD").stdout.strip() == case.published
    assert not (root / case.args.initiative_manifest).exists()


def test_followup_selector_is_only_on_begin(followup):
    core, fixture = followup.core, followup.fixture
    parsed = core.parser().parse_args([*fixture.launch_argv, "--follow-up-pr", "17"])
    assert parsed.follow_up_pr == 17
    with pytest.raises(SystemExit):
        core.parser().parse_args(["start", "--follow-up-pr", "17"])


@pytest.mark.parametrize("draft", [False, True])
def test_followup_import_preserves_published_prefix_and_existing_pr(followup, capsys, draft):
    case = followup
    case.pull["draft"] = draft
    path, record = register(case, capsys)
    binding = record["delivery"]["follow_up"]
    assert binding == {"schema_version": 1, "number": 17, "published_head": case.published,
                       "observed_base": case.original}
    imported = record["discovery_import"]
    assert imported["base_head"] == case.published
    assert record["git"]["head"] == imported["commit"]
    assert record["commits"] == []
    assert record["delivery"]["published_feature_head"] == case.published
    assert case.pull["head"]["sha"] == case.published
    assert all(g["result"] == "pending" for g in record["gates"].values()
               if g["applicability"] == "required")
    case.core.verify_discovery_import(case.root, record)
    assert case.core.read_cycle_record(case.root, path, historical=True) == record


@pytest.mark.parametrize("diverged", [False, True])
def test_followup_completes_with_contained_or_reconciled_default(followup, capsys, diverged):
    case = followup
    expected_base = advance_default(case) if diverged else case.original
    _, record = register(case, capsys)
    case.core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == ("prepared" if diverged else "integrated")
    changelog = "docs/specs/test/CHANGELOG.md"
    (case.root / changelog).write_text("Qualified follow-up.\n")
    commit_and_close(case, [changelog])
    path, record = case.core.load(case.root)
    capsys.readouterr()
    case.core.finish_push(case.root, path, record)
    output = capsys.readouterr()
    assert output.out.startswith("draft_pr ") and "complete-external" not in output.out
    line = next(line.strip() for line in output.err.splitlines()
                if line.strip().startswith("dbsctrctl complete-external "))
    args = case.core.parser().parse_args(
        line.replace("MERGED_PR_HEAD", "a" * 40).replace("MERGE_COMMIT", "b" * 40).split()[1:])
    assert args.cycle_id == record["cycle_id"] and args.pr_number == 17
    assert args.preview and args.post_delivery
    assert record["state"] == "completed"
    assert record["delivery"]["pull_request"]["number"] == 17
    assert record["delivery"]["pull_request"]["draft"] is False
    assert case.core.git(case.root, "rev-parse", "origin/main").stdout.strip() == expected_base
    assert case.pull["head"]["sha"] == case.core.git(case.root, "rev-parse", "HEAD").stdout.strip()
    assert len(record["commits"]) == 1


def test_ordinary_registration_still_refuses_published_feature(followup):
    case = followup
    case.args.follow_up_pr = None
    case.args.preflight = True
    with pytest.raises(RuntimeError, match="wrong comparison base upstream; expected origin/main"):
        case.core.command_begin(case.args)
    assert not case.core.resolved_active_path(case.root).exists()


@pytest.mark.parametrize("change", ["closed", "fork", "target", "head", "number", "draft_type"])
def test_followup_refuses_native_identity_drift_before_registration(followup, change):
    case = followup
    if change == "closed":
        case.pull["state"] = "closed"
    elif change == "fork":
        case.pull["head"]["repo"]["full_name"] = "other/test"
    elif change == "target":
        case.pull["base"]["ref"] = "other"
    elif change == "head":
        case.pull["head"]["sha"] = case.original
    elif change == "number":
        case.pull["number"] = 18
    else:
        case.pull["draft"] = "false"
    before = case.core.git(case.root, "rev-parse", "HEAD").stdout
    case.args.preflight = True
    with pytest.raises(RuntimeError, match="follow-up"):
        case.core.command_begin(case.args)
    assert case.core.git(case.root, "rev-parse", "HEAD").stdout == before
    assert not case.core.resolved_active_path(case.root).exists()


def test_followup_rejects_default_advance_after_approval(followup, capsys):
    case = followup
    case.args.preflight = True
    case.core.command_begin(case.args)
    case.args.expected_launch_digest = json.loads(capsys.readouterr().out)["launch_digest"]
    advance_default(case)
    case.args.preflight = False
    case.args.approval = "agent-confirmed"
    with pytest.raises(RuntimeError, match="launch plan changed"):
        case.core.command_begin(case.args)
    assert not case.core.resolved_active_path(case.root).exists()


def test_followup_binding_rejects_tampered_published_prefix(followup, capsys):
    case = followup
    path, record = register(case, capsys)
    record["delivery"]["follow_up"]["published_head"] = case.original
    path.write_text(json.dumps(record))
    with pytest.raises(RuntimeError, match="follow-up"):
        case.core.read_cycle_record(case.root, path, historical=True)


def test_followup_empty_prefix_requires_exact_registered_head(followup, capsys):
    case = followup
    advance_default(case)
    _, record = register(case, capsys)
    branch = case.core.branch(case.root)
    # Only synthetic fixture refs: CAS a detached, known branch to model drift.
    case.core.git(case.root, "switch", "--detach", case.original)
    case.core.git(case.root, "update-ref", f"refs/heads/{branch}", case.original, record["git"]["head"])
    case.core.git(case.root, "switch", branch)
    assert not case.core.git(case.root, "status", "--porcelain").stdout
    with pytest.raises(RuntimeError, match="follow-up.*baseline"):
        case.core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    assert case.core.git(case.root, "rev-parse", "HEAD").stdout.strip() == case.original
    assert case.core.git(case.root, "rev-parse", "--verify", "-q", "MERGE_HEAD", check=False).returncode


@pytest.mark.parametrize("change", ["closed", "retargeted", "actor"])
def test_followup_rechecks_native_identity_after_import(followup, capsys, monkeypatch, change):
    case = followup
    original_git = case.core.git
    original_native = case.core.external_github
    imported = []

    def native(root, env, endpoint):
        if change == "actor" and imported and endpoint == "user":
            return {"login": "other-user"}
        return original_native(root, env, endpoint)

    def git(root, *args, **kwargs):
        result = original_git(root, *args, **kwargs)
        if args == ("commit", "-m", "docs(discovery): import approved slice authority"):
            imported.append(True)
            if change == "closed":
                case.pull["state"] = "closed"
            elif change == "retargeted":
                case.pull["base"]["ref"] = "other"
        return result

    monkeypatch.setattr(case.core, "git", git)
    monkeypatch.setattr(case.core, "external_github", native)
    with pytest.raises(RuntimeError, match="follow-up"):
        register(case, capsys)
    assert imported == [True]
    assert not case.core.resolved_active_path(case.root).exists()
    assert not (case.core.cycle_dir(case.root) / "cycles" / "local-1.json").exists()


def test_followup_without_import_uses_exact_published_baseline(followup, capsys):
    case = followup
    authority = case.core.git(case.fixture.repo, "rev-parse", "HEAD").stdout.strip()
    case.core.git(case.root, "merge", "--no-ff", authority, "-m", "Published authority")
    case.core.git(case.root, "push", "origin", case.core.branch(case.root))
    case.published = case.core.git(case.root, "rev-parse", "HEAD").stdout.strip()
    case.pull["head"]["sha"] = case.published
    _, record = register(case, capsys)
    assert "discovery_import" not in record
    assert record["git"]["head"] == record["delivery"]["published_feature_head"] == case.published
    assert record["commits"] == []


@pytest.mark.parametrize("number", [0, -1, True, 2**53])
def test_followup_rejects_invalid_selector_without_native_access(followup, monkeypatch, number):
    case = followup
    case.args.follow_up_pr = number
    case.args.preflight = True

    def forbidden(*_args):
        raise AssertionError("Invalid selector reached native access")

    monkeypatch.setattr(case.core, "external_github", forbidden)
    with pytest.raises(RuntimeError, match="follow-up"):
        case.core.command_begin(case.args)
    assert not case.core.resolved_active_path(case.root).exists()


@pytest.mark.parametrize("dropped", [["--initiative-manifest"], ["--initiative-slice"], ["--initiative-digest"],
                                     ["--initiative-manifest", "--initiative-slice", "--initiative-digest"]])
def test_followup_keeps_the_initiative_only_refusal_for_partial_initiative_arguments(
        followup, monkeypatch, dropped):
    """Only a cycle free of every Initiative argument may use the plain follow-up form."""
    case = followup
    argv = case.fixture.launch_argv + ["--follow-up-pr", "17", "--preflight"]
    removed = set()
    for option in dropped:
        removed.update({argv.index(option), argv.index(option) + 1})
    argv = [item for index, item in enumerate(argv) if index not in removed]

    def forbidden(*_args):
        raise AssertionError("Refused mix reached native access")

    monkeypatch.setattr(case.core, "external_github", forbidden)
    with pytest.raises(RuntimeError, match="Initiative begin requires " + ", ".join(dropped)):
        case.core.command_begin(case.core.parser().parse_args(argv))
    assert not case.core.resolved_active_path(case.root).exists()


def test_followup_rejects_unknown_ahead_commit(followup):
    case = followup
    (case.root / "tracked.txt").write_text("Unpublished change.\n")
    case.core.git(case.root, "commit", "-am", "Unknown ahead")
    before = case.core.git(case.root, "rev-parse", "HEAD").stdout
    case.args.preflight = True
    with pytest.raises(RuntimeError, match="approved base"):
        case.core.command_begin(case.args)
    assert case.core.git(case.root, "rev-parse", "HEAD").stdout == before
    assert not case.core.resolved_active_path(case.root).exists()


def test_followup_refuses_unavailable_native_evidence(followup, monkeypatch):
    case = followup
    case.args.preflight = True

    def unavailable(*_args):
        raise RuntimeError("Synthetic native evidence unavailable")

    monkeypatch.setattr(case.core, "external_github", unavailable)
    with pytest.raises(RuntimeError, match="unavailable"):
        case.core.command_begin(case.args)
    assert not case.core.resolved_active_path(case.root).exists()


def test_followup_late_default_advance_blocks_push(followup, capsys):
    case = followup
    register(case, capsys)
    path = "docs/specs/test/CHANGELOG.md"
    (case.root / path).write_text("Follow-up qualified before default advance.\n")
    commit_and_close(case, [path])
    advance_default(case)
    record_path, record = case.core.load(case.root)
    with pytest.raises(RuntimeError, match="protected base advanced without reconciliation"):
        case.core.finish_push(case.root, record_path, record)
    assert case.pull["head"]["sha"] == case.published


def test_followup_closed_pr_blocks_push_without_replacement(followup, capsys, monkeypatch):
    case = followup
    register(case, capsys)
    path = "docs/specs/test/CHANGELOG.md"
    (case.root / path).write_text("Follow-up qualified before PR closure.\n")
    commit_and_close(case, [path])
    case.pull["state"] = "closed"

    def forbidden(*_args):
        raise AssertionError("Closed selected PR triggered PR discovery or creation")

    monkeypatch.setattr(case.core, "github_json", forbidden)
    record_path, record = case.core.load(case.root)
    with pytest.raises(RuntimeError, match="follow-up"):
        case.core.finish_push(case.root, record_path, record)
    assert case.pull["head"]["sha"] == case.published


def test_followup_uncertain_push_retry_observes_existing_tip_without_repush(followup, capsys, monkeypatch):
    case = followup
    register(case, capsys)
    changelog = "docs/specs/test/CHANGELOG.md"
    (case.root / changelog).write_text("Retryable follow-up.\n")
    commit_and_close(case, [changelog])
    actual_push = case.core.push_github_branch
    pushes = []

    def interrupted(*args):
        actual_push(*args)
        pushes.append(True)
        if len(pushes) == 1:
            raise RuntimeError("Synthetic interruption after successful remote push")

    monkeypatch.setattr(case.core, "push_github_branch", interrupted)
    record_path, record = case.core.load(case.root)
    with pytest.raises(RuntimeError, match="Synthetic interruption"):
        case.core.finish_push(case.root, record_path, record)
    head = case.core.git(case.root, "rev-parse", "HEAD").stdout
    _, record = case.core.load(case.root)
    assert record["state"] == "finalizing"
    case.core.finish_push(case.root, record_path, record)
    assert record["state"] == "completed"
    assert record["delivery"]["pull_request"]["number"] == 17
    assert case.core.git(case.root, "rev-parse", "HEAD").stdout == head
    assert pushes == [True]


@pytest.fixture
def published_runtime(followup, capsys, tmp_path, monkeypatch, request):
    case = followup
    case.pull["draft"] = getattr(request, "param", False)
    core, root = case.core, case.root
    installed = tmp_path / "installed-writer"
    installed.write_bytes((root / "tracked.txt").read_bytes())
    validators = {
        "deploy": "from pathlib import Path; import sys; "
                  "assert Path(sys.argv[1]).read_bytes() == Path('tracked.txt').read_bytes()",
        "operate": "import errno, os, socket\nassert 'DBSCTR_EVIDENCE_OUTPUT' not in os.environ\n"
                   "try: socket.socket(socket.AF_UNIX)\nexcept OSError as e: assert e.errno == errno.EPERM\n"
                   "else: raise AssertionError('unexpected socket access')",
    }
    programs = {gate: [sys.executable, "-I", "-c", code] for gate, code in validators.items()}
    programs["deploy"].append(str(installed))
    runtime = {"systemd_user_service": "fixture.service", "max_age_seconds": 300, "probe_timeout_seconds": 5}
    declarations = {
        gate: {"authority": "fixture-" + gate, "argv": program, "runtime": runtime,
               "inputs": ["tracked.txt"] if gate == "deploy" else ["accepted.txt"],
               "toolchain_paths": [], "environment": ["FIXTURE_MODE"], "scope_complete": True}
        for gate, program in programs.items()
    }
    plan = Path(case.args.plan)
    contents = json.loads(plan.read_bytes())
    contents["evidence_policy"] = {"schema_version": 1, "requirements": {
        "INT-001": {"revision": "1", "depends_on": [], "gates": list(declarations)}}, "gates": declarations}
    plan.write_text(json.dumps(contents))
    case.args.expected_plan_digest = hashlib.sha256(plan.read_bytes()).hexdigest()
    case.base = advance_default(case)
    register(case, capsys)
    core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    changelog = "docs/specs/test/CHANGELOG.md"
    (root / changelog).write_text("Verify published runtime recovery.\n")
    commit_and_close(case, [changelog], fixtures.GATES[:7])
    case.head = core.git(root, "rev-parse", "HEAD").stdout.strip()
    assert core.git(root, "rev-parse", "HEAD^2").stdout.strip() == case.base
    case.activation = "a" * 32
    case.observations = []

    def systemctl(command, *, cwd, env, timeout):
        assert command[-2:] == ["--", "fixture.service"] and 0 < timeout <= 5
        case.observations.append(case.activation)
        return subprocess.CompletedProcess(command, 0,
            f"Id=fixture.service\nLoadState=loaded\nActiveState=active\nInvocationID={case.activation}\n", "")

    monkeypatch.setattr(core, "_forgejo_run", systemctl)
    for gate, program in programs.items():
        args = core.parser().parse_args(["record-evidence", gate, "--authority", "fixture-" + gate, "--", *program])
        core.command_record_evidence(args)
    qualify(case, [], ["maintain_retire"])
    push = core.push_github_branch

    def delayed_readback(*args):
        push(*args)
        case.pull["head"]["sha"] = case.published

    monkeypatch.setattr(core, "push_github_branch", delayed_readback)
    with pytest.raises(RuntimeError, match="follow-up published head changed"):
        core.command_final_push(core.parser().parse_args(["final-push"]))
    case.path, case.before = core.load(root)
    assert case.before["state"] == "finalizing" and len(case.observations) == 6
    case.original_bytes = case.path.read_bytes()
    case.pull["head"]["sha"] = case.head
    clock = core.datetime

    class Later(clock):
        @classmethod
        def now(cls, tz=None):
            return clock.now(tz) + timedelta(minutes=6)

    monkeypatch.setattr(core, "datetime", Later)
    with pytest.raises(RuntimeError, match="completion evidence revalidation required"):
        core.command_final_push(core.parser().parse_args(["final-push"]))
    with pytest.raises(RuntimeError, match="cycle is finalizing, not active"):
        core.command_record_evidence(args)
    assert case.path.read_bytes() == case.original_bytes
    monkeypatch.setattr(core, "push_github_branch", lambda *_: pytest.fail("repeat feature push"))
    monkeypatch.setattr(core, "github_json", lambda *_: pytest.fail("unexpected PR write or discovery"))
    case.installed = installed
    return case


@pytest.mark.parametrize(("published_runtime", "advanced"), [(True, False), (False, True)],
                         indirect=["published_runtime"], ids=["draft-current-base", "ready-advanced-base"])
def test_recover_published_runtime_reexecutes_gates_before_local_closure(published_runtime, advanced):
    case = published_runtime
    if advanced:
        advance_default(case, "Next default.\n")
    core = case.core
    args = core.parser().parse_args(["final-push", "--recover-published-runtime", case.head])
    args.func(args)
    closed = core.read_cycle_record(case.root, case.path, historical=True)
    assert closed["state"] == "completed" and closed["delivery"]["pull_request"]["draft"] is case.pull["draft"]
    assert closed["commits"] == case.before["commits"] and case.pull["head"]["sha"] == case.head
    assert case.installed.read_bytes() == (case.root / "tracked.txt").read_bytes()
    assert len(case.observations) == 12
    for gate, previous in case.before["gates"].items():
        if gate in {"deploy", "operate"}:
            fresh = core.verify_envelope(case.root, closed, gate)
            assert fresh["id"] != previous["evidence"] and fresh["result"] == "passed"
            assert core.load_evidence_binding(case.root, closed, fresh["id"])["gate"] == gate
        else:
            assert closed["gates"][gate] == previous
    for key, old in case.before["evidence"]["items"].items():
        assert closed["evidence"]["items"][key] == old
    receipt = core.amendment_json(case.root, core.reconciliation_location(
        case.root, closed["cycle_id"], closed["completion_reconciliation"]["digest"], "plan.json"))
    assert receipt["head"] == case.head
    assert len({p["reference"]["sha256"] for p in receipt["runtime_observations"]}) == 2
    assert all(p["result"] == "passed" for p in receipt["runtime_observations"])


def test_recover_published_runtime_refuses_drift_without_closure(published_runtime, monkeypatch):
    case = published_runtime
    core = case.core

    def refused(reason, head=case.head):
        args = core.parser().parse_args(["final-push", "--recover-published-runtime", head])
        with pytest.raises(RuntimeError, match=reason):
            args.func(args)
        assert case.path.read_bytes() == case.original_bytes
        assert core.load(case.root)[1]["state"] == "finalizing"

    refused("at the selected tip", case.published)
    with monkeypatch.context() as patch:
        remote_head = core.github_remote_head
        feature = "refs/heads/" + core.branch(case.root)
        patch.setattr(core, "github_remote_head", lambda root, url, ref, env:
                      [case.published, ref] if ref == feature else remote_head(root, url, ref, env))
        refused("published feature ref changed")
    case.pull["head"]["sha"] = case.published
    refused("follow-up published head changed")
    case.pull["head"]["sha"] = case.head
    with monkeypatch.context() as patch:
        patch.setenv("FIXTURE_MODE", "changed-after-push")
        refused("unchanged passing gate evidence")
    assert len(case.observations) == 6
    case.activation = "b" * 32
    refused("runtime_identity_changed")
    case.activation = "a" * 32
    case.installed.write_text("Different installed writer\n")
    refused("validator did not pass")
    case.installed.write_bytes((case.root / "tracked.txt").read_bytes())
    observe = core.external_github
    reads = []

    def changing_pr(root, env, endpoint):
        if endpoint.endswith("/pulls/17"):
            reads.append(endpoint)
            if len(reads) == 2:
                case.pull["draft"] = True
        return observe(root, env, endpoint)

    monkeypatch.setattr(core, "external_github", changing_pr)
    refused("published PR state or default changed")
    assert len(reads) == 2

    # Preserve even a byte-only concurrent edit to the private cycle.
    external_bytes = case.original_bytes + b"\n"

    def concurrent_edit(root, env, endpoint):
        if endpoint.endswith("/pulls/17"):
            case.path.write_bytes(external_bytes)
        return observe(root, env, endpoint)

    monkeypatch.setattr(core, "external_github", concurrent_edit)
    args = core.parser().parse_args(["final-push", "--recover-published-runtime", case.head])
    with pytest.raises(RuntimeError, match="cycle changed during published runtime recovery"):
        args.func(args)
    assert case.path.read_bytes() == external_bytes and core.load(case.root)[1]["state"] == "finalizing"


@pytest.mark.parametrize("published_runtime", [False, True], indirect=True, ids=["ready", "draft"])
def test_recover_published_runtime_reads_current_default_without_publication_claims(published_runtime, monkeypatch):
    """A publication that predates custody claims is observation-only; explicit recovery still
    has to read the current default to prove it descends from the tested base."""
    case = published_runtime
    core = case.core
    draft = case.pull["draft"]
    claims = core.publication_custody(case.root).directory / core.integration_lifecycle_owner().digest(
        case.before["cycle_id"])
    assert (claims / "prepared").is_file()
    shutil.rmtree(claims)
    current = advance_default(case, "Next default.\n")
    tracking = "refs/remotes/origin/main"
    # The owning checkout has not yet read the newer default.
    core.git(case.root, "update-ref", tracking, case.base)
    fetched = []
    fetch = core.fetch_github_branch

    def observing_fetch(root, remote, url, branch, env):
        fetched.append(branch)
        return fetch(root, remote, url, branch, env)

    monkeypatch.setattr(core, "fetch_github_branch", observing_fetch)
    # Observation alone keeps the accepted rule for an unclaimed publication: no fetch, no effect.
    with pytest.raises(RuntimeError, match="completion evidence revalidation required"):
        core.command_final_push(core.parser().parse_args(["final-push"]))
    assert fetched == [] and case.path.read_bytes() == case.original_bytes
    args = core.parser().parse_args(["final-push", "--recover-published-runtime", case.head])
    args.func(args)
    assert fetched == ["main"]
    closed = core.read_cycle_record(case.root, case.path, historical=True)
    assert closed["state"] == "completed" and closed["delivery"]["pull_request"]["draft"] is draft
    receipt = core.amendment_json(case.root, core.reconciliation_location(
        case.root, closed["cycle_id"], closed["completion_reconciliation"]["digest"], "plan.json"))
    assert len({p["reference"]["sha256"] for p in receipt["runtime_observations"]}) == 2
    assert core.git(case.root, "rev-parse", tracking).stdout.strip() == current


@pytest.mark.parametrize("remote_state", ["published", "stale_pr", "ready_pr", "unpublished"])
def test_followup_draft_recovery_after_default_advance(followup, capsys, monkeypatch, remote_state):
    case = followup
    core = case.core
    case.pull["draft"] = True
    qualified_base = advance_default(case)
    register(case, capsys)
    core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    assert json.loads(capsys.readouterr().out)["status"] == "prepared"
    changelog = "docs/specs/test/CHANGELOG.md"
    (case.root / changelog).write_text("Reviewed draft recovery.\n")
    commit_and_close(case, [changelog])
    original_push = core.push_github_branch

    def interrupted(*args):
        if remote_state != "unpublished":
            original_push(*args)
        raise RuntimeError("Interrupted publication")

    path, record = core.load(case.root)
    monkeypatch.setattr(core, "push_github_branch", interrupted)
    with pytest.raises(RuntimeError, match="Interrupted publication"):
        core.finish_push(case.root, path, record)
    assert "complete-external" not in capsys.readouterr().err

    def forbidden(*args):
        raise AssertionError("Recovery tried to push or invoke a PR write route")

    monkeypatch.setattr(core, "push_github_branch", forbidden)
    monkeypatch.setattr(core, "github_json", forbidden)
    if remote_state == "stale_pr":
        case.pull["head"]["sha"] = case.published
    elif remote_state == "ready_pr":
        case.pull["draft"] = False
    assert advance_default(case, "Later default.\n") != qualified_base
    _, stored = core.load(case.root)
    before = path.read_bytes()
    if remote_state != "published":
        with pytest.raises(RuntimeError):
            core.finish_push(case.root, path, stored)
        assert path.read_bytes() == before
        return

    core.finish_push(case.root, path, stored)
    output = capsys.readouterr()
    assert "recovered " in output.out and "complete-external" not in output.out
    assert "complete-external --post-delivery --cycle-id local-1 --pr-number 17" in output.err
    assert stored["state"] == "completed"
    assert stored["delivery"]["pull_request"]["draft"] is True
    assert "publication" not in stored and "merge_completion" not in stored
    completed = path.read_bytes()
    core.finish_push(case.root, path, stored)
    assert path.read_bytes() == completed


def test_followup_preserves_completed_prior_cycle_bytes(followup, capsys):
    case = followup
    register(case, capsys)
    changelog = "docs/specs/test/CHANGELOG.md"
    # Real retained failure and replacement executions in a disposable prior cycle.
    fixtures.run(case.root, "record-evidence", "domain", "--authority", "fixture-red",
                 "--", sys.executable, "-c", "raise SystemExit(1)")
    (case.root / changelog).write_text("Completed prior cycle.\n")
    commit_and_close(case, [changelog])
    prior_path, prior = case.core.load(case.root)
    case.core.finish_push(case.root, prior_path, prior)
    original_bytes = prior_path.read_bytes()
    capsys.readouterr()
    advance_default(case)
    assert_reconciliation_handoff(case)
    assert prior_path.read_bytes() == original_bytes
    case.args.cycle_id = "local-2"
    case.published = case.pull["head"]["sha"]
    # Renew the synthetic Discovery authority against the newly published source;
    # stale changelog bytes must still trigger the ordinary import conflict guard.
    case.core.git(case.fixture.repo, "merge", "--no-ff", case.published,
                  "-m", "Reconcile authority before second follow-up")
    _, next_record = register(case, capsys)
    assert prior_path.read_bytes() == original_bytes
    assert next_record["cycle_id"] == "local-2"
    assert next_record["commits"] == []
    assert all(g["result"] == "pending" for g in next_record["gates"].values()
               if g["applicability"] == "required")


def assert_reconciliation_handoff(case):
    git = lambda *argv: case.core.git(case.root, *argv).stdout
    before = git("show-ref"), git("status", "--porcelain"), git("ls-files", "--stage")
    result = fixtures.run(case.root, "reconcile-target", "--mode", "prepare", "--json", ok=False)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "no active DBSCTR cycle" in result.stderr
    assert "If an open same-repository GitHub PR" in result.stderr
    assert "begin --follow-up-pr NUMBER" in result.stderr
    assert "fresh exact approval" in result.stderr
    assert (git("show-ref"), git("status", "--porcelain"), git("ls-files", "--stage")) == before


def test_reconcile_without_active_cycle_does_not_infer_a_pull_request(launch):
    core, fixture, _ = launch
    assert_reconciliation_handoff(SimpleNamespace(core=core, root=fixture.native_task))


def test_followup_rejects_arbitrary_second_parent_despite_fresh_gates(followup, capsys):
    case = followup
    source = case.fixture.repo
    authority_branch = case.core.branch(source)
    case.core.git(source, "switch", "-c", "unrelated-fixture", case.original)
    (source / "unrelated.txt").write_text("Not accepted default history.\n")
    case.core.git(source, "add", "unrelated.txt")
    case.core.git(source, "commit", "-m", "Unapproved fixture history")
    foreign = case.core.git(source, "rev-parse", "HEAD").stdout.strip()
    case.core.git(source, "switch", authority_branch)
    register(case, capsys)
    case.core.git(case.root, "merge", "--no-commit", "--no-ff", foreign)
    changelog = "docs/specs/test/CHANGELOG.md"
    (case.root / changelog).write_text("Fresh gates cannot approve arbitrary incoming history.\n")
    commit_and_close(case, [changelog, "unrelated.txt"])
    path, record = case.core.load(case.root)
    with pytest.raises(RuntimeError, match="unapproved ancestry"):
        case.core.finish_push(case.root, path, record)
    assert case.pull["head"]["sha"] == case.published


def test_followup_cannot_replace_active_occupancy(followup, capsys):
    case = followup
    path, _ = register(case, capsys)
    before = path.read_bytes()
    case.args.cycle_id = "other-cycle"
    case.args.preflight = True
    with pytest.raises(RuntimeError, match="active|occupied|already"):
        case.core.command_begin(case.args)
    assert path.read_bytes() == before
    assert not (path.parent / "other-cycle.json").exists()


def test_followup_historical_read_is_offline_and_immutable(followup, capsys, monkeypatch):
    case = followup
    path, record = register(case, capsys)
    before = path.read_bytes()

    def forbidden(*_args):
        raise AssertionError("Historical binding read reached live credentials or API")

    for name in ("external_github", "github_environment", "github_json"):
        monkeypatch.setattr(case.core, name, forbidden)
    assert case.core.read_cycle_record(case.root, path, historical=True) == record
    assert path.read_bytes() == before


@pytest.mark.parametrize("change", ["unknown", "version", "boolean_number", "baseline"])
def test_followup_read_rejects_malformed_binding(followup, capsys, change):
    case = followup
    path, record = register(case, capsys)
    binding = record["delivery"]["follow_up"]
    if change == "unknown":
        binding["unknown"] = True
    elif change == "version":
        binding["schema_version"] = 2
    elif change == "boolean_number":
        binding["number"] = True
    else:
        record["git"]["head"] = case.published
    path.write_text(json.dumps(record))
    with pytest.raises(RuntimeError, match="follow-up"):
        case.core.read_cycle_record(case.root, path, historical=True)


TEMPLATE = ".env.template"


def publish_template(case, content="PLACEHOLDER=\n"):
    """Publish a feature head, with a template when content is given, and no import commit."""
    core = case.core
    authority = core.git(case.fixture.repo, "rev-parse", "HEAD").stdout.strip()
    core.git(case.root, "merge", "--no-ff", authority, "-m", "Published authority")
    if content is not None:
        (case.root / TEMPLATE).write_text(content)
        core.git(case.root, "add", TEMPLATE)
        core.git(case.root, "commit", "-m", "Feature template")
    subprocess.run(["git", "push", "origin", core.branch(case.root)], cwd=case.root, check=True, capture_output=True)
    case.pull["head"]["sha"] = case.published = core.git(case.root, "rev-parse", "HEAD").stdout.strip()


def sync_feature_tracking(case):
    subprocess.run(["git", "fetch", "origin"], cwd=case.root, check=True, capture_output=True)


def prepare_base_merge(case, capsys):
    register(case, capsys)
    sync_feature_tracking(case)
    case.core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    assert json.loads(capsys.readouterr().out)["status"] == "prepared"
    return case.core.git(case.root, "rev-parse", "MERGE_HEAD").stdout.strip()


def test_followup_base_merge_keeps_unchanged_template_verifiable(followup, capsys):
    case = followup
    publish_template(case)
    base = advance_default(case)
    assert prepare_base_merge(case, capsys) == base
    assert case.core.template_provenance(case.root, TEMPLATE) is None
    case.core.evidence_checkout_snapshot(case.root, verified_template=True)
    template = case.root / TEMPLATE
    template.write_text("CHANGED=\n")
    assert case.core.template_provenance(case.root, TEMPLATE) == "content_differs"
    case.core.git(case.root, "add", TEMPLATE)
    assert case.core.template_provenance(case.root, TEMPLATE) == "index_differs"
    case.core.git(case.root, "checkout", "HEAD", "--", TEMPLATE)
    template.unlink()
    template.symlink_to("tracked.txt")
    assert case.core.template_provenance(case.root, TEMPLATE) == "worktree_entry_not_regular"


def test_followup_base_merge_accepts_template_changed_by_the_base(followup, capsys):
    case = followup
    source = case.fixture.repo
    publish_template(case, None)
    current = case.core.branch(source)
    case.core.git(source, "switch", "main")
    (source / TEMPLATE).write_text("FROM_BASE=\n")
    case.core.git(source, "add", TEMPLATE)
    case.core.git(source, "commit", "-m", "Base template")
    case.core.git(source, "push", "origin", "main")
    case.core.git(source, "switch", current)
    assert prepare_base_merge(case, capsys) == case.core.git(source, "rev-parse", "main").stdout.strip()
    assert case.core.template_provenance(case.root, TEMPLATE) is None
    case.core.evidence_checkout_snapshot(case.root, verified_template=True)
    (case.root / TEMPLATE).write_text("CHANGED=\n")
    assert case.core.template_provenance(case.root, TEMPLATE) == "content_differs"


def test_followup_unrelated_merge_head_still_refuses_template(followup, capsys):
    case = followup
    source = case.fixture.repo
    publish_template(case)
    authority_branch = case.core.branch(source)
    case.core.git(source, "switch", "-c", "unrelated-fixture", case.original)
    (source / "unrelated.txt").write_text("Not accepted default history.\n")
    case.core.git(source, "add", "unrelated.txt")
    case.core.git(source, "commit", "-m", "Unapproved fixture history")
    foreign = case.core.git(source, "rev-parse", "HEAD").stdout.strip()
    case.core.git(source, "switch", authority_branch)
    register(case, capsys)
    sync_feature_tracking(case)
    case.core.git(case.root, "merge", "--no-commit", "--no-ff", foreign)
    assert case.core.template_provenance(case.root, TEMPLATE) == "merge_in_progress"
    with pytest.raises(case.core.UnverifiedCheckoutTemplate, match="merge_in_progress"):
        case.core.evidence_checkout_snapshot(case.root)


def advance_template_default(case, content):
    """Advance the default with a template change, without touching the checkout."""
    core, source = case.core, case.fixture.repo
    current = core.branch(source)
    core.git(source, "switch", "main")
    (source / TEMPLATE).write_text(content)
    core.git(source, "add", TEMPLATE)
    core.git(source, "commit", "-m", "Advanced base template")
    core.git(source, "push", "origin", "main")
    core.git(source, "switch", current)
    return core.git(source, "rev-parse", "main").stdout.strip()


def prepare_advanced_base_merge(case, capsys, advance):
    """Register at default B0, advance it to B1, then stage B1 through the helper."""
    register(case, capsys)
    advanced = advance()
    sync_feature_tracking(case)
    case.core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    assert json.loads(capsys.readouterr().out)["status"] == "prepared"
    merge_head = case.core.git(case.root, "rev-parse", "MERGE_HEAD").stdout.strip()
    assert merge_head == advanced
    assert merge_head != case.core.load(case.root)[1]["delivery"]["follow_up"]["observed_base"]
    return merge_head


def test_followup_advanced_base_merge_keeps_template_verifiable(followup, capsys):
    case = followup
    publish_template(case)
    prepare_advanced_base_merge(case, capsys, lambda: advance_default(case))
    assert case.core.template_provenance(case.root, TEMPLATE) is None
    case.core.evidence_checkout_snapshot(case.root, verified_template=True)
    template = case.root / TEMPLATE
    template.write_text("CHANGED=\n")
    assert case.core.template_provenance(case.root, TEMPLATE) == "content_differs"
    case.core.git(case.root, "add", TEMPLATE)
    assert case.core.template_provenance(case.root, TEMPLATE) == "index_differs"
    case.core.git(case.root, "checkout", "HEAD", "--", TEMPLATE)
    template.unlink()
    template.symlink_to("tracked.txt")
    assert case.core.template_provenance(case.root, TEMPLATE) == "worktree_entry_not_regular"


def test_followup_advanced_base_merge_accepts_template_changed_by_advanced_base(followup, capsys):
    case = followup
    publish_template(case, None)
    prepare_advanced_base_merge(case, capsys, lambda: advance_template_default(case, "FROM_ADVANCED_BASE=\n"))
    assert case.core.template_provenance(case.root, TEMPLATE) is None
    case.core.evidence_checkout_snapshot(case.root, verified_template=True)
    (case.root / TEMPLATE).write_text("CHANGED=\n")
    assert case.core.template_provenance(case.root, TEMPLATE) == "content_differs"


def test_followup_manual_advanced_merge_without_pending_refuses_template(followup, capsys):
    case = followup
    publish_template(case)
    register(case, capsys)
    advanced = advance_default(case)
    sync_feature_tracking(case)
    case.core.git(case.root, "merge", "--no-commit", "--no-ff", advanced)
    assert "pending_reconciliation" not in case.core.load(case.root)[1]
    assert case.core.template_provenance(case.root, TEMPLATE) == "merge_in_progress"
    with pytest.raises(case.core.UnverifiedCheckoutTemplate, match="merge_in_progress"):
        case.core.evidence_checkout_snapshot(case.root)


@pytest.mark.parametrize("change", ["parents", "cycle", "version", "interrupted", "merge_state"])
def test_followup_advanced_merge_refuses_mismatched_pending_record(followup, capsys, change):
    case = followup
    publish_template(case)
    prepare_advanced_base_merge(case, capsys, lambda: advance_default(case))
    path, record = case.core.load(case.root)
    pending = record["pending_reconciliation"]
    if change == "parents":
        pending["parents"] = [pending["parents"][0], case.original]
    elif change == "cycle":
        pending["cycle_id"] = "OTHER-CYCLE"
    elif change == "version":
        pending["schema_version"] = 2
    elif change == "interrupted":
        pending["conflicts"] = None
    else:
        pending["merge_state"] = [0, 0, 0]
    path.write_text(json.dumps(record))
    assert case.core.template_provenance(case.root, TEMPLATE) == "merge_in_progress"
    with pytest.raises(case.core.UnverifiedCheckoutTemplate, match="merge_in_progress"):
        case.core.evidence_checkout_snapshot(case.root)


def test_followup_advanced_merge_refuses_target_not_descended_from_observed_base(followup, capsys):
    case = followup
    source = case.fixture.repo
    publish_template(case)
    advance_default(case)  # observed_base is B1; the foreign commit branches from B0
    authority_branch = case.core.branch(source)
    case.core.git(source, "switch", "-c", "unrelated-fixture", case.original)
    (source / "unrelated.txt").write_text("Not accepted default history.\n")
    case.core.git(source, "add", "unrelated.txt")
    case.core.git(source, "commit", "-m", "Unapproved fixture history")
    foreign = case.core.git(source, "rev-parse", "HEAD").stdout.strip()
    case.core.git(source, "switch", authority_branch)
    path, record = register(case, capsys)
    sync_feature_tracking(case)
    case.core.git(case.root, "merge", "--no-commit", "--no-ff", foreign)
    head = case.core.git(case.root, "rev-parse", "HEAD").stdout.strip()
    record["pending_reconciliation"] = {
        "schema_version": 1, "cycle_id": record["cycle_id"], "attempt": 1,
        "parents": [head, foreign], "conflicts": [],
        "merge_state": case.core.reconciliation_merge_state(case.root)}
    path.write_text(json.dumps(record))
    assert case.core.template_provenance(case.root, TEMPLATE) == "merge_in_progress"
