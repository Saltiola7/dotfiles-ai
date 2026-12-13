"""Read-only Story proposals from projected authority, coverage and delivery facts."""
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal, Protocol


Status = Literal["To Do", "In Progress", "In Review", "Done", "Won't Do"]
Action = Literal[
    "skip", "hold", "pending", "adopt", "noop", "create", "update", "follow_up",
    "split", "carry", "missing_work",
]
Fields = frozenset[tuple[str, str]]
MANAGED_FIELDS = frozenset({"title", "description", "status"})


@dataclass(frozen=True, order=True)
class StoryKey:
    consumer: str
    destination: str  # The declaration's canonical issue identity, excluding boards.
    work_id: str

    @property
    def target(self) -> tuple[str, str]:
        return self.consumer, self.destination


@dataclass(frozen=True)
class Binding:
    key: StoryKey
    source_revision: str
    managed_fields: frozenset[str]
    enabled: bool = True


@dataclass(frozen=True)
class Issue:
    key: StoryKey  # Scope of the coverage observation, including plausible matches.
    reference: str
    revision: str
    closed: bool | None
    exact: bool
    fields: Fields = frozenset()


@dataclass(frozen=True)
class Work:
    key: StoryKey
    source_revision: str
    kind: Literal["initiative", "standalone", "outside"]
    members: frozenset[str]
    fields: Fields = frozenset()
    approved: bool = True
    opted_out: bool = False
    predecessor: Issue | None = None


@dataclass(frozen=True)
class Member:
    id: str
    phase: Literal["planned", "active", "review", "retired"]
    delivered: bool | None  # All required delivery verified, disproved, or unknown.
    evidence: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Progress:
    key: StoryKey
    members: frozenset[Member] = frozenset()
    accepted: bool | None = None
    evidence_complete: bool | None = None
    pending_follow_up: bool | None = None
    rejected: bool = False
    fresh: bool = True


@dataclass(frozen=True)
class Inventory:
    key: StoryKey
    complete: bool
    issues: frozenset[Issue] = frozenset()
    approved_issue: str | None = None
    provider_available: bool = True
    uncertain_intent: bool = False
    fresh: bool = True


@dataclass(frozen=True)
class Refinement:
    key: StoryKey
    period: str
    accepted_members: frozenset[str] | None = None
    remainder: StoryKey | None = None  # Projected identity for a split proposal.
    changes: frozenset[str] = frozenset()
    baseline: frozenset[str] = frozenset()
    covered_changes: frozenset[str] = frozenset()
    attribution_complete: bool = True

    @property
    def uncovered(self) -> frozenset[str]:
        return self.changes - self.baseline - self.covered_changes


@dataclass(frozen=True)
class Decision:
    key: StoryKey
    action: Action
    reason: str
    issue: str | None = None
    issue_revision: str | None = None
    predecessor: str | None = None
    status: Status | None = None
    changes: tuple[tuple[str, str], ...] = ()
    evidence: tuple[str, ...] = ()
    accepted: tuple[str, ...] = ()
    remaining: tuple[str, ...] = ()
    remainder: StoryKey | None = None
    period: str | None = None


class _Keyed(Protocol):
    @property
    def key(self) -> StoryKey: ...


def _group[T: _Keyed](facts: Iterable[T]) -> dict[StoryKey, set[T]]:
    groups: dict[StoryKey, set[T]] = defaultdict(set)
    for fact in facts:
        groups[fact.key].add(fact)
    return groups


def _same_issue_claims(inventories: Iterable[Inventory]) -> set[StoryKey]:
    claims: dict[tuple[str, str, str], set[StoryKey]] = defaultdict(set)
    for inventory in inventories:
        references = {issue.reference for issue in inventory.issues}
        if inventory.approved_issue is not None:
            references.add(inventory.approved_issue)
        for reference in references:
            claims[(*inventory.key.target, reference)].add(inventory.key)
    return {key for owners in claims.values() if len(owners) > 1 for key in owners}


def _overlapping_changes(refinements: Iterable[Refinement], outside: set[StoryKey]) -> set[StoryKey]:
    claims: dict[tuple[str, str, str, str], set[StoryKey]] = defaultdict(set)
    for refinement in refinements:
        if refinement.key in outside and refinement.attribution_complete:
            for change in refinement.uncovered:
                claims[(*refinement.key.target, refinement.period, change)].add(refinement.key)
    return {key for owners in claims.values() if len(owners) > 1 for key in owners}


def _evidence(members: Iterable[Member]) -> tuple[str, ...]:
    return tuple(sorted({ref for member in members for ref in member.evidence}))


def outcome_status(work: Work, progress: Progress) -> Status:
    """Evaluate admitted member evidence independently of the native open/closed flag."""
    if progress.rejected:
        return "Won't Do"
    members = {member.id: member for member in progress.members}
    all_delivered = bool(work.members) and all(
        member in members and members[member].delivered is True for member in work.members
    )
    if (all_delivered and progress.accepted is True and progress.evidence_complete is True
            and progress.pending_follow_up is False):
        return "Done"
    if progress.pending_follow_up is True or any(
        member.phase in {"active", "retired"} and member.delivered is not True
        for member in members.values()
    ):
        return "In Progress"
    if any(member.phase == "review" or member.delivered is True for member in members.values()):
        unfinished = bool(work.members - members.keys()) or any(
            member.phase == "planned" and member.delivered is not True for member in members.values()
        )
        return "In Progress" if unfinished else "In Review"
    return "In Progress" if work.kind == "standalone" else "To Do"


def _issue_decision(key: StoryKey, action: Action, reason: str, issue: Issue) -> Decision:
    return Decision(key, action, reason, issue=issue.reference, issue_revision=issue.revision)


def _rollover(work: Work, issue: Issue, refinement: Refinement, members: dict[str, Member],
              status: Status) -> Decision | None:
    accepted = refinement.accepted_members
    if (not refinement.period or not refinement.attribution_complete or accepted is None
            or not accepted <= work.members
            or any(member not in members or members[member].delivered is not True for member in accepted)):
        return _issue_decision(work.key, "hold", "unverified_period_acceptance", issue)
    if not accepted:
        return Decision(work.key, "carry", "nothing_accepted_in_period", issue=issue.reference,
                        issue_revision=issue.revision, period=refinement.period)
    if accepted == work.members:
        if status == "Done":
            return None
        return _issue_decision(work.key, "hold", "completion_not_verified", issue)
    remainder = refinement.remainder
    if (remainder is None or not remainder.work_id or remainder.target != work.key.target
            or remainder == work.key):
        return _issue_decision(work.key, "hold", "invalid_remainder_identity", issue)
    return Decision(
        work.key, "split", "partially_accepted_in_period", issue=issue.reference,
        issue_revision=issue.revision, predecessor=issue.reference,
        evidence=_evidence(members[member] for member in accepted),
        accepted=tuple(sorted(accepted)), remaining=tuple(sorted(work.members - accepted)),
        remainder=remainder, period=refinement.period,
    )


def _decide(work: Work, binding: Binding | None, inventory: Inventory | None,
            progress: Progress, refinement: Refinement | None, overlap: bool) -> Decision:
    key = work.key
    if work.opted_out or (binding is not None and not binding.enabled):
        return Decision(key, "skip", "disabled")
    desired = dict(work.fields)
    if (binding is None or not all((*key.target, key.work_id, work.source_revision))
            or binding.source_revision != work.source_revision
            or (work.kind != "outside" and (not work.approved or not work.members))
            or not binding.managed_fields <= MANAGED_FIELDS
            or not desired.keys() <= binding.managed_fields - {"status"}
            or len(desired) != len(work.fields)):
        return Decision(key, "hold", "unapproved_or_stale_binding")
    if inventory is None:
        return Decision(key, "hold", "missing_coverage")
    if inventory.uncertain_intent or not inventory.provider_available:
        return Decision(key, "pending", "uncertain_intent" if inventory.uncertain_intent else "provider_unavailable")
    if not inventory.complete or not inventory.fresh or overlap or len(inventory.issues) > 1:
        return Decision(key, "hold", "incomplete_or_conflicting_coverage")
    issue = next(iter(inventory.issues), None)
    if issue and (issue.key != key or not issue.reference or not issue.revision or issue.closed is None
                  or len(dict(issue.fields)) != len(issue.fields)):
        return Decision(key, "hold", "invalid_issue_observation")
    if inventory.approved_issue is not None and (
        issue is None or issue.reference != inventory.approved_issue or not issue.exact
    ):
        return Decision(key, "hold", "approved_issue_not_verified")
    if work.kind == "outside":
        if refinement is None or not refinement.period or not refinement.attribution_complete:
            return Decision(key, "hold", "unverified_change_attribution")
        if issue and not issue.exact:
            return _issue_decision(key, "hold", "unverified_change_coverage", issue)
        if issue or not refinement.uncovered:
            return Decision(key, "noop", "no_uncovered_work")
        return Decision(key, "missing_work", "uncovered_period_changes",
                        evidence=tuple(sorted(refinement.uncovered)), period=refinement.period)
    predecessor = work.predecessor
    if predecessor and (predecessor.key.target != key.target or not predecessor.key.work_id
                        or predecessor.key == key or not predecessor.exact or not predecessor.reference
                        or not predecessor.revision or predecessor.closed is None
                        or (issue and predecessor.reference == issue.reference)):
        return Decision(key, "hold", "invalid_predecessor")
    members = {member.id: member for member in progress.members}
    if not progress.fresh or len(members) != len(progress.members) or not members.keys() <= work.members:
        return Decision(key, "hold", "stale_or_conflicting_progress")
    evidence = _evidence(members.values())
    if issue is None:
        status: Status = "To Do" if work.kind == "initiative" else "In Progress"
        if "status" in binding.managed_fields:
            desired["status"] = status
        return Decision(key, "follow_up" if predecessor else "create", "complete_gap",
                        predecessor=predecessor.reference if predecessor else None,
                        status=status, changes=tuple(sorted(desired.items())), evidence=evidence)
    if inventory.approved_issue is None:
        return _issue_decision(key, "adopt", "explicit_adoption_required", issue)
    if issue.closed:
        return _issue_decision(key, "noop", "preserve_closed_story", issue)

    status = outcome_status(work, progress)
    if refinement is not None and status != "Won't Do":
        rollover = _rollover(work, issue, refinement, members, status)
        if rollover is not None:
            return rollover
    if "status" in binding.managed_fields:
        desired["status"] = status
    current = dict(issue.fields)
    changes = tuple(sorted((field, value) for field, value in desired.items() if current.get(field) != value))
    return Decision(key, "update" if changes else "noop",
                    "managed_fields_differ" if changes else "already_current",
                    issue=issue.reference, issue_revision=issue.revision,
                    predecessor=predecessor.reference if predecessor else None,
                    status=status, changes=changes, evidence=evidence,
                    period=refinement.period if refinement else None)


def plan(work: Iterable[Work], bindings: Iterable[Binding], inventories: Iterable[Inventory],
         progress: Iterable[Progress] = (), refinement: Iterable[Refinement] = ()) -> tuple[Decision, ...]:
    """Return one proposal per outcome; contradictory snapshots hold only affected work."""
    outcomes = _group(work)
    authority = _group(bindings)
    coverage = _group(inventories)
    delivery = _group(progress)
    periods = _group(refinement)
    overlap = _same_issue_claims(item for group in coverage.values() for item in group)
    outside = {key for key, group in outcomes.items() if any(item.kind == "outside" for item in group)}
    overlap |= _overlapping_changes((item for group in periods.values() for item in group), outside)
    decisions: list[Decision] = []
    for key, observations in sorted(outcomes.items()):
        bound = authority.get(key, set())
        inventory = coverage.get(key, set())
        current = delivery.get(key, set())
        period = periods.get(key, set())
        if len(observations) != 1 or any(len(group) > 1 for group in (bound, inventory, current, period)):
            decisions.append(Decision(key, "hold", "contradictory_facts"))
            continue
        decisions.append(_decide(
            next(iter(observations)), next(iter(bound), None), next(iter(inventory), None),
            next(iter(current), Progress(key)), next(iter(period), None), key in overlap,
        ))
    return tuple(decisions)
