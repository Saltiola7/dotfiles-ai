"""Pure stdlib privilege-hardening and thin-wrapper verifier for Dagger CI cutover.

Evaluates closed-schema candidate and decision envelopes for the required
``test (3.14)`` check context without network I/O, shell execution, or live
credential access.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
import os
import re

SCHEMA_VERSION = 1
REQUIRED_CHECK_CONTEXT = "test (3.14)"
GITHUB_ACTIONS_APP_ID = 15368
ROLLBACK_ENV_VAR = "CI_DAGGER_CUTOVER_DISABLED"

LOCAL_OWNER_EXECUTOR_TRUST = "local-owner-podman"
HOSTED_EXECUTOR_TRUST = "hosted-github-actions"
VALID_EXECUTOR_TRUSTS = frozenset({
    LOCAL_OWNER_EXECUTOR_TRUST,
    HOSTED_EXECUTOR_TRUST,
})
VALID_DISPOSITIONS = frozenset({
    "cold_hosted_rollback",
    "hosted_dagger_fallback",
    "verified_dagger_decision",
    "refused",
})

MAX_INTEGER = 2**53 - 1
MAX_JSON_BYTES = 256 * 1024

_REPOSITORY_RE = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}"
)
_HEX_RE = re.compile(r"[0-9a-f]+")

_POLICY_REQUIRED_KEYS = frozenset({
    "owner_actors",
    "ci_engine_user",
    "publisher_user",
    "coordinator_user",
    "trusted_producers",
    "required_checks",
})
_POLICY_ALLOWED_KEYS = _POLICY_REQUIRED_KEYS | frozenset({
    ROLLBACK_ENV_VAR,
    "required_context",
    "schema_version",
})

_CANDIDATE_REQUIRED_KEYS = frozenset({
    "repository",
    "target_ref",
    "actor",
    "is_fork",
    "predecessor_commit",
    "head_commit",
    "tested_commit",
    "tested_tree",
    "ordered_parents",
    "authority_binding",
    "current_attempt",
})
_CANDIDATE_ALLOWED_KEYS = _CANDIDATE_REQUIRED_KEYS | frozenset({
    "local_ownership_settled",
    "local_unavailable",
    "schema_version",
})

_DECISION_ALLOWED_KEYS = frozenset({
    "executor_trust",
    "producer_id",
    "producer_app_id",
    "repository",
    "target_ref",
    "predecessor_commit",
    "head_commit",
    "tested_commit",
    "tested_tree",
    "ordered_parents",
    "authority_binding",
    "current_attempt",
    "base_full_passed",
    "base_full_commit",
    "status",
    "checks",
    "lane_capabilities_dropped",
    "sandbox_probe_passed",
    "staged_without_git",
    "local_unavailable",
    "local_ownership_settled",
    "schema_version",
})

_AUTHORITY_BINDING_KEYS = frozenset({"kind", "id", "generation"})
_AUTHORITY_KINDS = frozenset({"claim", "ticket"})

_TRUE_TOGGLES = frozenset({"1", "true", "yes"})
_FALSE_TOGGLES = frozenset({"", "0", "false", "no"})


def _canonical_json(payload: Mapping[str, object]) -> str:
    return json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _pairs_no_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def _reject_nonfinite(constant: str) -> object:
    raise ValueError("nonfinite_json")


def decode_json_object(raw: str | bytes) -> dict[str, object]:
    """Decode one bounded UTF-8 JSON object without duplicate keys or NaN/Inf."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_JSON_BYTES:
            raise ValueError("json_size_limit")
        text = raw.decode("utf-8")
    elif isinstance(raw, str):
        if len(raw.encode("utf-8")) > MAX_JSON_BYTES:
            raise ValueError("json_size_limit")
        text = raw
    else:
        raise ValueError("invalid_json_object")
    parsed: object = json.loads(
        text,
        object_pairs_hook=_pairs_no_duplicates,
        parse_constant=_reject_nonfinite,
    )
    if type(parsed) is not dict:
        raise ValueError("invalid_json_object")
    return {key: value for key, value in parsed.items() if type(key) is str}


@dataclass(frozen=True, slots=True)
class PrivilegeVerdict:
    """Closed privilege-hardening validation result."""

    ok: bool
    reason: str

    def __post_init__(self) -> None:
        if type(self.ok) is not bool:
            raise ValueError("invalid_ok")
        if type(self.reason) is not str or not self.reason:
            raise ValueError("invalid_reason")

    def to_dict(self) -> dict[str, object]:
        return {"ok": self.ok, "reason": self.reason}

    def to_json(self) -> str:
        return _canonical_json(self.to_dict())


@dataclass(frozen=True, slots=True)
class GateEvaluation:
    """Immutable cutover gate disposition bound to ``test (3.14)``."""

    disposition: str
    reason: str
    required_context: str = REQUIRED_CHECK_CONTEXT

    def __post_init__(self) -> None:
        if type(self.disposition) is not str or self.disposition not in VALID_DISPOSITIONS:
            raise ValueError("invalid_disposition")
        if type(self.reason) is not str or not self.reason:
            raise ValueError("invalid_reason")
        if (
            type(self.required_context) is not str
            or self.required_context != REQUIRED_CHECK_CONTEXT
        ):
            raise ValueError("invalid_required_context")

    def to_dict(self) -> dict[str, str]:
        return {
            "disposition": self.disposition,
            "reason": self.reason,
            "required_context": self.required_context,
        }

    def to_json(self) -> str:
        return _canonical_json(self.to_dict())

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> GateEvaluation:
        if not isinstance(payload, Mapping) or set(payload.keys()) != {
            "disposition",
            "reason",
            "required_context",
        }:
            raise ValueError("invalid_gate_evaluation")
        disposition = payload["disposition"]
        reason = payload["reason"]
        required_context = payload["required_context"]
        if (
            type(disposition) is not str
            or type(reason) is not str
            or type(required_context) is not str
        ):
            raise ValueError("invalid_gate_evaluation")
        return cls(
            disposition=disposition,
            reason=reason,
            required_context=required_context,
        )

    @classmethod
    def from_json(cls, raw: str | bytes) -> GateEvaluation:
        return cls.from_dict(decode_json_object(raw))


def _is_positive_int(value: object) -> bool:
    return type(value) is int and 1 <= value <= MAX_INTEGER


def _is_token(value: object, limit: int = 256) -> bool:
    return (
        type(value) is str
        and 0 < len(value) <= limit
        and value == value.strip()
        and all(33 <= ord(char) <= 126 for char in value)
    )


def _is_check_name(value: object, limit: int = 256) -> bool:
    return (
        type(value) is str
        and 0 < len(value) <= limit
        and value == value.strip()
        and all(32 <= ord(char) <= 126 for char in value)
    )


def _is_repository(value: object) -> bool:
    return type(value) is str and _REPOSITORY_RE.fullmatch(value) is not None


def _is_oid(value: object) -> bool:
    return (
        type(value) is str
        and len(value) in (40, 64)
        and _HEX_RE.fullmatch(value) is not None
        and set(value) != {"0"}
    )


def _parse_toggle(value: object) -> bool | None:
    if value is None or value is False:
        return False
    if value is True:
        return True
    if type(value) is str:
        lowered = value.lower()
        if lowered in _TRUE_TOGGLES:
            return True
        if lowered in _FALSE_TOGGLES:
            return False
    return None


def _parse_string_collection(
    value: object, *, allow_spaces: bool = False
) -> frozenset[str] | None:
    if isinstance(value, (str, bytes)) or not isinstance(value, (Sequence, set, frozenset)):
        return None
    validator = _is_check_name if allow_spaces else _is_token
    items: list[str] = []
    for item in value:
        if not validator(item):
            return None
        assert isinstance(item, str)
        items.append(item)
    if not items:
        return None
    return frozenset(items)


def _parse_trusted_producers(value: object) -> dict[str, int | None] | None:
    if not isinstance(value, Mapping) or not value:
        return None
    producers: dict[str, int | None] = {}
    for producer_id, app_id in value.items():
        if not _is_token(producer_id):
            return None
        assert isinstance(producer_id, str)
        if app_id is not None and not _is_positive_int(app_id):
            return None
        assert app_id is None or type(app_id) is int
        producers[producer_id] = app_id
    return producers


def _parse_ordered_parents(value: object) -> tuple[str, ...] | None:
    if not isinstance(value, (list, tuple)) or not (1 <= len(value) <= 2):
        return None
    parents: list[str] = []
    for item in value:
        if not _is_oid(item):
            return None
        assert isinstance(item, str)
        parents.append(item)
    if len(set(parents)) != len(parents) or len({len(p) for p in parents}) != 1:
        return None
    return tuple(parents)


def _parse_authority_binding(value: object) -> tuple[str, str, int] | None:
    if not isinstance(value, Mapping) or set(value.keys()) != _AUTHORITY_BINDING_KEYS:
        return None
    kind = value["kind"]
    binding_id = value["id"]
    generation = value["generation"]
    if (
        type(kind) is not str
        or kind not in _AUTHORITY_KINDS
        or not _is_token(binding_id)
        or not _is_positive_int(generation)
    ):
        return None
    assert isinstance(binding_id, str) and type(generation) is int
    return (kind, binding_id, generation)


def _check_credential_isolation(policy: Mapping[str, object]) -> bool:
    users = (
        policy.get("ci_engine_user"),
        policy.get("publisher_user"),
        policy.get("coordinator_user"),
    )
    if not all(_is_token(user) for user in users):
        return False
    return len(set(users)) == 3


def verify_privilege_boundary(
    policy: Mapping[str, object],
    candidate: Mapping[str, object],
    receipt: Mapping[str, object],
) -> PrivilegeVerdict:
    """Validate OS-identity isolation, lane proofs, and actor privilege routing."""
    if not isinstance(policy, Mapping) or not (set(policy.keys()) <= _POLICY_ALLOWED_KEYS):
        return PrivilegeVerdict(False, "invalid_policy")
    if not _check_credential_isolation(policy):
        return PrivilegeVerdict(False, "credential_isolation_violation")
    owner_actors = _parse_string_collection(policy.get("owner_actors"))
    if owner_actors is None:
        return PrivilegeVerdict(False, "invalid_policy")

    if not isinstance(candidate, Mapping) or not (
        set(candidate.keys()) <= _CANDIDATE_ALLOWED_KEYS
    ):
        return PrivilegeVerdict(False, "invalid_candidate")
    actor = candidate.get("actor")
    is_fork = candidate.get("is_fork")
    if not _is_token(actor) or type(is_fork) is not bool:
        return PrivilegeVerdict(False, "invalid_candidate")
    assert isinstance(actor, str)

    if not isinstance(receipt, Mapping) or not (
        set(receipt.keys()) <= _DECISION_ALLOWED_KEYS
    ):
        return PrivilegeVerdict(False, "invalid_decision")
    executor_trust = receipt.get("executor_trust")
    if type(executor_trust) is not str or executor_trust not in VALID_EXECUTOR_TRUSTS:
        return PrivilegeVerdict(False, "invalid_executor_trust")

    if executor_trust == LOCAL_OWNER_EXECUTOR_TRUST:
        if is_fork or actor not in owner_actors:
            return PrivilegeVerdict(False, "non_owner_local_privileged_forbidden")
        if not (
            receipt.get("lane_capabilities_dropped") is True
            and receipt.get("sandbox_probe_passed") is True
            and receipt.get("staged_without_git") is True
        ):
            return PrivilegeVerdict(False, "privileged_lane_unqualified")

    return PrivilegeVerdict(True, "privilege_boundary_verified")


def _validate_candidate(candidate: Mapping[str, object]) -> dict[str, object] | None:
    if not isinstance(candidate, Mapping):
        return None
    keys = set(candidate.keys())
    if not (_CANDIDATE_REQUIRED_KEYS <= keys <= _CANDIDATE_ALLOWED_KEYS):
        return None
    if "schema_version" in candidate and not (
        type(candidate["schema_version"]) is int
        and candidate["schema_version"] == SCHEMA_VERSION
    ):
        return None
    for bool_key in ("local_ownership_settled", "local_unavailable"):
        if bool_key in candidate and type(candidate[bool_key]) is not bool:
            return None

    repository = candidate["repository"]
    target_ref = candidate["target_ref"]
    actor = candidate["actor"]
    is_fork = candidate["is_fork"]
    predecessor = candidate["predecessor_commit"]
    head = candidate["head_commit"]
    tested = candidate["tested_commit"]
    tree = candidate["tested_tree"]
    parents = _parse_ordered_parents(candidate["ordered_parents"])
    binding = _parse_authority_binding(candidate["authority_binding"])
    attempt = candidate["current_attempt"]

    if (
        not _is_repository(repository)
        or not _is_token(target_ref)
        or not _is_token(actor)
        or type(is_fork) is not bool
        or not all(_is_oid(oid) for oid in (predecessor, head, tested, tree))
        or parents is None
        or binding is None
        or not _is_positive_int(attempt)
    ):
        return None
    assert (
        isinstance(predecessor, str)
        and isinstance(head, str)
        and isinstance(tested, str)
        and isinstance(tree, str)
    )
    if len({len(oid) for oid in (predecessor, head, tested, tree, *parents)}) != 1:
        return None

    return {
        "repository": repository,
        "target_ref": target_ref,
        "actor": actor,
        "is_fork": is_fork,
        "predecessor_commit": predecessor,
        "head_commit": head,
        "tested_commit": tested,
        "tested_tree": tree,
        "ordered_parents": parents,
        "authority_binding": binding,
        "current_attempt": attempt,
    }


def _resolve_rollback(
    policy: Mapping[str, object],
    env: Mapping[str, object] | None,
) -> GateEvaluation | None:
    effective_env: Mapping[str, object] = os.environ if env is None else env
    if not isinstance(effective_env, Mapping):
        return GateEvaluation("refused", "invalid_rollback_toggle")
    env_toggle = _parse_toggle(effective_env.get(ROLLBACK_ENV_VAR))
    if env_toggle is None:
        return GateEvaluation("refused", "invalid_rollback_toggle")
    policy_toggle = (
        _parse_toggle(policy.get(ROLLBACK_ENV_VAR))
        if isinstance(policy, Mapping)
        else False
    )
    if policy_toggle is None:
        return GateEvaluation("refused", "invalid_rollback_toggle")
    if env_toggle or policy_toggle:
        return GateEvaluation("cold_hosted_rollback", "cutover_disabled_by_operator")
    return None


def _ownership_is_settled(
    candidate: Mapping[str, object],
    decision: Mapping[str, object] | None,
) -> bool:
    has_flag = False
    if "local_ownership_settled" in candidate:
        has_flag = True
        if candidate["local_ownership_settled"] is not True:
            return False
    if decision is not None and "local_ownership_settled" in decision:
        has_flag = True
        if decision["local_ownership_settled"] is not True:
            return False
    return has_flag


def _producer_is_trusted(
    trusted_producers: Mapping[str, int | None],
    decision: Mapping[str, object],
) -> bool:
    producer_id = decision.get("producer_id")
    if type(producer_id) is not str or producer_id not in trusted_producers:
        return False
    expected_app_id = trusted_producers[producer_id]
    actual_app_id = decision.get("producer_app_id")
    if expected_app_id is None:
        return actual_app_id is None
    return type(actual_app_id) is int and actual_app_id == expected_app_id


def evaluate_cutover_gate(
    policy: Mapping[str, object],
    candidate: Mapping[str, object],
    decision: Mapping[str, object] | None = None,
    *,
    env: Mapping[str, object] | None = None,
) -> GateEvaluation:
    """Evaluate the ``test (3.14)`` thin-wrapper cutover gate fail-closed."""
    rollback = _resolve_rollback(policy, env)
    if rollback is not None:
        return rollback

    if not isinstance(policy, Mapping):
        return GateEvaluation("refused", "invalid_policy")
    policy_keys = set(policy.keys())
    if not (_POLICY_REQUIRED_KEYS <= policy_keys <= _POLICY_ALLOWED_KEYS):
        return GateEvaluation("refused", "invalid_policy")
    if "required_context" in policy and policy["required_context"] != REQUIRED_CHECK_CONTEXT:
        return GateEvaluation("refused", "invalid_policy")
    if "schema_version" in policy and not (
        type(policy["schema_version"]) is int
        and policy["schema_version"] == SCHEMA_VERSION
    ):
        return GateEvaluation("refused", "invalid_policy")
    if not _check_credential_isolation(policy):
        return GateEvaluation("refused", "credential_isolation_violation")

    owner_actors = _parse_string_collection(policy.get("owner_actors"))
    trusted_producers = _parse_trusted_producers(policy.get("trusted_producers"))
    required_checks = _parse_string_collection(
        policy.get("required_checks"), allow_spaces=True
    )
    if owner_actors is None or trusted_producers is None or required_checks is None:
        return GateEvaluation("refused", "invalid_policy")

    parsed_candidate = _validate_candidate(candidate)
    if parsed_candidate is None:
        return GateEvaluation("refused", "invalid_candidate")

    is_owner_same_repo = (
        parsed_candidate["is_fork"] is False
        and parsed_candidate["actor"] in owner_actors
    )

    if not is_owner_same_repo:
        if decision is None:
            return GateEvaluation("hosted_dagger_fallback", "non_owner_requires_hosted")
        if not isinstance(decision, Mapping) or not (
            set(decision.keys()) <= _DECISION_ALLOWED_KEYS
        ):
            return GateEvaluation("refused", "invalid_decision")
        if decision.get("executor_trust") == LOCAL_OWNER_EXECUTOR_TRUST:
            return GateEvaluation("refused", "non_owner_local_privileged_forbidden")

    if decision is None:
        if _ownership_is_settled(candidate, None):
            return GateEvaluation(
                "hosted_dagger_fallback",
                "local_unavailable_ownership_settled",
            )
        return GateEvaluation("refused", "ownership_unsettled")

    if not isinstance(decision, Mapping) or not (
        set(decision.keys()) <= _DECISION_ALLOWED_KEYS
    ):
        return GateEvaluation("refused", "invalid_decision")
    if "schema_version" in decision and not (
        type(decision["schema_version"]) is int
        and decision["schema_version"] == SCHEMA_VERSION
    ):
        return GateEvaluation("refused", "invalid_decision")
    for bool_key in ("local_ownership_settled", "local_unavailable"):
        if bool_key in decision and type(decision[bool_key]) is not bool:
            return GateEvaluation("refused", "invalid_decision")

    # Never shop for a passing verdict on hosted runners after a genuine failure.
    checks_raw = decision.get("checks")
    if decision.get("status") == "failed" or (
        isinstance(checks_raw, Mapping)
        and any(checks_raw.get(name) == "failed" for name in required_checks)
    ):
        return GateEvaluation("refused", "check_failed")

    if (
        candidate.get("local_unavailable") is True
        or decision.get("local_unavailable") is True
    ):
        if _ownership_is_settled(candidate, decision):
            return GateEvaluation(
                "hosted_dagger_fallback",
                "local_unavailable_ownership_settled",
            )
        return GateEvaluation("refused", "ownership_unsettled")

    if not _producer_is_trusted(trusted_producers, decision):
        return GateEvaluation("refused", "untrusted_producer")

    privilege = verify_privilege_boundary(policy, candidate, decision)
    if not privilege.ok:
        return GateEvaluation("refused", privilege.reason)

    if decision.get("repository") != parsed_candidate["repository"]:
        return GateEvaluation("refused", "repository_mismatch")
    if decision.get("target_ref") != parsed_candidate["target_ref"]:
        return GateEvaluation("refused", "target_ref_mismatch")
    if decision.get("predecessor_commit") != parsed_candidate["predecessor_commit"]:
        return GateEvaluation("refused", "predecessor_mismatch")
    if decision.get("head_commit") != parsed_candidate["head_commit"]:
        return GateEvaluation("refused", "head_commit_mismatch")
    if decision.get("tested_commit") != parsed_candidate["tested_commit"]:
        return GateEvaluation("refused", "tested_commit_mismatch")
    if decision.get("tested_tree") != parsed_candidate["tested_tree"]:
        return GateEvaluation("refused", "tested_tree_mismatch")

    decision_parents = _parse_ordered_parents(decision.get("ordered_parents"))
    if decision_parents != parsed_candidate["ordered_parents"]:
        return GateEvaluation("refused", "ordered_parents_mismatch")

    decision_binding = _parse_authority_binding(decision.get("authority_binding"))
    if decision_binding != parsed_candidate["authority_binding"]:
        return GateEvaluation("refused", "authority_binding_mismatch")

    decision_attempt = decision.get("current_attempt")
    if (
        type(decision_attempt) is not int
        or decision_attempt != parsed_candidate["current_attempt"]
    ):
        return GateEvaluation("refused", "stale_attempt")

    if decision.get("base_full_passed") is not True:
        return GateEvaluation("refused", "base_full_unqualified")
    if "base_full_commit" in decision and (
        not _is_oid(decision["base_full_commit"])
        or decision["base_full_commit"] != parsed_candidate["predecessor_commit"]
    ):
        return GateEvaluation("refused", "base_full_unqualified")

    if decision.get("status") != "passed" or not isinstance(checks_raw, Mapping):
        return GateEvaluation("refused", "obligation_missing")
    if not all(type(k) is str and type(v) is str for k, v in checks_raw.items()):
        return GateEvaluation("refused", "obligation_missing")
    for check_name in required_checks:
        if checks_raw.get(check_name) != "passed":
            return GateEvaluation("refused", "obligation_missing")

    return GateEvaluation("verified_dagger_decision", "all_obligations_verified")
