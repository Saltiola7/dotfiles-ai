"""Translate one freshly admitted proposal into narrow, independently verifiable steps."""
from dataclasses import dataclass
from pathlib import Path
import subprocess

from .checkpoint import _read_blob
from .event_preview import Notice, Projection
from .reconciliation import Decision, MANAGED_FIELDS, outcome_status
from .render import render_completion
from .story_effects import (
    Changes, Grant, Intent, NativeStory, Operation, Qualification, Result, TERMINAL, approved_resolutions, digest,
)
from .story_journal import State


@dataclass(frozen=True)
class Step:
    operation: Operation
    changes: Changes
    proof: str | None = None


def _summary(root: Path, item: Projection, grant: Grant) -> Step | None:
    pin, progress = grant.completion, item.progress
    if (pin is None or not progress or item.story.verified_members != item.work.members
            or not all(m.delivered is True and m.evidence and all(e.strip() for e in m.evidence)
                       for m in progress.members)):
        return None
    try:
        payload = _read_blob(root, item.work.source_revision, pin.artifact_id)
        body = render_completion(item.work.key.work_id, pin, payload)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    proof = digest((pin.digest, sorted((m.id, sorted(m.evidence)) for m in progress.members)))
    return Step("comment", (("comment", body),), proof)


def completion_conflict(notice: Notice, item: Projection, grant: Grant, state: State,
                        native: NativeStory) -> Result | None:
    """A closed flag cannot certify a changed or missing completion report."""
    if not state.comment:
        return None
    intent, receipt = state.comment
    summary = _summary(notice.worktree, item, grant)
    if (not summary or not item.progress or outcome_status(item.work, item.progress) != "Done"
            or intent.proof != summary.proof or intent.payload != digest(summary.changes)
            or not matches_effect(intent, native, grant, receipt)):
        return Result(state.key, "held", "completion_changed", "comment")
    return None


def _labels(value: str) -> Changes:
    return (("kind", "kind/story"), ("label", value))


def _initial(jira: bool, value: str) -> Changes:
    return (("type", "Story"), ("status", value)) if jira else _labels(value)


def _plain(title: str) -> bool:
    return bool(title and title.strip() == title and title.isprintable() and len(title.encode()) <= 255)


def steps(notice: Notice, item: Projection, decision: Decision, grant: Grant, port: Qualification,
          state: State, native: NativeStory | None) -> tuple[Step, ...] | Result:
    key = item.work.key
    jira = port.target.destination.provider == "jira"
    allowed = grant.operations & port.operations
    changes = dict(decision.changes)
    workflow = dict(grant.workflow)
    desired = decision.status
    if "title" in changes and not _plain(changes["title"]):
        return Result(key, "held", "invalid_title")
    if decision.action in {"create", "follow_up"}:
        if state.legacy:
            return Result(key, "pending", "legacy_intent", "create")
        if (notice.kind not in {"initiative_approved", "standalone_registered"}
                or desired is None or changes.keys() != MANAGED_FIELDS
                or not {"create", "status"} <= allowed or (not jira and "labels" not in allowed)):
            return Result(key, "held", "creation_not_authorized", "create")
        fields = (("title", changes["title"]), ("description", changes["description"]))
        create = Step("create", fields + _initial(jira, workflow[desired]))
        if decision.predecessor:
            if "link" not in allowed:
                return Result(key, "held", "link_not_authorized", "link")
            return create, Step("link", (("link", decision.predecessor),))
        return (create,)
    if native is None or desired is None or native.issue.closed is not False:
        return Result(key, "held", "open_story_required")

    work: list[Step] = []
    if decision.predecessor and native.predecessor != decision.predecessor:
        if (native.predecessor is not None or state.predecessor != decision.predecessor
                or state.created_scope != grant.scope or state.linked or "link" not in allowed):
            return Result(key, "held", "unverified_link", "link")
        work.append(Step("link", (("link", decision.predecessor),)))
    for field in ("title", "description"):
        if field in changes:
            if field not in allowed:
                return Result(key, "held", "field_not_authorized", field)
            work.append(Step(field, ((field, changes[field]),)))

    # Existing comments are never replaced. An earlier append with a changed
    # proof, missing marker or different author needs human reconciliation.
    done = desired == "Done" and "status" in item.binding.managed_fields
    if done and "comment" not in allowed:
        return Result(key, "held", "completion_not_authorized", "comment")
    proof = None
    if state.comment:
        if conflict := completion_conflict(notice, item, grant, state, native):
            return conflict
        proof = state.comment[0].proof
    elif native.summaries:
        return Result(key, "held", "unattributed_summary", "comment")
    elif done:
        summary = _summary(notice.worktree, item, grant)
        if not summary:
            return Result(key, "held", "completion_not_authorized", "comment")
        work.append(summary)
        proof = summary.proof

    if "status" in changes:
        terminal = desired in TERMINAL
        if ("status" not in allowed or (terminal and "close" not in allowed)
                or (not jira and "labels" not in allowed)
                or (item.progress is None and notice.kind not in {"initiative_approved", "standalone_registered"})):
            return Result(key, "held", "transition_not_authorized", "status")
        value = workflow[desired]
        if jira:
            transition: Changes = (("status", value),)
            if terminal and grant.shared_terminal:
                resolutions = approved_resolutions(grant.terminal_resolutions)
                if not resolutions:
                    return Result(key, "held", "transition_not_authorized", "status")
                transition += (("resolution", resolutions[desired]),)
            work.append(Step("status", transition, proof))
        else:
            if ("kind/story" not in native.labels
                    or native.labels.intersection(workflow.values()) != {value}):
                work.append(Step("labels", _labels(value), proof))
            if terminal:
                work.append(Step("close", (("close", value),), proof))
    return tuple(work)


def matches_effect(intent: Intent, native: NativeStory, grant: Grant, receipt: str) -> bool:
    """Reconstruct the dispatched subset from native proof, never an echoed payload digest."""
    issue = native.issue
    jira = grant.story.approval.declaration.destination.provider == "jira"
    if (not native.matches(intent.key, jira) or intent.actor != grant.actor
            or (intent.operation != "create" and (intent.reference, intent.native_id) != (
                issue.reference, native.native_id))):
        return False
    fields = dict(issue.fields)
    workflow = dict(grant.workflow)
    lifecycle = native.lifecycle(grant.workflow, grant.terminal_resolutions)
    if jira and grant.shared_terminal and lifecycle is None:
        return False
    changes: Changes
    match intent.operation:
        case "create":
            if issue.closed or lifecycle is None:
                return False
            changes = (("title", fields["title"]), ("description", fields["description"]))
            changes += _initial(jira, workflow[lifecycle])
        case "title" | "description" as field:
            changes = ((field, fields[field]),)
        case "link":
            if not native.predecessor:
                return False
            changes = (("link", native.predecessor),)
        case "comment":
            if len(native.summaries) != 1:
                return False
            comment, = native.summaries
            if (comment.reference, comment.actor, comment.proof) != (receipt, intent.actor, intent.proof):
                return False
            changes = (("comment", comment.body),)
        case "labels":
            labels = native.labels.intersection(workflow.values())
            if jira or "kind/story" not in native.labels or len(labels) != 1 or issue.closed:
                return False
            changes = _labels(next(iter(labels)))
        case "status" | "close" as operation:
            if lifecycle is None or (operation == "close" and not issue.closed):
                return False
            changes = ((operation, workflow[lifecycle]),)
            if jira and grant.shared_terminal and lifecycle in TERMINAL:
                if not native.resolution_id:
                    return False
                changes += (("resolution", native.resolution_id),)
        case _:
            return False
    return digest(changes) == intent.payload
