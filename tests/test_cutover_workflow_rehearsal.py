"""Tests for the Dagger CI cutover workflow rehearsal, fixture tool, and renderer."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
REHEARSAL_WORKFLOW = ROOT / ".github/workflows/test-cutover-rehearsal.yml"
PROD_WORKFLOW = ROOT / ".github/workflows/test.yml"
EXPECTED_RENDER = ROOT / "tests/fixtures/cutover_workflow/test.yml.expected"
RENDERER_SCRIPT = ROOT / ".github/ci/render_cutover_workflow.py"
FIXTURE_SCRIPT = ROOT / ".github/ci/rehearsal_cutover_fixture.py"
GATE_SCRIPT = ROOT / ".github/ci/verify_cutover_gate.py"
HARDENING_TEST = ROOT / "tests/test_gha_workflow_hardening.py"

CLOSED_DELTA_IDS = frozenset(
    {
        "workflow-name",
        "triggers",
        "job-name",
        "scenario",
        "evidence-source",
        "expectation",
    }
)

SCENARIO_EXPECTATIONS: dict[str, dict[str, Any]] = {
    "cold": {
        "mode": "cold_hosted_full",
        "reason": "cutover_disabled_by_operator",
        "shard_count": 16,
        "hold_integration": False,
        "gate_exit": 0,
    },
    "enabled": {
        "mode": "hosted_dagger_full",
        "reason": "local_unavailable_ownership_settled",
        "shard_count": 16,
        "hold_integration": False,
        "gate_exit": 0,
    },
    "verified": {
        "mode": "verified_zero_execution",
        "reason": "all_obligations_verified",
        "shard_count": 0,
        "hold_integration": False,
        "gate_exit": 0,
    },
    "selective": {
        "mode": "selective_hosted_uncovered",
        "reason": "selective_reuse_uncovered_obligations",
        "shard_count": 2,
        "hold_integration": False,
        "gate_exit": 0,
    },
    "held": {
        "mode": "refused",
        "reason": "integration_window_held",
        "shard_count": 0,
        "hold_integration": True,
        "gate_exit": 1,
    },
    "tampered": {
        "mode": "refused",
        "reason": "digest_mismatch",
        "shard_count": 0,
        "hold_integration": False,
        "gate_exit": 1,
    },
}


def _load_module(name: str, path: Path) -> Any:
    assert path.is_file(), f"missing module: {path}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _parse_yaml(text: str) -> dict[str, Any]:
    hardening = _load_module("gha_hardening_for_rehearsal", HARDENING_TEST)
    return hardening.parse_workflow_yaml(text)


def _create_merge_repo(repo_dir: Path) -> dict[str, str]:
    """Create a real local Git repository whose HEAD is a two-parent merge commit."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_")
    }
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def git(*args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=repo_dir,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return proc.stdout.strip()

    git("init", "-b", "main")
    git("config", "user.name", "Rehearsal CI")
    git("config", "user.email", "rehearsal@example.invalid")
    git("config", "commit.gpgsign", "false")

    (repo_dir / "README.md").write_text("base\n", encoding="utf-8")
    git("add", "README.md")
    git("commit", "-m", "Base commit")
    base_0 = git("rev-parse", "HEAD")

    git("checkout", "-b", "feature")
    (repo_dir / "feature.txt").write_text("feature change\n", encoding="utf-8")
    git("add", "feature.txt")
    git("commit", "-m", "Feature commit")
    head_commit = git("rev-parse", "HEAD")

    git("checkout", "main")
    (repo_dir / "main.txt").write_text("main advance\n", encoding="utf-8")
    git("add", "main.txt")
    git("commit", "-m", "Advance main")
    predecessor_commit = git("rev-parse", "HEAD")

    git("merge", "--no-ff", "feature", "-m", "Synthetic PR merge commit")
    tested_commit = git("rev-parse", "HEAD")
    tested_tree = git("rev-parse", "HEAD^{tree}")
    parents = git("rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
    assert parents == [predecessor_commit, head_commit]
    assert base_0 != predecessor_commit
    return {
        "predecessor_commit": predecessor_commit,
        "head_commit": head_commit,
        "tested_commit": tested_commit,
        "tested_tree": tested_tree,
    }


def _run_fixture(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(FIXTURE_SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def _assert_all_lines_labeled(proc: subprocess.CompletedProcess[str]) -> None:
    combined = [
        line
        for stream in (proc.stdout, proc.stderr)
        for line in stream.splitlines()
        if line.strip()
    ]
    assert combined, "fixture tool must emit labeled output"
    for line in combined:
        assert line.startswith("[REHEARSAL-ONLY] "), f"unlabeled line: {line!r}"


def test_fixture_tool_refuses_without_acknowledgement_and_writes_nothing(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _create_merge_repo(repo)
    policy_out = tmp_path / "out/policy.json"
    cand_out = tmp_path / "out/candidate.json"
    bundle_out = tmp_path / "out/bundle.json"

    refused_cand = _run_fixture(
        [
            "candidate",
            "--repo-root",
            str(repo),
            "--repository",
            "Saltiola7/dotfiles-ai",
            "--target-ref",
            "refs/heads/main",
            "--actor",
            "rehearsal-actor",
            "--is-fork",
            "false",
            "--attempt",
            "1",
            "--policy-out",
            str(policy_out),
            "--candidate-out",
            str(cand_out),
        ]
    )
    assert refused_cand.returncode != 0
    _assert_all_lines_labeled(refused_cand)
    assert not policy_out.exists()
    assert not cand_out.exists()
    assert not (tmp_path / "out").exists()

    refused_bundle = _run_fixture(
        [
            "bundle",
            "--candidate",
            str(cand_out),
            "--mode",
            "verified",
            "--output",
            str(bundle_out),
        ]
    )
    assert refused_bundle.returncode != 0
    _assert_all_lines_labeled(refused_bundle)
    assert not bundle_out.exists()


def test_fixture_tool_mints_real_records_for_verified_selective_and_tampered(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    commits = _create_merge_repo(repo)
    policy_out = tmp_path / "policy.json"
    cand_out = tmp_path / "candidate.json"

    cand_proc = _run_fixture(
        [
            "candidate",
            "--i-understand-this-is-rehearsal-only",
            "--repo-root",
            str(repo),
            "--repository",
            "Saltiola7/dotfiles-ai",
            "--target-ref",
            "refs/heads/main",
            "--actor",
            "rehearsal-actor",
            "--is-fork",
            "false",
            "--attempt",
            "1",
            "--policy-out",
            str(policy_out),
            "--candidate-out",
            str(cand_out),
        ]
    )
    assert cand_proc.returncode == 0, cand_proc.stderr
    _assert_all_lines_labeled(cand_proc)

    candidate = json.loads(cand_out.read_text(encoding="utf-8"))
    policy = json.loads(policy_out.read_text(encoding="utf-8"))
    assert candidate["predecessor_commit"] == commits["predecessor_commit"]
    assert candidate["head_commit"] == commits["head_commit"]
    assert candidate["tested_commit"] == commits["tested_commit"]
    assert candidate["tested_tree"] == commits["tested_tree"]
    assert candidate["ordered_parents"] == [commits["predecessor_commit"], commits["head_commit"]]
    assert policy["required_checks"] == [f"shard-{i}" for i in range(16)]

    gate = _load_module("verify_cutover_gate_for_fixture", GATE_SCRIPT)
    for mode, expected_mode, expected_reason, expected_shards, expected_exit in (
        ("verified", "verified_zero_execution", "all_obligations_verified", 0, 0),
        ("selective", "selective_hosted_uncovered", "selective_reuse_uncovered_obligations", 2, 0),
        ("tampered", "refused", "digest_mismatch", 0, 1),
    ):
        bundle_out = tmp_path / f"bundle-{mode}.json"
        proc = _run_fixture(
            [
                "bundle",
                "--i-understand-this-is-rehearsal-only",
                "--repo-root",
                str(repo),
                "--candidate",
                str(cand_out),
                "--mode",
                mode,
                "--output",
                str(bundle_out),
            ]
        )
        assert proc.returncode == 0, proc.stderr
        _assert_all_lines_labeled(proc)
        bundle = json.loads(bundle_out.read_text(encoding="utf-8"))
        if mode == "verified":
            assert bundle["decision"]["kind"] == "cv-fresh-decision-v1"
            assert len(bundle["executions"]) == 17  # base full + 16 shards
        elif mode == "selective":
            assert "decision" not in bundle
            assert len(bundle["proofs"]) == 14
            assert len(bundle["executions"]) == 15  # base full + 14 prior shards
        else:
            assert len(bundle["proofs"]) >= 1

        plan = gate.plan_cutover_execution(policy, candidate, bundle, env={})
        assert plan.mode == expected_mode
        assert plan.reason == expected_reason
        assert len(plan.hosted_shards_to_run) == expected_shards
        assert plan.exit_code() == expected_exit


def test_renderer_matches_committed_production_render_byte_for_byte() -> None:
    renderer = _load_module("render_cutover_workflow", RENDERER_SCRIPT)
    rehearsal_text = REHEARSAL_WORKFLOW.read_text(encoding="utf-8")
    expected_text = EXPECTED_RENDER.read_text(encoding="utf-8")

    rendered = renderer.render_workflow(rehearsal_text)
    assert rendered == expected_text
    renderer.check_workflow(rehearsal_text, expected_text)

    cli_ok = subprocess.run(
        [
            sys.executable,
            "-B",
            str(RENDERER_SCRIPT),
            "--input",
            str(REHEARSAL_WORKFLOW),
            "--check",
            str(EXPECTED_RENDER),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert cli_ok.returncode == 0, cli_ok.stderr


def test_renderer_refuses_unknown_delta_id_and_unmarked_differences(tmp_path: Path) -> None:
    renderer = _load_module("render_cutover_workflow_err", RENDERER_SCRIPT)
    rehearsal_text = REHEARSAL_WORKFLOW.read_text(encoding="utf-8")
    expected_text = EXPECTED_RENDER.read_text(encoding="utf-8")

    # 1. Unknown delta id must be refused.
    bad_delta = rehearsal_text.replace("# delta:start workflow-name", "# delta:start unknown-delta", 1)
    with pytest.raises(renderer.RenderError, match="unknown delta"):
        renderer.render_workflow(bad_delta)

    bad_path = tmp_path / "bad-delta.yml"
    bad_path.write_text(bad_delta, encoding="utf-8")
    cli_bad = subprocess.run(
        [sys.executable, "-B", str(RENDERER_SCRIPT), "--input", str(bad_path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert cli_bad.returncode != 0

    # 2. Unmarked difference against target file must be refused.
    drifted_target = expected_text + "\n# unmarked drift\n"
    with pytest.raises(renderer.RenderError, match="unmarked difference"):
        renderer.check_workflow(rehearsal_text, drifted_target)

    drifted_path = tmp_path / "drifted.yml"
    drifted_path.write_text(drifted_target, encoding="utf-8")
    cli_drift = subprocess.run(
        [
            sys.executable,
            "-B",
            str(RENDERER_SCRIPT),
            "--input",
            str(REHEARSAL_WORKFLOW),
            "--check",
            str(drifted_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert cli_drift.returncode != 0

    # 3. Unmarked rehearsal leakage outside delta blocks must be refused.
    leaked = rehearsal_text + "\n# unmarked rehearsal note\n"
    with pytest.raises(renderer.RenderError, match="unmarked"):
        renderer.render_workflow(leaked)

    # 4. Unclosed delta block must be refused.
    unclosed = rehearsal_text + "\n# delta:start expectation\n"
    with pytest.raises(renderer.RenderError):
        renderer.render_workflow(unclosed)


def test_structural_invariants_for_rehearsal_committed_render_and_untouched_test_yml() -> None:
    rehearsal_text = REHEARSAL_WORKFLOW.read_text(encoding="utf-8")
    expected_text = EXPECTED_RENDER.read_text(encoding="utf-8")
    prod_text = PROD_WORKFLOW.read_text(encoding="utf-8")

    # Closed delta vocabulary: every delta comment uses one of the 6 closed IDs, and all 6 appear.
    found_deltas = re.findall(r"(?m)^\s*# delta:(?:start|replace|end) ([a-z-]+)\s*$", rehearsal_text)
    assert found_deltas, "rehearsal workflow must carry delta annotations"
    assert set(found_deltas) == CLOSED_DELTA_IDS

    # Rehearsal workflow structure.
    rehearsal = _parse_yaml(rehearsal_text)
    assert set(rehearsal["jobs"]) == {"rehearsal-gate", "rehearsal-shard", "rehearsal-aggregate"}
    for job_id, job in rehearsal["jobs"].items():
        assert job_id != "test"
        job_name = str(job.get("name", ""))
        assert job_name != "test (3.14)"
        assert "test (${{" not in job_name
    assert "test (3.14)" not in "\n".join(
        line for line in rehearsal_text.splitlines() if not line.lstrip().startswith("#")
    ).replace('--status-context "test (3.14)"', "")

    # Trigger is pull_request with a paths filter only.
    assert set(rehearsal["on"]) == {"pull_request"}
    paths = rehearsal["on"]["pull_request"]["paths"]
    assert isinstance(paths, list) and ".github/workflows/test-cutover-rehearsal.yml" in paths
    assert ".github/ci/verify_cutover_gate.py" in paths
    assert ".github/ci/render_cutover_workflow.py" in paths
    assert "tests/ci_shard.py" in paths

    # Aggregate uses if: always() and shard uses single gate include matrix.
    assert rehearsal["jobs"]["rehearsal-aggregate"]["if"] == "${{ always() }}"
    assert set(rehearsal["jobs"]["rehearsal-gate"]["outputs"]) == {"shard_matrix", "has_shards"}

    # Committed production render jobs = today's three jobs plus cutover-gate.
    prod_jobs = re.findall(r"(?m)^  ([a-z][a-z0-9-]*):\s*$", prod_text.split("\njobs:\n", 1)[1])
    render_jobs = re.findall(r"(?m)^  ([a-z][a-z0-9-]*):\s*$", expected_text.split("\njobs:\n", 1)[1])
    assert prod_jobs == ["test-shard", "test-early", "test"]
    assert set(render_jobs) == set(prod_jobs) | {"cutover-gate"}
    assert "    name: test (${{ matrix.python-version }})\n" in expected_text
    assert "--plan " in expected_text
    assert ".github/ci/fetch_cutover_bundle.py" in expected_text
    assert "--app-id 15368" in expected_text
    assert "--status-context" in expected_text
    assert "--producer-id" in expected_text
    assert "--candidate" in expected_text
    assert "--output" in expected_text
    assert "rehearsal" not in expected_text.lower()
    assert not (ROOT / ".github/ci/fetch_cutover_bundle.py").exists()

    # Retirement rule: rehearsal fixture files under .github/ci/ start with 'rehearsal'.
    rehearsal_ci_files = sorted(p.name for p in (ROOT / ".github/ci").glob("*rehearsal*"))
    assert rehearsal_ci_files and all(name.startswith("rehearsal") for name in rehearsal_ci_files)

    # tests/test_dagger_ci_module.py still reads the untouched .github/workflows/test.yml.
    dagger_test_text = (ROOT / "tests/test_dagger_ci_module.py").read_text(encoding="utf-8")
    assert 'WORKFLOW = (ROOT / ".github/workflows/test.yml").read_text()' in dagger_test_text
    assert "cutover-gate" not in prod_text

    # Every shell step in the rehearsal workflow parses cleanly under bash -n.
    for job_id, job in rehearsal["jobs"].items():
        for idx, step in enumerate(job["steps"]):
            run = step.get("run")
            if isinstance(run, str):
                scrubbed = re.sub(r"\$\{\{.*?\}\}", "PLACEHOLDER", run)
                check = subprocess.run(
                    ["bash", "-n"],
                    input=scrubbed,
                    text=True,
                    capture_output=True,
                    timeout=15,
                )
                assert check.returncode == 0, f"{job_id}[{idx}] bash -n failed: {check.stderr}"


def _workflow_step_run(workflow: dict[str, Any], job_id: str, step_name: str) -> str:
    for step in workflow["jobs"][job_id]["steps"]:
        if step.get("name") == step_name:
            run = step.get("run")
            assert isinstance(run, str)
            return run
    raise AssertionError(f"step {step_name!r} not found in job {job_id!r}")


def test_local_end_to_end_gate_dry_run_matches_all_six_scenarios(tmp_path: Path) -> None:
    """Execute the exact gate commands from the rehearsal workflow against a two-parent merge commit."""
    rehearsal = _parse_yaml(REHEARSAL_WORKFLOW.read_text(encoding="utf-8"))
    build_script = _workflow_step_run(rehearsal, "rehearsal-gate", "Build candidate and policy")
    evidence_script = _workflow_step_run(rehearsal, "rehearsal-gate", "Obtain cutover evidence")
    evaluate_script = _workflow_step_run(rehearsal, "rehearsal-gate", "Evaluate cutover gate")
    expectation_script = _workflow_step_run(rehearsal, "rehearsal-aggregate", "Check rehearsal plan expectation")

    repo = tmp_path / "repo"
    _create_merge_repo(repo)

    # Symlink repo scripts/packages into the disposable merge checkout so the workflow's exact
    # relative paths (.github/ci/..., private_dot_config/dotfiles-ai) resolve unchanged.
    (repo / ".github").mkdir()
    (repo / ".github/ci").symlink_to(ROOT / ".github/ci")
    (repo / "private_dot_config").mkdir()
    (repo / "private_dot_config/dotfiles-ai").symlink_to(ROOT / "private_dot_config/dotfiles-ai")

    # Provide a uv shim that routes `uv run ... python ...` to the active Python interpreter.
    shim_bin = tmp_path / "bin"
    shim_bin.mkdir()
    uv_shim = shim_bin / "uv"
    uv_shim.write_text(
        f"#!/usr/bin/env bash\n"
        f"set -euo pipefail\n"
        f'while [ "$#" -gt 0 ] && [ "$1" != "python" ]; do shift; done\n'
        f"shift\n"
        f'exec "{sys.executable}" -B "$@"\n',
        encoding="utf-8",
    )
    uv_shim.chmod(0o755)

    github_output = tmp_path / "github_output.txt"
    github_output.write_text("", encoding="utf-8")
    github_summary = tmp_path / "github_summary.md"
    github_summary.write_text("", encoding="utf-8")

    base_env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_") and key != "CI_DAGGER_CUTOVER_DISABLED"
    }
    base_env.update(
        {
            "PATH": f"{shim_bin}:{base_env.get('PATH', '/usr/bin:/bin')}",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GITHUB_REPOSITORY": "Saltiola7/dotfiles-ai",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_OUTPUT": str(github_output),
            "GITHUB_STEP_SUMMARY": str(github_summary),
            "CI_TARGET_REF": "refs/heads/main",
            "CI_ACTOR": "rehearsal-actor",
            "CI_IS_FORK": "false",
            "CI_PYTHON_VERSION": "3.14",
            "CI_WORKTRUNK_VERSION": "0.83.0",
        }
    )

    for label, script in (
        ("build", build_script),
        ("evidence", evidence_script),
        ("evaluate", evaluate_script),
    ):
        proc = subprocess.run(
            ["bash", "-euo", "pipefail", "-c", script],
            cwd=repo,
            env=base_env,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        assert proc.returncode == 0, f"{label} failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"

    # Verify every scenario's emitted plan and gate exit code against the scenario table.
    for scenario, expected in SCENARIO_EXPECTATIONS.items():
        plan_path = repo / "cutover-plan" / scenario / "plan.json"
        exit_path = repo / "cutover-plan" / scenario / "gate_exit.txt"
        assert plan_path.is_file(), f"missing plan for {scenario}"
        assert exit_path.is_file(), f"missing gate_exit for {scenario}"
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        gate_exit = int(exit_path.read_text(encoding="utf-8").strip())
        assert gate_exit == expected["gate_exit"], scenario
        assert plan["mode"] == expected["mode"], scenario
        assert plan["reason"] == expected["reason"], scenario
        assert len(plan["hosted_shards_to_run"]) == expected["shard_count"], scenario
        assert plan["hold_integration"] is expected["hold_integration"], scenario

        # Also run the aggregate's exact expectation-check script for each scenario.
        exp_env = {**base_env, "CI_SCENARIO": scenario}
        exp_proc = subprocess.run(
            ["bash", "-euo", "pipefail", "-c", expectation_script],
            cwd=repo,
            env=exp_env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        assert exp_proc.returncode == 0, f"expectation failed for {scenario}: {exp_proc.stderr}"

    # Verify GITHUB_OUTPUT single include matrix: 16 (cold) + 16 (enabled) + 2 (selective) = 34.
    outputs: dict[str, str] = {}
    for line in github_output.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            outputs[k] = v
    assert outputs["has_shards"] == "true"
    matrix = json.loads(outputs["shard_matrix"])
    assert set(matrix.keys()) == {"include"}
    entries = matrix["include"]
    assert len(entries) == 34
    by_scenario: dict[str, list[int]] = {}
    for item in entries:
        assert item["python-version"] == "3.14"
        assert item["worktrunk-version"] == "0.83.0"
        by_scenario.setdefault(item["scenario"], []).append(item["shard"])
    assert by_scenario["cold"] == list(range(16))
    assert by_scenario["enabled"] == list(range(16))
    assert len(by_scenario["selective"]) == 2
    assert set(by_scenario.keys()) == {"cold", "enabled", "selective"}

    # Pin that `enabled` behaves identically when CI_DAGGER_CUTOVER_DISABLED is unset vs "false".
    unset_proc = subprocess.run(
        [
            sys.executable,
            "-B",
            str(GATE_SCRIPT),
            "--policy",
            str(repo / "cutover-work/enabled/policy.json"),
            "--candidate",
            str(repo / "cutover-work/enabled/candidate.json"),
        ],
        env=base_env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert unset_proc.returncode == 0
    assert json.loads(unset_proc.stdout) == json.loads(
        (repo / "cutover-plan/enabled/plan.json").read_text(encoding="utf-8")
    )
