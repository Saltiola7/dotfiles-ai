"""Typed Forgejo local Begin reuses review without a native credential or delivery."""

import importlib.machinery
import importlib.util
import json
from pathlib import Path
import shutil

import pytest

import test_dbsctrctl as harness
from test_dbsctr_forgejo_identity import IDENTITY, manifest, write_manifest
from test_discovery_approval_reuse import Fixture, NO_APPROVAL, Route, remote_refs
from test_worktrunk_registration import git


@pytest.mark.parametrize("reviewed", [False, True])
def test_typed_forgejo_begin_reuses_review_for_local_only_cycle(tmp_path, monkeypatch, capsys, reviewed):
    loader = importlib.machinery.SourceFileLoader("forgejo_discovery_approval_cli", str(harness.SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    helper = importlib.util.module_from_spec(spec)
    loader.exec_module(helper)
    runtime = Fixture(tmp_path, monkeypatch, capsys, helper)
    runtime.opt_in()

    # The launcher still validates actual Git remote metadata. Only that local
    # inspection and the disposable comparison transport are permitted here.
    executable = shutil.which("git")
    assert executable
    monkeypatch.setattr(helper, "_forgejo_tools", lambda: (executable, str(Path(executable).parent)))
    local_metadata = helper._forgejo_run

    def read_metadata(command, **options):
        assert command[0] == executable and command[1] in {"config", "remote"}
        return local_metadata(command, **options)

    monkeypatch.setattr(helper, "_forgejo_run", read_metadata)
    for name in ("github_environment", "fetch_github_branch", "github_remote_head", "deliver_draft_pr",
                 "_forgejo_systemd_password", "_forgejo_security_lookup", "initiative_managed_service"):
        monkeypatch.setattr(helper, name, runtime.unexpected_effect)

    case = harness.DbsctrctlTest()
    case.setUp()
    try:
        source = case.repo
        approved_manifest = write_manifest(source, manifest())
        relative_manifest = approved_manifest.relative_to(source).as_posix()
        git(source, "add", relative_manifest)
        git(source, "commit", "-m", "reviewed Forgejo authority")
        upstream = tmp_path / "forgejo.git"
        git(source, "init", "--bare", str(upstream))
        git(source, "push", str(upstream), "HEAD:refs/heads/main")
        git(source, "remote", "add", "origin", f"{IDENTITY['origin']}/{IDENTITY['repository']}.git")
        git(source, "fetch", str(upstream), "refs/heads/main:refs/remotes/origin/main")
        checkout = tmp_path / "forgejo-task"
        git(source, "worktree", "add", "-b", "forgejo-task", str(checkout), "refs/remotes/origin/main")
        git(checkout, "branch", "--set-upstream-to=origin/main")

        comparisons = []

        def compare(root, remote, identity, branch, account, credential_source):
            assert (root, remote, identity, branch, account, credential_source) == (
                checkout, "origin", IDENTITY, "main", "fixture-user", "systemd")
            comparisons.append(branch)
            git(root, "fetch", str(upstream), "refs/heads/main:refs/remotes/origin/main")
            return git(root, "rev-parse", "refs/remotes/origin/main").strip()

        monkeypatch.setattr(helper, "fetch_forgejo_branch", compare)
        receipt = helper.initiative_receipt(approved_manifest, "local", source)
        plan = case.plan_path()
        route = Route(checkout, upstream, "main", plan, [
            "begin", "--cycle-id", "cycle-1", "--context", "test", "--risk", "routine",
            "--delivery-intent", "local", "--plan", str(plan), "--base-branch", "main",
            "--forge-provider", "forgejo", "--forge-origin", IDENTITY["origin"],
            "--forge-repository", IDENTITY["repository"], "--forge-account", "fixture-user",
            "--forge-credential-source", "systemd",
            "--initiative-manifest", relative_manifest, "--initiative-source", str(source),
            "--initiative-slice", "local", "--initiative-digest", receipt["manifest_digest"],
            "--expected-plan-digest", NO_APPROVAL, "--expected-repository-json", json.dumps(IDENTITY),
        ], case.record_path(), source)

        before = remote_refs(route)
        if reviewed:
            from test_ordinary_launch import Owner
            owner = Owner(runtime)
            monkeypatch.setattr(owner, "unpublished", lambda _, ref: ref == "refs/heads/forgejo-task", raising=False)
            request = owner.approve(owner.member(route))
            assert owner.run(request)["cycle_id"] == "cycle-1"
        else:
            saved = runtime.issue(route)
            flags = ("--discovery-approval", saved)
            preview = runtime.preview(route, *flags)
            assert preview["plan"]["repository"] == IDENTITY
            assert preview["plan"]["delivery_intent"] == "local"
            assert runtime.register(route, preview, *flags)["cycle_id"] == "cycle-1"
        record = helper.read_cycle_record(checkout, route.cycle_record)
        assert record["schema_version"] == 6
        assert record["delivery"]["mode"] == "local_only"
        assert record["delivery"]["forge"] == {**IDENTITY, "account": "fixture-user", "credential_source": "systemd"}
        if reviewed:
            assert record["initiative_approval"]["method"] == "reviewed_launch"
        else:
            assert record["initiative_approval"]["method"] == "discovery_reuse"
            assert record["initiative_approval"]["launch_digest"] == preview["launch_digest"]
        assert record["runtime"] == {"adapters": {}}
        assert "pull_request" not in record["delivery"]
        assert not (case.git_common / "dbsctr/integration/links/birth").exists()
        assert comparisons and all(branch == "main" for branch in comparisons)
        assert remote_refs(route) == before

        comparison_count = len(comparisons)
        runtime.run(checkout, "raise-risk", "--to", "elevated", "--reason", "fixture scope risk",
                    "--plan", str(plan))
        current = helper.read_cycle_record(checkout, route.cycle_record)
        assert helper.read_cycle_record(checkout, route.cycle_record, historical=True) == current
        assert current["risk"] == "elevated"
        assert [(item["from"], item["to"]) for item in current["risk_history"]] == [("routine", "elevated")]
        assert current["initiative_approval"] == record["initiative_approval"]
        assert current["delivery"] == record["delivery"]
        assert current["gates"] == record["gates"]
        assert current["applicability_plan"] == record["applicability_plan"]
        assert len(comparisons) == comparison_count
        assert remote_refs(route) == before
    finally:
        case.tearDown()
