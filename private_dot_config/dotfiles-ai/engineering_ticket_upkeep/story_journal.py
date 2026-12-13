"""Short, fenced SQLite transactions for one shared, private Story journal."""
from collections.abc import Generator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from typing import Literal

from .reconciliation import StoryKey
from .story_effects import Intent, NativeStory, Operation, digest


class Changed(Exception):
    """Someone else advanced the outcome since the caller's last read."""


_SCHEMA = (
    """CREATE TABLE story_owner (
        outcome TEXT PRIMARY KEY, consumer TEXT NOT NULL, destination TEXT NOT NULL, work_id TEXT NOT NULL,
        generation INTEGER NOT NULL DEFAULT 0, waiting INTEGER NOT NULL DEFAULT 0,
        reference TEXT, native_id TEXT, created_scope TEXT, predecessor TEXT,
        closed INTEGER NOT NULL DEFAULT 0 CHECK (closed IN (0,1)),
        UNIQUE (consumer, destination, work_id), UNIQUE (destination, reference), UNIQUE (destination, native_id),
        CHECK ((reference IS NULL) = (native_id IS NULL)), CHECK (closed=0 OR reference IS NOT NULL)
    ) STRICT""",
    """CREATE TABLE story_attempt (
        sequence INTEGER PRIMARY KEY, outcome TEXT NOT NULL REFERENCES story_owner(outcome),
        attempt TEXT NOT NULL UNIQUE, operation TEXT NOT NULL, actor TEXT NOT NULL,
        reference TEXT, native_id TEXT, revision TEXT, source TEXT NOT NULL, scope TEXT NOT NULL,
        payload TEXT NOT NULL, proof TEXT, predecessor TEXT, remaining TEXT NOT NULL,
        disposition TEXT NOT NULL CHECK (disposition IN ('pending','unsent','rejected','verified')),
        receipt TEXT, observed_revision TEXT
    ) STRICT""",
    "CREATE UNIQUE INDEX story_claim ON story_attempt(outcome) WHERE disposition='pending'",
    """CREATE UNIQUE INDEX story_once ON story_attempt(outcome, operation)
        WHERE disposition='verified' AND operation IN ('create','comment','link')""",
    """CREATE TABLE story_member_claim (
        member TEXT PRIMARY KEY, attempt TEXT NOT NULL REFERENCES story_attempt(attempt)
    ) STRICT""",
)


@dataclass(frozen=True)
class State:
    key: StoryKey
    generation: int
    reference: str | None
    native_id: str | None
    created_scope: str | None
    predecessor: str | None
    pending: Intent | None
    comment: tuple[Intent, str] | None
    linked: bool
    legacy: bool
    waiting: bool
    closed: bool


def _identity(key: StoryKey) -> str:
    return digest((key.consumer, key.destination, key.work_id))


class Journal:
    def __init__(self, path: Path):
        # Coordinator owns creation. Never turn a missing file into an empty
        # history when reopening between reservation, dispatch and recovery.
        if str(path) == ":memory:" or path.is_symlink() or not path.is_file():
            raise sqlite3.DatabaseError("file-backed journal required")
        self.uri = path.resolve(strict=True).as_uri() + "?mode=rw"
        with self._transaction() as db:
            version, = db.execute("PRAGMA user_version").fetchone()
            schema = tuple(row[0] for row in db.execute(
                "SELECT sql FROM sqlite_schema WHERE name GLOB 'story_*' ORDER BY rowid"
            ))
            if version == 0 and not schema:
                for statement in _SCHEMA:
                    db.execute(statement)
                db.execute("PRAGMA user_version=1")
            elif version != 1 or schema != _SCHEMA:
                raise sqlite3.DatabaseError("unsupported Story journal")
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)] or db.execute(
                "PRAGMA foreign_key_check"
            ).fetchone():
                raise sqlite3.DatabaseError("invalid Story journal")

    @contextmanager
    def _transaction(self) -> Generator[sqlite3.Connection, None, None]:
        with closing(sqlite3.connect(self.uri, uri=True, timeout=1)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _load(db: sqlite3.Connection, key: StoryKey) -> State:
        outcome = _identity(key)
        db.execute(
            "INSERT INTO story_owner(outcome, consumer, destination, work_id) VALUES (?,?,?,?) "
            "ON CONFLICT(outcome) DO NOTHING",
            (outcome, key.consumer, key.destination, key.work_id),
        )
        generation, reference, native_id, scope, predecessor, waiting, closed = db.execute(
            "SELECT generation, reference, native_id, created_scope, predecessor, waiting, closed "
            "FROM story_owner WHERE outcome=?", (outcome,),
        ).fetchone()
        legacy = db.execute("SELECT 1 FROM intent WHERE destination=? AND work_id=?",
                            (key.destination, key.work_id)).fetchone() is not None
        pending = comment = None
        linked = created = False
        for disposition, receipt, *values in db.execute(
            "SELECT disposition, receipt, attempt, operation, actor, reference, native_id, revision, "
            "source, scope, payload, proof, predecessor FROM story_attempt WHERE outcome=? "
            "AND (disposition='pending' OR (disposition='verified' AND operation IN ('create','comment','link')))",
            (outcome,),
        ):
            intent = Intent(key, *values)
            if disposition == "pending":
                pending = intent
            elif intent.operation == "create":
                created = True
                if not native_id or scope != intent.scope or predecessor != intent.predecessor:
                    raise sqlite3.DatabaseError("lost creation mapping")
            elif intent.operation == "comment":
                comment = (intent, receipt)
            else:
                linked = True
        if created != (scope is not None):
            raise sqlite3.DatabaseError("inconsistent creation history")
        return State(key, generation, reference, native_id, scope, predecessor, pending, comment,
                     linked, legacy, bool(waiting), bool(closed))

    def load(self, key: StoryKey) -> State:
        with self._transaction() as db:
            return self._load(db, key)

    @contextmanager
    def _advance(self, state: State) -> Generator[sqlite3.Connection, None, None]:
        with self._transaction() as db:
            if self._load(db, state.key) != state:
                raise Changed
            db.execute("UPDATE story_owner SET generation=generation+1, waiting=0 WHERE outcome=?",
                       (_identity(state.key),))
            yield db

    def defer(self, state: State) -> None:
        if state.pending is None and not state.waiting:
            with self._advance(state) as db:
                db.execute("UPDATE story_owner SET waiting=1 WHERE outcome=?", (_identity(state.key),))

    def remember(self, state: State, native: NativeStory) -> None:
        """An approved mapping and closed history survive even a read-only convergence."""
        if state.pending or (state.reference and not state.waiting and state.closed == native.issue.closed):
            return
        with self._advance(state) as db:
            db.execute("UPDATE story_owner SET reference=?, native_id=?, closed=? WHERE outcome=?",
                       (native.issue.reference, native.native_id, native.issue.closed, _identity(state.key)))

    def reserve(self, state: State, intent: Intent, remaining: tuple[Operation, ...],
                members: frozenset[str]) -> State:
        outcome = _identity(state.key)
        with self._advance(state) as db:
            if state.pending or state.closed or (intent.operation == "create" and (state.reference or state.legacy)):
                raise Changed
            if intent.reference and not state.reference:
                # Explicit adoption has already passed exact, open native readback.
                db.execute("UPDATE story_owner SET reference=?, native_id=? WHERE outcome=?",
                           (intent.reference, intent.native_id, outcome))
            db.execute(
                "INSERT INTO story_attempt(outcome, attempt, operation, actor, reference, native_id, revision, "
                "source, scope, payload, proof, predecessor, remaining, disposition) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'pending')",
                (outcome, intent.attempt, intent.operation, intent.actor, intent.reference, intent.native_id,
                 intent.revision, intent.source, intent.scope, intent.payload, intent.proof, intent.predecessor,
                 ",".join(remaining)),
            )
            # A different saved event may project some of the same work under
            # a new key. Retain these claims until this exact attempt resolves.
            for member in members:
                claimed = db.execute(
                    "INSERT INTO story_member_claim VALUES (?,?) ON CONFLICT(member) DO NOTHING",
                    (digest((*state.key.target, member)), intent.attempt),
                ).rowcount
                if not claimed:
                    raise Changed
            return self._load(db, state.key)

    def finish(self, state: State, disposition: Literal["unsent", "rejected", "verified"],
               receipt: str | None = None, *, reference: str | None = None,
               native_id: str | None = None, revision: str | None = None, closed: bool = False) -> None:
        intent = state.pending
        if intent is None:
            raise Changed
        with self._advance(state) as db:
            if disposition == "verified" and intent.operation == "create":
                db.execute(
                    "UPDATE story_owner SET reference=?, native_id=?, created_scope=?, predecessor=? WHERE outcome=?",
                    (reference, native_id, intent.scope, intent.predecessor, _identity(state.key)),
                )
            if closed:
                db.execute("UPDATE story_owner SET closed=1 WHERE outcome=?", (_identity(state.key),))
            db.execute("DELETE FROM story_member_claim WHERE attempt=?", (intent.attempt,))
            db.execute(
                "UPDATE story_attempt SET disposition=?, receipt=?, observed_revision=? "
                "WHERE attempt=? AND disposition='pending'",
                (disposition, receipt, revision, intent.attempt),
            )
