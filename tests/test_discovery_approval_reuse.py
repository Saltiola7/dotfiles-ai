"""Ordinary Begin reuses reviewed scope, while retaining native launch checks."""

from dataclasses import dataclass, replace
from hashlib import sha256
import importlib.machinery
import importlib.util
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import test_dbsctrctl as harness
from test_initiative_cli_approval import Operator
from test_worktrunk_registration import git


MANIFEST = "docs/initiatives/test/MANIFEST.json"
NO_APPROVAL = "0" * 64


@dataclass
class Route:
    checkout: Path
    upstream: Path
    upstream_ref: str
    plan: Path
    plan_args: list[str]
    cycle_record: Path
    source: Path

    def argv(self):
        args = list(self.plan_args)
        index = args.index("--expected-plan-digest") + 1
        args[index] = sha256(self.plan.read_bytes()).hexdigest()
        return args


class Fixture:
    def __init__(self, tmp_path, monkeypatch, capsys, helper):
        self.temp, self.patch, self.capture, self.helper = tmp_path, monkeypatch, capsys, helper
        self.home = tmp_path / "home"
        self.home.mkdir(mode=0o700)
        self.config = self.home / ".config"
        self.config.mkdir(mode=0o700)
        git_environment = {
            "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.config),
            "XDG_STATE_HOME": str(self.home / ".local/state"),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        }
        for key, value in git_environment.items():
            monkeypatch.setenv(key, value)
        # The helper copies its Git environment during import, before this fixture starts.
        monkeypatch.setattr(helper, "GIT_REPOSITORY_ENV", {**helper.GIT_REPOSITORY_ENV, **git_environment})
        monkeypatch.setattr(helper, "INSPECT_ENV", {**helper.INSPECT_ENV, **git_environment})
        monkeypatch.setattr("pwd.getpwuid", lambda _uid: SimpleNamespace(pw_dir=str(self.home)))
        monkeypatch.setattr(helper.sys, "stdin", StringIO())
        self.policy = None
        monkeypatch.setattr(helper, "activated_workflow_policy", lambda *_args, **_kw: self.policy)
        self.reads = []
        self.draft_upstreams = {}
        self.local_upstreams = set()
        self.real_git = helper.git
        monkeypatch.setattr(helper, "git", self.fixture_git)
        monkeypatch.setattr(helper, "github_environment", lambda account: {"fixture_account": account})
        monkeypatch.setattr(helper, "fetch_github_branch", self.github_fetch)
        monkeypatch.setattr(helper, "github_remote_head", self.github_head)
        for name in ("github_json", "push_github_branch", "integration_native_client", "integration_ready_pull"):
            monkeypatch.setattr(helper, name, self.unexpected_effect)

    def unexpected_effect(self, *_args, **_kwargs):
        pytest.fail("ordinary approval reuse reached a hosted client or provider mutation")

    def fixture_git(self, root, *args, **options):
        if args[0] == "ls-remote":
            assert args[1:3] == ("--heads", "upstream") and root in self.local_upstreams
        elif args[0] in {"fetch", "push"}:
            assert args[0] == "fetch" and args[1] == "upstream" and root in self.local_upstreams
        return self.real_git(root, *args, **options)

    def github_fetch(self, root, remote, url, branch, env):
        assert env == {"fixture_account": "fixture-user"}
        assert remote == "origin" and url in self.draft_upstreams
        self.reads.append((url, branch))
        git(root, "fetch", str(self.draft_upstreams[url]),
            f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}")

    def github_head(self, root, url, ref, env):
        assert env == {"fixture_account": "fixture-user"}
        return git(root, "ls-remote", "--heads", str(self.draft_upstreams[url]), ref).split()

    def opt_in(self, enabled=True):
        self.policy = {"schema_version": 1, "repositories": []}
        digest = self.helper.workflow_policy_authority_digest(self.policy)
        binding = {"schema_version": 1, "value": enabled}
        self.policy["policy_digest"] = digest
        self.policy["reuse_discovery_approval"] = {
            **binding, "digest": self.helper.pr_review_digest({**binding, "policy_digest": digest}),
        }

    def run(self, root, *argv):
        self.patch.chdir(root)
        args = self.helper.parser().parse_args(argv)
        args.func(args)
        output = self.capture.readouterr()
        return json.loads(output.out) if output.out else None

    def preview(self, route, *flags):
        return self.run(route.checkout, *route.argv(), "--preflight", *flags)

    def register(self, route, preview, *flags):
        return self.run(route.checkout, *route.argv(), "--expected-launch-digest", preview["launch_digest"], *flags)

    def approved_scope(self, *routes):
        flags = []
        for route in routes:
            preview = self.preview(route, "--review-discovery")
            assert preview["discovery_scope"]
            path = self.temp / f"{route.checkout.name}-preview.json"
            path.touch(mode=0o600)
            path.write_text(json.dumps(preview))
            flags.extend(("--launch-preview", str(path)))
        ready = self.run(routes[0].checkout, "discovery-approval", *flags, "--preflight")
        assert len(ready["scopes"]) == len(routes)
        return flags, ready["scope_digest"]

    def issue(self, *routes):
        argv, expected = self.approved_scope(*routes)
        with self.patch.context() as patch:
            patch.setattr(self.helper.sys, "stdin", Operator(f"APPROVE DISCOVERY {expected}\n"))
            saved = self.run(routes[0].checkout, "discovery-approval", *argv, "--expected-scope-digest", expected)
        assert not any(route.cycle_record.exists() for route in routes)
        return saved["approval_digest"]


@pytest.fixture
def ordinary_pair(tmp_path, monkeypatch, capsys):
    loader = importlib.machinery.SourceFileLoader("discovery_approval_reuse_cli", str(harness.SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    helper = importlib.util.module_from_spec(spec)
    loader.exec_module(helper)
    runtime = Fixture(tmp_path, monkeypatch, capsys, helper)
    local_case, draft_case = harness.DbsctrctlTest(), harness.DbsctrctlTest()
    local_case.setUp()
    draft_case.setUp()
    try:
        source = local_case.repo
        model = harness.initiative_manifest()
        model["coordinator_repository"] = model["contexts"][0]["repository"] = "example/local"
        model["contexts"].append({"id": "draft", "repository": "example/draft", "status": "approved", "depends_on": []})
        model["statements"].append({"id": "INT-002", "kind": "requirement", "text": "Independent draft requirement.",
                                    "disposition": "ready", "artifacts": ["docs/specs/draft/README.md"]})
        model["slices"].append({**model["slices"][0], "id": "slice-b", "context": "draft",
                                "requirements": ["INT-002"], "artifacts": ["docs/specs/draft/CHANGELOG.md"], "tickets": []})
        model["release_groups"][0]["members"].append("slice-b")
        for repo in (source, draft_case.repo):
            profile = repo / "docs/specs/draft"
            profile.mkdir()
            for name in ("README.md", "BACKLOG.md", "CHANGELOG.md"):
                (profile / name).write_text("draft scope\n")
            git(repo, "add", "docs/specs/draft")
            git(repo, "commit", "-m", "draft context")
        local_case.write_initiative(model)
        git(source, "add", MANIFEST)
        git(source, "commit", "-m", "shared Discovery authority")
        manifest = runtime.run(source, "initiative-check", "--manifest", MANIFEST, "--json")["manifest_digest"]

        routes = []
        for case, slug, side, context, intent, base, target in (
            (local_case, "local", "slice-a", "test", "local", "protected", "base"),
            (draft_case, "draft", "slice-b", "draft", "draft_pr", "main", "main"),
        ):
            repository = f"example/{slug}"
            github_url = f"https://github.com/{repository}.git"
            remote = tmp_path / f"{slug}.git"
            git(case.repo, "init", "--bare", str(remote))
            git(case.repo, "push", str(remote), f"HEAD:refs/heads/{target}")
            git(case.repo, "remote", "add", "origin", github_url)
            tracking_remote = "origin" if intent == "draft_pr" else "upstream"
            if intent == "draft_pr":
                runtime.draft_upstreams[github_url] = remote
            else:
                git(case.repo, "remote", "add", tracking_remote, str(remote))
            tracking_ref = f"refs/remotes/{tracking_remote}/{target}"
            git(case.repo, "fetch", str(remote), f"refs/heads/{target}:{tracking_ref}")
            checkout = tmp_path / f"task-{slug}"
            if intent == "local":
                runtime.local_upstreams.add(checkout)
            git(case.repo, "worktree", "add", "-b", f"task-{slug}", str(checkout), tracking_ref)
            git(checkout, "branch", "--set-upstream-to", f"{tracking_remote}/{target}")
            cycle = f"cycle-{slug}"
            plan = case.plan_path(intent)
            if context == "draft":
                data = json.loads(plan.read_bytes())
                data["profile"] = "docs/specs/draft/README.md"
                plan.write_text(json.dumps(data))
            argv = ["begin", "--cycle-id", cycle, "--context", context, "--risk", "routine",
                    "--delivery-intent", intent, "--base-branch", base,
                    "--plan", str(plan), "--expected-plan-digest", NO_APPROVAL,
                    "--initiative-manifest", MANIFEST, "--initiative-slice", side,
                    "--initiative-source", str(source), "--initiative-digest", manifest,
                    "--expected-repository", repository]
            if intent == "draft_pr":
                argv.extend(("--github-account", "fixture-user", "--github-repository", repository,
                             "--integration-mode", "draft_pr"))
            routes.append(Route(checkout, remote, target, plan, argv,
                                case.git_common / "dbsctr/cycles" / f"{cycle}.json", source))
        yield runtime, *routes
    finally:
        local_case.tearDown()
        draft_case.tearDown()


def remote_refs(route):
    return git(route.checkout, "--git-dir", str(route.upstream), "show-ref")


def advance(route):
    other = route.checkout.parent / f"advance-{route.checkout.name}"
    git(route.checkout, "clone", "-b", route.upstream_ref, str(route.upstream), str(other))
    (other / "tracked.txt").write_text("independent upstream change\n")
    git(other, "add", "tracked.txt")
    git(other, "-c", "user.email=fixture@example.invalid", "-c", "user.name=Fixture",
        "-c", "commit.gpgsign=false", "commit", "-m", "independent upstream advance")
    git(other, "push", "origin", f"HEAD:refs/heads/{route.upstream_ref}")
    git(route.checkout, "fetch", str(route.upstream), route.upstream_ref)
    git(route.checkout, "merge", "--ff-only", "FETCH_HEAD")


def test_retained_scope_registers_two_ordinary_routes_and_follows_new_base(ordinary_pair):
    runtime, local, draft = ordinary_pair
    runtime.opt_in()
    approval = runtime.issue(local, draft)
    flags = ["--discovery-approval", approval]
    before = runtime.preview(local, *flags)
    advance(local)
    current = runtime.preview(local, *flags)
    assert before["launch_digest"] != current["launch_digest"]
    assert before["plan"]["base_head"] != current["plan"]["base_head"]
    with pytest.raises(RuntimeError, match="launch plan changed"):
        runtime.register(local, before, *flags)
    assert not local.cycle_record.exists()
    draft_preview = runtime.preview(draft, *flags)
    for route, plan in ((local, current), (draft, draft_preview)):
        refs = remote_refs(route)
        result = runtime.register(route, plan, *flags)
        assert result["cycle_id"] == plan["plan"]["cycle_id"]
        cycle = json.loads(route.cycle_record.read_bytes())
        assert cycle["initiative_approval"] == {
            "schema_version": 4, "method": "discovery_reuse", "launch_digest": plan["launch_digest"],
            "authorization_digest": cycle["initiative_approval"]["authorization_digest"],
        }
        assert len(cycle["initiative_approval"]["authorization_digest"]) == 64
        assert cycle["delivery_intent"] == plan["plan"]["delivery_intent"]
        assert cycle["runtime"] == {"adapters": {}}
        assert remote_refs(route) == refs
    assert runtime.reads and all(branch == "main" for _, branch in runtime.reads)
    runtime.opt_in(False)
    for route in (local, draft):
        assert runtime.helper.read_cycle_record(route.checkout, route.cycle_record)["initiative_approval"]["method"] \
            == "discovery_reuse"


@pytest.mark.parametrize("change", ["artifact", "new-import", "plan", "target", "risk", "not-covered"])
def test_scope_changes_refuse_without_a_cycle(ordinary_pair, change):
    runtime, local, draft = ordinary_pair
    runtime.opt_in()
    approval = runtime.issue(local)
    route = draft if change == "not-covered" else local
    if change in {"artifact", "new-import"}:
        name = "README.md" if change == "artifact" else "BACKLOG.md"
        changed = local.source / "docs/specs/test" / name
        changed.write_text("new scope or import bytes\n")
        git(local.source, "add", str(changed))
        git(local.source, "commit", "-m", "change Discovery bytes")
    elif change == "plan":
        local.plan.write_bytes(local.plan.read_bytes() + b"\n")
    elif change in {"target", "risk"}:
        key = "--base-branch" if change == "target" else "--risk"
        route.plan_args[route.plan_args.index(key) + 1] = "other-protected" if change == "target" else "elevated"
    before = git(route.checkout, "rev-parse", "HEAD")
    with pytest.raises(RuntimeError):
        runtime.preview(route, "--discovery-approval", approval)
    assert not route.cycle_record.exists()
    assert git(route.checkout, "rev-parse", "HEAD") == before


def test_disabled_default_and_bad_approval_do_not_replace_manual_consent(ordinary_pair):
    runtime, local, draft = ordinary_pair
    baseline = runtime.preview(draft)
    with pytest.raises(RuntimeError, match="interactive"):
        runtime.register(draft, baseline)
    assert not draft.cycle_record.exists()
    runtime.opt_in()
    approval = runtime.issue(local, draft)
    with pytest.raises(RuntimeError):
        runtime.preview(draft, "--discovery-approval", NO_APPROVAL)
    runtime.opt_in(False)
    with pytest.raises(RuntimeError):
        runtime.preview(draft, "--discovery-approval", approval)
    assert runtime.preview(draft) == baseline
    runtime.register(draft, baseline, "--approval", "agent-confirmed")
    assert json.loads(draft.cycle_record.read_bytes())["initiative_approval"]["method"] == "agent_confirmed"


def test_a_new_user_state_has_no_authority_from_another_users_approval(ordinary_pair):
    runtime, local, draft = ordinary_pair
    runtime.opt_in()
    approval = runtime.issue(local, draft)
    other_home = runtime.temp / "other-home"
    other_home.mkdir(mode=0o700)
    with runtime.patch.context() as patch:
        patch.setattr("pwd.getpwuid", lambda _uid: SimpleNamespace(pw_dir=str(other_home)))
        patch.setenv("HOME", str(other_home))
        patch.setenv("XDG_CONFIG_HOME", str(other_home / ".config"))
        patch.setenv("XDG_STATE_HOME", str(other_home / ".local/state"))
        with pytest.raises(RuntimeError):
            runtime.preview(local, "--discovery-approval", approval)
    assert not local.cycle_record.exists()
    assert runtime.preview(local, "--discovery-approval", approval)["launch_digest"]


def test_approval_issuance_requires_real_confirmation_of_the_scope_digest(ordinary_pair):
    runtime, local, draft = ordinary_pair
    runtime.opt_in()
    flags, digest = runtime.approved_scope(local, draft)
    with pytest.raises(RuntimeError, match="interactive"):
        runtime.run(local.checkout, "discovery-approval", *flags, "--expected-scope-digest", digest)
    with runtime.patch.context() as patch:
        patch.setattr(runtime.helper.sys, "stdin", Operator(f"APPROVE DISCOVERY {digest}\n"))
        with pytest.raises(RuntimeError):
            runtime.run(local.checkout, "discovery-approval", *flags, "--expected-scope-digest", NO_APPROVAL)
    assert not local.cycle_record.exists() and not draft.cycle_record.exists()


def test_discovery_reuse_cannot_authorize_plain_follow_up_or_other_approval_mode(ordinary_pair):
    runtime, _, draft = ordinary_pair
    runtime.opt_in()
    approval = runtime.issue(draft)
    flags = ("--discovery-approval", approval)
    plain = draft.argv()
    for key in ("--initiative-manifest", "--initiative-slice", "--initiative-source", "--initiative-digest"):
        index = plain.index(key)
        del plain[index:index + 2]
    with pytest.raises(RuntimeError):
        runtime.run(draft.checkout, *plain, "--follow-up-pr", "1", "--preflight", *flags)
    for key, value in (("--approval", "agent-confirmed"), ("--integration-authorization", NO_APPROVAL)):
        with pytest.raises(SystemExit):
            runtime.preview(draft, *flags, key, value)
    assert not draft.cycle_record.exists()


def same_repo_draft(runtime, local):
    git(local.checkout, "push", str(local.upstream), "HEAD:refs/heads/main")
    git(local.checkout, "fetch", str(local.upstream), "refs/heads/main:refs/remotes/origin/main")
    git(local.checkout, "branch", "--set-upstream-to=origin/main")
    runtime.draft_upstreams["https://github.com/example/local.git"] = local.upstream
    draft_args = local.argv()
    draft_args[draft_args.index("--delivery-intent") + 1] = "draft_pr"
    draft_args[draft_args.index("--base-branch") + 1] = "main"
    draft_args.extend(("--github-account", "fixture-user", "--github-repository", "example/local",
                       "--integration-mode", "draft_pr"))
    return replace(local, plan_args=draft_args, upstream_ref="main")


def test_local_only_scope_does_not_authorize_a_draft_of_the_same_slice(ordinary_pair):
    runtime, local, _ = ordinary_pair
    runtime.opt_in()
    local_review = runtime.preview(local, "--review-discovery")
    local_only = runtime.issue(local)
    scope = local_review["discovery_scope"]
    assert scope["delivery_intent"] == "local"
    owner = runtime.helper.discovery_approval_owner()
    assert owner.authorize(local_only, scope)
    # Local and Draft have different native comparison rules. Hold every other
    # field fixed here to prove that the intent itself is part of the approval.
    with pytest.raises(ValueError, match="discovery_approval_scope_unreviewed"):
        owner.authorize(local_only, {**scope, "delivery_intent": "draft_pr"})

    same_slice_draft = same_repo_draft(runtime, local)
    draft_review = runtime.preview(same_slice_draft, "--review-discovery")
    assert draft_review["discovery_scope"]["slice_id"] == scope["slice_id"]
    assert draft_review["discovery_scope"]["delivery_intent"] == "draft_pr"
    both_modes = owner.review([local_review, draft_review])
    assert {entry["delivery_intent"] for entry in both_modes["scopes"]} == {"local", "draft_pr"}
    with pytest.raises(RuntimeError, match="scope approval unavailable or changed"):
        runtime.preview(same_slice_draft, "--discovery-approval", local_only)
    assert not local.cycle_record.exists()


def test_approval_of_waiting_slice_reuses_scope_after_dependency_is_delivered(ordinary_pair):
    runtime, local, draft = ordinary_pair
    runtime.opt_in()
    path = local.source / MANIFEST
    manifest = json.loads(path.read_bytes())
    by_id = {row["id"]: row for row in manifest["slices"]}
    by_id["slice-b"]["depends_on"] = ["slice-a"]

    def update_discovery(message):
        path.write_text(json.dumps(manifest))
        git(local.source, "add", MANIFEST)
        git(local.source, "commit", "-m", message)
        *_, digest = runtime.helper.read_initiative_manifest(path, auto_waiting=True)
        draft.plan_args[draft.plan_args.index("--initiative-digest") + 1] = digest

    update_discovery("B needs A")
    waiting = runtime.preview(draft, "--review-discovery")
    assert waiting["discovery_scope"]["artifacts"] == []
    approved = runtime.issue(draft)
    flags = ("--discovery-approval", approved)
    with pytest.raises(RuntimeError, match="dependency is not delivered: slice-a"):
        runtime.preview(draft, *flags)
    assert not draft.cycle_record.exists()

    by_id["slice-a"]["state"] = "delivered"
    update_discovery("A has delivered")
    ready = runtime.preview(draft, *flags)
    assert ready["plan"]["artifacts"] == []
    assert ready["plan"]["discovery_scope_digest"] == waiting["plan"]["discovery_scope_digest"]
    refs = remote_refs(draft)
    assert runtime.register(draft, ready, *flags)["cycle_id"] == "cycle-draft"
    assert remote_refs(draft) == refs


@pytest.mark.parametrize("fault", ["duplicate-scope", "recursive-json"])
def test_discovery_approval_preflight_rejects_non_unique_or_unbounded_previews(ordinary_pair, fault):
    runtime, local, _ = ordinary_pair
    runtime.opt_in()
    flags, _ = runtime.approved_scope(local)
    if fault == "duplicate-scope":
        malformed, message = [*flags, *flags], "matching exact scope previews"
    else:
        recursive = runtime.temp / "recursive-preview.json"
        recursive.touch(mode=0o600)
        recursive.write_text("[" * 2000 + "0" + "]" * 2000)
        malformed = ["--launch-preview", str(recursive)]
        # Python versions can reject nesting in the decoder or at preview schema validation.
        message = "bounded, unique JSON|matching exact scope previews"
    with pytest.raises(RuntimeError, match=message):
        runtime.run(local.checkout, "discovery-approval", *malformed, "--preflight")
    assert not local.cycle_record.exists()


def test_same_head_and_ref_do_not_authorize_a_different_comparison_remote(ordinary_pair):
    runtime, local, _ = ordinary_pair
    runtime.opt_in()
    approval = runtime.issue(local)
    original = runtime.preview(local, "--discovery-approval", approval)["plan"]
    origin = git(local.checkout, "remote", "get-url", "origin")
    substitute = runtime.temp / "substitute.git"
    git(local.checkout, "clone", "--bare", str(local.upstream), str(substitute))
    git(local.checkout, "remote", "set-url", "upstream", str(substitute))
    current = runtime.preview(local)["plan"]
    assert git(local.checkout, "remote", "get-url", "origin") == origin
    assert original["base_head"] == current["base_head"]
    assert git(local.checkout, "rev-parse", "--abbrev-ref", "@{upstream}").strip() == "upstream/base"
    assert original["delivery_digest"] != current["delivery_digest"]
    with pytest.raises(RuntimeError, match="scope approval unavailable or changed"):
        runtime.preview(local, "--discovery-approval", approval)
    assert not local.cycle_record.exists()


def test_draft_feature_read_failure_leaves_nonempty_discovery_import_unapplied(ordinary_pair):
    runtime, local, _ = ordinary_pair
    runtime.opt_in()
    draft = same_repo_draft(runtime, local)
    changelog = "docs/specs/test/CHANGELOG.md"
    (local.source / changelog).write_text("Approved Discovery update\n")
    git(local.source, "add", changelog)
    git(local.source, "commit", "-m", "prepare imported Discovery")
    *_, digest = runtime.helper.read_initiative_manifest(local.source / MANIFEST)
    draft.plan_args[draft.plan_args.index("--initiative-digest") + 1] = digest
    approval = runtime.issue(draft)
    flags = ("--discovery-approval", approval)
    preview = runtime.preview(draft, *flags)
    assert [entry["path"] for entry in preview["plan"]["artifacts"]] == [changelog]

    pristine = git(draft.checkout, "rev-parse", "HEAD").strip()
    refs = remote_refs(draft)

    def failed_feature_lookup(root, url, ref, _env):
        assert root == draft.checkout
        assert url == "https://github.com/example/local.git"
        assert ref == "refs/heads/task-local"
        raise RuntimeError("fixture feature lookup unavailable")

    runtime.patch.setattr(runtime.helper, "github_remote_head", failed_feature_lookup)
    with pytest.raises(RuntimeError, match="fixture feature lookup unavailable"):
        runtime.register(draft, preview, *flags)
    assert git(draft.checkout, "rev-parse", "HEAD").strip() == pristine
    assert git(draft.checkout, "status", "--porcelain") == ""
    assert (draft.checkout / changelog).read_text() == "base\n"
    assert remote_refs(draft) == refs
    assert not draft.cycle_record.exists()

    observed = []

    def checked_feature_lookup(root, url, ref, env):
        observed.append(ref)
        assert git(root, "rev-parse", "HEAD").strip() == pristine
        return runtime.github_head(root, url, ref, env)

    runtime.patch.setattr(runtime.helper, "github_remote_head", checked_feature_lookup)
    assert runtime.register(draft, preview, *flags)["cycle_id"] == "cycle-local"
    assert observed == ["refs/heads/task-local"]
    assert (draft.checkout / changelog).read_text() == "Approved Discovery update\n"
    assert remote_refs(draft) == refs
