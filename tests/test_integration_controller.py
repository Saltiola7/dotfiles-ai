"""Hosted orchestration fixtures use injected native facts, never credentials."""
from collections.abc import Callable
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, replace
import hashlib
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from typing import Any, Never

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
        self.receipts: list[str] = []

    def verify(self, config: h.HostedConfig, context: h.HostContext) -> h.VerifiedHost:
        # Every verification is a different run and job, exactly as the native host proves it,
        # so no two ticks of one host share an invocation or a receipt.
        tick = self.verified
        self.verified += 1
        receipt = digest(7000 + tick)
        self.receipts.append(receipt)
        return h.VerifiedHost(r.Invocation(1000 + tick, 1, handle(600 + tick), digest(88)), 5,
                              context.event_name, receipt)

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
        rows.update({f"integration/v2/turns/{v.handle}.json": r.encode(v) for v in self.state.turns})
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
            raise g.PushChecksPending({"id": 77, "status": "in_progress", "run_attempt": 1}, "test")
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

    def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
        return digest(71)

    def record_completion(self, ticket: r.Ticket, delivery: r.Delivery, checks_digest: str) -> str:
        assert checks_digest == digest(71)
        return digest(72)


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


def repair_envelope(adapter: FakeAdapter, child: str = handle(3)) -> bytes:
    old = adapter.state.ticket(handle(1))
    entries = (*old.source.entries, r.SourceEntry(oid(15), "phase", ("refactor",)))
    source = replace(old.source, entries=entries, head=oid(15), authority_digest=digest(70))
    child_ticket = r.Ticket(child, old.obligation_handle, source, old.requester_digest, old.handle,
                            delivery_mode=old.delivery_mode, guarded_refresh=old.guarded_refresh)
    return json.dumps({"schema_version": 2, "policy_digest": policy_digest(), "ticket": asdict(child_ticket),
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
    # One host verifies every attempt, so each dispatch carries its own receipt, as in production.
    host = FakeHost()
    adapter.fail = True
    assert run(adapter, host).status == "repair_pending"
    raw = repair_envelope(adapter)
    adapter.fail = False
    adapter.head = oid(15)
    with pytest.raises(c.Ambiguous):
        run(adapter, host, raw=raw)
    assert adapter.state.obligation(handle(101)).repair_count == 1
    # A resumed producer may observe our already-reserved owner, while the old
    # durable outbox still contains the preceding unreserved index observation.
    observed = repair_envelope(adapter)
    assert run(adapter, host, raw=observed).status == "delivered"
    assert run(adapter, host, raw=raw).status == "delivered"
    assert adapter.state.obligation(handle(101)).repair_count == 1
    assert host.verified == 4 and len(set(host.receipts)) == 4
    assert adapter.state.target.exclusions == ()


def test_repair_ref_claim_is_released_when_a_later_attempt_fails_for_good() -> None:
    class ControlBranch(FakeAdapter):
        """Loses the response to the first repair reservation, then refuses the next supersession."""
        def __init__(self) -> None:
            super().__init__()
            self.refuse = False
            self.lost = False
            self.reserved: tuple[str, ...] = ()

        def append(self, request: r.AppendRequest) -> str:
            action = request.state.action
            if self.refuse and action is not None and action.kind == "supersede":
                raise c.Conflict("control_append_rejected")
            result = super().append(request)
            if not self.lost and action is not None and action.kind == "repair_owner":
                self.lost = True
                raise c.Ambiguous("lost_admission_response")
            return result

        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.reserved = tuple(reservation.refs)
            return super().merge(ticket, reservation)

    adapter = ControlBranch()
    host = FakeHost()
    adapter.fail = True
    assert run(adapter, host).status == "repair_pending"
    raw = repair_envelope(adapter)
    adapter.fail = False
    adapter.head = oid(15)
    with pytest.raises(c.Ambiguous):
        run(adapter, host, raw=raw)
    # The first attempt's outcome is uncertain, so its repair ref stays claimed until reconciled.
    assert [claim.refs for claim in adapter.state.target.exclusions] == [("refs/heads/task",)]
    # The next dispatch carries another receipt. It is still the same owner: it finds that claim
    # already there, and releases it once it fails for good.
    adapter.refuse = True
    with pytest.raises(c.Conflict, match="^control_append_rejected$"):
        run(adapter, host, raw=raw)
    assert adapter.state.target.exclusions == ()
    # So the same repair, dispatched once more, claims that ref again, reserves the pull request's
    # ref pair and delivers.
    adapter.refuse = False
    assert run(adapter, host, raw=repair_envelope(adapter)).status == "delivered"
    assert adapter.merges == 1 and adapter.state.target.exclusions == ()
    assert adapter.reserved == r.turn_exclusion_refs("task", "main")
    assert host.verified == 4 and len(set(host.receipts)) == 4


@pytest.mark.parametrize("transient", [True, False], ids=["transient", "definite"])
def test_repair_ref_claim_after_a_failed_reread_follows_the_outcome(transient: bool) -> None:
    class Reread(FakeAdapter):
        """The control read right after the repair's first claim fails, exactly once."""
        def __init__(self) -> None:
            super().__init__()
            self.fail_next = False
            self.failed = False

        def append(self, request: r.AppendRequest) -> str:
            result = super().append(request)
            if (not self.failed and request.state.action is not None
                    and request.state.action.kind == "claim_exclusion"):
                self.fail_next = True
            return result

        def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
            if self.fail_next:
                self.fail_next = False
                self.failed = True
                raise c.Unavailable("control_read_unavailable") if transient else c.Invalid("record_fields")
            return super().read_control(lookup_handles)

    adapter = Reread()
    host = FakeHost()
    adapter.fail = True
    assert run(adapter, host).status == "repair_pending"
    raw = repair_envelope(adapter)
    adapter.fail = False
    adapter.head = oid(15)
    failure = c.Unavailable if transient else c.Invalid
    reason = "control_read_unavailable" if transient else "record_fields"
    # The failed reread is the dispatch's reported outcome, under the same handler as the claim.
    with pytest.raises(failure, match="^" + reason + "$"):
        run(adapter, host, raw=raw)
    if transient:
        # An uncertain outcome keeps the claim. It is no stranding: the next dispatch is the same
        # owner, reuses it and delivers.
        assert [claim.refs for claim in adapter.state.target.exclusions] == [("refs/heads/task",)]
    else:
        # A control record that no longer validates is a validated refusal: it releases the claim.
        assert adapter.state.target.exclusions == ()
    assert run(adapter, host, raw=repair_envelope(adapter)).status == "delivered"
    assert adapter.merges == 1 and adapter.state.target.exclusions == ()
    assert host.verified == 3 and len(set(host.receipts)) == 3


class ThroughProvider(FakeAdapter):
    """Observes the pull request through the production adapter over canned provider answers.

    Only the answers are the fixture's. Every refusal below is therefore the one the production
    ``GitHub.observe_pr`` raises, with its own class and reason.
    """

    def __init__(self) -> None:
        super().__init__()
        self.lost = False
        self.reserved: tuple[str, ...] = ()
        self.answer: dict[str, object] | Exception | None = None
        self.main = oid(900)
        enrollment = config().enrollment
        assert enrollment is not None
        self.native = g.GitHub(self, enrollment)

    def pull(self, *, head: int | None = None, repository: str = "example/repo", base_ref: str = "main",
             state: str = "open", draft: bool = False, merged: bool = False,
             merged_at: str | None = None) -> dict[str, object]:
        """The provider's answer for the pull request, with the given facts."""
        repo = {"id": self.enrollment.repository_id, "full_name": repository}
        return {"number": 1, "node_id": "PR_node", "state": state, "draft": draft, "merged": merged,
                "merged_at": merged_at, "merge_commit_sha": self.landed if self.merged else self.tested,
                "head": {"sha": self.head if head is None else oid(head), "ref": "task", "repo": dict(repo)},
                "base": {"sha": oid(900), "ref": base_ref, "repo": dict(repo)}}

    def base_moved(self) -> dict[str, object]:
        """The pull request is as it was, but the default branch has moved on since it was opened."""
        self.main = oid(901)
        return self.pull()

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        assert method == "GET" and body is None
        if path == "repos/example/repo":
            return {"id": self.enrollment.repository_id, "full_name": "example/repo", "default_branch": "main"}
        if path == "repos/example/repo/pulls/1":
            answer = self.pull() if self.answer is None else self.answer
            if isinstance(answer, Exception):
                raise answer
            return answer
        if path == "repos/example/repo/git/ref/heads/main":
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": self.main}}
        raise AssertionError(path)

    def archive(self, path: str) -> bytes:
        raise AssertionError(path)  # The transport protocol's other member; an observation never downloads.

    def observe_pr(self, number: int) -> g.PullFacts:
        return self.native.observe_pr(number)

    def append(self, request: r.AppendRequest) -> str:
        result = super().append(request)
        if not self.lost and request.state.action is not None and request.state.action.kind == "repair_owner":
            self.lost = True
            raise c.Ambiguous("lost_admission_response")
        return result

    def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
        self.reserved = tuple(reservation.refs)
        return super().merge(ticket, reservation)


def kept_repair_claim(adapter: ThroughProvider, host: FakeHost) -> bytes:
    """Drive the repair to one uncertain dispatch, which keeps its ref claim. One host verifies all."""
    adapter.fail = True
    assert run(adapter, host).status == "repair_pending"
    raw = repair_envelope(adapter)
    adapter.fail = False
    adapter.head = oid(15)
    with pytest.raises(c.Ambiguous):
        run(adapter, host, raw=raw)
    assert [claim.refs for claim in adapter.state.target.exclusions] == [("refs/heads/task",)]
    return raw


def assert_later_reservation_succeeds(adapter: ThroughProvider, host: FakeHost) -> None:
    """The repair, dispatched once the pull request is admissible again, reserves its ref pair and delivers."""
    adapter.main, adapter.answer = oid(900), None
    assert run(adapter, host, raw=repair_envelope(adapter)).status == "delivered"
    assert adapter.merges == 1 and adapter.state.target.exclusions == ()
    assert adapter.reserved == r.turn_exclusion_refs("task", "main")
    assert host.verified == 4 and len(set(host.receipts)) == 4


@pytest.mark.parametrize("refusal, reason", [
    pytest.param(lambda provider: provider.pull(merged=True, state="closed", merged_at="2026-01-01T00:00:00Z"),
                 "dispatch_source_changed", id="merged"),
    pytest.param(lambda provider: provider.pull(head=16), "dispatch_source_changed", id="head-moved"),
    pytest.param(lambda provider: provider.pull(state="closed"), "native_source_changed", id="closed-without-merge"),
    pytest.param(lambda provider: provider.pull(draft=True), "native_source_changed", id="converted-to-draft"),
    pytest.param(lambda provider: provider.pull(repository="other/fork"), "native_pr_repository_unbound",
                 id="repository-unbound"),
    pytest.param(lambda provider: provider.pull(base_ref="develop"), "native_pr_target_unbound", id="target-unbound"),
    pytest.param(lambda provider: provider.pull(merged=True), "native_merge_unbound", id="merge-unbound"),
    pytest.param(lambda provider: provider.base_moved(), "native_pr_base_moved", id="base-moved"),
])
def test_repair_ref_claim_kept_by_an_uncertain_dispatch_is_released_by_a_later_authoritative_refusal(
        refusal: Callable[[ThroughProvider], dict[str, object]], reason: str) -> None:
    adapter = ThroughProvider()
    # One host verifies every attempt, so each dispatch carries its own receipt, as in production.
    host = FakeHost()
    raw = kept_repair_claim(adapter, host)
    # The provider's own answer refuses the next dispatch of the same repair, under another receipt.
    adapter.answer = refusal(adapter)
    with pytest.raises(c.Unavailable, match="^" + reason + "$"):
        run(adapter, host, raw=raw)
    # Something was learned, so the same owner's retained claim is released.
    assert adapter.state.target.exclusions == ()
    # So a later reservation on that pull request's ref pair is no longer refused.
    assert_later_reservation_succeeds(adapter, host)


@pytest.mark.parametrize("failure, kind, reason", [
    pytest.param(g.ApiFailure(503), c.Unavailable, "native_read_unavailable", id="failed-read"),
    pytest.param({"number": 1, "head": "not-an-object"}, c.Invalid, "native_object_invalid", id="undecodable-answer"),
])
def test_repair_ref_claim_kept_by_an_uncertain_dispatch_survives_a_later_failed_observation(
        failure: dict[str, object] | Exception, kind: type[Exception], reason: str) -> None:
    adapter = ThroughProvider()
    host = FakeHost()
    raw = kept_repair_claim(adapter, host)
    # The next dispatch learns nothing from the observation: a failed read, or an answer that cannot be decoded.
    adapter.answer = failure
    with pytest.raises(kind, match="^" + reason + "$"):
        run(adapter, host, raw=raw)
    # The refusal is the dispatch's reported outcome, and the claim is kept. Nothing is stranded:
    # the next dispatch is the same owner, reuses the claim and delivers.
    assert [claim.refs for claim in adapter.state.target.exclusions] == [("refs/heads/task",)]
    assert_later_reservation_succeeds(adapter, host)


def test_repair_ref_claim_and_release_reread_after_the_control_tip_moves() -> None:
    class Moving(FakeAdapter):
        """Another writer advances the control tip before this dispatch's claim and release appends."""
        moves = {"claim_exclusion": h.EXCLUSION_APPEND_ATTEMPTS - 1,
                 "release_exclusion": h.EXCLUSION_APPEND_ATTEMPTS - 1}

        def append(self, request: r.AppendRequest) -> str:
            action = request.state.action
            if action is not None and self.moves.get(action.kind):
                self.moves[action.kind] -= 1
                self.tip = oid(int(self.tip, 16) + 50)
            if request.expected_head != self.tip:
                raise c.Conflict("control_tip_changed")
            return super().append(request)

    adapter = Moving()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    raw = repair_envelope(adapter)
    adapter.fail = False
    adapter.head = oid(15)
    assert run(adapter, raw=raw).status == "delivered"
    assert adapter.moves == {"claim_exclusion": 0, "release_exclusion": 0}
    assert adapter.state.target.exclusions == () and adapter.merges == 1


def test_failed_repair_ref_release_is_surfaced_with_the_refusal_it_follows() -> None:
    class RefusedRelease(FakeAdapter):
        """The ledger answers every release append with an unavailable result."""
        def append(self, request: r.AppendRequest) -> str:
            if request.state.action is not None and request.state.action.kind == "release_exclusion":
                raise c.Unavailable("control_append_unavailable")
            return super().append(request)

    adapter = RefusedRelease()
    adapter.fail = True
    assert run(adapter).status == "repair_pending"
    adapter.head = oid(15)
    obsolete = json.loads(repair_envelope(adapter))
    obsolete["obligation"]["grant_digest"] = digest(99)
    with pytest.raises(c.Unavailable, match="^control_append_unavailable$") as surfaced:
        run(adapter, raw=json.dumps(obsolete).encode())
    # The release's own failure is what surfaces, chained to the definite refusal that asked for it.
    assert isinstance(surfaced.value.__cause__, c.Conflict)
    assert str(surfaced.value.__cause__) == "repair_root_grant_changed"
    assert [claim.refs for claim in adapter.state.target.exclusions] == [("refs/heads/task",)]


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
    # A duplicate is historical only once a later code repair owns the obligation's current ticket,
    # so this scenario needs two repairs. Production derives a ceiling of 0 or 1
    # (integration_grant_repair_limit), so no admission reaches this ledger state. The ceiling is
    # raised here on purpose, to exercise the historical branch for it.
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
    assert adapter.state.turns and adapter.state.turns[0].state == "hold released"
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
    assert claim.owner == h.derived_exclusion_owner(selected, host, "freeze", digest(50))
    assert claim.repository == "example/repo" and tuple(claim.refs) == refs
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
    with pytest.raises(c.Unavailable, match="host_adapter_configuration_changed"):
        h.claim_exclusion(selected, host, revoked, digest(50), "example/repo", refs)
    disabled = h.HostedConfig()
    with pytest.raises(c.Unavailable, match="coordinator_disabled"):
        h.claim_exclusion(disabled, host, ClusterAdapter(SharedControl(selected), selected),
                          digest(50), "example/repo", refs)


class ProductionLedgerGitHub(g.GitHub):
    """Production GitHub append/read path over a controlled in-memory transport."""

    def __init__(self, selected: h.HostedConfig, state: r.RuntimeSnapshot, tip: str) -> None:
        assert selected.enrollment is not None
        self.responses = _LedgerTransport()
        super().__init__(self.responses, selected.enrollment, plan=selected.check_plan,
                         policy_path=".github/integration.json")
        self.ledger_state = state
        self.tip_value = tip
        self.parents: tuple[str, ...] = (tip,)
        self.writes = 0
        self.records = {
            "integration/v2/target.json": r.encode(state.target),
            **{f"integration/v2/tickets/{row.handle}.json": r.encode(row) for row in state.tickets},
            **{f"integration/v2/obligations/{row.handle}.json": r.encode(row) for row in state.obligations},
            **{f"integration/v2/archive/tickets/{row.ticket.handle}.json": r.encode(row) for row in state.archives},
            **{f"integration/v2/turns/{row.handle}.json": r.encode(row) for row in state.turns},
        }
        self.responses.adapter = self

    def _current_enrollment(self) -> bool:
        return False

    def observe_policy(self) -> g.TargetGuards:
        assert self.enrollment.native_guard_digest is not None
        return g.TargetGuards((g.CheckRequirement("test", 7),), False, self.enrollment.native_guard_digest)

    def _root(self, head: str) -> None:
        assert len(head) == 40

    def ref(self, branch: str) -> str:
        assert branch == self.enrollment.control_branch
        return self.tip_value

    def git_commit(self, oid: str) -> g.GitCommit:
        return g.GitCommit(oid, "f" * 40, self.parents)

    def file_at(self, head: str, path: str) -> bytes | None:
        return self.records.get(path)

    def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
        rows = {path: raw for path, raw in self.records.items()
                if path.startswith("integration/v2/") and not path.startswith("integration/v2/turns/")}
        for ticket_handle in lookup_handles:
            path = "integration/v2/archive/tickets/" + ticket_handle + ".json"
            if path in self.records:
                rows[path] = self.records[path]
        return self.tip_value, rows

    def list_turns(self, head: str) -> tuple[str, ...]:
        return tuple(path for path in self.records if path.startswith("integration/v2/turns/"))


class _LedgerTransport:
    def __init__(self, adapter: ProductionLedgerGitHub | None = None) -> None:
        self.adapter = adapter
        self.calls: list[tuple[str, str, dict[str, object] | None]] = []

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        self.calls.append((method, path, body))
        assert self.adapter is not None and method == "POST" and path == "graphql" and body is not None
        adapter = self.adapter
        adapter.writes += 1
        variables = g._object(body["variables"])
        given = g._object(variables["input"])
        expected = g._oid(given["expectedHeadOid"])
        assert expected == adapter.tip_value
        changes = g._object(given["fileChanges"])
        for raw in g._array(changes.get("additions")):
            entry = g._object(raw)
            path_value = g._text(entry.get("path"))
            content = g._text(entry.get("contents"))
            adapter.records[path_value] = g.base64.b64decode(content, validate=True)
        for raw in g._array(changes.get("deletions")):
            adapter.records.pop(g._text(g._object(raw).get("path")), None)
        adapter.parents = (expected,)
        adapter.tip_value = oid(int(adapter.tip_value, 16) + 1)
        return {"data": {"createCommitOnBranch": {"commit": {"oid": adapter.tip_value},
                                                  "ref": {"target": {"oid": adapter.tip_value}}}}}

    def archive(self, path: str) -> bytes:
        raise AssertionError("ledger transport never reads artifacts")


def test_production_github_adapter_claims_and_releases_authority_bound_exclusion_owner() -> None:
    selected = config()
    assert selected.enrollment is not None
    state = r.RuntimeSnapshot(r.Target("example/repo", "main", oid(999), selected.enrollment.policy_digest), (), ())
    adapter = ProductionLedgerGitHub(selected, state, oid(1000))
    host = host_for(selected)
    refs = ("refs/heads/main", "refs/heads/task")
    subject = digest(50)
    assert h.claim_exclusion(selected, host, adapter, subject, "example/repo", refs,
                             role="freeze").status == "claimed"
    _head, files = adapter.read_control()
    stored = r.load_snapshot(files)
    claim = stored.target.exclusions[0]
    assert claim.owner == h.derived_exclusion_owner(selected, host, "freeze", subject)
    assert claim.repository == "example/repo" and tuple(claim.refs) == refs
    writes, tip = adapter.writes, adapter.tip_value
    other_authority = replace(host, receipt_digest=digest(91))
    with pytest.raises(c.Conflict, match="exclusion_owner_mismatch"):
        h.release_exclusion(selected, other_authority, adapter, subject, "example/repo", refs, role="freeze")
    with pytest.raises(c.Conflict, match="exclusion_owner_mismatch"):
        h.release_exclusion(selected, host, adapter, subject, "example/repo", refs, role="turn")
    assert adapter.writes == writes and adapter.tip_value == tip
    assert stored.target.exclusions == (claim,)
    assert h.release_exclusion(selected, host, adapter, subject, "example/repo", refs,
                               role="freeze").status == "released"
    _head, files = adapter.read_control()
    assert r.load_snapshot(files).target.exclusions == ()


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
    assert h.claim_exclusion(selected, host, winner, winner_owner, "example/repo", refs,
                             role=kind).status == "claimed"
    local_before = list(loser.local_writes)
    tip_before, exclusions_before = remote.tip, remote.state.target.exclusions
    with pytest.raises(c.Conflict, match="exclusion_overlap"):
        h.claim_exclusion(selected, host, loser, loser_owner, "example/repo", refs, role=kind)
    assert loser.local_writes == local_before and remote.tip == tip_before
    assert remote.state.target.exclusions == exclusions_before
    assert len(remote.state.target.exclusions) == 1
    assert remote.state.target.exclusions[0].owner == h.derived_exclusion_owner(
        selected, host, kind, winner_owner)


def test_controller_turn_reservation_unknown_visibility_holds_before_native_effect() -> None:
    for change in ("", "main"):
        class UnknownRefs(FakeAdapter):
            """The head ref is visible when the dispatch is admitted and unknown on the next read."""
            reads = 0

            def observe_pr(self, number: int) -> g.PullFacts:
                self.reads += 1
                return replace(super().observe_pr(number), head_ref="task" if self.reads == 1 else change)
        selected = config()
        adapter = UnknownRefs()
        assert selected.enrollment is not None
        adapter.enrollment = selected.enrollment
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
    assert h.claim_exclusion(selected, host, blocked, digest(62), "example/repo", refs,
                             role="publication").status == "claimed"
    with pytest.raises(c.Conflict, match="exclusion_claim_overlaps"):
        run(blocked, selected=selected)
    assert blocked.refreshes == blocked.merges == 0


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
    order = ["cas:reserve_native", "merge", "cas:delivery", "observe_push_checks",
             "cas:push_checks", "record_completion", "cas:completion", "cas:archive"]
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
    assert sum(1 for w in lost.writes if w.state.action is not None and w.state.action.kind == "archive") == archive_writes + 1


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
    expected_owner, expected_repository, expected_refs = core._batch_shared_identity(checkpoint)
    assert claim_event[1] == expected_owner
    assert claim_event[2] == expected_repository and claim_event[3] == expected_refs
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

    # A definite refusal after the shared claim but before local markers/checkpoint
    # releases the matching owner and exposes nothing.
    events.clear()
    def refused_store(*_args):
        raise RuntimeError("checkpoint refused")
    monkeypatch.setattr(core, "batch_claim_store", refused_store)
    with pytest.raises(RuntimeError, match="checkpoint refused"):
        core.batch_claim_freeze(root, identifier, members, {"landing": "local"}, plan,
                                shared_exclusion=ledger)
    refused_claim = next(e for e in events if e[0] == "shared_claim")
    refused_release = next(e for e in events if e[0] == "shared_release")
    assert refused_claim[1:] == claim_event[1:] == refused_release[1:]
    assert not any(e[0] in {"checkpoint", "marker", "expose"} for e in events)


class PushCheckAdapter(FakeAdapter):
    def __init__(self) -> None:
        super().__init__()
        self.checks_pending = True
        self.checks_failed = False
        self.observe_calls = 0
        self.completion_calls = 0

    def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
        self.observe_calls += 1
        if self.checks_pending:
            raise g.PushChecksPending({"status": "in_progress", "id": 71, "run_attempt": 1}, "push_required")
        if self.checks_failed:
            raise g.FailedChecks(digest(77))
        return digest(71)

    def record_completion(self, ticket: r.Ticket, delivery: r.Delivery, checks_digest: str) -> str:
        self.completion_calls += 1
        assert checks_digest == digest(71)
        return digest(72)


def test_pending_push_checks_persist_delivered_state_and_later_tick_completes_once() -> None:
    adapter = PushCheckAdapter()
    report = run(adapter)
    assert report.status == "delivered" and report.detail == "native_push_checks_pending"
    assert adapter.merges == 1 and adapter.observe_calls == 1 and adapter.completion_calls == 0
    delivered = adapter.state.lookup_ticket(handle(1))
    assert delivered.state is r.State.DELIVERED and delivered.delivery is not None
    assert adapter.state.target.completions == ()
    adapter.checks_pending = False
    report = run(adapter)
    assert report.status == "delivered" and report.detail is None
    assert adapter.merges == 1 and adapter.observe_calls == 2 and adapter.completion_calls == 1
    entry = adapter.state.target.completions[0]
    assert entry.push_checks_digest == digest(71) and entry.receipt_digest == digest(72)
    writes = len(adapter.writes)
    assert run(adapter).status == "delivered"
    assert len(adapter.writes) == writes and adapter.merges == 1


def test_failed_push_checks_record_durable_failure_without_success_retry() -> None:
    adapter = PushCheckAdapter()
    adapter.checks_pending = False
    adapter.checks_failed = True
    report = run(adapter)
    assert report.status == "failed" and report.detail == "native_push_checks_failed"
    assert adapter.merges == 1 and adapter.observe_calls == 1 and adapter.completion_calls == 0
    entry = adapter.state.target.completions[0]
    assert entry.delivery_digest == c.identity(adapter.state.lookup_ticket(handle(1)).delivery)
    assert entry.failure_digest is not None and entry.receipt_digest is None
    adapter.checks_failed = False
    again = run(adapter)
    assert again.status == "failed" and again.detail == "native_push_checks_failed"
    assert adapter.merges == 1 and adapter.observe_calls == 1 and adapter.completion_calls == 0


def test_exclusion_owner_binds_role_subject_enrollment_policy_and_authority() -> None:
    selected = config()
    host = host_for(selected)
    remote = SharedControl(selected)
    adapter = ClusterAdapter(remote, selected)
    refs = ("refs/heads/main", "refs/heads/task")
    subject = digest(50)
    assert h.claim_exclusion(selected, host, adapter, subject, "example/repo", refs, role="freeze").status == "claimed"
    claim = remote.state.target.exclusions[0]
    assert claim.owner != subject
    expected = h.derived_exclusion_owner(selected, host, "freeze", subject)
    assert claim.owner == expected
    other_authority = replace(host, receipt_digest=digest(91))
    before, tip = len(adapter.local_writes), remote.tip
    with pytest.raises(c.Conflict, match="exclusion_owner_mismatch"):
        h.release_exclusion(selected, other_authority, adapter, subject, "example/repo", refs, role="freeze")
    with pytest.raises(c.Conflict, match="exclusion_owner_mismatch"):
        h.release_exclusion(selected, host, adapter, subject, "example/repo", refs, role="turn")
    assert len(adapter.local_writes) == before and remote.tip == tip
    assert remote.state.target.exclusions == (claim,)


def test_publication_claim_pre_effect_refusal_releases_and_uncertain_effect_retains(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    events: list[tuple[object, ...]] = []

    class Port:
        def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("claim", owner, repository, tuple(refs)))

        def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("release", owner, repository, tuple(refs)))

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
            events.append(("step", path.name))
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
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=Port())
    files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    original_check = publication.check_proof
    def broken_check(operation: str) -> None:
        raise RuntimeError("pre-effect proof refusal")
    monkeypatch.setattr(publication, "check_proof", broken_check)
    with pytest.raises(RuntimeError, match="pre-effect proof refusal"):
        with publication.claim("create"):
            events.append(("effect", "create"))
    assert events == [("claim", publication.identity, "owner/repo", ("refs/heads/feature",)),
                      ("release", publication.identity, "owner/repo", ("refs/heads/feature",))]
    assert ("step", "create") not in events and ("effect", "create") not in events
    monkeypatch.setattr(publication, "check_proof", original_check)
    events.clear()
    # The effect is issued, then its outcome turns uncertain: the claim is kept for reconciliation.
    with pytest.raises(c.Ambiguous, match="native_publish_uncertain"):
        with publication.claim("create") as before_issue:
            before_issue()
            raise c.Ambiguous("native_publish_uncertain")
    assert ("step", "create") in events
    assert any(e[0] == "claim" for e in events)
    assert not any(e[0] == "release" for e in events)


@pytest.mark.parametrize("with_proof", [False, True])
def test_publication_hook_rechecks_proof_fence_and_step_in_order_before_issue(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, with_proof: bool) -> None:
    core = load_core()
    events: list[tuple[object, ...]] = []

    class Port:
        def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("claim", owner))

        def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("release", owner))

    class Owner:
        @staticmethod
        def digest(value: object) -> str:
            return hashlib.sha256(c._canonical(value)).hexdigest()

        @staticmethod
        def canonical(value: object) -> bytes:
            return c._canonical(value)

    class Custody:
        def __init__(self) -> None:
            self.directory = tmp_path / "publication"
            self.directory.mkdir()
            self.files: dict[Path, bytes] = {}

        def _read(self, path: Path) -> bytes:
            if path not in self.files:
                raise FileNotFoundError(path)
            return self.files[path]

        def _write(self, path: Path, raw: bytes) -> None:
            events.append(("step", path.name))
            self.files[path] = raw

    @contextmanager
    def fence(root, record, mode):
        events.append(("fence_open",))
        yield lambda: events.append(("fence",))

    monkeypatch.setattr(core, "integration_lifecycle_owner", lambda: Owner())
    monkeypatch.setattr(core, "publication_custody", lambda root: Custody())
    monkeypatch.setattr(core, "publication_identity", lambda record: digest(9))
    monkeypatch.setattr(core, "initiative_publication_fence", fence)
    monkeypatch.setattr(core, "tree_proof_policy", lambda *a: None)
    monkeypatch.setattr(core, "branch", lambda root: "feature")
    monkeypatch.setattr(core, "git", lambda *a, **k: SimpleNamespace(stdout=oid(14)))
    record = {"cycle_id": "cycle-1", "state": "active", "commits": [{"id": oid(14)}],
              "delivery": {"branch": "feature", "github": {"repository": "owner/repo"}}}
    if with_proof:
        record["tree_proof"] = {"id": "receipt-1", "tree_sha": oid(14)}
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=Port())
    custody = publication.custody
    assert isinstance(custody, Custody)
    custody.files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    monkeypatch.setattr(publication, "check_proof", lambda operation: events.append(("proof", operation)))
    with publication.claim("create") as before_issue:
        events.append(("armed", "create"))
        before_issue()
        events.append(("effect", "create"))
    opening = [("fence_open",), ("claim", publication.identity)]
    if with_proof:
        # A tree-proof publication proves, records its step and rechecks the fence inside the hook.
        assert events == [*opening, ("armed", "create"), ("proof", "create"), ("fence",), ("step", "create"),
                          ("fence",), ("effect", "create"), ("release", publication.identity)]
    else:
        # A plain publication proves and records its step before the hook; the fence is rechecked at issue.
        assert events == [*opening, ("proof", "create"), ("fence",), ("step", "create"), ("armed", "create"),
                          ("fence",), ("effect", "create"), ("release", publication.identity)]


def test_publication_port_claim_raising_exposes_no_checkpoint_or_marker(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    events: list[tuple[object, ...]] = []

    class Port:
        def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("claim", owner, repository, tuple(refs)))
            raise c.Unavailable("shared_exclusion_unavailable")

        def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("release", owner, repository, tuple(refs)))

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
            events.append(("step", path.name))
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
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=Port())
    files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    with pytest.raises(c.Unavailable, match="shared_exclusion_unavailable"):
        with publication.claim("create"):
            events.append(("effect", "create"))
    assert events == [("claim", publication.identity, "owner/repo", ("refs/heads/feature",))]
    assert not any(e[0] == "step" for e in events) and ("effect", "create") not in events


def test_local_ci_repair_consults_enrolled_obligation_ceiling(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args: str) -> str:
        import subprocess
        return subprocess.check_output(["git", "-c", "commit.gpgsign=false", *args], cwd=repo,
                                       text=True, stderr=subprocess.DEVNULL).strip()

    git("init", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    (repo / ".github/workflows").mkdir(parents=True)
    (repo / ".github/workflows/test.yml").write_text("name: test\n")
    (repo / "contract.md").write_text("Preserve rollback assertions.\n")
    (repo / "smoke.sh").write_text("cmp before after\n")
    git("add", ".")
    git("commit", "-m", "baseline")
    head = git("rev-parse", "HEAD")
    git("remote", "add", "origin", "https://github.com/example/project.git")
    git("update-ref", "refs/remotes/origin/main", head)
    git("switch", "-c", "feature")
    git("branch", "--set-upstream-to=origin/main")
    data = {
        "pulls/7": {"number": 7, "state": "open", "head": {"sha": head, "ref": "feature",
                      "repo": {"full_name": "example/project"}},
                    "base": {"sha": head, "ref": "main", "repo": {"full_name": "example/project"}}},
        "actions/jobs/11": {"id": 11, "run_id": 10, "run_attempt": 1, "head_sha": head, "name": "smoke",
                            "status": "completed", "conclusion": "failure"},
        "actions/runs/10": {"id": 10, "run_attempt": 1, "pull_requests": [{"number": 7,
                            "head": {"sha": head}, "base": {"sha": head}}],
                            "head_sha": head, "event": "pull_request",
                            "path": ".github/workflows/test.yml", "repository": {"full_name": "example/project"}},
    }

    def request(account: str, method: str, endpoint: str, fields: object, timeout: float) -> object:
        return {"status": "success", "value": data[endpoint.removeprefix("repos/example/project/")]}

    from integration_coordinator import lifecycle as l, runtime as rr
    store = l.Custody(core.common_git_dir(repo).resolve())
    source = rr.SourceSeries("example/project", 7, "b" * 40, "c" * 40,
                             (rr.SourceEntry("c" * 40, "phase", ("domain",)),), "a" * 64)
    ticket = rr.Ticket("1" * 32, "2" * 32, source, "3" * 64)
    obligation = rr.Obligation("2" * 32, "1" * 32, "6" * 64, repair_ceiling=0)
    outbox = {"cycle_id": "local-1", "record_digest": "4" * 64, "source_digest": "5" * 64,
              "obligation_digest": "6" * 64, "ticket_handle": "1" * 32, "requester_digest": "3" * 64,
              "request": {"schema_version": 2, "policy_digest": "7" * 64,
                          "ticket": json.loads(rr.encode(ticket)), "obligation": json.loads(rr.encode(obligation))}}
    outbox_digest = store.write("outbox", outbox)
    store.link("outbox", "local-1", outbox_digest)
    monkeypatch.setattr(core, "root_dir", lambda: repo)
    monkeypatch.setattr(core, "workflow_github", request)
    monkeypatch.setattr(core, "integration_policy_snapshot",
                        lambda root: {"coordinator": {"remote_repository": "example/project"}})
    args = SimpleNamespace(pull_request=7, job_id=11, github_account="fixture",
                           signature="cmp command not found", specification="contract.md",
                           paths=["smoke.sh"], preflight=True, approval=None, expected_repair_digest=None)
    with pytest.raises(RuntimeError, match="ci_repair_repair_ceiling_exhausted"):
        core.command_ci_repair(args)
    assert not (core.cycle_dir(repo) / "qualifications/ci-repairs.json").exists()


def test_enrolled_publication_construction_site_builds_controller_backed_port(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess
    core = load_core()
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "--quiet"], check=True)
    selected = {
        "policy_digest": "a" * 64, "enrollment_digest": "b" * 64,
        "delivery": {"role": "operator", "mode": "ordinary"},
        "coordinator": {"schema_version": 1, "enabled": True, "protocol_version": 2,
                        "strategy": "merge", "remote_repository": "example/repo",
                        "target_ref": "refs/heads/main", "control_ref": "refs/heads/control",
                        "policy_path": ".github/integration.json", "policy_digest": "c" * 64,
                        "guarded_refresh": False}}
    owner = core.integration_lifecycle_owner()
    store = owner.Custody(core.common_git_dir(repo).resolve())
    birth = store.write("birth", {"cycle_id": "cycle-1", "launch_digest": "d" * 64,
        "record_digest": "e" * 64, "policy_digest": selected["policy_digest"],
        "enrollment_digest": selected["enrollment_digest"], "remote_repository": "example/repo",
        "target_ref": "refs/heads/main", "control_ref": "refs/heads/control",
        "guarded_refresh": False, "delivery_mode": "ordinary"})
    store.link("birth", "cycle-1", birth)
    record = {"cycle_id": "cycle-1", "state": "active", "commits": [{"id": "1" * 40}],
              "delivery": {"github": {"repository": "example/repo", "account": "fixture"},
                           "remote": "origin", "base_branch": "main", "branch": "feature"},
              "initiative_approval": {"schema_version": 3, "method": "initiative_auto",
                                      "launch_digest": "d" * 64, "authorization_digest": "f" * 64}}
    monkeypatch.setattr(core, "integration_policy_snapshot", lambda root: selected)
    port = core.integration_publication_port(repo, record, "ordinary")
    assert isinstance(port, h.EnrolledExclusionPort)
    assert (port.role, port.repository, port.refs) == ("publication", "example/repo",
                                                       ("refs/heads/feature",))
    assert port.subject == core.FeaturePublication(repo, record, "ordinary").identity
    assert port.subject == core.publication_subject(repo, record, "ordinary")
    monkeypatch.setattr(core, "integration_policy_snapshot", lambda root: None)
    assert core.integration_publication_port(repo, record, "ordinary") is None


def test_integration_accept_delivery_succeeds_without_tested_merge_object(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess
    from test_integration_gitproof import commit as git_commit, run as git_run
    from test_integration_initiative_github import delivered_for, object_series
    from integration_coordinator import client as integration_client
    from integration_coordinator import lifecycle as l, runtime as rr
    core = load_core()
    repo = tmp_path / "repo"
    repo.mkdir()
    git_run(repo, "init", "--quiet")
    base, head, tree, tested, merge = object_series(repo, "accept")
    target = git_commit(repo, {"a": "one\n", "c": "other\n", "t": "target\n"}, merge, "target")
    object_path = repo / ".git" / "objects" / tested[:2] / tested[2:]
    object_path.unlink()
    with pytest.raises(subprocess.CalledProcessError):
        git_run(repo, "cat-file", "-e", tested + "^{commit}")
    delivered, ticket, obligation = delivered_for(repo, base, head, tree, tested, merge)
    verified = integration_client.VerifiedOutcome("f" * 40, ticket, obligation,
        rr.original_to_landed(ticket), merge, base, target, "2026-11-13T00:00:00Z", "b" * 64)
    store = l.Custody(core.common_git_dir(repo).resolve())
    obligation_digest = store.write("obligation", {
        "handle": obligation.handle, "cycle_id": "cycle-1", "record_digest": "a" * 64,
        "source_digest": c.identity(ticket.source), "source_custody_digest": "b" * 64,
        "original_task_digest": "c" * 64, "scope_digest": "d" * 64, "context": "fixture",
        "risk": "critical", "target_ref": "refs/heads/main", "policy_digest": "e" * 64})
    packet = {"ticket_handle": ticket.handle, "obligation_digest": obligation_digest,
              "request": {"obligation": json.loads(rr.encode(obligation))}}
    parent: dict[str, object] = {"cycle_id": "cycle-1",
        "delivery": {"github": {"account": "fixture", "repository": "example/repo"},
                     "remote": "origin", "base_branch": "main"}}
    assert ticket.delivery is not None
    completed = rr.record_completion(
        rr.record_push_checks(delivered, ticket.handle, c.identity(ticket.delivery), "7" * 64),
        ticket.handle, c.identity(ticket.delivery), "7" * 64, "8" * 64)
    native = SimpleNamespace(read_control=lambda handles: ("f" * 40, {
        "integration/v2/target.json": rr.encode(completed.target)}))

    class Client:
        def configuration(self) -> tuple[None, object]:
            return None, native

        def verify_delivered(self, ticket_handle: str, obligation_handle: str) -> object:
            assert (ticket_handle, obligation_handle) == (ticket.handle, obligation.handle)
            return verified

    monkeypatch.setattr(l, "revision_chain", lambda *a, **k: l.RevisionChain(
        ticket.source, (c.CommitPair(head, head),), (("cycle-1", "a" * 64),),
        obligation.grant_digest, obligation_digest, "d" * 64))
    monkeypatch.setattr(l, "qualify_projection", lambda *a, **k: None)
    monkeypatch.setattr(core, "integration_cycle_custody", lambda root, cycle: (parent, b"", store))
    monkeypatch.setattr(core, "github_environment", lambda account: {})
    monkeypatch.setattr(core, "github_remote_url", lambda root, remote, repository: "https://github.com/example/repo")
    monkeypatch.setattr(core, "require_canonical_github_url", lambda *a: None)
    monkeypatch.setattr(core, "evidence_lock", lambda *a, **k: nullcontext())
    monkeypatch.setattr(core, "local_completion_git_context", lambda: nullcontext())
    monkeypatch.setattr(core, "now", lambda: "2026-11-13T01:00:00Z")
    monkeypatch.setattr(core, "read_cycle_record", lambda *a, **k: parent)
    monkeypatch.setattr(core, "integration_record_digest", lambda record, raw: "a" * 64)
    cycle_path = core.cycle_dir(repo) / "cycles" / "cycle-1.json"
    cycle_path.parent.mkdir(parents=True, exist_ok=True)
    cycle_path.write_text("{}")
    fetched: list[tuple[object, ...]] = []
    monkeypatch.setattr(core, "git", lambda root, *args, **kwargs: fetched.append(args) or SimpleNamespace(
        stdout=str(repo / ".git") + "\n"))
    monkeypatch.setattr(core, "fetch_github_branch",
                        lambda root, remote, url, branch, env=None: fetched.append(("branch", branch)))
    identity, completed, outcome = core.integration_accept_delivery(
        repo, Client(), packet, SimpleNamespace(ticket=ticket, obligation=obligation))
    assert outcome == verified and completed == []
    assert any("refs/pull/1/head" in args for args in fetched)
    assert any(args == ("branch", "main") for args in fetched)
    assert not any(tested in args for args in fetched)
    assert store.read("outcome", identity)["merge"] == merge


def test_publication_effect_raising_after_issue_keeps_shared_claim(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    events: list[tuple[object, ...]] = []

    class Port:
        def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("claim", owner, repository, tuple(refs)))

        def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("release", owner, repository, tuple(refs)))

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
            events.append(("step", path.name))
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
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=Port())
    files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    with pytest.raises(RuntimeError, match="effect failed after issue"):
        with publication.claim("create") as before_issue:
            before_issue()
            raise RuntimeError("effect failed after issue")
    assert events.count(("claim", publication.identity, "owner/repo", ("refs/heads/feature",))) == 1
    assert not any(event[0] == "release" for event in events)


def test_failed_push_check_does_not_block_other_tickets(
        monkeypatch: pytest.MonkeyPatch) -> None:
    class TwoPullChecks(PushCheckAdapter):
        def observe_pr(self, number: int) -> g.PullFacts:
            native = super().observe_pr(number)
            return replace(native, head=oid(24)) if number == 2 else native

        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.merges += 1
            assert ticket.candidate is not None and ticket.projection is not None
            mapping = tuple(c.CommitPair(pair.landed, oid(502 + n)) for n, pair in enumerate(ticket.projection.mapping))
            return r.Delivery(reservation.operation_id, reservation.invocation, c.identity(ticket.candidate),
                c.identity(ticket.projection), ticket.source.pr_number, mapping[-1].landed, mapping, digest(94))

    adapter = TwoPullChecks()
    adapter.checks_pending = False
    adapter.checks_failed = True
    first = run(adapter)
    assert first.status == "failed" and first.handle == handle(1)
    adapter.checks_failed = False
    adapter.checks_pending = False
    failed_entry = next(row for row in adapter.state.target.completions if row.ticket_handle == handle(1))
    assert failed_entry.failure_digest is not None
    report = run(adapter, raw=second_envelope())
    assert (report.status, report.handle, report.detail) == ("delivered", handle(2), None), report
    assert adapter.merges == 2
    assert next(row for row in adapter.state.target.completions
                if row.ticket_handle == handle(1)) == failed_entry


def test_expired_turn_is_closed_and_reconfirmed_for_reservation(
        monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = InterruptedReservation()
    with pytest.raises(c.Ambiguous):
        run(adapter)
    opened = adapter.state.turns[0]
    assert opened.state == "refreshing" and opened.owner == h.turn_principal(config(), handle(1))
    later = opened.expires_at + 1
    monkeypatch.setattr(h.time, "time", lambda: later)
    adapter.pending = False
    report = run(adapter)
    assert report.status == "delivered"
    assert turn_appends(adapter)[1:] == [
        ("turn_close", "expired"), ("turn_confirm", None), ("turn_close", "landed")]
    closes = [write.state.action for write in adapter.writes
              if write.state.action is not None and write.state.action.kind == "turn_close"]
    assert [action.args[0] for action in closes] == [handle(1), handle(1)]
    current = adapter.state.turns[0]
    assert current.generation == 1 and current.started_at == later and current.state == "landed"


def test_refused_reservation_closes_existing_turn_and_does_not_persist_new_turn() -> None:
    refs = ("refs/heads/main", "refs/heads/task")

    def claimed_by_another_owner(adapter: FakeAdapter) -> None:
        # A shared claim over both of this ticket's refs, written through the production claim path.
        assert h.claim_exclusion(config(), host_for(config()), adapter, digest(50), "example/repo", refs,
                                 role="publication").status == "claimed"

    adapter = InterruptedReservation()
    with pytest.raises(c.Ambiguous):
        run(adapter)
    assert [turn.state for turn in adapter.state.turns] == ["refreshing"]
    claimed_by_another_owner(adapter)
    adapter.pending = False
    with pytest.raises(c.Conflict, match="^exclusion_claim_overlaps$"):
        run(adapter)
    # The open turn is this coordinator's own: only the refused reservation can be what closes it.
    assert turn_appends(adapter) == [("turn_confirm", None), ("turn_close", "reservation_refused")]

    fresh = FakeAdapter()
    fresh.pending = True
    assert run(fresh).status == "waiting"
    claimed_by_another_owner(fresh)
    fresh.pending = False
    written = len(fresh.writes)
    with pytest.raises(c.Conflict, match="^exclusion_claim_overlaps$"):
        run(fresh)
    # Without an open turn the refusal writes nothing at all for the turn.
    assert fresh.state.turns == () and len(fresh.writes) == written


def test_pending_ci_announces_and_renews_turn_once() -> None:
    adapter = InterruptedReservation()
    with pytest.raises(c.Ambiguous):
        run(adapter)
    opened = adapter.state.turns[0]
    adapter.pending = True
    assert run(adapter).status == "waiting"
    turns = adapter.state.turns
    assert turns and turns[0].state == "CI running" and turns[0].run_id is not None
    assert turns[0].renewals == 1 and turns[0].started_at == opened.started_at
    after_first = turns[0]
    assert run(adapter).status == "waiting"
    assert adapter.state.turns[0].renewals == 1 and adapter.state.turns[0].expires_at == after_first.expires_at


def test_terminal_delivery_closes_tracked_turn():
    adapter = FakeAdapter()
    report = run(adapter)
    assert report.status == "delivered"
    kinds = [write.state.action.kind for write in adapter.writes if write.state.action is not None]
    assert "turn_confirm" in kinds and "turn_close" in kinds
    assert adapter.state.turns[0].state == "landed"
    delivery = adapter.state.lookup_ticket(handle(1)).delivery
    assert delivery is not None
    assert adapter.state.turns[0].merge_oid == delivery.merge_oid


def test_enabled_nonmerge_publication_enrollment_is_refused_not_exempt(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    repo = tmp_path / "repo"
    repo.mkdir()
    selected = {
        "policy_digest": "a" * 64, "enrollment_digest": "b" * 64,
        "delivery": {"role": "operator", "mode": "ordinary"},
        "coordinator": {"schema_version": 1, "enabled": True, "protocol_version": 2,
                        "strategy": "rebase", "remote_repository": "example/repo",
                        "target_ref": "refs/heads/main", "control_ref": "refs/heads/control",
                        "policy_path": ".github/integration.json", "policy_digest": "c" * 64,
                        "guarded_refresh": False}}
    record = {"cycle_id": "cycle-1", "state": "active", "commits": [{"id": "1" * 40}],
              "delivery": {"github": {"repository": "example/repo", "account": "fixture"},
                           "remote": "origin", "base_branch": "main", "branch": "feature"}}
    monkeypatch.setattr(core, "integration_policy_snapshot", lambda root: selected)
    with pytest.raises(RuntimeError, match="integration_publication_strategy_not_merge"):
        core.integration_publication_port(repo, record, "ordinary")


def test_missing_push_check_adapter_methods_raise_rather_than_report_delivered():
    class Missing(FakeAdapter):
        observe_push_checks = None
        record_completion = None

    adapter = Missing()
    with pytest.raises(c.Unavailable, match="native_push_checks_adapter_missing"):
        run(adapter)
    assert adapter.merges == 1
    assert adapter.state.target.completions == ()


def test_unobserved_push_check_digest_raises_without_read_control(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_integration_initiative_github import delivered_for, object_series
    from test_integration_gitproof import commit as git_commit, run as git_run
    from integration_coordinator import client as integration_client
    from integration_coordinator import lifecycle as l, runtime as rr
    core = load_core()
    repo = tmp_path / "repo"
    repo.mkdir()
    git_run(repo, "init", "--quiet")
    base, head, tree, tested, merge = object_series(repo, "accept")
    git_commit(repo, {"a": "one\n", "c": "other\n", "t": "target\n"}, merge, "target")
    _state, ticket, obligation = delivered_for(repo, base, head, tree, tested, merge)
    verified = integration_client.VerifiedOutcome("f" * 40, ticket, obligation,
        rr.original_to_landed(ticket), merge, base, base, "2026-11-13T00:00:00Z", "b" * 64)
    store = l.Custody(core.common_git_dir(repo).resolve())
    obligation_digest = store.write("obligation", {
        "handle": obligation.handle, "cycle_id": "cycle-1", "record_digest": "a" * 64,
        "source_digest": c.identity(ticket.source), "source_custody_digest": "b" * 64,
        "original_task_digest": "c" * 64, "scope_digest": "d" * 64, "context": "fixture",
        "risk": "critical", "target_ref": "refs/heads/main", "policy_digest": "e" * 64})
    packet = {"ticket_handle": ticket.handle, "obligation_digest": obligation_digest,
              "request": {"obligation": json.loads(rr.encode(obligation))}}

    class Client:
        def configuration(self) -> tuple[None, object]:
            return None, SimpleNamespace()

        def verify_delivered(self, ticket_handle: str, obligation_handle: str) -> object:
            return verified

    with pytest.raises(RuntimeError, match="integration_push_checks_not_observed"):
        core.integration_accept_delivery(repo, Client(), packet,
                                         SimpleNamespace(ticket=ticket, obligation=obligation))


def test_publication_post_success_release_uncertain_is_not_silently_swallowed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    events: list[tuple[object, ...]] = []

    class Port:
        def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("claim", owner, repository, tuple(refs)))

        def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
            events.append(("release", owner, repository, tuple(refs)))
            raise c.Ambiguous("shared_release_uncertain")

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
            events.append(("step", path.name))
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
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=Port())
    files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    with pytest.raises(c.Ambiguous, match="shared_release_uncertain"):
        with publication.claim("create") as before_issue:
            before_issue()
            events.append(("effect", "create"))
    assert any(event[0] == "claim" for event in events)
    assert any(event[0] == "release" for event in events)
    assert ("effect", "create") in events


def test_push_check_observer_defect_surfaces_instead_of_pending_or_failure():
    class Defect(FakeAdapter):
        def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
            raise RuntimeError("observer defect")

    adapter = Defect()
    with pytest.raises(RuntimeError, match="observer defect"):
        run(adapter)
    assert adapter.merges == 1 and adapter.state.target.completions == ()


def test_enrolled_exclusion_port_call_uses_authority_and_guard_closures() -> None:
    base = replace(config(), initiative_local=True)
    assert base.enrollment is not None
    selected = replace(base, enrollment=replace(base.enrollment, policy_digest=h.policy_identity(base)))
    assert selected.enrollment is not None
    state = r.RuntimeSnapshot(r.Target("example/repo", "main", oid(999), selected.enrollment.policy_digest), (), ())
    adapter = ProductionLedgerGitHub(selected, state, oid(10000))
    guard_calls: list[tuple[str, tuple[object, ...]]] = []

    @contextmanager
    def guard(operation: str, ticket: object, obligation: object, reservation: object):
        context = r._ACTIVE_PERSIST.get()
        assert context is not None
        action = context[2].state.action
        assert action is not None and action.kind in {"claim_exclusion", "release_exclusion"}
        guard_calls.append((action.kind, action.args))
        yield

    adapter.initiative_guard = guard
    authority_calls: list[tuple[object, object]] = []
    host = host_for(selected)

    class Client:
        def configuration(self) -> tuple[h.HostedConfig, h.Adapter]:
            return selected, adapter

    def authority(client: h.ExclusionClient, config: h.HostedConfig) -> h.VerifiedHost:
        authority_calls.append((client, config))
        return host

    subject = digest(50)
    refs = ("refs/heads/feature",)
    port = h.EnrolledExclusionPort(lambda: nullcontext(Client()), authority, role="publication",
                                   subject=subject, repository="example/repo", refs=refs)
    port.claim(owner=subject, repository="example/repo", refs=refs)
    assert [kind for kind, _ in guard_calls] == ["claim_exclusion"]
    assert len(authority_calls) == 1
    stored = adapter.read_control()[1]
    claim = r.load_snapshot(stored).target.exclusions[0]
    assert claim.owner == h.derived_exclusion_owner(selected, host, "publication", subject)
    port.release(owner=subject, repository="example/repo", refs=refs)
    assert [kind for kind, _ in guard_calls] == ["claim_exclusion", "release_exclusion"]
    assert len(authority_calls) == 2
    with pytest.raises(c.Conflict, match="exclusion_owner_mismatch"):
        port.claim(owner=digest(51), repository="example/repo", refs=refs)
    assert len(authority_calls) == 2 and len(guard_calls) == 2


def test_finish_push_constructs_publication_with_enrolled_shared_exclusion_port(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    root = tmp_path / "repo"
    root.mkdir()
    sentinel_port = object()
    captured: list[tuple[tuple[object, ...], dict[str, object]]] = []

    class Stop(Exception):
        pass

    def capture(*args: object, **kwargs: object):
        captured.append((args, kwargs))
        raise Stop

    record = {
        "cycle_id": "cycle-1", "state": "active", "delivery_intent": "draft_pr",
        "delivery": {"github": {"repository": "example/repo", "account": "fixture"},
                     "remote": "origin", "base_branch": "main", "branch": "feature"},
        "git": {"head": oid(900), "remote": "origin", "pre_cycle_ahead_commits": 0},
        "commits": [{"id": oid(14)}],
    }
    monkeypatch.setattr(core, "refuse_local_delivery", lambda rec: None)
    monkeypatch.setattr(core, "resolved_active_path", lambda repo: tmp_path / "active")
    monkeypatch.setattr(core, "require_pushable", lambda rec: None)
    monkeypatch.setattr(core, "require_completion_source", lambda *a, **k: None)
    monkeypatch.setattr(core, "validate_follow_up", lambda *a: None)
    monkeypatch.setattr(core, "upstream", lambda repo: "origin/main")
    monkeypatch.setattr(core, "remote_destination", lambda repo, name: "origin")
    monkeypatch.setattr(core, "github_environment", lambda account: {})
    monkeypatch.setattr(core, "integration_publication_mode", lambda repo, rec: "ordinary")
    monkeypatch.setattr(core, "integration_publication_port",
                        lambda repo, rec, mode: sentinel_port)
    monkeypatch.setattr(core, "FeaturePublication", capture)
    with pytest.raises(Stop):
        core.finish_push(root, tmp_path / "cycle.json", record)
    assert captured
    args, kwargs = captured[0]
    assert args[2] == "ordinary" and kwargs["shared_exclusion"] is sentinel_port
    assert kwargs["observe_only"] is False


def test_enrolled_repository_without_a_birth_link_publishes_without_a_claim(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The exemption follows the cycle's own birth link, not whether its repository is enrolled."""
    core = load_core()
    real = core.FeaturePublication
    root = tmp_path / "repo"
    root.mkdir()
    captured: list[tuple[tuple[object, ...], dict[str, object]]] = []

    class Stop(Exception):
        pass

    def capture(*args: object, **kwargs: object):
        captured.append((args, kwargs))
        raise Stop

    record = {
        "cycle_id": "cycle-1", "state": "active", "delivery_intent": "draft_pr",
        "delivery": {"github": {"repository": "example/repo", "account": "fixture"},
                     "remote": "origin", "base_branch": "main", "branch": "feature"},
        "git": {"head": oid(900), "remote": "origin", "pre_cycle_ahead_commits": 0},
        "commits": [{"id": oid(14)}],
    }
    coordinator = {"schema_version": 1, "enabled": True, "protocol_version": 2, "strategy": "merge",
                   "remote_repository": "example/repo", "target_ref": "refs/heads/main",
                   "control_ref": "refs/heads/control", "policy_path": ".github/integration.json",
                   "policy_digest": "c" * 64}
    enrolled = {"policy_digest": "a" * 64, "enrollment_digest": "b" * 64,
                "delivery": {"role": "operator", "mode": "ordinary"}, "coordinator": coordinator}

    class Custody:
        directory = tmp_path / "custody"
        birth: dict[str, object] | None = None

        def __init__(self, common: Path) -> None:
            pass

        def linked(self, kind: str, key: str) -> dict[str, object]:
            if self.birth is None:
                raise FileNotFoundError(key)  # this cycle has no birth link
            return self.birth

    custody_class = Custody

    class Owner:
        Custody = custody_class

        @staticmethod
        def digest(value: object) -> str:
            return hashlib.sha256(c._canonical(value)).hexdigest()

        @staticmethod
        def canonical(value: object) -> bytes:
            return c._canonical(value)

    monkeypatch.setattr(core, "integration_lifecycle_owner", lambda: Owner())
    monkeypatch.setattr(core, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(core, "integration_policy_snapshot", lambda root: enrolled)
    for name, stub in (("refuse_local_delivery", lambda rec: None),
                       ("resolved_active_path", lambda repo: tmp_path / "active"),
                       ("require_pushable", lambda rec: None),
                       ("require_completion_source", lambda *a, **k: None),
                       ("validate_follow_up", lambda *a: None), ("upstream", lambda repo: "origin/main"),
                       ("remote_destination", lambda repo, name: "origin"),
                       ("github_environment", lambda account: {})):
        monkeypatch.setattr(core, name, stub)
    monkeypatch.setattr(core, "FeaturePublication", capture)

    # An enrolled repository, and a cycle that has no birth link of its own: no enrolled mode, so
    # final-push constructs the publication without a shared-exclusion port.
    assert core.integration_publication_mode(root, record) is None
    assert core.integration_publication_port(root, record, None, enrolled) is None
    with pytest.raises(Stop):
        core.finish_push(root, tmp_path / "cycle.json", record)
    args, kwargs = captured[0]
    assert args[2] is None and kwargs["shared_exclusion"] is None

    # The same repository once the cycle has its birth link under this enrollment: it claims.
    Custody.birth = {"cycle_id": "cycle-1", "launch_digest": None, "policy_digest": "a" * 64,
                     "enrollment_digest": "b" * 64, "remote_repository": "example/repo",
                     "target_ref": "refs/heads/main", "delivery_mode": "draft_pr"}
    monkeypatch.setattr(core, "FeaturePublication", real)
    monkeypatch.setattr(core, "publication_custody", lambda root: SimpleNamespace(directory=tmp_path / "p"))
    monkeypatch.setattr(core, "publication_identity", lambda record: digest(9))
    mode = core.integration_publication_mode(root, record)
    assert mode == "draft_pr"
    port = core.integration_publication_port(root, record, mode, enrolled)
    assert isinstance(port, h.EnrolledExclusionPort)
    assert port.repository == "example/repo" and port.refs == ("refs/heads/feature",)


def test_gateway_reconcile_route_retains_failed_push_check_record() -> None:
    core = load_core()
    adapter = ManyPulls()
    adapter.outcomes[1] = "failed"
    assert run(adapter, raw=pull_envelope(1)).status == "failed"
    # The coordinator's own completion step wrote, and the ledger kept, the durable failure row.
    failure, = adapter.state.target.completions
    assert failure.ticket_handle == handle(1) and failure.receipt_digest is None
    assert failure.failure_digest is not None and failure.failure_digest == digest(77)
    native = SimpleNamespace(read_control=lambda handles: adapter.read_control(handles))

    class Client:
        def configuration(self) -> tuple[None, object]:
            return None, native

    found = core.integration_completion_failure(Client(), handle(1))
    assert found == failure


def test_next_admission_refuses_before_any_persist_once_the_target_record_is_full() -> None:
    adapter, free = filled_ledger()
    adapter.ci_waiting.add(2)
    # One ticket holds the active slot while it waits for CI, so later admissions only queue.
    assert run(adapter, raw=pull_envelope(2)).detail == "native_checks_not_qualified"
    claims = adapter.state.target.exclusions
    number = 3
    while True:
        written, queue, merges = len(adapter.writes), adapter.state.target.queue, adapter.merges
        try:
            report = run(adapter, raw=pull_envelope(number))
        except c.Invalid as error:
            assert str(error) == "record_size_limit"
            break
        assert (report.status, report.detail) == ("waiting", "native_checks_not_qualified"), report
        number += 1
    # A few queued handles still fit beside the claims; then the record's own size refuses one.
    assert 3 <= number <= 3 + free // 30
    # The refusal comes from the admission transition itself: nothing was appended, and the
    # refused ticket was not queued, merged or claimed.
    assert len(adapter.writes) == written and adapter.state.target.queue == queue
    assert adapter.merges == merges == 1 and adapter.state.target.exclusions == claims
    assert all(ticket.handle != handle(number) for ticket in adapter.state.tickets)
    assert adapter.state.target.active == handle(2)


@pytest.mark.parametrize("failed", [False, True])
def test_completion_capacity_holds_ticket_and_reports_reason_without_side_effect(failed: bool) -> None:
    adapter, _free = filled_ledger()
    claims = adapter.state.target.exclusions
    adapter.outcomes[1] = "failed" if failed else "passed"
    report = scheduled(adapter)
    assert (report.status, report.handle, report.detail) == ("waiting", handle(1), "completion_capacity"), report
    # Held: no row, no archive and no second merge, and the record is left exactly as it was.
    assert adapter.state.target.completions == () and adapter.state.target.exclusions == claims
    assert [ticket.handle for ticket in adapter.state.tickets] == [handle(1)]
    assert adapter.state.lookup_ticket(handle(1)).state is r.State.DELIVERED and adapter.merges == 1
    again = scheduled(adapter)
    assert (again.status, again.handle, again.detail) == ("waiting", handle(1), "completion_capacity"), again
    assert adapter.state.target.completions == () and adapter.merges == 1


def test_completion_capacity_hold_continues_every_other_ticket() -> None:
    adapter, _free = filled_ledger()
    adapter.outcomes[1] = "passed"
    adapter.ci_waiting.add(2)
    # Another ticket is still admitted, claims the active slot and waits for CI.
    assert run(adapter, raw=pull_envelope(2)).detail == "native_checks_not_qualified"
    adapter.outcomes[2] = "passed"
    adapter.ci_waiting.clear()
    merged = scheduled(adapter)
    # The second ticket merges; only its own completion is held, and this scan reports that hold.
    assert (merged.status, merged.handle, merged.detail) == ("waiting", handle(2), "completion_capacity"), merged
    # A third ticket is still admitted and merged while the record stays nearly full.
    third = run(adapter, raw=pull_envelope(3))
    assert (third.status, third.handle, third.detail) == ("delivered", handle(3), "native_push_checks_pending"), third
    idle = scheduled(adapter)
    assert (idle.status, idle.handle, idle.detail) == ("waiting", handle(1), "completion_capacity"), idle
    assert sorted(ticket.handle for ticket in adapter.state.tickets) == [handle(1), handle(2), handle(3)]
    assert adapter.state.target.completions == () and adapter.merges == 3


class SecondPull(PushCheckAdapter):
    """Two independent pull requests, so one delivered ticket cannot stand in for another's progression."""

    def observe_pr(self, number: int) -> g.PullFacts:
        native = super().observe_pr(number)
        return replace(native, head=oid(24)) if number == 2 else native

    def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
        self.merges += 1
        assert ticket.candidate is not None and ticket.projection is not None
        mapping = tuple(c.CommitPair(pair.landed, oid(502 + n)) for n, pair in enumerate(ticket.projection.mapping))
        return r.Delivery(reservation.operation_id, reservation.invocation, c.identity(ticket.candidate),
            c.identity(ticket.projection), ticket.source.pr_number, mapping[-1].landed, mapping, digest(94))


def second_envelope() -> bytes:
    """A dispatch for a second pull request, admitted by the production dispatch path."""
    source = r.SourceSeries("example/repo", 2, oid(900), oid(24), (
        r.SourceEntry(oid(21), "phase", ("domain",)),
        r.SourceEntry(oid(24), "phase", ("test_driven_implementation",))), digest(2))
    ticket = r.Ticket(handle(2), handle(102), source, requested().requester_digest, guarded_refresh=True)
    return json.dumps({"schema_version": 2, "policy_digest": policy_digest(), "ticket": asdict(ticket),
                       "obligation": asdict(r.Obligation(handle(102), handle(2), digest(6)))}).encode()


def scheduled(adapter: FakeAdapter) -> h.Report:
    """One hosted tick with no incoming dispatch."""
    return h.run(config(), lambda: replace(context(), event_name="schedule"), FakeHost, lambda: adapter)


class InterruptedLedger(SecondPull):
    """Loses the response to chosen appends so that they never land; turns are read only on request."""

    def __init__(self, stopped: dict[str, str]) -> None:
        super().__init__()
        self.stopped = stopped
        self.unreadable: set[str] = set()

    def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
        return digest(71)

    def record_completion(self, ticket: r.Ticket, delivery: r.Delivery, checks_digest: str) -> str:
        assert checks_digest == digest(71)
        return digest(72)

    def append(self, request: r.AppendRequest) -> str:
        action = request.state.action
        subject = action.args[0] if action is not None and action.args else None
        if isinstance(subject, str) and action is not None and action.kind == self.stopped.get(subject):
            del self.stopped[subject]
            raise c.Ambiguous("lost_" + action.kind + "_response")
        return super().append(request)

    def read_control(self, lookup_handles: tuple[str, ...] = ()) -> tuple[str, dict[str, bytes]]:
        tip, rows = super().read_control(lookup_handles)
        return tip, {path: raw for path, raw in rows.items()
                     if not path.startswith("integration/v2/turns/")}

    def list_turns(self, head: str) -> tuple[str, ...]:
        return tuple("integration/v2/turns/" + row.handle + ".json" for row in self.state.turns)

    def file_at(self, head: str, path: str) -> bytes | None:
        if path.startswith("integration/v2/turns/"):
            selected = path.rsplit("/", 1)[-1][:-5]
            if selected in self.unreadable:
                raise c.Unavailable("turn_read_unavailable")
            row = next((entry for entry in self.state.turns if entry.handle == selected), None)
            return None if row is None else r.encode(row)
        return None


def test_unavailable_turn_read_holds_its_ticket_without_dropping_or_blocking_completion() -> None:
    adapter = InterruptedLedger({handle(1): "completion", handle(2): "reserve_native"})
    with pytest.raises(c.Ambiguous, match="^lost_completion_response$"):
        run(adapter)
    waiting = adapter.state.ticket(handle(1))
    row, = adapter.state.target.completions
    assert waiting.state is r.State.DELIVERED and row.ticket_handle == handle(1)
    assert row.push_checks_digest == digest(71) and row.receipt_digest is None and row.failure_digest is None

    # The second pull request is admitted in the same tick that finishes the first one's completion.
    completed = run(adapter, raw=second_envelope())
    assert (completed.status, completed.handle, completed.detail) == ("delivered", handle(1), None)
    entry, = adapter.state.target.completions
    assert entry.receipt_digest == digest(72) and adapter.merges == 1
    with pytest.raises(c.Ambiguous, match="^lost_reserve_native_response$"):
        scheduled(adapter)
    turn = adapter.state.turns[-1]
    assert turn.handle == handle(2) and turn.state == "refreshing"
    confirms = [write.state.action.args[0] for write in adapter.writes
                if write.state.action is not None and write.state.action.kind == "turn_confirm"]
    assert confirms == [handle(1), handle(2)]
    adapter.unreadable.add(handle(2))

    # A turn that cannot be read holds its own ticket with that reason, and no other turn is confirmed.
    held = scheduled(adapter)
    assert (held.status, held.handle, held.detail) == ("waiting", handle(2), "tracked_turn_unavailable"), held
    assert adapter.state.turns[-1] == turn and [write.state.action.args[0] for write in adapter.writes
        if write.state.action is not None and write.state.action.kind == "turn_confirm"] == confirms
    assert adapter.state.ticket(handle(2)).state is r.State.QUALIFYING and adapter.merges == 1


def test_operator_tick_completes_only_its_subject_while_another_ticket_has_failed() -> None:
    class SecondFails(InterruptedLedger):
        def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
            if ticket.source.pr_number == 2:
                raise g.FailedChecks(digest(77))
            return super().observe_push_checks(ticket, delivery)

    adapter = SecondFails({handle(1): "completion"})
    # The second pull request's delivery fails its main push check and is archived with that row.
    assert run(adapter, raw=second_envelope()).status == "failed"
    failure, = adapter.state.target.completions
    assert failure.ticket_handle == handle(2) and failure.failure_digest is not None
    # The first is delivered, and the response to its completion append is lost.
    with pytest.raises(c.Ambiguous):
        run(adapter)
    authority = h.OperatorAuthority(r.OperatorInvocation(5, handle(800), digest(81), digest(82)),
                                    digest(83), handle(1), adapter.state.target.generation)
    report = h.advance(config(), authority, FakeHost(), adapter)
    # The operator's own subject is completed and reported; the other ticket's failure is not.
    assert (report.status, report.handle, report.detail) == ("delivered", handle(1), None), report
    rows = {row.ticket_handle: row for row in adapter.state.target.completions}
    assert rows[handle(2)] == failure and rows[handle(1)].receipt_digest == digest(72)
    assert rows[handle(1)].failure_digest is None and adapter.merges == 2


def test_pending_push_checks_skip_the_ticket_and_never_end_the_scan() -> None:
    adapter = SecondPull()
    first = run(adapter)
    assert (first.status, first.handle, first.detail) == ("delivered", handle(1), "native_push_checks_pending")
    second = run(adapter, raw=second_envelope())
    assert (second.status, second.handle, second.detail) == (
        "delivered", handle(2), "native_push_checks_pending"), second
    assert adapter.merges == 2
    waiting = adapter.state.ticket(handle(1))
    assert waiting.state is r.State.DELIVERED and adapter.state.target.completions == ()
    # Only once nothing else can progress is the pending ticket itself the report.
    third = scheduled(adapter)
    assert (third.status, third.handle, third.detail) == (
        "delivered", handle(1), "native_push_checks_pending"), third
    assert adapter.merges == 2 and adapter.state.target.completions == ()


def test_unobservable_push_checks_hold_with_their_reason_and_never_read_as_pending() -> None:
    class Unenrolled(SecondPull):
        def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
            raise c.Unavailable("native_push_checks_unenrolled")

    adapter = Unenrolled()
    first = run(adapter)
    assert (first.status, first.handle, first.detail) == ("waiting", handle(1), "native_push_checks_unenrolled"), first
    assert adapter.state.target.completions == () and adapter.state.archives == ()
    assert adapter.state.ticket(handle(1)).state is r.State.DELIVERED
    second = run(adapter, raw=second_envelope())
    assert (second.status, second.handle, second.detail) == ("waiting", handle(2), "native_push_checks_unenrolled"), second
    assert adapter.merges == 2 and adapter.state.target.completions == ()
    third = scheduled(adapter)
    assert (third.status, third.handle, third.detail) == ("waiting", handle(1), "native_push_checks_unenrolled"), third
    assert adapter.merges == 2


def pull_head(number: int) -> str:
    return oid(10 * number + 4)


def pull_envelope(number: int, selected: h.HostedConfig | None = None) -> bytes:
    """A dispatch for one pull request of a series, each with its own head."""
    head = pull_head(number)
    enrollment = config().enrollment if selected is None else selected.enrollment
    assert enrollment is not None
    source = r.SourceSeries(enrollment.repository, number, oid(900), head, (
        r.SourceEntry(oid(10 * number + 1), "phase", ("domain",)),
        r.SourceEntry(head, "phase", ("test_driven_implementation",))), digest(number))
    ticket = r.Ticket(handle(number), handle(100 + number), source,
                      r.requester_digest(enrollment.repository, 5), guarded_refresh=True)
    return json.dumps({"schema_version": 2, "policy_digest": enrollment.policy_digest, "ticket": asdict(ticket),
                       "obligation": asdict(r.Obligation(handle(100 + number), handle(number), digest(6)))}).encode()


class ManyPulls(PushCheckAdapter):
    """One pull request per ticket number, with the facts the provider would report for it.

    A chosen few wait for CI, and each pull request's main push check ends as ``outcomes``
    says: pending unless listed.
    """

    def __init__(self, selected: h.HostedConfig | None = None) -> None:
        super().__init__()
        self.observed: list[str] = []
        self.ci_waiting: set[int] = set()
        self.outcomes: dict[int, str] = {}
        if selected is not None:
            assert selected.enrollment is not None
            # The ledger opens under this enrollment: its repository, branch, root and policy.
            self.enrollment = selected.enrollment
            self.state = replace(self.state, target=r.Target(
                selected.enrollment.repository, selected.enrollment.default_branch,
                selected.enrollment.root_oid, selected.enrollment.policy_digest))

    def observe_pr(self, number: int) -> g.PullFacts:
        return g.PullFacts(number, f"PR_node_{number}", pull_head(number), oid(900), "task", "main",
                           self.tested, False, None)

    def qualify(self, candidate: r.Candidate, pr_number: int) -> c.Qualification:
        if pr_number in self.ci_waiting:
            self.qualified_oids.append(candidate.tested_oid)
            raise g.PushChecksPending({"id": 77, "status": "in_progress", "run_attempt": 1}, "test")
        return super().qualify(candidate, pr_number)

    def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
        self.merges += 1
        assert ticket.candidate is not None and ticket.projection is not None
        mapping = tuple(c.CommitPair(pair.landed, oid(502 + n)) for n, pair in enumerate(ticket.projection.mapping))
        return r.Delivery(reservation.operation_id, reservation.invocation, c.identity(ticket.candidate),
            c.identity(ticket.projection), ticket.source.pr_number, mapping[-1].landed, mapping, digest(94))

    def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
        self.observed.append(ticket.handle)
        outcome = self.outcomes.get(ticket.source.pr_number, "pending")
        if outcome == "failed":
            raise g.FailedChecks(digest(77))
        if outcome == "passed":
            return digest(71)
        raise g.PushChecksPending({"id": 71, "status": "in_progress", "run_attempt": 1}, "push_required")


def free_target_bytes(adapter: FakeAdapter) -> int:
    return c.TARGET_LIMIT - len(c._canonical(c._data(adapter.state.target)))


def fill_target_record(adapter: FakeAdapter, *, leave: int = 60) -> int:
    """Fill the target record with other owners' shared exclusion claims until fewer than ``leave``
    bytes plus one more short claim remain free.

    Each claim is made through the production claim path and the ledger's own append, so nothing
    is placed in the record by the test. Wide claims fill quickly, narrow ones stop precisely.
    """
    authority = host_for(config())
    number = 0
    for width in (250, 12):
        while True:
            name = f"claim-{number}-" + "x" * max(0, width - len(f"claim-{number}-"))
            if free_target_bytes(adapter) - (136 + len("refs/heads/" + name)) < leave:
                break
            claimed = h.claim_exclusion(config(), authority, adapter, digest(1000 + number), "example/repo",
                                        ("refs/heads/" + name,), role="publication")
            assert claimed.status == "claimed"
            number += 1
    return free_target_bytes(adapter)


def filled_ledger() -> tuple[ManyPulls, int]:
    """A ledger whose target record has no room left for a completion row.

    Production code wrote all of it: one delivery whose push checks are pending, then shared
    exclusion claims of other owners until the record is nearly full.
    """
    adapter = ManyPulls()
    assert run(adapter, raw=pull_envelope(1)).detail == "native_push_checks_pending"
    free = fill_target_record(adapter)
    # One queued handle still fits; a push-check row, 289 bytes, never does.
    assert 35 <= free < 289
    return adapter, free


def archived_deliveries(count: int, selected: h.HostedConfig | None = None) -> ManyPulls:
    """A ledger with ``count`` completed and archived deliveries, every one made by production code."""
    adapter = ManyPulls(selected)
    for number in range(1, count + 1):
        adapter.outcomes[number] = "passed"
        report = run(adapter, raw=pull_envelope(number, selected), selected=selected)
        assert (report.status, report.handle, report.detail) == ("delivered", handle(number), None), report
    assert len(adapter.state.archives) == count
    return adapter


def test_production_control_read_loads_archives_only_for_requested_handles(tmp_path: Path) -> None:
    """The archive bound counts the archives in one loaded view, not the ledger's whole history.

    After thirty-two archived deliveries the production adapter's plain control read holds no
    archive at all, so neither the admission transition nor the archive transition refuses. The
    in-memory adapter the other tests use returns every record; that is where the bound is reached.
    """
    import subprocess
    from integration_coordinator import github
    from integration_coordinator.gitproof import GitObjects, ProofPort
    from test_integration_initiative_github import GitLedger, ManagedLedgerTransport

    full = r.MAX_ARCHIVE_CONTEXT
    repository = "example-org/dotfiles-ai"
    repo, scratch = tmp_path / "repo", tmp_path / "scratch"
    repo.mkdir()
    scratch.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "--quiet"], check=True)
    ledger = GitLedger(repo, scratch)
    empty = ledger.text("hash-object", "-w", "-t", "tree", "--stdin", data=b"")
    root = ledger.commit_tree(empty, (), "control ledger root")
    hosted = config().enrollment
    assert hosted is not None
    proposed = replace(config(), enrollment=replace(
        hosted, repository=repository, repository_id=51, root_oid=root))
    assert proposed.enrollment is not None
    enrollment = replace(proposed, enrollment=replace(
        proposed.enrollment, policy_digest=h.policy_identity(proposed)))
    assert enrollment.enrollment is not None
    history = archived_deliveries(full, enrollment).state
    assert len(history.archives) == full
    base = ledger.commit_tree(empty, (), "default branch base")
    tip = ledger.commit_tree(empty, (base,), "default branch tip")
    transport = ManagedLedgerTransport(
        ledger, r.Target(repository, "main", root, enrollment.enrollment.policy_digest), root=root,
        repository=repository, actor=5, number=17, head_ref="task", base=base, head=tip, tested=tip, merge=tip,
        control="control", policy=c._canonical(h._config_data(enrollment)), state=history)
    adapter = github.GitHub(transport, enrollment.enrollment, ProofPort(lambda _ids: GitObjects(repo)),
                           enrollment.check_plan, policy_path=".github/integration.json")

    head, files = adapter.read_control()
    view = r.load_snapshot(files)
    on_branch = [name for name in ledger.text("ls-tree", "-r", "--name-only", head).splitlines()
                 if name.startswith("integration/v2/archive/tickets/")]
    assert len(on_branch) == full and files.keys() == {"integration/v2/target.json"} and view.archives == ()
    # Only the handles a caller asks for bring archives into the view; no caller asks for more than three.
    _head, pinned = adapter.read_control(tuple(handle(number) for number in range(1, full + 1)))
    assert len(r.load_snapshot(pinned).archives) == full
    dispatch = json.loads(pull_envelope(900, enrollment))
    ticket = r.decode("ticket", c._canonical(dispatch["ticket"]))
    obligation = r.decode("obligation", c._canonical(dispatch["obligation"]))
    assert isinstance(ticket, r.Ticket) and isinstance(obligation, r.Obligation)
    admitted = r.admit_authenticated(view, ticket, obligation, c.Admission(
        c.identity(ticket.source), ticket.requester_digest, view.target.policy_digest, digest(4)))
    assert admitted.target.queue == (ticket.handle,)


def test_pending_deliveries_are_observed_newest_first_within_one_bound_and_never_starve_queue_work() -> None:
    never, bound = 20, h.MAX_STEPS
    assert never > bound
    waiting = frozenset(handle(number) for number in range(1, never + 1))
    adapter = ManyPulls()
    for number in range(1, never + 1):
        assert run(adapter, raw=pull_envelope(number)).detail == "native_push_checks_pending"
        assert len(adapter.observed) <= bound, (number, adapter.observed)
        adapter.observed.clear()
    # A delivery whose checks are still pending has no completion row and is not archived.
    assert adapter.merges == never and adapter.state.target.completions == ()
    assert [ticket.state for ticket in adapter.state.tickets] == [r.State.DELIVERED] * never

    def tick(raw: bytes | None = None) -> h.Report:
        adapter.observed.clear()
        report = run(adapter, raw=raw) if raw is not None else scheduled(adapter)
        # No tick observes more than the bound, and no tick yields before its queue work.
        assert len(adapter.observed) <= bound and report.detail != "bounded_advance_yield", (report, adapter.observed)
        return report

    # The window holds the bound many most recently delivered pending tickets.
    window = [handle(number) for number in range(never, never - bound, -1)]
    active = handle(never + 1)
    adapter.ci_waiting.add(never + 1)
    # The queued ticket is admitted, claims the active slot and is prepared while it waits for CI.
    assert tick(pull_envelope(never + 1)).status == "waiting"
    assert adapter.observed == window and adapter.state.ticket(active).state is r.State.QUALIFYING
    # Its CI passes and it merges; the scan still reports it at the end of that tick.
    adapter.ci_waiting.clear()
    merged = tick()
    assert (merged.status, merged.handle, merged.detail) == ("delivered", active, "native_push_checks_pending"), merged
    assert adapter.observed == window and adapter.merges == never + 1
    # Its checks are then observed, and its completion is recorded and archived.
    adapter.outcomes[never + 1] = "passed"
    completed = tick()
    assert (completed.status, completed.handle, completed.detail) == ("delivered", active, None), completed
    assert adapter.observed == [active] and all(ticket.handle != active for ticket in adapter.state.tickets)
    # The oldest pending deliveries are outside the window: not observed, and still reported pending.
    idle = tick()
    assert (idle.status, idle.handle, idle.detail) == ("delivered", handle(1), "native_push_checks_pending"), idle
    assert adapter.observed == window
    # Once the checks of the newest succeed, they complete, and the older ones enter the window.
    newest = [handle(number) for number in range(never, never - 4, -1)]
    for number in range(never, never - 4, -1):
        adapter.outcomes[number] = "passed"
    for number in range(never, never - 4, -1):
        done = tick()
        assert (done.status, done.handle, done.detail) == ("delivered", handle(number), None), done
    assert len(adapter.state.archives) == 5
    entered = tick()
    assert set(adapter.observed) == waiting - set(newest) and len(adapter.observed) == bound
    assert (entered.status, entered.handle, entered.detail) == ("delivered", handle(1), "native_push_checks_pending")


@pytest.mark.parametrize("refusal", [(c.Invalid, "native_text_invalid"), (c.Conflict, "native_push_checks_binding")])
def test_malformed_push_check_observation_holds_the_ticket_with_its_reason(refusal) -> None:
    kind, reason = refusal

    class Malformed(SecondPull):
        """The provider's push-check answer cannot be read, so the observer refuses definitely."""
        def observe_push_checks(self, ticket: r.Ticket, delivery: r.Delivery) -> str:
            raise kind(reason)

    adapter = Malformed()
    first = run(adapter)
    assert (first.status, first.handle, first.detail) == ("waiting", handle(1), reason)
    assert adapter.state.target.completions == () and adapter.state.archives == ()
    assert adapter.state.ticket(handle(1)).state is r.State.DELIVERED and adapter.merges == 1
    # The held ticket ends no scan and blocks no other ticket.
    second = run(adapter, raw=second_envelope())
    assert (second.status, second.handle, second.detail) == ("waiting", handle(2), reason), second
    assert adapter.merges == 2 and adapter.state.target.completions == ()
    written = len(adapter.writes)
    third = scheduled(adapter)
    assert (third.status, third.handle, third.detail) == ("waiting", handle(1), reason), third
    assert adapter.merges == 2 and len(adapter.writes) == written


def test_an_archived_push_check_failure_is_reported_once_not_on_every_idle_tick() -> None:
    adapter = PushCheckAdapter()
    adapter.checks_pending = False
    adapter.checks_failed = True
    assert run(adapter).status == "failed"
    failure = adapter.state.target.completions[0]
    writes = len(adapter.writes)
    for _ in range(2):
        idle = scheduled(adapter)
        assert (idle.status, idle.handle, idle.detail) == ("idle", None, None), idle
    assert len(adapter.writes) == writes
    assert adapter.state.target.completions == (failure,) and failure.failure_digest is not None
    assert any(row.ticket.handle == handle(1) for row in adapter.state.archives)


def test_exclusion_release_rereads_and_retries_when_the_control_tip_moves() -> None:
    selected = config()
    assert selected.enrollment is not None
    state = r.RuntimeSnapshot(r.Target("example/repo", "main", oid(999), selected.enrollment.policy_digest), (), ())
    host = host_for(selected)
    subject, refs = digest(50), ("refs/heads/feature",)

    class Moving(ProductionLedgerGitHub):
        """Another writer advances the control branch between this owner's read and its append."""

        def __init__(self, moves: int) -> None:
            super().__init__(selected, state, oid(10000))
            self.moves, self.attempts = moves, 0

        def append(self, request: r.AppendRequest) -> str:
            self.attempts += 1
            if self.attempts <= self.moves:
                self.tip_value = oid(int(self.tip_value, 16) + 50)
            return super().append(request)

    adapter = Moving(2)
    assert h.claim_exclusion(selected, host, adapter, subject, "example/repo", refs,
                             role="publication").status == "claimed"
    assert adapter.attempts == 3
    # The release meets its own moved tips: neither a claim nor a release is stranded by one.
    adapter.moves = 5
    assert h.release_exclusion(selected, host, adapter, subject, "example/repo", refs,
                               role="publication").status == "released"
    assert adapter.attempts == 6
    _head, files = adapter.read_control()
    assert r.load_snapshot(files).target.exclusions == ()
    # The retry is bounded: a tip that never stops moving is surfaced, not spun on.
    stuck = Moving(h.EXCLUSION_APPEND_ATTEMPTS * 2)
    with pytest.raises(c.Conflict, match="^control_tip_changed$"):
        h.claim_exclusion(selected, host, stuck, subject, "example/repo", refs, role="publication")
    assert stuck.attempts == h.EXCLUSION_APPEND_ATTEMPTS
    assert r.load_snapshot(stuck.read_control()[1]).target.exclusions == ()


def test_reservation_carries_the_turn_owner_and_replaces_a_foreign_open_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = FakeAdapter()
    adapter.pending = True
    assert run(adapter).status == "waiting"
    ticket = adapter.state.ticket(handle(1))
    # Another coordinator policy is another principal, even over the same enrollment and subject.
    other = replace(config(), job_name="another-coordinate")
    assert other.enrollment is not None
    other = replace(other, enrollment=replace(other.enrollment, policy_digest=h.policy_identity(other)))
    foreign = h.turn_principal(other, ticket.handle)
    assert foreign != h.turn_principal(config(), ticket.handle)
    adapter.state = r.confirm_tracked_turn(adapter.state, ticket.handle, "task", "main",
                                           ticket.current_head, ticket.base or oid(900), foreign, now=1000)
    monkeypatch.setattr(h.time, "time", lambda: 1100)
    adapter.pending = False
    report = run(adapter)
    assert report.status == "delivered" and adapter.merges == 1
    actions = [write.state.action for write in adapter.writes if write.state.action is not None]
    closes = [action for action in actions if action is not None and action.kind == "turn_close"]
    assert [action.args[2] for action in closes] == ["owner_changed", "landed"]
    owner = h.turn_principal(config(), handle(1))
    reserves = [action for action in actions if action is not None and action.kind == "reserve_native"]
    assert len(reserves) == 1 and reserves[0].args[8] == owner
    turn = adapter.state.turns[0]
    assert turn.owner == owner and turn.state == "landed" and turn.started_at == 1100


class InterruptedReservation(FakeAdapter):
    """The first reservation's append is refused with a lost response and never lands.

    The turn confirmed just before it stays open in the ledger, exactly as a worker leaves it
    when it dies between those two appends.
    """

    stop = True

    def append(self, request: r.AppendRequest) -> str:
        if (self.stop and request.state.action is not None
                and request.state.action.kind == "reserve_native"):
            self.stop = False
            raise c.Ambiguous("lost_reservation_response")
        return super().append(request)


def turn_appends(adapter: FakeAdapter) -> list[tuple[str, object]]:
    """Every turn append, with the reason of a closure."""
    rows = []
    for write in adapter.writes:
        action = write.state.action
        if action is not None and action.kind.startswith("turn_"):
            rows.append((action.kind, action.args[2] if action.kind == "turn_close" else None))
    return rows


def test_open_turn_is_reused_by_later_ticks_that_each_bring_their_own_receipt() -> None:
    adapter = InterruptedReservation()
    host = FakeHost()
    with pytest.raises(c.Ambiguous):
        run(adapter, host)
    confirmed = adapter.state.turns
    assert len(confirmed) == 1 and confirmed[0].state == "refreshing"
    assert turn_appends(adapter) == [("turn_confirm", None)]

    def tick() -> h.Report:
        return h.run(config(), lambda: replace(context(), event_name="schedule"), lambda: host, lambda: adapter)

    adapter.pending = True
    assert tick().status == "waiting"
    # CI is announced for this turn once, and its hold extended once: never again.
    assert turn_appends(adapter)[1:] == [("turn_ci", None), ("turn_renew", None)]
    for _ in range(3):
        written = len(adapter.writes)
        assert tick().status == "waiting"
        assert len(adapter.writes) == written
    adapter.pending = False
    assert tick().status == "delivered"
    assert host.verified == 6 and len(set(host.receipts)) == 6
    # No later tick closed or confirmed the turn again: the merge ran under the first tick's turn.
    assert turn_appends(adapter)[1:] == [
        ("turn_ci", None), ("turn_renew", None), ("turn_close", "landed")]
    turn, = adapter.state.turns
    assert turn.owner == h.turn_principal(config(), handle(1))
    assert turn.started_at == confirmed[0].started_at and turn.renewals == 1
    assert adapter.merges == 1


def test_turn_directory_listing_holds_only_its_own_ticket_or_every_ticket() -> None:
    from test_integration_initiative_github import (ProductionMergeTransport, delivered_runtime,
                                                    production_merge_subject)

    api, _transport, ticket, _reservation, selected = production_merge_subject()
    assert selected.enrollment is not None
    enrollment = selected.enrollment
    head = api.ref(api.enrollment.control_branch)
    assert api.list_turns(head) == ("integration/v2/turns/" + ticket.handle + ".json",)
    records, held = h._list_turn_records(api, head, {"integration/v2/target.json": b"{}"})
    assert held == frozenset() and "integration/v2/turns/" + ticket.handle + ".json" in records
    # A ledger that has never confirmed a turn lists nothing and holds no ticket.
    empty = ProductionMergeTransport(selected, r.RuntimeSnapshot(
        r.Target("example/repo", "main", oid(900), enrollment.policy_digest), (), ()),
        c._canonical(h._config_data(selected)))
    bare = g.GitHub(empty, enrollment, api.proof, api.plan, policy_path=".github/integration.json")
    bare_head = bare.ref(bare.enrollment.control_branch)
    assert bare.list_turns(bare_head) == ()
    assert h._list_turn_records(bare, bare_head, {"integration/v2/target.json": b"{}"})[1] == frozenset()

    # A ledger that reached a tracked turn through the production transitions.
    turned = delivered_runtime()[0]

    class Unlistable(ProductionMergeTransport):
        """A control branch whose turn directory exists but cannot be read."""

        def __init__(self) -> None:
            super().__init__(selected, turned, c._canonical(h._config_data(selected)))
            turns = next(tree for tree, entries in self.objects.trees.items()
                         if any(entry.get("path") == "turns" for entry in entries))
            self.unreadable = "git/trees/" + turns

        def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
            if path == "repos/example/repo/" + self.unreadable:
                raise g.ApiFailure(503)
            return super().request(method, path, body)

    unreadable = g.GitHub(Unlistable(), enrollment, api.proof, api.plan,
                          policy_path=".github/integration.json")
    unreadable_head = unreadable.ref(unreadable.enrollment.control_branch)
    # No turn can then be proved open or closed, so every ticket waits rather than guessing.
    _records, held = h._list_turn_records(unreadable, unreadable_head, {
        "integration/v2/target.json": b"{}", "integration/v2/tickets/" + handle(1) + ".json": b"{}",
        "integration/v2/archive/tickets/" + handle(2) + ".json": b"{}"})
    assert held == frozenset({handle(1), handle(2)})


class RecordingPort:
    """A shared-exclusion port that only records the claims and releases it receives."""

    def __init__(self, release_error: BaseException | None = None) -> None:
        self.events: list[tuple[object, ...]] = []
        self.release_error = release_error

    def claim(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
        self.events.append(("claim", owner, repository, tuple(refs)))

    def release(self, *, owner: str, repository: str, refs: tuple[str, ...]) -> None:
        self.events.append(("release", owner, repository, tuple(refs)))
        if self.release_error is not None:
            raise self.release_error


def publication_under(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, port: object
                      ) -> tuple[ModuleType, Any, dict[Path, bytes]]:
    """A real FeaturePublication over an in-memory custody and the given shared-exclusion port.

    The helper module is loaded by path, so its attributes are dynamic; the publication it
    returns is the production FeaturePublication, not a stand-in.
    """
    core = load_core()

    class Owner:
        @staticmethod
        def digest(value: object) -> str:
            return hashlib.sha256(c._canonical(value)).hexdigest()

        @staticmethod
        def canonical(value: object) -> bytes:
            return c._canonical(value)

    class Custody:
        def __init__(self) -> None:
            self.directory = tmp_path / "publication"
            self.directory.mkdir()
            self.files: dict[Path, bytes] = {}

        def _read(self, path: Path) -> bytes:
            if path not in self.files:
                raise FileNotFoundError(path)
            return self.files[path]

        def _write(self, path: Path, raw: bytes) -> None:
            self.files[path] = raw

    monkeypatch.setattr(core, "integration_lifecycle_owner", lambda: Owner())
    monkeypatch.setattr(core, "publication_custody", lambda root: Custody())
    monkeypatch.setattr(core, "publication_identity", lambda record: digest(9))
    monkeypatch.setattr(core, "initiative_publication_fence", lambda *a: nullcontext(lambda: None))
    monkeypatch.setattr(core, "tree_proof_policy", lambda *a: None)
    monkeypatch.setattr(core, "branch", lambda root: "feature")
    monkeypatch.setattr(core, "git", lambda *a, **k: SimpleNamespace(stdout=oid(14)))
    record = {"cycle_id": "cycle-1", "state": "active", "commits": [{"id": oid(14)}],
              "delivery": {"branch": "feature", "github": {"repository": "owner/repo"}}}
    publication = core.FeaturePublication(tmp_path, record, "draft_pr", shared_exclusion=port)
    custody = publication.custody
    assert isinstance(custody, Custody)
    custody.files[publication.directory / "prepared"] = Owner.canonical(
        {"publication": publication.identity, "operation": "prepared"})
    return core, publication, custody.files


def test_publication_release_failure_after_a_definite_refusal_is_surfaced(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    port = RecordingPort(c.Conflict("exclusion_owner_mismatch"))
    _core, publication, _files = publication_under(tmp_path, monkeypatch, port)
    refusal = RuntimeError("pre-effect proof refusal")

    def broken(operation: str) -> None:
        raise refusal

    monkeypatch.setattr(publication, "check_proof", broken)
    # The refusal stands, and the claim this owner still holds is reported with it.
    with pytest.raises(RuntimeError, match="^shared exclusion release refused: exclusion_owner_mismatch$") as surfaced:
        with publication.claim("create"):
            pytest.fail("a refused proof never reaches the effect")
    assert surfaced.value.__cause__ is refusal
    assert [event[0] for event in port.events] == ["claim", "release"]
    assert not (publication.directory / "create").exists()


def test_retained_publication_step_releases_its_claim_once_its_effect_is_observed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    port = RecordingPort()
    _core, publication, files = publication_under(tmp_path, monkeypatch, port)
    step = publication.owner.canonical({"publication": publication.identity, "operation": "push"})
    files[publication.directory / "push"] = step
    publication.settle("push")
    publication.settle("push")  # an absent claim releases idempotently
    publication.settle("create")  # never issued: there is nothing of this owner's to release
    released = ("release", publication.identity, "owner/repo", ("refs/heads/feature",))
    assert port.events == [released, released]


def test_publication_hold_claims_before_the_effect_and_releases_only_when_settled(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    port = RecordingPort()
    _core, publication, _files = publication_under(tmp_path, monkeypatch, port)
    subject = (publication.identity, "owner/repo", ("refs/heads/feature",))
    with publication.hold() as before_issue:
        assert port.events == [("claim", *subject)]
        before_issue()
    assert port.events == [("claim", *subject), ("release", *subject)]
    port.events.clear()
    with pytest.raises(RuntimeError, match="fence refused"):
        with publication.hold():
            raise RuntimeError("fence refused")
    assert port.events == [("claim", *subject), ("release", *subject)]
    for issued in (True, False):
        # An issued effect, or an uncertain ledger answer, keeps the claim for reconciliation.
        port.events.clear()
        with pytest.raises(c.Ambiguous):
            with publication.hold() as before_issue:
                if issued:
                    before_issue()
                raise c.Ambiguous("lost acknowledgement")
        assert port.events == [("claim", *subject)]
    # A transition that is re-observed on every retry keeps no local step to retain.
    assert not (publication.directory / "ready").exists()


def test_enabled_publication_enrollment_without_a_digest_is_refused_not_exempt(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    record = {"cycle_id": "cycle-1", "state": "active", "commits": [{"id": oid(14)}],
              "delivery": {"github": {"repository": "example/repo", "account": "fixture"},
                           "remote": "origin", "base_branch": "main", "branch": "feature"}}
    coordinator = {"schema_version": 1, "enabled": True, "protocol_version": 2, "strategy": "merge",
                   "remote_repository": "example/repo", "target_ref": "refs/heads/main",
                   "control_ref": "refs/heads/control", "policy_path": ".github/integration.json",
                   "policy_digest": "c" * 64}
    enrolled = {"policy_digest": "a" * 64, "enrollment_digest": "b" * 64, "coordinator": coordinator}
    for missing in ("policy_digest", "enrollment_digest"):
        selected = {key: value for key, value in enrolled.items() if key != missing}
        monkeypatch.setattr(core, "integration_policy_snapshot", lambda root, selected=selected: selected)
        with pytest.raises(RuntimeError, match="^integration_publication_enrollment_digest_missing$"):
            core.integration_publication_port(tmp_path, record, "ordinary")
    # Only a coordinator entry that is not enabled is the exempt unenrolled case.
    disabled = {**enrolled, "policy_digest": None, "coordinator": {**coordinator, "enabled": False}}
    monkeypatch.setattr(core, "integration_policy_snapshot", lambda root: disabled)
    assert core.integration_publication_port(tmp_path, record, "ordinary") is None


def test_ci_repair_is_refused_only_by_its_own_unreadable_enrolled_packet(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(core, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(core, "integration_policy_snapshot", lambda root: {"coordinator": {
        "remote_repository": "example/repo"}})

    class Custody:
        directory = tmp_path / "custody"

        def __init__(self, common: Path) -> None:
            pass

        def linked(self, kind: str, key: str) -> dict[str, object]:
            raise OSError("unreadable packet")

    custody_class = Custody

    class Owner:
        Custody = custody_class

    monkeypatch.setattr(core, "integration_lifecycle_owner", lambda: Owner)
    links = tmp_path / "custody" / "links" / "outbox"
    links.mkdir(parents=True)
    for cycle in ("mine", "theirs", "unknown"):
        (links / (cycle + ".json")).write_text("{}")
    # Each packet's frozen publication names the pull request it belongs to, when it can be read.
    monkeypatch.setattr(core, "integration_outbox_pull_request",
                        lambda root, cycle: {"mine": 17, "theirs": 18}.get(cycle))
    refused = "^integration_enrolled_obligation_unavailable$"
    # Each repair meets its own unreadable packet.
    for pull_request in (17, 18):
        with pytest.raises(RuntimeError, match=refused):
            core.integration_enrolled_repair_obligations(repo, "example/repo", pull_request)
    # A packet nobody can attribute may belong to any repair, so that repair is refused too.
    with pytest.raises(RuntimeError, match=refused):
        core.integration_enrolled_repair_obligations(repo, "example/repo", 19)
    (links / "unknown.json").unlink()
    # Every remaining unreadable packet is provably another pull request's.
    assert core.integration_enrolled_repair_obligations(repo, "example/repo", 19) == []


def test_production_publication_guard_binds_the_exact_claim_and_the_live_authority(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    core = load_core()
    local = replace(config(), initiative_local=True)
    assert local.enrollment is not None
    selected_config = replace(local, enrollment=replace(local.enrollment, policy_digest=h.policy_identity(local)))
    assert selected_config.enrollment is not None
    state = r.RuntimeSnapshot(r.Target("example/repo", "main", oid(999), selected_config.enrollment.policy_digest), (), ())
    adapter = ProductionLedgerGitHub(selected_config, state, oid(10000))
    refs = ("refs/heads/feature",)
    record = {"cycle_id": "cycle-1", "state": "active", "commits": [{"id": oid(14)}],
              "delivery": {"github": {"repository": "example/repo", "account": "fixture"},
                           "remote": "origin", "base_branch": "main", "branch": "feature"}}
    snapshot = {"policy_digest": "a" * 64, "enrollment_digest": "b" * 64,
                "delivery": {"role": "operator", "mode": "ordinary"},
                "coordinator": {"schema_version": 1, "enabled": True, "protocol_version": 2,
                                "strategy": "merge", "remote_repository": "example/repo",
                                "target_ref": "refs/heads/main", "control_ref": "refs/heads/control",
                                "policy_path": ".github/integration.json", "policy_digest": "c" * 64,
                                "guarded_refresh": False}}

    class Custody:
        def __init__(self, common: Path) -> None:
            pass

        def linked(self, kind: str, key: str) -> dict[str, object]:
            return {"cycle_id": "cycle-1", "policy_digest": "a" * 64, "enrollment_digest": "b" * 64,
                    "remote_repository": "example/repo", "target_ref": "refs/heads/main"}

        def read(self, kind: str, identity: str) -> dict[str, object]:
            raise FileNotFoundError(kind)

    custody_class = Custody

    class Owner:
        Custody = custody_class

        @staticmethod
        def digest(value: object) -> str:
            return hashlib.sha256(c._canonical(value)).hexdigest()

        @staticmethod
        def canonical(value: object) -> bytes:
            return c._canonical(value)

        @staticmethod
        def object_value(value: object) -> object:
            return value

        @staticmethod
        def hex_value(value: str, lengths: tuple[int, ...] | None = None) -> str:
            return value

    def native_client(root, selected_policy, record, *, initiative_guard=None):
        # The production construction hands the port's guard to the ledger client.
        adapter.initiative_guard = initiative_guard
        return nullcontext(SimpleNamespace(configuration=lambda: (selected_config, adapter)))

    monkeypatch.setattr(core, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(core, "integration_lifecycle_owner", lambda: Owner())
    monkeypatch.setattr(core, "publication_custody", lambda root: SimpleNamespace(directory=tmp_path / "p"))
    monkeypatch.setattr(core, "publication_identity", lambda record: digest(9))
    monkeypatch.setattr(core, "integration_native_client", native_client)
    port = core.integration_publication_port(tmp_path, record, "ordinary", snapshot)
    assert port is not None
    # The owner the port binds is this exact publication's immutable identity.
    subject = port.subject
    port.claim(owner=subject, repository="example/repo", refs=refs)
    guard = adapter.initiative_guard
    assert callable(guard)
    _head, files = adapter.read_control()
    claim = r.load_snapshot(files).target.exclusions[0]
    holder = port.authority(None, selected_config)
    assert claim.owner == h.derived_exclusion_owner(selected_config, holder, "publication", subject)
    assert claim.refs == refs and claim.repository == "example/repo"

    # Outside the coordinator's own append there is no exact subject to bind to.
    with pytest.raises(c.Conflict, match="^initiative_protected_effect_subject_changed$"):
        with guard("advance", None, None, None):
            pass
    host = host_for(selected_config)
    assert selected_config.enrollment is not None
    control = selected_config.enrollment.control_branch

    def refused(owner: str, claim_refs: tuple[str, ...], reason: str) -> None:
        forged = r.claim_exclusion(state, owner, "example/repo", claim_refs)
        request = r.build_append(state, forged, adapter.tip_value, control, handle(999))
        with r.persist_context(selected_config, host, request):
            with pytest.raises((c.Conflict, c.Unavailable), match="^" + reason + "$"):
                with guard(*g.initiative_transition(request), None):
                    pass

    refused(digest(99), refs, "initiative_protected_effect_subject_changed")
    refused(h.derived_exclusion_owner(selected_config, holder, "publication", subject),
            ("refs/heads/other",), "initiative_protected_effect_subject_changed")
    # The claim is this publication's, but the authority is not the one the port bound it to.
    refused(h.derived_exclusion_owner(selected_config, host, "publication", subject), refs,
            "initiative_protected_effect_authority_unavailable")
    # The port releases exactly what it claimed, through the same guard.
    port.release(owner=subject, repository="example/repo", refs=refs)
    assert r.load_snapshot(adapter.read_control()[1]).target.exclusions == ()
    # An Auto publication's claim also needs its live grant authority.
    record["initiative_approval"] = {"method": "initiative_auto", "authorization_digest": "f" * 64}
    stopped = core.integration_publication_port(tmp_path, record, "ordinary", snapshot)
    assert stopped is not None
    with pytest.raises(c.Unavailable, match="^initiative_protected_effect_authority_unavailable$"):
        stopped.claim(owner=stopped.subject, repository="example/repo", refs=refs)
    assert r.load_snapshot(adapter.read_control()[1]).target.exclusions == ()


def test_production_publication_claim_kept_by_an_interrupted_invocation_is_reclaimed_by_the_next(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A publication claim kept by an interrupted invocation is reclaimed by the next one.

    Nothing between the two I/O seams and the ledger is a stand-in. The real
    ``integration_publication_port`` builds the real ``EnrolledExclusionPort`` over the real
    ``integration_native_client`` and ``LocalClient``; the custody and its birth link are real;
    ``FeaturePublication.claim()`` and its release run through all of it. The first invocation
    ends right after its claim, before its step and effect. The second is built from scratch.
    """
    from integration_coordinator import gitproof
    from integration_coordinator.gitproof import GitObjects
    from test_integration_gitproof import commit as git_commit, run as git_run
    from test_integration_initiative_github import GitLedger, ManagedLedgerTransport, managed_ledger_policy

    core = load_core()
    repository, control, actor, refs = "example/repo", "control", 7, ("refs/heads/feature",)
    repo, scratch = tmp_path / "repo", tmp_path / "scratch"
    repo.mkdir()
    scratch.mkdir()
    git_run(repo, "init", "--quiet", "-b", "feature")
    head = git_commit(repo, {"a": "one\n"}, None, "publication head")
    git_run(repo, "update-ref", "refs/heads/feature", head)
    # The coordinator's control ledger is an orphan root in the checkout's own object store.
    ledger = GitLedger(repo, scratch)
    empty = ledger.text("hash-object", "-w", "-t", "tree", "--stdin", data=b"")
    root = ledger.commit_tree(empty, (), "control ledger root")
    config, policy = managed_ledger_policy(repository, control, root, actor)
    assert config.enrollment is not None
    transport = ManagedLedgerTransport(
        ledger, r.Target(repository, "main", root, config.enrollment.policy_digest), root=root,
        repository=repository, actor=actor, number=17, head_ref="feature", base=head, head=head,
        tested=head, merge=head, control=control, policy=policy)

    class Mirror:
        """The delegated object mirror, already holding this repository's objects."""
        supply = staticmethod(lambda _oids: GitObjects(repo))

        def __enter__(self) -> "Mirror":
            return self

        def __exit__(self, *_error: object) -> None:
            return None

    class Held:
        def token(self, _role: str) -> str:
            return "inert-writer-sentinel"

    # The HTTP transport and the remote object mirror are the native client's two I/O seams.
    monkeypatch.setattr(g, "HttpTransport", lambda _token: transport)
    monkeypatch.setattr(gitproof, "GitMirror", lambda _repository, _token: Mirror())
    # No tree proof policy is enrolled here. That lookup reads host state; it is no part of a claim.
    monkeypatch.setattr(core, "tree_proof_policy", lambda *args: None)
    credentials = core.GITHUB_SERVICE_CREDENTIALS.set(Held())
    try:
        record = {"cycle_id": "cycle-1", "state": "finalizing", "commits": [{"id": head}],
                  "delivery": {"github": {"repository": repository, "account": "fixture"},
                               "remote": "origin", "base_branch": "main", "branch": "feature"}}
        snapshot = {"policy_digest": config.enrollment.policy_digest, "enrollment_digest": digest(3),
                    "delivery": {"role": "operator", "mode": "ordinary"},
                    "coordinator": {"schema_version": 1, "enabled": True, "protocol_version": 2,
                                    "strategy": "merge", "remote_repository": repository,
                                    "target_ref": "refs/heads/main", "control_ref": "refs/heads/" + control,
                                    "policy_path": ".github/integration.json",
                                    "policy_digest": config.enrollment.policy_digest,
                                    "guarded_refresh": False}}
        lifecycle = core.integration_lifecycle_owner()
        store = lifecycle.Custody(core.common_git_dir(repo).resolve())
        birth = store.write("birth", {
            "cycle_id": "cycle-1", "launch_digest": "d" * 64, "record_digest": "e" * 64,
            "policy_digest": snapshot["policy_digest"], "enrollment_digest": snapshot["enrollment_digest"],
            "remote_repository": repository, "target_ref": "refs/heads/main",
            "control_ref": "refs/heads/" + control, "guarded_refresh": False, "delivery_mode": "ordinary"})
        store.link("birth", "cycle-1", birth)
        # The earlier steps of a publication are real custody writes.
        core.FeaturePublication(repo, record, "draft_pr").record_step("prepared")

        def invocation() -> tuple[Any, h.EnrolledExclusionPort, h.Authority]:
            """One invocation of this publication: port, client connection and authority, built anew."""
            port = core.integration_publication_port(repo, record, "draft_pr", snapshot)
            assert isinstance(port, h.EnrolledExclusionPort)
            with port.connect() as client:
                selected, _adapter = client.configuration()
                holder = port.authority(client, selected)
            assert selected == config
            publication = core.FeaturePublication(repo, record, "draft_pr", shared_exclusion=port)
            assert publication.identity == port.subject
            return publication, port, holder

        def ledger_claims() -> tuple[r.ExclusionClaim, ...]:
            target = transport.record("target", "integration/v2/target.json")
            assert isinstance(target, r.Target)
            return target.exclusions

        # The first invocation takes its claim through the real chain, then ends before its step
        # and effect. An uncertain answer is the production path that keeps a claim; a process
        # that ends there leaves the same durable state, a ledger row and nothing local.
        first, port, holder = invocation()
        assert isinstance(holder, h.OperatorAuthority)

        def interrupted(_operation: str) -> None:
            raise c.Unavailable("native_tree_proof_unavailable")

        monkeypatch.setattr(first, "check_proof", interrupted)
        with pytest.raises(c.Unavailable, match="^native_tree_proof_unavailable$"):
            with first.claim("push"):
                pytest.fail("an interrupted invocation never reaches its effect")
        claim_row = (r.ExclusionClaim(h.derived_exclusion_owner(config, holder, "publication", port.subject),
                                      repository, refs),)
        assert ledger_claims() == claim_row and not first.retained("push")
        kept = transport.control_tip
        # What reclaims the claim is the receipt production derives for this publication, never a
        # test object shared between invocations: under another receipt it is another owner, refused.
        under_another = h.derived_exclusion_owner(
            config, replace(holder, receipt_digest=digest(1)), "publication", port.subject)
        with port.connect() as client:
            _selected, adapter = client.configuration()
            _head, files = adapter.read_control()
        with pytest.raises(c.Conflict, match="^exclusion_overlap$"):
            r.claim_exclusion(r.load_snapshot(files), under_another, repository, refs)

        # The next invocation is a new port, client connection and authority object, and it is still
        # the same ledger owner: one publication has one receipt, because its approval is frozen
        # into the very subject the receipt is derived from. A record with another approval is
        # another publication, never this one under a new receipt.
        second, later, holder2 = invocation()
        assert later is not port and holder2 is not holder
        with second.claim("push") as before_issue:
            # Reclaimed, not claimed again: the same owner's identical claim appends nothing.
            assert ledger_claims() == claim_row and transport.control_tip == kept
            before_issue()
        # The effect's own invocation releases it through the same chain.
        assert ledger_claims() == () and transport.control_tip != kept
        assert second.retained("push")
        assert holder2.receipt_digest == holder.receipt_digest
        assert holder.receipt_digest == core._publication_authority_digest(record, later.subject)
        reapproved = {**record, "initiative_approval": {
            "method": "initiative_auto", "launch_digest": "a" * 64, "authorization_digest": "b" * 64}}
        assert core.publication_identity(reapproved) != core.publication_identity(record)
    finally:
        core.GITHUB_SERVICE_CREDENTIALS.reset(credentials)
