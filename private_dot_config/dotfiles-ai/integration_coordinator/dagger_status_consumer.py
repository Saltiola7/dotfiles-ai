"""Independent coordinator status consumer and single-writer fencing (Wave 3).

Pure standard-library implementation for ``DAGGER-CI-CUTOVER-005``
(slice ``dagger-ci-status-consumption``, context ``dbsctr_v3_lifecycle``):

- Independently verifies forge commit statuses carrying ``cv-decision:<64-hex>``
  against coordinator-derived candidate bindings, registered CI producer
  identity, ``continuous_validation.ci_decision_records`` (#530),
  ``continuous_validation.ci_status_publisher`` (#536), and
  ``integration_coordinator.dagger_ci_verifier`` (#532) without duplicating
  schemas or trusting bare ``"success"`` statuses.
- Enforces offline #452 frozen batch claim bindings (checkpoint digest,
  generation, position, full ``refs/...`` landing ref, exact pinned Git object
  with ordered parents ``[predecessor_commit, head_commit]`` across polls and
  restarts).
- Independently verifies current-base ``full`` qualification (INT-006), holding
  on any red base nightly until superseded by a newer passing ``full`` run on
  ``predecessor_commit``.
- Guards pre-merge native state (``pre_merge_recheck``) and settled hosted
  fallback without verdict-shopping (INT-031).
- Provides ``SingleWriterCoordinatorFence`` (INT-010) enforcing distinct OS
  identities, monotonic generation fencing, deterministic relocation and
  symmetric reverse recovery, uncertain-ownership queue holds, and read-only
  sanitized Swarm projection.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
import json
import re
from types import MappingProxyType
from typing import Any

from continuous_validation import ci_decision_records as cdr
from continuous_validation import ci_status_publisher as csp
from . import dagger_ci_verifier as dcv

SCHEMA_VERSION = 1
DECISION_MARKER_PREFIX = csp.DECISION_MARKER_PREFIX
VALID_CONSUMPTION_DISPOSITIONS: frozenset[str] = frozenset({"accepted", "held", "rejected"})
VALID_FENCE_STATES: frozenset[str] = frozenset(
    {"active", "draining", "fenced", "recovered_exclusive", "held_uncertain"}
)

_OID_RE = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")
_REPO_RE = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}/[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z"
)
_REF_RE = re.compile(r"refs/[A-Za-z0-9][A-Za-z0-9._/-]{0,250}\Z")
_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,127}\Z")
_CONTEXT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./ :-]{0,127}\Z")
_PRODUCER_KINDS: frozenset[str] = csp.PRODUCER_KINDS

_POLICY_REQUIRED_KEYS: frozenset[str] = frozenset(
    {
        "repository",
        "status_context",
        "producer_binding",
        "owner_actors",
        "ci_engine_user",
        "publisher_user",
        "coordinator_user",
        "permitted_lanes",
        "policy_digest",
    }
)
_POLICY_ALLOWED_KEYS: frozenset[str] = _POLICY_REQUIRED_KEYS | frozenset(
    {
        "schema_version",
        "required_context",
        "trusted_execution_producers",
        "base_full_check_id",
        "expected_platform",
        "hosted_platform",
        "required_checks",
        dcv.ROLLBACK_ENV_VAR,
    }
)

_CANDIDATE_REQUIRED_KEYS: frozenset[str] = frozenset(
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
        "required_checks",
    }
)
_CANDIDATE_ALLOWED_KEYS: frozenset[str] = _CANDIDATE_REQUIRED_KEYS | frozenset(
    {
        "actor",
        "is_fork",
        "current_attempt",
        "min_attempts",
        "check_contexts",
        "expected_definition_digests",
        "base_full_check_id",
        "frozen_claim",
        "local_unavailable",
        "local_ownership_settled",
        "trusted_executor_trusts",
        "expected_platform",
    }
)

_FROZEN_CLAIM_REQUIRED_KEYS: frozenset[str] = frozenset(
    {
        "claim_digest",
        "generation",
        "position",
        "landing_ref",
        "base",
        "head",
        "tested_oid",
        "tested_tree",
        "tested_parents",
    }
)

_RECHECK_SNAPSHOT_REQUIRED: frozenset[str] = frozenset({"predecessor_commit", "head_commit"})
_RECHECK_SNAPSHOT_ALLOWED: frozenset[str] = _RECHECK_SNAPSHOT_REQUIRED | frozenset(
    {"target_ref", "tested_commit", "decision_digest", "reservation_id", "writer_generation"}
)
_RECHECK_LIVE_REQUIRED: frozenset[str] = frozenset(
    {"live_base", "live_head", "native_protections_valid", "active_reservation_matches"}
)
_RECHECK_LIVE_ALLOWED: frozenset[str] = _RECHECK_LIVE_REQUIRED | frozenset(
    {
        "live_target_ref",
        "live_decision_digest",
        "live_reservation_id",
        "live_writer_generation",
        "required_context_producer_valid",
        "native_checks_passing",
    }
)

_HELD_DECISION_REASONS: frozenset[str] = frozenset(
    {
        "obligation_missing",
        "execution_missing",
        "proof_missing",
        "base_full_unqualified",
    }
)


def _canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _is_oid(value: object) -> bool:
    return type(value) is str and _OID_RE.fullmatch(value) is not None and set(value) != {"0"}


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST_RE.fullmatch(value) is not None


def _is_ref(value: object) -> bool:
    return (
        type(value) is str
        and ".." not in value
        and "//" not in value
        and not value.endswith(("/", ".", ".lock"))
        and _REF_RE.fullmatch(value) is not None
    )


def _is_token(value: object) -> bool:
    return type(value) is str and ".." not in value and _TOKEN_RE.fullmatch(value) is not None


def _is_repo(value: object) -> bool:
    return type(value) is str and ".." not in value and _REPO_RE.fullmatch(value) is not None


def _is_pos_int(value: object) -> bool:
    return type(value) is int and 1 <= value <= dcv.MAX_INTEGER


def _is_nonneg_int(value: object) -> bool:
    return type(value) is int and 0 <= value <= dcv.MAX_INTEGER


# ---------------------------------------------------------------------------
# Closed Result Dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StatusConsumptionVerdict:
    """Closed fail-closed verdict from independent coordinator verification."""

    disposition: str
    ok: bool
    reason: str
    decision_digest: str | None = None
    base_full_execution_digest: str | None = None
    verified_obligations: Mapping[str, Mapping[str, str | None]] = MappingProxyType({})
    status_commit: str | None = None
    status_context: str | None = None
    used_hosted_fallback: bool = False

    def __post_init__(self) -> None:
        if self.disposition not in VALID_CONSUMPTION_DISPOSITIONS:
            raise ValueError("invalid_disposition")
        if type(self.ok) is not bool or self.ok != (self.disposition == "accepted"):
            raise ValueError("invalid_ok")
        if type(self.reason) is not str or not self.reason:
            raise ValueError("invalid_reason")
        frozen_obs = MappingProxyType(
            {k: MappingProxyType(dict(v)) for k, v in self.verified_obligations.items()}
        )
        object.__setattr__(self, "verified_obligations", frozen_obs)

    def to_dict(self) -> dict[str, Any]:
        return {
            "disposition": self.disposition,
            "ok": self.ok,
            "reason": self.reason,
            "decision_digest": self.decision_digest,
            "base_full_execution_digest": self.base_full_execution_digest,
            "verified_obligations": {
                k: dict(v) for k, v in self.verified_obligations.items()
            },
            "status_commit": self.status_commit,
            "status_context": self.status_context,
            "used_hosted_fallback": self.used_hosted_fallback,
        }

    def to_json(self) -> str:
        return _canonical_json(self.to_dict())


@dataclass(frozen=True, slots=True)
class PreMergeRecheckVerdict:
    """Guard result immediately before using the coordinator's merge reservation."""

    ok: bool
    disposition: str
    reason: str

    def __post_init__(self) -> None:
        if type(self.ok) is not bool:
            raise ValueError("invalid_ok")
        expected = "proceed" if self.ok else "hold"
        if self.disposition != expected:
            raise ValueError("invalid_disposition")
        if type(self.reason) is not str or not self.reason:
            raise ValueError("invalid_reason")

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "disposition": self.disposition, "reason": self.reason}

    def to_json(self) -> str:
        return _canonical_json(self.to_dict())


@dataclass(frozen=True, slots=True)
class ClaimContinuityVerdict:
    """Result of checking offline #452 pinned Git object continuity across polls."""

    ok: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "reason": self.reason}


@dataclass(frozen=True, slots=True)
class FenceTransitionResult:
    """Deterministic result from ``SingleWriterCoordinatorFence`` operations."""

    ok: bool
    state: str
    reason: str
    writer_generation: int
    active_writer_id: str
    accepting_reservations: bool
    fence_token: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "state": self.state,
            "reason": self.reason,
            "writer_generation": self.writer_generation,
            "active_writer_id": self.active_writer_id,
            "accepting_reservations": self.accepting_reservations,
            "fence_token": self.fence_token,
        }

    def to_json(self) -> str:
        return _canonical_json(self.to_dict())


@dataclass(frozen=True, slots=True)
class SwarmReadOnlyProjection:
    """Sanitized read-only Swarm projection with zero mutation/merge authority."""

    status: str
    scope: str
    age_seconds: int
    blockers: tuple[str, ...]
    can_enqueue: bool = False
    can_publish_status: bool = False
    can_merge: bool = False

    def __post_init__(self) -> None:
        if self.status not in VALID_FENCE_STATES:
            raise ValueError("invalid_swarm_status")
        if not isinstance(self.scope, str) or not self.scope:
            raise ValueError("invalid_swarm_scope")
        if not _is_nonneg_int(self.age_seconds):
            raise ValueError("invalid_age_seconds")
        if self.can_enqueue is not False or self.can_publish_status is not False or self.can_merge is not False:
            raise ValueError("swarm_must_be_read_only")

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "scope": self.scope,
            "age_seconds": self.age_seconds,
            "blockers": list(self.blockers),
            "can_enqueue": False,
            "can_publish_status": False,
            "can_merge": False,
        }

    def to_json(self) -> str:
        return _canonical_json(self.to_dict())


# ---------------------------------------------------------------------------
# Internal Policy, Candidate, Claim, Status, and Base-Health Parsers
# ---------------------------------------------------------------------------


def _parse_producer_binding(raw: object) -> csp.ProducerBinding | None:
    if isinstance(raw, csp.ProducerBinding):
        if raw.kind not in _PRODUCER_KINDS or not _is_token(raw.producer_id):
            return None
        if raw.app_id is not None and not _is_pos_int(raw.app_id):
            return None
        return raw
    if not isinstance(raw, Mapping):
        return None
    keys = set(raw.keys())
    if not ({"kind", "producer_id"} <= keys <= {"kind", "producer_id", "app_id"}):
        return None
    kind = raw["kind"]
    producer_id = raw["producer_id"]
    app_id = raw.get("app_id")
    if (
        type(kind) is not str
        or kind not in _PRODUCER_KINDS
        or not _is_token(producer_id)
        or (app_id is not None and not _is_pos_int(app_id))
    ):
        return None
    assert isinstance(producer_id, str)
    assert app_id is None or type(app_id) is int
    return csp.ProducerBinding(kind=kind, producer_id=producer_id, app_id=app_id)


def _parse_policy(policy: object) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(policy, Mapping):
        return None, "invalid_policy"
    keys = set(policy.keys())
    if not (_POLICY_REQUIRED_KEYS <= keys <= _POLICY_ALLOWED_KEYS):
        return None, "invalid_policy"
    if "schema_version" in policy and (
        type(policy["schema_version"]) is not int or policy["schema_version"] != SCHEMA_VERSION
    ):
        return None, "invalid_policy"

    ci_user = policy["ci_engine_user"]
    pub_user = policy["publisher_user"]
    coord_user = policy["coordinator_user"]
    if not (_is_token(ci_user) and _is_token(pub_user) and _is_token(coord_user)):
        return None, "credential_isolation_violation"
    if len({ci_user, pub_user, coord_user}) != 3:
        return None, "credential_isolation_violation"

    repo = policy["repository"]
    status_context = policy["status_context"]
    policy_digest = policy["policy_digest"]
    required_context = policy.get("required_context", dcv.REQUIRED_CHECK_CONTEXT)
    base_full_check_id = policy.get("base_full_check_id", csp.DEFAULT_BASE_FULL_CHECK_ID)
    if (
        not _is_repo(repo)
        or type(status_context) is not str
        or _CONTEXT_RE.fullmatch(status_context) is None
        or not _is_digest(policy_digest)
        or required_context != dcv.REQUIRED_CHECK_CONTEXT
        or not _is_token(base_full_check_id)
    ):
        return None, "invalid_policy"

    pb = _parse_producer_binding(policy["producer_binding"])
    if pb is None:
        return None, "invalid_policy"

    raw_actors = policy["owner_actors"]
    if isinstance(raw_actors, (str, bytes)) or not isinstance(raw_actors, (list, tuple, set, frozenset)):
        return None, "invalid_policy"
    owner_actors = tuple(a for a in raw_actors if _is_token(a))
    if not owner_actors or len(owner_actors) != len(raw_actors):
        return None, "invalid_policy"

    raw_lanes = policy["permitted_lanes"]
    if isinstance(raw_lanes, (str, bytes)) or not isinstance(raw_lanes, (list, tuple, set, frozenset)):
        return None, "invalid_policy"
    permitted_lanes = frozenset(
        lane for lane in raw_lanes if type(lane) is str and lane in cdr.EXECUTOR_TRUST_LEVELS
    )
    if not permitted_lanes or len(permitted_lanes) != len(set(raw_lanes)):
        return None, "invalid_policy"

    raw_trusted = policy.get("trusted_execution_producers")
    if raw_trusted is None:
        trusted_exec = frozenset({pb.producer_id})
    else:
        if isinstance(raw_trusted, (str, bytes)) or not isinstance(
            raw_trusted, (list, tuple, set, frozenset)
        ):
            return None, "invalid_policy"
        if not raw_trusted or not all(_is_token(p) for p in raw_trusted):
            return None, "invalid_policy"
        trusted_exec = frozenset(raw_trusted) | {pb.producer_id}

    expected_platform = policy.get("expected_platform")
    if expected_platform is not None and (
        type(expected_platform) is not str or expected_platform not in cdr.PLATFORMS
    ):
        return None, "invalid_policy"
    hosted_platform = policy.get("hosted_platform")
    if hosted_platform is not None and (
        type(hosted_platform) is not str or hosted_platform not in cdr.PLATFORMS
    ):
        return None, "invalid_policy"

    parsed: dict[str, Any] = {
        "repository": repo,
        "status_context": status_context,
        "required_context": required_context,
        "producer_binding": pb,
        "trusted_execution_producers": trusted_exec,
        "owner_actors": owner_actors,
        "ci_engine_user": ci_user,
        "publisher_user": pub_user,
        "coordinator_user": coord_user,
        "permitted_lanes": permitted_lanes,
        "policy_digest": policy_digest,
        "base_full_check_id": base_full_check_id,
        "expected_platform": expected_platform,
        "hosted_platform": hosted_platform,
    }
    if dcv.ROLLBACK_ENV_VAR in policy:
        parsed[dcv.ROLLBACK_ENV_VAR] = policy[dcv.ROLLBACK_ENV_VAR]
    return parsed, None


def _parse_frozen_claim(raw: object) -> dict[str, Any] | None:
    if not isinstance(raw, Mapping) or set(raw.keys()) != _FROZEN_CLAIM_REQUIRED_KEYS:
        return None
    claim_digest = raw["claim_digest"]
    generation = raw["generation"]
    position = raw["position"]
    landing_ref = raw["landing_ref"]
    base = raw["base"]
    head = raw["head"]
    tested_oid = raw["tested_oid"]
    tested_tree = raw["tested_tree"]
    tested_parents = raw["tested_parents"]
    if (
        not _is_digest(claim_digest)
        or not _is_pos_int(generation)
        or not _is_nonneg_int(position)
        or not _is_ref(landing_ref)
        or not _is_oid(base)
        or not _is_oid(head)
        or not _is_oid(tested_oid)
        or not _is_oid(tested_tree)
        or not isinstance(tested_parents, (list, tuple))
        or len(tested_parents) != 2
        or not all(_is_oid(p) for p in tested_parents)
    ):
        return None
    return {
        "claim_digest": claim_digest,
        "generation": generation,
        "position": position,
        "landing_ref": landing_ref,
        "base": base,
        "head": head,
        "tested_oid": tested_oid,
        "tested_tree": tested_tree,
        "tested_parents": (tested_parents[0], tested_parents[1]),
    }


def _parse_candidate(
    candidate: object, parsed_policy: Mapping[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(candidate, Mapping):
        return None, "invalid_candidate"
    keys = set(candidate.keys())
    if not (_CANDIDATE_REQUIRED_KEYS <= keys <= _CANDIDATE_ALLOWED_KEYS):
        return None, "invalid_candidate"

    repo = candidate["repository"]
    target_ref = candidate["target_ref"]
    predecessor = candidate["predecessor_commit"]
    head = candidate["head_commit"]
    tested = candidate["tested_commit"]
    tree = candidate["tested_tree"]
    raw_parents = candidate["ordered_parents"]
    raw_binding = candidate["authority_binding"]
    policy_digest = candidate["policy_digest"]
    plan_digest = candidate["plan_digest"]
    raw_checks = candidate["required_checks"]

    if not _is_repo(repo) or repo != parsed_policy["repository"]:
        return None, "repository_mismatch"
    if not _is_ref(target_ref):
        return None, "invalid_candidate"
    if not (_is_oid(predecessor) and _is_oid(head) and _is_oid(tested) and _is_oid(tree)):
        return None, "invalid_candidate"
    if not (_is_digest(policy_digest) and _is_digest(plan_digest)):
        return None, "invalid_candidate"
    if policy_digest != parsed_policy["policy_digest"]:
        return None, "policy_mismatch"

    if (
        not isinstance(raw_parents, (list, tuple))
        or len(raw_parents) != 2
        or not all(_is_oid(p) for p in raw_parents)
    ):
        return None, "parent_mismatch"
    ordered_parents = (raw_parents[0], raw_parents[1])
    if ordered_parents != (predecessor, head):
        return None, "parent_mismatch"

    if (
        not isinstance(raw_binding, Mapping)
        or set(raw_binding.keys()) != {"kind", "id", "generation"}
        or raw_binding["kind"] not in cdr.AUTHORITY_KINDS
        or not _is_token(raw_binding["id"])
        or not _is_pos_int(raw_binding["generation"])
    ):
        return None, "invalid_candidate"
    authority_binding = {
        "kind": raw_binding["kind"],
        "id": raw_binding["id"],
        "generation": raw_binding["generation"],
    }

    if isinstance(raw_checks, (str, bytes)) or not isinstance(raw_checks, (list, tuple)) or not raw_checks:
        return None, "invalid_candidate"
    seen_checks: set[str] = set()
    req_checks: list[str] = []
    for item in raw_checks:
        if not _is_token(item):
            return None, "invalid_candidate"
        assert isinstance(item, str)
        if item in seen_checks:
            return None, "obligation_duplicate"
        seen_checks.add(item)
        req_checks.append(item)

    actor = candidate.get("actor")
    if actor is not None and not _is_token(actor):
        return None, "invalid_candidate"
    is_fork = candidate.get("is_fork", False)
    if type(is_fork) is not bool:
        return None, "invalid_candidate"

    current_attempt = candidate.get("current_attempt", 1)
    if not _is_pos_int(current_attempt):
        return None, "invalid_candidate"

    min_attempts: dict[str, int] = {cid: current_attempt for cid in req_checks}
    if "min_attempts" in candidate:
        raw_min = candidate["min_attempts"]
        if not isinstance(raw_min, Mapping):
            return None, "invalid_candidate"
        for k, v in raw_min.items():
            if not _is_token(k) or not _is_pos_int(v):
                return None, "invalid_candidate"
            assert isinstance(k, str) and type(v) is int
            min_attempts[k] = max(min_attempts.get(k, 1), v)

    check_contexts: dict[str, Any] = {}
    if "check_contexts" in candidate:
        raw_ctx = candidate["check_contexts"]
        if not isinstance(raw_ctx, Mapping):
            return None, "invalid_candidate"
        for k, v in raw_ctx.items():
            if not _is_token(k) or not isinstance(v, Mapping):
                return None, "invalid_candidate"
            assert isinstance(k, str)
            check_contexts[k] = dict(v)

    expected_defs: dict[str, str] = {}
    if "expected_definition_digests" in candidate:
        raw_defs = candidate["expected_definition_digests"]
        if not isinstance(raw_defs, Mapping):
            return None, "invalid_candidate"
        for k, v in raw_defs.items():
            if not _is_token(k) or not _is_digest(v):
                return None, "invalid_candidate"
            assert isinstance(k, str) and isinstance(v, str)
            expected_defs[k] = v

    base_full_check_id = candidate.get("base_full_check_id", parsed_policy["base_full_check_id"])
    if not _is_token(base_full_check_id):
        return None, "invalid_candidate"

    local_unavailable = candidate.get("local_unavailable", False)
    if type(local_unavailable) is not bool:
        return None, "invalid_candidate"
    local_ownership_settled = candidate.get("local_ownership_settled")
    if local_ownership_settled is not None and type(local_ownership_settled) is not bool:
        return None, "invalid_candidate"

    trusted_trusts: frozenset[str] = parsed_policy["permitted_lanes"]
    if "trusted_executor_trusts" in candidate:
        raw_tt = candidate["trusted_executor_trusts"]
        if isinstance(raw_tt, (str, bytes)) or not isinstance(raw_tt, (list, tuple, set, frozenset)):
            return None, "invalid_candidate"
        if not raw_tt or not all(
            type(t) is str and t in cdr.EXECUTOR_TRUST_LEVELS for t in raw_tt
        ):
            return None, "invalid_candidate"
        trusted_trusts = frozenset(raw_tt) & parsed_policy["permitted_lanes"]
        if not trusted_trusts:
            return None, "executor_trust_mismatch"

    expected_platform = candidate.get("expected_platform", parsed_policy["expected_platform"])
    if expected_platform is not None and (
        type(expected_platform) is not str or expected_platform not in cdr.PLATFORMS
    ):
        return None, "invalid_candidate"

    frozen_claim: dict[str, Any] | None = None
    if "frozen_claim" in candidate and candidate["frozen_claim"] is not None:
        frozen_claim = _parse_frozen_claim(candidate["frozen_claim"])
        if frozen_claim is None:
            return None, "claim_binding_mismatch"

    return {
        "repository": repo,
        "target_ref": target_ref,
        "actor": actor,
        "is_fork": is_fork,
        "predecessor_commit": predecessor,
        "head_commit": head,
        "tested_commit": tested,
        "tested_tree": tree,
        "ordered_parents": ordered_parents,
        "authority_binding": authority_binding,
        "policy_digest": policy_digest,
        "plan_digest": plan_digest,
        "required_checks": tuple(req_checks),
        "current_attempt": current_attempt,
        "min_attempts": min_attempts,
        "check_contexts": check_contexts,
        "expected_definition_digests": expected_defs,
        "base_full_check_id": base_full_check_id,
        "frozen_claim": frozen_claim,
        "local_unavailable": local_unavailable,
        "local_ownership_settled": local_ownership_settled,
        "trusted_executor_trusts": trusted_trusts,
        "expected_platform": expected_platform,
    }, None


def _normalize_commit_status(raw: object) -> csp.CommitStatusRecord | None:
    if isinstance(raw, csp.CommitStatusRecord):
        return raw
    if not isinstance(raw, Mapping):
        return None
    context = raw.get("context")
    state = raw.get("state")
    producer_id = raw.get("producer_id")
    app_id = raw.get("app_id")
    description = raw.get("description", "")
    decision_digest = raw.get("decision_digest")
    if (
        type(context) is not str
        or type(state) is not str
        or type(producer_id) is not str
        or type(description) is not str
        or (app_id is not None and type(app_id) is not int)
        or (decision_digest is not None and type(decision_digest) is not str)
    ):
        return None
    return csp.CommitStatusRecord(
        context=context,
        state=state,
        producer_id=producer_id,
        app_id=app_id,
        decision_digest=decision_digest,
        description=description,
    )


def _verify_frozen_claim_binding(
    *,
    cand: Mapping[str, Any],
    decision: cdr.FreshDecision,
    effective_status_commit: str,
    claim_qualification: Mapping[str, Any] | None,
) -> str | None:
    """Enforce #452 offline frozen batch claim binding and exact pinned Git object."""
    cand_kind = cand["authority_binding"]["kind"]
    dec_kind = decision.authority_binding["kind"]
    frozen_claim = cand["frozen_claim"]

    if cand_kind != "claim" or dec_kind != "claim" or frozen_claim is None:
        return "claim_binding_mismatch"

    if frozen_claim["landing_ref"] != cand["target_ref"] or decision.target_ref != frozen_claim["landing_ref"]:
        return "claim_binding_mismatch"
    if (
        frozen_claim["generation"] != cand["authority_binding"]["generation"]
        or decision.authority_binding["generation"] != frozen_claim["generation"]
    ):
        return "claim_binding_mismatch"
    if frozen_claim["base"] != cand["predecessor_commit"] or frozen_claim["head"] != cand["head_commit"]:
        return "claim_binding_mismatch"

    claim_digest: str = frozen_claim["claim_digest"]
    position: int = frozen_claim["position"]
    expected_ids = {claim_digest, f"{claim_digest}:{position}"}
    if (
        cand["authority_binding"]["id"] not in expected_ids
        or decision.authority_binding["id"] != cand["authority_binding"]["id"]
    ):
        return "claim_binding_mismatch"

    expected_parents = (cand["predecessor_commit"], cand["head_commit"])
    if frozen_claim["tested_parents"] != expected_parents or decision.ordered_parents != expected_parents:
        return "parent_mismatch"

    pinned_oid: str = frozen_claim["tested_oid"]
    if (
        cand["tested_commit"] != pinned_oid
        or decision.tested_commit != pinned_oid
        or effective_status_commit != pinned_oid
        or cand["tested_tree"] != frozen_claim["tested_tree"]
        or decision.tested_tree != frozen_claim["tested_tree"]
    ):
        return "tested_object_mismatch"

    if claim_qualification is not None:
        if not isinstance(claim_qualification, Mapping):
            return "claim_binding_mismatch"
        if (
            claim_qualification.get("claim_digest") != claim_digest
            or claim_qualification.get("generation") != frozen_claim["generation"]
            or claim_qualification.get("position") != position
            or claim_qualification.get("landing_ref") != frozen_claim["landing_ref"]
            or claim_qualification.get("base") != frozen_claim["base"]
            or claim_qualification.get("head") != frozen_claim["head"]
        ):
            return "claim_binding_mismatch"
        if claim_qualification.get("tested_oid") != pinned_oid:
            return "tested_object_mismatch"
        qual_parents = claim_qualification.get("tested_parents")
        if not isinstance(qual_parents, (list, tuple)) or tuple(qual_parents) != expected_parents:
            return "parent_mismatch"

    return None


def verify_pinned_claim_continuity(
    prior_claim: Mapping[str, Any], current_claim: Mapping[str, Any]
) -> ClaimContinuityVerdict:
    """Verify an offline #452 frozen claim keeps the exact pinned Git object across polls/restarts."""
    prior = _parse_frozen_claim(prior_claim)
    current = _parse_frozen_claim(current_claim)
    if prior is None or current is None:
        return ClaimContinuityVerdict(False, "claim_binding_mismatch")
    for field in ("claim_digest", "generation", "position", "landing_ref", "base", "head"):
        if prior[field] != current[field]:
            return ClaimContinuityVerdict(False, "claim_binding_mismatch")
    if prior["tested_parents"] != current["tested_parents"]:
        return ClaimContinuityVerdict(False, "parent_mismatch")
    if prior["tested_oid"] != current["tested_oid"] or prior["tested_tree"] != current["tested_tree"]:
        return ClaimContinuityVerdict(False, "tested_object_mismatch")
    return ClaimContinuityVerdict(True, "pinned_claim_continuous")


def _verify_current_base_full_health(
    *,
    repository: str,
    predecessor_commit: str,
    plan_digest: str,
    base_full_check_id: str,
    referenced_digest: str,
    trusted_producers: frozenset[str],
    allowed_trusts: frozenset[str],
    executions_by_digest: Mapping[str, cdr.ImmutableExecution | Mapping[str, Any]],
    base_full_history: Sequence[cdr.ImmutableExecution | Mapping[str, Any]] | None,
    execution_order: Sequence[str] | None,
) -> tuple[bool, str]:
    """Independently verify current-base ``full`` health on ``predecessor_commit`` (INT-006)."""
    ordered_records: list[tuple[int, str, cdr.ImmutableExecution]] = []
    if base_full_history is not None:
        for idx, raw in enumerate(base_full_history):
            try:
                rec = cdr.validate_immutable_execution(raw)
            except cdr.DecisionRefused:
                continue
            ordered_records.append((idx, rec.digest(), rec))
    else:
        seen: set[str] = set()
        seq = 0
        if execution_order is not None:
            for digest in execution_order:
                raw = executions_by_digest.get(digest)
                if raw is None:
                    continue
                try:
                    rec = cdr.validate_immutable_execution(raw)
                except cdr.DecisionRefused:
                    continue
                if rec.digest() == digest:
                    ordered_records.append((seq, digest, rec))
                    seen.add(digest)
                    seq += 1
        for digest, raw in executions_by_digest.items():
            if digest in seen:
                continue
            try:
                rec = cdr.validate_immutable_execution(raw)
            except cdr.DecisionRefused:
                continue
            if rec.digest() == digest:
                ordered_records.append((seq, digest, rec))
                seq += 1

    # Inspect the explicitly referenced base_full execution first.
    raw_ref = executions_by_digest.get(referenced_digest)
    if raw_ref is None:
        return False, "base_full_unqualified"
    try:
        ref_exec = cdr.validate_immutable_execution(raw_ref)
    except cdr.DecisionRefused:
        return False, "base_full_unqualified"
    if ref_exec.digest() != referenced_digest:
        return False, "digest_mismatch"
    if ref_exec.status == "failed":
        return False, "red_base_nightly"
    if (
        ref_exec.status != "passed"
        or ref_exec.repository != repository
        or ref_exec.source_commit != predecessor_commit
        or ref_exec.check_id != base_full_check_id
        or ref_exec.plan_digest != plan_digest
        or ref_exec.producer not in trusted_producers
        or ref_exec.executor_trust not in allowed_trusts
    ):
        return False, "base_full_unqualified"

    # Evaluate latest base full / nightly run on predecessor_commit.
    # Collapse retries per (run_id, job_id) by highest attempt, then order distinct
    # runs chronologically by observed sequence index.
    by_run: dict[tuple[str, str], tuple[int, int, str, cdr.ImmutableExecution]] = {}
    for seq_idx, digest, rec in ordered_records:
        if (
            rec.repository == repository
            and rec.check_id == base_full_check_id
            and rec.source_commit == predecessor_commit
            and rec.plan_digest == plan_digest
            and rec.producer in trusted_producers
            and rec.executor_trust in allowed_trusts
            and rec.status in {"passed", "failed"}
        ):
            run_key = (rec.run_id, rec.job_id)
            prev = by_run.get(run_key)
            if prev is None or (rec.attempt, seq_idx) >= (prev[0], prev[1]):
                by_run[run_key] = (rec.attempt, seq_idx, digest, rec)

    if not by_run:
        return False, "base_full_unqualified"

    ordered_runs = sorted(by_run.values(), key=lambda item: (item[1], item[0]))
    latest_exec = ordered_runs[-1][3]
    if latest_exec.status == "failed":
        return False, "red_base_nightly"

    # If a failed nightly occurred on predecessor_commit, ensure the decision
    # cites a passing full run at or after the last failure (never an older green).
    last_fail_pos = -1
    ref_pos = -1
    for pos, (_, _, digest, rec) in enumerate(ordered_runs):
        if rec.status == "failed":
            last_fail_pos = pos
        if digest == referenced_digest:
            ref_pos = pos
    if last_fail_pos >= 0 and (ref_pos < 0 or ref_pos < last_fail_pos):
        return False, "red_base_nightly"

    return True, "base_full_qualified"


def _has_prior_candidate_failure(
    *,
    cand: Mapping[str, Any],
    trusted_producers: frozenset[str],
    executions_by_digest: Mapping[str, cdr.ImmutableExecution | Mapping[str, Any]],
) -> bool:
    """Detect any prior failed trusted execution for this candidate (blocks verdict-shopping)."""
    required_set = set(cand["required_checks"])
    for key_digest, raw in executions_by_digest.items():
        try:
            rec = cdr.validate_immutable_execution(raw)
        except cdr.DecisionRefused:
            continue
        if rec.digest() != key_digest or rec.producer not in trusted_producers:
            continue
        if (
            rec.status == "failed"
            and rec.repository == cand["repository"]
            and rec.check_id in required_set
            and rec.source_commit == cand["tested_commit"]
            and rec.base_commit == cand["predecessor_commit"]
            and rec.tested_tree == cand["tested_tree"]
            and rec.plan_digest == cand["plan_digest"]
            and rec.attempt == cand["current_attempt"]
        ):
            return True
    return False


# ---------------------------------------------------------------------------
# Primary Independent Coordinator Status & Decision Consumer
# ---------------------------------------------------------------------------


def verify_candidate_status_consumption(
    *,
    policy: Mapping[str, Any],
    candidate: Mapping[str, Any],
    commit_statuses: Sequence[csp.CommitStatusRecord | Mapping[str, Any]],
    decisions_by_digest: Mapping[str, cdr.FreshDecision | Mapping[str, Any]],
    executions_by_digest: Mapping[str, cdr.ImmutableExecution | Mapping[str, Any]],
    proofs_by_digest: Mapping[str, cdr.EquivalenceProof | Mapping[str, Any]] | None = None,
    base_full_history: Sequence[cdr.ImmutableExecution | Mapping[str, Any]] | None = None,
    status_commit: str | None = None,
    allow_head_status_for_pr: bool = False,
    prior_decision_digest: str | None = None,
    execution_order: Sequence[str] | None = None,
    lane_proof: Mapping[str, Any] | None = None,
    claim_qualification: Mapping[str, Any] | None = None,
    env: Mapping[str, object] | None = None,
) -> StatusConsumptionVerdict:
    """Independently verify forge status + #453 decision against coordinator authority."""
    parsed_policy, policy_err = _parse_policy(policy)
    if parsed_policy is None:
        return StatusConsumptionVerdict("rejected", False, policy_err or "invalid_policy")

    parsed_cand, cand_err = _parse_candidate(candidate, parsed_policy)
    if parsed_cand is None:
        return StatusConsumptionVerdict("rejected", False, cand_err or "invalid_candidate")

    if not isinstance(decisions_by_digest, Mapping) or not isinstance(executions_by_digest, Mapping):
        return StatusConsumptionVerdict("rejected", False, "invalid_decision")
    if proofs_by_digest is not None and not isinstance(proofs_by_digest, Mapping):
        return StatusConsumptionVerdict("rejected", False, "invalid_decision")

    # 1. Verify status commit binding (offline #452 claims NEVER accept PR head status).
    effective_status_commit = (
        parsed_cand["tested_commit"] if status_commit is None else status_commit
    )
    if not _is_oid(effective_status_commit):
        return StatusConsumptionVerdict("rejected", False, "tested_object_mismatch")

    is_claim = parsed_cand["authority_binding"]["kind"] == "claim"
    if is_claim:
        if effective_status_commit != parsed_cand["tested_commit"]:
            return StatusConsumptionVerdict(
                "rejected",
                False,
                "tested_object_mismatch",
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )
    elif effective_status_commit != parsed_cand["tested_commit"]:
        if not (allow_head_status_for_pr and effective_status_commit == parsed_cand["head_commit"]):
            return StatusConsumptionVerdict(
                "rejected",
                False,
                "tested_object_mismatch",
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )

    # 2. Extract forge commit status for registered context & producer identity (Row 1).
    normalized_statuses: list[csp.CommitStatusRecord] = []
    for raw_st in commit_statuses:
        st = _normalize_commit_status(raw_st)
        if st is not None:
            normalized_statuses.append(st)

    context_statuses = [
        st for st in normalized_statuses if st.context == parsed_policy["status_context"]
    ]
    if not context_statuses:
        return StatusConsumptionVerdict(
            "held",
            False,
            "missing_forge_status",
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    producer_binding: csp.ProducerBinding = parsed_policy["producer_binding"]
    trusted_statuses = [st for st in context_statuses if producer_binding.matches_status(st)]
    if not trusted_statuses:
        return StatusConsumptionVerdict(
            "rejected",
            False,
            "wrong_producer",
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    latest_status = trusted_statuses[-1]
    if latest_status.state in {"failure", "error"}:
        return StatusConsumptionVerdict(
            "rejected",
            False,
            "check_failed",
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )
    if latest_status.state != "success":
        return StatusConsumptionVerdict(
            "held",
            False,
            "status_pending",
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    # Bare "success" status without a cv-decision:<64-hex> marker is NEVER trusted!
    extracted_digest = csp.extract_decision_digest(latest_status.description)
    if extracted_digest is None:
        return StatusConsumptionVerdict(
            "rejected",
            False,
            "bare_status_untrusted",
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )
    if (
        latest_status.decision_digest is not None
        and latest_status.decision_digest != extracted_digest
    ):
        return StatusConsumptionVerdict(
            "rejected",
            False,
            "decision_digest_mismatch",
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )
    status_decision_digest = extracted_digest

    # 3. Resolve FreshDecision and verify cryptographic record_digest match.
    raw_decision = decisions_by_digest.get(status_decision_digest)
    if raw_decision is None:
        return StatusConsumptionVerdict(
            "held",
            False,
            "decision_missing",
            decision_digest=status_decision_digest,
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    # Detect duplicate required_checks explicitly before closed-schema parse.
    if isinstance(raw_decision, Mapping):
        raw_dec_checks = raw_decision.get("required_checks")
        if isinstance(raw_dec_checks, (list, tuple)) and len(set(raw_dec_checks)) != len(raw_dec_checks):
            return StatusConsumptionVerdict(
                "rejected",
                False,
                "obligation_duplicate",
                decision_digest=status_decision_digest,
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )

    try:
        decision = cdr.validate_fresh_decision(raw_decision)
    except cdr.DecisionRefused as exc:
        return StatusConsumptionVerdict(
            "rejected",
            False,
            exc.reason,
            decision_digest=status_decision_digest,
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    if cdr.record_digest(decision) != status_decision_digest:
        return StatusConsumptionVerdict(
            "rejected",
            False,
            "decision_digest_mismatch",
            decision_digest=status_decision_digest,
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    # 4. Offline #452 frozen batch claim verification (Row 2).
    if is_claim or decision.authority_binding["kind"] == "claim" or parsed_cand["frozen_claim"] is not None:
        claim_err = _verify_frozen_claim_binding(
            cand=parsed_cand,
            decision=decision,
            effective_status_commit=effective_status_commit,
            claim_qualification=claim_qualification,
        )
        if claim_err is not None:
            return StatusConsumptionVerdict(
                "rejected",
                False,
                claim_err,
                decision_digest=status_decision_digest,
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )

    # 5. Invalidation on candidate movement at the same head (Row 4).
    moved_at_same_head = decision.head_commit == parsed_cand["head_commit"] and (
        decision.predecessor_commit != parsed_cand["predecessor_commit"]
        or decision.target_ref != parsed_cand["target_ref"]
        or dict(decision.authority_binding) != parsed_cand["authority_binding"]
        or decision.plan_digest != parsed_cand["plan_digest"]
    )
    if moved_at_same_head or (
        prior_decision_digest is not None
        and status_decision_digest == prior_decision_digest
        and (
            decision.predecessor_commit != parsed_cand["predecessor_commit"]
            or decision.target_ref != parsed_cand["target_ref"]
            or dict(decision.authority_binding) != parsed_cand["authority_binding"]
            or decision.plan_digest != parsed_cand["plan_digest"]
        )
    ):
        return StatusConsumptionVerdict(
            "held",
            False,
            "stale_candidate_decision",
            decision_digest=status_decision_digest,
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    # 6. Anti-verdict-shopping: a genuine prior failure on this candidate stays failed (Row 6).
    trusted_exec_producers: frozenset[str] = parsed_policy["trusted_execution_producers"]
    if _has_prior_candidate_failure(
        cand=parsed_cand,
        trusted_producers=trusted_exec_producers,
        executions_by_digest=executions_by_digest,
    ):
        return StatusConsumptionVerdict(
            "rejected",
            False,
            "check_failed",
            decision_digest=status_decision_digest,
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    # 7. Independent current-base full qualification & red nightly check (Row 3, INT-006).
    base_ok, base_reason = _verify_current_base_full_health(
        repository=parsed_cand["repository"],
        predecessor_commit=parsed_cand["predecessor_commit"],
        plan_digest=parsed_cand["plan_digest"],
        base_full_check_id=parsed_cand["base_full_check_id"],
        referenced_digest=decision.base_full_execution_digest,
        trusted_producers=trusted_exec_producers,
        allowed_trusts=parsed_policy["permitted_lanes"],
        executions_by_digest=executions_by_digest,
        base_full_history=base_full_history,
        execution_order=execution_order,
    )
    if not base_ok:
        disp = "rejected" if base_reason == "digest_mismatch" else "held"
        return StatusConsumptionVerdict(
            disp,
            False,
            base_reason,
            decision_digest=status_decision_digest,
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    # 8. Build coordinator check_contexts (injecting expected definition digests / platform).
    merged_contexts: dict[str, dict[str, Any]] = {
        cid: dict(ctx) for cid, ctx in parsed_cand["check_contexts"].items()
    }
    for cid, expected_def in parsed_cand["expected_definition_digests"].items():
        ctx = merged_contexts.setdefault(cid, {})
        if "definition_digest" in ctx and ctx["definition_digest"] != expected_def:
            return StatusConsumptionVerdict(
                "rejected",
                False,
                "definition_mismatch",
                decision_digest=status_decision_digest,
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )
        ctx["definition_digest"] = expected_def

    # 9. Complete #453 FreshDecision & EquivalenceProof verification via ci_decision_records.
    cdr_candidate: dict[str, Any] = {
        "repository": parsed_cand["repository"],
        "target_ref": parsed_cand["target_ref"],
        "predecessor_commit": parsed_cand["predecessor_commit"],
        "head_commit": parsed_cand["head_commit"],
        "tested_commit": parsed_cand["tested_commit"],
        "tested_tree": parsed_cand["tested_tree"],
        "ordered_parents": parsed_cand["ordered_parents"],
        "authority_binding": parsed_cand["authority_binding"],
        "policy_digest": parsed_cand["policy_digest"],
        "plan_digest": parsed_cand["plan_digest"],
        "required_checks": parsed_cand["required_checks"],
        "base_full_check_id": parsed_cand["base_full_check_id"],
        "trusted_executor_trusts": sorted(parsed_cand["trusted_executor_trusts"]),
        "min_attempts": parsed_cand["min_attempts"],
        "check_contexts": merged_contexts,
    }
    try:
        verified = cdr.verify_fresh_decision(
            decision,
            candidate=cdr_candidate,
            executions_by_digest=executions_by_digest,
            proofs_by_digest=proofs_by_digest,
            trusted_producers=trusted_exec_producers,
        )
    except cdr.DecisionRefused as exc:
        reason = exc.reason
        if reason == "execution_not_passed":
            reason = "check_failed"
        elif reason == "tested_commit_mismatch":
            reason = "tested_object_mismatch"
        disp = "held" if reason in _HELD_DECISION_REASONS else "rejected"
        return StatusConsumptionVerdict(
            disp,
            False,
            reason,
            decision_digest=status_decision_digest,
            status_commit=effective_status_commit,
            status_context=parsed_policy["status_context"],
        )

    # 10. Privilege boundary, hosted fallback ownership, platform, and cutover gate (#532, INT-031).
    actor = parsed_cand["actor"]
    is_fork = parsed_cand["is_fork"]
    owner_actors: tuple[str, ...] = parsed_policy["owner_actors"]
    is_owner_same_repo = (
        True if actor is None else ((not is_fork) and (actor in owner_actors))
    )
    used_hosted_fallback = False
    observed_trusts: set[str] = set()

    for cid in parsed_cand["required_checks"]:
        exec_digest = decision.obligations[cid]["execution_digest"]
        assert isinstance(exec_digest, str)
        exec_rec = cdr.validate_immutable_execution(executions_by_digest[exec_digest])
        observed_trusts.add(exec_rec.executor_trust)

        if (
            parsed_cand["expected_platform"] is not None
            and exec_rec.platform != parsed_cand["expected_platform"]
        ):
            return StatusConsumptionVerdict(
                "rejected",
                False,
                "platform_mismatch",
                decision_digest=status_decision_digest,
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )

        if exec_rec.executor_trust == dcv.HOSTED_EXECUTOR_TRUST:
            used_hosted_fallback = True
            if (
                parsed_policy["hosted_platform"] is not None
                and exec_rec.platform != parsed_policy["hosted_platform"]
            ):
                return StatusConsumptionVerdict(
                    "rejected",
                    False,
                    "hosted_fallback_unqualified",
                    decision_digest=status_decision_digest,
                    status_commit=effective_status_commit,
                    status_context=parsed_policy["status_context"],
                )
            if is_owner_same_repo and parsed_cand["local_ownership_settled"] is not True:
                return StatusConsumptionVerdict(
                    "held",
                    False,
                    "ownership_unsettled",
                    decision_digest=status_decision_digest,
                    status_commit=effective_status_commit,
                    status_context=parsed_policy["status_context"],
                )

    # Invoke #532 dagger_ci_verifier directly for privilege boundary + cutover gate parity.
    dcv_policy: dict[str, object] = {
        "schema_version": dcv.SCHEMA_VERSION,
        "owner_actors": list(owner_actors),
        "ci_engine_user": parsed_policy["ci_engine_user"],
        "publisher_user": parsed_policy["publisher_user"],
        "coordinator_user": parsed_policy["coordinator_user"],
        "trusted_producers": {producer_binding.producer_id: producer_binding.app_id},
        "required_checks": list(parsed_cand["required_checks"]),
        "required_context": parsed_policy["required_context"],
    }
    if dcv.ROLLBACK_ENV_VAR in parsed_policy:
        dcv_policy[dcv.ROLLBACK_ENV_VAR] = parsed_policy[dcv.ROLLBACK_ENV_VAR]

    effective_actor = actor if actor is not None else owner_actors[0]
    dcv_candidate: dict[str, object] = {
        "schema_version": dcv.SCHEMA_VERSION,
        "repository": parsed_cand["repository"],
        "target_ref": parsed_cand["target_ref"],
        "actor": effective_actor,
        "is_fork": is_fork,
        "predecessor_commit": parsed_cand["predecessor_commit"],
        "head_commit": parsed_cand["head_commit"],
        "tested_commit": parsed_cand["tested_commit"],
        "tested_tree": parsed_cand["tested_tree"],
        "ordered_parents": list(parsed_cand["ordered_parents"]),
        "authority_binding": dict(parsed_cand["authority_binding"]),
        "current_attempt": parsed_cand["current_attempt"],
    }
    if parsed_cand["local_ownership_settled"] is not None:
        dcv_candidate["local_ownership_settled"] = parsed_cand["local_ownership_settled"]

    effective_lane_proof = (
        {
            "lane_capabilities_dropped": True,
            "sandbox_probe_passed": True,
            "staged_without_git": True,
        }
        if lane_proof is None
        else dict(lane_proof)
    )
    effective_env: Mapping[str, object] = {} if env is None else env

    for trust_lane in sorted(observed_trusts):
        dcv_decision: dict[str, object] = {
            "schema_version": dcv.SCHEMA_VERSION,
            "executor_trust": trust_lane,
            "producer_id": latest_status.producer_id,
            "producer_app_id": latest_status.app_id,
            "repository": decision.repository,
            "target_ref": decision.target_ref,
            "predecessor_commit": decision.predecessor_commit,
            "head_commit": decision.head_commit,
            "tested_commit": decision.tested_commit,
            "tested_tree": decision.tested_tree,
            "ordered_parents": list(decision.ordered_parents),
            "authority_binding": dict(decision.authority_binding),
            "current_attempt": parsed_cand["current_attempt"],
            "base_full_passed": True,
            "base_full_commit": parsed_cand["predecessor_commit"],
            "status": "passed",
            "checks": {cid: "passed" for cid in parsed_cand["required_checks"]},
            "lane_capabilities_dropped": effective_lane_proof.get("lane_capabilities_dropped"),
            "sandbox_probe_passed": effective_lane_proof.get("sandbox_probe_passed"),
            "staged_without_git": effective_lane_proof.get("staged_without_git"),
        }
        priv = dcv.verify_privilege_boundary(dcv_policy, dcv_candidate, dcv_decision)
        if not priv.ok:
            return StatusConsumptionVerdict(
                "rejected",
                False,
                priv.reason,
                decision_digest=status_decision_digest,
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )
        gate_eval = dcv.evaluate_cutover_gate(
            dcv_policy, dcv_candidate, dcv_decision, env=effective_env
        )
        if gate_eval.disposition == "cold_hosted_rollback":
            return StatusConsumptionVerdict(
                "held",
                False,
                gate_eval.reason,
                decision_digest=status_decision_digest,
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )
        if gate_eval.disposition != "verified_dagger_decision":
            return StatusConsumptionVerdict(
                "rejected",
                False,
                gate_eval.reason,
                decision_digest=status_decision_digest,
                status_commit=effective_status_commit,
                status_context=parsed_policy["status_context"],
            )

    return StatusConsumptionVerdict(
        disposition="accepted",
        ok=True,
        reason="verified_current_candidate",
        decision_digest=verified["decision_digest"],
        base_full_execution_digest=verified["base_full_execution_digest"],
        verified_obligations=verified["obligations"],
        status_commit=effective_status_commit,
        status_context=parsed_policy["status_context"],
        used_hosted_fallback=used_hosted_fallback,
    )


# ---------------------------------------------------------------------------
# Pre-Merge Native Recheck Guard (Row 5)
# ---------------------------------------------------------------------------


def pre_merge_recheck(
    snapshot_before: Mapping[str, Any], live_forge_view: Mapping[str, Any]
) -> PreMergeRecheckVerdict:
    """Recheck actual base, head, native guards, and active reservation before merge."""
    if not isinstance(snapshot_before, Mapping) or not isinstance(live_forge_view, Mapping):
        return PreMergeRecheckVerdict(False, "hold", "invalid_recheck_input")
    snap_keys = set(snapshot_before.keys())
    live_keys = set(live_forge_view.keys())
    if not (_RECHECK_SNAPSHOT_REQUIRED <= snap_keys <= _RECHECK_SNAPSHOT_ALLOWED):
        return PreMergeRecheckVerdict(False, "hold", "invalid_recheck_input")
    if not (_RECHECK_LIVE_REQUIRED <= live_keys <= _RECHECK_LIVE_ALLOWED):
        return PreMergeRecheckVerdict(False, "hold", "invalid_recheck_input")

    predecessor = snapshot_before["predecessor_commit"]
    head = snapshot_before["head_commit"]
    live_base = live_forge_view["live_base"]
    live_head = live_forge_view["live_head"]
    protections_valid = live_forge_view["native_protections_valid"]
    reservation_matches = live_forge_view["active_reservation_matches"]

    if not (_is_oid(predecessor) and _is_oid(head) and _is_oid(live_base) and _is_oid(live_head)):
        return PreMergeRecheckVerdict(False, "hold", "invalid_recheck_input")
    if type(protections_valid) is not bool or type(reservation_matches) is not bool:
        return PreMergeRecheckVerdict(False, "hold", "invalid_recheck_input")

    if live_base != predecessor:
        return PreMergeRecheckVerdict(False, "hold", "base_moved_before_merge")
    if live_head != head:
        return PreMergeRecheckVerdict(False, "hold", "head_moved_before_merge")
    if (
        "target_ref" in snapshot_before
        and "live_target_ref" in live_forge_view
        and snapshot_before["target_ref"] != live_forge_view["live_target_ref"]
    ):
        return PreMergeRecheckVerdict(False, "hold", "target_ref_moved_before_merge")
    if protections_valid is not True:
        return PreMergeRecheckVerdict(False, "hold", "native_protections_invalid")
    if (
        "required_context_producer_valid" in live_forge_view
        and live_forge_view["required_context_producer_valid"] is not True
    ):
        return PreMergeRecheckVerdict(False, "hold", "native_protections_invalid")
    if (
        "native_checks_passing" in live_forge_view
        and live_forge_view["native_checks_passing"] is not True
    ):
        return PreMergeRecheckVerdict(False, "hold", "native_checks_unqualified")
    if reservation_matches is not True:
        return PreMergeRecheckVerdict(False, "hold", "reservation_mismatch")
    if (
        "reservation_id" in snapshot_before
        and "live_reservation_id" in live_forge_view
        and snapshot_before["reservation_id"] != live_forge_view["live_reservation_id"]
    ):
        return PreMergeRecheckVerdict(False, "hold", "reservation_mismatch")
    if (
        "writer_generation" in snapshot_before
        and "live_writer_generation" in live_forge_view
        and snapshot_before["writer_generation"] != live_forge_view["live_writer_generation"]
    ):
        return PreMergeRecheckVerdict(False, "hold", "fenced_stale_writer")
    if (
        "decision_digest" in snapshot_before
        and "live_decision_digest" in live_forge_view
        and snapshot_before["decision_digest"] != live_forge_view["live_decision_digest"]
    ):
        return PreMergeRecheckVerdict(False, "hold", "decision_invalidated")

    return PreMergeRecheckVerdict(True, "proceed", "pre_merge_recheck_passed")


# ---------------------------------------------------------------------------
# End-to-End Advisory Round-Trip Helper (Producer -> Forge -> Coordinator)
# ---------------------------------------------------------------------------


def run_advisory_round_trip(
    *,
    publisher: csp.StatusPublisher,
    policy: Mapping[str, Any],
    pr_candidate: csp.PullRequestCandidate,
    ownership_table: Mapping[str, Any],
    check_definitions: Mapping[str, Mapping[str, Any]],
    toolchain_pins: Mapping[str, Any],
    always_broad_patterns: Sequence[str] = csp.ALWAYS_BROAD_PATTERNS,
    lane_proof: Mapping[str, Any] | None = None,
    live_forge_view: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run ``StatusPublisher.poll_once()`` then independently verify from forge + journal."""
    poll_summary = publisher.poll_once()

    if pr_candidate.snapshot_files is not None and pr_candidate.base_files is not None:
        snapshot_files = pr_candidate.snapshot_files
        base_files = pr_candidate.base_files
    elif publisher.snapshot_provider is not None:
        snapshot_files, base_files = publisher.snapshot_provider(pr_candidate)
    else:
        raise ValueError("snapshot_files_unavailable")

    all_paths = set(snapshot_files.keys()) | set(base_files.keys())
    changed_paths = (
        pr_candidate.changed_paths
        if pr_candidate.changed_paths is not None
        else tuple(sorted(p for p in all_paths if snapshot_files.get(p) != base_files.get(p)))
    )
    required_checks, _ = csp.select_required_checks(
        changed_paths,
        ownership_table,
        check_definitions,
        always_broad_patterns=always_broad_patterns,
    )
    closure_plan = csp.compute_check_closure(
        snapshot_files,
        base_files,
        ownership_table,
        check_definitions,
        toolchain_pins,
        always_broad_patterns=always_broad_patterns,
    )

    repo = str(policy["repository"])
    is_claim = pr_candidate.authority_binding.get("kind") == "claim"
    statuses = list(publisher.transport.read_commit_statuses(repo, pr_candidate.tested_commit))
    status_commit = pr_candidate.tested_commit
    allow_head_status = False
    if not statuses and not is_claim and pr_candidate.tested_commit != pr_candidate.head_commit:
        statuses = list(publisher.transport.read_commit_statuses(repo, pr_candidate.head_commit))
        status_commit = pr_candidate.head_commit
        allow_head_status = True

    # Independently derive per-check equivalence contexts from coordinator's own closure plan.
    check_contexts: dict[str, dict[str, Any]] = {}
    expected_defs: dict[str, str] = {}
    platform = str(policy.get("expected_platform") or publisher.config.platform)
    for cid in required_checks:
        closure = closure_plan.checks[cid]
        expected_defs[cid] = closure.definition_digest
        check_contexts[cid] = closure.to_equivalence_context(
            candidate_tree=pr_candidate.tested_tree,
            candidate_base=pr_candidate.base_commit,
            platform=platform,
            repository=repo,
            comparison_policy=csp.DEFAULT_COMPARISON_POLICY,
        )

    coord_candidate: dict[str, Any] = {
        "repository": repo,
        "target_ref": pr_candidate.target_ref,
        "actor": pr_candidate.actor,
        "is_fork": pr_candidate.is_fork,
        "predecessor_commit": pr_candidate.base_commit,
        "head_commit": pr_candidate.head_commit,
        "tested_commit": pr_candidate.tested_commit,
        "tested_tree": pr_candidate.tested_tree,
        "ordered_parents": list(pr_candidate.ordered_parents),
        "authority_binding": dict(pr_candidate.authority_binding),
        "policy_digest": policy["policy_digest"],
        "plan_digest": closure_plan.plan_digest,
        "required_checks": list(required_checks),
        "current_attempt": pr_candidate.attempt,
        "check_contexts": check_contexts,
        "expected_definition_digests": expected_defs,
        "local_ownership_settled": pr_candidate.local_ownership_settled,
    }

    verdict = verify_candidate_status_consumption(
        policy=policy,
        candidate=coord_candidate,
        commit_statuses=statuses,
        decisions_by_digest=publisher.journal.decisions_by_digest,
        executions_by_digest=publisher.journal.executions,
        proofs_by_digest=publisher.journal.equivalence_proofs,
        status_commit=status_commit,
        allow_head_status_for_pr=allow_head_status,
        execution_order=publisher.journal.execution_order,
        lane_proof=lane_proof,
    )

    pre_merge: PreMergeRecheckVerdict | None = None
    if live_forge_view is not None:
        snapshot_before: dict[str, Any] = {
            "predecessor_commit": pr_candidate.base_commit,
            "head_commit": pr_candidate.head_commit,
            "target_ref": pr_candidate.target_ref,
        }
        if verdict.decision_digest is not None:
            snapshot_before["decision_digest"] = verdict.decision_digest
        pre_merge = pre_merge_recheck(snapshot_before, live_forge_view)

    return {
        "poll_summary": poll_summary,
        "verdict": verdict,
        "pre_merge": pre_merge,
        "status_commit": status_commit,
    }


# ---------------------------------------------------------------------------
# One Protected Writer: Relocation, Fencing & Swarm Projection (INT-010)
# ---------------------------------------------------------------------------


class SingleWriterCoordinatorFence:
    """Deterministic single-writer coordinator fencing and relocation state machine."""

    def __init__(
        self,
        *,
        repository: str,
        target_ref: str,
        ledger_id: str,
        ledger_root_oid: str,
        coordinator_user: str,
        publisher_user: str,
        ci_engine_user: str,
        writer_id: str,
        enrolled: bool = False,
        writer_generation: int = 1,
        fifo_queue: Sequence[str] = (),
        leases: Mapping[str, str] | None = None,
        operation_receipts: Mapping[str, Mapping[str, Any]] | None = None,
        active_work: Collection[str] = (),
        pending_writes: Collection[str] = (),
    ) -> None:
        if not (_is_token(coordinator_user) and _is_token(publisher_user) and _is_token(ci_engine_user)):
            raise ValueError("credential_isolation_violation")
        if len({coordinator_user, publisher_user, ci_engine_user}) != 3:
            raise ValueError("credential_isolation_violation")
        if not _is_repo(repository) or not _is_ref(target_ref):
            raise ValueError("invalid_scope")
        if not _is_token(ledger_id) or not _is_oid(ledger_root_oid) or not _is_token(writer_id):
            raise ValueError("invalid_ledger_identity")
        if not _is_pos_int(writer_generation):
            raise ValueError("invalid_writer_generation")
        if type(enrolled) is not bool:
            raise ValueError("invalid_enrollment")

        self.repository = repository
        self.target_ref = target_ref
        self.ledger_id = ledger_id
        self.ledger_root_oid = ledger_root_oid
        self.coordinator_user = coordinator_user
        self.publisher_user = publisher_user
        self.ci_engine_user = ci_engine_user
        self.active_writer_id = writer_id
        self.prior_writer_id: str | None = None
        self.target_writer_id: str | None = None
        self.enrolled = enrolled
        self.writer_generation = writer_generation
        self.fenced_generations: set[int] = set(range(1, writer_generation))
        self.fence_token: str | None = None
        self.fifo_queue: tuple[str, ...] = tuple(fifo_queue)
        self.leases: dict[str, str] = {} if leases is None else dict(leases)
        self.operation_receipts: dict[str, dict[str, Any]] = (
            {}
            if operation_receipts is None
            else {k: dict(v) for k, v in operation_receipts.items()}
        )
        self.active_work: set[str] = set(active_work)
        self.pending_writes: set[str] = set(pending_writes)
        self.drained: bool = False
        self.blockers: list[str] = []
        if enrolled:
            self.state: str = "active"
            self.accepting_reservations: bool = True
        else:
            self.state = "held_uncertain"
            self.accepting_reservations = False
            self.blockers.append("coordinator_not_enrolled")

    def actor_capabilities(self, os_user: str) -> dict[str, bool]:
        """Return exact per-OS-identity capabilities (only coordinator may merge)."""
        if os_user == self.coordinator_user:
            return {"can_enqueue": True, "can_publish_status": False, "can_merge": True}
        if os_user == self.publisher_user:
            return {"can_enqueue": False, "can_publish_status": True, "can_merge": False}
        return {"can_enqueue": False, "can_publish_status": False, "can_merge": False}

    def _result(self, ok: bool, reason: str) -> FenceTransitionResult:
        return FenceTransitionResult(
            ok=ok,
            state=self.state,
            reason=reason,
            writer_generation=self.writer_generation,
            active_writer_id=self.active_writer_id,
            accepting_reservations=self.accepting_reservations,
            fence_token=self.fence_token,
        )

    def _hold_uncertain(self, extra_blocker: str | None = None) -> FenceTransitionResult:
        self.state = "held_uncertain"
        self.accepting_reservations = False
        if "uncertain_ownership_holds_queue" not in self.blockers:
            self.blockers.append("uncertain_ownership_holds_queue")
        if extra_blocker and extra_blocker not in self.blockers:
            self.blockers.append(extra_blocker)
        return self._result(False, "uncertain_ownership_holds_queue")

    def _compute_fence_token(self, old_writer: str, target_writer: str, generation: int) -> str:
        return cdr.record_digest(
            {
                "ledger_id": self.ledger_id,
                "ledger_root_oid": self.ledger_root_oid,
                "old_writer": old_writer,
                "target_writer": target_writer,
                "writer_generation": generation,
            }
        )

    def settle_work(self, handle: str) -> None:
        self.active_work.discard(handle)

    def reconcile_pending_write(
        self, write_id: str, receipt: Mapping[str, Any] | None = None
    ) -> None:
        self.pending_writes.discard(write_id)
        if receipt is not None:
            self.operation_receipts[write_id] = dict(receipt)

    def validate_callback(
        self,
        *,
        writer_id: str,
        writer_generation: int,
        fence_token: str | None = None,
        is_hosted_trigger: bool = False,
    ) -> FenceTransitionResult:
        """Reject any delayed callback or hosted trigger carrying a stale generation or wrong writer."""
        if (
            not _is_pos_int(writer_generation)
            or writer_generation < self.writer_generation
            or writer_generation in self.fenced_generations
        ):
            return self._result(False, "fenced_stale_writer")
        if writer_id != self.active_writer_id:
            return self._result(False, "fenced_stale_writer")
        if is_hosted_trigger and writer_id != self.active_writer_id:
            return self._result(False, "fenced_stale_writer")
        if self.fence_token is not None and fence_token is not None and fence_token != self.fence_token:
            return self._result(False, "fenced_stale_writer")
        if self.state == "held_uncertain":
            return self._result(False, "uncertain_ownership_holds_queue")
        return self._result(True, "callback_authorized")

    def reserve_slot(
        self,
        *,
        handle: str,
        writer_id: str,
        writer_generation: int,
        os_user: str,
        is_hosted_trigger: bool = False,
    ) -> FenceTransitionResult:
        """Reserve a FIFO slot only for the enrolled active coordinator OS identity."""
        if not self.actor_capabilities(os_user)["can_merge"]:
            return self._result(False, "credential_isolation_violation")
        if not self.enrolled:
            return self._result(False, "coordinator_not_enrolled")
        cb = self.validate_callback(
            writer_id=writer_id,
            writer_generation=writer_generation,
            is_hosted_trigger=is_hosted_trigger,
        )
        if not cb.ok:
            return cb
        if not self.accepting_reservations:
            return self._result(False, "reservations_paused")
        if not _is_token(handle):
            return self._result(False, "invalid_handle")
        if handle not in self.fifo_queue:
            self.fifo_queue = (*self.fifo_queue, handle)
        self.active_work.add(handle)
        return self._result(True, "reservation_accepted")

    def begin_relocation(self, *, target_writer_id: str) -> FenceTransitionResult:
        """Pause new reservations while preserving FIFO, ledger, generation, leases, and receipts."""
        if self.state == "held_uncertain":
            return self._result(False, "uncertain_ownership_holds_queue")
        if self.state not in {"active", "recovered_exclusive"}:
            return self._result(False, "invalid_state_transition")
        if not _is_token(target_writer_id) or target_writer_id == self.active_writer_id:
            return self._result(False, "invalid_relocation_target")

        self.prior_writer_id = self.active_writer_id
        self.target_writer_id = target_writer_id
        self.state = "draining"
        self.accepting_reservations = False
        self.drained = False
        return self._result(True, "relocation_draining")

    def begin_reverse_recovery(self) -> FenceTransitionResult:
        """Start symmetric reverse relocation back to ``prior_writer_id``."""
        if self.prior_writer_id is None:
            return self._result(False, "no_prior_writer_recorded")
        return self.begin_relocation(target_writer_id=self.prior_writer_id)

    def complete_drain(
        self,
        *,
        active_work_settled: bool | None = None,
        pending_writes_reconciled: bool | None = None,
    ) -> FenceTransitionResult:
        """Refuse to drain while active work or pending writes remain unsettled."""
        if self.state != "draining":
            return self._result(False, "invalid_state_transition")
        if active_work_settled is False or (active_work_settled is None and bool(self.active_work)):
            return self._result(False, "active_work_unsettled")
        if active_work_settled is True:
            self.active_work.clear()
        if pending_writes_reconciled is False or (
            pending_writes_reconciled is None and bool(self.pending_writes)
        ):
            return self._result(False, "pending_writes_unreconciled")
        if pending_writes_reconciled is True:
            self.pending_writes.clear()

        self.drained = True
        return self._result(True, "drain_completed")

    def fence_old_writer(self, *, ack_received: bool = True) -> FenceTransitionResult:
        """Increment monotonic generation and record fence token after drain completes."""
        if self.state != "draining":
            return self._result(False, "invalid_state_transition")
        if self.active_work:
            return self._result(False, "active_work_unsettled")
        if self.pending_writes:
            return self._result(False, "pending_writes_unreconciled")
        if not self.drained or self.target_writer_id is None:
            return self._result(False, "drain_incomplete")
        if ack_received is not True:
            return self._hold_uncertain("fence_ack_missing")

        self.fenced_generations.add(self.writer_generation)
        self.writer_generation += 1
        self.fence_token = self._compute_fence_token(
            self.active_writer_id, self.target_writer_id, self.writer_generation
        )
        self.state = "fenced"
        self.accepting_reservations = False
        return self._result(True, "old_writer_fenced")

    def verify_exclusive_recovery(
        self,
        *,
        new_writer_id: str,
        enrolled: bool,
        observed_ledger_id: str,
        observed_ledger_root_oid: str,
        observed_generation: int,
        observed_fifo_queue: Sequence[str],
        observed_leases: Mapping[str, str],
        observed_receipt_ids: Collection[str],
        contact_acknowledged: bool,
        fence_token: str | None = None,
    ) -> FenceTransitionResult:
        """Verify enrollment, root ancestry, monotonic generation, FIFO, leases, receipts, and ack."""
        if self.state == "held_uncertain":
            return self._result(False, "uncertain_ownership_holds_queue")
        if self.state != "fenced":
            return self._result(False, "invalid_state_transition")

        if contact_acknowledged is not True:
            return self._hold_uncertain("contact_lost")
        if enrolled is not True:
            return self._hold_uncertain("coordinator_not_enrolled")
        if new_writer_id != self.target_writer_id:
            return self._hold_uncertain("unexpected_writer_id")
        if observed_ledger_id != self.ledger_id or observed_ledger_root_oid != self.ledger_root_oid:
            return self._hold_uncertain("ledger_root_mismatch")
        if observed_generation != self.writer_generation:
            return self._hold_uncertain("generation_mismatch")
        if tuple(observed_fifo_queue) != self.fifo_queue:
            return self._hold_uncertain("fifo_order_mismatch")
        if dict(observed_leases) != self.leases:
            return self._hold_uncertain("lease_integrity_mismatch")
        if not (set(self.operation_receipts.keys()) <= set(observed_receipt_ids)):
            return self._hold_uncertain("receipt_missing")
        if fence_token is not None and fence_token != self.fence_token:
            return self._hold_uncertain("fence_token_mismatch")

        self.active_writer_id = new_writer_id
        self.target_writer_id = None
        self.enrolled = True
        self.drained = False
        self.state = "recovered_exclusive"
        self.accepting_reservations = True
        self.blockers.clear()
        return self._result(True, "exclusive_recovery_verified")

    def reconcile_uncertain_ownership(
        self,
        *,
        reconciled_writer_id: str,
        observed_ledger_id: str,
        observed_ledger_root_oid: str,
        observed_fifo_queue: Sequence[str],
        observed_leases: Mapping[str, str],
        observed_receipt_ids: Collection[str],
        contact_acknowledged: bool,
        enrolled: bool = True,
    ) -> FenceTransitionResult:
        """Explicitly reconcile ``held_uncertain`` once contact, enrollment, and ledger match."""
        if self.state != "held_uncertain":
            return self._result(False, "invalid_state_transition")
        if (
            contact_acknowledged is not True
            or enrolled is not True
            or not _is_token(reconciled_writer_id)
            or observed_ledger_id != self.ledger_id
            or observed_ledger_root_oid != self.ledger_root_oid
            or tuple(observed_fifo_queue) != self.fifo_queue
            or dict(observed_leases) != self.leases
            or not (set(self.operation_receipts.keys()) <= set(observed_receipt_ids))
        ):
            return self._hold_uncertain()

        self.fenced_generations.add(self.writer_generation)
        self.writer_generation += 1
        old_writer = self.active_writer_id
        self.fence_token = self._compute_fence_token(
            old_writer, reconciled_writer_id, self.writer_generation
        )
        if reconciled_writer_id != old_writer:
            self.prior_writer_id = old_writer
        self.active_writer_id = reconciled_writer_id
        self.target_writer_id = None
        self.enrolled = True
        self.drained = False
        self.state = "recovered_exclusive"
        self.accepting_reservations = True
        self.blockers.clear()
        return self._result(True, "uncertain_ownership_reconciled")

    def project_swarm_view(self, *, age_seconds: int = 0) -> SwarmReadOnlyProjection:
        """Return sanitized read-only Swarm projection with zero write/merge authority."""
        return SwarmReadOnlyProjection(
            status=self.state,
            scope=f"{self.repository}:{self.target_ref}",
            age_seconds=age_seconds,
            blockers=tuple(sorted(set(self.blockers))),
            can_enqueue=False,
            can_publish_status=False,
            can_merge=False,
        )

    def snapshot(self) -> dict[str, Any]:
        """Serialize sanitized fence state for deterministic restart recovery."""
        return {
            "schema_version": SCHEMA_VERSION,
            "repository": self.repository,
            "target_ref": self.target_ref,
            "ledger_id": self.ledger_id,
            "ledger_root_oid": self.ledger_root_oid,
            "coordinator_user": self.coordinator_user,
            "publisher_user": self.publisher_user,
            "ci_engine_user": self.ci_engine_user,
            "active_writer_id": self.active_writer_id,
            "prior_writer_id": self.prior_writer_id,
            "target_writer_id": self.target_writer_id,
            "enrolled": self.enrolled,
            "writer_generation": self.writer_generation,
            "fenced_generations": sorted(self.fenced_generations),
            "fence_token": self.fence_token,
            "fifo_queue": list(self.fifo_queue),
            "leases": dict(self.leases),
            "operation_receipts": {k: dict(v) for k, v in self.operation_receipts.items()},
            "active_work": sorted(self.active_work),
            "pending_writes": sorted(self.pending_writes),
            "drained": self.drained,
            "state": self.state,
            "accepting_reservations": self.accepting_reservations,
            "blockers": list(self.blockers),
        }

    @classmethod
    def from_snapshot(cls, data: Mapping[str, Any]) -> SingleWriterCoordinatorFence:
        if not isinstance(data, Mapping) or data.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("invalid_fence_snapshot")
        inst = cls(
            repository=data["repository"],
            target_ref=data["target_ref"],
            ledger_id=data["ledger_id"],
            ledger_root_oid=data["ledger_root_oid"],
            coordinator_user=data["coordinator_user"],
            publisher_user=data["publisher_user"],
            ci_engine_user=data["ci_engine_user"],
            writer_id=data["active_writer_id"],
            enrolled=data["enrolled"],
            writer_generation=data["writer_generation"],
            fifo_queue=data["fifo_queue"],
            leases=data["leases"],
            operation_receipts=data["operation_receipts"],
            active_work=data["active_work"],
            pending_writes=data["pending_writes"],
        )
        inst.prior_writer_id = data.get("prior_writer_id")
        inst.target_writer_id = data.get("target_writer_id")
        inst.fenced_generations = set(data.get("fenced_generations", ()))
        inst.fence_token = data.get("fence_token")
        inst.drained = bool(data.get("drained", False))
        state = data["state"]
        if state not in VALID_FENCE_STATES:
            raise ValueError("invalid_fence_snapshot")
        inst.state = state
        inst.accepting_reservations = bool(data["accepting_reservations"])
        inst.blockers = list(data.get("blockers", ()))
        return inst


def project_swarm_view(
    fence: SingleWriterCoordinatorFence, *, age_seconds: int = 0
) -> SwarmReadOnlyProjection:
    """Module-level helper returning the read-only sanitized Swarm projection."""
    return fence.project_swarm_view(age_seconds=age_seconds)
