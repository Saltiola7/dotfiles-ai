"""Default-off advisory validation against private immutable source snapshots.

Repository adapters own check semantics. This controller owns enrollment,
source identity, shared admission, bounded execution and private observations.
Nothing in this module grants a DBSCTR or forge gate result.
"""
from __future__ import annotations

import argparse
import fcntl
import fnmatch
import hashlib
import json
import math
import os
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

VERSION = "1"
MAX_JSON = 1024 * 1024
MAX_LOG = 4 * 1024 * 1024
MAX_FILES = 20000
MAX_SOURCE = 256 * 1024 * 1024
MAX_RECORDS = 200
MAX_PRIVATE_RECORD = 8 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
TRIGGERS = ("edit", "affected", "checkpoint", "manual", "commit")
BASES = ("affected", "broad", "full")
ENROLLMENT_FIELDS = {
    "schema_version", "enabled", "mode", "worktree", "adapter", "adapter_digest",
    "adapter_python", "adapter_config", "repository_id", "session_id", "cycle_id",
    "base", "state_dir", "feedback_enabled", "feedback_qualification", "feedback_qualification_receipt", "max_running",
    "max_expensive", "debounce_seconds", "max_debounce_seconds", "load_limit",
    "admission_timeout_seconds", "client", "checkpoints_enabled", "reviews_enabled",
    "review_config", "review_feedback_enabled", "admission_target",
}
CHECK_FIELDS = {"id", "class", "backend", "lane", "timeout_seconds", "cacheable", "configuration"}
LANE_FIELDS = {"os", "architecture", "python", "tools", "dependencies"}
RESERVED = {".git", ".venv", ".dbsctr", "__pycache__", "node_modules"}


class ValidationError(ValueError):
    """A bounded machine-readable refusal; never include raw command output."""


class Interrupted(ValidationError):
    pass


class Deferred(ValidationError):
    pass


class UncertainTermination(ValidationError):
    pass


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    except (TypeError, ValueError, RecursionError):
        raise ValidationError("non_json_value") from None


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def closed(value, required, allowed):
    if not isinstance(value, dict) or set(value) - allowed or not required <= set(value):
        raise ValidationError("invalid_schema")
    if "schema_version" in value and (type(value["schema_version"]) is not int or value["schema_version"] != 1):
        raise ValidationError("unsupported_schema")
    if len(canonical(value)) > MAX_JSON:
        raise ValidationError("record_limit")
    return value


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValidationError("invalid_identifier")
    return value


def text(value, limit=4096):
    if not isinstance(value, str) or not value or len(value) > limit or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value):
        raise ValidationError("invalid_text")
    return value


def relative(value):
    text(value)
    parts = PurePosixPath(value)
    if parts.is_absolute() or ".." in parts.parts or value in {".", ""}:
        raise ValidationError("invalid_relative_path")
    return value


def no_alias(path):
    path = Path(path).expanduser()
    if not path.is_absolute() or ".." in path.parts:
        raise ValidationError("invalid_private_path")
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValidationError("private_path_alias")
    return path


# Set by `generation.scratch`: while a generation command runs, every Git/child process uses this directory.
GENERATION_SCRATCH: ContextVar[str | None] = ContextVar("generation_scratch", default=None)


def git_environment(environment=None):
    # A caller's GIT_DIR/INDEX/OBJECT redirection must never retarget snapshot
    # mutations. Explicit synthetic identity is the only accepted Git override.
    supplied = environment or os.environ
    scratch = GENERATION_SCRATCH.get()
    excluded = ("GIT_", "PYTHON") if scratch else ("GIT_",)
    clean = {key: value for key, value in supplied.items() if not key.startswith(excluded)}
    identity = {"GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_DATE",
                "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_DATE"}
    if environment is not None:
        clean.update({key: value for key, value in environment.items() if key in identity})
    if scratch:
        clean.update({"TMPDIR": scratch, "HOME": scratch})
    return {**clean, "GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_REPLACE_OBJECTS": "1"}


def git(root, *args, input_data=None, environment=None):
    try:
        result = subprocess.run(["git", "-C", str(root), *args], input=input_data,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
                                env=git_environment(environment))
    except (OSError, subprocess.SubprocessError):
        raise ValidationError("git_unavailable") from None
    if result.returncode:
        raise ValidationError("git_command_failed")
    return result.stdout


def outside_git(path):
    current = path
    while not current.exists():
        current = current.parent
    result = subprocess.run(["git", "-C", str(current), "rev-parse", "--is-inside-work-tree"],
                            capture_output=True, timeout=3, env=git_environment())
    if result.returncode == 0 and result.stdout.strip() == b"true":
        raise ValidationError("private_state_inside_repository")


def _unprivileged_userns(uid: int, *, uid_map: Path = Path("/proc/self/uid_map")) -> bool:
    try:
        rows = [line.split() for line in uid_map.read_text().splitlines() if line.strip()]
    except OSError:
        return False
    return bool(rows) and all(int(row[0]) != 0 for row in rows) and any(
        int(row[0]) <= uid < int(row[0]) + int(row[2]) for row in rows
    )


def _overflow_uid(*, path: Path = Path("/proc/sys/kernel/overflowuid")) -> int:
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return 65534


def trusted_parent(parent: Path, item, *, uid: int | None = None,
                   uid_map: Path = Path("/proc/self/uid_map"),
                   overflow_path: Path = Path("/proc/sys/kernel/overflowuid")) -> bool:
    caller = os.getuid() if uid is None else uid
    sticky = bool(item.st_mode & stat.S_ISVTX)
    if not stat.S_ISDIR(item.st_mode) or (item.st_mode & 0o022 and not sticky):
        return False
    if item.st_uid in {0, caller}:
        return True
    return (
        _unprivileged_userns(caller, uid_map=uid_map)
        and item.st_uid == _overflow_uid(path=overflow_path)
        and (sticky or not os.access(parent, os.W_OK))
    )


def private_dir(path):
    path = no_alias(path)
    outside_git(path)
    existing = path
    while not existing.exists():
        existing = existing.parent
    for parent in (existing, *existing.parents):
        if not trusted_parent(parent, parent.stat()):
            raise ValidationError("unsafe_private_parent")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    item = path.stat()
    if not path.is_dir() or item.st_uid != os.getuid() or item.st_mode & 0o077:
        raise ValidationError("unsafe_private_directory")
    return path


def read_private(path, *, oversize_code="unsafe_private_record"):
    path = no_alias(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        item = os.fstat(descriptor)
        if (not stat.S_ISREG(item.st_mode) or item.st_uid != os.getuid()
                or item.st_nlink != 1 or item.st_mode & 0o077):
            raise ValidationError("unsafe_private_record")
        if item.st_size > MAX_PRIVATE_RECORD:
            raise ValidationError(oversize_code)
        raw = bytearray()
        while len(raw) <= MAX_PRIVATE_RECORD:
            block = os.read(descriptor, min(65536, MAX_PRIVATE_RECORD + 1 - len(raw)))
            if not block:
                break
            raw.extend(block)
        if len(raw) > MAX_PRIVATE_RECORD:
            raise ValidationError(oversize_code)
        try:
            return json.loads(raw)
        except (ValueError, UnicodeError, RecursionError):
            raise ValidationError("invalid_json") from None
    finally:
        os.close(descriptor)


def private_record_bytes(value, *, max_bytes=None):
    payload = canonical(value) + b"\n"
    if len(payload) > (MAX_PRIVATE_RECORD if max_bytes is None else max_bytes):
        raise ValidationError("private_record_limit")
    return payload


def checked_private_dir(path):
    """Recheck an already established private directory without launching Git."""
    path = no_alias(path)
    item = path.lstat()
    if not stat.S_ISDIR(item.st_mode) or item.st_uid != os.getuid() or item.st_mode & 0o077:
        raise ValidationError("unsafe_private_directory")
    return path


def write_private(path, value, *, directory_checked=False):
    payload = private_record_bytes(value)
    path = no_alias(path)
    (checked_private_dir if directory_checked else private_dir)(path.parent)
    if path.exists():
        read_private(path)
    descriptor, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def repository_id(worktree):
    common = git(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()
    return hashlib.sha256(os.fsencode(Path(common).resolve())).hexdigest()


# `dbsctrctl status` verifies the cycle's retained authority and can legitimately take several seconds
# on a cycle with a large document closure. Exceeding the bound is still a closed (not open) answer.
CYCLE_STATUS_TIMEOUT = 60


def cycle_open(enrollment, binding=None):
    """Openness by owner kind: the run authorization decides VM-resident runs (INT-099a),
    the lifecycle CLI decides every other enrollment. Either way a failed check is closed."""
    from . import run_authorization
    decided = run_authorization.open_check(enrollment, binding=binding)
    if decided is not None:
        return decided
    try:
        result = subprocess.run(["dbsctrctl", "status"], cwd=enrollment["worktree"],
                                capture_output=True, text=True, timeout=CYCLE_STATUS_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return False
    words = result.stdout.split()
    return result.returncode == 0 and len(words) >= 2 and words[0] == enrollment["cycle_id"] and words[1] in {"active", "finalizing"}


def validate_feedback_receipt(value, *, stored=False):
    version_key = "codex_version" if isinstance(value, dict) and "codex_version" in value else "client_version"
    fields = {"schema_version", "transport", version_key, "active_delivery", "idle_wake"}
    if stored:
        fields.add("assertion")
    closed(value, fields, fields)
    supported = {"codex-queue": {"0.163.0", "0.164.0"}, "opencode-prompt": {"2.1.2"}}
    if (not isinstance(value["transport"], str) or not isinstance(value[version_key], str)
            or value["transport"] not in supported or value[version_key] not in supported[value["transport"]]
            or version_key == "codex_version" and value["transport"] != "codex-queue"
            or value["active_delivery"] is not True or value["idle_wake"] is not True
            or stored and value["assertion"] != "operator_supplied"):
        raise ValidationError("invalid_feedback_receipt")
    return {**value, "assertion": "operator_supplied"}


def validate_enrollment(value):
    closed(value, {"schema_version", "enabled"}, ENROLLMENT_FIELDS)
    if type(value["enabled"]) is not bool:
        raise ValidationError("invalid_feature_flag")
    if not value["enabled"]:
        return dict(value)
    required = {"worktree", "adapter", "adapter_digest", "repository_id", "session_id", "cycle_id", "base", "state_dir"}
    if not required <= set(value) or value.get("mode", "shadow") != "shadow":
        raise ValidationError("invalid_enrollment")
    value = dict(value)
    value.setdefault("mode", "shadow")
    value.setdefault("client", "codex")
    if not isinstance(value["client"], str) or value["client"] not in {"codex", "opencode"}:
        raise ValidationError("invalid_client")
    try:
        session = (str(uuid.UUID(value["session_id"])) if value["client"] == "codex"
                   else value["session_id"] if isinstance(value["session_id"], str)
                   and re.fullmatch(r"ses_[A-Za-z0-9]{1,120}", value["session_id"]) else None)
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("invalid_session") from None
    if session is None or session != value["session_id"]:
        raise ValidationError("invalid_session")
    identifier(value["cycle_id"])
    root = no_alias(Path(value["worktree"]))
    if not root.is_dir() or Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != root.resolve():
        raise ValidationError("invalid_worktree")
    admin = git(root, "rev-parse", "--path-format=absolute", "--git-dir").decode().strip()
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()
    if Path(admin).resolve() == Path(common).resolve():
        raise ValidationError("linked_worktree_required")
    branch = git(root, "symbolic-ref", "--short", "HEAD").decode().strip()
    if branch in {"main", "master"}:
        raise ValidationError("task_branch_required")
    if value["repository_id"] != repository_id(root):
        raise ValidationError("repository_identity_changed")
    relative(value["adapter"])
    adapter = root / value["adapter"]
    if adapter.is_symlink() or not adapter.is_file() or adapter.resolve().is_relative_to(root.resolve()) is False:
        raise ValidationError("invalid_adapter")
    if not isinstance(value["adapter_digest"], str) or not DIGEST.fullmatch(value["adapter_digest"]) or hashlib.sha256(adapter.read_bytes()).hexdigest() != value["adapter_digest"]:
        raise ValidationError("adapter_identity_changed")
    value.setdefault("adapter_python", sys.executable)
    admission_target(value)
    interpreter = Path(text(value["adapter_python"]))
    if not interpreter.is_absolute() or not interpreter.is_file() or not os.access(interpreter, os.X_OK):
        raise ValidationError("adapter_python_unavailable")
    state = no_alias(Path(value["state_dir"]))
    outside_git(state)
    git(root, "rev-parse", "--verify", text(value["base"]) + "^{commit}")
    config = value.setdefault("adapter_config", {})
    if not isinstance(config, dict) or len(canonical(config)) > 64 * 1024:
        raise ValidationError("invalid_adapter_config")
    if "remote_engine" in config:
        from . import remote_engine
        remote_engine.validate_config(config, repository_id=value["repository_id"], worktree=root)
    for name, default, maximum in (("max_running", 2, 8), ("max_expensive", 1, 4)):
        value.setdefault(name, default)
        if type(value[name]) is not int or not 1 <= value[name] <= maximum:
            raise ValidationError("invalid_budget")
    if value["max_expensive"] > value["max_running"]:
        raise ValidationError("invalid_budget")
    for name, default, maximum in (("debounce_seconds", 1.0, 60), ("max_debounce_seconds", 5.0, 120), ("admission_timeout_seconds", 30.0, 600)):
        value.setdefault(name, default)
        if type(value[name]) not in {int, float} or not 0 <= value[name] <= maximum:
            raise ValidationError("invalid_timing")
    if value["max_debounce_seconds"] < value["debounce_seconds"]:
        raise ValidationError("invalid_timing")
    value.setdefault("feedback_enabled", False)
    value.setdefault("checkpoints_enabled", False)
    if type(value["checkpoints_enabled"]) is not bool:
        raise ValidationError("invalid_checkpoint_flag")
    if type(value["feedback_enabled"]) is not bool:
        raise ValidationError("invalid_feedback_flag")
    qualification = value.get("feedback_qualification")
    if qualification is not None:
        if not isinstance(qualification, dict):
            raise ValidationError("invalid_feedback_qualification")
        version_key = "codex_version" if "codex_version" in qualification else "client_version"
        fields = {"transport", version_key, "qualified"}
        closed(qualification, fields, fields)
        if (qualification["transport"] != {"codex": "codex-queue", "opencode": "opencode-prompt"}[value["client"]]
                or type(qualification["qualified"]) is not bool):
            raise ValidationError("invalid_feedback_qualification")
        text(qualification[version_key], 128)
    receipt = value.get("feedback_qualification_receipt")
    if receipt is not None:
        validate_feedback_receipt(receipt, stored=True)
    if value["feedback_enabled"]:
        if receipt is None or qualification is None:
            raise ValidationError("invalid_feedback_receipt")
        version_key = "codex_version" if "codex_version" in receipt else "client_version"
        if qualification != {"transport": receipt["transport"], version_key: receipt[version_key], "qualified": True}:
            raise ValidationError("invalid_feedback_receipt")
    for name in ("reviews_enabled", "review_feedback_enabled"):
        value.setdefault(name, False)
        if type(value[name]) is not bool:
            raise ValidationError("invalid_review_flag")
    if value["review_feedback_enabled"] and (not value["reviews_enabled"] or not value["feedback_enabled"]):
        raise ValidationError("invalid_review_feedback")
    if value["reviews_enabled"]:
        try:
            from . import pr_agent_review
            value["review_config"] = pr_agent_review.validate_config(value.get("review_config"))
        except (ImportError, ValueError):
            raise ValidationError("invalid_review_config") from None
    elif "review_config" in value:
        raise ValidationError("invalid_review_config")
    if value.get("load_limit") is not None and (type(value["load_limit"]) not in {int, float} or value["load_limit"] <= 0):
        raise ValidationError("invalid_load_limit")
    return value


def load_enrollment(path):
    return validate_enrollment(read_private(path))


def default_state_root():
    return Path.home() / ".local/state/dotfiles-ai/continuous-validation"


def budget_root():
    # All enrollments use one host/user admission authority, even when their
    # artifact directories differ. Native permissions, not this budget, isolate users.
    return default_state_root() / "admission"


def validate_input_patterns(patterns):
    if not isinstance(patterns, list) or not 1 <= len(patterns) <= 128:
        raise ValidationError("invalid_input_patterns")
    for pattern in patterns:
        text(pattern)
        relative(pattern[1:] if pattern.startswith("!") else pattern)
    if not any(not pattern.startswith("!") for pattern in patterns):
        raise ValidationError("positive_input_pattern_required")
    return patterns


def matches(path, patterns):
    def matched(pattern):
        return pattern == "**" or fnmatch.fnmatchcase(path, pattern) or PurePosixPath(path).match(pattern)
    return (any(matched(pattern) for pattern in patterns if not pattern.startswith("!"))
            and not any(matched(pattern[1:]) for pattern in patterns if pattern.startswith("!")))


def declared_templates(patterns):
    """Exact, glob-free positive patterns naming a `.env.*` file: the adapter's tracked-template declaration."""
    return {pattern for pattern in patterns
            if not pattern.startswith("!") and PurePosixPath(pattern).name.startswith(".env.")
            and not any(character in pattern for character in "*?[")}


def selected_name(name, patterns):
    parts = PurePosixPath(name).parts
    if any(part in RESERVED for part in parts) or parts[-1] == ".env":
        return False
    if parts[-1].startswith(".env."):
        return name in declared_templates(patterns) and matches(name, patterns)
    return matches(name, patterns)


def inventory(worktree, patterns, *, content=True, omit_unsupported=False):
    templates = declared_templates(patterns)
    if templates:
        tracked = set(git(worktree, "ls-files", "--cached", "-z").split(b"\0"))
        if any(name.encode() not in tracked for name in templates):
            raise ValidationError("template_not_tracked")
    paths = git(worktree, "ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0")
    entries = {}
    total = 0
    for raw in sorted(set(paths)):
        if not raw:
            continue
        try:
            name = raw.decode("utf-8")
        except UnicodeError:
            raise ValidationError("unsupported_filename") from None
        relative(name)
        if not selected_name(name, patterns):
            continue
        source = worktree / name
        if not os.path.lexists(source):
            continue
        item = source.lstat()
        if source.is_symlink():
            if omit_unsupported:
                continue
            raise ValidationError("source_symlink_unsupported")
        if not stat.S_ISREG(item.st_mode) or not source.resolve().is_relative_to(worktree.resolve()):
            if omit_unsupported:
                continue
            raise ValidationError("source_kind_unsupported")
        total += item.st_size
        if len(entries) >= MAX_FILES or total > MAX_SOURCE:
            raise ValidationError("source_limit")
        entries[name] = {"size": item.st_size, "executable": bool(item.st_mode & 0o111)}
        if content:
            entries[name]["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
        else:
            entries[name].update(mtime=item.st_mtime_ns, inode=item.st_ino)
    return entries


def historical_inputs(worktree, revisions, patterns, live_size, *, omit_unsupported=False):
    """Resolve only selected historical blobs; never transfer original Git trees."""
    trees = {}
    objects = set()
    for revision in set(revisions):
        entries = []
        raw_tree = git(worktree, "ls-tree", "-r", "-z", revision)
        if len(raw_tree) > MAX_JSON * 8:
            raise ValidationError("snapshot_tree_limit")
        for raw in raw_tree.split(b"\0"):
            if not raw:
                continue
            header, raw_name = raw.split(b"\t", 1)
            try:
                name = raw_name.decode("utf-8")
            except UnicodeError:
                raise ValidationError("unsupported_filename") from None
            relative(name)
            if not selected_name(name, patterns):
                continue
            mode, kind, object_id = header.decode().split()
            if mode not in {"100644", "100755"} or kind != "blob":
                if omit_unsupported:
                    continue
                raise ValidationError("source_kind_unsupported")
            entries.append((mode, object_id, name))
            objects.add(object_id)
            if len(entries) > MAX_FILES or len(objects) > MAX_FILES * 3:
                raise ValidationError("snapshot_history_limit")
        trees[revision] = entries
    ordered = sorted(objects)
    sizes = {}
    if ordered:
        checked = git(worktree, "cat-file", "--batch-check", input_data=("\n".join(ordered) + "\n").encode())
        for line in checked.decode().splitlines():
            object_id, kind, size = line.split()
            if kind != "blob":
                raise ValidationError("historical_object_invalid")
            sizes[object_id] = int(size)
    if set(sizes) != objects or live_size + sum(sizes.values()) > MAX_SOURCE:
        raise ValidationError("source_history_limit")
    payload = git(worktree, "cat-file", "--batch", input_data=("\n".join(ordered) + "\n").encode()) if ordered else b""
    blobs = {}
    position = 0
    for object_id in ordered:
        ending = payload.index(b"\n", position)
        header = payload[position:ending].decode().split()
        if header != [object_id, "blob", str(sizes[object_id])]:
            raise ValidationError("historical_object_invalid")
        position = ending + 1
        blobs[object_id] = payload[position:position + sizes[object_id]]
        position += sizes[object_id] + 1
    return trees, blobs


def committed_inventory(entries, blobs, patterns):
    """Count every materialized path, including repeated references to one blob."""
    if sum(len(blobs[oid]) for _, oid, _ in entries) > MAX_SOURCE:
        raise ValidationError("source_limit")
    files = {name: {"executable": mode == "100755", "size": len(blobs[oid]),
                    "sha256": hashlib.sha256(blobs[oid]).hexdigest()}
             for mode, oid, name in entries}
    if not declared_templates(patterns) <= files.keys():
        raise ValidationError("template_not_tracked")
    return files


def write_committed_files(root, entries, blobs):
    for mode, oid, name in entries:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blobs[oid])
        target.chmod(0o555 if mode == "100755" else 0o444)


def deterministic_commit(path, tree, parents, label):
    environment = {**os.environ, "GIT_AUTHOR_NAME": "Validation Snapshot",
                   "GIT_AUTHOR_EMAIL": "snapshot@invalid", "GIT_COMMITTER_NAME": "Validation Snapshot",
                   "GIT_COMMITTER_EMAIL": "snapshot@invalid", "GIT_AUTHOR_DATE": "2000-01-01T00:00:00+0000",
                   "GIT_COMMITTER_DATE": "2000-01-01T00:00:00+0000"}
    arguments = ["commit-tree", tree]
    for parent in parents:
        arguments.extend(["-p", parent])
    return git(path, *arguments, input_data=(label + "\n").encode(), environment=environment).decode().strip()


def filtered_git(path, trees, blobs, ancestor, head, base, *, committed=False):
    """Retain selector topology with bounded selected trees and fixed metadata."""
    git(path, "init", "-q")
    git(path, "config", "user.name", "Validation Snapshot")
    git(path, "config", "user.email", "snapshot@invalid")
    git(path, "config", "commit.gpgsign", "false")
    git(path, "config", "core.logAllRefUpdates", "false")
    if blobs:
        data = bytearray()
        for content in blobs.values():
            data.extend(b"blob\ndata " + str(len(content)).encode() + b"\n" + content + b"\n")
        data.extend(b"done\n")
        git(path, "fast-import", "--quiet", input_data=bytes(data))
    mapped = {}
    for original in (ancestor, head, base):
        if original in mapped:
            continue
        git(path, "read-tree", "--empty")
        entries = trees[original]
        if entries:
            data = b"".join((mode + " " + object_id + "\t" + name).encode() + b"\0" for mode, object_id, name in entries)
            git(path, "update-index", "-z", "--index-info", input_data=data)
        tree = git(path, "write-tree").decode().strip()
        parents = [] if original == ancestor else [mapped[ancestor]]
        mapped[original] = deterministic_commit(path, tree, parents, "Filtered source " + original)
    git(path, "read-tree", mapped[head])
    if not committed:
        git(path, "add", "--all")
    tree = git(path, "write-tree").decode().strip()
    commit = deterministic_commit(path, tree, [mapped[head]], "Advisory immutable snapshot")
    git(path, "update-ref", "refs/heads/snapshot", commit)
    git(path, "update-ref", "refs/heads/base", mapped[base])
    git(path, "symbolic-ref", "HEAD", "refs/heads/snapshot")
    # Rebuild index records without capture-specific inode/stat fields. Optional
    # index refresh is disabled in adapter children so selection stays stable.
    final_entries = git(path, "ls-tree", "-r", "-z", commit)
    git(path, "read-tree", "--empty")
    if final_entries:
        index = b"".join(raw.replace(b" blob ", b" ", 1) + b"\0" for raw in final_entries.split(b"\0") if raw)
        git(path, "update-index", "-z", "--index-info", input_data=index)
    git_bytes = sum(item.stat().st_size for item in (path / ".git").rglob("*") if item.is_file())
    if git_bytes > MAX_SOURCE + 16 * 1024 * 1024:
        raise ValidationError("snapshot_git_limit")
    return commit, mapped[base]


class CommitCandidate(NamedTuple):
    head: str
    base: str
    enrollment_digest: str

    def watcher_id(self, enrollment):
        return "commit-" + digest({"base": self.base, "head": self.head, "repository": enrollment["repository_id"]})


def observe_commit(enrollment):
    root = Path(enrollment["worktree"])
    head = git(root, "rev-parse", "HEAD").decode().strip()
    base = git(root, "rev-parse", "--verify", enrollment["base"] + "^{commit}").decode().strip()
    return CommitCandidate(head, base, digest(enrollment))


def snapshot_identity(repository, head, base, files):
    return digest({"repository": repository, "head": head, "base": base, "files": files})


def snapshot_matches(snapshot, patterns, *, committed):
    root = Path(snapshot["path"])
    if committed:
        revisions = git(root, "rev-parse", "HEAD", "refs/heads/base").decode().splitlines()
        if revisions != [snapshot["commit"], snapshot["base"]]:
            return False
        if git(root, "diff", "--cached", "--name-only", "-z", snapshot["commit"]):
            return False
    return inventory(root, patterns) == snapshot["files"]


def capture_snapshot(worktree, patterns, state_dir, base, *, candidate=None):
    worktree = no_alias(Path(worktree)).resolve()
    validate_input_patterns(patterns)
    state = private_dir(Path(state_dir))
    snapshots = private_dir(state / "snapshots")
    if len(list(snapshots.iterdir())) >= MAX_RECORDS:
        raise ValidationError("snapshot_retention_limit")
    if candidate is None:
        head = git(worktree, "rev-parse", "HEAD").decode().strip()
        base = git(worktree, "rev-parse", "--verify", str(base) + "^{commit}").decode().strip()
        changes = git(worktree, "diff", "--name-only", "-z", base + "...HEAD")
        changes += git(worktree, "diff", "--name-only", "-z", "HEAD")
    else:
        head, base = candidate.head, candidate.base
        changes = git(worktree, "diff", "--no-renames", "--name-only", "-z", base + "..." + head)
    ancestor = git(worktree, "merge-base", base, head).decode().strip()
    if any(not selected_name(raw.decode(), patterns) for raw in changes.split(b"\0") if raw):
        raise ValidationError("excluded_changed_input")
    for attempt in range(3):
        before = inventory(worktree, patterns) if candidate is None else {}
        trees, blobs = historical_inputs(worktree, (ancestor, head, base), patterns,
                                        sum(entry["size"] for entry in before.values()))
        if candidate is not None:
            before = committed_inventory(trees[head], blobs, patterns)
            if sum(item["size"] for item in before.values()) + sum(map(len, blobs.values())) > MAX_SOURCE:
                raise ValidationError("source_history_limit")
        path = Path(tempfile.mkdtemp(prefix="source-", dir=snapshots))
        try:
            if candidate is not None:
                write_committed_files(path, trees[head], blobs)
            else:
                for name, metadata in before.items():
                    target = path / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    data = (worktree / name).read_bytes()
                    if hashlib.sha256(data).hexdigest() != metadata["sha256"]:
                        raise Interrupted("source_changed")
                    target.write_bytes(data)
                    target.chmod(0o555 if metadata["executable"] else 0o444)
                if inventory(worktree, patterns) != before or git(worktree, "rev-parse", "HEAD").decode().strip() != head:
                    raise Interrupted("source_changed")
            commit, mapped_base = filtered_git(path, trees, blobs, ancestor, head, base, committed=candidate is not None)
            changed = git(path, "diff", "--name-only", "-z", mapped_base + "...HEAD").split(b"\0")
            result = {"id": snapshot_identity(repository_id(worktree), head, base, before),
                      "path": str(path), "head": head, "base": mapped_base, "original_base": base,
                      "commit": commit, "files": before, "changed_paths": [raw.decode() for raw in changed if raw]}
            write_private(state / ("snapshot-" + path.name + ".json"), result)
            return result
        except Interrupted:
            shutil.rmtree(path)
            if attempt == 2:
                raise ValidationError("source_unstable") from None
        except Exception:
            shutil.rmtree(path)
            raise
    raise ValidationError("source_unstable")


@contextmanager
def locked(path, *, directory_checked=False):
    path = no_alias(path)
    (checked_private_dir if directory_checked else private_dir)(path.parent)
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        item = os.fstat(descriptor)
        if not stat.S_ISREG(item.st_mode) or item.st_uid != os.getuid() or item.st_nlink != 1 or item.st_mode & 0o077:
            raise ValidationError("unsafe_lock")
        deadline = time.monotonic() + 3
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise ValidationError("admission_lock_unavailable") from None
                time.sleep(0.02)
        yield
    finally:
        os.close(descriptor)


def generation_token(current):
    if not os.path.lexists(current):
        return None
    value = read_private(current)
    if (not isinstance(value, dict) or set(value) != {"request_id", "snapshot_id", "generation"}
            or type(value["generation"]) is not int or value["generation"] < 1):
        raise ValidationError("invalid_generation")
    identifier(value["request_id"])
    if not isinstance(value["snapshot_id"], str) or not DIGEST.fullmatch(value["snapshot_id"]):
        raise ValidationError("invalid_generation")
    return value


def retained_observations(state):
    result = {}
    for path in (state / "observations").iterdir():
        if len(result) > MAX_RECORDS:
            raise ValidationError("observation_retention_limit")
        if path.suffix != ".json" or not ID.fullmatch(path.stem):
            raise ValidationError("observation_inventory_invalid")
        item = path.lstat()
        if (not stat.S_ISREG(item.st_mode) or item.st_uid != os.getuid()
                or item.st_nlink != 1 or item.st_mode & 0o077):
            raise ValidationError("unsafe_private_record")
        result[path.stem] = path
    return result


CHECK_INPUTS = ("snapshot_id", "manifest_digest", "selection_digest", "check_id", "cache_key")


def reservation_matches(entry, observation):
    return (all(observation[k] == entry[k] for k in CHECK_INPUTS + ("id", "request_id", "generation"))
            and digest(observation["lane"]) == entry["lane_digest"])


def reservation_entries(state, retained):
    path = state / "retention.json"
    value = read_private(path) if os.path.lexists(path) else {"schema_version": 1, "entries": []}
    closed(value, {"schema_version", "entries"}, {"schema_version", "entries"})
    if not isinstance(value["entries"], list) or len(value["entries"]) > MAX_RECORDS:
        raise ValidationError("observation_reservation_invalid")
    fields = {"id", "request_id", "snapshot_id", "generation", "check_id", "manifest_digest",
              "selection_digest", "lane_digest", "cache_key", "state"}
    seen, owners, remaining = set(), set(), []
    for entry in value["entries"]:
        closed(entry, fields, fields | {"commit_owner"})
        for name in ("id", "request_id", "check_id"):
            identifier(entry[name])
        if entry["id"] in seen or not isinstance(entry["state"], str) or entry["state"] not in {"reserved", "started"}:
            raise ValidationError("observation_reservation_invalid")
        seen.add(entry["id"])
        if type(entry["generation"]) is not int or entry["generation"] < 1:
            raise ValidationError("observation_reservation_invalid")
        for name in ("snapshot_id", "manifest_digest", "selection_digest", "lane_digest", "cache_key"):
            if not isinstance(entry[name], str) or not DIGEST.fullmatch(entry[name]):
                raise ValidationError("observation_reservation_invalid")
        if "commit_owner" in entry:
            if entry["commit_owner"] is not True or entry["cache_key"] in owners:
                raise ValidationError("commit_owner_invalid")
            owners.add(entry["cache_key"])
        if entry["id"] in retained:
            observation = validate_observation(read_private(retained[entry["id"]]))
            if not reservation_matches(entry, observation):
                raise ValidationError("observation_reservation_identity_changed")
        else:
            remaining.append(dict(entry))
    return remaining


def save_reservations(state, entries):
    write_private(state / "retention.json", {"schema_version": 1, "entries": entries}, directory_checked=True)


def reserve_observations(state, current, expected, identities, request_id, snapshot_id, *, committed=False):
    with locked(state / "retention.lock"):
        with locked(current.with_suffix(".lock"), directory_checked=True):
            retained = retained_observations(state)
            entries = reservation_entries(state, retained)
            if len(retained) + len(entries) >= MAX_RECORDS or len(retained) + len(entries) + len(identities) > MAX_RECORDS:
                raise ValidationError("observation_retention_limit")
            latest = generation_token(current)
            if not committed and latest != expected:
                raise Interrupted("superseded")
            # Concurrent committed requests retain their own observations. Allocate
            # consecutive generations under the same lock as the reservation.
            generation = 1 if latest is None else latest["generation"] + 1
            # Elect once for the entire selection, including checks still queued
            # behind earlier work. A follower never becomes another owner.
            owners = {entry["cache_key"]: entry for entry in entries if entry.get("commit_owner")}
            joins = {}
            for identity in identities:
                identity["generation"] = generation
                owner = owners.get(identity["cache_key"])
                if identity.get("commit_owner") and owner is not None:
                    # Generations are local to each worktree, even in a shared store.
                    if (owner["request_id"] == request_id
                            or any(owner[k] != identity[k] for k in CHECK_INPUTS + ("lane_digest",))):
                        raise ValidationError("commit_owner_invalid")
                    joins[identity["check_id"]] = owner
                    del identity["commit_owner"]
            save_reservations(state, entries + identities)
            write_private(current, {"request_id": request_id, "snapshot_id": snapshot_id,
                                    "generation": generation}, directory_checked=True)
            return generation, joins


def start_observation(state, identity):
    with locked(state / "retention.lock"):
        entries = reservation_entries(state, retained_observations(state))
        matches = [entry for entry in entries if entry["id"] == identity["id"]]
        if len(matches) != 1 or matches[0] != identity:
            raise ValidationError("observation_reservation_changed")
        matches[0]["state"] = "started"
        save_reservations(state, entries)


def publish_observation(state, observation):
    validate_observation(observation)
    with locked(state / "retention.lock"):
        entries = reservation_entries(state, retained_observations(state))
        matches = [entry for entry in entries if entry["id"] == observation["id"]]
        if len(matches) != 1 or matches[0]["state"] != "started" or not reservation_matches(matches[0], observation):
            raise ValidationError("observation_reservation_changed")
        write_private(state / "observations" / (observation["id"] + ".json"), observation, directory_checked=True)
        save_reservations(state, [entry for entry in entries if entry["id"] != observation["id"]])


def release_unused_observations(state, request_id):
    if not os.path.lexists(state / "retention.json"):
        return
    with locked(state / "retention.lock"):
        entries = reservation_entries(state, retained_observations(state))
        remaining = [entry for entry in entries if entry["request_id"] != request_id or entry["state"] != "reserved"]
        if remaining != entries:
            save_reservations(state, remaining)


LOCAL_TARGET = "local"


def admission_target(enrollment):
    """Resource an admitted run may occupy; enrollment-owned, never adapter input."""
    return identifier(enrollment.get("admission_target", LOCAL_TARGET))


class Budget:
    """Cross-process leases use kernel locks, never PID reuse as ownership proof.

    Entries carry the target they may occupy. An unknown completion refuses only
    requests for its own target (or every target while it has none, a legacy
    entry), but always stays in the inventory and is charged against the limits.
    """

    # Keep the closed schema-2 inventory. Only the controller mints lease tokens;
    # old UUIDs and the standalone CI executor have ordinary queue priority.
    INTERACTIVE = "interactive-"
    MAX_ENTRIES = 256

    def __init__(self, root, max_running=2, max_expensive=1, target=LOCAL_TARGET, *, interactive=False):
        self.root = private_dir(Path(root))
        self.max_running = max_running
        self.max_expensive = min(max_expensive, 1)  # Parity has one expensive slot, even on an older index.
        self.target = identifier(target)
        self.interactive = interactive
        self.index = self.root / "index.json"

    @staticmethod
    def check_inventory(value):
        """Closed, bounded validation of a whole index; schema-1 live entries are target `local`."""
        if (not isinstance(value, dict) or set(value) != {"schema_version", "entries", "limits"}
                or len(canonical(value)) > MAX_JSON):
            raise ValidationError("invalid_schema")
        if type(value["schema_version"]) is not int or value["schema_version"] not in {1, 2}:
            raise ValidationError("unsupported_schema")
        limits = value["limits"]
        if (not isinstance(limits, dict) or set(limits) != {"max_running", "max_expensive"}
                or any(type(item) is not int or item < 1 for item in limits.values())
                or limits["max_expensive"] > limits["max_running"]):
            raise ValidationError("admission_limits_invalid")
        if not isinstance(value["entries"], list) or len(value["entries"]) > Budget.MAX_ENTRIES:
            raise ValidationError("admission_inventory_invalid")
        tokens = set()
        for entry in value["entries"]:
            if not isinstance(entry, dict) or set(entry) - {"token", "class", "state", "created", "target"} \
                    or not {"token", "class", "state", "created"} <= set(entry):
                raise ValidationError("admission_inventory_invalid")
            token = identifier(entry["token"])
            if (token in tokens or entry["class"] not in ("cheap", "expensive")
                    or entry["state"] not in ("queued", "running", "unknown")
                    or type(entry["created"]) not in {int, float}):
                raise ValidationError("admission_inventory_invalid")
            tokens.add(token)
            if "target" in entry:
                identifier(entry["target"])
            elif entry["state"] == "unknown":
                pass  # legacy-unscoped: no knowable target, fail closed for everyone
            elif value["schema_version"] == 1:
                entry["target"] = LOCAL_TARGET
            else:
                raise ValidationError("admission_inventory_invalid")
        return value

    def _read(self, *, refuse_unknown=True, cleanup=False):
        """`cleanup` removes only the caller's own entry: no lease probing of others, no refusal."""
        value: dict[str, Any] = read_private(self.index) if self.index.exists() else {
            "schema_version": 2, "entries": [],
            "limits": {"max_running": self.max_running, "max_expensive": self.max_expensive}}
        self.check_inventory(value)
        if cleanup:
            value["schema_version"] = 2
            return value
        retained = []
        for entry in value["entries"]:
            if entry["state"] == "unknown":
                if refuse_unknown and entry.get("target") in {None, self.target}:
                    raise ValidationError("admission_completion_unknown")
                retained.append(entry)  # charged and kept; never cleared or inferred terminal
                continue
            lease = self.root / (entry["token"] + ".lease")
            if not lease.exists():
                raise ValidationError("admission_lease_missing")
            descriptor = os.open(lease, os.O_RDWR | os.O_NOFOLLOW)
            try:
                details = os.fstat(descriptor)
                if details.st_uid != os.getuid() or details.st_nlink != 1 or details.st_mode & 0o077:
                    raise ValidationError("unsafe_admission_lease")
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    retained.append(entry)
                else:
                    # A released controller lock does not prove its admitted
                    # subprocess or engine work stopped after a crash.
                    if entry["state"] == "running":
                        raise ValidationError("admission_completion_unknown")
            finally:
                os.close(descriptor)
        value["schema_version"] = 2
        value["entries"] = retained
        return value

    def _next_waiter(self, value, now):
        """Choose among queued leases only. Unknown executions still consume both limits."""
        charged = [item for item in value["entries"] if item["state"] in {"running", "unknown"}]
        if len(charged) >= min(self.max_running, value["limits"]["max_running"]):
            return None
        expensive_limit = min(self.max_expensive, value["limits"]["max_expensive"])
        expensive_free = sum(item["class"] == "expensive" for item in charged) < expensive_limit

        def order(item):
            # Within each priority, prefer cheap checks until a checkpoint has waited five seconds.
            background = not item["token"].startswith(self.INTERACTIVE)
            recent_expensive = item["class"] == "expensive" and item["created"] >= now - 5
            return background, recent_expensive, item["created"]

        eligible = (item for item in value["entries"] if item["state"] == "queued"
                    and (expensive_free or item["class"] == "cheap"))
        return min(eligible, key=order, default=None)

    @contextmanager
    def slot(self, kind, cancel=lambda: False, timeout=30, pressure=lambda: False):
        if kind not in {"cheap", "expensive"}:
            raise ValidationError("invalid_check_class")
        token = (self.INTERACTIVE if self.interactive else "") + uuid.uuid4().hex
        lease = self.root / (token + ".lease")
        descriptor = os.open(lease, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        started = time.monotonic()
        entry = {"token": token, "class": kind, "state": "queued", "created": started, "target": self.target}
        registered = False
        retain_unknown = False
        try:
            while True:
                if cancel():
                    raise Interrupted("superseded")
                if time.monotonic() - started > timeout:
                    raise Deferred("admission_deferred")
                with locked(self.root / "index.lock"):
                    value = self._read()
                    entries = value["entries"]
                    current = next((item for item in entries if item["token"] == token), None)
                    if current != (entry if registered else None):
                        raise ValidationError("admission_inventory_invalid")
                    # A pressure-blocked waiter must not prevent cheap work. Preserve
                    # its original age and deadline if it can compete again.
                    if kind == "expensive" and pressure():
                        if registered:
                            entries.remove(entry)
                        if registered or not self.index.exists():
                            write_private(self.index, value)
                        registered = False
                    else:
                        if not registered:
                            if len(entries) >= self.MAX_ENTRIES:
                                raise Deferred("admission_deferred")
                            entries.append(entry.copy())
                        now = time.monotonic()
                        if now - started > timeout:
                            raise Deferred("admission_deferred")
                        winner = self._next_waiter(value, now)
                        admitted = winner == entry
                        if admitted:
                            winner["state"] = entry["state"] = "running"
                        if admitted or not registered:
                            # A failed directory sync can follow a successful rename.
                            registered = True
                            write_private(self.index, value)
                        if admitted:
                            break
                time.sleep(0.05)
            try:
                yield time.monotonic() - started
            except UncertainTermination:
                retain_unknown = True
                raise
        finally:
            try:
                if registered:
                    with locked(self.root / "index.lock"):
                        # Settle only our exact entry. Never retry failed settlement as ordinary release.
                        value = self._read(cleanup=True)
                        owned = next((item for item in value["entries"] if item == entry), None)
                        if owned is None:
                            raise ValidationError("admission_inventory_invalid")
                        if retain_unknown:
                            owned["state"] = "unknown"
                        else:
                            value["entries"].remove(owned)
                        write_private(self.index, value)
            finally:
                os.close(descriptor)
            if not retain_unknown:
                lease.unlink(missing_ok=True)


APPROVAL = "ANNOTATE {token} {target}"


def _write_receipt(path, record):
    """Receipts are retained history: an existing file may only be re-written with identical content."""
    if path.exists() and read_private(path) != record:
        raise ValidationError("receipt_collision")
    write_private(path, record, directory_checked=True)


def _expected_preimage(value, code):
    if not isinstance(value, str) or DIGEST.fullmatch(value) is None:
        raise ValidationError(code)
    return value


def admission_annotate(token, target, approval, *, expected_sha256, root=None, receipt_dir=None):
    """Name the target of one legacy-unscoped unknown entry; never clears or reclassifies it.

    The reviewed raw-index digest is checked inside the index lock before anything is written.
    """
    token, target = identifier(token), identifier(target)
    if approval != APPROVAL.format(token=token, target=target):
        raise ValidationError("annotation_approval_mismatch")
    expected_sha256 = _expected_preimage(expected_sha256, "annotation_preimage_invalid")
    root = Path(budget_root() if root is None else root)
    receipts = Path(default_state_root() / "admission-annotations" if receipt_dir is None else receipt_dir)
    index = no_alias(root / "index.json")
    if not index.is_file():
        raise ValidationError("annotation_index_invalid")
    with locked(root / "index.lock"):
        raw = index.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValidationError("annotation_preimage_changed")
        value = read_private(index)
        if (not isinstance(value, dict) or type(value.get("schema_version")) is not int
                or value["schema_version"] not in {1, 2} or not isinstance(value.get("entries"), list)):
            raise ValidationError("annotation_index_invalid")
        matches = [entry for entry in value["entries"] if isinstance(entry, dict) and entry.get("token") == token]
        if len(matches) != 1:
            raise ValidationError("annotation_entry_unavailable")
        entry = matches[0]
        if entry.get("state") != "unknown":
            raise ValidationError("annotation_entry_not_unknown")
        if "target" in entry:
            if entry["target"] == target:
                return {"schema_version": 1, "status": "unchanged", "token": token, "target": target}
            raise ValidationError("annotation_entry_already_scoped")
        entry["target"] = target
        Budget.check_inventory(json.loads(canonical(value)))
        payload = private_record_bytes(value)
        receipt = {"schema_version": 1, "kind": "cv-admission-annotation-v1", "token": token,
                   "target": target, "before_sha256": hashlib.sha256(raw).hexdigest(),
                   "before": raw.decode(), "after_sha256": hashlib.sha256(payload).hexdigest()}
        private_dir(receipts)
        path = receipts / f"{receipt['before_sha256'][:16]}-{token}.json"
        # The receipt precedes the index write and records the intended post-image. An unapplied
        # receipt is harmless: restore needs the current bytes to equal that post-image.
        _write_receipt(path, receipt)
        write_private(index, value)
        if hashlib.sha256(index.read_bytes()).hexdigest() != receipt["after_sha256"]:
            raise ValidationError("annotation_readback_mismatch")
    return {"schema_version": 1, "status": "annotated", "token": token, "target": target, "receipt": str(path)}


RESTORE_APPROVAL = "RESTORE {token} {target}"


def admission_restore(receipt, approval, *, expected_sha256, root=None, receipt_dir=None):
    """Return the index to the exact bytes recorded by one annotation receipt.

    Under the same index lock it requires the current raw bytes to equal both the
    reviewed digest and the receipt's post-image, so a newer claim is never overwritten.
    Annotation and restore receipts are retained.
    """
    expected_sha256 = _expected_preimage(expected_sha256, "restore_preimage_invalid")
    root = Path(budget_root() if root is None else root)
    receipts = Path(default_state_root() / "admission-annotations" if receipt_dir is None else receipt_dir)
    receipt = Path(receipt)
    if receipt.is_symlink() or receipt.parent.resolve() != receipts.resolve():
        raise ValidationError("restore_receipt_invalid")  # only retained receipts of this state root
    try:
        data = read_private(receipt)
    except (OSError, ValidationError):
        raise ValidationError("restore_receipt_invalid") from None
    fields = {"schema_version", "kind", "token", "target", "before_sha256", "before", "after_sha256"}
    if (not isinstance(data, dict) or set(data) != fields or data["kind"] != "cv-admission-annotation-v1"
            or data["schema_version"] != 1 or not isinstance(data["before"], str)
            or hashlib.sha256(data["before"].encode()).hexdigest() != data["before_sha256"]):
        raise ValidationError("restore_receipt_invalid")
    token, target = identifier(data["token"]), identifier(data["target"])
    _expected_preimage(data["after_sha256"], "restore_receipt_invalid")
    if approval != RESTORE_APPROVAL.format(token=token, target=target):
        raise ValidationError("restore_approval_mismatch")
    try:
        prior = json.loads(data["before"])
    except ValueError:
        raise ValidationError("restore_receipt_invalid") from None
    if private_record_bytes(prior) != data["before"].encode():
        raise ValidationError("restore_receipt_invalid")  # only exactly reproducible bytes are restored
    Budget.check_inventory(json.loads(canonical(prior)))
    originals = [entry for entry in prior["entries"] if entry.get("token") == token]
    if len(originals) != 1 or originals[0].get("state") != "unknown" or "target" in originals[0]:
        raise ValidationError("restore_receipt_invalid")
    index = no_alias(root / "index.json")
    if not index.is_file():
        raise ValidationError("restore_index_invalid")
    with locked(root / "index.lock"):
        current = index.read_bytes()
        current_sha = hashlib.sha256(current).hexdigest()
        if current_sha != expected_sha256 or current_sha != data["after_sha256"]:
            raise ValidationError("restore_state_changed")
        present = [entry for entry in read_private(index)["entries"] if entry.get("token") == token]
        if len(present) != 1 or present[0].get("state") != "unknown" or present[0].get("target") != target:
            raise ValidationError("restore_state_changed")
        record = {"schema_version": 1, "kind": "cv-admission-restore-v1", "token": token, "target": target,
                  "annotation_before_sha256": data["before_sha256"], "from_sha256": current_sha,
                  "to_sha256": data["before_sha256"]}
        private_dir(receipts)
        path = receipts / f"{current_sha[:16]}-{token}-restore.json"
        _write_receipt(path, record)
        write_private(index, prior)
        if hashlib.sha256(index.read_bytes()).hexdigest() != data["before_sha256"]:
            raise ValidationError("restore_readback_mismatch")
    return {"schema_version": 1, "status": "restored", "token": token, "target": target, "receipt": str(path)}


def pressure(enrollment):
    try:
        limit = enrollment.get("load_limit") or max(1, (os.cpu_count() or 1) * 0.75)
        return os.getloadavg()[0] > limit
    except (AttributeError, OSError):
        return True


def process(argv, payload, cwd, log_path, timeout, cancel=lambda: False):
    """JSON stdout is bounded; raw stderr and owned descendants stay private."""
    private_dir(log_path.parent)
    descriptor = os.open(log_path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    child = None
    selector = selectors.DefaultSelector()
    output = bytearray()
    started = time.monotonic()
    try:
        details = os.fstat(descriptor)
        if details.st_uid != os.getuid() or details.st_nlink != 1 or details.st_mode & 0o077:
            os.close(descriptor)
            raise ValidationError("unsafe_log")
        with os.fdopen(descriptor, "ab", buffering=0) as log:
            child = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, start_new_session=True,
                                     env={**git_environment(), "PYTHONDONTWRITEBYTECODE": "1"})
            try:
                os.setpriority(os.PRIO_PROCESS, child.pid, 10)
            except (AttributeError, OSError):
                pass
            pending_input = canonical(payload)
            input_offset = 0
            if child.stdin is None or child.stdout is None or child.stderr is None:
                raise ValidationError("adapter_unavailable")
            os.set_blocking(child.stdin.fileno(), False)
            selector.register(child.stdin, selectors.EVENT_WRITE, "input")
            selector.register(child.stdout, selectors.EVENT_READ, "output")
            selector.register(child.stderr, selectors.EVENT_READ, "stderr")
            while True:
                if cancel():
                    raise Interrupted("superseded")
                if time.monotonic() - started > timeout:
                    raise Interrupted("execution_timeout")
                check_log = Path(payload["log_path"]) if payload.get("log_path") else log_path
                if log_path.stat().st_size > MAX_LOG or check_log.exists() and check_log.stat().st_size > MAX_LOG:
                    raise Interrupted("log_limit")
                for key, _ in selector.select(0.1):
                    if key.data == "input":
                        try:
                            input_offset += os.write(key.fd, pending_input[input_offset:input_offset + 65536])
                        except BrokenPipeError:
                            input_offset = len(pending_input)
                        if input_offset == len(pending_input):
                            selector.unregister(key.fileobj)
                            child.stdin.close()
                    else:
                        data = os.read(key.fd, 65536)
                        if data:
                            if key.data == "stderr":
                                remaining = max(0, MAX_LOG - log.tell())
                                log.write(data[:remaining])
                                if len(data) > remaining:
                                    raise Interrupted("log_limit")
                            else:
                                output.extend(data)
                                if len(output) > MAX_JSON:
                                    raise Interrupted("adapter_output_limit")
                        else:
                            selector.unregister(key.fileobj)
                if child.poll() is not None and not selector.get_map():
                    break
            if check_log.exists() and check_log.stat().st_size > MAX_LOG:
                raise Interrupted("log_limit")
            if child.returncode:
                raise ValidationError("adapter_command_failed")
            try:
                return json.loads(output)
            except (ValueError, UnicodeError):
                raise ValidationError("adapter_json_invalid") from None
    except OSError:
        raise ValidationError("adapter_unavailable") from None
    finally:
        selector.close()
        if child is not None:
            uncertain = False
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            except OSError:
                uncertain = True
            try:
                child.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                pass
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except OSError:
                uncertain = True
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                uncertain = True
            if child.stdout:
                child.stdout.close()
            if child.stderr:
                child.stderr.close()
            if child.stdin and not child.stdin.closed:
                child.stdin.close()
            if uncertain:
                raise UncertainTermination("termination_unconfirmed")


def validate_manifest(value, *, enrollment=None):
    closed(value, {"schema_version", "adapter_id", "input_patterns", "checks"}, {"schema_version", "adapter_id", "input_patterns", "checks"})
    identifier(value["adapter_id"])
    validate_input_patterns(value["input_patterns"])
    if not isinstance(value["checks"], list) or not 1 <= len(value["checks"]) <= 256:
        raise ValidationError("invalid_checks")
    seen = set()
    remote = None
    if enrollment is not None and "remote_engine" in enrollment.get("adapter_config", {}):
        from . import remote_engine
        remote = remote_engine.validate_config(enrollment["adapter_config"],
            repository_id=enrollment["repository_id"], worktree=enrollment["worktree"])
    for check in value["checks"]:
        closed(check, CHECK_FIELDS, CHECK_FIELDS)
        identifier(check["id"])
        if check["id"] == "pr-agent-review":
            raise ValidationError("reserved_review_check")
        if check["id"] in seen or check["class"] not in {"cheap", "expensive"} or check["backend"] not in {"native", "dagger"}:
            raise ValidationError("invalid_check")
        seen.add(check["id"])
        closed(check["lane"], LANE_FIELDS, LANE_FIELDS)
        if not isinstance(check["configuration"], dict):
            raise ValidationError("invalid_check")
        limit = 3600
        if remote is not None:
            limit = remote_engine.timeout_limit(remote, check)
        if type(check["timeout_seconds"]) is not int or not 1 <= check["timeout_seconds"] <= limit or type(check["cacheable"]) is not bool:
            raise ValidationError("invalid_check")
        declaration = check["configuration"].get("test_identity")
        if declaration is not None and (not isinstance(declaration, str)
                                        or declaration not in {"pytest-junit-v1", "not_applicable"}):
            raise ValidationError("invalid_test_identity_declaration")
    return value


def adapter_call(enrollment, action, payload, root, state, cancel=lambda: False, timeout=60):
    # Control permission belongs to the parent. Repository processes receive only
    # the ordinary execution settings, including the preselected engine URI.
    config = {key: value for key, value in enrollment["adapter_config"].items() if key != "remote_engine"}
    payload = {**payload, "config": config}
    # A remote enrollment's child is isolated: no import-path environment or user site.
    isolated = ["-I"] if "remote_engine" in enrollment["adapter_config"] else []
    return process([enrollment["adapter_python"], *isolated, str(root / enrollment["adapter"]), action],
                   payload, root, state / "logs" / (uuid.uuid4().hex + ".log"), timeout, cancel)


def validate_adapter_result(result, check_id):
    fields = {"schema_version", "check_id", "status", "exit_code", "runtime", "test_ids", "diagnostic_codes"}
    closed(result, fields, fields)
    if (result["check_id"] != check_id or not isinstance(result["status"], str)
            or result["status"] not in {"passed", "failed", "unavailable", "interrupted"}
            or not isinstance(result["runtime"], dict)):
        raise ValidationError("invalid_check_result")
    if {"remote_engine", "remote_execution"} & result["runtime"].keys():
        raise ValidationError("reserved_remote_runtime")
    if result["exit_code"] is not None and (type(result["exit_code"]) is not int or not 0 <= result["exit_code"] <= 255):
        raise ValidationError("invalid_exit_code")
    if result["status"] == "passed" and result["exit_code"] != 0:
        raise ValidationError("invalid_pass")
    for field in ("test_ids", "diagnostic_codes"):
        if not isinstance(result[field], list) or len(result[field]) > 10000:
            raise ValidationError("invalid_diagnostics")
        for item in result[field]:
            text(item, 1024)
    if any(not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", item) for item in result["diagnostic_codes"]):
        raise ValidationError("invalid_diagnostic_code")
    return result


def require_shared_generation(adapter_python):
    from . import generation
    return generation.require_shared_generation(adapter_python)


def execute_adapter(enrollment, check, payload, root, state, cancel, execution):
    """Own the one remote guard around the ordinary local adapter process tree."""
    config = None
    if check["backend"] == "dagger" and "remote_engine" in enrollment["adapter_config"]:
        from . import remote_engine
        config = remote_engine.validate_config(enrollment["adapter_config"],
            repository_id=enrollment["repository_id"], worktree=enrollment["worktree"])
    if config is None:
        return validate_adapter_result(adapter_call(enrollment, "execute", payload, root, state,
            cancel, check["timeout_seconds"]), check["id"])
    # Parent and enrolled child must provably import one isolated generation.
    from . import generation
    shared = require_shared_generation(enrollment["adapter_python"])
    # The owner kind selects the control transport (INT-096/097): the VM-resident owner invokes
    # the installed host helper through sudo -n; every other receipt keeps the Mac bridge.
    owner = (remote_engine.VmLocalOwnerControl(config, state / "remote-engine")
             if remote_engine.owner_kind(config) == remote_engine.OWNER_KIND_VM_LOCAL
             else remote_engine.OwnerControl(config, state / "remote-engine"))
    with generation.hold_in_use(shared["id"]), remote_engine.remote_engine_session(
            config, check, execution=execution, owner=owner,
            cancel=cancel, remaining_seconds=check["timeout_seconds"]) as session:
        result = validate_adapter_result(adapter_call(enrollment, "execute", payload, root, state,
            session.cancel, session.work_timeout), check["id"])
    return {**result, "runtime": {**result["runtime"], **session.runtime,
                                  "generation": {"id": shared["id"], "files_sha256": shared["files_sha256"]}}}


def event(state, value):
    folder = private_dir(state / "events")
    if len(list(folder.iterdir())) >= MAX_RECORDS * 16:
        raise ValidationError("event_retention_limit")
    write_private(folder / (uuid.uuid4().hex + ".json"), {"schema_version": 1, "at": now(), **value})


def best_effort_event(state, value):
    """Optional telemetry cannot replace already durable diagnostic evidence."""
    try:
        event(state, value)
    except (ValidationError, OSError):
        pass


def summarize(observations, pending):
    statuses = {item["status"] for item in observations}
    if "failed" in statuses:
        return "failed"
    if pending:
        return "pending"
    if statuses - {"passed"}:
        return "unavailable"
    return "passed" if observations else "not_selected"


def _validate_request(request):
    closed(request, {"schema_version", "enrollment", "trigger"},
           {"schema_version", "enrollment", "trigger", "request_id", "checkpoint_head", "checks", "selection_pin"})
    if not isinstance(request["trigger"], str) or request["trigger"] not in TRIGGERS:
        raise ValidationError("invalid_trigger")
    if "checkpoint_head" in request and (
            request["trigger"] != "checkpoint" or not isinstance(request["checkpoint_head"], str)
            or re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", request["checkpoint_head"]) is None):
        raise ValidationError("invalid_checkpoint_head")
    # Named checks are an explicit affected request; other triggers keep the adapter's whole selection.
    if "checks" in request and (request["trigger"] != "affected" or not isinstance(request["checks"], list)
            or not 1 <= len(request["checks"]) <= 256
            or any(not isinstance(item, str) or not ID.fullmatch(item) for item in request["checks"])
            or len(set(request["checks"])) != len(request["checks"])):
        raise ValidationError("invalid_checks")
    if "selection_pin" in request and (request["trigger"] != "affected"
            or not isinstance(request["selection_pin"], str) or not DIGEST.fullmatch(request["selection_pin"])):
        raise ValidationError("invalid_selection_pin")


def request_record_base(request, enrollment_digest, kind):
    return {"schema_version": 1, "storage_version": 2, "kind": kind,
            "request_digest": digest(request), "enrollment_digest": enrollment_digest}


def unavailable_request(request, code, *, status="unavailable"):
    return {"schema_version": 1, "request_id": request["request_id"], "status": status,
            "error_code": code, "observations": [], "pending_checks": [code],
            "selection_complete": False, "advisory": True, "new_execution": False}


def validate_request_result(value, request_id, observations, *, completed):
    required = {"schema_version", "request_id", "status", "pending_checks", "advisory", "new_execution"}
    timing = {"preparation_seconds", "preparation_queue_seconds", "elapsed_seconds"}
    source = {"snapshot_id", "generation", "selection_complete", *timing}
    allowed = required | (source | {"receipt_context"} if completed else {"selection_complete"}) | {"error_code"}
    if (not isinstance(value, dict) or not required <= value.keys() or value.keys() - allowed
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["request_id"] != request_id or value["advisory"] is not True
            or type(value["new_execution"]) is not bool
            or not isinstance(value["status"], str)
            or value["status"] not in {"passed", "failed", "pending", "unavailable", "interrupted", "not_selected"}
            or not isinstance(value["pending_checks"], list) or len(value["pending_checks"]) > 258
            or any(not isinstance(item, str) or not ID.fullmatch(item) for item in value["pending_checks"])):
        raise ValidationError("request_journal_invalid")
    if "error_code" in value and (not isinstance(value["error_code"], str) or not ID.fullmatch(value["error_code"])):
        raise ValidationError("request_journal_invalid")
    if completed:
        if (not source <= value.keys() or not isinstance(value["snapshot_id"], str)
                or not DIGEST.fullmatch(value["snapshot_id"])
                or type(value["generation"]) is not int or value["generation"] < 1
                or type(value["selection_complete"]) is not bool
                or value["status"] != summarize(observations, value["pending_checks"])):
            raise ValidationError("request_journal_invalid")
        for name in timing:
            if (type(value[name]) not in {int, float} or value[name] < 0
                    or value[name] > sys.float_info.max
                    or type(value[name]) is float and not math.isfinite(value[name])):
                raise ValidationError("request_journal_invalid")
        if "receipt_context" in value:
            context = value["receipt_context"]
            fields = {"head", "base", "adapter", "basis", "content_digest", "selection_digest"}
            closed(context, fields, fields)
            closed(context["adapter"], {"id", "digest"}, {"id", "digest"})
            identifier(context["adapter"]["id"])
            if (context["basis"] not in BASES
                    or any(not isinstance(context[name], str)
                           or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", context[name]) for name in ("head", "base"))
                    or any(not isinstance(item, str) or not DIGEST.fullmatch(item)
                           for item in (context["adapter"]["digest"], context["content_digest"], context["selection_digest"]))):
                raise ValidationError("request_journal_invalid")
    elif (observations or value["status"] not in {"unavailable", "interrupted", "pending"}
          or value.get("selection_complete", False) is not False or "error_code" not in value):
        raise ValidationError("request_journal_invalid")
    return {**value, "observations": observations}


def completed_request_record(state, request, enrollment_digest, patterns, snapshot, result):
    references = []
    for observation in result["observations"]:
        actual = validate_observation(read_private(state / "observations" / (observation["id"] + ".json")))
        if actual != observation:
            raise ValidationError("observation_identity_changed")
        verify_join_origin(state, actual, request["trigger"])
        references.append({**{name: actual[name] for name in
                              ("id", "request_id", "snapshot_id", "generation", "check_id")},
                           "sha256": digest(actual)})
    return {**request_record_base(request, enrollment_digest, "completed"),
            "patterns": patterns, "head": snapshot["head"], "files_digest": digest(snapshot["files"]),
            "result": {key: value for key, value in result.items() if key != "observations"},
            "observation_refs": references,
            "observation_order_digest": digest([item["id"] for item in references])}


def replay_request_record(state, request, enrollment, record):
    base = {"schema_version", "request_digest", "enrollment_digest"}
    if (not isinstance(record, dict) or not base <= record.keys()
            or type(record["schema_version"]) is not int or record["schema_version"] != 1):
        raise ValidationError("request_journal_invalid")
    if record["request_digest"] != digest(request) or record["enrollment_digest"] != digest(read_private(Path(request["enrollment"]))):
        raise ValidationError("request_identity_reused")
    if "storage_version" not in record:
        if set(record) == base:
            return unavailable_request(request, "previous_execution_interrupted")
        if request["trigger"] == "commit":
            raise ValidationError("request_source_changed")
        allowed = base | {"patterns", "files", "head", "result"}
        if record.keys() - allowed or not (base | {"patterns", "files", "result"}) <= record.keys():
            raise ValidationError("request_journal_invalid")
        if not isinstance(record["patterns"], list) or not isinstance(record["files"], dict):
            raise ValidationError("request_journal_invalid")
        if (inventory(Path(enrollment["worktree"]), record["patterns"]) != record["files"]
                or record.get("head") is not None and git(Path(enrollment["worktree"]), "rev-parse", "HEAD").decode().strip() != record["head"]):
            raise ValidationError("request_source_changed")
        result = record["result"]
        if not isinstance(result, dict) or not isinstance(result.get("observations"), list) or len(result["observations"]) > 257:
            raise ValidationError("request_journal_invalid")
        observations = [validate_observation(item, legacy=True) for item in result["observations"]]
        if (len({item["id"] for item in observations}) != len(observations)
                or len({item["check_id"] for item in observations}) != len(observations)
                or any(item["request_id"] != request["request_id"]
                       or item["snapshot_id"] != result.get("snapshot_id")
                       or item["generation"] != result.get("generation") for item in observations)):
            raise ValidationError("request_journal_invalid")
        summary = {key: value for key, value in result.items() if key != "observations"}
        result = validate_request_result(summary, request["request_id"], observations, completed="snapshot_id" in summary)
        return {**result, "coalesced_with": request["request_id"], "new_execution": False}
    base |= {"storage_version", "kind"}
    if type(record["storage_version"]) is not int or record["storage_version"] != 2:
        raise ValidationError("request_journal_unsupported")
    kind = record.get("kind")
    if kind == "intent" and set(record) == base:
        return unavailable_request(request, "previous_execution_interrupted")
    if kind == "terminal" and set(record) == base | {"result"}:
        result = record["result"]
        if not isinstance(result, dict) or result.get("observations") != []:
            raise ValidationError("request_journal_invalid")
        summary = {key: value for key, value in result.items() if key != "observations"}
        result = validate_request_result(summary, request["request_id"], [], completed=False)
        return {**result, "coalesced_with": request["request_id"], "new_execution": False}
    fields = base | {"patterns", "head", "files_digest", "result", "observation_refs", "observation_order_digest"}
    if kind != "completed" or set(record) != fields or not isinstance(record["result"], dict):
        raise ValidationError("request_journal_invalid")
    validate_input_patterns(record["patterns"])
    if (not isinstance(record["files_digest"], str) or not DIGEST.fullmatch(record["files_digest"])
            or not isinstance(record["head"], str) or re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", record["head"]) is None):
        raise ValidationError("request_journal_invalid")
    root = Path(enrollment["worktree"])
    if request["trigger"] == "commit":
        candidate = observe_commit(enrollment)
        context = record["result"].get("receipt_context")
        if (not isinstance(context, dict) or candidate.head != record["head"]
                or context.get("base") != candidate.base):
            raise ValidationError("request_source_changed")
        trees, blobs = historical_inputs(root, [candidate.head], record["patterns"], 0)
        files = committed_inventory(trees[candidate.head], blobs, record["patterns"])
        if (digest(files) != record["files_digest"]
                or snapshot_identity(enrollment["repository_id"], candidate.head, candidate.base, files)
                != record["result"].get("snapshot_id") or observe_commit(enrollment) != candidate):
            raise ValidationError("request_source_changed")
    elif (digest(inventory(root, record["patterns"])) != record["files_digest"]
          or git(root, "rev-parse", "HEAD").decode().strip() != record["head"]):
        raise ValidationError("request_source_changed")
    refs = record["observation_refs"]
    if not isinstance(refs, list) or len(refs) > MAX_RECORDS:
        raise ValidationError("request_journal_invalid")
    observations, ids, checks = [], set(), set()
    for ref in refs:
        if not isinstance(ref, dict) or set(ref) != {"id", "sha256", "request_id", "snapshot_id", "generation", "check_id"}:
            raise ValidationError("request_journal_invalid")
        identifier(ref["id"])
        identifier(ref["check_id"])
        if ref["id"] in ids or ref["check_id"] in checks:
            raise ValidationError("request_journal_invalid")
        ids.add(ref["id"])
        checks.add(ref["check_id"])
        observation = validate_observation(read_private(state / "observations" / (ref["id"] + ".json")))
        if (digest(observation) != ref["sha256"]
                or any(observation[name] != ref[name] for name in ref if name != "sha256")
                or ref["request_id"] != request["request_id"]
                or ref["snapshot_id"] != record["result"].get("snapshot_id")
                or type(ref["generation"]) is not int or ref["generation"] != record["result"].get("generation")):
            raise ValidationError("request_journal_invalid")
        verify_join_origin(state, observation, request["trigger"])
        observations.append(observation)
    if digest([item["id"] for item in refs]) != record["observation_order_digest"]:
        raise ValidationError("request_journal_invalid")
    result = validate_request_result(record["result"], request["request_id"], observations, completed=True)
    context = result.get("receipt_context")
    if context is not None and (context["head"] != record["head"] or context["content_digest"] != record["files_digest"]
            or context["adapter"]["digest"] != enrollment["adapter_digest"]):
        raise ValidationError("request_journal_invalid")
    if "selection_pin" in request and (context is None
            or git(root, "rev-parse", "--verify", enrollment["base"] + "^{commit}").decode().strip() != context["base"]):
        raise ValidationError("request_source_changed")
    return {**result, "coalesced_with": request["request_id"], "new_execution": False}


def _require_checkpoint_head(request, root, captured_head):
    expected = request.get("checkpoint_head")
    if expected is not None and (captured_head != expected
            or git(root, "rev-parse", "HEAD").decode().strip() != expected):
        raise Interrupted("checkpoint_head_changed")


def observation_cache_key(enrollment, snapshot, manifest, selection, check, *, committed=False):
    inputs = {"runner": VERSION, "snapshot": snapshot["id"], "selection": selection,
              "manifest": manifest, "adapter": enrollment["adapter_digest"], "config": enrollment["adapter_config"],
              "check": check, "runner_bytes": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "python": enrollment["adapter_python"],
              "python_resolved": str(Path(enrollment["adapter_python"]).resolve()),
              "python_bytes": hashlib.sha256(Path(enrollment["adapter_python"]).read_bytes()).hexdigest()}
    if committed:
        # snapshot_id binds the original repository, head, base and inventory.
        # Also bind the actual filtered Git topology and the resource being used.
        inputs["committed"] = {"head": snapshot["commit"], "base": snapshot["base"],
                               "target": admission_target(enrollment)}
    return digest(inputs)


def commit_origin(observation):
    # Feedback can be appended after publication. It belongs only to the
    # producer's session and is outside the immutable execution result.
    return {"id": observation["id"], "request_id": observation["request_id"], "generation": observation["generation"],
            "sha256": digest({k: v for k, v in observation.items() if k != "feedback"})}


JOIN_RESULT = ("status", "exit_code", "runtime", "test_ids", "diagnostic_codes")


def verify_join_origin(state, observation, trigger):
    if "joined_from" not in observation:
        return
    origin = observation["joined_from"]
    source = validate_observation(read_private(state / "observations" / (origin["id"] + ".json")))
    fields = CHECK_INPUTS + JOIN_RESULT + ("lane",)
    if (trigger != "commit" or not source["executed"] or commit_origin(source) != origin
            or canonical([source[k] for k in fields]) != canonical([observation[k] for k in fields])):
        raise ValidationError("commit_origin_changed")


def wait_for_commit(state, owner, cancel, timeout):
    """Wait without a compute slot or retention lock. Never take over an uncertain run."""
    path = state / "observations" / (owner["id"] + ".json")
    lease = no_alias(state / "requests" / (owner["request_id"] + ".lock"))
    deadline = time.monotonic() + timeout
    descriptor = os.open(lease, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        item = os.fstat(descriptor)
        if not stat.S_ISREG(item.st_mode) or item.st_uid != os.getuid() or item.st_nlink != 1 or item.st_mode & 0o077:
            raise ValidationError("unsafe_request_lock")
        while not os.path.lexists(path):
            if cancel():
                raise Interrupted("superseded")
            try:
                fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise Deferred("admission_deferred")
                time.sleep(0.05)
            else:
                # Publication can race the lock probe. A released lock alone
                # proves neither completion nor termination of a subprocess.
                if not os.path.lexists(path):
                    raise ValidationError("commit_completion_unknown")
                break
    finally:
        os.close(descriptor)
    source = validate_observation(read_private(path))
    if not reservation_matches(owner, source):
        raise ValidationError("commit_origin_changed")
    if source["status"] == "pending":
        raise Deferred("admission_deferred")
    if not source["executed"] or source["status"] not in {"passed", "failed"}:
        raise ValidationError("joined_execution_unavailable")
    return {**{k: source[k] for k in JOIN_RESULT}, "joined_from": commit_origin(source)}


def minimal_observation(identity, check, state, *, executed=False):
    return {**{name: value for name, value in identity.items() if name not in {"lane_digest", "state", "commit_owner"}},
            "schema_version": 1, "lane": check["lane"], "status": "unavailable", "exit_code": None,
            "runtime": {}, "test_ids": [], "diagnostic_codes": ["observation_record_invalid"],
            "executed": executed, "cache_reused": False, "queue_seconds": 0.0,
            "elapsed_seconds": 0.0, "execution_seconds": 0.0, "at": now(),
            "log_path": str(state / "logs" / (identity["id"] + ".log")), "advisory": True,
            "resource_metrics": "unavailable", "dagger_cache_metrics": "unavailable"}


def generation_path(enrollment, *, committed=False):
    identity = {"repository": enrollment["repository_id"], "worktree": enrollment["worktree"]}
    if committed:
        identity["trigger"] = "commit"
    return Path(enrollment["state_dir"]) / ("current-" + digest(identity) + ".json")


def describe_commit(enrollment, state, head):
    # Describe may inspect lockfiles before it declares the selection patterns.
    # Give it bounded regular inputs from the same commit as select and execute.
    root = Path(enrollment["worktree"])
    trees, blobs = historical_inputs(root, [head], ["**"], 0, omit_unsupported=True)
    files = committed_inventory(trees[head], blobs, ["**"])
    if files.get(enrollment["adapter"], {}).get("sha256") != enrollment["adapter_digest"]:
        raise ValidationError("adapter_identity_changed")
    with tempfile.TemporaryDirectory(prefix="validation-describe-", dir=state) as folder:
        write_committed_files(Path(folder), trees[head], blobs)
        return validate_manifest(adapter_call(enrollment, "describe", {"schema_version": 1}, Path(folder), state),
                                 enrollment=enrollment)


def prepare_selection(enrollment, state, *, detached_describe=False, candidate=None):
    root = Path(enrollment["worktree"])
    description_files = None
    if candidate is not None:
        manifest = describe_commit(enrollment, state, candidate.head)
    elif detached_describe:
        # Before the manifest declares the capture scope, describe may read
        # repository inputs (for example lockfiles for a lane descriptor).
        # Supply bounded regular source files in a disposable cwd, not live Git.
        with tempfile.TemporaryDirectory(prefix="validation-describe-", dir=state) as folder:
            describe_root = Path(folder)
            description_files = inventory(root, ["**"], omit_unsupported=True)
            adapter = description_files.get(enrollment["adapter"], {})
            if adapter.get("sha256") != enrollment["adapter_digest"]:
                raise ValidationError("adapter_identity_changed")
            for name, metadata in description_files.items():
                target = describe_root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with no_alias(root / name).open("rb") as stream:
                    data = stream.read(metadata["size"] + 1)
                if hashlib.sha256(data).hexdigest() != metadata["sha256"]:
                    raise Interrupted("source_changed")
                target.write_bytes(data)
                target.chmod(0o555 if metadata["executable"] else 0o444)
            manifest = validate_manifest(adapter_call(enrollment, "describe", {"schema_version": 1}, describe_root, state), enrollment=enrollment)
    else:
        manifest = validate_manifest(adapter_call(enrollment, "describe", {"schema_version": 1}, root, state), enrollment=enrollment)
    patterns = list(dict.fromkeys([*manifest["input_patterns"], enrollment["adapter"]]))
    snapshot = capture_snapshot(root, patterns, state, enrollment["base"], candidate=candidate)
    adapter = snapshot["files"].get(enrollment["adapter"], {})
    if adapter.get("sha256") != enrollment["adapter_digest"]:
        raise ValidationError("adapter_identity_changed")
    if (description_files is not None
            and {name: item for name, item in description_files.items() if selected_name(name, patterns)} != snapshot["files"]):
        raise Interrupted("source_changed")
    return manifest, patterns, snapshot


def adapter_selection(enrollment, trigger, manifest, snapshot, state, cancel=lambda: False):
    selection = adapter_call(enrollment, "select", {
        "schema_version": 1, "snapshot": snapshot["path"], "base": snapshot["base"],
        "trigger": trigger, "changed_paths": snapshot["changed_paths"],
    }, Path(snapshot["path"]), state, cancel)
    closed(selection, {"schema_version", "checks", "reason", "complete"},
           {"schema_version", "checks", "reason", "complete", "basis"})
    checks = {check["id"] for check in manifest["checks"]}
    if (not isinstance(selection["checks"], list) or len(selection["checks"]) > len(checks)
            or any(not isinstance(item, str) or item not in checks for item in selection["checks"])
            or len(set(selection["checks"])) != len(selection["checks"])
            or type(selection["complete"]) is not bool
            or selection.get("basis", "full") not in BASES):
        raise ValidationError("invalid_selection")
    text(selection["reason"])
    return selection


def selection_pin(enrollment_digest, snapshot, manifest, selection):
    return digest({"enrollment": enrollment_digest, "snapshot": snapshot["id"],
                   "trigger": "affected", "manifest": manifest, "selection": selection})


def receipt_context(enrollment, snapshot, manifest, selection):
    return {"head": snapshot["head"], "base": snapshot["original_base"],
            "adapter": {"id": manifest["adapter_id"], "digest": enrollment["adapter_digest"]},
            "basis": selection.get("basis", "full"), "content_digest": digest(snapshot["files"]),
            "selection_digest": digest(selection)}


def preview_selection(enrollment_path, stored):
    """Select against a disposable snapshot; do not claim admission or publish records."""
    enrollment_digest = digest(stored)
    enrollment = validate_enrollment(stored)
    if not enrollment["enabled"]:
        raise ValidationError("enrollment_inactive")
    if not cycle_open(enrollment):
        raise ValidationError("enrolled_task_closed")
    current = generation_path(enrollment)
    generation_token(current)
    root = Path(enrollment["worktree"])
    with tempfile.TemporaryDirectory(prefix="validation-selection-") as folder:
        state = Path(folder).resolve()
        manifest, patterns, snapshot = prepare_selection(enrollment, state, detached_describe=True)
        selection = adapter_selection(enrollment, "affected", manifest, snapshot, state)
        if (digest(read_private(Path(enrollment_path))) != enrollment_digest or not cycle_open(enrollment)
                or inventory(root, patterns) != snapshot["files"]
                or inventory(Path(snapshot["path"]), patterns) != snapshot["files"]
                or git(root, "rev-parse", "HEAD").decode().strip() != snapshot["head"]
                or git(root, "rev-parse", "--verify", enrollment["base"] + "^{commit}").decode().strip() != snapshot["original_base"]):
            raise Interrupted("superseded")
        generation_token(current)
        return {**receipt_context(enrollment, snapshot, manifest, selection), "checks": selection["checks"],
                "snapshot_id": snapshot["id"],
                "selection_pin": selection_pin(enrollment_digest, snapshot, manifest, selection)}


def _run_request(request, commit: CommitCandidate | None = None):
    _validate_request(request)
    committed = request["trigger"] == "commit"
    request_id = identifier(request.get("request_id", uuid.uuid4().hex))
    enrollment_path = no_alias(Path(request["enrollment"]))
    enrollment_source_digest = digest(read_private(enrollment_path))
    # The exact run binding a VM-resident authorization must carry (INT-099a): the enrollment
    # as delivered and this request only. Expiry, removal or a change closes the run.
    binding = {"enrollment_digest": enrollment_source_digest, "request_id": request_id}
    enrollment = load_enrollment(enrollment_path)
    if not enrollment["enabled"]:
        return {"schema_version": 1, "request_id": request_id, "status": "disabled", "observations": [], "pending_checks": []}
    if committed and (commit is None or commit.enrollment_digest != digest(enrollment)):
        raise Interrupted("superseded")
    if not cycle_open(enrollment, binding=binding):
        raise ValidationError("enrolled_task_closed")
    state = private_dir(Path(enrollment["state_dir"]))
    records = private_dir(state / "observations")
    with locked(state / "retention.lock"):
        if len(retained_observations(state)) >= MAX_RECORDS:
            raise ValidationError("observation_retention_limit")
    started = time.monotonic()
    root = Path(enrollment["worktree"])
    current = generation_path(enrollment, committed=committed)
    expected_generation = generation_token(current)
    generation = 1 if expected_generation is None else expected_generation["generation"] + 1
    admitted = False
    budget = Budget(budget_root(), enrollment["max_running"], enrollment["max_expensive"], admission_target(enrollment),
                    interactive=request["trigger"] in {"manual", "affected", "checkpoint"})
    event(state, {"type": "requested", "request_id": request_id, "trigger": request["trigger"]})

    def commit_authorized():
        # Queuing and snapshot verification can outlast the cancellation poll.
        return (cycle_open(enrollment, binding=binding)
                and digest(read_private(enrollment_path)) == enrollment_source_digest)

    def preparation_canceled():
        return (digest(read_private(enrollment_path)) != enrollment_source_digest
                or (not committed and generation_token(current) != expected_generation))

    with budget.slot("cheap", preparation_canceled, enrollment["admission_timeout_seconds"]) as preparation_queue_seconds:
        preparation_started = time.monotonic()
        if committed and not commit_authorized():
            raise Interrupted("superseded")
        manifest, patterns, snapshot = prepare_selection(enrollment, state, detached_describe="selection_pin" in request,
                                                         candidate=commit)
        _require_checkpoint_head(request, root, snapshot["head"])
        if not committed and inventory(root, patterns) != snapshot["files"]:
            raise Interrupted("superseded")
        source_signature = None if committed else inventory(root, patterns, content=False)
    preparation_seconds = time.monotonic() - preparation_started
    cancel_state = {"checked": 0.0, "cycle_checked": time.monotonic(), "canceled": False}
    def cancel():
        if cancel_state["canceled"]:
            return True
        if time.monotonic() - cancel_state["checked"] < 0.5:
            return False
        cancel_state["checked"] = time.monotonic()
        try:
            latest = read_private(enrollment_path)
            expected_current = ({"request_id": request_id, "snapshot_id": snapshot["id"], "generation": generation}
                                if admitted else expected_generation)
            canceled = (digest(latest) != enrollment_source_digest
                        or (not committed and (
                            generation_token(current) != expected_current
                            or inventory(root, patterns, content=False) != source_signature
                            or git(root, "rev-parse", "HEAD").decode().strip() != snapshot["head"])))
            if time.monotonic() - cancel_state["cycle_checked"] >= 5:
                open_now = cycle_open(enrollment, binding=binding)
                # Measured from the END of the check: a slow status never makes the next poll immediate.
                cancel_state["cycle_checked"] = time.monotonic()
                canceled = canceled or not open_now
            cancel_state["canceled"] = canceled
            return canceled
        except (OSError, ValidationError):
            cancel_state["canceled"] = True
            return True
    _require_checkpoint_head(request, root, snapshot["head"])
    selection: dict[str, Any] = adapter_selection(enrollment, request["trigger"], manifest, snapshot, state, cancel)
    repository_selection = selection
    checks = {check["id"]: check for check in manifest["checks"]}
    if "selection_pin" in request:
        if request["selection_pin"] != selection_pin(enrollment_source_digest, snapshot, manifest, selection):
            raise ValidationError("selection_changed")
        if not set(request.get("checks", ())) <= set(selection["checks"]):
            raise ValidationError("selection_mismatch")
    if "checks" in request:
        # The caller names what to run; the adapter's execute still decides each check is admissible.
        if any(item not in checks for item in request["checks"]):
            raise ValidationError("invalid_selection")
        selection = {**selection, "checks": list(request["checks"]), "complete": False}
    if enrollment.get("reviews_enabled") is True and request["trigger"] in {"checkpoint", "manual"}:
        from . import pr_agent_review
        check = pr_agent_review.descriptor(enrollment["review_config"])
        manifest = {**manifest, "checks": [*manifest["checks"], check]}
        checks[check["id"]] = check
        selection = {**selection, "checks": [*selection["checks"], check["id"]]}
        event(state, {"type": "review_selected", "request_id": request_id,
                      "snapshot_id": snapshot["id"], "check_id": check["id"],
                      "reason": "explicit_checkpoint_or_manual_review_opt_in"})
    event(state, {"type": "selected", "request_id": request_id, "snapshot_id": snapshot["id"], "checks": selection["checks"], "complete": selection["complete"]})
    identities: dict[str, dict[str, Any]] = {}
    for check_id in selection["checks"]:
        check = checks[check_id]
        if check["class"] == "expensive" and request["trigger"] == "edit":
            continue
        identity = {"id": uuid.uuid4().hex, "request_id": request_id, "snapshot_id": snapshot["id"],
                    "generation": generation, "check_id": check_id, "manifest_digest": digest(manifest),
                    "selection_digest": digest(selection),
                    "cache_key": observation_cache_key(enrollment, snapshot, manifest, selection, check, committed=committed),
                    "lane_digest": digest(check["lane"]), "state": "reserved"}
        # Only local, non-cacheable committed work can share an in-flight
        # execution in this private store. Remote grants bind one request ID.
        if (committed and selection["complete"] and not unresolved_identity(check["lane"])
                and not check["cacheable"] and "remote_engine" not in enrollment["adapter_config"]):
            identity["commit_owner"] = True
        fallback = minimal_observation(identity, check, state)
        fallback.update(at="9999-12-31T23:59:59.999999+00:00", diagnostic_codes=["x" * 128],
                        queue_seconds=sys.float_info.max, elapsed_seconds=sys.float_info.max,
                        execution_seconds=sys.float_info.max)
        validate_observation(fallback)
        identities[check_id] = identity
    if preparation_canceled() or not cycle_open(enrollment, binding=binding):
        raise Interrupted("superseded")
    if not committed and (inventory(root, patterns) != snapshot["files"]
            or git(root, "rev-parse", "HEAD").decode().strip() != snapshot["head"]):
        raise Interrupted("selection_changed" if "selection_pin" in request else "superseded")
    if (committed or "selection_pin" in request) and not snapshot_matches(snapshot, patterns, committed=committed):
        raise Interrupted("selection_changed")
    if ("selection_pin" in request and git(root, "rev-parse", "--verify", enrollment["base"] + "^{commit}").decode().strip()
            != snapshot["original_base"]):
        raise Interrupted("selection_changed")
    generation, joins = reserve_observations(state, current, expected_generation, list(identities.values()),
                                             request_id, snapshot["id"], committed=committed)
    admitted = True

    def feedback_eligible():
        try:
            return (not cancel() and cycle_open(enrollment, binding=binding)
                    and digest(read_private(enrollment_path)) == enrollment_source_digest
                    and read_private(current)["request_id"] == request_id
                    and inventory(root, patterns) == snapshot["files"]
                    and (observe_commit(enrollment) == commit if committed
                         else git(root, "rev-parse", "HEAD").decode().strip() == snapshot["head"]))
        except (OSError, ValidationError):
            # A later edit can make live inventory unavailable. Keep the original
            # observation private even when we can no longer prove freshness.
            return False

    def verify_commit_inputs(check, expected_key):
        if observation_cache_key(enrollment, snapshot, manifest, selection, check, committed=True) != expected_key:
            raise ValidationError("commit_execution_inputs_changed")

    observations = []
    pending = [] if selection["complete"] else ["selection_incomplete"]
    for check_id in selection["checks"]:
        check = checks[check_id]
        if check["class"] == "expensive" and request["trigger"] == "edit":
            pending.append(check_id)
            continue
        identity = identities[check_id]
        observation_id = identity["id"]
        log_path = state / "logs" / (observation_id + ".log")
        private_dir(log_path.parent)
        os.close(os.open(log_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600))
        key = identity["cache_key"]
        cache = state / "cache" / (key + ".json")
        reuse = check["cacheable"] and check["backend"] == "native" and check["configuration"].get("hermetic") is True
        result = None
        queued = 0.0
        executed = False
        started_at = None
        execution_seconds = 0.0
        check_started = time.monotonic()
        start_observation(state, identity)
        try:
            if cancel():
                raise Interrupted("superseded")
            if check_id in joins:
                if not commit_authorized():
                    raise Interrupted("superseded")
                try:
                    result = wait_for_commit(state, joins[check_id], cancel, enrollment["admission_timeout_seconds"])
                finally:
                    queued = time.monotonic() - check_started
            elif reuse and cache.exists():
                result = validate_observation(read_private(cache))
                bindings = {"check_id": check_id, "snapshot_id": snapshot["id"],
                            "manifest_digest": digest(manifest), "selection_digest": digest(selection),
                            "lane": check["lane"], "cache_key": key}
                if result["status"] != "passed" or any(result[name] != expected for name, expected in bindings.items()):
                    raise ValidationError("cached_observation_identity_changed")
                result["reused_from"] = result["id"]
                result["original_elapsed_seconds"] = result["elapsed_seconds"]
                result["original_at"] = result["at"]
                result.pop("started_at", None)
            else:
                with budget.slot(check["class"], cancel, enrollment["admission_timeout_seconds"], lambda: pressure(enrollment)) as queued:
                    if committed:
                        if not snapshot_matches(snapshot, patterns, committed=True):
                            raise ValidationError("snapshot_modified_by_check")
                        if not commit_authorized():
                            raise Interrupted("superseded")
                        verify_commit_inputs(check, key)
                    executed = True
                    if request["trigger"] == "affected":
                        started_at = now()
                    execution_started = time.monotonic()
                    try:
                        if check_id == "pr-agent-review":
                            from . import pr_agent_review
                            try:
                                result = pr_agent_review.execute(enrollment, snapshot, log_path, cancel=cancel)
                            except (Interrupted, UncertainTermination):
                                raise
                            except ValueError as error:
                                code = str(error)
                                raise ValidationError(code if re.fullmatch(r"pr_agent_[a-z0-9_]{1,96}", code)
                                                      else "pr_agent_execution_unavailable") from None
                            validate_adapter_result(result, check_id)
                        else:
                            execution = {"execution_id": observation_id, "repository_id": enrollment["repository_id"],
                                         "request_id": request_id, "snapshot_id": snapshot["id"],
                                         "manifest_digest": digest(manifest), "selection_digest": digest(selection),
                                         "check_digest": digest(check), "check_id": check_id}
                            result = execute_adapter(enrollment, check,
                                {"schema_version": 1, "snapshot": snapshot["path"], "base": snapshot["base"],
                                 "trigger": request["trigger"], "check": check, "log_path": str(log_path)},
                                Path(snapshot["path"]), state, cancel, execution)
                    finally:
                        execution_seconds = time.monotonic() - execution_started
            declaration = check["configuration"].get("test_identity")
            receipt = result["runtime"].get("test_identity")
            if receipt is not None or declaration is not None and result["status"] in {"passed", "failed"}:
                validate_test_identity(receipt, result["test_ids"], declaration, result["status"])
            if not snapshot_matches(snapshot, patterns, committed=committed):
                raise ValidationError("snapshot_modified_by_check")
            if committed:
                verify_commit_inputs(check, key)
            if (cancel() or not cycle_open(enrollment, binding=binding)
                    or (committed and digest(read_private(enrollment_path)) != enrollment_source_digest)
                    or (not committed and (
                        inventory(root, patterns) != snapshot["files"]
                        or git(root, "rev-parse", "HEAD").decode().strip() != snapshot["head"]))):
                raise Interrupted("superseded")
        except Deferred as error:
            pending.append(check_id)
            result = {"status": "pending", "exit_code": None, "runtime": {}, "test_ids": [], "diagnostic_codes": [str(error)]}
        except (ValidationError, OSError) as error:
            code = str(error) if isinstance(error, ValidationError) else "execution_io_unavailable"
            result = {"status": "interrupted" if isinstance(error, Interrupted) else "unavailable", "exit_code": None, "runtime": {}, "test_ids": [], "diagnostic_codes": [code]}
        result = {**result, "schema_version": 1, "id": observation_id, "request_id": request_id,
                  "snapshot_id": snapshot["id"], "generation": generation, "check_id": check_id, "lane": check["lane"],
                  "manifest_digest": digest(manifest), "selection_digest": digest(selection), "cache_key": key,
                  "executed": executed, "cache_reused": bool(result.get("reused_from")), "queue_seconds": queued,
                  "elapsed_seconds": time.monotonic() - check_started, "execution_seconds": execution_seconds,
                  "at": now(), "log_path": str(log_path),
                  "advisory": True, "resource_metrics": "unavailable", "dagger_cache_metrics": "unavailable"}
        if started_at is not None:
            result["started_at"] = started_at
        try:
            validate_observation(result)
        except (ValidationError, ValueError, TypeError):
            result = minimal_observation(identity, check, state, executed=executed)
        publish_observation(state, result)
        if reuse and result["status"] == "passed" and not result["cache_reused"]:
            write_private(cache, result)
        notify = (result["status"] in {"failed", "unavailable"}
                  or check_id == "pr-agent-review" and result["status"] == "passed"
                  and enrollment.get("review_feedback_enabled") is True)
        if notify and feedback_eligible():
            try:
                from . import feedback
                candidate = json.loads(canonical(result))
                candidate["feedback"] = feedback.deliver(enrollment, candidate, current_snapshot_id=snapshot["id"], state_dir=state,
                    eligible=feedback_eligible)
            except (ImportError, OSError, ValueError):
                candidate = {**result, "feedback": {"status": "unavailable", "reason": "feedback_unavailable"}}
            try:
                validate_observation(candidate)
                with locked(state / "retention.lock"):
                    write_private(records / (observation_id + ".json"), candidate, directory_checked=True)
                result = candidate
            except (ValidationError, OSError, ValueError, TypeError):
                best_effort_event(state, {"type": "feedback_storage_unavailable", "request_id": request_id,
                                          "observation_id": observation_id})
        observations.append(result)
    result = {"schema_version": 1, "request_id": request_id, "snapshot_id": snapshot["id"], "generation": generation,
              "status": summarize(observations, pending), "observations": observations, "pending_checks": pending,
              "selection_complete": selection["complete"], "preparation_seconds": preparation_seconds,
              "preparation_queue_seconds": preparation_queue_seconds,
               "elapsed_seconds": time.monotonic() - started, "advisory": True,
               "new_execution": any(item["executed"] for item in observations) if committed else True}
    if request["trigger"] in {"affected", "commit"}:
        # The wire identity describes the repository obligation. The private
        # observation digest still records the actual requested subset.
        result["receipt_context"] = receipt_context(enrollment, snapshot, manifest, repository_selection)
    write_private(state / "requests" / (request_id + ".json"),
                  completed_request_record(state, request, enrollment_source_digest, patterns, snapshot, result))
    best_effort_event(state, {"type": "finished", "request_id": request_id, "snapshot_id": snapshot["id"], "status": result["status"]})
    return result


def run_request(request, *, observed_commit=None):
    """A repeated request ID is an idempotent query, never another execution."""
    _validate_request(request)
    request = {**request, "request_id": identifier(request.get("request_id", uuid.uuid4().hex))}
    enrollment = load_enrollment(Path(request["enrollment"]))
    if not enrollment["enabled"]:
        return _run_request(request)
    candidate = None
    if request["trigger"] == "commit":
        # The watcher may have observed the pair before we reached this call.
        # Direct requests pin it before the first potentially slow cycle check.
        candidate = observed_commit if observed_commit is not None else observe_commit(enrollment)
        if (not isinstance(candidate, CommitCandidate)
                or any(not isinstance(rev, str) or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", rev)
                       for rev in (candidate.head, candidate.base))
                or observed_commit is not None and candidate.watcher_id(enrollment) != request["request_id"]):
            raise ValidationError("invalid_commit_candidate")
        if candidate.enrollment_digest != digest(enrollment):
            raise Interrupted("superseded")
    if not cycle_open(enrollment, binding={"enrollment_digest": digest(read_private(Path(request["enrollment"]))),
                                           "request_id": request["request_id"]}):
        raise ValidationError("enrolled_task_closed")
    state = private_dir(Path(enrollment["state_dir"]))
    requests = private_dir(state / "requests")
    record = requests / (request["request_id"] + ".json")
    if len(list(requests.glob("*.json"))) >= MAX_RECORDS and not os.path.lexists(record):
        return unavailable_request(request, "request_retention_limit")
    lease = requests / (request["request_id"] + ".lock")
    descriptor = os.open(lease, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        details = os.fstat(descriptor)
        if details.st_uid != os.getuid() or details.st_nlink != 1 or details.st_mode & 0o077:
            raise ValidationError("unsafe_request_lock")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                prior = read_private(record, oversize_code="request_journal_recovery_required") if os.path.lexists(record) else None
                if prior is not None and (not isinstance(prior, dict) or prior.get("request_digest") != digest(request)):
                    raise ValidationError("request_identity_reused")
            except (ValidationError, OSError) as error:
                if str(error) == "request_identity_reused":
                    raise
                return unavailable_request(request, str(error) if isinstance(error, ValidationError) else "request_journal_unavailable")
            return {"schema_version": 1, "request_id": request["request_id"], "status": "pending",
                    "coalesced_with": request["request_id"], "new_execution": False, "advisory": True}
        if os.path.lexists(record):
            try:
                prior = read_private(record, oversize_code="request_journal_recovery_required")
                return replay_request_record(state, request, enrollment, prior)
            except (ValidationError, OSError, KeyError, TypeError, AttributeError) as error:
                if isinstance(error, ValidationError) and str(error) in {"request_identity_reused", "request_source_changed"}:
                    raise
                return unavailable_request(request, str(error) if isinstance(error, ValidationError) else "request_journal_invalid")
        enrollment_digest = digest(read_private(Path(request["enrollment"])))
        write_private(record, request_record_base(request, enrollment_digest, "intent"))
        try:
            return _run_request(request, candidate)
        except (ValidationError, OSError) as error:
            code = str(error) if isinstance(error, ValidationError) else "execution_io_unavailable"
            result = unavailable_request(request, code,
                status="interrupted" if isinstance(error, Interrupted) else "pending" if isinstance(error, Deferred) else "unavailable")
            try:
                release_unused_observations(state, request["request_id"])
            except (ValidationError, OSError):
                # Unknown or malformed accounting remains charged. Never reclaim
                # it merely because execution returned another storage failure.
                pass
            write_private(record, {**request_record_base(request, enrollment_digest, "terminal"), "result": result})
            best_effort_event(state, {"type": "interrupted_or_unavailable", "request_id": request["request_id"], "status": result["status"], "code": code})
            return result
    finally:
        os.close(descriptor)


def inspect_status(enrollment_path):
    enrollment = load_enrollment(enrollment_path)
    if not enrollment["enabled"]:
        return {"schema_version": 1, "status": "disabled", "enabled": False}
    state = no_alias(Path(enrollment["state_dir"]))
    latest = []
    if (state / "observations").is_dir():
        for path in sorted((state / "observations").glob("*.json"), key=lambda item: item.stat().st_mtime_ns, reverse=True)[:20]:
            item = read_private(path)
            latest.append({key: item.get(key) for key in ("id", "request_id", "snapshot_id", "check_id", "status", "executed", "cache_reused", "at")})
    index = budget_root() / "index.json"
    admission = read_private(index) if index.exists() else {"entries": [], "limits": None}
    return {"schema_version": 1, "status": "enrolled", "enabled": True,
            "task_open": cycle_open(enrollment), "latest_observations": latest,
            "admission_metadata": admission, "live_lease_ownership": "not_probed",
            "capabilities": {"native_adapter": Path(enrollment["adapter_python"]).is_file(),
                             "feedback_qualified": bool(enrollment.get("feedback_qualification", {}).get("qualified")),
                             "dagger_runtime": "adapter_owned_not_probed", "resource_enforcement": "admission_only"}}


def enroll(args):
    if not args.enable_shadow:
        return {"schema_version": 1, "status": "disabled", "enabled": False}
    root = no_alias(Path(args.worktree)).resolve()
    adapter = relative(args.adapter)
    state = no_alias(Path(args.state_dir)).resolve()
    if args.adapter_config:
        configuration_path = no_alias(Path(args.adapter_config))
        outside_git(configuration_path.parent)
        config = read_private(configuration_path)
    else:
        config = {}
    value = {"schema_version": 1, "enabled": True, "mode": "shadow", "worktree": str(root), "adapter": adapter,
             "adapter_digest": hashlib.sha256((root / adapter).read_bytes()).hexdigest(), "adapter_python": str(Path(args.python).expanduser().absolute()),
             "adapter_config": config, "repository_id": repository_id(root), "session_id": args.session_id,
             "cycle_id": args.cycle_id, "base": git(root, "rev-parse", args.base + "^{commit}").decode().strip(),
             "state_dir": str(state), "feedback_enabled": False,
             "client": args.client, "checkpoints_enabled": args.checkpoints}
    if args.feedback_qualification:
        qualification_path = no_alias(Path(args.feedback_qualification))
        outside_git(qualification_path.parent)
        receipt = validate_feedback_receipt(read_private(qualification_path))
        value["feedback_qualification_receipt"] = receipt
        version_key = "codex_version" if "codex_version" in receipt else "client_version"
        value["feedback_qualification"] = {"transport": receipt["transport"],
            version_key: receipt[version_key], "qualified": True}
        value["feedback_enabled"] = True
    value["reviews_enabled"] = bool(getattr(args, "reviews", False))
    value["review_feedback_enabled"] = bool(getattr(args, "review_feedback", False))
    if value["reviews_enabled"]:
        if not getattr(args, "review_config", None):
            raise ValidationError("review_config_required")
        from . import pr_agent_review
        try:
            value["review_config"] = pr_agent_review.load_config(Path(args.review_config))
        except ValueError:
            raise ValidationError("invalid_review_config") from None
    elif getattr(args, "review_config", None):
        raise ValidationError("review_opt_in_required")
    value = validate_enrollment(value)
    if not cycle_open(value):
        raise ValidationError("enrolled_task_closed")
    write_private(no_alias(Path(args.enrollment)), value)
    if value["checkpoints_enabled"]:
        from . import checkpoints
        checkpoints.register(Path(args.enrollment), value)
    return {"schema_version": 1, "status": "enrolled", "enabled": True, "feedback_enabled": value["feedback_enabled"]}


def worker(enrollment_path):
    """Drain at most one explicitly enrolled checkpoint; never start a service."""
    enrollment = load_enrollment(enrollment_path)
    if not enrollment["enabled"] or not enrollment.get("checkpoints_enabled"):
        return {"schema_version": 1, "status": "disabled"}
    if not cycle_open(enrollment):
        raise ValidationError("enrolled_task_closed")
    from . import checkpoints
    return checkpoints.drain_one(enrollment_path, run_request) or {"schema_version": 1, "status": "not_selected"}


def watch(enrollment_path, once=False):
    enrollment = load_enrollment(enrollment_path)
    if not enrollment["enabled"]:
        return {"schema_version": 1, "status": "disabled"}
    state = private_dir(Path(enrollment["state_dir"]))
    manifest = validate_manifest(adapter_call(enrollment, "describe", {"schema_version": 1}, Path(enrollment["worktree"]), state), enrollment=enrollment)
    patterns = [*manifest["input_patterns"], enrollment["adapter"]]
    previous = None
    first_change = last_change = None
    observed = observe_commit(enrollment)
    while True:
        current = load_enrollment(enrollment_path)
        if not current["enabled"] or not cycle_open(current):
            return {"schema_version": 1, "status": "stopped"}
        if current.get("checkpoints_enabled"):
            from . import checkpoints
            checkpoint = checkpoints.drain_one(enrollment_path, run_request)
            if checkpoint is not None:
                if once:
                    return checkpoint
                print(json.dumps(checkpoint), flush=True)
        candidate = observe_commit(current)
        if (candidate.head, candidate.base) != (observed.head, observed.base):
            observed = candidate
            previous = None
            first_change = last_change = None
            request_id = candidate.watcher_id(current)
            result = run_request({"schema_version": 1, "enrollment": str(enrollment_path),
                                  "trigger": "commit", "request_id": request_id}, observed_commit=candidate)
            if once:
                return result
            print(json.dumps(result), flush=True)
            continue
        value = digest(inventory(Path(enrollment["worktree"]), patterns, content=False))
        if value != previous:
            previous = value
            last_change = time.monotonic()
            first_change = first_change or last_change
        if first_change is not None and last_change is not None and (
                time.monotonic() - last_change >= enrollment["debounce_seconds"]
                or time.monotonic() - first_change >= enrollment["max_debounce_seconds"]):
            result = run_request({"schema_version": 1, "enrollment": str(enrollment_path), "trigger": "edit"})
            first_change = last_change = None
            if once:
                return result
            print(json.dumps(result), flush=True)
        time.sleep(0.5)


def validate_test_identity(receipt, identities, declared=None, status=None):
    from . import test_identity
    try:
        validated = test_identity.validate_receipt(receipt, identities, declared)
        if (status == "passed" and validated["kind"] == "pytest-junit-v1"
                and validated["outcomes"]["failed"] + validated["outcomes"]["error"]):
            raise ValueError("test_identity_outcome_invalid")
        return validated
    except (ValueError, TypeError, KeyError) as error:
        raise ValidationError("test_identity_receipt_invalid") from error


def validate_observation(value, *, legacy=False):
    """Accept complete controller records, never sparse backend receipts."""
    if not legacy:
        private_record_bytes(value, max_bytes=MAX_JSON)
    required = {"schema_version", "id", "request_id", "snapshot_id", "generation", "check_id", "lane",
                "manifest_digest", "selection_digest", "cache_key", "status", "exit_code", "runtime", "test_ids",
                "diagnostic_codes", "executed", "cache_reused", "queue_seconds", "elapsed_seconds",
                "execution_seconds", "at", "log_path", "advisory", "resource_metrics", "dagger_cache_metrics"}
    reuse_fields = {"reused_from", "original_elapsed_seconds", "original_at"}
    closed(value, required, required | reuse_fields | {"feedback", "started_at", "joined_from"})
    for name in ("id", "request_id", "check_id"):
        identifier(value[name])
    for name in ("snapshot_id", "manifest_digest", "selection_digest", "cache_key"):
        if not isinstance(value[name], str) or not DIGEST.fullmatch(value[name]):
            raise ValidationError("invalid_observation_identity")
    if type(value["generation"]) is not int or value["generation"] < 1:
        raise ValidationError("invalid_observation_generation")
    closed(value["lane"], LANE_FIELDS, LANE_FIELDS)
    for name in ("os", "architecture", "python"):
        text(value["lane"][name], 256)
    if any(not isinstance(value["lane"][name], dict) for name in ("tools", "dependencies")):
        raise ValidationError("invalid_observation_lane")
    if not isinstance(value["status"], str) or value["status"] not in {"passed", "failed", "unavailable", "interrupted", "pending"}:
        raise ValidationError("invalid_observation_status")
    code = value["exit_code"]
    if code is not None and (type(code) is not int or not 0 <= code <= 255):
        raise ValidationError("invalid_observation_exit_code")
    if value["status"] == "passed" and code != 0:
        raise ValidationError("invalid_observation_pass")
    if not isinstance(value["runtime"], dict):
        raise ValidationError("invalid_observation_runtime")
    for name in ("os", "architecture", "python", "platform", "adapter_python", "backend", "execution",
                 "sdk_version", "engine_version", "uv", "image_digest"):
        if name in value["runtime"]:
            text(value["runtime"][name], 4096)
    if "tools" in value["runtime"] and not isinstance(value["runtime"]["tools"], dict):
        raise ValidationError("invalid_observation_runtime")
    for name in ("test_ids", "diagnostic_codes"):
        if not isinstance(value[name], list) or len(value[name]) > 10000:
            raise ValidationError("invalid_observation_diagnostics")
        for item in value[name]:
            text(item, 1024)
    if any(not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", item) for item in value["diagnostic_codes"]):
        raise ValidationError("invalid_observation_diagnostics")
    if any(type(value[name]) is not bool for name in ("executed", "cache_reused")) or value["advisory"] is not True:
        raise ValidationError("invalid_observation_flag")
    if value["executed"] and value["cache_reused"]:
        raise ValidationError("invalid_observation_reuse")
    if "joined_from" in value:
        origin = value["joined_from"]
        fields = {"id", "request_id", "generation", "sha256"}
        closed(origin, fields, fields)
        if (legacy or value["executed"] or value["cache_reused"] or value["execution_seconds"] != 0
                or value["status"] not in {"passed", "failed"}
                or identifier(origin["id"]) == value["id"] or identifier(origin["request_id"]) == value["request_id"]
                or type(origin["generation"]) is not int or origin["generation"] < 1
                or not isinstance(origin["sha256"], str) or not DIGEST.fullmatch(origin["sha256"])):
            raise ValidationError("invalid_observation_join")
    elif value["status"] in {"passed", "failed"} and not (value["executed"] or value["cache_reused"]):
        raise ValidationError("invalid_observation_execution")
    if value["cache_reused"]:
        if not reuse_fields <= value.keys() or value["status"] != "passed":
            raise ValidationError("invalid_observation_reuse")
        identifier(value["reused_from"])
    elif reuse_fields & value.keys():
        raise ValidationError("invalid_observation_reuse")
    for name in ("queue_seconds", "elapsed_seconds", "execution_seconds", "original_elapsed_seconds"):
        if name in value and (type(value[name]) not in {int, float} or value[name] < 0
                              or type(value[name]) is float and not math.isfinite(value[name])):
            raise ValidationError("invalid_observation_timing")
    for name in ("at", "original_at", "started_at"):
        if name in value:
            try:
                if datetime.fromisoformat(text(value[name], 128)).tzinfo is None:
                    raise ValueError()
            except ValueError:
                raise ValidationError("invalid_observation_timestamp") from None
    if "started_at" in value and (not value["executed"]
            or datetime.fromisoformat(value["started_at"]) > datetime.fromisoformat(value["at"])):
        raise ValidationError("invalid_observation_timestamp")
    if not Path(text(value["log_path"])).is_absolute():
        raise ValidationError("invalid_observation_log")
    for name in ("resource_metrics", "dagger_cache_metrics"):
        if value[name] != "unavailable" and not isinstance(value[name], dict):
            raise ValidationError("invalid_observation_metrics")
    if "feedback" in value and not isinstance(value["feedback"], dict):
        raise ValidationError("invalid_observation_feedback")
    if "test_identity" in value["runtime"]:
        validate_test_identity(value["runtime"]["test_identity"], value["test_ids"], status=value["status"])
    return value


RUNTIME_MEASUREMENTS = {"cache", "cache_metrics", "cache_counters", "metrics", "resource_metrics",
                        "dagger_cache_metrics", "artifacts", "termination_signal", "test_identity", "advisory_review", "remote_execution"}


def unresolved_identity(value):
    pending = [value]
    while pending:
        item = pending.pop()
        if item is None:
            return True
        if isinstance(item, str) and (not item or re.search(
                r"(?:^|[ _-])(unknown|unresolved|unavailable|unconfigured|not_probed)(?:$|[ _-])", item, re.I)):
            return True
        if isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return False


def comparison_runtime(observation):
    """Project measured runtime identity without treating cache hits as inputs."""
    identity = {key: value for key, value in observation["runtime"].items() if key not in RUNTIME_MEASUREMENTS}
    architectures = {"arm64": "arm64", "aarch64": "arm64", "amd64": "amd64", "x86_64": "amd64"}
    if isinstance(identity.get("platform"), str) and identity["platform"] in {"linux/arm64", "linux/amd64"}:
        os_name, architecture = identity["platform"].split("/")
    else:
        os_name = identity.get("os", "")
        architecture = identity.get("architecture", "")
    architecture = architectures.get(architecture) if isinstance(architecture, str) else None
    python = identity.get("python")
    complete = (os_name in {"linux", "darwin"} and architecture is not None
                and isinstance(python, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", python) is not None)
    lane = observation["lane"]
    agrees_with_lane = (os_name == lane["os"] and architecture == architectures.get(lane["architecture"])
                        and isinstance(python, str) and (python == lane["python"] or python.startswith(lane["python"] + ".")))
    qualified = complete and agrees_with_lane and not unresolved_identity(identity) and not unresolved_identity(lane)
    return identity, bool(qualified)


def metric_availability(value):
    if not isinstance(value, dict) or not value or value.get("available") is False:
        return "unavailable"
    if isinstance(value.get("availability"), str) and value["availability"] in {"unavailable", "unknown", "unsupported"}:
        return "unavailable"
    return "available"


def compare(value):
    closed(value, {"schema_version", "observations"}, {"schema_version", "observations"})
    if not isinstance(value["observations"], list) or len(value["observations"]) != 2:
        raise ValidationError("comparison_requires_pair")
    observations = [validate_observation(read_private(Path(text(path)))) for path in value["observations"]]
    left, right = observations
    runtimes = [comparison_runtime(item) for item in observations]
    duplicate_sample = (left["id"] == right["id"] or left["request_id"] == right["request_id"]
                        or any("joined_from" in item for item in observations))
    identities_qualified = ["test_identity" in item["runtime"] for item in observations]
    qualified = all(item[1] for item in runtimes) and all(identities_qualified) and not duplicate_sample
    qualification_reasons = [([] if item[1] else ["runtime_identity_unresolved"])
                             + (["duplicate_sample"] if duplicate_sample else [])
                             + ([] if identities_qualified[index] else ["test_identity_unqualified"])
                             for index, item in enumerate(runtimes)]
    fields = ("snapshot_id", "check_id", "lane", "manifest_digest", "selection_digest", "cache_key", "test_ids")
    differences = [field for field in fields if left[field] != right[field]]
    if runtimes[0][0] != runtimes[1][0]:
        differences.append("runtime")
    matched = qualified and not differences
    return {"schema_version": 1, "status": "unqualified" if not qualified else "matched" if matched else "unmatched",
            "qualified": qualified, "matched": matched, "differences": differences,
            "qualification_reasons": qualification_reasons,
            "statuses": [item["status"] for item in observations],
            "test_outcomes": [item["runtime"].get("test_identity", {}).get("outcomes") for item in observations],
            "elapsed_seconds": [item["elapsed_seconds"] for item in observations],
            "execution_seconds": [item["execution_seconds"] for item in observations],
            "queue_seconds": [item["queue_seconds"] for item in observations],
            "executed": [item["executed"] for item in observations],
            "cache_reused": [item["cache_reused"] for item in observations],
            "metric_availability": [{name: metric_availability(item[name])
                                     for name in ("resource_metrics", "dagger_cache_metrics")} for item in observations],
            "runtime_cache_reports": [item["runtime"].get("cache", "unavailable") for item in observations],
            "advisory": True}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    # the lima-backed `engine` subcommand retired with the macOS workstation (2026-11-18)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="continuous-validation " + VERSION)
    commands = parser.add_subparsers(dest="operation", required=True)
    add = commands.add_parser("enroll")
    for name in ("worktree", "adapter", "session-id", "cycle-id", "base", "enrollment"):
        add.add_argument("--" + name, required=True)
    add.add_argument("--enable-shadow", action="store_true")
    add.add_argument("--json", action="store_true")
    add.add_argument("--state-dir", default=str(default_state_root() / "artifacts"))
    add.add_argument("--python", default=sys.executable)
    add.add_argument("--adapter-config")
    add.add_argument("--feedback-qualification")
    add.add_argument("--client", choices=("codex", "opencode"), default="codex")
    add.add_argument("--checkpoints", action="store_true")
    add.add_argument("--reviews", action="store_true")
    add.add_argument("--review-config")
    add.add_argument("--review-feedback", action="store_true")
    for name in ("run", "checkpoint"):
        command = commands.add_parser(name)
        command.add_argument("--request", required=True)
        command.add_argument("--json", action="store_true")
    command = commands.add_parser("watch")
    command.add_argument("--enrollment", required=True)
    command.add_argument("--once", action="store_true")
    command.add_argument("--json", action="store_true")
    command = commands.add_parser("worker")
    command.add_argument("--enrollment", required=True)
    command.add_argument("--once", action="store_true", required=True)
    command.add_argument("--json", action="store_true")
    for name in ("status", "stop"):
        command = commands.add_parser(name)
        command.add_argument("--enrollment")
        command.add_argument("--json", action="store_true")
    command = commands.add_parser("compare")
    command.add_argument("--experiment", required=True)
    command.add_argument("--json", action="store_true")
    command = commands.add_parser("admission-annotate")
    for name in ("token", "target", "approval", "expected-index-sha256"):
        command.add_argument("--" + name, required=True)
    command = commands.add_parser("admission-restore")
    for name in ("receipt", "approval", "expected-index-sha256"):
        command.add_argument("--" + name, required=True)
    command = commands.add_parser("generation-install")
    command.add_argument("--source", required=True)
    command.add_argument("--python", required=True)
    command.add_argument("--requirements-file")
    command.add_argument("--uv")
    command.add_argument("--extra-requirement", action="append", default=[])
    command = commands.add_parser("generation-verify")
    command.add_argument("--id", required=True)
    command = commands.add_parser("generation-retire")
    command.add_argument("--id", required=True)
    command.add_argument("--confirm", required=True)
    for name in ("generation-install", "generation-verify", "generation-retire"):
        commands.choices[name].add_argument("--scratch")
    command = commands.add_parser("resolve-target")
    command.add_argument("--config")
    command.add_argument("--repository")
    command.add_argument("--decision", default="selected")
    command.add_argument("--host-arch")
    command.add_argument("--vm-runner-available", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.operation == "enroll":
            result = enroll(args)
        elif args.operation in {"run", "checkpoint"}:
            request = read_private(Path(args.request))
            if args.operation == "checkpoint":
                request["trigger"] = "checkpoint"
            result = run_request(request)
        elif args.operation == "watch":
            result = watch(Path(args.enrollment), args.once)
        elif args.operation == "worker":
            result = worker(Path(args.enrollment))
        elif args.operation == "compare":
            result = compare(read_private(Path(args.experiment)))
        elif args.operation == "admission-annotate":
            result = admission_annotate(args.token, args.target, args.approval,
                                        expected_sha256=args.expected_index_sha256)
        elif args.operation == "admission-restore":
            result = admission_restore(args.receipt, args.approval, expected_sha256=args.expected_index_sha256)
        elif args.operation.startswith("generation-"):
            from . import generation
            with generation.scratch(args.scratch) if args.scratch is not None else nullcontext():
                if args.operation == "generation-install":
                    result = generation.install(
                        Path(args.source), python=Path(args.python), extra_requirements=args.extra_requirement,
                        requirements_file=Path(args.requirements_file) if args.requirements_file else None,
                        uv=args.uv)
                elif args.operation == "generation-verify":
                    result = generation.verify(args.id)
                else:
                    result = generation.retire(args.id, confirm_id=args.confirm)
        elif args.operation == "resolve-target":
            from . import target_routing
            cfg = target_routing.load_routing_config(Path(args.config)) if args.config else None
            result = target_routing.resolve_target(
                cfg,
                repository=args.repository,
                decision=args.decision,
                host_arch=args.host_arch,
                vm_runner_available=args.vm_runner_available,
            )
        elif not args.enrollment:
            result = {"schema_version": 1, "status": "disabled", "enabled": False}
        elif args.operation == "status":
            result = inspect_status(Path(args.enrollment))
        else:
            value = read_private(Path(args.enrollment))
            closed(value, {"schema_version", "enabled"}, ENROLLMENT_FIELDS)
            if type(value["enabled"]) is not bool:
                raise ValidationError("invalid_feature_flag")
            value["enabled"] = False
            write_private(Path(args.enrollment), value)
            result = {"schema_version": 1, "status": "disabled", "enabled": False, "cancellation_requested": True}
        print(json.dumps(result, sort_keys=True))
        return 0 if result.get("status") in {"disabled", "stopped", "enrolled", "passed", "not_selected", "annotated", "unchanged", "restored", "installed", "verified", "retired", "resolved"} or args.operation == "compare" else 1 if result.get("status") == "failed" else 2
    except (ValidationError, OSError, ValueError) as error:
        code = str(error) if isinstance(error, ValidationError) else "input_unavailable"
        print(json.dumps({"schema_version": 1, "status": "unavailable", "error_code": code, "advisory": True}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
