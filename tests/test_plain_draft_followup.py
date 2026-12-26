"""Plain draft follow-up: a corrective cycle on a PR published by a plan-only cycle.

Real Git and the real helper; GitHub transport is synthetic, as in
test_published_feature_followup. Fixture consent and observations do not
authenticate a production actor, and nothing here qualifies installation.
"""
import contextlib
import copy
import hashlib
import io
import json
from types import SimpleNamespace

import pytest

from test_initiative_local_launch import launch  # noqa: F401 - shared fixture
from test_published_feature_followup import advance_default, commit_and_close

NUMBER = 17
URL = f"https://github.com/example/test/pull/{NUMBER}"
CHANGELOG = "docs/specs/test/CHANGELOG.md"
FORGEJO = ("--forge-provider", "forgejo", "--forge-origin", "https://forgejo.example",
           "--forge-repository", "example/consumer", "--forge-account", "example-account")


def plain_argv(case, cycle_id, *extra):
    """The accepted plain form: plan digest and expected repository, no Initiative argument."""
    return ["begin", "--cycle-id", cycle_id, "--context", "test", "--risk", "critical",
            "--delivery-intent", "draft_pr", "--plan", str(case.plan),
            "--expected-plan-digest", case.digest, "--base-branch", "main",
            "--github-account", "example", "--github-repository", "example/test",
            "--expected-repository", "example/test", *extra]


def follow_up_argv(case, *extra):
    return plain_argv(case, "plain-2", "--follow-up-pr", str(NUMBER), *extra)


def without(argv, option):
    index = argv.index(option)
    return argv[:index] + argv[index + 2:]


def replaced(argv, option, value):
    argv = list(argv)
    argv[argv.index(option) + 1] = value
    return argv


def quiet(function):
    with contextlib.redirect_stdout(io.StringIO()):
        return function()


def begin(case, argv):
    quiet(lambda: case.core.command_begin(case.core.parser().parse_args(argv)))


def snapshot(case):
    git = lambda *argv: case.core.git(case.root, *argv).stdout
    return git("rev-parse", "HEAD"), git("status", "--porcelain"), git("show-ref"), git("config", "--local", "--list")


def assert_unregistered(case, before):
    core, root = case.core, case.root
    assert snapshot(case) == before
    assert not core.resolved_active_path(root, bindings=False).exists()
    directory = core.cycle_dir(root) / "cycles"
    assert sorted(path.name for path in directory.glob("*.json")) == case.records


def forbid(case, monkeypatch, *names):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("Refused selection reached " + " or ".join(names))

    for name in names:
        monkeypatch.setattr(case.core, name, forbidden)


def forbid_native(case, monkeypatch):
    forbid(case, monkeypatch, "external_github", "github_environment", "fetch_github_branch",
           "github_remote_head", "push_github_branch")


@pytest.fixture
def plain(launch, monkeypatch):
    """Synthetic native transport for PR 17; nothing is published until a helper runs."""
    core, fixture, _ = launch
    root = fixture.native_task
    plan = fixture.plan_path("draft_pr")
    pull: dict = {
        "number": NUMBER, "state": "open", "draft": True, "html_url": URL,
        "head": {"ref": "native-task", "sha": None, "repo": {"full_name": "example/test"}},
        # Deliberately stale: the current native default is observed separately.
        "base": {"ref": "main", "sha": "0" * 40, "repo": {"full_name": "example/test"}},
    }
    remote = core.git(root, "remote", "get-url", "origin").stdout.strip()

    def remote_head(_root, url, ref, _env):
        return core.git(root, "ls-remote", "--heads", url, ref).stdout.split()

    def native(_root, _env, endpoint):
        if endpoint == "user":
            return {"login": "example"}
        if endpoint == f"repos/example/test/pulls/{NUMBER}":
            return copy.deepcopy(pull)
        if endpoint == "repos/example/test/git/ref/heads/main":
            sha = remote_head(root, remote, "refs/heads/main", {})[0]
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": sha}}
        raise AssertionError("Unexpected native read: " + endpoint)

    def push(_root, url, selected, _env, head, before_issue):
        assert selected == "native-task"
        # As the production function does: the one hook is called immediately before the push.
        assert callable(before_issue)
        before_issue()
        core.git(root, "push", url, f"{head}:refs/heads/{selected}")
        pull["head"]["sha"] = head

    real_deliver = core.deliver_draft_pr

    def deliver(root, record, env=None, publication=None):
        if "follow_up" not in record["delivery"]:
            # A first publication selects no PR yet; its creation stays synthetic.
            return {"number": NUMBER, "url": URL, "draft": True}
        return real_deliver(root, record, env, publication)

    monkeypatch.setattr(core, "github_remote_head", remote_head)
    monkeypatch.setattr(core, "external_github", native)
    monkeypatch.setattr(core, "push_github_branch", push)
    monkeypatch.setattr(core, "deliver_draft_pr", deliver)
    return SimpleNamespace(core=core, fixture=fixture, root=root, plan=plan, pull=pull,
                           digest=hashlib.sha256(plan.read_bytes()).hexdigest(),
                           original=core.git(root, "rev-parse", "HEAD").stdout.strip(),
                           remote=remote, records=[], prior=None, published=None)


def track_feature(case):
    """The clean linked checkout equals its configured feature upstream and the PR head."""
    core, root = case.core, case.root
    core.git(root, "fetch", "origin", "native-task")
    core.git(root, "branch", "--set-upstream-to", "origin/native-task")
    case.published = core.git(root, "rev-parse", "HEAD").stdout.strip()
    assert case.published == case.pull["head"]["sha"]


def publish(case):
    """A published feature head, as an earlier cycle leaves it after Final Push."""
    (case.root / "tracked.txt").write_text("Published plain feature.\n")
    case.core.git(case.root, "commit", "-am", "Published plain feature")
    case.pull["head"]["sha"] = case.core.git(case.root, "rev-parse", "HEAD").stdout.strip()
    case.core.git(case.root, "push", "origin", "HEAD:refs/heads/native-task")
    track_feature(case)


def publish_plain_cycle(case):
    """A real plan-only cycle whose Final Push published draft PR 17."""
    core = case.core
    begin(case, plain_argv(case, "plain-1"))
    (case.root / CHANGELOG).write_text("Published plain feature.\n")
    commit_and_close(case, [CHANGELOG])
    path, record = core.load(case.root)
    quiet(lambda: core.finish_push(case.root, path, record))
    assert record["state"] == "completed" and "initiative" not in record
    assert "follow_up" not in record["delivery"]
    track_feature(case)
    case.prior, case.records = path, ["plain-1.json"]


def binding(case):
    return {"schema_version": 1, "number": NUMBER,
            "published_head": case.published, "observed_base": case.original}


def test_plain_followup_preflight_reports_the_selection_without_registration(plain, capsys, monkeypatch):
    case = plain
    publish(case)
    before = snapshot(case)
    forbid(case, monkeypatch, "push_github_branch", "github_json")
    case.core.command_begin(case.core.parser().parse_args(follow_up_argv(case, "--preflight")))
    report = json.loads(capsys.readouterr().out)
    assert set(report) == {"schema_version", "base_head", "plan_digest", "repository", "base_branch",
                           "cycle_id", "context", "risk", "delivery_intent", "checkout", "follow_up"}
    assert report["schema_version"] == 1 and report["follow_up"] == binding(case)
    assert report["checkout"] == {"branch": "native-task", "head": case.published}
    assert report["base_head"] == case.published and report["base_branch"] == "main"
    assert report["repository"] == "example/test" and report["plan_digest"] == case.digest
    assert (report["cycle_id"], report["context"], report["risk"]) == ("plain-2", "test", "critical")
    assert report["delivery_intent"] == "draft_pr"
    assert_unregistered(case, before)


@pytest.mark.parametrize("draft", [True, False])
def test_plain_followup_registers_a_plan_bound_cycle(plain, draft):
    case = plain
    publish(case)
    case.pull["draft"] = draft
    begin(case, follow_up_argv(case))
    path, record = case.core.load(case.root)
    assert record["delivery"]["follow_up"] == binding(case)
    assert record["git"]["head"] == record["delivery"]["published_feature_head"] == case.published
    assert record["git"]["pre_cycle_ahead_commits"] == [] and record["commits"] == []
    assert not {"initiative", "initiative_approval", "discovery_import"} & set(record)
    assert record["applicability_plan"]["profile"] == "docs/specs/test/README.md"
    assert (record["cycle_id"], record["context"], record["risk"], record["delivery_intent"]) == (
        "plain-2", "test", "critical", "draft_pr")
    assert record["delivery"]["github"] == {"host": "github.com", "account": "example",
                                            "repository": "example/test"}
    assert (record["delivery"]["branch"], record["delivery"]["base_branch"]) == ("native-task", "main")
    assert all(gate["result"] == "pending" for gate in record["gates"].values()
               if gate["applicability"] == "required")
    assert case.core.read_cycle_record(case.root, path, historical=True) == record
    assert case.pull["head"]["sha"] == case.published and case.pull["draft"] is draft
    assert sorted(path.name for path in path.parent.glob("*.json")) == ["plain-2.json"]


@pytest.mark.parametrize("digest", ["missing", "", "abc", "A" * 64, "0" * 63, "0" * 65])
def test_plain_followup_refuses_missing_or_malformed_plan_digest(plain, monkeypatch, digest):
    case = plain
    publish(case)
    argv = follow_up_argv(case)
    argv = without(argv, "--expected-plan-digest") if digest == "missing" else replaced(
        argv, "--expected-plan-digest", digest)
    before = snapshot(case)
    forbid_native(case, monkeypatch)
    with pytest.raises(RuntimeError, match="--expected-plan-digest"):
        begin(case, argv)
    assert_unregistered(case, before)


@pytest.mark.parametrize("mixed", [
    ["--initiative-manifest", "docs/initiatives/test/MANIFEST.json"],
    ["--initiative-slice", "slice-a"],
    ["--initiative-digest", "0" * 64],
    ["--initiative-manifest", "docs/initiatives/test/MANIFEST.json", "--initiative-slice", "slice-a"],
    ["--initiative-source", "unused-source"],
    ["--expected-launch-digest", "0" * 64],
    ["--resume-existing"],
    ["--approval", "agent-confirmed"],
    ["--integration-authorization", "0" * 64],
])
def test_plain_followup_refuses_any_initiative_argument(plain, monkeypatch, mixed):
    case = plain
    publish(case)
    before = snapshot(case)
    forbid_native(case, monkeypatch)
    with pytest.raises(RuntimeError, match="Initiative"):
        begin(case, follow_up_argv(case, *mixed))
    assert_unregistered(case, before)


@pytest.mark.parametrize("intent", [None, "local", "merge", "release", "deploy"])
def test_plain_followup_refuses_a_non_draft_intent(plain, monkeypatch, intent):
    case = plain
    publish(case)
    argv = follow_up_argv(case)
    argv = without(argv, "--delivery-intent") if intent is None else replaced(argv, "--delivery-intent", intent)
    before = snapshot(case)
    forbid_native(case, monkeypatch)
    with pytest.raises(RuntimeError, match="follow-up|--delivery-intent"):
        begin(case, argv)
    assert_unregistered(case, before)


@pytest.mark.parametrize("shape", ["incomplete", "complete", "local_intent"])
def test_plain_followup_refuses_forgejo_selection(plain, monkeypatch, shape):
    case = plain
    publish(case)
    argv = follow_up_argv(case, *FORGEJO[:2])
    if shape != "incomplete":
        argv = follow_up_argv(case, *FORGEJO)
    if shape == "local_intent":
        for option in ("--delivery-intent", "--github-account", "--github-repository", "--expected-repository"):
            argv = without(argv, option)
        argv += ["--delivery-intent", "local"]
    before = snapshot(case)
    forbid_native(case, monkeypatch)
    with pytest.raises(RuntimeError, match="Forgejo|follow-up"):
        begin(case, argv)
    assert_unregistered(case, before)


def test_low_level_start_still_has_no_follow_up_selector(plain):
    with pytest.raises(SystemExit):
        plain.core.parser().parse_args([
            "start", "--cycle-id", "plain-2", "--context", "test", "--risk", "critical",
            "--delivery-intent", "draft_pr", "--plan", str(plain.plan), "--follow-up-pr", str(NUMBER)])


def test_registration_without_selector_still_requires_the_comparison_base(plain, monkeypatch):
    case = plain
    core = plain.core
    publish(case)
    before = snapshot(case)
    forbid(case, monkeypatch, "push_github_branch", "github_json")
    # The published feature branch is not an approved comparison base.
    with pytest.raises(RuntimeError, match="wrong comparison base upstream; expected origin/main"):
        begin(case, plain_argv(case, "plain-2"))
    assert_unregistered(case, before)
    # Ordinary registration reads its comparison base, then refuses unknown ahead commits.
    (case.root / "tracked.txt").write_text("Unpublished change.\n")
    core.git(case.root, "commit", "-am", "Unknown ahead")
    core.git(case.root, "branch", "--set-upstream-to=origin/main")
    unknown = snapshot(case)
    with pytest.raises(RuntimeError, match="unknown commits are ahead of upstream"):
        begin(case, plain_argv(case, "plain-2"))
    assert_unregistered(case, unknown)
    assert unknown[0] != before[0]


def test_plain_followup_refuses_unknown_unpublished_commits(plain):
    case = plain
    publish(case)
    (case.root / "tracked.txt").write_text("Unpublished change.\n")
    case.core.git(case.root, "commit", "-am", "Unknown ahead")
    before = snapshot(case)
    for extra in (["--preflight"], []):
        with pytest.raises(RuntimeError, match="unknown commits are ahead of upstream"):
            begin(case, follow_up_argv(case, *extra))
    assert_unregistered(case, before)


@pytest.mark.parametrize("change", ["closed", "fork", "head", "target", "repository", "upstream"])
def test_plain_followup_refuses_drift_without_registration(plain, monkeypatch, change):
    case = plain
    publish(case)
    argv, expected = follow_up_argv(case), "follow-up"
    if change == "closed":
        case.pull["state"] = "closed"
    elif change == "fork":
        case.pull["head"]["repo"]["full_name"] = "other/test"
    elif change == "head":
        case.pull["head"]["sha"] = case.original
    elif change == "target":
        case.pull["base"]["ref"] = "other"
    elif change == "repository":
        argv, expected = replaced(argv, "--expected-repository", "other/test"), "expected repository"
        forbid_native(case, monkeypatch)
    else:
        case.core.git(case.root, "branch", "--unset-upstream")
        expected = "missing published feature upstream"
    before = snapshot(case)
    with pytest.raises(RuntimeError, match=expected):
        begin(case, argv)
    assert_unregistered(case, before)


def test_plain_followup_cannot_replace_active_occupancy(plain):
    case = plain
    publish(case)
    begin(case, follow_up_argv(case))
    path, _ = case.core.load(case.root)
    before = path.read_bytes()
    case.records = ["plain-2.json"]
    for extra in (["--preflight"], []):
        with pytest.raises(RuntimeError, match="active|occupied|already"):
            begin(case, plain_argv(case, "plain-3", "--follow-up-pr", str(NUMBER), *extra))
    assert path.read_bytes() == before
    assert not (path.parent / "plain-3.json").exists()


def test_plain_follow_up_record_reads_offline_and_rejects_forged_initiative_authority(plain, monkeypatch):
    case = plain
    core = plain.core
    publish(case)
    begin(case, follow_up_argv(case))
    path, record = core.load(case.root)
    before = path.read_bytes()
    forbid(case, monkeypatch, "external_github", "github_environment", "github_json")
    assert core.read_cycle_record(case.root, path, historical=True) == record
    approval = {"schema_version": 1, "method": "agent_confirmed", "launch_digest": "0" * 64,
                "confirmed_at": "2026-01-01T00:00:00Z"}
    # The binding never gains or loses Initiative authority by inference.
    for forged in ({"initiative_approval": approval}, {"initiative": {"schema_version": 1}}):
        path.write_text(json.dumps({**record, **forged}))
        with pytest.raises(RuntimeError, match="follow-up|Initiative"):
            core.read_cycle_record(case.root, path, historical=True)
    path.write_bytes(before)
    assert core.read_cycle_record(case.root, path, historical=True) == record


def test_corrective_gate_commit_reaches_final_push_on_the_same_pull_request(plain, capsys, monkeypatch):
    case = plain
    core = plain.core
    publish_plain_cycle(case)
    prior = case.prior.read_bytes()
    begin(case, follow_up_argv(case))
    core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    result = json.loads(capsys.readouterr().out)
    assert result == {"status": "integrated", "staged_paths": [], "conflict_paths": []}
    (case.root / CHANGELOG).write_text("Corrective follow-up qualified.\n")
    commit_and_close(case, [CHANGELOG])
    # The real reader must update the selected PR; no discovery or creation route exists.
    forbid(case, monkeypatch, "github_json")
    path, record = core.load(case.root)
    quiet(lambda: core.finish_push(case.root, path, record))
    assert record["state"] == "completed" and len(record["commits"]) == 1
    pull_request = record["delivery"]["pull_request"]
    assert {key: pull_request[key] for key in ("number", "url", "draft", "state")} == {
        "number": NUMBER, "url": URL, "draft": True, "state": "OPEN"}
    assert record["delivery"]["follow_up"] == binding(case)
    assert case.pull["draft"] is True and case.pull["number"] == NUMBER
    head = core.git(case.root, "rev-parse", "HEAD").stdout.strip()
    assert case.pull["head"]["sha"] == head != case.published
    published = core.git(case.root, "ls-remote", "--heads", case.remote, "refs/heads/native-task")
    assert published.stdout.split()[0] == head
    assert case.prior.read_bytes() == prior
    assert not core.resolved_active_path(case.root).exists()
    assert core.read_cycle_record(case.root, path, historical=True) == record
    assert sorted(path.name for path in path.parent.glob("*.json")) == ["plain-1.json", "plain-2.json"]


def test_plain_followup_reconciles_an_advanced_default_before_final_push(plain, capsys, monkeypatch):
    case = plain
    core = plain.core
    publish(case)
    accepted = advance_default(case)
    begin(case, follow_up_argv(case))
    core.command_reconcile_target(SimpleNamespace(mode="prepare", json=True))
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "prepared" and result["staged_count"] == 1
    assert result["staged_paths"] == ["accepted.txt"] and result["conflict_paths"] == []
    (case.root / CHANGELOG).write_text("Corrective follow-up qualified.\n")
    commit_and_close(case, [CHANGELOG])
    forbid(case, monkeypatch, "github_json")
    path, record = core.load(case.root)
    quiet(lambda: core.finish_push(case.root, path, record))
    assert record["state"] == "completed" and len(record["commits"]) == 1
    assert record["delivery"]["pull_request"]["number"] == NUMBER
    assert record["delivery"]["pull_request"]["draft"] is True
    assert binding(case) | {"observed_base": accepted} == record["delivery"]["follow_up"]
    assert case.pull["head"]["sha"] == core.git(case.root, "rev-parse", "HEAD").stdout.strip()
    assert case.pull["draft"] is True
    assert not core.resolved_active_path(case.root).exists()
