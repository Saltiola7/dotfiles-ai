import hashlib
from collections import Counter
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path


ROOT = Path(__file__).parents[1]
SKILLS = ROOT / "dot_agents/skills"
COMMANDS = ROOT / "private_dot_config/opencode/commands"


def text(path: Path | str) -> str:
    return (ROOT / path).read_text() if isinstance(path, str) else path.read_text()


def workflow_steps(workflow: str) -> list[str]:
    steps = re.split(r"(?m)^    steps:(?: &[a-z-]+)?\n", workflow, maxsplit=1)[1]
    return re.split(r"(?m)^      - ", steps)[1:]


def workflow_job(workflow: str, name: str) -> str:
    match = re.search(rf"(?ms)^  {re.escape(name)}:\n(.*?)(?=^  [a-zA-Z0-9_-]+:\n|\Z)", workflow)
    assert match, f"workflow must retain the {name} job"
    return match.group(1)


def test_worker_inputs_and_remote_proof_handoff():
    lifecycle = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    discovery = text(SKILLS / "discovery/SKILL.md")
    build = text(SKILLS / "dbsctr/SKILL.md")
    handoff = text(SKILLS / "dbsctr/references/delegation-handoff.md")
    for source in (lifecycle, discovery, build):
        assert "changelog.d/<cycle_id>.md" in source
        assert "tree_proof" in source and "check_plan_digest" in source
    for source in (lifecycle, discovery, handoff):
        assert "claims/<slice_id>.json" in source and "CLAIMS.json" in source
    for source in (build, lifecycle):
        for term in ("record-tree-proof --json", "tested_tree_sha", "HEAD^{tree}", "overall_ok",
                     "coverage", "typing", "GKE Dagger"):
            assert term in source
    assert "record-evidence" in build and "600-second" in build
    assert "TREE-PROOF.md" in lifecycle and "WORKER-FILES.md" in lifecycle


def test_discovery_records_the_full_python_typing_contract():
    source = text(SKILLS / "discovery/SKILL.md")
    policy = " ".join(source.split("## Python typing contract\n", 1)[1].split("\n## ", 1)[0].split())
    for requirement in (
        "command", "version", "configuration", "environments", "dependencies",
        "tests", "notebooks", "new files", "independent inventory",
        "100%", "before broad refactoring", "retirement",
    ):
        assert requirement in policy, requirement
    assert "unsupported" in policy and "gaps" in policy
    assert "project" in policy and "ty" in policy


def test_kernel_carries_python_typing_through_relevant_phases():
    source = text(SKILLS / "dbsctr/SKILL.md")
    policy = " ".join(source.split("## Python typing through the lifecycle\n", 1)[1].split("\n## ", 1)[0].split())
    obligations = {
        "Domain": "domain types",
        "Behavior": "executable examples",
        "Spec": "signatures",
        "Contract": "runtime validation",
        "Test": "implementation and tests",
        "Refactor": "consumers",
        "Review/Integrate": "full approved population",
        "Maintain/Retire": "upgrades",
    }
    for phase, obligation in obligations.items():
        row = re.search(rf"\| {re.escape(phase)} \| ([^|]+)\|", policy)
        assert row and obligation in row.group(1), phase
    for requirement in ("after fixes", "Documentation-only", "source", "environment", "policy"):
        assert requirement in policy, requirement


def test_qa_distinguishes_python_coverage_from_a_typing_pass():
    source = text(SKILLS / "qa/SKILL.md")
    policy = " ".join(source.split("## Python typing evidence\n", 1)[1].split("\n## ", 1)[0].split())
    for requirement in (
        "independent inventory", "tests", "notebooks", "environment",
        "denominator", "completed analysis", "diagnostic", "Any", "unknown",
        "suppressions", "exit", "empty", "not applicable", "gaps",
        "required typing gate", "exclusions", "casts", "baseline",
    ):
        assert requirement in policy, requirement
    assert "not repository-wide coverage" in policy
    assert "does not waive" in policy
    for invariant in (
        "exclusions never count as checked",
        "empty population is not applicable, not 100%",
        "Reject blanket ignores, broad exclusions, unjustified Any/casts",
    ):
        assert invariant in policy, invariant


def test_ty_migration_keeps_legacy_policy_brief_and_project_owned():
    source = text(SKILLS / "dbsctr/SKILL.md")
    policy = " ".join(source.split("## Python typing through the lifecycle\n", 1)[1].split("\n## ", 1)[0].split())
    for requirement in (
        "explicitly selected", "ty", "primary", "mypy", "temporary",
        "project", "retirement", "remove",
    ):
        assert requirement in policy, requirement
    for name in ("dbsctr", "discovery", "qa"):
        body = text(SKILLS / name / "SKILL.md")
        assert not re.search(r"(?:uv run|python -m) mypy|--check-untyped-defs|\[tool\.mypy", body)


def test_regression_guidance_retains_distinct_availability_and_privacy_owners():
    for name in ("dbsctr-review", "dbsctr-performance-audit"):
        source = " ".join(text(SKILLS / name / "SKILL.md").lower().split())
        for term in ("native-incident-invocation-unavailable", "local by default", "not causation",
                     "no new command-line flags", "unavailable is not zero", "all eligible attempts",
                     "source/model/harness/config", "failed evidence", "no pm kernel"):
            assert term in source


def test_ci_contract_inspection_never_turns_structural_matches_into_native_authority():
    review = " ".join(text(SKILLS / "dbsctr-pr-review/SKILL.md").split())
    for term in ("--ci-evidence PRIVATE_FILE", "trusted target base", "never the worktree",
                 "reverse dependencies", "every declared check", "no unrelated-pending",
                 "producer_authentication: unavailable", "all-green supplied JSON still exits blocked",
                 "No live watch executor", "durable repair accounting", "failure-waiver admission"):
        assert term in review


def test_pr_review_uses_existing_functionality_and_keeps_distinct_owners():
    review = text(SKILLS / "dbsctr-pr-review/SKILL.md")
    for term in ("name: dbsctr-pr-review", "every affected caller", "shared-library owner",
                 "minimum sufficient", "no new repository-root directories", "not a second workflow engine",
                 "dbsctr-integrate", "dbsctr-review", "primary owns", "read-only helpers"):
        assert term in review
    assert "dbsctr-pr-review" in text(SKILLS / "dbsctr/SKILL.md")
    assert "dbsctr-pr-review" in text(SKILLS / "dbsctr-integrate/SKILL.md")


def test_operator_merge_keeps_consent_and_native_evidence_distinct():
    review = " ".join(text(SKILLS / "dbsctr-pr-review/SKILL.md").split())
    route = review.split("## Operator-approved single PR", 1)[1].split("## ", 1)[0]
    for requirement in (
        "human GUI action is not required", "explicit user authorization",
        "not an immutable base SHA", "actual cycle records", "documented scope exemption",
        "authenticated GitHub", "mergeability", "every applicable check",
        "strict current-base protections", "--match-head-commit", "second parent",
        "actual merged base", "operator explicitly requests `--admin` for this PR",
        "--merge --admin --match-head-commit HEAD", "Never use admin mode to waive missing or failed CI",
        "no --auto", "automatic branch deletion",
        "uncertain outcomes", "separate activation", "no renewed consent solely",
    ):
        assert requirement in route, requirement
    assert "no --admin" not in route
    assert "never a direct `gh` or API workaround" not in review
    assert "all-green supplied JSON still exits blocked" in review
    for source in (SKILLS / "dbsctr/SKILL.md",):
        guidance = " ".join(text(source).split())
        assert "operator-approved single-PR" in guidance
        assert "dbsctr-pr-review" in guidance


def test_pr_review_checkpoint_and_failure_dispositions_are_exact():
    review = text(SKILLS / "dbsctr-pr-review/SKILL.md")
    for term in ("1–32", "explicit order", "starting base", "ultimate default", "policy digest",
                 "mapping digest", "specification digest", "changed head", "external base advance",
                 "renew the checkpoint", "uniquely intent-preserving", "not a numeric confidence",
                 "readiness_reopened", "completed_unmerged", "no branch deletion"):
        assert term in review
    assert review.index("Inspect existing functionality") < review.index("Present the checkpoint")
    assert review.index("Present the checkpoint") < review.index("Request a merge")


def test_pr_review_authority_and_ci_fail_closed_without_activation():
    review = " ".join(text(SKILLS / "dbsctr-pr-review/SKILL.md").lower().split())
    for term in ("generated workflow policy", "default-off", "birth-bound", "both active means blocked",
                 "integrator", "ordinary", "admin", "not a failure waiver", "only success passes",
                 "native base guard", "[base, head]", "three mechanical repair attempts",
                 "30-second", "30 minutes", "mandatory security/data-loss/auth", "untrusted evidence",
                 "no private consumer", "no direct protected/default push", "no force", "no reset"):
        assert term in review
    qa = " ".join(text(SKILLS / "qa/SKILL.md").lower().split())
    for term in ("trusted target base", "producer identity", "self-exemption", "only success passes"):
        assert term in qa


def test_native_bootstrap_reuses_checkouts_without_discarding_discovery_authority():
    discovery = text(SKILLS / "discovery/SKILL.md")
    for source in (discovery,):
        assert "HEAD == approved remote base" in source
        assert "complete changed-document closure" in source
        assert "one code-only Build checkout" in source
        assert "not a phase boundary" in source


def test_retired_identity_hooks_remain_absent():
    assert not (ROOT / "private_dot_config/opencode/plugins/continuation.ts").exists()
    assert not (ROOT / "private_dot_config/opencode/plugins/initiative-context.ts").exists()


def test_public_lifecycle_commands_are_unversioned_and_thin():
    expected = {"discovery": "discovery", "dbsctr": "dbsctr", "qa": "qa",
                "dbsctr-review": "dbsctr-review", "incident": "dbsctr-incident",
                "dbsctr-performance-audit": "dbsctr-performance-audit",
                "handoff-relay": "handoff-relay"}
    for command, skill in expected.items():
        body = text(COMMANDS / f"{command}.md")
        assert f"skill tool to load `{skill}`" in body
        assert "Do not answer from memory" in body
        assert "\nagent:" not in body
        assert "\nsubtask:" not in body

    assert not (COMMANDS / "discovery2.md").exists()
    assert not (COMMANDS / "dbsctr2.md").exists()


def test_early_publication_and_editorial_remediation_contract():
    workflow = text(".github/workflows/test.yml")
    worker = workflow_job(workflow, "test-shard")
    early = workflow_job(workflow, "test-early")
    aggregate = workflow_job(workflow, "test")
    assert "    needs: test-early" in worker and "    steps: &pytest-worker" in worker
    assert "shard: [0]" in early and "    steps: *pytest-worker" in early
    shard_source = text("tests/ci_shard.py")
    selectors = shard_source.split("EARLY_SELECTION = (\n", 1)[1].split("\n)", 1)[0]
    for authority in ("tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers",
                      "tests/test_opencode_control_plane.py", "tests/test_dbsctr_lifecycle.py"):
        assert authority in selectors
    assert not any(re.search(r"\buv run\s+[^\n]*\bpytest\b", " ".join(step.split()))
                   for step in workflow_steps(worker))
    partition_step = next(step for step in workflow_steps(worker)
                          if step.startswith("name: Check full-suite partition\n"))
    aggregate_step = next(step for step in workflow_steps(aggregate)
                          if step.startswith("name: Verify complete lane coverage\n"))
    invocations = [(partition_step, "python tests/ci_shard.py run"),
                   (aggregate_step, "python tests/ci_shard.py verify")]
    for step, program in invocations:
        invocation = re.search(r"\buv run\s+(.*?)\b" + re.escape(program) + r"\b", " ".join(step.split()))
        assert invocation, "each root authority must use the selected uv environment"
        options = invocation.group(1)
        assert re.search(r"(?:^|\s)--frozen(?:\s|$)", options)
        assert re.search(r'--python\s+[\"\']?\$\{\{\s*matrix\.python-version\s*\}\}[\"\']?', options)
        assert re.search(r"--group\s+test(?:\s|$)", options)
        assert "--hosted" in step
    assert worker.index("- name: Verify selected Python runtime") < worker.index("- name: Check full-suite partition")
    assert '"--maxfail=1"' in shard_source
    discovery = text(SKILLS / "discovery/SKILL.md")
    assert "publication checks before receipt, preflight, or push" in discovery
    assert "exact candidate artifact set" in discovery
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    assert "tests that read each changed instruction file" in dbsctr
    for path in (SKILLS / "dbsctr/SKILL.md",):
        policy = " ".join(text(path).split())
        for requirement in ("Editorial corrections", "explicit scope amendment",
                            "Material changes still reopen readiness", "preserve failed evidence"):
            assert requirement in policy


def test_full_suite_partitions_keep_native_required_checks_fail_closed():
    workflow = text(".github/workflows/test.yml")
    assert "test-shard:" in workflow
    assert "needs: [test-early, test-shard]" in workflow
    assert "needs: test-early" in workflow
    aggregate = workflow_job(workflow, "test")
    assert "if: ${{ always() }}" in aggregate
    assert "needs.test-shard.result" in aggregate
    assert "tests/ci_shard.py verify" in aggregate
    assert "name: test (${{ matrix.python-version }})" in aggregate
    protected = workflow_job(workflow, "protected-partition")
    assert "name: Full suite (3.14, partition ${{ matrix.partition }})" in protected
    assert "partition: [0, 1, 2, 3]" in protected
    assert "needs: test" in protected and "if: ${{ always() }}" in protected
    assert "CI_SUITE_RESULT: ${{ needs.test.result }}" in protected
    assert 'test "$CI_SUITE_RESULT" = success' in protected
    assert "tests/ci_shard.py run" in workflow
    assert "PYTEST_ADDOPTS:" in workflow and "PYTEST_PLUGINS:" in workflow
    assert "--run-id" in workflow and "--attempt" in workflow
    assert "--commit" in workflow and "--repository" in workflow
    assert "retention-days: 7" in workflow
    assert "if-no-files-found: error" in workflow
    assert "timeout-minutes: 150" in workflow
    assert "pull_request_target" not in workflow
    assert "continue-on-error" not in workflow


def test_v3_skills_use_unversioned_names_and_full_lifecycle():
    discovery = text(SKILLS / "discovery/SKILL.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")

    assert "name: discovery" in discovery
    assert "skill tool to load `discovery`" in text(COMMANDS / "discovery.md")
    assert "Engineering Profile" in discovery
    assert "Gate Ledger" in discovery
    assert "V3.2 applicability plan" not in discovery
    assert "DBSCTR V3 applicability plan" in discovery
    for body in (discovery, dbsctr):
        assert "bounded helpers" in body
        assert "Independent slice orchestration is" in body
        assert "without Task or child sessions" not in body
    for term in ("Initiative", "MANIFEST.json", "PROFILE.md", "initiative-check",
                 "initiative-receipt", "explicit approval", "--approval agent-confirmed",
                 "BEGIN CYCLE_ID LAUNCH_DIGEST"):
        assert term in discovery

    # The legacy coordinator profile is retired from source; an installed copy is left in place.
    assert not (ROOT / "private_dot_config/opencode/agents/discovery-coordinator.md").exists()
    assert ".config/opencode/agents/discovery-coordinator.md" in text(".chezmoiignore")
    for agent in ("build-gpt", "build-claude"):
        build = text(f"private_dot_config/opencode/agents/{agent}.md")
        assert "chat approval" in build and "--approval agent-confirmed" in build
        assert "never synthesize terminal confirmation or actor identity" in build
    for path in (SKILLS / "dbsctr/SKILL.md", SKILLS / "discovery/SKILL.md"):
        instructions = " ".join(text(path).split())
        for term in ("--expected-launch-digest", "--approval agent-confirmed",
                     "operator", "identity"):
            assert term in instructions
    for agent in ("explore-openai", "scout-openai"):
        assert "bash: deny" in text(f"private_dot_config/opencode/agents/{agent}.md")

    assert "name: dbsctr" in dbsctr
    for term in (
        "Development Kernel",
        "Review/Integrate",
        "Release",
        "Deploy",
        "Operate",
        "Maintain/Retire",
        "accepted_risk",
    ):
        assert term in dbsctr


def test_v311_review_skill_is_private_bounded_and_approval_only():
    review = text(SKILLS / "dbsctr-review/SKILL.md")
    for term in (
        "dbsctrctl review-scan", "dbsctrctl review-complete", "blocked", "abandoned", "dormant", "snapshot", "unknown",
        "raw transcript", "sanitized", "separate DBSCTR cycle", "review marker", "90 days", "tombstones",
    ):
        assert term.lower() in review.lower()
    assert "same snapshot and both row ceilings" in review.lower()
    assert "digest, snapshot" in review.lower()
    assert "without a matched" in review.lower() and "record are unknown" in review.lower()
    assert "never perform automatic remediation" in review.lower()


def test_v343_performance_audit_is_reproducible_private_and_report_only():
    audit = text(SKILLS / "dbsctr-performance-audit/SKILL.md")
    for term in (
        "runtime health unavailable", "cycle-performance", "incident-scan --summary-only",
        "dbsctrctl review-history", "structured telemetry", "dks_context",
        "graphify-out/graph.json", "Scout", "Explore", "three independent",
        "measured", "source_backed_unmeasured", "quality guardrails",
        "delivery slices", "raw session", "one attempt",
    ):
        assert term.lower() in audit.lower()
    assert "Never invoke `dbsctrctl review-complete` or `review-history-save`" in audit
    assert "Never invoke Incident mutation, improvement claim/update, cycle registration" in audit
    assert "reviewer-openai" in audit and "explicit or critical" in audit
    assert audit.lower().index("executive findings") < audit.lower().index("delivery slices")

    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    assert "DVC-relevant" in dbsctr
    assert "original checkout" in dbsctr
    assert "explicit project policy" in dbsctr.lower()


def test_v339_incident_skill_is_fork_bounded_and_separately_remediated():
    incident = text(SKILLS / "dbsctr-incident/SKILL.md")
    review = text(SKILLS / "dbsctr-review/SKILL.md")
    for term in ("incident-scan --summary-only", "native_incident_invocation_unavailable",
                 "operator", "Owner:", "Review condition:", "root-cause", "separate DBSCTR cycle"):
        assert term.lower() in incident.lower()
    assert "Current CLI mode grants no private" in review
    assert "Incident Evidence exception" in review
    assert "never perform automatic remediation" in review.lower()


def test_v2_is_archived_and_not_deployable():
    archive = ROOT / "docs/_archive/opencode/skills/v2"
    assert (archive / "discovery2/SKILL.md").exists()
    assert (archive / "dbsctr2/SKILL.md").exists()
    assert {
        path.name for path in (archive / "dbsctr2/modules").glob("*.md")
    } == {"data.md", "cloud.md", "ml.md", "analytics_references.md"}
    assert not any(path.is_file() for path in (SKILLS / "discovery2").rglob("*"))
    assert not any(path.is_file() for path in (SKILLS / "dbsctr2").rglob("*"))

    removals = [line for line in text(".chezmoiremove").splitlines() if not line.startswith("#")]
    assert not [path for path in removals if "discovery2" in path or "dbsctr2" in path]


def test_current_distribution_profile_names_hermes_orchestration():
    spec = text("docs/specs/dotfiles_ai_distribution/README.md")
    assert "opt-in Hermes R&D orchestration" in spec
    assert "opt-in native R&D scheduling" not in spec


def test_codex_next_slices_are_dependency_ordered_and_history_source_ready():
    manifest = json.loads(text("docs/initiatives/codex-cli-integration/MANIFEST.json"))
    contexts = {item["id"]: item for item in manifest["contexts"]}
    slices = {item["id"]: item for item in manifest["slices"]}
    statements = {item["id"]: item for item in manifest["statements"]}

    assert contexts["codex_control_plane"]["status"] == "ready"
    assert slices["codex-host-foundation"]["state"] == "delivered"
    assert slices["codex-distribution"]["state"] == "delivered"
    assert slices["codex-distribution"]["execution_owner"] == "build"
    assert slices["codex-distribution"]["depends_on"] == ["codex-host-foundation"]
    assert slices["codex-identity-probe"]["state"] == "delivered"
    assert slices["codex-identity-probe"]["execution_owner"] == "discovery"
    assert slices["codex-identity-probe"]["depends_on"] == ["codex-distribution"]
    assert slices["codex-rolling-stable"]["state"] == "ready"
    assert slices["codex-rolling-stable"]["execution_owner"] == "build"
    assert slices["codex-rolling-stable"]["depends_on"] == ["codex-distribution"]
    assert slices["codex-release-reprobe"]["state"] == "captured"
    assert slices["codex-release-reprobe"]["execution_owner"] == "discovery"
    assert slices["codex-release-reprobe"]["depends_on"] == ["codex-rolling-stable"]
    assert slices["generic-history-source-pages"]["state"] == "delivered"
    assert slices["generic-history-source-pages"]["execution_owner"] == "build"
    assert slices["generic-history-source-pages"]["depends_on"] == ["multi-harness-lifecycle"]
    assert slices["codex-history-adapter"]["state"] == "captured"
    assert slices["codex-history-adapter"]["execution_owner"] == "build"
    assert slices["codex-history-adapter"]["depends_on"] == [
        "codex-release-reprobe", "generic-history-source-pages",
    ]
    assert {"INT-013", "INT-020", "INT-033", "INT-034"} <= set(
        slices["codex-history-adapter"]["requirements"]
    )
    assert {
        name: (slices[name]["state"], slices[name]["depends_on"])
        for name in (
            "codex-history-parity", "codex-worker-routing", "codex-state-recovery",
            "codex-federation-parity", "codex-parity-readiness",
        )
    } == {
        "codex-history-parity": (
            "captured", ["codex-history-adapter"]
        ),
        "codex-worker-routing": ("captured", ["codex-rolling-stable", "codex-release-reprobe"]),
        "codex-state-recovery": ("captured", ["codex-worker-routing", "codex-release-reprobe"]),
        "codex-federation-parity": ("captured", ["codex-history-parity", "codex-worker-routing"]),
        "codex-parity-readiness": ("blocked", ["codex-state-recovery", "codex-federation-parity"]),
    }
    assert statements["INT-026"]["disposition"] == "ready"
    assert statements["INT-027"]["disposition"] == "ready"
    assert statements["INT-028"]["disposition"] == "ready"
    assert statements["INT-029"]["disposition"] == "ready"
    assert statements["INT-030"]["disposition"] == "ready"
    assert statements["INT-031"]["disposition"] == "ready"
    assert statements["INT-032"]["disposition"] == "ready"
    assert {"INT-030", "INT-031"} <= set(slices["codex-host-foundation"]["requirements"])
    assert all("tickets" not in item for item in manifest["slices"])

    checked = subprocess.run(
        [sys.executable, str(ROOT / "dot_local/bin/executable_dbsctrctl"),
         "initiative-check", "--manifest",
         str(ROOT / "docs/initiatives/codex-cli-integration/MANIFEST.json"), "--json"],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    assert json.loads(checked.stdout)["ready_slices"] == ["codex-rolling-stable"]

    initiative = text("docs/initiatives/codex-cli-integration/README.md")
    control_plane = text("docs/specs/codex_control_plane/README.md")
    distribution = text("docs/specs/dotfiles_ai_distribution/features/codex-cli.md")
    operation = text("docs/specs/codex_control_plane/OPERATION.md")
    normalized_initiative = " ".join(initiative.split())
    normalized_control_plane = " ".join(control_plane.split())
    normalized_operation = " ".join(operation.split())
    for phrase in ("two sequential pull requests", "existing boundary-local login"):
        assert phrase in initiative
    assert "only `codex-rolling-stable` is ready" in normalized_initiative
    assert "**Status:** 0.151 distribution delivered; rolling-stable successor ready" in distribution
    for phrase in (
        "Pinned stable `thread/list` and `thread/read`",
        "Exact runtime, release, adapter revision, and session identity",
        "Existing bounded federated-capture schemas",
        "Every requested capability must have passing evidence",
    ):
        assert phrase in initiative
    assert "Build, Discovery, Plan, Review, Explore, and Scout" in control_plane
    for phrase in (
        "64 KiB", "five seconds", "codex-adapter-1", "expire after 24 hours",
        "`transcript_path`", "never opens", "root containment",
        "`$CODEX_HOME/agents/**/*.toml`", "inline command hooks",
    ):
        assert phrase in control_plane
    assert "all registered managed guests" in distribution
    assert "agents/**/*.toml" in distribution
    assert "hooks/*" not in distribution
    assert "representative authenticated Fedora guest" in operation
    assert "existing managed `CODEX_HOME`" in operation
    assert "Do not inspect or delete private storage" in operation
    assert "discard `transcript_path` without reading it" in operation
    assert (
        "adapter never opens, resolves, canonicalizes, checks the existence of, "
        "logs, exposes, or persists that field"
    ) in normalized_control_plane
    assert "transcript content rejects the event" in normalized_operation
    assert "transcript content, prompt, tool data" in normalized_operation

    history_schema = json.loads(text(
        "docs/specs/dbsctr_v3_lifecycle/features/harness-history-source.schemas.json"
    ))
    assert history_schema["$ref"] == "#/$defs/envelope"
    assert history_schema["$defs"]["envelope"]["additionalProperties"] is False
    page = history_schema["$defs"]["page"]
    assert page["additionalProperties"] is False
    assert page["properties"]["entries"]["maxItems"] == 20
    assert page["properties"]["members"]["maxItems"] == 100
    assert history_schema["$defs"]["request"]["properties"]["limit"]["maximum"] == 20
    assert history_schema["$defs"]["continuation"]["properties"]["members"]["maxItems"] == 100
    assert history_schema["$defs"]["member"]["properties"]["updated_at"]["maximum"] == 9007199254740991
    entry = history_schema["$defs"]["entry"]
    assert entry["additionalProperties"] is False
    assert entry["properties"]["content"]["maxItems"] == 100
    assert "metrics" in entry["required"]
    assert entry["properties"]["created_at"]["maximum"] == 9007199254740991
    assert history_schema["$defs"]["text"]["properties"]["role"]["enum"] == [
        "user", "assistant",
    ]
    assert "generic-history-source-pages" in control_plane
    assert "never enter a page" in control_plane
    rolling = text("docs/specs/dotfiles_ai_distribution/features/codex-rolling-stable.md")
    rolling_plan = json.loads(text(
        "docs/specs/dotfiles_ai_distribution/CODEX-ROLLING-STABLE.plan.json"
    ))
    rolling_contract = json.loads(text(
        "docs/specs/dotfiles_ai_distribution/features/codex-rolling-stable.contract.json"
    ))
    normalized_rolling = " ".join(rolling.split())
    for phrase in (
        "Every `chezmoi apply` checks",
        "Stage the candidate on every target",
        "restore activated targets in reverse order",
        "never restarted",
        "soft only before activation",
        "Homebrew cask",
    ):
        assert phrase in normalized_rolling
    assert rolling_plan["profile"] == "docs/specs/dotfiles_ai_distribution/PROFILE.md"
    assert rolling_plan["gates"]["release"]["applicability"] == "not_applicable"
    assert rolling_contract["commands"]["apply"] == ["codex-update-all"]
    assert rolling_contract["release"]["maximum_metadata_bytes"] == 1024 * 1024
    assert rolling_contract["release"]["maximum_asset_bytes"] == 256 * 1024 * 1024
    assert rolling_contract["release"]["download_hosts"] == [
        "github.com", "release-assets.githubusercontent.com",
    ]
    assert rolling_contract["lock"]["maximum_generations"] == 2
    assert {"platform", "binary_sha256", "target_count", "targets_digest"} <= set(
        rolling_contract["lock"]["required"]
    )
    assert rolling_contract["lock"]["platforms"] == [
        "darwin-aarch64", "linux-aarch64", "linux-x86_64",
    ]
    assert rolling_contract["rejection"]["reasons"] == [
        "candidate_invalid", "validation_failed",
    ]
    assert "candidate_digest" in rolling_contract["rejection"]["required"]
    assert "asset_sha256" not in rolling_contract["rejection"]["required"]
    assert rolling_contract["legacy_migration"]["release"] == "0.151.0"
    assert rolling_contract["transaction"]["activation_order"] == [
        "registered_guests", "host",
    ]
    assert rolling_contract["transaction"]["running_process_action"] == "none"
    assert rolling_contract["transaction_journal"]["phases"] == [
        "prepared", "backed_up", "activating_guests", "activating_host", "verifying",
    ]
    assert rolling_contract["transaction"]["roles"] == {
        "darwin": "host_coordinator",
        "managed_fedora": "host_command_only",
        "remote_centos": "local_only",
    }
    assert rolling_contract["result_schema"]["additionalProperties"] is False
    assert rolling_contract["exit_status"]["retained"] == 0
    assert rolling_contract["exit_status"]["unhealthy_bootstrap"] == 1
    assert rolling_contract["exit_status"]["rollback_failed"] == 1
    assert {"INT-035", "INT-036", "INT-037", "INT-038", "INT-039", "INT-040", "INT-041"} <= set(
        slices["codex-rolling-stable"]["requirements"]
    )
    adapter = text("docs/specs/codex_control_plane/features/history-adapter.md")
    adapter_contract = json.loads(text(
        "docs/specs/codex_control_plane/features/history-adapter.contract.json"
    ))
    assert "history-probe --request-json -" in adapter
    assert "history-source-validate --envelope-json -" in adapter
    assert adapter_contract["codex_release"] == "0.151.0"
    assert all(request["useStateDbOnly"] is True
               for request in adapter_contract["thread_list"]["requests"])
    assert {request["archived"]
            for request in adapter_contract["thread_list"]["requests"]} == {False, True}
    assert adapter_contract["thread_list"]["non_null_next_cursor_means_overflow"] is True
    assert adapter_contract["probe_output_schema"]["additionalProperties"] is False
    assert adapter_contract["source"] == {
        "harness_id": "codex",
        "adapter_revision": "codex-history-adapter-1",
        "release": "0.151.0",
    }
    assert adapter_contract["provider_ids"] == ["openai"]
    assert adapter_contract["history_modes"] == ["legacy", "paginated"]
    assert adapter_contract["content_policy"]["unsafe_text"] == {
        "action": "discard", "availability": "partial", "reason": "unsafe_text_discarded",
    }
    assert adapter_contract["content_policy"]["discard_agent_phases"] == ["commentary"]
    assert set(adapter_contract["content_policy"]["discard_item_types"]) == {
        "hookPrompt", "functionCallOutput", "plan", "reasoning", "subAgentActivity",
        "imageView", "sleep", "webSearch", "imageGeneration", "enteredReviewMode",
        "exitedReviewMode", "contextCompaction",
    }
    assert adapter_contract["unknown_policy"] == {
        "item_type": "reject_operation",
        "user_input_type": "reject_operation",
        "tool_status": "reject_operation",
        "missing_required_field": "reject_operation",
        "additive_optional_thread_field": "ignore",
    }
    assert adapter_contract["aggregate_policy"] == {
        "turn_count": "native_turn_count",
        "user_message_count": "emitted_safe_user_content_count",
        "assistant_message_count": "emitted_safe_assistant_content_count",
        "tool_call_count": "emitted_tool_signal_count",
        "tool_error_count": "emitted_failed_tool_signal_count",
    }
    assert adapter_contract["failure"] == {
        "exit_status": 2,
        "stdout": "",
        "stderr": "codex-control-plane: history_adapter_unavailable\n",
    }
    adapter_plan = json.loads(text(
        "docs/specs/codex_control_plane/CODEX-HISTORY-ADAPTER.plan.json"
    ))
    assert adapter_plan["profile"] == "docs/specs/codex_control_plane/PROFILE.md"
    assert adapter_plan["gates"]["release"]["applicability"] == "not_applicable"
    assert all(adapter_plan["gates"][gate]["applicability"] == "required" for gate in (
        "domain", "behavior", "spec", "contract", "test_driven_implementation",
        "refactor", "review_integrate", "deploy", "operate", "maintain_retire",
    ))
    assert adapter_contract["unavailable_reasons"] == {
        "tokens": "stable_thread_response_omits_tokens",
        "cost": "stable_thread_response_omits_cost",
    }
    assert len(adapter_contract["generated_schema_sha256"]) == 6
    assert all(re.fullmatch(r"[0-9a-f]{64}", digest)
               for digest in adapter_contract["generated_schema_sha256"].values())
    probe_fields = adapter_contract["probe_output_schema"]["properties"]
    assert "page_digest" not in probe_fields
    assert all("subAgentThreadSpawn" in request["sourceKinds"]
               for request in adapter_contract["thread_list"]["requests"])
    normalized_adapter = " ".join(adapter.split())
    assert "unsafe item is discarded, safe siblings remain ordered" in normalized_control_plane
    for phrase in (
        "Timestamps remain Unix seconds",
        "private stdin subprocess",
        "Any server request, second response, unknown envelope field",
        "memory consolidation mapping to `subAgentOther`",
        "codex-project-v1\\0unknown",
        "then compared with lifecycle canonical JSON",
        "`turn_count` is the number of native turns",
        "Tool counts equal emitted signals",
        "Frozen item discriminator",
        "never invokes `thread/turns/list`, `thread/items/list`",
        'describes `includeTurns` as "full-history hydration"',
        "For either accepted history mode",
        "A rejected text item is discarded in full",
        "unknown user input rejects the complete operation",
    ):
        assert phrase in normalized_adapter


def test_opencode_rolling_stable_preserves_v1_and_gates_v2() -> None:
    manifest = json.loads(text("docs/initiatives/opencode-rolling-stable/MANIFEST.json"))
    slices = {item["id"]: item for item in manifest["slices"]}
    slice_ = slices["opencode-rolling-stable"]
    assert slice_["state"] in {"blocked", "delivered"}
    surface = slices["v2-cli-surface-probe"]
    assert surface["execution_owner"] == "build"
    assert surface["context"] == "opencode_control_plane"
    assert surface["state"] in {"ready", "delivered"}
    qualification = slices["v2-qualification"]
    assert qualification["execution_owner"] == "discovery"
    native = slices["v2-lifecycle-compatibility"]
    assert "v2-cli-surface-probe" in native["depends_on"]
    assert "docs/specs/dbsctr_v3_lifecycle/features/opencode-v2-native-authority.md" in native["artifacts"]
    if qualification["state"] != "delivered":
        assert slices["v2-fleet-cutover-retirement"]["state"] not in {"ready", "delivered"}
    native_plan = json.loads(text("docs/specs/dbsctr_v3_lifecycle/OPENCODE-V2-NATIVE-AUTHORITY.plan.json"))
    assert native_plan["gates"]["deploy"]["applicability"] == "not_applicable"
    assert slice_["execution_owner"] == "build"
    assert slice_["context"] == "dotfiles_ai_distribution"
    assert set(slice_["requirements"]) == {f"INT-{index:03d}" for index in range(1, 10)}
    spec = text("docs/specs/dotfiles_ai_distribution/features/opencode-rolling-stable.md")
    for phrase in (
        "opencode-darwin-arm64.zip",
        "opencode-linux-arm64.tar.gz",
        "opencode-linux-x64.tar.gz",
        "all-target staging",
        "Current OpenCode/Herdr processes are never restarted",
        "full AI apply",
        "root-owned `/usr/local/libexec/opencode`",
        "user-local `~/.local/libexec/dotfiles-ai/opencode`",
    ):
        assert phrase in spec
    plan = json.loads(text("docs/specs/dotfiles_ai_distribution/OPENCODE-ROLLING-STABLE.plan.json"))
    assert plan["profile"] == "docs/specs/dotfiles_ai_distribution/PROFILE.md"
    assert plan["gates"]["release"]["applicability"] == "not_applicable"

    projection = text(
        "docs/specs/dbsctr_v3_lifecycle/features/history-incident-query-performance.md"
    )
    assert "history-source-index-refresh" in projection
    assert "single SQLite read transaction" in projection
    assert "material_kind" in projection
    assert "CREATE TABLE index_messages" not in projection
    schedule = text(
        "docs/specs/dotfiles_ai_distribution/features/history-projection-refresh-schedule.md"
    )
    assert "04:30" in schedule
    assert "single-flight" in schedule
    assert "prior ready snapshot" in schedule
    speed = json.loads(text("docs/initiatives/dbsctr-cycle-speed/MANIFEST.json"))
    refresh = next(item for item in speed["slices"]
                   if item["id"] == "history-projection-refresh-schedule")
    assert refresh["state"] == "delivered"
    assert refresh["depends_on"] == ["history-incident-query-core"]
    slices = {item["id"]: item for item in speed["slices"]}
    assert slices["history-incident-query-core"]["state"] == "delivered"
    assert slices["historical-reporting-repair"]["state"] == "delivered"
    assert slices["history-projection-refresh-schedule"]["state"] == "delivered"
    assert slices["history-projection-refresh-schedule"]["requirements"][-2:] == ["INT-050", "INT-051"]
    assert "900..3600" in schedule and "900..7200" not in schedule
    assert "explicit age" in " ".join(schedule.split())
    for phrase in ("status` mode", "SIGTERM to that group", "consecutive-failure counter",
                   "run-state\nfile", "history-projection-refresh status",
                   "scheduler_state_invalid\\n", "never_run"):
        assert phrase in schedule

    probe = json.loads(text("docs/specs/codex_control_plane/identity-probe-result.json"))

    def validate_probe(value):
        assert set(value) == {
            "schema_version", "release", "adapter_revision", "disposition", "mapping",
            "protocol_schema_sha256", "platforms",
        }
        assert value["schema_version"] == 1
        assert value["release"] == "0.151.0"
        assert value["adapter_revision"] == "codex-adapter-1"
        assert value["disposition"] in {"exact", "mapped"}
        assert value["mapping"] in {
            "hook_session_id_equals_thread_id",
            "hook_session_id_equals_thread_session_id",
        }
        assert set(value["platforms"]) == {"host_macos", "fedora_lima_guest"}
        for result in value["platforms"].values():
            assert set(result) == {
                "cli_thread_relation", "thread_session_relation", "resume_identity",
                "fork_parent_relation", "fork_session_relation", "content_rejection",
                "cli_jsonl_sha256", "hook_evidence_sha256",
                "app_server_evidence_sha256",
            }
            assert result["cli_thread_relation"] == "exact"
            assert result["thread_session_relation"] in {"thread", "distinct"}
            assert result["resume_identity"] == "exact"
            assert result["fork_parent_relation"] == "exact"
            assert result["fork_session_relation"] in {
                "parent_session", "fork_thread", "distinct",
            }
            assert result["content_rejection"] in {"passed", "not_observed"}
        digests = [value["protocol_schema_sha256"]] + [
            digest
            for result in value["platforms"].values()
            for key, digest in result.items()
            if key.endswith("_sha256")
        ]
        assert all(
            len(digest) == 64 and set(digest) <= set("0123456789abcdef")
            for digest in digests
        )

    validate_probe(probe)
    assert probe["disposition"] == "exact"
    assert probe["mapping"] == "hook_session_id_equals_thread_id"
    invalid_probe = dict(probe, unexpected_private_field="rejected")
    try:
        validate_probe(invalid_probe)
    except AssertionError:
        pass
    else:
        raise AssertionError("identity probe schema accepted an unknown field")


def test_v3_module_registry_is_extensible_and_normalized():
    modules = SKILLS / "dbsctr/modules"
    references = SKILLS / "dbsctr/references"
    expected = {"python.md", "shell.md", "mojo.md", "security.md", "data.md", "cloud.md", "ml.md", "analytics.md", "web.md"}
    assert {path.name for path in modules.glob("*.md")} == expected
    assert {path.name for path in references.glob("*.md")} == {
        "data.md",
        "cloud.md",
        "ml.md",
        "analytics.md",
        "python.md",
        "python-specialists.md",
        "python-stack-specialists.md",
        "database-specialists.md",
        "platform-specialists.md",
        "specialist-selection.md",
            "semantic-audit.md",
            "integration-coordinator.md",
            "delegation-handoff.md",
            "spec-visuals.md",
            "web.md",
            "openai.md",
            "anthropic.md",
        }

    for path in modules.glob("*.md"):
        body = path.read_text()
        for heading in (
            "## Applicability",
            "## Engineering Profile Extensions",
            "## Required Outcomes",
            "## Conditional Controls",
            "## Validation Capabilities",
            "## Lifecycle Obligations",
        ):
            assert heading in body, f"{path}: missing {heading}"
        for label in ("REQUIRED", "CONDITIONAL", "PROJECT POLICY", "EXAMPLE"):
            assert label in body, f"{path}: missing {label} guidance"


def test_project_specific_module_rules_are_not_normative():
    module_text = "\n".join(
        path.read_text() for path in (SKILLS / "dbsctr/modules").glob("*.md")
    )
    for banned in (
        "Every IaC component returns a typed dataclass",
        "All three layers required",
        "Typer CLI alongside Prefect",
        "F1 (macro) | ≥ 0.68",
        "+6% accuracy",
    ):
        assert banned not in module_text


def test_qa_accepts_v3_capabilities_without_breaking_scoped_mode():
    qa = text(SKILLS / "qa/SKILL.md")
    for term in (
        "Engineering Profile",
        "Capability Requirement",
        "capability gap",
        "accepted_risk",
        "scoped",
        "full",
    ):
        assert term in qa
    assert "do not install tools" in qa


def test_ci_and_specs_cover_lifecycle_sources():
    workflow = text(".github/workflows/test.yml")
    ordinary_lanes = {("3.14", "0.83.0")}
    compatibility_lanes = ordinary_lanes | {(version, "0.83.0") for version in ("3.12", "3.13", "3.15")}
    for name in ("test-shard", "test-early", "test"):
        job = workflow_job(workflow, name)
        selection = re.search(
            r"(?m)^        python-version:\s*\$\{\{\s*fromJSON\(\((.*?)\)\s*"
            r"&&\s*'([^']+)'\s*\|\|\s*'([^']+)'\)\s*\}\}\s*$", job)
        assert selection, "both matrices must retain distinct compatibility and ordinary-event branches"
        condition = re.fullmatch(
            r"\s*github\.event_name\s*==\s*'([^']+)'\s*\|\|\s*"
            r"github\.event_name\s*==\s*'([^']+)'\s*", selection.group(1))
        assert condition
        compatibility_events = set(condition.groups())
        assert compatibility_events == {"schedule", "workflow_dispatch"}
        compatibility = json.loads(selection.group(2))
        ordinary = json.loads(selection.group(3))
        worktrunk = re.search(r"(?m)^        worktrunk-version:\s*(\[[^\n]+\])\s*$", job)
        assert worktrunk
        worktrunk_versions = json.loads(worktrunk.group(1))
        shard = re.search(r"(?m)^        shard:\s*(\[[^\n]+\])\s*$", job)
        if name in {"test-shard", "test-early"}:
            numbers = list(range(1, 13)) if name == "test-shard" else [0]
            assert shard and json.loads(shard.group(1)) == numbers
            partitions = list(map(str, numbers))
        else:
            assert shard is None, "aggregate jobs must represent whole lanes"
            partitions = [""]
        included = re.search(r"(?m)^        include:\n((?: {10,}[^\n]*\n)+)", job)
        included_jobs = re.findall(
            r'(?m)^          - python-version:[ \t]*"([^"]+)"\n'
            r'            worktrunk-version:[ \t]*"([^"]+)"'
            r'(?:\n            shard: ([0-3]))?', included.group(1)) if included else []
        assert included_jobs == []
        for event in ("push", "pull_request", "schedule", "workflow_dispatch"):
            versions = compatibility if event in compatibility_events else ordinary
            actual_jobs = [(version, tool, partition) for version in versions
                           for tool in worktrunk_versions for partition in partitions] + included_jobs
            lanes = compatibility_lanes if event in compatibility_events else ordinary_lanes
            expected_jobs = [(version, tool, partition) for version, tool in lanes for partition in partitions]
            assert Counter(actual_jobs) == Counter(expected_jobs), (name, event)
        assert "fail-fast: false" in job
    assert "push:\n    branches: [main]" in workflow
    assert "pull_request:\n\n" in workflow
    assert "fail-fast: false" in workflow
    assert "timeout-minutes: 150" in workflow
    assert "contents: read" in workflow
    assert "cancel-in-progress: ${{ github.event_name == 'pull_request' }}" in workflow
    assert "name: test (${{ matrix.python-version }})" in workflow

    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    for term in ("Engineering Profile", "Gate Ledger", "MethodWeave", "RigorWeave"):
        assert term in spec


def test_ci_runtime_check_rejects_wrong_root_and_child_interpreters(tmp_path):
    workflow = text(".github/workflows/test.yml")
    step = next((step for step in workflow_steps(workflow)
                 if step.startswith("name: Verify selected Python runtime\n")), None)
    assert step is not None, "CI must verify the root and python3 child before qualification"
    assert re.search(r'EXPECTED_PYTHON:\s*[\"\']?\$\{\{\s*matrix\.python-version\s*\}\}', step)
    invocation = re.search(r"(?m)^ +uv run\s+([^\n]+)<<'PY'\n", step)
    assert invocation
    assert re.search(r"(?:^|\s)--frozen(?:\s|$)", invocation.group(1))
    assert re.search(r'--python\s+[\"\']?\$EXPECTED_PYTHON\b', invocation.group(1))
    assert re.search(r"--group\s+test\s+python\s+-I\s+-B\s+-\s*$", invocation.group(1))
    script = re.search(r"(?ms)^ +uv run [^\n]*<<'PY'\n(.*?)^ +PY[ \t]*$", step)
    assert script
    code = textwrap.dedent(script.group(1))
    lock = (ROOT / "uv.lock").read_bytes()
    (tmp_path / "uv.lock").write_bytes(lock)
    binaries = tmp_path / "bin"
    binaries.mkdir()
    child = binaries / "python3"
    child.symlink_to(sys.executable)
    requested = f"{sys.version_info.major}.{sys.version_info.minor}"

    def check(expected):
        return subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=tmp_path,
                              env={"PATH": str(binaries), "EXPECTED_PYTHON": expected},
                              capture_output=True, text=True, timeout=10)

    matched = check(requested)
    assert matched.returncode == 0, matched.stderr
    evidence = json.loads(matched.stdout)
    actual = ".".join(map(str, sys.version_info[:3]))
    assert evidence["requested"] == requested
    assert evidence["python"] == actual
    assert evidence["python3"] == actual
    assert evidence["lock_sha256"] == hashlib.sha256(lock).hexdigest()
    assert check(f"{sys.version_info.major}.{sys.version_info.minor + 1}").returncode != 0
    child.unlink()
    child.write_text("#!/bin/sh\nprintf '%s\\n' '[0, 0, 0]'\n")
    child.chmod(0o755)
    assert check(requested).returncode != 0
    child.unlink()
    assert check(requested).returncode != 0


def test_dbsctr_commits_gate_increments_and_pushes_completed_cycles():
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    for term in (
        "Gate Commit",
        "Final Push",
        "At cycle start",
        "pre-cycle ahead commits",
        "without another confirmation",
        "Never force-push automatically",
        "dvc push",
        "worktree is clean",
    ):
        assert term in dbsctr



def test_v31_separates_gate_dimensions_and_scales_artifacts():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    discovery = text(SKILLS / "discovery/SKILL.md")
    qa = text(SKILLS / "qa/SKILL.md")

    for term in ("Gate Applicability", "Gate Result", "Gate Exception", "Cycle Record", "Method Revision"):
        assert term in spec
        assert term in dbsctr
    assert "Git common directory" in dbsctr
    assert "Every cycle reviews README and CHANGELOG" in dbsctr
    assert "ticket" not in dbsctr.lower()
    assert "never creates, reads, updates, or requires PM Kernel tickets" in discovery
    assert "no unresolved question can materially change" in discovery
    assert "95%" not in discovery
    assert "structured" in qa.lower() and "Gate Result" in qa


def test_v31_templates_match_artifact_and_gate_contracts():
    spec_template = text("docs/specs/_template_spec.md")
    changelog_template = text("docs/specs/_template_changelog.md")
    assert "Applicability | Result" in spec_template
    assert "Artifact Review" in spec_template
    assert "Gate commits" in changelog_template


def test_v334_normative_specs_require_accessible_visual_evidence():
    policy = text(SKILLS / "dbsctr/references/spec-visuals.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    discovery = text(SKILLS / "discovery/SKILL.md")
    template = text("docs/specs/_template_spec.md")
    excluded = {"CHANGELOG.md", "ROADMAP.md", "PROFILE.md", "_template_changelog.md"}
    specs = sorted(path for path in (ROOT / "docs/specs").rglob("*.md") if path.name not in excluded)

    for term in ("Visual Evidence Plan", "Text Equivalent", "quantitative", "not_applicable"):
        assert term in policy
        assert term in template
    assert "references/spec-visuals.md" in dbsctr
    assert "../dbsctr/references/spec-visuals.md" in discovery

    for path in specs:
        body = text(path)
        assert "## Visual Evidence" in body, path.relative_to(ROOT)
        assert "quantitative" in body.lower(), path.relative_to(ROOT)
        for diagram in re.findall(r"```mermaid\n(.*?)```", body, re.DOTALL):
            assert "accTitle:" in diagram, path.relative_to(ROOT)
            assert "accDescr:" in diagram, path.relative_to(ROOT)


def test_v31_helper_and_reviewer_surfaces_exist():
    helper = ROOT / "dot_local/bin/executable_dbsctrctl"
    reviewer = ROOT / "private_dot_config/opencode/agents/reviewer-openai.md"
    assert helper.exists()
    assert reviewer.exists()
    assert "mode: subagent" in reviewer.read_text()
    assert "edit: deny" in reviewer.read_text()


def test_v32_requires_planned_ordered_monotonic_cycles():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    discovery = text(SKILLS / "discovery/SKILL.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    roadmap = text("docs/specs/dbsctr_v3_lifecycle/ROADMAP.md")

    for term in ("Method Revision `3.30`", "applicability plan", "predecessor", "V3.1"):
        assert term in dbsctr
    assert "schema version `1`" in spec
    assert "dbsctrctl start --plan PATH" in discovery
    assert ".dbsctr/plans/" in discovery and ".dbsctr/plans/" in dbsctr
    assert "schema_version" in helper and "raise-risk" in helper
    for milestone in ("V3.2", "V3.3", "V3.4", "V3.5", "V3.6"):
        assert milestone in roadmap


def test_v33_uses_common_worktree_registry_and_delivery_lock():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    for term in ("<git-common-dir>/dbsctr/cycles/", "worktrees/<worktree-id>/active", "Delivery Target Lock"):
        assert term in spec
    assert "--git-common-dir" in helper
    assert "LOCK_EX | fcntl.LOCK_NB" in helper


def test_v34_automates_isolation_and_safe_cleanup():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    for term in ("dbsctrctl begin", "24 hours", "unknown ahead commits"):
        assert term in spec
    assert "commands.add_parser(\"begin\")" in helper
    assert "commands.add_parser(\"cleanup\")" in helper
    assert "dbsctrctl begin --plan" in dbsctr


def test_v35_keeps_opencode_and_herdr_as_adapters():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    for term in ("dbsctr_status", "dbsctr_begin", "execution/visibility plane", "pane history disabled"):
        assert term in spec
    assert "Invoke `dbsctrctl` through native shell permissions" in dbsctr


def test_v36_audit_is_fixed_commit_report_only_and_distinct_from_qa():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    for term in ("report-only", "one Git commit", "dbsctr_audit", "does not duplicate `/qa`"):
        assert term in spec
    assert "Lifecycle Reconciliation Audit" in dbsctr
    assert "Never infer" in dbsctr


def test_v362_uses_validated_build_begin_authorization_and_method_revision_compatibility():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    assert "CURRENT_METHOD_REVISION = \"3.30\"" in helper
    assert '"method_revision": CURRENT_METHOD_REVISION' in helper
    assert not (ROOT / "private_dot_config/opencode/tools/dbsctr.ts").exists()
    assert "before any `beginCycle`" in spec
    assert "schema-less/schema-1/schema-2" in spec
    assert "register the prepared clean linked checkout" in dbsctr
    assert "--expected-launch-digest" in dbsctr and "Never synthesize" in dbsctr


def test_v326_inventory_and_batch_cleanup_remain_explicit_and_dvc_efficient():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    for term in ("Worktree Inventory", "Cleanup Candidate", "cleanup --completed", "reflink,copy"):
        assert term in spec
    assert 'commands.add_parser("worktree-list")' in helper
    assert 'cleanup_target.add_argument("--completed"' in helper


def test_stale_cycle_retirement_is_explicit_and_preserves_dirty_work():
    helper = (ROOT / "dot_local/bin/executable_dbsctrctl").read_text()
    spec = (ROOT / "docs/specs/dbsctr_v3_lifecycle/STALE_CYCLE_RETIREMENT.md").read_text()
    assert 'commands.add_parser("cycle-retire")' in helper
    assert 'commands.add_parser("cycle-retire-worktree")' in helper
    assert "refusing to retire a dirty cycle worktree" in helper
    assert "preserves the cycle record" in spec.lower() or "preserve the cycle record" in spec.lower()


def test_v324_profiles_explicit_spans_and_keeps_dispatch_primary_mediated():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    for term in ("Phase Span", "Execution DAG", "90 days", "partial", "10 percent"):
        assert term in spec
    for term in ("dbsctrctl phase-span", "dbsctrctl execution-dag", "primary", "serial"):
        assert term in dbsctr
    assert "does not dispatch" in dbsctr
    assert 'commands.add_parser("phase-span")' in helper
    assert 'commands.add_parser("phase-report")' in helper
    assert 'commands.add_parser("execution-dag")' in helper
    assert 'commands.add_parser("execution-benchmark")' in helper
    assert not (ROOT / "private_dot_config/opencode/tools/dbsctr.ts").exists()


def test_v316_review_skill_has_separate_private_history_and_replay_modes():
    review = text(SKILLS / "dbsctr-review/SKILL.md").lower()
    for term in ("inbox", "history", "replay", "standing", "privacy", "raw transcript", "tombstone"):
        assert term in review
    assert "dbsctrctl review-history" in review
    assert "dbsctrctl review-history-save" in review
    assert "builder" in review and "denied" in review


def test_v310_product_intent_and_web_ui_are_conditional_and_accessible():
    discovery = text(SKILLS / "discovery/SKILL.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    web = text(SKILLS / "dbsctr/modules/web.md")
    references = text(SKILLS / "dbsctr/references/web.md")
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")

    assert "docs/specs/<context>/PRODUCT.md" in discovery
    assert "Do not create synthetic Product Intent" in discovery
    assert "Only create or" in discovery and "when no existing artifact satisfies" in discovery
    assert "Never duplicate an existing authoritative product artifact" in discovery
    assert "selected authoritative artifact records" in spec
    assert "creates `PRODUCT.md` only when no existing artifact satisfies it" in spec
    assert "modules/web.md" in dbsctr
    assert "WCAG 2.2 AA" in web
    for outcome in ("keyboard", "focus", "semantics", "contrast", "zoom", "reflow", "target size", "reduced-motion"):
        assert outcome in web
    assert "standard-defined exception" in web
    assert "Automated checks and screenshots are supporting evidence only" in web
    assert "Playwright" in references and "Flowbite Pro" in references
    assert "Playwright" not in web and "Flowbite Pro" not in web
    assert "Configure an MCP server only" in references and "within that project" in references
    assert "Never create or modify user-global" in references
    assert "MCP output is a tool hint, not source authority or gate evidence" in references


def test_v37_inspection_is_fixed_commit_bounded_and_read_only():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    for term in ("Fixed-Commit Inspection Contract", "`read`, `tree`", "`search`, and", "`object` actions", "dirty overlay"):
        assert term in spec
    assert 'commands.add_parser("inspect")' in helper
    assert "INSPECT_RESPONSE_HARD" in helper
    assert "dbsctrctl inspect" in text(SKILLS / "dbsctr/SKILL.md")


def test_v38_retains_secret_safe_evidence_and_conditional_python_reference():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    helper = text("dot_local/bin/executable_dbsctrctl")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    python = text(SKILLS / "dbsctr/references/python.md")
    for term in ("schema version `3`", "record-evidence", "withheld", "no_content", "256 KiB"):
        assert term in spec
    assert 'commands.add_parser("record-evidence")' in helper
    for term in ("op://", "op run", "Pydantic Settings", "SecretStr", "fake environment"):
        assert term in python
    assert "record-evidence GATE" in dbsctr


def test_v39_semantic_reconciliation_is_fixed_commit_report_only_and_authority_ordered():
    spec = text("docs/specs/dbsctr_v3_lifecycle/README.md")
    dbsctr = text(SKILLS / "dbsctr/SKILL.md")
    protocol = text(SKILLS / "dbsctr/references/semantic-audit.md")
    classifications = ("consistent", "confirmed_drift", "stale_evidence", "missing_artifact",
                       "authority_conflict", "historical_unlabelled", "unverified_claim", "out_of_scope")
    for term in classifications:
        assert term in protocol
        assert protocol.count(f"- `{term}`:") == 1
    for term in ("report-only", "resolved commit", "Absence of contradiction", "private machine paths",
                 "inventory_findings", "public=false", "authoritative=false"):
        assert term in spec
    assert "references/semantic-audit.md" in dbsctr
    assert "Graph paths never prove a claim" in protocol
    assert "never project authority" in protocol and "publishable source" in protocol
    assert "first matching rule" in protocol
    assert "dbsctrctl inspect" in protocol and "never read its filesystem" in protocol
    assert "never read withheld content" in protocol
    assert "Keep `/qa full` separate" in protocol
    for boundary in ("never changes files", "lifecycle state", "without explicit approval"):
        assert boundary in protocol


def test_dbsctr_backlog_is_report_only_priority_queue():
    backlog = text(SKILLS / "dbsctr-backlog/SKILL.md")
    assert "P2/P3" in backlog and "state is `claimed`" in backlog
    assert "This skill is report-only" in backlog
    for term in ("Do not reprioritize", "advance", "recover", "abandon", "launch", "merge"):
        assert term in backlog


def test_dks_retirement_slices_preserve_non_dks_delivery():
    manifest = json.loads(text("docs/initiatives/dbsctr-cycle-speed/MANIFEST.json"))
    slices = {item["id"]: item for item in manifest["slices"]}
    assert slices["dks-routing-disable"]["state"] == "delivered"
    assert slices["dks-host-disable"]["state"] == "delivered"
    assert slices["dks-state-retirement"]["state"] == "ready"
    assert slices["dks-host-disable"]["depends_on"] == ["dks-routing-disable"]
    assert slices["dks-state-retirement"]["depends_on"] == ["dks-host-disable"]
    retirement = " ".join(text(
        "docs/specs/dbsctr_knowledge_store/features/dks-state-retirement.md"
    ).split())
    assert "INT-058" in slices["dks-state-retirement"]["requirements"]
    assert "Preserve `knowledge/postgres` recursively" in retirement
    assert "never recursively delete the knowledge root" in retirement
    assert "PM baselines are not residual DKS state" in retirement
    assert "delete the complete configured DKS knowledge-state tree" not in retirement
    # pm-postgres-baseline retired with the lima execution path (2026-11-18)
    for name in ("dks-fast-fallback", "runtime-query-recovery",
                 "knowledge-privacy-lock-isolation", "dks-routing-value-gate"):
        assert slices[name]["state"] == "blocked"
    assert slices["history-incident-runtime-recovery"]["depends_on"] == [
        "history-incident-query-core", "history-projection-refresh-schedule"]
    for path, phrase in (
        ("docs/specs/opencode_control_plane/features/dks-disabled-routing.md",
         "without attempting DKS"),
        ("docs/specs/dotfiles_ai_distribution/features/dks-feature-retirement.md",
         "enabled=true` before redesign"),
        ("docs/specs/dbsctr_knowledge_store/features/dks-state-retirement.md",
         "No archive or recovery copy"),
    ):
        assert phrase in text(path)


def test_evidence_authority_guidance_names_the_sandbox_rules():
    # Linux consumers learned these rules by trial; the skill states them where the
    # authority is chosen.
    source = " ".join(text(SKILLS / "dbsctr/SKILL.md").split())
    for phrase in ("read-only host view", "no network", "ignored files", "absolute path",
                   "pytest -p no:cacheprovider", "ruff --no-cache", "`uv run`", "`pre-commit`"):
        assert phrase in source, phrase
    for phrase in ("PYTHONDONTWRITEBYTECODE=1", "declared absence", "bin/python", "sys.prefix",
                   "project lock", "`-I` or `-E`", "`-B`", "program_unavailable"):
        assert phrase in source, phrase


def test_evidence_guidance_orders_commit_and_final_obligations():
    assert "(features/evidence-cycle-speed.md)" in text("docs/specs/dbsctr_v3_lifecycle/README.md")
    evidence = text(SKILLS / "dbsctr/SKILL.md").split("## Evidence And Git", 1)[1]
    steps = ("evidence-plan --gate", "reference-evidence GATE", "record-evidence",
             "gate-commit --gates", "status --json", "record-tree-proof --json", "final-push")
    positions = [evidence.index(step) for step in steps]
    assert positions == sorted(positions)
    for term in ("--paths", "no-file gates", "evidence_head_advanced", "uncommitted gate evidence HEAD is stale"):
        assert term in evidence, term


def test_shadow_guidance_keeps_failures_and_required_ci_independent():
    review = text(SKILLS / "dbsctr/SKILL.md").split("### Review/Integrate", 1)[1].split("### Release", 1)[0]
    for term in ("budget_exhausted", "zero credit", "completed failure", "comparison unavailable",
                 "required CI", "merge authority"):
        assert term in " ".join(review.split()), term
