"""The synthetic Story port. Discovery grants and adapter capabilities are independent."""
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Literal, Protocol, get_args

from .declaration import VerifiedTarget
from .event_preview import Story
from .reconciliation import Inventory, Issue, Status, StoryKey
from .render import ArtifactPin


Operation = Literal["create", "title", "description", "status", "labels", "link", "comment", "close"]
Workflow = tuple[tuple[Status, str], ...]
Changes = tuple[tuple[str, str], ...]
TERMINAL = {"Done", "Won't Do"}


def digest(value: object) -> str:
    return sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def identifier(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value) is not None


@dataclass(frozen=True)
class Grant:
    """Trusted current scope, including the exact saved work and approved native mapping."""

    story: Story
    actor: str
    operations: frozenset[Operation]
    workflow: Workflow
    native_id: str | None = None
    predecessor_id: str | None = None
    completion: ArtifactPin | None = None  # Path and digest of the approved completion projection.
    remainder: tuple[Issue, str] | None = None  # Approved split: issue and immutable native ID.

    @property
    def scope(self) -> str:
        """Stable across new event, content and delivery revisions, not new ownership."""
        work, request = self.story.work, self.story.request
        return digest((
            work.key.consumer, work.key.destination, work.key.work_id, work.kind, sorted(work.members),
            request.issue_key, sorted(request.fields), request.full_description, self.native_id,
            self.story.approval.declaration.managed_fields,
            self.actor, sorted(self.operations), sorted(self.workflow), self.predecessor_id,
            (work.predecessor.key.work_id, work.predecessor.reference) if work.predecessor else None,
        ))


Grants = Callable[[], tuple[Grant, ...]]


@dataclass(frozen=True)
class Qualification:
    target: VerifiedTarget
    actor: str
    operations: frozenset[Operation]
    workflow: Workflow
    timeout_seconds: int
    single_attempt: bool
    lossless: bool
    exact_readback: bool
    conditional: bool

    def accepts(self, grant: Grant) -> bool:
        declaration = grant.story.approval.declaration
        states = dict(grant.workflow)
        return (
            self.target.capability == "issues" and self.target.destination.board_id is None
            and self.target.destination.issue_identity() == declaration.destination.issue_identity()
            and self.actor == grant.actor and identifier(self.actor)
            and self.single_attempt is True and self.lossless is True and self.exact_readback is True
            and type(self.conditional) is bool
            and type(self.timeout_seconds) is int and 0 < self.timeout_seconds <= 60
            and bool(grant.operations) and grant.operations <= set(get_args(Operation))
            and self.workflow == grant.workflow and states.keys() == set(get_args(Status))
            and len(states) == len(grant.workflow) == len({value.casefold() for value in states.values()})
            and all(value and value == value.strip() and value.isprintable()
                    and value.casefold() != "kind/story" and len(value.encode()) <= 128
                    for value in states.values())
        )


@dataclass(frozen=True)
class Summary:
    reference: str
    actor: str
    body: str
    proof: str


@dataclass(frozen=True)
class NativeStory:
    """Exact read. Only attributed completion markers appear in summaries."""

    issue: Issue
    native_id: str
    kind: str
    status: str | None = None
    labels: frozenset[str] = frozenset()
    predecessor: str | None = None
    summaries: tuple[Summary, ...] = ()

    def matches(self, key: StoryKey, jira: bool) -> bool:
        issue = self.issue
        return (
            issue.key == key and issue.exact is True and type(issue.closed) is bool
            and identifier(self.native_id) and identifier(issue.reference) and identifier(issue.revision)
            and self.kind == ("Story" if jira else "issue")
            and len(dict(issue.fields)) == len(issue.fields)
            and dict(issue.fields).keys() == {"title", "description"}
            and all(isinstance(value, str) for _, value in issue.fields)
        )

    def lifecycle(self, workflow: Workflow) -> Status | None:
        """A terminal label on an open issue is only an intermediate step."""
        if self.kind == "Story":
            active = {self.status}
        else:
            if "kind/story" not in self.labels:
                return None
            active = self.labels.intersection(dict(workflow).values())
        return next((state for state, value in workflow
                     if active == {value} and self.issue.closed == (state in TERMINAL)), None)


@dataclass(frozen=True)
class Intent:
    """Only identifiers and digests survive dispatch; attempt is never an event ID."""

    key: StoryKey
    attempt: str
    operation: Operation
    actor: str
    reference: str | None
    native_id: str | None
    revision: str | None
    source: str
    scope: str
    payload: str
    proof: str | None
    predecessor: str | None


@dataclass(frozen=True)
class Effect:
    intent: Intent
    changes: Changes


@dataclass(frozen=True)
class Observation:
    """Unique native attribution to this attempt, not a transport acknowledgement.

    Rejected means the service conclusively refused this specific attempt and
    it cannot take effect later. Absence, including an empty search, is unknown.
    """

    outcome: Literal["applied", "rejected"]
    key: StoryKey
    attempt: str
    actor: str
    receipt: str
    native: NativeStory | None = None


class StoryAdapter(Protocol):
    """One qualified destination, finite deadline per call, no hidden retries.

    Inventory covers all states, pages and overlaps. Apply only the given
    operation to an open issue, conditionally on revision where supported.
    Labels operate on the approved workflow subset, never the whole label list.
    Observe returns the attributed native result, or None for uncertainty.
    """

    @property
    def qualification(self) -> Qualification: ...
    def inventory(self, key: StoryKey) -> Inventory: ...
    def read(self, key: StoryKey, reference: str) -> NativeStory | None: ...
    def apply(self, effect: Effect) -> None: ...
    def observe(self, intent: Intent) -> Observation | None: ...


@dataclass(frozen=True)
class Result:
    key: StoryKey | None
    status: Literal["skipped", "held", "pending", "unchanged", "verified"]
    reason: str
    step: Operation | None = None
