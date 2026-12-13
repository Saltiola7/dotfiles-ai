"""Real journals, synthetic effect ports. No service, GitHub or operator interaction."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from dataclasses import replace
import json
from threading import Barrier

import pytest

from test_draft_worker_batch import APPROVED_AT, NOW, EXPIRES, Fixture, batch, selection, ic, l, oid
from test_initiative_managed_registration import HeldWriter, Registration, managed
from test_initiative_service import managed as enrolled, preview
from integration_coordinator import initiative_service as service


STATES = {
    "session_claimed": "session_ready", "dispatch_claimed": "held",
    "registration_claimed": "registered", "release_claimed": "release_accepted",
    "release_accepted": "dispatched", "dispatched": "admitted", "admitted": "delivered",
}


def seed(store, activation, writer, registration, provider, state):
    """Simulate a crash between a native effect and its receipt."""
    a = activation
    assert store._reserve(a)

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


def test_one_reviewed_wave_recovers_all_disjoint_workers_and_waits_for_inclusion(enrolled):
    custody, path, recipe, _, value, build = enrolled
    value["manifest"]["slices"][1]["depends_on"] = []
    original = recipe["slices"]["independent"]
    recipe.update(schema_version=6, workers=selection(), slices={
        key: dict(original, branch="dbsctr/" + key, cycle_id=key) for key in selection()})
    path.write_text(json.dumps(recipe))
    writers, registrations = {}, {}

    class Workers:
        def observe_session(self, a):
            return writers[a.slice_id].observe_session(a)

        def create_session(self, a):
            return writers[a.slice_id].create_session(a)

        def observe_dispatch(self, a):
            return writers[a.slice_id].observe_dispatch(a)

        def dispatch(self, a):
            return writers[a.slice_id].dispatch(a)

        def observe_release(self, a):
            return writers[a.slice_id].observe_release(a)

        def release(self, a):
            return writers[a.slice_id].release(a)

    class Registrations:
        def __getattr__(self, method):
            return lambda a, *args: getattr(registrations[a.slice_id], method)(a, *args)

    def reopen():
        manager = build(lambda store: Workers(), registration=Registrations())
        manager.preflight = lambda r, g, k: ic.Launch(l.digest(k), oid("base"), str(path.parent / k), k, "build")
        return manager

    manager = reopen()
    review = manager.preview(tuple(selection()), operator_id="operator-1", expires_at=EXPIRES)
    assert review.review["workers"] == selection()
    grant = manager.confirm(review, review.confirmation)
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
    reopen().resume(grant)
    assert not writers["second"].created
    first, = writers["first"].created
    admission = manager.provider.admit(first)
    reopen().resume(grant)
    assert not writers["second"].created
    manager.provider.land(admission)
    for _ in range(2):
        reopen().resume(grant)
    assert len(writers["second"].created) == 1
    assert len(writers["independent"].created) == 1
    assert service.read_status(custody, grant, clock=lambda: NOW)["delivered_total"] == 1
