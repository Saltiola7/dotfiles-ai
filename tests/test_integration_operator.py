"""Qualified local fallback fixtures never use real credentials or native writes."""
from contextlib import nullcontext
from dataclasses import asdict, replace
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import core as c, runtime as r, lifecycle as l, controller as h
from integration_coordinator.client import Status
from integration_coordinator import operator as o
from test_integration_controller import FakeAdapter, config, requested, oid, digest, handle


class Identity:
    def __init__(self) -> None:
        self.user: dict[str, object] = {"id": 5, "type": "User", "login": "human"}
        self.calls: list[str] = []

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        assert method == "GET" and path == "user" and body is None
        self.calls.append(path)
        return self.user

    def archive(self, path: str) -> bytes:
        raise AssertionError("operator identity must not download artifacts")


class Local:
    def __init__(self, adapter: FakeAdapter, identity: Identity) -> None:
        self.adapter = adapter
        self.transport = identity
        self.repository = "example/repo"

    def configuration(self) -> tuple[h.HostedConfig, h.Adapter]:
        return config(), self.adapter

    def status(self, ticket_handle: str, obligation_handle: str) -> Status | None:
        ticket = self.adapter.state.lookup_ticket(ticket_handle)
        return Status(self.adapter.tip, ticket, self.adapter.state.obligation(obligation_handle))


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Local, l.Custody, o.TaskBinding]:
    common = tmp_path / "common"
    common.mkdir()
    store = l.Custody(common)
    adapter = FakeAdapter()
    ticket = requested()
    source_object = store.write("source", {"record_digest": digest(11), "descriptor": asdict(ticket.source)})
    obligation_body: dict[str, object] = {"handle": ticket.obligation_handle, "cycle_id": "root-cycle",
        "record_digest": digest(11), "source_digest": c.identity(ticket.source), "source_custody_digest": source_object,
        "original_task_digest": digest(12), "scope_digest": digest(13), "context": "fixture", "risk": "critical",
        "target_ref": "refs/heads/main", "policy_digest": digest(14)}
    obligation_digest = store.write("obligation", obligation_body)
    grant_digest = store.write("grant", {"obligation_digest": obligation_digest, "record_digest": digest(11),
        "context": "fixture", "risk": "critical", "scope_digest": digest(13), "profile_blob": oid(70),
        "plan_digest": digest(15), "policy_digest": digest(14), "enrollment_digest": digest(16),
        "approval_digest": digest(17), "allowed_operations": ["submit", "repair", "accept_outcome", "operator_resume"],
        "authorized_at": "2026-11-13T00:00:00Z"})
    revision_digest = store.write("revision", {"grant_digest": grant_digest, "obligation_digest": obligation_digest,
        "prior_revision_digest": None, "prior_source_custody_digest": source_object, "qualified_projection_digest": None,
        "child_cycle_id": "root-cycle", "child_record_digest": digest(11), "authorization_digest": None, "adoption_digest": None})
    link = store.write("revision_link", {"revision_digest": revision_digest, "source_custody_digest": source_object,
                                        "ticket_handle": ticket.handle})
    store.link("revision_link", ticket.handle, link)
    cfg = config()
    assert cfg.enrollment is not None
    admission = c.Admission(c.identity(ticket.source), ticket.requester_digest, cfg.enrollment.policy_digest, digest(4))
    state = r.admit_authenticated(adapter.state, ticket, r.Obligation(ticket.obligation_handle, ticket.handle, grant_digest), admission)
    state = r.claim(state, ticket.handle, oid(900), adapter.plan.digest)
    adapter.state = r.bind_projection(state, ticket.handle, 1, adapter.projection(ticket.source, ticket.source.head, oid(900)))
    monkeypatch.setattr(o, "_process_context", lambda: digest(99))
    return Local(adapter, Identity()), store, o.TaskBinding(ticket.obligation_handle, digest(12), digest(18))


def test_local_operator_authenticates_human_and_uses_actual_private_pid_before_same_advance(setup: tuple[Local, l.Custody, o.TaskBinding]) -> None:
    client, store, binding = setup
    result = o.resume(client, store, binding, handle(1), 1)
    assert result.status == "delivered" and client.adapter.merges == 1
    delivered = client.adapter.state.lookup_ticket(handle(1))
    assert delivered.delivery is not None
    invocation = delivered.delivery.invocation
    assert isinstance(invocation, r.OperatorInvocation)
    record = store.read("operator", invocation.custody_digest)
    assert record["pid"] == os.getpid()
    assert record["requester_id"] == 5 and record["invocation_id"] == invocation.invocation_id
    assert record["ticket_handle"] == handle(1) and record["generation"] == 1
    assert "run_id" not in record and "token" not in record and "chat_id" not in record
    assert store.object_path(invocation.custody_digest).stat().st_mode & 0o777 == 0o600
    assert client.transport.calls == ["user"]


@pytest.mark.parametrize("change", ["bot", "foreign_user", "task", "handle", "generation", "revoked"])
def test_unqualified_operator_cannot_mutate_or_forge_a_new_task(setup: tuple[Local, l.Custody, o.TaskBinding], change: str) -> None:
    client, store, binding = setup
    selected, generation = handle(1), 1
    if change == "bot": client.transport.user["type"] = "Bot"
    elif change == "foreign_user": client.transport.user["id"] = 9
    elif change == "task": binding = replace(binding, original_task_digest=digest(90))
    elif change == "handle": selected = handle(2)
    elif change == "generation": generation = 2
    elif change == "revoked":
        grant = client.adapter.state.obligation(binding.obligation_handle).grant_digest
        store.revoke(grant, digest(91), "2026-11-13T01:00:00Z")
    count = len(client.adapter.writes)
    with pytest.raises((c.Invalid, c.Conflict, c.Unavailable, ValueError)):
        o.resume(client, store, binding, selected, generation)
    assert len(client.adapter.writes) == count and client.adapter.merges == client.adapter.refreshes == 0


def test_operator_custody_requires_dead_pid_same_task_and_process_authority(setup: tuple[Local, l.Custody, o.TaskBinding], monkeypatch: pytest.MonkeyPatch) -> None:
    client, store, binding = setup
    client.adapter.pending = True
    assert o.resume(client, store, binding, handle(1), 1).status == "waiting"
    # Each record was created by the real local process, not an invented GHA run.
    records = [store.read("operator", path.stem) for path in (store.directory / "objects").glob("*.json")
               if b'"kind":"operator"' in path.read_bytes()]
    assert len(records) == 1
    body = records[0]
    identity = next(path.stem for path in (store.directory / "objects").glob("*.json")
                    if b'"kind":"operator"' in path.read_bytes())
    invocation = r.OperatorInvocation(5, l.text(body["invocation_id"]), identity, l.hex_value(body["scope_digest"]))
    cfg, _ = client.configuration()
    status = client.status(handle(1), binding.obligation_handle)
    assert status is not None
    proof = o.OperationCustody(client, store, binding, cfg, status)
    monkeypatch.setattr(o, "_pid_dead", lambda pid: False)
    assert proof.quiescent(invocation) is False
    monkeypatch.setattr(o, "_pid_dead", lambda pid: True)
    assert proof.quiescent(invocation) is True
    monkeypatch.setattr(o, "_process_context", lambda: digest(98))
    with pytest.raises(c.Unavailable):
        proof.quiescent(invocation)
    with pytest.raises((c.Unavailable, ValueError)):
        proof.quiescent(replace(invocation, scope_digest=digest(97)))


def test_native_human_membership_does_not_invent_an_operator_grant(setup: tuple[Local, l.Custody, o.TaskBinding]) -> None:
    client, store, binding = setup
    original = client.adapter.state.obligation(binding.obligation_handle)
    grant = store.read("grant", original.grant_digest)
    without = store.write("grant", {**grant, "allowed_operations": ["submit", "repair", "accept_outcome"]})
    client.adapter.state = replace(client.adapter.state,
        obligations=(replace(original, grant_digest=without),))
    with pytest.raises(c.Unavailable):
        o.resume(client, store, binding, handle(1), 1)
    assert client.adapter.writes == [] and client.adapter.merges == 0


@pytest.mark.parametrize("error,dead", [(None, False), (3, True), (1, False), (5, False)])
def test_pid_probe_only_treats_native_esrch_as_dead(monkeypatch: pytest.MonkeyPatch, error: int | None, dead: bool) -> None:
    def probe(pid: int, signal: int) -> None:
        assert pid == 123 and signal == 0
        if error is not None:
            raise OSError(error, "fixture")
    monkeypatch.setattr(o.os, "kill", probe)
    assert o._pid_dead(123) is dead
    with pytest.raises(c.Invalid):
        o._pid_dead(0)


def test_source_bound_adoption_binds_existing_pr_reviewed_state_and_generation(
        setup: tuple[Local, l.Custody, o.TaskBinding]) -> None:
    client, _store, binding = setup
    assert o.resume(client, _store, binding, handle(1), 1).status == "delivered"
    status = client.status(handle(1), binding.obligation_handle)
    assert status is not None and status.ticket.candidate is not None
    adoption = o.source_bound_adoption(status, reviewed_state="ready", generation=4)
    ticket = status.ticket
    assert adoption.pr_number == ticket.source.pr_number
    assert adoption.reviewed_state == "ready" and adoption.generation == 4
    assert adoption.source_digest == c.identity(ticket.source)
    assert adoption.expected_head == ticket.current_head and adoption.observed_base == ticket.base
    assert adoption.policy_digest == ticket.candidate.policy_digest
    queued = r.Ticket(ticket.handle, ticket.obligation_handle, ticket.source, ticket.requester_digest)
    with pytest.raises(c.Conflict, match="refresh_adoption_unqualified_ticket"):
        o.source_bound_adoption(Status(status.ledger_head, queued, status.obligation),
                                reviewed_state="ready", generation=4)
    with pytest.raises(c.Invalid, match="refresh_adoption_state"):
        o.source_bound_adoption(status, reviewed_state="merged", generation=4)


def test_operator_authority_forwards_the_policy_refresh_right(
        setup: tuple[Local, l.Custody, o.TaskBinding]) -> None:
    client, store, binding = setup
    status = client.status(handle(1), binding.obligation_handle)
    assert status is not None
    cfg = config()
    assert cfg.enrollment is not None
    plain = o._invocation(store, binding, cfg.enrollment, 5, status, digest(11), client.adapter.tip, 1)
    assert plain.refresh_right is False
    allowed = o._invocation(store, binding, cfg.enrollment, 5, status, digest(11), client.adapter.tip, 1,
                            refresh_right=True)
    assert allowed.refresh_right is True


def local_enrollment(adapter: FakeAdapter) -> h.HostedConfig:
    """Present the ledger under the `initiative_local` enrollment, as a managed tick reads it."""
    from test_initiative_protected_delivery import local_config
    selected = local_config()
    assert selected.enrollment is not None
    adapter.enrollment = selected.enrollment
    adapter.state = replace(adapter.state, target=replace(adapter.state.target,
                                                          policy_digest=selected.enrollment.policy_digest))
    return selected


def managed_ledger(adapter: FakeAdapter, client: Local, monkeypatch: pytest.MonkeyPatch) -> None:
    """As a managed tick reads it: the ledger under the `initiative_local` enrollment."""
    selected = local_enrollment(adapter)
    monkeypatch.setattr(client, "configuration", lambda: (selected, adapter))


def test_initiative_tick_does_not_short_circuit_durable_delivered_failure(
        setup: tuple[Local, l.Custody, o.TaskBinding], monkeypatch: pytest.MonkeyPatch) -> None:
    from integration_coordinator import github as g
    client, store, binding = setup
    adapter = client.adapter

    def failed(ticket: r.Ticket, delivery: r.Delivery) -> str:
        raise g.FailedChecks(digest(77))

    monkeypatch.setattr(adapter, "observe_push_checks", failed)
    # The coordinator itself records the main push check failure and archives the delivery.
    assert o.resume(client, store, binding, handle(1), 1).status == "failed"
    assert all(row.handle != handle(1) for row in adapter.state.tickets)
    failure, = adapter.state.target.completions
    assert failure.ticket_handle == handle(1) and failure.failure_digest is not None
    managed_ledger(adapter, client, monkeypatch)
    report = o.initiative_tick(client, store, binding, requested(),
                               adapter.state.obligation(binding.obligation_handle), lambda: None)
    assert report.status == "failed" and report.detail == "native_push_checks_failed"
    assert report.handle == handle(1)
    assert adapter.merges == 1 and adapter.state.target.completions == (failure,)


def test_initiative_tick_revisits_its_own_pending_completion(
        setup: tuple[Local, l.Custody, o.TaskBinding], monkeypatch: pytest.MonkeyPatch) -> None:
    client, store, binding = setup
    adapter = client.adapter
    append = adapter.append
    lost = {"first": True}

    def losing_first_response(request: r.AppendRequest) -> str:
        # The push-check digest is recorded; the completion append's response is lost and it
        # never lands, so the delivery waits with a row that carries no receipt.
        action = request.state.action
        if lost["first"] and action is not None and action.kind == "completion":
            lost["first"] = False
            raise c.Ambiguous("lost_completion_response")
        return append(request)

    monkeypatch.setattr(adapter, "append", losing_first_response)
    with pytest.raises(c.Ambiguous):
        o.resume(client, store, binding, handle(1), 1)
    pending, = adapter.state.target.completions
    assert pending.ticket_handle == handle(1) and pending.push_checks_digest == digest(71)
    assert pending.receipt_digest is None and pending.failure_digest is None and adapter.merges == 1
    managed_ledger(adapter, client, monkeypatch)
    monkeypatch.setattr(adapter, "initiative_guard", lambda *args: nullcontext(), raising=False)
    calls: list[str] = []

    def observe(ticket: r.Ticket, delivery: r.Delivery) -> str:
        calls.append("observe")
        return digest(71)

    def record(ticket: r.Ticket, delivery: r.Delivery, checks: str) -> str:
        calls.append("completion")
        return digest(72)

    monkeypatch.setattr(adapter, "observe_push_checks", observe)
    monkeypatch.setattr(adapter, "record_completion", record)
    report = o.initiative_tick(client, store, binding, requested(),
                               adapter.state.obligation(binding.obligation_handle), lambda: None)
    assert report.status == "delivered" and report.handle == handle(1)
    # The recorded push-check digest is reused; only the missing receipt is appended.
    assert calls == ["completion"]
    entry, = adapter.state.target.completions
    assert entry.receipt_digest == digest(72) and entry.push_checks_digest == digest(71)


def test_local_ticks_with_different_invocations_reuse_the_open_turn(
        setup: tuple[Local, l.Custody, o.TaskBinding], monkeypatch: pytest.MonkeyPatch) -> None:
    client, store, binding = setup
    adapter = client.adapter
    append = adapter.append
    lost = {"first": True}

    def losing_first_response(request: r.AppendRequest) -> str:
        # The ledger keeps the confirmed turn and loses the first reservation's response.
        if (lost["first"] and request.state.action is not None
                and request.state.action.kind == "reserve_native"):
            lost["first"] = False
            raise c.Ambiguous("lost_reservation_response")
        return append(request)

    monkeypatch.setattr(adapter, "append", losing_first_response)
    with pytest.raises(c.Ambiguous):
        o.resume(client, store, binding, handle(1), 1)
    turns = adapter.state.turns
    assert len(turns) == 1 and turns[0].state == "refreshing"
    adapter.pending = True
    assert o.resume(client, store, binding, handle(1), 1).status == "waiting"
    written = len(adapter.writes)
    assert o.resume(client, store, binding, handle(1), 1).status == "waiting"
    assert len(adapter.writes) == written
    adapter.pending = False
    assert o.resume(client, store, binding, handle(1), 1).status == "delivered"
    kinds = [write.state.action.kind for write in adapter.writes if write.state.action is not None]
    # One confirmation, one CI announcement, one renewal and the landing closure: nothing per tick.
    assert [kind for kind in kinds if kind.startswith("turn_")] == [
        "turn_confirm", "turn_ci", "turn_renew", "turn_close"]
    # Every tick was its own invocation, as each local authority is.
    records = [store.read("operator", path.stem) for path in (store.directory / "objects").glob("*.json")
               if b'"kind":"operator"' in path.read_bytes()]
    assert len(records) == 4 and len({record["invocation_id"] for record in records}) == 4


class FirstAdmission:
    """The local client of an activation whose ticket is not in the ledger yet."""

    repository = "example/repo"

    def __init__(self, ledger: FakeAdapter, selected: h.HostedConfig) -> None:
        self.adapter, self.selected = ledger, selected
        self.transport = Identity()

    def configuration(self) -> tuple[h.HostedConfig, FakeAdapter]:
        return self.selected, self.adapter

    def status(self, ticket_handle: str, obligation_handle: str) -> Status | None:
        if not any(ticket.handle == ticket_handle for ticket in self.adapter.state.tickets):
            return None
        return Status(self.adapter.tip, self.adapter.state.lookup_ticket(ticket_handle),
                      self.adapter.state.obligation(obligation_handle))


def test_local_admission_of_a_new_ticket_issues_the_ready_effect_then_admits(
        setup: tuple[Local, l.Custody, o.TaskBinding], monkeypatch: pytest.MonkeyPatch) -> None:
    client, store, binding = setup
    ledger = FakeAdapter()
    # The managed route's client holds the private scheduler lock across the ledger append.
    monkeypatch.setattr(ledger, "initiative_guard", lambda *args: nullcontext(), raising=False)
    prepared = client.adapter.state.obligation(handle(101)).grant_digest
    effects: list[str] = []
    report = o.initiative_tick(FirstAdmission(ledger, local_enrollment(ledger)), store, binding,
                               replace(requested(), guarded_refresh=False),
                               r.Obligation(handle(101), handle(1), prepared), lambda: effects.append("ready"))
    assert (report.status, report.handle, report.detail) == ("accepted", handle(1), None), report
    assert effects == ["ready"]
    assert [write.state.action.kind for write in ledger.writes if write.state.action is not None] == ["admit"]
    assert ledger.state.ticket(handle(1)).state is r.State.QUEUED
