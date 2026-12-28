"""Real journals, synthetic effect ports. No service, GitHub or operator interaction."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from copy import copy
from dataclasses import replace
import json
import sys
from threading import Barrier
from types import SimpleNamespace

import pytest

from test_draft_worker_batch import APPROVED_AT, NOW, EXPIRES, Fixture, batch, selection, ic, l, oid
from test_integration_controller import load_core
from test_integration_initiative_controller import Authority
from test_initiative_managed_registration import HeldWriter, Registration, managed
from test_initiative_service import enroll_ci, managed as enrolled, preview
from integration_coordinator import initiative_service as service, runtime


class Terminal:
    """Controlled CLI input. The production boundary must display the digest first."""
    def __init__(self, *lines):
        self.lines = iter(lines)

    def isatty(self):
        return True

    def readline(self, limit):
        return (next(self.lines, "") + "\n")[:limit]


class Wave(Fixture):
    capacity = 2
    resources = 3

    def wave_qualification(self):
        return {"project": "project-test", "native_capacity": self.capacity, "resource_limit": self.resources,
                "proof": {"valid_from": APPROVED_AT, "valid_until": EXPIRES, "evidence_digest": "a" * 64},
                 "witness_digest": l.digest([self.capacity, self.resources])}

    def require_wave_checkout(self, checkout, project):
        assert project == "project-test"

    def require_wave_locations(self, checkouts, project):
        for checkout in checkouts:
            self.require_wave_checkout(checkout, project)

    def wave_local_qualification(self):
        return self.wave_qualification()

    def configure_auto(self, manager):
        manager.wave_qualification = self.wave_qualification
        manager.wave_local_qualification = self.wave_local_qualification
        manager.wave_locations = self.require_wave_locations
        manager.wave_launch = lambda recipe, key, discovery: (l.digest([key, discovery]), str(self.custody.common / key))

    def terminal_evidence(self, activation, worker):
        return getattr(self, "receipts", {}).get(activation.slice_id)


def approved_wave(tmp_path, monkeypatch, *, capacity=2, resources=3, limit=3):
    runtime = Wave(tmp_path)
    runtime.capacity, runtime.resources = capacity, resources
    review = batch.prepare(runtime, selection(), APPROVED_AT, EXPIRES, wave_limit=limit)
    digest = review["approval_digest"]
    monkeypatch.setattr(sys, "stdin", Terminal("ACCEPT " + digest))
    runtime.grant = batch.accept(runtime, selection(), APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=limit)
    return runtime


@pytest.mark.parametrize("state", ["reserved", "session_ready", "held", "registered", "session_claimed"])
def test_auto_resume_rechecks_draft_result_before_each_issue(enrolled, monkeypatch, state):
    custody, _, _, _, _, build = enrolled
    draft = approved_wave(custody.common, monkeypatch, capacity=3)
    batch.build(draft, draft.grant, lambda: NOW)
    for worker in draft.workers.values():
        worker.release_receipt = replace(worker.release_receipt, delivered=True)
    draft.receipts = dict.fromkeys(selection(), "a" * 64)
    assert {row["state"] for row in batch.build(draft, draft.grant, lambda: NOW).values()} == {"published"}

    writer = HeldWriter(None)
    registration = Registration(writer)
    manager = build(lambda store: writer, registration=registration)
    manager.terminal_draft = lambda *_: True
    review = preview(manager)
    grant = manager.confirm(review, review.confirmation)
    store = writer.store = service.open_execution(custody)
    key = "independent"
    if state == "reserved":
        approval = batch.authority.CustodyAuthority._review(grant, review.proposal, review.snapshot, None)
        launch = manager.preflight(review.recipe, grant, key)
        with manager._reserve_guard(grant, key):
            assert store._reserve(ic.Activation.from_launch(approval, key, launch, managed=True))
    elif state == "session_claimed":
        create = writer.create_session

        def lose_response(activation):
            create(activation)
            raise ic.core.Ambiguous("fixture_lost_create_response")

        with monkeypatch.context() as patch:
            patch.setattr(writer, "create_session", lose_response)
            assert manager.resume(grant).state == "uncertain"
    else:
        for step in ("session_ready", "held", "registered"):
            assert manager.resume(grant).state == step
            if step == state:
                break
    before = store.execution(grant, key)
    assert before is not None and before.state == state
    before_effects = effects(writer, registration)

    draft.receipts["first"] = "b" * 64
    assert batch.build(draft, draft.grant, lambda: NOW, observe_only=True)["first"]["reason"] == "worker_result_conflict"
    journal = batch.journal(custody, draft.grant, "first")
    with journal._connect() as db:
        assert set(map(tuple, db.execute("SELECT outcome, receipt FROM worker_result"))) == {
            ("published", "a" * 64), ("published", "b" * 64),
        }

    preflights = []
    preflight = manager.preflight

    def prepare(*args):
        preflights.append(args)
        return preflight(*args)

    monkeypatch.setattr(manager, "preflight", prepare)
    report = manager.resume(grant)
    assert not preflights
    assert effects(writer, registration) == before_effects
    if state == "session_claimed":
        assert report.state == "session_ready"
        assert store.execution(grant, key) == replace(before, state="session_ready")
        assert writer.created == [before.activation]
    else:
        assert report.reason == "worker_result_conflict"
        assert store.execution(grant, key) == before


@pytest.mark.parametrize("decision", ["chat", "wrong", "cancel", "pipe", "drift", "saved"])
def test_wave_rejects_untrusted_decision_before_claim(tmp_path, monkeypatch, decision):
    runtime = Wave(tmp_path)
    digest = batch.prepare(runtime, selection(), APPROVED_AT, EXPIRES, wave_limit=2)["approval_digest"]
    terminal = Terminal({"cancel": "", "wrong": "ACCEPT " + "e" * 64}.get(decision, "ACCEPT " + digest))
    monkeypatch.setattr(sys, "stdin", terminal)
    if decision == "pipe":
        monkeypatch.setattr(terminal, "isatty", lambda: False)
    if decision == "drift":
        runtime.capacity = 3
    if decision == "saved":
        def denied():
            raise ValueError("saved permission")
        monkeypatch.setattr(runtime, "wave_qualification", denied)
    with pytest.raises(ValueError):
        batch.accept(runtime, selection(), APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2,
                     approval="agent-confirmed" if decision == "chat" else "interactive")
    assert not list(runtime.custody.directory.glob("draft-batch-*"))
    assert not runtime.workers


@pytest.mark.parametrize("limits", [(2, 3, 3), (3, 2, 3), (3, 3, 2)])
def test_wave_capacity_and_exactly_one_result(tmp_path, monkeypatch, limits):
    runtime = approved_wave(tmp_path, monkeypatch, capacity=limits[0], resources=limits[1], limit=limits[2])
    grant = runtime.grant
    proposal, scope = batch.authority.read_grant(runtime.custody, grant)
    assert proposal["schema_version"] == 3 and proposal["wave"]["origin"] == "draft-worker-batch"
    assert set(scope["selected"]) == set(selection())
    first = batch.build(runtime, grant, lambda: NOW)
    assert first["second"]["reason"] == "worker_capacity"
    assert set(runtime.workers) == {"first", "independent"}
    for writer in runtime.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    for _ in range(2):
        assert batch.build(runtime, grant, lambda: NOW)["first"]["state"] == "dispatched"
    store = batch.journal(runtime.custody, grant, "first")
    activation = store.execution(grant, "first").activation
    assert store.result(activation) is None
    runtime.receipts = {"first": "a" * 64}
    for _ in range(2):
        assert batch.build(runtime, grant, lambda: NOW)["first"]["state"] == "published"
    assert len(runtime.workers["second"].created) == 1
    assert all(len(w.created) == len(w.release_calls) == 1 for w in runtime.workers.values())
    result = store.result(activation)
    assert result == ("published", "a" * 64)
    with pytest.raises(ic.core.Conflict):
        store.record_result(runtime.workers["second"].created[0], "published", "b" * 64)
    runtime.receipts["first"] = "c" * 64
    assert batch.build(runtime, grant, lambda: NOW)["first"]["reason"] == "worker_result_conflict"
    with pytest.raises(ic.core.Conflict):
        store.result(activation)
    with store._connect() as db:
        assert {row[0] for row in db.execute("SELECT receipt FROM worker_result")} == {"a" * 64, "c" * 64}


def test_wave_rechecks_capacity_after_review_and_before_launch(tmp_path, monkeypatch):
    runtime = approved_wave(tmp_path, monkeypatch)
    runtime.resources = 1
    report = batch.build(runtime, runtime.grant, lambda: NOW)
    assert all(row["state"] == "blocked" for row in report.values())
    assert not runtime.workers
    assert all(not batch.journal(runtime.custody, runtime.grant, key).active(runtime.grant) for key in selection())


def test_wave_acceptance_is_visible_only_after_every_journal_is_anchored(tmp_path, monkeypatch):
    runtime = Wave(tmp_path)
    create = service.open_execution

    def fail_second(custody, **options):
        if custody.directory.name == l.digest({"slice": "independent"}):
            raise OSError("interrupted journal preparation")
        return create(custody, **options)

    with monkeypatch.context() as patch:
        patch.setattr(batch, "open_execution", fail_second)
        with pytest.raises(OSError, match="interrupted"):
            approved_wave(tmp_path, patch)
    assert not list(batch.retained_workers(runtime.custody))
    grant = approved_wave(tmp_path, monkeypatch).grant
    assert len(list(batch.retained_workers(runtime.custody))) == 3
    assert all(not batch.journal(runtime.custody, grant, key).active(grant) for key in selection())


@pytest.mark.parametrize("database_exists", [False, True], ids=["first-use", "missing-anchor"])
def test_a4_journal_custody_auto_confirmation(enrolled, monkeypatch, database_exists):
    custody, _, _, database, _, build = enrolled
    auto: service.InitiativeService = build()
    review = auto.preview(("independent",), operator_id="fixture", expires_at=EXPIRES)
    anchor = database.with_suffix(".json")
    if database_exists:
        database.touch(mode=0o600)
        original = database.stat()

    monkeypatch.setattr(service.authority, "initiative_effect_lock", lambda *args: nullcontext())
    initialized, persisted = [], []

    def connect(store, *, write=False):
        assert store.path == database and write
        return nullcontext(SimpleNamespace(executescript=initialized.append))

    def persist(*args, **kwargs):
        persisted.append(kwargs["expected_approval_digest"])
        return review.grant_digest

    monkeypatch.setattr(service.controller.ExecutionStore, "_connect", connect)
    monkeypatch.setattr(service.authority, "store_grant", persist)

    if database_exists:
        with pytest.raises((ic.core.Unavailable, ic.core.Conflict)):
            auto.confirm(review, review.confirmation)
        assert not initialized and not persisted
        assert not anchor.exists()
        assert database.stat().st_ino == original.st_ino and database.read_bytes() == b""
    else:
        assert auto.confirm(review, review.confirmation) == review.grant_digest
        assert len(initialized) == 1 and persisted == [review.approval_digest]
        assert anchor.is_file()
        assert service.open_execution(custody).path == database


def test_registered_ordinary_assignment_does_not_grant_overlap(tmp_path, monkeypatch):
    from integration_coordinator import ordinary_launch

    runtime = Wave(tmp_path)
    runtime.custody._directory(runtime.custody.directory / "ordinary-launch", True)
    monkeypatch.setattr(ordinary_launch, "pending", lambda store: [(None, {}, {"status": "registered"})])
    with pytest.raises(ic.core.Conflict, match="ordinary_launch_pending"):
        approved_wave(tmp_path, monkeypatch)
    assert not list(batch.retained_workers(runtime.custody))


def test_stopped_draft_is_terminal_without_proving_delivery(tmp_path, monkeypatch):
    runtime = approved_wave(tmp_path, monkeypatch)
    grant = runtime.grant
    batch.build(runtime, grant, lambda: NOW)
    for writer in runtime.workers.values():
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    batch.build(runtime, grant, lambda: NOW)
    monkeypatch.setattr(runtime, "terminal_stop",
                        lambda a, worker: "f" * 64 if a.slice_id == "first" else None, raising=False)
    for _ in range(2):
        report = batch.build(runtime, grant, lambda: NOW)
        assert report["first"]["state"] == "stopped"
    store = batch.journal(runtime.custody, grant, "first")
    assert store.result(runtime.workers["first"].created[0]) == ("stopped", "f" * 64)
    assert store.execution(grant, "first").delivery is None
    runtime.receipts = {"first": "a" * 64}
    assert batch.build(runtime, grant, lambda: NOW)["first"]["reason"] == "worker_result_conflict"


def test_wave_recovers_claims_before_issuing_any_sibling_effect(tmp_path, monkeypatch):
    runtime = approved_wave(tmp_path, monkeypatch)
    grant = runtime.grant
    graph = batch.read_graph(runtime, grant)
    key = "independent"
    store = batch.journal(runtime.custody, grant, key)
    proposal, scope = batch.authority.read_grant(runtime.custody, grant)
    approval = batch.authority.CustodyAuthority._review(grant, proposal, scope, None)
    a = ic.Activation.from_launch(approval, key, runtime.launch(grant, graph, key), managed=True)
    assert store._reserve(a)
    assert store._append(store.execution(grant, key), "session_claimed")
    result = batch.build(runtime, grant, lambda: NOW)
    assert result[key]["state"] == "uncertain"
    assert result["first"]["reason"] == "wave_uncertain"
    assert not any(w.created for w in runtime.workers.values())
    assert not batch.journal(runtime.custody, grant, "first").active(grant)


def test_simultaneous_wave_ticks_cannot_claim_a_third_worker(tmp_path, monkeypatch):
    runtime = approved_wave(tmp_path, monkeypatch)
    barrier = Barrier(2, timeout=5)
    preflights = []
    original = runtime.launch

    def checked(grant, graph, key):
        preflights.append(key)
        return original(grant, graph, key)

    def contend(_):
        barrier.wait()
        return batch.build(copy(runtime), runtime.grant, lambda: NOW)

    monkeypatch.setattr(runtime, "launch", checked)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(contend, range(2)))
    assert all(report["second"]["reason"] == "worker_capacity" for report in results)
    assert "second" not in preflights and len(runtime.workers) == 2
    assert all(len(w.created) == len(w.prompted) == len(w.release_calls) == 1 for w in runtime.workers.values())


def test_auto_ambiguous_worker_prevents_reservation_even_before_sibling_preflight(managed, monkeypatch):
    _, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = replace(authority.approval(grant), slices=(ic.Slice("first"), ic.Slice("next")))
    monkeypatch.setattr(authority, "approval", lambda identity: approval)
    first = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    seed(run.store, first, writer, registration, provider, "session_claimed")
    writer.hide_sessions = True
    monkeypatch.setattr(authority, "preflight", lambda *_: pytest.fail("preflight after ambiguous create"))
    result, = run.advance_wave(grant, frozenset(("first", "next")), capacity=lambda: 2)
    assert result.state == "uncertain" and run.store.execution(grant, "next") is None
    assert len(writer.created) == 1


@pytest.mark.parametrize("refusal", ["temporary", "material-drift", "changed-launch"])
def test_auto_wave_observes_reserved_refresh_before_new_sibling_effects(managed, monkeypatch, refusal):
    path, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    keys = frozenset(("first", "next", "third"))
    approval = replace(authority.approval(grant), slices=(ic.Slice("first"), ic.Slice("next"), ic.Slice("third")))
    monkeypatch.setattr(authority, "approval", lambda _: approval)
    assert run.advance(grant).state == "session_ready"
    first, = writer.created
    preflight = authority.preflight
    refresh = ic.Activation.from_launch(approval, "next", preflight(approval, "next"), managed=True)
    assert run.store._reserve(refresh, disjoint=keys, limit=3)
    run.store.claim_refresh(refresh, ic.WorkerRefresh(
        before_oid=oid("old-head"), target_oid=refresh.launch.base_head,
        checkout_digest="b" * 64, branch="test/next",
    ))
    journal = path.read_bytes()
    prepared = []

    def refuse(accepted, key):
        prepared.append(key)
        if key != "next":
            return preflight(accepted, key)
        if refusal == "temporary":
            raise ic.core.Unavailable("initiative_qualification_changed")
        if refusal == "changed-launch":
            return replace(refresh.launch, base_head=oid("new-head"))
        return None

    with monkeypatch.context() as patch:
        patch.setattr(authority, "preflight", refuse)
        reports = {row.slice_id: row for row in run.advance_wave(grant, keys, capacity=lambda: 3)}
    assert prepared == ["next"]
    assert (reports["next"].state, reports["next"].reason) == ("uncertain", "worker_refresh_unresolved")
    assert reports["first"].reason == "wave_uncertain"
    assert run.store.activation(first.activation_id).state == "session_ready"
    assert run.store.activation(refresh.activation_id).state == "reserved"
    assert run.store.execution(grant, "third") is None
    assert effects(writer, registration) == (1, 0, 0, 0)
    assert path.read_bytes() == journal

    # An exact preflight after the fast-forward permits the normal handoffs.
    reports = {row.slice_id: row for row in run.advance_wave(grant, keys, capacity=lambda: 2)}
    assert reports["first"].state == "held" and reports["next"].state == "session_ready"
    assert writer.prompted == [first] and writer.created == [first, refresh]


def test_failed_protected_delivery_does_not_release_a_dependency(managed, monkeypatch):
    path, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    a = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    seed(run.store, a, writer, registration, provider, "admitted")

    def failed(*_):
        raise ic.core.Unavailable("integration_push_checks_failed")

    monkeypatch.setattr(provider, "observe_delivery", failed)
    assert run.advance(grant).reason == "native_push_checks_failed"
    store = ic.ExecutionStore(path, initialize=False)
    proof = store.result(a)
    assert proof is not None and proof[0] == "failed"
    assert run.advance(grant).state == "blocked"

    def pending(*_):
        raise ic.core.Unavailable("integration_push_checks_pending")

    monkeypatch.setattr(provider, "observe_delivery", pending)
    report = run.advance(grant)
    assert (report.state, report.reason) == ("blocked", "native_push_checks_failed")
    assert store.execution(grant, "next") is None
    assert store.result(a) == proof
    monkeypatch.setattr(provider, "observe_delivery", lambda current, admission: provider.land(admission))
    independent = replace(approval, slices=(ic.Slice("first"), ic.Slice("next")))
    monkeypatch.setattr(authority, "approval", lambda _: independent)
    monkeypatch.setattr(authority, "preflight", lambda *_: pytest.fail("preflight after delivery contradiction"))
    report, = run.advance_wave(grant, frozenset(("first", "next")), capacity=lambda: 2)
    assert (report.state, report.reason) == ("uncertain", "worker_result_conflict")
    with pytest.raises(ic.core.Conflict, match="worker_result_conflict"):
        store.result(a)
    assert store.execution(grant, "next") is None


@pytest.mark.parametrize("unsettled_repair", [False, True])
def test_auto_wave_reuses_only_a_settled_failed_workers_slot(managed, monkeypatch, unsettled_repair):
    path, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    slices = (ic.Slice("first"), ic.Slice("next", ("first",)), ic.Slice("sibling"), ic.Slice("third"))
    keys = frozenset(item.slice_id for item in slices)
    approval = replace(authority.approval(grant), slices=slices)
    store = run.store
    writers = {key: HeldWriter(store) for key in keys}
    writers["first"] = writer
    registrations = {key: Registration(writers[key]) for key in keys}
    registrations["first"] = registration
    for key in ("sibling", "third"):
        (authority.worktree / key).mkdir()
    preflight = authority.preflight
    first, sibling = (ic.Activation.from_launch(approval, key, preflight(approval, key), managed=True)
                      for key in ("first", "sibling"))
    seed(store, first, writer, registration, provider, "admitted")
    seed(store, sibling, writers["sibling"], registrations["sibling"], provider, "dispatched", disjoint=keys)
    del provider.admissions[sibling.activation_id]
    history, before = store.history(first.activation_id), effects(writer, registration)
    monkeypatch.setattr(authority, "approval", lambda _: approval)
    prepared = []

    def prepare(value, key):
        prepared.append(key)
        return preflight(value, key)

    monkeypatch.setattr(authority, "preflight", prepare)
    observation = "pending"
    original = provider.deliveries[first.activation_id]
    reads = []

    def observe(activation, admission):
        assert (activation, admission) == (first, provider.admissions[first.activation_id])
        reads.append(observation)
        if observation == "contradiction":
            return original
        if observation != "missing":
            raise ic.core.Unavailable("integration_push_checks_" + observation)
        return None

    monkeypatch.setattr(provider, "observe_delivery", observe)
    with store._connect(write=True) as database:
        database.execute("CREATE TABLE initiative_repair (activation_id TEXT, state TEXT)")
        if unsettled_repair:
            database.execute("INSERT INTO initiative_repair VALUES (?, 'claimed')", (first.activation_id,))

    def tick(*, observe_only=False):
        reopened = ic.ExecutionStore(path, initialize=False)
        controller = ic.InitiativeController(reopened, authority, WaveWriters(writers), provider,
                                             registration=WaveRegistrations(registrations))
        return {row.slice_id: row for row in controller.advance_wave(
            grant, keys, capacity=None if observe_only else lambda: 2, observe_only=observe_only)}

    assert tick()["third"].reason == "worker_capacity"
    assert prepared == []
    observation = "failed"
    reports = tick()
    assert (reports["first"].state, reports["first"].reason) == ("blocked", "native_push_checks_failed")
    proof = store.result(first)
    assert proof is not None and proof[0] == "failed"
    if unsettled_repair:
        assert reports["third"].reason == "worker_capacity"
        assert prepared == []
        assert {row.activation for row in store.active(grant)} == {first, sibling}
        with store._connect(write=True) as database:
            database.execute("UPDATE initiative_repair SET state='settled'")
        observation = "missing"
        reports = tick()
    assert reports["third"].state == "session_ready"
    third, = writers["third"].created
    assert prepared == ["third"] * 3
    assert {row.activation for row in store.active(grant)} == {sibling, third}
    assert store.execution(grant, "next") is None

    observation = "missing"
    assert tick(observe_only=True)["first"].reason == "native_push_checks_failed"
    assert store.result(first) == proof
    observation = "contradiction"
    report = tick()["first"]
    assert (report.state, report.reason) == ("uncertain", "worker_result_conflict")
    observation = "missing"
    assert tick()["first"] == report
    assert reads == ["pending", "failed"] + ["missing"] * (1 + unsettled_repair) + ["contradiction"]
    assert store.worker_busy(except_grant=grant)
    assert store.execution(grant, "next") is None
    assert prepared == ["third"] * 3
    assert store.history(first.activation_id) == history and effects(writer, registration) == before


@pytest.mark.parametrize("settlement", [
    "failure", "success", "wrong-success-on-resume", "wrong-failure-on-resume", "wrong-success-on-publication",
])
def test_auto_wave_retains_slot_for_failure_on_a_different_delivery(managed, monkeypatch, settlement):
    path, authority, writer, fixture_provider, registration, run = managed
    helper = load_core()
    grant = "a" * 64
    target = ic.Target("https://github.com", "example/project", "refs/heads/main")
    slices = (ic.Slice("first"), ic.Slice("next", ("first",)), ic.Slice("sibling"))
    approval = replace(authority.approval(grant), target=target, slices=slices)
    keys = frozenset(item.slice_id for item in slices)
    monkeypatch.setattr(authority, "approval", lambda _: approval)
    first = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    seed(run.store, first, writer, registration, fixture_provider, "admitted", disjoint=keys)
    admission = fixture_provider.admissions[first.activation_id]
    obligation = runtime.Obligation(admission.obligation_handle, admission.ticket_handle, "d" * 64)
    source = runtime.SourceSeries(target.repository, 3, "1" * 40, "2" * 40,
                                  (runtime.SourceEntry("2" * 40, "phase", ("contract",)),), "3" * 64)
    request = runtime.Ticket(admission.ticket_handle, obligation.handle, source, "4" * 64)
    packet = {"ticket_handle": request.handle, "request": {
        "ticket": json.loads(runtime.encode(request)), "obligation": json.loads(runtime.encode(obligation))}}
    merge = "5" * 40
    delivery = runtime.Delivery("6" * 32, runtime.Invocation(1001, 1, "7" * 32, "8" * 64),
        "9" * 64, "a" * 64, source.pr_number, merge, (ic.core.CommitPair(source.head, merge),), "b" * 64)
    ticket = SimpleNamespace(handle=request.handle, obligation_handle=obligation.handle, source=source,
                             requester_digest=request.requester_digest, delivery_mode=request.delivery_mode,
                             admission_digest=admission.receipt_digest, reservation=None,
                             state=runtime.State.DELIVERED, delivery=delivery)
    status = SimpleNamespace(ticket=ticket, obligation=obligation)
    verified = SimpleNamespace(ticket=ticket, obligation=obligation, merge_oid=merge, verification_digest="c" * 64)
    root_oid = "e" * 40
    ledger = runtime.Target(target.repository, "main", root_oid, "a" * 64)
    provider = helper.GitHubInitiativeEvidence(verify_push_checks=True)
    record = {"state": "completed"}
    monkeypatch.setattr(provider, "_subject", lambda _: (authority.worktree, record, packet, {}, root_oid))

    def read_control(handles):
        assert handles == (request.handle,)
        if ledger is None:
            return root_oid, {}
        return root_oid, {"integration/v2/target.json": runtime.encode(ledger)}

    def observe_status(handle, obligation_handle):
        assert (handle, obligation_handle) == (request.handle, obligation.handle)
        return status

    def verify_delivered(*handles):
        observe_status(*handles)
        return verified

    forge = SimpleNamespace(enrollment=SimpleNamespace(root_oid=root_oid), read_control=read_control)
    client = SimpleNamespace(configuration=lambda: (None, forge), status=observe_status,
                             verify_delivered=verify_delivered)
    monkeypatch.setattr(helper, "integration_native_client", lambda *_: nullcontext(client))

    def tick(*, observe_only=False):
        reopened = ic.ExecutionStore(path, initialize=False)
        controller = ic.InitiativeController(reopened, authority, writer, provider, registration=registration)
        return {row.slice_id: row for row in controller.advance_wave(
            grant, keys, capacity=None if observe_only else lambda: 1, observe_only=observe_only)}

    completion = runtime.Completion(request.handle, runtime.identity(delivery))
    for rows in ((), (completion,)):
        ledger = replace(ledger, completions=rows)
        reports = tick()
        assert reports["first"].reason == "native_push_checks_pending"
        assert reports["sibling"].reason == "worker_capacity"

    unrelated = replace(delivery, receipt_digest="d" * 64)
    failure = replace(completion, failure_digest="f" * 64)
    ledger = replace(ledger, completions=(replace(failure, delivery_digest=runtime.identity(unrelated)),))
    reports = tick()
    reader = ic.ExecutionStore(path, initialize=False)
    assert reader.result(first) is None
    assert [row.activation for row in reader.active(grant)] == [first]
    assert reader.worker_busy() and reader.execution(grant, "next") is None
    assert writer.created == [first]
    assert (reports["first"].state, reports["first"].reason) == ("uncertain", "native_observation_unproved")

    success = replace(completion, push_checks_digest="1" * 64, receipt_digest="2" * 64)
    if settlement != "success":
        ledger = replace(ledger, completions=(failure,))
        reports = tick()
        assert (reports["first"].state, reports["first"].reason) == ("blocked", "native_push_checks_failed")
        assert reports["sibling"].state == "session_ready"
        assert reader.execution(grant, "next") is None
        result = reader.result(first)
        assert result is not None and result[0] == "failed"
    else:
        ledger = replace(ledger, completions=(success,))
        reports = tick()
        assert reports["first"].state == "delivered"
        assert reports["next"].state == "session_ready"
        assert reader.result(first) == ("delivered", verified.verification_digest)
    assert first not in {row.activation for row in reader.active(grant)}

    if settlement in {"failure", "success"}:
        return
    retained = reader.result(first)
    assert retained is not None and retained[0] == "failed"
    sibling = reader.execution(grant, "sibling")
    assert sibling is not None
    before = effects(writer, registration)
    histories = {row: reader.history(row.activation_id) for row in (first, sibling.activation)}
    empty_ledger = replace(ledger, completions=())
    for ledger in (None, empty_ledger, replace(empty_ledger, completions=(completion,))):
        assert tick(observe_only=True)["first"].reason == "native_push_checks_failed"
        assert reader.result(first) == retained and not reader.worker_busy(except_grant=grant)

    wrong_result = failure if settlement == "wrong-failure-on-resume" else success
    contradictory = replace(wrong_result, delivery_digest=runtime.identity(unrelated))
    ledger = replace(empty_ledger, completions=(contradictory,))
    if settlement == "wrong-success-on-publication":
        # Production sibling readback constructs its own settled-only reader.
        monkeypatch.setattr(helper.GitHubInitiativeEvidence, "_subject", staticmethod(provider._subject))
        failed = reader.execution(grant, "first")
        assert failed is not None
        with pytest.raises(ic.core.Conflict, match="^worker_result_conflict$"):
            helper.require_wave_auto_outcome(SimpleNamespace(owner=l), reader, failed, retained)
    else:
        report = tick()["first"]
        assert (report.state, report.reason) == ("uncertain", "worker_result_conflict")

    # Losing the offending row after restart cannot clear the fence or issue the sibling's next effect.
    ledger = empty_ledger
    reopened = ic.ExecutionStore(path, initialize=False)
    reports = tick()
    assert reports["first"].reason == "worker_result_conflict"
    assert {row.activation for row in reopened.active(grant)} == {first, sibling.activation}
    assert reopened.worker_busy(except_grant=grant)
    other_grant = replace(approval, grant_id="b" * 64)
    other = ic.Activation.from_launch(other_grant, "first", first.launch, managed=True)
    assert not reopened._reserve(other)
    assert reopened.execution(grant, "next") is None
    assert {row: reopened.history(row.activation_id) for row in histories} == histories
    assert effects(writer, registration) == before
    with pytest.raises(ic.core.Conflict, match="^worker_result_conflict$"):
        reopened.result(first)
    with reopened._connect() as db:
        assert reopened._results(db, first) == [retained, ("completion_conflict", runtime.identity(contradictory))]
        proof, = db.execute("SELECT proof FROM worker_delivery_conflict WHERE activation_id=?",
                            (first.activation_id,)).fetchone()
    assert json.loads(proof) == {
        "verified_delivery_digest": completion.delivery_digest,
        "observed_delivery_digest": contradictory.delivery_digest,
        "completion_digest": runtime.identity(contradictory),
    }


@pytest.mark.parametrize("ci_policy", [False, True], ids=["no-ci-policy", "ci-policy"])
@pytest.mark.parametrize("later", ["pending", "unavailable", "absent"])
def test_service_reopens_failed_delivery_without_protected_work(enrolled, monkeypatch, ci_policy, later):
    custody, path, recipe, _, _, build = enrolled
    writer = HeldWriter(None)
    registration = Registration(writer)
    ticks, ci_reads, delivery_reads = [], [], []

    def manager():
        return build(lambda store: writer, registration=registration,
                     protected_tick=lambda _, activation: ticks.append(activation),
                     ci_reader=lambda activation, *_: ci_reads.append(activation))

    if ci_policy:
        enroll_ci(path, recipe)
    initial = manager()
    review = preview(initial, repair_classes=("none",))
    grant = initial.confirm(review, review.confirmation)
    writer.store = service.open_execution(custody)
    with writer.store._connect(write=True) as database:
        database.execute("CREATE UNIQUE INDEX active_target ON activation(target) "
                         "WHERE state NOT IN ('delivered', 'stopped', 'superseded')")
    approval = batch.authority.CustodyAuthority._review(grant, review.proposal, review.snapshot, None)
    activation = ic.Activation.from_launch(
        approval, "independent", initial.preflight(review.recipe, grant, "independent"), managed=True)
    provider = initial.provider
    seed(writer.store, activation, writer, registration, provider, "admitted")
    delivery = replace(provider.deliveries[activation.activation_id], merge_oid=oid("other"))
    observation = "pending"

    def observe(current, admission):
        assert current == activation and admission == provider.admissions[activation.activation_id]
        delivery_reads.append(observation)
        if observation == "pending":
            raise ic.core.Unavailable("integration_push_checks_pending")
        if observation == "failed":
            raise ic.core.Conflict("integration_push_checks_failed")
        if observation == "unavailable":
            raise OSError("fixture delivery read unavailable")
        return delivery if observation == "delivered" else None

    monkeypatch.setattr(provider, "observe_delivery", observe)
    report = initial.resume(grant)
    assert (report.state, report.reason) == ("admitted", "native_push_checks_pending")
    expected_ci_reads = [activation] if ci_policy else []
    assert ticks == [activation] and ci_reads == expected_ci_reads

    observation = "failed"
    report = initial.resume(grant)
    assert (report.state, report.reason) == ("blocked", "native_push_checks_failed")
    resumed = manager()
    store = writer.store = service.open_execution(custody)
    proof = store.result(activation)
    assert proof is not None and proof[0] == "failed"
    assert not store.active(grant) and not store.worker_busy()
    separate_approval = replace(approval, grant_id="b" * 64, slices=(ic.Slice("separate"),))
    separate_launch = replace(activation.launch, cycle_id="separate", checkout=str(path.parent / "separate"))
    separate = ic.Activation.from_launch(separate_approval, "separate", separate_launch, managed=True)
    assert store._reserve(separate)
    history = store.history(activation.activation_id)
    before = effects(writer, registration)
    # The result is already authoritative if Resume stopped before its report write.
    with store._connect(write=True) as database:
        database.execute("DELETE FROM initiative_progress WHERE grant_id=?", (grant,))
    status = service.read_status(custody, grant, clock=lambda: NOW)
    assert status["delivered_total"] == 0
    row, = status["slices"]
    assert (row["state"], row["reason"]) == ("blocked", "native_push_checks_failed")

    observation = later
    report = resumed.resume(grant)
    assert (report.state, report.reason, ticks, ci_reads) == (
        "blocked", "native_push_checks_failed", [activation], expected_ci_reads)
    assert delivery_reads == ["pending", "failed", later]
    assert store.result(activation) == proof
    assert service.Evidence(store).snapshot(grant).reports[activation.slice_id] == report

    observation = "delivered"
    report = resumed.resume(grant)
    assert (report.state, report.reason) == ("uncertain", "worker_result_conflict")
    assert delivery_reads[-1] == "delivered"
    observation = "absent"
    assert resumed.resume(grant).reason == "worker_result_conflict"
    with pytest.raises(ic.core.Conflict, match="worker_result_conflict"):
        store.result(activation)
    with store._connect() as db:
        assert {row[0] for row in db.execute("SELECT outcome FROM worker_result")} == {"failed", "delivered"}
        conflicting, = db.execute("SELECT proof FROM worker_delivery_conflict WHERE activation_id=?",
                                  (activation.activation_id,)).fetchone()
        assert json.loads(conflicting)["merge_oid"] == delivery.merge_oid
    assert [row.activation for row in store.active(grant)] == [activation]
    assert store.history(activation.activation_id) == history and effects(writer, registration) == before
    assert ticks == [activation] and ci_reads == expected_ci_reads


def test_supervised_failure_cannot_settle_an_unresolved_publication(enrolled, monkeypatch):
    custody, _, _, _, _, build = enrolled
    writer = HeldWriter(None)
    registration = Registration(writer)
    manager = build(lambda store: writer, registration=registration)
    review = preview(manager)
    grant = manager.confirm(review, review.confirmation)
    store = writer.store = service.open_execution(custody)
    approval = batch.authority.CustodyAuthority._review(grant, review.proposal, review.snapshot, None)
    activation = ic.Activation.from_launch(
        approval, "independent", manager.preflight(review.recipe, grant, "independent"), managed=True)
    seed(store, activation, writer, registration, manager.provider, "dispatched")
    unresolved = True

    def reconcile(current):
        assert current == activation
        if unresolved:
            raise ic.core.Unavailable("initiative_publication_unresolved")

    def fail_delivery(current, _admission):
        assert not unresolved and current == activation
        raise ic.core.Conflict("integration_push_checks_failed")

    manager.reconcile_publication = reconcile
    monkeypatch.setattr(manager.provider, "observe_delivery", fail_delivery)
    report = manager.resume(grant)
    assert (report.state, report.reason) == ("uncertain", "initiative_publication_unresolved")
    assert store.worker_busy() and store.result(activation) is None
    execution = store.execution(grant, activation.slice_id)
    assert execution is not None and execution.admission is None
    unresolved = False
    assert manager.resume(grant).state == "admitted"
    assert manager.resume(grant).reason == "native_push_checks_failed"
    assert not store.worker_busy()


def test_service_concurrent_failed_delivery_fences_pending_protected_work(enrolled, monkeypatch):
    custody, path, recipe, _, _, build = enrolled
    enroll_ci(path, recipe)
    writer = HeldWriter(None)
    registration = Registration(writer)
    ports = []
    failed = False

    def read_journal():
        return service.open_execution(l.Custody(custody.common))

    def record_port(name, current):
        assert current == activation
        ports.append((name, read_journal().result(current)))

    def manager():
        return build(lambda store: writer, registration=registration,
                     ci_reader=lambda current, *_: record_port("ci", current),
                     protected_tick=lambda _, current: record_port("protected", current))

    pending_manager, failure_manager = manager(), manager()
    review = preview(pending_manager, repair_classes=("none",))
    grant = pending_manager.confirm(review, review.confirmation)
    writer.store = read_journal()
    approval = batch.authority.CustodyAuthority._review(grant, review.proposal, review.snapshot, None)
    activation = ic.Activation.from_launch(
        approval, "independent", pending_manager.preflight(review.recipe, grant, "independent"), managed=True)
    provider = pending_manager.provider
    seed(writer.store, activation, writer, registration, provider, "admitted")

    def observe(current, admission):
        assert current == activation and admission == provider.admissions[activation.activation_id]
        if failed:
            raise ic.core.Conflict("integration_push_checks_failed")
        raise ic.core.Unavailable("integration_push_checks_pending")

    advance_repair = service.repair.Recovery.advance

    def record_repair(recovery, active, *args):
        record_port("repair", active.activation)
        return advance_repair(recovery, active, *args)

    monkeypatch.setattr(provider, "observe_delivery", observe)
    monkeypatch.setattr(service.repair.Recovery, "advance", record_repair)
    pending = pending_manager.resume(grant)
    assert (pending.state, pending.reason) == ("admitted", "native_push_checks_pending")
    assert ports == [("ci", None), ("repair", None), ("protected", None)]
    ports.clear()

    advance_wave = ic.InitiativeController.advance_wave
    competing_report = None
    failed_proof = None

    def interleave(controller, *args, **kwargs):
        nonlocal failed, competing_report, failed_proof
        reports = advance_wave(controller, *args, **kwargs)
        if not failed:
            assert reports == (pending,)
            # Pause A after it gets its pending report. Run B on a separate thread,
            # waiting for its commit or bounded lock contention before A continues.
            failed = True
            try:
                competing_report = pool.submit(failure_manager.resume, grant).result(timeout=5)
            except ic.core.Unavailable as error:
                assert str(error) == "initiative_effect_lock_busy"
            reader = read_journal()
            failed_proof = reader.result(activation)
            if failed_proof is not None:
                assert failed_proof[0] == "failed"
                assert competing_report is not None
                assert (competing_report.state, competing_report.reason) == ("blocked", "native_push_checks_failed")
                assert service.Evidence(reader).snapshot(grant).reports[activation.slice_id] == competing_report
            elif competing_report is not None:
                assert competing_report.reason == "initiative_effect_lock_busy"
        return reports

    with ThreadPoolExecutor(max_workers=1) as pool:
        monkeypatch.setattr(ic.InitiativeController, "advance_wave", interleave)
        resumed = pending_manager.resume(grant)
    assert failed
    if failed_proof is None:
        # A serialized tick can finish its protected work before B records failure.
        competing_report = failure_manager.resume(grant)
    reader = read_journal()
    proof = reader.result(activation)
    assert proof is not None and proof[0] == "failed"
    assert competing_report is not None
    assert (competing_report.state, competing_report.reason) == ("blocked", "native_push_checks_failed")
    persisted = service.Evidence(reader).snapshot(grant).reports[activation.slice_id]
    work_after_failure = [name for name, result in ports if result is not None]
    assert persisted == competing_report and not work_after_failure, (
        f"Persisted {persisted.state}/{persisted.reason}; work after failure: {work_after_failure}"
    )
    if failed_proof is not None:
        assert proof == failed_proof and (resumed.state, resumed.reason) != (pending.state, pending.reason)


@pytest.mark.parametrize("stop", ["initiative_authority_unavailable", "initiative_qualification_changed"])
def test_temporary_authority_hold_keeps_the_original_session_reservation(managed, stop):
    _, authority, writer, _, _, run = managed
    grant = "a" * 64
    assert run.advance(grant).state == "session_ready"
    activation, = writer.created
    history = run.store.history(activation.activation_id)
    authority.mutation_stop = stop
    report = run.advance(grant)
    assert (report.state, report.reason) == ("reconciling", stop)
    assert run.store.history(activation.activation_id) == history
    assert run.store.result(activation) is None
    assert run.store.worker_busy()
    assert not writer.prompted
    authority.mutation_stop = None
    assert run.advance(grant).state == "held"
    assert writer.created == writer.prompted == [activation]


def test_revocation_does_not_settle_an_issued_session(managed):
    _, authority, writer, _, _, run = managed
    grant = "a" * 64
    assert run.advance(grant).state == "session_ready"
    activation, = writer.created
    authority.mutation_stop = "initiative_grant_revoked"
    assert run.advance(grant).state == "blocked"
    assert run.store.result(activation) is None
    assert run.store.worker_busy()
    assert not writer.prompted


@pytest.mark.parametrize("wave", [False, True])
def test_conflict_discovered_on_readback_holds_an_unclaimed_dependent(managed, monkeypatch, wave):
    _, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    first = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    seed(run.store, first, writer, registration, provider, "admitted")
    original = provider.deliveries[first.activation_id]
    assert run.store._append(run.store.activation(first.activation_id), "delivered", original)
    provider.deliveries[first.activation_id] = replace(original, merge_oid=oid("other"))
    monkeypatch.setattr(authority, "preflight", lambda *_: pytest.fail("dependent preflight on conflicting evidence"))

    def advance():
        if wave:
            return run.advance_wave(grant, frozenset(("first", "next")), capacity=lambda: 2)[0]
        return run.advance(grant)

    assert advance().reason == "worker_result_conflict"
    provider.deliveries[first.activation_id] = original
    assert advance().reason == "worker_result_conflict"
    assert run.store.execution(grant, "next") is None
    assert run.store.delivered(first.target, "first") == ()


STATES = {
    "session_claimed": "session_ready", "dispatch_claimed": "held",
    "registration_claimed": "registered", "release_claimed": "release_accepted",
    "release_accepted": "dispatched", "dispatched": "admitted", "admitted": "delivered",
}


def seed(store, activation, writer, registration, provider, state, *, disjoint=frozenset()):
    """Simulate a crash between a native effect and its receipt."""
    a = activation
    assert store._reserve(a, disjoint=disjoint)

    def record(next_state, proof=None):
        current = store.activation(a.activation_id)
        assert store._append(current, next_state, proof)

    record("session_claimed")
    writer.create_session(a)
    if state == "session_claimed":
        return
    record("session_ready")
    record("dispatch_claimed")
    writer.dispatch(a)
    if state == "dispatch_claimed":
        return
    record("held")
    record("registration_claimed")
    registration.receipt = ic.RegistrationReceipt(a.activation_id, a.launch.cycle_id, a.launch.launch_digest, "7" * 64)
    if state == "registration_claimed":
        return
    record("registered", registration.receipt)
    record("release_claimed")
    writer.release_locked = True
    writer.release_receipt = replace(writer.release(a), delivered=True)
    writer.release_locked = False
    if state == "release_claimed":
        return
    record("release_accepted")
    if state == "release_accepted":
        return
    record("dispatched")
    admission = provider.admit(a)
    if state == "admitted":
        record("admitted", admission)
        provider.land(admission)


def effects(writer, registration):
    return tuple(len(items) for items in (writer.created, writer.prompted, registration.calls, writer.release_calls))


@pytest.mark.parametrize("competing", ["failure", "failure_with_repair", "different_merge", "identical",
                                       "same_merge_new_tip"])
def test_managed_serial_delivery_reconciles_an_outcome_committed_during_readback(managed, monkeypatch, competing):
    path, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    activation = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    seed(run.store, activation, writer, registration, provider, "admitted")
    incoming = provider.deliveries[activation.activation_id]
    winner = {
        "failure": None,
        "failure_with_repair": None,
        "different_merge": replace(incoming, merge_oid=oid("other")),
        "identical": incoming,
        "same_merge_new_tip": replace(incoming, receipt_digest="6" * 64),
    }[competing]
    if competing == "failure_with_repair":
        monkeypatch.setattr(run.store, "_unsettled_repair", lambda *_: True)

    def observe(*_):
        # A second connection commits after the first tick's result() read.
        other = ic.ExecutionStore(path, initialize=False)
        current = other.activation(activation.activation_id)
        assert current is not None and current.state == "admitted"
        if winner is None:
            other.record_result(activation, "failed", "f" * 64)
        else:
            assert other._append(current, "delivered", winner)
        return incoming

    monkeypatch.setattr(provider, "observe_delivery", observe)
    report = run.advance(grant)
    retained = run.store.activation(activation.activation_id)
    assert retained is not None and retained.delivery == winner
    if competing in {"identical", "same_merge_new_tip"}:
        assert winner is not None
        assert report.state == "delivered"
        assert run.store.result(activation) == ("delivered", winner.receipt_digest)
        assert [event.state for event in run.store.history(activation.activation_id)].count("delivered") == 1
    else:
        assert (report.state, report.reason) == ("uncertain", "worker_result_conflict")
        with run.store._connect() as database:
            results = run.store._results(database, activation)
            assert [outcome for outcome, _ in results] == [
                "failed" if winner is None else "delivered", "delivered"]
            row = database.execute("SELECT proof FROM worker_delivery_conflict WHERE activation_id=?",
                                   (activation.activation_id,)).fetchone()
            assert ic._load_proof(ic.Delivery, row["proof"]) == incoming
        assert run.store.delivered(activation.target, "first") == ()


def test_managed_delivery_keeps_exact_admission_and_unsettled_repair_guard(managed, monkeypatch):
    _, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    activation = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    seed(run.store, activation, writer, registration, provider, "admitted")
    retained = run.store.activation(activation.activation_id)
    assert retained is not None and retained.admission is not None
    delivery = provider.deliveries[activation.activation_id]
    with monkeypatch.context() as pending:
        pending.setattr(run.store, "_unsettled_repair", lambda *_: True)
        assert not run.store._append(retained, "delivered", delivery)
    unbound = replace(retained, admission=replace(retained.admission, receipt_digest="d" * 64))
    assert not run.store._append(unbound, "delivered", delivery)
    assert run.store.activation(activation.activation_id) == retained
    assert run.store.result(activation) is None
    assert run.store._append(retained, "delivered", delivery)


@pytest.mark.parametrize("unavailable", [False, True])
def test_wave_reads_publication_and_siblings_after_inconclusive_admission(managed, monkeypatch, unavailable):
    _, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = replace(authority.approval(grant), slices=(
        ic.Slice("first"), ic.Slice("next"), ic.Slice("independent")))
    keys = frozenset(("first", "next", "independent"))
    first, sibling = (ic.Activation.from_launch(approval, key, authority.preflight(approval, key), managed=True)
                      for key in ("first", "next"))
    seed(run.store, first, writer, registration, provider, "dispatched")
    seed(run.store, sibling, writer, registration, provider, "dispatch_claimed", disjoint=keys)
    reads = []
    publications = []

    def observe(activation):
        reads.append(activation)
        if unavailable:
            raise ic.core.Unavailable("fixture_admission_unavailable")
        return replace(provider.admissions[first.activation_id], activation_id=sibling.activation_id)

    monkeypatch.setattr(provider, "observe_admission", observe)
    monkeypatch.setattr(authority, "approval", lambda *_: pytest.fail("admission uncertainty prompted new authority"))
    before = effects(writer, registration)
    reports = run.advance_wave(grant, keys, capacity=lambda: 3, reconcile_publication=publications.append)
    assert reads == publications == [first]
    assert [(report.slice_id, report.state, report.reason) for report in reports] == [
        ("first", "uncertain", "native_observation_unproved"), ("next", "held", None)]
    assert {row.activation.slice_id: row.state for row in run.store.active(grant)} == {
        "first": "dispatched", "next": "held"}
    assert effects(writer, registration) == before


@pytest.mark.parametrize("observe_only", [False, True])
def test_wave_keeps_matching_admission_pending_until_publication_settles(managed, monkeypatch, observe_only):
    _, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    keys = ("first", "next", "independent")
    wave = frozenset(keys)
    approval = replace(authority.approval(grant), slices=tuple(ic.Slice(key) for key in keys))
    first, sibling, waiting = (
        ic.Activation.from_launch(approval, key, authority.preflight(approval, key), managed=True) for key in keys)
    store = run.store
    writers = {key: HeldWriter(store) for key in keys}
    writers["first"] = writer
    registrations = {key: Registration(writers[key]) for key in keys}
    registrations["first"] = registration
    run = ic.InitiativeController(store, authority, WaveWriters(writers), provider,
                                  registration=WaveRegistrations(registrations))
    seed(store, first, writer, registration, provider, "release_accepted")
    seed(store, sibling, writers["next"], registrations["next"], provider, "dispatched", disjoint=wave)
    del provider.admissions[sibling.activation_id]
    seed(store, waiting, writers["independent"], registrations["independent"], provider, "session_claimed", disjoint=wave)
    assert run._advance_active(store.activation(waiting.activation_id)).state == "session_ready"
    monkeypatch.setattr(authority, "approval", lambda _: approval)
    reads, publications = [], []
    observe = provider.observe_admission
    unresolved = True

    def read(activation):
        reads.append(activation)
        return observe(activation)

    def reconcile(activation):
        publications.append(activation)
        if activation == first and unresolved:
            raise ic.core.Unavailable("initiative_publication_unresolved")

    def tick():
        reads.clear()
        publications.clear()
        return {row.slice_id: (row.state, row.reason) for row in run.advance_wave(
            grant, wave, capacity=None if observe_only else lambda: len(wave),
            reconcile_publication=reconcile, observe_only=observe_only)}

    monkeypatch.setattr(provider, "observe_admission", read)
    monkeypatch.setattr(provider, "observe_delivery", lambda *_: pytest.fail("delivery observation before admission"))
    expected_hold = {
        "first": ("uncertain", "initiative_publication_unresolved"),
        "next": ("dispatched", None),
        "independent": ("blocked", "initiative_launch_decision_unavailable" if observe_only else "wave_uncertain"),
    }
    before = {key: effects(writers[key], registrations[key]) for key in keys}
    assert tick() == expected_hold
    assert publications == [first, sibling]
    assert reads == [sibling]
    history = store.history(first.activation_id)
    assert history[-1].state == "dispatched"

    admission = provider.admit(first)
    assert tick() == expected_hold
    assert publications == reads == [first, sibling]
    assert store.history(first.activation_id) == history
    assert store.activation(first.activation_id).admission is None
    assert store.activation(waiting.activation_id).state == "session_ready"
    assert {key: effects(writers[key], registrations[key]) for key in keys} == before

    unresolved = False
    assert tick() == {
        **expected_hold, "first": ("admitted", None),
        "independent": expected_hold["independent"] if observe_only else ("held", None),
    }
    assert publications == reads == [first, sibling]
    assert store.activation(first.activation_id).admission == admission
    assert store.history(first.activation_id) == (*history, ic.Event("admitted", admission.receipt_digest))
    assert writer.release_calls == [first]
    assert writers["independent"].prompted == ([] if observe_only else [waiting])


@pytest.mark.parametrize(("initial", "native", "observe_only"), [
    ("registered", "consumed", False),
    ("release_claimed", "consumed", False),
    ("release_accepted", "consumed", False),
    ("release_claimed", "consumed", True),
    ("release_claimed", "in_flight", False),
    ("release_accepted", "missing", False),
])
def test_wave_reconciles_consumed_release_before_sibling_effects(managed, monkeypatch, initial, native, observe_only):
    _, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    keys = ("first", "next", "independent", "fresh")
    wave = frozenset(keys)
    approval = replace(authority.approval(grant), slices=tuple(ic.Slice(key) for key in keys))
    first, claimed, waiting = (
        ic.Activation.from_launch(approval, key, authority.preflight(approval, key), managed=True) for key in keys[:3])
    if initial == "registered":
        seed(run.store, first, writer, registration, provider, "registration_claimed")
        assert run.advance(grant).state == "registered"
        release = writer.release

        def consume(activation):
            writer.release_receipt = replace(release(activation), delivered=True)
            return writer.release_receipt

        monkeypatch.setattr(writer, "release", consume)
    else:
        seed(run.store, first, writer, registration, provider, initial)
        if native == "in_flight":
            writer.release_receipt = replace(writer.release_receipt, delivered=False)
        elif native == "missing":
            writer.release_receipt = None
    seed(run.store, claimed, writer, registration, provider, "dispatch_claimed", disjoint=wave)
    seed(run.store, waiting, writer, registration, provider, "session_claimed", disjoint=wave)
    assert run._advance_active(run.store.activation(waiting.activation_id)).state == "session_ready"

    def forbidden(*_):
        pytest.fail("release reconciliation must not observe or write provider admission or delivery")

    for name in ("observe_admission", "observe_delivery", "admit", "land"):
        monkeypatch.setattr(provider, name, forbidden)
    publications, release_reads, preflights = [], [], []
    observe_release, preflight = writer.observe_release, authority.preflight

    def read_release(activation):
        release_reads.append(activation)
        return observe_release(activation)

    def prepare(accepted, key):
        preflights.append(key)
        return preflight(accepted, key)

    def reconcile(activation):
        publications.append(activation)
        raise ic.core.Unavailable("initiative_publication_unresolved")

    monkeypatch.setattr(authority, "approval", lambda _: approval)
    monkeypatch.setattr(authority, "preflight", prepare)
    monkeypatch.setattr(writer, "observe_release", read_release)
    before = effects(writer, registration)
    reports = {row.slice_id: (row.state, row.reason) for row in run.advance_wave(
        grant, wave, capacity=lambda: len(wave), reconcile_publication=reconcile, observe_only=observe_only)}
    assert reports["next"] == ("held", None)
    assert release_reads == ([] if initial == "registered" else [first])
    assert publications == ([first] if native == "consumed" else [])
    retained = run.store.activation(first.activation_id)
    assert retained is not None and retained.activation == first
    assert retained.state == ("dispatched" if initial == "release_accepted" and native == "consumed"
                              else "release_accepted")
    assert writer.release_calls == [first]
    assert run.store.result(first) is None
    if native != "in_flight":
        reason = "initiative_publication_unresolved" if native == "consumed" else "native_observation_unproved"
        assert reports["first"] == ("uncertain", reason)
        hold = "initiative_launch_decision_unavailable" if observe_only else "wave_uncertain"
        assert reports["independent"] == ("blocked", hold)
        assert run.store.activation(waiting.activation_id).state == "session_ready"
        assert run.store.execution(grant, "fresh") is None
        assert preflights == []
        assert effects(writer, registration) == (*before[:3], 1)
    else:
        assert reports["first"] == ("release_accepted", None)
        assert reports["independent"] == ("held", None)
        assert reports["fresh"] == ("session_ready", None)
        assert writer.prompted[-1] == waiting
        assert writer.created[-1].slice_id == "fresh"

    if native == "consumed" and retained.state == "release_accepted" and not observe_only:
        release_reads.clear()
        publications.clear()
        assert {row.slice_id: row.state for row in run.advance_wave(
            grant, wave, capacity=lambda: len(wave), reconcile_publication=publications.append)} == {
            "first": "dispatched", "next": "registered", "independent": "held", "fresh": "session_ready"}
        assert release_reads == publications == [first]
        assert writer.release_calls == [first]


@pytest.mark.parametrize("state", STATES)
def test_auto_receipts_survive_authority_stop(managed, state):
    _, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    a = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    seed(run.store, a, writer, registration, provider, state)
    before = effects(writer, registration)
    authority.mutation_stop = "initiative_grant_revoked"
    assert run.advance(grant).state == STATES[state]
    assert effects(writer, registration) == before


@pytest.mark.parametrize("stop", ["initiative_grant_inactive", "initiative_grant_revoked"])
@pytest.mark.parametrize("problem", [
    "missing_session", "wrong_session", "missing_message", "wrong_message", "missing_registration",
    "wrong_registration", "missing_release", "wrong_release", "in_flight", "missing_admission", "missing_delivery",
])
@pytest.mark.parametrize("reopen", [False, True])
def test_inconclusive_readback_leaves_cursor_and_history_unchanged(managed, stop, problem, reopen):
    path, authority, writer, provider, registration, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    a = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    state = {"session": "session_claimed", "message": "dispatch_claimed", "registration": "registration_claimed",
             "release": "release_claimed", "flight": "release_accepted", "admission": "dispatched",
             "delivery": "admitted"}[problem.split("_")[-1]]
    seed(run.store, a, writer, registration, provider, state)
    authority.mutation_stop = stop
    if reopen:
        run = ic.InitiativeController(ic.ExecutionStore(path, initialize=False), authority, writer, provider,
                                      registration=registration)
    before = run.store.history(a.activation_id), effects(writer, registration)
    if problem == "wrong_session":
        writer.sessions[a.session_id] = replace(writer.sessions[a.session_id], agent="plan")
    elif problem == "wrong_message":
        writer.messages[a.message_id] = replace(writer.messages[a.message_id], message_id="msg_other")
    elif problem == "wrong_registration":
        registration.receipt = replace(registration.receipt, cycle_id="other")
    elif problem == "wrong_release":
        writer.release_receipt = replace(writer.release_receipt, activation_id="b" * 64)
    elif problem == "in_flight":
        writer.release_receipt = replace(writer.release_receipt, delivered=False)
    elif problem == "missing_registration":
        registration.receipt = None
    elif problem == "missing_release":
        writer.release_receipt = None
    else:
        writer.hide_sessions = problem == "missing_session"
        writer.hide_dispatches = problem == "missing_message"
        provider.admissions.clear()
        provider.deliveries.clear()
    run.advance(grant)
    retained = run.store.activation(a.activation_id)
    assert retained is not None and retained.state == state
    assert (run.store.history(a.activation_id), effects(writer, registration)) == before


@pytest.mark.parametrize("draft_only", [False, True])
@pytest.mark.parametrize("revoked", [False, True])
@pytest.mark.parametrize("missing_sibling", [False, True])
@pytest.mark.parametrize("state", list(STATES)[:-1])
def test_draft_observation_is_independent_of_launch_permission(tmp_path, draft_only, revoked, missing_sibling, state):
    spec = {k: selection()[k] for k in ("first", "independent")}

    class Runtime(Fixture):
        base_branch = "main"
        accepted = False

        def draft_only(self):
            return draft_only

        def recipe(self):
            if not draft_only:
                return super().recipe()
            return service.RuntimeRecipe(tmp_path, "docs/initiatives/test/MANIFEST.json", "fixture", "build",
                tuple(service.SliceRecipe(k, k, k, "fixture", "critical", "docs/plan.json", "1" * 64) for k in spec))

        def preview_slice(self, recipe, key):
            path, plan = super().preview_slice(recipe, key)
            return path, {**plan, "base_head": oid("base")}

        def require_routes(self, workers):
            if self.accepted and missing_sibling and "independent" in workers:
                raise ValueError("sibling unavailable")

    runtime = Runtime(tmp_path)
    if draft_only:
        for key, item in spec.items():
            item.update(cycle_id=key, risk="critical")
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    runtime.grant = grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    graph = review["graph"]
    approval = batch.authority.CustodyAuthority._review(grant, *batch.authority.read_grant(runtime.custody, grant), None)
    a = ic.Activation.from_launch(approval, "first", runtime.launch(grant, graph, "first"), managed=True)
    writer = runtime.worker_writer(graph["workers"]["first"])
    registration = runtime.registrars["first"]
    seed(writer.store, a, writer, registration, runtime.provider, state)
    if revoked:
        batch.authority.revoke_grant(runtime.custody, grant, reason_digest="e" * 64, revoked_at=NOW)

    runtime.accepted = True
    before = effects(writer, registration)
    result = batch.build(copy(runtime), grant, lambda: NOW if revoked else EXPIRES)
    expected = "dispatched" if state == "dispatched" else STATES[state]
    assert result["first"]["state"] == expected
    assert result["first"]["reason"] == ("initiative_grant_revoked" if revoked else "initiative_grant_inactive")
    assert result["independent"]["state"] == "blocked"
    assert writer.store.activation(a.activation_id).state == expected
    assert effects(writer, registration) == before and set(runtime.workers) == {"first"}


@pytest.mark.parametrize("revoked", [False, True])
@pytest.mark.parametrize("ci", ["pending", "green"])
def test_stopped_service_does_not_authorize_a_protected_tick(enrolled, revoked, ci):
    custody, _, _, _, value, build = enrolled
    writer = HeldWriter(None)
    registration = Registration(writer)
    writes = []

    def tick(recipe, activation):
        writes.append(ci)

    manager = build(lambda store: writer, registration=registration, protected_tick=tick)
    approval = preview(manager)
    grant = manager.confirm(approval, approval.confirmation)
    writer.store = service.open_execution(custody)
    for _ in range(4):
        manager.resume(grant)
    assert writer.release_receipt is not None
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    if revoked:
        batch.authority.revoke_grant(custody, grant, reason_digest="e" * 64, revoked_at=NOW)
    else:
        value["now"] = EXPIRES
    manager.resume(grant)
    retained = writer.store.execution(grant, "independent")
    assert retained is not None and retained.state == "dispatched"
    assert not writes


@pytest.mark.parametrize("hold", ["initiative_qualification_changed", "initiative_authority_unavailable"])
def test_protected_tick_resumes_after_qualification_returns(enrolled, hold):
    custody, _, _, _, value, build = enrolled
    writer = HeldWriter(None)
    registration = Registration(writer)
    writes = []
    manager = build(lambda store: writer, registration=registration,
                    protected_tick=lambda _, activation: writes.append(activation))
    review = preview(manager)
    grant = manager.confirm(review, review.confirmation)
    writer.store = service.open_execution(custody)
    for _ in range(4):
        manager.resume(grant)
    activation, = writer.created
    assert writer.release_receipt is not None
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    qualification = value["binding"]["qualification_digest"]
    live_binding = manager.live_binding
    if hold == "initiative_authority_unavailable":
        def unavailable(_):
            raise OSError("fixture authority offline")

        manager.live_binding = unavailable
    else:
        value["binding"]["qualification_digest"] = "0" * 64
    report = manager.resume(grant)
    assert (report.state, report.reason) == ("reconciling", hold)
    assert not writes
    retained = writer.store.activation(activation.activation_id)
    assert retained is not None and retained.state == "dispatched"
    assert writer.store.result(activation) is None and writer.store.worker_busy()
    value["binding"]["qualification_digest"] = qualification
    manager.live_binding = live_binding
    assert manager.resume(grant).state == "dispatched"
    assert writes == [activation]


def test_observe_only_supervised_recovers_claims_without_issuing_followups(enrolled, monkeypatch):
    custody, _, _, _, _, build = enrolled
    writer = HeldWriter(None)
    registration = Registration(writer)
    publications = []

    def forbidden(*_):
        pytest.fail("observation-only Resume attempted authority or a new effect")

    manager = build(lambda store: writer, registration=registration, protected_tick=forbidden,
                    ci_reader=forbidden)
    manager.reconcile_publication = publications.append
    review = preview(manager)
    grant = manager.confirm(review, review.confirmation)
    writer.store = service.open_execution(custody)
    assert manager.resume(grant).state == "session_ready"
    assert manager.resume(grant).state == "held"
    activation, = writer.created
    registration.lost = True
    assert manager.resume(grant).state == "uncertain"

    def observe():
        with monkeypatch.context() as stopped:
            for name in ("live_binding", "committed_scope", "preflight", "prior_delivery", "handoffs", "_reserve_guard"):
                stopped.setattr(manager, name, forbidden)
            return manager.resume(grant, observe_only=True)

    assert observe().state == "registered"
    assert observe().state == "blocked"
    assert not writer.release_calls
    writer.lose_release = True
    assert manager.resume(grant).state == "uncertain"
    receipt = writer.release_receipt
    assert receipt is not None
    writer.release_receipt = None
    report = observe()
    assert report.state == "uncertain" and writer.store.worker_busy()
    writer.release_receipt = replace(receipt, delivered=True)
    assert observe().state == "release_accepted"
    assert publications == [activation]
    assert observe().state == "dispatched"
    assert publications == [activation, activation]
    admission = manager.provider.admit(activation)
    assert observe().state == "admitted"
    manager.provider.land(admission)
    assert observe().state == "delivered"
    assert observe().state == "blocked"
    assert effects(writer, registration) == (1, 1, 1, 1)


def test_auto_initial_persistence_rejects_renewal_after_recomputation(enrolled, monkeypatch):
    custody, path, recipe, _, value, build = enrolled
    keys = ("first", "independent")
    value["manifest"]["slices"][1]["depends_on"] = []
    original = recipe["slices"]["independent"]
    recipe.update(schema_version=6, workers={key: selection()[key] for key in keys}, slices={
        key: dict(original, branch="dbsctr/" + key, cycle_id=key) for key in keys})
    path.write_text(json.dumps(recipe))
    manager = build(registration=Registration(HeldWriter(None)))
    wave = Wave(custody.common)
    wave.configure_auto(manager)
    current = wave.wave_qualification()
    renewed = {**current, "proof": {"valid_from": NOW, "valid_until": "2026-11-24T21:00:00Z",
                                      "evidence_digest": "b" * 64}}
    manager.clock = lambda: NOW
    review = manager.preview(keys, operator_id="operator-1", expires_at=EXPIRES, wave_limit=2)
    assert batch.authority.require_wave(review.proposal, lambda: renewed, manager.clock) == 2
    monkeypatch.setattr(sys, "stdin", Terminal(*(f"BEGIN {key} {l.digest([key, None])}" for key in keys),
                                                review.confirmation))
    local = [current]
    remote = []

    def qualify_original():
        assert local[0] == current
        remote.append(current)
        return current

    def renew_after_locations(checkouts, project):
        wave.require_wave_locations(checkouts, project)
        local[0] = renewed

    manager.wave_qualification = qualify_original
    manager.wave_locations = renew_after_locations
    manager.wave_local_qualification = lambda: local[0]
    with pytest.raises(ValueError, match="initiative_wave_qualification_changed"):
        manager.confirm(review)
    assert remote == [current] and local[0] == renewed
    assert not (custody.directory / "initiative-execution.sqlite").exists()
    with pytest.raises(FileNotFoundError):
        batch.authority.read_grant(custody, review.grant_digest)


def test_observe_only_returns_delivery_ahead_of_a_siblings_permission_hold(enrolled, monkeypatch):
    custody, path, recipe, _, value, build = enrolled
    keys = ("first", "independent")
    value["manifest"]["slices"][1]["depends_on"] = []
    original = recipe["slices"]["independent"]
    recipe.update(schema_version=6, workers={key: selection()[key] for key in keys}, slices={
        key: dict(original, branch="dbsctr/" + key, cycle_id=key) for key in keys})
    path.write_text(json.dumps(recipe))
    writer = HeldWriter(None)
    registration = Registration(writer)

    def forbidden(*_):
        pytest.fail("observation-only wave attempted a new effect")

    manager = build(lambda store: writer, registration=registration, protected_tick=forbidden)
    manager.preflight = lambda r, g, k: ic.Launch(l.digest(k), oid("base"), str(path.parent / k), k, "build")
    Wave(custody.common).configure_auto(manager)
    review = manager.preview(keys, operator_id="operator-1", expires_at=EXPIRES, wave_limit=2)
    lines = [f"BEGIN {key} {l.digest([key, None])}" for key in keys]
    monkeypatch.setattr(sys, "stdin", Terminal(*lines, review.confirmation))
    grant = manager.confirm(review)
    store = writer.store = service.open_execution(custody)
    approval = batch.authority.CustodyAuthority._review(grant, review.proposal, review.snapshot, None)
    current_recipe = service.read_recipe(custody)
    producer, sibling = (ic.Activation.from_launch(
        approval, key, manager.preflight(current_recipe, grant, key), managed=True) for key in keys)
    seed(store, producer, writer, registration, manager.provider, "admitted")
    assert store._reserve(sibling, disjoint=frozenset(keys), limit=2)
    before = effects(writer, registration), store.history(sibling.activation_id)
    for name in ("live_binding", "preflight", "wave_qualification", "handoffs", "_reserve_guard"):
        monkeypatch.setattr(manager, name, forbidden)

    report = manager.resume(grant, observe_only=True)
    assert (report.state, report.slice_id) == ("delivered", producer.slice_id)
    reports = service.Evidence(store).snapshot(grant).reports
    assert reports[producer.slice_id] == report
    assert (reports[sibling.slice_id].state, reports[sibling.slice_id].reason) == (
        "blocked", "initiative_launch_decision_unavailable")
    assert (effects(writer, registration), store.history(sibling.activation_id)) == before
    assert manager.resume(grant, observe_only=True).reason == "initiative_launch_decision_unavailable"


def test_legacy_index_migrates_atomically_and_blocks_other_grants(managed):
    path, authority, _, _, _, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    with run.store._connect(write=True) as database:
        database.execute("CREATE UNIQUE INDEX active_target ON activation(target) "
                         "WHERE state NOT IN ('delivered', 'stopped', 'superseded')")
    keys = frozenset(("first", "next"))

    def activation(key, grant_id=grant):
        return ic.Activation.from_launch(replace(approval, grant_id=grant_id), key,
            authority.preflight(approval, key), managed=True)

    first = activation("first")
    assert run.store._reserve(first)
    assert not run.store._reserve(activation("next"))
    barrier = Barrier(2, timeout=5)

    def race(_):
        store = ic.ExecutionStore(path, initialize=False)
        barrier.wait()
        return store._reserve(activation("next"), disjoint=keys)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(race, range(2))) == 1
    assert len(run.store.active(grant)) == 2
    assert not run.store._reserve(activation("next", "b" * 64), disjoint=keys)
    assert len(run.store.history(first.activation_id)) == 1


@pytest.mark.parametrize("draft_first", [True, False])
@pytest.mark.parametrize("draft_target", ["main", "release"])
def test_draft_and_managed_registration_share_claim_exclusion(enrolled, draft_first, draft_target):
    custody, _, _, _, _, build = enrolled
    writer = HeldWriter(None)
    manager = build(lambda store: writer, registration=Registration(writer))
    approval = preview(manager)
    grant = manager.confirm(approval, approval.confirmation)
    writer.store = service.open_execution(custody)

    class Draft(Fixture):
        def binding(self, _recipe):
            return {**super().binding(_recipe), "target_ref": "refs/heads/" + draft_target}

    runtime = Draft(custody.common)
    claims = {"first": selection()["first"]}
    review = batch.prepare(runtime, claims, APPROVED_AT, EXPIRES)

    def accept():
        return batch.accept(runtime, claims, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)

    if draft_first:
        old = accept()
        batch.authority.revoke_grant(custody, old, reason_digest="a" * 64, revoked_at=NOW)
        assert manager.resume(grant).state == "blocked"
        assert not service.open_execution(custody).active(grant)
    else:
        for _ in range(4):
            manager.resume(grant)
        assert writer.release_receipt is not None
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
        assert manager.resume(grant).state == "dispatched"
        with pytest.raises(ValueError, match="retained Auto claims"):
            accept()
        assert not list(custody.directory.glob("draft-batch-*"))


@pytest.mark.parametrize("other_target", ["main", "release"])
def test_other_grant_cannot_refresh_an_active_workers_checkout(enrolled, other_target):
    custody, _, _, _, value, build = enrolled
    manager = build()
    first = preview(manager)
    first_grant = manager.confirm(first, first.confirmation)
    assert manager.resume(first_grant).state == "session_ready"
    value["binding"]["target_ref"] = "refs/heads/" + other_target
    second = manager.preview(("independent",), operator_id="operator-2", expires_at=EXPIRES)
    second_grant = manager.confirm(second, second.confirmation)
    assert first_grant != second_grant
    manager.preflight = lambda *_: pytest.fail("competing grant reached checkout refresh")
    assert manager.resume(second_grant).state in {"blocked", "target_busy"}
    assert not service.open_execution(custody).active(second_grant)


def test_changing_target_ref_does_not_open_a_second_journal_slot(managed):
    _, authority, _, _, _, run = managed
    approval = authority.approval("a" * 64)
    launch = authority.preflight(approval, "first")
    assert run.store._reserve(ic.Activation.from_launch(approval, "first", launch, managed=True))
    other = replace(approval, grant_id="b" * 64, target=replace(approval.target, target_ref="refs/heads/release"))
    contender = ic.Activation.from_launch(other, "next", authority.preflight(other, "next"), managed=True)
    assert not run.store._reserve(contender, disjoint=frozenset(("first", "next")))


def test_ambiguous_worker_holds_new_work_but_not_sibling_readback(tmp_path):
    runtime = Fixture(tmp_path)
    claims = selection()
    review = batch.prepare(runtime, claims, APPROVED_AT, EXPIRES)
    runtime.grant = grant = batch.accept(runtime, claims, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    graph = review["graph"]
    approval = batch.authority.CustodyAuthority._review(grant, *batch.authority.read_grant(runtime.custody, grant), None)
    for key in ("first", "independent"):
        activation = ic.Activation.from_launch(approval, key, runtime.launch(grant, graph, key), managed=True)
        writer = runtime.worker_writer(graph["workers"][key])
        seed(writer.store, activation, writer, runtime.registrars[key], runtime.provider, "dispatch_claimed")
    runtime.workers["first"].hide_dispatches = True
    report = batch.build(runtime, grant, lambda: NOW)
    assert report["first"]["state"] == "uncertain"
    assert report["independent"]["state"] == "held"
    assert "second" not in runtime.workers
    assert not any(item.calls for item in runtime.registrars.values())


@pytest.mark.parametrize("change", ["writer", "path", "resource", "cycle", "branch", "missing"])
def test_invalid_managed_wave_is_rejected_before_any_start(enrolled, change):
    custody, path, recipe, journal, _, build = enrolled
    original = recipe["slices"]["independent"]
    recipe.update(schema_version=6, workers=selection(), slices={
        key: dict(original, branch="dbsctr/" + key, cycle_id=key) for key in selection()})
    worker = recipe["workers"]["first"]
    if change == "writer":
        worker["agent"] = "build-claude"
    elif change == "path":
        worker["write_set"] = ["src/SECOND/sub"]
    elif change == "resource":
        worker["shared_resources"] = ["independent"]
    elif change == "missing":
        del recipe["workers"]["independent"]
    else:
        field = "cycle_id" if change == "cycle" else "branch"
        recipe["slices"]["first"][field] = recipe["slices"]["second"][field]
    path.write_text(json.dumps(recipe))
    with pytest.raises(ValueError):
        build(registration=Registration(None)).preview(tuple(selection()), operator_id="operator-1", expires_at=EXPIRES)
    assert not journal.exists() and not (custody.directory / "objects").exists()


class WaveWriters:
    def __init__(self, writers: dict[str, HeldWriter]):
        self.writers = writers

    def observe_session(self, activation: ic.Activation):
        return self.writers[activation.slice_id].observe_session(activation)

    def create_session(self, activation: ic.Activation):
        return self.writers[activation.slice_id].create_session(activation)

    def observe_dispatch(self, activation: ic.Activation):
        return self.writers[activation.slice_id].observe_dispatch(activation)

    def dispatch(self, activation: ic.Activation):
        return self.writers[activation.slice_id].dispatch(activation)

    def observe_release(self, activation: ic.Activation):
        return self.writers[activation.slice_id].observe_release(activation)

    def release(self, activation: ic.Activation):
        return self.writers[activation.slice_id].release(activation)


class WaveRegistrations:
    def __init__(self, registrations: dict[str, Registration]):
        self.registrations = registrations

    def register(self, activation: ic.Activation, controller: ic.InitiativeController):
        return self.registrations[activation.slice_id].register(activation, controller)

    def observed(self, activation: ic.Activation):
        return self.registrations[activation.slice_id].observed(activation)

    def require_release(self, activation: ic.Activation):
        return self.registrations[activation.slice_id].require_release(activation)


def test_wave_reports_ownership_when_same_worker_fills_last_slot(managed, monkeypatch):
    path, authority, writer, _, _, run = managed
    grant = "a" * 64
    members = frozenset(("first", "next"))
    approval = replace(authority.approval(grant), slices=(ic.Slice("first"), ic.Slice("next")))
    activation = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    monkeypatch.setattr(authority, "approval", lambda _: approval)
    monkeypatch.setattr(authority, "preflight", lambda *_: pytest.fail("preflight after the wave filled"))
    competitor = ic.ExecutionStore(path, initialize=False)
    qualifications = []

    def capacity():
        if not qualifications:
            # Resume has seen the slice free. Commit the other tick's reservation
            # before Resume reads the active wave to determine if the limit is hit.
            assert competitor.execution(grant, "first") is None
            assert competitor._reserve(activation, disjoint=members, limit=1)
        qualifications.append(1)
        return 1

    reports = run.advance_wave(grant, members, capacity=capacity)
    assert reports == (
        ic.Report("target_busy", "first", reason="execution_slot_owned"),
        ic.Report("target_busy", "next", reason="worker_capacity"),
    )
    assert [row.activation for row in run.store.active(grant)] == [activation]
    assert run.store.execution(grant, "next") is None
    assert not writer.created


def test_fifty_managed_requests_contend_for_one_bounded_wave(managed):
    path, authority, _, provider, _, run = managed
    grant = "a" * 64
    keys = tuple(f"worker-{index:02d}" for index in range(50))
    members = frozenset(keys)
    capacity = 10
    barrier = Barrier(2, timeout=5)
    store = run.store
    writers = {key: HeldWriter(store) for key in keys}
    registrations = {key: Registration(writer) for key, writer in writers.items()}
    for key in keys:
        (authority.worktree / key).mkdir()

    class ContendingAuthority(Authority):
        contended = False

        def approval(self, grant_id: str) -> ic.Approval:
            return replace(super().approval(grant_id), slices=tuple(ic.Slice(key) for key in keys))

        def preflight(self, approval: ic.Approval, slice_id: str) -> ic.Launch | None:
            if slice_id == keys[0] and not self.contended:
                self.contended = True
                # Both controllers saw the same first slot free. Preflight has
                # no effects here, so the two SQLite reservation attempts can race.
                barrier.wait()
            launch = super().preflight(approval, slice_id)
            return replace(launch, launch_digest=l.digest(slice_id)) if launch is not None else None

    def controller() -> ic.InitiativeController:
        return ic.InitiativeController(
            ic.ExecutionStore(path, initialize=False), ContendingAuthority(authority.worktree),
            WaveWriters(writers), provider, registration=WaveRegistrations(registrations),
        )

    def tick(current: ic.InitiativeController) -> tuple[ic.Report, ...]:
        return current.advance_wave(grant, members, capacity=lambda: capacity)

    controllers = (controller(), controller())
    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = [row for result in pool.map(tick, controllers) for row in result]
    assert sorted((row.state, row.reason or "") for row in reports if row.slice_id == keys[0]) == [
        ("session_ready", ""), ("target_busy", "execution_slot_owned"),
    ]
    occupied = {row.activation.slice_id for row in store.active(grant)}
    pending = {row.slice_id for row in reports if row.reason == "worker_capacity"}
    assert len(occupied) == capacity and pending == members - occupied
    assert all(not writers[key].created for key in members - occupied)

    for turn in range(7 * (len(keys) // capacity)):
        active = store.active(grant)
        assert len(active) <= capacity
        for row in active:
            activation = row.activation
            writer = writers[activation.slice_id]
            if row.state == "release_accepted":
                assert writer.release_receipt is not None
                writer.release_receipt = replace(writer.release_receipt, delivered=True)
            elif row.state == "dispatched":
                provider.land(provider.admit(activation))
        reports = tick(controllers[turn % len(controllers)])
        assert all(row.state not in {"uncertain", "blocked"} for row in reports)
        if reports == (ic.Report("complete"),):
            break
    assert not store.active(grant)
    assert all(tick(current) == (ic.Report("complete"),) for current in controllers)

    for key in keys:
        execution = store.execution(grant, key)
        assert execution is not None and execution.state == "delivered" and execution.delivery is not None
        activation = execution.activation
        assert activation.launch.checkout == str(authority.worktree / key)
        writer = writers[key]
        assert writer.created == writer.prompted == registrations[key].calls == writer.release_calls == [activation]
        assert store.result(activation) == ("delivered", execution.delivery.receipt_digest)


@pytest.mark.parametrize("discovery", [None, "d" * 64])
def test_one_reviewed_wave_recovers_all_disjoint_workers_and_waits_for_inclusion(enrolled, monkeypatch, discovery):
    custody, path, recipe, _, value, build = enrolled
    value["manifest"]["slices"][1]["depends_on"] = []
    original = recipe["slices"]["independent"]
    recipe.update(schema_version=6, workers=selection(), slices={
        key: dict(original, branch="dbsctr/" + key, cycle_id=key) for key in selection()})
    path.write_text(json.dumps(recipe))
    writers, registrations = {}, {}

    def reopen():
        manager = build(lambda store: WaveWriters(writers), registration=WaveRegistrations(registrations))
        manager.preflight = lambda r, g, k: ic.Launch(l.digest(k), oid("base"), str(path.parent / k), k, "build")
        Wave(custody.common).configure_auto(manager)
        return manager

    manager = reopen()
    review = manager.preview(tuple(selection()), operator_id="operator-1", expires_at=EXPIRES,
                             wave_limit=2, discovery_approval=discovery)
    assert review.review["workers"] == selection()
    assert review.proposal["wave"]["origin"] == ("discovery-approval" if discovery else "BEGIN")
    with pytest.raises(ValueError):
        manager.confirm(review, review.confirmation)
    lines = [] if discovery else [f"BEGIN {key} {l.digest([key, None])}" for key in selection()]
    monkeypatch.setattr(sys, "stdin", Terminal(*lines, review.confirmation))
    grant = manager.confirm(review)
    store = service.open_execution(custody)
    for key in selection():
        writers[key] = HeldWriter(store)
        registrations[key] = Registration(writers[key])
    for _ in range(4):
        reopen().resume(grant)
    assert {a.activation.slice_id for a in store.active(grant)} == {"first", "independent"}
    for key in ("first", "independent"):
        writer = writers[key]
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    first_receipt = writers["first"].release_receipt
    writers["first"].release_receipt = None
    readback = reopen()
    observed_publications = []

    def forbidden(*_):
        pytest.fail("observation-only wave tried a fresh effect")

    for name in ("live_binding", "preflight", "wave_qualification", "protected_tick", "handoffs", "_reserve_guard"):
        monkeypatch.setattr(readback, name, forbidden)
    readback.reconcile_publication = lambda activation: observed_publications.append(activation.slice_id)
    report = readback.resume(grant, observe_only=True)
    assert (report.state, report.slice_id) == ("uncertain", "first")
    assert {row.activation.slice_id: row.state for row in store.active(grant)} == {
        "first": "release_accepted", "independent": "dispatched"}
    assert observed_publications == ["independent"]
    assert store.execution(grant, "second") is None
    writers["first"].release_receipt = first_receipt
    reopen().resume(grant)
    assert not writers["second"].created
    first, = writers["first"].created
    observed = []

    def publication(a):
        observed.append(a.slice_id)
        if a.slice_id == "independent":
            raise ic.core.Unavailable("initiative_publication_unresolved")

    pending = reopen()
    pending.reconcile_publication = publication
    pending.protected_tick = lambda *_: pytest.fail("protected write during uncertain publication")
    admission = manager.provider.admit(first)
    reopen().resume(grant)
    assert not writers["second"].created
    proof = manager.provider.land(admission)
    delivery_reads = []
    observe_delivery = manager.provider.observe_delivery

    def observe(current, admitted):
        delivery_reads.append(current.activation_id)
        return observe_delivery(current, admitted)

    monkeypatch.setattr(manager.provider, "observe_delivery", observe)
    assert pending.resume(grant).state == "uncertain"
    assert delivery_reads == [first.activation_id]
    assert observed == ["independent"]
    assert not writers["second"].created
    del manager.provider.deliveries[first.activation_id]
    assert reopen().resume(grant).state == "uncertain"
    status = service.read_status(custody, grant, clock=lambda: NOW)
    assert status["delivered_total"] == 0
    assert not writers["second"].created
    # Reading the original merge at a later ledger tip clears the observation hold.
    manager.provider.deliveries[first.activation_id] = replace(proof, receipt_digest="6" * 64)
    delivery_reads.clear()
    assert reopen().resume(grant).state != "uncertain"
    assert delivery_reads == [first.activation_id]
    reopen().resume(grant)
    assert len(writers["second"].created) == 1
    assert len(writers["independent"].created) == 1
    assert service.read_status(custody, grant, clock=lambda: NOW)["delivered_total"] == 1
    completed = store.execution(grant, "first")
    assert completed is not None and completed.delivery is not None
    assert store.result(first) == ("delivered", completed.delivery.receipt_digest)
    assert store.delivered(first.target, "first") == (completed,)
    conflicting = replace(completed.delivery, merge_oid=oid("other"))
    manager.provider.deliveries[first.activation_id] = conflicting
    # A readback caller can discover the contradiction before any tick writes a report.
    with pytest.raises(ic.core.Conflict, match="worker_result_conflict"):
        ic.verify_delivery(store, manager.provider, completed)
    assert store.delivered(first.target, "first") == ()
    status = service.read_status(custody, grant, clock=lambda: NOW)
    assert status["delivered_total"] == 0
    assert next(row for row in status["slices"] if row["slice_id"] == "first")["state"] == "reconciling"
    assert next(row for row in status["slices"] if row["slice_id"] == "second")["dependencies"] == {"first": "blocked"}
    manager.provider.deliveries[first.activation_id] = proof
    before = effects(writers["second"], registrations["second"])
    assert reopen().resume(grant).state == "uncertain"
    assert effects(writers["second"], registrations["second"]) == before
    with pytest.raises(ic.core.Conflict, match="worker_result_conflict"):
        store.result(first)
    with store._connect() as db:
        assert len(store._results(db, first)) == 2
        row = db.execute("SELECT proof FROM worker_delivery_conflict WHERE activation_id=?",
                         (first.activation_id,)).fetchone()
        assert ic._load_proof(ic.Delivery, row["proof"]) == conflicting
