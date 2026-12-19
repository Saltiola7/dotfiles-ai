"""Retain exact Initiative CI observations and compute bounded read schedules."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import re
from typing import Literal
from urllib.parse import urlsplit

from . import core as c
from . import runtime as r


State = Literal["missing", "pending", "queued", "running", "unavailable", "stale", "failed", "passed"]
ReadOutcome = Literal["verified", "unavailable", "stale", "untrusted"]

_WAITING = frozenset(("queued", "running"))
_VERIFIED = frozenset(("missing", "pending", "queued", "running", "failed", "passed"))
_UNVERIFIED = {"unavailable": "unavailable", "stale": "stale", "untrusted": "unavailable"}
_CODE = re.compile(r"[a-z][a-z0-9_]{0,127}")


def _time(value: int) -> None:
    c._require(type(value) is int and 0 <= value <= c.MAX_INTEGER, "initiative_ci_time_invalid")


def _optional_time(value: int | None, until: int) -> None:
    if value is not None:
        _time(value)
        c._require(value <= until, "initiative_ci_time_invalid")


def _safe_url(value: str) -> bool:
    if (type(value) is not str or not 1 <= len(value) <= 512 or not value.isascii()
            or any(ord(ch) <= 32 or ord(ch) == 127 for ch in value)
            or any(ch in value for ch in "\\%") or not value.startswith("https://")):
        return False
    try:
        url = urlsplit(value)
        return (url.hostname is not None and url.username is None and url.password is None
                and url.path.startswith("/") and not url.query and not url.fragment
                and not any(part in ("", ".", "..") for part in url.path[1:].split("/")))
    except ValueError:
        return False


@dataclass(frozen=True, slots=True)
class Policy:
    no_progress_seconds: int
    recheck_seconds: int
    max_unavailable_backoff_seconds: int
    retention_seconds: int

    def __post_init__(self) -> None:
        for value in (self.no_progress_seconds, self.recheck_seconds,
                      self.max_unavailable_backoff_seconds, self.retention_seconds):
            c._integer(value)
        c._require(self.recheck_seconds <= self.max_unavailable_backoff_seconds,
                   "initiative_ci_backoff_below_cadence")


@dataclass(frozen=True, slots=True)
class Candidate:
    generation: int
    base: str
    head: str
    tested_oid: str
    digest: str

    def __post_init__(self) -> None:
        c._integer(self.generation)
        for oid in (self.base, self.head, self.tested_oid):
            c._oid(oid)
        c._require(len(self.base) == len(self.head) == len(self.tested_oid),
                   "initiative_ci_candidate_format")
        c._digest(self.digest)

    @classmethod
    def exact(cls, candidate: r.Candidate) -> Candidate:
        c._require(type(candidate) is r.Candidate, "initiative_ci_candidate_unbound")
        return cls(candidate.generation, candidate.base, candidate.head, candidate.tested_oid, c.identity(candidate))


@dataclass(frozen=True, slots=True)
class Observation:
    candidate: Candidate | None
    state: State
    reason: str
    read_at: int
    read_outcome: ReadOutcome = "verified"
    check: str | None = None
    run_id: int | None = None
    attempt: int | None = None
    native_progress_at: int | None = None
    diagnostic_url: str | None = None
    failure_digest: str | None = None
    native_state: str | None = None

    def __post_init__(self) -> None:
        c._require(type(self.candidate) is Candidate or (
            self.candidate is None and self.state == self.read_outcome == "unavailable"
            and all(value is None for value in (self.check, self.run_id, self.attempt, self.native_progress_at,
                                                self.diagnostic_url, self.failure_digest, self.native_state))),
            "initiative_ci_candidate_unbound")
        c._require(type(self.read_outcome) is str and type(self.state) is str
                   and ((self.read_outcome == "verified" and self.state in _VERIFIED)
                        or _UNVERIFIED.get(self.read_outcome) == self.state),
                   "initiative_ci_read_outcome_invalid")
        c._require(type(self.reason) is str and _CODE.fullmatch(self.reason) is not None,
                   "initiative_ci_reason_invalid")
        _time(self.read_at)
        for value in (self.check, self.native_state):
            c._require(value is None or (type(value) is str and 0 < len(value) <= 512 and value.isprintable()),
                       "initiative_ci_check_diagnostic_invalid")
        for value in (self.run_id, self.attempt):
            if value is not None:
                c._integer(value)
        c._require(self.attempt is None or self.run_id is not None, "initiative_ci_attempt_unbound")
        _optional_time(self.native_progress_at, self.read_at)
        c._require(self.native_progress_at is None or self.read_outcome == "verified",
                   "initiative_ci_progress_unverified")
        c._require(self.diagnostic_url is None or _safe_url(self.diagnostic_url),
                   "initiative_ci_diagnostic_url_invalid")
        if self.failure_digest is not None:
            c._digest(self.failure_digest)
            c._require(self.state == "failed" and self.read_outcome == "verified"
                       and self.check is not None and self.attempt is not None,
                       "initiative_ci_failure_unproved")


@dataclass(frozen=True, slots=True)
class Executor:
    """Trusted executor identity and tool/image pins for one CI decision."""

    platform: str
    runner: str
    tool_pins_digest: str
    image_pins_digest: str

    def __post_init__(self) -> None:
        for value in (self.platform, self.runner):
            c._require(type(value) is str and 1 <= len(value) <= 128 and value.isascii() and value.isprintable(),
                       "ci_executor_invalid")
        for value in (self.tool_pins_digest, self.image_pins_digest):
            c._digest(value)
        c._size(self)


def _decision_ref(value: object) -> None:
    c._require(type(value) is str and 1 <= len(value) <= 300 and value.isascii()
               and all(33 <= ord(ch) < 127 for ch in value) and ".." not in value
               and not value.startswith("/") and not value.endswith("/"), "ci_decision_ref")


def _decision_subject(repository: object, ref: object, base: object, head: object, tested_oid: object,
                      tested_tree: object, tested_parents: object, check_plan_digest: object,
                      producer_digest: object, executor: object, ticket_handle: object, generation: object,
                      subject_digest: object) -> None:
    c._repository(repository)
    _decision_ref(ref)
    for value in (base, head, tested_oid, tested_tree):
        c._oid(value)
    c._require(len({len(base), len(head), len(tested_oid), len(tested_tree)}) == 1, "mixed_oid_formats")
    c._tuple(tested_parents, str, 16, 1)
    for parent in tested_parents:
        c._oid(parent)
        c._require(len(parent) == len(base), "mixed_oid_formats")
    for value in (check_plan_digest, producer_digest, subject_digest):
        c._digest(value)
    c._require(type(executor) is Executor, "ci_decision_executor")
    c._handle(ticket_handle)
    c._integer(generation)


@dataclass(frozen=True, slots=True)
class ExactCandidateDecision:
    """Typed, qualified exact-candidate CI decision consumed at the coordinator boundary."""

    repository: str
    ref: str
    base: str
    head: str
    tested_oid: str
    tested_tree: str
    tested_parents: tuple[str, ...]
    check_plan_digest: str
    producer_digest: str
    executor: Executor
    run_id: int
    job_id: int
    attempt: int
    ticket_handle: str
    generation: int
    subject_digest: str
    success: bool = True
    reused: bool = False
    reference: bool = False
    schema_version: int = 2

    def __post_init__(self) -> None:
        c._require(type(self.schema_version) is int and self.schema_version == 2, "ci_decision_version")
        _decision_subject(self.repository, self.ref, self.base, self.head, self.tested_oid, self.tested_tree,
                          self.tested_parents, self.check_plan_digest, self.producer_digest, self.executor,
                          self.ticket_handle, self.generation, self.subject_digest)
        for value in (self.run_id, self.job_id, self.attempt):
            c._integer(value)
        c._require(type(self.success) is bool and type(self.reused) is bool and type(self.reference) is bool,
                   "ci_decision_flags")
        c._size(self)


@dataclass(frozen=True, slots=True)
class ExactCandidateExpectation:
    """Trusted local expectation matched against one incoming CI decision."""

    repository: str
    ref: str
    base: str
    head: str
    tested_oid: str
    tested_tree: str
    tested_parents: tuple[str, ...]
    check_plan_digest: str
    producer_digest: str
    executor: Executor
    ticket_handle: str
    generation: int
    subject_digest: str

    def __post_init__(self) -> None:
        _decision_subject(self.repository, self.ref, self.base, self.head, self.tested_oid, self.tested_tree,
                          self.tested_parents, self.check_plan_digest, self.producer_digest, self.executor,
                          self.ticket_handle, self.generation, self.subject_digest)
        c._size(self)


def exact_candidate_expectation(ticket: r.Ticket, candidate: r.Candidate, qualification: c.Qualification, *,
                                ref: str, executor: Executor, producer_digest: str,
                                local_claim_identity: str | None = None) -> ExactCandidateExpectation:
    """Bind the current protected ticket or local claim to one exact candidate expectation."""
    c._require(type(ticket) is r.Ticket and type(candidate) is r.Candidate and type(qualification) is c.Qualification,
               "ci_expectation_binding")
    c._digest(producer_digest)
    c._require(type(executor) is Executor, "ci_expectation_executor")
    if local_claim_identity is not None:
        c._digest(local_claim_identity)
    if (qualification.candidate_digest != c.identity(candidate)
            or qualification.plan_digest != candidate.plan_digest
            or qualification.policy_digest != candidate.policy_digest
            or ticket.candidate is None or c.identity(ticket.candidate) != c.identity(candidate)
            or ticket.generation != candidate.generation):
        raise c.Unavailable("ci_expectation_unqualified")
    return ExactCandidateExpectation(ticket.source.repository, ref, candidate.base, candidate.head,
        candidate.tested_oid, candidate.tree, candidate.tested_parents, candidate.plan_digest,
        producer_digest, executor, ticket.handle, ticket.generation,
        local_claim_identity if local_claim_identity is not None else c.identity(candidate))


def consume_exact_candidate_decision(decision: ExactCandidateDecision,
                                     expectation: ExactCandidateExpectation) -> ExactCandidateDecision:
    """Accept only a fresh, current, qualified exact-candidate decision; unreadable is unknown."""
    if type(decision) is not ExactCandidateDecision or type(expectation) is not ExactCandidateExpectation:
        raise c.Unavailable("ci_decision_unknown")
    for field, code in (
        ("repository", "ci_decision_repository_changed"),
        ("ref", "ci_decision_ref_changed"),
        ("base", "ci_decision_stale_base"),
        ("head", "ci_decision_stale_head"),
        ("tested_oid", "ci_decision_stale_candidate"),
        ("tested_tree", "ci_decision_stale_candidate"),
        ("tested_parents", "ci_decision_stale_candidate"),
        ("check_plan_digest", "ci_decision_plan_changed"),
        ("ticket_handle", "ci_decision_subject_changed"),
        ("generation", "ci_decision_generation_changed"),
        ("subject_digest", "ci_decision_subject_changed"),
    ):
        if getattr(decision, field) != getattr(expectation, field):
            raise c.Unavailable(code)
    if decision.producer_digest != expectation.producer_digest:
        raise c.Unavailable("ci_decision_producer_unqualified")
    if decision.executor != expectation.executor:
        raise c.Unavailable("ci_decision_executor_unqualified")
    if decision.reused:
        raise c.Unavailable("ci_decision_reuse_unqualified")
    if decision.reference:
        raise c.Unavailable("ci_decision_reference_run")
    if not decision.success:
        raise c.Unavailable("ci_decision_not_successful")
    return decision


def ci_demand_digest(expectation: ExactCandidateExpectation) -> str:
    """Deterministic execution demand so two sessions requesting one candidate converge."""
    c._require(type(expectation) is ExactCandidateExpectation, "ci_expectation_unknown")
    return hashlib.sha256(c._canonical({
        "repository": expectation.repository, "ref": expectation.ref, "base": expectation.base,
        "head": expectation.head, "tested_oid": expectation.tested_oid, "tested_tree": expectation.tested_tree,
        "tested_parents": list(expectation.tested_parents), "check_plan_digest": expectation.check_plan_digest,
        "producer_digest": expectation.producer_digest, "executor": asdict(expectation.executor),
        "ticket_handle": expectation.ticket_handle, "generation": expectation.generation,
        "subject_digest": expectation.subject_digest})).hexdigest()


def converge_ci_execution(existing: ExactCandidateDecision | None, expectation: ExactCandidateExpectation,
                          incoming: ExactCandidateDecision) -> ExactCandidateDecision:
    """Converge on one execution owner for one demand; observe an existing run and never preempt it."""
    if existing is None:
        return consume_exact_candidate_decision(incoming, expectation)
    consume_exact_candidate_decision(existing, expectation)
    accepted = consume_exact_candidate_decision(incoming, expectation)
    if (existing.producer_digest, existing.run_id, existing.job_id, existing.attempt,
            existing.executor, existing.ref) == (accepted.producer_digest, accepted.run_id, accepted.job_id,
            accepted.attempt, accepted.executor, accepted.ref):
        return existing
    raise c.Conflict("ci_execution_owner_exists")


@dataclass(frozen=True, slots=True)
class Telemetry:
    observation: Observation
    last_success_at: int | None
    last_progress_at: int | None
    progress_since: int | None
    unavailable_reads: int
    next_recheck_at: int

    def __post_init__(self) -> None:
        c._require(type(self.observation) is Observation, "initiative_ci_observation_unbound")
        for value in (self.last_success_at, self.last_progress_at, self.progress_since):
            _optional_time(value, self.observation.read_at)
        _time(self.unavailable_reads)
        _time(self.next_recheck_at)
        c._require(self.next_recheck_at > self.observation.read_at, "initiative_ci_recheck_invalid")
        c._require(self.progress_since is None or self.observation.state in _WAITING,
                   "initiative_ci_progress_unverified")
        c._require((self.unavailable_reads > 0) == (self.observation.read_outcome == "unavailable"),
                   "initiative_ci_unavailable_reads_invalid")
        c._require(self.observation.read_outcome != "verified" or self.last_success_at == self.observation.read_at,
                   "initiative_ci_last_success_invalid")

    def to_record(self) -> dict:
        return asdict(self)

    @classmethod
    def load(cls, raw: object) -> Telemetry:
        try:
            if isinstance(raw, (str, bytes)):
                raw = json.loads(raw, object_pairs_hook=_unique)
            if type(raw) is not dict:
                raise c.Invalid("initiative_ci_telemetry_invalid")
            fields = dict(raw)
            observation = dict(fields.pop("observation"))
            subject = observation.pop("candidate")
            candidate = Candidate(**subject) if subject is not None else None
            return cls(Observation(candidate, **observation), **fields)
        except c.Invalid:
            raise
        except (KeyError, TypeError, ValueError):
            raise c.Invalid("initiative_ci_telemetry_invalid") from None


@dataclass(frozen=True, slots=True)
class Stall:
    state: Literal["queued", "running"]
    since: int
    last_progress_at: int | None
    next_recheck_at: int


def _unique(pairs: list[tuple[str, object]]) -> dict:
    value = dict(pairs)
    c._require(len(value) == len(pairs), "initiative_ci_telemetry_duplicate")
    return value


def _key(observation: Observation) -> tuple[State, str | None, int | None, int | None]:
    return observation.state, observation.check, observation.run_id, observation.attempt


def _interval(policy: Policy, failures: int) -> int:
    ceiling = policy.max_unavailable_backoff_seconds
    shift = min(max(failures - 1, 0), ceiling.bit_length())
    return min(policy.recheck_seconds << shift, ceiling)


def advance(previous: Telemetry | None, observation: Observation, policy: Policy) -> Telemetry:
    """Update read and progress times while keeping candidate generations independent."""
    if previous is not None:
        if observation.read_at < previous.observation.read_at:
            raise c.Conflict("initiative_ci_observation_out_of_order")
        if observation == previous.observation:
            return previous
        if previous.observation.candidate != observation.candidate:
            previous = None

    last_success = previous.last_success_at if previous else None
    last_progress = previous.last_progress_at if previous else None
    progress_since = None
    if observation.read_outcome == "verified":
        last_success = observation.read_at
        native = observation.native_progress_at
        prior = previous.observation if previous else None
        same_run = prior is not None and _key(prior) == _key(observation)
        if observation.state in _WAITING:
            if same_run and previous is not None and previous.progress_since is not None:
                progress_since = previous.progress_since
                if native is not None and (last_progress is None or native > last_progress):
                    progress_since = native
            else:
                progress_since = native if native is not None else observation.read_at
        if native is not None and (last_progress is None or native > last_progress):
            last_progress = native

    failures = 0
    if observation.read_outcome == "unavailable":
        failures = 1 + (previous.unavailable_reads if previous else 0)
    interval = _interval(policy, failures)
    return Telemetry(observation, last_success, last_progress, progress_since,
                     failures, observation.read_at + interval)


def unavailable(previous: Telemetry | None, now: int, reason: str) -> Observation:
    """Report a read outage without inventing a candidate or retaining failure authority."""
    candidate = previous.observation.candidate if previous is not None else None
    return Observation(candidate, "unavailable", reason, now, "unavailable")


def due(previous: Telemetry | None, now: int, *, wakeup: bool = False) -> bool:
    _time(now)
    return previous is None or wakeup or now >= previous.next_recheck_at


def stall(telemetry: Telemetry, policy: Policy, now: int) -> Stall | None:
    """Diagnose no progress only from a fresh, exact queued or running observation."""
    _time(now)
    observed, since = telemetry.observation, telemetry.progress_since
    state = observed.state
    if (state in ("queued", "running") and observed.read_outcome == "verified"
            and observed.read_at <= now <= telemetry.next_recheck_at and since is not None
            and observed.read_at - since >= policy.no_progress_seconds):
        return Stall(state, since, telemetry.last_progress_at, telemetry.next_recheck_at)
    return None


def diagnostic_expired(telemetry: Telemetry, policy: Policy, now: int) -> bool:
    """Retention applies to telemetry, independently of failure or delivery custody."""
    _time(now)
    return now - telemetry.observation.read_at >= policy.retention_seconds
