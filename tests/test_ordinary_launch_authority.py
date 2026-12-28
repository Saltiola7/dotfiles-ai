"""Cross-owner races at the private ordinary launch boundary."""
from dataclasses import replace
import json
import sqlite3
from types import SimpleNamespace

import pytest

from test_discovery_approval_reuse import ordinary_pair
from test_ordinary_launch import Owner, change_source, git, move


def journal_store(owner, draft):
    return owner.api.l.Custody(owner.helper.common_git_dir(draft.checkout).resolve())


def assert_managed_hold(api, store, error):
    auto = api.service.InitiativeService._reserve_guard(SimpleNamespace(custody=store), "a" * 64, "slice-b")
    for guard in (api.batch.claim_lock(store), auto):
        with pytest.raises(error, match="ordinary_launch"), guard:
            pytest.fail("managed writer entered without a verified clear claim inventory")


@pytest.mark.parametrize("stage", ["directory", "anchor"])
def test_interrupted_journal_setup_needs_a_verified_ordinary_claim(ordinary_pair, stage):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    store = journal_store(owner, draft)
    child = owner.api.l.Custody(store.common)
    child.directory = store.directory / "ordinary-launch"
    store._directory(child.directory, True)
    if stage == "anchor":
        owner.api.service.open_execution(child, create=True)
    prior = {p: (p.stat().st_ino, p.read_bytes()) for p in child.directory.iterdir()}
    with owner.api.batch.claim_lock(store):
        assert not list(owner.api.pending(store))
    owner.outcome = "revoked"
    assert owner.run(request)["status"] == "revoked"
    assert prior == {p: (p.stat().st_ino, p.read_bytes()) for p in child.directory.iterdir()}
    owner.outcome = "verified"
    result = owner.run(request)
    assert result["status"] == "registered" and owner.run(request) == result
    assert all(p.stat().st_ino == inode for p, (inode, _) in prior.items())
    assert len(list(owner.api.pending(store))) == 1


def test_failed_first_anchor_write_never_exposes_an_unanchored_database(ordinary_pair):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    store = journal_store(owner, draft)
    write = owner.api.l.Custody._write

    def interrupt(self, path, raw):
        if path.name == "initiative-execution.json":
            raise OSError("interrupted anchor publication")
        return write(self, path, raw)

    with runtime.patch.context() as patch:
        patch.setattr(owner.api.l.Custody, "_write", interrupt)
        assert owner.run(request)["status"] == "review_unavailable"
    assert not draft.cycle_record.exists() and not owner.operations
    assert not (store.directory / "ordinary-launch").exists()
    with owner.api.batch.claim_lock(store):
        assert not list(owner.api.pending(store))
    assert owner.run(request)["status"] == "registered"


@pytest.mark.parametrize("damage", ["missing_anchor", "replaced_db", "missing_db", "lost_table", "corrupt", "dangling"])
def test_ambiguous_journal_never_adopts_or_replaces_history(ordinary_pair, damage):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    store = journal_store(owner, draft)
    directory = store.directory / "ordinary-launch"
    db = directory / "initiative-execution.sqlite"
    before = git(draft.checkout, "rev-parse", "HEAD")
    move(draft)

    def wait(*_):
        raise owner.api.Hold("waiting_dependency")

    with runtime.patch.context() as patch:
        patch.setattr(owner, "permits", wait)
        assert owner.run(request)["status"] == "waiting_dependency"
    if damage == "missing_anchor":
        (directory / "initiative-execution.json").unlink()
    elif damage == "corrupt":
        db.write_bytes(b"invalid database")
    elif damage == "lost_table":
        with owner.api._journal(store)._connect(write=True) as connection:
            connection.execute("DROP TABLE ordinary_event")
    elif damage == "dangling":
        directory.rename(directory.with_suffix(".saved"))
        directory.symlink_to("missing")
    else:
        saved = db.with_suffix(".saved")
        db.rename(saved)
        if damage == "replaced_db":
            db.write_bytes(saved.read_bytes())
            db.chmod(0o600)
    prior = {p: (p.stat().st_ino, p.read_bytes()) for p in directory.glob("*")}
    assert_managed_hold(owner.api, store, owner.api.core.Unavailable)
    args = runtime.helper.parser().parse_args(draft.argv())
    with pytest.raises(owner.api.core.Unavailable, match="ordinary_launch_journal_unavailable"):
        with runtime.helper.registration_lock(draft.checkout, args):
            pytest.fail("ordinary Begin entered with an unverifiable claim inventory")
    assert owner.run(replace(request, generation=1))["status"] == "review_unavailable"
    assert prior == {p: (p.stat().st_ino, p.read_bytes()) for p in directory.glob("*")}
    assert not draft.cycle_record.exists() and git(draft.checkout, "rev-parse", "HEAD") == before


@pytest.mark.parametrize("failure", ["before_claim", "after_advance", "after_registration"])
def test_sqlite_failures_hold_and_reconcile_without_replay(ordinary_pair, failure):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    store = journal_store(owner, draft)
    before = git(draft.checkout, "rev-parse", "HEAD")
    target = move(draft)
    save = owner.api.Turn.save

    def fail_write(self, status, **fields):
        if ((failure == "before_claim" and not self.event)
                or (failure == "after_advance" and status == "preparing" and fields.get("head") == target)
                or (failure == "after_registration" and status == "registered")):
            raise sqlite3.OperationalError("lost journal write")
        return save(self, status, **fields)

    with runtime.patch.context() as patch:
        patch.setattr(owner.api.Turn, "save", fail_write)
        result = owner.run(request)
    if failure == "before_claim":
        assert result == {"status": "review_unavailable"}
        assert not owner.operations and git(draft.checkout, "rev-parse", "HEAD") == before
        assert not draft.cycle_record.exists()
    else:
        assert result == {"status": "uncertain"}
        assert git(draft.checkout, "rev-parse", "HEAD") == target
        assert_managed_hold(owner.api, store, owner.api.core.Conflict)
        if failure == "after_advance":
            assert not draft.cycle_record.exists()
            assert owner.run(request) == {"status": "waiting_base", "generation": 1, "observed": target}
            request = replace(request, generation=1)
        else:
            assert draft.cycle_record.exists()
            runtime.patch.setattr(runtime.helper, "start_cycle", runtime.unexpected_effect)
    result = owner.run(request)
    assert result["status"] == "registered" and owner.run(request) == result
    assert owner.operations.count("advance") == owner.operations.count("register") == 1
    assert list(draft.cycle_record.parent.glob("*.json")) == [draft.cycle_record]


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
    store = journal_store(owner, draft)
    assert owner.run(request) == original
    assert_managed_hold(owner.api, store, owner.api.core.Conflict)
    owner.completed.add(("cycle-draft", cycle["initiative_approval"]["authorization_digest"]))
    assert owner.run(request) == original
    with owner.api.batch.claim_lock(store):
        assert not list(owner.api.pending(store))
    assert owner.run(next_request)["status"] == "registered"
    assert owner.run(request) == original


def test_disjoint_ordinary_registration_cannot_use_a_draft_slot(ordinary_pair, monkeypatch):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    batch = owner.api.batch
    worker = {"plan": {"cycle_id": "another", "checkout": {"branch": "another"}},
              "checkout": "/another", "shared_resources": [], "write_set": ["unrelated"]}
    monkeypatch.setattr(batch, "retained_workers", lambda store: [("a" * 64, "other", worker)])
    monkeypatch.setattr(batch, "settled_claim", lambda *_: False)
    assert owner.run(request)["status"] == "waiting_claim"
    assert not draft.cycle_record.exists()
    monkeypatch.setattr(batch, "settled_claim", lambda *_: True)
    assert owner.run(request)["status"] == "registered"
