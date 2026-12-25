"""Ordinary merge-commit delivery proof and historical decoding at module seams."""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys
from typing import cast

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import client, core as c, github as g, lifecycle as l, runtime as r
from integration_coordinator.gitproof import GitObjects, ProofPort
from test_integration_client import DeliveredNative, DeliveryProof, Remote, oid as number_oid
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
    for bad in (bad_tree, bad_extra):
        with pytest.raises((c.Invalid, c.Unavailable)):
            port.prove_delivery(source, projection, bad)


class OrdinaryDeliveredNative(DeliveredNative):
    def __init__(self, remote: Remote, defect: str = "") -> None:
        super().__init__(remote)
        self.merge_defect = defect

    def git_commit(self, oid: str) -> g.GitCommit:
        ticket = self.state.tickets[0]
        assert ticket.delivery is not None and ticket.candidate is not None
        if oid == ticket.candidate.tested_oid:
            tree = number_oid(21) if self.merge_defect == "tested_tree" else ticket.candidate.tree
            parents: tuple[str, ...] = (ticket.candidate.base, ticket.candidate.head)
            return g.GitCommit(oid, tree, parents)
        assert oid == ticket.delivery.merge_oid
        tree = number_oid(21) if self.merge_defect == "merge_tree" else ticket.candidate.tree
        parents = (ticket.candidate.base, ticket.candidate.head)
        if self.merge_defect == "extra_parent":
            parents = (*parents, number_oid(2))
        if self.merge_defect == "wrong_base":
            parents = (number_oid(2), ticket.candidate.head)
        return g.GitCommit(oid, tree, parents)


@pytest.mark.parametrize("defect", ["", "tested_tree", "merge_tree", "extra_parent", "wrong_base"])
def test_client_verifies_ordinary_merge_shape_tree_and_keeps_proof_binding(defect: str) -> None:
    remote = Remote()
    native = OrdinaryDeliveredNative(remote, defect)
    proof = DeliveryProof(native.state)
    local = client.LocalClient(remote, remote.local_policy(), proof)
    local._loaded = remote.config, native
    if defect:
        with pytest.raises((c.Unavailable, c.Invalid)):
            local.verify_delivered("1" * 32, "2" * 32)
    else:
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
    qualification = c.Qualification(c.identity(candidate), plan_digest, "d" * 64, "9" * 64,
                                    (c.Evidence("check", 15368, 70, 1, tested, "f" * 64),))
    invocation = r.Invocation(71, 1, "3" * 32, "a" * 64)
    state = r.reserve_native(state, ticket.handle, 1, "merge", "4" * 32, invocation,
                             qualification=qualification)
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


@pytest.mark.parametrize("defect", ["", "merge_tree", "merge_parent", "tested_tree"])
def test_lifecycle_accepts_ordinary_merge_and_keeps_historical_rebase_branch(
        objects_repo: Path, monkeypatch: pytest.MonkeyPatch, defect: str) -> None:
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
    if defect:
        with pytest.raises((ValueError, c.Invalid)):
            l.accept_verified_outcome(cast(l.Custody, store), verified, GitObjects(objects_repo),
                                      lambda *_: ticket.source.entries, "2026-11-13T01:00:00Z")
    else:
        identity = l.accept_verified_outcome(cast(l.Custody, store), verified, GitObjects(objects_repo),
                                             lambda *_: ticket.source.entries, "2026-11-13T01:00:00Z")
        outcome = store.read("outcome", identity)
        assert outcome["merge"] == merge and outcome["mapping"] == [
            {"original": head, "landed": merge}]
