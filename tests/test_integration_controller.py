"""Hosted orchestration fixtures use injected native facts, never credentials."""
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, replace
import hashlib
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Never

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import core as c
from integration_coordinator import runtime as r
from integration_coordinator import github as g
from integration_coordinator import controller as h


def oid(n: int) -> str:
    return f"{n:040x}"


def digest(n: int) -> str:
    return f"{n:064x}"


def handle(n: int) -> str:
    return f"{n:032x}"


def plan() -> g.CheckPlan:
    receipt = g.ReceiptBinding("proof-{attempt}", "result.json", (
        g.IdentityField(("tested",), "tested_oid"), g.IdentityField(("run",), "run_id"),
        g.IdentityField(("attempt",), "attempt")))
    return g.CheckPlan((g.Producer(g.CheckBinding("test", 7, 8, ".github/workflows/test.yml", "pull_request"), digest(8), receipt),))


def config() -> h.HostedConfig:
    enrollment = g.Enrollment("example/repo", 1, "main", "control", oid(999), digest(2), (5,), (), True,
                              native_guard_digest=h.native_guard_digest(digest(43), digest(44)))
    proposed = h.HostedConfig(enabled=True, enrollment=enrollment,
        check_plan=plan(), workflow_id=80, workflow_path=".github/workflows/coordinate.yml", workflow_blob_oid=oid(700),
        shared_source_pin=oid(701), shared_source_repository="example/shared", job_name="coordinate", requester_ids=(5,))
    return replace(proposed, enrollment=replace(enrollment, policy_digest=h.policy_identity(proposed)))


def policy_digest() -> str:
    enrollment = config().enrollment
    assert enrollment is not None
    return enrollment.policy_digest


def refresh_config() -> h.HostedConfig:
    selected = replace(config(), refresh_right=True)
    assert selected.enrollment is not None
    return replace(selected, enrollment=replace(selected.enrollment, policy_digest=h.policy_identity(selected)))


def refresh_adapter(selected: h.HostedConfig):
    assert selected.enrollment is not None
    adapter = FakeAdapter()
    adapter.enrollment = selected.enrollment
    adapter.state = replace(adapter.state, target=replace(adapter.state.target,
                                                         policy_digest=selected.enrollment.policy_digest))
    return adapter


def context() -> h.HostContext:
    return h.HostContext("example/repo", 1000, 1, "workflow_dispatch", "refs/heads/main", oid(500), oid(701), "example/shared")


def requested() -> r.Ticket:
    source = r.SourceSeries("example/repo", 1, oid(900), oid(14),
        (r.SourceEntry(oid(11), "phase", ("domain", "behavior")), r.SourceEntry(oid(14), "phase", ("test_driven_implementation",))), digest(1))
    return r.Ticket(handle(1), handle(101), source, r.requester_digest("example/repo", 5), guarded_refresh=True)


def envelope() -> bytes:
    ticket = requested()
    return json.dumps({"schema_version": 2, "policy_digest": policy_digest(), "ticket": asdict(ticket),
                       "obligation": asdict(r.Obligation(ticket.obligation_handle, ticket.handle, digest(6)))}).encode()


class FakeHost:
    def __init__(self) -> None:
        self.stopped = False
        self.verified = 0

    def verify(self, config: h.HostedConfig, context: h.HostContext) -> h.VerifiedHost:
        self.verified += 1
        return h.VerifiedHost(r.Invocation(1000, 1, handle(600), digest(88)), 5, context.event_name, digest(90))

    def quiescent(self, invocation: r.InvocationIdentity) -> bool:
        return self.stopped


class FakeAdapter:
    def __init__(self) -> None:
        enrollment = config().enrollment
        assert enrollment is not None
        self.enrollment = enrollment
        self.plan = plan()
        self.state = r.RuntimeSnapshot(r.Target("example/repo", "main", oid(999), self.enrollment.policy_digest), (), ())
        self.tip = oid(10000)
        self.head = oid(14)
        self.merged = False
        self.landed = oid(503)
        self.tested = oid(901)
        self.qualified_oids: list[str] = []
        self.writes: list[r.AppendRequest] = []
        self.refreshes = 0
        self.merges = 0
        self.fail = False
        self.pending = False
        self.stale_base = False
        self.unknown = False
        self.bad_rules = False
        self.draft = False

    def observe_policy(self) -> g.TargetGuards:
        return g.TargetGuards((g.CheckRequirement("test", 7),), False, h.native_guard_digest(digest(99 if self.bad_rules else 43), digest(44)))

    def observe_control(self) -> str:
        return digest(44)

    def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
        rows = {"integration/v2/target.json": r.encode(self.state.target)}
        rows.update({f"integration/v2/tickets/{v.handle}.json": r.encode(v) for v in self.state.tickets})
        rows.update({f"integration/v2/obligations/{v.handle}.json": r.encode(v) for v in self.state.obligations})
        rows.update({f"integration/v2/archive/tickets/{v.ticket.handle}.json": r.encode(v) for v in self.state.archives})
        return self.tip, rows

    def append(self, request: r.AppendRequest) -> str:
        assert request.expected_head == self.tip
        self.writes.append(request)
        self.state = request.state
        self.tip = oid(int(self.tip, 16) + 1)
        return self.tip

    def observe_pr(self, number: int) -> g.PullFacts:
        return g.PullFacts(number, "PR_node", self.head, oid(900), "task", "main", self.landed if self.merged else self.tested,
                           self.merged, "2026-01-01T00:00:00Z" if self.merged else None)

    def observe_maintenance(self, number: int) -> g.MaintenanceFacts:
        return g.MaintenanceFacts(number, "PR_node", self.head, oid(900), "task", "main",
                                  self.landed if self.merged else self.tested, self.merged,
                                  "2026-01-01T00:00:00Z" if self.merged else None, self.draft)

    def get(self, path: str) -> object:
        if path.startswith("compare/"):
            return {"merge_base_commit": {"sha": oid(899) if self.stale_base else oid(900)}}
        raise AssertionError(path)

    def projection(self, source: r.SourceSeries, head: str, base: str) -> r.Projection:
        mapped = tuple(c.CommitPair(entry.oid, entry.oid if head == source.head else oid(100 + n)) for n, entry in enumerate(source.entries))
        return r.Projection(c.identity(source), base, head, mapped, digest(5))

    def maintenance_projection(self, source: r.SourceSeries, head: str, base: str) -> r.Projection:
        return self.projection(source, head, base)

    def candidate(self, ticket: r.Ticket, generation: int, projection: r.Projection) -> r.Candidate:
        return r.Candidate(generation, c.identity(ticket.source), c.identity(projection), projection.head, projection.base,
                           self.tested, (projection.base, projection.head), oid(902), self.plan.digest, self.enrollment.policy_digest)

    def qualify(self, candidate: r.Candidate, pr_number: int) -> c.Qualification:
        self.qualified_oids.append(candidate.tested_oid)
        if candidate.tested_oid != self.tested:
            raise c.Unavailable("native_candidate_changed")
        if self.fail:
            raise g.FailedChecks(digest(91))
        if self.pending:
            raise c.Unavailable("native_pending")
        return c.Qualification(c.identity(candidate), candidate.plan_digest, candidate.policy_digest, digest(92),
                               (c.Evidence("check", 7, 8, 1, candidate.tested_oid, digest(8)),))

    def maintenance_qualify(self, candidate: r.Candidate, pr_number: int) -> c.Qualification:
        return self.qualify(candidate, pr_number)

    def refresh(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.RefreshResult:
        self.refreshes += 1
        if self.unknown:
            raise c.Ambiguous("native_unknown")
        self.head = oid(101)
        self.stale_base = False
        return r.RefreshResult(reservation.operation_id, reservation.invocation, reservation.subject_digest,
                               self.projection(ticket.source, self.head, oid(900)), digest(93))

    def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
        self.merges += 1
        assert ticket.candidate is not None and ticket.projection is not None
        self.merged = True
        mapping = tuple(c.CommitPair(pair.landed, oid(502 + n)) for n, pair in enumerate(ticket.projection.mapping))
        self.landed = mapping[-1].landed
        return r.Delivery(reservation.operation_id, reservation.invocation, c.identity(ticket.candidate),
            c.identity(ticket.projection), 1, self.landed, mapping, digest(94))

    def reconcile(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.RefreshResult | r.Delivery | r.NoEffect:
        raise c.Ambiguous("native_request_not_proved_terminal")


def run(adapter: FakeAdapter, host: FakeHost | None = None, raw: bytes | None = None, *,
        selected: h.HostedConfig | None = None) -> h.Report:
    chosen = host or FakeHost()
    return h.run(selected or config(), context, lambda: chosen, lambda: adapter,
                 lambda: envelope() if raw is None else raw)


def test_disabled_returns_before_context_input_credentials_git_or_provider() -> None:
    def forbidden() -> Never:
        raise AssertionError("disabled startup touched a port")
    assert h.run(h.parse_config(b'{"schema_version":2,"enabled":false}'), forbidden, forbidden, forbidden, forbidden).status == "disabled"
    with pytest.raises(c.Invalid):
        h.parse_config(b'{"schema_version":2,"enabled":false,"credential":"ignored"}')


def test_dispatch_completes_one_proved_delivery_and_archives_before_owner_ack() -> None:
    adapter = FakeAdapter()
    report = run(adapter)
    assert report.status == "delivered"
    assert adapter.merges == 1 and adapter.refreshes == 0
    assert adapter.state.target.retained_count == 0
    assert adapter.state.lookup_ticket(handle(1)).state == r.State.DELIVERED
    assert any(len(request.parents) > 1 for request in adapter.writes)
    # A lost caller response retries against the terminal archive without another merge.
    assert run(adapter).status in {"delivered", "idle"}
    assert adapter.merges == 1


def test_forged_requester_and_oversize_descriptor_never_admit_or_mutate() -> None:
    for raw in (b"x" * (48 * 1024 + 1), envelope().replace(r.requester_digest("example/repo", 5).encode(), digest(99).encode())):
        adapter = FakeAdapter()
        with pytest.raises((c.Invalid, c.Conflict, c.Unavailable)):
            run(adapter, raw=raw)
        assert adapter.writes == [] and adapter.merges == adapter.refreshes == 0


def test_native_policy_drift_blocks_before_any_cas_or_native_effect() -> None:
    adapter = FakeAdapter()
    adapter.bad_rules = True
    with pytest.raises(c.Unavailable):
        run(adapter)
    assert adapter.writes == []


def test_pending_checks_wait_but_terminal_current_ci_failure_returns_to_original_owner() -> None:
    pending = FakeAdapter()
    pending.pending = True
    assert run(pending).status == "waiting"
    assert pending.state.target.active == handle(1)
    failed = FakeAdapter()
    failed.fail = True
    assert run(failed).status == "repair_pending"
    assert failed.state.ticket(handle(1)).failure_digest == digest(91)
    assert failed.state.target.active is None and failed.merges == 0


def test_unknown_refresh_preserves_slot_and_does_not_retry_without_quiescence() -> None:
    adapter = FakeAdapter()
    adapter.stale_base = adapter.unknown = True
    host = FakeHost()
    assert run(adapter, host).status == "uncertain"
    assert adapter.refreshes == 1
    assert adapter.state.ticket(handle(1)).reservation is not None
    assert run(adapter, host).status == "uncertain"
    assert adapter.refreshes == 1
    host.stopped = True
    assert run(adapter, host).status == "uncertain"
    assert adapter.refreshes == 1 and adapter.state.target.active == handle(1)


class NativeFacts:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.run: dict[str, object] = {"id": 1000, "run_attempt": 1, "event": "workflow_dispatch",
            "head_sha": oid(500), "status": "in_progress", "workflow_id": 80,
            "path": ".github/workflows/coordinate.yml", "head_branch": "main",
            "repository": {"id": 1, "full_name": "example/repo"}, "actor": {"id": 5}, "triggering_actor": {"id": 5}}
        self.job: dict[str, object] = {"id": 99, "name": "coordinate", "run_id": 1000, "run_attempt": 1,
            "status": "in_progress", "runner_group_name": "GitHub Actions", "labels": ["ubuntu-latest"]}
        self.blob = oid(700)

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        assert method == "GET" and body is None
        self.calls.append(path)
        if "/jobs?" in path:
            return {"total_count": 1, "jobs": [self.job]}
        if "/contents/" in path:
            return {"type": "file", "sha": self.blob}
        if "/actions/runs/" in path:
            return self.run
        raise AssertionError(path)

    def archive(self, path: str) -> bytes:
        raise AssertionError("host identity never reads artifacts")


def test_native_host_binds_actor_rerunner_job_and_source_but_allows_main_to_advance() -> None:
    facts = NativeFacts()
    port = h.NativeHost(facts)
    first = port.verify(config(), context())
    assert first.actor_id == 5
    assert first.invocation.run_id == 1000
    assert first.invocation.invocation_id == hashlib.sha256(c._canonical({"run_id": 1000, "attempt": 1, "job_id": 99})).hexdigest()
    # The reviewed blob/pinned implementation remain fixed while unrelated main commits land.
    facts.run["head_sha"] = oid(501)
    assert port.verify(config(), replace(context(), workflow_sha=oid(501))).actor_id == 5
    facts.run["status"] = facts.job["status"] = "completed"
    assert port.quiescent(first.invocation)
    with pytest.raises(c.Unavailable):
        port.quiescent(r.OperatorInvocation(5, handle(800), digest(81), digest(82)))


@pytest.mark.parametrize("change", ["actor", "rerunner", "branch", "workflow_blob", "attempt", "self_hosted", "implementation"])
def test_unqualified_host_never_reads_dispatch_or_starts_mutator(change: str) -> None:
    facts = NativeFacts()
    ctx = context()
    if change == "actor": facts.run["actor"] = {"id": 9}
    elif change == "rerunner": facts.run["triggering_actor"] = {"id": 9}
    elif change == "branch": facts.run["head_branch"] = "untrusted-task"
    elif change == "workflow_blob": facts.blob = oid(999)
    elif change == "attempt": facts.run["run_attempt"] = 2
    elif change == "self_hosted": facts.job["labels"] = ["self-hosted"]
    elif change == "implementation": ctx = replace(ctx, implementation_ref=oid(999))
    def forbidden() -> Never:
        raise AssertionError("unqualified host accessed write credential or dispatch input")
    with pytest.raises(c.Unavailable):
        h.run(config(), lambda: ctx, lambda: h.NativeHost(facts), forbidden, forbidden)


def test_other_native_wakeups_cannot_admit_from_dispatch_data() -> None:
    adapter = FakeAdapter()
    def forbidden() -> Never:
        raise AssertionError("callback consumed a new-source descriptor")
    result = h.run(config(), lambda: replace(context(), event_name="workflow_run"), FakeHost, lambda: adapter, forbidden)
    assert result.status == "idle" and adapter.writes == []


def test_single_policy_identity_omits_only_its_own_digest_and_parser_never_repairs_it() -> None:
    value = config()
    assert value.enrollment is not None and value.check_plan is not None
    changed_self = replace(value, enrollment=replace(value.enrollment, policy_digest=digest(99)))
    assert h.policy_identity(changed_self) == h.policy_identity(value)
    assert h.policy_identity(replace(value, workflow_blob_oid=oid(999))) != h.policy_identity(value)
    wire = {"schema_version": 2, "enabled": True, "enrollment": {"schema_version": 2, **asdict(value.enrollment)},
            "check_plan": {"schema_version": 1, **asdict(value.check_plan)}, "workflow_id": value.workflow_id,
            "workflow_path": value.workflow_path, "workflow_blob_oid": value.workflow_blob_oid,
            "shared_source_pin": value.shared_source_pin, "shared_source_repository": value.shared_source_repository,
            "job_name": value.job_name, "requester_ids": value.requester_ids}
    assert h.parse_config(json.dumps(wire).encode()) == value
    wire["workflow_blob_oid"] = oid(999)
    with pytest.raises(c.Invalid):
        h.parse_config(json.dumps(wire).encode())


def test_hosted_main_disabled_ignores_missing_native_context_and_credentials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    policy = tmp_path / "policy.json"
    policy.write_text('{"schema_version":2,"enabled":false}')
    def forbidden(*args: object, **kwargs: object) -> Never:
        raise AssertionError("disabled entry started host or credentials")
    monkeypatch.setattr(h, "_context", forbidden)
    monkeypatch.setattr(h.g, "HttpTransport", forbidden)
    assert h.hosted_main(policy) == 0


def test_operator_uses_same_scheduler_without_claiming_native_run_identity() -> None:
    adapter = FakeAdapter()
    adapter.pending = True
    assert run(adapter).status == "waiting"
    adapter.pending = False
    authority = h.OperatorAuthority(r.OperatorInvocation(5, handle(800), digest(81), digest(82)), digest(83), handle(1), 1)
    result = h.advance(config(), authority, FakeHost(), adapter)
    assert result.status == "delivered" and adapter.merges == 1
    delivery = adapter.state.lookup_ticket(handle(1)).delivery
    assert delivery is not None and isinstance(delivery.invocation, r.OperatorInvocation)


def test_no_effect_cannot_retry_until_original_worker_is_proved_quiescent() -> None:
    class NoEffectAdapter(FakeAdapter):
        def reconcile(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.NoEffect:
            return r.NoEffect(reservation.operation_id, reservation.invocation, reservation.subject_digest, digest(95))
    adapter = NoEffectAdapter()
    adapter.stale_base = adapter.unknown = True
    host = FakeHost()
    assert run(adapter, host).status == "uncertain" and adapter.refreshes == 1
    assert run(adapter, host).status == "uncertain" and adapter.refreshes == 1
    host.stopped = True
    assert run(adapter, host).status == "uncertain" and adapter.refreshes == 2


def test_proved_native_head_change_exhausts_old_refresh_guard_without_guessing_no_effect() -> None:
    class AppliedAdapter(FakeAdapter):
        def reconcile(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.RefreshResult:
            return r.RefreshResult(reservation.operation_id, reservation.invocation, reservation.subject_digest,
                self.projection(ticket.source, self.head, oid(900)), digest(96))
    adapter = AppliedAdapter()
    adapter.stale_base = adapter.unknown = True
    host = FakeHost()
    assert run(adapter, host).status == "uncertain"
    adapter.head, adapter.stale_base, adapter.unknown = oid(101), False, False
    assert not host.stopped
    assert run(adapter, host).status == "delivered"
    assert adapter.refreshes == 1 and adapter.merges == 1


def test_unenrolled_operator_cannot_enter_the_shared_mutation_path() -> None:
    adapter = FakeAdapter()
    adapter.pending = True
    assert run(adapter).status == "waiting"
    authority = h.OperatorAuthority(r.OperatorInvocation(9, handle(800), digest(81), digest(82)), digest(83), handle(1), 1)
    adapter.pending = False
    before = len(adapter.writes)
    with pytest.raises(c.Unavailable):
        h.advance(config(), authority, FakeHost(), adapter)
    assert len(adapter.writes) == before and adapter.merges == 0


def repair_envelope(adapter: FakeAdapter) -> bytes:
    old = adapter.state.ticket(handle(1))
    entries = (*old.source.entries, r.SourceEntry(oid(15), "phase", ("refactor",)))
    source = replace(old.source, entries=entries, head=oid(15), authority_digest=digest(70))
    child = r.Ticket(handle(3), old.obligation_handle, source, old.requester_digest, old.handle,
                     delivery_mode=old.delivery_mode, guarded_refresh=old.guarded_refresh)
    return json.dumps({"schema_version": 2, "policy_digest": policy_digest(), "ticket": asdict(child),
                       "obligation": asdict(adapter.state.obligation(old.obligation_handle))}).encode()


def test_authenticated_repair_dispatch_supersedes_and_retains_original_obligation() -> None:
    adapter = FakeAdapter()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    raw = repair_envelope(adapter)
    adapter.fail = False
    adapter.head = oid(15)
    assert run(adapter, raw=raw).status == "delivered"
    obligation = adapter.state.obligation(handle(101))
    assert obligation.current_ticket == handle(3) and obligation.repair_count == 1 and obligation.revision_count == 2
    assert adapter.state.lookup_ticket(handle(1)).state == r.State.SUPERSEDED
    assert adapter.state.lookup_ticket(handle(3)).state == r.State.DELIVERED
    assert run(adapter, raw=raw).status == "delivered"
    assert adapter.merges == 1


def test_lost_repair_owner_cas_response_resumes_same_successor_without_counter_reset() -> None:
    class Interrupted(FakeAdapter):
        stop = True
        def append(self, request: r.AppendRequest) -> str:
            result = super().append(request)
            if request.state.action is not None and request.state.action.kind == "repair_owner" and self.stop:
                self.stop = False
                raise c.Ambiguous("lost_admission_response")
            return result
    adapter = Interrupted()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    raw = repair_envelope(adapter)
    adapter.fail = False
    adapter.head = oid(15)
    with pytest.raises(c.Ambiguous):
        run(adapter, raw=raw)
    assert adapter.state.obligation(handle(101)).repair_count == 1
    # A resumed producer may observe our already-reserved owner, while the old
    # durable outbox still contains the preceding unreserved index observation.
    observed = repair_envelope(adapter)
    assert run(adapter, raw=observed).status == "delivered"
    assert run(adapter, raw=raw).status == "delivered"
    assert adapter.state.obligation(handle(101)).repair_count == 1


def test_missing_or_obsolete_dispatch_policy_cannot_inherit_current_enrollment() -> None:
    for missing in (True, False):
        body = json.loads(envelope())
        if missing:
            body.pop("policy_digest")
        else:
            body["policy_digest"] = digest(99)
        adapter = FakeAdapter()
        with pytest.raises((c.Invalid, c.Unavailable)):
            run(adapter, raw=json.dumps(body).encode())
        assert adapter.writes == [] and adapter.merges == 0


def test_task_without_guarded_refresh_waits_without_rewriting_its_branch() -> None:
    adapter = FakeAdapter()
    adapter.stale_base = True
    raw = json.loads(envelope())
    raw["ticket"]["guarded_refresh"] = False
    result = run(adapter, raw=json.dumps(raw).encode())
    assert result.status == "repair_pending" and result.detail == "task_refresh_not_authorized"
    assert adapter.refreshes == adapter.merges == 0
    assert adapter.state.ticket(handle(1)).reservation is None and adapter.state.target.active is None


def test_task_admin_delivery_cannot_inherit_unenrolled_global_authority() -> None:
    adapter = FakeAdapter()
    raw = json.loads(envelope())
    raw["ticket"]["delivery_mode"] = "admin"
    with pytest.raises(c.Unavailable):
        run(adapter, raw=json.dumps(raw).encode())
    assert adapter.writes == [] and adapter.merges == adapter.refreshes == 0


def test_operator_exact_subject_and_generation_never_select_another_task() -> None:
    adapter = FakeAdapter()
    adapter.pending = True
    assert run(adapter).status == "waiting"
    authority = h.OperatorAuthority(r.OperatorInvocation(5, handle(800), digest(81), digest(82)), digest(83), handle(1), 1)
    count = len(adapter.writes)
    for bad in (replace(authority, expected_handle=handle(2)), replace(authority, expected_generation=2)):
        with pytest.raises(c.Conflict):
            h.advance(config(), bad, FakeHost(), adapter)
    assert len(adapter.writes) == count and adapter.merges == 0


def test_regenerated_synthetic_commit_rebuilds_generation_without_cross_sha_receipts() -> None:
    adapter = FakeAdapter()
    adapter.pending = True
    assert run(adapter).status == "waiting"
    candidate = adapter.state.ticket(handle(1)).candidate
    assert candidate is not None and candidate.tested_oid == oid(901)
    adapter.tested = oid(903)
    adapter.pending = False
    assert run(adapter).status == "delivered"
    delivered = adapter.state.lookup_ticket(handle(1))
    assert delivered.candidate is not None and delivered.candidate.tested_oid == oid(903)
    assert delivered.generation == 2
    assert adapter.qualified_oids == [oid(901), oid(903)]


def test_definite_unchanged_native_rejection_is_durable_and_never_retried_by_wakeups() -> None:
    class Rejected(FakeAdapter):
        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.merges += 1
            raise g.NativeRejection(digest(97))
    adapter = Rejected()
    assert run(adapter).status == "repair_pending"
    blocked = adapter.state.ticket(handle(1))
    assert blocked.state == r.State.REPAIR_PENDING and blocked.reservation is None
    assert len(blocked.reconciliations) == 1 and blocked.failure_digest is not None
    assert adapter.state.target.active is None
    assert run(adapter).status == "idle"
    assert adapter.merges == 1


def test_definite_rejection_with_new_tested_input_reprepares_without_coding_repair() -> None:
    class Changed(FakeAdapter):
        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            if self.merges == 0:
                self.merges += 1
                self.tested = oid(903)
                raise g.NativeRejection(digest(98))
            return super().merge(ticket, reservation)
    adapter = Changed()
    assert run(adapter).status == "delivered"
    delivered = adapter.state.lookup_ticket(handle(1))
    assert delivered.generation == 2 and delivered.failure_digest is None
    assert len(delivered.reconciliations) == 1
    assert adapter.qualified_oids == [oid(901), oid(903)]
    assert adapter.merges == 2


def test_lost_atomic_rejection_response_cannot_leave_a_retryable_reservation_gap() -> None:
    class LostResponse(FakeAdapter):
        stop = True
        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.merges += 1
            raise g.NativeRejection(digest(97))
        def append(self, request: r.AppendRequest) -> str:
            result = super().append(request)
            if request.state.action is not None and request.state.action.kind == "native_rejected" and self.stop:
                self.stop = False
                assert request.before.ticket(handle(1)).reservation is not None
                assert request.state.ticket(handle(1)).state == r.State.REPAIR_PENDING
                raise c.Ambiguous("lost_final_rejection_response")
            return result
    adapter = LostResponse()
    with pytest.raises(c.Ambiguous):
        run(adapter)
    blocked = adapter.state.ticket(handle(1))
    assert blocked.state == r.State.REPAIR_PENDING and blocked.reservation is None
    assert blocked.failure_digest == digest(97) and len(blocked.reconciliations) == 1
    assert run(adapter).status == "idle"
    assert adapter.merges == 1


def test_full_capacity_crash_after_supersede_archives_before_another_repair_admission(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(r, "MAX_TICKETS", 3)
    class TwoRoots(FakeAdapter):
        stop = True
        heads: dict[int, str]
        def observe_pr(self, number: int) -> g.PullFacts:
            return replace(super().observe_pr(number), head=getattr(self, "heads", {}).get(number, self.head))
        def append(self, request: r.AppendRequest) -> str:
            result = super().append(request)
            if request.state.action is not None and request.state.action.kind == "supersede" and self.stop:
                self.stop = False
                raise c.Ambiguous("lost_supersession_response")
            return result
    adapter = TwoRoots()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    other_source = r.SourceSeries("example/repo", 2, oid(900), oid(24), (
        r.SourceEntry(oid(21), "phase", ("domain",)), r.SourceEntry(oid(24), "phase", ("test_driven_implementation",))), digest(2))
    other = r.Ticket(handle(2), handle(102), other_source, requested().requester_digest, guarded_refresh=True)
    state = r.admit_authenticated(adapter.state, other, r.Obligation(handle(102), handle(2), digest(6)),
        c.Admission(c.identity(other_source), other.requester_digest, policy_digest(), digest(4)))
    state = r.claim(state, handle(2), oid(900), adapter.plan.digest)
    adapter.state = r.record_failure(state, handle(2), state.target.generation, digest(96))
    first = repair_envelope(adapter)
    adapter.fail = False
    adapter.heads = {1: oid(15), 2: oid(35)}
    with pytest.raises(c.Ambiguous):
        run(adapter, raw=first)
    assert adapter.state.target.retained_count == 3
    source2 = replace(other_source, entries=(*other_source.entries, r.SourceEntry(oid(35), "phase", ("refactor",))),
                      head=oid(35), authority_digest=digest(74))
    child2 = r.Ticket(handle(4), handle(102), source2, other.requester_digest, handle(2), guarded_refresh=True)
    second = json.dumps({"schema_version": 2, "policy_digest": policy_digest(), "ticket": asdict(child2),
                        "obligation": asdict(adapter.state.obligation(handle(102)))}).encode()
    adapter.pending = True
    assert run(adapter, raw=second).status == "waiting"
    assert adapter.state.target.retained_count == 2
    assert adapter.state.obligation(handle(101)).current_ticket == handle(3)
    assert adapter.state.obligation(handle(102)).current_ticket == handle(4)
    assert adapter.state.obligation(handle(101)).repair_count == adapter.state.obligation(handle(102)).repair_count == 1


@pytest.mark.parametrize("reason", ["permission", "head_changed"])
def test_definite_unreserved_task_block_does_not_starve_unrelated_ready_work(reason: str) -> None:
    class TwoPulls(FakeAdapter):
        first_head = oid(14)
        def observe_pr(self, number: int) -> g.PullFacts:
            return replace(super().observe_pr(number), head=self.first_head if number == 1 else oid(24))
        def get(self, path: str) -> object:
            if path.startswith("compare/"):
                return {"merge_base_commit": {"sha": oid(899) if reason == "permission" and path.endswith(oid(14)) else oid(900)}}
            return super().get(path)
        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.merges += 1
            assert ticket.candidate is not None and ticket.projection is not None
            mapping = tuple(c.CommitPair(pair.landed, oid(502 + n)) for n, pair in enumerate(ticket.projection.mapping))
            return r.Delivery(reservation.operation_id, reservation.invocation, c.identity(ticket.candidate),
                c.identity(ticket.projection), ticket.source.pr_number, mapping[-1].landed, mapping, digest(94))
    adapter = TwoPulls()
    first = replace(requested(), guarded_refresh=False) if reason == "permission" else requested()
    state = r.admit_authenticated(adapter.state, first, r.Obligation(first.obligation_handle, first.handle, digest(6)),
        c.Admission(c.identity(first.source), first.requester_digest, policy_digest(), digest(4)))
    other_source = r.SourceSeries("example/repo", 2, oid(900), oid(24), (
        r.SourceEntry(oid(21), "phase", ("domain",)), r.SourceEntry(oid(24), "phase", ("test_driven_implementation",))), digest(2))
    other = r.Ticket(handle(2), handle(102), other_source, first.requester_digest, guarded_refresh=True)
    state = r.admit_authenticated(state, other, r.Obligation(handle(102), handle(2), digest(6)),
        c.Admission(c.identity(other_source), other.requester_digest, policy_digest(), digest(4)))
    adapter.state = state
    if reason == "head_changed":
        adapter.pending = True
        assert h.run(config(), lambda: replace(context(), event_name="schedule"), FakeHost, lambda: adapter).status == "waiting"
        adapter.first_head = oid(15)
        adapter.pending = False
    blocked = h.run(config(), lambda: replace(context(), event_name="schedule"), FakeHost, lambda: adapter)
    assert blocked.status == "repair_pending" and adapter.state.target.active is None
    assert adapter.state.ticket(handle(1)).source == first.source and adapter.state.ticket(handle(1)).reservation is None
    progressed = h.run(config(), lambda: replace(context(), event_name="schedule"), FakeHost, lambda: adapter)
    assert progressed.status == "delivered" and progressed.handle == handle(2)
    assert adapter.state.ticket(handle(1)).state == r.State.REPAIR_PENDING


def test_unqualified_compare_metadata_cannot_trigger_a_refresh_or_release_custody() -> None:
    class MissingComparison(FakeAdapter):
        def get(self, path: str) -> object:
            return {"merge_base_commit": {}}
    adapter = MissingComparison()
    with pytest.raises((c.Invalid, c.Unavailable)):
        run(adapter)
    assert adapter.refreshes == adapter.merges == 0
    assert adapter.state.target.active == handle(1)
    assert adapter.state.ticket(handle(1)).reservation is None


def test_readonly_historical_quiescence_has_no_fabricated_current_host_context(monkeypatch: pytest.MonkeyPatch) -> None:
    facts = NativeFacts()
    prior = h.NativeHost(facts).verify(config(), context()).invocation
    facts.calls.clear()
    def forbidden(*args: object, **kwargs: object) -> Never:
        raise AssertionError("historical reader fabricated a current hosted run")
    monkeypatch.setattr(h.NativeHost, "verify", forbidden)
    port = h.NativeHost.for_reconciliation(facts, config())
    assert facts.calls == []
    facts.run["status"] = facts.job["status"] = "completed"
    assert port.quiescent(prior)
    assert any("/attempts/1" in path for path in facts.calls)
    with pytest.raises(c.Unavailable):
        h.NativeHost.for_reconciliation(facts, h.HostedConfig())
    enrolled = config().enrollment
    assert enrolled is not None
    with pytest.raises(c.Invalid):
        h.NativeHost.for_reconciliation(facts, replace(config(), enrollment=replace(enrolled, policy_digest=digest(99))))


@pytest.mark.parametrize("reason", ["draft", "closed", "merged", "head_changed"])
def test_positive_queued_source_block_parks_without_claiming_and_next_task_progresses(reason: str) -> None:
    class QueuedSource(FakeAdapter):
        def observe_pr(self, number: int) -> g.PullFacts:
            native = replace(super().observe_pr(number), head=oid(14) if number == 1 else oid(24))
            if number == 1:
                if reason in {"draft", "closed"}:
                    raise g.SourceChanged(digest(98))
                if reason == "merged":
                    return replace(native, merged=True, merged_at="2026-01-01T00:00:00Z", merge_oid=oid(503))
                return replace(native, head=oid(15))
            return native
        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            assert ticket.candidate is not None and ticket.projection is not None
            mapping = tuple(c.CommitPair(pair.landed, oid(502 + n)) for n, pair in enumerate(ticket.projection.mapping))
            self.merges += 1
            return r.Delivery(reservation.operation_id, reservation.invocation, c.identity(ticket.candidate),
                c.identity(ticket.projection), ticket.source.pr_number, mapping[-1].landed, mapping, digest(94))
    adapter = QueuedSource()
    first = requested()
    state = r.admit_authenticated(adapter.state, first, r.Obligation(first.obligation_handle, first.handle, digest(6)),
        c.Admission(c.identity(first.source), first.requester_digest, policy_digest(), digest(4)))
    source2 = r.SourceSeries("example/repo", 2, oid(900), oid(24), (
        r.SourceEntry(oid(21), "phase", ("domain",)), r.SourceEntry(oid(24), "phase", ("test_driven_implementation",))), digest(2))
    second = r.Ticket(handle(2), handle(102), source2, first.requester_digest, guarded_refresh=True)
    adapter.state = r.admit_authenticated(state, second, r.Obligation(handle(102), handle(2), digest(6)),
        c.Admission(c.identity(source2), second.requester_digest, policy_digest(), digest(4)))
    result = h.run(config(), lambda: replace(context(), event_name="schedule"), FakeHost, lambda: adapter)
    assert result.status == "repair_pending" and adapter.state.target.active is None
    parked = adapter.state.ticket(handle(1))
    assert parked.state == r.State.REPAIR_PENDING and parked.generation == 0 and parked.candidate is None
    assert adapter.refreshes == adapter.merges == 0
    assert h.run(config(), lambda: replace(context(), event_name="schedule"), FakeHost, lambda: adapter).handle == handle(2)
    assert adapter.merges == 1


def test_hosted_policy_binding_is_a_regular_workspace_relative_json_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    workspace = tmp_path / "workspace"
    policy = workspace / ".github" / "policy.json"
    policy.parent.mkdir(parents=True)
    policy.write_text('{}')
    monkeypatch.setenv("GITHUB_WORKSPACE", str(workspace))
    assert h._workspace_policy_path(policy) == ".github/policy.json"
    outside = tmp_path / "outside.json"
    outside.write_text('{}')
    with pytest.raises(c.Invalid):
        h._workspace_policy_path(outside)
    linked = workspace / "alias.json"
    linked.symlink_to(policy)
    with pytest.raises(c.Invalid):
        h._workspace_policy_path(linked)


def validation_envelope(adapter: FakeAdapter, correction: int = 75) -> bytes:
    old = adapter.state.ticket(handle(1))
    assert old.failure_digest is not None
    request = r.ValidationRepair(old.handle, old.generation, old.failure_digest, digest(correction))
    return json.dumps({"schema_version": 2, "policy_digest": policy_digest(), "ticket": asdict(request),
        "obligation": asdict(adapter.state.obligation(old.obligation_handle))}).encode()


def test_validation_repair_requires_fresh_checks_without_code_or_phase_changes() -> None:
    adapter = FakeAdapter()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    old = adapter.state.ticket(handle(1))
    raw = validation_envelope(adapter)
    request = r.decode("validation_repair", c._canonical(json.loads(raw)["ticket"]))
    assert isinstance(request, r.ValidationRepair)
    adapter.fail = False
    assert run(adapter, raw=raw).status == "delivered"
    current = adapter.state.lookup_ticket(r.validation_repair_handle(request))
    assert current.source == old.source and current.projection == old.projection
    assert current.predecessor == old.handle and current.state == r.State.DELIVERED
    assert adapter.state.lookup_ticket(old.handle).state == r.State.SUPERSEDED
    assert adapter.refreshes == 0 and adapter.merges == 1
    assert adapter.qualified_oids == [oid(901), oid(901)]
    obligation = adapter.state.obligation(old.obligation_handle)
    assert obligation.grant_digest == digest(6)
    assert (obligation.repair_count, obligation.revision_count) == (1, 2)
    # Lost dispatcher acknowledgement is an immutable archived lookup, even
    # though the source PR is now closed; it cannot produce another merge.
    assert run(adapter, raw=raw).status == "delivered"
    assert adapter.merges == 1
    assert adapter.state.obligation(old.obligation_handle) == obligation


def test_validation_repair_native_sender_binding_precedes_any_archive_cas() -> None:
    adapter = FakeAdapter()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    raw = validation_envelope(adapter)
    other = replace(requested(), handle=handle(2), obligation_handle=handle(102),
                    source=replace(requested().source, pr_number=2))
    receipt = c.Admission(c.identity(other.source), other.requester_digest, policy_digest(), digest(80))
    adapter.state = r.admit_authenticated(adapter.state, other, r.Obligation(handle(102), handle(2), digest(6)), receipt)
    adapter.state = r.reject_queued(adapter.state, other.handle, digest(81))
    class AnotherNativeSender(FakeHost):
        def verify(self, config: h.HostedConfig, context: h.HostContext) -> h.VerifiedHost:
            return replace(super().verify(config, context), actor_id=6)
    before = len(adapter.writes)
    with pytest.raises(c.Unavailable, match="requester"):
        run(adapter, AnotherNativeSender(), raw)
    assert len(adapter.writes) == before and adapter.merges == adapter.refreshes == 0
    assert adapter.state.ticket(other.handle).state == r.State.REJECTED


def test_validation_repair_lost_atomic_cas_response_does_not_duplicate_or_reset_counters() -> None:
    class LostResponse(FakeAdapter):
        stop = True
        def append(self, request: r.AppendRequest) -> str:
            result = super().append(request)
            if request.state.action is not None and request.state.action.kind == "validation_repair" and self.stop:
                self.stop = False
                raise c.Ambiguous("lost_validation_repair_response")
            return result
    adapter = LostResponse()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    raw = validation_envelope(adapter)
    adapter.fail = False
    with pytest.raises(c.Ambiguous):
        run(adapter, raw=raw)
    assert adapter.state.obligation(handle(101)).repair_count == 1
    assert run(adapter, raw=raw).status == "delivered"
    assert adapter.state.obligation(handle(101)).repair_count == 1
    assert adapter.merges == 1


def test_validation_repair_archived_duplicate_does_not_resurrect_after_newer_child() -> None:
    class PinnedLookups(FakeAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.cold: dict[str, r.Archive] = {}
        def append(self, request: r.AppendRequest) -> str:
            # Native additive Git writes retain unloaded lifetime archives.
            for row in (*self.state.archives, *request.state.archives):
                self.cold[row.ticket.handle] = row
            return super().append(request)
        def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
            head, files = super().read_control(lookup_handles)
            required = {ticket.obligation_handle for ticket in self.state.tickets}
            required.update(self.cold[handle].ticket.obligation_handle for handle in lookup_handles if handle in self.cold)
            current = {row.current_ticket for row in self.state.obligations if row.handle in required}
            requested = set(lookup_handles) | current
            files.update({"integration/v2/archive/tickets/" + handle + ".json": r.encode(self.cold[handle])
                          for handle in requested if handle in self.cold})
            selected = {"integration/v2/archive/tickets/" + handle + ".json" for handle in requested}
            return head, {path: raw for path, raw in files.items()
                          if not path.startswith("integration/v2/archive/") or path in selected}
    adapter = PinnedLookups()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    adapter.state = replace(adapter.state, obligations=tuple(
        replace(row, repair_ceiling=2) if row.handle == handle(101) else row
        for row in adapter.state.obligations))
    raw = validation_envelope(adapter)
    request = r.decode("validation_repair", c._canonical(json.loads(raw)["ticket"]))
    assert isinstance(request, r.ValidationRepair)
    successor_handle = r.validation_repair_handle(request)
    adapter.fail = False
    adapter.pending = True
    assert run(adapter, raw=raw).status == "waiting"
    adapter.pending = False
    adapter.fail = True
    assert run(adapter, raw=raw).status == "repair_pending"
    successor = adapter.state.ticket(successor_handle)
    changed_source = replace(successor.source, entries=(*successor.source.entries,
        r.SourceEntry(oid(15), "phase", ("refactor",))), head=oid(15), authority_digest=digest(70))
    child = r.Ticket(handle(3), successor.obligation_handle, changed_source, successor.requester_digest,
        predecessor=successor.handle, delivery_mode=successor.delivery_mode, guarded_refresh=successor.guarded_refresh)
    child_raw = json.dumps({"schema_version": 2, "policy_digest": policy_digest(), "ticket": asdict(child),
        "obligation": asdict(adapter.state.obligation(child.obligation_handle))}).encode()
    adapter.fail = False
    adapter.head = oid(15)
    assert run(adapter, raw=child_raw).status == "delivered"
    index = adapter.state.obligation(child.obligation_handle)
    assert (index.current_ticket, index.repair_count, index.revision_count) == (child.handle, 2, 3)
    assert adapter.state.tickets == ()
    before = len(adapter.writes)
    report = run(adapter, raw=raw)
    assert report.status == "accepted" and report.handle == successor.handle
    assert len(adapter.writes) == before and adapter.merges == 1
    assert adapter.state.obligation(child.obligation_handle) == index


def refresh_only_envelope(ticket: r.Ticket, selected: h.HostedConfig) -> bytes:
    assert selected.enrollment is not None
    return json.dumps({"schema_version": 2, "policy_digest": selected.enrollment.policy_digest,
                       "ticket": asdict(ticket),
                       "obligation": asdict(r.Obligation(ticket.obligation_handle, ticket.handle, digest(6)))}).encode()


def hosted_refresh_ticket(selected: h.HostedConfig, *, adopt: bool = True) -> r.Ticket:
    assert selected.enrollment is not None
    base = replace(requested(), operation="refresh_only", guarded_refresh=False)
    if not adopt:
        return base
    adoption = r.RefreshAdoption(base.source.pr_number, "ready", c.identity(base.source),
                                 base.source.head, oid(900), selected.enrollment.policy_digest, 1)
    return replace(base, refresh_adoption=adoption)


def test_hosted_dispatch_refresh_only_completes_fresh_without_merge_or_delivery() -> None:
    selected = refresh_config()
    adapter = refresh_adapter(selected)
    adapter.stale_base = True
    ticket = hosted_refresh_ticket(selected)
    report = run(adapter, raw=refresh_only_envelope(ticket, selected), selected=selected)
    assert report.status == "fresh" and report.handle == handle(1)
    assert adapter.refreshes == 1 and adapter.merges == 0
    stored = adapter.state.lookup_ticket(handle(1))
    assert stored.state is r.State.FRESH and stored.delivery is None and stored.freshness is not None
    assert stored.candidate is not None and stored.freshness.candidate_digest == c.identity(stored.candidate)
    kinds = [write.state.action.args[2] for write in adapter.writes
             if write.state.action is not None and write.state.action.kind == "reserve_native"]
    assert kinds == ["refresh"]
    for write in adapter.writes:
        assert all(row.reservation is None or row.reservation.kind == "refresh" for row in write.state.tickets)


def test_hosted_refresh_only_requires_policy_refresh_right_and_adoption() -> None:
    selected = refresh_config()
    adapter = refresh_adapter(selected)
    ticket = hosted_refresh_ticket(selected)
    with pytest.raises(c.Unavailable, match="refresh_operation_not_authorized"):
        run(adapter, raw=refresh_only_envelope(ticket, config()))
    assert adapter.writes == [] and adapter.refreshes == 0 and adapter.merges == 0
    missing = hosted_refresh_ticket(selected, adopt=False)
    with pytest.raises(c.Conflict, match="refresh_adoption_required"):
        run(adapter, raw=refresh_only_envelope(missing, selected), selected=selected)
    assert adapter.writes == [] and adapter.refreshes == 0 and adapter.merges == 0


class ExclusionInjectingAdapter(FakeAdapter):
    def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
        head, rows = super().read_control(lookup_handles)
        if any(ticket.reservation is not None for ticket in self.state.tickets):
            claim = r.ExclusionClaim(digest(999), "example/repo", ("refs/heads/main", "refs/heads/task"))
            rows = {**rows, "integration/v2/target.json": r.encode(
                replace(self.state.target, exclusions=(claim,)))}
        return head, rows


def test_shared_exclusion_revalidation_refuses_native_call_after_reservation() -> None:
    adapter = ExclusionInjectingAdapter()
    with pytest.raises((c.Conflict, c.Invalid, c.Unavailable)):
        run(adapter)
    assert adapter.merges == 0 and adapter.refreshes == 0


class SharedControl:
    def __init__(self, selected: h.HostedConfig) -> None:
        assert selected.enrollment is not None
        self.tip = oid(10000)
        self.state = r.RuntimeSnapshot(
            r.Target("example/repo", "main", oid(999), selected.enrollment.policy_digest), (), ())


class ClusterAdapter(FakeAdapter):
    def __init__(self, remote: SharedControl, selected: h.HostedConfig | None = None) -> None:
        super().__init__()
        self.remote = remote
        if selected is not None:
            assert selected.enrollment is not None and selected.check_plan is not None
            self.enrollment = selected.enrollment
            self.plan = selected.check_plan
        self.local_writes: list[r.AppendRequest] = []

    def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
        rows = {"integration/v2/target.json": r.encode(self.remote.state.target)}
        rows.update({f"integration/v2/tickets/{v.handle}.json": r.encode(v) for v in self.remote.state.tickets})
        rows.update({f"integration/v2/obligations/{v.handle}.json": r.encode(v) for v in self.remote.state.obligations})
        rows.update({f"integration/v2/archive/tickets/{v.ticket.handle}.json": r.encode(v) for v in self.remote.state.archives})
        return self.remote.tip, rows

    def append(self, request: r.AppendRequest) -> str:
        if request.expected_head != self.remote.tip:
            raise c.Conflict("control_head_changed")
        self.local_writes.append(request)
        self.remote.state = request.state
        self.remote.tip = oid(int(self.remote.tip, 16) + 1)
        return self.remote.tip


def host_for(selected: h.HostedConfig) -> h.VerifiedHost:
    return FakeHost().verify(selected, context())


def test_shared_exclusion_ledger_validation_idempotence_and_owner_only_release() -> None:
    selected = config()
    host = host_for(selected)
    remote = SharedControl(selected)
    clone = ClusterAdapter(remote, selected)
    refs = ("refs/heads/main", "refs/heads/task")
    report = h.claim_exclusion(selected, host, clone, digest(50), "example/repo", refs)
    assert report.status == "claimed" and report.control_head == remote.tip
    assert len(remote.state.target.exclusions) == 1
    claim = remote.state.target.exclusions[0]
    assert claim.owner == digest(50) and claim.repository == "example/repo" and tuple(claim.refs) == refs
    before, tip = len(clone.local_writes), remote.tip
    assert h.claim_exclusion(selected, host, clone, digest(50), "example/repo", refs).control_head == tip
    assert len(clone.local_writes) == before and remote.tip == tip
    with pytest.raises(c.Conflict, match="exclusion_overlap"):
        h.claim_exclusion(selected, host, clone, digest(51), "example/repo", refs)
    clone.bad_rules = True
    with pytest.raises(c.Unavailable):
        h.claim_exclusion(selected, host, clone, digest(52), "example/repo", ("refs/heads/other", "refs/heads/x"))
    clone.bad_rules = False
    with pytest.raises(c.Conflict, match="exclusion_owner_mismatch"):
        h.release_exclusion(selected, host, clone, digest(51), "example/repo", refs)
    absent = ("refs/heads/base", "refs/heads/other")
    before = len(clone.local_writes)
    assert h.release_exclusion(selected, host, clone, digest(53), "example/repo", absent).status == "released"
    assert len(clone.local_writes) == before
    released = h.release_exclusion(selected, host, clone, digest(50), "example/repo", refs)
    assert released.status == "released" and remote.state.target.exclusions == ()
    before = len(clone.local_writes)
    assert h.release_exclusion(selected, host, clone, digest(50), "example/repo", refs).status == "released"
    assert len(clone.local_writes) == before


def test_shared_exclusion_fails_closed_on_unavailable_ambiguous_and_credential_loss() -> None:
    selected = config()
    host = host_for(selected)
    refs = ("refs/heads/main", "refs/heads/task")

    class Lost(ClusterAdapter):
        def __init__(self, remote: SharedControl, mode: str) -> None:
            super().__init__(remote, selected)
            self.mode = mode

        def append(self, request: r.AppendRequest) -> str:
            kind = request.state.action.kind if request.state.action is not None else None
            if self.mode == "claim_before" and kind == "claim_exclusion":
                self.mode = ""
                raise c.Ambiguous("lost_claim_response")
            if self.mode == "claim_after" and kind == "claim_exclusion":
                self.mode = ""
                super().append(request)
                raise c.Ambiguous("lost_claim_response")
            if self.mode == "credential" and kind == "claim_exclusion":
                raise c.Unavailable("credential_lost")
            if self.mode == "release_before" and kind == "release_exclusion":
                self.mode = ""
                raise c.Ambiguous("lost_release_response")
            if self.mode == "release_after" and kind == "release_exclusion":
                self.mode = ""
                super().append(request)
                raise c.Ambiguous("lost_release_response")
            return super().append(request)

    remote = SharedControl(selected)
    clone = Lost(remote, "claim_before")
    with pytest.raises(c.Ambiguous):
        h.claim_exclusion(selected, host, clone, digest(50), "example/repo", refs)
    assert remote.state.target.exclusions == ()
    assert h.claim_exclusion(selected, host, clone, digest(50), "example/repo", refs).status == "claimed"
    assert len(remote.state.target.exclusions) == 1

    remote_after = SharedControl(selected)
    clone_after = Lost(remote_after, "claim_after")
    assert h.claim_exclusion(selected, host, clone_after, digest(50), "example/repo", refs).status == "claimed"
    assert len(remote_after.state.target.exclusions) == 1
    before = len(clone_after.local_writes)
    assert h.claim_exclusion(selected, host, clone_after, digest(50), "example/repo", refs).status == "claimed"
    assert len(clone_after.local_writes) == before

    remote_cred = SharedControl(selected)
    clone_cred = Lost(remote_cred, "credential")
    with pytest.raises(c.Unavailable, match="credential_lost"):
        h.claim_exclusion(selected, host, clone_cred, digest(50), "example/repo", refs)
    assert remote_cred.state.target.exclusions == () and remote_cred.tip == oid(10000)

    remote_release = SharedControl(selected)
    clone_release = Lost(remote_release, "")
    assert h.claim_exclusion(selected, host, clone_release, digest(50), "example/repo", refs).status == "claimed"
    clone_release.mode = "release_before"
    with pytest.raises(c.Ambiguous):
        h.release_exclusion(selected, host, clone_release, digest(50), "example/repo", refs)
    assert len(remote_release.state.target.exclusions) == 1
    clone_release.mode = "release_after"
    assert h.release_exclusion(selected, host, clone_release, digest(50), "example/repo", refs).status == "released"
    assert remote_release.state.target.exclusions == ()

    class Unreadable(ClusterAdapter):
        def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
            raise c.Unavailable("control_unreadable")

    remote_unreadable = SharedControl(selected)
    with pytest.raises(c.Unavailable, match="control_unreadable"):
        h.claim_exclusion(selected, host, Unreadable(remote_unreadable, selected),
                          digest(50), "example/repo", refs)
    assert remote_unreadable.state.target.exclusions == () and remote_unreadable.tip == oid(10000)

    revoked = ClusterAdapter(SharedControl(selected), selected)
    assert selected.enrollment is not None
    revoked.enrollment = replace(selected.enrollment, enabled=False)
    with pytest.raises(c.Unavailable):
        h.claim_exclusion(selected, host, revoked, digest(50), "example/repo", refs)
    disabled = h.HostedConfig()
    with pytest.raises(c.Unavailable):
        h.claim_exclusion(disabled, host, ClusterAdapter(SharedControl(selected), selected),
                          digest(50), "example/repo", refs)


@pytest.mark.parametrize("kind", ["freeze", "turn"])
@pytest.mark.parametrize("direction", [0, 1])
def test_four_clone_duplicate_freeze_turn_claim_orderings_are_refused(kind: str, direction: int) -> None:
    selected = config()
    remote = SharedControl(selected)
    first = ClusterAdapter(remote, selected)
    second = ClusterAdapter(remote, selected)
    if kind == "freeze":
        refs = ("refs/heads/dbsctr/test/a", "refs/heads/main", "refs/heads/rnd/batch/batch-1")
        owners = (digest(31), digest(32))
    else:
        refs = ("refs/heads/main", "refs/heads/task")
        owners = (digest(33), digest(34))
    chosen = (first, owners[0], second, owners[1])
    if direction:
        chosen = (second, owners[1], first, owners[0])
    winner, winner_owner, loser, loser_owner = chosen
    host = host_for(selected)
    assert h.claim_exclusion(selected, host, winner, winner_owner, "example/repo", refs).status == "claimed"
    local_before = list(loser.local_writes)
    tip_before, exclusions_before = remote.tip, remote.state.target.exclusions
    with pytest.raises(c.Conflict, match="exclusion_overlap"):
        h.claim_exclusion(selected, host, loser, loser_owner, "example/repo", refs)
    assert loser.local_writes == local_before and remote.tip == tip_before
    assert remote.state.target.exclusions == exclusions_before
    assert len(remote.state.target.exclusions) == 1
    assert remote.state.target.exclusions[0].owner == winner_owner


def test_controller_turn_reservation_unknown_visibility_holds_before_native_effect() -> None:
    for change in ("", "main"):
        class UnknownRefs(FakeAdapter):
            def observe_pr(self, number: int) -> g.PullFacts:
                return replace(super().observe_pr(number), head_ref=change)
        selected = config()
        adapter = UnknownRefs()
        assert selected.enrollment is not None
        adapter.enrollment = selected.enrollment
        adapter.state = replace(adapter.state, target=replace(adapter.state.target,
                                                             policy_digest=selected.enrollment.policy_digest))
        ticket = requested()
        adapter.state = r.admit_authenticated(
            adapter.state, ticket,
            r.Obligation(ticket.obligation_handle, ticket.handle, digest(6)),
            c.Admission(c.identity(ticket.source), ticket.requester_digest,
                        selected.enrollment.policy_digest, digest(4)))
        with pytest.raises((c.Conflict, c.Invalid), match="exclusion_visibility_missing"):
            run(adapter, selected=selected)
        assert adapter.refreshes == adapter.merges == 0
        assert not any(w.state.action is not None and w.state.action.kind == "reserve_native"
                       for w in adapter.writes)


def test_controller_shared_claim_and_reservation_overlap_both_orders() -> None:
    selected = config()
    host = host_for(selected)
    refs = ("refs/heads/main", "refs/heads/task")
    adapter = FakeAdapter()
    adapter.stale_base = True
    adapter.unknown = True
    assert run(adapter, selected=selected).status == "uncertain"
    reservation = adapter.state.ticket(handle(1)).reservation
    assert reservation is not None and tuple(reservation.refs) == refs
    before, tip = len(adapter.writes), adapter.tip
    with pytest.raises(c.Conflict, match="exclusion_reserved_effect"):
        h.claim_exclusion(selected, host, adapter, digest(61), "example/repo", refs)
    assert len(adapter.writes) == before and adapter.tip == tip

    blocked = FakeAdapter()
    blocked.stale_base = True
    claim = r.ExclusionClaim(digest(62), "example/repo", refs)
    blocked.state = replace(blocked.state, target=replace(blocked.state.target, exclusions=(claim,)))
    with pytest.raises(c.Conflict, match="exclusion_claim_overlaps"):
        run(blocked, selected=selected)
    assert blocked.refreshes == blocked.merges == 0


def test_controller_repair_claims_ref_before_reservation_and_honors_shared_ceiling() -> None:
    selected = config()
    host = host_for(selected)
    adapter = FakeAdapter()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    ticket = adapter.state.ticket(handle(1))
    obligation_handle = ticket.obligation_handle
    refs = ("refs/heads/task",)
    owner = digest(80)
    before = len(adapter.writes)
    report = h.reserve_repair(selected, host, adapter, obligation_handle, ticket.handle,
                              digest(70), owner, refs)
    assert report.status == "reserved"
    actions = [w.state.action.kind for w in adapter.writes[before:] if w.state.action is not None]
    assert "claim_exclusion" in actions and action_index(actions, "repair_owner") > actions.index("claim_exclusion")
    obligation = adapter.state.obligation(obligation_handle)
    assert obligation.repair_count == 1 and obligation.repair_owner == digest(70)
    assert any(claim.owner == owner and tuple(claim.refs) == refs for claim in adapter.state.target.exclusions)
    after = len(adapter.writes)
    assert h.reserve_repair(selected, host, adapter, obligation_handle, ticket.handle,
                            digest(70), owner, refs).status == "reserved"
    assert len(adapter.writes) == after and adapter.state.obligation(obligation_handle).repair_count == 1
    with pytest.raises(c.Conflict):
        h.reserve_repair(selected, host, adapter, obligation_handle, ticket.handle,
                         digest(71), digest(81), ("refs/heads/main",))
    assert adapter.state.obligation(obligation_handle).repair_count == 1

    zero = FakeAdapter()
    zero.fail = True
    assert run(zero).status == "repair_pending"
    zero_ticket = zero.state.ticket(handle(1))
    zero.state = replace(zero.state, obligations=tuple(
        replace(row, repair_ceiling=0) if row.handle == zero_ticket.obligation_handle else row
        for row in zero.state.obligations))
    before = len(zero.writes)
    with pytest.raises(c.Conflict, match="repair_ceiling"):
        h.reserve_repair(selected, host, zero, zero_ticket.obligation_handle, zero_ticket.handle,
                         digest(72), digest(82), ("refs/heads/task",))
    assert len(zero.writes) == before and zero.state.obligation(zero_ticket.obligation_handle).repair_count == 0
    assert zero.state.target.exclusions == ()


def action_index(actions: list[str], name: str) -> int:
    return actions.index(name)


def test_post_merge_accounting_order_and_lost_completion_retries_completion_only() -> None:
    class Accounting(FakeAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.events: list[str] = []
            self.lose_completion = False
            self.observe_calls = 0
            self.completion_calls = 0

        def append(self, request: r.AppendRequest) -> str:
            if request.state.action is not None:
                self.events.append("cas:" + request.state.action.kind)
            return super().append(request)

        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.events.append("merge")
            return super().merge(ticket, reservation)

        def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
            self.observe_calls += 1
            self.events.append("observe_push_checks")
            return digest(71)

        def record_completion(self, ticket: r.Ticket, delivery: r.Delivery, checks_digest: str) -> str:
            self.completion_calls += 1
            self.events.append("record_completion")
            if self.lose_completion:
                self.lose_completion = False
                raise c.Ambiguous("lost_completion_write")
            assert checks_digest == digest(71)
            return digest(72)

    adapter = Accounting()
    report = run(adapter)
    assert report.status == "delivered"
    order = ["cas:reserve_native", "merge", "cas:delivery", "cas:archive",
             "observe_push_checks", "record_completion"]
    positions = [adapter.events.index(item) for item in order]
    assert positions == sorted(positions)
    assert adapter.merges == 1 and adapter.observe_calls == 1 and adapter.completion_calls == 1

    lost = Accounting()
    lost.lose_completion = True
    with pytest.raises(c.Ambiguous, match="lost_completion_write"):
        run(lost)
    assert lost.merges == 1 and lost.completion_calls == 1
    merge_writes = sum(1 for w in lost.writes if w.state.action is not None and w.state.action.kind == "reserve_native")
    delivery_writes = sum(1 for w in lost.writes if w.state.action is not None and w.state.action.kind == "delivery")
    archive_writes = sum(1 for w in lost.writes if w.state.action is not None and w.state.action.kind == "archive")
    assert run(lost).status == "delivered"
    assert lost.merges == 1 and lost.observe_calls == 1 and lost.completion_calls == 2
    assert sum(1 for w in lost.writes if w.state.action is not None and w.state.action.kind == "reserve_native") == merge_writes
    assert sum(1 for w in lost.writes if w.state.action is not None and w.state.action.kind == "delivery") == delivery_writes
    assert sum(1 for w in lost.writes if w.state.action is not None and w.state.action.kind == "archive") == archive_writes


def test_lost_delivery_append_reconciles_read_only_without_second_merge() -> None:
    class DroppedDelivery(FakeAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.drop = True
            self.last_delivery: r.Delivery | None = None
            self.reconciles = 0

        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.last_delivery = super().merge(ticket, reservation)
            return self.last_delivery

        def append(self, request: r.AppendRequest) -> str:
            if (self.drop and request.state.action is not None
                    and request.state.action.kind == "delivery"):
                self.drop = False
                raise c.Ambiguous("lost_delivery_append")
            return super().append(request)

        def reconcile(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.reconciles += 1
            assert self.last_delivery is not None
            return self.last_delivery

    adapter = DroppedDelivery()
    with pytest.raises(c.Ambiguous, match="lost_delivery_append"):
        run(adapter)
    assert adapter.merges == 1
    assert run(adapter).status == "delivered"
    assert adapter.merges == 1 and adapter.reconciles == 1
    assert adapter.state.lookup_ticket(handle(1)).state is r.State.DELIVERED


CORE_SCRIPT = ROOT / "dot_local/bin/executable_dbsctrctl"


def load_core():
    loader = importlib.machinery.SourceFileLoader("integration_controller_core", str(CORE_SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    core = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = core
    loader.exec_module(core)
    return core


class FakeSharedExclusion:
    def __init__(self, events: list[tuple[object, ...]]) -> None:
        self.events = events

    def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
        self.events.append(("shared_claim", owner, repository, tuple(refs)))

    def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
        self.events.append(("shared_release", owner, repository, tuple(refs)))


def test_production_freeze_claims_all_refs_before_local_markers_or_checkpoint_and_releases_on_close(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    root = tmp_path / "repo"
    root.mkdir()
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    identifier = "batch-1"
    refs = ("refs/heads/dbsctr/test/a", "refs/heads/dbsctr/test/b")
    landing = f"refs/heads/rnd/batch/{identifier}"
    value = {"schema_version": 2, "batch_id": identifier, "branch": f"rnd/batch/{identifier}",
             "base": oid(900), "worktree": str(worktree), "sources": [], "state": "open",
             "graphify": None, "graphify_policy_set": False,
             "github": {"host": "github.com", "account": "owner", "repository": "owner/repo"},
             "created_at": "2026-01-01T00:00:00Z"}
    events: list[tuple[object, ...]] = []
    ledger = FakeSharedExclusion(events)
    checkpoint_holder: list[dict[str, object]] = []
    monkeypatch.setattr(core, "batch_lock", lambda *a: nullcontext())
    monkeypatch.setattr(core, "batch_claim_git_context", lambda: nullcontext())
    monkeypatch.setattr(core, "load_batch", lambda *a: (tmp_path / "batch.json", value))
    monkeypatch.setattr(core, "batch_claimed", lambda *a: False)
    monkeypatch.setattr(core, "batch_claim_unwind", lambda *a, **k: None)
    monkeypatch.setattr(core, "branch", lambda *a: value["branch"])
    monkeypatch.setattr(core, "status_paths", lambda *a: [])
    monkeypatch.setattr(core, "git", lambda *a, **k: SimpleNamespace(
        stdout=value["base"] if "rev-parse" in a else "", returncode=0))
    monkeypatch.setattr(core, "validate_batch_tip", lambda *a: None)
    monkeypatch.setattr(core, "batch_claim_integrated", lambda *a: set())
    monkeypatch.setattr(core, "batch_claim_source", lambda *a: ("dbsctr/test/a", oid(11), {}))
    monkeypatch.setattr(core, "batch_source_tip", lambda *a: oid(900))
    monkeypatch.setattr(core, "preview_batch_merges", lambda *a: (oid(950), []))
    monkeypatch.setattr(core, "batch_graphify_admission", lambda *a: None)
    monkeypatch.setattr(core, "batch_claim_names", lambda *a: [])
    monkeypatch.setattr(core, "batch_claim_preview", lambda *a: digest(55))
    monkeypatch.setattr(core, "batch_claim_marker", lambda cp, m: {"ref": m["ref"]})

    def store(*args):
        if args[1].name == "1.json":
            checkpoint_holder.append(args[2])
        events.append(("checkpoint", args[1].name))

    def acquire(*args):
        events.append(("marker", args[2]["ref"]))
        return True

    monkeypatch.setattr(core, "batch_claim_store", store)
    monkeypatch.setattr(core, "batch_claim_acquire", acquire)
    monkeypatch.setattr(core, "batch_claim_release", lambda *a: events.append(("local_release",)))
    monkeypatch.setattr(core, "private_json", lambda *a, **k: events.append(("expose", a[0].name)))
    members = [{"ref": refs[0], "head": oid(11)}, {"ref": refs[1], "head": oid(12)}]
    plan = [{"check_id": "linux/test", "definition_digest": digest(1), "producer": "producer"}]
    core.batch_claim_freeze(root, identifier, members, {"landing": "local"}, plan, shared_exclusion=ledger)
    claim_event = next(e for e in events if e[0] == "shared_claim")
    assert isinstance(claim_event[1], str) and len(claim_event[1]) == 64
    assert claim_event[2] == "owner/repo"
    assert claim_event[3] == tuple(sorted((*refs, landing)))
    assert events.index(claim_event) < events.index(next(e for e in events if e[0] == "checkpoint"))
    assert events.index(claim_event) < events.index(next(e for e in events if e[0] == "marker"))
    assert events.index(claim_event) < events.index(next(e for e in events if e[0] == "expose"))
    checkpoint = checkpoint_holder[0]
    events.clear()

    def resolution_store(*args):
        events.append(("resolution", args[1].name))

    monkeypatch.setattr(core, "batch_claim_store", resolution_store)
    monkeypatch.setattr(core, "batch_claim_release_all", lambda *a: events.append(("local_release",)))
    core.batch_claim_close(root, checkpoint, 0, "failed", "conflict", oid(900), shared_exclusion=ledger)
    release_event = next(e for e in events if e[0] == "shared_release")
    assert release_event[1:] == claim_event[1:]
    assert events.index(release_event) > events.index(next(e for e in events if e[0] == "resolution"))
    assert events.index(release_event) > events.index(next(e for e in events if e[0] == "local_release"))


def test_publication_claims_feature_ref_before_effect_and_retains_on_uncertain_outcome(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    events: list[tuple[object, ...]] = []
    ledger = FakeSharedExclusion(events)
    directory = tmp_path / "publication"
    directory.mkdir()
    files: dict[Path, bytes] = {}

    class Owner:
        @staticmethod
        def digest(value: object) -> str:
            return hashlib.sha256(c._canonical(value)).hexdigest()

        @staticmethod
        def canonical(value: object) -> bytes:
            return c._canonical(value)

    class Custody:
        def __init__(self) -> None:
            self.directory = directory

        def _read(self, path: Path) -> bytes:
            if path not in files:
                raise FileNotFoundError(path)
            return files[path]

        def _write(self, path: Path, raw: bytes) -> None:
            events.append(("local_step", path.name))
            files[path] = raw

    monkeypatch.setattr(core, "integration_lifecycle_owner", lambda: Owner())
    monkeypatch.setattr(core, "publication_custody", lambda root: Custody())
    monkeypatch.setattr(core, "publication_identity", lambda record: digest(9))
    monkeypatch.setattr(core, "initiative_publication_fence", lambda *a: nullcontext(lambda: None))
    monkeypatch.setattr(core, "tree_proof_policy", lambda *a: None)
    monkeypatch.setattr(core, "branch", lambda root: "feature")
    head = oid(14)
    monkeypatch.setattr(core, "git", lambda *a, **k: SimpleNamespace(stdout=head))
    record = {"cycle_id": "cycle-1", "state": "active", "commits": [{"id": head}],
              "delivery": {"branch": "feature", "github": {"repository": "owner/repo"}}}
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=ledger)
    files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    with publication.claim("create") as before_issue:
        events.append(("effect", "create"))
        if before_issue is not None:
            before_issue()
    claim_event = next(e for e in events if e[0] == "shared_claim")
    assert claim_event[2] == "owner/repo" and claim_event[3] == ("refs/heads/feature",)
    assert events.index(claim_event) < events.index(("local_step", "create"))
    assert events.index(claim_event) < events.index(("effect", "create"))
    assert any(e[0] == "shared_release" and e[1:] == claim_event[1:] for e in events)
    assert events.index(next(e for e in events if e[0] == "shared_release")) > events.index(("effect", "create"))

    events.clear()
    files.clear()
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=ledger)
    files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    with pytest.raises(RuntimeError):
        with publication.claim("create"):
            raise c.Ambiguous("native_publish_uncertain")
    assert any(e[0] == "shared_claim" for e in events)
    assert not any(e[0] == "shared_release" for e in events)
