"""Synthetic provider contracts. These fixtures do not qualify live adapters."""

from dataclasses import replace

import pytest

from test_engineering_ticket_declaration import JIRA_DECLARATION, SOURCE, WORK, write
from test_engineering_ticket_offline_entry import FakeTracker
from test_engineering_ticket_render import TASK, approval, artifact
from engineering_ticket_upkeep.core import ApprovedDescription, Coordinator
from engineering_ticket_upkeep.declaration import DiscoveryApproval, VerifiedTarget, WorkScope, bind_approval, load_declaration


class FakeBoard:
    def __init__(self, target, *, supported=True, inventory=(6,)):
        self.target = target
        self.supported = supported
        self.inventory = inventory
        self.calls = []

    def current_points(self):
        self.calls.append(("capacity", self.target.destination.board_id))
        return self.inventory

    def apply(self, request):
        self.calls.append(("assign", self.target.destination.board_id, request.issue_key))


def exercise_planning(root, coordinator, discovery, request, verified, ports, *, enabled=True):
    """Test harness for capability selection ahead of a synthetic planning operation."""
    bound = bind_approval(root, SOURCE, verified, discovery, request, enabled=enabled)
    if bound.declaration is None or request.issue_key is None:
        return False
    target = VerifiedTarget("planning", bound.declaration.destination)
    matches = [port for port in ports if port.target == target]
    if len(matches) != 1 or not matches[0].supported:
        return False
    board = matches[0]
    if target.destination.provider == "jira":
        if bound.declaration.sprint_cap != 8:
            return False
        points = int(dict(request.planning_values)["points"])
        return coordinator.allocate_jira(
            board.current_points, lambda: board.apply(request), points=points, approved=True,
        )
    board.apply(request)
    return True


@pytest.fixture(params=["jira", "github", "forgejo"])
def provider_case(request, tmp_path):
    provider = request.param
    body = JIRA_DECLARATION.replace('sprint = "customfield_10020"',
                                    'sprint = "synthetic_sprint"\npoints = "synthetic_points"')
    if provider != "jira":
        body = body.split("[planning]")[0].replace(
            'provider = "jira"', f'provider = "{provider}"'
        ).replace('project_id = "10001"', 'repository = "synthetic/target"')
    root = tmp_path / "consumer"
    root.mkdir()
    write(root, body)
    declaration = load_declaration(root)
    issues = VerifiedTarget("issues", replace(declaration.destination, board_id=None))
    planning = VerifiedTarget("planning", declaration.destination)
    issue_request = replace(WORK, work_id="synthetic/work")
    planning_request = WorkScope(
        issue_request.work_id, "planning", frozenset({"sprint", "points"}), issue_request.issue_key,
        planning_values=(("sprint", "synthetic_sprint"), ("points", "2")),
    )
    discovery = DiscoveryApproval(declaration, (issue_request, planning_request))
    return root, Coordinator(tmp_path / "journal.sqlite"), issues, planning, discovery, issue_request, planning_request


def test_issue_and_planning_destinations_can_qualify_independently(provider_case):
    root, coordinator, issues, planning, discovery, issue_request, planning_request = provider_case
    tracker = FakeTracker()
    tracker.destination = issues.destination.issue_identity()
    artifacts = {"spec": artifact(TASK)}
    authorization = ApprovedDescription(discovery, approval(artifacts))
    board = FakeBoard(planning)

    # Verified issue scope alone has no board authority.
    assert coordinator.upkeep_approved_description(
        root, SOURCE, (issues,), authorization, issue_request, artifacts, tracker, enabled=True,
    ) == issue_request.issue_key
    assert not exercise_planning(root, coordinator, discovery, planning_request, (issues,), (board,))
    assert board.calls == []
    assert tracker.comments == ["Human feedback"] and tracker.status == "Open"
    assert tracker.labels == ["unrelated"]
    assert tracker.calls.count(("replace_description", "FAKE-1")) == 1

    # Planning authority alone cannot act as an issue destination.
    tracker.calls.clear()
    assert coordinator.upkeep_approved_description(
        root, SOURCE, (planning,), authorization, issue_request, artifacts, tracker, enabled=True,
    ) == "held"
    assert tracker.calls == []
    assert exercise_planning(root, coordinator, discovery, planning_request, (planning,), (board,))
    assert board.calls[-1] == ("assign", planning.destination.board_id, planning_request.issue_key)


@pytest.mark.parametrize("failure", [
    "missing_board", "ambiguous_identity", "wrong_board", "wrong_provider", "adapter_unavailable",
    "adapter_ambiguous", "capability_unavailable", "disabled",
])
def test_invalid_board_never_falls_back_to_issues_or_another_board(provider_case, failure):
    root, coordinator, issues, planning, discovery, _, request = provider_case
    other = replace(planning, destination=replace(planning.destination, board_id="other-board"))
    wrong_provider = "forgejo" if planning.destination.provider != "forgejo" else "github"
    other_provider = replace(planning, destination=replace(planning.destination, provider=wrong_provider))
    selected = FakeBoard(planning, supported=failure != "capability_unavailable")
    alternative = FakeBoard(other)
    duplicate = FakeBoard(planning)
    providers = FakeBoard(other_provider)
    verified = {
        "missing_board": (issues,),
        "ambiguous_identity": (issues, planning, other),
        "wrong_board": (issues, other),
        "wrong_provider": (issues, other_provider),
    }.get(failure, (issues, planning))
    ports = [alternative, providers]
    if failure != "adapter_unavailable":
        ports.append(selected)
    if failure == "adapter_ambiguous":
        ports.append(duplicate)
    assert not exercise_planning(
        root, coordinator, discovery, request, verified, ports, enabled=failure != "disabled",
    )
    assert all(port.calls == [] for port in (selected, alternative, duplicate, providers))


@pytest.mark.parametrize(("points", "inventory", "succeeds"), [
    (2, (6,), True), (3, (6,), False), (2, None, False),
])
def test_jira_cap_applies_only_after_identity_and_scope_binding(tmp_path, points, inventory, succeeds):
    root = tmp_path / "consumer"
    root.mkdir()
    write(root, JIRA_DECLARATION.replace('description = "full"', 'description = "full"\npoints = "synthetic_points"'))
    declaration = load_declaration(root)
    target = VerifiedTarget("planning", declaration.destination)
    scope = WorkScope(
        WORK.work_id, "planning", frozenset({"points"}), WORK.issue_key,
        planning_values=(("points", str(points)),),
    )
    discovery = DiscoveryApproval(declaration, (scope,))
    board = FakeBoard(target, inventory=inventory)
    coordinator = Coordinator(tmp_path / "journal.sqlite")
    assert exercise_planning(root, coordinator, discovery, scope, (target,), (board,)) is succeeds
    expected = [("capacity", target.destination.board_id)]
    if succeeds:
        expected.append(("assign", target.destination.board_id, WORK.issue_key))
    assert board.calls == expected
    board.calls.clear()
    moved = replace(scope, planning_values=(("points", str(points + 1)),))
    assert not exercise_planning(root, coordinator, discovery, moved, (target,), (board,))
    assert board.calls == []
