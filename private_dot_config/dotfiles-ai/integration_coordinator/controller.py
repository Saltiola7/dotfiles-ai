"""Default-off hosted orchestration over the single version-two ledger engine.

The entry point is deliberately lazy: disabled configuration reads no event,
credential, environment identity, Git object or provider. Live authority requires
native hosted identity, the reviewed policy and the separately delegated mutator.
"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager, ExitStack
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import time
from typing import Protocol, TypeAlias
import urllib.parse

from . import core as c
from . import github as g
from . import runtime as r

DISPATCH_LIMIT = 48 * 1024
POLICY_LIMIT = 128 * 1024
MAX_STEPS = 16
# A claim or release rereads and retries this many times when another writer moves the control tip.
EXCLUSION_APPEND_ATTEMPTS = 3


def _hash(value: object) -> str:
    return hashlib.sha256(c._canonical(value)).hexdigest()


def _enrollment_digest(config: HostedConfig) -> str:
    if not config.enabled or config.enrollment is None:
        raise c.Unavailable("coordinator_disabled")
    return _hash(asdict(config.enrollment))


def derived_exclusion_owner(config: HostedConfig, authority: Authority, role: str, subject: str) -> str:
    """Derive the shared-ledger owner digest from role, subject and live authority."""
    assert config.enrollment is not None
    return r.exclusion_owner(role, subject, _enrollment_digest(config),
                             config.enrollment.policy_digest, authority.receipt_digest)


def turn_principal(config: HostedConfig, ticket_handle: str) -> str:
    """Bind one ticket's tracked turn to the coordinator principal that outlives a tick.

    Role, subject, enrollment and policy identify the coordinator from one tick to the
    next. The per-invocation receipt deliberately takes no part: every tick has its own,
    so binding it here would make each tick replace the open turn the last one confirmed.
    The confirming receipt stays attributable through the reservation the same tick records.
    """
    enrollment = config.enrollment
    if not config.enabled or enrollment is None:
        raise c.Unavailable("coordinator_disabled")
    return _hash({"schema_version": 1, "kind": "turn_principal", "role": "turn", "subject": ticket_handle,
                  "enrollment": _enrollment_digest(config), "policy": enrollment.policy_digest})


def repair_principal(config: HostedConfig, repair: str) -> str:
    """Bind a repair's ref claim to the coordinator principal that outlives one dispatch.

    Role, the repair's own identity, enrollment and policy identify the claim from one
    dispatch to the next. The per-run receipt deliberately takes no part: a hosted dispatch's
    receipt differs per run, so binding it would leave a claim that an uncertain dispatch
    retained with no later owner able to reuse or release it. Each dispatch's authority is
    still proven where its appends are persisted. The claimed ref takes no part either: the
    release of an already-accepted repair runs before any pull request is observed. It stays
    in the claim row, where the ledger transition refuses another ref under the same owner.
    """
    enrollment = config.enrollment
    if not config.enabled or enrollment is None:
        raise c.Unavailable("coordinator_disabled")
    return _hash({"schema_version": 1, "kind": "repair_principal", "role": "repair", "subject": repair,
                  "enrollment": _enrollment_digest(config), "policy": enrollment.policy_digest})


# A refusal of a repair dispatch releases the repair's retained ref claim once something was
# learned: an authoritative answer from the provider, or a validated binding. Nothing is learned
# from a failed read, a lost answer or an answer that cannot be decoded, so those keep the claim
# for the next dispatch. Each awkward group shares its class with its opposite, an authoritative
# answer being raised Unavailable like a failed read and an undecodable one Invalid like the
# refusal of a validated binding, so both are named here.
AUTHORITATIVE_ANSWERS = frozenset({
    "native_source_changed", "dispatch_source_changed", "native_pr_repository_unbound",
    "native_pr_target_unbound", "native_merge_unbound", "native_pr_base_moved"})
UNDECODABLE_ANSWERS = frozenset({
    "native_json_invalid", "native_response_limit", "native_duplicate_key", "native_nonfinite_number",
    "native_object_invalid", "native_population_invalid", "native_text_invalid", "native_integer_invalid",
    "native_oid_invalid", "native_digest_invalid", "native_encoding_invalid", "native_blob_invalid",
    "native_time_invalid", "invalid_branch"})


def repair_refusal_definite(error: BaseException) -> bool:
    """Whether a refusal of a repair dispatch releases the repair's retained ref claim.

    A lost answer, a failed read or an undecodable answer learned nothing, so the claim is kept.
    An authoritative answer and a validated binding each refuse the dispatch for good, so it is
    released. The refusal itself is reported unchanged either way.
    """
    if isinstance(error, c.Ambiguous):
        return False
    if isinstance(error, c.Unavailable):
        return str(error) in AUTHORITATIVE_ANSWERS
    if isinstance(error, c.Invalid):
        return str(error) not in UNDECODABLE_ANSWERS
    return True


def native_guard_digest(target_digest: str, control_digest: str) -> str:
    return g.native_guard_digest(target_digest, control_digest)


@dataclass(frozen=True, slots=True)
class HostedConfig:
    enabled: bool = False
    enrollment: g.Enrollment | None = None
    check_plan: g.CheckPlan | None = None
    workflow_id: int | None = None
    workflow_path: str | None = None
    workflow_blob_oid: str | None = None
    shared_source_pin: str | None = None
    shared_source_repository: str | None = None
    job_name: str | None = None
    requester_ids: tuple[int, ...] = ()
    schema_version: int = 2
    initiative_local: bool = False
    refresh_right: bool = False

    def __post_init__(self) -> None:
        c._require(type(self.schema_version) is int and self.schema_version == 2, "hosted_schema")
        c._require(type(self.enabled) is bool, "hosted_enabled")
        c._require(type(self.initiative_local) is bool and (self.enabled or not self.initiative_local),
                   "initiative_local_policy")
        c._require(type(self.refresh_right) is bool and (self.enabled or not self.refresh_right),
                   "refresh_right_policy")
        if not self.enabled:
            c._require(self.enrollment is None and self.check_plan is None and self.workflow_id is None
                       and self.workflow_path is None and self.workflow_blob_oid is None
                       and self.shared_source_pin is None and self.shared_source_repository is None
                       and self.job_name is None and not self.requester_ids and not self.refresh_right,
                       "disabled_hosted_fields")
            return
        c._require(type(self.enrollment) is g.Enrollment and self.enrollment.enabled, "hosted_enrollment")
        c._require(type(self.check_plan) is g.CheckPlan, "hosted_check_plan")
        c._integer(self.workflow_id)
        c._require(isinstance(self.workflow_path, str) and re.fullmatch(
            r"\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml", self.workflow_path) is not None, "hosted_workflow")
        c._oid(self.workflow_blob_oid)
        c._oid(self.shared_source_pin)
        c._repository(self.shared_source_repository)
        c._require(isinstance(self.job_name, str) and 0 < len(self.job_name) <= 128
                   and all(32 <= ord(char) < 127 for char in self.job_name), "hosted_job")
        c._tuple(self.requester_ids, int, 128, 1)
        c._require(len(set(self.requester_ids)) == len(self.requester_ids), "hosted_requesters")
        for user in self.requester_ids:
            c._integer(user)
        assert self.enrollment is not None
        c._digest(self.enrollment.native_guard_digest)


def _config_data(config: HostedConfig) -> dict[str, object]:
    if not config.enabled:
        return {"schema_version": 2, "enabled": False}
    assert config.enrollment is not None and config.check_plan is not None
    return {"schema_version": 2, "enabled": True,
            "enrollment": {"schema_version": 2, **asdict(config.enrollment)},
            "check_plan": {"schema_version": 1, **asdict(config.check_plan)},
            "workflow_id": config.workflow_id, "workflow_path": config.workflow_path,
            "workflow_blob_oid": config.workflow_blob_oid, "shared_source_pin": config.shared_source_pin,
            "shared_source_repository": config.shared_source_repository, "job_name": config.job_name,
            "requester_ids": config.requester_ids,
            **({"initiative_local": True} if config.initiative_local else {}),
            **({"refresh_right": True} if config.refresh_right else {})}


def policy_identity(config: HostedConfig) -> str:
    """One policy identity; omit only its own enrollment.policy_digest field."""
    if not config.enabled:
        raise c.Unavailable("disabled_policy_has_no_live_identity")
    data = _config_data(config)
    enrollment = data["enrollment"]
    assert isinstance(enrollment, dict)
    enrollment.pop("policy_digest")
    return _hash(data)


def _policy_identity(config: HostedConfig) -> None:
    assert config.enrollment is not None
    if config.enrollment.policy_digest != policy_identity(config):
        raise c.Invalid("hosted_policy_identity")


def parse_config(raw: bytes) -> HostedConfig:
    data = g._object(g.decode_json(raw, POLICY_LIMIT))
    if data.get("enabled") is False:
        if set(data) != {"schema_version", "enabled"}:
            raise c.Invalid("disabled_hosted_fields")
        return HostedConfig(schema_version=g._integer(data["schema_version"]))
    names = {"schema_version", "enabled", "enrollment", "check_plan", "workflow_id", "workflow_path",
             "workflow_blob_oid", "shared_source_pin", "shared_source_repository", "job_name", "requester_ids",
             }
    if "initiative_local" in data:
        if data["initiative_local"] is not True:
            raise c.Invalid("initiative_local_policy")
        names.add("initiative_local")
    if "refresh_right" in data:
        if data["refresh_right"] is not True:
            raise c.Invalid("refresh_right_policy")
        names.add("refresh_right")
    if set(data) != names or data.get("enabled") is not True:
        raise c.Invalid("hosted_config_fields")
    config = HostedConfig(True, g.parse_enrollment(data["enrollment"]), g.parse_check_plan(data["check_plan"]),
        g._integer(data["workflow_id"]), g._text(data["workflow_path"], 256), g._oid(data["workflow_blob_oid"]),
        g._oid(data["shared_source_pin"]), g._text(data["shared_source_repository"], 201), g._text(data["job_name"], 128),
        tuple(g._integer(value) for value in g._array(data["requester_ids"], 128)),
        g._integer(data["schema_version"]), initiative_local=data.get("initiative_local") is True,
        refresh_right=data.get("refresh_right") is True)
    _policy_identity(config)
    return config


@dataclass(frozen=True, slots=True)
class HostContext:
    repository: str
    run_id: int
    attempt: int
    event_name: str
    ref: str
    workflow_sha: str
    implementation_ref: str
    implementation_repository: str

    def __post_init__(self) -> None:
        c._repository(self.repository)
        c._integer(self.run_id)
        c._integer(self.attempt)
        c._require(self.event_name in {"workflow_dispatch", "workflow_run", "schedule"}, "host_event")
        c._oid(self.workflow_sha)
        c._oid(self.implementation_ref)
        c._repository(self.implementation_repository)
        c._require(isinstance(self.ref, str) and len(self.ref) <= 300, "host_ref")


@dataclass(frozen=True, slots=True)
class VerifiedHost:
    invocation: r.Invocation
    actor_id: int
    event_name: str
    receipt_digest: str

    def __post_init__(self) -> None:
        c._require(type(self.invocation) is r.Invocation)
        c._integer(self.actor_id)
        c._require(self.event_name in {"workflow_dispatch", "workflow_run", "schedule"})
        c._digest(self.receipt_digest)


@dataclass(frozen=True, slots=True)
class OperatorAuthority:
    """Qualified local port result, not accepted from hosted/caller JSON."""
    invocation: r.OperatorInvocation
    receipt_digest: str
    expected_handle: str
    expected_generation: int
    refresh_right: bool = False

    def __post_init__(self) -> None:
        c._require(type(self.invocation) is r.OperatorInvocation)
        c._digest(self.receipt_digest)
        c._handle(self.expected_handle)
        c._integer(self.expected_generation)
        c._require(type(self.refresh_right) is bool, "refresh_right_policy")


Authority: TypeAlias = VerifiedHost | OperatorAuthority


class QuiescencePort(Protocol):
    def quiescent(self, invocation: r.InvocationIdentity) -> bool: ...


class HostPort(Protocol):
    def verify(self, config: HostedConfig, context: HostContext) -> VerifiedHost: ...
    def quiescent(self, invocation: r.InvocationIdentity) -> bool: ...


class NativeHost:
    """GET-only hosted provenance before the mutator credential is accessed."""

    def __init__(self, transport: g.Transport) -> None:
        self.transport = transport
        self._config: HostedConfig | None = None

    @classmethod
    def for_reconciliation(cls, transport: g.Transport, config: HostedConfig) -> QuiescencePort:
        """Read historical native custody without claiming a current hosted job."""
        if not config.enabled:
            raise c.Unavailable("coordinator_disabled")
        _policy_identity(config)
        reader = cls(transport)
        reader._config = config
        return reader

    def _get(self, repository: str, path: str) -> dict[str, object]:
        try:
            return g._object(self.transport.request("GET", f"repos/{repository}/{path}"))
        except g.ApiFailure:
            raise c.Unavailable("host_native_identity_unavailable") from None

    def _workflow(self, config: HostedConfig, run: dict[str, object]) -> str:
        assert config.enrollment is not None and config.workflow_path is not None
        sha = g._oid(run.get("head_sha"))
        if (run.get("workflow_id") != config.workflow_id or run.get("path") != config.workflow_path
                or run.get("head_branch") != config.enrollment.default_branch
                or g._object(run.get("repository")).get("id") != config.enrollment.repository_id
                or g._object(run.get("repository")).get("full_name") != config.enrollment.repository):
            raise c.Unavailable("host_native_workflow_unbound")
        blob = self._get(config.enrollment.repository,
                         f"contents/{config.workflow_path}?ref={urllib.parse.quote(sha, safe='')}")
        if blob.get("type") != "file" or blob.get("sha") != config.workflow_blob_oid:
            raise c.Unavailable("host_workflow_source_unqualified")
        return _hash({"repository": config.enrollment.repository, "workflow_id": config.workflow_id,
                      "path": config.workflow_path, "blob": config.workflow_blob_oid,
                      "implementation_repository": config.shared_source_repository, "implementation_ref": config.shared_source_pin})

    def _jobs(self, config: HostedConfig, run_id: int, attempt: int) -> list[dict[str, object]]:
        assert config.enrollment is not None
        value = self._get(config.enrollment.repository, f"actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100&page=1")
        jobs = [g._object(item) for item in g._array(value.get("jobs"), 100)]
        if type(value.get("total_count")) is not int or value["total_count"] != len(jobs):
            raise c.Unavailable("host_job_inventory_unavailable")
        return jobs

    @staticmethod
    def _invocation(run_id: int, attempt: int, job_id: int) -> str:
        return _hash({"run_id": run_id, "attempt": attempt, "job_id": job_id})

    def verify(self, config: HostedConfig, context: HostContext) -> VerifiedHost:
        if not config.enabled or config.enrollment is None:
            raise c.Unavailable("coordinator_disabled")
        enrollment = config.enrollment
        if (context.repository != enrollment.repository or context.ref != f"refs/heads/{enrollment.default_branch}"
                or context.implementation_ref != config.shared_source_pin
                or context.implementation_repository != config.shared_source_repository):
            raise c.Unavailable("host_context_unqualified")
        run = self._get(enrollment.repository, f"actions/runs/{context.run_id}")
        if (run.get("id") != context.run_id or run.get("run_attempt") != context.attempt
                or run.get("event") != context.event_name or run.get("head_sha") != context.workflow_sha
                or run.get("status") != "in_progress"):
            raise c.Unavailable("host_run_unqualified")
        workflow_digest = self._workflow(config, run)
        actor = g._integer(g._object(run.get("actor")).get("id"))
        triggering = g._integer(g._object(run.get("triggering_actor")).get("id"))
        if context.event_name == "workflow_dispatch" and (actor not in config.requester_ids or triggering not in config.requester_ids):
            raise c.Unavailable("host_requester_not_enrolled")
        jobs = [job for job in self._jobs(config, context.run_id, context.attempt) if job.get("name") == config.job_name]
        if len(jobs) != 1:
            raise c.Unavailable("host_job_ambiguous")
        job = jobs[0]
        labels = g._array(job.get("labels"), 64)
        if (job.get("run_id") != context.run_id or job.get("run_attempt") != context.attempt
                or job.get("status") != "in_progress" or job.get("runner_group_name") != "GitHub Actions"
                or "self-hosted" in labels):
            raise c.Unavailable("host_job_unqualified")
        invocation = r.Invocation(context.run_id, context.attempt,
            self._invocation(context.run_id, context.attempt, g._integer(job.get("id"))), workflow_digest)
        self._config = config
        return VerifiedHost(invocation, actor, context.event_name, _hash({"run": run, "job": job, "workflow": workflow_digest}))

    def quiescent(self, invocation: r.InvocationIdentity) -> bool:
        if not isinstance(invocation, r.Invocation):
            raise c.Unavailable("operator_custody_requires_local_proof")
        config = self._config
        if config is None or config.enrollment is None:
            raise c.Unavailable("host_identity_not_qualified")
        run = self._get(config.enrollment.repository, f"actions/runs/{invocation.run_id}/attempts/{invocation.attempt}")
        if (run.get("id") != invocation.run_id or run.get("run_attempt") != invocation.attempt
                or self._workflow(config, run) != invocation.workflow_digest):
            raise c.Unavailable("host_prior_invocation_unbound")
        jobs = [job for job in self._jobs(config, invocation.run_id, invocation.attempt)
                if self._invocation(invocation.run_id, invocation.attempt, g._integer(job.get("id"))) == invocation.invocation_id]
        if len(jobs) != 1 or jobs[0].get("name") != config.job_name:
            raise c.Unavailable("host_prior_job_unbound")
        return run.get("status") == "completed" and jobs[0].get("status") == "completed"


class Adapter(Protocol):
    @property
    def enrollment(self) -> g.Enrollment: ...
    @property
    def plan(self) -> g.CheckPlan | None: ...
    def observe_policy(self) -> g.TargetGuards: ...
    def observe_control(self) -> str: ...
    def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]: ...
    def append(self, request: r.AppendRequest) -> str: ...
    def observe_pr(self, number: int) -> g.PullFacts: ...
    def observe_maintenance(self, number: int) -> g.MaintenanceFacts: ...
    def get(self, path: str) -> object: ...
    def projection(self, source: r.SourceSeries, head: str, base: str) -> r.Projection: ...
    def candidate(self, ticket: r.Ticket, generation: int, projection: r.Projection) -> r.Candidate: ...
    def qualify(self, candidate: r.Candidate, pr_number: int) -> c.Qualification: ...
    def refresh(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.RefreshResult: ...
    def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery: ...
    def reconcile(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.RefreshResult | r.Delivery | r.NoEffect: ...


class ExclusionClient(Protocol):
    def configuration(self) -> tuple[HostedConfig, Adapter]: ...


class EnrolledExclusionPort:
    """Production shared-ledger port backed by the enrolled LocalClient/GitHub."""

    def __init__(self, connect: Callable[[], AbstractContextManager[ExclusionClient]],
                 authority: Callable[[ExclusionClient, HostedConfig], Authority],
                 *, role: str, subject: str, repository: str, refs: tuple[str, ...]) -> None:
        c._require(role in r.EXCLUSION_ROLES, "exclusion_owner_role")
        subject = c._text(subject)
        c._require(len(subject) <= 256, "exclusion_owner_subject")
        c._repository(repository)
        selected = tuple(refs)
        c._require(selected == tuple(sorted(set(selected))) and bool(selected), "invalid_exclusion_refs")
        self.connect, self.authority = connect, authority
        self.role, self.subject, self.repository, self.refs = role, subject, repository, selected

    def _call(self, action: str, owner: str, repository: str, refs: tuple[str, ...]) -> None:
        if (owner != self.subject or repository != self.repository
                or tuple(refs) != self.refs):
            raise c.Conflict("exclusion_owner_mismatch")
        with self.connect() as client:
            config, adapter = client.configuration()
            holder = self.authority(client, config)
            if action == "claim":
                claim_exclusion(config, holder, adapter, self.subject, repository, tuple(refs), role=self.role)
            elif action == "release":
                release_exclusion(config, holder, adapter, self.subject, repository, tuple(refs), role=self.role)
            else:
                raise c.Invalid("exclusion_action_invalid")

    def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
        self._call("claim", owner, repository, refs)

    def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
        self._call("release", owner, repository, refs)


@dataclass(frozen=True, slots=True)
class Report:
    status: str
    handle: str | None = None
    control_head: str | None = None
    detail: str | None = None


def _policy(adapter: Adapter, config: HostedConfig) -> None:
    if adapter.enrollment != config.enrollment or adapter.plan != config.check_plan:
        raise c.Unavailable("host_adapter_configuration_changed")
    target = adapter.observe_policy()
    assert config.enrollment is not None
    if target.digest != config.enrollment.native_guard_digest:
        raise c.Unavailable("native_policy_changed")


def _list_turn_records(adapter: Adapter, head: str, records: dict[str, bytes]) -> tuple[dict[str, bytes], frozenset[str]]:
    """List the closed turn directory; an unreadable turn holds its ticket, an unlistable one holds every ticket."""
    if any(path.startswith("integration/v2/turns/") for path in records):
        return records, frozenset()
    lister = getattr(adapter, "list_turns", None)
    file_at = getattr(adapter, "file_at", None)
    if not callable(lister) or not callable(file_at):
        return records, frozenset()
    try:
        paths = list(lister(head))
    except c.Unavailable:
        # No turn can then be proved open or closed, so no ticket may progress on a guess.
        held: set[str] = set()
        for path in records:
            if path.startswith("integration/v2/tickets/") or path.startswith("integration/v2/archive/tickets/"):
                suffix = path.rsplit("/", 1)[-1]
                if suffix.endswith(".json"):
                    held.add(suffix[:-5])
        return records, frozenset(held)
    updates: dict[str, bytes] = {}
    held = set()
    for path in paths:
        name = path.rsplit("/", 1)[-1]
        if not name.endswith(".json"):
            raise c.Unavailable("tracked_turn_path_identity")
        ticket_handle = name[:-5]
        if path in records:
            continue
        try:
            raw = file_at(head, path)
        except c.Unavailable:
            held.add(ticket_handle)
            continue
        if raw is None:
            held.add(ticket_handle)
            continue
        updates[path] = raw
    return {**records, **updates}, frozenset(held)


def _read_state(adapter: Adapter, config: HostedConfig, handles: tuple[str, ...] = ()
                ) -> tuple[str, r.RuntimeSnapshot, frozenset[str]]:
    _policy(adapter, config)
    head, records = adapter.read_control(handles)
    records, held = _list_turn_records(adapter, head, records)
    state = r.load_snapshot(records)
    assert config.enrollment is not None
    enrollment = config.enrollment
    if (state.target.repository, state.target.default_branch, state.target.root_oid, state.target.policy_digest) != (
            enrollment.repository, enrollment.default_branch, enrollment.root_oid, enrollment.policy_digest):
        raise c.Unavailable("native_ledger_authority_changed")
    return head, state, held


def _read(adapter: Adapter, config: HostedConfig, handles: tuple[str, ...] = ()) -> tuple[str, r.RuntimeSnapshot]:
    head, state, _held = _read_state(adapter, config, handles)
    return head, state


def _operation(host: Authority, state: r.RuntimeSnapshot, kind: str, handle: str | None) -> str:
    return _hash({"invocation": asdict(host.invocation), "prior": state.target.last_operation,
                  "generation": state.target.generation, "kind": kind, "handle": handle})


def _persist(adapter: Adapter, config: HostedConfig, host: Authority, head: str,
             before: r.RuntimeSnapshot, after: r.RuntimeSnapshot, kind: str, handle: str | None) -> str:
    _policy(adapter, config)
    assert config.enrollment is not None
    request = r.build_append(before, after, head, config.enrollment.control_branch,
                             _operation(host, before, kind, handle))
    with r.persist_context(config, host, request):
        if config.initiative_local:
            guard = getattr(adapter, "initiative_guard", None)
            if guard is None:
                raise c.Unavailable("initiative_private_authority_required")
            # Refuse a stopped scheduler before submitting the transition. The
            # adapter reacquires this lock at each native write, after its reads.
            with guard(*g.initiative_transition(request), None):
                pass
        return adapter.append(request)


Dispatch: TypeAlias = tuple[r.Ticket | r.ValidationRepair, r.Obligation, c.Admission | None]


def _turn_refs(head_ref: str, base_ref: str) -> tuple[str, str]:
    try:
        return r.turn_exclusion_refs(head_ref, base_ref)
    except (c.Invalid, TypeError):
        raise c.Conflict("exclusion_visibility_missing") from None


def _claim_refs(refs: object) -> tuple[str, ...]:
    try:
        selected = r._reservation_refs(tuple(refs) if isinstance(refs, (tuple, list)) else refs)
    except (c.Invalid, TypeError):
        raise c.Conflict("exclusion_refs_required") from None
    if not selected:
        raise c.Conflict("exclusion_refs_required")
    return selected


def claim_exclusion(config: HostedConfig, authority: Authority, adapter: Adapter,
                    owner: str, repository: str, refs: tuple[str, ...], *,
                    role: str = "freeze", handles: tuple[str, ...] = (),
                    principal: str | None = None) -> Report:
    """Persist one shared exclusion claim through the expected-head CAS append.

    ``handles`` names the ticket records each reread must also load, as the caller's own reads do.
    ``principal`` is the ledger owner of a claim that must outlive one invocation, such as a
    repair's; it replaces the owner derived from the authority's receipt. The authority is still
    required, and is still the one proven at each append.
    """
    if not config.enabled:
        raise c.Unavailable("coordinator_disabled")
    _policy_identity(config)
    if not isinstance(authority, (VerifiedHost, OperatorAuthority)):
        raise c.Invalid("authority_binding")
    c._digest(owner)
    c._repository(repository)
    selected = _claim_refs(refs)
    bound_owner = derived_exclusion_owner(config, authority, role, owner)
    if principal is not None:
        c._digest(principal)
        bound_owner = principal
    head = ""
    for attempt in range(EXCLUSION_APPEND_ATTEMPTS):
        head, before = _read(adapter, config, handles)
        if repository != before.target.repository:
            raise c.Conflict("exclusion_repository")
        after = r.claim_exclusion(before, bound_owner, repository, selected)
        if after == before:
            return Report("claimed", control_head=head)
        try:
            head = _persist(adapter, config, authority, head, before, after,
                            "claim_exclusion", None)
        except c.Conflict as error:
            # Another writer moved the control tip between the read and the append. The
            # same owner's identical claim is idempotent, so reread and retry, bounded.
            if str(error) != "control_tip_changed" or attempt + 1 == EXCLUSION_APPEND_ATTEMPTS:
                raise
            continue
        except c.Ambiguous:
            reread_head, reread = _read(adapter, config, handles)
            held = next((claim for claim in reread.target.exclusions if claim.owner == bound_owner), None)
            if (held is not None and held.repository == repository
                    and tuple(held.refs) == selected):
                return Report("claimed", control_head=reread_head)
            raise
        break
    return Report("claimed", control_head=head)


def release_exclusion(config: HostedConfig, authority: Authority, adapter: Adapter,
                      owner: str, repository: str | None = None,
                      refs: tuple[str, ...] | None = None, *, role: str = "freeze",
                      handles: tuple[str, ...] = (), principal: str | None = None) -> Report:
    """Release only the matching owner's persisted claim; absence is idempotent.

    ``handles`` names the ticket records each reread must also load, as the caller's own reads do.
    ``principal`` is the ledger owner of a claim that must outlive one invocation, as for a claim.
    """
    if not config.enabled:
        raise c.Unavailable("coordinator_disabled")
    _policy_identity(config)
    if not isinstance(authority, (VerifiedHost, OperatorAuthority)):
        raise c.Invalid("authority_binding")
    c._digest(owner)
    selected = None if refs is None else _claim_refs(refs)
    if repository is not None:
        c._repository(repository)
    bound_owner = derived_exclusion_owner(config, authority, role, owner)
    if principal is not None:
        c._digest(principal)
        bound_owner = principal
    head = ""
    for attempt in range(EXCLUSION_APPEND_ATTEMPTS):
        head, before = _read(adapter, config, handles)
        after = r.release_exclusion(before, bound_owner, repository, selected)
        if after == before:
            return Report("released", control_head=head)
        try:
            head = _persist(adapter, config, authority, head, before, after,
                            "release_exclusion", None)
        except c.Conflict as error:
            # As for a claim: a moved tip is reread and retried, so a release is never stranded.
            if str(error) != "control_tip_changed" or attempt + 1 == EXCLUSION_APPEND_ATTEMPTS:
                raise
            continue
        except c.Ambiguous:
            reread_head, reread = _read(adapter, config, handles)
            held = next((claim for claim in reread.target.exclusions if claim.owner == bound_owner), None)
            if held is None:
                return Report("released", control_head=reread_head)
            if (repository is None or held.repository == repository) and (
                    selected is None or tuple(held.refs) == selected):
                raise
            return Report("released", control_head=reread_head)
        break
    return Report("released", control_head=head)


def _dispatch(raw: bytes, config: HostedConfig, host: VerifiedHost) -> Dispatch:
    if type(raw) is not bytes or len(raw) > DISPATCH_LIMIT:
        raise c.Invalid("dispatch_envelope_size")
    body = g._object(g.decode_json(raw, DISPATCH_LIMIT))
    if set(body) != {"schema_version", "policy_digest", "ticket", "obligation"} or type(body["schema_version"]) is not int or body["schema_version"] != 2:
        raise c.Invalid("dispatch_envelope_fields")
    assert config.enrollment is not None
    c._digest(body["policy_digest"])
    if body["policy_digest"] != config.enrollment.policy_digest:
        raise c.Unavailable("dispatch_policy_changed")
    obligation = r.decode("obligation", c._canonical(body["obligation"]))
    assert isinstance(obligation, r.Obligation)
    if g._object(body["ticket"]).get("kind") == "validation_repair":
        request = r.decode("validation_repair", c._canonical(body["ticket"]))
        assert isinstance(request, r.ValidationRepair)
        # The old source/requester belongs to the pinned ledger, never this
        # caller. Native host identity is checked before even an archive CAS.
        return request, obligation, None
    ticket = r.decode("ticket", c._canonical(body["ticket"]))
    assert isinstance(ticket, r.Ticket)
    assert config.enrollment is not None
    if ticket.delivery_mode == "admin" and not config.enrollment.review_exception:
        raise c.Unavailable("task_admin_not_enrolled")
    if ticket.operation == "refresh_only" and not config.refresh_right:
        raise c.Unavailable("refresh_operation_not_authorized")
    if (ticket.source.repository != config.enrollment.repository
            or ticket.requester_digest != r.requester_digest(config.enrollment.repository, host.actor_id)):
        raise c.Unavailable("dispatch_requester_binding")
    admission = c.Admission(c.identity(ticket.source), ticket.requester_digest, config.enrollment.policy_digest,
        _hash({"host": host.receipt_digest, "source": c.identity(ticket.source), "descriptor": _hash(body)}))
    return ticket, obligation, admission


def _outcome(state: r.RuntimeSnapshot, ticket: r.Ticket, proof: r.RefreshResult | r.Delivery | r.NoEffect) -> r.RuntimeSnapshot:
    if isinstance(proof, r.RefreshResult):
        return r.record_projection(state, ticket.handle, ticket.generation, proof)
    if isinstance(proof, r.Delivery):
        return r.record_delivery(state, ticket.handle, ticket.generation, proof)
    if isinstance(proof, r.NoEffect):
        return r.resolve_no_effect(state, ticket.handle, ticket.generation, proof)
    raise c.Invalid("native_outcome_type")


def _repair_admission(adapter: Adapter, config: HostedConfig, host: VerifiedHost, head: str,
                      state: r.RuntimeSnapshot, ticket: r.Ticket, expected: r.Obligation,
                      admission: c.Admission) -> tuple[str, r.RuntimeSnapshot]:
    predecessor = ticket.predecessor
    assert predecessor is not None
    actual = state.obligation(ticket.obligation_handle)
    if expected.handle != actual.handle or expected.grant_digest != actual.grant_digest:
        raise c.Conflict("repair_root_grant_changed")
    authorization = ticket.source.authority_digest
    if actual.current_ticket != predecessor:
        # Only the identical accepted successor is an idempotent retry. The
        # immutable original request never overwrites the newer current index.
        result = r.supersede(state, ticket.obligation_handle, predecessor, ticket, admission, authorization)
        return head, result
    old = state.ticket(predecessor)
    if (old.state != r.State.REPAIR_PENDING or old.reservation is not None
            or old.requester_digest != ticket.requester_digest or expected.current_ticket != predecessor):
        raise c.Conflict("repair_predecessor_changed")
    observations = {(actual.repair_count, actual.revision_count, actual.repair_owner)}
    if actual.repair_owner == authorization and actual.repair_count > 0:
        observations.add((actual.repair_count - 1, actual.revision_count, None))
    # An incoming index is an expected observation, not a counter assignment.
    # Accept either our reserved snapshot or its exact preceding unreserved one.
    # Archive links may advance independently; current/grant/counters may not.
    if (expected.repair_count, expected.revision_count, expected.repair_owner) not in observations:
        raise c.Conflict("repair_counter_observation_changed")
    owned = r.reserve_repair(state, ticket.obligation_handle, predecessor, authorization)
    if owned != state:
        head = _persist(adapter, config, host, head, state, owned, "repair_owner", ticket.handle)
    head, state = _read(adapter, config, (ticket.handle, predecessor, ticket.obligation_handle))
    successor = r.supersede(state, ticket.obligation_handle, predecessor, ticket, admission, authorization)
    if successor != state:
        head = _persist(adapter, config, host, head, state, successor, "supersede", ticket.handle)
    return head, successor


def run(config: HostedConfig, context_loader: Callable[[], HostContext], host_factory: Callable[[], HostPort],
        adapter_factory: Callable[[], Adapter], dispatch_loader: Callable[[], bytes] | None = None) -> Report:
    if not config.enabled:
        return Report("disabled")
    _policy_identity(config)
    if config.initiative_local:
        raise c.Unavailable("initiative_private_authority_required")
    context = context_loader()
    host_port = host_factory()
    host = host_port.verify(config, context)
    incoming: Dispatch | None = None
    if host.event_name == "workflow_dispatch":
        if dispatch_loader is None:
            raise c.Unavailable("dispatch_input_unavailable")
        raw = dispatch_loader()
        if raw:
            incoming = _dispatch(raw, config, host)
    adapter = adapter_factory()  # Explicit delegated credential is accessed only after host/source preflight.
    handles: tuple[str, ...] = ()
    if incoming is not None:
        item, expected, _ = incoming
        if isinstance(item, r.ValidationRepair):
            handles = (item.original_handle, r.validation_repair_handle(item), expected.handle)
        else:
            handles = tuple(dict.fromkeys((item.handle, expected.handle,
                *((item.predecessor,) if item.predecessor is not None else ()))))
    head, state = _read(adapter, config, handles)

    def release_repair_claim(head: str, owner: str) -> tuple[str, r.RuntimeSnapshot]:
        """Release the repair's ref claim through the bounded shared release path."""
        release_exclusion(config, host, adapter, owner, role="repair", handles=handles, principal=owner)
        return _read(adapter, config, handles)

    if incoming is not None:
        item, expected, admission = incoming
        if isinstance(item, r.ValidationRepair):
            old = state.lookup_ticket(item.original_handle)
            assert config.enrollment is not None
            if (old.source.repository != config.enrollment.repository
                    or old.requester_digest != r.requester_digest(config.enrollment.repository, host.actor_id)):
                raise c.Unavailable("dispatch_requester_binding")
            if old.delivery_mode == "admin" and not config.enrollment.review_exception:
                raise c.Unavailable("task_admin_not_enrolled")
            admission = c.Admission(c.identity(old.source), old.requester_digest, config.enrollment.policy_digest,
                _hash({"host": host.receipt_digest, "validation_repair": c.identity(item)}))
        # Recover a crash after supersession before consuming the reserved repair
        # headroom. This moves only terminal metadata; source/outcomes stay intact.
        def completion_unresolved(ticket_handle: str) -> bool:
            entry = next((row for row in state.target.completions
                          if row.ticket_handle == ticket_handle), None)
            return entry is None or (entry.receipt_digest is None and entry.failure_digest is None)

        for _ in range(MAX_STEPS):
            terminal = next((value for value in state.tickets if value.state in r.TERMINAL
                             and not (value.state == r.State.DELIVERED and completion_unresolved(value.handle))), None)
            if terminal is None:
                break
            archived = r.archive(state, terminal.handle)
            _persist(adapter, config, host, head, state, archived, "admission_archive", terminal.handle)
            head, state = _read(adapter, config, handles)
        assert admission is not None
        handle = r.validation_repair_handle(item) if isinstance(item, r.ValidationRepair) else item.handle
        # The ref claim's ledger owner is the repair's principal, the same from one dispatch to
        # the next, so a later dispatch reuses or releases what an uncertain one retained.
        repair_owner = (repair_principal(config, c.identity(item))
                        if isinstance(item, r.ValidationRepair) or item.predecessor is not None else None)
        # A verified archived duplicate remains idempotent even though its PR is closed.
        existing = next((value for value in (*state.tickets, *(entry.ticket for entry in state.archives))
                         if value.handle == handle), None)
        if existing is not None and repair_owner is not None:
            head, state = release_repair_claim(head, repair_owner)
        subject = state.lookup_ticket(item.original_handle) if isinstance(item, r.ValidationRepair) else item
        repair_ref = None

        def release_after_error(error: BaseException) -> None:
            if repair_owner is None:
                return
            try:
                _, reread = _read(adapter, config, handles)
                persisted = any(value.handle == handle for value in
                                (*reread.tickets, *(entry.ticket for entry in reread.archives)))
                # A definite refusal releases the repair's ref, also when this owner's claim was
                # already there. An uncertain outcome keeps it until the next dispatch.
                if persisted or repair_refusal_definite(error):
                    release_exclusion(config, host, adapter, repair_owner, role="repair", handles=handles,
                                      principal=repair_owner)
            except (c.Conflict, c.Invalid, c.Unavailable, c.Ambiguous) as refused:
                # The release is part of the outcome: a claim left behind is never silent.
                raise refused from error

        if existing is None:
            assert config.enrollment is not None
            if isinstance(item, r.Ticket) and item.operation == "refresh_only":
                if not config.refresh_right:
                    raise c.Unavailable("refresh_operation_not_authorized")
                observed = adapter.observe_maintenance(item.source.pr_number)
                if observed.merged:
                    raise c.Unavailable("dispatch_source_changed")
                adoption = item.refresh_adoption
                if adoption is None:
                    raise c.Conflict("refresh_adoption_required")
                if (adoption.pr_number != observed.number
                        or adoption.reviewed_state != ("draft" if observed.draft else "ready")
                        or adoption.expected_head != observed.head
                        or adoption.observed_base != observed.base
                        or adoption.expected_head != item.current_head
                        or adoption.policy_digest != config.enrollment.policy_digest
                        or adoption.source_digest != c.identity(item.source)):
                    raise c.Conflict("refresh_adoption_changed")
            else:
                # The observation's refusals follow the admission's rule for the repair's claim. An
                # authoritative answer that refuses this dispatch releases the retained claim; a
                # failed read or an undecodable answer has learned nothing, and keeps it.
                try:
                    pr = adapter.observe_pr(subject.source.pr_number)
                    if (pr.merged or pr.head != subject.current_head
                            or pr.base_ref != config.enrollment.default_branch
                            or pr.head_ref in {config.enrollment.default_branch, "main", "master",
                                               config.enrollment.control_branch}):
                        raise c.Unavailable("dispatch_source_changed")
                    if repair_owner is not None:
                        repair_ref = r.full_ref(pr.head_ref)
                except (c.Conflict, c.Invalid, c.Unavailable, c.Ambiguous) as error:
                    release_after_error(error)
                    raise
            if repair_owner is not None:
                if repair_ref is None:
                    raise c.Conflict("exclusion_visibility_missing")
                # The same bounded claim path as a publication claim: a moved control tip is reread.
                # The claim and the reread after it share the admission's handler: a failed reread
                # is reported, and keeps or releases the claim by the admission's own rule.
                try:
                    claim_exclusion(config, host, adapter, repair_owner, config.enrollment.repository,
                                    (repair_ref,), role="repair", handles=handles, principal=repair_owner)
                    head, state = _read(adapter, config, handles)
                except (c.Conflict, c.Invalid, c.Unavailable, c.Ambiguous) as error:
                    release_after_error(error)
                    raise

        if isinstance(item, r.ValidationRepair):
            try:
                admitted = r.validation_repair(state, item, expected, admission)
                if admitted != state:
                    head = _persist(adapter, config, host, head, state, admitted, "validation_repair", handle)
                elif admitted.obligation(expected.handle).current_ticket != handle:
                    if repair_owner is not None:
                        head, state = release_repair_claim(head, repair_owner)
                    return Report("accepted", handle, head, "historical_validation_repair")
            except (c.Conflict, c.Invalid, c.Unavailable, c.Ambiguous) as error:
                release_after_error(error)
                raise
            else:
                if repair_owner is not None:
                    head, state = release_repair_claim(head, repair_owner)
        elif item.predecessor is None:
            admitted = r.admit_authenticated(state, item, expected, admission)
            if admitted != state:
                head = _persist(adapter, config, host, head, state, admitted, "admit", handle)
        else:
            try:
                head, admitted = _repair_admission(adapter, config, host, head, state, item, expected, admission)
            except (c.Conflict, c.Invalid, c.Unavailable, c.Ambiguous) as error:
                release_after_error(error)
                raise
            else:
                if repair_owner is not None:
                    head, state = release_repair_claim(head, repair_owner)
        if existing is not None and existing.state == r.State.DELIVERED:
            completion = next((entry for entry in state.target.completions
                               if entry.ticket_handle == handle), None)
            if completion is not None and completion.failure_digest is not None:
                return Report("failed", handle, head, "native_push_checks_failed")
            archived_exists = not any(row.handle == handle for row in state.tickets)
            if archived_exists:
                return Report("delivered", handle, head)
            # Pending, unobserved or unarchived completion is revisited through the shared scheduler.
    return advance(config, host, host_port, adapter, handles)


def _initiative_actor(config: HostedConfig, authority: OperatorAuthority) -> None:
    if not config.initiative_local or not config.enabled or type(authority) is not OperatorAuthority:
        raise c.Unavailable("initiative_private_authority_required")
    assert config.enrollment is not None
    _policy_identity(config)
    actor = authority.invocation.requester_id
    if actor not in config.enrollment.mutator_user_ids or actor not in config.requester_ids:
        raise c.Unavailable("initiative_requester_not_enrolled")


def _refresh_native_check(ticket: r.Ticket, before: r.RuntimeSnapshot, adapter: Adapter) -> None:
    observed = adapter.observe_maintenance(ticket.source.pr_number)
    if observed.merged:
        raise c.Conflict("initiative_admission_native_source_changed")
    adoption = ticket.refresh_adoption
    if adoption is None:
        raise c.Conflict("refresh_adoption_required")
    if (adoption.pr_number != observed.number
            or adoption.reviewed_state != ("draft" if observed.draft else "ready")
            or adoption.expected_head != observed.head or adoption.observed_base != observed.base
            or adoption.expected_head != ticket.current_head
            or adoption.source_digest != c.identity(ticket.source)
            or adoption.policy_digest != before.target.policy_digest):
        raise c.Conflict("refresh_adoption_changed")


def _require_refresh_authority(config: HostedConfig, authority: Authority, ticket: r.Ticket) -> None:
    needs = ticket.operation == "refresh_only" or (config.initiative_local and ticket.guarded_refresh)
    if not needs:
        return
    allowed = config.refresh_right and (not isinstance(authority, OperatorAuthority) or authority.refresh_right)
    if not allowed:
        raise c.Unavailable("refresh_operation_not_authorized")


def admit_initiative(config: HostedConfig, authority: OperatorAuthority, adapter: Adapter,
                     ticket: r.Ticket, obligation: r.Obligation) -> Report:
    """Admit one source from the private lifecycle owner without a hosted handoff."""
    _initiative_actor(config, authority)
    _require_refresh_authority(config, authority, ticket)
    assert config.enrollment is not None
    if (ticket.handle != authority.expected_handle or ticket.obligation_handle != obligation.handle
            or obligation.current_ticket != ticket.handle or ticket.source.repository != config.enrollment.repository
            or ticket.requester_digest != r.requester_digest(config.enrollment.repository, authority.invocation.requester_id)
            or ticket.delivery_mode != "ordinary" or ticket.operation not in {"merge", "refresh_only"}
            or ticket.predecessor is not None
            or obligation.repair_count != 0 or obligation.revision_count != 1 or obligation.repair_owner is not None):
        raise c.Conflict("initiative_admission_subject_changed")
    head, before = _read(adapter, config, (ticket.handle, obligation.handle))
    proof = c.Admission(c.identity(ticket.source), ticket.requester_digest, config.enrollment.policy_digest,
                        _hash({"authority": authority.receipt_digest, "source": c.identity(ticket.source),
                               "obligation": c.identity(obligation)}))
    after = r.admit_authenticated(before, ticket, obligation, proof)
    if after == before:
        return Report("accepted", ticket.handle, head)
    if before.target.generation + 1 != authority.expected_generation:
        raise c.Conflict("initiative_admission_generation_changed")
    if ticket.operation == "refresh_only":
        _refresh_native_check(ticket, before, adapter)
    else:
        pr = adapter.observe_pr(ticket.source.pr_number)
        if (pr.merged or pr.head != ticket.source.head or pr.base != ticket.source.base
                or pr.base_ref != config.enrollment.default_branch
                or pr.head_ref in {config.enrollment.default_branch, "main", "master", config.enrollment.control_branch}):
            raise c.Conflict("initiative_admission_native_source_changed")
    head = _persist(adapter, config, authority, head, before, after, "admit", ticket.handle)
    return Report("accepted", ticket.handle, head)


def advance_initiative(config: HostedConfig, authority: OperatorAuthority, host_port: QuiescencePort,
                       adapter: Adapter, obligation_handle: str) -> Report:
    """Advance only the controller's one authenticated local ticket."""
    _initiative_actor(config, authority)
    c._handle(obligation_handle)
    return _advance(config, authority, host_port, adapter, (authority.expected_handle, obligation_handle),
                    initiative_obligation=obligation_handle)


def _observe_ticket_pr(adapter: Adapter, ticket: r.Ticket):
    if ticket.operation == "refresh_only":
        return adapter.observe_maintenance(ticket.source.pr_number)
    return adapter.observe_pr(ticket.source.pr_number)


def _awaiting_observation(state: r.RuntimeSnapshot, ticket_handle: str) -> bool:
    """Whether completing this delivery still needs the observer: no row yet, or none holding a result."""
    entry = next((row for row in state.target.completions if row.ticket_handle == ticket_handle), None)
    return entry is None or (entry.push_checks_digest is None and entry.failure_digest is None)


def advance(config: HostedConfig, host: Authority, host_port: QuiescencePort, adapter: Adapter,
            handles: tuple[str, ...] = ()) -> Report:
    """Same guarded scheduler for qualified hosted or qualified local authority.

    This is an injected-port API, not JSON authentication. Local operator code must
    prove requester/scope/private-process custody before constructing its authority.
    """
    return _advance(config, host, host_port, adapter, handles)


def _advance(config: HostedConfig, host: Authority, host_port: QuiescencePort, adapter: Adapter,
             handles: tuple[str, ...], *, initiative_obligation: str | None = None) -> Report:
    with r.authority_context(config, host):
        return _advance_inner(config, host, host_port, adapter, handles,
                              initiative_obligation=initiative_obligation)


def _advance_inner(config: HostedConfig, host: Authority, host_port: QuiescencePort, adapter: Adapter,
                   handles: tuple[str, ...], *, initiative_obligation: str | None = None) -> Report:
    if not config.enabled:
        return Report("disabled")
    _policy_identity(config)
    if config.initiative_local != (initiative_obligation is not None):
        raise c.Unavailable("initiative_private_authority_required")
    if isinstance(host, OperatorAuthority):
        assert config.enrollment is not None
        if (host.invocation.requester_id not in config.enrollment.mutator_user_ids
                or host.invocation.requester_id not in config.requester_ids):
            raise c.Unavailable("operator_requester_not_enrolled")
    head: str | None = None
    generation_fence = host.expected_generation if isinstance(host, OperatorAuthority) else None
    first_view = True
    def commit(head: str, before: r.RuntimeSnapshot, after: r.RuntimeSnapshot,
               kind: str, handle: str | None) -> str:
        nonlocal generation_fence
        result = _persist(adapter, config, host, head, before, after, kind, handle)
        if isinstance(host, OperatorAuthority):
            generation_fence = after.target.generation
        return result
    def close_turn(head: str, state: r.RuntimeSnapshot, handle: str, outcome: str, reason: str,
                   *, merge_oid: str | None = None, now: int | None = None) -> tuple[str, r.RuntimeSnapshot]:
        turn = next((row for row in state.turns if row.handle == handle), None)
        if turn is None or turn.state not in {"refreshing", "CI running"}:
            return head, state
        closed = r.close_tracked_turn_state(state, handle, outcome=outcome, settled=True,
                                            merge_oid=merge_oid, reason=reason,
                                            now=int(time.time()) if now is None else now)
        head = commit(head, state, closed, "turn_close", handle)
        head, state = _read(adapter, config, handles)
        return head, state

    def renew_turn_once(head: str, state: r.RuntimeSnapshot, handle: str,
                        clock: int) -> tuple[str, r.RuntimeSnapshot]:
        turn = next((row for row in state.turns if row.handle == handle), None)
        if (turn is None or turn.state not in {"refreshing", "CI running"}
                or clock >= turn.expires_at
                or turn.renewals >= r.TRACKED_TURN_MAX_RENEWALS):
            return head, state
        renewed = r.renew_tracked_turn_state(state, handle, now=clock)
        head = commit(head, state, renewed, "turn_renew", handle)
        head, state = _read(adapter, config, handles)
        return head, state

    def announce_turn_ci(head: str, state: r.RuntimeSnapshot, handle: str, run_id: int,
                         head_oid: str, clock: int) -> tuple[str, r.RuntimeSnapshot]:
        turn = next((row for row in state.turns if row.handle == handle), None)
        if (turn is None or turn.state != "refreshing" or clock >= turn.expires_at
                or turn.head != head_oid):
            return head, state
        try:
            announced = r.announce_tracked_ci_state(state, handle, head=head_oid, run_id=run_id, now=clock)
        except (c.Conflict, c.Invalid):
            return head, state
        head = commit(head, state, announced, "turn_ci", handle)
        head, state = _read(adapter, config, handles)
        return head, state

    def terminal_failure(head: str, state: r.RuntimeSnapshot, ticket: r.Ticket, failure_digest: str,
                         detail: str, *, rejection: r.NoEffect | None = None) -> Report:
        if rejection is not None:
            after = r.record_maintenance_rejection(state, ticket.handle, ticket.generation, rejection, failure_digest)
            head = commit(head, state, after, "maintenance_rejected", ticket.handle)
        else:
            after = r.fail_maintenance(state, ticket.handle, failure_digest)
            head = commit(head, state, after, "maintenance_failure", ticket.handle)
        head, current = _read(adapter, config, handles)
        head, current = close_turn(head, current, ticket.handle, "hold released",
                                   "rejected" if rejection is not None else "failed")
        archived = r.archive(current, ticket.handle)
        head = commit(head, current, archived, "archive", ticket.handle)
        return Report("failed", ticket.handle, head, detail)

    def block(head: str, state: r.RuntimeSnapshot, ticket: r.Ticket,
              failure_digest: str, detail: str) -> Report:
        if ticket.operation == "refresh_only":
            return terminal_failure(head, state, ticket, failure_digest, detail)
        if ticket.state == r.State.QUEUED:
            after = r.park_queued(state, ticket.handle, failure_digest)
        else:
            after = r.record_failure(state, ticket.handle, ticket.generation, failure_digest)
        updated = commit(head, state, after, "source_block", ticket.handle)
        head, current = _read(adapter, config, handles)
        if ticket.state != r.State.QUEUED:
            head, current = close_turn(head, current, ticket.handle, "hold released", "blocked")
        return Report("repair_pending", ticket.handle, head, detail)

    def complete_delivery(head: str, state: r.RuntimeSnapshot, ticket: r.Ticket,
                          delivery: r.Delivery) -> tuple[str, r.RuntimeSnapshot, str, str | None]:
        entry = next((row for row in state.target.completions
                      if row.ticket_handle == ticket.handle), None)
        if entry is not None and entry.failure_digest is not None:
            return head, state, "failed", "native_push_checks_failed"
        observer = getattr(adapter, "observe_push_checks", None)
        writer = getattr(adapter, "record_completion", None)
        if not callable(observer) or not callable(writer):
            raise c.Unavailable("native_push_checks_adapter_missing")
        if entry is None or entry.push_checks_digest is None:
            try:
                checks = observer(ticket, delivery)
            except g.PushChecksPending:
                return head, state, "pending", "native_push_checks_pending"
            except g.FailedChecks as failure:
                try:
                    after = r.record_push_check_failure(state, ticket.handle, c.identity(delivery),
                                                        failure.failure_digest)
                except c.Conflict as error:
                    if str(error) == "completion_capacity":
                        return head, state, "held", "completion_capacity"
                    raise
                if after != state:
                    head = commit(head, state, after, "completion_failure", ticket.handle)
                    head, state = _read(adapter, config, handles)
                return head, state, "failed", "native_push_checks_failed"
            except (c.Unavailable, c.Invalid, c.Conflict) as error:
                # Only a transient read raises PushChecksPending. Anything else, such as an
                # enrolled plan with no push producer or a provider answer that cannot be read,
                # can never be observed by waiting: the ticket is held with that reason instead.
                return head, state, "held", str(error)
            c._digest(checks)
            try:
                after = r.record_push_checks(state, ticket.handle, c.identity(delivery), checks)
            except c.Conflict as error:
                if str(error) == "completion_capacity":
                    return head, state, "held", "completion_capacity"
                raise
            if after != state:
                head = commit(head, state, after, "push_checks", ticket.handle)
                head, state = _read(adapter, config, handles)
            entry = next((row for row in state.target.completions
                          if row.ticket_handle == ticket.handle), None)
            assert entry is not None
        if entry.failure_digest is not None:
            return head, state, "failed", "native_push_checks_failed"
        if entry.receipt_digest is not None:
            return head, state, "delivered", None
        assert entry.push_checks_digest is not None
        receipt = writer(ticket, delivery, entry.push_checks_digest)
        c._digest(receipt)
        try:
            after = r.record_completion(state, ticket.handle, c.identity(delivery),
                                        entry.push_checks_digest, receipt)
        except c.Conflict as error:
            if str(error) == "completion_capacity":
                return head, state, "held", "completion_capacity"
            raise
        if after != state:
            head = commit(head, state, after, "completion", ticket.handle)
            head, state = _read(adapter, config, handles)
        return head, state, "delivered", None
    deferred: dict[str, tuple[str, str]] = {}
    failed_report: str | None = None
    merged_now: str | None = None
    # Push-check observations made in this tick, bounded by MAX_STEPS across the whole scan.
    observations = 0

    def deferred_report(head: str, handle: str) -> Report:
        outcome, detail = deferred[handle]
        return Report("waiting" if outcome == "held" else "delivered", handle, head, detail)

    def finish(head: str, state: r.RuntimeSnapshot, ticket: r.Ticket
               ) -> tuple[str, r.RuntimeSnapshot, Report | None]:
        """Drive one DELIVERED ticket's completion; None leaves it waiting for a later tick."""
        nonlocal failed_report
        delivery = ticket.delivery
        assert delivery is not None
        head, state = close_turn(head, state, ticket.handle, "landed", "landed", merge_oid=delivery.merge_oid)
        head, state, outcome, detail = complete_delivery(head, state, state.lookup_ticket(ticket.handle), delivery)
        if outcome in {"pending", "held"}:
            assert detail is not None
            deferred[ticket.handle] = (outcome, detail)
            return head, state, None
        if any(row.handle == ticket.handle for row in state.tickets):
            after = r.archive(state, ticket.handle)
            head = commit(head, state, after, "archive", ticket.handle)
            if outcome == "failed":
                # A failure is news once, when its ticket is archived; later ticks stay idle.
                failed_report = ticket.handle
        return head, state, Report("failed" if outcome == "failed" else "delivered", ticket.handle, head, detail)

    # Each iteration rereads the pinned native view and effective policy. Provider
    # concurrency is merely an optimization; native expected-head CAS owns state.
    for _ in range(MAX_STEPS):
        head, state, held = _read_state(adapter, config, handles)
        subject_handle = host.expected_handle if isinstance(host, OperatorAuthority) else None
        for entry in state.target.completions:
            if entry.failure_digest is None:
                continue
            if subject_handle is not None and entry.ticket_handle != subject_handle:
                continue
            if any(row.handle == entry.ticket_handle for row in state.tickets):
                archived_state = r.archive(state, entry.ticket_handle)
                head = commit(head, state, archived_state, "archive", entry.ticket_handle)
                state = archived_state
                head, state, held = _read_state(adapter, config, handles)
                failed_report = entry.ticket_handle
        # Every DELIVERED ticket still in the ledger is completed here, before any queue work, so a
        # ticket waiting for its completion never spends an iteration of the scan. At most MAX_STEPS
        # are observed per tick, the most recently delivered first by recorded sequence; an older
        # one is reported as pending until newer deliveries have completed. One merged during this
        # scan is reported now, as before, and ends the tick.
        for ticket in sorted((ticket for ticket in state.tickets
                              if ticket.state is r.State.DELIVERED and ticket.handle not in deferred
                              and (subject_handle is None or ticket.handle == subject_handle)),
                             key=lambda ticket: (-(ticket.sequence or 0), ticket.handle)):
            if ticket.handle in held:
                deferred[ticket.handle] = ("held", "tracked_turn_unavailable")
                continue
            if _awaiting_observation(state, ticket.handle):
                if observations == MAX_STEPS:
                    # Outside this tick's window: reported as pending, observed on a later tick.
                    deferred[ticket.handle] = ("pending", "native_push_checks_pending")
                    if isinstance(host, OperatorAuthority) or ticket.handle == merged_now:
                        return deferred_report(head, ticket.handle)
                    continue
                observations += 1
            head, state, report = finish(head, state, state.lookup_ticket(ticket.handle))
            if report is not None:
                return report
            if isinstance(host, OperatorAuthority) or ticket.handle == merged_now:
                return deferred_report(head, ticket.handle)
        if subject_handle is not None and subject_handle in held:
            subject_current = state.lookup_ticket(subject_handle)
            if subject_current.state not in r.TERMINAL:
                return Report("waiting", subject_handle, head, "tracked_turn_unavailable")
        if not isinstance(host, OperatorAuthority) and state.target.active is not None \
                and state.target.active in held:
            return Report("waiting", state.target.active, head, "tracked_turn_unavailable")
        if isinstance(host, OperatorAuthority):
            if initiative_obligation is None and (state.target.generation != generation_fence
                    or first_view and state.target.active != host.expected_handle):
                raise c.Conflict("operator_fence_changed")
            subject = state.lookup_ticket(host.expected_handle)
            queued_here = False
            if initiative_obligation is not None:
                obligation = state.obligation(initiative_obligation)
                completing = subject.state in r.TERMINAL
                if (subject.obligation_handle != initiative_obligation or obligation.current_ticket != subject.handle
                        or (not completing and obligation.repair_count)
                        or (not completing and obligation.repair_owner is not None)
                        or subject.delivery_mode != "ordinary"
                        or (not completing and subject.predecessor is not None)
                        or subject.requester_digest != r.requester_digest(state.target.repository, host.invocation.requester_id)):
                    raise c.Conflict("initiative_advance_subject_changed")
                if subject.handle in held and subject.state not in r.TERMINAL:
                    return Report("waiting", subject.handle, head, "tracked_turn_unavailable")
                queued_here = first_view and subject.state == r.State.QUEUED
                if queued_here:
                    assert generation_fence is not None
                    generation_fence -= 1
                if state.target.generation != generation_fence:
                    raise c.Conflict("operator_fence_changed")
                if queued_here and (state.target.active is not None or state.target.queue[:1] != (subject.handle,)):
                    return Report("waiting", subject.handle, head, "initiative_candidate_slot_busy")
            if state.target.active != host.expected_handle and subject.state not in r.TERMINAL and not queued_here:
                raise c.Conflict("operator_subject_changed")
            terminal = subject if subject.state in r.TERMINAL else None
            if terminal is not None and terminal.handle in deferred:
                return deferred_report(head, terminal.handle)
        else:
            terminal = next((ticket for ticket in state.tickets if ticket.state in r.TERMINAL
                             and ticket.handle not in deferred), None)
        first_view = False
        # A DELIVERED ticket is completed where it is observed, above; it is never closed or
        # archived as another terminal outcome would be.
        if terminal is not None and terminal.state is not r.State.DELIVERED:
            if terminal.handle in held:
                if isinstance(host, OperatorAuthority):
                    return Report("waiting", terminal.handle, head, "tracked_turn_unavailable")
                deferred[terminal.handle] = ("held", "tracked_turn_unavailable")
                continue
            head, state = close_turn(head, state, terminal.handle, "hold released", terminal.state.value)
            if any(row.handle == terminal.handle for row in state.tickets):
                archived_state = r.archive(state, terminal.handle)
                head = commit(head, state, archived_state, "archive", terminal.handle)
            if terminal.state == r.State.FRESH:
                return Report("fresh", terminal.handle, head)
            if terminal.state == r.State.FAILED:
                return Report("failed", terminal.handle, head)
            if isinstance(host, OperatorAuthority):
                return Report(terminal.state.value, terminal.handle, head)
            continue
        if state.target.active is None:
            if isinstance(host, OperatorAuthority) and initiative_obligation is None:
                raise c.Conflict("operator_subject_not_active")
            if not state.target.queue:
                if failed_report is not None:
                    return Report("failed", failed_report, head, "native_push_checks_failed")
                if deferred:
                    return deferred_report(head, sorted(deferred)[0])
                return Report("idle", control_head=head)
            ticket = state.ticket(state.target.queue[0])
            _require_refresh_authority(config, host, ticket)
            try:
                pr = _observe_ticket_pr(adapter, ticket)
            except g.SourceChanged as changed:
                return block(head, state, ticket, changed.failure_digest, "native_source_not_admissible")
            _turn_refs(pr.head_ref, pr.base_ref)
            if pr.merged or pr.head != ticket.current_head:
                detail = "native_delivery_requires_reconciliation" if pr.merged else "native_source_changed_without_projection"
                failure = _hash({"kind": detail, "ticket": c.identity(ticket), "native": asdict(pr)})
                return block(head, state, ticket, failure, detail)
            if (ticket.operation == "refresh_only" and ticket.refresh_adoption is not None
                    and ticket.refresh_adoption.reviewed_state != ("draft" if pr.draft else "ready")):
                failure = _hash({"kind": "refresh_adoption_review_state_changed",
                                 "ticket": c.identity(ticket), "reviewed_state": "draft" if pr.draft else "ready"})
                return block(head, state, ticket, failure, "refresh_adoption_review_state_changed")
            assert config.check_plan is not None
            after = r.claim(state, ticket.handle, pr.base, config.check_plan.digest)
            commit(head, state, after, "claim", ticket.handle)
            continue
        ticket = state.ticket(state.target.active)
        _require_refresh_authority(config, host, ticket)
        reservation = ticket.reservation
        if reservation is not None:
            try:
                proof = adapter.reconcile(ticket, reservation)  # Read-only even while an old worker may exist.
                exhausted = isinstance(proof, r.Delivery) or (
                    isinstance(proof, r.RefreshResult) and proof.projection.head != reservation.expected_head)
                if not exhausted and not host_port.quiescent(reservation.invocation):
                    return Report("uncertain", ticket.handle, head, "prior_worker_not_quiescent")
                after = _outcome(state, ticket, proof)
            except (c.Ambiguous, c.Unavailable):
                return Report("uncertain", ticket.handle, head, "native_effect_unresolved")
            commit(head, state, after, "reconcile", ticket.handle)
            head, state = _read(adapter, config, handles)
            if isinstance(proof, r.Delivery):
                head, state = close_turn(head, state, ticket.handle, "landed", "landed",
                                         merge_oid=proof.merge_oid)
            elif isinstance(proof, (r.RefreshResult, r.NoEffect)):
                head, state = close_turn(head, state, ticket.handle, "hold released", "settled")
            continue
        try:
            pr = _observe_ticket_pr(adapter, ticket)
        except g.SourceChanged as changed:
            return block(head, state, ticket, changed.failure_digest, "native_source_not_admissible")
        turn_refs = _turn_refs(pr.head_ref, pr.base_ref)
        if ticket.operation == "refresh_only" and ticket.refresh_adoption is not None:
            observed_state = "draft" if pr.draft else "ready"
            if ticket.refresh_adoption.reviewed_state != observed_state:
                failure = _hash({"kind": "refresh_adoption_review_state_changed",
                                 "ticket": c.identity(ticket), "reviewed_state": observed_state})
                return block(head, state, ticket, failure, "refresh_adoption_review_state_changed")
        if pr.head != ticket.current_head:
            failure = _hash({"kind": "native_source_changed_without_projection", "ticket": c.identity(ticket),
                             "native_head": pr.head, "native_base": pr.base})
            if ticket.operation == "refresh_only":
                return terminal_failure(head, state, ticket, failure, "native_source_changed_without_projection")
            after = r.record_failure(state, ticket.handle, ticket.generation, failure)
            head = commit(head, state, after, "source_changed", ticket.handle)
            head, state = _read(adapter, config, handles)
            head, state = close_turn(head, state, ticket.handle, "hold released", "source_changed")
            return Report("repair_pending", ticket.handle, head, "native_source_changed_without_projection")
        if pr.merged:
            failure = _hash({"kind": "native_delivery_requires_reconciliation", "ticket": c.identity(ticket), "native": asdict(pr)})
            return block(head, state, ticket, failure, "native_delivery_requires_reconciliation")
        if (pr.base != ticket.base or ticket.candidate is not None
                and not pr.merged and pr.merge_oid != ticket.candidate.tested_oid):
            assert config.check_plan is not None
            after = r.invalidate(state, ticket.handle, ticket.generation, pr.base, config.check_plan.digest)
            commit(head, state, after, "invalidate", ticket.handle)
            continue
        if ticket.state == r.State.AWAITING_OPERATOR:
            return Report("awaiting_operator", ticket.handle, head)
        kind: str | None = None
        qualification: c.Qualification | None = None
        if ticket.state == r.State.PREPARING:
            comparison = g._object(adapter.get(f"compare/{pr.base}...{pr.head}"))
            comparison_base = g._oid(g._object(comparison.get("merge_base_commit")).get("sha"))
            if comparison_base != pr.base:
                if not (ticket.guarded_refresh or ticket.operation == "refresh_only"):
                    failure = _hash({"kind": "task_refresh_not_authorized", "ticket": c.identity(ticket),
                                     "native_head": pr.head, "native_base": pr.base})
                    after = r.record_failure(state, ticket.handle, ticket.generation, failure)
                    head = commit(head, state, after, "permission_block", ticket.handle)
                    head, state = _read(adapter, config, handles)
                    head, state = close_turn(head, state, ticket.handle, "hold released", "permission_block")
                    return Report("repair_pending", ticket.handle, head, "task_refresh_not_authorized")
                kind = "refresh"
            elif ticket.projection is None or ticket.projection.base != pr.base:
                try:
                    if ticket.operation == "refresh_only":
                        reader = getattr(adapter, "maintenance_projection", None)
                        if reader is None:
                            raise c.Unavailable("native_maintenance_read_unavailable")
                        projection = reader(ticket.source, pr.head, pr.base)
                    else:
                        projection = adapter.projection(ticket.source, pr.head, pr.base)
                except g.SourceChanged as changed:
                    return block(head, state, ticket, changed.failure_digest, "native_source_not_admissible")
                after = r.bind_projection(state, ticket.handle, ticket.generation, projection)
                commit(head, state, after, "bind_projection", ticket.handle)
                continue
            else:
                try:
                    candidate = adapter.candidate(ticket, ticket.generation, ticket.projection)
                except g.SourceChanged as changed:
                    return block(head, state, ticket, changed.failure_digest, "native_source_not_admissible")
                after = r.bind_candidate(state, ticket.handle, ticket.generation, candidate)
                commit(head, state, after, "candidate", ticket.handle)
                continue
        elif ticket.state == r.State.QUALIFYING:
            assert ticket.candidate is not None
            try:
                if ticket.operation == "refresh_only":
                    reader = getattr(adapter, "maintenance_qualify", None)
                    if reader is None:
                        raise c.Unavailable("native_maintenance_read_unavailable")
                    qualification = reader(ticket.candidate, ticket.source.pr_number)
                else:
                    qualification = adapter.qualify(ticket.candidate, ticket.source.pr_number)
            except g.SourceChanged as changed:
                return block(head, state, ticket, changed.failure_digest, "native_source_not_admissible")
            except g.FailedChecks as failure:
                if ticket.operation == "refresh_only":
                    return terminal_failure(head, state, ticket, failure.failure_digest, "native_checks_failed")
                after = r.record_failure(state, ticket.handle, ticket.generation, failure.failure_digest)
                head = commit(head, state, after, "failure", ticket.handle)
                head, state = _read(adapter, config, handles)
                head, state = close_turn(head, state, ticket.handle, "hold released", "failed")
                return Report("repair_pending", ticket.handle, head)
            except c.Unavailable as waiting:
                clock = int(time.time())
                turn = next((row for row in state.turns if row.handle == ticket.handle), None)
                if (turn is not None and turn.state in {"refreshing", "CI running"}
                        and clock >= turn.expires_at):
                    head, state = close_turn(head, state, ticket.handle, "hold released",
                                             "expired", now=clock)
                else:
                    run_id = getattr(waiting, "run_id", None)
                    if type(run_id) is int and run_id > 0:
                        head, state = announce_turn_ci(head, state, ticket.handle, run_id,
                                                       ticket.current_head, clock)
                    head, state = renew_turn_once(head, state, ticket.handle, clock)
                return Report("waiting", ticket.handle, head, "native_checks_not_qualified")
            if ticket.operation == "refresh_only":
                try:
                    latest = adapter.observe_maintenance(ticket.source.pr_number)
                except g.SourceChanged as changed:
                    return block(head, state, ticket, changed.failure_digest, "native_source_not_admissible")
                except c.Unavailable:
                    clock = int(time.time())
                    turn = next((row for row in state.turns if row.handle == ticket.handle), None)
                    if (turn is not None and turn.state in {"refreshing", "CI running"}
                            and clock >= turn.expires_at):
                        head, state = close_turn(head, state, ticket.handle, "hold released",
                                                 "expired", now=clock)
                    else:
                        head, state = renew_turn_once(head, state, ticket.handle, clock)
                    return Report("waiting", ticket.handle, head, "native_maintenance_read_unavailable")
                if latest.merged:
                    failure = _hash({"kind": "native_delivery_requires_reconciliation",
                                     "ticket": c.identity(ticket), "native": asdict(latest)})
                    return block(head, state, ticket, failure, "native_delivery_requires_reconciliation")
                if latest.head != ticket.current_head:
                    failure = _hash({"kind": "native_source_changed_without_projection",
                                     "ticket": c.identity(ticket), "native_head": latest.head,
                                     "native_base": latest.base})
                    return block(head, state, ticket, failure, "native_source_changed_without_projection")
                if (latest.base != ticket.base or ticket.candidate is not None
                        and not latest.merged and latest.merge_oid != ticket.candidate.tested_oid):
                    assert config.check_plan is not None
                    after = r.invalidate(state, ticket.handle, ticket.generation, latest.base,
                                         config.check_plan.digest)
                    commit(head, state, after, "invalidate", ticket.handle)
                    continue
                observed_state = "draft" if latest.draft else "ready"
                if (ticket.refresh_adoption is None
                        or ticket.refresh_adoption.reviewed_state != observed_state):
                    failure = _hash({"kind": "refresh_adoption_review_state_changed",
                                     "ticket": c.identity(ticket), "reviewed_state": observed_state})
                    return block(head, state, ticket, failure, "refresh_adoption_review_state_changed")
                adoption = ticket.refresh_adoption
                if (adoption.observed_base != ticket.base
                        or adoption.policy_digest != state.target.policy_digest
                        or (not ticket.refresh_results and (
                            adoption.generation != ticket.generation
                            or adoption.expected_head != ticket.current_head))):
                    failure = _hash({"kind": "refresh_adoption_changed", "ticket": c.identity(ticket)})
                    return block(head, state, ticket, failure, "refresh_adoption_changed")
                assert ticket.candidate is not None and ticket.base is not None
                proof = r.FreshnessResult(
                    candidate_digest=c.identity(ticket.candidate),
                    qualification_digest=c.identity(qualification),
                    head=ticket.current_head, base=ticket.base,
                    plan_digest=ticket.candidate.plan_digest,
                    policy_digest=ticket.candidate.policy_digest,
                    generation=ticket.generation,
                    receipt_digest=_hash({"qualification": c.identity(qualification),
                                          "candidate": c.identity(ticket.candidate),
                                          "operation": "refresh_only"}))
                after = r.record_freshness(state, ticket.handle, ticket.generation, proof, qualification)
                commit(head, state, after, "freshness", ticket.handle)
                head, state = _read(adapter, config, handles)
                head, state = close_turn(head, state, ticket.handle, "hold released", "fresh")
                continue
            kind = "merge"
        else:
            raise c.Unavailable("active_state_not_qualified")
        assert kind is not None
        if kind == "refresh" and ticket.operation == "refresh_only":
            adoption = ticket.refresh_adoption
            observed_state = "draft" if pr.draft else "ready"
            if (adoption is None or adoption.reviewed_state != observed_state
                    or adoption.pr_number != ticket.source.pr_number
                    or adoption.source_digest != c.identity(ticket.source)
                    or adoption.expected_head != ticket.current_head or adoption.observed_base != ticket.base
                    or adoption.policy_digest != state.target.policy_digest
                    or adoption.generation != ticket.generation):
                failure = _hash({"kind": "refresh_adoption_changed",
                                 "ticket": c.identity(ticket), "reviewed_state": observed_state})
                return terminal_failure(head, state, ticket, failure, "refresh_adoption_changed")
        assert ticket.base is not None and ticket.generation > 0
        clock = int(time.time())
        turn_owner = turn_principal(config, ticket.handle)
        existing = next((row for row in state.turns if row.handle == ticket.handle), None)
        if existing is not None and existing.state in {"refreshing", "CI running"}:
            if clock >= existing.expires_at:
                head, state = close_turn(head, state, ticket.handle, "hold released", "expired", now=clock)
                ticket = state.ticket(ticket.handle)
                existing = next((row for row in state.turns if row.handle == ticket.handle), None)
            elif (existing.generation != ticket.generation or existing.refs != turn_refs
                  or existing.head != ticket.current_head or existing.base != ticket.base):
                head, state = close_turn(head, state, ticket.handle, "hold released", "superseded", now=clock)
                ticket = state.ticket(ticket.handle)
                existing = next((row for row in state.turns if row.handle == ticket.handle), None)
            elif existing.owner != turn_owner:
                # The hold must be this coordinator authority's own confirmation (D9).
                head, state = close_turn(head, state, ticket.handle, "hold released", "owner_changed", now=clock)
                ticket = state.ticket(ticket.handle)
                existing = next((row for row in state.turns if row.handle == ticket.handle), None)
        assert ticket.base is not None
        turn_candidate = r.confirm_tracked_turn(state, ticket.handle, pr.head_ref, pr.base_ref,
                                                ticket.current_head, ticket.base, turn_owner, now=clock)
        operation_id = _operation(host, state, kind, ticket.handle)
        retained = _hash({"source_head": ticket.source.head, "current_head": ticket.current_head}) if kind == "refresh" else None
        try:
            preview = r.reserve_native(turn_candidate, ticket.handle, ticket.generation, kind, operation_id,
                                       host.invocation, qualification=qualification, retention_digest=retained,
                                       exclusion_refs=turn_refs, now=clock, turn_owner=turn_owner)
        except (c.Conflict, c.Invalid):
            if (turn_candidate == state and existing is not None
                    and existing.state in {"refreshing", "CI running"}):
                head, state = close_turn(head, state, ticket.handle, "hold released",
                                         "reservation_refused", now=clock)
            raise
        if turn_candidate != state:
            head = commit(head, state, turn_candidate, "turn_confirm", ticket.handle)
            head, state = _read(adapter, config, handles)
            ticket = state.ticket(ticket.handle)
            operation_id = _operation(host, state, kind, ticket.handle)
            retained = _hash({"source_head": ticket.source.head, "current_head": ticket.current_head}) if kind == "refresh" else None
            try:
                after = r.reserve_native(state, ticket.handle, ticket.generation, kind, operation_id,
                                         host.invocation, qualification=qualification, retention_digest=retained,
                                         exclusion_refs=turn_refs, now=clock, turn_owner=turn_owner)
            except (c.Conflict, c.Invalid):
                head, state = close_turn(head, state, ticket.handle, "hold released",
                                         "reservation_refused", now=clock)
                raise
        else:
            after = preview
        commit(head, state, after, "reserve", ticket.handle)
        # Reobserve the persisted reservation and invocation before the native call.
        head, fenced = _read(adapter, config, handles)
        current = fenced.ticket(ticket.handle)
        expected = after.ticket(ticket.handle).reservation
        if (fenced.target.active != ticket.handle or fenced.target.generation != ticket.generation
                or current.reservation != expected or expected is None or expected.invocation != host.invocation):
            raise c.Conflict("worker_fence_changed")
        blocked = r.exclusion_conflict(fenced, expected)
        if blocked is not None:
            raise c.Conflict(blocked)
        try:
            proof = adapter.refresh(current, expected) if kind == "refresh" else adapter.merge(current, expected)
            result = _outcome(fenced, current, proof)
        except g.NativeRejection as rejection:
            no_effect = r.NoEffect(expected.operation_id, expected.invocation, expected.subject_digest, rejection.receipt_digest)
            try:
                fresh = _observe_ticket_pr(adapter, current)
            except (c.Invalid, c.Conflict, c.Unavailable):
                fresh = None
            if (current.operation == "refresh_only" and fresh is not None and not fresh.merged
                    and current.refresh_adoption is not None
                    and current.refresh_adoption.reviewed_state != ("draft" if fresh.draft else "ready")):
                failure = _hash({"kind": "refresh_adoption_review_state_changed",
                                 "ticket": c.identity(current), "reviewed_state": "draft" if fresh.draft else "ready"})
                return terminal_failure(head, fenced, current, failure, "refresh_adoption_review_state_changed",
                                        rejection=no_effect)
            if (fresh is not None and not fresh.merged and fresh.head == current.current_head
                    and (fresh.base != current.base or current.candidate is not None
                         and fresh.merge_oid != current.candidate.tested_oid)):
                assert config.check_plan is not None
                result = r.reprepare_no_effect(fenced, current.handle, current.generation, no_effect,
                                              fresh.base, config.check_plan.digest)
                commit(head, fenced, result, "native_rejection_reprepare", ticket.handle)
                head, state = _read(adapter, config, handles)
                head, state = close_turn(head, state, ticket.handle, "hold released", "no_effect")
                continue
            if current.operation == "refresh_only":
                return terminal_failure(head, fenced, current, no_effect.receipt_digest,
                                        rejection.reason, rejection=no_effect)
            result = r.record_rejection(fenced, current.handle, current.generation, no_effect)
            head = commit(head, fenced, result, "native_rejection", ticket.handle)
            head, state = _read(adapter, config, handles)
            head, state = close_turn(head, state, ticket.handle, "hold released", "rejected")
            # The definite refusal keeps its own reason, such as the HTTP status the provider returned.
            return Report("repair_pending", ticket.handle, head, rejection.reason)
        except (c.Ambiguous, c.Unavailable, c.Invalid, c.Conflict):
            result = r.mark_uncertain(fenced, current.handle, current.generation, expected.operation_id)
            head = commit(head, fenced, result, "uncertain", ticket.handle)
            return Report("uncertain", ticket.handle, head, "native_effect_requires_reconciliation")
        commit(head, fenced, result, "native_outcome", ticket.handle)
        merged_now = ticket.handle if isinstance(proof, r.Delivery) else None
        head, state = _read(adapter, config, handles)
        if isinstance(proof, r.Delivery):
            head, state = close_turn(head, state, ticket.handle, "landed", "landed",
                                     merge_oid=proof.merge_oid)
        elif isinstance(proof, r.RefreshResult):
            head, state = close_turn(head, state, ticket.handle, "hold released", "refreshed")
        elif isinstance(proof, r.NoEffect):
            head, state = close_turn(head, state, ticket.handle, "hold released", "no_effect")
    return Report("waiting", control_head=head, detail="bounded_advance_yield")


def _regular_bytes(path: Path, limit: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise c.Invalid("host_file_not_regular")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise c.Invalid("host_file_size")
    return raw


def _context() -> HostContext:
    def required(name: str) -> str:
        value = os.environ.get(name)
        if not value:
            raise c.Unavailable("host_environment_missing")
        return value
    if required("GITHUB_SERVER_URL") != "https://github.com" or required("GITHUB_API_URL") != "https://api.github.com":
        raise c.Unavailable("host_provider_unsupported")
    run_id, attempt = required("GITHUB_RUN_ID"), required("GITHUB_RUN_ATTEMPT")
    if re.fullmatch(r"[1-9][0-9]{0,15}", run_id) is None or re.fullmatch(r"[1-9][0-9]{0,15}", attempt) is None:
        raise c.Invalid("host_environment_integer")
    return HostContext(required("GITHUB_REPOSITORY"), int(run_id), int(attempt), required("GITHUB_EVENT_NAME"),
        required("GITHUB_REF"), required("GITHUB_WORKFLOW_SHA"), required("DBSCTR_COORDINATOR_IMPLEMENTATION_REF"),
        required("DBSCTR_COORDINATOR_IMPLEMENTATION_REPOSITORY"))


def _workspace_policy_path(policy_path: Path) -> str:
    workspace_name = os.environ.get("GITHUB_WORKSPACE")
    if not workspace_name:
        raise c.Unavailable("host_workspace_missing")
    try:
        workspace = Path(workspace_name).absolute()
        candidate = policy_path.absolute()
        if (workspace != workspace.resolve(strict=True) or not workspace.is_dir()
                or candidate != candidate.resolve(strict=True) or not candidate.is_file()):
            raise c.Invalid("host_policy_path_unqualified")
        relative = candidate.relative_to(workspace).as_posix()
    except (OSError, ValueError):
        raise c.Invalid("host_policy_path_unqualified") from None
    g._member(relative)
    if not relative.endswith(".json") or any(part in {".git", ".dbsctr"} for part in Path(relative).parts):
        raise c.Invalid("host_policy_path_unqualified")
    return relative


def hosted_main(policy_path: Path) -> int:
    """Fixed credential and native-context bridge for the reviewed hosted action."""
    try:
        config = parse_config(_regular_bytes(policy_path, POLICY_LIMIT))
        if not config.enabled:
            print(json.dumps(asdict(Report("disabled")), sort_keys=True))
            return 0
        # Importing the port is not Git startup; even this import follows disabled.
        from .gitproof import GitMirror, ProofPort
        with ExitStack() as stack:
            def host_factory() -> HostPort:
                token = os.environ.get("GITHUB_TOKEN")
                if not token:
                    raise c.Unavailable("host_read_token_missing")
                return NativeHost(g.HttpTransport(token))
            def adapter_factory() -> Adapter:
                token = os.environ.get("DBSCTR_COORDINATOR_TOKEN")
                if not token:
                    raise c.Unavailable("host_mutator_delegation_missing")
                assert config.enrollment is not None and config.check_plan is not None
                policy_relative = _workspace_policy_path(policy_path)
                mirror = stack.enter_context(GitMirror(config.enrollment.repository, token))
                return g.GitHub(g.HttpTransport(token), config.enrollment, ProofPort(mirror.supply), config.check_plan,
                                policy_path=policy_relative)
            def dispatch_loader() -> bytes:
                event_path = os.environ.get("GITHUB_EVENT_PATH")
                if not event_path:
                    raise c.Unavailable("host_event_missing")
                event = g._object(g.decode_json(_regular_bytes(Path(event_path), POLICY_LIMIT), POLICY_LIMIT))
                inputs = g._object(event.get("inputs"))
                if set(inputs) != {"request"} or not isinstance(inputs["request"], str):
                    raise c.Invalid("host_dispatch_inputs")
                raw = inputs["request"].encode("utf-8")
                if len(raw) > DISPATCH_LIMIT:
                    raise c.Invalid("dispatch_envelope_size")
                return raw
            report = run(config, _context, host_factory, adapter_factory, dispatch_loader)
        print(json.dumps(asdict(report), sort_keys=True))
        return 0
    except (c.Invalid, c.Conflict, c.Unavailable, c.Ambiguous):
        print(json.dumps(asdict(Report("blocked", detail="hosted_authority_or_state_unavailable")), sort_keys=True))
        return 78
    except (OSError, UnicodeError, ValueError):
        print(json.dumps(asdict(Report("blocked", detail="invalid_hosted_input")), sort_keys=True))
        return 78
