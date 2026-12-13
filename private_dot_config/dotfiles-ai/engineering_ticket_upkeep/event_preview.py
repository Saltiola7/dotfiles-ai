"""Bind saved lifecycle events to read-only Story proposals.

The reader is a trusted, in-process boundary. This module selects no provider
transport or enrollment store and never receives authority from notice fields.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from pathlib import Path
import re
import subprocess
from typing import Literal, Protocol

from .checkpoint import _git, _read_blob
from .declaration import DiscoveryApproval, WorkScope, bind_approval
from .post_lock import Enrollment as CheckpointEnrollment, _matches_origin
from .reconciliation import Binding, Decision, Inventory, MANAGED_FIELDS, Progress, Refinement, StoryKey, Work, plan
from .render import RenderApproval, render_description


EventKind = Literal[
    "initiative_approved", "standalone_registered", "gate_commit", "review",
    "publication", "verified_delivery", "refinement",
]
Evidence = Literal[
    "approved_grouping", "registration", "saved_gate_commit", "saved_review",
    "frozen_publication", "verified_delivery", "approved_period",
]
_EVIDENCE: dict[EventKind, Evidence] = {
    "initiative_approved": "approved_grouping",
    "standalone_registered": "registration",
    "gate_commit": "saved_gate_commit",
    "review": "saved_review",
    "publication": "frozen_publication",
    "verified_delivery": "verified_delivery",
    "refinement": "approved_period",
}
_OID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_LOCATOR = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")


@dataclass(frozen=True)
class Enrollment(CheckpointEnrollment):
    allow_standalone: bool = False


@dataclass(frozen=True)
class Notice:
    kind: EventKind
    worktree: Path
    locator: str
    revision: str
    gates: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Story:
    work: Work
    request: WorkScope
    approval: DiscoveryApproval
    rendering: RenderApproval | None = None
    paths: tuple[tuple[str, str], ...] = ()
    progress: Progress | None = None
    refinement: Refinement | None = None
    # Members whose saved completion evidence accounts for their actual delivery.
    verified_members: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SavedEvent:
    notice: Notice
    head: str
    evidence: Evidence
    stories: tuple[Story, ...]


class ReadFacts(Protocol):
    """Verify consumer identity and project saved evidence, never request writes.

    Return one saved event only if the locator and revision identify an
    authoritative lifecycle result. For Gate Commit, include the saved commit
    and gate set; for delivery, require the existing verified source proof.
    Read issue coverage for the exact consumer, issue target and work identity.
    """

    def enrollments(self, worktree: Path) -> tuple[Enrollment, ...]: ...
    def saved_event(self, notice: Notice) -> SavedEvent | None: ...
    def inventory(self, key: StoryKey) -> Inventory: ...


@dataclass(frozen=True)
class Preview:
    status: Literal["skip", "hold", "pending", "planned"]
    reason: str
    decisions: tuple[Decision, ...] = ()


def _event_matches(notice: Notice, saved: SavedEvent, enrollment: Enrollment) -> bool:
    if (saved.notice != notice or _EVIDENCE.get(notice.kind) != saved.evidence
            or not _OID.fullmatch(saved.head) or not _matches_origin(notice.worktree, enrollment.repository)
            or _git(notice.worktree, "rev-parse", "--show-prefix").strip()):
        return False
    if notice.kind == "gate_commit":
        return bool(notice.gates and saved.head == notice.revision
                    and _git(notice.worktree, "rev-parse", "--verify", "HEAD^{commit}").strip()
                    == saved.head.encode("ascii"))
    return not notice.gates


def _progress_section(work: Work, progress: Progress | None) -> str:
    """Preview and sync must agree even when only some members have reported."""
    if not work.members or work.kind == "outside":
        return ""
    members = {member.id: member for member in progress.members} if progress else {}
    lines = ["", "## Progress", ""]
    for name in sorted(work.members):
        member = members.get(name)
        if not _LOCATOR.fullmatch(name) or (member and member.phase not in {"planned", "active", "review", "retired"}):
            raise ValueError("invalid member projection")
        verified = member is not None and member.delivered is True
        phase = member.phase if member else "awaiting evidence"
        lines.append(f"- [{'x' if verified else ' '}] {name}: {'delivered' if verified else phase}")
    return "\n".join(lines) + "\n"


def _resolve_story(story: Story, event: SavedEvent, enrollment: Enrollment,
                   committed: tuple[str, str]) -> tuple[Work, Binding, Progress | None]:
    work, request = story.work, story.request
    key, notice = work.key, event.notice
    repository = enrollment.repository
    if (key.consumer != f"{repository.origin}/{repository.repository}" or key.work_id != request.work_id
            or request.capability != "issues" or not request.fields <= MANAGED_FIELDS
            or not _OID.fullmatch(work.source_revision)
            or (work.kind != "outside" and (not work.approved or not work.members))
            or (work.kind == "standalone" and enrollment.allow_standalone is not True)
            or (work.kind == "outside" and notice.kind != "refinement")
            or (notice.kind == "initiative_approved" and work.kind != "initiative")
            or (notice.kind == "standalone_registered" and work.kind != "standalone")):
        raise ValueError("invalid work scope")
    authority = bind_approval(
        notice.worktree, repository, enrollment.targets, story.approval, request,
        enabled=True, committed_declaration=committed,
    )
    if authority.declaration is None or authority.declaration.destination.issue_identity() != key.destination:
        raise ValueError("invalid issue binding")

    progress = story.progress
    if (story.refinement is not None and (notice.kind != "refinement" or story.refinement.key != key)
            or (notice.kind == "refinement" and story.refinement is None)
            or (progress is None and story.verified_members)):
        raise ValueError("invalid event projection")
    if progress is not None:
        members = {member.id for member in progress.members}
        if (progress.key != key or not progress.fresh or len(members) != len(progress.members)
                or not members <= work.members or not story.verified_members <= members):
            raise ValueError("invalid progress identity")
        progress = replace(progress, members=frozenset(
            replace(member, delivered=None) if member.delivered is True and member.id not in story.verified_members
            else member for member in progress.members
        ))

    fields = dict(work.fields)
    if fields.keys() - (request.fields & {"title"}) or len(fields) != len(work.fields):
        raise ValueError("invalid projected fields")
    if work.source_revision != event.head:
        _git(notice.worktree, "merge-base", "--is-ancestor", work.source_revision, event.head)
    if "description" in request.fields:
        rendering = story.rendering
        paths = dict(story.paths)
        if (rendering is None or rendering.issue_type != "Story" or not 0 < len(paths) <= 16
                or len(paths) != len(story.paths) or len(set(paths.values())) != len(paths)
                or paths.keys() != {pin.artifact_id for pin in rendering.artifacts}):
            raise ValueError("invalid artifact inventory")
        blobs = {
            artifact_id: _read_blob(notice.worktree, work.source_revision, path)
            for artifact_id, path in paths.items()
        }
        fields["description"] = render_description(key.work_id, rendering, blobs) + _progress_section(work, progress)
    elif story.paths or story.rendering is not None:
        raise ValueError("unapproved artifacts")
    return replace(work, fields=frozenset(fields.items())), Binding(key, work.source_revision, request.fields), progress


@dataclass(frozen=True)
class Projection:
    story: Story
    work: Work
    binding: Binding
    progress: Progress | None


@dataclass(frozen=True)
class Admission:
    saved: SavedEvent
    enrollment: Enrollment
    projections: tuple[Projection, ...]
    excluded: tuple[Decision, ...]

    def current(self, facts: ReadFacts) -> bool:
        notice = self.saved.notice
        current = tuple(item for item in facts.enrollments(notice.worktree) if item.worktree == notice.worktree)
        return (current == (self.enrollment,) and facts.saved_event(notice) == self.saved
                and _event_matches(notice, self.saved, self.enrollment))

    def decide(self, inventories: list[Inventory]) -> tuple[Decision, ...]:
        proposals = plan(
            (p.work for p in self.projections), (p.binding for p in self.projections), inventories,
            (p.progress for p in self.projections if p.progress is not None),
            (p.story.refinement for p in self.projections if p.story.refinement is not None),
        )
        return tuple(sorted((*self.excluded, *proposals), key=lambda item: item.key))


def admit(notice: Notice, facts: ReadFacts, *, enabled: bool) -> Admission | Preview:
    """Resolve immutable inputs once. Callers must check freshness around external reads."""
    if enabled is not True:
        return Preview("skip", "disabled")
    if (not _LOCATOR.fullmatch(notice.locator) or not _OID.fullmatch(notice.revision)
            or not notice.worktree.is_absolute()):
        return Preview("hold", "invalid_notice")
    try:
        enrollments = tuple(item for item in facts.enrollments(notice.worktree) if item.worktree == notice.worktree)
        if len(enrollments) != 1:
            return Preview("hold", "missing_or_ambiguous_enrollment")
        enrollment, = enrollments
        if enrollment.enabled is not True:
            return Preview("skip", "disabled")
        saved = facts.saved_event(notice)
        if saved is None or not _event_matches(notice, saved, enrollment):
            return Preview("hold", "unverified_event")
        root = notice.worktree
        instructions = _read_blob(root, saved.head, "AGENTS.md").decode("utf-8")
        declaration = _read_blob(root, saved.head, "dbsctr-tracker.toml").decode("utf-8")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return Preview("hold", "event_authority_unavailable")

    grouped: dict[StoryKey, set[Story]] = defaultdict(set)
    for story in saved.stories:
        grouped[story.work.key].add(story)

    decisions: list[Decision] = []
    projections: list[Projection] = []
    for key, entries in sorted(grouped.items()):
        if len(entries) != 1:
            decisions.append(Decision(key, "hold", "contradictory_story_authority"))
            continue
        story, = entries
        if story.work.opted_out:
            decisions.append(Decision(key, "skip", "opted_out"))
            continue
        try:
            projected, binding, current = _resolve_story(story, saved, enrollment, (instructions, declaration))
        except (OSError, ValueError, subprocess.SubprocessError):
            decisions.append(Decision(key, "hold", "story_binding_unverified"))
            continue
        projections.append(Projection(story, projected, binding, current))
    return Admission(saved, enrollment, tuple(projections), tuple(decisions))


def preview(notice: Notice, facts: ReadFacts, *, enabled: bool = False) -> Preview:
    """Recompute the approved scope without dispatching, storing or logging proposals."""
    admission = admit(notice, facts, enabled=enabled)
    if isinstance(admission, Preview):
        return admission
    inventories: list[Inventory] = []
    try:
        if not admission.current(facts):
            return Preview("hold", "event_authority_changed")
        for item in admission.projections:
            key = item.work.key
            pin = item.story.request.issue_key
            try:
                inventory = facts.inventory(key)
            except (OSError, RuntimeError):
                inventory = Inventory(key, complete=False, provider_available=False)
            if inventory.key != key or inventory.approved_issue not in (None, pin):
                inventory = Inventory(key, complete=False)
            inventories.append(replace(inventory, approved_issue=pin))
        if not admission.current(facts):
            return Preview("hold", "event_authority_changed")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return Preview("hold", "event_authority_unavailable")

    return Preview("planned", "evaluated", admission.decide(inventories))
