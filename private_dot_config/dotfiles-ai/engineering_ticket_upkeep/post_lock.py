"""Fixture-driven tracker admission at the Gate Commit post-lock boundary."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import subprocess
from typing import TypeVar

from .checkpoint import CheckpointApproval, GateCommit, _git, consume_gate_commit
from .core import Coordinator, Tracker
from .declaration import Repository, VerifiedTarget, WorkScope


@dataclass(frozen=True)
class Enrollment:
    worktree: Path
    repository: Repository
    targets: tuple[VerifiedTarget, ...]
    enabled: bool = False


@dataclass(frozen=True)
class IssueAdapterQualification:
    target: VerifiedTarget
    exact_lookup: bool
    guarded_replace: bool
    description_only: bool


@dataclass(frozen=True)
class QualifiedAdapter:
    qualification: IssueAdapterQualification
    tracker: Tracker


def _matches_origin(root: Path, repository: Repository) -> bool:
    expected = f"{repository.origin}/{repository.repository}".encode("utf-8")
    try:
        configured = _git(root, "config", "--get-all", "remote.origin.url").splitlines()
        effective = _git(root, "remote", "get-url", "--all", "origin").splitlines()
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    return len(configured) == 1 and configured == effective and configured[0] in (
        expected, expected + b".git",
    )


@dataclass(frozen=True)
class PostLockOwner:
    """Authorities are injected by a trusted fixture owner, outside the event."""

    enrollments: tuple[Enrollment, ...]
    receipts: tuple[CheckpointApproval, ...]
    adapters: tuple[QualifiedAdapter, ...]
    coordinator: Coordinator

    def consume(self, event: GateCommit, request: WorkScope) -> str:
        enrollments = [item for item in self.enrollments if item.worktree == event.worktree]
        receipts = [item for item in self.receipts if item.cycle == event.cycle]
        if len(enrollments) != 1 or len(receipts) != 1:
            return "held"
        enrollment, receipt = enrollments[0], receipts[0]
        if (enrollment.enabled is not True or request.capability != "issues"
                or request.issue_key is None
                or enrollment.repository != receipt.description.discovery.declaration.repository
                or not _matches_origin(event.worktree, enrollment.repository)):
            return "held"
        targets = tuple(target for target in enrollment.targets if target.capability == "issues")
        if len(targets) != 1:
            return "held"
        adapters = [item for item in self.adapters if item.qualification.target == targets[0]]
        if len(adapters) != 1:
            return "held"
        adapter = adapters[0]
        qualification = adapter.qualification
        if not (qualification.exact_lookup is True and qualification.guarded_replace is True
                and qualification.description_only is True):
            return "held"
        return consume_gate_commit(
            event, receipt, request, enrollment.repository, enrollment.targets,
            self.coordinator, adapter.tracker, enabled=True,
        )


_Result = TypeVar("_Result")


def dispatch_after_gate_commit(
    commit: Callable[[], tuple[_Result, GateCommit]],
    observe: Callable[[GateCommit], str],
) -> _Result:
    """The fixture's commit callback owns the lock and returns after releasing it."""
    result, event = commit()
    try:
        observe(event)
    except Exception:
        # Upkeep is advisory. The fixture caller retains the original Gate Commit result.
        pass
    return result
