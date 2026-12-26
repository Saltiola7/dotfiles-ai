"""Version-two extension of the coordinator ledger engine.

These records and pure transitions prove structural custody only. Authenticated
admission, native replay, policy and actual side effects belong to qualified ports.
Version-one records and their codecs remain in :mod:`core` without reinterpretation.
"""
from __future__ import annotations

import base64
import contextlib
from contextvars import ContextVar
from dataclasses import asdict, dataclass, fields, is_dataclass, replace
from enum import StrEnum
import json
import hashlib
import time
from collections.abc import Generator, Mapping
from typing import TypeAlias, cast

from . import core as c

Invalid = c.Invalid
Conflict = c.Conflict
Unavailable = c.Unavailable
Ambiguous = c.Ambiguous
identity = c.identity
MAX_TICKETS = c.MAX_TICKETS
MAX_ARCHIVE_CONTEXT = 32


def requester_digest(repository: str, requester_id: int) -> str:
    """Stable native identity binding; never proof of private validation by itself."""
    c._repository(repository)
    c._integer(requester_id)
    return hashlib.sha256(c._canonical({"repository": repository, "requester_id": requester_id})).hexdigest()


def _version(value: object) -> None:
    c._require(type(value) is int and value == 2, "unsupported_version")


def _full_ref(ref: str) -> None:
    c._require(type(ref) is str and len(ref) <= 300 and ref.startswith("refs/heads/"), "invalid_exclusion_ref")
    c._branch(ref[len("refs/heads/"):])


def full_ref(value: str) -> str:
    c._require(type(value) is str and 0 < len(value) <= 300, "invalid_exclusion_ref")
    ref = value if value.startswith("refs/heads/") else "refs/heads/" + value
    _full_ref(ref)
    return ref


def turn_exclusion_refs(head_ref: str, base_ref: str) -> tuple[str, str]:
    head, base = full_ref(head_ref), full_ref(base_ref)
    c._require(head != base, "exclusion_visibility_missing")
    return (head, base) if head < base else (base, head)


EXCLUSION_ROLES = frozenset({"freeze", "turn", "publication", "repair"})


def exclusion_owner(role: str, subject: str, enrollment_digest: str, policy_digest: str,
                    authority_digest: str) -> str:
    """Bind an exclusion owner to its role, immutable subject and live authority."""
    c._require(role in EXCLUSION_ROLES, "exclusion_owner_role")
    subject = c._text(subject)
    c._require(len(subject) <= 256, "exclusion_owner_subject")
    for value in (enrollment_digest, policy_digest, authority_digest):
        c._digest(value)
    return hashlib.sha256(c._canonical({"schema_version": 1, "kind": "exclusion_owner",
                                        "role": role, "subject": subject,
                                        "enrollment": enrollment_digest,
                                        "policy": policy_digest,
                                        "authority": authority_digest})).hexdigest()


def _reservation_refs(refs: object) -> tuple[str, ...]:
    c._require(type(refs) in (tuple, list), "invalid_exclusion_refs")
    raw = cast(tuple[object, ...] | list[object], refs)
    items = tuple(str(ref) if type(ref) is str else ref for ref in raw)
    c._require(len(items) <= 256 and all(type(ref) is str for ref in items), "invalid_exclusion_refs")
    refs_text = cast(tuple[str, ...], items)
    for ref in refs_text:
        _full_ref(ref)
    c._require(len(set(refs_text)) == len(refs_text) and refs_text == tuple(sorted(refs_text)),
               "exclusion_refs_order")
    return refs_text


def _complete_turn_refs(refs: object) -> bool:
    if type(refs) not in (tuple, list):
        return False
    raw = cast(tuple[object, ...] | list[object], refs)
    items = tuple(raw)
    if len(items) != 2 or any(type(ref) is not str for ref in items):
        return False
    selected = cast(tuple[str, str], items)
    return selected == tuple(sorted(set(selected)))


@dataclass(frozen=True, slots=True)
class SourceEntry:
    oid: str
    kind: str
    gates: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        c._oid(self.oid)
        c._require(self.kind in {"phase", "discovery_import", "wrapper"}, "source_kind")
        c._tuple(self.gates, str, 11)
        known = {"domain", "behavior", "spec", "contract", "test_driven_implementation", "refactor",
                 "review_integrate", "release", "deploy", "operate", "maintain_retire"}
        c._require(len(set(self.gates)) == len(self.gates) and set(self.gates) <= known, "source_gates")
        c._require((self.kind == "phase") == bool(self.gates), "source_gates")


@dataclass(frozen=True, slots=True)
class SourceSeries:
    repository: str
    pr_number: int
    base: str
    head: str
    entries: tuple[SourceEntry, ...]
    authority_digest: str
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._repository(self.repository)
        c._integer(self.pr_number)
        c._oid(self.base)
        c._oid(self.head)
        c._digest(self.authority_digest)
        c._tuple(self.entries, SourceEntry, 1024, 1)
        c._oids(tuple(entry.oid for entry in self.entries), 1024, 1)
        c._require(self.head == self.entries[-1].oid and self.base not in {entry.oid for entry in self.entries}, "source_interval")
        c._require(all(len(entry.oid) == len(self.base) == len(self.head) for entry in self.entries), "mixed_oid_formats")
        c._require(any(entry.kind == "phase" for entry in self.entries), "source_phase_missing")
        c._size(self)


@dataclass(frozen=True, slots=True)
class Projection:
    source_digest: str
    base: str
    head: str
    mapping: tuple[c.CommitPair, ...]
    receipt_digest: str
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._digest(self.source_digest)
        c._digest(self.receipt_digest)
        c._oid(self.base)
        c._oid(self.head)
        c._tuple(self.mapping, c.CommitPair, 1024, 1)
        c._oids(tuple(pair.original for pair in self.mapping), 1024, 1)
        c._oids(tuple(pair.landed for pair in self.mapping), 1024, 1)
        c._require(self.head == self.mapping[-1].landed and self.base not in {pair.landed for pair in self.mapping}
                   and all(len(pair.original) == len(self.head) == len(self.base) for pair in self.mapping),
                   "projection_interval")
        c._size(self)


def _projection(source: SourceSeries, value: Projection) -> None:
    c._require(type(value) is Projection and value.source_digest == identity(source)
               and tuple(pair.original for pair in value.mapping) == tuple(entry.oid for entry in source.entries),
               "projection_binding")


@dataclass(frozen=True, slots=True)
class Candidate:
    generation: int
    source_digest: str
    projection_digest: str
    head: str
    base: str
    tested_oid: str
    tested_parents: tuple[str, ...]
    tree: str
    plan_digest: str
    policy_digest: str
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._digest(self.projection_digest)
        # Share v1's supported object formats and candidate/check primitives.
        c.Candidate(self.generation, self.source_digest, self.head, self.base, self.tested_oid,
                    self.tested_parents, self.tree, self.plan_digest, self.policy_digest)
        c._size(self)


@dataclass(frozen=True, slots=True)
class Invocation:
    run_id: int
    attempt: int
    invocation_id: str
    workflow_digest: str

    def __post_init__(self) -> None:
        c._integer(self.run_id)
        c._integer(self.attempt)
        c._handle(self.invocation_id)
        c._digest(self.workflow_digest)


@dataclass(frozen=True, slots=True)
class OperatorInvocation:
    requester_id: int
    invocation_id: str
    custody_digest: str
    scope_digest: str
    kind: str = "operator"
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._require(self.kind == "operator", "operator_kind")
        c._integer(self.requester_id)
        c._handle(self.invocation_id)
        c._digest(self.custody_digest)
        c._digest(self.scope_digest)


InvocationIdentity: TypeAlias = Invocation | OperatorInvocation


@dataclass(frozen=True, slots=True)
class RefreshAdoption:
    """Explicit source-bound adoption of an existing PR for one refresh reservation."""

    pr_number: int
    reviewed_state: str
    source_digest: str
    expected_head: str
    observed_base: str
    policy_digest: str
    generation: int
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._integer(self.pr_number)
        c._require(self.reviewed_state in {"draft", "ready"}, "refresh_adoption_state")
        c._digest(self.source_digest)
        c._oid(self.expected_head)
        c._oid(self.observed_base)
        c._require(len(self.expected_head) == len(self.observed_base), "mixed_oid_formats")
        c._digest(self.policy_digest)
        c._integer(self.generation)
        c._size(self)


@dataclass(frozen=True, slots=True)
class NativeReservation:
    kind: str
    operation_id: str
    invocation: InvocationIdentity
    generation: int
    subject_digest: str
    expected_head: str
    expected_base: str
    retention_digest: str | None = None
    uncertain: bool = False
    schema_version: int = 2
    refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._require(self.kind in {"refresh", "merge"}, "mutation_kind")
        c._handle(self.operation_id)
        c._require(type(self.invocation) in {Invocation, OperatorInvocation}, "native_invocation")
        c._integer(self.generation)
        c._digest(self.subject_digest)
        c._oid(self.expected_head)
        c._oid(self.expected_base)
        c._require(len(self.expected_head) == len(self.expected_base), "mixed_oid_formats")
        c._require(type(self.uncertain) is bool, "invalid_uncertainty")
        object.__setattr__(self, "refs", list(_reservation_refs(self.refs)))
        if self.kind == "refresh":
            c._digest(self.retention_digest)
        else:
            c._require(self.retention_digest is None, "merge_retention")


@dataclass(frozen=True, slots=True)
class RefreshResult:
    operation_id: str
    invocation: InvocationIdentity
    subject_digest: str
    projection: Projection
    receipt_digest: str
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._handle(self.operation_id)
        c._require(type(self.invocation) in {Invocation, OperatorInvocation} and type(self.projection) is Projection)
        c._digest(self.subject_digest)
        c._digest(self.receipt_digest)
        c._size(self)


@dataclass(frozen=True, slots=True)
class FreshnessResult:
    """Positive maintenance result: fresh exact candidate, never delivery or inclusion."""

    candidate_digest: str
    qualification_digest: str
    head: str
    base: str
    plan_digest: str
    policy_digest: str
    generation: int
    receipt_digest: str
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        for value in (self.candidate_digest, self.qualification_digest, self.plan_digest,
                      self.policy_digest, self.receipt_digest):
            c._digest(value)
        c._oid(self.head)
        c._oid(self.base)
        c._require(len(self.head) == len(self.base), "mixed_oid_formats")
        c._integer(self.generation)
        c._size(self)


@dataclass(frozen=True, slots=True)
class NoEffect:
    operation_id: str
    invocation: InvocationIdentity
    subject_digest: str
    receipt_digest: str
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._handle(self.operation_id)
        c._require(type(self.invocation) in {Invocation, OperatorInvocation})
        c._digest(self.subject_digest)
        c._digest(self.receipt_digest)


@dataclass(frozen=True, slots=True)
class Delivery:
    operation_id: str
    invocation: InvocationIdentity
    candidate_digest: str
    projection_digest: str
    pr_number: int
    merge_oid: str
    mapping: tuple[c.CommitPair, ...]
    receipt_digest: str
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._handle(self.operation_id)
        c._require(type(self.invocation) in {Invocation, OperatorInvocation})
        for value in (self.candidate_digest, self.projection_digest, self.receipt_digest):
            c._digest(value)
        c._integer(self.pr_number)
        c._oid(self.merge_oid)
        c._tuple(self.mapping, c.CommitPair, 1024, 1)
        c._oids(tuple(pair.original for pair in self.mapping), 1024, 1)
        c._oids(tuple(pair.landed for pair in self.mapping), 1024, 1)
        c._require(self.merge_oid == self.mapping[-1].landed
                   and all(len(pair.landed) == len(self.merge_oid) for pair in self.mapping), "delivery_interval")
        c._size(self)


class State(StrEnum):
    REQUESTED = "requested"  # Transient producer value; never persisted before admission.
    QUEUED = "queued"
    PREPARING = "preparing"
    QUALIFYING = "qualifying"
    AWAITING_OPERATOR = "awaiting_operator"
    MUTATION_UNCERTAIN = "mutation_uncertain"
    REPAIR_PENDING = "repair_pending"
    DELIVERED = "delivered"
    FRESH = "fresh"
    FAILED = "failed"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


TERMINAL = frozenset({State.DELIVERED, State.FRESH, State.FAILED, State.REJECTED, State.SUPERSEDED})
ACTIVE = frozenset({State.PREPARING, State.QUALIFYING, State.AWAITING_OPERATOR, State.MUTATION_UNCERTAIN})


@dataclass(frozen=True, slots=True)
class ValidationRepair:
    """Authenticated no-code correction; carries no source or projection authority."""
    original_handle: str
    expected_generation: int
    failure_digest: str
    correction_digest: str
    kind: str = "validation_repair"
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._require(self.kind == "validation_repair", "validation_repair_kind")
        c._handle(self.original_handle)
        c._integer(self.expected_generation)
        c._digest(self.failure_digest)
        c._digest(self.correction_digest)
        c._size(self)


def validation_repair_handle(request: ValidationRepair) -> str:
    c._require(type(request) is ValidationRepair, "validation_repair_type")
    return identity(request)[:32]


TRACKED_TURN_HOLD_SECONDS = 90 * 60
TRACKED_TURN_MAX_RENEWALS = 1


@dataclass(frozen=True, slots=True)
class TrackedTurn:
    """One bounded tracker turn hold; it never grants a write or releases effects."""

    handle: str
    generation: int
    owner: str
    head_ref: str
    base_ref: str
    head: str
    base: str
    state: str = "refreshing"
    started_at: int = 0
    expires_at: int = 0
    renewals: int = 0
    run_id: int | None = None
    merge_oid: str | None = None
    updated_at: int | None = None
    schema_version: int = 2

    @property
    def refs(self) -> tuple[str, str]:
        return turn_exclusion_refs(self.head_ref, self.base_ref)

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._handle(self.handle)
        c._integer(self.generation)
        c._digest(self.owner)
        c._oid(self.head)
        c._oid(self.base)
        c._require(len(self.head) == len(self.base), "mixed_oid_formats")
        refs = turn_exclusion_refs(self.head_ref, self.base_ref)
        c._require(self.head_ref in refs and self.base_ref in refs, "exclusion_refs_order")
        c._require(self.state in {"refreshing", "CI running", "landed", "hold released"}, "tracked_turn_state")
        c._require(type(self.started_at) is int and self.started_at >= 0
                   and type(self.expires_at) is int and self.expires_at > self.started_at,
                   "tracked_turn_hold")
        c._require(type(self.renewals) is int and 0 <= self.renewals <= TRACKED_TURN_MAX_RENEWALS,
                   "tracked_turn_renewal")
        c._require(self.expires_at <= self.started_at + (1 + self.renewals) * TRACKED_TURN_HOLD_SECONDS,
                   "tracked_turn_hold")
        if self.run_id is not None:
            c._integer(self.run_id)
        if self.merge_oid is not None:
            c._oid(self.merge_oid)
        if self.updated_at is not None:
            c._require(type(self.updated_at) is int and self.updated_at >= 0, "tracked_turn_hold")
        if self.state == "CI running":
            c._require(self.run_id is not None, "tracked_turn_run")
        if self.state == "landed":
            c._require(self.merge_oid is not None, "tracked_turn_merge")
        if self.state == "hold released":
            c._require(self.merge_oid is None, "tracked_turn_merge")


def begin_tracked_turn(handle: str, generation: int, owner: str, head_ref: str, base_ref: str,
                       head: str, base: str, *, now: int) -> TrackedTurn:
    c._require(type(now) is int and now >= 0, "tracked_turn_hold")
    return TrackedTurn(handle, generation, owner, full_ref(head_ref), full_ref(base_ref), head, base,
                       "refreshing", now, now + TRACKED_TURN_HOLD_SECONDS)


def announce_tracked_ci(turn: TrackedTurn, *, head: str, run_id: int, now: int) -> TrackedTurn:
    c._require(type(turn) is TrackedTurn and type(now) is int and now >= 0, "tracked_turn_binding")
    c._oid(head)
    c._integer(run_id)
    if turn.state in {"landed", "hold released"}:
        raise Conflict("turn_closed")
    if turn.state != "refreshing":
        raise Conflict("tracked_turn_state")
    if now >= turn.expires_at:
        raise Conflict("turn_hold_expired")
    if head != turn.head:
        raise Conflict("tracked_turn_head_changed")
    return replace(turn, state="CI running", run_id=run_id, updated_at=now)


def renew_tracked_turn(turn: TrackedTurn, *, now: int) -> TrackedTurn:
    c._require(type(turn) is TrackedTurn and type(now) is int and now >= 0, "tracked_turn_binding")
    if turn.state in {"landed", "hold released"}:
        raise Conflict("turn_closed")
    if now >= turn.expires_at:
        raise Conflict("turn_hold_expired")
    if turn.renewals >= TRACKED_TURN_MAX_RENEWALS:
        raise Conflict("turn_renewal_exhausted")
    return replace(turn, renewals=turn.renewals + 1, expires_at=turn.expires_at + TRACKED_TURN_HOLD_SECONDS,
                   updated_at=now)


def close_tracked_turn(turn: TrackedTurn, *, outcome: str, settled: bool = True,
                       merge_oid: str | None = None, now: int | None = None,
                       reason: str = "settled") -> TrackedTurn:
    c._require(type(turn) is TrackedTurn and type(settled) is bool, "tracked_turn_binding")
    if now is not None:
        c._require(type(now) is int and now >= 0, "tracked_turn_hold")
    c._require(type(reason) is str and 0 < len(reason) <= 64
               and all(32 <= ord(ch) < 127 for ch in reason), "tracked_turn_close_reason")
    if outcome not in {"landed", "hold released"}:
        raise Invalid("tracked_turn_outcome")
    if turn.state in {"landed", "hold released"}:
        raise Conflict("turn_closed")
    if not settled:
        raise Conflict("turn_effect_unsettled")
    if outcome == "landed":
        if turn.state not in {"refreshing", "CI running"}:
            raise Conflict("tracked_turn_state")
        c._oid(merge_oid)
        return replace(turn, state="landed", merge_oid=merge_oid, updated_at=now)
    if merge_oid is not None:
        raise Conflict("tracked_turn_merge")
    return replace(turn, state="hold released", updated_at=now)


@dataclass(frozen=True, slots=True)
class Ticket:
    handle: str
    obligation_handle: str
    source: SourceSeries
    requester_digest: str
    predecessor: str | None = None
    state: State = State.REQUESTED
    sequence: int | None = None
    generation: int = 0
    base: str | None = None
    plan_digest: str | None = None
    projection: Projection | None = None
    candidate: Candidate | None = None
    qualification: c.Qualification | None = None
    reservation: NativeReservation | None = None
    delivery: Delivery | None = None
    failure_digest: str | None = None
    admission_digest: str | None = None
    repair_authorization_digest: str | None = None
    reconciliations: tuple[NoEffect, ...] = ()
    refresh_results: tuple[RefreshResult, ...] = ()
    delivery_mode: str = "ordinary"
    guarded_refresh: bool = False
    schema_version: int = 2
    operation: str = "merge"
    refresh_adoption: RefreshAdoption | None = None
    freshness: FreshnessResult | None = None
    operation_version: int = 1

    @property
    def current_head(self) -> str:
        return self.projection.head if self.projection is not None else self.source.head

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._handle(self.handle)
        c._handle(self.obligation_handle)
        c._require(type(self.source) is SourceSeries and type(self.state) is State)
        c._digest(self.requester_digest)
        c._require(self.delivery_mode in {"ordinary", "admin"} and type(self.guarded_refresh) is bool,
                   "task_delivery_permission")
        c._require(self.operation in {"merge", "refresh_only"}, "task_operation")
        c._require(type(self.operation_version) is int and self.operation_version == 1, "task_operation_version")
        if self.operation == "refresh_only":
            c._require(self.delivery_mode == "ordinary" and self.predecessor is None, "refresh_only_scope")
        if self.refresh_adoption is not None:
            c._require(type(self.refresh_adoption) is RefreshAdoption
                       and self.operation == "refresh_only"
                       and self.refresh_adoption.pr_number == self.source.pr_number
                       and self.refresh_adoption.source_digest == identity(self.source)
                       and self.refresh_adoption.expected_head == self.source.head,
                       "refresh_adoption_binding")
        if self.predecessor is not None:
            c._handle(self.predecessor)
            c._require(self.predecessor != self.handle, "revision_cycle")
        for value in (self.plan_digest, self.failure_digest, self.admission_digest, self.repair_authorization_digest):
            if value is not None:
                c._digest(value)
        c._integer(self.generation, 0)
        if self.sequence is not None:
            c._integer(self.sequence)
        if self.base is not None:
            c._oid(self.base)
            c._require(len(self.base) == len(self.source.head), "mixed_oid_formats")
        if self.projection is not None:
            _projection(self.source, self.projection)
        c._tuple(self.reconciliations, NoEffect, 512)
        c._tuple(self.refresh_results, RefreshResult, 512)
        operations = [proof.operation_id for proof in (*self.reconciliations, *self.refresh_results)]
        c._require(len(set(operations)) == len(operations), "operation_reused")
        for result in self.refresh_results:
            _projection(self.source, result.projection)
        if self.candidate is not None:
            c._require(type(self.candidate) is Candidate and self.projection is not None)
            assert self.projection is not None
            c._require(self.candidate.generation == self.generation
                       and self.candidate.source_digest == identity(self.source)
                       and self.candidate.projection_digest == identity(self.projection)
                       and self.candidate.head == self.projection.head
                       and self.candidate.base == self.base == self.projection.base
                       and self.candidate.plan_digest == self.plan_digest, "candidate_binding")
        if self.qualification is not None:
            c._require(type(self.qualification) is c.Qualification and self.candidate is not None)
            assert self.candidate is not None
            c._require(self.qualification.candidate_digest == identity(self.candidate)
                       and self.qualification.plan_digest == self.candidate.plan_digest
                       and self.qualification.policy_digest == self.candidate.policy_digest
                       and all(item.subject_oid in {self.candidate.head, self.candidate.tested_oid}
                               for item in self.qualification.evidence), "qualification_binding")
        if self.reservation is not None:
            c._require(type(self.reservation) is NativeReservation
                       and self.reservation.generation == self.generation
                       and self.reservation.expected_head == self.current_head
                       and self.reservation.expected_base == self.base
                       and self.reservation.operation_id not in operations, "reservation_binding")
            c._require(self.reservation.uncertain == (self.state == State.MUTATION_UNCERTAIN), "uncertain_binding")
            c._require(self.state in {State.PREPARING, State.QUALIFYING, State.MUTATION_UNCERTAIN})
            if self.reservation.kind == "merge":
                c._require(self.candidate is not None and self.qualification is not None
                           and self.reservation.subject_digest == identity(self.candidate), "merge_binding")
            else:
                c._require(self.candidate is None and self.qualification is None, "refresh_binding")
        if self.delivery is not None:
            c._require(type(self.delivery) is Delivery and self.candidate is not None
                       and self.qualification is not None and self.projection is not None)
            assert self.candidate is not None and self.projection is not None
            c._require(self.delivery.candidate_digest == identity(self.candidate)
                       and self.delivery.projection_digest == identity(self.projection)
                       and self.delivery.pr_number == self.source.pr_number
                       and tuple(pair.original for pair in self.delivery.mapping)
                       == tuple(pair.landed for pair in self.projection.mapping), "delivery_binding")
        c._require((self.delivery is not None) == (self.state == State.DELIVERED), "delivery_state")
        if self.operation == "refresh_only":
            c._require(self.delivery is None and self.state != State.DELIVERED, "refresh_only_delivery")
        if self.state == State.FRESH:
            c._require(self.operation == "refresh_only" and self.freshness is not None
                       and self.candidate is not None and self.qualification is not None
                       and self.projection is not None and self.reservation is None
                       and self.delivery is None, "freshness_binding")
            assert self.freshness is not None and self.candidate is not None and self.qualification is not None
            assert self.projection is not None
            c._require(self.freshness.candidate_digest == identity(self.candidate)
                       and self.freshness.qualification_digest == identity(self.qualification)
                       and self.freshness.head == self.projection.head
                       and self.freshness.base == self.base == self.projection.base
                       and self.freshness.plan_digest == self.candidate.plan_digest
                       and self.freshness.policy_digest == self.candidate.policy_digest
                       and self.freshness.generation == self.generation, "freshness_binding")
        else:
            c._require(self.freshness is None, "freshness_state")
        if self.state == State.FAILED:
            c._require(self.operation == "refresh_only" and self.failure_digest is not None
                       and self.delivery is None and self.reservation is None
                       and self.qualification is None and self.freshness is None, "maintenance_failure_binding")
        if self.state == State.REQUESTED:
            c._require(self.sequence is None and self.generation == 0 and self.base is None
                       and self.plan_digest is None and self.candidate is None and self.qualification is None
                       and self.reservation is None and self.admission_digest is None
                       and self.failure_digest is None and self.projection is None
                       and self.repair_authorization_digest is None and not operations, "unadmitted_state")
        else:
            c._require(self.sequence is not None and self.admission_digest is not None, "admitted_state")
        if self.state in ACTIVE:
            c._require(self.generation > 0 and self.base is not None and self.plan_digest is not None)
        if self.state == State.QUEUED:
            c._require(self.candidate is None and self.qualification is None and self.reservation is None)
        if self.state == State.PREPARING:
            c._require(self.candidate is None and self.qualification is None)
        if self.state == State.QUALIFYING:
            c._require(self.candidate is not None)
        if self.state == State.MUTATION_UNCERTAIN:
            c._require(self.reservation is not None)
        if self.state not in ACTIVE and self.state not in {State.DELIVERED, State.FRESH}:
            c._require(self.reservation is None and self.qualification is None)
        if self.state in {State.REPAIR_PENDING, State.REJECTED, State.FAILED}:
            c._require(self.failure_digest is not None)
        c._size(self)


@dataclass(frozen=True, slots=True)
class Obligation:
    handle: str
    current_ticket: str
    grant_digest: str
    repair_count: int = 0
    revision_count: int = 1
    repair_owner: str | None = None
    archive_ticket: str | None = None
    archive_tip: str | None = None
    schema_version: int = 2
    repair_ceiling: int = 1

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._handle(self.handle)
        c._handle(self.current_ticket)
        c._digest(self.grant_digest)
        c._integer(self.repair_count, 0)
        c._integer(self.revision_count)
        c._require(type(self.repair_ceiling) is int and 0 <= self.repair_ceiling <= c.MAX_INTEGER,
                   "repair_ceiling")
        c._require(self.revision_count <= self.repair_count + 1, "repair_accounting")
        if self.repair_owner is not None:
            c._digest(self.repair_owner)
            c._require(self.repair_count > 0, "repair_accounting")
        c._require((self.archive_ticket is None) == (self.archive_tip is None), "archive_pointer")
        if self.archive_ticket is not None:
            c._handle(self.archive_ticket)
            c._digest(self.archive_tip)
        c._size(self)


@dataclass(frozen=True, slots=True)
class ExclusionClaim:
    """Shared exclusion claim for a full ref domain owned by one external writer."""

    owner: str
    repository: str
    refs: tuple[str, ...]
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._digest(self.owner)
        c._repository(self.repository)
        c._tuple(self.refs, str, 256, 1)
        _reservation_refs(self.refs)
        c._size(self)


@dataclass(frozen=True, slots=True)
class Completion:
    ticket_handle: str
    delivery_digest: str
    push_checks_digest: str | None = None
    receipt_digest: str | None = None
    failure_digest: str | None = None
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._handle(self.ticket_handle)
        c._digest(self.delivery_digest)
        if self.push_checks_digest is not None:
            c._digest(self.push_checks_digest)
        if self.receipt_digest is not None:
            c._digest(self.receipt_digest)
            c._require(self.push_checks_digest is not None and self.failure_digest is None,
                       "completion_binding")
        if self.failure_digest is not None:
            c._digest(self.failure_digest)
            c._require(self.receipt_digest is None, "completion_binding")


@dataclass(frozen=True, slots=True)
class Target:
    repository: str
    default_branch: str
    root_oid: str
    policy_digest: str
    generation: int = 0
    next_sequence: int = 1
    queue: tuple[str, ...] = ()
    active: str | None = None
    retained_count: int = 0
    last_operation: str | None = None
    schema_version: int = 2
    exclusions: tuple[ExclusionClaim, ...] = ()
    completions: tuple[Completion, ...] = ()

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c.Target(self.repository, self.default_branch, self.root_oid, self.policy_digest,
                 self.generation, self.next_sequence, self.queue, self.active,
                 self.retained_count, self.last_operation)
        c._require(type(self.retained_count) is int and self.retained_count <= MAX_TICKETS, "ticket_count_limit")
        c._tuple(self.exclusions, ExclusionClaim, 256)
        c._require(all(claim.repository == self.repository for claim in self.exclusions), "exclusion_repository")
        c._require(len({claim.owner for claim in self.exclusions}) == len(self.exclusions), "exclusion_owner")
        claimed = [ref for claim in self.exclusions for ref in claim.refs]
        c._require(len(claimed) == len(set(claimed)), "exclusion_overlap")
        c._tuple(self.completions, Completion, 256)
        c._require(len({entry.ticket_handle for entry in self.completions}) == len(self.completions),
                   "completion_duplicate")
        c._size(self, c.TARGET_LIMIT)


@dataclass(frozen=True, slots=True)
class Archive:
    ticket: Ticket
    previous_ticket: str | None = None
    previous_digest: str | None = None
    schema_version: int = 2

    def __post_init__(self) -> None:
        _version(self.schema_version)
        c._require(type(self.ticket) is Ticket and self.ticket.state in TERMINAL
                   and self.ticket.reservation is None, "archive_state")
        c._require((self.previous_ticket is None) == (self.previous_digest is None), "archive_pointer")
        if self.previous_ticket is not None:
            c._handle(self.previous_ticket)
            c._digest(self.previous_digest)
            c._require(self.previous_ticket != self.ticket.handle, "archive_cycle")
        c._size(self)


@dataclass(frozen=True, slots=True)
class _Action:
    kind: str
    args: tuple[object, ...]


@dataclass(frozen=True, slots=True)
class RuntimeSnapshot:
    target: Target
    tickets: tuple[Ticket, ...]
    obligations: tuple[Obligation, ...]
    archives: tuple[Archive, ...] = ()
    action: _Action | None = None
    turns: tuple[TrackedTurn, ...] = ()

    def __post_init__(self) -> None:
        c._require(type(self.target) is Target)
        c._tuple(self.tickets, Ticket, MAX_TICKETS)
        c._tuple(self.obligations, Obligation, MAX_TICKETS + MAX_ARCHIVE_CONTEXT)
        c._tuple(self.archives, Archive, MAX_ARCHIVE_CONTEXT)
        c._tuple(self.turns, TrackedTurn, MAX_TICKETS + MAX_ARCHIVE_CONTEXT)
        c._require(len({turn.handle for turn in self.turns}) == len(self.turns), "tracked_turn_duplicate")
        ticket_index = {ticket.handle: ticket for ticket in self.tickets}
        obligations = {entry.handle: entry for entry in self.obligations}
        archive_index = {entry.ticket.handle: entry for entry in self.archives}
        c._require(len(ticket_index) == len(self.tickets) and len(obligations) == len(self.obligations)
                   and len(archive_index) == len(self.archives) and not ticket_index.keys() & archive_index.keys(),
                   "duplicate_runtime_identity")
        c._require(self.target.retained_count == len(self.tickets), "ticket_inventory")
        c._require(all(ticket.source.repository == self.target.repository
                       and ticket.state != State.REQUESTED and ticket.obligation_handle in obligations
                       for ticket in self.tickets), "runtime_binding")
        for ticket in self.tickets:
            obligation = obligations[ticket.obligation_handle]
            if ticket.state != State.SUPERSEDED:
                c._require(obligation.current_ticket == ticket.handle, "obligation_current")
        c._require(set(self.target.queue) == {ticket.handle for ticket in self.tickets if ticket.state == State.QUEUED},
                   "queue_inventory")
        c._require(all(handle in ticket_index for handle in self.target.queue), "queue_inventory")
        c._require(self.target.queue == tuple(ticket.handle for ticket in sorted(
            (value for value in self.tickets if value.state == State.QUEUED), key=lambda value: value.sequence or 0)),
            "fifo_inventory")
        for obligation in self.obligations:
            if obligation.repair_owner is not None:
                current = ticket_index.get(obligation.current_ticket)
                c._require(current is not None and current.state == State.REPAIR_PENDING, "repair_owner_binding")
        active = [ticket for ticket in self.tickets if ticket.state in ACTIVE]
        c._require(len(active) <= 1 and (active[0].handle if active else None) == self.target.active, "active_inventory")
        for ticket in self.tickets:
            if ticket.reservation is not None and self.target.exclusions:
                c._require(exclusion_conflict(self, ticket.reservation) is None, "exclusion_reserved_effect")
        if active:
            current = active[0]
            c._require(current.generation == self.target.generation, "active_generation")
            if current.candidate is not None:
                c._require(current.candidate.policy_digest == self.target.policy_digest, "active_policy")
            if current.reservation is not None and current.reservation.kind == "refresh":
                c._require(current.reservation.subject_digest == _refresh_subject(current, self.target.policy_digest),
                           "refresh_subject")
        sequences = [ticket.sequence for ticket in self.tickets]
        c._require(len(set(sequences)) == len(sequences)
                   and all(value is not None and value < self.target.next_sequence for value in sequences), "sequence_inventory")
        current_prs = [ticket.source.pr_number for ticket in self.tickets if ticket.state not in TERMINAL]
        c._require(len(set(current_prs)) == len(current_prs), "duplicate_active_pr")
        if self.action is not None:
            c._require(type(self.action) is _Action, "runtime_action")

    def ticket(self, handle: str) -> Ticket:
        for ticket in self.tickets:
            if ticket.handle == handle:
                return ticket
        raise Conflict("ticket_missing")

    def lookup_ticket(self, handle: str) -> Ticket:
        for ticket in self.tickets:
            if ticket.handle == handle:
                return ticket
        for entry in self.archives:
            if entry.ticket.handle == handle:
                return entry.ticket
        raise Conflict("ticket_lookup_required")

    def obligation(self, handle: str) -> Obligation:
        for entry in self.obligations:
            if entry.handle == handle:
                return entry
        raise Conflict("obligation_missing")


def working_view(state: RuntimeSnapshot) -> RuntimeSnapshot:
    """Drop read-cache context only; never a persistence transition or deletion.

    Native readers fetch requested terminal indexes/archives directly at the same
    pinned tip. They need not load all lifetime obligations into working memory.
    """
    needed = {ticket.obligation_handle for ticket in state.tickets}
    return RuntimeSnapshot(state.target, state.tickets,
                           tuple(entry for entry in state.obligations if entry.handle in needed),
                           state.archives, turns=state.turns)


def _changed(state: RuntimeSnapshot, kind: str, args: tuple[object, ...], *,
             ticket: Ticket | None = None, target: Target | None = None,
             obligation: Obligation | None = None,
             turns: tuple[TrackedTurn, ...] | None = None) -> RuntimeSnapshot:
    tickets = state.tickets
    if ticket is not None:
        tickets = tuple(ticket if value.handle == ticket.handle else value for value in tickets)
    obligations = state.obligations
    if obligation is not None:
        obligations = tuple(obligation if value.handle == obligation.handle else value for value in obligations)
    return RuntimeSnapshot(target or state.target, tickets, obligations, state.archives,
                           _Action(kind, args), state.turns if turns is None else turns)


def _admission(state: RuntimeSnapshot, ticket: Ticket, admission: c.Admission) -> None:
    if (type(admission) is not c.Admission or (admission.source_digest, admission.requester_digest, admission.policy_digest)
            != (identity(ticket.source), ticket.requester_digest, state.target.policy_digest)):
        raise Conflict("admission_binding")


def admit_authenticated(state: RuntimeSnapshot, ticket: Ticket, obligation: Obligation,
                        admission: c.Admission) -> RuntimeSnapshot:
    """One replayable request+admission CAS; an authenticated port supplies facts."""
    c._require(type(ticket) is Ticket and type(obligation) is Obligation)
    _admission(state, ticket, admission)
    if ticket.state != State.REQUESTED or ticket.predecessor is not None:
        raise Conflict("new_request_state")
    if ticket.operation == "refresh_only":
        if (ticket.delivery_mode != "ordinary" or ticket.predecessor is not None
                or obligation.repair_count != 0 or obligation.repair_owner is not None):
            raise Conflict("refresh_only_scope")
        adoption = ticket.refresh_adoption
        if adoption is None:
            # Every refresh-only ticket carries explicit source-bound adoption: the
            # bounded ledger custody cannot prove a PR is new across other archives.
            raise Conflict("refresh_adoption_required")
        if adoption.policy_digest != state.target.policy_digest:
            raise Conflict("refresh_adoption_policy_changed")
        existing = [value for value in (*state.tickets, *(entry.ticket for entry in state.archives))
                    if value.source.repository == ticket.source.repository
                    and value.source.pr_number == ticket.source.pr_number]
        if existing and adoption.source_digest not in {identity(value.source) for value in existing}:
            raise Conflict("refresh_adoption_source_changed")
    for value in (*state.tickets, *(entry.ticket for entry in state.archives)):
        if value.handle == ticket.handle:
            if (value.source, value.requester_digest, value.obligation_handle, value.delivery_mode,
                    value.guarded_refresh, value.operation, value.refresh_adoption) != (
                    ticket.source, ticket.requester_digest, ticket.obligation_handle, ticket.delivery_mode,
                    ticket.guarded_refresh, ticket.operation, ticket.refresh_adoption):
                raise Conflict("request_identity_changed")
            current = state.obligation(ticket.obligation_handle)
            if current.grant_digest != obligation.grant_digest:
                raise Conflict("grant_changed")
            return state
    if any(entry.handle == obligation.handle for entry in state.obligations):
        raise Conflict("obligation_exists_or_lookup_required")
    if (obligation.handle != ticket.obligation_handle or obligation.current_ticket != ticket.handle
            or obligation.repair_count != 0 or obligation.revision_count != 1
            or obligation.repair_owner is not None or obligation.archive_tip is not None):
        raise Conflict("obligation_binding")
    # Keep one working slot for a repair successor until its superseded
    # predecessor is archived. Roots cannot consume this recovery headroom.
    if len(state.tickets) >= MAX_TICKETS - 1 or len(state.target.queue) >= c.MAX_QUEUE:
        raise Conflict("working_capacity")
    admitted = replace(ticket, state=State.QUEUED, sequence=state.target.next_sequence,
                       admission_digest=admission.receipt_digest)
    target = replace(state.target, retained_count=state.target.retained_count + 1,
                     next_sequence=state.target.next_sequence + 1, queue=(*state.target.queue, ticket.handle))
    return RuntimeSnapshot(target, (*state.tickets, admitted), (*state.obligations, obligation),
                           state.archives, _Action("admit", (ticket, obligation, admission)),
                           state.turns)


def _active(state: RuntimeSnapshot, handle: str, generation: int) -> Ticket:
    c._integer(generation)
    ticket = state.ticket(handle)
    if state.target.active != handle or state.target.generation != generation or ticket.generation != generation:
        raise Conflict("stale_generation")
    return ticket


def _unreserved(ticket: Ticket) -> None:
    if ticket.reservation is not None:
        raise Conflict("mutation_unresolved")


def claim(state: RuntimeSnapshot, handle: str, base: str, plan_digest: str) -> RuntimeSnapshot:
    ticket = state.ticket(handle)
    if state.target.active is not None or not state.target.queue or state.target.queue[0] != handle or ticket.state != State.QUEUED:
        raise Conflict("claim_binding")
    generation = state.target.generation + 1
    return _changed(state, "claim", (handle, base, plan_digest),
        ticket=replace(ticket, state=State.PREPARING, generation=generation, base=base,
                       plan_digest=plan_digest, candidate=None, qualification=None),
        target=replace(state.target, generation=generation, active=handle, queue=state.target.queue[1:]))


def bind_projection(state: RuntimeSnapshot, handle: str, generation: int, projection: Projection) -> RuntimeSnapshot:
    ticket = _active(state, handle, generation)
    _unreserved(ticket)
    _projection(ticket.source, projection)
    if ticket.state != State.PREPARING or projection.head != ticket.current_head or projection.base != ticket.base:
        raise Conflict("projection_requires_refresh")
    return _changed(state, "bind_projection", (handle, generation, projection), ticket=replace(ticket, projection=projection))


def bind_candidate(state: RuntimeSnapshot, handle: str, generation: int, candidate: Candidate) -> RuntimeSnapshot:
    ticket = _active(state, handle, generation)
    _unreserved(ticket)
    if (ticket.state not in {State.PREPARING, State.AWAITING_OPERATOR} or ticket.projection is None
            or candidate.generation != generation or candidate.source_digest != identity(ticket.source)
            or candidate.projection_digest != identity(ticket.projection) or candidate.head != ticket.current_head
            or candidate.base != ticket.base or candidate.policy_digest != state.target.policy_digest):
        raise Conflict("candidate_binding")
    return _changed(state, "bind_candidate", (handle, generation, candidate),
                    ticket=replace(ticket, state=State.QUALIFYING, candidate=candidate, plan_digest=candidate.plan_digest))


@dataclass(frozen=True, slots=True)
class _RefreshSubject:
    source_digest: str
    projection_digest: str | None
    head: str
    base: str | None
    plan_digest: str | None
    policy_digest: str
    generation: int


def _refresh_subject(ticket: Ticket, policy_digest: str) -> str:
    return identity(_RefreshSubject(identity(ticket.source), identity(ticket.projection) if ticket.projection else None,
                                    ticket.current_head, ticket.base, ticket.plan_digest, policy_digest, ticket.generation))


def _outcome_capacity(ticket: Ticket) -> None:
    """Reserve headroom for all effect/reconciliation envelopes before a call."""
    body = asdict(ticket)
    pairs = [{"original": entry.oid, "landed": "f" * len(entry.oid)} for entry in ticket.source.entries]
    projection = {"schema_version": 2, "source_digest": identity(ticket.source), "base": ticket.base,
                  "head": "f" * len(ticket.source.head), "mapping": pairs, "receipt_digest": "f" * 64}
    assert ticket.reservation is not None
    refresh = {"schema_version": 2, "operation_id": ticket.reservation.operation_id,
               "invocation": asdict(ticket.reservation.invocation), "subject_digest": ticket.reservation.subject_digest,
               "projection": projection, "receipt_digest": "f" * 64}
    no_effect = {key: value for key, value in refresh.items() if key != "projection"}
    delivery = {"schema_version": 2, "operation_id": ticket.reservation.operation_id,
                "invocation": asdict(ticket.reservation.invocation), "candidate_digest": "f" * 64,
                "projection_digest": "f" * 64, "pr_number": ticket.source.pr_number,
                "merge_oid": "f" * len(ticket.source.head), "mapping": pairs, "receipt_digest": "f" * 64}
    freshness = {"schema_version": 2, "candidate_digest": "f" * 64, "qualification_digest": "f" * 64,
                 "head": "f" * len(ticket.source.head), "base": "f" * len(ticket.source.head),
                 "plan_digest": "f" * 64, "policy_digest": "f" * 64, "generation": ticket.generation,
                 "receipt_digest": "f" * 64}
    possibilities = [{**body, "reconciliations": [*body["reconciliations"], no_effect]},
                     {**body, "projection": projection, "refresh_results": [*body["refresh_results"], refresh]},
                     {**body, "delivery": delivery},
                     {**body, "freshness": freshness}]
    if any(len(c._canonical(value)) > c.RECORD_LIMIT for value in possibilities):
        raise Conflict("outcome_capacity")


def reserve_native(state: RuntimeSnapshot, handle: str, generation: int, kind: str, operation_id: str,
                   invocation: InvocationIdentity, *, qualification: c.Qualification | None = None,
                   retention_digest: str | None = None,
                   exclusion_refs: tuple[str, ...] | None = None,
                   now: int | None = None, turn_owner: str | None = None) -> RuntimeSnapshot:
    ticket = _active(state, handle, generation)
    _unreserved(ticket)
    if kind == "merge" and ticket.operation != "merge":
        raise Conflict("refresh_only_never_merges")
    turn = next((row for row in state.turns if row.handle == handle), None)
    if turn is None:
        raise Conflict("tracked_turn_required")
    if turn_owner is not None and turn.owner != turn_owner:
        # The hold must be this coordinator authority's own confirmation, never another's.
        raise Conflict("tracked_turn_owner_changed")
    if exclusion_refs is None:
        refs = tuple(turn.refs)
    else:
        refs = _reservation_refs(exclusion_refs)
    if not _complete_turn_refs(refs):
        raise Conflict("exclusion_visibility_missing")
    current_clock = int(time.time()) if now is None else now
    c._require(type(current_clock) is int and current_clock >= 0, "tracked_turn_hold")
    if (turn.generation != generation or turn.refs != refs
            or turn.head != ticket.current_head or turn.base != ticket.base):
        raise Conflict("tracked_turn_binding")
    if turn.state not in {"refreshing", "CI running"}:
        raise Conflict("tracked_turn_closed")
    if current_clock >= turn.expires_at:
        raise Conflict("tracked_turn_expired")
    if state.target.exclusions:
        if not _complete_turn_refs(refs):
            raise Conflict("exclusion_visibility_missing")
        if any(set(refs) & set(claim.refs) for claim in state.target.exclusions):
            raise Conflict("exclusion_claim_overlaps")
    if any(value.operation_id == operation_id for value in (*ticket.reconciliations, *ticket.refresh_results)):
        raise Conflict("operation_id_reused")
    if len(ticket.reconciliations) >= 512 or len(ticket.refresh_results) >= 512:
        raise Conflict("native_history_capacity")
    if kind == "refresh":
        if (ticket.state != State.PREPARING or qualification is not None or retention_digest is None
                or not (ticket.guarded_refresh or ticket.operation == "refresh_only")):
            raise Conflict("refresh_binding")
        if ticket.operation == "refresh_only":
            adoption = ticket.refresh_adoption
            if adoption is None:
                raise Conflict("refresh_adoption_required")
            if (adoption.pr_number != ticket.source.pr_number
                    or adoption.source_digest != identity(ticket.source)
                    or adoption.expected_head != ticket.current_head
                    or adoption.observed_base != ticket.base
                    or adoption.policy_digest != state.target.policy_digest
                    or adoption.generation != generation):
                raise Conflict("refresh_adoption_changed")
        subject = _refresh_subject(ticket, state.target.policy_digest)
    elif kind == "merge":
        if ticket.operation != "merge":
            raise Conflict("refresh_only_never_merges")
        if ticket.state not in {State.QUALIFYING, State.AWAITING_OPERATOR} or ticket.candidate is None or qualification is None:
            raise Conflict("merge_binding")
        if (qualification.candidate_digest != identity(ticket.candidate) or qualification.plan_digest != ticket.plan_digest
                or qualification.policy_digest != state.target.policy_digest):
            raise Conflict("qualification_stale")
        subject = identity(ticket.candidate)
    else:
        raise Invalid("mutation_kind")
    assert ticket.base is not None
    reservation = NativeReservation(kind, operation_id, invocation, generation, subject, ticket.current_head,
                                    ticket.base, retention_digest, refs=refs)
    updated = replace(ticket, qualification=qualification, reservation=reservation,
                      state=State.PREPARING if kind == "refresh" else State.QUALIFYING)
    _outcome_capacity(updated)
    return _changed(state, "reserve_native", (handle, generation, kind, operation_id, invocation, qualification,
                                              retention_digest, refs, turn_owner),
                    ticket=updated)


def _exclusion_conflict_code(state: RuntimeSnapshot, reservation: NativeReservation) -> str | None:
    if not state.target.exclusions:
        return None
    if not _complete_turn_refs(tuple(reservation.refs)):
        return "exclusion_visibility_missing"
    if any(set(reservation.refs) & set(claim.refs) for claim in state.target.exclusions):
        return "exclusion_claim_overlaps"
    return None


def exclusion_conflict(state: RuntimeSnapshot, reservation: NativeReservation) -> str | None:
    """Return the shared-exclusion refusal for a reservation, or None when allowed."""
    if type(state) is not RuntimeSnapshot or type(reservation) is not NativeReservation:
        raise Invalid("exclusion_binding")
    return _exclusion_conflict_code(state, reservation)


def claim_exclusion(state: RuntimeSnapshot, owner: str, repository: str, refs: tuple[str, ...]) -> RuntimeSnapshot:
    """Reserve an external writer's ref domain in the shared ledger, excluding overlaps."""
    c._digest(owner)
    c._repository(repository)
    if repository != state.target.repository:
        raise Conflict("exclusion_repository")
    claim_refs = _reservation_refs(refs)
    if not claim_refs:
        raise Conflict("exclusion_refs_required")
    for claim in state.target.exclusions:
        if claim.owner == owner:
            if claim.refs == claim_refs and claim.repository == repository:
                return state
            raise Conflict("exclusion_owner_exists")
        if set(claim_refs) & set(claim.refs):
            raise Conflict("exclusion_overlap")
    for ticket in state.tickets:
        reservation = ticket.reservation
        if reservation is None:
            continue
        if not _complete_turn_refs(tuple(reservation.refs)) or set(claim_refs) & set(reservation.refs):
            raise Conflict("exclusion_reserved_effect")
    claim = ExclusionClaim(owner, repository, claim_refs)
    return _changed(state, "claim_exclusion", (claim,),
                    target=replace(state.target, exclusions=(*state.target.exclusions, claim)))


def release_exclusion(state: RuntimeSnapshot, owner: str, repository: str | None = None,
                      refs: tuple[str, ...] | None = None) -> RuntimeSnapshot:
    c._digest(owner)
    if repository is not None:
        c._repository(repository)
        if repository != state.target.repository:
            raise Conflict("exclusion_repository")
    claim_refs = None if refs is None else _reservation_refs(refs)
    if claim_refs is not None and not claim_refs:
        raise Conflict("exclusion_refs_required")
    held = next((claim for claim in state.target.exclusions if claim.owner == owner), None)
    if held is not None:
        if repository is not None and held.repository != repository:
            raise Conflict("exclusion_release_mismatch")
        if claim_refs is not None and tuple(held.refs) != claim_refs:
            raise Conflict("exclusion_release_mismatch")
        return _changed(state, "release_exclusion", (owner, repository, claim_refs),
                        target=replace(state.target, exclusions=tuple(
                            claim for claim in state.target.exclusions if claim.owner != owner)))
    if claim_refs is not None and any(set(claim_refs) & set(claim.refs)
                                     for claim in state.target.exclusions):
        raise Conflict("exclusion_owner_mismatch")
    return state


def mark_uncertain(state: RuntimeSnapshot, handle: str, generation: int, operation_id: str) -> RuntimeSnapshot:
    ticket = _active(state, handle, generation)
    if ticket.reservation is None or ticket.reservation.operation_id != operation_id:
        raise Conflict("reservation_binding")
    return _changed(state, "uncertain", (handle, generation, operation_id),
                    ticket=replace(ticket, state=State.MUTATION_UNCERTAIN, reservation=replace(ticket.reservation, uncertain=True)))


def _reserved(state: RuntimeSnapshot, handle: str, generation: int, operation_id: str,
              invocation: InvocationIdentity, subject: str) -> tuple[Ticket, NativeReservation]:
    ticket = _active(state, handle, generation)
    reservation = ticket.reservation
    if reservation is None or (reservation.operation_id, reservation.invocation, reservation.subject_digest) != (
            operation_id, invocation, subject):
        raise Conflict("reconciliation_binding")
    return ticket, reservation


def resolve_no_effect(state: RuntimeSnapshot, handle: str, generation: int, proof: NoEffect) -> RuntimeSnapshot:
    c._require(type(proof) is NoEffect)
    ticket, reservation = _reserved(state, handle, generation, proof.operation_id, proof.invocation, proof.subject_digest)
    return _changed(state, "no_effect", (handle, generation, proof), ticket=replace(ticket,
        state=State.PREPARING if reservation.kind == "refresh" else State.QUALIFYING,
        reservation=None, qualification=None, reconciliations=(*ticket.reconciliations, proof)))


def record_rejection(state: RuntimeSnapshot, handle: str, generation: int, proof: NoEffect) -> RuntimeSnapshot:
    """Atomically retain definite no-effect proof and release to a stable blocker.

    No replayable intermediate state may clear the reservation while allowing an
    unchanged rejected operation to be attempted again after a worker crash.
    """
    resolved = resolve_no_effect(state, handle, generation, proof)
    failed = record_failure(resolved, handle, generation, proof.receipt_digest)
    return replace(failed, action=_Action("native_rejected", (handle, generation, proof)))


def reprepare_no_effect(state: RuntimeSnapshot, handle: str, generation: int, proof: NoEffect,
                       base: str, plan_digest: str) -> RuntimeSnapshot:
    """Resolve a definite rejection and invalidate newly observed inputs in one CAS."""
    resolved = resolve_no_effect(state, handle, generation, proof)
    prepared = invalidate(resolved, handle, generation, base, plan_digest)
    return replace(prepared, action=_Action("no_effect_reprepare", (handle, generation, proof, base, plan_digest)))


def record_projection(state: RuntimeSnapshot, handle: str, generation: int, proof: RefreshResult) -> RuntimeSnapshot:
    c._require(type(proof) is RefreshResult)
    ticket, reservation = _reserved(state, handle, generation, proof.operation_id, proof.invocation, proof.subject_digest)
    if reservation.kind != "refresh":
        raise Conflict("refresh_binding")
    _projection(ticket.source, proof.projection)
    next_generation = state.target.generation + 1
    return _changed(state, "projection", (handle, generation, proof), ticket=replace(ticket, state=State.PREPARING,
        generation=next_generation, base=proof.projection.base, projection=proof.projection,
        candidate=None, qualification=None, reservation=None, refresh_results=(*ticket.refresh_results, proof)),
        target=replace(state.target, generation=next_generation))


def invalidate(state: RuntimeSnapshot, handle: str, generation: int, base: str, plan_digest: str) -> RuntimeSnapshot:
    """Reprepare changed approved inputs without releasing the logical slot.

    Enrollment/policy authority is unchanged. Unknown policy drift is an adapter
    blocker, never an instruction to manufacture a new grant or accept new rules.
    """
    ticket = _active(state, handle, generation)
    _unreserved(ticket)
    next_generation = state.target.generation + 1
    return _changed(state, "invalidate", (handle, generation, base, plan_digest),
        ticket=replace(ticket, state=State.PREPARING, generation=next_generation, base=base,
                       plan_digest=plan_digest, candidate=None, qualification=None),
        target=replace(state.target, generation=next_generation))


def record_failure(state: RuntimeSnapshot, handle: str, generation: int, failure_digest: str) -> RuntimeSnapshot:
    ticket = _active(state, handle, generation)
    if ticket.operation == "refresh_only":
        raise Conflict("maintenance_failure_required")
    _unreserved(ticket)
    return _changed(state, "failure", (handle, generation, failure_digest),
        ticket=replace(ticket, state=State.REPAIR_PENDING, qualification=None, failure_digest=failure_digest),
        target=replace(state.target, active=None))


def wait_for_operator(state: RuntimeSnapshot, handle: str, generation: int) -> RuntimeSnapshot:
    ticket = _active(state, handle, generation)
    _unreserved(ticket)
    return _changed(state, "operator", (handle, generation),
                    ticket=replace(ticket, state=State.AWAITING_OPERATOR, qualification=None))


def record_delivery(state: RuntimeSnapshot, handle: str, generation: int, proof: Delivery) -> RuntimeSnapshot:
    c._require(type(proof) is Delivery)
    ticket, reservation = _reserved(state, handle, generation, proof.operation_id, proof.invocation, proof.candidate_digest)
    if reservation.kind != "merge" or ticket.operation != "merge":
        raise Conflict("merge_binding")
    return _changed(state, "delivery", (handle, generation, proof),
                    ticket=replace(ticket, state=State.DELIVERED, delivery=proof, reservation=None),
                    target=replace(state.target, active=None))


def _turn_at(state: RuntimeSnapshot, handle: str) -> TrackedTurn | None:
    return next((row for row in state.turns if row.handle == handle), None)


def _replace_turn(state: RuntimeSnapshot, turn: TrackedTurn) -> tuple[TrackedTurn, ...]:
    rows = [turn if row.handle == turn.handle else row for row in state.turns]
    if not any(row.handle == turn.handle for row in state.turns):
        rows.append(turn)
    return tuple(rows)


def confirm_tracked_turn(state: RuntimeSnapshot, ticket_handle: str, head_ref: str, base_ref: str,
                         head: str, base: str, owner: str, *, now: int) -> RuntimeSnapshot:
    """Confirm one bounded hold for the current ticket generation and exact ref pair."""
    c._require(type(state) is RuntimeSnapshot and type(now) is int and now >= 0, "tracked_turn_binding")
    ticket = state.lookup_ticket(ticket_handle)
    refs = turn_exclusion_refs(head_ref, base_ref)
    if ticket.state in TERMINAL:
        raise Conflict("tracked_turn_closed")
    if head != ticket.current_head or base != ticket.base or ticket.generation <= 0:
        raise Conflict("tracked_turn_binding")
    existing = _turn_at(state, ticket_handle)
    if (existing is not None and existing.generation == ticket.generation
            and existing.state in {"refreshing", "CI running"}):
        if existing.refs != refs or existing.head != head or existing.base != base:
            raise Conflict("tracked_turn_binding")
        if now >= existing.expires_at:
            raise Conflict("tracked_turn_expired")
        return state
    fresh = begin_tracked_turn(ticket_handle, ticket.generation, owner, head_ref, base_ref, head, base, now=now)
    return _changed(state, "turn_confirm", (ticket_handle, fresh),
                    turns=_replace_turn(state, fresh))


def renew_tracked_turn_state(state: RuntimeSnapshot, ticket_handle: str, *, now: int) -> RuntimeSnapshot:
    c._require(type(state) is RuntimeSnapshot, "tracked_turn_binding")
    turn = _turn_at(state, ticket_handle)
    if turn is None:
        raise Conflict("tracked_turn_required")
    renewed = renew_tracked_turn(turn, now=now)
    return _changed(state, "turn_renew", (ticket_handle, renewed),
                    turns=_replace_turn(state, renewed))


def announce_tracked_ci_state(state: RuntimeSnapshot, ticket_handle: str, *, head: str, run_id: int,
                              now: int) -> RuntimeSnapshot:
    c._require(type(state) is RuntimeSnapshot, "tracked_turn_binding")
    turn = _turn_at(state, ticket_handle)
    if turn is None:
        raise Conflict("tracked_turn_required")
    announced = announce_tracked_ci(turn, head=head, run_id=run_id, now=now)
    return _changed(state, "turn_ci", (ticket_handle, announced),
                    turns=_replace_turn(state, announced))


def close_tracked_turn_state(state: RuntimeSnapshot, ticket_handle: str, *, outcome: str,
                             settled: bool = True, merge_oid: str | None = None,
                             now: int | None = None, reason: str = "settled") -> RuntimeSnapshot:
    c._require(type(state) is RuntimeSnapshot, "tracked_turn_binding")
    turn = _turn_at(state, ticket_handle)
    if turn is None:
        raise Conflict("tracked_turn_required")
    closed = close_tracked_turn(turn, outcome=outcome, settled=settled, merge_oid=merge_oid,
                                now=now, reason=reason)
    return _changed(state, "turn_close", (ticket_handle, closed, reason),
                    turns=_replace_turn(state, closed))


def _completion_target(state: RuntimeSnapshot, completions: tuple[Completion, ...],
                       entry: Completion) -> Target:
    """Refuse a completion row before the target record would exceed its byte limit.

    The refusal is the same bounded hold as the row cap, never a record error that aborts
    the tick. A push-check row is admitted only while its receipt still fits beside it.
    """
    widest = c._data(replace(entry, receipt_digest=entry.push_checks_digest)) if entry.failure_digest is None else None
    rows = [c._data(row) for row in completions]
    settled = [widest if widest is not None and row.ticket_handle == entry.ticket_handle else c._data(row)
               for row in completions]
    body = c._data(state.target)
    if any(len(c._canonical({**body, "completions": value})) > c.TARGET_LIMIT for value in (rows, settled)):
        raise Conflict("completion_capacity")
    return replace(state.target, completions=completions)


def record_push_checks(state: RuntimeSnapshot, ticket_handle: str, delivery_digest: str,
                       push_checks_digest: str) -> RuntimeSnapshot:
    c._handle(ticket_handle)
    c._digest(delivery_digest)
    c._digest(push_checks_digest)
    existing = next((entry for entry in state.target.completions if entry.ticket_handle == ticket_handle), None)
    if existing is not None:
        if (existing.delivery_digest, existing.push_checks_digest) == (delivery_digest, push_checks_digest):
            return state
        raise Conflict("completion_exists")
    entry = Completion(ticket_handle, delivery_digest, push_checks_digest)
    if len(state.target.completions) >= 256:
        raise Conflict("completion_capacity")
    return _changed(state, "push_checks", (ticket_handle, delivery_digest, push_checks_digest),
                    target=_completion_target(state, (*state.target.completions, entry), entry))


def record_completion(state: RuntimeSnapshot, ticket_handle: str, delivery_digest: str,
                      push_checks_digest: str, receipt_digest: str) -> RuntimeSnapshot:
    c._handle(ticket_handle)
    c._digest(delivery_digest)
    c._digest(push_checks_digest)
    c._digest(receipt_digest)
    existing = next((entry for entry in state.target.completions if entry.ticket_handle == ticket_handle), None)
    if (existing is None or existing.delivery_digest != delivery_digest
            or existing.push_checks_digest != push_checks_digest):
        raise Conflict("completion_binding")
    if existing.receipt_digest is not None:
        if existing.receipt_digest == receipt_digest:
            return state
        raise Conflict("completion_exists")
    updated = replace(existing, receipt_digest=receipt_digest)
    return _changed(state, "completion", (ticket_handle, delivery_digest, push_checks_digest, receipt_digest),
                    target=_completion_target(state, tuple(
                        updated if entry.ticket_handle == ticket_handle else entry
                        for entry in state.target.completions), updated))


def record_push_check_failure(state: RuntimeSnapshot, ticket_handle: str, delivery_digest: str,
                              failure_digest: str) -> RuntimeSnapshot:
    """Persist durable failed required main push-check evidence bound to one delivery."""
    c._handle(ticket_handle)
    c._digest(delivery_digest)
    c._digest(failure_digest)
    ticket = state.lookup_ticket(ticket_handle)
    if ticket.state is not State.DELIVERED or ticket.delivery is None:
        raise Conflict("completion_binding")
    if c.identity(ticket.delivery) != delivery_digest:
        raise Conflict("completion_binding")
    existing = next((entry for entry in state.target.completions if entry.ticket_handle == ticket_handle), None)
    if existing is not None:
        if existing.delivery_digest == delivery_digest and existing.failure_digest == failure_digest:
            return state
        raise Conflict("completion_exists")
    if len(state.target.completions) >= 256:
        raise Conflict("completion_capacity")
    entry = Completion(ticket_handle, delivery_digest, push_checks_digest=failure_digest,
                       failure_digest=failure_digest)
    return _changed(state, "failure", (ticket_handle, delivery_digest, failure_digest),
                    target=_completion_target(state, (*state.target.completions, entry), entry))


def record_freshness(state: RuntimeSnapshot, handle: str, generation: int, proof: FreshnessResult,
                     qualification: c.Qualification) -> RuntimeSnapshot:
    """Complete a refresh-only turn with freshness, never a delivery or inclusion claim."""
    c._require(type(proof) is FreshnessResult and type(qualification) is c.Qualification)
    ticket = _active(state, handle, generation)
    _unreserved(ticket)
    if (ticket.operation != "refresh_only" or ticket.state != State.QUALIFYING
            or ticket.candidate is None or ticket.projection is None
            or ticket.delivery is not None):
        raise Conflict("freshness_binding")
    if (proof.candidate_digest != identity(ticket.candidate)
            or proof.qualification_digest != identity(qualification)
            or qualification.candidate_digest != identity(ticket.candidate)
            or qualification.plan_digest != ticket.candidate.plan_digest
            or qualification.policy_digest != ticket.candidate.policy_digest
            or proof.head != ticket.current_head or proof.base != ticket.base
            or proof.plan_digest != ticket.candidate.plan_digest
            or proof.policy_digest != ticket.candidate.policy_digest
            or proof.generation != ticket.generation):
        raise Conflict("freshness_binding")
    return _changed(state, "freshness", (handle, generation, proof, qualification),
                    ticket=replace(ticket, state=State.FRESH, qualification=qualification, freshness=proof),
                    target=replace(state.target, active=None))


def fail_maintenance(state: RuntimeSnapshot, handle: str, failure_digest: str) -> RuntimeSnapshot:
    """Terminate an unreserved refresh-only turn with a reported failure."""
    c._digest(failure_digest)
    ticket = state.ticket(handle)
    if ticket.operation != "refresh_only":
        raise Conflict("maintenance_failure_binding")
    if ticket.state in TERMINAL:
        raise Conflict("maintenance_failure_binding")
    _unreserved(ticket)
    queue = tuple(value for value in state.target.queue if value != handle)
    active = None if state.target.active == handle else state.target.active
    return _changed(state, "maintenance_failed", (handle, failure_digest),
                    ticket=replace(ticket, state=State.FAILED, failure_digest=failure_digest,
                                   qualification=None, reservation=None),
                    target=replace(state.target, active=active, queue=queue))


def record_maintenance_rejection(state: RuntimeSnapshot, handle: str, generation: int, proof: NoEffect,
                                 failure_digest: str) -> RuntimeSnapshot:
    """Resolve one definite refresh-only rejection and terminate it as failed."""
    c._require(type(proof) is NoEffect)
    c._digest(failure_digest)
    ticket, reservation = _reserved(state, handle, generation, proof.operation_id, proof.invocation, proof.subject_digest)
    if ticket.operation != "refresh_only" or reservation.kind != "refresh" or ticket.state not in ACTIVE:
        raise Conflict("maintenance_failure_binding")
    return _changed(state, "maintenance_rejected", (handle, generation, proof, failure_digest),
                    ticket=replace(ticket, state=State.FAILED, failure_digest=failure_digest,
                                   reservation=None, qualification=None,
                                   reconciliations=(*ticket.reconciliations, proof)),
                    target=replace(state.target, active=None))


def original_to_landed(ticket: Ticket) -> tuple[c.CommitPair, ...]:
    if ticket.delivery is None or ticket.projection is None:
        raise Conflict("delivery_missing")
    return tuple(c.CommitPair(before.original, after.landed)
                 for before, after in zip(ticket.projection.mapping, ticket.delivery.mapping, strict=True))


def park_queued(state: RuntimeSnapshot, handle: str, failure_digest: str) -> RuntimeSnapshot:
    """Retain an admitted source/obligation without claiming or holding the slot."""
    ticket = state.ticket(handle)
    if ticket.state != State.QUEUED:
        raise Conflict("parking_state")
    if ticket.operation == "refresh_only":
        raise Conflict("maintenance_failure_required")
    _unreserved(ticket)
    return _changed(state, "park_queued", (handle, failure_digest),
        ticket=replace(ticket, state=State.REPAIR_PENDING, failure_digest=failure_digest),
        target=replace(state.target, queue=tuple(value for value in state.target.queue if value != handle)))


def reject_queued(state: RuntimeSnapshot, handle: str, failure_digest: str) -> RuntimeSnapshot:
    ticket = state.ticket(handle)
    if ticket.state != State.QUEUED:
        raise Conflict("rejection_state")
    return _changed(state, "reject", (handle, failure_digest),
                    ticket=replace(ticket, state=State.REJECTED, failure_digest=failure_digest),
                    target=replace(state.target, queue=tuple(value for value in state.target.queue if value != handle)))


def reserve_repair(state: RuntimeSnapshot, obligation_handle: str, expected_current_ticket: str,
                   authorization_digest: str) -> RuntimeSnapshot:
    c._digest(authorization_digest)
    obligation = state.obligation(obligation_handle)
    if obligation.current_ticket != expected_current_ticket or state.ticket(expected_current_ticket).state != State.REPAIR_PENDING:
        raise Conflict("repair_predecessor")
    if obligation.repair_owner is not None:
        if obligation.repair_owner == authorization_digest:
            return state
        raise Conflict("repair_owner_exists")
    c._require(type(obligation.repair_ceiling) is int and 0 <= obligation.repair_ceiling <= c.MAX_INTEGER,
               "repair_ceiling")
    if obligation.repair_ceiling == 0 or obligation.repair_count >= obligation.repair_ceiling:
        raise Conflict("repair_ceiling_exhausted")
    return _changed(state, "repair_owner", (obligation_handle, expected_current_ticket, authorization_digest),
        obligation=replace(obligation, repair_owner=authorization_digest, repair_count=obligation.repair_count + 1))


def supersede(state: RuntimeSnapshot, obligation_handle: str, expected_current_ticket: str, replacement: Ticket,
              admission: c.Admission, authorization_digest: str) -> RuntimeSnapshot:
    obligation = state.obligation(obligation_handle)
    _admission(state, replacement, admission)
    if obligation.current_ticket != expected_current_ticket:
        current = state.lookup_ticket(obligation.current_ticket)
        if (current.handle == replacement.handle and current.predecessor == expected_current_ticket
                and current.source == replacement.source and current.requester_digest == replacement.requester_digest
                and current.repair_authorization_digest == authorization_digest
                and current.delivery_mode == replacement.delivery_mode and current.guarded_refresh == replacement.guarded_refresh
                and current.operation == replacement.operation and current.refresh_adoption == replacement.refresh_adoption):
            return state
        raise Conflict("repair_predecessor")
    old = state.ticket(expected_current_ticket)
    if (old.state != State.REPAIR_PENDING or obligation.repair_owner != authorization_digest
            or replacement.state != State.REQUESTED or replacement.predecessor != old.handle
            or replacement.obligation_handle != obligation.handle
            or replacement.source.repository != old.source.repository or replacement.source.pr_number != old.source.pr_number
            or replacement.requester_digest != old.requester_digest
            or replacement.delivery_mode != old.delivery_mode or replacement.guarded_refresh != old.guarded_refresh
            or replacement.operation != old.operation or replacement.refresh_adoption != old.refresh_adoption
            or any(value.handle == replacement.handle for value in state.tickets)
            or any(value.ticket.handle == replacement.handle for value in state.archives)):
        raise Conflict("supersession_binding")
    if len(state.tickets) >= MAX_TICKETS or len(state.target.queue) >= c.MAX_QUEUE:
        raise Conflict("working_capacity")
    successor = replace(replacement, state=State.QUEUED, sequence=state.target.next_sequence,
                        admission_digest=admission.receipt_digest, repair_authorization_digest=authorization_digest)
    retired = replace(old, state=State.SUPERSEDED)
    tickets = tuple(retired if value.handle == old.handle else value for value in state.tickets)
    next_obligation = replace(obligation, current_ticket=successor.handle, repair_owner=None,
                              revision_count=obligation.revision_count + 1)
    return RuntimeSnapshot(replace(state.target, queue=(*state.target.queue, successor.handle),
        next_sequence=state.target.next_sequence + 1, retained_count=state.target.retained_count + 1),
        (*tickets, successor), tuple(next_obligation if value.handle == obligation.handle else value for value in state.obligations),
        state.archives, _Action("supersede", (obligation_handle, expected_current_ticket, replacement, admission, authorization_digest)),
        state.turns)


def validation_repair(state: RuntimeSnapshot, request: ValidationRepair, expected: Obligation,
                      admission: c.Admission) -> RuntimeSnapshot:
    """Atomically supersede one failed validation, copying only ledger-held facts."""
    c._require(type(request) is ValidationRepair and type(expected) is Obligation, "validation_repair_type")
    old = state.lookup_ticket(request.original_handle)
    actual = state.obligation(old.obligation_handle)
    _admission(state, old, admission)
    if (expected.handle != actual.handle or expected.grant_digest != actual.grant_digest
            or old.generation != request.expected_generation or old.failure_digest != request.failure_digest):
        raise Conflict("validation_repair_predecessor_changed")
    if old.operation == "refresh_only":
        raise Conflict("refresh_only_not_repairable")
    handle = validation_repair_handle(request)
    accepted = next((ticket for ticket in (*state.tickets, *(row.ticket for row in state.archives))
                     if ticket.handle == handle), None)
    if accepted is not None:
        # Historical identity is immutable even when a later code repair owns the
        # current index. A duplicate neither resurrects this ticket nor resets it.
        if (old.state != State.SUPERSEDED or accepted.predecessor != old.handle
                or accepted.obligation_handle != old.obligation_handle or accepted.source != old.source
                or accepted.requester_digest != old.requester_digest
                or accepted.repair_authorization_digest != identity(request)
                or accepted.delivery_mode != old.delivery_mode or accepted.guarded_refresh != old.guarded_refresh
                or accepted.operation != old.operation or accepted.refresh_adoption != old.refresh_adoption):
            raise Conflict("validation_repair_successor_changed")
        return state
    observed = lambda value: (value.handle, value.current_ticket, value.grant_digest,
                              value.repair_count, value.revision_count, value.repair_owner,
                              value.repair_ceiling)
    if (actual.current_ticket != old.handle or old.state != State.REPAIR_PENDING or old.reservation is not None
            or old.projection is None or old.candidate is None or actual.repair_owner is not None
            or observed(expected) != observed(actual)):
        raise Conflict("validation_repair_requires_current_failed_validation")
    if actual.repair_count >= actual.repair_ceiling:
        raise Conflict("repair_ceiling_exhausted")
    if len(state.tickets) >= MAX_TICKETS or len(state.target.queue) >= c.MAX_QUEUE:
        raise Conflict("working_capacity")
    successor = Ticket(handle, old.obligation_handle, old.source, old.requester_digest, predecessor=old.handle,
        state=State.QUEUED, sequence=state.target.next_sequence, base=old.projection.base, projection=old.projection,
        admission_digest=admission.receipt_digest, repair_authorization_digest=identity(request),
        delivery_mode=old.delivery_mode, guarded_refresh=old.guarded_refresh,
        operation=old.operation, refresh_adoption=old.refresh_adoption)
    retired = replace(old, state=State.SUPERSEDED)
    obligation = replace(actual, current_ticket=handle, repair_count=actual.repair_count + 1,
                         revision_count=actual.revision_count + 1)
    return RuntimeSnapshot(replace(state.target, queue=(*state.target.queue, handle),
        next_sequence=state.target.next_sequence + 1, retained_count=state.target.retained_count + 1),
        (*(retired if ticket.handle == old.handle else ticket for ticket in state.tickets), successor),
        tuple(obligation if row.handle == actual.handle else row for row in state.obligations), state.archives,
        _Action("validation_repair", (request, expected, admission)), state.turns)


def archive(state: RuntimeSnapshot, handle: str) -> RuntimeSnapshot:
    try:
        ticket = state.ticket(handle)
    except Conflict:
        state.lookup_ticket(handle)  # A pinned native lookup is required for idempotence.
        return state
    if ticket.state not in TERMINAL or ticket.reservation is not None or state.target.active == handle or handle in state.target.queue:
        raise Conflict("archive_state")
    if len(state.archives) >= MAX_ARCHIVE_CONTEXT:
        raise Conflict("archive_context_full")
    obligation = state.obligation(ticket.obligation_handle)
    entry = Archive(ticket, obligation.archive_ticket, obligation.archive_tip)
    next_obligation = replace(obligation, archive_ticket=handle, archive_tip=identity(entry))
    return RuntimeSnapshot(replace(state.target, retained_count=state.target.retained_count - 1),
        tuple(value for value in state.tickets if value.handle != handle),
        tuple(next_obligation if value.handle == obligation.handle else value for value in state.obligations),
        (*state.archives, entry), _Action("archive", (handle,)), state.turns)


def _argument[T](args: tuple[object, ...], index: int, cls: type[T]) -> T:
    value = args[index]
    if type(value) is not cls:
        raise Conflict("transition_shape")
    assert isinstance(value, cls)
    return value


def _optional_argument[T](args: tuple[object, ...], index: int, cls: type[T]) -> T | None:
    return None if args[index] is None else _argument(args, index, cls)


def _invocation_argument(args: tuple[object, ...], index: int) -> InvocationIdentity:
    value = args[index]
    if isinstance(value, (Invocation, OperatorInvocation)):
        return value
    raise Conflict("transition_shape")


def _replay(before: RuntimeSnapshot, action: _Action) -> RuntimeSnapshot:
    a = action.args
    kind = action.kind
    if kind == "admit":
        c._require(len(a) == 3, "transition_shape")
        return admit_authenticated(before, _argument(a, 0, Ticket), _argument(a, 1, Obligation), _argument(a, 2, c.Admission))
    if kind == "claim":
        c._require(len(a) == 3, "transition_shape")
        return claim(before, _argument(a, 0, str), _argument(a, 1, str), _argument(a, 2, str))
    if kind == "bind_projection":
        c._require(len(a) == 3, "transition_shape")
        return bind_projection(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, Projection))
    if kind == "bind_candidate":
        c._require(len(a) == 3, "transition_shape")
        return bind_candidate(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, Candidate))
    if kind == "reserve_native":
        c._require(len(a) == 9, "transition_shape")
        refs = a[7]
        if type(refs) is not tuple or any(type(value) is not str for value in refs):
            raise Conflict("transition_shape")
        ref_set = tuple(str(value) for value in refs)
        return reserve_native(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, str),
            _argument(a, 3, str), _invocation_argument(a, 4), qualification=_optional_argument(a, 5, c.Qualification),
            retention_digest=_optional_argument(a, 6, str), exclusion_refs=ref_set or None, now=0,
            turn_owner=_optional_argument(a, 8, str))
    if kind in {"turn_confirm", "turn_ci", "turn_renew", "turn_close"}:
        c._require(len(a) in {2, 3}, "transition_shape")
        handle = _argument(a, 0, str)
        turn = _argument(a, 1, TrackedTurn)
        if kind == "turn_confirm":
            c._require(len(a) == 2, "transition_shape")
            expected = confirm_tracked_turn(before, handle, turn.head_ref, turn.base_ref, turn.head,
                                            turn.base, turn.owner, now=turn.started_at)
        elif kind in {"turn_ci", "turn_renew", "turn_close"} and _turn_at(before, handle) is None:
            raise Conflict("tracked_turn_required")
        elif kind == "turn_ci":
            updated_at, run_id = turn.updated_at, turn.run_id
            c._require(len(a) == 2 and type(updated_at) is int and type(run_id) is int,
                       "tracked_turn_binding")
            assert type(updated_at) is int and type(run_id) is int
            expected = announce_tracked_ci_state(before, handle, head=turn.head, run_id=run_id,
                                                  now=updated_at)
        elif kind == "turn_renew":
            updated_at = turn.updated_at
            c._require(len(a) == 2 and type(updated_at) is int, "tracked_turn_hold")
            assert type(updated_at) is int
            expected = renew_tracked_turn_state(before, handle, now=updated_at)
        else:
            updated_at = turn.updated_at
            c._require(len(a) == 3 and turn.state in {"landed", "hold released"}
                       and type(updated_at) is int, "tracked_turn_outcome")
            assert type(updated_at) is int
            reason = _argument(a, 2, str)
            expected = close_tracked_turn_state(before, handle, outcome=turn.state, settled=True,
                                                merge_oid=turn.merge_oid, now=updated_at, reason=reason)
        proposed = _changed(before, kind, a, turns=_replace_turn(before, turn))
        if expected != proposed:
            raise Conflict("transition_changed")
        return expected
    if kind == "claim_exclusion":
        c._require(len(a) == 1, "transition_shape")
        excluded_claim = _argument(a, 0, ExclusionClaim)
        return claim_exclusion(before, excluded_claim.owner, excluded_claim.repository, excluded_claim.refs)
    if kind == "release_exclusion":
        c._require(len(a) == 3, "transition_shape")
        owner = _argument(a, 0, str)
        repository = a[1]
        refs = a[2]
        if repository is not None and type(repository) is not str:
            raise Conflict("transition_shape")
        if refs is not None and (type(refs) is not tuple or any(type(value) is not str for value in refs)):
            raise Conflict("transition_shape")
        ref_set = None if refs is None else tuple(str(value) for value in refs)
        return release_exclusion(before, owner, repository, ref_set)
    if kind == "freshness":
        c._require(len(a) == 4, "transition_shape")
        return record_freshness(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, FreshnessResult),
                                _argument(a, 3, c.Qualification))
    if kind == "maintenance_failed":
        c._require(len(a) == 2, "transition_shape")
        return fail_maintenance(before, _argument(a, 0, str), _argument(a, 1, str))
    if kind == "maintenance_rejected":
        c._require(len(a) == 4, "transition_shape")
        return record_maintenance_rejection(before, _argument(a, 0, str), _argument(a, 1, int),
                                             _argument(a, 2, NoEffect), _argument(a, 3, str))
    if kind == "uncertain":
        c._require(len(a) == 3, "transition_shape")
        return mark_uncertain(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, str))
    if kind == "no_effect":
        c._require(len(a) == 3, "transition_shape")
        return resolve_no_effect(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, NoEffect))
    if kind == "native_rejected":
        c._require(len(a) == 3, "transition_shape")
        return record_rejection(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, NoEffect))
    if kind == "no_effect_reprepare":
        c._require(len(a) == 5, "transition_shape")
        return reprepare_no_effect(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, NoEffect),
                                   _argument(a, 3, str), _argument(a, 4, str))
    if kind == "projection":
        c._require(len(a) == 3, "transition_shape")
        return record_projection(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, RefreshResult))
    if kind == "invalidate":
        c._require(len(a) == 4, "transition_shape")
        return invalidate(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, str), _argument(a, 3, str))
    if kind == "failure":
        c._require(len(a) == 3, "transition_shape")
        handle = _argument(a, 0, str)
        if isinstance(a[1], str):
            return record_push_check_failure(before, handle, _argument(a, 1, str), _argument(a, 2, str))
        return record_failure(before, handle, _argument(a, 1, int), _argument(a, 2, str))
    if kind == "operator":
        c._require(len(a) == 2, "transition_shape")
        return wait_for_operator(before, _argument(a, 0, str), _argument(a, 1, int))
    if kind == "delivery":
        c._require(len(a) == 3, "transition_shape")
        return record_delivery(before, _argument(a, 0, str), _argument(a, 1, int), _argument(a, 2, Delivery))
    if kind == "push_checks":
        c._require(len(a) == 3, "transition_shape")
        return record_push_checks(before, _argument(a, 0, str), _argument(a, 1, str), _argument(a, 2, str))
    if kind == "completion":
        c._require(len(a) == 4, "transition_shape")
        return record_completion(before, _argument(a, 0, str), _argument(a, 1, str),
                                 _argument(a, 2, str), _argument(a, 3, str))
    if kind == "park_queued":
        c._require(len(a) == 2, "transition_shape")
        return park_queued(before, _argument(a, 0, str), _argument(a, 1, str))
    if kind == "reject":
        c._require(len(a) == 2, "transition_shape")
        return reject_queued(before, _argument(a, 0, str), _argument(a, 1, str))
    if kind == "repair_owner":
        c._require(len(a) == 3, "transition_shape")
        return reserve_repair(before, _argument(a, 0, str), _argument(a, 1, str), _argument(a, 2, str))
    if kind == "supersede":
        c._require(len(a) == 5, "transition_shape")
        return supersede(before, _argument(a, 0, str), _argument(a, 1, str), _argument(a, 2, Ticket),
                         _argument(a, 3, c.Admission), _argument(a, 4, str))
    if kind == "validation_repair":
        c._require(len(a) == 3, "transition_shape")
        return validation_repair(before, _argument(a, 0, ValidationRepair), _argument(a, 1, Obligation),
                                 _argument(a, 2, c.Admission))
    if kind == "archive":
        c._require(len(a) == 1, "transition_shape")
        return archive(before, _argument(a, 0, str))
    raise Conflict("transition_unsupported")


Record: TypeAlias = SourceSeries | Projection | Candidate | Ticket | Target | Obligation | Archive | ValidationRepair | TrackedTurn
RECORDS = (SourceSeries, Projection, Candidate, Ticket, Target, Obligation, Archive, ValidationRepair, TrackedTurn)


def encode(value: Record) -> bytes:
    c._require(type(value) in RECORDS, "record_type")
    raw = c._canonical(asdict(value))
    c._require(len(raw) <= (c.TARGET_LIMIT if type(value) is Target else c.RECORD_LIMIT), "record_size_limit")
    return raw


@dataclass(frozen=True, slots=True)
class AppendRequest:
    expected_head: str
    control_branch: str
    operation_id: str
    state: RuntimeSnapshot
    before: RuntimeSnapshot

    def __post_init__(self) -> None:
        c._oid(self.expected_head)
        c._branch(self.control_branch)
        c._handle(self.operation_id)
        if (self.control_branch in {self.state.target.default_branch, "main", "master"}
                or len(self.expected_head) != len(self.before.target.root_oid)
                or self.operation_id == self.before.target.last_operation
                or self.state.target.last_operation != self.operation_id):
            raise Conflict("append_binding")
        for name in ("repository", "default_branch", "root_oid", "policy_digest"):
            if getattr(self.before.target, name) != getattr(self.state.target, name):
                raise Conflict("target_authority_changed")
        if self.state.action is None:
            raise Conflict("transition_required")
        proposed = replace(self.state, target=replace(self.state.target, last_operation=self.before.target.last_operation))
        try:
            replayed = _replay(self.before, self.state.action)
        except (TypeError, IndexError, AttributeError):
            raise Conflict("transition_shape") from None
        if replayed != proposed:
            raise Conflict("transition_changed")

    @property
    def parents(self) -> tuple[str, ...]:
        heads: tuple[str, ...] = ()
        for ticket in self.state.tickets:
            old = next((value for value in self.before.tickets if value.handle == ticket.handle), None)
            if ticket.reservation is not None and (
                    old is None or old.reservation is None):
                heads = tuple(dict.fromkeys((ticket.source.head, ticket.current_head)))
        c._require(self.expected_head not in heads and all(len(head) == len(self.expected_head) for head in heads), "retention_parents")
        return (self.expected_head, *heads)

    @property
    def additions(self) -> tuple[tuple[str, str], ...]:
        updates: list[tuple[str, Record]] = [("integration/v2/target.json", self.state.target)]
        previous_tickets = {value.handle: value for value in self.before.tickets}
        previous_obligations = {value.handle: value for value in self.before.obligations}
        previous_archives = {value.ticket.handle: value for value in self.before.archives}
        updates.extend((f"integration/v2/tickets/{value.handle}.json", value) for value in self.state.tickets
                       if previous_tickets.get(value.handle) != value)
        updates.extend((f"integration/v2/obligations/{value.handle}.json", value) for value in self.state.obligations
                       if previous_obligations.get(value.handle) != value)
        updates.extend((f"integration/v2/archive/tickets/{value.ticket.handle}.json", value) for value in self.state.archives
                       if previous_archives.get(value.ticket.handle) != value)
        previous_turns = {value.handle: value for value in self.before.turns}
        updates.extend((f"integration/v2/turns/{value.handle}.json", value) for value in self.state.turns
                       if previous_turns.get(value.handle) != value)
        return tuple((path, base64.b64encode(encode(value)).decode("ascii")) for path, value in updates)

    @property
    def deletions(self) -> tuple[str, ...]:
        current = {value.handle for value in self.state.tickets}
        return tuple(f"integration/v2/tickets/{value.handle}.json" for value in self.before.tickets if value.handle not in current)

    def graphql(self) -> dict[str, object]:
        if len(self.parents) != 1:
            raise Unavailable("retention_requires_native_git_data")
        return {"branch": {"repositoryNameWithOwner": self.state.target.repository, "branchName": self.control_branch},
                "expectedHeadOid": self.expected_head, "message": {"headline": "chore(integration): append state"},
                "fileChanges": {"additions": [{"path": path, "contents": content} for path, content in self.additions],
                                "deletions": [{"path": path} for path in self.deletions]},
                "clientMutationId": self.operation_id}


def build_append(before: RuntimeSnapshot, after: RuntimeSnapshot, expected_head: str,
                 control_branch: str, operation_id: str) -> AppendRequest:
    if before.target.last_operation != after.target.last_operation:
        raise Conflict("append_history_changed")
    return AppendRequest(expected_head, control_branch, operation_id,
                         replace(after, target=replace(after.target, last_operation=operation_id)), before)


_ACTIVE_PERSIST: ContextVar[tuple[object, object, AppendRequest] | None] = ContextVar(
    "_ACTIVE_PERSIST", default=None)
_ACTIVE_AUTHORITY: ContextVar[tuple[object, object] | None] = ContextVar(
    "_ACTIVE_AUTHORITY", default=None)


@contextlib.contextmanager
def persist_context(config: object, host: object, request: AppendRequest) -> Generator[None, None, None]:
    """Expose the one bounded controller append to the local private fence."""
    token = _ACTIVE_PERSIST.set((config, host, request))
    try:
        yield
    finally:
        _ACTIVE_PERSIST.reset(token)


@contextlib.contextmanager
def authority_context(config: object, host: object) -> Generator[None, None, None]:
    """Expose the current authority to native-call fences without the append request."""
    token = _ACTIVE_AUTHORITY.set((config, host))
    try:
        yield
    finally:
        _ACTIVE_AUTHORITY.reset(token)


# Closed recursive codecs. No class name, callable or path is loaded from JSON.
def _obj(value: object, cls: type) -> dict[str, object]:
    if not is_dataclass(cls):
        raise Invalid("record_type")
    return c._object(value, " ".join(field.name for field in fields(cls)))


def _array(value: object) -> tuple[object, ...]:
    c._require(type(value) is list, "record_array")
    assert isinstance(value, list)
    return tuple(value)


def _entry(value: object) -> SourceEntry:
    v = _obj(value, SourceEntry)
    return SourceEntry(c._text(v["oid"]), c._text(v["kind"]), tuple(c._text(item) for item in _array(v["gates"])))


def _pairs(value: object) -> tuple[c.CommitPair, ...]:
    result = []
    for item in _array(value):
        pair = c._object(item, "original landed")
        result.append(c.CommitPair(c._text(pair["original"]), c._text(pair["landed"])))
    return tuple(result)


def _source(value: object) -> SourceSeries:
    v = _obj(value, SourceSeries)
    return SourceSeries(c._text(v["repository"]), c._int(v["pr_number"]), c._text(v["base"]), c._text(v["head"]),
                        tuple(_entry(item) for item in _array(v["entries"])), c._text(v["authority_digest"]), c._int(v["schema_version"]))


def _projection_record(value: object) -> Projection:
    v = _obj(value, Projection)
    return Projection(c._text(v["source_digest"]), c._text(v["base"]), c._text(v["head"]), _pairs(v["mapping"]),
                      c._text(v["receipt_digest"]), c._int(v["schema_version"]))


def _candidate(value: object) -> Candidate:
    v = _obj(value, Candidate)
    return Candidate(c._int(v["generation"]), c._text(v["source_digest"]), c._text(v["projection_digest"]),
                     c._text(v["head"]), c._text(v["base"]), c._text(v["tested_oid"]),
                     tuple(c._text(item) for item in _array(v["tested_parents"])), c._text(v["tree"]),
                     c._text(v["plan_digest"]), c._text(v["policy_digest"]), c._int(v["schema_version"]))


def _invocation(value: object) -> InvocationIdentity:
    if isinstance(value, dict) and value.get("kind") == "operator":
        v = _obj(value, OperatorInvocation)
        return OperatorInvocation(c._int(v["requester_id"]), c._text(v["invocation_id"]),
            c._text(v["custody_digest"]), c._text(v["scope_digest"]), c._text(v["kind"]), c._int(v["schema_version"]))
    v = _obj(value, Invocation)
    return Invocation(c._int(v["run_id"]), c._int(v["attempt"]), c._text(v["invocation_id"]), c._text(v["workflow_digest"]))


def _boolean(value: object) -> bool:
    if type(value) is not bool:
        raise Invalid("record_boolean")
    return value


def _reservation(value: object) -> NativeReservation:
    if type(value) is not dict:
        raise Invalid("record_type")
    base = {"kind", "operation_id", "invocation", "generation", "subject_digest", "expected_head",
            "expected_base", "retention_digest", "uncertain", "schema_version"}
    if set(value) == base:
        refs: list[str] = []
    elif set(value) == base | {"refs"}:
        raw_refs = value["refs"]
        if type(raw_refs) is not list or any(type(item) is not str for item in raw_refs):
            raise Invalid("record_array")
        refs = list(raw_refs)
    else:
        raise Invalid("record_fields")
    v = value
    return NativeReservation(c._text(v["kind"]), c._text(v["operation_id"]), _invocation(v["invocation"]), c._int(v["generation"]),
        c._text(v["subject_digest"]), c._text(v["expected_head"]), c._text(v["expected_base"]),
        None if v["retention_digest"] is None else c._text(v["retention_digest"]), _boolean(v["uncertain"]),
        c._int(v["schema_version"]), refs=refs)


def _refresh_adoption(value: object) -> RefreshAdoption:
    v = _obj(value, RefreshAdoption)
    return RefreshAdoption(c._int(v["pr_number"]), c._text(v["reviewed_state"]), c._text(v["source_digest"]),
        c._text(v["expected_head"]), c._text(v["observed_base"]), c._text(v["policy_digest"]),
        c._int(v["generation"]), c._int(v["schema_version"]))


def _freshness(value: object) -> FreshnessResult:
    v = _obj(value, FreshnessResult)
    return FreshnessResult(c._text(v["candidate_digest"]), c._text(v["qualification_digest"]),
        c._text(v["head"]), c._text(v["base"]), c._text(v["plan_digest"]), c._text(v["policy_digest"]),
        c._int(v["generation"]), c._text(v["receipt_digest"]), c._int(v["schema_version"]))


def _exclusion_claim(value: object) -> ExclusionClaim:
    v = _obj(value, ExclusionClaim)
    refs = v["refs"]
    if type(refs) is not list or any(type(item) is not str for item in refs):
        raise Invalid("record_array")
    return ExclusionClaim(c._text(v["owner"]), c._text(v["repository"]), tuple(refs), c._int(v["schema_version"]))


def _no_effect(value: object) -> NoEffect:
    v = _obj(value, NoEffect)
    return NoEffect(c._text(v["operation_id"]), _invocation(v["invocation"]), c._text(v["subject_digest"]),
                    c._text(v["receipt_digest"]), c._int(v["schema_version"]))


def _refresh(value: object) -> RefreshResult:
    v = _obj(value, RefreshResult)
    return RefreshResult(c._text(v["operation_id"]), _invocation(v["invocation"]), c._text(v["subject_digest"]),
                         _projection_record(v["projection"]), c._text(v["receipt_digest"]), c._int(v["schema_version"]))


def _delivery(value: object) -> Delivery:
    v = _obj(value, Delivery)
    return Delivery(c._text(v["operation_id"]), _invocation(v["invocation"]), c._text(v["candidate_digest"]),
                    c._text(v["projection_digest"]), c._int(v["pr_number"]), c._text(v["merge_oid"]),
                    _pairs(v["mapping"]), c._text(v["receipt_digest"]), c._int(v["schema_version"]))


def _ticket(value: object) -> Ticket:
    if type(value) is not dict:
        raise Invalid("record_type")
    base = {"handle", "obligation_handle", "source", "requester_digest", "predecessor", "state", "sequence",
            "generation", "base", "plan_digest", "projection", "candidate", "qualification", "reservation",
            "delivery", "failure_digest", "admission_digest", "repair_authorization_digest", "reconciliations",
            "refresh_results", "delivery_mode", "guarded_refresh", "schema_version"}
    new = {"operation", "refresh_adoption", "freshness", "operation_version"}
    if set(value) == base:
        operation, adoption, freshness, operation_version = "merge", None, None, 1
    elif set(value) == base | new:
        operation = c._text(value["operation"])
        adoption = None if value["refresh_adoption"] is None else _refresh_adoption(value["refresh_adoption"])
        freshness = None if value["freshness"] is None else _freshness(value["freshness"])
        operation_version = c._int(value["operation_version"])
    else:
        raise Invalid("record_fields")
    v = value
    return Ticket(c._text(v["handle"]), c._text(v["obligation_handle"]), _source(v["source"]), c._text(v["requester_digest"]),
        None if v["predecessor"] is None else c._text(v["predecessor"]), State(c._text(v["state"])),
        None if v["sequence"] is None else c._int(v["sequence"]), c._int(v["generation"]),
        None if v["base"] is None else c._text(v["base"]), None if v["plan_digest"] is None else c._text(v["plan_digest"]),
        None if v["projection"] is None else _projection_record(v["projection"]),
        None if v["candidate"] is None else _candidate(v["candidate"]),
        None if v["qualification"] is None else c._qualification(v["qualification"]),
        None if v["reservation"] is None else _reservation(v["reservation"]),
        None if v["delivery"] is None else _delivery(v["delivery"]),
        None if v["failure_digest"] is None else c._text(v["failure_digest"]),
        None if v["admission_digest"] is None else c._text(v["admission_digest"]),
        None if v["repair_authorization_digest"] is None else c._text(v["repair_authorization_digest"]),
        tuple(_no_effect(item) for item in _array(v["reconciliations"])),
        tuple(_refresh(item) for item in _array(v["refresh_results"])), c._text(v["delivery_mode"]),
        _boolean(v["guarded_refresh"]), c._int(v["schema_version"]), operation, adoption, freshness, operation_version)


def _target(value: object) -> Target:
    if type(value) is not dict:
        raise Invalid("record_type")
    v = cast(dict[str, object], value)
    base = {"repository", "default_branch", "root_oid", "policy_digest", "generation", "next_sequence",
            "queue", "active", "retained_count", "last_operation", "schema_version"}
    allowed = base | {"exclusions", "completions"}
    c._require(base <= set(v) <= allowed, "record_fields")
    exclusions: tuple[ExclusionClaim, ...] = (
        tuple(_exclusion_claim(item) for item in _array(v["exclusions"]))
        if "exclusions" in v else ())
    completions: tuple[Completion, ...] = (
        tuple(_completion(item) for item in _array(v["completions"]))
        if "completions" in v else ())
    return Target(c._text(v["repository"]), c._text(v["default_branch"]), c._text(v["root_oid"]), c._text(v["policy_digest"]),
        c._int(v["generation"]), c._int(v["next_sequence"]), tuple(c._text(item) for item in _array(v["queue"])),
        None if v["active"] is None else c._text(v["active"]), c._int(v["retained_count"]),
        None if v["last_operation"] is None else c._text(v["last_operation"]), c._int(v["schema_version"]),
        exclusions=exclusions, completions=completions)


def _completion(value: object) -> Completion:
    if type(value) is not dict:
        raise Invalid("record_type")
    v = cast(dict[str, object], value)
    base = {"ticket_handle", "delivery_digest", "push_checks_digest", "receipt_digest", "schema_version"}
    if set(v) == base:
        failure_digest = None
    elif set(v) == base | {"failure_digest"}:
        failure_digest = None if v["failure_digest"] is None else c._text(v["failure_digest"])
    else:
        raise Invalid("record_fields")
    return Completion(c._text(v["ticket_handle"]), c._text(v["delivery_digest"]),
        None if v["push_checks_digest"] is None else c._text(v["push_checks_digest"]),
        None if v["receipt_digest"] is None else c._text(v["receipt_digest"]),
        failure_digest, c._int(v["schema_version"]))


def _obligation(value: object) -> Obligation:
    if type(value) is not dict:
        raise Invalid("record_type")
    v = cast(dict[str, object], value)
    base = {"handle", "current_ticket", "grant_digest", "repair_count", "revision_count", "repair_owner",
            "archive_ticket", "archive_tip", "schema_version"}
    if set(v) == base:
        ceiling = 1
    elif set(v) == base | {"repair_ceiling"}:
        ceiling = c._int(v["repair_ceiling"])
    else:
        raise Invalid("record_fields")
    return Obligation(c._text(v["handle"]), c._text(v["current_ticket"]), c._text(v["grant_digest"]),
        c._int(v["repair_count"]), c._int(v["revision_count"]), None if v["repair_owner"] is None else c._text(v["repair_owner"]),
        None if v["archive_ticket"] is None else c._text(v["archive_ticket"]),
        None if v["archive_tip"] is None else c._text(v["archive_tip"]), c._int(v["schema_version"]),
        repair_ceiling=ceiling)


def _archive(value: object) -> Archive:
    v = _obj(value, Archive)
    return Archive(_ticket(v["ticket"]), None if v["previous_ticket"] is None else c._text(v["previous_ticket"]),
                   None if v["previous_digest"] is None else c._text(v["previous_digest"]), c._int(v["schema_version"]))


def _validation_repair(value: object) -> ValidationRepair:
    v = _obj(value, ValidationRepair)
    return ValidationRepair(c._text(v["original_handle"]), c._int(v["expected_generation"]),
                            c._text(v["failure_digest"]), c._text(v["correction_digest"]),
                            c._text(v["kind"]), c._int(v["schema_version"]))


def _tracked_turn(value: object) -> TrackedTurn:
    if type(value) is not dict:
        raise Invalid("record_type")
    v = cast(dict[str, object], value)
    base = {"handle", "generation", "owner", "head_ref", "base_ref", "head", "base", "state",
            "started_at", "expires_at", "renewals", "run_id", "merge_oid", "schema_version"}
    if set(v) == base:
        updated_at = None
    elif set(v) == base | {"updated_at"}:
        updated_at = None if v["updated_at"] is None else c._int(v["updated_at"])
    else:
        raise Invalid("record_fields")
    return TrackedTurn(c._text(v["handle"]), c._int(v["generation"]), c._text(v["owner"]),
        c._text(v["head_ref"]), c._text(v["base_ref"]), c._text(v["head"]), c._text(v["base"]),
        c._text(v["state"]), c._int(v["started_at"]), c._int(v["expires_at"]), c._int(v["renewals"]),
        None if v["run_id"] is None else c._int(v["run_id"]),
        None if v["merge_oid"] is None else c._text(v["merge_oid"]), updated_at, c._int(v["schema_version"]))


def decode(kind: str, raw: bytes) -> Record:
    decoders = {"source": _source, "projection": _projection_record, "candidate": _candidate, "ticket": _ticket,
                "target": _target, "obligation": _obligation, "archive": _archive,
                "validation_repair": _validation_repair, "tracked_turn": _tracked_turn}
    if kind not in decoders or type(raw) is not bytes or len(raw) > (c.TARGET_LIMIT if kind == "target" else c.RECORD_LIMIT):
        raise Invalid("record_boundary")
    def pairs(items: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, item in items:
            if key in result:
                raise Invalid("duplicate_json_key")
            result[key] = item
        return result
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(Invalid("invalid_json_number")))
        return decoders[kind](value)
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError) as error:
        if isinstance(error, Invalid):
            raise
        raise Invalid("invalid_record") from None


def load_snapshot(records: Mapping[str, bytes]) -> RuntimeSnapshot:
    """Decode a bounded pinned-tip working view and explicitly requested history.

    The native reader owns repository/root/rules and same-tip proof. It must load
    all working tickets, their obligation indexes, plus bounded requested terminal
    context. It must not enumerate every lifetime archive on ordinary advancement.
    Other enrollment data is validated separately and is not passed to this codec.
    """
    if not isinstance(records, Mapping) or "integration/v2/target.json" not in records:
        raise Invalid("target_missing")
    target: Target | None = None
    tickets: list[Ticket] = []
    obligations: list[Obligation] = []
    archives: list[Archive] = []
    turns: list[TrackedTurn] = []
    if len(records) > MAX_TICKETS * 3 + MAX_ARCHIVE_CONTEXT * 2 + 1:
        raise Invalid("view_count_limit")
    for path, raw in records.items():
        if type(path) is not str or type(raw) is not bytes:
            raise Invalid("record_boundary")
        if path == "integration/v2/target.json":
            value = decode("target", raw)
            assert isinstance(value, Target)
            target = value
        elif path.startswith("integration/v2/tickets/"):
            value = decode("ticket", raw)
            assert isinstance(value, Ticket)
            if path != f"integration/v2/tickets/{value.handle}.json":
                raise Invalid("ticket_path_identity")
            tickets.append(value)
        elif path.startswith("integration/v2/obligations/"):
            value = decode("obligation", raw)
            assert isinstance(value, Obligation)
            if path != f"integration/v2/obligations/{value.handle}.json":
                raise Invalid("obligation_path_identity")
            obligations.append(value)
        elif path.startswith("integration/v2/archive/tickets/"):
            value = decode("archive", raw)
            assert isinstance(value, Archive)
            if path != f"integration/v2/archive/tickets/{value.ticket.handle}.json":
                raise Invalid("archive_path_identity")
            archives.append(value)
        elif path.startswith("integration/v2/turns/"):
            value = decode("tracked_turn", raw)
            assert isinstance(value, TrackedTurn)
            if path != f"integration/v2/turns/{value.handle}.json":
                raise Invalid("tracked_turn_path_identity")
            turns.append(value)
        else:
            raise Invalid("unknown_ledger_path")
    assert target is not None
    view = RuntimeSnapshot(target, tuple(tickets), tuple(obligations), tuple(archives), turns=tuple(turns))
    for entry in view.archives:
        obligation = view.obligation(entry.ticket.obligation_handle)
        if entry.ticket.handle == obligation.archive_ticket and identity(entry) != obligation.archive_tip:
            raise Invalid("archive_digest")
        previous = next((item for item in view.archives if item.ticket.handle == entry.previous_ticket), None)
        if previous is not None and (identity(previous) != entry.previous_digest
                                     or previous.ticket.obligation_handle != entry.ticket.obligation_handle):
            raise Invalid("archive_link")
    for obligation in view.obligations:
        try:
            current = view.lookup_ticket(obligation.current_ticket)
        except Conflict:
            raise Invalid("current_ticket_missing") from None
        if current.obligation_handle != obligation.handle or current.state == State.SUPERSEDED:
            raise Invalid("obligation_current")
    return view
