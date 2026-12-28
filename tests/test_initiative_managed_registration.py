"""Synthetic transport and crash tests for the managed Build handoff."""

from contextlib import contextmanager
from dataclasses import replace
import runpy
from types import SimpleNamespace

import pytest

from test_dbsctrctl import CORE_SCRIPT
from test_integration_initiative_controller import Authority, Provider, Writer, core, digest, ic
from test_integration_initiative_opencode import APPROVAL, LAUNCH, ScriptedTransport, native, parked, released
from integration_coordinator import initiative_service


class HeldWriter(Writer):
    def __init__(self, store):
        super().__init__(store)
        self.release_calls = []
        self.release_receipt = None
        self.release_locked = False
        self.premature = False
        self.lose_release = False

    def observe_dispatch(self, activation):
        if self.premature:
            raise core.Conflict("fixture_unexpected_early_execution")
        return super().observe_dispatch(activation)

    def observe_release(self, activation):
        return self.release_receipt

    def release(self, activation):
        assert self.release_locked
        assert self.store.history(activation.activation_id)[-1].state == "release_claimed"
        assert not self.release_calls
        self.release_calls.append(activation)
        self.release_receipt = ic.NativeRelease(activation.session_id, activation.message_id,
                                                activation.activation_id, False)
        if self.lose_release:
            raise core.Ambiguous("fixture_lost_release_reply")
        return self.release_receipt


class Registration:
    def __init__(self, writer):
        self.writer = writer
        self.calls = []
        self.receipt = None
        self.lost = False
        self.revoked = False

    def register(self, activation, controller):
        assert controller.authorize_begin(activation.grant_id, activation.activation_id,
            activation.session_id, activation.launch.launch_digest) == activation
        assert not self.calls
        self.calls.append(activation)
        self.receipt = ic.RegistrationReceipt(activation.activation_id, activation.launch.cycle_id,
                                             activation.launch.launch_digest, digest(22))
        if self.lost:
            raise core.Ambiguous("fixture_lost_registration_reply")

    def observed(self, activation):
        return self.receipt

    @contextmanager
    def require_release(self, activation):
        if self.revoked:
            raise core.Unavailable("fixture_grant_revoked")
        self.writer.release_locked = True
        try:
            yield self.receipt
        finally:
            self.writer.release_locked = False


@pytest.fixture
def managed(tmp_path):
    private = tmp_path / "state"
    private.mkdir(mode=0o700)
    database = private / "controller.sqlite"
    store = ic.ExecutionStore(database)
    authority, writer, provider = Authority(tmp_path), HeldWriter(store), Provider()
    registration = Registration(writer)
    controller = ic.InitiativeController(store, authority, writer, provider, registration=registration)
    return database, authority, writer, provider, registration, controller


def test_uncontested_guard_reads_legacy_journal_without_creating_results(managed):
    path, _, _, _, _, run = managed
    before = path.read_bytes(), path.stat().st_mtime_ns
    run.store.require_uncontested()
    with run.store._connect() as database:
        assert database.execute("SELECT 1 FROM sqlite_schema WHERE name='worker_result'").fetchone() is None
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before


def test_observe_only_refuses_an_incomplete_refresh_claim_without_upgrading(managed):
    path, authority, writer, _, _, run = managed
    grant = "a" * 64
    approval = authority.approval(grant)
    activation = ic.Activation.from_launch(approval, "first", authority.preflight(approval, "first"), managed=True)
    assert run.store._reserve(activation)
    with run.store._connect(write=True) as db:
        db.execute("CREATE TABLE worker_refresh (activation_id TEXT PRIMARY KEY, before_oid TEXT, target_oid TEXT)")
        db.execute("INSERT INTO worker_refresh VALUES (?, ?, ?)",
                   (activation.activation_id, "e" * 40, activation.launch.base_head))
    journal = path.read_bytes()

    report, = run.advance_wave(grant, observe_only=True)
    assert (report.state, report.reason, report.activation_id) == (
        "uncertain", "worker_refresh_unresolved", activation.activation_id)
    assert run.store.execution(grant, "first").state == "reserved"
    assert path.read_bytes() == journal
    assert not writer.created


@pytest.mark.parametrize("damage", ["truncated", "partial_truncation", "invalid", "missing_activation", "missing_event"])
def test_uncontested_guard_refuses_in_place_journal_damage(managed, damage):
    path, _, _, _, _, run = managed
    original = path.stat()
    if damage in {"truncated", "invalid"}:
        path.write_bytes(b"" if damage == "truncated" else b"not a SQLite journal")
    elif damage == "partial_truncation":
        with run.store._connect() as database:
            page_size = database.execute("PRAGMA page_size").fetchone()[0]
            event_page = database.execute("SELECT rootpage FROM sqlite_schema WHERE name='event'").fetchone()[0]
        with path.open("r+b") as stream:
            stream.truncate((event_page - 1) * page_size)
    else:
        with run.store._connect(write=True) as database:
            database.execute("DROP TABLE activation" if damage == "missing_activation" else "DROP TABLE event")
    damaged = path.stat()
    assert (damaged.st_ino, damaged.st_mode) == (original.st_ino, original.st_mode)
    before = path.read_bytes()
    with pytest.raises(core.Unavailable, match="^initiative_execution_journal_unavailable$"):
        run.store.require_uncontested()
    assert (path.read_bytes(), path.stat().st_mtime_ns) == (before, damaged.st_mtime_ns)


def test_local_forgejo_guard_rejects_damage_beyond_the_first_event_leaf(tmp_path):
    runtime = runpy.run_path(str(CORE_SCRIPT))["ManagedInitiativeRuntime"]
    custody = initiative_service.l.Custody(tmp_path)
    adapter = SimpleNamespace(custody=custody)
    runtime._check_local_forgejo_conflicts(adapter)
    assert not custody.directory.exists()
    custody.directory.mkdir(mode=0o700, parents=True)
    store = initiative_service.open_execution(custody, create=True)
    activation = ic.Activation.from_launch(APPROVAL, APPROVAL.slices[0].slice_id, LAUNCH, managed=True)
    assert store._reserve(activation)
    with store._connect(write=True) as database:
        database.executemany("INSERT INTO event (activation_id, state, reason) VALUES (?, 'reserved', ?)",
                             [(activation.activation_id, "x" * 512)] * 256)
        page_size = database.execute("PRAGMA page_size").fetchone()[0]
        root = database.execute("SELECT rootpage FROM sqlite_schema WHERE name='event'").fetchone()[0]

    before = store.path.stat()
    runtime._check_local_forgejo_conflicts(adapter)
    assert store.path.stat().st_mtime_ns == before.st_mtime_ns
    # Follow SQLite table-interior rightmost-child pointers to a later leaf.
    # This uses the file format directly and does not require the dbstat module.
    with store.path.open("r+b") as stream:
        page = root
        while True:
            offset = (page - 1) * page_size
            stream.seek(offset)
            header = stream.read(12)
            if header[0] == 0x0D:
                break
            assert header[0] == 0x05
            page = int.from_bytes(header[8:12], "big")
        assert page != root
        stream.seek(offset)
        stream.write(b"\x00")

    damaged = store.path.stat()
    assert (damaged.st_ino, damaged.st_mode, damaged.st_size) == (before.st_ino, before.st_mode, before.st_size)
    store.require_uncontested()  # The ordinary first-row probes can still succeed.
    with pytest.raises(core.Unavailable, match="^initiative_execution_journal_unavailable$"):
        runtime._check_local_forgejo_conflicts(adapter)
    assert store.path.stat().st_mtime_ns == damaged.st_mtime_ns


def test_hold_before_begin_and_release_only_after_exact_persisted_registration(managed):
    _, authority, writer, provider, registration, run = managed
    grant = digest(1)
    assert run.advance(grant).state == "session_ready"
    active, = writer.created
    assert run.advance(grant).state == "held"
    with pytest.raises(core.Conflict):
        run.authorize_begin(grant, active.activation_id, active.session_id, active.launch.launch_digest)
    assert writer.release_calls == registration.calls == []
    assert run.advance(grant).state == "registered"
    assert run.store.history(active.activation_id)[-1].receipt_digest == digest(22)
    authority.drift.add("first")  # The clean-launch preflight no longer applies.
    assert run.advance(grant).state == "release_accepted"
    assert not writer.release_locked
    assert run.advance(grant).state == "release_accepted"
    writer.release_receipt = ic.NativeRelease(active.session_id, active.message_id, active.activation_id, True)
    assert run.advance(grant).state == "dispatched"
    assert registration.calls == writer.release_calls == [active]
    provider.admit(active)
    assert run.advance(grant).state == "admitted"


def test_restart_only_observes_claimed_registration_and_release(managed):
    database, authority, writer, provider, registration, run = managed
    grant = digest(1)
    run.advance(grant)
    assert run.advance(grant).state == "held"
    registration.lost = True
    assert run.advance(grant).state == "uncertain"
    restarted = ic.InitiativeController(ic.ExecutionStore(database), authority, writer, provider,
                                       registration=registration)
    assert restarted.advance(grant).state == "registered"
    writer.lose_release = True
    assert restarted.advance(grant).state == "uncertain"
    receipt = writer.release_receipt
    writer.release_receipt = None
    assert restarted.advance(grant).state == "uncertain"
    writer.release_receipt = receipt
    assert restarted.advance(grant).state == "release_accepted"
    assert len(registration.calls) == len(writer.release_calls) == 1


def test_managed_and_legacy_compositions_cannot_swap_a_persisted_claim(managed):
    database, authority, writer, provider, registration, run = managed
    grant = digest(1)
    assert run.advance(grant).state == "session_ready"
    resumed_without_registrar = ic.InitiativeController(ic.ExecutionStore(database), authority, writer, provider)
    result = resumed_without_registrar.advance(grant)
    assert (result.state, result.reason) == ("uncertain", "initiative_execution_mode_changed")
    assert not writer.prompted and not registration.calls


def test_mismatched_registration_receipt_cannot_release_native_execution(managed):
    _, _, writer, _, registration, run = managed
    grant = digest(1)
    run.advance(grant)
    run.advance(grant)
    assert run.advance(grant).state == "registered"
    registration.receipt = replace(registration.receipt, receipt_digest=digest(88))
    assert run.advance(grant).state == "uncertain"
    assert not writer.release_calls


@pytest.mark.parametrize("revoke", (False, True))
def test_premature_execution_or_revocation_prevents_next_managed_mutation(managed, revoke):
    _, _, writer, _, registration, run = managed
    grant = digest(1)
    run.advance(grant)
    assert run.advance(grant).state == "held"
    if revoke:
        assert run.advance(grant).state == "registered"
        registration.revoked = True
    else:
        writer.premature = True
    assert run.advance(grant).state == "uncertain"
    assert writer.release_calls == []
    assert len(registration.calls) == int(revoke)


@pytest.mark.parametrize("boundary", ["reserve", "launch", "refresh"])
def test_wave_holds_new_effects_when_prior_grant_delivery_is_contradicted(managed, monkeypatch, boundary):
    database, authority, old_writer, provider, _, old = managed
    prior_grant, grant = digest(1), digest(2)
    for state in ("session_ready", "held", "registered", "release_accepted"):
        assert old.advance(prior_grant).state == state
    prior, = old_writer.created
    old_writer.release_receipt = ic.NativeRelease(prior.session_id, prior.message_id, prior.activation_id, True)
    assert old.advance(prior_grant).state == "dispatched"
    admission = provider.admit(prior)
    delivery = provider.land(admission)
    assert old.advance(prior_grant).state == "admitted"
    assert old.advance(prior_grant).state == "delivered"
    prior_execution, = old.store.delivered(prior.target, prior.slice_id)
    assert old.verify_delivery(prior_execution)
    assert old.store.result(prior) == ("delivered", delivery.receipt_digest)
    assert not old.store.worker_busy()

    approve = authority.approval
    approval = replace(approve(grant), slices=(ic.Slice("separate"), ic.Slice("independent")))
    monkeypatch.setattr(authority, "approval", lambda identity: approval if identity == grant else approve(identity))
    preflight = authority.preflight
    requested: dict[str, ic.Activation] = {}
    for item in approval.slices:
        launch = preflight(approval, item.slice_id)
        assert launch is not None
        requested[item.slice_id] = ic.Activation.from_launch(approval, item.slice_id, launch, managed=True)
    members = frozenset(requested)
    existing = requested["separate"]
    store = ic.ExecutionStore(database, initialize=False)
    writer = HeldWriter(store)
    registration = Registration(writer)
    wave = ic.InitiativeController(store, authority, writer, provider, registration=registration)
    if boundary != "reserve":
        assert store._reserve(existing, disjoint=members, limit=2)

    refreshed: list[ic.Activation] = []
    if boundary == "refresh":
        def refresh(approved: ic.Approval, slice_id: str) -> ic.Launch | None:
            if slice_id == existing.slice_id and not refreshed:
                store.claim_refresh(existing, ic.WorkerRefresh(
                    before_oid="e" * 40, target_oid=existing.launch.base_head,
                    checkout_digest="b" * 64, branch="test/separate",
                ))
                refreshed.append(existing)
            return preflight(approved, slice_id)

        monkeypatch.setattr(authority, "preflight", refresh)
    before = {item: store.history(item.activation_id) for item in requested.values()}
    occupied = store.active(grant)

    def failed(activation: ic.Activation, current_admission: ic.Admission) -> ic.Delivery | None:
        assert (activation, current_admission) == (prior, admission)
        raise core.Unavailable("integration_push_checks_failed")

    connect = store._connect
    contradicted = False

    def before_write(*, write: bool = False, timeout: float = 5):
        nonlocal contradicted
        if write and not contradicted:
            # The other connection commits immediately before this tick's
            # first writer transaction: reservation, launch claim or refresh.
            assert not old.store.worker_busy(except_grant=grant)
            monkeypatch.setattr(provider, "observe_delivery", failed)
            with pytest.raises(core.Conflict, match="^worker_result_conflict$"):
                old.verify_delivery(prior_execution)
            contradicted = True
        return connect(write=write, timeout=timeout)

    monkeypatch.setattr(store, "_connect", before_write)
    reports = wave.advance_wave(grant, members, capacity=lambda: 2)
    assert contradicted
    assert old.store.delivered(prior.target, prior.slice_id) == ()
    with pytest.raises(core.Conflict, match="^worker_result_conflict$"):
        old.store.result(prior)
    assert (writer.created, writer.prompted, registration.calls, writer.release_calls, refreshed) == (
        [], [], [], [], [],
    ), reports
    assert store.active(grant) == occupied, reports
    assert {item: store.history(item.activation_id) for item in requested.values()} == before, reports


def _native_case():
    activation = ic.Activation.from_launch(APPROVAL, "fixture", LAUNCH, managed=True)
    sid, mid, aid = activation.session_id, activation.message_id, activation.activation_id
    session = native.Response(200, {"data": {"id": sid, "agent": LAUNCH.agent,
                                            "location": {"directory": LAUNCH.checkout}}})
    prompt = {"id": mid, "sessionID": sid, "type": "user", "delivery": "queue", "payload": {
        "text": f"Continue the approved DBSCTR Initiative activation {aid}. "
                "Resolve its exact launch and scope from the private coordinator.",
        "metadata": {"dbsctrInitiativeActivation": aid},
    }}
    return activation, f"/api/session/{sid}", session, prompt


def test_managed_opencode_queues_without_resume_and_refuses_delivery_before_registration():
    activation, path, session, prompt = _native_case()
    # The prompt left the inbox before registration, so it is no longer parked.
    transport = ScriptedTransport(("GET", path, session), ("POST", path + "/prompt", native.Response(200, {"data": prompt})),
                                  ("GET", path, session), ("GET", path + "/inbox", native.Response(200, {"data": []})))
    writer = native.OpenCodeWriter(transport.witness, transport, managed=True)
    with pytest.raises(core.Ambiguous):
        writer.dispatch(activation)
    assert transport.calls[1][-1]["resume"] is False
    assert [method for method, _, _ in transport.calls].count("POST") == 1


def test_managed_writer_reconciles_native_release_and_delivery_read_only():
    activation, *_ = _native_case()
    transport = ScriptedTransport(*released(activation, started=True))
    writer = native.OpenCodeWriter(transport.witness, transport, managed=True)
    assert writer.observe_release(activation) == ic.NativeRelease(
        activation.session_id, activation.message_id, activation.activation_id, True)
    assert all(method == "GET" for method, _, _ in transport.calls)


def test_managed_writer_uses_exact_native_queue_transition_once():
    activation, path, session, prompt = _native_case()
    inbox_path = path + "/inbox"
    release_path = inbox_path + "/" + activation.message_id
    transport = ScriptedTransport(
        ("GET", path, session),
        ("GET", inbox_path, native.Response(200, {"data": [prompt]})),
        ("GET", "/api/session/active", native.Response(200, {"data": {}})),
        ("PATCH", release_path, native.Response(204, None)),
        *released(activation, started=True),
    )
    writer = native.OpenCodeWriter(transport.witness, transport, managed=True)
    assert writer.release(activation) == ic.NativeRelease(
        activation.session_id, activation.message_id, activation.activation_id, True)
    assert [call for call in transport.calls if call[0] != "GET"] == [
        ("PATCH", release_path, {"delivery": "steer"}),
    ]


@pytest.mark.parametrize("wrong_id", [None, "msg_replacement"])
def test_restore_park_before_registration_without_another_post(managed, wrong_id):
    _, _, writer, _, registration, run = managed
    grant = digest(1)
    run.advance(grant)
    writer.lost_dispatch = True
    assert run.advance(grant).state == "uncertain"
    activation, = writer.prompted
    from test_integration_initiative_opencode import item_for
    wrong = item_for(activation, id=wrong_id)
    if wrong_id is None:
        del wrong["id"]
    steps = parked(activation, [wrong])[:2] + parked(activation)
    for _, path, response in steps:
        if path.endswith(activation.session_id):
            response.value["data"].update(agent=activation.launch.agent,
                                          location={"directory": activation.launch.checkout})
    transport = ScriptedTransport(*steps)
    transport.witness = replace(transport.witness, writer_digest=activation.writer_digest)
    real = native.OpenCodeWriter(transport.witness, transport, managed=True)
    writer.observe_dispatch = real.observe_dispatch
    assert run.advance(grant).state == "uncertain"
    assert not registration.calls
    assert run.advance(grant).state == "held"
    assert writer.prompted == [activation]
