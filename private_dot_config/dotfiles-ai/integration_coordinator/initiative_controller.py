"""Persist exact Initiative dispatch and reconcile through trusted observation ports."""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, closing, contextmanager, nullcontext
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
from typing import Protocol, runtime_checkable
from urllib.parse import urlsplit

from . import core
from .lifecycle import canonical


def _identifier(value: str) -> None:
    core._require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value) is not None,
                  "initiative_execution_identifier")


@dataclass(frozen=True, slots=True)
class Target:
    origin: str
    repository: str
    target_ref: str

    def __post_init__(self) -> None:
        core._require(isinstance(self.origin, str) and len(self.origin) <= 256
                      and re.fullmatch(r"https://[a-z0-9.-]+(?::[1-9][0-9]{0,4})?", self.origin) is not None,
                      "initiative_execution_origin")
        try:
            port = urlsplit(self.origin).port
        except ValueError:
            raise core.Invalid("initiative_execution_origin") from None
        core._require(port != 443, "initiative_execution_origin")
        core._repository(self.repository)
        core._require(isinstance(self.target_ref, str) and self.target_ref.startswith("refs/heads/"),
                      "initiative_execution_ref")
        core._branch(self.target_ref.removeprefix("refs/heads/"))


@dataclass(frozen=True, slots=True)
class Slice:
    slice_id: str
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _identifier(self.slice_id)
        core._tuple(self.depends_on, str, 256)
        core._require(self.slice_id not in self.depends_on and len(set(self.depends_on)) == len(self.depends_on),
                      "initiative_execution_dependencies")
        for dependency in self.depends_on:
            _identifier(dependency)


@dataclass(frozen=True, slots=True)
class Approval:
    """A trusted port's assessment of an immutable grant and its current authority."""

    grant_id: str
    target: Target
    controller_digest: str
    writer_digest: str
    slices: tuple[Slice, ...]
    mutation_stop: str | None = None

    def __post_init__(self) -> None:
        for value in (self.grant_id, self.controller_digest, self.writer_digest):
            core._digest(value)
        core._require(type(self.target) is Target, "initiative_execution_target")
        core._tuple(self.slices, Slice, 256, minimum=1)
        core._require(len({item.slice_id for item in self.slices}) == len(self.slices),
                      "initiative_execution_slice_duplicates")
        if self.mutation_stop is not None:
            _identifier(self.mutation_stop)


@dataclass(frozen=True, slots=True)
class Launch:
    launch_digest: str
    base_head: str
    checkout: str
    cycle_id: str
    agent: str

    def __post_init__(self) -> None:
        core._digest(self.launch_digest)
        core._oid(self.base_head)
        core._require(isinstance(self.checkout, str) and 0 < len(self.checkout) <= 4096
                      and all(ord(char) >= 32 and ord(char) != 127 for char in self.checkout),
                      "initiative_execution_checkout")
        path = Path(self.checkout)
        core._require(path.is_absolute() and path.as_posix() == self.checkout and ".." not in path.parts,
                      "initiative_execution_checkout")
        _identifier(self.cycle_id)
        _identifier(self.agent)


def _activation_id(grant_id: str, controller_digest: str, writer_digest: str, slice_id: str,
                   target: Target, launch: Launch, managed: bool) -> str:
    return sha256(canonical({
        "kind": "initiative_activation", "schema_version": 1, "grant": grant_id,
        "controller": controller_digest, "writer": writer_digest, "slice": slice_id,
        "target": asdict(target), "launch": asdict(launch),
        **({"managed_registration": True} if managed else {}),
    })).hexdigest()


def _native_id(prefix: str, identifier: str) -> str:
    return prefix + sha256((prefix + identifier).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Activation:
    activation_id: str
    grant_id: str
    writer_digest: str
    controller_digest: str
    slice_id: str
    target: Target
    launch: Launch
    session_id: str
    message_id: str
    managed: bool = False

    def __post_init__(self) -> None:
        for value in (self.grant_id, self.controller_digest, self.writer_digest):
            core._digest(value)
        _identifier(self.slice_id)
        core._require(type(self.target) is Target and type(self.launch) is Launch and type(self.managed) is bool,
                      "initiative_execution_subject")
        identifier = _activation_id(self.grant_id, self.controller_digest, self.writer_digest,
                                    self.slice_id, self.target, self.launch, self.managed)
        core._require((self.activation_id, self.session_id, self.message_id)
                      == (identifier, _native_id("ses_", identifier), _native_id("msg_", identifier)),
                      "initiative_execution_identity")

    @classmethod
    def from_launch(cls, approval: Approval, slice_id: str, launch: Launch, *, managed: bool = False) -> Activation:
        identifier = _activation_id(approval.grant_id, approval.controller_digest, approval.writer_digest,
                                    slice_id, approval.target, launch, managed)
        return cls(identifier, approval.grant_id, approval.writer_digest, approval.controller_digest, slice_id,
                   approval.target, launch, _native_id("ses_", identifier), _native_id("msg_", identifier), managed)


@dataclass(frozen=True, slots=True)
class NativeSession:
    session_id: str
    checkout: str
    agent: str


@dataclass(frozen=True, slots=True)
class NativeDispatch:
    session_id: str
    message_id: str
    activation_id: str


@dataclass(frozen=True, slots=True)
class NativeRelease:
    session_id: str
    message_id: str
    activation_id: str
    delivered: bool


@dataclass(frozen=True, slots=True)
class RegistrationReceipt:
    activation_id: str
    cycle_id: str
    launch_digest: str
    receipt_digest: str

    def __post_init__(self) -> None:
        for value in (self.activation_id, self.launch_digest, self.receipt_digest):
            core._digest(value)
        _identifier(self.cycle_id)


@dataclass(frozen=True, slots=True)
class Admission:
    activation_id: str
    target: Target
    ticket_handle: str
    obligation_handle: str
    receipt_digest: str

    def __post_init__(self) -> None:
        core._digest(self.activation_id)
        core._require(type(self.target) is Target, "initiative_execution_target")
        core._handle(self.ticket_handle)
        core._handle(self.obligation_handle)
        core._digest(self.receipt_digest)


@dataclass(frozen=True, slots=True)
class Delivery:
    """Verified protection and current target inclusion for the original admission."""

    activation_id: str
    target: Target
    ticket_handle: str
    obligation_handle: str
    merge_oid: str
    receipt_digest: str

    def __post_init__(self) -> None:
        core._digest(self.activation_id)
        core._require(type(self.target) is Target, "initiative_execution_target")
        core._handle(self.ticket_handle)
        core._handle(self.obligation_handle)
        core._oid(self.merge_oid)
        core._digest(self.receipt_digest)


class PushCheckCompletionConflict(core.Conflict):
    """A terminal control row for this ticket names a different delivery."""

    def __init__(self, verified_delivery_digest: str, observed_delivery_digest: str, completion_digest: str):
        super().__init__("integration_push_checks_delivery_mismatch")
        self.evidence = {
            "verified_delivery_digest": verified_delivery_digest,
            "observed_delivery_digest": observed_delivery_digest,
            "completion_digest": completion_digest,
        }


class Authority(Protocol):
    def approval(self, grant_id: str) -> Approval: ...
    def preflight(self, approval: Approval, slice_id: str) -> Launch | None:
        """Recheck scope and dependency closure; None means material drift."""
        ...
    def dependency_delivered(self, approval: Approval, slice_id: str) -> bool:
        """Prove current inclusion for an approved dependency outside the selected set."""
        ...


class Writer(Protocol):
    def observe_session(self, activation: Activation) -> NativeSession | None: ...
    def create_session(self, activation: Activation) -> NativeSession: ...
    def observe_dispatch(self, activation: Activation) -> NativeDispatch | None: ...
    def dispatch(self, activation: Activation) -> NativeDispatch: ...


@runtime_checkable
class ManagedWriter(Writer, Protocol):
    def observe_release(self, activation: Activation) -> NativeRelease | None: ...
    def release(self, activation: Activation) -> NativeRelease: ...


class Registration(Protocol):
    def register(self, activation: Activation, controller: InitiativeController) -> None: ...
    def observed(self, activation: Activation) -> RegistrationReceipt | None: ...
    def require_release(self, activation: Activation) -> AbstractContextManager[RegistrationReceipt]:
        """Hold live grant and registration authority through one native release."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class WorkerRefresh:
    before_oid: str
    target_oid: str
    checkout_digest: str
    branch: str

    def __post_init__(self) -> None:
        core._oid(self.before_oid)
        core._oid(self.target_oid)
        core._require(self.before_oid != self.target_oid, "worker_refresh_invalid")
        core._digest(self.checkout_digest)
        core._branch(self.branch)


@runtime_checkable
class RefreshObserver(Protocol):
    def observe_refresh(self, activation: Activation, claim: WorkerRefresh) -> bool:
        """Read the reserved checkout without consulting launch authority."""
        ...


@runtime_checkable
class GuardedRegistration(Protocol):
    def register_parked(self, activation: Activation, controller: InitiativeController,
                        claim: Callable[[], bool]) -> bool:
        """Take the native registration locks, then claim before issuing."""
        ...


class Provider(Protocol):
    def observe_admission(self, activation: Activation) -> Admission | None: ...
    def observe_delivery(self, activation: Activation, admission: Admission) -> Delivery | None:
        """Read exact protected delivery, including the owner's retained terminal push-check failure."""
        ...


@dataclass(frozen=True, slots=True)
class Execution:
    activation: Activation
    state: str
    admission: Admission | None
    delivery: Delivery | None
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class Event:
    state: str
    receipt_digest: str | None
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class Report:
    state: str
    slice_id: str | None = None
    activation_id: str | None = None
    reason: str | None = None
    next_recheck_at: int | None = None


_TRANSITIONS = {
    "reserved": ("session_claimed", "stopped", "superseded"),
    "session_claimed": ("session_ready",),
    "session_ready": ("dispatch_claimed", "stopped"),
    "dispatch_claimed": ("held", "dispatched"),
    "held": ("registration_claimed",),
    "registration_claimed": ("registered",),
    "registered": ("release_claimed",),
    "release_claimed": ("release_accepted",),
    "release_accepted": ("dispatched",),
    "dispatched": ("admitted",),
    "admitted": ("delivered",),
}
_MANAGED_STATES = frozenset({"held", "registration_claimed", "registered", "release_claimed", "release_accepted"})
_TERMINAL = ("delivered", "stopped", "superseded")
ISSUE_STATES = frozenset({"reserved", "session_ready", "held", "registered"})
_OBSERVATION_ERRORS = (core.Ambiguous, core.Unavailable, core.Conflict, core.Invalid, OSError)
TEMPORARY_AUTHORITY_HOLDS = frozenset({
    "initiative_authority_unavailable", "initiative_qualification_changed",
    "initiative_wave_qualification_changed",
})
# The provider's exact reasons for a delivery whose merge is recorded but not yet completed.
_PUSH_CHECKS_PENDING = "integration_push_checks_pending"
_PUSH_CHECKS_FAILED = "integration_push_checks_failed"
PUSH_FAILURE_REASON = "native_push_checks_failed"


def _target_key(target: Target) -> str:
    return core.identity(Target(target.origin, target.repository.lower(), target.target_ref))


def _load_target(fields: dict[str, str]) -> Target:
    return Target(**fields)


def _load_proof(kind: type[Admission] | type[Delivery], raw: bytes | None) -> Admission | Delivery | None:
    if raw is None:
        return None
    fields = json.loads(raw)
    fields["target"] = _load_target(fields["target"])
    return kind(**fields)


class ExecutionStore:
    """A private, transactionally updated cursor over an append-only dispatch history."""

    def __init__(self, path: Path, *, initialize: bool = True,
                 result_guard: Callable[[], AbstractContextManager[None]] | None = None) -> None:
        self.path = Path(path)
        self._result_guard = result_guard or nullcontext
        parent = self.path.parent
        core._require(self.path.is_absolute() and self.path == self.path.resolve()
                      and parent.stat().st_uid == os.getuid() and stat.S_IMODE(parent.stat().st_mode) == 0o700,
                      "initiative_execution_private_directory")
        if initialize:
            try:
                descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(descriptor)
            with self._connect(write=True) as database:
                database.executescript("""
                    CREATE TABLE IF NOT EXISTS activation (
                        id TEXT PRIMARY KEY, target TEXT NOT NULL, grant_id TEXT NOT NULL, slice_id TEXT NOT NULL,
                        payload BLOB NOT NULL, state TEXT NOT NULL, admission BLOB, delivery BLOB, reason TEXT
                    );
                    CREATE UNIQUE INDEX IF NOT EXISTS retained_slice ON activation(grant_id, slice_id)
                    WHERE state != 'superseded';
                    CREATE TABLE IF NOT EXISTS event (
                        seq INTEGER PRIMARY KEY, activation_id TEXT NOT NULL REFERENCES activation(id),
                        state TEXT NOT NULL, receipt_digest TEXT, reason TEXT
                    );
                """)
        else:
            self._check_file()

    def _check_file(self) -> None:
        info = self.path.lstat()
        core._require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
                      and stat.S_IMODE(info.st_mode) == 0o600, "initiative_execution_private_file")

    @contextmanager
    def _connect(self, *, write: bool = False, timeout: float = 5) -> Generator[sqlite3.Connection, None, None]:
        self._check_file()
        mode = "rw" if write else "ro"
        with closing(sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True, timeout=timeout)) as database:
            database.row_factory = sqlite3.Row
            database.execute("PRAGMA foreign_keys = ON")
            if write:
                database.execute("PRAGMA synchronous = FULL")
                database.execute("BEGIN IMMEDIATE")
            with database:
                yield database

    @staticmethod
    def _decode(row: sqlite3.Row | None) -> Execution | None:
        if row is None:
            return None
        data = json.loads(row["payload"])
        data["target"] = _load_target(data["target"])
        data["launch"] = Launch(**data["launch"])
        activation = Activation(**data)
        state = row["state"]
        reason = row["reason"]
        admission = _load_proof(Admission, row["admission"])
        delivery = _load_proof(Delivery, row["delivery"])
        core._require((row["id"], row["target"], row["grant_id"], row["slice_id"]) == (
            activation.activation_id, _target_key(activation.target), activation.grant_id, activation.slice_id)
            and state in (*_TRANSITIONS, *_TERMINAL)
            and (activation.managed or state not in _MANAGED_STATES)
            and (type(reason) is str) == (state in {"stopped", "superseded"})
            and (type(admission) is Admission) == (state in {"admitted", "delivered"})
            and (type(delivery) is Delivery) == (state == "delivered"), "initiative_execution_record")
        if isinstance(admission, Admission) and not _admission_matches(activation, admission):
            raise core.Invalid("initiative_execution_admission")
        if isinstance(delivery, Delivery) and isinstance(admission, Admission) and not _delivery_matches(admission, delivery):
            raise core.Invalid("initiative_execution_delivery")
        return Execution(activation, state, admission if isinstance(admission, Admission) else None,
                         delivery if isinstance(delivery, Delivery) else None, reason)

    def execution(self, grant_id: str, slice_id: str) -> Execution | None:
        with self._connect() as database:
            row = database.execute("""
                SELECT * FROM activation WHERE grant_id=? AND slice_id=? AND state != 'superseded'
            """, (grant_id, slice_id)).fetchone()
        return self._decode(row)

    def activation(self, activation_id: str) -> Execution | None:
        with self._connect() as database:
            row = database.execute("SELECT * FROM activation WHERE id=?", (activation_id,)).fetchone()
        return self._decode(row)

    def delivered(self, target: Target, slice_id: str) -> tuple[Execution, ...]:
        """Read a bounded set of recent local delivery receipts for prerequisite verification."""
        _identifier(slice_id)
        with self._connect() as database:
            database.execute("BEGIN")
            rows = database.execute("""
                SELECT * FROM activation WHERE target=? AND slice_id=? AND state='delivered'
                ORDER BY rowid DESC LIMIT 64
            """, (_target_key(target), slice_id)).fetchall()
            return tuple(execution for row in rows if (execution := self._decode(row)) is not None
                         and not self._result_conflicts(database, execution))

    def _worker_claims(self, grant_id: str, *, occupied_only: bool) -> tuple[Execution, ...]:
        with self._connect() as database:
            database.execute("BEGIN")
            rows = database.execute("""
                SELECT * FROM activation WHERE grant_id=?
                AND state NOT IN ('delivered', 'stopped', 'superseded') ORDER BY rowid
            """, (grant_id,))
            return tuple(execution for row in rows if (execution := self._decode(row)) is not None
                         and (not occupied_only or not self._settled_failure(database, execution)))

    def active(self, grant_id: str) -> tuple[Execution, ...]:
        return self._worker_claims(grant_id, occupied_only=True)

    def worker_busy(self, *, except_grant: str | None = None) -> bool:
        """Worker permission covers this common-Git journal, not just one target ref."""
        with self._connect() as database:
            database.execute("BEGIN")
            if self._has_result_conflict(database):
                return True
            rows = database.execute("""
                SELECT * FROM activation WHERE grant_id IS NOT ?
                AND state NOT IN ('delivered', 'stopped', 'superseded')
            """, (except_grant,))
            return any((execution := self._decode(row)) is not None
                       and not self._settled_failure(database, execution) for row in rows)

    @staticmethod
    def _has_result_conflict(database: sqlite3.Connection) -> bool:
        return (database.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='worker_result'").fetchone()
                is not None and database.execute("""
                    SELECT 1 FROM worker_result GROUP BY activation_id HAVING COUNT(*) > 1 LIMIT 1
                """).fetchone() is not None)

    def require_uncontested(self, *, check_structure: bool = False) -> None:
        try:
            with self._connect() as database:
                database.execute("BEGIN")
                required = database.execute("""
                    SELECT name FROM sqlite_schema WHERE type='table' AND name IN ('activation', 'event')
                """).fetchall()
                if len(required) != 2:
                    raise core.Unavailable("initiative_execution_journal_unavailable")
                # Read the tables themselves: their schema entries can survive a partial truncation.
                database.execute("SELECT id FROM activation NOT INDEXED LIMIT 1").fetchone()
                database.execute("SELECT seq FROM event NOT INDEXED LIMIT 1").fetchone()
                if check_structure:
                    checked = database.execute("PRAGMA quick_check(1)").fetchone()
                    if checked is None or checked[0] != "ok":
                        raise core.Unavailable("initiative_execution_journal_unavailable")
                if self._has_result_conflict(database):
                    raise core.Conflict("worker_result_conflict")
        except (OSError, sqlite3.Error):
            raise core.Unavailable("initiative_execution_journal_unavailable") from None

    def history(self, activation_id: str) -> tuple[Event, ...]:
        with self._connect() as database:
            rows = database.execute("SELECT state, receipt_digest, reason FROM event WHERE activation_id=? ORDER BY seq",
                                    (activation_id,)).fetchall()
        return tuple(Event(row["state"], row["receipt_digest"], row["reason"]) for row in rows)

    def claim_refresh(self, activation: Activation, claim: WorkerRefresh) -> None:
        """Retain one exact fast-forward and its reviewed worktree per reservation."""
        core._require(type(claim) is WorkerRefresh and claim.target_oid == activation.launch.base_head,
                      "worker_refresh_invalid")
        with self._connect(write=True) as db:
            if self._has_result_conflict(db):
                raise core.Conflict("worker_result_conflict")
            row = self._decode(db.execute("SELECT * FROM activation WHERE id=?",
                                          (activation.activation_id,)).fetchone())
            if row is None or row.state != "reserved" or row.activation != activation or not activation.managed:
                raise core.Conflict("worker_refresh_unreserved")
            db.execute("""CREATE TABLE IF NOT EXISTS worker_refresh (
                activation_id TEXT PRIMARY KEY REFERENCES activation(id), before_oid TEXT NOT NULL,
                target_oid TEXT NOT NULL, checkout_digest TEXT NOT NULL, branch TEXT NOT NULL)""")
            if not db.execute("""
                INSERT OR IGNORE INTO worker_refresh (activation_id, before_oid, target_oid, checkout_digest, branch)
                VALUES (?, ?, ?, ?, ?)
            """, (activation.activation_id, claim.before_oid, claim.target_oid, claim.checkout_digest,
                  claim.branch)).rowcount:
                raise core.Ambiguous("worker_refresh_unresolved")

    def refresh_claim(self, activation: Activation, *, timeout: float = 5) -> WorkerRefresh | None:
        """Read the retained claim without creating or upgrading the optional table."""
        try:
            with self._connect(timeout=timeout) as db:
                db.execute("BEGIN")
                if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='worker_refresh'").fetchone():
                    return None
                row = db.execute("""
                    SELECT before_oid, target_oid, checkout_digest, branch FROM worker_refresh WHERE activation_id=?
                """, (activation.activation_id,)).fetchone()
        except (OSError, sqlite3.Error):
            raise core.Unavailable("initiative_execution_journal_unavailable") from None
        if row is None:
            return None
        claim = WorkerRefresh(before_oid=row["before_oid"], target_oid=row["target_oid"],
                              checkout_digest=row["checkout_digest"], branch=row["branch"])
        core._require(claim.target_oid == activation.launch.base_head, "worker_refresh_invalid")
        return claim

    @staticmethod
    def _results(db: sqlite3.Connection, activation: Activation) -> list[tuple[str, str]]:
        if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='worker_result'").fetchone():
            return []
        rows = db.execute("SELECT * FROM worker_result WHERE activation_id=? ORDER BY rowid",
                          (activation.activation_id,)).fetchall()
        for row in rows:
            core._require(row["version"] == 1 and row["message"] == activation.message_id
                          and row["outcome"] in {"published", "delivered", "failed", "stopped", "completion_conflict"},
                          "initiative_result_invalid")
            core._digest(row["receipt"])
        return [(row["outcome"], row["receipt"]) for row in rows]

    def result(self, activation: Activation) -> tuple[str, str] | None:
        """The activation digest covers grant, writer, target, slice and launch; it derives both native IDs."""
        with self._connect() as db:
            results = self._results(db, activation)
        if len(results) > 1:
            raise core.Conflict("worker_result_conflict")
        return results[0] if results else None

    def _result_conflicts(self, db: sqlite3.Connection, execution: Execution) -> bool:
        if not execution.activation.managed:
            return False
        results = self._results(db, execution.activation)
        if execution.delivery is not None and results:
            return results != [("delivered", execution.delivery.receipt_digest)]
        return len(results) > 1

    def _failed_delivery(self, db: sqlite3.Connection, execution: Execution) -> bool:
        return (execution.activation.managed and execution.state == "admitted" and execution.admission is not None
                and self._results(db, execution.activation) == [("failed", _failure_receipt(execution.admission))])

    def _settled_failure(self, db: sqlite3.Connection, execution: Execution) -> bool:
        # Retain the admission cursor for future delivery readback. A failed
        # push check is terminal for capacity only once any issued repair is settled.
        return self._failed_delivery(db, execution) and not self._unsettled_repair(db, execution.activation.activation_id)

    @staticmethod
    def _store_result(db: sqlite3.Connection, activation: Activation, outcome: str, receipt: str) -> None:
        core._digest(receipt)
        db.execute("""CREATE TABLE IF NOT EXISTS worker_result (
            activation_id TEXT NOT NULL REFERENCES activation(id), version INTEGER NOT NULL,
            message TEXT NOT NULL, outcome TEXT NOT NULL, receipt TEXT NOT NULL,
            PRIMARY KEY(activation_id, outcome, receipt))""")
        db.execute("INSERT OR IGNORE INTO worker_result VALUES (?, 1, ?, ?, ?)",
                   (activation.activation_id, activation.message_id, outcome, receipt))

    def record_result(self, activation: Activation, outcome: str, receipt: str, *,
                      conflicting_delivery: Delivery | None = None) -> None:
        """Retain the first contradiction before raising; never replace a verified result."""
        with self._result_guard(), self._connect(write=True) as db:
            current = self._decode(db.execute("SELECT * FROM activation WHERE id=?",
                                             (activation.activation_id,)).fetchone())
            if (current is None or current.activation != activation or not activation.managed
                    or (outcome, current.state) not in {("published", "dispatched"), ("stopped", "dispatched"),
                                                       ("failed", "admitted"), ("failed", "delivered"),
                                                       ("delivered", "admitted"), ("delivered", "delivered")}):
                raise core.Conflict("worker_result_subject_changed")
            previous = self._results(db, activation)
            if outcome == "delivered" and not previous:
                # Initial success must be atomic with the exact admission transition.
                raise core.Conflict("worker_result_subject_changed")
            if len(previous) < 2:
                if conflicting_delivery is not None:
                    core._require(outcome == "delivered" and current.admission is not None
                                  and _delivery_matches(current.admission, conflicting_delivery)
                                  and previous != [(outcome, receipt)], "initiative_result_invalid")
                    self._store_delivery_conflict(db, activation, asdict(conflicting_delivery))
                self._store_result(db, activation, outcome, receipt)
        if previous and previous != [(outcome, receipt)]:
            raise core.Conflict("worker_result_conflict")

    def record_completion_conflict(self, execution: Execution, error: PushCheckCompletionConflict) -> None:
        """Fence effects if a contradictory completion is observed after a retained outcome."""
        activation = execution.activation
        if not activation.managed or execution.admission is None:
            return
        with self._result_guard(), self._connect(write=True) as db:
            current = self._decode(db.execute("SELECT * FROM activation WHERE id=?",
                                             (activation.activation_id,)).fetchone())
            if current is None or current.activation != activation or current.admission != execution.admission:
                raise core.Conflict("worker_result_subject_changed")
            previous = self._results(db, activation)
            if len(previous) < 2:
                if (not self._failed_delivery(db, current)
                        and (current.delivery is None or previous != [("delivered", current.delivery.receipt_digest)])):
                    return
                self._store_delivery_conflict(db, activation, error.evidence)
                self._store_result(db, activation, "completion_conflict", error.evidence["completion_digest"])
        raise core.Conflict("worker_result_conflict")

    @staticmethod
    def _store_delivery_conflict(db: sqlite3.Connection, activation: Activation, proof: dict) -> None:
        db.execute("""CREATE TABLE IF NOT EXISTS worker_delivery_conflict (
            activation_id TEXT PRIMARY KEY REFERENCES activation(id), proof BLOB NOT NULL)""")
        db.execute("INSERT INTO worker_delivery_conflict VALUES (?, ?)",
                   (activation.activation_id, canonical(proof)))

    def _reserve(self, activation: Activation, *, disjoint: frozenset[str] = frozenset(),
                 limit: int | None = None) -> bool:
        """BEGIN IMMEDIATE keeps the ownership check and first claim indivisible.

        Only workers from the same reviewed graph can share the implementation
        slot. Other grants (including older serial writers) still see it busy.
        """
        target = _target_key(activation.target)
        with self._connect(write=True) as database:
            if self._has_result_conflict(database):
                return False
            busy = database.execute("""
                SELECT 1 FROM activation WHERE id=? OR (grant_id=? AND slice_id=? AND state != 'superseded')
            """, (activation.activation_id, activation.grant_id, activation.slice_id)).fetchone()
            if busy is not None:
                return False
            rows = database.execute("""
                SELECT * FROM activation WHERE state NOT IN ('delivered', 'stopped', 'superseded')
            """)
            count = 0
            has_settled_failure = False
            for row in rows:
                current = self._decode(row)
                assert current is not None
                if self._settled_failure(database, current):
                    has_settled_failure = True
                    continue
                count += 1
                if limit is not None and count >= limit:
                    return False
                other = current.activation
                if (not activation.managed or not other.managed or other.grant_id != activation.grant_id
                        or activation.target != other.target or {activation.slice_id, other.slice_id} - disjoint
                        or activation.launch.cycle_id == other.launch.cycle_id
                        or activation.launch.checkout == other.launch.checkout):
                    return False
            if disjoint or has_settled_failure:
                # Migrate the old singleton constraint only on admitted write,
                # never on status or when reopening a serial execution.
                database.execute("DROP INDEX IF EXISTS active_target")
            database.execute("""
                INSERT INTO activation (id, target, grant_id, slice_id, payload, state) VALUES (?, ?, ?, ?, ?, 'reserved')
            """, (activation.activation_id, target, activation.grant_id,
                  activation.slice_id, canonical(asdict(activation))))
            database.execute("INSERT INTO event (activation_id, state) VALUES (?, 'reserved')", (activation.activation_id,))
        return True

    def _append(self, execution: Execution, state: str, proof: Admission | Delivery | RegistrationReceipt | None = None, *,
                reason: str | None = None) -> bool:
        core._require(state in _TRANSITIONS.get(execution.state, ())
                      and (execution.activation.managed or state not in _MANAGED_STATES)
                      and (execution.state != "dispatch_claimed"
                           or (state == "held") == execution.activation.managed)
                      and (type(proof) is Admission) == (state == "admitted")
                      and (type(proof) is Delivery) == (state == "delivered")
                      and (type(proof) is RegistrationReceipt) == (state == "registered")
                      and (type(reason) is str) == (state in {"stopped", "superseded"}),
                      "initiative_execution_transition")
        terminal = execution.activation.managed and state in {"delivered", "stopped"}
        with self._result_guard() if terminal else nullcontext(), self._connect(write=True) as database:
            if execution.activation.managed and state in {"session_claimed", "dispatch_claimed",
                                                          "registration_claimed", "release_claimed"}:
                if self._has_result_conflict(database):
                    raise core.Conflict("worker_result_conflict")
            if execution.activation.managed and isinstance(proof, Delivery):
                result = self._append_managed_delivery(database, execution, proof)
                if result is not None:
                    return result
            else:
                if state == "delivered" and self._unsettled_repair(database, execution.activation.activation_id):
                    return False
                return self._write_transition(database, execution, state, proof, reason)
        # Report only after both sides of the contradiction have committed.
        raise core.Conflict("worker_result_conflict")

    def _append_managed_delivery(self, db: sqlite3.Connection, execution: Execution, proof: Delivery) -> bool | None:
        """Return None on conflict so the caller can commit the contradictory observation."""
        activation = execution.activation
        current = self._decode(db.execute("SELECT * FROM activation WHERE id=?", (activation.activation_id,)).fetchone())
        if (current is None or current.activation != activation or current.state not in {"admitted", "delivered"}
                or current.admission is None or current.admission != execution.admission
                or not _delivery_matches(current.admission, proof)):
            return False
        results = self._results(db, activation)
        original = current.delivery
        if len(results) > 1:
            return None
        if original is not None:
            if results and results != [("delivered", original.receipt_digest)]:
                return None
            if original.merge_oid == proof.merge_oid:
                return not self._unsettled_repair(db, activation.activation_id)
            if not results:
                self._store_result(db, activation, "delivered", original.receipt_digest)
        elif not results:
            if self._unsettled_repair(db, activation.activation_id):
                return False
            return self._write_transition(db, execution, "delivered", proof, None)
        self._store_delivery_conflict(db, activation, asdict(proof))
        self._store_result(db, activation, "delivered", sha256(canonical(asdict(proof))).hexdigest())
        return None

    def _write_transition(self, database: sqlite3.Connection, execution: Execution, state: str,
                          proof: Admission | Delivery | RegistrationReceipt | None, reason: str | None) -> bool:
        updated = database.execute("""
            UPDATE activation SET state=?, admission=COALESCE(?, admission), delivery=COALESCE(?, delivery), reason=?
            WHERE id=? AND state=?
        """, (state, canonical(asdict(proof)) if isinstance(proof, Admission) else None,
              canonical(asdict(proof)) if isinstance(proof, Delivery) else None,
              reason, execution.activation.activation_id, execution.state))
        if updated.rowcount != 1:
            return False
        database.execute("INSERT INTO event (activation_id, state, receipt_digest, reason) VALUES (?, ?, ?, ?)",
                         (execution.activation.activation_id, state,
                          proof.receipt_digest if proof is not None else None, reason))
        if execution.activation.managed:
            if isinstance(proof, Delivery):
                self._store_result(database, execution.activation, "delivered", proof.receipt_digest)
            elif state == "stopped":
                self._store_result(database, execution.activation, "stopped",
                                   sha256(canonical([execution.activation.activation_id, reason])).hexdigest())
        return True


    @staticmethod
    def _unsettled_repair(database: sqlite3.Connection, activation_id: str) -> bool:
        exists = database.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='initiative_repair'").fetchone()
        return exists is not None and database.execute(
            "SELECT 1 FROM initiative_repair WHERE activation_id=? AND state <> 'settled'", (activation_id,)
        ).fetchone() is not None


def _session_matches(activation: Activation, session: object) -> bool:
    return type(session) is NativeSession and session == NativeSession(
        activation.session_id, activation.launch.checkout, activation.launch.agent)


def _dispatch_matches(activation: Activation, dispatch: object) -> bool:
    return type(dispatch) is NativeDispatch and dispatch == NativeDispatch(
        activation.session_id, activation.message_id, activation.activation_id)


def _release_matches(activation: Activation, release: NativeRelease | None) -> bool:
    return type(release) is NativeRelease and type(release.delivered) is bool and (
        release.session_id, release.message_id, release.activation_id
    ) == (activation.session_id, activation.message_id, activation.activation_id)


def _registration_matches(activation: Activation, receipt: RegistrationReceipt | None) -> bool:
    return type(receipt) is RegistrationReceipt and (receipt.activation_id, receipt.cycle_id, receipt.launch_digest) == (
        activation.activation_id, activation.launch.cycle_id, activation.launch.launch_digest)


def _admission_matches(activation: Activation, admission: Admission) -> bool:
    return type(admission) is Admission and (admission.activation_id, admission.target) == (
        activation.activation_id, activation.target)


def _delivery_matches(admission: Admission, delivery: Delivery) -> bool:
    return type(delivery) is Delivery and (
        delivery.activation_id, delivery.target, delivery.ticket_handle, delivery.obligation_handle
    ) == (admission.activation_id, admission.target, admission.ticket_handle, admission.obligation_handle)


def _report(activation: Activation, state: str, reason: str | None = None) -> Report:
    return Report(state, activation.slice_id, activation.activation_id, reason)


def _retained_delivery(store: ExecutionStore, activation: Activation, delivery: Delivery) -> bool:
    retained = store.result(activation) if activation.managed else None
    if retained and retained != ("delivered", delivery.receipt_digest):
        raise core.Conflict("worker_result_conflict")
    return retained is not None


def _failure_receipt(admission: Admission) -> str:
    return sha256(canonical([asdict(admission), _PUSH_CHECKS_FAILED])).hexdigest()


def _record_failure(store: ExecutionStore, execution: Execution) -> None:
    assert execution.admission is not None
    store.record_result(execution.activation, "failed", _failure_receipt(execution.admission))


def verify_delivery(store: ExecutionStore, provider: Provider, previous: Execution) -> bool:
    """Read native inclusion for the exact retained admission and preserve contradictions."""
    if previous.delivery is None or previous.admission is None:
        return False
    activation = previous.activation
    retained = _retained_delivery(store, activation, previous.delivery)
    try:
        observed = provider.observe_delivery(activation, previous.admission)
    except PushCheckCompletionConflict as error:
        store.record_completion_conflict(previous, error)
        raise
    except (core.Unavailable, core.Conflict) as error:
        if retained and str(error) == _PUSH_CHECKS_FAILED:
            _record_failure(store, previous)
        raise
    if observed is None or not _delivery_matches(previous.admission, observed):
        return False
    # The proof can include a newer ledger tip without changing the original merge.
    if observed.merge_oid == previous.delivery.merge_oid:
        _retained_delivery(store, activation, previous.delivery)
        return True
    if retained:
        store.record_result(activation, "delivered", sha256(canonical(asdict(observed))).hexdigest(),
                            conflicting_delivery=observed)
    return False


class InitiativeController:
    def __init__(self, store: ExecutionStore, authority: Authority, writer: Writer, provider: Provider, *,
                 registration: Registration | None = None,
                 reserve_guard: Callable[[str, str], AbstractContextManager[None]] | None = None,
                 launch_guard: Callable[[str], AbstractContextManager[None]] | None = None) -> None:
        self.store, self.authority, self.writer, self.provider = store, authority, writer, provider
        self.reserve_guard, self.launch_guard = reserve_guard, launch_guard
        self.registration = registration
        self.managed_writer = writer if registration is not None and isinstance(writer, ManagedWriter) else None
        if registration is not None and self.managed_writer is None:
            raise core.Unavailable("initiative_managed_writer_unavailable")

    def _approval(self, grant_id: str) -> Approval:
        approval = self.authority.approval(grant_id)
        if type(approval) is not Approval or approval.grant_id != grant_id:
            raise core.Conflict("initiative_execution_approval_changed")
        return approval

    def _authorize_dependencies(self, activation: Activation, verified: set[str] | None = None) -> Approval:
        approval = self._approval(activation.grant_id)
        if approval.mutation_stop is not None:
            if activation.managed:
                raise core.Unavailable(approval.mutation_stop)
            raise core.Unavailable("initiative_execution_authority_stopped")
        item = next((item for item in approval.slices if item.slice_id == activation.slice_id), None)
        if item is None or (approval.target, approval.controller_digest, approval.writer_digest) != (
                activation.target, activation.controller_digest, activation.writer_digest
        ):
            raise core.Conflict("initiative_execution_authority_changed")
        selected = {item.slice_id for item in approval.slices}
        if not all(self._dependency_delivered(approval, selected, dependency, verified) for dependency in item.depends_on):
            raise core.Unavailable("initiative_execution_dependency_unproved")
        return approval

    def _authorize(self, activation: Activation, verified: set[str] | None = None) -> None:
        approval = self._authorize_dependencies(activation, verified)
        if activation.managed:
            self.store.require_uncontested()
        launch = self.authority.preflight(approval, activation.slice_id)
        if activation.managed:
            self.store.require_uncontested()
        if launch is None:
            raise core.Unavailable("initiative_execution_material_drift")
        if type(launch) is not Launch or activation.launch != launch:
            raise core.Unavailable("initiative_execution_preflight_changed")

    def authorize_begin(self, grant_id: str, activation_id: str, session_id: str, launch_digest: str) -> Activation:
        """Read-only proof that this exact session may begin the reserved slice now."""
        execution = self.store.activation(activation_id)
        if execution is None:
            raise core.Conflict("initiative_execution_begin_unreserved")
        activation = execution.activation
        allowed = {"registration_claimed"} if activation.managed else {"dispatch_claimed", "dispatched"}
        if execution.state not in allowed or activation.managed != (self.registration is not None):
            raise core.Conflict("initiative_execution_begin_unreserved")
        if (grant_id, session_id, launch_digest) != (activation.grant_id, activation.session_id, activation.launch.launch_digest):
            raise core.Conflict("initiative_execution_begin_subject_changed")
        if not _session_matches(activation, self.writer.observe_session(activation)) or not _dispatch_matches(
                activation, self.writer.observe_dispatch(activation)):
            raise core.Unavailable("initiative_execution_begin_dispatch_unproved")
        self._authorize(activation)
        return activation

    def _dependency_delivered(self, approval: Approval, selected: set[str], dependency: str,
                              verified: set[str] | None = None) -> bool:
        if dependency not in selected:
            return self.authority.dependency_delivered(approval, dependency) is True
        previous = self.store.execution(approval.grant_id, dependency)
        if previous is None or previous.delivery is None or previous.admission is None:
            return False
        if verified is not None and previous.activation.activation_id in verified:
            # Reuse this tick's native observation, but read back any concurrent contradiction.
            _retained_delivery(self.store, previous.activation, previous.delivery)
            return True
        return self.verify_delivery(previous)

    def verify_delivery(self, previous: Execution) -> bool:
        return verify_delivery(self.store, self.provider, previous)

    def _record(self, execution: Execution, state: str, proof: Admission | Delivery | RegistrationReceipt | None = None) -> Report:
        if not self.store._append(execution, state, proof):
            return _report(execution.activation, "uncertain", "execution_changed")
        return _report(execution.activation, state)

    @staticmethod
    def _reconcile_publication(activation: Activation, report: Report, reconcile: Callable[[Activation], None]) -> Report:
        try:
            reconcile(activation)
        except _OBSERVATION_ERRORS:
            if report.state != "uncertain":
                return _report(activation, "uncertain", "initiative_publication_unresolved")
        return report

    def _mutate(self, execution: Execution, verified: set[str] | None) -> Report:
        activation = execution.activation
        session = self.writer.observe_session(activation)
        creating = execution.state == "reserved"
        if creating and session is not None:
            return _report(activation, "uncertain", "unexpected_existing_session")
        if not creating and not _session_matches(activation, session):
            return _report(activation, "uncertain", "native_session_unproved")
        try:
            self._authorize(activation, verified)
        except core.Unavailable as error:
            # Preflight can itself claim a refresh before failing. Do not let
            # a launch refusal discard the reservation or clear the wave.
            if creating and activation.managed and self.store.refresh_claim(activation) is not None:
                return _report(activation, "uncertain", "worker_refresh_unresolved")
            reason = str(error)
            if reason == "initiative_execution_dependency_unproved":
                return _report(activation, "waiting", reason)
            if activation.managed:
                if reason in TEMPORARY_AUTHORITY_HOLDS or reason == "initiative_execution_authority_stopped":
                    return _report(activation, "reconciling", reason)
                if reason in {"initiative_grant_inactive", "initiative_grant_revoked", "initiative_operation_unapproved"}:
                    return _report(activation, "blocked", reason)
                if not creating and reason in {"initiative_execution_material_drift", "initiative_execution_preflight_changed"}:
                    return _report(activation, "discovery_reopened", reason)
            if reason not in {"initiative_execution_authority_stopped", "initiative_execution_material_drift",
                              "initiative_execution_preflight_changed"}:
                raise
            if creating and reason == "initiative_execution_preflight_changed":
                next_state, result = "superseded", "reprepare"
            elif reason == "initiative_execution_material_drift":
                next_state, result = "stopped", "discovery_reopened"
            else:
                next_state, result = "stopped", "blocked"
            if self.store._append(execution, next_state, reason=reason):
                return _report(activation, result, reason)
            return _report(activation, "uncertain", "execution_changed")
        claimed_state = "session_claimed" if creating else "dispatch_claimed"
        if not self.store._append(execution, claimed_state):
            return _report(activation, "uncertain", "execution_changed")
        claimed = Execution(activation, claimed_state, None, None)
        self._authorize(activation, verified)
        if creating:
            if _session_matches(activation, self.writer.create_session(activation)):
                return self._record(claimed, "session_ready")
        elif _dispatch_matches(activation, self.writer.dispatch(activation)):
            return self._record(claimed, "held" if activation.managed else "dispatched")
        return _report(activation, "uncertain", "native_response_unproved")

    def _managed_registration(self, execution: Execution, registrar: Registration, verified: set[str] | None) -> Report:
        activation = execution.activation
        if execution.state == "held":
            def claim() -> bool:
                if not _dispatch_matches(activation, self.writer.observe_dispatch(activation)):
                    raise core.Unavailable("initiative_managed_prompt_not_parked")
                self._authorize(activation, verified)
                if not self.store._append(execution, "registration_claimed"):
                    return False
                self.store.require_uncontested()
                return True

            if isinstance(registrar, GuardedRegistration):
                issued = registrar.register_parked(activation, self, claim)
            else:
                # In-process registrars without separate native locks.
                issued = claim()
                if issued:
                    registrar.register(activation, self)
            if not issued:
                return _report(activation, "uncertain", "execution_changed")
            execution = Execution(activation, "registration_claimed", None, None)
        receipt = registrar.observed(activation)
        if not _registration_matches(activation, receipt) or not _dispatch_matches(
                activation, self.writer.observe_dispatch(activation)):
            raise core.Unavailable("initiative_managed_registration_unproved")
        return self._record(execution, "registered", receipt)

    def _managed_release(self, execution: Execution, registrar: Registration, writer: ManagedWriter,
                          verified: set[str] | None, reconcile_publication: Callable[[Activation], None] | None) -> Report:
        activation = execution.activation
        if execution.state == "registered":
            events = self.store.history(activation.activation_id)
            with registrar.require_release(activation) as receipt:
                self._authorize_dependencies(activation, verified)
                if (not _registration_matches(activation, receipt) or not events
                        or events[-1] != Event("registered", receipt.receipt_digest)
                        or not _dispatch_matches(activation, writer.observe_dispatch(activation))):
                    raise core.Unavailable("initiative_managed_release_unproved")
                if not self.store._append(execution, "release_claimed"):
                    return _report(activation, "uncertain", "execution_changed")
                execution = Execution(activation, "release_claimed", None, None)
                self.store.require_uncontested()
                observed = writer.release(activation)
        else:
            observed = writer.observe_release(activation)
        if observed is None or not _release_matches(activation, observed):
            raise core.Unavailable("initiative_managed_release_unproved")
        if execution.state == "release_claimed":
            report = self._record(execution, "release_accepted")
        elif observed.delivered:
            report = self._record(execution, "dispatched")
        else:
            return _report(activation, "release_accepted")
        # A worker can publish as soon as its release is consumed. Reconcile
        # that effect before a sibling issues, without advancing the cursor twice.
        if observed.delivered and reconcile_publication is not None:
            return self._reconcile_publication(activation, report, reconcile_publication)
        return report

    def _advance_active(self, execution: Execution, verified: set[str] | None = None, *,
                        reconcile_publication: Callable[[Activation], None] | None = None) -> Report:
        activation, state = execution.activation, execution.state
        if activation.managed != (self.registration is not None):
            return _report(activation, "uncertain", "initiative_execution_mode_changed")
        try:
            if state in ISSUE_STATES:
                guard = self.reserve_guard(activation.grant_id, activation.slice_id) if self.reserve_guard else nullcontext()
                with guard:
                    if activation.managed:
                        self.store.require_uncontested()
                    if state in {"reserved", "session_ready"}:
                        with self.launch_guard(activation.grant_id) if self.launch_guard else nullcontext():
                            return self._mutate(execution, verified)
                    if self.registration is not None:
                        if state == "held":
                            return self._managed_registration(execution, self.registration, verified)
                        if self.managed_writer is not None:
                            return self._managed_release(execution, self.registration, self.managed_writer, verified,
                                                         reconcile_publication)
            if state == "session_claimed":
                if _session_matches(activation, self.writer.observe_session(activation)):
                    return self._record(execution, "session_ready")
            elif state == "dispatch_claimed":
                if _dispatch_matches(activation, self.writer.observe_dispatch(activation)):
                    return self._record(execution, "held" if activation.managed else "dispatched")
            elif self.registration is not None and state == "registration_claimed":
                return self._managed_registration(execution, self.registration, verified)
            elif self.registration is not None and self.managed_writer is not None and state in _MANAGED_STATES:
                return self._managed_release(execution, self.registration, self.managed_writer, verified,
                                             reconcile_publication)
            elif state == "dispatched":
                publication = _report(activation, state)
                if activation.managed and reconcile_publication is not None:
                    publication = self._reconcile_publication(activation, publication, reconcile_publication)
                admission = self.provider.observe_admission(activation)
                if admission is None:
                    return publication
                if _admission_matches(activation, admission):
                    # Admission does not settle an outstanding publication effect.
                    if publication.state == "uncertain":
                        return publication
                    return self._record(execution, "admitted", admission)
            elif state == "admitted" and execution.admission is not None:
                if activation.managed:
                    # A known contradiction remains authoritative even if the
                    # provider later becomes unavailable or returns no delivery.
                    self.store.result(activation)
                try:
                    delivery = self.provider.observe_delivery(activation, execution.admission)
                except PushCheckCompletionConflict as error:
                    self.store.record_completion_conflict(execution, error)
                    raise
                except _OBSERVATION_ERRORS as error:
                    if activation.managed and str(error) != "worker_result_conflict":
                        retained = self.store.result(activation)
                        if retained is not None and retained[0] == "failed":
                            # An inconclusive read cannot reopen a recorded failure.
                            return _report(activation, "blocked", PUSH_FAILURE_REASON)
                    raise
                if delivery is not None and _delivery_matches(execution.admission, delivery):
                    # The journal records a contradiction if a failure was already retained.
                    return self._record(execution, "delivered", delivery)
                retained = self.store.result(activation) if activation.managed else None
                if retained:
                    if delivery is not None or retained[0] != "failed":
                        raise core.Conflict("worker_result_conflict")
                    return _report(activation, "blocked", PUSH_FAILURE_REASON)
                if delivery is None:
                    return _report(activation, state)
        except _OBSERVATION_ERRORS as error:
            if activation.managed and str(error) == "worker_result_conflict":
                return _report(activation, "uncertain", "worker_result_conflict")
            if activation.managed and state in ISSUE_STATES and str(error) in TEMPORARY_AUTHORITY_HOLDS:
                return _report(activation, "reconciling", str(error))
            if state == "admitted" and isinstance(error, (core.Unavailable, core.Conflict)):
                # Completion is driven by this route's own protected tick, never gated on the
                # absence of the row that tick writes. A merged delivery with no row yet is
                # pending, not uncertain; a recorded failed main push check is a failure.
                outcome = str(error)
                if outcome == _PUSH_CHECKS_PENDING:
                    return _report(activation, state, "native_push_checks_pending")
                if outcome == _PUSH_CHECKS_FAILED:
                    if activation.managed and execution.admission is not None:
                        try:
                            _record_failure(self.store, execution)
                        except core.Conflict as conflict:
                            return _report(activation, "uncertain", str(conflict))
                    return _report(activation, "blocked", PUSH_FAILURE_REASON)
        return _report(activation, "uncertain", "native_observation_unproved")

    def _observe_reserved_refresh(self, activation: Activation, verified: set[str] | None = None, *,
                                  observe_only: bool = False) -> Report | None:
        try:
            claim = self.store.refresh_claim(activation)
            if claim is None:
                return None
            if observe_only:
                if (isinstance(self.registration, RefreshObserver)
                        and self.registration.observe_refresh(activation, claim)):
                    return None
                return _report(activation, "uncertain", "worker_refresh_unresolved")
            guard = self.reserve_guard(activation.grant_id, activation.slice_id) if self.reserve_guard else nullcontext()
            launch_guard = self.launch_guard(activation.grant_id) if self.launch_guard else nullcontext()
            with guard, launch_guard:
                # For a claimed refresh, exact preflight can prove the move
                # already happened; the runtime cannot issue it a second time.
                self._authorize(activation, verified)
        except _OBSERVATION_ERRORS as error:
            reason = "worker_result_conflict" if str(error) == "worker_result_conflict" else "worker_refresh_unresolved"
            return _report(activation, "uncertain", reason)
        return None

    def advance(self, grant_id: str) -> Report:
        """Reconcile or make one native mutation for an approved Initiative."""
        reports = self.advance_wave(grant_id)
        return reports[0]

    def advance_wave(self, grant_id: str, disjoint: frozenset[str] = frozenset(), *,
                     capacity: Callable[[], int] | None = None,
                     reconcile_publication: Callable[[Activation], None] | None = None,
                     reverified_delivery: Callable[[Activation], None] | None = None,
                     observe_only: bool = False) -> tuple[Report, ...]:
        """One step per retained worker; only a qualified managed graph admits siblings."""
        core._digest(grant_id)
        # Observation includes terminal push failures, even when they no longer
        # count toward admission. Their exact native outcome can still conflict.
        existing = self.store._worker_claims(grant_id, occupied_only=False)
        # Read back every issued effect, even if a different worker has an
        # inconclusive observation. No new launch until ambiguity is resolved.
        reports: list[Report] = []
        verified: set[str] = set()
        for row in existing:
            if row.state in ISSUE_STATES:
                continue
            report = self._advance_active(row, reconcile_publication=reconcile_publication)
            if report.state == "delivered":
                verified.add(row.activation.activation_id)
            if (reconcile_publication is not None and not observe_only
                    and not row.activation.managed and report.state == "dispatched"):
                report = self._reconcile_publication(row.activation, report, reconcile_publication)
            reports.append(report)
        if capacity or (observe_only and disjoint):
            for key in sorted(disjoint):
                previous = self.store.execution(grant_id, key)
                if previous is None or previous.delivery is None:
                    continue
                activation_id = previous.activation.activation_id
                reason = "worker_delivery_unverified"
                try:
                    if activation_id in verified:
                        _retained_delivery(self.store, previous.activation, previous.delivery)
                        continue
                    if self.verify_delivery(previous):
                        verified.add(activation_id)
                        if reverified_delivery is not None:
                            reverified_delivery(previous.activation)
                        continue
                except _OBSERVATION_ERRORS as error:
                    if str(error) == "worker_result_conflict":
                        reason = str(error)
                reports.append(_report(previous.activation, "uncertain", reason))
        if observe_only:
            # A reported block is a launch hold, not a final assignment outcome.
            for row in existing:
                if row.state in ISSUE_STATES:
                    hold = None
                    if row.state == "reserved" and row.activation.managed:
                        hold = self._observe_reserved_refresh(row.activation, observe_only=True)
                    reports.append(hold or _report(row.activation, "blocked", "initiative_launch_decision_unavailable"))
            return tuple(reports) or (Report("blocked", reason="initiative_launch_decision_unavailable"),)
        # A reserved refresh is already issued. Check every such claim before
        # any pending session, dispatch, registration or release can issue.
        refresh_holds: dict[str, Report] = {}
        if not any(report.state == "uncertain" for report in reports):
            for row in existing:
                if row.state == "reserved" and row.activation.managed:
                    hold = self._observe_reserved_refresh(row.activation, verified if capacity else None)
                    if hold is not None:
                        refresh_holds[row.activation.activation_id] = hold
        for row in existing:
            if row.state in ISSUE_STATES:
                hold = refresh_holds.get(row.activation.activation_id)
                if hold is not None:
                    reports.append(hold)
                elif refresh_holds or any(report.state == "uncertain" for report in reports):
                    reports.append(_report(row.activation, "blocked", "wave_uncertain"))
                else:
                    if capacity:
                        try:
                            capacity()
                        except _OBSERVATION_ERRORS:
                            reports.append(_report(row.activation, "reconciling", "initiative_qualification_changed"))
                            continue
                    reports.append(self._advance_active(row, verified if capacity else None,
                                                        reconcile_publication=reconcile_publication))
        if any(report.state == "uncertain" for report in reports):
            return tuple(reports)
        if existing and not disjoint:
            if any(report.reason != PUSH_FAILURE_REASON for report in reports) or self.store.active(grant_id):
                return tuple(reports)
        try:
            approval = self._approval(grant_id)
            if approval.mutation_stop is not None:
                state = "reconciling" if self.registration and approval.mutation_stop in TEMPORARY_AUTHORITY_HOLDS else "blocked"
                return tuple(reports) or (Report(state, reason=approval.mutation_stop),)
            selected = {item.slice_id for item in approval.slices}
            if disjoint and (not selected <= disjoint or self.registration is None):
                raise core.Invalid("initiative_worker_claims_unproved")
            all_delivered = True
            stopped: Report | None = None
            for item in approval.slices:
                previous = self.store.execution(grant_id, item.slice_id)
                if previous is not None:
                    all_delivered &= previous.state == "delivered"
                    if previous.reason is not None and stopped is None:
                        stopped = _report(
                            previous.activation,
                            "discovery_reopened" if previous.reason == "initiative_execution_material_drift" else "blocked",
                            previous.reason,
                        )
                    continue
                all_delivered = False
                try:
                    if not all(self._dependency_delivered(approval, selected, dependency, verified if capacity else None)
                               for dependency in item.depends_on):
                        continue
                    guard = self.reserve_guard(grant_id, item.slice_id) if self.reserve_guard else nullcontext()
                    # The claim nests outside the grant, including preflight
                    # which can fast-forward a prepared checkout.
                    launch_guard = self.launch_guard(grant_id) if self.launch_guard else nullcontext()
                    with guard, launch_guard:
                        # Recheck under the shared admission lock: preflight can
                        # fast-forward a prepared checkout before SQLite admission.
                        if (self.store.execution(grant_id, item.slice_id) is not None
                                or self.store.worker_busy(except_grant=grant_id if disjoint else None)):
                            reports.append(Report("target_busy", item.slice_id, reason="execution_slot_owned"))
                            if not disjoint:
                                break
                            continue
                        limit = capacity() if capacity else None
                        if limit is not None:
                            active = self.store.active(grant_id)
                            if len(active) >= limit:
                                # A competing tick may have filled the last slot with
                                # this slice since the ownership check above.
                                owned = any(row.activation.slice_id == item.slice_id for row in active)
                                reason = "execution_slot_owned" if owned else "worker_capacity"
                                reports.append(Report("target_busy", item.slice_id, reason=reason))
                                continue
                        if self.registration is not None:
                            self.store.require_uncontested()
                        launch = self.authority.preflight(approval, item.slice_id)
                        if launch is None:
                            stopped = stopped or Report("discovery_reopened", item.slice_id,
                                                        reason="initiative_execution_material_drift")
                            continue
                        activation = Activation.from_launch(approval, item.slice_id, launch,
                                                            managed=self.registration is not None)
                        reserved = self.store._reserve(activation, disjoint=disjoint, limit=limit)
                except _OBSERVATION_ERRORS as error:
                    if str(error) == "worker_result_conflict":
                        reports.append(Report("uncertain", item.slice_id, reason=str(error)))
                        break
                    if not disjoint:
                        raise
                    reason = str(error) if str(error) in {"initiative_wave_new_review_required",
                        "initiative_wave_qualification_changed"} else "initiative_execution_authority_unavailable"
                    state = "reconciling" if reason in TEMPORARY_AUTHORITY_HOLDS else "blocked"
                    reports.append(Report(state, item.slice_id, reason=reason))
                    continue
                if not reserved:
                    reports.append(_report(activation, "target_busy", "execution_slot_owned"))
                else:
                    reports.append(self._advance_active(Execution(activation, "reserved", None, None),
                                                        verified if capacity else None))
                if not disjoint or reports[-1].state == "uncertain":
                    break
        except _OBSERVATION_ERRORS:
            return tuple(reports) or (Report("blocked", reason="initiative_execution_authority_unavailable"),)
        if stopped is not None:
            reports.append(stopped)
        return tuple(reports) or (Report("complete" if all_delivered else "waiting"),)
