"""Offline consumer for the post-lock Gate Commit event shape."""

from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from .core import ApprovedDescription, Coordinator, Tracker
from .declaration import Repository, VerifiedTarget, WorkScope


@dataclass(frozen=True)
class GateCommit:
    worktree: Path
    cycle: str
    head: str
    gates: tuple[str, ...]


@dataclass(frozen=True)
class CheckpointApproval:
    cycle: str
    description: ApprovedDescription
    artifact_paths: tuple[tuple[str, str], ...]


def _git(root: Path, *args: str) -> bytes:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0",
        GIT_ALLOW_PROTOCOL="",
    )
    return subprocess.run(
        ["git", "--literal-pathspecs", *args], cwd=root, env=env, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5,
    ).stdout


def _read_blob(root: Path, head: str, path: str) -> bytes:
    candidate = PurePosixPath(path)
    if (not candidate.parts or candidate.is_absolute() or str(candidate) != path or ".." in candidate.parts
            or any(ord(char) < 32 for char in path)):
        raise ValueError("invalid approved artifact path")
    entry = _git(root, "ls-tree", "-z", head, "--", path)
    metadata, separator, filename = entry.partition(b"\t")
    mode, kind, oid = metadata.split()
    if (separator != b"\t" or filename != path.encode() + b"\0" or kind != b"blob"
            or mode not in {b"100644", b"100755"} or not re.fullmatch(rb"[a-f0-9]{40}|[a-f0-9]{64}", oid)):
        raise ValueError("approved artifact is not a regular blob")
    object_id = oid.decode("ascii")
    if int(_git(root, "cat-file", "-s", object_id)) > 64 * 1024:
        raise ValueError("approved artifact exceeds renderer limit")
    return _git(root, "cat-file", "blob", object_id)


def consume_gate_commit(
    event: GateCommit, authorization: CheckpointApproval | None, request: WorkScope,
    repository: Repository, verified_targets: tuple[VerifiedTarget, ...],
    coordinator: Coordinator, tracker: Tracker, *, enabled: bool = False,
) -> str:
    """Resolve trusted fixture inputs and delegate without activating a lifecycle hook."""
    if (enabled is not True or authorization is None or not event.cycle
            or authorization.cycle != event.cycle or not event.gates
            or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", event.head)):
        return "held"
    paths = dict(authorization.artifact_paths)
    if (not 0 < len(paths) <= 16 or len(paths) != len(authorization.artifact_paths)
            or paths.keys() != {pin.artifact_id for pin in authorization.description.rendering.artifacts}):
        return "held"
    try:
        if (_git(event.worktree, "rev-parse", "--show-prefix").strip()
                or _git(event.worktree, "rev-parse", "--verify", "HEAD^{commit}").strip() != event.head.encode()):
            return "held"
        instructions = _read_blob(event.worktree, event.head, "AGENTS.md").decode("utf-8")
        declaration = _read_blob(event.worktree, event.head, "dbsctr-tracker.toml").decode("utf-8")
        artifacts = {
            artifact_id: _read_blob(event.worktree, event.head, path)
            for artifact_id, path in paths.items()
        }
        if _git(event.worktree, "rev-parse", "--verify", "HEAD^{commit}").strip() != event.head.encode():
            return "held"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "held"
    return coordinator.upkeep_approved_description(
        event.worktree, repository, verified_targets, authorization.description,
        request, artifacts, tracker, enabled=True, committed_declaration=(instructions, declaration),
    )
