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
TerminalResolutions = tuple[tuple[Literal["Done"], str], tuple[Literal["Won't Do"], str]]


def approved_resolutions(binding: object) -> dict[Status, str] | None:
    """Validate the same ordered pair for offline projection and guarded writes."""
    if binding is None:
        return None
    order = tuple(state for state in get_args(Status) if state in TERMINAL)
    if not isinstance(binding, tuple) or len(binding) != len(order):
        raise ValueError("jira_invalid_terminal_resolutions")
    approved: dict[Status, str] = {}
    for entry, expected in zip(binding, order):
        if (not isinstance(entry, tuple) or len(entry) != 2 or entry[0] != expected
                or not isinstance(entry[1], str) or not re.fullmatch(r"0|[1-9][0-9]{0,127}", entry[1])
                or entry[1] in approved.values()):
            raise ValueError("jira_invalid_terminal_resolutions")
        approved[expected] = entry[1]
    return approved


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
    terminal_resolutions: TerminalResolutions | None = None

    @property
    def shared_terminal(self) -> bool:
        states = dict(self.workflow)
        return states["Done"] == states["Won't Do"]

    @property
    def scope(self) -> str:
        """Stable across new event, content and delivery revisions, not new ownership."""
        work, request = self.story.work, self.story.request
        identity = (
            work.key.consumer, work.key.destination, work.key.work_id, work.kind, sorted(work.members),
            request.issue_key, sorted(request.fields), request.full_description, self.native_id,
            self.story.approval.declaration.managed_fields,
            self.actor, sorted(self.operations), sorted(self.workflow), self.predecessor_id,
            (work.predecessor.key.work_id, work.predecessor.reference) if work.predecessor else None,
        )
        return digest(identity if self.terminal_resolutions is None else (*identity, self.terminal_resolutions))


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
    terminal_resolutions: TerminalResolutions | None = None

    def accepts(self, grant: Grant) -> bool:
        declaration = grant.story.approval.declaration
        states = dict(grant.workflow)
        if self.terminal_resolutions != grant.terminal_resolutions:
            return False
        try:
            approved = approved_resolutions(self.terminal_resolutions)
        except ValueError:
            return False
        if approved and self.target.destination.provider != "jira":
            return False
        if states.keys() != set(get_args(Status)) or len(states) != len(grant.workflow):
            return False
        if not all(isinstance(value, str) for value in states.values()):
            return False
        values = {value.casefold() for value in states.values()}
        if grant.shared_terminal:
            if (not approved or len(values) != len(states) - 1
                    or not all(re.fullmatch(r"0|[1-9][0-9]{0,127}", value) for value in states.values())):
                return False
        elif len(values) != len(states):
            return False
        return (
            self.target.capability == "issues" and self.target.destination.board_id is None
            and self.target.destination.issue_identity() == declaration.destination.issue_identity()
            and self.actor == grant.actor and identifier(self.actor)
            and self.single_attempt is True and self.lossless is True and self.exact_readback is True
            and type(self.conditional) is bool
            and type(self.timeout_seconds) is int and 0 < self.timeout_seconds <= 60
            and bool(grant.operations) and grant.operations <= set(get_args(Operation))
            and self.workflow == grant.workflow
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
    resolution_id: str | None = None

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

    def lifecycle(self, workflow: Workflow, terminal_resolutions: TerminalResolutions | None = None) -> Status | None:
        """A terminal label on an open issue is only an intermediate step."""
        if self.kind == "Story":
            active = {self.status}
            states = dict(workflow)
            if states.get("Done") == states.get("Won't Do"):
                approved = approved_resolutions(terminal_resolutions)
                if not approved or (not self.issue.closed and self.resolution_id is not None):
                    return None
                if self.issue.closed:
                    return next((state for state, resolution in approved.items()
                                 if states.get(state) == self.status and resolution == self.resolution_id), None)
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
