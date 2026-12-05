"""Source-only coordinator. Only tests supply tracker and fallback adapters."""
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sqlite3
from typing import Protocol


@dataclass(frozen=True)
class Issue:
    key: str
    revision: str
    description: str


@dataclass(frozen=True)
class Coverage:
    complete: bool
    exact: tuple[Issue, ...] = ()
    ambiguous: bool = False


@dataclass(frozen=True)
class Approval:
    destination: str
    work_id: str
    description: str
    issue_key: str | None = None
    full_description: bool = False


class Tracker(Protocol):
    destination: str

    def search(self, work_id: str) -> Coverage: ...
    def create(self, work_id: str, description: str) -> None: ...
    def read(self, key: str) -> Issue: ...
    def replace_description(self, key: str, revision: str, description: str) -> bool: ...


class Fallback(Protocol):
    def retain(self, approval: Approval) -> None: ...
    def remove(self, approval: Approval) -> None: ...


class TrackerUnavailable(Exception):
    """The tracker cannot currently answer a read or confirm a mutation."""


class Coordinator:
    def __init__(self, journal: Path):
        self.journal = journal
        with closing(sqlite3.connect(journal)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS intent (destination TEXT, work_id TEXT, description_digest TEXT NOT NULL, "
                "PRIMARY KEY (destination, work_id))"
            )

    def upkeep(
        self, approval: Approval, tracker: Tracker, *,
        enabled: bool = False, fallback: Fallback | None = None,
    ) -> str:
        if (not enabled or not approval.work_id or not approval.destination
                or tracker.destination != approval.destination):
            return "held"
        identity = (approval.destination, approval.work_id)
        try:
            coverage = tracker.search(approval.work_id)
            if not coverage.complete or coverage.ambiguous or len(coverage.exact) > 1:
                return "held"
            if coverage.exact:
                issue = coverage.exact[0]
                if approval.issue_key is not None and approval.issue_key != issue.key:
                    return "held"
                if approval.full_description and approval.issue_key == issue.key:
                    current = tracker.read(issue.key)
                    if current.description != approval.description and not tracker.replace_description(
                        current.key, current.revision, approval.description,
                    ):
                        return "held"
                if fallback is not None:
                    with closing(sqlite3.connect(self.journal)) as db:
                        dispatched = db.execute(
                            "SELECT description_digest FROM intent WHERE destination = ? AND work_id = ?",
                            identity,
                        ).fetchone()
                    if dispatched:
                        observed = tracker.read(issue.key)
                        if sha256(observed.description.encode()).hexdigest() == dispatched[0]:
                            fallback.remove(approval)
                return issue.key
            if approval.issue_key is not None:
                return "held"

            # Persist the claim before dispatch. A loser must never send a second create.
            with closing(sqlite3.connect(self.journal)) as db, db:
                claimed = db.execute(
                    "INSERT OR IGNORE INTO intent VALUES (?, ?, ?)",
                    (*identity, sha256(approval.description.encode()).hexdigest()),
                ).rowcount
            if not claimed:
                return "pending"
            tracker.create(approval.work_id, approval.description)
            return "pending"
        except (TrackerUnavailable, TimeoutError):
            if fallback is not None:
                fallback.retain(approval)
            return "pending"

    def allocate_jira(
        self,
        current_points: "AllocationReader",
        apply: "AllocationWriter",
        *,
        points: int,
        approved: bool,
    ) -> bool:
        """Apply an already approved allocation against a complete fresh inventory.

        The reader excludes the issue being updated. The prototype serializes all
        planning calls sharing its journal, including read and fake write.
        """
        if not approved or points < 0:
            return False
        with closing(sqlite3.connect(self.journal)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            existing = current_points()
            if existing is None or any(value < 0 for value in existing):
                return False
            if sum(existing) + points > 8:
                return False
            apply()
            return True


class AllocationReader(Protocol):
    def __call__(self) -> tuple[int, ...] | None: ...


class AllocationWriter(Protocol):
    def __call__(self) -> None: ...
