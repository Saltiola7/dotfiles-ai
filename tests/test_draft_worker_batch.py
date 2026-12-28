"""Recover a three-worker handoff using actual private grants and SQLite journals."""
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from pathlib import Path
import json
import os
import random
import sqlite3
import subprocess
import sys
from threading import Event, current_thread
from types import SimpleNamespace

import pytest

from test_integration_initiative_authority import APPROVED_AT, NOW, EXPIRES, SELECTED, binding, manifest, oid, selected_snapshot, l
from test_initiative_managed_registration import HeldWriter, Registration, ic, Provider
from test_initiative_local_launch import launch
from test_initiative_service import managed as enrolled
from integration_coordinator import draft_worker_batch as batch, initiative_opencode as native


def claim_tree(root, size):
    directory = root / "docs/initiatives/test/claims"
    directory.mkdir(parents=True)
    keys = ["slice" if i == 1 else f"slice-{i}" for i in range(size)]
    random.Random(size).shuffle(keys)
    spec = {key: {**selection()["first"], "write_set": [f"docs/specs/test/changelog.d/{key}.md"],
                  "shared_resources": [key]} for key in keys}
    for key, entry in spec.items():
        (directory / f"{key}.json").write_text(json.dumps(entry, sort_keys=key.endswith("0")))

    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                        *args], text=True, cwd=root).strip()
    git("init", "-q")
    git("add", "docs")
    git("commit", "-qm", "ordered claims", "--allow-empty")
    return directory, spec, git


@pytest.mark.parametrize("size", [0, 1, 50, 64, 65])
def test_claim_directory_matches_map_and_excludes_collisions(tmp_path, size):
    directory, spec, git = claim_tree(tmp_path, size)
    if not 1 <= size <= 64:
        with pytest.raises(ValueError):
            batch.directory_claims(tmp_path, directory)
        return
    commit, result = batch.directory_claims(tmp_path, directory)
    assert commit == git("rev-parse", "HEAD")
    assert list(result) == sorted(spec)
    assert result == batch.claims(json.loads(json.dumps(spec)))
    if size == 50:
        fragments = tmp_path / "docs/specs/test/changelog.d"
        fragments.mkdir(parents=True)
        for key, claim in result.items():
            (tmp_path / claim["write_set"][0]).write_text(f"Outcome for {key}.\n")
        git("add", "docs/specs")
        assert len(git("diff", "--cached", "--name-only").splitlines()) == 50
        for override in ({"shared_resources": ["slice-2"]}, {"write_set": ["docs/specs/test/changelog.d"]}):
            with pytest.raises(ValueError, match="overlap"):
                batch.claims({**result, "slice": {**result["slice"], **override}})


def test_claim_directory_byte_limit_is_shared_across_entries(tmp_path):
    directory, spec, git = claim_tree(tmp_path, 2)
    for entry in directory.iterdir():
        entry.write_bytes(entry.read_bytes().ljust(batch.CLAIMS_LIMIT // 2))
    git("commit", "-qam", "exact raw limit")
    assert batch.directory_claims(tmp_path, directory)[1] == spec
    with (directory / "slice.json").open("ab") as stream:
        stream.write(b" ")
    git("commit", "-qam", "one byte over")
    with pytest.raises(ValueError):
        batch.directory_claims(tmp_path, directory)


@pytest.mark.parametrize("problem", ["absent", "extra", "nested", "alias", "link", "hardlink", "fifo", "index",
                                     "duplicate", "oversize", "map_limit", "not_object", "bad_utf8"])
def test_rejects_unstable_or_invalid_claim_inventory(tmp_path, problem):
    directory, spec, git = claim_tree(tmp_path, 1)
    entry = directory / "slice-0.json"
    if problem == "absent":
        entry.unlink()
    elif problem == "extra":
        (directory / ".hidden").touch()
    elif problem == "nested":
        (directory / "nested").mkdir()
    elif problem == "alias":
        entry.rename(directory / "Slice-0.json")
    elif problem == "link":
        entry.rename(tmp_path / "outside")
        entry.symlink_to(tmp_path / "outside")
    elif problem == "hardlink":
        (tmp_path / "outside").hardlink_to(entry)
    elif problem == "fifo":
        entry.unlink()
        os.mkfifo(entry)
    elif problem == "index":
        git("rm", "--cached", str(entry))
    else:
        if problem == "oversize":
            entry.write_bytes(entry.read_bytes().ljust(256 * 1024 + 1))
        elif problem == "map_limit":
            claim = spec["slice-0"]
            claim["shared_resources"] = [str(i).ljust(128, "a") for i in range(1999)] + ["x" * 64]
            raw = json.dumps(claim, separators=(",", ":")).encode()
            claim["shared_resources"].append("z" * (256 * 1024 - len(raw) - 3))
            raw = json.dumps(claim, separators=(",", ":")).encode()
            assert len(raw) == 256 * 1024
            batch.claims({"slice-0": claim})
            entry.write_bytes(raw)
        else:
            entry.write_bytes({"duplicate": b'{"value":{"a":1,"a":2}}', "not_object": b"[]",
                               "bad_utf8": b"\xff"}[problem])
        git("commit", "-qam", "invalid input")
    with pytest.raises(ValueError):
        batch.directory_claims(tmp_path, directory)


def selection():
    return {key: {"write_set": ["src/" + key], "agent": "build", "model": "fixture/model", "variant": "medium",
                  "shared_resources": [key]} for key in SELECTED}


@pytest.mark.parametrize("path", ("src", "src/first/file", "SRC/FIRST", ".git/config", "a/../other"))
def test_rejects_ambiguous_authority(path):
    spec = selection()
    spec["second"]["write_set"] = [path]
    with pytest.raises(ValueError):
        batch.claims(spec)


class Fixture:
    grant: str
    terminal_delivery: Callable

    def __init__(self, directory):
        self.custody = l.Custody(directory)
        self.raw = manifest()
        for row in self.raw["slices"]:
            row["depends_on"] = []
        self.recipe_value = SimpleNamespace(authority_checkout=directory, writer_agent="build", forgejo=None)
        self.provider = Provider()
        self.workers = {}
        self.registrars = {}

    def recipe(self):
        return self.recipe_value

    def operator_identity(self):
        return "fixture"

    def draft_only(self):
        return False

    def adopt(self, graph):
        return None

    def require_routes(self, workers):
        return None

    def require_worker_selection(self, selected):
        # This offline writer exercises an already approved fixture wave.
        assert selected

    def qualify(self):
        return None

    def binding(self, _recipe):
        return binding()

    def committed_scope(self, _recipe, keys):
        return selected_snapshot(self.raw, selected=keys)

    def preview_slice(self, recipe, key):
        return recipe.authority_checkout / key, {"source_commit": oid("approved"), "cycle_id": key,
                                                "checkout": {"branch": key}}

    def launch(self, grant, graph, key):
        worker = graph["workers"][key]
        return ic.Launch(l.digest(worker), oid("base"), worker["checkout"], key, "build")

    def worker_writer(self, item):
        key = item["plan"]["cycle_id"]
        if key not in self.workers:
            store = batch.journal(self.custody, self.grant, key)
            self.workers[key] = HeldWriter(store)
            self.registrars[key] = Registration(self.workers[key])
        return self.workers[key]

    def register(self, activation, controller):
        self.registrars[activation.slice_id].register(activation, controller)

    def observed(self, activation):
        return self.registrars[activation.slice_id].observed(activation)

    @contextmanager
    def require_release(self, activation):
        with self.registrars[activation.slice_id].require_release(activation) as receipt:
            yield receipt

    def prior_delivery(self, *unused):
        return False


@pytest.mark.parametrize("alias", ["cycle", "checkout", "branch", "import", "write", "resource"])
def test_reject_overlapping_projected_workers_before_acceptance(tmp_path, alias):
    class Projected(Fixture):
        def preview_slice(self, recipe, key):
            directory, plan = super().preview_slice(recipe, key)
            if alias == "cycle":
                plan["cycle_id"] = "shared"
            if alias == "checkout":
                directory = recipe.authority_checkout / "shared"
            if alias == "branch":
                plan["checkout"]["branch"] = "shared"
            if alias == "import" or alias == "write" and key == "first":
                plan["artifacts"] = [{"path": "docs/Generated.md"}]
            return directory, plan

    spec = selection()
    if alias == "write":
        spec["second"]["write_set"] = ["DOCS"]
    if alias == "resource":
        spec["second"]["shared_resources"] = ["first"]
    runtime = Projected(tmp_path)
    with pytest.raises(ValueError, match="overlapping"):
        batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    assert not runtime.custody.directory.exists()


def test_one_receipt_recovers_three_distinct_sessions_then_observes_after_revocation(tmp_path):
    fixture, spec = Fixture(tmp_path), selection()
    review = batch.prepare(fixture, spec, APPROVED_AT, EXPIRES)
    assert not fixture.custody.directory.exists()
    assert review["proposal"]["allowed_operations"] == ["launch"]
    changed = selection()
    changed["second"]["model"] = "fixture/other"
    with pytest.raises(ValueError, match="approval changed"):
        batch.accept(fixture, changed, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    grant = fixture.grant = batch.accept(fixture, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    first = batch.build(fixture, grant, lambda: NOW)
    assert {item["state"] for item in first.values()} == {"release_accepted"}
    assert len({item["session_id"] for item in first.values()}) == 3
    for writer in fixture.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    for _ in range(2):
        result = batch.build(fixture, grant, lambda: NOW)
        assert {item["state"] for item in result.values()} == {"dispatched"}
    assert all(len(writer.created) == len(writer.release_calls) == 1 for writer in fixture.workers.values())
    batch.authority.revoke_grant(fixture.custody, grant, reason_digest="f" * 64, revoked_at=NOW)
    stopped = batch.build(fixture, grant, lambda: NOW)
    assert all(row["state"] == "dispatched" and row["reason"] == "initiative_grant_revoked"
               for row in stopped.values())
    assert all(len(writer.release_calls) == 1 for writer in fixture.workers.values())


def test_model_readback_mismatch_stops_before_dispatch():
    class Transport:
        def request(self, method, path, payload):
            return native.Response(200, {"data": {"model": {"providerID": "fixture", "id": "wrong"}}})
    with pytest.raises(batch.core.Ambiguous, match="native_model_unproved"):
        batch.RoutedTransport(Transport(), "build", "fixture/expected", "medium").request("GET", "/api/session/ses_abc")


@pytest.mark.parametrize("wrong", ("agent", "variant", "absent"))
def test_create_and_resume_require_exact_agent_and_model_ref(wrong):
    class Transport:
        def request(self, method, path, payload):
            if method == "POST":
                assert payload["agent"] == "build-claude"
                assert payload["model"] == {"providerID": "vertex", "id": "opus", "variant": "medium"}
                self.session = payload
            return native.Response(200, {"data": self.session})
    transport = Transport()
    writer = batch.RoutedTransport(transport, "build-claude", "vertex/opus", "medium")
    writer.request("POST", "/api/session", {"agent": "build-claude"})
    writer.request("GET", "/api/session/ses_exact")
    transport.session = {**transport.session, "model": dict(transport.session["model"])}
    if wrong == "agent":
        transport.session["agent"] = "plan"
    elif wrong == "variant":
        transport.session["model"]["variant"] = "low"
    else:
        del transport.session["model"]["variant"]
    with pytest.raises(batch.core.Ambiguous):
        writer.request("GET", "/api/session/ses_exact")


@pytest.mark.parametrize("disjoint", [False, True])
def test_singleton_grants_wait_for_terminal_delivery_even_if_disjoint(tmp_path, disjoint):
    fixture, spec = Fixture(tmp_path), selection()
    first = {"first": spec["first"]}
    second = {"independent": spec["independent"]} if disjoint else {"second": spec["first"]}
    def accept(s):
        digest = batch.prepare(fixture, s, APPROVED_AT, EXPIRES)["approval_digest"]
        return batch.accept(fixture, s, APPROVED_AT, EXPIRES, digest, lambda: NOW)
    fixture.grant = accept(first)
    batch.build(fixture, fixture.grant, lambda: NOW)
    with pytest.raises(ValueError, match="retained worker claims"):
        accept(second)
    writer = fixture.workers["first"]
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    batch.build(fixture, fixture.grant, lambda: NOW)
    fixture.terminal_delivery = lambda act, worker: False
    with pytest.raises(ValueError, match="retained worker claims"):
        accept(second)
    fixture.terminal_delivery = lambda act, worker: act == writer.created[0] and worker["plan"]["cycle_id"] == "first"
    later = accept(second)
    assert later != fixture.grant
    fixture.grant = later
    assert batch.build(fixture, later, lambda: NOW)[next(iter(second))]["state"] == "release_accepted"


class SupervisedFallback(Fixture):
    def preview_slice(self, recipe, key):
        return super().preview_slice(recipe, "fallback-" + key)

    def launch(self, grant, graph, key):
        return replace(super().launch(grant, graph, key), cycle_id=graph["workers"][key]["plan"]["cycle_id"])

    def worker_writer(self, item):
        return super().worker_writer({"plan": {"cycle_id": item["plan"]["cycle_id"].removeprefix("fallback-")}})

    def accept_fallback(self):
        spec = {"first": {**selection()["first"], "write_set": ["src/fallback"], "shared_resources": ["fallback"]}}
        review = batch.prepare(self, spec, APPROVED_AT, EXPIRES)
        return batch.accept(self, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)


def test_revoked_wave_before_first_build_allows_disjoint_supervised_fallback(tmp_path, monkeypatch):
    from test_worker_continuation import approved_wave

    wave = approved_wave(tmp_path, monkeypatch)
    custody, grant = wave.custody, wave.grant
    original = batch.authority.read_grant(custody, grant)
    later = SupervisedFallback(tmp_path)
    with pytest.raises(ValueError, match="retained worker claims"):
        later.accept_fallback()

    batch.authority.revoke_grant(custody, grant, reason_digest="f" * 64, revoked_at=NOW)
    with batch.claim_lock(custody, ordinary=True):
        batch.require_idle(custody, None, cycle_id="ordinary-fallback")
        with pytest.raises(batch.core.Conflict, match="retained worker claims"):
            batch.require_idle(custody, None, cycle_id="first")
    later.grant = later.accept_fallback()
    assert batch.build(later, later.grant, lambda: NOW)["first"]["state"] == "release_accepted"
    assert batch.authority.read_grant(custody, grant) == original
    assert {row["reason"] for row in batch.build(wave, grant, lambda: NOW).values()} == {"initiative_grant_revoked"}
    assert not wave.workers
    assert all(batch.journal(custody, grant, key).execution(grant, key) is None for key in selection())


@pytest.mark.parametrize("attempted_create", [False, True], ids=["crash-after-claim", "lost-create-reply"])
def test_revoked_wave_holds_uncertain_member_but_clears_unused_siblings(tmp_path, monkeypatch, attempted_create):
    from test_worker_continuation import approved_wave

    wave = approved_wave(tmp_path, monkeypatch)
    custody, grant = wave.custody, wave.grant
    graph = batch.read_graph(wave, grant)
    writer = wave.worker_writer(graph["workers"]["first"])

    def uncertain_create(activation):
        if attempted_create:
            create(activation)
        raise batch.core.Ambiguous("fixture_lost_create_reply")

    create = writer.create_session
    with monkeypatch.context() as patch:
        patch.setattr(writer, "create_session", uncertain_create)
        assert batch.build(wave, grant, lambda: NOW)["first"]["state"] == "uncertain"
    claimed = writer.store.execution(grant, "first")
    assert claimed.state == "session_claimed"
    assert set(wave.workers) == {"first"}

    batch.authority.revoke_grant(custody, grant, reason_digest="f" * 64, revoked_at=NOW)
    with batch.claim_lock(custody, ordinary=True):
        assert not batch.settled_claim(custody, grant, "first", graph["workers"]["first"], lambda *_: True)
        for key in ("independent", "second"):
            assert batch.settled_claim(custody, grant, key, graph["workers"][key], None)
        with pytest.raises(batch.core.Conflict, match="retained worker claims"):
            batch.require_idle(custody, None, cycle_id="ordinary-fallback")
    with pytest.raises(ValueError, match="retained worker claims"):
        SupervisedFallback(tmp_path).accept_fallback()
    assert writer.store.execution(grant, "first") == claimed
    assert len(writer.created) == int(attempted_create)


@pytest.mark.parametrize("evidence", ["expired", "permission_lost", "legacy", "wrong_revocation",
                                      "missing_confirmation", "missing_anchor", "missing_event",
                                      "orphan_event", "reserved", "superseded"])
def test_disjoint_fallback_requires_unambiguous_unused_wave_evidence(tmp_path, monkeypatch, evidence):
    from test_worker_continuation import Wave, approved_wave

    if evidence == "legacy":
        wave = Fixture(tmp_path)
        digest = batch.prepare(wave, selection(), APPROVED_AT, EXPIRES)["approval_digest"]
        wave.grant = batch.accept(wave, selection(), APPROVED_AT, EXPIRES, digest, lambda: NOW)
    else:
        wave = approved_wave(tmp_path, monkeypatch)
    custody, grant = wave.custody, wave.grant
    key = "first"
    store = batch.journal(custody, grant, key)
    if evidence == "wrong_revocation":
        # Valid revocation object bound to a different grant under this link.
        digest = custody.write("initiative_revocation", {"grant_digest": "e" * 64, "reason_digest": "f" * 64,
                                                        "revoked_at": NOW})
        custody.link("initiative_revocation", grant, digest)

    if evidence == "missing_confirmation":
        (store.path.parent.parent / "confirmation.json").unlink()
    elif evidence == "missing_anchor":
        store.path.with_suffix(".json").unlink()
    elif evidence == "missing_event":
        with store._connect(write=True) as db:
            db.execute("DROP TABLE event")
    elif evidence in {"orphan_event", "reserved", "superseded"}:
        # Seed the claim at the controller boundary, as if a prior tick had
        # crashed there. Corrupt only the cursor for the orphan-event case.
        proposal, scope = batch.authority.read_grant(custody, grant)
        approval = batch.authority.CustodyAuthority._review(grant, proposal, scope, None)
        graph = batch.read_retained_graph(custody, grant)
        activation = ic.Activation.from_launch(approval, key, wave.launch(grant, graph, key), managed=True)
        assert store._reserve(activation)
        if evidence == "orphan_event":
            db = sqlite3.connect(store.path)
            try:
                db.execute("PRAGMA foreign_keys = OFF")
                db.execute("DELETE FROM activation")
                db.commit()
            finally:
                db.close()
        elif evidence == "superseded":
            assert store._append(store.execution(grant, key), "superseded", reason="fixture_reprepare")
    elif evidence == "expired":
        assert {row["state"] for row in batch.build(wave, grant, lambda: EXPIRES).values()} == {"blocked"}
    elif evidence == "permission_lost":
        assert isinstance(wave, Wave)
        wave.capacity += 1
        assert {row["state"] for row in batch.build(wave, grant, lambda: NOW).values()} == {"blocked"}

    if evidence not in {"expired", "permission_lost", "wrong_revocation"}:
        batch.authority.revoke_grant(custody, grant, reason_digest="f" * 64, revoked_at=NOW)
    with pytest.raises((ValueError, OSError, batch.core.Unavailable)):
        SupervisedFallback(tmp_path).accept_fallback()


def test_dispatched_wave_with_missing_event_table_blocks_disjoint_fallback(tmp_path, monkeypatch):
    from test_worker_continuation import approved_wave

    wave = approved_wave(tmp_path, monkeypatch, capacity=3)
    custody, grant = wave.custody, wave.grant
    batch.build(wave, grant, lambda: NOW)
    for writer in wave.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    wave.receipts = dict.fromkeys(selection(), "a" * 64)
    assert {row["state"] for row in batch.build(wave, grant, lambda: NOW).values()} == {"published"}
    batch.authority.revoke_grant(custody, grant, reason_digest="f" * 64, revoked_at=NOW)
    later = SupervisedFallback(tmp_path)
    later.terminal_delivery = lambda activation, worker: wave.terminal_evidence(activation, worker) == "a" * 64
    with batch.claim_lock(custody, ordinary=True):
        batch.require_idle(custody, later.terminal_delivery, cycle_id="fallback-first")

    store = batch.journal(custody, grant, "first")
    with store._connect(write=True) as db:
        db.execute("DROP TABLE event")
    execution = store.execution(grant, "first")
    assert execution.state == "dispatched"
    assert store.result(execution.activation) == ("published", "a" * 64)
    with pytest.raises(batch.core.Unavailable, match="initiative_execution_journal_unavailable"):
        later.accept_fallback()


@pytest.mark.parametrize("later_state", ["unreserved", "reserved", "session_claimed"])
def test_foreign_wave_result_conflict_holds_later_serial_grant(tmp_path, monkeypatch, later_state):
    from test_worker_continuation import approved_wave

    wave = approved_wave(tmp_path, monkeypatch, capacity=3)
    batch.build(wave, wave.grant, lambda: NOW)
    for writer in wave.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    wave.receipts = dict.fromkeys(selection(), "a" * 64)
    assert {row["state"] for row in batch.build(wave, wave.grant, lambda: NOW).values()} == {"published"}

    class Later(Fixture):
        def preview_slice(self, recipe, key):
            return super().preview_slice(recipe, "later-" + key)

        def worker_writer(self, item):
            return writer

    later = Later(tmp_path)
    later.terminal_delivery = lambda activation, worker: wave.receipts[activation.slice_id] == "a" * 64
    key = "first"
    spec = {key: {**selection()[key], "write_set": ["src/later"], "shared_resources": ["later"]}}
    review = batch.prepare(later, spec, APPROVED_AT, EXPIRES)
    later.grant = batch.accept(later, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    store = batch.journal(later.custody, later.grant, key)
    writer = HeldWriter(store)
    later.registrars[key] = Registration(writer)
    if later_state != "unreserved":
        proposal, scope = batch.authority.read_grant(later.custody, later.grant)
        approval = batch.authority.CustodyAuthority._review(later.grant, proposal, scope, None)
        activation = ic.Activation.from_launch(approval, key, later.launch(later.grant, review["graph"], key), managed=True)
        assert store._reserve(activation)
        if later_state == "session_claimed":
            assert store._append(store.execution(later.grant, key), "session_claimed")
            writer.create_session(activation)
    before = store.execution(later.grant, key)
    wave.receipts[key] = "b" * 64
    assert batch.build(wave, wave.grant, lambda: NOW)[key]["reason"] == "worker_result_conflict"
    # The later runtime cannot dismiss a durable conflict by trusting a new
    # read of the publication.
    later.terminal_delivery = lambda activation, worker: True
    launches = []
    launch = later.launch

    def preflight(*args):
        launches.append(args)
        return launch(*args)

    monkeypatch.setattr(later, "launch", preflight)
    report = batch.build(later, later.grant, lambda: NOW)[key]
    if later_state == "session_claimed":
        assert store.execution(later.grant, key).state == "session_ready"
        assert writer.created == [activation]
        assert not writer.prompted
    else:
        assert store.execution(later.grant, key) == before
        assert not writer.created
    assert report == {"state": "blocked", "reason": "worker_result_conflict"}
    assert not launches


@pytest.mark.parametrize("reader", ["resume", "reopened"])
def test_auto_result_commit_serializes_with_serial_draft_issue(enrolled, monkeypatch, reader):
    from test_worker_continuation import Terminal, Wave, WaveRegistrations, WaveWriters, seed

    custody, path, recipe, _, _, build = enrolled
    keys = ("first", "independent")
    original_plan = recipe["slices"]["independent"]
    recipe.update(schema_version=6, workers={key: selection()[key] for key in keys},
                  slices={key: dict(original_plan, branch="dbsctr/auto-" + key, cycle_id="auto-" + key) for key in keys})
    path.write_text(json.dumps(recipe))
    writers = {key: HeldWriter(None) for key in keys}
    registrations = {key: Registration(writer) for key, writer in writers.items()}
    auto = build(lambda store: WaveWriters(writers), registration=WaveRegistrations(registrations))
    auto.preflight = lambda r, g, k: ic.Launch(l.digest(k), oid("base"), str(path.parent / k), "auto-" + k, "build")
    Wave(custody.common).configure_auto(auto)
    review = auto.preview(keys, operator_id="fixture", expires_at=EXPIRES, wave_limit=2, discovery_approval="e" * 64)
    monkeypatch.setattr(sys, "stdin", Terminal(review.confirmation))
    grant = auto.confirm(review)
    store = batch.open_execution(custody)
    approval = batch.authority.CustodyAuthority._review(grant, review.proposal, review.snapshot, None)
    for key in keys:
        writer = writers[key]
        writer.store = store
        activation = ic.Activation.from_launch(approval, key, auto.preflight(review.recipe, grant, key), managed=True)
        seed(store, activation, writer, registrations[key], auto.provider, "admitted", disjoint=frozenset(keys))
    assert auto.resume(grant, observe_only=True).state == "delivered"
    key = "independent"
    original = store.execution(grant, key)
    assert original is not None and original.delivery is not None
    activation = original.activation
    conflicting = replace(original.delivery, merge_oid=oid("contradictory-merge"))
    auto.provider.deliveries[activation.activation_id] = conflicting

    draft = Fixture(custody.common)
    spec = {"first": selection()["first"]}
    digest = batch.prepare(draft, spec, APPROVED_AT, EXPIRES)["approval_digest"]
    draft.grant = batch.accept(draft, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW)
    draft_writer = draft.worker_writer({"plan": {"cycle_id": "first"}})
    create = draft_writer.create_session
    issuing, continue_issue, commit_attempted_or_finished = Event(), Event(), Event()
    draft_thread = None

    def pause_at_issue(current):
        nonlocal draft_thread
        draft_thread = current_thread()
        issuing.set()
        assert continue_issue.wait(5)
        return create(current)

    @contextmanager
    def signal_claim_attempt(root, identity, **kwargs):
        if (issuing.is_set() and current_thread() != draft_thread
                and identity == l.digest("draft-batch-acceptance")):
            commit_attempted_or_finished.set()
        with effect_lock(root, identity, **kwargs):
            yield

    def reverify():
        try:
            if reader == "resume":
                assert auto.resume(grant).reason == "worker_result_conflict"
            else:
                reopened = batch.open_execution(l.Custody(custody.common))
                with pytest.raises(ic.core.Conflict, match="worker_result_conflict"):
                    ic.verify_delivery(reopened, auto.provider, original)
        finally:
            commit_attempted_or_finished.set()

    def results():
        with store._connect() as db:
            return store._results(db, activation)

    effect_lock = batch.authority.initiative_effect_lock
    monkeypatch.setattr(batch.authority, "initiative_effect_lock", signal_claim_attempt)
    monkeypatch.setattr(draft_writer, "create_session", pause_at_issue)
    with ThreadPoolExecutor(max_workers=2) as pool:
        issue = pool.submit(batch.build, draft, draft.grant, lambda: NOW)
        try:
            assert issuing.wait(5)
            observe = pool.submit(reverify)
            assert commit_attempted_or_finished.wait(5)
            during_issue = results()
        finally:
            continue_issue.set()
        observe.result()
        issue.result()
    assert during_issue == [("delivered", original.delivery.receipt_digest)]
    assert len(draft_writer.created) == 1
    assert len(results()) == 2
    with store._connect() as db:
        row = db.execute("SELECT proof FROM worker_delivery_conflict WHERE activation_id=?",
                         (activation.activation_id,)).fetchone()
        assert ic._load_proof(ic.Delivery, row["proof"]) == conflicting


def test_wave_retains_empty_stop_that_contradicts_publication(tmp_path, monkeypatch):
    from test_worker_continuation import approved_wave

    runtime = approved_wave(tmp_path, monkeypatch, capacity=3)
    grant = runtime.grant
    batch.build(runtime, grant, lambda: NOW)
    for writer in runtime.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    runtime.receipts = dict.fromkeys(selection(), "a" * 64)
    assert {row["state"] for row in batch.build(runtime, grant, lambda: NOW).values()} == {"published"}
    writer = runtime.workers["first"]
    activation = writer.created[0]
    assert not Path(activation.launch.checkout).exists()
    monkeypatch.setattr(runtime, "terminal_stop",
                        lambda current, worker: "b" * 64 if current == activation else None, raising=False)

    def unexpected(*args):
        pytest.fail("an exact terminal observation used live checkout or transport")

    monkeypatch.setattr(runtime, "worker_writer", unexpected)
    monkeypatch.setattr(runtime, "reconcile_publication", unexpected, raising=False)
    row = batch.build(runtime, grant, lambda: NOW, observe_only=True)["first"]
    assert row == {"state": "blocked", "reason": "worker_result_conflict"}
    with writer.store._connect() as db:
        assert set(map(tuple, db.execute("SELECT outcome, receipt FROM worker_result"))) == {
            ("published", "a" * 64), ("stopped", "b" * 64)}


@pytest.mark.parametrize("admission", ["draft", "standalone"])
@pytest.mark.parametrize("structure", ["healthy", "missing-event", "failed-integrity"])
def test_a4_journal_custody_admission_requires_verified_idle(tmp_path, monkeypatch, admission, structure):
    runtime = Fixture(tmp_path)
    custody = runtime.custody
    custody._directory(custody.directory, True)
    path = custody.directory / "initiative-execution.sqlite"
    path.touch(mode=0o600)
    info = path.stat()
    custody._write(path.with_suffix(".json"), l.canonical({
        "schema_version": 1, "device": info.st_dev, "inode": info.st_ino,
    }))

    # Model an empty claim inventory independently of the structure checks.
    class Cursor(list):
        def fetchone(self):
            return next(iter(self), None)

        def fetchall(self):
            return list(self)

    def execute(sql, _parameters=()):
        query = " ".join(sql.lower().split())
        if query.startswith("select name from sqlite_schema"):
            rows = [("activation",)] if structure == "missing-event" else [("activation",), ("event",)]
        elif query.startswith(("pragma quick_check", "pragma integrity_check")):
            rows = [("fixture integrity failure" if structure == "failed-integrity" else "ok",)]
        else:
            rows = []
        return Cursor(rows)

    def connect(store, *, write=False):
        assert store.path == path and not write
        return nullcontext(SimpleNamespace(execute=execute))

    monkeypatch.setattr(batch.controller.ExecutionStore, "_connect", connect)
    monkeypatch.setattr(batch, "claim_lock", lambda *args, **kwargs: nullcontext())
    committed = []

    def commit(_custody, grant, *_args):
        committed.append(grant)
        return grant

    monkeypatch.setattr(batch, "_commit_batch", commit)
    if admission == "draft":
        spec = {"first": selection()["first"]}
        digest = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)["approval_digest"]

        def admit():
            return batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW)

        refusal = ValueError
    else:
        def admit():
            with batch.claim_lock(custody, ordinary=True):
                batch.require_idle(custody, None, cycle_id="standalone")

        refusal = batch.core.Conflict

    if structure == "healthy":
        result = admit()
        assert committed == ([result] if admission == "draft" else [])
    else:
        with pytest.raises((batch.core.Unavailable, refusal)):
            admit()
        assert not committed


@pytest.mark.parametrize("auto_during_preflight", [False, True])
def test_draft_rechecks_auto_journal_before_reservation(tmp_path, monkeypatch, auto_during_preflight):
    runtime = Fixture(tmp_path)
    key = "first"
    spec = {key: selection()[key]}
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    grant = runtime.grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    approval = batch.authority.CustodyAuthority._review(grant, review["proposal"], review["scope"], None)
    launch = runtime.launch
    activation = ic.Activation.from_launch(approval, key, launch(grant, review["graph"], key), managed=True)
    auto = batch.open_execution(runtime.custody, create=True)
    # Inject the now-busy Auto journal at the boundary, bypassing Auto's own
    # reservation guard so this test exercises the draft-side check directly.
    if not auto_during_preflight:
        assert auto._reserve(activation)
    launches = []

    def preflight(*args):
        launches.append(args)
        assert auto._reserve(activation)
        return launch(*args)

    monkeypatch.setattr(runtime, "launch", preflight)
    assert batch.build(runtime, grant, lambda: NOW)[key]["state"] == "blocked"
    assert len(launches) == int(auto_during_preflight)
    assert batch.journal(runtime.custody, grant, key).execution(grant, key) is None
    assert not runtime.workers


def test_cli_chat_confirmation_binds_exact_preview_without_reading_stdin(launch, tmp_path, monkeypatch, capsys):
    helper, _, _ = launch
    fixture = Fixture(tmp_path)
    monkeypatch.setattr(helper, "DraftWorkerRuntime", lambda root, request=None: fixture)
    monkeypatch.setattr(helper, "now", lambda: NOW)
    monkeypatch.setattr(helper.sys, "stdin", None)
    spec = tmp_path / "claims.json"
    spec.write_text(json.dumps(selection()))
    parser = helper.parser()
    opts = ["--claims", str(spec), "--approved-at", APPROVED_AT, "--expires-at", EXPIRES]
    helper.command_draft_worker_batch(parser.parse_args(["draft-worker-batch", "preview", *opts]))
    digest = json.loads(capsys.readouterr().out)["approval_digest"]
    accept = parser.parse_args(["draft-worker-batch", "accept", *opts, "--approval", "agent-confirmed",
                                "--approval-digest", digest])
    helper.command_draft_worker_batch(accept)
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["approval_method"] == "agent-confirmed"
    assert len(receipt["grant_digest"]) == 64
    changed = selection()
    changed["second"]["model"] = "fixture/another"
    spec.write_text(json.dumps(changed))
    # The CLI reports a bounded refusal; the orchestrating session never sees a traceback.
    with pytest.raises(RuntimeError, match="draft batch refused: draft batch approval changed"):
        helper.command_draft_worker_batch(accept)


def test_lost_registration_response_stops_batch_and_only_observes_claim_on_resume(tmp_path):
    fixture, spec = Fixture(tmp_path), selection()
    fixture.raw["slices"][2]["depends_on"] = ["first"]
    review = batch.prepare(fixture, spec, APPROVED_AT, EXPIRES)
    grant = fixture.grant = batch.accept(fixture, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    fixture.worker_writer(review["graph"]["workers"]["first"])
    fixture.registrars["first"].lost = True
    result = batch.build(fixture, grant, lambda: NOW)
    assert result["first"]["state"] == "uncertain"
    assert not any(w.release_calls for w in fixture.workers.values())
    result = batch.build(fixture, grant, lambda: NOW)
    assert result["second"]["state"] == "waiting"
    assert result["first"]["state"] == result["independent"]["state"] == "release_accepted"
    assert len(fixture.registrars["first"].calls) == 1


def test_draft_consumer_requires_independent_protected_delivery_proof(tmp_path, monkeypatch):
    runtime = Fixture(tmp_path)
    spec = {key: selection()[key] for key in ("first", "second")}
    runtime.raw["slices"][2]["depends_on"] = ["first"]
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    grant = runtime.grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    verified = False
    checks = []

    def prior_delivery(_recipe, approval, dependency, scope):
        assert approval.grant_id == grant
        assert dependency == "first" and scope == review["scope"]["slices"]["first"]
        checks.append(verified)
        return verified

    monkeypatch.setattr(runtime, "prior_delivery", prior_delivery)
    assert batch.build(runtime, grant, lambda: NOW)["second"]["state"] == "waiting"
    producer = runtime.workers["first"]
    producer.release_receipt = replace(producer.release_receipt, delivered=True)
    report = batch.build(runtime, grant, lambda: NOW)
    assert report["first"]["state"] == "dispatched"
    assert report["second"]["state"] == "waiting"
    assert "second" not in runtime.workers
    assert checks and not any(checks)

    verified = True
    checks.clear()
    assert batch.build(runtime, grant, lambda: NOW)["second"]["state"] == "release_accepted"
    consumer = runtime.workers["second"]
    assert len(consumer.prompted) == len(consumer.release_calls) == 1
    assert len(checks) > 1 and all(checks)


@pytest.mark.parametrize(("initial", "ambiguous"), [
    ("registered", "publication"), ("release_claimed", "publication"), ("release_accepted", "publication"),
    ("release_accepted", "sibling"),
])
def test_wave_reads_newly_dispatched_publication_before_issuing_sibling_effects(tmp_path, monkeypatch, initial, ambiguous):
    from test_worker_continuation import approved_wave

    runtime = approved_wave(tmp_path, monkeypatch, capacity=3)
    grant = runtime.grant
    graph = batch.read_graph(runtime, grant)
    wave = batch.authority.read_grant(runtime.custody, grant)[0]["wave"]
    stores = {key: batch.journal(runtime.custody, grant, key) for key in selection()}

    def step(key):
        store = stores[key]
        return batch._step(runtime, grant, graph, key, lambda: NOW, store, store.execution(grant, key),
                           wave=wave, stores=stores)["state"]

    assert [step("first") for _ in range(3)] == ["session_ready", "held", "registered"]
    assert step("independent") == "session_ready"
    independent = runtime.workers["independent"]
    dispatch = independent.dispatch

    def lost_dispatch(activation):
        dispatch(activation)
        raise batch.core.Ambiguous("fixture_lost_dispatch_reply")

    with monkeypatch.context() as patch:
        patch.setattr(independent, "dispatch", lost_dispatch)
        assert step("independent") == "uncertain"
    independent.hide_dispatches = ambiguous == "sibling"

    first = runtime.workers["first"]
    if initial == "registered":
        release = first.release

        def consumed(activation):
            first.release_receipt = replace(release(activation), delivered=True)
            return first.release_receipt

        monkeypatch.setattr(first, "release", consumed)
    else:
        first.lose_release = initial == "release_claimed"
        assert step("first") == ("uncertain" if first.lose_release else "release_accepted")
        first.release_receipt = replace(first.release_receipt, delivered=True)
    assert first.store.execution(grant, "first").state == initial

    publications = []
    unresolved = ambiguous == "publication"

    def reconcile(activation):
        publications.append(activation)
        if unresolved and activation.slice_id == "first":
            raise batch.core.Unavailable("initiative_publication_unresolved")

    monkeypatch.setattr(runtime, "reconcile_publication", reconcile, raising=False)
    before = []
    launch = runtime.launch

    def preflight(grant_id, reviewed_graph, key):
        before.append(key)
        return launch(grant_id, reviewed_graph, key)

    monkeypatch.setattr(runtime, "launch", preflight)
    report = batch.build(runtime, grant, lambda: NOW)
    original = first.created[0]
    assert publications == [original]
    assert report["first"]["state"] == ("blocked" if unresolved else "dispatched")
    assert report["independent"]["state"] == ("held" if unresolved else "uncertain")
    assert report["second"]["reason"] == "wave_uncertain"
    assert set(before) <= {"first"}
    assert not runtime.registrars["independent"].calls
    assert batch.journal(runtime.custody, grant, "second").execution(grant, "second") is None
    assert first.store.execution(grant, "first").activation == original
    assert first.store.result(original) is None

    unresolved = False
    independent.hide_dispatches = False
    report = batch.build(runtime, grant, lambda: NOW)
    assert report["first"]["state"] == "dispatched"
    assert report["independent"]["state"] == report["second"]["state"] == "release_accepted"
    assert first.created == first.release_calls == [original]


@pytest.mark.parametrize("loss", ["binding", "route", "capacity", "saved_allow", "expiry"])
def test_wave_rechecks_authority_after_final_preflight_before_reserving(tmp_path, monkeypatch, loss):
    from test_worker_continuation import approved_wave

    runtime = approved_wave(tmp_path, monkeypatch)
    grant = runtime.grant
    launch, qualify = runtime.launch, runtime.wave_qualification
    ready = True

    def final_preflight(*args):
        nonlocal ready
        result = launch(*args)
        ready = False
        return result

    def require_routes(workers):
        assert all(row["variant"] == "medium" for row in workers.values())
        if not ready and loss == "route":
            raise ValueError("fixture exact model variant removed")

    def qualify_wave():
        if not ready and loss == "saved_allow":
            raise ValueError("fixture saved native command allow")
        current = qualify()
        return {**current, "native_capacity": 3} if not ready and loss == "capacity" else current

    monkeypatch.setattr(runtime, "launch", final_preflight)
    monkeypatch.setattr(runtime, "require_routes", require_routes)
    monkeypatch.setattr(runtime, "wave_qualification", qualify_wave)
    monkeypatch.setattr(runtime, "binding", lambda _: {
        **binding(), **({"qualification_digest": "e" * 64} if not ready and loss == "binding" else {})
    })
    result = batch.build(runtime, grant, lambda: EXPIRES if not ready and loss == "expiry" else NOW)
    assert not ready
    assert result["first"]["state"] == "blocked"
    assert not runtime.workers
    assert all(batch.journal(runtime.custody, grant, key).execution(grant, key) is None for key in selection())


@pytest.mark.parametrize("claimed", ["session", "release"])
def test_observe_only_reconciles_issued_claims_without_dispatching_or_collecting_handoffs(tmp_path, monkeypatch, claimed):
    if claimed == "release":
        from test_worker_continuation import approved_wave

        runtime = approved_wave(tmp_path, monkeypatch)
    else:
        runtime = Fixture(tmp_path)
        spec = selection()
        digest = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)["approval_digest"]
        runtime.grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW)
    grant = runtime.grant
    graph = batch.read_graph(runtime, grant)
    writer = runtime.worker_writer(graph["workers"]["first"])
    writer.lost_create = claimed == "session"
    writer.lose_release = claimed == "release"
    assert batch.build(runtime, grant, lambda: NOW)["first"]["state"] == "uncertain"
    active = writer.store.execution(grant, "first")
    assert active.state == f"{claimed}_claimed"
    if claimed == "release":
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    reconciled = []
    monkeypatch.setattr(runtime, "reconcile_publication", reconciled.append, raising=False)
    before = {key: (len(item.created), len(item.prompted), len(runtime.registrars[key].calls), len(item.release_calls))
              for key, item in runtime.workers.items()}

    def unexpected(*args):
        pytest.fail("observation used mutation authority or collected a new handoff")

    monkeypatch.setattr(runtime, "binding", unexpected)
    result = batch.build(runtime, grant, lambda: NOW, handoffs=unexpected, observe_only=True)
    expected = "session_ready" if claimed == "session" else "dispatched"
    assert result["first"]["state"] == expected
    assert not result["first"].get("reason")
    assert writer.store.execution(grant, "first").activation == active.activation
    assert writer.store.execution(grant, "first").state == expected
    assert reconciled == ([active.activation] if claimed == "release" else [])
    assert {key: (len(item.created), len(item.prompted), len(runtime.registrars[key].calls), len(item.release_calls))
            for key, item in runtime.workers.items()} == before
    assert batch.journal(runtime.custody, grant, "second").execution(grant, "second") is None


@pytest.mark.parametrize("revoked", [False, True])
def test_build_reads_issued_wave_without_live_binding(tmp_path, monkeypatch, revoked):
    from test_worker_continuation import approved_wave

    runtime = approved_wave(tmp_path, monkeypatch, capacity=3)
    grant = runtime.grant
    started = batch.build(runtime, grant, lambda: NOW)
    assert set(started) == set(selection())
    assert all(row["state"] == "release_accepted" for row in started.values())
    original = [writer.created[0] for writer in runtime.workers.values()]
    for writer in runtime.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    if revoked:
        batch.authority.revoke_grant(runtime.custody, grant, reason_digest="f" * 64, revoked_at=NOW)

    def forbidden(_recipe):
        pytest.fail("issued-wave readback fetched live mutation binding")

    reconciled = []
    monkeypatch.setattr(runtime, "binding", forbidden)
    monkeypatch.setattr(runtime, "reconcile_publication", reconciled.append, raising=False)
    reports = batch.build(runtime, grant, lambda: NOW)
    for activation in original:
        key = activation.slice_id
        assert reports[key]["state"] == "dispatched"
        assert reports[key]["session_id"] == activation.session_id
        assert reports[key].get("reason") == ("initiative_grant_revoked" if revoked else None)
        writer = runtime.workers[key]
        assert writer.store.execution(grant, key).activation == activation
        assert writer.created == writer.prompted == writer.release_calls == [activation]
    assert reconciled == original


def test_runtime_registers_reviewed_projection_in_real_git_checkout(launch, monkeypatch):
    helper, fixture, args = launch
    runtime = helper.DraftWorkerRuntime(fixture.native_task)
    recipe = {"schema_version": 1, "authority_checkout": str(fixture.repo), "manifest_path": args.initiative_manifest,
              "github_account": args.github_account, "writer_agent": "build", "slices": {}}
    plan = Path(args.initiative_manifest).parent / "cycle.plan.json"
    (fixture.repo / plan).write_bytes(Path(args.plan).read_bytes())
    sibling = plan.parent / "unrelated.md"
    (fixture.repo / sibling).write_text("outside this slice\n")
    helper.git(fixture.repo, "add", str(plan), str(sibling))
    helper.git(fixture.repo, "commit", "-m", "fixture plan and sibling evidence")
    original = helper.git(fixture.repo, "rev-parse", "HEAD").stdout
    key = args.initiative_slice
    recipe["slices"][key] = {"branch": "native-task", "cycle_id": args.cycle_id, "context": args.context,
                             "risk": args.risk, "plan_path": str(plan), "plan_digest": args.expected_plan_digest}
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", l.canonical(recipe))
    live = {**binding(), "repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"}}
    monkeypatch.setattr(runtime, "live_binding", lambda _: live)
    monkeypatch.setattr(runtime, "_witness", lambda: ({}, object()))
    model = {"providerID": "fixture", "id": "model", "modelID": "model", "enabled": True, "variants": [{"id": "medium"}]}
    monkeypatch.setattr(runtime, "_transport", lambda _: SimpleNamespace(request=lambda method, path:
        native.Response(200, {"data": [model]})))
    monkeypatch.setattr(runtime, "operator_identity", lambda: "fixture")
    monkeypatch.setattr(runtime, "_selected", lambda: {"coordinator": {"target_ref": live["target_ref"],
                                                                       "remote_repository": "example/test"}})
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env:
        [helper.git(root, "rev-parse", "origin/main").stdout.strip(), ref] if ref == "refs/heads/main" else [])
    monkeypatch.setattr(helper, "now", lambda: NOW)
    monkeypatch.setattr(helper, "integration_birth_enrollment", lambda *a, **kw: None)
    spec = {key: {"write_set": ["tests/owned"], "agent": "build", "variant": "medium",
                  "model": "fixture/model", "shared_resources": []}}
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    store = batch.journal(runtime.custody, grant, key)
    writer = HeldWriter(store)
    writer.release_locked = True
    monkeypatch.setattr(runtime, "worker_writer", lambda _: writer)
    report = batch.build(runtime, grant, lambda: NOW)
    assert report[key]["state"] == "release_accepted", report
    assert not (fixture.native_task / sibling).exists()
    assert (fixture.native_task / plan).read_bytes() == (fixture.repo / plan).read_bytes()
    assert helper.git(fixture.repo, "rev-parse", "HEAD").stdout == original
    assert helper.branch(fixture.repo) == "discovery/local"
    assert runtime.observed(store.execution(grant, key).activation).cycle_id == args.cycle_id


def test_disposable_install_exposes_batch_and_both_skill_entries(tmp_path):
    import subprocess
    from test_opencode_control_plane import DATA, ROOT

    cli = tmp_path / '.local/bin/dbsctrctl'
    core = tmp_path / '.local/share/dotfiles-ai/dbsctrctl_core.py'
    modules = [tmp_path / '.config/dotfiles-ai/integration_coordinator' / name for name in
               ('draft_worker_batch.py', 'draft_slice_projection.py', 'tree_proof.py')]
    skills = [tmp_path / '.agents/skills' / name / 'SKILL.md' for name in ('discovery', 'dbsctr')]
    subprocess.run(['chezmoi', '-S', ROOT, '-D', tmp_path, '--config', '/dev/null', '--config-format', 'toml',
                    '--override-data', json.dumps(DATA), '--cache', tmp_path / 'cache', '--persistent-state',
                    tmp_path / 'state', 'apply', '--parent-dirs', '--exclude', 'scripts', cli, core, *modules, *skills],
                   check=True, timeout=30)
    help_text = subprocess.check_output([cli, 'draft-worker-batch', 'accept', '--help'], text=True)
    assert 'agent-confirmed' in help_text and '--approval-digest' in help_text
    assert '<slice_id>.json' in help_text
    assert '--json' in subprocess.check_output([cli, 'record-tree-proof', '--help'], text=True)
    assert all(p.is_file() for p in modules) and all('draft-worker-batch' in p.read_text() for p in skills)
