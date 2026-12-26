"""Runtime-v2 state contracts; synthetic facts never establish native authority."""
from dataclasses import asdict, replace
import base64
import json
from pathlib import Path
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import core as c
from integration_coordinator import runtime as r


def oid(n: int) -> str:
    return f"{n:040x}"


def digest(n: int) -> str:
    return f"{n:064x}"


def handle(n: int) -> str:
    return f"{n:032x}"


def source(n: int = 1) -> r.SourceSeries:
    entries = (r.SourceEntry(oid(n * 10 + 1), "phase", ("domain", "behavior")),
               r.SourceEntry(oid(n * 10 + 2), "discovery_import"),
               r.SourceEntry(oid(n * 10 + 3), "wrapper"),
               r.SourceEntry(oid(n * 10 + 4), "phase", ("test_driven_implementation",)))
    return r.SourceSeries("example/repo", n, oid(900), entries[-1].oid, entries, digest(n))


def requested(n: int = 1, obligation: str | None = None, predecessor: str | None = None) -> r.Ticket:
    return r.Ticket(handle(n), obligation or handle(n + 100), source(n), digest(3), predecessor, guarded_refresh=True)


def empty() -> r.RuntimeSnapshot:
    return r.RuntimeSnapshot(r.Target("example/repo", "main", oid(999), digest(2)), (), ())


def admission(ticket: r.Ticket) -> c.Admission:
    return c.Admission(c.identity(ticket.source), ticket.requester_digest, digest(2), digest(4))


def queued(count: int = 1) -> r.RuntimeSnapshot:
    state = empty()
    for n in range(1, count + 1):
        ticket = requested(n)
        obligation = r.Obligation(ticket.obligation_handle, ticket.handle, digest(6))
        state = r.admit_authenticated(state, ticket, obligation, admission(ticket))
    return state


def projection(ticket: r.Ticket, n: int = 0) -> r.Projection:
    pairs = tuple(c.CommitPair(entry.oid, entry.oid if n == 0 else oid(n + i))
                  for i, entry in enumerate(ticket.source.entries))
    return r.Projection(c.identity(ticket.source), oid(900), pairs[-1].landed, pairs, digest(5))


def preparing(count: int = 1) -> r.RuntimeSnapshot:
    return r.claim(queued(count), handle(1), oid(900), digest(7))


def qualified(count: int = 1) -> r.RuntimeSnapshot:
    state = preparing(count)
    state = r.bind_projection(state, handle(1), state.target.generation, projection(state.ticket(handle(1))))
    ticket = state.ticket(handle(1))
    assert ticket.projection is not None
    candidate = r.Candidate(ticket.generation, c.identity(ticket.source), c.identity(ticket.projection),
                            ticket.projection.head, oid(900), oid(901),
                            (oid(900), ticket.projection.head), oid(902), digest(7), digest(2))
    return r.bind_candidate(state, handle(1), state.target.generation, candidate)


def invocation(n: int = 1) -> r.Invocation:
    return r.Invocation(1000 + n, n, handle(600 + n), digest(88))


def qualification(state: r.RuntimeSnapshot) -> c.Qualification:
    candidate = state.ticket(handle(1)).candidate
    assert candidate is not None
    evidence = c.Evidence("check", 7, 8, 1, candidate.tested_oid, digest(8))
    return c.Qualification(c.identity(candidate), candidate.plan_digest,
                           candidate.policy_digest, digest(9), (evidence,))


def test_interleaved_source_keeps_original_phase_order_and_closed_encoding() -> None:
    value = source()
    assert value.entries[0].gates == ("domain", "behavior")
    assert value.entries[1].gates == ()
    assert [entry.kind for entry in value.entries] == ["phase", "discovery_import", "wrapper", "phase"]
    assert r.decode("source", r.encode(value)) == value
    body = asdict(value)
    body["extra"] = "untrusted"
    with pytest.raises(c.Invalid):
        r.decode("source", json.dumps(body).encode())
    for entries in ((value.entries[0], value.entries[0]), ()):
        with pytest.raises(c.Invalid):
            replace(value, entries=entries)


def test_atomic_authenticated_admission_is_fifo_idempotent_and_not_caller_identity() -> None:
    state = queued(12)
    assert state.target.queue == tuple(handle(n) for n in range(1, 13))
    assert all(ticket.state == r.State.QUEUED for ticket in state.tickets)
    first = requested()
    assert r.admit_authenticated(state, first, r.Obligation(first.obligation_handle, first.handle, digest(6)), admission(first)) == state
    with pytest.raises(c.Conflict):
        r.admit_authenticated(empty(), first, r.Obligation(first.obligation_handle, first.handle, digest(6)),
                              replace(admission(first), requester_digest=digest(99)))
    assert empty().target.queue == ()


def test_claim_owns_one_slot_before_refresh_and_candidate_binding_requires_projection() -> None:
    state = preparing(2)
    assert state.ticket(handle(1)).state == r.State.PREPARING
    with pytest.raises(c.Conflict):
        r.claim(state, handle(2), oid(900), digest(7))
    with pytest.raises(c.Conflict):
        r.bind_projection(state, handle(1), 1, projection(state.ticket(handle(1)), 100))


def test_refresh_reservation_retains_original_objects_and_fences_unknown_worker() -> None:
    before = with_turn(preparing(2))
    reserved = r.reserve_native(before, handle(1), 1, "refresh", handle(501), invocation(), retention_digest=digest(30))
    append = r.build_append(before, reserved, oid(1000), "integration-control", handle(701))
    assert append.parents == (oid(1000), source().head)
    assert append.deletions == ()
    with pytest.raises(c.Unavailable):
        append.graphql()
    unknown = r.mark_uncertain(reserved, handle(1), 1, handle(501))
    for action in (lambda: r.record_failure(unknown, handle(1), 1, digest(90)),
                   lambda: r.claim(unknown, handle(2), oid(900), digest(7)),
                   lambda: r.reserve_native(unknown, handle(1), 1, "refresh", handle(502), invocation(2), retention_digest=digest(30))):
        with pytest.raises(c.Conflict):
            action()
    reservation = reserved.ticket(handle(1)).reservation
    assert reservation is not None
    proof = r.RefreshResult(handle(501), invocation(2), reservation.subject_digest,
                            projection(reserved.ticket(handle(1)), 100), digest(91))
    with pytest.raises(c.Conflict):
        r.record_projection(unknown, handle(1), 1, proof)
    fixed = r.record_projection(unknown, handle(1), 1, replace(proof, invocation=invocation()))
    assert fixed.target.active == handle(1)
    assert fixed.target.generation == 2
    assert fixed.ticket(handle(1)).source == source()
    refreshed = fixed.ticket(handle(1)).projection
    assert refreshed is not None and refreshed.head == oid(103)
    assert fixed.ticket(handle(1)).reservation is None
    with pytest.raises(c.Conflict):
        r.record_failure(fixed, handle(1), 1, digest(90))


def test_no_effect_requires_exact_native_invocation_and_preserves_slot() -> None:
    reserved = r.reserve_native(with_turn(preparing()), handle(1), 1, "refresh", handle(501), invocation(), retention_digest=digest(30))
    reservation = reserved.ticket(handle(1)).reservation
    assert reservation is not None
    proof = r.NoEffect(handle(501), invocation(), reservation.subject_digest, digest(92))
    with pytest.raises(c.Conflict):
        r.resolve_no_effect(reserved, handle(1), 1, replace(proof, invocation=invocation(2)))
    result = r.resolve_no_effect(reserved, handle(1), 1, proof)
    assert result.target.active == handle(1)
    assert result.ticket(handle(1)).reservation is None
    with pytest.raises(c.Conflict):
        r.reserve_native(result, handle(1), 1, "refresh", handle(501), invocation(), retention_digest=digest(30))


def test_delivery_requires_fresh_qualification_and_maps_every_original_entry() -> None:
    before = with_turn(qualified(2))
    with pytest.raises(c.Conflict):
        r.reserve_native(before, handle(1), 1, "merge", handle(501), invocation(),
                         qualification=replace(qualification(before), policy_digest=digest(99)))
    state = r.reserve_native(before, handle(1), 1, "merge", handle(501), invocation(), qualification=qualification(before))
    ticket = state.ticket(handle(1))
    assert ticket.candidate is not None and ticket.projection is not None
    mapping = tuple(c.CommitPair(pair.landed, oid(100 + n)) for n, pair in enumerate(ticket.projection.mapping))
    proof = r.Delivery(handle(501), invocation(), c.identity(ticket.candidate), c.identity(ticket.projection),
                       1, oid(103), mapping, digest(93))
    with pytest.raises((c.Invalid, c.Conflict)):
        r.record_delivery(state, handle(1), 1, replace(proof, mapping=mapping[1:]))
    result = r.record_delivery(state, handle(1), 1, proof)
    assert result.target.active is None
    assert result.target.queue == (handle(2),)
    assert result.ticket(handle(1)).state == r.State.DELIVERED
    assert r.original_to_landed(result.ticket(handle(1))) == tuple(
        c.CommitPair(entry.oid, oid(100 + n)) for n, entry in enumerate(source().entries))


def test_two_repairs_archive_unique_predecessors_and_keep_one_obligation() -> None:
    state = r.record_failure(qualified(2), handle(1), 1, digest(99))
    state = replace(state, obligations=tuple(replace(row, repair_ceiling=2) for row in state.obligations))
    obligation_handle = requested().obligation_handle
    for revision in (3, 4):
        old = state.obligation(obligation_handle).current_ticket
        state = r.reserve_repair(state, obligation_handle, old, digest(700 + revision))
        replacement = requested(revision, obligation_handle, old)
        # A repair stays on its original PR, with a new immutable source revision.
        replacement = replace(replacement, source=replace(replacement.source, pr_number=1))
        state = r.supersede(state, obligation_handle, old, replacement, admission(replacement), digest(700 + revision))
        assert r.supersede(state, obligation_handle, old, replacement, admission(replacement), digest(700 + revision)) == state
        with pytest.raises(c.Conflict):
            r.supersede(state, obligation_handle, old, replace(replacement, handle=handle(50 + revision)), admission(replacement), digest(700 + revision))
        state = r.archive(state, old)
        assert state.obligation(obligation_handle).repair_count == revision - 2
        assert state.obligation(obligation_handle).current_ticket == handle(revision)
        assert state.lookup_ticket(old).state == r.State.SUPERSEDED
        assert state.target.queue[-1] == handle(revision)
        if revision == 3:
            # Let unrelated FIFO work finish, then observe a second real repair failure.
            state = r.reject_queued(state, handle(2), digest(94))
            state = r.claim(state, handle(3), oid(900), digest(7))
            state = r.record_failure(state, handle(3), state.target.generation, digest(95))
    assert state.obligation(obligation_handle).revision_count == 3
    assert len(state.archives) == 2


def test_archive_is_atomic_and_releases_working_capacity_without_owner_ack() -> None:
    state = r.reject_queued(queued(), handle(1), digest(90))
    archived = r.archive(state, handle(1))
    assert archived.target.retained_count == 0
    assert archived.tickets == ()
    assert archived.lookup_ticket(handle(1)).state == r.State.REJECTED
    assert r.archive(archived, handle(1)) == archived
    request = r.build_append(state, archived, oid(1000), "integration-control", handle(701))
    assert request.deletions == (f"integration/v2/tickets/{handle(1)}.json",)
    paths = {path for path, _ in request.additions}
    assert f"integration/v2/archive/tickets/{handle(1)}.json" in paths
    assert f"integration/v2/obligations/{requested().obligation_handle}.json" in paths
    assert r.admit_authenticated(archived, requested(), r.Obligation(requested().obligation_handle, handle(1), digest(6)), admission(requested())) == archived
    with pytest.raises(c.Conflict):
        r.archive(queued(), handle(1))


def test_append_replays_whole_transition_and_cannot_hide_writes_or_reset_authority() -> None:
    before = empty()
    after = queued()
    request = r.build_append(before, after, oid(1000), "integration-control", handle(701))
    assert len(request.additions) == 3
    assert request.parents == (oid(1000),)
    assert request.graphql()["expectedHeadOid"] == oid(1000)
    for path, encoded in request.additions:
        body = json.loads(base64.b64decode(encoded))
        assert isinstance(body, dict) and path.startswith("integration/v2/")
    with pytest.raises(c.Conflict):
        r.build_append(before, replace(after, target=replace(after.target, next_sequence=99)), oid(1000), "integration-control", handle(702))
    with pytest.raises(c.Conflict):
        r.build_append(before, replace(after, target=replace(after.target, root_oid=oid(99))), oid(1000), "integration-control", handle(702))


def test_v1_wire_is_unchanged_and_cannot_gain_v2_live_authority() -> None:
    legacy = c.SourceSeries("example/repo", 1, oid(2), (oid(1), oid(2)), (), digest(1))
    encoded = c.encode(legacy)
    assert c.decode("source", encoded) == legacy
    assert json.loads(encoded)["schema_version"] == 1
    with pytest.raises(c.Invalid):
        r.decode("source", encoded)


def test_every_gate_commit_attribution_survives_imports_without_invented_gates() -> None:
    record = source()
    assert r.decode("source", r.encode(record)) == record
    with pytest.raises(c.Invalid):
        r.SourceEntry(oid(20), "phase", ())
    with pytest.raises(c.Invalid):
        r.SourceEntry(oid(20), "wrapper", ("domain",))
    with pytest.raises(c.Invalid):
        r.SourceEntry(oid(20), "phase", ("caller_says_green",))
    with pytest.raises(c.Invalid):
        r.SourceEntry(oid(20), "phase", ("domain", "domain"))


def test_merge_append_preserves_original_and_distinct_refreshed_objects() -> None:
    state = with_turn(preparing())
    state = r.reserve_native(state, handle(1), 1, "refresh", handle(501), invocation(), retention_digest=digest(30))
    reserved = state.ticket(handle(1)).reservation
    assert reserved is not None
    state = r.record_projection(state, handle(1), 1, r.RefreshResult(handle(501), invocation(), reserved.subject_digest,
                                projection(state.ticket(handle(1)), 100), digest(31)))
    state = with_turn(state, handle(1))
    ticket = state.ticket(handle(1))
    assert ticket.projection is not None
    value = r.Candidate(2, c.identity(ticket.source), c.identity(ticket.projection), ticket.current_head,
                        oid(900), oid(901), (oid(900), ticket.current_head), oid(902), digest(7), digest(2))
    state = r.bind_candidate(state, handle(1), 2, value)
    after = r.reserve_native(state, handle(1), 2, "merge", handle(502), invocation(2), qualification=qualification(state))
    request = r.build_append(state, after, oid(1000), "integration-control", handle(703))
    assert request.parents == (oid(1000), source().head, oid(103))
    # A native adapter must additionally prove neither source parent contains the ledger root.
    with pytest.raises(c.Unavailable):
        request.graphql()


def test_closed_codec_roundtrips_native_reservations_checks_and_archival() -> None:
    state = r.reserve_native(with_turn(qualified()), handle(1), 1, "merge", handle(501), invocation(), qualification=qualification(qualified()))
    unknown = r.mark_uncertain(state, handle(1), 1, handle(501))
    for view in (queued(), preparing(), qualified(), state, unknown):
        ticket = view.ticket(handle(1))
        assert r.decode("ticket", r.encode(ticket)) == ticket
        assert r.decode("target", r.encode(view.target)) == view.target
        assert r.decode("obligation", r.encode(view.obligation(ticket.obligation_handle))) == view.obligation(ticket.obligation_handle)
    for raw in (b'{"schema_version":2,"schema_version":2}', b'NaN', b'[]', b'{}', b'\xff'):
        with pytest.raises(c.Invalid):
            r.decode("ticket", raw)
    body = asdict(unknown.ticket(handle(1)))
    body["reservation"]["uncertain"] = 1
    with pytest.raises(c.Invalid):
        r.decode("ticket", json.dumps(body).encode())


def test_complete_append_write_sets_load_at_one_tip_and_reject_missing_or_aliased_rows() -> None:
    state = queued()
    request = r.build_append(empty(), state, oid(1000), "integration-control", handle(701))
    records = {path: base64.b64decode(value) for path, value in request.additions}
    view = r.load_snapshot(records)
    assert view.target == request.state.target
    assert view.ticket(handle(1)) == state.ticket(handle(1))
    with pytest.raises((c.Invalid, c.Conflict)):
        r.load_snapshot({key: value for key, value in records.items() if "/tickets/" not in key})
    wrong = dict(records)
    wrong[f"integration/v2/tickets/{handle(99)}.json"] = wrong.pop(f"integration/v2/tickets/{handle(1)}.json")
    with pytest.raises(c.Invalid):
        r.load_snapshot(wrong)
    denied = r.reject_queued(view, handle(1), digest(50))
    request2 = r.build_append(view, denied, oid(1001), "integration-control", handle(702))
    records.update({path: base64.b64decode(value) for path, value in request2.additions})
    denied = r.load_snapshot(records)
    request3 = r.build_append(denied, r.archive(denied, handle(1)), oid(1002), "integration-control", handle(703))
    records.update({path: base64.b64decode(value) for path, value in request3.additions})
    for path in request3.deletions:
        records.pop(path)
    terminal = r.load_snapshot(records)
    assert terminal.lookup_ticket(handle(1)).state == r.State.REJECTED
    assert terminal.target.retained_count == 0
    corrupted = dict(records)
    row = json.loads(corrupted[f"integration/v2/obligations/{requested().obligation_handle}.json"])
    row["archive_tip"] = digest(99)
    corrupted[f"integration/v2/obligations/{requested().obligation_handle}.json"] = json.dumps(row).encode()
    with pytest.raises(c.Invalid):
        r.load_snapshot(corrupted)


def test_failure_and_supersession_each_require_their_own_replayable_cas() -> None:
    before = qualified()
    failed = r.record_failure(before, handle(1), 1, digest(99))
    assert r.build_append(before, failed, oid(1000), "integration-control", handle(701)).state.ticket(handle(1)).state == r.State.REPAIR_PENDING
    owner = r.reserve_repair(failed, requested().obligation_handle, handle(1), digest(700))
    assert r.reserve_repair(owner, requested().obligation_handle, handle(1), digest(700)) == owner
    with pytest.raises(c.Conflict):
        r.reserve_repair(owner, requested().obligation_handle, handle(1), digest(701))
    r.build_append(failed, owner, oid(1001), "integration-control", handle(702))
    replacement = replace(requested(3, requested().obligation_handle, handle(1)), source=replace(source(3), pr_number=1))
    successor = r.supersede(owner, requested().obligation_handle, handle(1), replacement, admission(replacement), digest(700))
    request = r.build_append(owner, successor, oid(1002), "integration-control", handle(703))
    assert len(request.additions) == 4  # Target, predecessor, successor and stable obligation.
    with pytest.raises(c.Conflict):
        r.build_append(before, successor, oid(1000), "integration-control", handle(704))


def test_working_capacity_is_not_a_lifetime_delivery_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(r, "MAX_TICKETS", 2)
    state = empty()
    for n in range(1, 7):
        ticket = requested(n)
        state = r.admit_authenticated(state, ticket, r.Obligation(ticket.obligation_handle, ticket.handle, digest(6)), admission(ticket))
        state = r.archive(r.reject_queued(state, ticket.handle, digest(90)), ticket.handle)
        # Pinned archive rows remain remote; the next working read need not cache lifetime rows.
        state = r.working_view(state)
    assert state.target.retained_count == 0
    assert state.target.next_sequence == 7


def test_loaded_active_state_rejects_wrong_policy_and_refresh_subject() -> None:
    state = qualified()
    candidate = state.ticket(handle(1)).candidate
    assert candidate is not None
    ticket = replace(state.ticket(handle(1)), candidate=replace(candidate, policy_digest=digest(98)))
    with pytest.raises(c.Invalid):
        replace(state, tickets=(ticket,))
    refresh = r.reserve_native(with_turn(preparing()), handle(1), 1, "refresh", handle(501), invocation(), retention_digest=digest(30))
    ticket = refresh.ticket(handle(1))
    assert ticket.reservation is not None
    wrong = replace(ticket, reservation=replace(ticket.reservation, subject_digest=digest(99)))
    with pytest.raises(c.Invalid):
        replace(refresh, tickets=(wrong,))


def test_loaded_fifo_cannot_be_reordered_and_repair_owner_cannot_attach_to_unfailed_work() -> None:
    state = queued(2)
    with pytest.raises(c.Invalid):
        replace(state, target=replace(state.target, queue=tuple(reversed(state.target.queue))))
    current = state.obligations[0]
    with pytest.raises(c.Invalid):
        replace(state, obligations=(replace(current, repair_owner=digest(90)), state.obligations[1]))
    with pytest.raises(c.Invalid):
        replace(current, revision_count=3, repair_count=0)


def test_new_base_reprepares_same_slot_with_fresh_generation_and_preserved_projection() -> None:
    before = qualified(2)
    after = r.invalidate(before, handle(1), 1, oid(950), digest(70))
    assert after.target.active == handle(1) and after.target.queue == (handle(2),)
    assert after.target.generation == 2
    ticket = after.ticket(handle(1))
    assert ticket.source == before.ticket(handle(1)).source
    assert ticket.projection == before.ticket(handle(1)).projection
    assert ticket.candidate is None and ticket.qualification is None
    assert ticket.state == r.State.PREPARING and ticket.base == oid(950)
    assert r.build_append(before, after, oid(1000), "integration-control", handle(701)).state.target.generation == 2
    with pytest.raises(c.Conflict):
        r.record_failure(after, handle(1), 1, digest(90))
    reserved = r.reserve_native(with_turn(before), handle(1), 1, "merge", handle(501), invocation(), qualification=qualification(before))
    with pytest.raises(c.Conflict):
        r.invalidate(reserved, handle(1), 1, oid(950), digest(70))
    assert r.requester_digest("example/repo", 5) != r.requester_digest("example/repo", 6)
    with pytest.raises(c.Invalid):
        r.requester_digest("example/repo", True)


def test_operator_invocation_is_truthful_and_cannot_be_replaced_by_native_run_identity() -> None:
    operator = r.OperatorInvocation(5, handle(800), digest(81), digest(82))
    state = r.reserve_native(with_turn(preparing()), handle(1), 1, "refresh", handle(501), operator, retention_digest=digest(30))
    ticket = state.ticket(handle(1))
    assert ticket.reservation is not None
    assert r.decode("ticket", r.encode(ticket)) == ticket
    proof = r.NoEffect(handle(501), invocation(), ticket.reservation.subject_digest, digest(92))
    with pytest.raises(c.Conflict):
        r.resolve_no_effect(state, handle(1), 1, proof)
    result = r.resolve_no_effect(state, handle(1), 1, replace(proof, invocation=operator))
    assert result.target.active == handle(1)
    assert "run_id" not in asdict(operator)


def test_repair_cannot_change_the_original_requester_identity() -> None:
    state = r.record_failure(qualified(), handle(1), 1, digest(99))
    state = r.reserve_repair(state, requested().obligation_handle, handle(1), digest(700))
    replacement = replace(requested(3, requested().obligation_handle, handle(1)),
        source=replace(source(3), pr_number=1), requester_digest=digest(99))
    with pytest.raises(c.Conflict):
        r.supersede(state, requested().obligation_handle, handle(1), replacement, admission(replacement), digest(700))


def test_task_permissions_are_immutable_and_refresh_defaults_to_no_authority() -> None:
    denied = replace(preparing().ticket(handle(1)), guarded_refresh=False)
    state = replace(preparing(), tickets=(denied,))
    with pytest.raises(c.Conflict):
        r.reserve_native(state, handle(1), 1, "refresh", handle(501), invocation(), retention_digest=digest(30))
    duplicate = replace(requested(), guarded_refresh=False)
    with pytest.raises(c.Conflict):
        r.admit_authenticated(queued(), duplicate, r.Obligation(duplicate.obligation_handle, duplicate.handle, digest(6)), admission(duplicate))
    failed = r.record_failure(qualified(), handle(1), 1, digest(99))
    owned = r.reserve_repair(failed, requested().obligation_handle, handle(1), digest(700))
    replacement = replace(requested(3, requested().obligation_handle, handle(1)), source=replace(source(3), pr_number=1), delivery_mode="admin")
    with pytest.raises(c.Conflict):
        r.supersede(owned, replacement.obligation_handle, handle(1), replacement, admission(replacement), digest(700))


def test_unadmitted_source_cannot_carry_a_claimed_projection_or_child_authorization() -> None:
    ticket = requested()
    with pytest.raises(c.Invalid):
        replace(ticket, projection=projection(ticket))
    with pytest.raises(c.Invalid):
        replace(ticket, repair_authorization_digest=digest(99))


def test_reserved_repair_headroom_keeps_saturated_failed_roots_recoverable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(r, "MAX_TICKETS", 3)
    state = r.record_failure(qualified(2), handle(1), 1, digest(90))
    state = r.claim(state, handle(2), oid(900), digest(7))
    state = r.record_failure(state, handle(2), 2, digest(91))
    third = requested(3)
    with pytest.raises(c.Conflict):
        r.admit_authenticated(state, third, r.Obligation(third.obligation_handle, third.handle, digest(6)), admission(third))
    state = r.reserve_repair(state, requested().obligation_handle, handle(1), digest(70))
    old = state.ticket(handle(1))
    repaired_source = replace(old.source, entries=(*old.source.entries, r.SourceEntry(oid(45), "phase", ("refactor",))), head=oid(45))
    replacement = r.Ticket(handle(4), old.obligation_handle, repaired_source, old.requester_digest, old.handle,
                           delivery_mode=old.delivery_mode, guarded_refresh=old.guarded_refresh)
    state = r.supersede(state, old.obligation_handle, old.handle, replacement, admission(replacement), digest(70))
    assert state.target.retained_count == 3
    state = r.archive(state, old.handle)
    assert state.target.retained_count == 2
    state = r.claim(state, replacement.handle, oid(900), digest(7))
    assert state.target.active == replacement.handle
    assert state.obligation(old.obligation_handle).repair_count == 1


def test_park_queued_keeps_another_tasks_unknown_mutation_and_original_obligation() -> None:
    state = r.reserve_native(with_turn(qualified(2)), handle(1), 1, "merge", handle(501), invocation(), qualification=qualification(qualified(2)))
    state = r.mark_uncertain(state, handle(1), 1, handle(501))
    parked = r.park_queued(state, handle(2), digest(98))
    assert parked.target.active == handle(1) and parked.target.queue == ()
    assert parked.ticket(handle(1)).reservation == state.ticket(handle(1)).reservation
    assert parked.ticket(handle(2)).state == r.State.REPAIR_PENDING and parked.ticket(handle(2)).generation == 0
    assert parked.obligation(requested(2).obligation_handle) == state.obligation(requested(2).obligation_handle)
    assert r.build_append(state, parked, oid(1000), "control", handle(701)).deletions == ()


def validation_request(state: r.RuntimeSnapshot, correction: int = 99) -> "r.ValidationRepair":
    ticket = state.ticket(handle(1))
    assert ticket.failure_digest is not None
    return r.ValidationRepair(ticket.handle, ticket.generation, ticket.failure_digest, digest(correction))


def test_validation_repair_copies_only_server_source_projection_and_queues_after_other_work() -> None:
    before = r.record_failure(qualified(2), handle(1), 1, digest(90))
    old = before.ticket(handle(1))
    request = validation_request(before)
    expected = before.obligation(old.obligation_handle)
    after = r.validation_repair(before, request, expected, admission(old))
    successor = after.ticket(r.validation_repair_handle(request))
    assert successor.handle != old.handle and successor.predecessor == old.handle
    assert successor.source == old.source and successor.projection == old.projection
    assert successor.state == r.State.QUEUED and successor.generation == 0
    assert successor.candidate is successor.qualification is successor.reservation is None
    assert successor.failure_digest is None
    assert (successor.delivery_mode, successor.guarded_refresh) == (old.delivery_mode, old.guarded_refresh)
    assert after.target.queue == (handle(2), successor.handle)
    assert after.ticket(old.handle).state == r.State.SUPERSEDED
    assert after.obligation(old.obligation_handle).repair_count == 1
    assert after.obligation(old.obligation_handle).revision_count == 2
    append = r.build_append(before, after, oid(1000), "control", handle(700))
    assert {path for path, _ in append.additions} == {
        "integration/v2/target.json", "integration/v2/tickets/" + old.handle + ".json",
        "integration/v2/tickets/" + successor.handle + ".json",
        "integration/v2/obligations/" + old.obligation_handle + ".json"}
    forged = replace(after, tickets=tuple(replace(ticket, projection=projection(old, 100))
        if ticket.handle == successor.handle else ticket for ticket in after.tickets))
    with pytest.raises(c.Conflict):
        r.build_append(before, forged, oid(1000), "control", handle(700))


def test_validation_repair_duplicate_survives_archives_and_newer_code_repair_without_reset() -> None:
    before = r.record_failure(qualified(), handle(1), 1, digest(90))
    before = replace(before, obligations=tuple(replace(row, repair_ceiling=2) for row in before.obligations))
    request = validation_request(before)
    old = before.ticket(handle(1))
    expected = before.obligation(old.obligation_handle)
    state = r.validation_repair(before, request, expected, admission(old))
    successor_handle = r.validation_repair_handle(request)
    state = r.archive(state, old.handle)
    state = r.claim(state, successor_handle, oid(900), digest(7))
    state = r.record_failure(state, successor_handle, state.target.generation, digest(91))
    successor = state.ticket(successor_handle)
    child_source = replace(old.source, entries=(*old.source.entries, r.SourceEntry(oid(15), "phase", ("refactor",))),
                           head=oid(15), authority_digest=digest(71))
    child = r.Ticket(handle(3), old.obligation_handle, child_source, old.requester_digest, successor.handle,
                     delivery_mode=old.delivery_mode, guarded_refresh=old.guarded_refresh)
    state = r.reserve_repair(state, old.obligation_handle, successor.handle, digest(71))
    state = r.supersede(state, old.obligation_handle, successor.handle, child, admission(child), digest(71))
    state = r.archive(state, successor.handle)
    # Both predecessor revisions are cold: their immutable pinned-tip archives
    # are lookup context, while the current working pointer belongs to the child.
    cold = r.working_view(state)
    observed = r.RuntimeSnapshot(cold.target, cold.tickets, cold.obligations, state.archives)
    assert r.validation_repair(observed, request, expected, admission(old)) == observed
    assert observed.obligation(old.obligation_handle).current_ticket == child.handle
    assert (observed.obligation(old.obligation_handle).repair_count,
            observed.obligation(old.obligation_handle).revision_count) == (2, 3)
    with pytest.raises(c.Conflict):
        r.validation_repair(observed, replace(request, correction_digest=digest(98)), expected, admission(old))


@pytest.mark.parametrize("change", ["generation", "failure", "counter", "owner", "requester", "unproved"])
def test_validation_repair_refuses_stale_or_competing_authority(change: str) -> None:
    before = r.record_failure(qualified(), handle(1), 1, digest(90))
    old = before.ticket(handle(1))
    request = validation_request(before)
    expected = before.obligation(old.obligation_handle)
    attestation = admission(old)
    if change == "generation":
        request = replace(request, expected_generation=2)
    elif change == "failure":
        request = replace(request, failure_digest=digest(91))
    elif change == "counter":
        expected = replace(expected, repair_count=1)
    elif change == "owner":
        before = r.reserve_repair(before, old.obligation_handle, old.handle, digest(70))
        expected = before.obligation(old.obligation_handle)
    elif change == "requester":
        attestation = replace(attestation, requester_digest=digest(99))
    else:
        before = r.record_failure(preparing(), handle(1), 1, digest(90))
    with pytest.raises(c.Conflict):
        r.validation_repair(before, request, expected, attestation)


def test_validation_repair_request_has_closed_codec_and_cannot_smuggle_projection() -> None:
    before = r.record_failure(qualified(), handle(1), 1, digest(90))
    request = validation_request(before)
    assert r.decode("validation_repair", r.encode(request)) == request
    for extra in ({"projection": asdict(projection(before.ticket(handle(1))))},
                  {"source": asdict(source())}, {"delivery_mode": "admin"}, {"kind": "ticket"},
                  {"expected_generation": True}):
        with pytest.raises(c.Invalid):
            r.decode("validation_repair", json.dumps({**asdict(request), **extra}).encode())


def test_validation_repair_uses_reserved_headroom_without_taking_other_native_custody(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(r, "MAX_TICKETS", 3)
    state = r.record_failure(qualified(2), handle(1), 1, digest(90))
    old = state.ticket(handle(1))
    request = validation_request(state)
    other = requested(3)
    with pytest.raises(c.Conflict, match="working_capacity"):
        r.admit_authenticated(state, other, r.Obligation(other.obligation_handle, other.handle, digest(6)), admission(other))
    state = r.claim(state, handle(2), oid(900), digest(7))
    state = with_turn(state, handle(2))
    reservation = r.reserve_native(state, handle(2), state.target.generation, "refresh", handle(501), invocation(),
                                   retention_digest=digest(30))
    uncertain = r.mark_uncertain(reservation, handle(2), reservation.target.generation, handle(501))
    expected = uncertain.obligation(old.obligation_handle)
    after = r.validation_repair(uncertain, request, expected, admission(old))
    assert len(after.tickets) == 3 and after.target.active == handle(2)
    assert after.ticket(handle(2)) == uncertain.ticket(handle(2))
    assert after.target.queue == (r.validation_repair_handle(request),)
    after = r.archive(after, old.handle)
    assert len(after.tickets) == 2 and after.ticket(handle(2)).reservation is not None


def test_validation_repair_never_clears_unknown_reservation_or_imposes_lifetime_count_cap() -> None:
    state = qualified()
    reserved = r.reserve_native(with_turn(state), handle(1), 1, "merge", handle(501), invocation(), qualification=qualification(state))
    unknown = r.mark_uncertain(reserved, handle(1), 1, handle(501))
    old = unknown.ticket(handle(1))
    request = r.ValidationRepair(old.handle, 1, digest(90), digest(99))
    with pytest.raises(c.Conflict):
        r.validation_repair(unknown, request, unknown.obligation(old.obligation_handle), admission(old))
    assert unknown.target.active == old.handle and unknown.ticket(old.handle).reservation is not None
    failed = r.record_failure(qualified(), handle(1), 1, digest(90))
    index = replace(failed.obligation(old.obligation_handle), repair_count=10000,
                    revision_count=10001, repair_ceiling=10001)
    failed = replace(failed, obligations=(index,))
    after = r.validation_repair(failed, validation_request(failed), index, admission(failed.ticket(handle(1))))
    assert (after.obligation(old.obligation_handle).repair_count, after.obligation(old.obligation_handle).revision_count) == (10001, 10002)


def refresh_only_adoption(ticket: r.Ticket) -> r.RefreshAdoption:
    return r.RefreshAdoption(ticket.source.pr_number, "ready", c.identity(ticket.source),
                             ticket.source.head, oid(900), digest(2), 1)


def refresh_only_ticket() -> r.Ticket:
    base = replace(requested(), operation="refresh_only", guarded_refresh=False)
    return replace(base, refresh_adoption=refresh_only_adoption(base))


def refresh_only_preparing() -> r.RuntimeSnapshot:
    ticket = refresh_only_ticket()
    state = r.admit_authenticated(empty(), ticket, r.Obligation(ticket.obligation_handle, ticket.handle, digest(6)),
                                  admission(ticket))
    return r.claim(state, handle(1), oid(900), digest(7))


def refresh_only_qualified() -> r.RuntimeSnapshot:
    state = refresh_only_preparing()
    state = r.bind_projection(state, handle(1), 1, projection(state.ticket(handle(1))))
    ticket = state.ticket(handle(1))
    assert ticket.projection is not None
    candidate = r.Candidate(ticket.generation, c.identity(ticket.source), c.identity(ticket.projection),
                            ticket.projection.head, oid(900), oid(901), (oid(900), ticket.projection.head),
                            oid(902), digest(7), digest(2))
    return r.bind_candidate(state, handle(1), 1, candidate)


def qualified_with_claim(refs: tuple[str, ...]) -> r.RuntimeSnapshot:
    ticket = requested()
    state = r.claim_exclusion(empty(), digest(50), "example/repo", refs)
    state = r.admit_authenticated(state, ticket, r.Obligation(ticket.obligation_handle, ticket.handle, digest(6)), admission(ticket))
    state = r.claim(state, handle(1), oid(900), digest(7))
    state = r.bind_projection(state, handle(1), 1, projection(state.ticket(handle(1))))
    ticket = state.ticket(handle(1))
    assert ticket.projection is not None
    candidate = r.Candidate(ticket.generation, c.identity(ticket.source), c.identity(ticket.projection),
                            ticket.projection.head, oid(900), oid(901), (oid(900), ticket.projection.head),
                            oid(902), digest(7), digest(2))
    return r.bind_candidate(state, handle(1), 1, candidate)


def with_turn(state: r.RuntimeSnapshot, ticket_handle: str | None = None,
              refs: tuple[str, str] | None = None, now: int | None = None) -> r.RuntimeSnapshot:
    selected_refs = refs or ("refs/heads/main", "refs/heads/task")
    ticket = state.ticket(ticket_handle or handle(1))
    base = ticket.base or oid(900)
    head_ref = "refs/heads/task" if "refs/heads/task" in selected_refs else selected_refs[1]
    base_ref = "refs/heads/main" if "refs/heads/main" in selected_refs else selected_refs[0]
    owner = r.exclusion_owner("turn", ticket.handle, digest(61), digest(62), digest(63))
    return r.confirm_tracked_turn(state, ticket.handle, head_ref, base_ref, ticket.current_head, base,
                                  owner, now=int(time.time()) if now is None else now)


def test_refresh_only_turn_completes_fresh_without_merge_reservation_or_delivery() -> None:
    qualified_state = refresh_only_qualified()
    with pytest.raises(c.Conflict, match="refresh_only_never_merges"):
        r.reserve_native(qualified_state, handle(1), 1, "merge", "a" * 32, invocation(1),
                         qualification=qualification(qualified_state),
                         exclusion_refs=("refs/heads/main", "refs/heads/task"))
    state = refresh_only_preparing()
    ticket = state.ticket(handle(1))
    refs = ("refs/heads/main", "refs/heads/task")
    reserved = r.reserve_native(with_turn(state), handle(1), 1, "refresh", "a" * 32, invocation(1),
                                retention_digest=digest(30), exclusion_refs=refs)
    reservation = reserved.ticket(handle(1)).reservation
    assert reservation is not None and reservation.kind == "refresh" and tuple(reservation.refs) == refs
    projection_value = r.Projection(c.identity(ticket.source), oid(900), oid(14),
                                     projection(ticket).mapping, digest(5))
    projected = r.record_projection(reserved, handle(1), 1, r.RefreshResult(
        reservation.operation_id, invocation(1), reservation.subject_digest, projection_value, digest(31)))
    fresh_ticket = projected.ticket(handle(1))
    assert projected.target.generation == 2 and fresh_ticket.generation == 2 and fresh_ticket.candidate is None
    bound = r.bind_candidate(projected, handle(1), 2, r.Candidate(
        2, c.identity(fresh_ticket.source), c.identity(fresh_ticket.projection), fresh_ticket.projection.head,
        oid(900), oid(901), (oid(900), fresh_ticket.projection.head), oid(902), digest(7), digest(2)))
    bound_ticket = bound.ticket(handle(1))
    candidate = bound_ticket.candidate
    assert candidate is not None
    qualification_value = c.Qualification(c.identity(candidate), candidate.plan_digest, candidate.policy_digest,
                                          digest(9), (c.Evidence("check", 7, 8, 1, candidate.tested_oid, digest(8)),))
    proof = r.FreshnessResult(c.identity(candidate), c.identity(qualification_value), bound_ticket.current_head,
                              bound_ticket.base, candidate.plan_digest, candidate.policy_digest, 2, digest(41))
    with pytest.raises(c.Conflict, match="freshness_binding"):
        r.record_freshness(bound, handle(1), 2, replace(proof, qualification_digest=digest(99)), qualification_value)
    finished = r.record_freshness(bound, handle(1), 2, proof, qualification_value)
    final = finished.ticket(handle(1))
    assert final.state is r.State.FRESH and final.delivery is None and final.freshness == proof
    assert finished.target.active is None
    assert r.archive(finished, handle(1)).lookup_ticket(handle(1)).state is r.State.FRESH
    with pytest.raises(c.Conflict, match="freshness_binding"):
        r.record_freshness(qualified(), handle(1), 1, proof, qualification_value)


def test_shared_exclusion_at_reservation_boundary_both_orders_and_disjoint_refs(tmp_path) -> None:
    refs = ("refs/heads/main", "refs/heads/task")
    other = ("refs/heads/other", "refs/heads/other-two")
    claim_state = r.claim_exclusion(empty(), digest(50), "example/repo", refs)
    ticket = requested()
    queued_state = r.admit_authenticated(claim_state, ticket,
        r.Obligation(ticket.obligation_handle, ticket.handle, digest(6)), admission(ticket))
    preparing_state = r.claim(queued_state, handle(1), oid(900), digest(7))
    with pytest.raises(c.Conflict, match="exclusion_claim_overlaps"):
        r.reserve_native(with_turn(preparing_state, refs=refs), handle(1), 1, "refresh", "a" * 32, invocation(1),
                         retention_digest=digest(30), exclusion_refs=refs)
    with pytest.raises(c.Conflict, match="tracked_turn_required"):
        r.reserve_native(preparing_state, handle(1), 1, "refresh", "a" * 32, invocation(1), retention_digest=digest(30))
    disjoint = r.reserve_native(with_turn(preparing_state, refs=other), handle(1), 1, "refresh", "a" * 32, invocation(1),
                                retention_digest=digest(30), exclusion_refs=other)
    assert disjoint.ticket(handle(1)).reservation is not None
    claimed_qualified = qualified_with_claim(refs)
    with pytest.raises(c.Conflict, match="exclusion_claim_overlaps"):
        r.reserve_native(with_turn(claimed_qualified, refs=refs), handle(1), 1, "merge", "b" * 32, invocation(1),
                         qualification=qualification(claimed_qualified), exclusion_refs=refs)
    disjoint_merge = r.reserve_native(with_turn(claimed_qualified, refs=other), handle(1), 1, "merge", "b" * 32, invocation(1),
                                      qualification=qualification(claimed_qualified), exclusion_refs=other)
    assert disjoint_merge.ticket(handle(1)).reservation.kind == "merge"
    base_qualified = with_turn(qualified())
    reserved_merge = r.reserve_native(base_qualified, handle(1), 1, "merge", "c" * 32, invocation(1),
                                      qualification=qualification(base_qualified), exclusion_refs=refs)
    with pytest.raises(c.Conflict, match="exclusion_reserved_effect"):
        r.claim_exclusion(reserved_merge, digest(51), "example/repo", refs)
    unknown_source = qualified()
    with pytest.raises(c.Conflict, match="tracked_turn_required"):
        r.reserve_native(unknown_source, handle(1), 1, "merge", "d" * 32, invocation(1),
                         qualification=qualification(unknown_source))
    allowed = r.claim_exclusion(reserved_merge, digest(51), "example/repo", other)
    assert len(allowed.target.exclusions) == 1
    uncertain = r.mark_uncertain(reserved_merge, handle(1), 1, "c" * 32)
    with pytest.raises(c.Conflict, match="exclusion_reserved_effect"):
        r.claim_exclusion(uncertain, digest(51), "example/repo", refs)
    marker = tmp_path / "local-marker"
    marker.write_text("refs/heads/main\nrefs/heads/task\n", encoding="utf-8")
    unclaimed_source = with_turn(qualified())
    unclaimed = r.reserve_native(unclaimed_source, handle(1), 1, "merge", "e" * 32, invocation(1),
                                 qualification=qualification(unclaimed_source), exclusion_refs=refs)
    assert unclaimed.ticket(handle(1)).reservation is not None
    released = r.release_exclusion(claim_state, digest(50))
    assert released.target.exclusions == ()


def test_refresh_operation_right_defaults_off_and_existing_pr_needs_source_bound_adoption() -> None:
    base = requested()
    assert base.operation == "merge" and base.refresh_adoption is None and base.operation_version == 1
    with pytest.raises(c.Invalid, match="task_operation_version"):
        replace(base, operation_version=2)
    with pytest.raises(c.Invalid, match="task_operation"):
        replace(base, operation="unknown")
    with pytest.raises(c.Invalid, match="refresh_only_scope"):
        replace(base, operation="refresh_only", delivery_mode="admin")
    fresh = replace(requested(), operation="refresh_only", guarded_refresh=False)
    with pytest.raises(c.Conflict, match="refresh_adoption_required"):
        r.admit_authenticated(empty(), fresh, r.Obligation(fresh.obligation_handle, fresh.handle, digest(6)), admission(fresh))
    adoption = r.RefreshAdoption(fresh.source.pr_number, "ready", c.identity(fresh.source),
                                 fresh.source.head, oid(900), digest(2), 1)
    adopted = replace(fresh, refresh_adoption=adoption)
    state = r.admit_authenticated(empty(), adopted, r.Obligation(adopted.obligation_handle, adopted.handle, digest(6)), admission(adopted))
    assert state.ticket(handle(1)).operation == "refresh_only" and state.ticket(handle(1)).refresh_adoption == adoption
    existing = r.reject_queued(r.admit_authenticated(empty(), base,
        r.Obligation(base.obligation_handle, base.handle, digest(6)), admission(base)), handle(1), digest(91))
    second = replace(adopted, handle=handle(2), obligation_handle=handle(102))
    second_obligation = r.Obligation(second.obligation_handle, second.handle, digest(66))
    accepted = r.admit_authenticated(existing, second, second_obligation, admission(second))
    assert accepted.lookup_ticket(handle(2)).refresh_adoption == adoption
    with pytest.raises(c.Invalid, match="refresh_adoption_binding"):
        replace(base, refresh_adoption=adoption)
    single = r.admit_authenticated(empty(), second, second_obligation, admission(second))
    claimed = r.claim(single, handle(2), oid(900), digest(7))
    for changed in (replace(adoption, generation=2), replace(adoption, observed_base=oid(901))):
        altered = replace(second, refresh_adoption=changed)
        altered_state = r.claim(r.admit_authenticated(empty(), altered, second_obligation, admission(altered)),
                                handle(2), oid(900), digest(7))
        with pytest.raises(c.Conflict, match="refresh_adoption_changed"):
            r.reserve_native(with_turn(altered_state, handle(2)), handle(2), 1, "refresh", "a" * 32, invocation(1),
                             retention_digest=digest(30), exclusion_refs=TURN_REFS)
    reserved = r.reserve_native(with_turn(claimed, handle(2)), handle(2), 1, "refresh", "a" * 32, invocation(1),
                                retention_digest=digest(30), exclusion_refs=TURN_REFS)
    assert reserved.ticket(handle(2)).reservation is not None and reserved.ticket(handle(2)).reservation.kind == "refresh"


def test_new_runtime_fields_default_for_legacy_records_and_reject_unknown_shape() -> None:
    ticket = requested()
    full = json.loads(r.encode(ticket))
    for key in ("operation", "refresh_adoption", "freshness", "operation_version"):
        del full[key]
    assert r.decode("ticket", c._canonical(full)) == ticket
    full["extra"] = True
    with pytest.raises(c.Invalid):
        r.decode("ticket", c._canonical(full))
    target = r.Target("example/repo", "main", oid(999), digest(2))
    target_data = json.loads(r.encode(target))
    del target_data["exclusions"]
    assert r.decode("target", c._canonical(target_data)) == target
    state = with_turn(preparing())
    reserved = r.reserve_native(state, handle(1), 1, "refresh", "a" * 32, invocation(1), retention_digest=digest(30))
    encoded = json.loads(r.encode(reserved.ticket(handle(1))))
    del encoded["reservation"]["refs"]
    decoded = r.decode("ticket", c._canonical(encoded))
    assert isinstance(decoded, r.Ticket)
    assert decoded.reservation is not None and decoded.reservation.refs == []


def test_refresh_only_failure_is_terminal_and_archivable() -> None:
    state = refresh_only_qualified()
    failed = r.fail_maintenance(state, handle(1), digest(77))
    ticket = failed.ticket(handle(1))
    assert ticket.state is r.State.FAILED and ticket.failure_digest == digest(77)
    assert failed.target.active is None
    archived = r.archive(failed, handle(1))
    assert archived.lookup_ticket(handle(1)).state is r.State.FAILED
    queued = r.admit_authenticated(empty(), refresh_only_ticket(),
                                   r.Obligation(refresh_only_ticket().obligation_handle, handle(1), digest(6)),
                                   admission(refresh_only_ticket()))
    queued_failed = r.fail_maintenance(queued, handle(1), digest(78))
    assert queued_failed.target.queue == () and queued_failed.ticket(handle(1)).state is r.State.FAILED
    with pytest.raises(c.Conflict, match="maintenance_failure_binding"):
        r.fail_maintenance(qualified(), handle(1), digest(79))
    preparing = refresh_only_preparing()
    with pytest.raises(c.Conflict, match="maintenance_failure_required"):
        r.record_failure(preparing, handle(1), 1, digest(80))
    with pytest.raises(c.Conflict, match="maintenance_failure_required"):
        r.park_queued(queued, handle(1), digest(81))


def test_maintenance_rejection_clears_reservation_and_terminates_failed() -> None:
    preparing = with_turn(refresh_only_preparing())
    reserved = r.reserve_native(preparing, handle(1), 1, "refresh", "a" * 32, invocation(1),
                                retention_digest=digest(30), exclusion_refs=TURN_REFS)
    reservation = reserved.ticket(handle(1)).reservation
    assert reservation is not None
    proof = r.NoEffect("a" * 32, invocation(1), reservation.subject_digest, digest(95))
    failed = r.record_maintenance_rejection(reserved, handle(1), 1, proof, digest(96))
    ticket = failed.ticket(handle(1))
    assert ticket.state is r.State.FAILED and ticket.reservation is None
    assert ticket.reconciliations == (proof,) and ticket.failure_digest == digest(96)
    assert failed.target.active is None
    with pytest.raises(c.Conflict, match="mutation_unresolved"):
        r.fail_maintenance(reserved, handle(1), digest(97))
    assert r.archive(failed, handle(1)).lookup_ticket(handle(1)).state is r.State.FAILED


TURN_REFS = ("refs/heads/main", "refs/heads/task")


def test_exclusion_claim_release_owner_idempotence_and_owner_only() -> None:
    other = ("refs/heads/base", "refs/heads/other")
    state = r.claim_exclusion(empty(), digest(50), "example/repo", TURN_REFS)
    assert r.claim_exclusion(state, digest(50), "example/repo", TURN_REFS) == state
    with pytest.raises(c.Conflict, match="exclusion_owner_exists"):
        r.claim_exclusion(state, digest(50), "example/repo", other)
    with pytest.raises(c.Conflict, match="exclusion_overlap"):
        r.claim_exclusion(state, digest(51), "example/repo", TURN_REFS)
    with pytest.raises(c.Conflict, match="exclusion_owner_mismatch"):
        r.release_exclusion(state, digest(51), "example/repo", TURN_REFS)
    assert r.release_exclusion(state, digest(52), "example/repo", other) == state
    released = r.release_exclusion(state, digest(50), "example/repo", TURN_REFS)
    assert released.target.exclusions == ()
    assert r.release_exclusion(released, digest(50), "example/repo", TURN_REFS) == released


def test_turn_reservations_require_full_sorted_pair_and_unknown_holds() -> None:
    with pytest.raises(c.Conflict, match="exclusion_visibility_missing"):
        r.reserve_native(with_turn(preparing()), handle(1), 1, "refresh", "a" * 32, invocation(1),
                         retention_digest=digest(30), exclusion_refs=("refs/heads/task",))
    with pytest.raises(c.Invalid, match="exclusion_refs_order"):
        r.reserve_native(with_turn(preparing()), handle(1), 1, "refresh", "a" * 32, invocation(1),
                         retention_digest=digest(30), exclusion_refs=("refs/heads/task", "refs/heads/main"))
    reserved = r.reserve_native(with_turn(preparing()), handle(1), 1, "refresh", "a" * 32, invocation(1),
                               retention_digest=digest(30), exclusion_refs=TURN_REFS)
    reservation = reserved.ticket(handle(1)).reservation
    assert reservation is not None and tuple(reservation.refs) == TURN_REFS
    legacy_row = json.loads(r.encode(reserved.ticket(handle(1))))
    del legacy_row["reservation"]["refs"]
    legacy = replace(reserved, tickets=(r.decode("ticket", c._canonical(legacy_row)),))
    with pytest.raises(c.Conflict, match="exclusion_reserved_effect"):
        r.claim_exclusion(legacy, digest(51), "example/repo", ("refs/heads/other", "refs/heads/zzz"))
    claim = r.ExclusionClaim(digest(50), "example/repo", ("refs/heads/freeze", "refs/heads/other"))
    with pytest.raises(c.Invalid, match="exclusion_reserved_effect"):
        replace(legacy, target=replace(legacy.target, exclusions=(claim,)))
    disjoint = replace(reserved, target=replace(reserved.target, exclusions=(claim,)))
    assert r.exclusion_conflict(disjoint, reservation) is None
    assert r.turn_exclusion_refs("task", "main") == TURN_REFS
    with pytest.raises(c.Invalid, match="exclusion_visibility_missing"):
        r.turn_exclusion_refs("main", "main")


@pytest.mark.parametrize("kind", ["refresh", "merge"])
@pytest.mark.parametrize("claim_refs", [
    ("refs/heads/main", "refs/heads/other"),
    ("refs/heads/other", "refs/heads/task"),
    TURN_REFS,
])
def test_turn_reservation_and_shared_claim_overlap_refused_both_orders(kind: str, claim_refs: tuple[str, str]) -> None:
    base_state = qualified() if kind == "merge" else preparing()
    state = with_turn(base_state)
    qualification_value = qualification(base_state) if kind == "merge" else None
    owner = digest(60)
    claimed = r.claim_exclusion(state, owner, "example/repo", claim_refs)
    with pytest.raises(c.Conflict, match="exclusion_claim_overlaps|exclusion_visibility_missing"):
        r.reserve_native(claimed, handle(1), 1, kind, "a" * 32, invocation(1),
                         qualification=qualification_value,
                         retention_digest=digest(30) if kind == "refresh" else None,
                         exclusion_refs=TURN_REFS)
    reserved = r.reserve_native(state, handle(1), 1, kind, "b" * 32, invocation(1),
                                qualification=qualification_value,
                                retention_digest=digest(30) if kind == "refresh" else None,
                                exclusion_refs=TURN_REFS)
    with pytest.raises(c.Conflict, match="exclusion_reserved_effect"):
        r.claim_exclusion(reserved, owner, "example/repo", claim_refs)


def test_shared_single_repair_ceiling_is_keyed_to_obligation_and_zero_is_honored() -> None:
    state = r.record_failure(qualified(), handle(1), 1, digest(90))
    obligation_handle = requested().obligation_handle
    owned = r.reserve_repair(state, obligation_handle, handle(1), digest(700))
    assert r.reserve_repair(owned, obligation_handle, handle(1), digest(700)) == owned
    with pytest.raises(c.Conflict, match="repair_owner_exists"):
        r.reserve_repair(owned, obligation_handle, handle(1), digest(701))
    successor = replace(requested(3, obligation_handle, handle(1)), source=replace(source(3), pr_number=1))
    superseded = r.supersede(owned, obligation_handle, handle(1), successor, admission(successor), digest(700))
    failed_again = r.record_failure(r.claim(superseded, successor.handle, oid(900), digest(7)),
                                    successor.handle, 2, digest(91))
    with pytest.raises(c.Conflict, match="repair_ceiling_exhausted"):
        r.reserve_repair(failed_again, obligation_handle, successor.handle, digest(702))
    zero_ticket = requested()
    zero_obligation = r.Obligation(zero_ticket.obligation_handle, zero_ticket.handle, digest(6), repair_ceiling=0)
    state = r.admit_authenticated(empty(), zero_ticket, zero_obligation, admission(zero_ticket))
    state = r.claim(state, handle(1), oid(900), digest(7))
    state = r.bind_projection(state, handle(1), 1, projection(state.ticket(handle(1))))
    ticket = state.ticket(handle(1))
    assert ticket.projection is not None
    candidate = r.Candidate(ticket.generation, c.identity(ticket.source), c.identity(ticket.projection),
                            ticket.projection.head, oid(900), oid(901), (oid(900), ticket.projection.head),
                            oid(902), digest(7), digest(2))
    state = r.record_failure(r.bind_candidate(state, handle(1), 1, candidate), handle(1), 1, digest(92))
    with pytest.raises(c.Conflict, match="repair_ceiling_exhausted"):
        r.reserve_repair(state, zero_ticket.obligation_handle, handle(1), digest(703))
    assert state.obligation(zero_ticket.obligation_handle).repair_count == 0


def test_tracked_turn_hold_renewal_base_movement_and_settlement() -> None:
    turn = r.begin_tracked_turn(handle(1), 1, digest(50), "task", "main", oid(14), oid(900), now=1000)
    assert turn.expires_at == 1000 + r.TRACKED_TURN_HOLD_SECONDS == 6400
    assert turn.state == "refreshing" and tuple(turn.refs) == TURN_REFS
    renewed = r.renew_tracked_turn(turn, now=2000)
    assert renewed.renewals == 1 and renewed.expires_at == 6400 + r.TRACKED_TURN_HOLD_SECONDS
    with pytest.raises(c.Conflict, match="turn_renewal_exhausted"):
        r.renew_tracked_turn(renewed, now=3000)
    with pytest.raises(c.Conflict, match="turn_hold_expired"):
        r.renew_tracked_turn(turn, now=6400)
    # Base movement never extends or re-binds the old hold: a fresh turn starts on the new base.
    fresh = r.begin_tracked_turn(handle(1), 2, digest(50), "task", "main", oid(14), oid(901), now=9000)
    assert fresh.base == oid(901) and fresh.renewals == 0 and fresh.state == "refreshing"
    assert fresh.expires_at == 9000 + r.TRACKED_TURN_HOLD_SECONDS
    assert (turn.base, turn.expires_at, turn.renewals) == (oid(900), 6400, 0)
    ci = r.announce_tracked_ci(fresh, head=oid(14), run_id=77, now=9200)
    assert ci.state == "CI running" and ci.head == oid(14) and ci.run_id == 77
    with pytest.raises(c.Conflict, match="turn_effect_unsettled"):
        r.close_tracked_turn(ci, outcome="hold released", settled=False, now=9300)
    landed = r.close_tracked_turn(ci, outcome="landed", merge_oid=oid(503), settled=True, now=9300)
    assert landed.state == "landed" and landed.merge_oid == oid(503)
    released = r.close_tracked_turn(ci, outcome="hold released", settled=True, now=9300)
    assert released.state == "hold released"


def test_tracked_turn_reservation_binding_expiry_and_ledger_replay() -> None:
    state = preparing()
    ticket = state.ticket(handle(1))
    with pytest.raises(c.Conflict, match="tracked_turn_required"):
        r.reserve_native(state, handle(1), 1, "refresh", "a" * 32, invocation(1),
                         retention_digest=digest(30), exclusion_refs=TURN_REFS, now=1000)
    owner = r.exclusion_owner("turn", handle(1), digest(61), digest(62), digest(63))
    confirmed = r.confirm_tracked_turn(state, handle(1), "task", "main", ticket.current_head, ticket.base or oid(900),
                                        owner, now=1000)
    assert len(confirmed.turns) == 1 and confirmed.turns[0].handle == handle(1)
    assert tuple(confirmed.turns[0].refs) == TURN_REFS
    request = r.build_append(state, confirmed, oid(1000), "integration-state", handle(999))
    additions = dict(request.additions)
    assert "integration/v2/turns/" + handle(1) + ".json" in additions
    records = {"integration/v2/target.json": r.encode(confirmed.target)}
    records.update({f"integration/v2/tickets/{row.handle}.json": r.encode(row) for row in confirmed.tickets})
    records.update({f"integration/v2/obligations/{row.handle}.json": r.encode(row) for row in confirmed.obligations})
    records.update({f"integration/v2/turns/{row.handle}.json": r.encode(row) for row in confirmed.turns})
    loaded = r.load_snapshot(records)
    assert loaded.turns == confirmed.turns and loaded.turns[0].expires_at == 6400
    renewed = r.renew_tracked_turn_state(confirmed, handle(1), now=2000)
    assert renewed.turns[0].renewals == 1 and renewed.turns[0].expires_at == 6400 + r.TRACKED_TURN_HOLD_SECONDS
    replayed = r.build_append(confirmed, renewed, oid(1000), "integration-state", handle(998))
    assert replayed.state.turns == renewed.turns
    reserved = r.reserve_native(renewed, handle(1), 1, "refresh", "b" * 32, invocation(1),
                                retention_digest=digest(30), exclusion_refs=TURN_REFS, now=2100)
    assert reserved.ticket(handle(1)).reservation is not None
    with pytest.raises(c.Conflict, match="tracked_turn_binding"):
        r.reserve_native(confirmed, handle(1), 1, "refresh", "d" * 32, invocation(1),
                         retention_digest=digest(30), exclusion_refs=("refs/heads/main", "refs/heads/other"), now=1100)
    with pytest.raises(c.Conflict, match="turn_hold_expired"):
        r.renew_tracked_turn_state(confirmed, handle(1), now=6400)
    with pytest.raises(c.Conflict, match="tracked_turn_expired"):
        r.reserve_native(confirmed, handle(1), 1, "refresh", "e" * 32, invocation(1),
                         retention_digest=digest(30), exclusion_refs=TURN_REFS, now=6400)
    # A moved base refuses the open turn itself; only a fresh confirmation and turn may serve it.
    with pytest.raises(c.Conflict, match="tracked_turn_binding"):
        r.confirm_tracked_turn(confirmed, handle(1), "task", "main", ticket.current_head, oid(901), owner, now=1100)
    assert confirmed.turns[0].base == oid(900) and confirmed.turns[0].expires_at == 6400


def test_reserve_native_compares_the_turn_owner_and_replays_it() -> None:
    state = with_turn(preparing(), now=1000)
    ticket = state.ticket(handle(1))
    owner = state.turns[0].owner
    foreign = r.exclusion_owner("turn", ticket.handle, digest(61), digest(62), digest(64))
    with pytest.raises(c.Conflict, match="^tracked_turn_owner_changed$"):
        r.reserve_native(state, handle(1), 1, "refresh", "a" * 32, invocation(1), retention_digest=digest(30),
                         exclusion_refs=TURN_REFS, now=1000, turn_owner=foreign)
    reserved = r.reserve_native(state, handle(1), 1, "refresh", "b" * 32, invocation(1), retention_digest=digest(30),
                                 exclusion_refs=TURN_REFS, now=1000, turn_owner=owner)
    action = reserved.action
    assert action is not None and action.args[8] == owner
    replay = r.build_append(state, reserved, oid(1000), "integration-state", handle(999))
    assert replay.state.ticket(handle(1)).reservation is not None
    forged = replace(reserved, action=r._Action("reserve_native", (*action.args[:8], foreign)))
    with pytest.raises(c.Conflict, match="^tracked_turn_owner_changed$"):
        r.build_append(state, forged, oid(1000), "integration-state", handle(999))
    without = r.reserve_native(state, handle(1), 1, "refresh", "c" * 32, invocation(2), retention_digest=digest(30),
                               exclusion_refs=TURN_REFS, now=1000)
    plain = without.action
    assert plain is not None and plain.args[8] is None


def delivered_state() -> tuple[r.RuntimeSnapshot, r.Delivery]:
    """A DELIVERED ticket reached only through production runtime transitions."""
    state = qualified()
    reserved = r.reserve_native(with_turn(state), handle(1), 1, "merge", handle(501), invocation(),
                                 qualification=qualification(state))
    ticket = reserved.ticket(handle(1))
    assert ticket.candidate is not None and ticket.projection is not None
    mapping = tuple(c.CommitPair(pair.landed, oid(100 + n)) for n, pair in enumerate(ticket.projection.mapping))
    delivery = r.Delivery(handle(501), invocation(), c.identity(ticket.candidate),
                          c.identity(ticket.projection), 1, mapping[-1].landed, mapping, digest(93))
    return r.record_delivery(reserved, handle(1), 1, delivery), delivery


def completion_row(width: int) -> int:
    """Bytes one push-check completion row of this handle width adds to the target record."""
    return len(c._canonical(c._data(r.Completion("f" * width, digest(70), push_checks_digest=digest(71))))) + 1


def completion_receipt_growth(width: int) -> int:
    """Bytes the same row grows by once it carries its receipt."""
    pending = r.Completion("f" * width, digest(70), push_checks_digest=digest(71))
    return len(c._canonical(c._data(replace(pending, receipt_digest=digest(72))))) - len(
        c._canonical(c._data(pending)))


def test_completion_byte_limit_refuses_with_completion_capacity_before_any_record_size_error() -> None:
    state, delivery = delivered_state()
    # Every historical row is written by the production transition; no limit is patched.
    admitted = 0
    with pytest.raises(c.Conflict, match="^completion_capacity$"):
        while True:
            state = r.record_push_checks(state, handle(1000 + admitted), digest(70), digest(71))
            admitted += 1
    # The record's own byte limit binds first, so the 256-row cap is never reached.
    assert admitted < 256 and len(state.target.completions) == admitted
    free = c.TARGET_LIMIT - len(c._canonical(c._data(state.target)))
    assert free < completion_row(32)
    for refuse in (lambda: r.record_push_checks(state, handle(1), c.identity(delivery), digest(71)),
                   lambda: r.record_push_check_failure(state, handle(1), c.identity(delivery), digest(88))):
        with pytest.raises(c.Conflict, match="^completion_capacity$"):
            refuse()
    assert [row.ticket_handle for row in state.target.completions] == [handle(1000 + n) for n in range(admitted)]


def test_push_check_row_is_admitted_only_with_room_left_for_its_receipt() -> None:
    state, delivery = delivered_state()
    free = c.TARGET_LIMIT - len(c._canonical(c._data(state.target)))
    wide, narrow, receipt = completion_row(64), completion_row(16), completion_receipt_growth(16)
    # Narrow the last fillers so the remaining space fits one more push-check row, but not its receipt.
    count, narrowed = free // wide, 0
    while free - wide * count + (wide - narrow) * narrowed < narrow:
        narrowed += 1
    for n in range(count):
        state = r.record_push_checks(state, f"{1000 + n:0{64 if n < count - narrowed else 16}x}", digest(70), digest(71))
    free = c.TARGET_LIMIT - len(c._canonical(c._data(state.target)))
    assert narrow <= free < narrow + receipt
    # The row fits by bytes; it is refused because its receipt could never be written.
    with pytest.raises(c.Conflict, match="^completion_capacity$"):
        r.record_push_checks(state, "e" * 16, c.identity(delivery), digest(71))
    assert len(state.target.completions) == count


def test_delivered_push_check_failure_is_durable_and_bound_to_delivery() -> None:
    state = qualified()
    reserved = r.reserve_native(with_turn(state), handle(1), 1, "merge", handle(501), invocation(),
                                qualification=qualification(state))
    ticket = reserved.ticket(handle(1))
    assert ticket.candidate is not None and ticket.projection is not None
    mapping = tuple(c.CommitPair(pair.landed, oid(100 + n)) for n, pair in enumerate(ticket.projection.mapping))
    delivery = r.Delivery(handle(501), invocation(), c.identity(ticket.candidate),
                          c.identity(ticket.projection), 1, mapping[-1].landed, mapping, digest(93))
    delivered = r.record_delivery(reserved, handle(1), 1, delivery)
    failed = r.record_push_check_failure(delivered, handle(1), c.identity(delivery), digest(88))
    entry = failed.target.completions[0]
    assert entry.ticket_handle == handle(1) and entry.delivery_digest == c.identity(delivery)
    assert entry.failure_digest == digest(88) and entry.receipt_digest is None
    assert r.record_push_check_failure(failed, handle(1), c.identity(delivery), digest(88)) == failed
    replay = r.build_append(delivered, failed, oid(1000), "integration-state", handle(997))
    assert replay.state.target.completions == failed.target.completions


def test_tracked_turn_transitions_use_dedicated_action_kinds() -> None:
    state = preparing()
    ticket = state.ticket(handle(1))
    owner = r.exclusion_owner("turn", ticket.handle, digest(61), digest(62), digest(63))
    confirmed = r.confirm_tracked_turn(state, ticket.handle, "task", "main", ticket.current_head,
                                       ticket.base or oid(900), owner, now=1000)
    assert confirmed.action is not None and confirmed.action.kind == "turn_confirm"
    announced = r.announce_tracked_ci_state(confirmed, ticket.handle, head=ticket.current_head,
                                            run_id=77, now=1100)
    assert announced.action is not None and announced.action.kind == "turn_ci"
    renewed = r.renew_tracked_turn_state(announced, ticket.handle, now=1200)
    assert renewed.action is not None and renewed.action.kind == "turn_renew"
    closed = r.close_tracked_turn_state(renewed, ticket.handle, outcome="hold released", now=1300)
    assert closed.action is not None and closed.action.kind == "turn_close"
    for before, after in ((confirmed, announced), (announced, renewed), (renewed, closed)):
        replay = r.build_append(confirmed, confirmed, oid(1000), "integration-state", handle(998))
        assert replay.state.turns == confirmed.turns
        assert r.build_append(before, after, oid(1000), "integration-state", handle(999)).state.turns == after.turns


def test_reserve_native_without_exclusion_refs_still_requires_turn() -> None:
    with pytest.raises(c.Conflict, match="tracked_turn_required"):
        r.reserve_native(preparing(), handle(1), 1, "refresh", "a" * 32, invocation(1),
                         retention_digest=digest(30))
    with pytest.raises(c.Conflict, match="tracked_turn_required"):
        r.reserve_native(qualified(), handle(1), 1, "merge", "b" * 32, invocation(1),
                         qualification=qualification(qualified()))
    turned = r.reserve_native(with_turn(preparing()), handle(1), 1, "refresh", "c" * 32, invocation(1),
                              retention_digest=digest(30))
    reservation = turned.ticket(handle(1)).reservation
    assert reservation is not None and tuple(reservation.refs) == TURN_REFS


def test_reserve_native_replay_does_not_use_wall_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    state = preparing()
    ticket = state.ticket(handle(1))
    owner = r.exclusion_owner("turn", ticket.handle, digest(61), digest(62), digest(63))
    confirmed = r.confirm_tracked_turn(state, ticket.handle, "task", "main", ticket.current_head,
                                       ticket.base or oid(900), owner, now=1000)
    reserved = r.reserve_native(confirmed, ticket.handle, 1, "refresh", "a" * 32, invocation(1),
                                retention_digest=digest(30), exclusion_refs=TURN_REFS, now=1000)
    monkeypatch.setattr(r.time, "time", lambda: 99999)
    replay = r.build_append(confirmed, reserved, oid(1000), "integration-state", handle(999))
    assert replay.state.ticket(handle(1)).reservation is not None
