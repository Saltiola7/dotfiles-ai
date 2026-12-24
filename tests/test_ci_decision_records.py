"""Contract and behavior tests for issue #453 CI decision records."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from continuous_validation import ci_decision_records as cdr


def _oid(tag: str) -> str:
    return hashlib.sha1(tag.encode("utf-8")).hexdigest()


def _sha(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


REPO = "Saltiola7/dotfiles-ai"
TRUSTED_PRODUCERS = ("local-owner-podman:ci-executor", "github-actions/dotfiles-ai")

BASE_B1 = _oid("base-b1")
BASE_B2 = _oid("base-b2")
HEAD_H1 = _oid("head-h1")
HEAD_H2 = _oid("head-h2")
MERGE_M1 = _oid("merge-m1")
MERGE_M2 = _oid("merge-m2")
TREE_T1 = _oid("tree-t1")
TREE_T2 = _oid("tree-t2")
TREE_BASE_B1 = _oid("tree-base-b1")
TREE_BASE_B2 = _oid("tree-base-b2")


def _make_execution(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-immutable-execution-v1",
        "repository": REPO,
        "source_commit": MERGE_M1,
        "base_commit": BASE_B1,
        "tested_tree": TREE_T1,
        "check_id": "shard-0",
        "input_closure_digest": _sha("input-closure-shard-0"),
        "selection_rules_digest": _sha("selection-rules-v1"),
        "definition_digest": _sha("definition-shard-0"),
        "plan_digest": _sha("plan-v1"),
        "toolchain_pins_digest": _sha("toolchain-pins-v1"),
        "executor_trust": "local-owner-podman",
        "platform": "linux/arm64",
        "producer": TRUSTED_PRODUCERS[0],
        "run_id": "run-100",
        "job_id": "job-shard-0",
        "attempt": 1,
        "status": "passed",
        "evidence_digest": _sha("evidence-shard-0"),
    }
    record.update(overrides)
    return record


def _make_proof(
    execution: dict[str, Any], **overrides: Any
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-equivalence-proof-v1",
        "execution_digest": cdr.record_digest(execution),
        "check_id": execution["check_id"],
        "candidate_tree": TREE_T2,
        "candidate_base": BASE_B2,
        "input_closure_digest": execution["input_closure_digest"],
        "relevant_base_digest": _sha("relevant-base-shard-0"),
        "selection_rules_digest": execution["selection_rules_digest"],
        "definition_digest": execution["definition_digest"],
        "plan_digest": execution["plan_digest"],
        "toolchain_pins_digest": execution["toolchain_pins_digest"],
        "platform": execution["platform"],
        "comparison_policy": "strict-positive-v1",
    }
    record.update(overrides)
    return record


def _make_candidate_context(
    proof: dict[str, Any], **overrides: Any
) -> dict[str, Any]:
    ctx: dict[str, Any] = {
        "check_id": proof["check_id"],
        "candidate_tree": proof["candidate_tree"],
        "candidate_base": proof["candidate_base"],
        "input_closure_digest": proof["input_closure_digest"],
        "relevant_base_digest": proof["relevant_base_digest"],
        "selection_rules_digest": proof["selection_rules_digest"],
        "definition_digest": proof["definition_digest"],
        "plan_digest": proof["plan_digest"],
        "toolchain_pins_digest": proof["toolchain_pins_digest"],
        "platform": proof["platform"],
    }
    ctx.update(overrides)
    return ctx


def _make_base_full(predecessor: str = BASE_B1, **overrides: Any) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "source_commit": predecessor,
        "base_commit": predecessor,
        "tested_tree": TREE_BASE_B1 if predecessor == BASE_B1 else TREE_BASE_B2,
        "check_id": "full",
        "input_closure_digest": _sha(f"input-closure-full-{predecessor}"),
        "definition_digest": _sha("definition-full"),
        "run_id": "run-base-full",
        "job_id": "job-full",
        "evidence_digest": _sha(f"evidence-full-{predecessor}"),
    }
    defaults.update(overrides)
    return _make_execution(**defaults)


def _make_decision_bundle(
    *,
    predecessor: str = BASE_B1,
    head: str = HEAD_H1,
    tested_commit: str = MERGE_M1,
    tested_tree: str = TREE_T1,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, dict[str, Any]],
    dict[str, dict[str, Any]],
]:
    base_full = _make_base_full(predecessor=predecessor)
    contracts = _make_execution(
        source_commit=tested_commit,
        base_commit=predecessor,
        tested_tree=tested_tree,
        check_id="contracts",
        input_closure_digest=_sha("input-closure-contracts"),
        definition_digest=_sha("definition-contracts"),
        run_id="run-200",
        job_id="job-contracts",
        evidence_digest=_sha("evidence-contracts"),
    )
    shard0 = _make_execution(
        source_commit=tested_commit,
        base_commit=predecessor,
        tested_tree=tested_tree,
        check_id="shard-0",
        run_id="run-200",
        job_id="job-shard-0",
    )
    base_full_digest = cdr.record_digest(base_full)
    contracts_digest = cdr.record_digest(contracts)
    shard0_digest = cdr.record_digest(shard0)

    decision: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-fresh-decision-v1",
        "repository": REPO,
        "target_ref": "refs/heads/main",
        "predecessor_commit": predecessor,
        "head_commit": head,
        "tested_commit": tested_commit,
        "tested_tree": tested_tree,
        "ordered_parents": [predecessor, head],
        "authority_binding": {
            "kind": "claim",
            "id": "CI-DECISION-RECORDS-001",
            "generation": 1,
        },
        "policy_digest": _sha("policy-v1"),
        "plan_digest": _sha("plan-v1"),
        "base_full_execution_digest": base_full_digest,
        "required_checks": ["contracts", "shard-0"],
        "obligations": {
            "contracts": {
                "execution_digest": contracts_digest,
                "equivalence_proof_digest": None,
            },
            "shard-0": {
                "execution_digest": shard0_digest,
                "equivalence_proof_digest": None,
            },
        },
    }
    candidate: dict[str, Any] = {
        "repository": REPO,
        "target_ref": "refs/heads/main",
        "predecessor_commit": predecessor,
        "head_commit": head,
        "tested_commit": tested_commit,
        "tested_tree": tested_tree,
        "ordered_parents": [predecessor, head],
        "authority_binding": {
            "kind": "claim",
            "id": "CI-DECISION-RECORDS-001",
            "generation": 1,
        },
        "policy_digest": _sha("policy-v1"),
        "plan_digest": _sha("plan-v1"),
    }
    executions = {
        base_full_digest: base_full,
        contracts_digest: contracts,
        shard0_digest: shard0,
    }
    return decision, candidate, executions, {}


# ---------------------------------------------------------------------------
# JSON parsing & canonical digesting
# ---------------------------------------------------------------------------


def test_parse_json_record_rejects_duplicate_keys_top_level_and_nested() -> None:
    top_dup = '{"schema_version": 1, "schema_version": 1}'
    with pytest.raises(cdr.DecisionRefused) as exc_top:
        cdr.parse_json_record(top_dup)
    assert exc_top.value.reason == "duplicate_json_key"

    nested_dup = '{"outer": {"a": 1, "a": 2}}'
    with pytest.raises(cdr.DecisionRefused) as exc_nested:
        cdr.parse_json_record(nested_dup.encode("utf-8"))
    assert exc_nested.value.reason == "duplicate_json_key"


def test_parse_json_record_rejects_non_finite_non_object_and_oversize() -> None:
    for bad_raw, expected in (
        ('{"x": NaN}', "invalid_json"),
        ('{"x": Infinity}', "invalid_json"),
        ("{bad json", "invalid_json"),
        (b"\xff\xfe", "invalid_json"),
        ("[1, 2, 3]", "invalid_schema"),
        ('"plain-string"', "invalid_schema"),
    ):
        with pytest.raises(cdr.DecisionRefused) as exc:
            cdr.parse_json_record(bad_raw)
        assert exc.value.reason == expected

    oversize = '{"pad":"' + ("a" * 128) + '"}'
    with pytest.raises(cdr.DecisionRefused) as exc_size:
        cdr.parse_json_record(oversize, max_bytes=64)
    assert exc_size.value.reason == "record_limit"


def test_canonical_bytes_and_digest_are_deterministic_and_reject_non_json() -> None:
    left = {"b": 2, "a": {"y": True, "x": [1, 2]}}
    right = {"a": {"x": [1, 2], "y": True}, "b": 2}
    assert cdr.canonical_bytes(left) == b'{"a":{"x":[1,2],"y":true},"b":2}'
    assert cdr.canonical_bytes(left) == cdr.canonical_bytes(right)
    assert cdr.record_digest(left) == cdr.record_digest(right)
    assert cdr.record_digest(left) == hashlib.sha256(cdr.canonical_bytes(left)).hexdigest()

    for bad in ({"x": float("nan")}, {"x": float("inf")}, {"x": object()}):
        with pytest.raises(cdr.DecisionRefused) as exc:
            cdr.canonical_bytes(bad)
        assert exc.value.reason == "non_json_value"


@settings(max_examples=25, derandomize=True)
@given(
    st.dictionaries(
        keys=st.text(alphabet="abcdefghij", min_size=1, max_size=6),
        values=st.one_of(st.integers(-100, 100), st.text(alphabet="xyz", max_size=8), st.booleans(), st.none()),
        min_size=2,
        max_size=6,
    )
)
def test_record_digest_is_key_order_invariant(payload: dict[str, Any]) -> None:
    reversed_payload = dict(reversed(list(payload.items())))
    assert cdr.record_digest(payload) == cdr.record_digest(reversed_payload)


# ---------------------------------------------------------------------------
# Record constructors, validators, and immutability
# ---------------------------------------------------------------------------


def test_immutable_execution_roundtrip_and_immutability() -> None:
    raw = _make_execution()
    rec = cdr.ImmutableExecution.from_dict(raw)
    assert rec["status"] == "passed"
    assert rec.status == "passed"
    assert cdr.record_digest(rec) == cdr.record_digest(raw)
    assert rec.digest() == cdr.record_digest(raw)
    assert rec.to_dict() == raw

    from_json = cdr.ImmutableExecution.from_json(json.dumps(raw))
    assert from_json == rec

    # Immutable: cannot mutate attributes or subscript items.
    as_any: Any = rec
    with pytest.raises((AttributeError, TypeError)):
        as_any.status = "failed"
    with pytest.raises(TypeError):
        as_any["status"] = "failed"


@pytest.mark.parametrize(
    ("mutator", "expected_reason"),
    [
        (lambda r: r.update({"schema_version": 2}), "unsupported_schema"),
        (lambda r: r.update({"schema_version": True}), "unsupported_schema"),
        (lambda r: r.update({"kind": "cv-equivalence-proof-v1"}), "invalid_kind"),
        (lambda r: r.update({"extra": "nope"}), "invalid_schema"),
        (lambda r: r.pop("evidence_digest"), "invalid_schema"),
        (lambda r: r.update({"repository": "no-slash"}), "invalid_repository"),
        (lambda r: r.update({"repository": "a/.."}), "invalid_repository"),
        (lambda r: r.update({"source_commit": "deadbeef"}), "invalid_oid"),
        (lambda r: r.update({"base_commit": BASE_B1.upper()}), "invalid_oid"),
        (lambda r: r.update({"tested_tree": "z" * 40}), "invalid_oid"),
        (lambda r: r.update({"input_closure_digest": "a" * 63}), "invalid_digest"),
        (lambda r: r.update({"plan_digest": _sha("p").upper()}), "invalid_digest"),
        (lambda r: r.update({"executor_trust": "untrusted-shell"}), "invalid_executor_trust"),
        (lambda r: r.update({"platform": "darwin/arm64"}), "invalid_platform"),
        (lambda r: r.update({"status": "skipped"}), "invalid_status"),
        (lambda r: r.update({"attempt": 0}), "invalid_attempt"),
        (lambda r: r.update({"attempt": -2}), "invalid_attempt"),
        (lambda r: r.update({"attempt": True}), "invalid_attempt"),
        (lambda r: r.update({"attempt": False}), "invalid_attempt"),
        (lambda r: r.update({"attempt": 1.0}), "invalid_attempt"),
        (lambda r: r.update({"attempt": "1"}), "invalid_attempt"),
        (lambda r: r.update({"check_id": ""}), "invalid_identifier"),
        (lambda r: r.update({"producer": "bad\nproducer"}), "invalid_identifier"),
    ],
)
def test_immutable_execution_schema_refusals(
    mutator: Any, expected_reason: str
) -> None:
    record = _make_execution()
    mutator(record)
    with pytest.raises(cdr.DecisionRefused) as exc:
        cdr.validate_immutable_execution(record)
    assert exc.value.reason == expected_reason


def test_equivalence_proof_schema_validation_and_refusals() -> None:
    execution = _make_execution()
    proof = _make_proof(execution)
    validated = cdr.EquivalenceProof.from_dict(proof)
    assert validated["execution_digest"] == cdr.record_digest(execution)
    assert validated.to_dict() == proof
    assert cdr.record_digest(validated) == cdr.record_digest(proof)

    extra = {**proof, "bonus": True}
    with pytest.raises(cdr.DecisionRefused) as exc_extra:
        cdr.validate_equivalence_proof(extra)
    assert exc_extra.value.reason == "invalid_schema"

    missing = dict(proof)
    del missing["relevant_base_digest"]
    with pytest.raises(cdr.DecisionRefused) as exc_missing:
        cdr.validate_equivalence_proof(missing)
    assert exc_missing.value.reason == "invalid_schema"

    bad_platform = {**proof, "platform": "windows/amd64"}
    with pytest.raises(cdr.DecisionRefused) as exc_plat:
        cdr.validate_equivalence_proof(bad_platform)
    assert exc_plat.value.reason == "invalid_platform"


def test_fresh_decision_schema_validation_and_refusals() -> None:
    decision, _, _, _ = _make_decision_bundle()
    validated = cdr.FreshDecision.from_dict(decision)
    assert validated["predecessor_commit"] == BASE_B1
    assert validated.to_dict() == decision
    assert cdr.record_digest(validated) == cdr.record_digest(decision)

    # Nested authority_binding and obligations must also be immutable.
    binding_any: Any = validated.authority_binding
    obligations_any: Any = validated.obligations["contracts"]
    with pytest.raises(TypeError):
        binding_any["generation"] = 99
    with pytest.raises(TypeError):
        obligations_any["execution_digest"] = _sha("x")

    bad_cases: list[tuple[dict[str, Any], str]] = [
        ({**decision, "target_ref": "main"}, "invalid_ref"),
        ({**decision, "target_ref": "refs/heads/../main"}, "invalid_ref"),
        ({**decision, "ordered_parents": []}, "invalid_parents"),
        ({**decision, "ordered_parents": [BASE_B1, BASE_B1]}, "invalid_parents"),
        ({**decision, "authority_binding": {"kind": "pr", "id": "1", "generation": 1}}, "invalid_authority_binding"),
        ({**decision, "authority_binding": {"kind": "claim", "id": "C1", "generation": True}}, "invalid_authority_binding"),
        ({**decision, "authority_binding": {"kind": "claim", "id": "C1", "generation": 0}}, "invalid_authority_binding"),
        ({**decision, "authority_binding": {"kind": "claim", "id": "C1", "generation": 1, "extra": 1}}, "invalid_authority_binding"),
        ({**decision, "required_checks": []}, "invalid_required_checks"),
        ({**decision, "required_checks": ["contracts", "contracts"]}, "invalid_required_checks"),
        (
            {
                **decision,
                "obligations": {
                    "contracts": {
                        "execution_digest": _sha("x"),
                        "equivalence_proof_digest": None,
                        "extra": 1,
                    }
                },
            },
            "invalid_obligations",
        ),
        (
            {
                **decision,
                "obligations": {
                    "contracts": {
                        "execution_digest": "short",
                        "equivalence_proof_digest": None,
                    }
                },
            },
            "invalid_obligations",
        ),
    ]
    for payload, expected in bad_cases:
        with pytest.raises(cdr.DecisionRefused) as exc:
            cdr.validate_fresh_decision(payload)
        assert exc.value.reason == expected


# ---------------------------------------------------------------------------
# verify_equivalence_proof behavior and refusal matrix
# ---------------------------------------------------------------------------


def test_verify_equivalence_proof_admits_cross_base_reuse_without_mutation() -> None:
    execution = _make_execution(base_commit=BASE_B1, tested_tree=TREE_T1)
    before_exec = copy.deepcopy(execution)
    before_digest = cdr.record_digest(execution)

    proof = _make_proof(execution, candidate_base=BASE_B2, candidate_tree=TREE_T2)
    ctx = _make_candidate_context(proof)

    verified = cdr.verify_equivalence_proof(
        execution,
        proof,
        candidate_context=ctx,
        trusted_producers=TRUSTED_PRODUCERS,
    )
    assert verified["execution_digest"] == before_digest
    assert verified["proof_digest"] == cdr.record_digest(proof)
    assert verified["check_id"] == "shard-0"
    assert execution == before_exec
    assert cdr.record_digest(execution) == before_digest


@pytest.mark.parametrize(
    ("exec_over", "proof_over", "ctx_over", "producers", "expected_reason"),
    [
        ({"producer": "rogue-runner"}, {}, {}, TRUSTED_PRODUCERS, "untrusted_producer"),
        ({}, {}, {}, TRUSTED_PRODUCERS[0], "untrusted_producer"),  # bare str must not match
        ({"status": "failed"}, {}, {}, TRUSTED_PRODUCERS, "execution_not_passed"),
        ({"status": "cancelled"}, {}, {}, TRUSTED_PRODUCERS, "execution_not_passed"),
        ({}, {"execution_digest": _sha("other-exec")}, {}, TRUSTED_PRODUCERS, "digest_mismatch"),
        ({}, {"check_id": "shard-1"}, {"check_id": "shard-1"}, TRUSTED_PRODUCERS, "check_mismatch"),
        ({}, {}, {"check_id": "shard-1"}, TRUSTED_PRODUCERS, "check_mismatch"),
        ({}, {}, {"input_closure_digest": _sha("drifted-input")}, TRUSTED_PRODUCERS, "input_closure_mismatch"),
        ({}, {"input_closure_digest": _sha("drifted-proof")}, {}, TRUSTED_PRODUCERS, "input_closure_mismatch"),
        ({}, {}, {"relevant_base_digest": _sha("base-file-changed")}, TRUSTED_PRODUCERS, "relevant_base_mismatch"),
        ({}, {}, {"selection_rules_digest": _sha("selection-v2")}, TRUSTED_PRODUCERS, "selection_rules_mismatch"),
        ({}, {}, {"definition_digest": _sha("definition-v2")}, TRUSTED_PRODUCERS, "definition_mismatch"),
        ({}, {}, {"plan_digest": _sha("plan-v2")}, TRUSTED_PRODUCERS, "plan_mismatch"),
        ({}, {}, {"toolchain_pins_digest": _sha("pins-v2")}, TRUSTED_PRODUCERS, "toolchain_pins_mismatch"),
        ({}, {}, {"platform": "linux/amd64"}, TRUSTED_PRODUCERS, "platform_mismatch"),
        ({"platform": "linux/amd64"}, {"platform": "linux/arm64"}, {"platform": "linux/arm64"}, TRUSTED_PRODUCERS, "platform_mismatch"),
        ({}, {}, {"candidate_tree": _oid("other-tree")}, TRUSTED_PRODUCERS, "candidate_mismatch"),
        ({}, {}, {"candidate_base": _oid("other-base")}, TRUSTED_PRODUCERS, "candidate_mismatch"),
        ({}, {}, {"repository": "OtherOrg/other-repo"}, TRUSTED_PRODUCERS, "repository_mismatch"),
        ({}, {}, {"comparison_policy": "other-policy-v2"}, TRUSTED_PRODUCERS, "policy_mismatch"),
        ({}, {}, {"executor_trust": "hosted-github-actions"}, TRUSTED_PRODUCERS, "executor_trust_mismatch"),
        ({}, {}, {"trusted_executor_trusts": ("hosted-github-actions",)}, TRUSTED_PRODUCERS, "executor_trust_mismatch"),
    ],
)
def test_verify_equivalence_proof_refusal_matrix(
    exec_over: dict[str, Any],
    proof_over: dict[str, Any],
    ctx_over: dict[str, Any],
    producers: Any,
    expected_reason: str,
) -> None:
    execution = _make_execution(**exec_over)
    proof = _make_proof(execution, **proof_over)
    ctx = _make_candidate_context(proof, **ctx_over)
    with pytest.raises(cdr.DecisionRefused) as exc:
        cdr.verify_equivalence_proof(
            execution,
            proof,
            candidate_context=ctx,
            trusted_producers=producers,
        )
    assert exc.value.reason == expected_reason


def test_verify_equivalence_proof_rejects_unknown_or_missing_context_fields() -> None:
    execution = _make_execution()
    proof = _make_proof(execution)
    ctx = _make_candidate_context(proof)

    with pytest.raises(cdr.DecisionRefused) as exc_extra:
        cdr.verify_equivalence_proof(
            execution,
            proof,
            candidate_context={**ctx, "unexpected": "x"},
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_extra.value.reason == "invalid_schema"

    missing_ctx = dict(ctx)
    del missing_ctx["relevant_base_digest"]
    with pytest.raises(cdr.DecisionRefused) as exc_missing:
        cdr.verify_equivalence_proof(
            execution,
            proof,
            candidate_context=missing_ctx,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_missing.value.reason == "invalid_schema"


# ---------------------------------------------------------------------------
# verify_fresh_decision behavior and refusal matrix
# ---------------------------------------------------------------------------


def test_verify_fresh_decision_happy_path_direct_executions() -> None:
    decision, candidate, executions, proofs = _make_decision_bundle()
    result = cdr.verify_fresh_decision(
        decision,
        candidate=candidate,
        executions_by_digest=executions,
        proofs_by_digest=proofs,
        trusted_producers=TRUSTED_PRODUCERS,
    )
    assert result["decision_digest"] == cdr.record_digest(decision)
    assert result["base_full_execution_digest"] == decision["base_full_execution_digest"]
    assert result["obligations"]["contracts"]["mode"] == "direct"
    assert result["obligations"]["shard-0"]["mode"] == "direct"


def test_verify_fresh_decision_happy_path_cross_base_equivalence_reuse() -> None:
    # shard-0 ran on B1/M1/T1; main moved via unrelated files to B2 -> merge M2/T2.
    old_shard0 = _make_execution(
        source_commit=MERGE_M1,
        base_commit=BASE_B1,
        tested_tree=TREE_T1,
        check_id="shard-0",
        run_id="run-100",
        job_id="job-shard-0",
    )
    before_old_shard0 = copy.deepcopy(old_shard0)
    proof = _make_proof(old_shard0, candidate_base=BASE_B2, candidate_tree=TREE_T2)

    base_full_b2 = _make_base_full(predecessor=BASE_B2)
    fresh_contracts = _make_execution(
        source_commit=MERGE_M2,
        base_commit=BASE_B2,
        tested_tree=TREE_T2,
        check_id="contracts",
        input_closure_digest=_sha("input-closure-contracts-b2"),
        definition_digest=_sha("definition-contracts"),
        run_id="run-201",
        job_id="job-contracts",
        evidence_digest=_sha("evidence-contracts-b2"),
    )

    old_shard0_d = cdr.record_digest(old_shard0)
    proof_d = cdr.record_digest(proof)
    base_full_d = cdr.record_digest(base_full_b2)
    contracts_d = cdr.record_digest(fresh_contracts)

    decision: dict[str, Any] = {
        "schema_version": 1,
        "kind": "cv-fresh-decision-v1",
        "repository": REPO,
        "target_ref": "refs/heads/main",
        "predecessor_commit": BASE_B2,
        "head_commit": HEAD_H1,
        "tested_commit": MERGE_M2,
        "tested_tree": TREE_T2,
        "ordered_parents": [BASE_B2, HEAD_H1],
        "authority_binding": {
            "kind": "ticket",
            "id": "CV-453",
            "generation": 2,
        },
        "policy_digest": _sha("policy-v1"),
        "plan_digest": _sha("plan-v1"),
        "base_full_execution_digest": base_full_d,
        "required_checks": ["contracts", "shard-0"],
        "obligations": {
            "contracts": {
                "execution_digest": contracts_d,
                "equivalence_proof_digest": None,
            },
            "shard-0": {
                "execution_digest": old_shard0_d,
                "equivalence_proof_digest": proof_d,
            },
        },
    }
    candidate: dict[str, Any] = {
        "repository": REPO,
        "target_ref": "refs/heads/main",
        "predecessor_commit": BASE_B2,
        "head_commit": HEAD_H1,
        "tested_commit": MERGE_M2,
        "tested_tree": TREE_T2,
        "ordered_parents": [BASE_B2, HEAD_H1],
        "authority_binding": {
            "kind": "ticket",
            "id": "CV-453",
            "generation": 2,
        },
        "policy_digest": _sha("policy-v1"),
        "plan_digest": _sha("plan-v1"),
        "check_contexts": {
            "shard-0": {
                "input_closure_digest": old_shard0["input_closure_digest"],
                "relevant_base_digest": proof["relevant_base_digest"],
                "selection_rules_digest": old_shard0["selection_rules_digest"],
                "definition_digest": old_shard0["definition_digest"],
                "toolchain_pins_digest": old_shard0["toolchain_pins_digest"],
                "platform": old_shard0["platform"],
            }
        },
    }

    result = cdr.verify_fresh_decision(
        decision,
        candidate=candidate,
        executions_by_digest={
            base_full_d: base_full_b2,
            contracts_d: fresh_contracts,
            old_shard0_d: old_shard0,
        },
        proofs_by_digest={proof_d: proof},
        trusted_producers=TRUSTED_PRODUCERS,
    )
    assert result["obligations"]["contracts"]["mode"] == "direct"
    assert result["obligations"]["shard-0"]["mode"] == "equivalence_proof"
    assert result["obligations"]["shard-0"]["equivalence_proof_digest"] == proof_d
    assert old_shard0 == before_old_shard0


@pytest.mark.parametrize(
    ("candidate_override", "expected_reason"),
    [
        ({"repository": "OtherOrg/other-repo"}, "repository_mismatch"),
        ({"target_ref": "refs/heads/release"}, "target_ref_mismatch"),
        ({"predecessor_commit": BASE_B2}, "predecessor_mismatch"),
        ({"head_commit": HEAD_H2}, "head_mismatch"),
        ({"tested_commit": MERGE_M2}, "tested_commit_mismatch"),
        ({"tested_tree": TREE_T2}, "tested_tree_mismatch"),
        ({"ordered_parents": [HEAD_H1, BASE_B1]}, "parent_mismatch"),
        ({"ordered_parents": [BASE_B1]}, "parent_mismatch"),
        (
            {
                "authority_binding": {
                    "kind": "claim",
                    "id": "CI-DECISION-RECORDS-001",
                    "generation": 2,
                }
            },
            "authority_binding_mismatch",
        ),
        (
            {
                "authority_binding": {
                    "kind": "ticket",
                    "id": "CI-DECISION-RECORDS-001",
                    "generation": 1,
                }
            },
            "authority_binding_mismatch",
        ),
        ({"policy_digest": _sha("policy-v2")}, "policy_mismatch"),
        ({"plan_digest": _sha("plan-v2")}, "plan_mismatch"),
    ],
)
def test_verify_fresh_decision_candidate_binding_refusals(
    candidate_override: dict[str, Any], expected_reason: str
) -> None:
    decision, candidate, executions, proofs = _make_decision_bundle()
    candidate.update(candidate_override)
    with pytest.raises(cdr.DecisionRefused) as exc:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc.value.reason == expected_reason


def test_verify_fresh_decision_refuses_unqualified_base_full() -> None:
    # 1. Missing base_full execution
    decision, candidate, executions, proofs = _make_decision_bundle()
    del executions[decision["base_full_execution_digest"]]
    with pytest.raises(cdr.DecisionRefused) as exc_missing:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_missing.value.reason == "base_full_unqualified"

    # 2. Failed base_full execution
    decision, candidate, executions, proofs = _make_decision_bundle()
    failed_base = _make_base_full(predecessor=BASE_B1, status="failed")
    failed_d = cdr.record_digest(failed_base)
    decision["base_full_execution_digest"] = failed_d
    executions[failed_d] = failed_base
    with pytest.raises(cdr.DecisionRefused) as exc_failed:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_failed.value.reason == "base_full_unqualified"

    # 3. Base full built on wrong predecessor commit
    decision, candidate, executions, proofs = _make_decision_bundle()
    wrong_base = _make_base_full(predecessor=BASE_B2)
    wrong_d = cdr.record_digest(wrong_base)
    decision["base_full_execution_digest"] = wrong_d
    executions[wrong_d] = wrong_base
    with pytest.raises(cdr.DecisionRefused) as exc_commit:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_commit.value.reason == "base_full_unqualified"

    # 4. Partial check masquerading as base full
    decision, candidate, executions, proofs = _make_decision_bundle()
    partial_base = _make_base_full(predecessor=BASE_B1, check_id="shard-0")
    partial_d = cdr.record_digest(partial_base)
    decision["base_full_execution_digest"] = partial_d
    executions[partial_d] = partial_base
    with pytest.raises(cdr.DecisionRefused) as exc_partial:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_partial.value.reason == "base_full_unqualified"

    # 5. Untrusted base full producer
    decision, candidate, executions, proofs = _make_decision_bundle()
    untrusted_base = _make_base_full(predecessor=BASE_B1, producer="rogue-ci")
    untrusted_d = cdr.record_digest(untrusted_base)
    decision["base_full_execution_digest"] = untrusted_d
    executions[untrusted_d] = untrusted_base
    with pytest.raises(cdr.DecisionRefused) as exc_untrusted:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_untrusted.value.reason == "base_full_unqualified"


def test_verify_fresh_decision_refuses_obligation_gaps_tampering_and_stale_attempts() -> None:
    # Missing obligation for required check
    decision, candidate, executions, proofs = _make_decision_bundle()
    del decision["obligations"]["shard-0"]
    with pytest.raises(cdr.DecisionRefused) as exc_miss:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_miss.value.reason == "obligation_missing"

    # Extra obligation not in required_checks
    decision, candidate, executions, proofs = _make_decision_bundle()
    decision["obligations"]["extra-check"] = {
        "execution_digest": decision["obligations"]["shard-0"]["execution_digest"],
        "equivalence_proof_digest": None,
    }
    with pytest.raises(cdr.DecisionRefused) as exc_extra:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_extra.value.reason == "obligation_extra"

    # Tampered execution under existing digest key
    decision, candidate, executions, proofs = _make_decision_bundle()
    shard0_d = decision["obligations"]["shard-0"]["execution_digest"]
    executions[shard0_d] = {**executions[shard0_d], "evidence_digest": _sha("tampered")}
    with pytest.raises(cdr.DecisionRefused) as exc_tamper:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_tamper.value.reason == "digest_mismatch"

    # Stale attempt: newer trusted attempt exists in executions_by_digest for same run/job
    decision, candidate, executions, proofs = _make_decision_bundle()
    newer_failed = _make_execution(
        source_commit=MERGE_M1,
        base_commit=BASE_B1,
        tested_tree=TREE_T1,
        check_id="shard-0",
        run_id="run-200",
        job_id="job-shard-0",
        attempt=2,
        status="failed",
    )
    executions[cdr.record_digest(newer_failed)] = newer_failed
    with pytest.raises(cdr.DecisionRefused) as exc_stale:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_stale.value.reason == "stale_attempt"

    # Untrusted higher attempt must NOT DoS a valid trusted attempt
    decision, candidate, executions, proofs = _make_decision_bundle()
    rogue_attempt = _make_execution(
        source_commit=MERGE_M1,
        base_commit=BASE_B1,
        tested_tree=TREE_T1,
        check_id="shard-0",
        run_id="run-200",
        job_id="job-shard-0",
        attempt=99,
        producer="untrusted-actor",
        status="failed",
    )
    executions[cdr.record_digest(rogue_attempt)] = rogue_attempt
    res = cdr.verify_fresh_decision(
        decision,
        candidate=candidate,
        executions_by_digest=executions,
        proofs_by_digest=proofs,
        trusted_producers=TRUSTED_PRODUCERS,
    )
    assert res["decision_digest"] == cdr.record_digest(decision)

    # Stale attempt via explicit candidate min_attempts
    decision, candidate, executions, proofs = _make_decision_bundle()
    candidate["min_attempts"] = {"shard-0": 2}
    with pytest.raises(cdr.DecisionRefused) as exc_min:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_min.value.reason == "stale_attempt"


def test_verify_fresh_decision_refuses_direct_execution_drift_and_missing_proof_context() -> None:
    # Direct execution from old base B1 presented for B2 without an EquivalenceProof
    decision, candidate, executions, proofs = _make_decision_bundle(
        predecessor=BASE_B2, tested_commit=MERGE_M2, tested_tree=TREE_T2
    )
    old_base_exec = _make_execution(
        source_commit=MERGE_M2,
        base_commit=BASE_B1,
        tested_tree=TREE_T2,
        check_id="shard-0",
        run_id="run-200",
        job_id="job-shard-0",
    )
    old_d = cdr.record_digest(old_base_exec)
    decision["obligations"]["shard-0"]["execution_digest"] = old_d
    executions[old_d] = old_base_exec
    with pytest.raises(cdr.DecisionRefused) as exc_base:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_base.value.reason == "predecessor_mismatch"

    # Equivalence proof without candidate check_contexts fails closed
    decision, candidate, executions, proofs = _make_decision_bundle(
        predecessor=BASE_B2, tested_commit=MERGE_M2, tested_tree=TREE_T2
    )
    old_shard0 = _make_execution(
        source_commit=MERGE_M1,
        base_commit=BASE_B1,
        tested_tree=TREE_T1,
        check_id="shard-0",
    )
    proof = _make_proof(old_shard0, candidate_base=BASE_B2, candidate_tree=TREE_T2)
    old_d = cdr.record_digest(old_shard0)
    proof_d = cdr.record_digest(proof)
    decision["obligations"]["shard-0"] = {
        "execution_digest": old_d,
        "equivalence_proof_digest": proof_d,
    }
    executions[old_d] = old_shard0
    proofs[proof_d] = proof
    with pytest.raises(cdr.DecisionRefused) as exc_ctx:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_ctx.value.reason == "candidate_mismatch"


def test_verify_fresh_decision_missing_records_untrusted_non_passed_and_immutability() -> None:
    # Uncatalogued refusal reason is rejected by DecisionRefused
    with pytest.raises(ValueError, match="uncatalogued refusal reason"):
        cdr.DecisionRefused("not_in_closed_vocabulary")

    # from_json rejects duplicate keys
    raw_exec = _make_execution()
    dup_json = json.dumps(raw_exec)[:-1] + ', "status": "passed"}'
    with pytest.raises(cdr.DecisionRefused) as exc_dup:
        cdr.ImmutableExecution.from_json(dup_json)
    assert exc_dup.value.reason == "duplicate_json_key"

    # Missing obligation execution
    decision, candidate, executions, proofs = _make_decision_bundle()
    del executions[decision["obligations"]["shard-0"]["execution_digest"]]
    with pytest.raises(cdr.DecisionRefused) as exc_exec_miss:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_exec_miss.value.reason == "execution_missing"

    # Obligation execution untrusted producer
    decision, candidate, executions, proofs = _make_decision_bundle()
    bad_prod = _make_execution(
        source_commit=MERGE_M1,
        base_commit=BASE_B1,
        tested_tree=TREE_T1,
        check_id="shard-0",
        producer="untrusted-ci",
    )
    bad_prod_d = cdr.record_digest(bad_prod)
    decision["obligations"]["shard-0"]["execution_digest"] = bad_prod_d
    executions[bad_prod_d] = bad_prod
    with pytest.raises(cdr.DecisionRefused) as exc_prod:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_prod.value.reason == "untrusted_producer"

    # Obligation execution cancelled
    decision, candidate, executions, proofs = _make_decision_bundle()
    cancelled = _make_execution(
        source_commit=MERGE_M1,
        base_commit=BASE_B1,
        tested_tree=TREE_T1,
        check_id="shard-0",
        status="cancelled",
    )
    cancelled_d = cdr.record_digest(cancelled)
    decision["obligations"]["shard-0"]["execution_digest"] = cancelled_d
    executions[cancelled_d] = cancelled
    with pytest.raises(cdr.DecisionRefused) as exc_cancel:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_cancel.value.reason == "execution_not_passed"

    # Missing equivalence proof in proofs_by_digest
    decision, candidate, executions, proofs = _make_decision_bundle()
    decision["obligations"]["shard-0"]["equivalence_proof_digest"] = _sha("missing-proof")
    with pytest.raises(cdr.DecisionRefused) as exc_proof_miss:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_proof_miss.value.reason == "proof_missing"

    # Candidate requires extra check missing from decision
    decision, candidate, executions, proofs = _make_decision_bundle()
    candidate["required_checks"] = ["contracts", "shard-0", "shard-1"]
    with pytest.raises(cdr.DecisionRefused) as exc_req:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_req.value.reason == "obligation_missing"

    # Direct execution platform drift caught when candidate check_contexts pins platform
    decision, candidate, executions, proofs = _make_decision_bundle()
    candidate["check_contexts"] = {"shard-0": {"platform": "linux/amd64"}}
    with pytest.raises(cdr.DecisionRefused) as exc_plat:
        cdr.verify_fresh_decision(
            decision,
            candidate=candidate,
            executions_by_digest=executions,
            proofs_by_digest=proofs,
            trusted_producers=TRUSTED_PRODUCERS,
        )
    assert exc_plat.value.reason == "platform_mismatch"

    # Verify non-mutation of all inputs on happy path
    decision, candidate, executions, proofs = _make_decision_bundle()
    snap_dec = copy.deepcopy(decision)
    snap_cand = copy.deepcopy(candidate)
    snap_execs = copy.deepcopy(executions)
    snap_proofs = copy.deepcopy(proofs)
    cdr.verify_fresh_decision(
        decision,
        candidate=candidate,
        executions_by_digest=executions,
        proofs_by_digest=proofs,
        trusted_producers=TRUSTED_PRODUCERS,
    )
    assert decision == snap_dec
    assert candidate == snap_cand
    assert executions == snap_execs
    assert proofs == snap_proofs
