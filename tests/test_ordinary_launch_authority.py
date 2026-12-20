"""Cross-owner races at the private ordinary launch boundary."""
from dataclasses import replace
import json

import pytest

from test_discovery_approval_reuse import ordinary_pair
from test_ordinary_launch import Owner, change_source, git, move


@pytest.mark.parametrize("field", ["issuer", "service", "conversation", "operator", "challenge"])
def test_retention_compares_the_prepared_review_before_issuing_authority(ordinary_pair, field):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    member = owner.member(draft)
    selection = owner.api.proposal([member])
    prepared = owner.prepare(selection, "original")
    decision = owner.decisions["original"]
    owner.decisions["original"] = replace(decision, binding=replace(decision.binding, **{field: "other"}))
    with pytest.raises(owner.api.Hold):
        owner.api.retain(prepared, selection, [member], owner=owner)
    assert not draft.cycle_record.exists()
    assert not (runtime.home / ".local/state/dbsctr/discovery-approvals/ordinary").exists()


def test_feature_published_during_import_holds_the_exact_checkout(ordinary_pair):
    runtime, local, _ = ordinary_pair
    owner = Owner(runtime)
    name = "docs/specs/test/BACKLOG.md"
    change_source(local, name, "new terms\n")
    request = owner.approve(owner.member(local))
    original = runtime.helper.git

    def publish(root, *args, **kw):
        result = original(root, *args, **kw)
        if args[0] == "commit":
            git(root, "push", str(local.upstream), "HEAD:refs/heads/task-local")
        return result

    runtime.patch.setattr(runtime.helper, "git", publish)
    assert owner.run(request)["status"] == "uncertain"
    commit = git(local.checkout, "rev-parse", "HEAD")
    owner.writer_stopped = True
    assert owner.run(request)["status"] == "uncertain"
    assert git(local.checkout, "rev-parse", "HEAD") == commit
    assert not local.cycle_record.exists()


def test_before_effect_failure_requires_proof_of_no_write_and_fresh_turn(ordinary_pair):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    before = git(draft.checkout, "rev-parse", "HEAD")

    def interrupted(*_args, **_kwargs):
        raise OSError("no reply before cycle creation")

    with runtime.patch.context() as patch:
        patch.setattr(runtime.helper, "start_cycle", interrupted)
        assert owner.run(request)["status"] == "uncertain"
    assert owner.run(request)["status"] == "uncertain"
    owner.writer_stopped = True
    (draft.checkout / "tracked.txt").write_text("unresolved work\n")
    assert owner.run(request)["status"] == "uncertain"
    (draft.checkout / "tracked.txt").write_text("base\n")
    assert owner.run(request) == {"status": "retry_ready", "generation": 1}
    assert not draft.cycle_record.exists()
    assert git(draft.checkout, "rev-parse", "HEAD") == before
    assert owner.run(request)["status"] == "stale_generation"
    owner.outcome = "revoked"
    assert owner.run(replace(request, generation=1))["status"] == "revoked"
    assert not draft.cycle_record.exists()


def test_only_verified_completion_retires_shared_resources(ordinary_pair):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    first = owner.member(draft, resources=("shared",))
    request = owner.approve(first)
    root = draft.checkout
    task = root.with_name("second-task")
    git(root, "worktree", "add", "-b", "second-task", str(task), "origin/main")
    git(task, "branch", "--set-upstream-to", "origin/main")
    argv = draft.argv()
    argv[argv.index("--cycle-id") + 1] = "second-cycle"
    second = owner.member(replace(draft, checkout=task, plan_args=argv), writes=("other",), resources=("shared",))
    next_request = owner.approve(second, reference="second")
    original = owner.run(request)
    assert original["status"] == "registered"
    move(draft)
    floor = git(task, "rev-parse", "HEAD")
    assert owner.run(next_request)["status"] == "waiting_claim"
    assert git(task, "rev-parse", "HEAD") == floor
    # This is a provider fixture, independent of the Lifecycle status bit.
    cycle = json.loads(draft.cycle_record.read_bytes())
    cycle.update(state="completed", completed_at="2026-12-20T00:00:00Z")
    draft.cycle_record.write_text(json.dumps(cycle))
    assert owner.run(next_request)["status"] == "waiting_claim"
    owner.completed.add(("cycle-draft", cycle["initiative_approval"]["authorization_digest"]))
    assert owner.run(next_request)["status"] == "registered"
    assert owner.run(request) == original
