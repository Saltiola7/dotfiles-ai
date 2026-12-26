"""Ordinary merge-commit delivery proof and historical decoding at module seams."""
from __future__ import annotations

import base64
from collections.abc import Callable
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from typing import cast
import urllib.parse

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import client, controller as h, core as c, github as g, lifecycle as l, runtime as r
from integration_coordinator.gitproof import GitObjects, ProofPort
import test_integration_runtime as rt
from test_integration_client import DeliveredNative, DeliveryProof, Remote, oid as number_oid
from test_integration_github import (MemoryProof, archive, artifact, classic, control_classic,
                                     native_check, ordinary_check_plan, ordinary_state,
                                     production_preflight_adapter, production_preflight_routes,
                                     source_series)
from test_integration_gitproof import commit, run


def object_series(repo: Path, message: str = "merge") -> tuple[str, str, str, str, str]:
    root = commit(repo, {"a": "zero\n"}, None, "root")
    base = commit(repo, {"a": "zero\n", "c": "other\n"}, root, "base other")
    head = commit(repo, {"a": "one\n", "c": "other\n"}, base, "phase one")
    tree = run(repo, "rev-parse", head + "^{tree}")
    tested = run(repo, "commit-tree", tree, "-p", base, "-p", head, data="tested merge " + message + "\n")
    merge = run(repo, "commit-tree", tree, "-p", base, "-p", head, data="actual merge " + message + "\n")
    return base, head, tree, tested, merge


def source_and_projection(base: str, head: str) -> tuple[r.SourceSeries, r.Projection]:
    source = r.SourceSeries("example/repo", 1, base, head,
                            (r.SourceEntry(head, "phase", ("domain",)),), "a" * 64)
    projection = r.Projection(c.identity(source), base, head,
                              (c.CommitPair(head, head),), "f" * 64)
    return source, projection


@pytest.fixture
def objects_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "objects.git"
    run(repo.parent, "init", "--bare", "--template=", str(repo))
    return repo


def test_real_object_merge_proof_accepts_ordinary_commit_and_rejects_shape_defects(objects_repo: Path) -> None:
    base, head, tree, tested, merge = object_series(objects_repo)
    source, _ = source_and_projection(base, head)
    port = ProofPort(lambda _ids: GitObjects(objects_repo))
    projection = port.prove_refresh(source, head, base)
    assert port.prove_delivery(source, projection, merge) == (c.CommitPair(head, merge),)
    bad_tree = run(objects_repo, "commit-tree", run(objects_repo, "rev-parse", base + "^{tree}"),
                   "-p", base, "-p", head, data="wrong tree\n")
    extra = commit(objects_repo, {"a": "zero\n", "z": "other\n"}, None, "extra root")
    bad_extra = run(objects_repo, "commit-tree", tree, "-p", base, "-p", head, "-p", extra,
                    data="extra parent\n")
    with pytest.raises(c.Invalid, match="^git_proof_merge_tree$"):
        port.prove_delivery(source, projection, bad_tree)
    with pytest.raises(c.Invalid, match="^git_proof_merge_parents$"):
        port.prove_delivery(source, projection, bad_extra)


class OrdinaryDeliveredNative(DeliveredNative):
    def __init__(self, remote: Remote, defect: str = "") -> None:
        super().__init__(remote)
        self.merge_defect = defect

    def git_commit(self, oid: str) -> g.GitCommit:
        ticket = self.state.tickets[0]
        assert ticket.delivery is not None and ticket.candidate is not None
        if oid == ticket.candidate.tested_oid:
            raise AssertionError("verify_delivered must not fetch the tested merge object")
        assert oid == ticket.delivery.merge_oid
        tree = number_oid(21) if self.merge_defect == "merge_tree" else ticket.candidate.tree
        parents = (ticket.candidate.base, ticket.candidate.head)
        if self.merge_defect == "extra_parent":
            parents = (*parents, number_oid(2))
        if self.merge_defect == "wrong_base":
            parents = (number_oid(2), ticket.candidate.head)
        return g.GitCommit(oid, tree, parents)


@pytest.mark.parametrize(("defect", "reason"), [
    ("merge_tree", "local_merge_tree_changed"),
    ("extra_parent", "local_landed_interval_changed"),
    ("wrong_base", "local_landed_interval_changed"),
])
def test_client_verifies_ordinary_merge_shape_tree_and_keeps_proof_binding(
        defect: str, reason: str) -> None:
    remote = Remote()
    native = OrdinaryDeliveredNative(remote, defect)
    proof = DeliveryProof(native.state)
    local = client.LocalClient(remote, remote.local_policy(), proof)
    local._loaded = remote.config, native
    with pytest.raises(c.Unavailable, match="^" + reason + "$"):
        local.verify_delivered("1" * 32, "2" * 32)


def test_client_verification_never_fetches_tested_merge_object() -> None:
    remote = Remote()
    native = OrdinaryDeliveredNative(remote)
    proof = DeliveryProof(native.state)
    local = client.LocalClient(remote, remote.local_policy(), proof)
    local._loaded = remote.config, native
    outcome = local.verify_delivered("1" * 32, "2" * 32)
    assert outcome.mapping == (c.CommitPair(number_oid(10), number_oid(30)),)
    assert outcome.landed_base == number_oid(1) and outcome.target_head == number_oid(31)


def delivered_for(repo: Path, base: str, head: str, tree: str, tested: str,
                  merge: str) -> tuple[r.RuntimeSnapshot, r.Ticket, r.Obligation]:
    source = r.SourceSeries("example/repo", 1, base, head,
                            (r.SourceEntry(head, "phase", ("domain",)),), "a" * 64)
    ticket = r.Ticket("1" * 32, "2" * 32, source, r.requester_digest("example/repo", 5))
    state = r.RuntimeSnapshot(r.Target("example/repo", "main", number_oid(900), "d" * 64), (), ())
    state = r.admit_authenticated(state, ticket,
        r.Obligation(ticket.obligation_handle, ticket.handle, "b" * 64),
        c.Admission(c.identity(source), ticket.requester_digest, "d" * 64, "c" * 64))
    plan_digest = "e" * 64
    state = r.claim(state, ticket.handle, base, plan_digest)
    projection = r.Projection(c.identity(source), base, head,
                              (c.CommitPair(head, head),), "f" * 64)
    state = r.bind_projection(state, ticket.handle, 1, projection)
    candidate = r.Candidate(1, c.identity(source), c.identity(projection), head, base,
                            tested, (base, head), tree, plan_digest, "d" * 64)
    state = r.bind_candidate(state, ticket.handle, 1, candidate)
    state = r.confirm_tracked_turn(state, ticket.handle, "task", "main", head, base, "6" * 64, now=1000)
    qualification = c.Qualification(c.identity(candidate), plan_digest, "d" * 64, "9" * 64,
                                    (c.Evidence("check", 15368, 70, 1, tested, "f" * 64),))
    invocation = r.Invocation(71, 1, "3" * 32, "a" * 64)
    state = r.reserve_native(state, ticket.handle, 1, "merge", "4" * 32, invocation,
                             qualification=qualification, now=1100)
    delivery = r.Delivery("4" * 32, invocation, c.identity(candidate), c.identity(projection),
                          1, merge, (c.CommitPair(head, merge),), "b" * 64)
    state = r.record_delivery(state, ticket.handle, 1, delivery)
    return state, state.ticket(ticket.handle), state.obligation(ticket.obligation_handle)


class OutcomeStore:
    def __init__(self, obligation: r.Obligation) -> None:
        self.obligation = obligation
        self.values: dict[tuple[str, str], dict[str, object]] = {}
        self.links: dict[tuple[str, str], str] = {}

    def read(self, kind: str, identity: str) -> dict[str, object]:
        if kind == "obligation":
            return {"handle": self.obligation.handle}
        return self.values[(kind, identity)]

    def write(self, kind: str, value: dict[str, object]) -> str:
        identity = hashlib.sha256(l.canonical(value)).hexdigest()
        self.values[(kind, identity)] = value
        return identity

    def link(self, kind: str, key: str, identity: str) -> None:
        self.links[(kind, key)] = identity

    def linked(self, kind: str, key: str) -> dict[str, object]:
        raise FileNotFoundError(kind, key)


@pytest.mark.parametrize(("defect", "reason"), [
    ("merge_tree", "git_proof_merge_tree"),
    ("merge_parent", "git_proof_attribution"),
    ("tested_tree", "git_proof_merge_candidate"),
])
def test_lifecycle_accepts_ordinary_merge_and_keeps_historical_rebase_branch(
        objects_repo: Path, monkeypatch: pytest.MonkeyPatch, defect: str, reason: str) -> None:
    base, head, tree, tested, merge = object_series(objects_repo, "lifecycle")
    target = commit(objects_repo, {"a": "one\n", "c": "other\n", "t": "target\n"}, merge, "target")
    if defect == "merge_tree":
        merge = run(objects_repo, "commit-tree", run(objects_repo, "rev-parse", base + "^{tree}"),
                    "-p", base, "-p", head, data="actual merge bad tree\n")
        target = commit(objects_repo, {"a": "one\n", "c": "other\n", "t": "target2\n"}, merge, "target2")
    if defect == "merge_parent":
        merge = run(objects_repo, "commit-tree", tree, "-p", base, data="rebase shaped\n")
        target = commit(objects_repo, {"a": "one\n", "c": "other\n", "t": "target3\n"}, merge, "target3")
    if defect == "tested_tree":
        tested = run(objects_repo, "commit-tree", run(objects_repo, "rev-parse", base + "^{tree}"),
                     "-p", base, "-p", head, data="tested wrong tree\n")
    state, ticket, obligation = delivered_for(objects_repo, base, head, tree, tested, merge)
    verified = client.VerifiedOutcome(number_oid(1000), ticket, obligation, r.original_to_landed(ticket),
                                      merge, base, target, "2026-11-13T00:00:00Z", "b" * 64)
    store = OutcomeStore(obligation)
    monkeypatch.setattr(l, "revision_chain", lambda *args, **kwargs: l.RevisionChain(
        ticket.source, (c.CommitPair(head, head),), (("cycle-1", "a" * 64),),
        obligation.grant_digest, "c" * 64, "d" * 64))
    monkeypatch.setattr(l, "qualify_projection", lambda *args, **kwargs: None)
    with pytest.raises(ValueError, match="^" + reason + "$"):
        l.accept_verified_outcome(cast(l.Custody, store), verified, GitObjects(objects_repo),
                                  lambda *_: ticket.source.entries, "2026-11-13T01:00:00Z")


@pytest.mark.parametrize("remove_tested", [True, False])
def test_lifecycle_accepts_ordinary_merge_without_fetching_missing_tested_object(
        objects_repo: Path, monkeypatch: pytest.MonkeyPatch, remove_tested: bool) -> None:
    base, head, tree, tested, merge = object_series(objects_repo, "absent")
    target = commit(objects_repo, {"a": "one\n", "c": "other\n", "t": "target\n"}, merge, "target")
    if remove_tested:
        run(objects_repo, "cat-file", "-e", tested + "^{commit}")
        object_path = objects_repo / "objects" / tested[:2] / tested[2:]
        object_path.unlink()
        with pytest.raises(Exception):
            run(objects_repo, "cat-file", "-e", tested + "^{commit}")
    state, ticket, obligation = delivered_for(objects_repo, base, head, tree, tested, merge)
    verified = client.VerifiedOutcome(number_oid(1000), ticket, obligation, r.original_to_landed(ticket),
                                      merge, base, target, "2026-11-13T00:00:00Z", "b" * 64)
    store = OutcomeStore(obligation)
    monkeypatch.setattr(l, "revision_chain", lambda *args, **kwargs: l.RevisionChain(
        ticket.source, (c.CommitPair(head, head),), (("cycle-1", "a" * 64),),
        obligation.grant_digest, "c" * 64, "d" * 64))
    monkeypatch.setattr(l, "qualify_projection", lambda *args, **kwargs: None)
    identity = l.accept_verified_outcome(cast(l.Custody, store), verified, GitObjects(objects_repo),
                                         lambda *_: ticket.source.entries, "2026-11-13T01:00:00Z")
    outcome = store.read("outcome", identity)
    assert outcome["merge"] == merge and outcome["mapping"] == [
        {"original": head, "landed": merge}]


def transition_request(before: r.RuntimeSnapshot, after: r.RuntimeSnapshot,
                       operation: str = rt.handle(701)) -> r.AppendRequest:
    return r.build_append(before, after, rt.oid(1000), "integration-control", operation)


def forged_request(request: r.AppendRequest, kind: str, args: tuple[object, ...]) -> r.AppendRequest:
    return cast(r.AppendRequest, SimpleNamespace(
        state=r.replace(request.state, action=r._Action(kind, args)),
        before=request.before, parents=request.parents))


def delivered_runtime() -> tuple[r.RuntimeSnapshot, r.RuntimeSnapshot, r.RuntimeSnapshot,
                                 r.Ticket, r.Delivery]:
    state = rt.qualified(1)
    ticket_before = state.ticket(rt.handle(1))
    assert ticket_before.base is not None
    state = r.confirm_tracked_turn(state, ticket_before.handle, "task", "main", ticket_before.current_head,
                                   ticket_before.base, rt.digest(50), now=1000)
    reserved = r.reserve_native(state, rt.handle(1), 1, "merge", rt.handle(501), rt.invocation(),
                                qualification=rt.qualification(state), now=1100)
    ticket = reserved.ticket(rt.handle(1))
    assert ticket.candidate is not None and ticket.projection is not None
    mapping = tuple(c.CommitPair(pair.landed, rt.oid(100 + n))
                    for n, pair in enumerate(ticket.projection.mapping))
    delivery = r.Delivery(rt.handle(501), rt.invocation(), c.identity(ticket.candidate),
                          c.identity(ticket.projection), 1, mapping[-1].landed, mapping, rt.digest(93))
    delivered = r.record_delivery(reserved, rt.handle(1), 1, delivery)
    return state, reserved, delivered, delivered.ticket(rt.handle(1)), delivery


def test_initiative_transition_admits_new_action_kinds_with_exact_bindings() -> None:
    empty = rt.empty()
    owner, repository = rt.digest(50), "example/repo"
    refs = ("refs/heads/feature", "refs/heads/main")
    claimed = r.claim_exclusion(empty, owner, repository, refs)
    claim_request = transition_request(empty, claimed, rt.handle(702))
    assert g.initiative_transition(claim_request) == ("advance", None, None)
    released = r.release_exclusion(claimed, owner, repository, refs)
    release_request = transition_request(claimed, released, rt.handle(703))
    assert g.initiative_transition(release_request) == ("advance", None, None)

    _state, _reserved, delivered, delivered_ticket, delivery = delivered_runtime()
    pushed = r.record_push_checks(delivered, rt.handle(1), c.identity(delivery), rt.digest(71))
    push_request = transition_request(delivered, pushed, rt.handle(704))
    operation, ticket, obligation = g.initiative_transition(push_request)
    assert operation == "advance" and ticket is not None and ticket.handle == rt.handle(1)
    assert obligation is not None and obligation.handle == delivered_ticket.obligation_handle
    completed = r.record_completion(pushed, rt.handle(1), c.identity(delivery),
                                    rt.digest(71), rt.digest(72))
    completion_request = transition_request(pushed, completed, rt.handle(705))
    operation, ticket, obligation = g.initiative_transition(completion_request)
    assert operation == "advance" and ticket is not None and ticket.state is r.State.DELIVERED
    assert obligation is not None and obligation.handle == delivered_ticket.obligation_handle

    failed = r.record_failure(rt.qualified(1), rt.handle(1), 1, rt.digest(99))
    owned = r.reserve_repair(failed, rt.handle(101), rt.handle(1), rt.digest(700))
    owner_request = transition_request(failed, owned, rt.handle(706))
    operation, ticket, obligation = g.initiative_transition(owner_request)
    assert operation == "advance" and ticket is not None and ticket.handle == rt.handle(1)
    assert obligation is not None and obligation.repair_owner == rt.digest(700)
    replacement = rt.requested(3, rt.handle(101), rt.handle(1))
    replacement = r.replace(replacement, source=r.replace(replacement.source, pr_number=1))
    superseded = r.supersede(owned, rt.handle(101), rt.handle(1), replacement,
                             rt.admission(replacement), rt.digest(700))
    supersede_request = transition_request(owned, superseded, rt.handle(707))
    operation, ticket, obligation = g.initiative_transition(supersede_request)
    assert operation == "advance" and ticket is not None and ticket.handle == rt.handle(1)
    assert obligation is not None and obligation.handle == rt.handle(101)


def test_initiative_transition_admits_four_turn_kinds_with_exact_bindings() -> None:
    state = rt.qualified(1)
    ticket = state.ticket(rt.handle(1))
    obligation = state.obligation(ticket.obligation_handle)
    assert ticket.base is not None
    confirmed = r.confirm_tracked_turn(state, ticket.handle, "task", "main", ticket.current_head,
                                       ticket.base, rt.digest(50), now=1000)
    assert confirmed.action is not None and confirmed.action.kind == "turn_confirm"
    operation, bound_ticket, bound_obligation = g.initiative_transition(
        transition_request(state, confirmed, rt.handle(711)))
    assert operation == "advance" and bound_ticket == ticket and bound_obligation == obligation

    renewed = r.renew_tracked_turn_state(confirmed, ticket.handle, now=1500)
    assert renewed.action is not None and renewed.action.kind == "turn_renew"
    operation, bound_ticket, bound_obligation = g.initiative_transition(
        transition_request(confirmed, renewed, rt.handle(712)))
    assert operation == "advance" and bound_ticket == ticket and bound_obligation == obligation

    announced = r.announce_tracked_ci_state(confirmed, ticket.handle, head=ticket.current_head,
                                            run_id=77, now=1600)
    assert announced.action is not None and announced.action.kind == "turn_ci"
    operation, bound_ticket, bound_obligation = g.initiative_transition(
        transition_request(confirmed, announced, rt.handle(713)))
    assert operation == "advance" and bound_ticket == ticket and bound_obligation == obligation

    closed = r.close_tracked_turn_state(announced, ticket.handle, outcome="landed",
                                        merge_oid=rt.oid(502), now=1700, reason="landed")
    assert closed.action is not None and closed.action.kind == "turn_close"
    operation, bound_ticket, bound_obligation = g.initiative_transition(
        transition_request(announced, closed, rt.handle(714)))
    assert operation == "advance" and bound_ticket == ticket and bound_obligation == obligation


def test_initiative_transition_refuses_turn_rows_through_failure_and_mismatched_bindings() -> None:
    state = rt.qualified(1)
    ticket = state.ticket(rt.handle(1))
    assert ticket.base is not None
    confirmed = r.confirm_tracked_turn(state, ticket.handle, "task", "main", ticket.current_head,
                                       ticket.base, rt.digest(50), now=1000)
    assert confirmed.action is not None and confirmed.action.kind == "turn_confirm"
    assert confirmed.action.args[1] == confirmed.turns[0]
    request = transition_request(state, confirmed, rt.handle(715))
    forged = forged_request(request, "failure",
                            (ticket.handle, confirmed.turns[0], "confirm"))
    with pytest.raises(c.Unavailable, match="^initiative_local_operation_unqualified$"):
        g.initiative_transition(forged)
    wrong_handle = forged_request(request, "turn_confirm", (rt.handle(2), confirmed.turns[0]))
    with pytest.raises(c.Unavailable, match="^initiative_local_operation_unqualified$"):
        g.initiative_transition(wrong_handle)
    wrong_turn = r.replace(confirmed.turns[0], handle=rt.handle(2))
    mismatched = forged_request(request, "turn_confirm", (ticket.handle, wrong_turn))
    with pytest.raises(c.Unavailable, match="^initiative_local_operation_unqualified$"):
        g.initiative_transition(mismatched)


def test_initiative_transition_claims_and_releases_without_active_ticket_subject() -> None:
    state = rt.qualified(1)
    owner, repository = rt.digest(51), "example/repo"
    refs = ("refs/heads/main", "refs/heads/task")
    claimed = r.claim_exclusion(state, owner, repository, refs)
    assert g.initiative_transition(transition_request(state, claimed, rt.handle(716))) == (
        "advance", None, None)
    released = r.release_exclusion(claimed, owner, repository, refs)
    assert g.initiative_transition(transition_request(claimed, released, rt.handle(717))) == (
        "advance", None, None)


@pytest.mark.parametrize("kind", ["unknown_kind", "", "operator", "reject"])
def test_initiative_transition_refuses_unknown_action_kind_before_append(kind: str) -> None:
    request = transition_request(rt.empty(), r.claim_exclusion(
        rt.empty(), rt.digest(50), "example/repo", ("refs/heads/main", "refs/heads/other")))
    with pytest.raises(c.Unavailable, match="^initiative_local_operation_unqualified$"):
        g.initiative_transition(forged_request(request, kind, ()))


@pytest.mark.parametrize("kind", ["push_checks", "completion"])
def test_initiative_transition_refuses_mismatched_completion_digest_bindings(kind: str) -> None:
    _state, _reserved, delivered, _ticket, delivery = delivered_runtime()
    pushed = r.record_push_checks(delivered, rt.handle(1), c.identity(delivery), rt.digest(71))
    if kind == "push_checks":
        request = transition_request(delivered, pushed, rt.handle(704))
        action = request.state.action
        assert action is not None
        tampered = forged_request(request, kind, (action.args[0], rt.digest(99), action.args[2]))
    else:
        completed = r.record_completion(pushed, rt.handle(1), c.identity(delivery),
                                        rt.digest(71), rt.digest(72))
        request = transition_request(pushed, completed, rt.handle(705))
        action = request.state.action
        assert action is not None
        tampered = forged_request(request, kind, (action.args[0], action.args[1],
                                                  rt.digest(98), action.args[3]))
    with pytest.raises(c.Unavailable, match="^initiative_local_operation_unqualified$"):
        g.initiative_transition(tampered)


def test_initiative_transition_refuses_completion_without_recorded_push_checks() -> None:
    _state, _reserved, delivered, _ticket, delivery = delivered_runtime()
    pushed = r.record_push_checks(delivered, rt.handle(1), c.identity(delivery), rt.digest(71))
    completed = r.record_completion(pushed, rt.handle(1), c.identity(delivery),
                                    rt.digest(71), rt.digest(72))
    request = transition_request(pushed, completed, rt.handle(705))
    without_push = r.replace(pushed.target, completions=())
    tampered = cast(r.AppendRequest, SimpleNamespace(
        state=request.state,
        before=r.replace(request.before, target=without_push),
        parents=request.parents))
    with pytest.raises(c.Unavailable, match="^initiative_local_operation_unqualified$"):
        g.initiative_transition(tampered)


def test_initiative_transition_refuses_supersede_with_changed_inherited_binding() -> None:
    failed = r.record_failure(rt.qualified(1), rt.handle(1), 1, rt.digest(99))
    owned = r.reserve_repair(failed, rt.handle(101), rt.handle(1), rt.digest(700))
    replacement = rt.requested(3, rt.handle(101), rt.handle(1))
    replacement = r.replace(replacement, source=r.replace(replacement.source, pr_number=1))
    superseded = r.supersede(owned, rt.handle(101), rt.handle(1), replacement,
                             rt.admission(replacement), rt.digest(700))
    request = transition_request(owned, superseded, rt.handle(707))
    action = request.state.action
    assert action is not None
    changed = r.replace(replacement, delivery_mode="admin")
    tampered = forged_request(request, "supersede", (action.args[0], action.args[1],
                                                      changed, action.args[3], action.args[4]))
    with pytest.raises(c.Unavailable, match="^initiative_local_operation_unqualified$"):
        g.initiative_transition(tampered)


class PushTransport:
    """Controlled GitHub transport for the production GitHub push-check observer."""

    def __init__(self, merge_oid: str, workflow: bytes) -> None:
        self.merge_oid = merge_oid
        self.workflow = workflow
        self.calls: list[tuple[str, str, dict[str, object] | None]] = []
        self.run_status = "completed"
        self.run_conclusion: object = "success"
        self.check_app = 15368
        self.check_conclusion = "success"
        self.run_attempt = 2
        self.run_missing = False
        self.run_read_error: int | None = None
        self.repository_id = 51
        self.full_name = "example/repo"
        self.root_tree = number_oid(401)
        self.github_tree = number_oid(402)
        self.workflows_tree = number_oid(403)
        self.blob = number_oid(404)

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        self.calls.append((method, path, body))
        if method != "GET" or body is not None:
            raise AssertionError((method, path, body))
        base = "repos/example/repo/"
        if path == base + "git/commits/" + self.merge_oid:
            return {"sha": self.merge_oid, "tree": {"sha": self.root_tree},
                    "parents": [{"sha": number_oid(1)}, {"sha": number_oid(10)}]}
        if path == base + "git/trees/" + self.root_tree:
            return {"sha": self.root_tree, "truncated": False,
                    "tree": [{"path": ".github", "mode": "040000", "type": "tree", "sha": self.github_tree}]}
        if path == base + "git/trees/" + self.github_tree:
            return {"sha": self.github_tree, "truncated": False,
                    "tree": [{"path": "workflows", "mode": "040000", "type": "tree", "sha": self.workflows_tree}]}
        if path == base + "git/trees/" + self.workflows_tree:
            return {"sha": self.workflows_tree, "truncated": False,
                    "tree": [{"path": "push.yml", "mode": "100644", "type": "blob", "sha": self.blob}]}
        if path == base + "git/blobs/" + self.blob:
            return {"sha": self.blob, "size": len(self.workflow), "encoding": "base64",
                    "content": base64.b64encode(self.workflow).decode()}
        if path.startswith(base + "actions/workflows/61/runs?"):
            if self.run_missing:
                return {"total_count": 0, "workflow_runs": []}
            return {"total_count": 1, "workflow_runs": [self.run()]}
        if path == base + "actions/runs/71":
            if self.run_read_error is not None:
                raise g.ApiFailure(self.run_read_error)
            return self.run()
        if path.startswith(base + f"actions/runs/71/attempts/{self.run_attempt}/jobs?"):
            return {"total_count": 1, "jobs": [self.job()]}
        if path.startswith(base + "commits/" + self.merge_oid + "/check-runs?filter=latest"):
            return {"total_count": 1, "check_runs": [self.check()]}
        raise AssertionError(path)

    def archive(self, path: str) -> bytes:
        raise AssertionError(path)

    def run(self) -> dict[str, object]:
        return {"id": 71, "run_attempt": self.run_attempt, "workflow_id": 61,
                "path": ".github/workflows/push.yml", "event": "push",
                "head_sha": self.merge_oid, "check_suite_id": 91,
                "status": self.run_status, "conclusion": self.run_conclusion,
                "repository": {"id": self.repository_id, "full_name": self.full_name}}

    def job(self) -> dict[str, object]:
        return {"id": 888, "name": "push_required", "run_id": 71,
                "run_attempt": self.run_attempt, "head_sha": self.merge_oid,
                "status": "completed", "conclusion": "success",
                "check_run_url": "https://api.github.com/repos/example/repo/check-runs/81"}

    def check(self) -> dict[str, object]:
        return {"id": 81, "name": "push_required", "app": {"id": self.check_app},
                "status": "completed", "conclusion": self.check_conclusion,
                "head_sha": self.merge_oid, "check_suite": {"id": 91}}


def push_check_plan() -> g.CheckPlan:
    binding = g.CheckBinding("push_required", 15368, 61, ".github/workflows/push.yml", "push")
    receipt = g.ReceiptBinding("push-evidence-{attempt}", "result.json",
        (g.IdentityField(("tested",), "tested_oid"), g.IdentityField(("run",), "run_id"),
         g.IdentityField(("attempt",), "attempt")))
    return g.CheckPlan((g.Producer(binding, hashlib.sha256(b"push workflow").hexdigest(), receipt),))


def push_subject() -> tuple[g.GitHub, PushTransport, r.Ticket, r.Delivery]:
    _state, _reserved, _delivered, ticket, delivery = delivered_runtime()
    transport = PushTransport(delivery.merge_oid, b"push workflow")
    enrolled = g.Enrollment("example/repo", 51, "main", "integration-state", number_oid(900),
                            "d" * 64, (7,), (44,), enabled=True)
    api = g.GitHub(transport, enrolled, plan=push_check_plan())
    return api, transport, ticket, delivery


def test_real_github_observes_configured_push_checks_on_exact_merge_commit() -> None:
    api, transport, ticket, delivery = push_subject()
    checks = api.observe_push_checks(ticket, delivery)
    assert g._digest(checks) == checks
    assert api.observe_push_checks(ticket, delivery) == checks
    assert ("GET", "repos/example/repo/git/commits/" + delivery.merge_oid, None) in transport.calls
    assert any(path.startswith("repos/example/repo/actions/workflows/61/runs?head_sha="
                               + delivery.merge_oid) for _method, path, _body in transport.calls)
    transport.run_attempt = 3
    assert api.observe_push_checks(ticket, delivery) != checks


def test_real_github_push_checks_pending_and_failed_are_distinct() -> None:
    api, transport, ticket, delivery = push_subject()
    transport.run_status = "in_progress"
    transport.run_conclusion = None
    with pytest.raises(g.PushChecksPending) as pending:
        api.observe_push_checks(ticket, delivery)
    assert pending.value.context == "push_required" and pending.value.run_id == 71
    transport.run_status = "completed"
    transport.run_conclusion = "failure"
    with pytest.raises(g.FailedChecks):
        api.observe_push_checks(ticket, delivery)
    transport.run_conclusion = "success"
    transport.check_app = 99
    with pytest.raises(g.FailedChecks):
        api.observe_push_checks(ticket, delivery)


def test_real_github_refuses_zero_push_producers_in_observation_and_preflight() -> None:
    _state, _reserved, delivered, ticket, delivery = delivered_runtime()
    transport = PushTransport(delivery.merge_oid, b"push workflow")
    enrolled = g.Enrollment("example/repo", 51, "main", "integration-state", number_oid(900),
                            "d" * 64, (7,), (44,), enabled=True)
    api = g.GitHub(transport, enrolled, plan=g.CheckPlan((ordinary_check_plan().producers[0],)))
    with pytest.raises(c.Unavailable, match="^native_push_checks_unenrolled$"):
        api.observe_push_checks(ticket, delivery)
    assert not any("actions/workflows/61/runs" in path for _method, path, _body in transport.calls)

    preflight, preflight_ticket, qualification = production_preflight_adapter(
        production_preflight_routes())
    preflight.plan = g.CheckPlan((ordinary_check_plan().producers[0],))
    assert preflight_ticket.candidate is not None
    with pytest.raises(c.Unavailable, match="^native_push_checks_unenrolled$"):
        preflight._merge_preflight(preflight_ticket, preflight_ticket.candidate, qualification)


@pytest.mark.parametrize("defect", ["run_missing", "run_read_error"])
def test_real_github_push_check_transient_read_problems_raise_pending(defect: str) -> None:
    api, transport, ticket, delivery = push_subject()
    if defect == "run_missing":
        transport.run_missing = True
    else:
        transport.run_read_error = 503
    with pytest.raises(g.PushChecksPending):
        api.observe_push_checks(ticket, delivery)


@pytest.mark.parametrize("failure_kind", ["cancelled", "check_cancelled"])
def test_real_github_push_check_definite_failures_raise_failed_checks(failure_kind: str) -> None:
    api, transport, ticket, delivery = push_subject()
    if failure_kind == "cancelled":
        transport.run_conclusion = "cancelled"
    else:
        transport.check_conclusion = "cancelled"
    with pytest.raises(g.FailedChecks):
        api.observe_push_checks(ticket, delivery)


def test_real_github_record_completion_is_immutable_digest_bound_to_checks() -> None:
    api, _transport, ticket, delivery = push_subject()
    checks = api.observe_push_checks(ticket, delivery)
    receipt = api.record_completion(ticket, delivery, checks)
    assert g._digest(receipt) == receipt
    assert api.record_completion(ticket, delivery, checks) == receipt
    assert api.record_completion(ticket, delivery, rt.digest(99)) != receipt
    wrong_merge = rt.oid(104)
    wrong = r.Delivery(delivery.operation_id, delivery.invocation, delivery.candidate_digest,
                       delivery.projection_digest, delivery.pr_number, wrong_merge,
                       (*delivery.mapping[:-1], c.CommitPair(delivery.mapping[-1].original, wrong_merge)),
                       delivery.receipt_digest)
    with pytest.raises(c.Conflict, match="^completion_binding$"):
        api.record_completion(ticket, wrong, checks)


def test_real_github_closed_unmerged_pr_is_authoritative_no_effect_for_reconcile() -> None:
    # Reconcile may report NoEffect only for definite proof; a closed unmerged PR
    # proves the coalesced merge never landed.
    state, ticket, api = ordinary_state()
    assert ticket.reservation is not None
    state = r.mark_uncertain(state, ticket.handle, ticket.generation, ticket.reservation.operation_id)
    current = state.ticket(ticket.handle)
    assert current.reservation is not None
    api.state = state
    api.pull_value.update(state="closed", merged=False, merged_at=None, merge_commit_sha=None)
    proof = api.reconcile(current, current.reservation)
    assert isinstance(proof, r.NoEffect)
    assert proof.operation_id == current.reservation.operation_id
    assert proof.invocation == current.reservation.invocation
    assert proof.subject_digest == current.reservation.subject_digest


class TreeStore:
    """Minimal controlled GitHub git-data object store for production route tests."""

    def __init__(self) -> None:
        self.commits: dict[str, dict[str, object]] = {}
        self.trees: dict[str, list[dict[str, object]]] = {}
        self.blobs: dict[str, bytes] = {}

    def commit(self, commit_oid: str, parents: tuple[str, ...], files: dict[str, bytes],
               tree_oid: str | None = None) -> None:
        def build(paths: dict[tuple[str, ...], bytes], names: tuple[str, ...], root: bool = False) -> str:
            if root and tree_oid:
                tree_id = tree_oid
            else:
                hasher = hashlib.sha1(repr(names).encode())
                for path, data in sorted(paths.items()):
                    hasher.update(repr(path).encode()); hasher.update(data)
                tree_id = hasher.hexdigest()
            entries: list[dict[str, object]] = []
            for name in sorted({path[0] for path in paths}):
                child = {path[1:]: data for path, data in paths.items() if path[0] == name}
                if child.get(()) is not None:
                    blob = child.pop(())
                    blob_id = hashlib.sha1(blob).hexdigest()
                    self.blobs[blob_id] = blob
                    entries.append({"path": name, "mode": "100644", "type": "blob", "sha": blob_id})
                else:
                    sub = build(child, (*names, name))
                    entries.append({"path": name, "mode": "040000", "type": "tree", "sha": sub})
            self.trees[tree_id] = entries
            return tree_id
        grouped = {tuple(path.split("/")): data for path, data in files.items()}
        actual_tree = build(grouped, (), True)
        self.commits[commit_oid] = {"sha": commit_oid, "tree": {"sha": actual_tree},
                                    "parents": [{"sha": parent} for parent in parents]}


class ProductionMergeTransport:
    def __init__(self, config: h.HostedConfig, state: r.RuntimeSnapshot, policy_raw: bytes) -> None:
        self.config = config
        self.calls: list[tuple[str, str, dict[str, object] | None]] = []
        self.default = number_oid(1)
        self.merge_body: dict[str, object] | None = None
        self.objects = TreeStore()
        workflow = b"trusted workflow"
        files = {".github/integration.json": policy_raw, ".github/workflows/test.yml": workflow}
        self.objects.commit(number_oid(1), (), {".github/integration.json": policy_raw})
        self.objects.commit(number_oid(10), (number_oid(1),), files)
        self.objects.commit(number_oid(11), (number_oid(1), number_oid(10)), files,
                            tree_oid=number_oid(21))
        self.objects.commit(number_oid(30), (number_oid(1), number_oid(10)), files,
                            tree_oid=number_oid(21))
        records = {"integration/v2/target.json": r.encode(state.target)}
        records.update({f"integration/v2/tickets/{row.handle}.json": r.encode(row) for row in state.tickets})
        records.update({f"integration/v2/obligations/{row.handle}.json": r.encode(row) for row in state.obligations})
        records.update({f"integration/v2/archive/tickets/{row.ticket.handle}.json": r.encode(row)
                        for row in state.archives})
        records.update({f"integration/v2/turns/{row.handle}.json": r.encode(row) for row in state.turns})
        self.objects.commit(number_oid(900), (), {})
        self.objects.commit(number_oid(901), (number_oid(900),), records)
        self.pull: dict[str, object] = {
            "number": 5, "node_id": "PR_fixture", "state": "open", "draft": False,
            "merged": False, "merged_at": None, "merge_commit_sha": number_oid(11),
            "head": {"sha": number_oid(10), "ref": "task", "repo": {"id": 51, "full_name": "example/repo"}},
            "base": {"sha": number_oid(1), "ref": "main", "repo": {"id": 51, "full_name": "example/repo"}},
        }
        self.check, self.job, self.run = native_check()
        self.run["repository"] = {"id": 51, "full_name": "example/repo"}
        self.run["path"] = ".github/workflows/test.yml"
        self.job["run_attempt"] = 2
        self.run["run_attempt"] = 2
        for value in (self.check, self.job):
            value["name"] = "test (3.14)"
        self.data = archive(b'{"tested":"' + number_oid(11).encode() + b'","run":71,"attempt":2,"complete":true}')
        self.routes = production_preflight_routes(allow_merge_commit=True)
        self.routes.pop(("GET", "repos/example/repo/pulls/5"))
        self.routes.pop(("GET", "repos/example/repo/git/ref/heads/main"))

    def archive(self, path: str) -> bytes:
        self.calls.append(("ARCHIVE", path, None))
        assert path == "repos/example/repo/actions/artifacts/101/zip"
        return self.data

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        self.calls.append((method, path, body))
        base = "repos/example/repo/"
        if (method, path) in self.routes:
            value = self.routes[(method, path)]
            if isinstance(value, Exception):
                raise value
            return value
        if method == "GET" and path == base + "pulls/5":
            return dict(self.pull)
        if method == "GET" and path == base + "git/ref/heads/main":
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": self.default}}
        if method == "GET" and path == base + "git/ref/heads/integration-state":
            return {"ref": "refs/heads/integration-state",
                    "object": {"type": "commit", "sha": number_oid(901)}}
        prefix = base + "git/commits/"
        if method == "GET" and path.startswith(prefix):
            commit_id = path[len(prefix):]
            if commit_id not in self.objects.commits:
                raise g.ApiFailure(404)
            return self.objects.commits[commit_id]
        prefix = base + "git/trees/"
        if method == "GET" and path.startswith(prefix):
            tree_id = path[len(prefix):]
            if tree_id not in self.objects.trees:
                raise g.ApiFailure(404)
            return {"sha": tree_id, "truncated": False, "tree": self.objects.trees[tree_id]}
        prefix = base + "git/blobs/"
        if method == "GET" and path.startswith(prefix):
            blob_id = path[len(prefix):]
            if blob_id not in self.objects.blobs:
                raise g.ApiFailure(404)
            content = self.objects.blobs[blob_id]
            return {"sha": blob_id, "size": len(content), "encoding": "base64",
                    "content": base64.b64encode(content).decode()}
        if method == "GET" and path == base + "compare/" + number_oid(1) + "..." + number_oid(10):
            return {"merge_base_commit": {"sha": number_oid(1)}}
        if method == "GET" and path.startswith(base + "commits/" + number_oid(10) + "/check-runs?filter=latest"):
            return {"total_count": 1, "check_runs": [self.check]}
        if method == "GET" and path.startswith(base + "commits/" + number_oid(11) + "/check-runs?filter=latest"):
            return {"total_count": 1, "check_runs": [self.check]}
        if method == "GET" and path.startswith(base + "actions/workflows/61/runs?"):
            return {"total_count": 1, "workflow_runs": [self.run]}
        if method == "GET" and path == base + "actions/runs/71":
            return self.run
        if method == "GET" and path.startswith(base + "actions/runs/71/attempts/2/jobs?"):
            return {"total_count": 1, "jobs": [self.job]}
        if method == "GET" and path.startswith(base + "actions/runs/71/artifacts?"):
            return {"total_count": 1, "artifacts": [artifact(self.data)]}
        if method == "GET" and path.startswith(base + "commits/" + number_oid(30) + "/pulls"):
            return [{"number": 5, "state": "closed", "merged_at": "2026-11-11T02:00:00Z",
                     "html_url": "https://github.com/example/repo/pull/5",
                     "base": {"repo": {"full_name": "example/repo"}}}]
        if method == "POST" and path == "graphql" and body is not None and "reviewDecision" in str(body.get("query")):
            return {"data": {"repository": {"pullRequest": {"id": "PR_fixture",
                "headRefOid": number_oid(10), "baseRefOid": number_oid(1),
                "reviewDecision": None, "mergeStateStatus": "CLEAN"}}}}
        if method == "PUT" and path == base + "pulls/5/merge":
            self.merge_body = body
            self.pull.update(merged=True, state="closed", merged_at="2026-11-11T02:00:00Z",
                             merge_commit_sha=number_oid(30))
            self.default = number_oid(30)
            return {"merged": True, "sha": number_oid(30)}
        raise AssertionError((method, path, body))


def production_merge_subject() -> tuple[g.GitHub, ProductionMergeTransport, r.Ticket, r.NativeReservation, h.HostedConfig]:
    plan = ordinary_check_plan()
    main_classic = classic()
    main_classic["required_status_checks"] = {
        "strict": True, "checks": [{"context": "test (3.14)", "app_id": 15368}]}
    target = g.verify_target_policy(main_classic, ())
    control = g.verify_control_policy((), (g.ControlActor("User", 7), g.ControlActor("Integration", 44)),
                                      admin_ids=(7,), classic=control_classic())
    fingerprint = g.native_guard_digest(g._hash({"guards": target.digest, "codeql_setup": None}), control)
    pre_enrollment = g.Enrollment("example/repo", 51, "main", "integration-state", number_oid(900),
                                  "0" * 64, (7,), (44,), True, False, fingerprint)
    pre_config = h.HostedConfig(True, pre_enrollment, plan, 80, ".github/workflows/coordinate.yml",
                                number_oid(700), number_oid(701), "example/shared", "coordinate", (7,))
    policy_digest = h.policy_identity(pre_config)
    config = r.replace(pre_config, enrollment=r.replace(pre_enrollment, policy_digest=policy_digest))
    raw_policy = c._canonical(h._config_data(config))
    source = source_series()
    ticket = r.Ticket("1" * 32, "2" * 32, source, "3" * 64)
    state = r.RuntimeSnapshot(r.Target("example/repo", "main", number_oid(900), policy_digest), (), ())
    state = r.admit_authenticated(state, ticket,
        r.Obligation(ticket.obligation_handle, ticket.handle, "4" * 64),
        c.Admission(c.identity(source), ticket.requester_digest, policy_digest, "5" * 64))
    state = r.claim(state, ticket.handle, number_oid(1), plan.digest)
    projection = r.Projection(c.identity(source), number_oid(1), number_oid(10),
                              (c.CommitPair(number_oid(10), number_oid(10)),), "f" * 64)
    state = r.bind_projection(state, ticket.handle, 1, projection)
    candidate = r.Candidate(1, c.identity(source), c.identity(projection), number_oid(10), number_oid(1),
                            number_oid(11), (number_oid(1), number_oid(10)), number_oid(21),
                            plan.digest, policy_digest)
    state = r.bind_candidate(state, ticket.handle, 1, candidate)
    confirmed_ticket = state.ticket(ticket.handle)
    assert confirmed_ticket.base is not None
    # A real hold is open now; the fence checks its expiry against the wall clock.
    state = r.confirm_tracked_turn(state, ticket.handle, "task", "main", confirmed_ticket.current_head,
                                   confirmed_ticket.base, "6" * 64, now=int(time.time()))
    qualification = c.Qualification(c.identity(candidate), plan.digest, policy_digest, "e" * 64,
                                    (c.Evidence("check", 15368, 81, 2, number_oid(11), "a" * 64),))
    invocation = r.Invocation(1001, 2, "7" * 32, "8" * 64)
    state = r.reserve_native(state, ticket.handle, 1, "merge", "a" * 32, invocation,
                             qualification=qualification, now=1100)
    active = state.ticket(ticket.handle)
    assert active.reservation is not None
    transport = ProductionMergeTransport(config, state, raw_policy)

    class ChainProof(MemoryProof):
        def excludes_root(self, root: str, heads: tuple[str, ...]) -> bool:
            ancestors = {(number_oid(10), number_oid(901)), (number_oid(900), number_oid(901))}
            return not any((root, head) in ancestors or root == head for head in heads)

    assert config.enrollment is not None
    api = g.GitHub(transport, config.enrollment, ChainProof(), plan,
                   policy_path=".github/integration.json")
    return api, transport, active, active.reservation, config


def test_production_github_merge_end_to_end_records_delivery_without_tested_ref() -> None:
    api, transport, ticket, reservation, _config = production_merge_subject()
    delivery = api.merge(ticket, reservation)
    assert transport.merge_body == {"sha": number_oid(10), "merge_method": "merge"}
    assert delivery.merge_oid == number_oid(30)
    assert delivery.mapping == (c.CommitPair(number_oid(10), number_oid(30)),)
    merge_index = next(index for index, call in enumerate(transport.calls)
                       if call[0] == "PUT" and call[1].endswith("/pulls/5/merge"))
    assert not any(method == "GET" and path.endswith("/git/commits/" + number_oid(11))
                   for method, path, _body in transport.calls[merge_index:])


def test_controller_run_treats_native_http_405_rejection_as_no_effect_refusal() -> None:
    from test_integration_controller import FakeAdapter, run as controller_run
    class Reject405(FakeAdapter):
        def merge(self, ticket: r.Ticket, reservation: r.NativeReservation) -> r.Delivery:
            self.merges += 1
            raise g.NativeRejection(rt.digest(95), "native_http_405")
    adapter = Reject405()
    report = controller_run(adapter)
    # The definite refusal keeps its own reason all the way to the report.
    assert report.status == "repair_pending" and report.detail == "native_http_405"
    assert adapter.merges == 1
    kinds = [write.state.action.kind for write in adapter.writes if write.state.action is not None]
    assert "native_rejected" in kinds
    assert not any(kind in {"uncertain", "native_rejected_retry"} for kind in kinds)


class DefectivePush(PushTransport):
    """A completed main push run whose evidence can never qualify this merge commit."""

    def __init__(self, merge_oid: str, workflow: bytes, defect: str) -> None:
        super().__init__(merge_oid, workflow)
        self.defect = defect

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        if self.defect == "job_missing" and "/jobs?" in path:
            self.calls.append((method, path, body))
            return {"total_count": 0, "jobs": []}
        return super().request(method, path, body)

    def run(self) -> dict[str, object]:
        value = super().run()
        if self.defect == "workflow_path":
            value["path"] = ".github/workflows/unrelated.yml"
        return value


@pytest.mark.parametrize(("defect", "reason"), [
    ("workflow_source", "native_push_workflow_source_changed"),
    ("workflow_path", "native_push_workflow_unbound"),
    ("job_missing", "native_push_job_missing_or_ambiguous"),
])
def test_real_github_push_check_definite_conditions_never_read_as_pending(defect: str, reason: str) -> None:
    _state, _reserved, _delivered, ticket, delivery = delivered_runtime()
    transport = DefectivePush(delivery.merge_oid,
                              b"unrelated workflow" if defect == "workflow_source" else b"push workflow", defect)
    enrolled = g.Enrollment("example/repo", 51, "main", "integration-state", number_oid(900),
                            "d" * 64, (7,), (44,), enabled=True)
    api = g.GitHub(transport, enrolled, plan=push_check_plan())
    with pytest.raises(g.FailedChecks) as failed:
        api.observe_push_checks(ticket, delivery)
    # Waiting cannot change an immutable run, workflow or job list: the reason is kept, not dropped.
    assert failed.value.reason == reason
    # The refusal follows real reads of this merge commit's run.
    assert any("actions/runs/71" in path for _method, path, _body in transport.calls)


def open_turn_blob(transport: ProductionMergeTransport) -> str:
    return next(name for name, raw in transport.objects.blobs.items() if b'"state":"refreshing"' in raw)


def test_production_merge_fence_refuses_a_turn_that_is_not_open_at_the_current_tip() -> None:
    api, transport, ticket, reservation, _config = production_merge_subject()
    key = open_turn_blob(transport)
    turn = r.decode("tracked_turn", transport.objects.blobs[key])
    assert isinstance(turn, r.TrackedTurn) and turn.handle == ticket.handle
    transport.objects.blobs[key] = r.encode(r.replace(turn, state="hold released", updated_at=turn.updated_at))
    with pytest.raises(g.NativeRejection) as rejected:
        api.merge(ticket, reservation)
    assert rejected.value.reason == "tracked_turn_closed"
    assert transport.merge_body is None


def test_production_merge_fence_refuses_an_expired_turn_before_the_native_call(
        monkeypatch: pytest.MonkeyPatch) -> None:
    api, transport, ticket, reservation, _config = production_merge_subject()
    turn = r.decode("tracked_turn", transport.objects.blobs[open_turn_blob(transport)])
    assert isinstance(turn, r.TrackedTurn)
    monkeypatch.setattr(g.time, "time", lambda: turn.expires_at)
    with pytest.raises(g.NativeRejection) as rejected:
        api.merge(ticket, reservation)
    assert rejected.value.reason == "tracked_turn_expired"
    assert transport.merge_body is None


class GitLedger:
    """One real Git object database: the ledger's commits, trees, blobs and every appended state."""

    def __init__(self, repo: Path, scratch: Path) -> None:
        self.repo, self.scratch, self.appends = repo, scratch, 0

    def git(self, *args: str, data: bytes | None = None, index: Path | None = None) -> bytes:
        env = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
               "GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_NAME": "Fixture",
               "GIT_COMMITTER_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_DATE": "1700000000 +0000"}
        if index is not None:
            env["GIT_INDEX_FILE"] = str(index)
        result = subprocess.run(["git", "-C", str(self.repo), *args], input=data, env=env, capture_output=True)
        assert result.returncode == 0, (args, result.stderr.decode())
        return result.stdout

    def text(self, *args: str, data: bytes | None = None, index: Path | None = None) -> str:
        return self.git(*args, data=data, index=index).decode().strip()

    def commit(self, commit_oid: str) -> tuple[str, tuple[str, ...]]:
        fields = self.text("show", "-s", "--format=%T %P", commit_oid).split()
        return fields[0], tuple(fields[1:])

    def tree(self, tree_oid: str) -> list[tuple[str, str, str, str]]:
        rows: list[tuple[str, str, str, str]] = []
        for line in self.text("ls-tree", tree_oid).splitlines():
            metadata, name = line.split("\t", 1)
            mode, kind, sha = metadata.split()
            rows.append((mode, kind, sha, name))
        return rows

    def blob_bytes(self, blob_oid: str) -> bytes:
        return self.git("cat-file", "blob", blob_oid)

    def commit_tree(self, tree_oid: str, parents: tuple[str, ...], message: str) -> str:
        arguments = ["commit-tree", tree_oid]
        for parent in parents:
            arguments += ["-p", parent]
        return self.text(*arguments, data=(message + "\n").encode())

    def build_tree(self, base_tree: str, additions: dict[str, bytes], deletions: tuple[str, ...]) -> str:
        """Write one tree through a private index; no worktree index or file is touched."""
        self.appends += 1
        index = self.scratch / f"ledger-index-{self.appends}"
        self.git("read-tree", base_tree, index=index)
        for path, raw in additions.items():
            blob = self.text("hash-object", "-w", "--stdin", data=raw)
            self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", index=index)
        for path in deletions:
            self.git("update-index", "--force-remove", path, index=index)
        return self.text("write-tree", index=index)

    def append(self, parent: str, additions: dict[str, bytes], deletions: tuple[str, ...],
               parents: tuple[str, ...]) -> str:
        return self.commit_tree(self.build_tree(self.commit(parent)[0], additions, deletions), parents,
                                "chore(integration): append state")


class ManagedLedgerTransport:
    """Fake GitHub whose control branch, default branch and pull request are real Git objects.

    The coordinator reads ledger state only through these routes and appends it only
    through the Git mutations they expose, so no test ever writes a ledger row itself.
    Object ids are always the real ones; the enrolled policy and both workflow files are
    listed under `.github` of each default-branch tree, as a committed enrollment would be.
    """

    def __init__(self, ledger: GitLedger, target: r.Target, *, root: str, repository: str, actor: int,
                 number: int, head_ref: str, base: str, head: str, tested: str, merge: str,
                 control: str, policy: bytes, merged_at: str = "2026-11-11T02:00:00Z",
                 state: r.RuntimeSnapshot | None = None) -> None:
        self.ledger, self.repository, self.actor = ledger, repository, actor
        self.base, self.head, self.tested, self.merge = base, head, tested, merge
        self.number, self.control = number, control
        self.prefix = f"repos/{repository}/"
        self.repo = {"id": 51, "full_name": repository}
        self.calls: list[tuple[str, str, dict[str, object] | None]] = []
        self.merges = 0
        self.push_status: object = "in_progress"
        self.push_conclusion: object = None
        self.merged_at = merged_at
        self.control_commits = {root}
        self.roots: set[str] = set()
        self.extra_trees: dict[str, list[dict[str, object]]] = {}
        self.extra_blobs: dict[str, bytes] = {}
        self.enrolled = {".github/integration.json": policy,
                         ".github/workflows/test.yml": b"trusted workflow",
                         ".github/workflows/push.yml": b"push workflow"}
        # The ledger starts at its genesis target below an orphan root, as a real control branch does.
        self.control_tip = ledger.append(root, self._records(target), (), (root,))
        self.control_commits.add(self.control_tip)
        self.main = base
        if state is not None:
            self.record_history(state)
        self.pull: dict[str, object] = {
            "number": number, "node_id": "PR_" + str(number), "state": "open", "draft": False,
            "merged": False, "merged_at": None, "merge_commit_sha": tested,
            "head": {"sha": head, "ref": head_ref, "repo": dict(self.repo)},
            "base": {"sha": base, "ref": "main", "repo": dict(self.repo)}}
        self.check, self.job, self.run = native_check()
        self.job["id"] = 888
        for value in (self.check, self.job):
            value.update(name="test (3.14)", head_sha=head)
        self.job["check_run_url"] = f"https://api.github.com/{self.prefix}check-runs/81"
        self.run.update(head_sha=head, repository=dict(self.repo), path=".github/workflows/test.yml",
                        pull_requests=[{"number": number}])
        self.data = archive(b'{"tested":"' + tested.encode() + b'","run":71,"attempt":2,"complete":true}')
        protection = classic()
        protection["required_status_checks"] = {"strict": True,
            "checks": [{"context": "test (3.14)", "app_id": 15368}]}
        self.routes: dict[tuple[str, str], object] = {
            ("GET", self.prefix + "branches/main/protection"): protection,
            ("GET", self.prefix + "rules/branches/main?per_page=100&page=1"): [],
            ("GET", self.prefix + f"branches/{control}/protection"): control_classic(),
            ("GET", self.prefix + f"rules/branches/{control}?per_page=100&page=1"): [],
            ("GET", self.prefix + "collaborators?affiliation=all&per_page=100&page=1"): [
                {"id": 7, "permissions": {"admin": True}}],
            ("GET", self.prefix + "code-scanning/default-setup"): g.ApiFailure(404),
        }

    @staticmethod
    def _records(target: r.Target, state: r.RuntimeSnapshot | None = None) -> dict[str, bytes]:
        records = {"integration/v2/target.json": r.encode(target)}
        if state is not None:
            records.update({f"integration/v2/tickets/{row.handle}.json": r.encode(row) for row in state.tickets})
            records.update({f"integration/v2/obligations/{row.handle}.json": r.encode(row) for row in state.obligations})
            records.update({f"integration/v2/archive/tickets/{row.ticket.handle}.json": r.encode(row)
                            for row in state.archives})
            records.update({f"integration/v2/turns/{row.handle}.json": r.encode(row) for row in state.turns})
        return records

    def record_history(self, state: r.RuntimeSnapshot) -> None:
        """Append a history the production transitions reached, as the coordinator's earlier ticks did."""
        self.control_tip = self.ledger.append(self.control_tip, self._records(state.target, state), (),
                                              (self.control_tip,))
        self.control_commits.add(self.control_tip)

    def archive(self, path: str) -> bytes:
        assert path == self.prefix + "actions/artifacts/101/zip"
        return self.data

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        self.calls.append((method, path, body))
        if (method, path) in self.routes:
            answer = self.routes[(method, path)]
            if isinstance(answer, Exception):
                raise answer
            return answer
        if method == "GET" and body is None:
            return self._read(path)
        return self._write(method, path, body)

    def push_run(self) -> dict[str, object]:
        return {"id": 72, "run_attempt": 1, "workflow_id": 62, "path": ".github/workflows/push.yml",
                "event": "push", "head_sha": self.merge, "check_suite_id": 92, "status": self.push_status,
                "conclusion": self.push_conclusion, "repository": dict(self.repo)}

    def _commit(self, commit_oid: str) -> dict[str, object]:
        tree, parents = self.ledger.commit(commit_oid)
        if commit_oid not in self.control_commits:
            self.roots.add(tree)
        return {"sha": commit_oid, "tree": {"sha": tree}, "parents": [{"sha": parent} for parent in parents]}

    def _synthetic(self, kind: str, seed: str) -> str:
        """Stable id for an overlaid `.github` path; real tree and blob ids are never replaced."""
        return hashlib.sha256((kind + ":" + seed).encode()).hexdigest()[:len(seed)]

    def _listing(self, tree_oid: str) -> list[dict[str, object]]:
        """Tree entries as GitHub lists them; each default-branch root also carries the enrolled paths."""
        if tree_oid in self.extra_trees:
            return [dict(entry) for entry in self.extra_trees[tree_oid]]
        rows: list[dict[str, object]] = [
            {"path": name, "mode": mode, "type": kind, "sha": sha}
            for mode, kind, sha, name in self.ledger.tree(tree_oid)]
        if tree_oid in self.roots and not any(entry["path"] == ".github" for entry in rows):
            self.extra_trees[self._synthetic("workflows", tree_oid)] = [
                {"path": name.rsplit("/", 1)[-1], "mode": "100644", "type": "blob",
                 "sha": self._synthetic(name, tree_oid)}
                for name in self.enrolled if name.startswith(".github/workflows/")]
            self.extra_trees[self._synthetic(".github", tree_oid)] = [
                {"path": "integration.json", "mode": "100644", "type": "blob",
                 "sha": self._synthetic(".github/integration.json", tree_oid)},
                {"path": "workflows", "mode": "040000", "type": "tree",
                 "sha": self._synthetic("workflows", tree_oid)}]
            self.extra_blobs.update({self._synthetic(name, tree_oid): raw
                                     for name, raw in self.enrolled.items()})
            rows.append({"path": ".github", "mode": "040000", "type": "tree",
                         "sha": self._synthetic(".github", tree_oid)})
        return rows

    def _tree(self, tree_oid: str) -> dict[str, object]:
        return {"sha": tree_oid, "truncated": False, "tree": self._listing(tree_oid)}

    def _blob(self, blob_oid: str) -> dict[str, object]:
        raw = self.extra_blobs.get(blob_oid)
        if raw is None:
            raw = self.ledger.blob_bytes(blob_oid)
        return {"sha": blob_oid, "size": len(raw), "encoding": "base64",
                "content": base64.b64encode(raw).decode()}

    def blob_at(self, commit_oid: str, path: str) -> str | None:
        """Blob at one commit path, walking the trees the GitHub git-data API exposes."""
        tree = cast(str, cast(dict[str, object], self._commit(commit_oid)["tree"])["sha"])
        parts = path.split("/")
        for index, part in enumerate(parts):
            entries = [entry for entry in self._listing(tree) if entry["path"] == part]
            if len(entries) != 1 or (index < len(parts) - 1) != (entries[0]["type"] == "tree"):
                return None
            tree = cast(str, entries[0]["sha"])
        return tree

    def record(self, kind: str, path: str) -> r.Record | None:
        """One ledger record at the control tip; an absent path is an absent record."""
        blob = self.blob_at(self.control_tip, path)
        return None if blob is None else r.decode(kind, self.ledger.blob_bytes(blob))

    def target(self) -> r.Target:
        target = self.record("target", "integration/v2/target.json")
        assert isinstance(target, r.Target)
        return target

    def _read(self, path: str) -> object:
        prefix, merge = self.prefix, self.merge
        if path == "user":
            return {"id": self.actor, "type": "User", "login": "fixture"}
        if path == prefix.rstrip("/"):
            return {**self.repo, "default_branch": "main", "allow_merge_commit": True}
        if path == prefix + "git/ref/heads/main":
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": self.main}}
        if path == prefix + "git/ref/heads/" + self.control:
            return {"ref": "refs/heads/" + self.control, "object": {"type": "commit", "sha": self.control_tip}}
        if path == prefix + f"pulls/{self.number}":
            return dict(self.pull)
        for name, render in (("commits", self._commit), ("trees", self._tree), ("blobs", self._blob)):
            if path.startswith(prefix + "git/" + name + "/"):
                return render(path[len(prefix + "git/" + name + "/"):])
        if path.startswith(prefix + "contents/"):
            requested, _ref = path[len(prefix + "contents/"):].split("?ref=", 1)
            blob = self.blob_at(self.main, urllib.parse.unquote(requested))
            assert blob is not None
            return {**self._blob(blob), "type": "file"}
        if path == prefix + f"compare/{self.base}...{self.head}":
            return {"merge_base_commit": {"sha": self.base}}
        if any(path.startswith(prefix + f"commits/{commit}/check-runs?")
               for commit in (self.head, self.tested)):
            return {"total_count": 1, "check_runs": [self.check]}
        if path.startswith(prefix + "actions/workflows/61/runs?"):
            return {"total_count": 1, "workflow_runs": [self.run]}
        if path == prefix + "actions/runs/71":
            return dict(self.run)
        if path.startswith(prefix + "actions/runs/71/attempts/2/jobs?"):
            return {"total_count": 1, "jobs": [self.job]}
        if path.startswith(prefix + "actions/runs/71/artifacts?"):
            return {"total_count": 1, "artifacts": [{
                "id": 101, "name": "selection-attempt-2", "expired": False, "size_in_bytes": len(self.data),
                "digest": "sha256:" + hashlib.sha256(self.data).hexdigest(),
                "workflow_run": {"id": 71, "repository_id": 51, "head_sha": self.head}}]}
        if path.startswith(prefix + "actions/workflows/62/runs?"):
            return {"total_count": 1, "workflow_runs": [self.push_run()]}
        if path == prefix + "actions/runs/72":
            return self.push_run()
        if path.startswith(prefix + "actions/runs/72/attempts/1/jobs?"):
            return {"total_count": 1, "jobs": [{
                "id": 889, "name": "push_required", "run_id": 72, "run_attempt": 1, "head_sha": merge,
                "status": "completed", "conclusion": "success",
                "check_run_url": f"https://api.github.com/{prefix}check-runs/82"}]}
        if path.startswith(prefix + f"commits/{merge}/check-runs?"):
            return {"total_count": 1, "check_runs": [{
                "id": 82, "name": "push_required", "app": {"id": 15368}, "status": "completed",
                "conclusion": "success", "head_sha": merge, "check_suite": {"id": 92}}]}
        if path.startswith(prefix + "commits/") and "/pulls?" in path:
            return [{"number": self.number, "state": "closed", "merged_at": self.merged_at,
                     "html_url": f"https://github.com/{self.repository}/pull/{self.number}",
                     "base": {"repo": dict(self.repo)}}]
        raise AssertionError(path)

    @staticmethod
    def _changes(rows: list[object],
                 decode: Callable[[object], bytes | None]) -> tuple[dict[str, bytes], tuple[str, ...]]:
        additions: dict[str, bytes] = {}
        deletions: list[str] = []
        for raw in rows:
            entry = g._object(raw)
            path, content = g._text(entry.get("path")), decode(entry)
            if content is None:
                deletions.append(path)
            else:
                additions[path] = content
        return additions, tuple(deletions)

    def _append(self, body: dict[str, object]) -> dict[str, object]:
        given = g._object(g._object(body["variables"])["input"])
        expected = g._oid(given["expectedHeadOid"])
        assert expected == self.control_tip
        changes = g._object(given["fileChanges"])
        additions, _ = self._changes(g._array(changes.get("additions")), lambda entry: base64.b64decode(
            g._text(g._object(entry).get("contents"), g.MAX_JSON), validate=True))
        deletions = tuple(g._text(g._object(raw).get("path")) for raw in g._array(changes.get("deletions")))
        self.control_tip = self.ledger.append(expected, additions, deletions, (expected,))
        self.control_commits.add(self.control_tip)
        return {"data": {"createCommitOnBranch": {"commit": {"oid": self.control_tip},
                                                  "ref": {"target": {"oid": self.control_tip}}}}}

    def _write(self, method: str, path: str, body: dict[str, object] | None) -> object:
        assert body is not None
        prefix = self.prefix
        if method == "POST" and path == "graphql":
            if "createCommitOnBranch" in str(body.get("query")):
                return self._append(body)
            return {"data": {"repository": {"pullRequest": {"id": self.pull["node_id"], "headRefOid": self.head,
                "baseRefOid": self.base, "reviewDecision": None, "mergeStateStatus": "CLEAN"}}}}
        if method == "POST" and path == prefix + "git/trees":
            given = g._object(body)
            additions, deletions = self._changes(g._array(given.get("tree")), lambda entry: (
                None if g._object(entry).get("content") is None
                else g._text(g._object(entry).get("content"), g.MAX_JSON).encode()))
            return {"sha": self.ledger.build_tree(g._oid(given.get("base_tree")), additions, deletions)}
        if method == "POST" and path == prefix + "git/commits":
            given = g._object(body)
            parents = tuple(g._oid(raw) for raw in g._array(given.get("parents")))
            return {"sha": self.ledger.commit_tree(g._oid(given.get("tree")), parents,
                                                   "chore(integration): append retained state")}
        if method == "PATCH" and path == prefix + "git/refs/heads/" + self.control:
            self.control_tip = g._oid(g._object(body).get("sha"))
            self.control_commits.add(self.control_tip)
            return {"object": {"sha": self.control_tip}}
        if method == "PUT" and path == prefix + f"pulls/{self.number}/merge":
            self.merges += 1
            self.pull.update(merged=True, state="closed", merged_at=self.merged_at, merge_commit_sha=self.merge)
            self.main = self.merge
            return {"merged": True, "sha": self.merge}
        raise AssertionError((method, path))


def managed_ledger_policy(repository: str, control: str, root_oid: str, actor: int, *,
                          local: bool = True) -> tuple[h.HostedConfig, bytes]:
    """An enrolled policy whose guard digest is derived from the transport's own routes."""
    protection = classic()
    protection["required_status_checks"] = {"strict": True,
                                            "checks": [{"context": "test (3.14)", "app_id": 15368}]}
    target = g.verify_target_policy(protection, ())
    custody = g.verify_control_policy((), (g.ControlActor("User", 7), g.ControlActor("Integration", 44)),
                                      admin_ids=(7,), classic=control_classic())
    fingerprint = g.native_guard_digest(g._hash({"guards": target.digest, "codeql_setup": None}), custody)
    enrollment = g.Enrollment(repository, 51, "main", control, root_oid, "0" * 64,
                              tuple(dict.fromkeys((7, actor))), (44,), True, False, fingerprint)
    proposed = h.HostedConfig(True, enrollment, ordinary_check_plan(), 80, ".github/workflows/coordinate.yml",
                              number_oid(700), number_oid(701), "example/shared", "coordinate", (actor,),
                              initiative_local=local)
    config = r.replace(proposed, enrollment=r.replace(enrollment, policy_digest=h.policy_identity(proposed)))
    return config, c._canonical(h._config_data(config))
