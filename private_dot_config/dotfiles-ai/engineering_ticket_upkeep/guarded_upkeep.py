"""Reconcile approved Stories, one committed intent and one native call at a time."""
from dataclasses import dataclass, replace
from pathlib import Path
import sqlite3
import subprocess
from uuid import uuid4

from .event_preview import Admission, Notice, Preview, Projection, ReadFacts, admit
from .jira_writer import JiraWriter
from .reconciliation import Inventory, Issue, StoryKey
from .story_effects import (
    Effect, Grant, Grants, Intent, NativeStory, Operation, Qualification, Result, StoryAdapter, digest, identifier,
)
from .story_journal import Changed, Journal, State
from .story_plan import Step, completion_conflict, matches_effect, steps


def _grant(item: Projection, grants: tuple[Grant, ...], port: Qualification) -> Grant | None:
    selected = [g for g in grants if g.story.work.key == item.work.key]
    if len(selected) != 1:
        return None
    grant, = selected
    if grant.story != item.story or not port.accepts(grant) or item.work.approved is not True:
        return None
    progress = item.progress
    if progress and (type(progress.rejected) is not bool or progress.fresh is not True
                     or (progress.rejected and progress.accepted is True)):
        return None
    request = item.story.request
    if request.issue_key is not None:
        if not identifier(request.issue_key) or not identifier(grant.native_id):
            return None
        if "description" in request.fields and request.full_description is not True:
            return None
    elif grant.native_id is not None:
        return None
    return grant


def _pin(item: Projection, grant: Grant, state: State) -> str | None:
    explicit = item.story.request.issue_key
    if state.reference:
        if explicit is not None:
            if (explicit, grant.native_id) != (state.reference, state.native_id):
                raise ValueError("conflicting pin")
        elif state.created_scope != grant.scope:
            raise ValueError("post-create authority changed")
        if state.predecessor and (not item.work.predecessor
                                  or item.work.predecessor.reference != state.predecessor):
            raise ValueError("successor changed")
    return explicit or state.reference


@dataclass(frozen=True)
class Prepared:
    native: NativeStory | None
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Writer:
    journal: Journal
    admission: Admission
    facts: ReadFacts
    grants: Grants
    adapter: StoryAdapter
    item: Projection
    grant: Grant
    port: Qualification

    @property
    def jira(self) -> bool:
        return self.port.target.destination.provider == "jira"

    def current(self) -> bool:
        return (self.admission.current(self.facts) and self.port == self.adapter.qualification
                and _grant(self.item, self.grants(), self.port) == self.grant)

    def inventory(self, key: StoryKey) -> Inventory:
        try:
            inventory = self.adapter.inventory(key)
        except Exception:
            return Inventory(key, complete=False, provider_available=False)
        if (inventory.key != key or inventory.approved_issue is not None
                or inventory.complete is not True or inventory.fresh is not True
                or inventory.provider_available is not True or inventory.uncertain_intent is not False):
            return Inventory(key, complete=False, provider_available=inventory.provider_available is True,
                             uncertain_intent=inventory.uncertain_intent is not False)
        return inventory

    def related(self, issue: Issue, native_id: str | None) -> NativeStory | None:
        if (issue.key.target != self.item.work.key.target or issue.key == self.item.work.key
                or not identifier(issue.reference) or not identifier(native_id) or issue.exact is not True):
            return None
        observed = self.adapter.read(issue.key, issue.reference)
        if (not observed or not observed.matches(issue.key, self.jira) or observed.native_id != native_id
                or observed.issue.reference != issue.reference or observed.issue.revision != issue.revision
                or observed.issue.closed is not issue.closed):
            return None
        return observed

    def closed_result(self, state: State, native: NativeStory) -> Result:
        conflict = completion_conflict(self.admission.saved.notice, self.item, self.grant, state, native)
        if conflict:
            return conflict
        if state.pending and state.pending.operation in {"close", "status"}:
            if state.pending.proof and (not state.comment or state.comment[0].proof != state.pending.proof):
                return Result(state.key, "held", "completion_changed", "comment")
            return Result(state.key, "verified", "closure_verified")
        return Result(state.key, "unchanged", "preserve_closed_story")

    def prepare(self, state: State) -> Prepared | Result:
        """Read the whole overlap set; only this outcome can receive an effect."""
        key = state.key
        pin = _pin(self.item, self.grant, state)
        if not self.current():
            return Result(key, "held", "authority_changed")
        grants = self.grants()
        inventories: list[Inventory] = []
        for other in self.admission.projections:
            other_key = other.work.key
            if other_key == key:
                continue
            if (other_key.target == key.target and self.item.work.members & other.work.members
                    and other.work.kind != "outside"):
                return Result(key, "held", "overlapping_members")
            other_pin = other.story.request.issue_key
            coverage = Inventory(other_key, False)
            if _grant(other, grants, self.port):
                other_state = self.journal.load(other_key)
                other_pin = other_pin or other_state.reference
                coverage = self.inventory(other_key)
            inventories.append(replace(coverage, approved_issue=other_pin))

        coverage = self.inventory(key)
        native = None
        if (pin and coverage.complete and len(coverage.issues) == 1
                and (issue := next(iter(coverage.issues))).reference == pin and issue.exact is True):
            native = self.adapter.read(key, pin)
            if (not native or not native.matches(key, self.jira) or native.issue != issue
                    or native.native_id != (state.native_id or self.grant.native_id)):
                return Result(key, "held", "identity_or_revision_changed")
            if state.closed and not issue.closed:
                return Result(key, "held", "previously_closed")
            # Project status only from the entire native representation.
            status = native.lifecycle(self.grant.workflow, self.grant.terminal_resolutions)
            if self.jira and not status and "status" in self.item.binding.managed_fields:
                return Result(key, "held", "unqualified_workflow_state", "status")
            if status:
                issue = replace(issue, fields=issue.fields | {("status", status)})
            coverage = replace(coverage, issues=frozenset({issue}))
        inventories.append(replace(coverage, approved_issue=pin))
        decision = next(d for d in self.admission.decide(inventories) if d.key == key)
        if decision.action == "pending":
            self.journal.defer(state)
            return Result(key, "pending", decision.reason)
        if decision.action == "noop" and decision.reason == "preserve_closed_story" and native:
            if not self.current():
                return Result(key, "held", "authority_changed")
            self.journal.remember(state, native)
            return self.closed_result(state, native)
        if decision.action not in {"create", "follow_up", "update", "noop"}:
            return Result(key, "held", decision.reason)

        predecessor = self.item.work.predecessor
        if predecessor:
            prior = self.related(predecessor, self.grant.predecessor_id)
            if not prior or (native and prior.native_id == native.native_id):
                return Result(key, "held", "predecessor_not_verified", "link")
        if decision.status in {"Done", "Won't Do"} and native:
            remainder = self.grant.remainder
            refinement = self.item.story.refinement
            if refinement and refinement.remainder and (not remainder or remainder[0].key != refinement.remainder):
                return Result(key, "held", "missing_remainder")
            if remainder:
                successor = self.related(*remainder)
                if (not successor or successor.native_id == native.native_id
                        or successor.predecessor != native.issue.reference):
                    return Result(key, "held", "unverified_remainder")

        work = steps(self.admission.saved.notice, self.item, decision, self.grant, self.port, state, native)
        if isinstance(self.adapter, JiraWriter) and not isinstance(work, Result) and work:
            if (len(work) != 1 or work[0].operation != "status" or native is None
                    or not self.adapter.ready(self.grant, native, work[0].changes)):
                return Result(key, "held", "unsupported_jira_transition", "status")
        if not self.current():
            return Result(key, "held", "authority_changed")
        if isinstance(work, Result):
            return work
        if not work and native:
            self.journal.remember(state, native)
            return Result(key, "unchanged", "already_current")
        return Prepared(native, work)

    def reconcile(self, state: State, intent: Intent) -> Result | None:
        # Even a successful readback cannot release the claim if committing
        # its proof fails. The next invocation must observe the same attempt.
        try:
            return self._observe(state, intent)
        except Changed:
            raise
        except Exception:
            return Result(state.key, "pending", "proof_unavailable", intent.operation)

    def _observe(self, state: State, intent: Intent) -> Result | None:
        key = state.key
        unknown = Result(key, "pending", "unconfirmed_effect", intent.operation)
        if (intent.scope != self.grant.scope or intent.actor != self.grant.actor
                or not self.current()):
            return Result(key, "pending", "recovery_authority_changed", intent.operation)
        observation = self.adapter.observe(intent)
        if (not observation or observation.key != key or observation.attempt != intent.attempt
                or observation.actor != intent.actor or not identifier(observation.receipt)):
            return unknown
        if observation.outcome == "rejected" and observation.native is None:
            self.journal.finish(state, "rejected", observation.receipt)
            return Result(key, "held", "definitively_rejected", intent.operation)
        native = observation.native
        if (observation.outcome != "applied" or not native
                or not matches_effect(intent, native, self.grant, observation.receipt)):
            return unknown
        ref = native.issue.reference
        coverage = self.inventory(key)
        if not coverage.complete or len(coverage.issues) != 1:
            return unknown
        current = self.adapter.read(key, ref)
        if (not current or not current.matches(key, self.jira) or current.native_id != native.native_id
                or current.issue.reference != ref or current.issue not in coverage.issues or not self.current()):
            return unknown
        matched = matches_effect(intent, current, self.grant, observation.receipt)
        if isinstance(self.adapter, JiraWriter) and current != native:
            return unknown
        if self.jira and self.grant.shared_terminal and intent.operation == "status" and not matched:
            return unknown
        self.journal.finish(state, "verified", observation.receipt, reference=ref,
                            native_id=native.native_id, revision=native.issue.revision,
                            closed=native.issue.closed is True or current.issue.closed is True)
        if not matched:
            return Result(key, "held", "competing_edit", intent.operation)
        if current.issue.closed:
            return self.closed_result(state, current)
        return None

    def dispatch(self, state: State, prepared: Prepared) -> Result | None:
        step, *remaining = prepared.steps
        native = prepared.native
        work = self.item.work
        notice = self.admission.saved.notice
        source = digest((work.source_revision, notice.kind, notice.locator, notice.revision))
        intent = Intent(
            state.key, uuid4().hex, step.operation, self.grant.actor,
            native.issue.reference if native else None, native.native_id if native else None,
            native.issue.revision if native else None, source, self.grant.scope,
            digest(step.changes), step.proof, work.predecessor.reference if work.predecessor else None,
        )
        reserved = self.journal.reserve(state, intent, tuple(s.operation for s in remaining), work.members)
        # No other invocation owns the right to cancel this unsent request.
        try:
            fresh = self.prepare(reserved)
        except Exception:
            self.journal.finish(reserved, "unsent")
            raise
        if fresh != prepared:
            self.journal.finish(reserved, "unsent")
            if isinstance(fresh, Result) and fresh.status == "pending":
                self.journal.defer(self.journal.load(state.key))
                return fresh
            return Result(state.key, "held", "changed_before_send", step.operation)
        if isinstance(self.adapter, JiraWriter) and not self.current():
            self.journal.finish(reserved, "unsent")
            return Result(state.key, "held", "authority_changed", step.operation)
        if self.journal.load(state.key) != reserved:
            raise Changed
        try:
            effect = Effect(intent, step.changes)
            if isinstance(self.adapter, JiraWriter):
                self.adapter.send_reserved(effect, native)
            else:
                self.adapter.apply(effect)
        except Exception:
            return Result(state.key, "pending", "unconfirmed_effect", step.operation)
        return self.reconcile(reserved, intent)

    def run(self) -> Result:
        key = self.item.work.key
        verified: set[Operation] = set()
        state = self.journal.load(key)
        while True:
            try:
                if state.pending:
                    operation = state.pending.operation
                    if operation in verified:
                        return Result(key, "pending", "claim_changed", operation)
                    result = self.reconcile(state, state.pending)
                else:
                    prepared = self.prepare(state)
                    if isinstance(prepared, Result):
                        if verified and prepared.reason == "already_current":
                            return Result(key, "verified", "readback_verified")
                        return prepared
                    operation = prepared.steps[0].operation
                    if operation in verified:
                        return Result(key, "held", "competing_edit", operation)
                    result = self.dispatch(state, prepared)
                if result:
                    return result
                verified.add(operation)
                state = self.journal.load(key)
            except Changed:
                return Result(key, "pending", "claim_changed")
            except (sqlite3.Error, ValueError, subprocess.SubprocessError):
                raise
            except Exception:
                current = self.journal.load(key)
                self.journal.defer(current)
                return Result(key, "pending", "read_unavailable",
                              current.pending.operation if current.pending else None)


def sync(path: Path, notice: Notice, facts: ReadFacts, grants: Grants, adapter: StoryAdapter,
         *, enabled: bool) -> tuple[Result, ...]:
    try:
        admission = admit(notice, facts, enabled=enabled)
    except Exception:
        return (Result(None, "held", "invalid_authority"),)
    if isinstance(admission, Preview):
        return (Result(None, "skipped" if admission.status == "skip" else "held", admission.reason),)

    results: dict[StoryKey, Result] = {
        d.key: Result(d.key, "skipped" if d.action == "skip" else "held", d.reason)
        for d in admission.excluded
    }
    journal = None
    for projection in admission.projections:
        key = projection.work.key
        try:
            port = adapter.qualification
            grant = _grant(projection, grants(), port)
            if not grant or projection.work.kind == "outside":
                results[key] = Result(key, "held", "no_write_authority")
                continue
            if journal is None:
                journal = Journal(path)
            results[key] = Writer(journal, admission, facts, grants, adapter, projection, grant, port).run()
        except (sqlite3.Error, OSError):
            results[key] = Result(key, "held", "journal_unavailable_or_conflicting")
        except Exception:
            results[key] = Result(key, "held", "invalid_authority_or_observation")
    return tuple(results[key] for key in sorted(results))
