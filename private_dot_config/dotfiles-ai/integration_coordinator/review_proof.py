"""Read-only review proof boundary. This source supplies no live issuer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
import re
from typing import Literal

from . import core


class Outcome(StrEnum):
    VERIFIED = "verified"
    DECLINED = "declined"
    REVOKED = "revoked"
    SUPERSEDED = "superseded"
    UNAVAILABLE = "unavailable"
    CONFLICT = "conflict"


@dataclass(frozen=True, slots=True, repr=False)
class ReviewBinding:
    issuer: str
    purpose: str
    service: str
    conversation: str
    operator: str
    challenge: str
    proposal_digest: str


@dataclass(frozen=True, slots=True, repr=False)
class ReviewRequest:
    schema_version: int
    reference: str
    binding: ReviewBinding


@dataclass(frozen=True, slots=True, repr=False)
class OwnerDecision:
    schema_version: int
    reference: str
    binding: ReviewBinding
    decision_id: str
    action: Literal["approve", "decline"]
    disposition: Outcome


@dataclass(frozen=True, slots=True, repr=False)
class VerifiedBinding:
    request: ReviewRequest
    decision_id: str


@dataclass(frozen=True, slots=True)
class Resolution:
    outcome: Outcome
    binding: VerifiedBinding | None = None


def _opaque(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value) is not None


def _validate_envelope(version: int, reference: str, binding: ReviewBinding) -> None:
    core._require(type(version) is int and version == 1, "unknown_review_proof_version")
    core._require(_opaque(reference) and isinstance(binding, ReviewBinding), "invalid_review_binding")
    core._require(type(binding.purpose) is str and binding.purpose == "reviewed_launch", "invalid_review_purpose")
    core._require(all(_opaque(value) for value in (
        binding.issuer, binding.service, binding.conversation, binding.operator, binding.challenge,
    )), "invalid_review_binding")
    core._digest(binding.proposal_digest)


def resolve_review_proof(
    request: ReviewRequest, *, owner: Callable[[str], OwnerDecision | None] | None = None,
) -> Resolution:
    """Read once from the trusted owner selected by the consumer, never by the request.

    The owner attests provenance, presentation, challenge uniqueness and current
    disposition in private custody. The resolver neither issues nor consumes a decision.
    """
    unavailable = Resolution(Outcome.UNAVAILABLE)
    conflict = Resolution(Outcome.CONFLICT)
    if owner is None or not isinstance(request, ReviewRequest):
        return unavailable

    try:
        _validate_envelope(request.schema_version, request.reference, request.binding)
        decision = owner(request.reference)
        if not isinstance(decision, OwnerDecision):
            return unavailable
        _validate_envelope(decision.schema_version, decision.reference, decision.binding)
        if not _opaque(decision.decision_id) or not isinstance(decision.disposition, Outcome):
            return unavailable
        if type(decision.action) is not str or decision.action not in ("approve", "decline"):
            return unavailable
    except (core.Unavailable, OSError, ValueError):
        return unavailable
    except core.Conflict:
        return conflict

    if decision.reference != request.reference or decision.binding != request.binding:
        return conflict
    if decision.disposition in (Outcome.UNAVAILABLE, Outcome.CONFLICT):
        return Resolution(decision.disposition)

    expected_action = "decline" if decision.disposition is Outcome.DECLINED else "approve"
    if decision.action != expected_action:
        return conflict
    if decision.disposition is Outcome.VERIFIED:
        return Resolution(Outcome.VERIFIED, VerifiedBinding(request, decision.decision_id))
    return Resolution(decision.disposition)
