"""Issue #453 three-record CI decision and validation-reuse verifier.

Pure standard-library, closed-schema, canonically SHA-256 digested records:
- ``ImmutableExecution`` (``cv-immutable-execution-v1``)
- ``EquivalenceProof`` (``cv-equivalence-proof-v1``)
- ``FreshDecision`` (``cv-fresh-decision-v1``)

Verification is strictly fail-closed and never mutates caller inputs.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, ClassVar

SCHEMA_VERSION = 1
MAX_RECORD_BYTES = 1024 * 1024

IMMUTABLE_EXECUTION_KIND = "cv-immutable-execution-v1"
EQUIVALENCE_PROOF_KIND = "cv-equivalence-proof-v1"
FRESH_DECISION_KIND = "cv-fresh-decision-v1"

EXECUTOR_TRUST_LEVELS: frozenset[str] = frozenset(
    {"local-owner-podman", "hosted-github-actions"}
)
PLATFORMS: frozenset[str] = frozenset({"linux/arm64", "linux/amd64"})
EXECUTION_STATUSES: frozenset[str] = frozenset({"passed", "failed", "cancelled"})
AUTHORITY_KINDS: frozenset[str] = frozenset({"claim", "ticket"})

REFUSAL_REASONS: frozenset[str] = frozenset(
    {
        # Parsing, serialization, and schema validation
        "invalid_json",
        "duplicate_json_key",
        "non_json_value",
        "record_limit",
        "invalid_schema",
        "unsupported_schema",
        "invalid_kind",
        "invalid_repository",
        "invalid_oid",
        "invalid_digest",
        "invalid_identifier",
        "invalid_executor_trust",
        "invalid_platform",
        "invalid_attempt",
        "invalid_status",
        "invalid_ref",
        "invalid_parents",
        "invalid_authority_binding",
        "invalid_required_checks",
        "invalid_obligations",
        # Equivalence proof & execution verification
        "untrusted_producer",
        "execution_not_passed",
        "digest_mismatch",
        "check_mismatch",
        "input_closure_mismatch",
        "relevant_base_mismatch",
        "selection_rules_mismatch",
        "definition_mismatch",
        "plan_mismatch",
        "toolchain_pins_mismatch",
        "platform_mismatch",
        "candidate_mismatch",
        "executor_trust_mismatch",
        # Fresh decision verification
        "repository_mismatch",
        "target_ref_mismatch",
        "predecessor_mismatch",
        "head_mismatch",
        "tested_commit_mismatch",
        "tested_tree_mismatch",
        "parent_mismatch",
        "authority_binding_mismatch",
        "policy_mismatch",
        "base_full_unqualified",
        "obligation_missing",
        "obligation_extra",
        "execution_missing",
        "proof_missing",
        "stale_attempt",
    }
)

_OID_RE = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")
_REPO_RE = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}/[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z"
)
_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,127}\Z")
_REF_RE = re.compile(r"refs/[A-Za-z0-9][A-Za-z0-9._/-]{0,250}\Z")

_IMMUTABLE_EXECUTION_FIELDS: frozenset[str] = frozenset(
    {
        "schema_version",
        "kind",
        "repository",
        "source_commit",
        "base_commit",
        "tested_tree",
        "check_id",
        "input_closure_digest",
        "selection_rules_digest",
        "definition_digest",
        "plan_digest",
        "toolchain_pins_digest",
        "executor_trust",
        "platform",
        "producer",
        "run_id",
        "job_id",
        "attempt",
        "status",
        "evidence_digest",
    }
)

_EQUIVALENCE_PROOF_FIELDS: frozenset[str] = frozenset(
    {
        "schema_version",
        "kind",
        "execution_digest",
        "check_id",
        "candidate_tree",
        "candidate_base",
        "input_closure_digest",
        "relevant_base_digest",
        "selection_rules_digest",
        "definition_digest",
        "plan_digest",
        "toolchain_pins_digest",
        "platform",
        "comparison_policy",
    }
)

_FRESH_DECISION_FIELDS: frozenset[str] = frozenset(
    {
        "schema_version",
        "kind",
        "repository",
        "target_ref",
        "predecessor_commit",
        "head_commit",
        "tested_commit",
        "tested_tree",
        "ordered_parents",
        "authority_binding",
        "policy_digest",
        "plan_digest",
        "base_full_execution_digest",
        "required_checks",
        "obligations",
    }
)

_AUTHORITY_BINDING_FIELDS: frozenset[str] = frozenset({"kind", "id", "generation"})
_OBLIGATION_FIELDS: frozenset[str] = frozenset(
    {"execution_digest", "equivalence_proof_digest"}
)

_EQUIVALENCE_CONTEXT_REQUIRED: frozenset[str] = frozenset(
    {
        "check_id",
        "candidate_tree",
        "candidate_base",
        "input_closure_digest",
        "relevant_base_digest",
        "selection_rules_digest",
        "definition_digest",
        "plan_digest",
        "toolchain_pins_digest",
        "platform",
    }
)
_EQUIVALENCE_CONTEXT_ALLOWED: frozenset[str] = _EQUIVALENCE_CONTEXT_REQUIRED | frozenset(
    {
        "repository",
        "comparison_policy",
        "executor_trust",
        "trusted_executor_trusts",
    }
)

_CANDIDATE_REQUIRED: frozenset[str] = frozenset(
    {
        "repository",
        "target_ref",
        "predecessor_commit",
        "head_commit",
        "tested_commit",
        "tested_tree",
        "ordered_parents",
        "authority_binding",
        "policy_digest",
        "plan_digest",
    }
)
_CANDIDATE_ALLOWED: frozenset[str] = _CANDIDATE_REQUIRED | frozenset(
    {
        "required_checks",
        "check_contexts",
        "base_full_check_id",
        "min_attempts",
        "trusted_executor_trusts",
    }
)


class DecisionRefused(ValueError):
    """Machine-readable, non-secret fail-closed refusal."""

    reason: str

    def __init__(self, reason: str) -> None:
        if reason not in REFUSAL_REASONS:
            raise ValueError(f"uncatalogued refusal reason: {reason!r}")
        self.reason = reason
        super().__init__(reason)


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DecisionRefused("duplicate_json_key")
        result[key] = value
    return result


def _reject_non_finite(_token: str) -> Any:
    raise DecisionRefused("invalid_json")


def parse_json_record(
    raw: str | bytes | bytearray, *, max_bytes: int = MAX_RECORD_BYTES
) -> dict[str, Any]:
    """Parse a JSON object while rejecting duplicate keys, non-finite numbers, and oversize payloads."""
    if type(max_bytes) is not int or max_bytes < 1:
        raise DecisionRefused("record_limit")
    if isinstance(raw, (bytes, bytearray)):
        if len(raw) > max_bytes:
            raise DecisionRefused("record_limit")
        try:
            text = raw.decode("utf-8")
        except UnicodeError:
            raise DecisionRefused("invalid_json") from None
    elif isinstance(raw, str):
        if len(raw.encode("utf-8")) > max_bytes:
            raise DecisionRefused("record_limit")
        text = raw
    else:
        raise DecisionRefused("invalid_json")

    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except DecisionRefused:
        raise
    except (ValueError, RecursionError):
        raise DecisionRefused("invalid_json") from None

    if not isinstance(parsed, dict):
        raise DecisionRefused("invalid_schema")
    return parsed


def _to_plain_json(value: Any) -> Any:
    if isinstance(value, _BaseRecord):
        return value.to_dict()
    if isinstance(value, Mapping):
        return {k: _to_plain_json(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_to_plain_json(item) for item in value]
    if isinstance(value, list):
        return [_to_plain_json(item) for item in value]
    return value


def canonical_bytes(value: Any) -> bytes:
    """Serialize a JSON-compatible value or record to canonical sorted compact UTF-8 bytes."""
    payload = _to_plain_json(value)
    try:
        encoded = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        raise DecisionRefused("non_json_value") from None
    if len(encoded) > MAX_RECORD_BYTES:
        raise DecisionRefused("record_limit")
    return encoded


def record_digest(value: Any) -> str:
    """Return the lowercase 64-hex SHA-256 digest of ``canonical_bytes(value)``."""
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _check_schema_version(value: Any) -> int:
    if type(value) is not int or value != SCHEMA_VERSION:
        raise DecisionRefused("unsupported_schema")
    return value


def _check_kind(value: Any, expected: str) -> str:
    if not isinstance(value, str) or value != expected:
        raise DecisionRefused("invalid_kind")
    return value


def _check_repository(value: Any) -> str:
    if not isinstance(value, str) or ".." in value or _REPO_RE.fullmatch(value) is None:
        raise DecisionRefused("invalid_repository")
    return value


def _check_oid(value: Any) -> str:
    if not isinstance(value, str) or _OID_RE.fullmatch(value) is None:
        raise DecisionRefused("invalid_oid")
    return value


def _check_digest(value: Any) -> str:
    if not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None:
        raise DecisionRefused("invalid_digest")
    return value


def _check_identifier(value: Any) -> str:
    if not isinstance(value, str) or ".." in value or _ID_RE.fullmatch(value) is None:
        raise DecisionRefused("invalid_identifier")
    return value


def _check_executor_trust(value: Any) -> str:
    if not isinstance(value, str) or value not in EXECUTOR_TRUST_LEVELS:
        raise DecisionRefused("invalid_executor_trust")
    return value


def _check_platform(value: Any) -> str:
    if not isinstance(value, str) or value not in PLATFORMS:
        raise DecisionRefused("invalid_platform")
    return value


def _check_attempt(value: Any) -> int:
    if type(value) is not int or value < 1:
        raise DecisionRefused("invalid_attempt")
    return value


def _check_status(value: Any) -> str:
    if not isinstance(value, str) or value not in EXECUTION_STATUSES:
        raise DecisionRefused("invalid_status")
    return value


def _check_ref(value: Any) -> str:
    if (
        not isinstance(value, str)
        or ".." in value
        or "//" in value
        or value.endswith(("/", ".", ".lock"))
        or _REF_RE.fullmatch(value) is None
    ):
        raise DecisionRefused("invalid_ref")
    return value


def _check_parents(value: Any) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= 64:
        raise DecisionRefused("invalid_parents")
    parents: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str) or _OID_RE.fullmatch(item) is None:
            raise DecisionRefused("invalid_parents")
        if item in seen:
            raise DecisionRefused("invalid_parents")
        seen.add(item)
        parents.append(item)
    return tuple(parents)


def _check_authority_binding(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value.keys()) != _AUTHORITY_BINDING_FIELDS:
        raise DecisionRefused("invalid_authority_binding")
    kind = value["kind"]
    binding_id = value["id"]
    generation = value["generation"]
    if not isinstance(kind, str) or kind not in AUTHORITY_KINDS:
        raise DecisionRefused("invalid_authority_binding")
    if (
        not isinstance(binding_id, str)
        or ".." in binding_id
        or _ID_RE.fullmatch(binding_id) is None
    ):
        raise DecisionRefused("invalid_authority_binding")
    if type(generation) is not int or generation < 1:
        raise DecisionRefused("invalid_authority_binding")
    return MappingProxyType({"kind": kind, "id": binding_id, "generation": generation})


def _check_required_checks(value: Any) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= 256:
        raise DecisionRefused("invalid_required_checks")
    checks: list[str] = []
    seen: set[str] = set()
    for item in value:
        if (
            not isinstance(item, str)
            or ".." in item
            or _ID_RE.fullmatch(item) is None
            or item in seen
        ):
            raise DecisionRefused("invalid_required_checks")
        seen.add(item)
        checks.append(item)
    return tuple(checks)


def _check_obligations(value: Any) -> Mapping[str, Mapping[str, str | None]]:
    if not isinstance(value, Mapping) or len(value) > 256:
        raise DecisionRefused("invalid_obligations")
    normalized: dict[str, Mapping[str, str | None]] = {}
    for check_id, entry in value.items():
        if (
            not isinstance(check_id, str)
            or ".." in check_id
            or _ID_RE.fullmatch(check_id) is None
        ):
            raise DecisionRefused("invalid_obligations")
        if not isinstance(entry, Mapping) or set(entry.keys()) != _OBLIGATION_FIELDS:
            raise DecisionRefused("invalid_obligations")
        exec_digest = entry["execution_digest"]
        proof_digest = entry["equivalence_proof_digest"]
        if not isinstance(exec_digest, str) or _DIGEST_RE.fullmatch(exec_digest) is None:
            raise DecisionRefused("invalid_obligations")
        if proof_digest is not None and (
            not isinstance(proof_digest, str) or _DIGEST_RE.fullmatch(proof_digest) is None
        ):
            raise DecisionRefused("invalid_obligations")
        normalized[check_id] = MappingProxyType(
            {
                "execution_digest": exec_digest,
                "equivalence_proof_digest": proof_digest,
            }
        )
    return MappingProxyType(normalized)


def _check_closed_record_envelope(
    data: Any, *, expected_kind: str, expected_fields: frozenset[str]
) -> Mapping[str, Any]:
    if not isinstance(data, Mapping):
        raise DecisionRefused("invalid_schema")
    if "schema_version" in data:
        _check_schema_version(data["schema_version"])
    if "kind" in data:
        _check_kind(data["kind"], expected_kind)
    if set(data.keys()) != expected_fields:
        raise DecisionRefused("invalid_schema")
    return data


def _normalize_trusted_producers(trusted_producers: Collection[str]) -> frozenset[str]:
    if isinstance(trusted_producers, (str, bytes, bytearray)):
        return frozenset()
    return frozenset(item for item in trusted_producers if isinstance(item, str))


def _normalize_executor_trust_set(value: Any) -> frozenset[str]:
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Collection):
        raise DecisionRefused("invalid_executor_trust")
    trusts: set[str] = set()
    for item in value:
        trusts.add(_check_executor_trust(item))
    if not trusts:
        raise DecisionRefused("invalid_executor_trust")
    return frozenset(trusts)


class _BaseRecord(Mapping[str, Any]):
    """Read-only mapping interface shared by the three sealed decision records."""

    __slots__ = ()
    _FIELD_ORDER: ClassVar[tuple[str, ...]]

    def __getitem__(self, key: str) -> Any:
        if key not in self._FIELD_ORDER:
            raise KeyError(key)
        return getattr(self, key)

    def __iter__(self) -> Iterator[str]:
        return iter(self._FIELD_ORDER)

    def __len__(self) -> int:
        return len(self._FIELD_ORDER)

    def to_dict(self) -> dict[str, Any]:
        return {name: _to_plain_json(getattr(self, name)) for name in self._FIELD_ORDER}

    def digest(self) -> str:
        return record_digest(self)


@dataclass(frozen=True, slots=True)
class ImmutableExecution(_BaseRecord):
    """Sealed single check-attempt execution receipt (``cv-immutable-execution-v1``)."""

    _FIELD_ORDER: ClassVar[tuple[str, ...]] = (
        "schema_version",
        "kind",
        "repository",
        "source_commit",
        "base_commit",
        "tested_tree",
        "check_id",
        "input_closure_digest",
        "selection_rules_digest",
        "definition_digest",
        "plan_digest",
        "toolchain_pins_digest",
        "executor_trust",
        "platform",
        "producer",
        "run_id",
        "job_id",
        "attempt",
        "status",
        "evidence_digest",
    )

    repository: str
    source_commit: str
    base_commit: str
    tested_tree: str
    check_id: str
    input_closure_digest: str
    selection_rules_digest: str
    definition_digest: str
    plan_digest: str
    toolchain_pins_digest: str
    executor_trust: str
    platform: str
    producer: str
    run_id: str
    job_id: str
    attempt: int
    status: str
    evidence_digest: str
    schema_version: int = SCHEMA_VERSION
    kind: str = IMMUTABLE_EXECUTION_KIND

    def __post_init__(self) -> None:
        _check_schema_version(self.schema_version)
        _check_kind(self.kind, IMMUTABLE_EXECUTION_KIND)
        _check_repository(self.repository)
        _check_oid(self.source_commit)
        _check_oid(self.base_commit)
        _check_oid(self.tested_tree)
        _check_identifier(self.check_id)
        _check_digest(self.input_closure_digest)
        _check_digest(self.selection_rules_digest)
        _check_digest(self.definition_digest)
        _check_digest(self.plan_digest)
        _check_digest(self.toolchain_pins_digest)
        _check_executor_trust(self.executor_trust)
        _check_platform(self.platform)
        _check_identifier(self.producer)
        _check_identifier(self.run_id)
        _check_identifier(self.job_id)
        _check_attempt(self.attempt)
        _check_status(self.status)
        _check_digest(self.evidence_digest)
        canonical_bytes(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ImmutableExecution:
        if isinstance(data, cls):
            return data
        checked = _check_closed_record_envelope(
            data,
            expected_kind=IMMUTABLE_EXECUTION_KIND,
            expected_fields=_IMMUTABLE_EXECUTION_FIELDS,
        )
        return cls(
            schema_version=checked["schema_version"],
            kind=checked["kind"],
            repository=checked["repository"],
            source_commit=checked["source_commit"],
            base_commit=checked["base_commit"],
            tested_tree=checked["tested_tree"],
            check_id=checked["check_id"],
            input_closure_digest=checked["input_closure_digest"],
            selection_rules_digest=checked["selection_rules_digest"],
            definition_digest=checked["definition_digest"],
            plan_digest=checked["plan_digest"],
            toolchain_pins_digest=checked["toolchain_pins_digest"],
            executor_trust=checked["executor_trust"],
            platform=checked["platform"],
            producer=checked["producer"],
            run_id=checked["run_id"],
            job_id=checked["job_id"],
            attempt=checked["attempt"],
            status=checked["status"],
            evidence_digest=checked["evidence_digest"],
        )

    @classmethod
    def from_json(cls, raw: str | bytes | bytearray) -> ImmutableExecution:
        return cls.from_dict(parse_json_record(raw))


@dataclass(frozen=True, slots=True)
class EquivalenceProof(_BaseRecord):
    """Positive per-check input equivalence proof (``cv-equivalence-proof-v1``)."""

    _FIELD_ORDER: ClassVar[tuple[str, ...]] = (
        "schema_version",
        "kind",
        "execution_digest",
        "check_id",
        "candidate_tree",
        "candidate_base",
        "input_closure_digest",
        "relevant_base_digest",
        "selection_rules_digest",
        "definition_digest",
        "plan_digest",
        "toolchain_pins_digest",
        "platform",
        "comparison_policy",
    )

    execution_digest: str
    check_id: str
    candidate_tree: str
    candidate_base: str
    input_closure_digest: str
    relevant_base_digest: str
    selection_rules_digest: str
    definition_digest: str
    plan_digest: str
    toolchain_pins_digest: str
    platform: str
    comparison_policy: str
    schema_version: int = SCHEMA_VERSION
    kind: str = EQUIVALENCE_PROOF_KIND

    def __post_init__(self) -> None:
        _check_schema_version(self.schema_version)
        _check_kind(self.kind, EQUIVALENCE_PROOF_KIND)
        _check_digest(self.execution_digest)
        _check_identifier(self.check_id)
        _check_oid(self.candidate_tree)
        _check_oid(self.candidate_base)
        _check_digest(self.input_closure_digest)
        _check_digest(self.relevant_base_digest)
        _check_digest(self.selection_rules_digest)
        _check_digest(self.definition_digest)
        _check_digest(self.plan_digest)
        _check_digest(self.toolchain_pins_digest)
        _check_platform(self.platform)
        _check_identifier(self.comparison_policy)
        canonical_bytes(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> EquivalenceProof:
        if isinstance(data, cls):
            return data
        checked = _check_closed_record_envelope(
            data,
            expected_kind=EQUIVALENCE_PROOF_KIND,
            expected_fields=_EQUIVALENCE_PROOF_FIELDS,
        )
        return cls(
            schema_version=checked["schema_version"],
            kind=checked["kind"],
            execution_digest=checked["execution_digest"],
            check_id=checked["check_id"],
            candidate_tree=checked["candidate_tree"],
            candidate_base=checked["candidate_base"],
            input_closure_digest=checked["input_closure_digest"],
            relevant_base_digest=checked["relevant_base_digest"],
            selection_rules_digest=checked["selection_rules_digest"],
            definition_digest=checked["definition_digest"],
            plan_digest=checked["plan_digest"],
            toolchain_pins_digest=checked["toolchain_pins_digest"],
            platform=checked["platform"],
            comparison_policy=checked["comparison_policy"],
        )

    @classmethod
    def from_json(cls, raw: str | bytes | bytearray) -> EquivalenceProof:
        return cls.from_dict(parse_json_record(raw))


@dataclass(frozen=True, slots=True)
class FreshDecision(_BaseRecord):
    """Complete candidate authorization decision (``cv-fresh-decision-v1``)."""

    _FIELD_ORDER: ClassVar[tuple[str, ...]] = (
        "schema_version",
        "kind",
        "repository",
        "target_ref",
        "predecessor_commit",
        "head_commit",
        "tested_commit",
        "tested_tree",
        "ordered_parents",
        "authority_binding",
        "policy_digest",
        "plan_digest",
        "base_full_execution_digest",
        "required_checks",
        "obligations",
    )

    repository: str
    target_ref: str
    predecessor_commit: str
    head_commit: str
    tested_commit: str
    tested_tree: str
    ordered_parents: tuple[str, ...]
    authority_binding: Mapping[str, Any]
    policy_digest: str
    plan_digest: str
    base_full_execution_digest: str
    required_checks: tuple[str, ...]
    obligations: Mapping[str, Mapping[str, str | None]]
    schema_version: int = SCHEMA_VERSION
    kind: str = FRESH_DECISION_KIND

    def __post_init__(self) -> None:
        _check_schema_version(self.schema_version)
        _check_kind(self.kind, FRESH_DECISION_KIND)
        _check_repository(self.repository)
        _check_ref(self.target_ref)
        _check_oid(self.predecessor_commit)
        _check_oid(self.head_commit)
        _check_oid(self.tested_commit)
        _check_oid(self.tested_tree)
        parents = _check_parents(self.ordered_parents)
        binding = _check_authority_binding(self.authority_binding)
        _check_digest(self.policy_digest)
        _check_digest(self.plan_digest)
        _check_digest(self.base_full_execution_digest)
        checks = _check_required_checks(self.required_checks)
        obligations = _check_obligations(self.obligations)
        object.__setattr__(self, "ordered_parents", parents)
        object.__setattr__(self, "authority_binding", binding)
        object.__setattr__(self, "required_checks", checks)
        object.__setattr__(self, "obligations", obligations)
        canonical_bytes(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> FreshDecision:
        if isinstance(data, cls):
            return data
        checked = _check_closed_record_envelope(
            data,
            expected_kind=FRESH_DECISION_KIND,
            expected_fields=_FRESH_DECISION_FIELDS,
        )
        return cls(
            schema_version=checked["schema_version"],
            kind=checked["kind"],
            repository=checked["repository"],
            target_ref=checked["target_ref"],
            predecessor_commit=checked["predecessor_commit"],
            head_commit=checked["head_commit"],
            tested_commit=checked["tested_commit"],
            tested_tree=checked["tested_tree"],
            ordered_parents=checked["ordered_parents"],
            authority_binding=checked["authority_binding"],
            policy_digest=checked["policy_digest"],
            plan_digest=checked["plan_digest"],
            base_full_execution_digest=checked["base_full_execution_digest"],
            required_checks=checked["required_checks"],
            obligations=checked["obligations"],
        )

    @classmethod
    def from_json(cls, raw: str | bytes | bytearray) -> FreshDecision:
        return cls.from_dict(parse_json_record(raw))


def validate_immutable_execution(value: Mapping[str, Any]) -> ImmutableExecution:
    return ImmutableExecution.from_dict(value)


def validate_equivalence_proof(value: Mapping[str, Any]) -> EquivalenceProof:
    return EquivalenceProof.from_dict(value)


def validate_fresh_decision(value: Mapping[str, Any]) -> FreshDecision:
    return FreshDecision.from_dict(value)


def _validate_equivalence_context(candidate_context: Any) -> dict[str, Any]:
    if not isinstance(candidate_context, Mapping):
        raise DecisionRefused("invalid_schema")
    keys = set(candidate_context.keys())
    if not _EQUIVALENCE_CONTEXT_REQUIRED <= keys or keys - _EQUIVALENCE_CONTEXT_ALLOWED:
        raise DecisionRefused("invalid_schema")
    normalized: dict[str, Any] = {
        "check_id": _check_identifier(candidate_context["check_id"]),
        "candidate_tree": _check_oid(candidate_context["candidate_tree"]),
        "candidate_base": _check_oid(candidate_context["candidate_base"]),
        "input_closure_digest": _check_digest(candidate_context["input_closure_digest"]),
        "relevant_base_digest": _check_digest(candidate_context["relevant_base_digest"]),
        "selection_rules_digest": _check_digest(candidate_context["selection_rules_digest"]),
        "definition_digest": _check_digest(candidate_context["definition_digest"]),
        "plan_digest": _check_digest(candidate_context["plan_digest"]),
        "toolchain_pins_digest": _check_digest(candidate_context["toolchain_pins_digest"]),
        "platform": _check_platform(candidate_context["platform"]),
    }
    if "repository" in candidate_context:
        normalized["repository"] = _check_repository(candidate_context["repository"])
    if "comparison_policy" in candidate_context:
        normalized["comparison_policy"] = _check_identifier(
            candidate_context["comparison_policy"]
        )
    if "executor_trust" in candidate_context:
        normalized["executor_trust"] = _check_executor_trust(
            candidate_context["executor_trust"]
        )
    if "trusted_executor_trusts" in candidate_context:
        normalized["trusted_executor_trusts"] = _normalize_executor_trust_set(
            candidate_context["trusted_executor_trusts"]
        )
    return normalized


def verify_equivalence_proof(
    execution: ImmutableExecution | Mapping[str, Any],
    proof: EquivalenceProof | Mapping[str, Any],
    *,
    candidate_context: Mapping[str, Any],
    trusted_producers: Collection[str],
) -> dict[str, str]:
    """Positively prove an earlier passing execution is equivalent for a new candidate.

    Never mutates ``execution``, ``proof``, or ``candidate_context``.
    """
    exec_rec = validate_immutable_execution(execution)
    proof_rec = validate_equivalence_proof(proof)
    ctx = _validate_equivalence_context(candidate_context)
    trusted = _normalize_trusted_producers(trusted_producers)

    if exec_rec.producer not in trusted:
        raise DecisionRefused("untrusted_producer")
    if exec_rec.status != "passed":
        raise DecisionRefused("execution_not_passed")

    exec_digest = exec_rec.digest()
    if exec_digest != proof_rec.execution_digest:
        raise DecisionRefused("digest_mismatch")

    if not (exec_rec.check_id == proof_rec.check_id == ctx["check_id"]):
        raise DecisionRefused("check_mismatch")
    if not (
        exec_rec.input_closure_digest
        == proof_rec.input_closure_digest
        == ctx["input_closure_digest"]
    ):
        raise DecisionRefused("input_closure_mismatch")
    if proof_rec.relevant_base_digest != ctx["relevant_base_digest"]:
        raise DecisionRefused("relevant_base_mismatch")
    if not (
        exec_rec.selection_rules_digest
        == proof_rec.selection_rules_digest
        == ctx["selection_rules_digest"]
    ):
        raise DecisionRefused("selection_rules_mismatch")
    if not (
        exec_rec.definition_digest
        == proof_rec.definition_digest
        == ctx["definition_digest"]
    ):
        raise DecisionRefused("definition_mismatch")
    if not (exec_rec.plan_digest == proof_rec.plan_digest == ctx["plan_digest"]):
        raise DecisionRefused("plan_mismatch")
    if not (
        exec_rec.toolchain_pins_digest
        == proof_rec.toolchain_pins_digest
        == ctx["toolchain_pins_digest"]
    ):
        raise DecisionRefused("toolchain_pins_mismatch")
    if not (exec_rec.platform == proof_rec.platform == ctx["platform"]):
        raise DecisionRefused("platform_mismatch")
    if (
        proof_rec.candidate_tree != ctx["candidate_tree"]
        or proof_rec.candidate_base != ctx["candidate_base"]
    ):
        raise DecisionRefused("candidate_mismatch")

    if "repository" in ctx and exec_rec.repository != ctx["repository"]:
        raise DecisionRefused("repository_mismatch")
    if "comparison_policy" in ctx and proof_rec.comparison_policy != ctx["comparison_policy"]:
        raise DecisionRefused("policy_mismatch")
    if "executor_trust" in ctx and exec_rec.executor_trust != ctx["executor_trust"]:
        raise DecisionRefused("executor_trust_mismatch")
    if (
        "trusted_executor_trusts" in ctx
        and exec_rec.executor_trust not in ctx["trusted_executor_trusts"]
    ):
        raise DecisionRefused("executor_trust_mismatch")

    return {
        "execution_digest": exec_digest,
        "proof_digest": proof_rec.digest(),
        "check_id": proof_rec.check_id,
    }


def _validate_candidate(candidate: Any) -> dict[str, Any]:
    if not isinstance(candidate, Mapping):
        raise DecisionRefused("invalid_schema")
    keys = set(candidate.keys())
    if not _CANDIDATE_REQUIRED <= keys or keys - _CANDIDATE_ALLOWED:
        raise DecisionRefused("invalid_schema")
    normalized: dict[str, Any] = {
        "repository": _check_repository(candidate["repository"]),
        "target_ref": _check_ref(candidate["target_ref"]),
        "predecessor_commit": _check_oid(candidate["predecessor_commit"]),
        "head_commit": _check_oid(candidate["head_commit"]),
        "tested_commit": _check_oid(candidate["tested_commit"]),
        "tested_tree": _check_oid(candidate["tested_tree"]),
        "ordered_parents": _check_parents(candidate["ordered_parents"]),
        "authority_binding": _check_authority_binding(candidate["authority_binding"]),
        "policy_digest": _check_digest(candidate["policy_digest"]),
        "plan_digest": _check_digest(candidate["plan_digest"]),
    }
    if "required_checks" in candidate:
        normalized["required_checks"] = _check_required_checks(candidate["required_checks"])
    if "base_full_check_id" in candidate:
        normalized["base_full_check_id"] = _check_identifier(candidate["base_full_check_id"])
    else:
        normalized["base_full_check_id"] = "full"
    if "trusted_executor_trusts" in candidate:
        normalized["trusted_executor_trusts"] = _normalize_executor_trust_set(
            candidate["trusted_executor_trusts"]
        )
    if "min_attempts" in candidate:
        raw_attempts = candidate["min_attempts"]
        if not isinstance(raw_attempts, Mapping):
            raise DecisionRefused("invalid_schema")
        normalized["min_attempts"] = {
            _check_identifier(k): _check_attempt(v) for k, v in raw_attempts.items()
        }
    if "check_contexts" in candidate:
        raw_contexts = candidate["check_contexts"]
        if not isinstance(raw_contexts, Mapping):
            raise DecisionRefused("invalid_schema")
        normalized["check_contexts"] = {
            _check_identifier(k): v for k, v in raw_contexts.items()
        }
    return normalized


def _max_trusted_attempts(
    executions_by_digest: Mapping[str, ImmutableExecution | Mapping[str, Any]],
    trusted: frozenset[str],
) -> dict[tuple[str, str, str, str], int]:
    """Track highest valid trusted attempt per ``(repository, check_id, run_id, job_id)``."""
    highest: dict[tuple[str, str, str, str], int] = {}
    for key_digest, raw_exec in executions_by_digest.items():
        if not isinstance(key_digest, str) or _DIGEST_RE.fullmatch(key_digest) is None:
            continue
        try:
            rec = validate_immutable_execution(raw_exec)
        except DecisionRefused:
            continue
        if rec.digest() != key_digest or rec.producer not in trusted:
            continue
        slot = (rec.repository, rec.check_id, rec.run_id, rec.job_id)
        if rec.attempt > highest.get(slot, 0):
            highest[slot] = rec.attempt
    return highest


def _build_check_equivalence_context(
    raw_ctx: Any,
    *,
    decision: FreshDecision,
    check_id: str,
    trusted_executor_trusts: frozenset[str] | None,
) -> dict[str, Any]:
    if not isinstance(raw_ctx, Mapping):
        raise DecisionRefused("invalid_schema")
    merged: dict[str, Any] = dict(raw_ctx)
    if "check_id" in merged and merged["check_id"] != check_id:
        raise DecisionRefused("check_mismatch")
    if "candidate_tree" in merged and merged["candidate_tree"] != decision.tested_tree:
        raise DecisionRefused("candidate_mismatch")
    if "candidate_base" in merged and merged["candidate_base"] != decision.predecessor_commit:
        raise DecisionRefused("candidate_mismatch")
    if "plan_digest" in merged and merged["plan_digest"] != decision.plan_digest:
        raise DecisionRefused("plan_mismatch")
    if "repository" in merged and merged["repository"] != decision.repository:
        raise DecisionRefused("repository_mismatch")

    merged.setdefault("check_id", check_id)
    merged.setdefault("candidate_tree", decision.tested_tree)
    merged.setdefault("candidate_base", decision.predecessor_commit)
    merged.setdefault("plan_digest", decision.plan_digest)
    merged.setdefault("repository", decision.repository)

    if trusted_executor_trusts is not None:
        if "trusted_executor_trusts" in merged:
            existing = _normalize_executor_trust_set(merged["trusted_executor_trusts"])
            merged["trusted_executor_trusts"] = existing & trusted_executor_trusts
            if not merged["trusted_executor_trusts"]:
                raise DecisionRefused("executor_trust_mismatch")
        else:
            merged["trusted_executor_trusts"] = trusted_executor_trusts
    return merged


def _check_direct_context_overrides(
    exec_rec: ImmutableExecution, raw_ctx: Any
) -> None:
    if not isinstance(raw_ctx, Mapping):
        raise DecisionRefused("invalid_schema")
    if set(raw_ctx.keys()) - _EQUIVALENCE_CONTEXT_ALLOWED:
        raise DecisionRefused("invalid_schema")
    if "input_closure_digest" in raw_ctx and exec_rec.input_closure_digest != _check_digest(
        raw_ctx["input_closure_digest"]
    ):
        raise DecisionRefused("input_closure_mismatch")
    if "selection_rules_digest" in raw_ctx and exec_rec.selection_rules_digest != _check_digest(
        raw_ctx["selection_rules_digest"]
    ):
        raise DecisionRefused("selection_rules_mismatch")
    if "definition_digest" in raw_ctx and exec_rec.definition_digest != _check_digest(
        raw_ctx["definition_digest"]
    ):
        raise DecisionRefused("definition_mismatch")
    if "toolchain_pins_digest" in raw_ctx and exec_rec.toolchain_pins_digest != _check_digest(
        raw_ctx["toolchain_pins_digest"]
    ):
        raise DecisionRefused("toolchain_pins_mismatch")
    if "platform" in raw_ctx and exec_rec.platform != _check_platform(raw_ctx["platform"]):
        raise DecisionRefused("platform_mismatch")
    if "executor_trust" in raw_ctx and exec_rec.executor_trust != _check_executor_trust(
        raw_ctx["executor_trust"]
    ):
        raise DecisionRefused("executor_trust_mismatch")
    if "trusted_executor_trusts" in raw_ctx:
        allowed = _normalize_executor_trust_set(raw_ctx["trusted_executor_trusts"])
        if exec_rec.executor_trust not in allowed:
            raise DecisionRefused("executor_trust_mismatch")


def _check_attempt_freshness(
    exec_rec: ImmutableExecution,
    *,
    highest_trusted: Mapping[tuple[str, str, str, str], int],
    min_attempts: Mapping[str, int] | None,
) -> None:
    slot = (exec_rec.repository, exec_rec.check_id, exec_rec.run_id, exec_rec.job_id)
    if highest_trusted.get(slot, exec_rec.attempt) > exec_rec.attempt:
        raise DecisionRefused("stale_attempt")
    if min_attempts is not None and exec_rec.check_id in min_attempts:
        if exec_rec.attempt < min_attempts[exec_rec.check_id]:
            raise DecisionRefused("stale_attempt")


def verify_fresh_decision(
    decision: FreshDecision | Mapping[str, Any],
    *,
    candidate: Mapping[str, Any],
    executions_by_digest: Mapping[str, ImmutableExecution | Mapping[str, Any]],
    proofs_by_digest: Mapping[str, EquivalenceProof | Mapping[str, Any]] | None = None,
    trusted_producers: Collection[str],
) -> dict[str, Any]:
    """Verify a complete ``FreshDecision`` against an exact candidate and sealed evidence stores.

    Never mutates caller-supplied records or stores.
    """
    dec = validate_fresh_decision(decision)
    cand = _validate_candidate(candidate)
    if not isinstance(executions_by_digest, Mapping):
        raise DecisionRefused("invalid_schema")
    proof_store: Mapping[str, EquivalenceProof | Mapping[str, Any]] = (
        {} if proofs_by_digest is None else proofs_by_digest
    )
    if not isinstance(proof_store, Mapping):
        raise DecisionRefused("invalid_schema")
    trusted = _normalize_trusted_producers(trusted_producers)

    # 1. Exact candidate binding checks.
    if dec.repository != cand["repository"]:
        raise DecisionRefused("repository_mismatch")
    if dec.target_ref != cand["target_ref"]:
        raise DecisionRefused("target_ref_mismatch")
    if dec.predecessor_commit != cand["predecessor_commit"]:
        raise DecisionRefused("predecessor_mismatch")
    if dec.head_commit != cand["head_commit"]:
        raise DecisionRefused("head_mismatch")
    if dec.tested_commit != cand["tested_commit"]:
        raise DecisionRefused("tested_commit_mismatch")
    if dec.tested_tree != cand["tested_tree"]:
        raise DecisionRefused("tested_tree_mismatch")
    if dec.ordered_parents != cand["ordered_parents"]:
        raise DecisionRefused("parent_mismatch")
    if dec.authority_binding != cand["authority_binding"]:
        raise DecisionRefused("authority_binding_mismatch")
    if dec.policy_digest != cand["policy_digest"]:
        raise DecisionRefused("policy_mismatch")
    if dec.plan_digest != cand["plan_digest"]:
        raise DecisionRefused("plan_mismatch")

    if "required_checks" in cand:
        cand_checks: Sequence[str] = cand["required_checks"]
        dec_check_set = set(dec.required_checks)
        cand_check_set = set(cand_checks)
        if cand_check_set - dec_check_set:
            raise DecisionRefused("obligation_missing")
        if dec_check_set - cand_check_set:
            raise DecisionRefused("obligation_extra")

    trusted_trusts: frozenset[str] | None = cand.get("trusted_executor_trusts")
    min_attempts: Mapping[str, int] | None = cand.get("min_attempts")
    check_contexts: Mapping[str, Any] = cand.get("check_contexts", {})
    highest_trusted = _max_trusted_attempts(executions_by_digest, trusted)

    # 2. Current-base full-suite qualification on predecessor_commit.
    base_digest = dec.base_full_execution_digest
    if base_digest not in executions_by_digest:
        raise DecisionRefused("base_full_unqualified")
    base_exec = validate_immutable_execution(executions_by_digest[base_digest])
    if base_exec.digest() != base_digest:
        raise DecisionRefused("digest_mismatch")
    if (
        base_exec.producer not in trusted
        or base_exec.status != "passed"
        or base_exec.repository != dec.repository
        or base_exec.source_commit != dec.predecessor_commit
        or base_exec.check_id != cand["base_full_check_id"]
        or (trusted_trusts is not None and base_exec.executor_trust not in trusted_trusts)
    ):
        raise DecisionRefused("base_full_unqualified")
    _check_attempt_freshness(
        base_exec, highest_trusted=highest_trusted, min_attempts=min_attempts
    )

    # 3. Exact obligation completeness against required_checks.
    required_set = set(dec.required_checks)
    obligation_set = set(dec.obligations.keys())
    if required_set - obligation_set:
        raise DecisionRefused("obligation_missing")
    if obligation_set - required_set:
        raise DecisionRefused("obligation_extra")

    # 4. Verify every required check obligation (direct or equivalence-proven).
    verified_obligations: dict[str, dict[str, str | None]] = {}
    for check_id in dec.required_checks:
        obligation = dec.obligations[check_id]
        exec_digest = obligation["execution_digest"]
        proof_digest = obligation["equivalence_proof_digest"]
        if not isinstance(exec_digest, str):
            raise DecisionRefused("invalid_obligations")

        if exec_digest not in executions_by_digest:
            raise DecisionRefused("execution_missing")
        exec_rec = validate_immutable_execution(executions_by_digest[exec_digest])
        if exec_rec.digest() != exec_digest:
            raise DecisionRefused("digest_mismatch")

        if proof_digest is None:
            if exec_rec.producer not in trusted:
                raise DecisionRefused("untrusted_producer")
            if exec_rec.status != "passed":
                raise DecisionRefused("execution_not_passed")
            if exec_rec.repository != dec.repository:
                raise DecisionRefused("repository_mismatch")
            if exec_rec.check_id != check_id:
                raise DecisionRefused("check_mismatch")
            if exec_rec.source_commit != dec.tested_commit:
                raise DecisionRefused("tested_commit_mismatch")
            if exec_rec.base_commit != dec.predecessor_commit:
                raise DecisionRefused("predecessor_mismatch")
            if exec_rec.tested_tree != dec.tested_tree:
                raise DecisionRefused("tested_tree_mismatch")
            if exec_rec.plan_digest != dec.plan_digest:
                raise DecisionRefused("plan_mismatch")
            if trusted_trusts is not None and exec_rec.executor_trust not in trusted_trusts:
                raise DecisionRefused("executor_trust_mismatch")
            if check_id in check_contexts:
                _check_direct_context_overrides(exec_rec, check_contexts[check_id])
            _check_attempt_freshness(
                exec_rec, highest_trusted=highest_trusted, min_attempts=min_attempts
            )
            verified_obligations[check_id] = {
                "mode": "direct",
                "execution_digest": exec_digest,
                "equivalence_proof_digest": None,
            }
        else:
            if proof_digest not in proof_store:
                raise DecisionRefused("proof_missing")
            proof_rec = validate_equivalence_proof(proof_store[proof_digest])
            if proof_rec.digest() != proof_digest:
                raise DecisionRefused("digest_mismatch")
            if proof_rec.execution_digest != exec_digest:
                raise DecisionRefused("digest_mismatch")
            if check_id not in check_contexts:
                raise DecisionRefused("candidate_mismatch")

            ctx = _build_check_equivalence_context(
                check_contexts[check_id],
                decision=dec,
                check_id=check_id,
                trusted_executor_trusts=trusted_trusts,
            )
            verify_equivalence_proof(
                exec_rec,
                proof_rec,
                candidate_context=ctx,
                trusted_producers=trusted,
            )
            _check_attempt_freshness(
                exec_rec, highest_trusted=highest_trusted, min_attempts=min_attempts
            )
            verified_obligations[check_id] = {
                "mode": "equivalence_proof",
                "execution_digest": exec_digest,
                "equivalence_proof_digest": proof_digest,
            }

    return {
        "decision_digest": dec.digest(),
        "base_full_execution_digest": base_digest,
        "obligations": verified_obligations,
    }
