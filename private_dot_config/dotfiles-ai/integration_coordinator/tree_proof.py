"""Independent host policy and the read-only publication verifier protocol."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

from . import lifecycle


ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
SHA256 = re.compile(r"[a-f0-9]{64}")
DIGESTS = {"check_plan_digest", "environment_digest", "toolchain_digest"}
EXPECTATIONS = DIGESTS | {"repository", "verifier_version", "producer"}
PROFILE = EXPECTATIONS | {"profile", "profile_blob", "authority_id", "verifier", "verifier_sha256", "checks"}
REPLY = EXPECTATIONS | {"schema_version", "request_digest", "tested_tree_sha", "run_id", "attempt",
                        "object_generation", "object_digest", "valid_from", "valid_until", "tree_reuse",
                        "overall_ok", "checks"}


def _require(condition: object) -> None:
    if not condition:
        raise ValueError("invalid tree proof")


def _json(raw: bytes) -> dict:
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=lifecycle.no_duplicates)
    _require(isinstance(value, dict) and type(value.get("schema_version")) is int
             and value["schema_version"] == 1)
    return value


def _matches(pattern: re.Pattern, value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


@contextmanager
def _installed(path: Path, uid: int, checkout: Path, *, executable: bool):
    """Open one non-aliased administrator-owned inode. Never search PATH or the checkout."""
    _require(path.is_absolute() and path.resolve(strict=True) == path and not path.is_relative_to(checkout))
    for parent in path.parents:
        info = parent.lstat()
        _require(stat.S_ISDIR(info.st_mode) and info.st_uid in (0, uid)
                 and (not info.st_mode & 0o022 or info.st_uid == 0 and info.st_mode & stat.S_ISVTX))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        before = os.fstat(stream.fileno())
        limit = 64 * 1024 * 1024 if executable else 256 * 1024
        _require(stat.S_ISREG(before.st_mode) and before.st_uid == uid and before.st_nlink == 1
                 and not before.st_mode & 0o6022 and 0 < before.st_size <= limit
                 and (not executable or before.st_mode & 0o111))
        yield stream
        after = path.lstat()
        _require(os.path.samestat(before, after) and before.st_ctime_ns == after.st_ctime_ns)


def select(path: Path, uid: int, checkout: Path, repository: str, profile: str,
           blob: str, declaration: dict | None) -> dict | None:
    with _installed(path, uid, checkout, executable=False) as stream:
        raw = stream.read(256 * 1024 + 1)
        _require(len(raw) <= 256 * 1024)
        policy = _json(raw)
    _require(set(policy) == {"schema_version", "profiles"} and isinstance(policy["profiles"], list))
    seen, selected = set(), None
    for item in policy["profiles"]:
        _require(isinstance(item, dict) and set(item) == PROFILE
                 and all(isinstance(item[k], str) for k in PROFILE - {"checks"})
                 and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", item["repository"])
                 and re.fullmatch(r"docs/specs/[A-Za-z0-9_-]+/(?:PROFILE|README)\.md", item["profile"])
                 and re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", item["profile_blob"])
                 and all(_matches(ID, item[k]) for k in ("authority_id", "producer", "verifier_version"))
                 and all(_matches(SHA256, item[k]) for k in DIGESTS | {"verifier_sha256"}))
        checks = item["checks"]
        _require(isinstance(checks, list) and 3 <= len(checks) <= 256
                 and all(_matches(ID, key) for key in checks) and len(set(checks)) == len(checks)
                 and {"tests", "coverage", "typing"} <= set(checks))
        identity = item["repository"].lower(), item["profile"]
        _require(identity not in seen)
        seen.add(identity)
        if identity == (repository.lower(), profile):
            _require(item["profile_blob"] == blob and declaration == {
                "schema_version": 1, "authority_id": item["authority_id"],
                "check_plan_digest": item["check_plan_digest"]})
            selected = item
    _require(selected is not None or declaration is None)
    if selected:
        with _installed(Path(selected["verifier"]), uid, checkout, executable=True) as stream:
            _require(hashlib.file_digest(stream, "sha256").hexdigest() == selected["verifier_sha256"])
    return selected


def _time(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", value):
        raise ValueError("invalid tree proof time")
    return datetime.fromisoformat(value)


def validate(result: dict, request: dict, policy: dict, observed: str) -> None:
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    _require(set(result) == REPLY and type(result["schema_version"]) is int and result["schema_version"] == 1
             and result["request_digest"] == hashlib.sha256(encoded).hexdigest()
             and all(result[k] == policy[k] for k in EXPECTATIONS)
             and result["tested_tree_sha"] == request["tree_sha"] and result["overall_ok"] is True
             and type(result["tree_reuse"]) is bool and type(result["attempt"]) is int
             and 1 <= result["attempt"] < 2**53 and _matches(SHA256, result["object_digest"])
             and all(_matches(ID, result[k]) for k in ("run_id", "object_generation"))
             and result["checks"] == dict.fromkeys(policy["checks"], "passed"))
    if not _time(result["valid_from"]) <= _time(observed) < _time(result["valid_until"]):
        raise TimeoutError("expired tree proof")


def verify(policy: dict, uid: int, checkout: Path, request: dict, read_output) -> dict:
    """Only the installed consumer has access to its native provenance service."""
    payload = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    _require(len(payload) <= 4096)
    with ExitStack() as stack:
        if "signed_enrollment" in policy:
            from .tree_proof_enrollment import sealed_verifier

            fd = stack.enter_context(sealed_verifier(policy, checkout))
            executable = f"/proc/self/fd/{fd}"
        else:
            stream = stack.enter_context(_installed(Path(policy["verifier"]), uid, checkout, executable=True))
            _require(hashlib.file_digest(stream, "sha256").hexdigest() == policy["verifier_sha256"])
            stream.seek(0)
            fd = stream.fileno()
            executable = f"/dev/fd/{fd}"
        with subprocess.Popen([executable, "verify"], pass_fds=(fd,), cwd="/",
                              env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, start_new_session=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            assert child.stdin is not None
            try:
                with child.stdin:
                    child.stdin.write(payload)
            except BrokenPipeError:
                pass
            output, errors = read_output(child, limit=64 * 1024, timeout=10)
            if child.returncode or errors:
                raise OSError("tree proof verifier unavailable")
    return _json(output)
