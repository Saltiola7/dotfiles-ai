"""Private, owner-fenced ordinary Begin. No issuer, scheduler or public input route."""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager, ExitStack
from dataclasses import asdict, dataclass
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import stat
import tempfile
from typing import Protocol

from . import core, discovery_approval as discovery, draft_worker_batch as batch
from . import initiative_authority as authority, initiative_service as service, lifecycle as l
from .initiative_controller import ExecutionStore
from .lifecycle import digest


@dataclass(frozen=True, slots=True, repr=False)
class Request:
    schema_version: int
    reference: str
    member: str
    generation: int


class Owner(Protocol):
    """Fresh observations come from the qualified owner, never the request."""
    def decision(self, reference: str) -> object: ...
    def fence(self, request: Request) -> AbstractContextManager: ...
    def permits(self, member: dict, operation: str, before: str, after: str, changed: list[str]) -> bool: ...
    def unpublished(self, member: dict, feature: str) -> bool: ...
    def included(self, member: dict, dependency: str, target: str) -> bool: ...
    def terminal(self, member: dict, record: dict) -> bool: ...
    def no_effect(self, request: Request, event: dict) -> bool: ...


_APPROVAL = "ordinary_review"
_MEMBER = "ordinary_member"
_PROOF = "ordinary_registration"
ERRORS = (ValueError, OSError, RuntimeError, TypeError, KeyError, AttributeError, sqlite3.Error)


def _require(condition: object) -> None:
    if not condition:
        raise ValueError("ordinary_launch_binding_changed")


def _paths(values: list[str]) -> None:
    _require(isinstance(values, list) and 1 <= len(values) <= 256)
    for name in values:
        path = PurePosixPath(l.text(name, 1024))
        _require(re.fullmatch(r"[A-Za-z0-9_.+-]+(?:/[A-Za-z0-9_.+-]+)*", name)
                 and path.as_posix() == name and path.parts and ".." not in path.parts
                 and ".git" not in path.as_posix().casefold().split("/"))
    _require(len(set(values)) == len(values))


def validate_member(value: dict) -> dict:
    _require(set(value) == {"schema_version", "checkout", "arguments", "preview", "snapshot",
                            "policy", "write_set", "shared_resources", "inputs", "validation", "upstream"})
    discovery._version(value, "ordinary_member_version")
    _require(len(discovery._encoded(value)) <= l.MAX_PRIVATE_BYTES - 1024)
    scope = discovery._preview(value["preview"])
    plan = value["preview"]["plan"]
    _require(plan["base_head"] == plan["checkout"]["head"]
             and plan["integration_mode"] == ("off" if scope["delivery_intent"] == "local" else "draft_pr")
             and "stacked_on" not in plan and Path(value["checkout"]).is_absolute())
    discovery._cycle_id(plan["cycle_id"])
    core._oid(plan["base_head"])
    core._branch(plan["checkout"]["branch"])
    for identity in (value["policy"], plan["checkout"]["identity_digest"]):
        l.hex_value(identity)
    snapshot = value["snapshot"]
    # A proposal may contain many members. Each member has one root; every
    # other slice in its validated closure remains a prerequisite.
    _require(snapshot["selected"] == [scope["slice_id"]]
             and snapshot["source_commit"] == plan["source_commit"]
             and authority.same_material(snapshot, snapshot, scope["slice_id"]))
    _paths(value["write_set"])
    _paths(value["inputs"])
    resources = value["shared_resources"]
    _require(isinstance(resources, list) and len(resources) <= 256 and len(resources) == len(set(resources))
             and all(re.fullmatch(r"[a-z0-9][a-z0-9._:-]{0,127}", l.text(r)) for r in resources))
    return value


def proposal(members: list[dict]) -> dict:
    """Bound each inspectable object separately. Only the complete index is signed."""
    _require(isinstance(members, list) and 1 <= len(members) <= 64)
    keys = set()
    checkouts = set()
    cycles = set()
    for member in members:
        plan = validate_member(member)["preview"]["plan"]
        receipt = plan["receipt"]
        keys.add((discovery._repository_key(plan["repository"]), receipt["initiative_id"], receipt["slice_id"]))
        checkouts.add(plan["checkout"]["identity_digest"])
        cycles.add(plan["cycle_id"])
    _require(len(keys) == len(checkouts) == len(cycles) == len(members))
    limits = {"advance_unregistered": 1, "registrations": 1, "repairs": 0, "live": False,
              "protected": False, "stop": ["material_change", "withdrawal", "uncertain", "second_move"]}
    return {"schema_version": 1, "purpose": "reviewed_launch", "limits": limits,
            "members": sorted(map(member_id, members))}


class Hold(Exception):
    def __init__(self, status: str):
        self.status = status


def review_proof():
    """Only the peer in this managed generation may interpret a decision."""
    try:
        return import_module(".review_proof", __package__)
    except ImportError:
        raise Hold("review_unavailable") from None


def _verified(owner: Owner, prepared, selection: dict) -> dict:
    proof = review_proof()
    if (type(prepared) is not proof.ReviewRequest or type(prepared.binding) is not proof.ReviewBinding
            or prepared.binding.proposal_digest != digest(selection)):
        raise Hold("review_unavailable")
    resolution = proof.resolve_review_proof(prepared, owner=owner.decision)
    if resolution.outcome is not proof.Outcome.VERIFIED:
        status = resolution.outcome
        raise Hold(str(status) if status in ("declined", "revoked", "superseded") else "review_unavailable")
    binding = resolution.binding
    if type(binding) is not proof.VerifiedBinding or binding.request != prepared:
        raise Hold("review_unavailable")
    evidence = asdict(binding)
    _binding(evidence, prepared.reference, selection)
    return evidence


def _binding(evidence: dict, reference: str, selection: dict) -> None:
    request = evidence["request"]
    binding = request["binding"]
    discovery._version(request, "ordinary_request_version")
    _require(set(evidence) == {"request", "decision_id"}
             and set(request) == {"schema_version", "reference", "binding"}
             and set(binding) == {"issuer", "purpose", "service", "conversation", "operator",
                                  "challenge", "proposal_digest"}
             and request["reference"] == reference and binding["purpose"] == "reviewed_launch"
             and binding["proposal_digest"] == digest(selection))
    for value in (reference, evidence["decision_id"], *binding.values()):
        _require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", l.text(value)))


def _link(store: l.Custody, reference: str) -> Path:
    return store.directory / "ordinary" / digest(["reference", l.text(reference, 128)])


def retain(prepared, selection: dict, members: list[dict], *, owner: Owner) -> None:
    """Retain verified review once. Re-delivery may only reproduce the same bytes."""
    _require(digest(proposal(members)) == digest(selection))
    evidence = _verified(owner, prepared, selection)
    store = discovery._UserCustody()
    for item in members:
        discovery._write(store, _MEMBER, item)
    approval = {"schema_version": 1, "uid": os.getuid(), "selection": selection, "evidence": evidence}
    identity = discovery._write(store, _APPROVAL, approval)
    store._write(_link(store, prepared.reference), l.canonical(identity))


def member_id(member: dict) -> str:
    # Member keys name the exact private object, including its envelope.
    return digest(discovery._envelope(_MEMBER, member))


def lookup(request: Request) -> tuple[dict, dict]:
    _require(type(request) is Request and type(request.schema_version) is int and request.schema_version == 1
             and type(request.generation) is int and 0 <= request.generation < core.MAX_INTEGER)
    store = discovery._UserCustody()
    identity = l.hex_value(json.loads(store._read(_link(store, request.reference))))
    approval = discovery._read(store, _APPROVAL, identity)
    selection = approval["selection"]
    _binding(approval["evidence"], request.reference, selection)
    _require(approval["uid"] == os.getuid() and l.hex_value(request.member) in selection["members"])
    member = validate_member(discovery._read(store, _MEMBER, request.member))
    return approval, member


def _material(member: dict, scope: dict, snapshot: dict, plan: dict) -> None:
    reviewed = member["preview"]["plan"]
    discovery.require_contraction(member["preview"]["discovery_scope"], discovery._scope(scope))
    _require(authority.same_material(member["snapshot"], snapshot, scope["slice_id"])
             and snapshot["source_commit"] == plan["source_commit"] == plan["receipt"]["manifest_commit"]
             and plan["discovery_scope_digest"] == digest(scope) and plan["artifacts"] == scope["artifacts"]
             and all(plan["checkout"][key] == reviewed["checkout"][key] for key in ("branch", "identity_digest")))
    moving = {"receipt", "artifacts", "base_head", "checkout", "source_commit", "discovery_scope_digest"}
    _require({k: v for k, v in plan.items() if k not in moving}
             == {k: v for k, v in reviewed.items() if k not in moving})


def _initialize_events(journal: ExecutionStore) -> None:
    with journal._connect(write=True) as db:
        db.execute("""CREATE TABLE ordinary_event (
            seq INTEGER PRIMARY KEY, claim TEXT NOT NULL, payload BLOB NOT NULL)""")
        db.execute("CREATE INDEX ordinary_claim ON ordinary_event(claim, seq)")


def _journal(store: l.Custody, *, authorize: Callable[[], None] | None = None) -> ExecutionStore | None:
    """Only a verified claimant under shared exclusion may complete first use."""
    child = l.Custody(store.common)
    directory = store.directory / "ordinary-launch"
    if os.path.lexists(directory):
        store._directory(directory, False)
        _require(stat.S_IMODE(directory.stat().st_mode) == 0o700)
        if any(directory.iterdir()):
            child.directory = directory
            # Never ask open_execution to mint an anchor for an existing file.
            journal = service.open_execution(child)
            with journal._connect() as db:
                schema = dict(db.execute("SELECT name, type FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'"))
                if schema.get("ordinary_event") == "table":
                    _require(schema.get("ordinary_claim") == "index")
                    return journal
                # Legacy initialization could stop after the two tables and
                # one index in ExecutionStore. A dropped event table is unsafe.
                _require(schema == {"activation": "table", "event": "table", "retained_slice": "index"}
                         and db.execute("PRAGMA schema_version").fetchone()[0] == 3
                         and not db.execute("SELECT 1 FROM activation UNION ALL SELECT 1 FROM event LIMIT 1").fetchone())
            if authorize is None:
                return None
            authorize()
            _initialize_events(journal)
            return journal
    if authorize is None:
        return None
    authorize()
    # Never expose a half-built database to other claimants or read-only Begin.
    with tempfile.TemporaryDirectory(dir=store.directory, prefix=".ordinary-launch-") as staging:
        child.directory = Path(staging)
        _initialize_events(service.open_execution(child, create=True))
        child.directory.rename(directory)
        parent = os.open(store.directory, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    child.directory = directory
    return service.open_execution(child)


def pending(store: l.Custody):
    """Inspect only. Missing proof of a clear inventory must hold every writer."""
    try:
        journal = _journal(store)
        if journal is None:
            return
        with journal._connect() as db:
            for row in db.execute("""SELECT claim, payload FROM ordinary_event WHERE seq IN
                                     (SELECT max(seq) FROM ordinary_event GROUP BY claim)"""):
                event = json.loads(row["payload"], object_pairs_hook=l.no_duplicates)
                if event["status"] not in {"review_required", "revoked", "superseded", "declined", "settled"}:
                    yield row["claim"], discovery._read(store, _MEMBER, event["member"]), event
    except ERRORS:
        raise core.Unavailable("ordinary_launch_journal_unavailable") from None


def _worker(member: dict) -> dict:
    return {"plan": member["preview"]["plan"],
            **{key: member[key] for key in ("checkout", "write_set", "shared_resources")}}


def _busy(store: l.Custody, member: dict, key: str, completed, terminal_draft) -> bool:
    worker = _worker(member)
    try:
        batch.require_idle(store, terminal_draft, cycle_id=worker["plan"]["cycle_id"])
    except core.Conflict:
        return True
    for previous, other, event in pending(store):
        if previous == key:
            continue
        if worker["plan"]["cycle_id"] == other["preview"]["plan"]["cycle_id"]:
            return True
        if batch.conflict(worker, _worker(other)) and (
                event["status"] != "registered" or not completed(other, event)):
            return True
    return False


class Moved(Exception):
    """A fully projected, still unspent attempt observed a different base."""


class Turn:
    def __init__(self, request: Request, owner: Owner, store: l.Custody, approval: dict, member: dict):
        self.request, self.owner, self.store = request, owner, store
        self.approval, self.member = approval, member
        self.plan = member["preview"]["plan"]
        self.dependencies = sorted(member["snapshot"]["slices"].keys() - {self.plan["receipt"]["slice_id"]})
        self.key = digest([digest(approval), request.member])
        self.event: dict = {}

    def check(self) -> None:
        proof = review_proof()
        original = self.approval["evidence"]["request"]
        prepared = proof.ReviewRequest(original["schema_version"], self.request.reference,
                                       proof.ReviewBinding(**original["binding"]))
        if _verified(self.owner, prepared, self.approval["selection"]) != self.approval["evidence"]:
            raise Hold("review_unavailable")

    def save(self, status: str, **fields) -> None:
        event = self.event | fields | {"status": status}
        with self.journal._connect(write=True) as db:
            db.execute("INSERT INTO ordinary_event(claim,payload) VALUES (?,?)", (self.key, l.canonical(event)))
        self.event = event

    def claim(self, completed, terminal_draft) -> None:
        with ExitStack() as locks:
            try:
                # The checkout and cycle registration locks are already held.
                locks.enter_context(batch.claim_lock(self.store, ordinary=True, timeout=0))
            except core.Unavailable as error:
                if str(error) == "initiative_effect_lock_busy":
                    raise Hold("waiting_claim") from None
                raise
            journal = _journal(self.store, authorize=self.check)
            if journal is None:
                raise Hold("review_unavailable")
            self.journal = journal
            with self.journal._connect() as db:
                row = db.execute("SELECT payload FROM ordinary_event WHERE claim=? ORDER BY seq DESC LIMIT 1",
                                 (self.key,)).fetchone()
            if row:
                self.event = json.loads(row["payload"], object_pairs_hook=l.no_duplicates)
                _require(self.event["member"] == self.request.member)
                if self.event["status"] in {"registered", "registering", "advancing", "settled"}:
                    return
                if self.event["status"] in {"review_required", "revoked", "superseded", "declined"}:
                    raise Hold(self.event["status"])
            generation = self.event.get("generation", 0)
            if generation != self.request.generation:
                raise Hold("stale_generation")
            try:
                self.check()
            except Hold as hold:
                if self.event and hold.status in {"revoked", "superseded", "declined"}:
                    self.save(hold.status)
                raise
            if _busy(self.store, self.member, self.key, completed, terminal_draft):
                raise Hold("waiting_claim")
            _require(discovery._write(self.store, _MEMBER, self.member) == self.request.member)
            approval_id = discovery._write(self.store, _APPROVAL, self.approval)
            head = self.event.get("head", self.plan["base_head"])
            self.save("preparing", approval=approval_id, member=self.request.member,
                      generation=generation + 1, head=head, launch=None, proof=None)

    def inspect(self, scope: dict, snapshot: dict, plan: dict) -> None:
        _material(self.member, scope, snapshot, plan)
        _require(plan["checkout"]["head"] == self.event["head"])
        self.current = plan
        if self.event.get("observed") != plan["base_head"]:
            self.save("preparing", observed=plan["base_head"])
        if plan["base_head"] != self.event["head"]:
            raise Moved

    def permit(self, operation: str, changed: list[str]) -> None:
        for dependency in self.dependencies:
            if self.owner.included(self.member, dependency, self.event["observed"]) is not True:
                raise Hold("waiting_dependency")
        if self.owner.permits(self.member, operation, self.event["head"], self.event["observed"], changed) is not True:
            raise Hold("review_required")
        self.check()

    def registration(self, plan: dict, scope: dict, snapshot: dict, launch: str) -> dict:
        _require(launch == self.event["launch"] and plan["base_head"] == self.event["head"])
        self.permit("register", [])
        proof = {"schema_version": 1, "approval": self.event["approval"], "member": self.request.member,
                 "generation": self.event["generation"], "plan": plan, "scope": scope, "snapshot": snapshot}
        identity = discovery._write(self.store, _PROOF, proof)
        return {"schema_version": 5, "method": "reviewed_launch", "launch_digest": launch,
                "authorization_digest": identity}


def verify_registration(common: Path, cycle: str, launch: str, proof_id: str, record: dict | None) -> dict:
    store = l.Custody(common)
    proof = discovery._read(store, _PROOF, proof_id)
    discovery._version(proof, "ordinary_registration_version")
    approval = discovery._read(store, _APPROVAL, proof["approval"])
    evidence = approval["evidence"]
    _binding(evidence, evidence["request"]["reference"], approval["selection"])
    member = validate_member(discovery._read(store, _MEMBER, proof["member"]))
    plan = proof["plan"]
    _require(proof["member"] in approval["selection"]["members"] and plan["cycle_id"] == cycle
             and plan["checkout"]["head"] == plan["base_head"] and proof["generation"] > 0
             and sha256(discovery._encoded(plan)[:-1]).hexdigest() == launch)
    _material(member, proof["scope"], proof["snapshot"], plan)
    if record is not None:
        imported = record.get("discovery_import")
        _require(record["initiative"] == plan["receipt"] and record["git"]["head"] == plan["base_head"]
                 and record["git"]["branch"] == record["worktree"]["branch"] == plan["checkout"]["branch"]
                 and record["git"]["upstream"] == member["upstream"]
                 and record["worktree"]["base_commit"] == plan["base_head"]
                 and (record["delivery"].get("base_head", plan["base_head"]) == plan["base_head"])
                 and (not imported or all(imported[k] == plan[k] for k in ("source_commit", "base_head", "artifacts"))))
    return proof["scope"]
