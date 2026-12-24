"""Cycle telemetry contracts over synthetic completed records."""

import importlib.machinery
import importlib.util
import json
import sqlite3
import subprocess
import sys
import uuid
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def core():
    source = Path(__file__).resolve().parents[1] / "dot_local/bin/executable_dbsctrctl"
    loader = importlib.machinery.SourceFileLoader("cycle_telemetry", str(source))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_automatic_timing_without_primary_coverage_stays_partial(core):
    spans = {"cycle-fixture": [{"operation": "task", "started_at": 20, "finished_at": 40,
                               "attribution": "unavailable", "result": "passed"}]}
    records = [{"cycle_id": "cycle-fixture", "created_at": "2026-12-22T00:00:00Z",
                "completed_at": "2026-12-22T00:00:00.050Z"}]
    report = core.cycle_performance(records, spans, {})
    assert report["counts"] == {"completed": 1, "complete": 0, "partial": 1, "unavailable": 0}
    assert report["coverage_basis_points"] == 0
    assert report["autonomous_runtime_ms"]["p50"] == "unavailable"


def test_native_observations_stay_out_of_primary_and_public_totals(core):
    records = [{"cycle_id": "cycle-fixture", "created_at": "2026-12-22T00:00:00Z",
                "completed_at": "2026-12-22T00:00:01Z"}]
    samples = {"cycle-fixture": {"status": None, "native_runtime": {
        "schema_version": 1, "status": "complete", "implementation_ms": 250, "operator_wait_ms": 200}}}
    private = core.cycle_performance_v2(records, {}, {}, samples)
    assert private["native_runtime"]["implementation_ms"]["p50"] == 250
    assert private["native_runtime"]["operator_wait_ms"]["p50"] == 200
    assert private["phases"]["implementation_ms"]["p50"] == "unavailable"
    assert "native_runtime" not in core.cycle_performance_v2(records, {}, {}, samples, public_cohort=True)
    assert "native_runtime" not in core.cycle_performance(records, {}, {}, samples)


def test_primary_timeline_counts_each_active_millisecond_once(core):
    segments = [
        ("implementation", 10, 80),
        ("operator_wait", 80, 110),
        ("remote_proof", 110, 140),
        ("delivery", 140, 160),
        ("external_wait", 160, 180),
        ("delivery", 180, 200),
    ]
    operations = [
        ("begin_ms", 0, 10),
        ("gate_evidence_ms", 20, 40),
        ("gate_commit_ms", 50, 60),
        ("remote_proof_ms", 120, 130),
        ("delivery_ms", 145, 155),
    ]
    assert core.telemetry_phase_totals(segments, operations) == {
        "begin_ms": 10, "implementation_ms": 40, "gate_evidence_ms": 20,
        "gate_commit_ms": 10, "remote_proof_ms": 30, "delivery_ms": 40,
    }


@pytest.mark.parametrize("segments,operations", [
    ([("implementation", 10, 25), ("operator_wait", 25, 30)], [("gate_evidence_ms", 20, 26)]),
    ([("unknown", 10, 30)], []),
    ([("implementation", 10, 20), ("delivery", 21, 30)], []),
    ([("operator_wait", 10, 30)], []),
    ([("implementation", 10, 30)], [("gate_evidence_ms", 26, 20)]),
])
def test_unreconciled_primary_timeline_gets_no_phase_totals(core, segments, operations):
    assert core.telemetry_phase_totals(segments, [("begin_ms", 0, 10), *operations]) is None


def test_overlapping_attempts_use_specific_phase_precedence(core):
    assert core.telemetry_phase_totals(
        [("delivery", 10, 90)],
        [("begin_ms", 0, 10), ("delivery_ms", 15, 80),
         ("gate_evidence_ms", 20, 40), ("gate_evidence_ms", 30, 45), ("gate_commit_ms", 37, 50)],
    ) == {
        "begin_ms": 10, "implementation_ms": 0, "gate_evidence_ms": 17,
        "gate_commit_ms": 13, "remote_proof_ms": 0, "delivery_ms": 50,
    }


def test_specific_operation_overrides_primary_activity(core):
    totals = core.telemetry_phase_totals(
        [("remote_proof", 10, 30), ("delivery", 30, 50)],
        [("begin_ms", 0, 10), ("gate_commit_ms", 15, 20), ("remote_proof_ms", 35, 45)],
    )
    assert totals == {
        "begin_ms": 10, "implementation_ms": 0, "gate_evidence_ms": 0,
        "gate_commit_ms": 5, "remote_proof_ms": 25, "delivery_ms": 10,
    }


def test_cycle_performance_schema_two_is_opt_in_and_redacts_filter_values(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    source = Path(__file__).resolve().parents[1] / "dot_local/bin/executable_dbsctrctl"
    state = tmp_path / "private-state"
    command = [sys.executable, str(source), "cycle-performance", "--json", "--state-root", str(state),
               "--context", "PRIVATE_FILTER_SENTINEL"]

    def run(*extra, value=None):
        return subprocess.run([*command, *extra], cwd=tmp_path, input=value,
                              text=True, capture_output=True, timeout=20)

    default = run()
    assert default.returncode == 0
    assert default.stdout == run("--schema-version", "1").stdout
    result = run("--schema-version", "2")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert set(report) == {"schema_version", "selection", "filters", "counts", "coverage_basis_points",
                           "autonomous_runtime_ms", "calendar_elapsed_ms", "phases", "quality",
                           "reasons", "proof", "merge_latency_ms"}
    assert report["filters"] == ["context"] and "PRIVATE_FILTER_SENTINEL" not in result.stdout
    assert report["phases"]["implementation_ms"] == {
        "available": 0, "partial": 0, "unavailable": 0, "not_applicable": 0,
        "p50": "unavailable", "p90": "unavailable",
    }
    assert not state.exists()
    rejected = run("--schema-version", "2", "--public-selection", "-",
                   value='{"schema_version":1,"publications":[{"pull_request":1,"head":"' + "a" * 40 + '"}]}')
    assert (rejected.returncode, rejected.stdout, rejected.stderr) == (1, "", "dbsctrctl: public_selection_unavailable\n")


def test_explicit_primary_coverage_reconciles_legacy_registration(core, tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    start = core.telemetry_stamp() - 1000
    iso = lambda stamp: core.datetime.fromtimestamp(stamp / 1000, core.timezone.utc).isoformat()
    record = {"cycle_id": "fixture", "created_at": iso(start + 5), "worktree": {
        "id": "checkout", "base_commit": "a" * 40, "branch": "fixture"}}
    register, delivery = str(uuid.uuid4()), str(uuid.uuid4())
    with closing(sqlite3.connect(":memory:")) as connection:
        put = lambda kind, key, stamp, payload: core.telemetry_write(
            connection, tmp_path, record, kind, key, stamp, payload)
        put("operation", register, start + 10,
            core.telemetry_operation_payload("begin", start, start + 10, "passed", legacy=True))
        put("operation", delivery, start + 80,
            core.telemetry_operation_payload("final-push", start + 55, start + 80, "passed", legacy=True))
        put("marker", "1", start + 11, {"from": "implementation", "to": "implementation", "sequence": 1})
        put("marker", "2", start + 40, {"from": "implementation", "to": "operator_wait", "sequence": 2})
        put("marker", "3", start + 50, {"from": "operator_wait", "to": "delivery", "sequence": 3})
        record["state"] = "completed"
        record["completed_at"] = iso(start + 79)
        result = core.telemetry_marker(connection, tmp_path, record, 4, "delivery", "completed")
        assert result["status"] == "recorded"
        assert core.telemetry_marker(connection, tmp_path, record, 4, "delivery", "completed")["status"] == "replayed"
        observations = core.telemetry_rows(connection, tmp_path, record)
    spans = [{"span_id": key, "attribution": "unavailable", "operation": "task",
              "started_at": left, "finished_at": right, "result": "passed"} for key, left, right in
             ((register, start, start + 10), (delivery, start + 55, start + 80))]
    sample = core.telemetry_reconciled_sample(record, spans, observations)
    assert sample["status"] == "complete"
    assert sample["phases"]["begin_ms"] == 10
    assert sample["phases"]["implementation_ms"] == 30
    assert sample["phases"]["delivery_ms"] == 29
    assert core.telemetry_reconciled_sample(record, spans[1:], observations)["status"] == "partial"

    evidence_id = "ev-" + "a" * 32
    record["evidence"] = {"items": {evidence_id: {"result": "failed"}}}
    evidence = core.telemetry_operation_payload(
        "record-evidence", start + 20, start + 25, "failed", legacy=False,
        receipt=["ev-" + "b" * 32, "failed"],
    )
    observations.append(("operation", str(uuid.uuid4()), start + 25, evidence))
    assert core.telemetry_reconciled_sample(record, spans, observations)["status"] == "partial"
    evidence["receipt"] = [evidence_id, "failed"]
    assert core.telemetry_reconciled_sample(record, spans, observations)["phases"]["gate_evidence_ms"] == 5

    preservation = str(uuid.uuid4())
    spans.append({"span_id": preservation, "attribution": "unavailable", "operation": "task",
                  "started_at": start + 25, "finished_at": start + 30, "result": "passed"})
    assert core.telemetry_reconciled_sample(record, spans, observations)["status"] == "partial"
    observations.append(("operation", preservation, start + 30, core.telemetry_operation_payload(
        "record-dvc-push", start + 25, start + 30, "passed", legacy=True)))
    assert core.telemetry_reconciled_sample(record, spans, observations)["status"] == "complete"


def test_malformed_optional_timing_does_not_break_legacy_or_filtered_reports(core, tmp_path, monkeypatch, capsys):
    state = tmp_path / "state"
    records = [
        {"cycle_id": cycle, "context": cycle, "created_at": "2026-12-22T00:00:00Z",
         "completed_at": "2026-12-22T00:00:01Z"} for cycle in ("broken", "selected")
    ]
    with core.review_lock(state), closing(core.ensure_ledger_for_write(state)) as connection, connection:
        core.telemetry_relation(connection, create=True)
        connection.execute("INSERT INTO cycle_telemetry_v1 VALUES (?,?,?,?,?,?)",
                           ("broken", "a" * 64, "loss", "loss", core.telemetry_stamp(), '{"PRIVATE_KEY":1}'))
    monkeypatch.setattr(core, "root_dir", lambda: tmp_path)
    monkeypatch.setattr(core, "completed_cycle_records", lambda _: records)
    args = core.parser().parse_args(["cycle-performance", "--json", "--state-root", str(state)])
    args.func(args)
    legacy = capsys.readouterr()
    assert not legacy.err
    assert json.loads(legacy.out)["counts"]["unavailable"] == 2
    args.schema_version, args.context = 2, "selected"
    args.func(args)
    filtered = capsys.readouterr()
    assert not filtered.err
    assert json.loads(filtered.out)["counts"] == {"completed": 1, "complete": 0, "partial": 0, "unavailable": 1}


def test_public_selection_binds_publication_head_without_forge_access(core, tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/project.git"],
                   cwd=tmp_path, check=True, capture_output=True)
    head = "a" * 40
    record = {"cycle_id": "PRIVATE_CYCLE_SENTINEL", "state": "completed", "delivery_intent": "draft_pr",
              "context": "fixture", "delivery": {"remote": "origin",
                                                "github": {"host": "github.com", "repository": "example/project"}},
              "publication": {"head": head, "pull_request": {"number": 17}}}
    request = {"schema_version": 1, "publications": [{"pull_request": 17, "head": head}]}
    selected = core.telemetry_public_cohort(tmp_path, [record], {"context": "fixture"}, json.dumps(request).encode())
    assert selected == [record]
    aggregate = core.cycle_performance_v2(selected, {}, {}, {}, public_cohort=True)
    assert aggregate["selection"] == "public_cohort"
    assert aggregate["counts"]["completed"] == 1
    assert "PRIVATE_CYCLE_SENTINEL" not in core.telemetry_report_json(aggregate)
    with pytest.raises(RuntimeError, match="^public_selection_unavailable$"):
        core.telemetry_public_cohort(tmp_path, [record], {"context": "another"}, json.dumps(request).encode())


def test_automatic_operations_keep_unavailable_native_identity(core, tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    ticks = iter((10, 20, 30, 40))
    base = core.telemetry_stamp() - 100
    record = {"schema_version": 5, "cycle_id": "fixture", "gates": {"behavior": {"result": "failed"}},
              "created_at": core.datetime.fromtimestamp((base + 15) / 1000, core.timezone.utc).isoformat(),
              "worktree": {"id": "checkout", "base_commit": "a" * 40, "branch": "fixture"}}
    policy = {"release_commit": "a" * 40, "settings": {"schema_version": 1, "features": []},
              "feedback": core.workflow_feedback_policy(None)}
    monkeypatch.setattr(core, "root_dir", lambda: tmp_path)
    monkeypatch.setattr(core, "review_root", lambda: state)
    monkeypatch.setattr(core, "workflow_effective_policy", lambda _: policy)
    monkeypatch.setattr(core, "workflow_cycle", lambda *_: record)
    monkeypatch.setattr(core, "telemetry_record_eligible", lambda _: True)
    monkeypatch.setattr(core, "telemetry_stamp", lambda: base + next(ticks, 40))
    monotone = iter((10, 20, 30, 40))
    monkeypatch.setattr(core.time, "monotonic_ns", lambda: next(monotone) * 1_000_000)
    registration = core.workflow_operation_start(SimpleNamespace(command="begin", preflight=False))
    core.workflow_operation_finish(registration, True)
    operation = core.workflow_operation_start(SimpleNamespace(command="record-evidence", gate="behavior"))
    core.workflow_operation_finish(operation, True)
    with core.workflow_phase_owner() as connection:
        rows = core.telemetry_rows(connection, tmp_path, record)
        assert {row[3]["command"]: row[3]["result"] for row in rows} == {
            "begin": "passed", "record-evidence": "failed",
        }
        assert connection.execute(
            "SELECT DISTINCT attribution FROM phase_spans"
        ).fetchall() == [("unavailable",)]


def test_gate_reasons_follow_persisted_counter_semantics(core):
    record = {"schema_version": 5, "gates": {gate: {
        "applicability": "required", "result": "passed" if gate in ("behavior", "spec", "contract") else "pending",
    } for gate in core.GATES}}
    pending = {}
    token = core.TELEMETRY_COUNTERS.set(pending)
    try:
        core.apply_gate_result(record, "behavior", "failed", failure_reason="validator_failed")
        core.apply_gate_result(record, "behavior", "failed", failure_reason="validator_failed")
        core.apply_gate_result(record, "behavior", "passed")
    finally:
        core.TELEMETRY_COUNTERS.reset(token)
    reasons = {}
    for observed in pending[id(record)]:
        reasons.setdefault(observed["metric"], {})[observed["ordinal"]] = observed["reason"]
    record.update(cycle_id="fixture", created_at="2026-12-22T00:00:00Z", completed_at="2026-12-22T00:00:01Z")
    sample = {"status": "partial", "phases": {}, "reasons": reasons}
    report = core.cycle_performance_v2([record], {}, {}, {"fixture": sample})
    assert report["quality"] == {"gate_failures": 1, "gate_reopenings": 2, "remediation_rounds": 1}
    assert report["reasons"]["gate_failures"]["validator_failed"] == 1
    assert report["reasons"]["gate_reopenings"]["upstream_failed"] == 2
    assert report["reasons"]["remediation_rounds"]["passed_after_failure"] == 1
    assert all(sum(report["reasons"][metric].values()) == count for metric, count in report["quality"].items())


def test_fifty_synthetic_cycle_bindings_keep_cohort_aggregates_stable(core, tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    records = [{"cycle_id": f"cycle-{index:02}", "created_at": "2026-12-22T00:00:00Z",
                "metrics": {"gate_failure_count": 1},
                "worktree": {"id": f"checkout-{index:02}", "base_commit": "a" * 40, "branch": f"fixture-{index:02}"}}
               for index in range(50)]
    with closing(sqlite3.connect(":memory:")) as connection:
        for record in records[::2] + records[1::2]:
            core.telemetry_write(connection, tmp_path, record, "counter", "gate_failures:1", core.telemetry_stamp(), {
                "metric": "gate_failures", "ordinal": 1, "reason": "timeout", "gate": "behavior", "trigger": "behavior",
            })
        samples = {record["cycle_id"]: core.telemetry_reconciled_sample(
            record, [], core.telemetry_rows(connection, tmp_path, record)) for record in records}
        with pytest.raises(RuntimeError, match="^cycle_telemetry_unavailable$"):
            core.telemetry_rows(connection, tmp_path, {**records[1], "worktree": records[0]["worktree"]})
    first = core.cycle_performance_v2(records, {}, {}, samples)
    second = core.cycle_performance_v2(reversed(records), {}, {}, samples)
    assert core.telemetry_report_json(first) == core.telemetry_report_json(second)
    assert first["counts"] == {"completed": 50, "complete": 0, "partial": 0, "unavailable": 50}
    assert first["reasons"]["gate_failures"]["timeout"] == 50
