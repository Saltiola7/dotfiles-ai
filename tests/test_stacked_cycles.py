"""Stacked DBSCTR cycle registration and GitHub Merge Queue / Forgejo gitea-mq stack plans."""

from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "dot_local/bin/executable_dbsctrctl"

sys.path.insert(0, str(ROOT / "tests"))
import test_dbsctrctl as harness
from test_worktrunk_registration import git, task

pytest_plugins = ["test_worktrunk_registration"]


def _load_core():
    loader = importlib.machinery.SourceFileLoader("dbsctrctl_stacked_test", str(SCRIPT))
    spec = importlib.util.spec_from_file_location(
        "dbsctrctl_stacked_test", SCRIPT, loader=loader
    )
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_stack_delivery_plan_supports_github_rebase_and_forgejo_gitea_mq() -> None:
    core = _load_core()
    stacked_on = {
        "schema_version": 1,
        "parent_cycle_id": "PARENT-001",
        "parent_slice_id": "slice-a",
        "parent_branch": "dbsctr/test/PARENT-001",
        "parent_head": "a" * 40,
        "protected_base_branch": "main",
        "parent_pull_number": 42,
    }
    gh_plan = core.stack_delivery_plan("github", stacked_on)
    assert gh_plan == {
        "provider": "github",
        "merge_method": "REBASE",
        "pr_base_branch": "dbsctr/test/PARENT-001",
        "auto_retarget": True,
        "proof": "rebased_commits",
    }

    fj_plan = core.stack_delivery_plan("forgejo", stacked_on)
    assert fj_plan == {
        "provider": "forgejo",
        "queue_engine": "gitea-mq",
        "batch_max": 1,
        "merge_method": "REBASE",
        "pr_base_branch": "main",
        "dependency_pr": 42,
        "depends_on_trailer": "Depends-on: #42",
        "delete_branch_after_merge": False,
        "proof": "rebased_commits",
    }


def test_begin_stacked_on_launches_dependent_slice_on_parent_tip_before_parent_merges(
    fixture,
) -> None:
    # Build a 2-slice manifest where slice-b depends_on slice-a (slice-a is still building, not delivered).
    manifest_path = fixture.write_initiative()
    manifest = json.loads(manifest_path.read_text())
    manifest["slices"][0]["state"] = "building"
    manifest["slices"].append(
        {
            "id": "slice-b",
            "context": "test",
            "state": "ready",
            "execution_owner": "build",
            "release_group": manifest["slices"][0]["release_group"],
            "requirements": list(manifest["slices"][0]["requirements"]),
            "depends_on": ["slice-a"],
            "artifacts": list(manifest["slices"][0]["artifacts"]),
        }
    )
    manifest["release_groups"][0]["members"].append("slice-b")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    git(fixture.repo, "add", str(manifest_path.relative_to(fixture.repo)))
    git(fixture.repo, "commit", "-m", "two-slice initiative")

    remote = fixture.repo.parent / "remote.git"
    git(fixture.repo, "init", "--bare", str(remote))
    git(fixture.repo, "remote", "add", "origin", "https://github.com/example/test.git")
    git(fixture.repo, "remote", "add", "upstream", str(remote))
    git(fixture.repo, "push", "upstream", "HEAD:refs/heads/protected")

    # Create parent worktree, commit a validated parent change, and write a completed parent cycle record.
    parent_wt = task(fixture)
    git(parent_wt, "branch", "--set-upstream-to", "upstream/protected")
    plan = fixture.plan_path()
    plan_digest = hashlib.sha256(plan.read_bytes()).hexdigest()

    # Temporarily set slice-a ready in a parent launch or write parent completed cycle directly.
    (parent_wt / "parent.txt").write_text("parent work\n")
    git(parent_wt, "add", "parent.txt")
    git(parent_wt, "commit", "-m", "feat: parent commit")
    parent_head = git(parent_wt, "rev-parse", "HEAD").strip()
    parent_branch = git(parent_wt, "rev-parse", "--abbrev-ref", "HEAD").strip()
    git(parent_wt, "push", "upstream", f"HEAD:refs/heads/{parent_branch}")

    # Register a plain cycle in a scratch checkout and mark it completed on parent_wt's commit,
    # or invoke core.read_initiative_manifest +stacked_parent_slice directly and verify CLI end-to-end.
    core = _load_core()
    _, _, _, slices, _, mdigest = core.read_initiative_manifest(
        manifest_path, stacked_parent_slice="slice-a"
    )
    assert slices["slice-b"]["depends_on"] == ["slice-a"]

    # Without stacked_parent_slice, slice-b is rejected because slice-a is still building.
    without = harness.run(
        parent_wt,
        "initiative-check",
        "--manifest",
        "docs/initiatives/test/MANIFEST.json",
        "--json",
        ok=False,
    )
    assert "dependency is not delivered: slice-a" in without.stderr

    # Write a minimal valid schema-3 completed parent cycle record so --stacked-on resolves it.
    common_git = Path(git(parent_wt, "rev-parse", "--git-common-dir").strip()).resolve()
    cycles_dir = common_git / "dbsctr/cycles"
    cycles_dir.mkdir(parents=True, exist_ok=True)
    (cycles_dir / "PARENT-001.json").write_text(
        json.dumps(
            {
                "schema_version": 3,
                "cycle_id": "PARENT-001",
                "context": "test",
                "risk": "routine",
                "delivery_intent": "local",
                "state": "completed",
                "created_at": "2026-12-17T00:00:00Z",
                "completed_at": "2026-12-17T00:10:00Z",
                "worktree": {"id": "0" * 16, "branch": parent_branch},
                "git": {"head": parent_head, "branch": parent_branch},
                "commits": [{"id": parent_head, "gates": ["domain"]}],
                "gates": {},
                "evidence": {"items": {}},
                "artifact_reviews": {},
                "initiative": {"slice_id": "slice-a"},
                "delivery": {"pull_request": {"number": 77}},
            }
        )
    )

    # Create child worktree stacked on parent_wt's HEAD!
    child_wt = fixture.repo.parent / "child-stack-wt"
    git(
        fixture.repo,
        "worktree",
        "add",
        "-b",
        "dbsctr/test/CHILD-001",
        str(child_wt),
        parent_head,
    )
    git(child_wt, "branch", "--set-upstream-to", f"upstream/{parent_branch}")

    base_argv = [
        "begin",
        "--cycle-id",
        "CHILD-001",
        "--context",
        "test",
        "--risk",
        "routine",
        "--delivery-intent",
        "local",
        "--base-branch",
        "protected",
        "--stacked-on",
        "PARENT-001",
        "--plan",
        str(plan),
        "--expected-plan-digest",
        plan_digest,
        "--expected-repository",
        "example/test",
        "--initiative-manifest",
        "docs/initiatives/test/MANIFEST.json",
        "--initiative-slice",
        "slice-b",
        "--initiative-digest",
        mdigest,
    ]
    preview = harness.run(child_wt, *base_argv, "--preflight", "--json")
    prepared = json.loads(preview.stdout)
    assert prepared["plan"]["stacked_on"]["parent_cycle_id"] == "PARENT-001"
    assert prepared["plan"]["stacked_on"]["parent_head"] == parent_head
    assert prepared["plan"]["stacked_on"]["parent_pull_number"] == 77

    launched = harness.run(
        child_wt,
        *base_argv,
        "--expected-launch-digest",
        prepared["launch_digest"],
        "--approval",
        "agent-confirmed",
        "--json",
    )
    assert json.loads(launched.stdout)["cycle_id"] == "CHILD-001"
    stored = json.loads((cycles_dir / "CHILD-001.json").read_text())
    assert stored["delivery"]["stacked_on"]["parent_cycle_id"] == "PARENT-001"
    assert stored["delivery"]["stacked_on"]["parent_branch"] == parent_branch

    # Starting on a mismatched commit fails closed.
    wrong_wt = fixture.repo.parent / "wrong-stack-wt"
    git(
        fixture.repo,
        "worktree",
        "add",
        "-b",
        "dbsctr/test/WRONG-001",
        str(wrong_wt),
        "HEAD",
    )
    git(wrong_wt, "branch", "--set-upstream-to", f"upstream/{parent_branch}")
    bad = harness.run(
        wrong_wt,
        *[("WRONG-001" if x == "CHILD-001" else x) for x in base_argv],
        "--preflight",
        "--json",
        ok=False,
    )
    assert "parent cycle's tip commit" in bad.stderr
