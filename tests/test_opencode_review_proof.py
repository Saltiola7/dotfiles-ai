"""Controlled owner evidence only; no live OpenCode calls or state changes."""

from dataclasses import replace
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from integration_coordinator import core, review_proof as proof


BINDING = proof.ReviewBinding(
    issuer="fixture-owner",
    purpose="reviewed_launch",
    service="fixture-service",
    conversation="ses_origin",
    operator="fixture-operator",
    challenge="fixture-challenge",
    proposal_digest="a" * 64,
)
REQUEST = proof.ReviewRequest(schema_version=1, reference="private-reference", binding=BINDING)
OBSERVATION = proof.OwnerDecision(
    schema_version=1,
    reference=REQUEST.reference,
    binding=BINDING,
    decision_id="decision-original",
    action="approve",
    disposition=proof.Outcome.VERIFIED,
)


def test_resolve_only_reads_the_private_reference_and_returns_same_binding():
    calls = []

    def owner(reference: str) -> proof.OwnerDecision:
        calls.append(reference)
        return OBSERVATION

    first = proof.resolve_review_proof(REQUEST, owner=owner)
    repeated_read = proof.resolve_review_proof(REQUEST, owner=owner)

    assert first.outcome is proof.Outcome.VERIFIED
    assert first.binding == proof.VerifiedBinding(REQUEST, OBSERVATION.decision_id)
    assert first == repeated_read
    assert calls == [REQUEST.reference, REQUEST.reference]
    assert "private-reference" not in repr(first)
    assert "fixture-operator" not in repr(first)


@pytest.mark.parametrize("raw", [
    {"answer": "approve"},
    {"type": "user", "text": "approve"},
    {"type": "synthetic", "text": "approve"},
    {"approval": "agent-confirmed", "text": "approve"},
    {"verified": True, "decision_id": "decision-original"},
    None,
])
def test_no_native_provenance_returns_unavailable(raw):
    assert proof.resolve_review_proof(REQUEST).outcome is proof.Outcome.UNAVAILABLE
    assert proof.resolve_review_proof(REQUEST, owner=lambda _: raw) == proof.Resolution(proof.Outcome.UNAVAILABLE)


@pytest.mark.parametrize(("field", "value"), [
    ("issuer", "different-owner"),
    ("service", "different-service"),
    ("conversation", "ses_fork"),
    ("operator", "different-actor"),
    ("challenge", "previous-challenge"),
    ("proposal_digest", "b" * 64),
])
def test_forwarded_or_replayed_decision_never_returns_a_binding(field, value):
    replay = replace(OBSERVATION, binding=replace(BINDING, **{field: value}))
    assert proof.resolve_review_proof(REQUEST, owner=lambda _: replay) == proof.Resolution(proof.Outcome.CONFLICT)


def test_wrong_reference_and_wrong_action_hold():
    for observation in (
        replace(OBSERVATION, reference="different-reference"),
        replace(OBSERVATION, action="decline"),
    ):
        assert proof.resolve_review_proof(REQUEST, owner=lambda _: observation) == proof.Resolution(
            proof.Outcome.CONFLICT
        )


@pytest.mark.parametrize("request_version", [True, 0, 2])
def test_unknown_request_version_does_not_consult_owner(request_version):
    def owner(_: str) -> proof.OwnerDecision:
        pytest.fail("invalid request reached private custody")

    request = replace(REQUEST, schema_version=request_version)
    assert proof.resolve_review_proof(request, owner=owner) == proof.Resolution(proof.Outcome.UNAVAILABLE)


@pytest.mark.parametrize("observation", [
    replace(OBSERVATION, schema_version=2),
    replace(OBSERVATION, decision_id=""),
    replace(OBSERVATION, action="cancel"),
    replace(OBSERVATION, binding=replace(BINDING, proposal_digest="malformed")),
])
def test_malformed_or_unknown_observation_returns_no_binding(observation):
    assert proof.resolve_review_proof(REQUEST, owner=lambda _: observation) == proof.Resolution(
        proof.Outcome.UNAVAILABLE
    )


@pytest.mark.parametrize(("action", "outcome"), [
    ("decline", proof.Outcome.DECLINED),
    ("approve", proof.Outcome.REVOKED),
    ("approve", proof.Outcome.SUPERSEDED),
])
def test_resume_rereads_current_disposition_and_drops_the_binding(action, outcome):
    observations = iter((OBSERVATION, replace(OBSERVATION, action=action, disposition=outcome)))

    def owner(_: str) -> proof.OwnerDecision:
        return next(observations)

    assert proof.resolve_review_proof(REQUEST, owner=owner).outcome is proof.Outcome.VERIFIED
    assert proof.resolve_review_proof(REQUEST, owner=owner) == proof.Resolution(outcome)


@pytest.mark.parametrize(("failure", "outcome"), [
    (core.Unavailable, proof.Outcome.UNAVAILABLE),
    (core.Conflict, proof.Outcome.CONFLICT),
    (OSError, proof.Outcome.UNAVAILABLE),
    (ValueError, proof.Outcome.UNAVAILABLE),
])
def test_missing_or_conflicting_owner_read_never_leaks_private_evidence(failure, outcome):
    def owner(_: str) -> proof.OwnerDecision:
        raise failure("private owner evidence")

    result = proof.resolve_review_proof(REQUEST, owner=owner)
    assert result == proof.Resolution(outcome)
    assert "private owner evidence" not in repr(result)
