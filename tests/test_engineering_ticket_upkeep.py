"""Synthetic tracker and fallback ports. No native service clients."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import sqlite3
import sys
from threading import Barrier, Event
from contextlib import closing

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.core import Approval, Coordinator, Coverage, Issue, TrackerUnavailable


APPROVAL = Approval("synthetic-project", "work-a", "Approved full template")
ISSUE = Issue("FAKE-1", "1", APPROVAL.description)


class FakeTracker:
    destination = APPROVAL.destination

    def __init__(self, journal):
        self.journal = journal
        self.issue = None
        self.coverage = None
        self.creates = 0
        self.updates = 0
        self.comments = ["human feedback"]
        self.status = "Open"
        self.labels = ["other"]
        self.stale = False
        self.visible = True
        self.available = True
        self.entered = Event()
        self.release = Event()
        self.release.set()

    def search(self, work_id):
        if not self.available:
            raise TrackerUnavailable
        if self.coverage is not None:
            return self.coverage
        return Coverage(True, (self.issue,) if self.visible and self.issue else ())

    def create(self, work_id, description):
        with closing(sqlite3.connect(self.journal)) as db:
            assert db.execute("SELECT destination, work_id FROM intent").fetchall() == [
                (self.destination, work_id)
            ]
        self.creates += 1
        self.entered.set()
        assert self.release.wait(5)
        self.issue = replace(ISSUE, description=description)
        raise TimeoutError

    def read(self, key):
        assert self.issue and self.issue.key == key
        return self.issue

    def replace_description(self, key, revision, description):
        issue = self.read(key)
        if self.stale:
            self.issue = replace(issue, description="Concurrent hand edit", revision="2")
            self.stale = False
            return False
        assert revision == issue.revision
        self.issue = replace(issue, description=description, revision="3")
        self.updates += 1
        return True


class FileFallback:
    def __init__(self, path):
        self.path = path

    def retain(self, approval):
        try:
            with self.path.open("x") as output:
                output.write(f"# Pending reconciliation\n\n{approval.work_id}\n")
        except FileExistsError:
            pass

    def remove(self, approval):
        self.path.unlink(missing_ok=True)


@pytest.fixture
def setup(tmp_path):
    journal = tmp_path / "intent.sqlite"
    return journal, Coordinator(journal), FakeTracker(journal)


@pytest.mark.parametrize("coverage", [
    Coverage(False), Coverage(True, ambiguous=True), Coverage(True, (ISSUE, ISSUE)),
])
def test_ambiguous_or_incomplete_coverage_holds(setup, coverage):
    _, coordinator, tracker = setup
    tracker.coverage = coverage
    assert coordinator.upkeep(APPROVAL, tracker, enabled=True) == "held"
    assert tracker.creates == 0


def test_opt_in_and_destination_are_required(setup):
    _, coordinator, tracker = setup
    assert coordinator.upkeep(APPROVAL, tracker) == "held"
    assert coordinator.upkeep(replace(APPROVAL, destination="wrong"), tracker, enabled=True) == "held"
    assert tracker.creates == 0


def test_unenrolled_issue_is_reused_without_description_ownership(setup):
    _, coordinator, tracker = setup
    tracker.issue = replace(ISSUE, description="Human description")
    assert coordinator.upkeep(APPROVAL, tracker, enabled=True) == ISSUE.key
    assert tracker.updates == 0
    assert tracker.issue.description == "Human description"


def test_guarded_full_description_regeneration_preserves_unrelated_fields(setup):
    _, coordinator, tracker = setup
    tracker.issue = replace(ISSUE, description="Human description")
    tracker.stale = True
    managed = replace(APPROVAL, issue_key=ISSUE.key, full_description=True)
    assert coordinator.upkeep(managed, tracker, enabled=True) == "held"
    assert tracker.issue.description == "Concurrent hand edit"
    assert coordinator.upkeep(managed, tracker, enabled=True) == ISSUE.key
    assert tracker.issue.description == APPROVAL.description
    assert tracker.updates == 1
    assert (tracker.comments, tracker.status, tracker.labels) == (["human feedback"], "Open", ["other"])


def test_concurrent_create_and_restart_reconcile_without_duplicate(setup):
    journal, coordinator, tracker = setup
    tracker.release.clear()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(coordinator.upkeep, APPROVAL, tracker, enabled=True)
        try:
            assert tracker.entered.wait(5)
            second = pool.submit(Coordinator(journal).upkeep, APPROVAL, tracker, enabled=True)
            assert second.result(timeout=5) == "pending"
        finally:
            tracker.release.set()
        assert first.result(timeout=5) == "pending"
    tracker.visible = False
    assert Coordinator(journal).upkeep(APPROVAL, tracker, enabled=True) == "pending"
    tracker.visible = True
    assert Coordinator(journal).upkeep(APPROVAL, tracker, enabled=True) == ISSUE.key
    assert tracker.creates == 1


def test_fallback_survives_outage_and_empty_search_until_verified(setup, tmp_path):
    journal, coordinator, tracker = setup
    fallback = FileFallback(tmp_path / "fallback.md")
    assert coordinator.upkeep(APPROVAL, tracker, enabled=True, fallback=fallback) == "pending"
    original = fallback.path.read_bytes()
    tracker.available = False
    assert Coordinator(journal).upkeep(APPROVAL, tracker, enabled=True, fallback=fallback) == "pending"
    tracker.available = True
    tracker.visible = False
    assert Coordinator(journal).upkeep(APPROVAL, tracker, enabled=True, fallback=fallback) == "pending"
    assert fallback.path.read_bytes() == original
    tracker.visible = True
    assert Coordinator(journal).upkeep(APPROVAL, tracker, enabled=True, fallback=fallback) == ISSUE.key
    assert not fallback.path.exists()
    assert tracker.creates == 1


@pytest.mark.parametrize(("inventory", "points", "approved", "expected"), [
    ((6,), 2, True, True), ((6,), 3, True, False),
    (None, 2, True, False), ((6,), 2, False, False),
])
def test_jira_capacity(setup, inventory, points, approved, expected):
    _, coordinator, _ = setup
    writes = []
    assert coordinator.allocate_jira(
        lambda: inventory, lambda: writes.append(points), points=points, approved=approved,
    ) is expected
    assert writes == ([points] if expected else [])


def test_concurrent_planning_rechecks_capacity_under_shared_lock(setup):
    journal, _, _ = setup
    points = [6]
    start = Barrier(2, timeout=5)

    def worker():
        coordinator = Coordinator(journal)
        start.wait()
        return coordinator.allocate_jira(
            lambda: tuple(points), lambda: points.append(2), points=2, approved=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        workers = [pool.submit(worker) for _ in range(2)]
        assert sorted(worker.result(timeout=10) for worker in workers) == [False, True]
    assert sum(points) == 8
