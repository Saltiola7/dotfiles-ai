"""Retain explicitly reviewed Discovery authority and its later Begin proof."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import pwd
import re

from . import core, lifecycle

_APPROVAL = "discovery_scope_approval"
_REGISTRATION = "discovery_scope_registration"
_SCOPE_FIELDS = {
    "initiative_id", "slice_id", "source_repository", "repository", "manifest_path", "context",
    "base_branch", "comparison_ref", "risk", "delivery_intent", "delivery_digest", "plan_digest",
    "authority_digest", "artifacts",
}
_REVIEW_FIELDS = {"schema_version", "scope_digest", "scopes"}
_ORIGINAL_FIELDS = {"schema_version", "review", "method", "confirmed_at", "uid"}
_PROOF_FIELDS = {"schema_version", "cycle_id", "launch_digest", "approval_digest", "approval", "scope"}
_MAX_SCOPES = 64
_MAX_ARTIFACTS = 256


def _require(condition: object, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def _fields(value: object, expected: set[str], reason: str) -> dict:
    result = lifecycle.object_value(value)
    _require(result.keys() == expected, reason)
    return result


def _version(value: dict, reason: str) -> None:
    _require(type(value["schema_version"]) is int and value["schema_version"] == 1, reason)


def _encoded(value: object) -> bytes:
    try:
        raw = lifecycle.canonical(value)
    except (TypeError, RecursionError):
        raise ValueError("discovery_approval_content_invalid") from None
    _require(len(raw) <= lifecycle.MAX_PRIVATE_BYTES, "discovery_approval_bound_exceeded")
    return raw


def _repository_key(value: object) -> tuple[str, str, str]:
    if isinstance(value, str):
        core._repository(value)
        return "github", "https://github.com", value.lower()
    repository = lifecycle.initiative_repository(value)
    provider = lifecycle.text(repository["provider"])
    origin = lifecycle.text(repository["origin"], 270)
    slug = lifecycle.text(repository["repository"])
    return provider, origin, slug.lower() if provider == "github" else slug


def _artifacts(value: object) -> dict[str, tuple[str, str]]:
    _require(isinstance(value, list) and len(value) <= _MAX_ARTIFACTS,
             "discovery_approval_artifacts_invalid")
    assert isinstance(value, list)
    indexed = {}
    for raw in value:
        entry = _fields(raw, {"path", "mode", "blob"}, "discovery_approval_artifact_invalid")
        path = lifecycle.text(entry["path"], 1024)
        _require(path.startswith("docs/") and "\\" not in path
                 and all(part and part not in {".", ".."} for part in path.split("/"))
                 and entry["mode"] == "100644" and path not in indexed,
                 "discovery_approval_artifact_invalid")
        core._oid(entry["blob"])
        indexed[path] = entry["mode"], entry["blob"]
    return indexed


def _scope(value: object) -> dict:
    scope = _fields(value, _SCOPE_FIELDS, "discovery_approval_scope_invalid")
    for key in ("initiative_id", "slice_id"):
        lifecycle.initiative_slice_id(scope[key])
    _repository_key(scope["source_repository"])
    _repository_key(scope["repository"])
    _require(re.fullmatch(r"docs/initiatives/[a-z0-9][a-z0-9-]{0,127}/MANIFEST\.json",
                          lifecycle.text(scope["manifest_path"])) is not None
             and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", lifecycle.text(scope["context"])) is not None
             and scope["risk"] in ("routine", "elevated", "critical")
             and scope["delivery_intent"] in ("local", "draft_pr"), "discovery_approval_scope_invalid")
    core._branch(scope["base_branch"])
    comparison = lifecycle.text(scope["comparison_ref"], 267)
    _require(comparison.startswith("refs/heads/"), "discovery_approval_comparison_invalid")
    core._branch(comparison.removeprefix("refs/heads/"))
    for key in ("delivery_digest", "plan_digest", "authority_digest"):
        lifecycle.hex_value(scope[key])
    artifacts = _artifacts(scope["artifacts"])
    _require(list(artifacts) == sorted(artifacts), "discovery_approval_artifacts_unsorted")
    return scope


def _scope_key(scope: dict) -> tuple[tuple[str, str, str], str, str, str]:
    return _repository_key(scope["repository"]), scope["initiative_id"], scope["slice_id"], scope["delivery_intent"]


def _preview(value: object) -> dict:
    envelope = _fields(value, {"schema_version", "launch_digest", "plan", "discovery_scope"},
                       "discovery_approval_preview_invalid")
    _version(envelope, "discovery_approval_preview_invalid")
    plan = lifecycle.object_value(envelope["plan"])
    receipt = lifecycle.object_value(plan.get("receipt"))
    scope = _scope(envelope["discovery_scope"])
    _require(sha256(_encoded(plan)[:-1]).hexdigest() == lifecycle.hex_value(envelope["launch_digest"])
             and plan.get("discovery_scope_digest") == lifecycle.digest(scope),
             "discovery_approval_preview_digest_changed")
    _require(plan.get("delivery_intent") in ("local", "draft_pr")
             and plan.get("integration_mode", "inherit") in ("inherit", "off", "draft_pr")
             and not {"follow_up", "initiative_grant_digest", "discovery_approval_digest"} & plan.keys()
             and all(plan.get(key) == scope[key] for key in
                     ("context", "base_branch", "risk", "delivery_intent", "delivery_digest", "plan_digest"))
             and all(receipt.get(key) == scope[key] for key in ("initiative_id", "slice_id", "manifest_path"))
             and _repository_key(receipt.get("coordinator_repository")) == _repository_key(scope["source_repository"])
             and _repository_key(receipt.get("repository")) == _repository_key(scope["repository"])
             and _repository_key(plan.get("repository")) == _repository_key(scope["repository"]),
             "discovery_approval_preview_scope_changed")
    _require(_artifacts(plan.get("artifacts")) == _artifacts(scope["artifacts"]),
             "discovery_approval_preview_import_changed")
    return scope


def _review(value: object) -> dict:
    reviewed = _fields(value, _REVIEW_FIELDS, "discovery_approval_review_invalid")
    _version(reviewed, "discovery_approval_review_invalid")
    scopes = reviewed["scopes"]
    _require(isinstance(scopes, list) and 1 <= len(scopes) <= _MAX_SCOPES, "discovery_approval_scope_count_invalid")
    validated = [_scope(scope) for scope in scopes]
    _require(len({_scope_key(scope) for scope in validated}) == len(validated),
             "discovery_approval_duplicate_slice")
    entries = [_encoded(scope) for scope in validated]
    _require(entries == sorted(entries) and lifecycle.hex_value(reviewed["scope_digest"]) == lifecycle.digest(validated),
             "discovery_approval_review_digest_changed")
    # A later proof retains the whole approval and the exact matching scope.
    _require(len(_encoded(reviewed)) + max(map(len, entries)) + 1024 <= lifecycle.MAX_PRIVATE_BYTES,
             "discovery_approval_bound_exceeded")
    return reviewed


def review(previews: list[dict]) -> dict:
    """Project one bounded, order-independent review from exact Begin previews."""
    _require(isinstance(previews, list) and 1 <= len(previews) <= _MAX_SCOPES,
             "discovery_approval_scope_count_invalid")
    scopes = sorted((_preview(preview) for preview in previews), key=_encoded)
    return _review({"schema_version": 1, "scope_digest": lifecycle.digest(scopes), "scopes": scopes})


def _original(value: object) -> dict:
    original = _fields(value, _ORIGINAL_FIELDS, "discovery_approval_original_invalid")
    _version(original, "discovery_approval_original_invalid")
    _require(original["method"] == "interactive_cli" and type(original["uid"]) is int
             and 0 <= original["uid"] < 2**32 - 1, "discovery_approval_issuer_invalid")
    lifecycle.timestamp(original["confirmed_at"])
    _review(original["review"])
    return original


def _require_scope(original: dict, scope: dict) -> None:
    selected = next((approved for approved in original["review"]["scopes"]
                     if _scope_key(approved) == _scope_key(scope)), None)
    _require(selected is not None, "discovery_approval_scope_unreviewed")
    assert selected is not None
    require_contraction(selected, scope)


def require_contraction(selected: dict, scope: dict) -> None:
    """Only exact previously reviewed imports may remain in a fresh launch."""
    _require(all(selected[key] == scope[key] for key in _SCOPE_FIELDS - {"artifacts"})
             and _artifacts(scope["artifacts"]).items() <= _artifacts(selected["artifacts"]).items(),
             "discovery_approval_scope_changed")


class _UserCustody(lifecycle.Custody):
    def __init__(self) -> None:
        super().__init__(Path(pwd.getpwuid(os.getuid()).pw_dir))
        self.directory = self.common / ".local/state/dbsctr/discovery-approvals"

    def _directory(self, directory: Path, create: bool) -> None:
        super()._directory(directory, create)
        _require((self.directory.lstat().st_mode & 0o077) == 0,
                 "discovery_approval_custody_not_private")


def _envelope(kind: str, value: dict) -> dict:
    return {"schema_version": 1, "kind": kind, "value": value}


def _write(store: lifecycle.Custody, kind: str, value: dict) -> str:
    raw = _encoded(_envelope(kind, value))
    identity = sha256(raw).hexdigest()
    store._write(store.object_path(identity), raw)
    return identity


def _read(store: lifecycle.Custody, kind: str, identity: str) -> dict:
    raw = store._read(store.object_path(identity))
    _require(sha256(raw).hexdigest() == identity, "discovery_approval_record_digest_changed")
    envelope = _fields(json.loads(raw, object_pairs_hook=lifecycle.no_duplicates),
                       {"schema_version", "kind", "value"}, "discovery_approval_record_invalid")
    _version(envelope, "discovery_approval_record_invalid")
    _require(envelope["kind"] == kind and _encoded(envelope) == raw, "discovery_approval_record_invalid")
    return lifecycle.object_value(envelope["value"])


def issue(reviewed: dict, confirmed_at: str) -> str:
    """Retain the review after the CLI's exact interactive confirmation."""
    approval = _original({"schema_version": 1, "review": reviewed, "method": "interactive_cli",
                          "confirmed_at": confirmed_at, "uid": os.getuid()})
    return _write(_UserCustody(), _APPROVAL, approval)


def authorize(approval_digest: str, scope: dict) -> dict:
    """Resolve an issued approval and validate the current scope against it."""
    current = _scope(scope)
    approval = _original(_read(_UserCustody(), _APPROVAL, lifecycle.hex_value(approval_digest)))
    _require(approval["uid"] == os.getuid(), "discovery_approval_issuer_changed")
    _require_scope(approval, current)
    return approval


def _cycle_id(value: str) -> str:
    cycle_id = lifecycle.text(value, 128)
    _require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", cycle_id) is not None,
             "discovery_approval_cycle_invalid")
    return cycle_id


def registration(common: Path, cycle_id: str, launch_digest: str, approval_digest: str,
                 original: dict, scope: dict) -> str:
    """Retain the original approval and exact current scope with this Begin."""
    current = _scope(scope)
    approved = authorize(approval_digest, current)
    _require(approved == original, "discovery_approval_original_changed")
    proof = {"schema_version": 1, "cycle_id": _cycle_id(cycle_id),
             "launch_digest": lifecycle.hex_value(launch_digest),
             "approval_digest": lifecycle.hex_value(approval_digest), "approval": approved, "scope": current}
    return _write(lifecycle.Custody(common), _REGISTRATION, proof)


def verify_registration(common: Path, cycle_id: str, launch_digest: str, authorization_digest: str) -> dict:
    """Validate retained provenance independently of the user's current policy."""
    stored = _read(lifecycle.Custody(common), _REGISTRATION, lifecycle.hex_value(authorization_digest))
    proof = _fields(stored, _PROOF_FIELDS, "discovery_approval_registration_invalid")
    _version(proof, "discovery_approval_registration_invalid")
    _require(proof["cycle_id"] == _cycle_id(cycle_id) and proof["launch_digest"] == lifecycle.hex_value(launch_digest),
             "discovery_approval_registration_changed")
    approval = _original(proof["approval"])
    _require(lifecycle.hex_value(proof["approval_digest"]) == lifecycle.digest(_envelope(_APPROVAL, approval)),
             "discovery_approval_original_changed")
    scope = _scope(proof["scope"])
    _require_scope(approval, scope)
    return scope
