"""Synthetic projected facts; no provider clients or journal."""
from dataclasses import replace
from itertools import permutations
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.declaration import Destination
from engineering_ticket_upkeep.reconciliation import (
    Binding, Inventory, Issue, Member, Progress, Refinement, StoryKey, Work, plan,
)


KEY = StoryKey("sample-consumer", Destination("github", "https://example.test",
                                             repository="example/repo").issue_identity(), "story")
FIELDS = frozenset({"description", "status"})
BINDING = Binding(KEY, "source-1", FIELDS)
WORK = Work(KEY, "source-1", "initiative", frozenset({"a", "b"}),
            fields=frozenset({("description", "Approved Story")}))
GAP = Inventory(KEY, complete=True)
OPEN = Issue(KEY, "SAMPLE-1", "revision-1", closed=False, exact=True,
             fields=frozenset({("status", "To Do"), ("description", "Approved Story"),
                               ("title", "Human title")}))
COVERED = replace(GAP, issues=frozenset({OPEN}), approved_issue=OPEN.reference)
ACTIVE = Member("a", "active", delivered=False, evidence=frozenset({"cycle-a"}))
DELIVERED = Member("a", "review", delivered=True, evidence=frozenset({"merge-a"}))
PENDING = Member("b", "active", delivered=False)
APPROVED = Progress(KEY, accepted=True, evidence_complete=True, pending_follow_up=False)


def decide(*, work=WORK, binding=BINDING, inventory=GAP, progress=(), refinement=()):
    decision, = plan((work,), (binding,), (inventory,), progress, refinement)
    return decision


@pytest.mark.parametrize("provider", ["github", "forgejo", "jira"])
def test_many_slices_one_story_and_late_follow_up(provider):
    destination = (Destination("jira", "https://example.test", project_id="1") if provider == "jira"
                   else Destination(provider, "https://example.test", repository="example/repo"))
    key = replace(KEY, destination=destination.issue_identity())
    work = replace(WORK, key=key, members=frozenset(str(index) for index in range(12)))
    binding = replace(BINDING, key=key)
    inventory = replace(GAP, key=key)
    eleven = frozenset(Member(str(index), "review", True) for index in range(11))
    progress = replace(APPROVED, key=key, members=eleven | {Member("11", "active", False)})
    first, = plan((work, work), (binding,), (inventory,), (progress, progress))
    assert first.action == "create" and first.status == "To Do"
    closed = replace(OPEN, key=key, closed=True)
    covered = replace(inventory, approved_issue=closed.reference, issues=frozenset({closed}))
    successor_key = replace(key, work_id="z-correction")
    successor = replace(work, key=successor_key, kind="standalone", predecessor=closed,
                        members=frozenset({"correction"}))
    decisions = plan((successor, work, successor), (replace(binding, key=successor_key), binding),
                     (replace(inventory, key=successor_key), covered), (progress,))
    assert [decision.action for decision in decisions] == ["noop", "follow_up"]
    assert decisions[1].predecessor == closed.reference
    assert decisions[1].status == "In Progress"


def test_duplicate_observations_are_stable_and_conflicts_are_local():
    standalone_key = replace(KEY, work_id="standalone")
    standalone = replace(WORK, key=standalone_key, kind="standalone")
    expected = None
    for works in permutations((WORK, standalone, WORK)):
        decisions = plan(works, (BINDING, replace(BINDING, key=standalone_key)),
                         (GAP, replace(GAP, key=standalone_key)), (APPROVED, APPROVED))
        assert [(d.action, d.status) for d in decisions] == [
            ("create", "In Progress"), ("create", "To Do"),
        ]
        assert expected is None or expected == decisions
        expected = decisions
    standalone_decision, conflict = plan(
        (WORK, replace(WORK, source_revision="other"), standalone),
        (BINDING, replace(BINDING, key=standalone_key)), (GAP, replace(GAP, key=standalone_key)),
    )
    # "standalone" sorts before "story".
    assert (standalone_decision.action, conflict.action) == ("create", "hold")


@pytest.mark.parametrize(("inventory", "action"), [
    (replace(GAP, complete=False), "hold"),
    (replace(GAP, provider_available=False), "pending"),
    (replace(GAP, uncertain_intent=True), "pending"),
    (replace(GAP, approved_issue="MISSING"), "hold"),
    (replace(GAP, issues=frozenset({replace(OPEN, exact=False)})), "adopt"),
    (replace(GAP, issues=frozenset({OPEN})), "adopt"),
    (replace(COVERED, issues=frozenset({replace(OPEN, exact=False)})), "hold"),
    (replace(COVERED, issues=frozenset({OPEN, replace(OPEN, reference="SAMPLE-2")})), "hold"),
    (replace(COVERED, issues=frozenset({replace(OPEN, key=replace(KEY, destination="elsewhere"))})), "hold"),
    (COVERED, "noop"),
])
def test_coverage_and_ownership(inventory, action):
    decision = decide(inventory=inventory)
    assert decision.action == action
    assert not decision.changes


def test_skip_and_authority_holds_precede_any_proposed_effect():
    assert decide(work=replace(WORK, opted_out=True), inventory=COVERED).action == "skip"
    assert decide(binding=replace(BINDING, enabled=False)).action == "skip"
    assert decide(binding=replace(BINDING, source_revision="stale")).action == "hold"
    assert decide(work=replace(WORK, approved=False)).action == "hold"
    assert decide(work=replace(WORK, fields=WORK.fields | {("title", "Unapproved")})).action == "hold"


@pytest.mark.parametrize(("members", "follow_up", "rejected", "status"), [
    (frozenset({DELIVERED, PENDING}), False, False, "In Progress"),
    (frozenset({DELIVERED, Member("b", "retired", False)}), False, False, "In Progress"),
    (frozenset({DELIVERED, Member("b", "review", False)}), False, False, "In Review"),
    (frozenset({DELIVERED, Member("b", "review", True)}), None, False, "In Review"),
    (frozenset({DELIVERED, Member("b", "review", True)}), True, False, "In Progress"),
    (frozenset({DELIVERED, Member("b", "review", True)}), False, False, "Done"),
    (frozenset({DELIVERED, PENDING}), False, True, "Won't Do"),
])
def test_status_is_whole_outcome(members, follow_up, rejected, status):
    decision = decide(inventory=COVERED, progress=(
        replace(APPROVED, members=members, pending_follow_up=follow_up, rejected=rejected),
    ))
    assert decision.action == "update"
    assert decision.issue == OPEN.reference and decision.issue_revision == OPEN.revision
    assert decision.status == status
    assert decision.changes == (("status", status),)
    assert "merge-a" in decision.evidence


def test_refinement_split_carry_hold_or_finish():
    delivered_b = Member("b", "review", True, evidence=frozenset({"merge-b"}))
    current = replace(APPROVED, members=frozenset({DELIVERED, delivered_b}))
    remainder = replace(KEY, work_id="story-remainder")
    refinement = Refinement(KEY, "sprint-1", accepted_members=frozenset({"a"}), remainder=remainder)
    result = decide(inventory=COVERED, progress=(current,), refinement=(refinement,))
    assert result.action == "split"
    assert result.accepted == ("a",) and result.remaining == ("b",)
    assert result.evidence == ("merge-a",)
    assert (result.remainder, result.predecessor, result.period) == (remainder, OPEN.reference, "sprint-1")
    result = decide(inventory=COVERED, progress=(current,), refinement=(
        replace(refinement, accepted_members=frozenset()),
    ))
    assert result.action == "carry" and result.issue == OPEN.reference
    assert decide(inventory=COVERED, progress=(current,), refinement=(
        replace(refinement, accepted_members=None),
    )).action == "hold"
    assert decide(inventory=COVERED, progress=(current,), refinement=(
        replace(refinement, remainder=KEY),
    )).action == "hold"
    result = decide(inventory=COVERED, progress=(current,), refinement=(
        replace(refinement, accepted_members=WORK.members),
    ))
    assert (result.action, result.status) == ("update", "Done")


def test_untracked_git_changes_are_period_scoped_proposals_once():
    work = replace(WORK, kind="outside", approved=False)
    refinement = Refinement(KEY, "sprint-1", changes=frozenset({"new", "old", "covered"}),
                            baseline=frozenset({"old"}), covered_changes=frozenset({"covered"}))
    result, = plan((work, work), (BINDING,), (GAP,), refinement=(refinement, refinement))
    assert (result.action, result.evidence) == ("missing_work", ("new",))
    assert result.period == "sprint-1"
    assert decide(work=work, inventory=COVERED, refinement=(refinement,)).action == "noop"
    plausible = replace(GAP, issues=frozenset({replace(OPEN, exact=False)}))
    assert decide(work=work, inventory=plausible, refinement=(refinement,)).action == "hold"
    assert decide(work=work, refinement=(replace(refinement, attribution_complete=False),)).action == "hold"
    assert decide(work=work, refinement=(replace(refinement, changes=refinement.baseline),)).action == "noop"


def test_shared_issue_or_change_claims_hold_without_affecting_an_independent_story():
    other_key = replace(KEY, work_id="other")
    independent_key = replace(KEY, work_id="independent")
    for inventory, other, refinements, kind in (
        (COVERED, replace(COVERED, key=other_key, issues=frozenset({replace(OPEN, key=other_key)})),
         (), "initiative"),
        (GAP, replace(GAP, key=other_key),
         (Refinement(KEY, "sprint-1", changes=frozenset({"change"})),
          Refinement(other_key, "sprint-1", changes=frozenset({"change"}))), "outside"),
    ):
        decisions = plan(
            (replace(WORK, kind=kind), replace(WORK, key=other_key, kind=kind),
             replace(WORK, key=independent_key)),
            (BINDING, replace(BINDING, key=other_key), replace(BINDING, key=independent_key)),
            (inventory, other, replace(GAP, key=independent_key)), refinement=refinements,
        )
        assert [(d.key, d.action) for d in decisions] == [
            (independent_key, "create"), (other_key, "hold"), (KEY, "hold"),
        ]
