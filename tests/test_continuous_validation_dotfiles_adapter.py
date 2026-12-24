"""Repository-owned shadow selection, ownership table and native-lane boundaries."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest


SOURCE = Path(__file__).parents[1] / ".github/continuous_validation.py"
BROAD = ["dotfiles.syntax", "dotfiles.instructions", "dotfiles.adapter", "dotfiles.full", "dotfiles.portable"]
FULL = [
    "dotfiles.syntax", "dotfiles.instructions", "dotfiles.adapter", "dotfiles.lifecycle",
    "dotfiles.docs", "dotfiles.skills", "dotfiles.dagger_ci", "dotfiles.opencode",
    "dotfiles.codex", "dotfiles.coordinator", "dotfiles.distribution",
    "dotfiles.full", "dotfiles.portable",
]
ADAPTER_PATHS = [".github/continuous_validation.py", "tests/test_continuous_validation_dotfiles_adapter.py",
                 "tests/test_dotfiles_validation_adapter.py"]
LIFECYCLE_PATHS = ["dot_local/bin/executable_dbsctrctl", "dot_local/share/dotfiles-ai/dbsctrctl_core.py",
                   "docs/specs/dbsctr_v3_lifecycle/features/harness-history-source.schemas.json",
                   "tests/test_dbsctrctl.py", "tests/test_evidence_reuse.py"]
DAGGER = {"dagger": {"engine": "unix:///fixture.sock", "image": "fixture-pinned-image",
                     "python_version": "3.14.0", "uv_version": "0.9.2"},
          "dagger_helper_argv": ["/fixture/helper"]}


@pytest.fixture
def adapter():
    spec = importlib.util.spec_from_file_location("dotfiles_shadow_adapter", SOURCE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _select(adapter, trigger, paths):
    return adapter.select({"schema_version": 1, "trigger": trigger, "changed_paths": paths, "config": {}})


def _check(adapter, identity, config=None):
    return next(check for check in adapter.describe(config)["checks"] if check["id"] == identity)


def _serve(adapter, monkeypatch, components, dependencies=()):
    """Serve a synthetic ownership table; the shipped table stays digest-bound."""
    table = {"schema_version": 1, "components": list(components), "dependencies": list(dependencies),
             "broad_check_ids": BROAD}
    monkeypatch.setattr(adapter, "_ownership", lambda: table)
    return table


def _git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), *arguments], check=True, capture_output=True, text=True).stdout.strip()


def _repository(name):
    root = name / "snapshot"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.name", "Fixture")
    _git(root, "config", "user.email", "fixture@invalid")
    _git(root, "config", "commit.gpgsign", "false")
    (root / "README").write_text("base\n")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    base = _git(root, "rev-parse", "HEAD")
    (root / ".github").mkdir()
    (root / ".github" / "continuous_validation.py").write_text("# fixture adapter change\n")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "adapter change")
    return root, base


@pytest.fixture
def snapshot(tmp_path):
    """A self-contained Git snapshot whose only change is the owned adapter path."""
    return _repository(tmp_path)


def _action_cli(*args, request, expected=0):
    payload = request if isinstance(request, bytes) else json.dumps(request).encode()
    result = subprocess.run([sys.executable, "-IB", str(SOURCE), *args], input=payload,
                            capture_output=True, timeout=15)
    assert result.returncode == expected and not result.stderr
    return json.loads(result.stdout)


def test_action_cli_describes_the_runner_manifest(adapter):
    config = {"dagger": {"uv_version": "0.9.2"}}
    assert _action_cli("describe", request={"schema_version": 1, "config": config}) == adapter.describe(config)


def test_action_cli_selects_committed_dependencies(snapshot):
    root, base = snapshot
    request = {"schema_version": 1, "config": {}, "snapshot": str(root), "base": base,
               "trigger": "commit", "changed_paths": ["private_dot_config/dotfiles-ai/continuous_validation/runner.py"]}
    assert _action_cli("select", request=request) == {
        "schema_version": 1, "basis": "affected", "complete": False, "reason": "affected_by_changed_paths",
        "checks": ["dotfiles.adapter", "dotfiles.dagger_ci", "dotfiles.portable"],
    }


def test_action_cli_execute_preserves_selection_and_missing_runtime(adapter, snapshot, tmp_path):
    root, base = snapshot
    log = tmp_path / "check.log"
    request = {"schema_version": 1, "config": {}, "snapshot": str(root), "base": base,
               "trigger": "commit", "log_path": str(log)}
    for identity, reason in (("dotfiles.syntax", "selection_mismatch"),
                             ("dotfiles.portable", "dagger_runtime_unconfigured")):
        value = _action_cli("execute", request={**request, "check": _check(adapter, identity)})
        assert value == adapter._result(identity, "unavailable", reason)
    assert not log.exists()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux native syntax lane")
def test_action_cli_execute_keeps_syntax_details_in_private_log(adapter, snapshot, tmp_path):
    root, base = snapshot
    (root / "broken.py").write_text("def broken(:\n")
    _git(root, "add", "broken.py")
    _git(root, "commit", "-q", "-m", "syntax fixture")
    log = tmp_path / "syntax.log"
    request = {"schema_version": 1, "config": {}, "snapshot": str(root), "base": base,
               "trigger": "commit", "log_path": str(log), "check": _check(adapter, "dotfiles.syntax")}
    value = _action_cli("execute", request=request)
    assert (value["check_id"], value["status"], value["exit_code"]) == ("dotfiles.syntax", "failed", 1)
    assert value["diagnostic_codes"] == ["python_syntax_error"] and "broken.py" not in json.dumps(value)
    assert json.loads(log.read_bytes()) == {"syntax_error_paths": ["broken.py"]}
    assert log.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("args", [(), ("other",), ("extra", "describe"), ("describe", "extra"),
                                  ("describe", "describe"), ("select", "execute")])
def test_action_cli_requires_exactly_one_known_action(args):
    assert _action_cli(*args, request={"schema_version": 1, "config": {}}, expected=2) == {
        "schema_version": 1, "error": "adapter_protocol_invalid"}


@pytest.mark.parametrize("action,request_body", [
    ("describe", b"{"), ("describe", {"schema_version": 1, "extra": True}),
    ("describe", {"schema_version": True}), ("describe", {"schema_version": 1, "config": []}),
    ("select", {"schema_version": 1, "trigger": "commit", "changed_paths": ["../outside"]}),
    ("execute", []), ("execute", {"schema_version": 1, "check": None}),
    ("execute", {"schema_version": 1, "check": {"id": []}}),
])
def test_action_cli_refuses_invalid_input_without_a_traceback(action, request_body):
    assert _action_cli(action, request=request_body, expected=2) == {
        "schema_version": 1, "error": "adapter_protocol_invalid"}


def test_action_cli_refuses_oversized_and_deep_requests(adapter):
    for payload in (b'{"schema_version":1}' + b" " * adapter.LIMIT, b"[" * 2048 + b"]" * 2048):
        assert _action_cli("describe", request=payload, expected=2) == {
            "schema_version": 1, "error": "adapter_protocol_invalid"}


def test_definitions_are_uncached_and_preserve_native_and_dagger_lanes(adapter):
    value = adapter.describe()
    checks = {check["id"]: check for check in value["checks"]}
    assert value["schema_version"] == 1
    assert all(check["cacheable"] is False for check in checks.values())
    assert checks["dotfiles.full"]["class"] == "expensive"
    assert checks["dotfiles.adapter"]["lane"]["os"] == "linux"
    assert checks["dotfiles.portable"]["backend"] == "dagger"


def test_repository_manifest_is_accepted_by_shared_runner(adapter):
    source = SOURCE.parents[1] / "private_dot_config/dotfiles-ai/continuous_validation/runner.py"
    spec = importlib.util.spec_from_file_location("shadow_manifest_contract", source)
    assert spec is not None and spec.loader is not None
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    value = adapter.describe()
    assert runner.validate_manifest(value) == value


def test_described_lanes_follow_the_hosted_linux_matrix(adapter):
    checks = adapter.describe()["checks"]
    assert [check["id"] for check in checks] == FULL
    assert all(check["lane"]["os"] == "linux" for check in checks)
    assert {check["id"] for check in checks if check["backend"] == "native"} == set(FULL) - {"dotfiles.portable"}
    assert _check(adapter, "dotfiles.portable")["lane"]["python"] == "3.14"
    assert _check(adapter, "dotfiles.portable", DAGGER)["lane"]["python"] == "3.14.0"
    assert _check(adapter, "dotfiles.instructions", DAGGER)["lane"]["python"] == "3.14"


def test_shipped_table_maps_adapter_and_lifecycle_components(adapter):
    table = adapter._ownership()
    by_id = {component["id"]: component for component in table["components"]}
    assert list(by_id) == [
        "validation-adapter",
        "lifecycle-helper",
        "continuous-validation-runtime",
        "dagger-ci-module",
        "docs-governance",
        "portable-skills",
        "opencode-control-plane",
        "codex-control-plane",
        "integration-coordinator",
        "workstation-distribution",
    ]
    assert set(ADAPTER_PATHS) <= set(by_id["validation-adapter"]["owned_path_patterns"])
    assert by_id["validation-adapter"]["check_ids"] == ["dotfiles.adapter"]
    assert set(LIFECYCLE_PATHS) <= set(by_id["lifecycle-helper"]["owned_path_patterns"])
    assert by_id["lifecycle-helper"]["check_ids"] == ["dotfiles.lifecycle"]
    assert "private_dot_config/dotfiles-ai/continuous_validation/**" in by_id["continuous-validation-runtime"]["owned_path_patterns"]
    assert by_id["continuous-validation-runtime"]["check_ids"] == ["dotfiles.portable"]
    assert {".github/ci/**", "tests/ci_shard.py", "tests/ci_shard_allocation.json",
            "tests/test_ci_shard.py", "tests/test_dagger_ci_module.py"} <= set(by_id["dagger-ci-module"]["owned_path_patterns"])
    assert by_id["dagger-ci-module"]["check_ids"] == ["dotfiles.dagger_ci"]
    assert {"README.md", "docs/**/*.md"} <= set(by_id["docs-governance"]["owned_path_patterns"])
    assert by_id["docs-governance"]["check_ids"] == ["dotfiles.docs"]
    assert "dot_agents/**" in by_id["portable-skills"]["owned_path_patterns"]
    assert by_id["portable-skills"]["check_ids"] == ["dotfiles.skills"]
    assert table["dependencies"] == [
        {"consumer": "validation-adapter", "dependency": "continuous-validation-runtime"},
        {"consumer": "dagger-ci-module", "dependency": "continuous-validation-runtime"},
    ] and table["broad_check_ids"] == BROAD
    check = _check(adapter, "dotfiles.adapter")
    assert check["class"] == "cheap" and check["configuration"]["test_identity"] == "pytest-junit-v1"
    assert check["configuration"]["argv"][-4:] == ["pytest", *ADAPTER_PATHS[1:], "-q"]
    # Verify every concrete test target named in every check descriptor exists in the repository.
    root = SOURCE.parents[1]
    for item in adapter.describe()["checks"]:
        argv = item["configuration"].get("argv") or []
        for token in argv:
            if token.startswith("tests/"):
                module_path = token.split("::", 1)[0]
                assert (root / module_path).is_file(), f"{item['id']} references missing test {token}"


def test_shipped_ownership_covers_over_95_percent_of_tracked_files(adapter):
    root = SOURCE.parents[1]
    if os.environ.get("CI_SNAPSHOT_MANIFEST"):
        spec = importlib.util.spec_from_file_location("ci_shard_coverage", root / "tests/ci_shard.py")
        assert spec is not None and spec.loader is not None
        shard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shard)
        tracked = shard.committed_paths(root)
    else:
        raw = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True).stdout
        tracked = [name.decode() for name in raw.split(b"\0") if name]
    assert tracked
    targeted = sum(1 for path in tracked if _select(adapter, "affected", [path])["basis"] == "affected")
    ratio = targeted / len(tracked)
    assert ratio > 0.95, f"Targeted affected ownership coverage {ratio:.2%} ({targeted}/{len(tracked)}) must exceed 95%"


def test_repository_keeps_no_second_ownership_table(adapter):
    root = SOURCE.parents[1]
    shipped = {component["id"]: component["owned_path_patterns"] for component in adapter._ownership()["components"]}
    if os.environ.get("CI_SNAPSHOT_MANIFEST"):
        # A staged tree is one commit and has no untracked files: its manifest is the inventory.
        spec = importlib.util.spec_from_file_location("ci_shard_committed", root / "tests/ci_shard.py")
        assert spec is not None and spec.loader is not None, "CI helper must have an executable module spec"
        shard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shard)
        names = [name.encode() for name in shard.committed_paths(root) if name.endswith(".json")]
    else:
        names = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                                 "--", "*.json"], capture_output=True, check=True).stdout.split(b"\0")
    tables = []
    for raw in names:
        path = root / raw.decode()
        if not raw or path.stat().st_size > 1024 * 1024:
            continue
        try:
            value = json.loads(path.read_bytes())
        except ValueError:
            continue
        components = value.get("components") if isinstance(value, dict) else None
        if isinstance(components, list) and any(isinstance(item, dict) and "owned_path_patterns" in item for item in components):
            tables.append((raw.decode(), {item["id"]: item["owned_path_patterns"] for item in components}))
    assert tables == [(".github/validation-ownership.json", shipped)]


@pytest.mark.parametrize("path, basis, checks", [
    (".github/continuous_validation.py", "affected", ["dotfiles.adapter"]),
    ("tests/test_dotfiles_validation_adapter.py", "affected", ["dotfiles.adapter"]),
    ("private_dot_config/dotfiles-ai/continuous_validation/runner.py", "affected",
     ["dotfiles.adapter", "dotfiles.dagger_ci", "dotfiles.portable"]),
    (".github/ci/dagger/src/dotfiles_ci/main.py", "affected", ["dotfiles.dagger_ci"]),
    ("tests/test_dagger_ci_module.py", "affected", ["dotfiles.dagger_ci"]),
    ("tests/ci_shard_allocation.json", "affected", ["dotfiles.dagger_ci"]),
    ("README.md", "affected", ["dotfiles.docs"]),
    ("docs/UPDATES.md", "affected", ["dotfiles.docs"]),
    ("docs/specs/continuous_validation/README.md", "affected", ["dotfiles.docs"]),
    ("docs/specs/dbsctr_v3_lifecycle/features/harness-history-source.schemas.json", "affected", ["dotfiles.lifecycle"]),
    ("dot_agents/skills/dbsctr/SKILL.md", "affected", ["dotfiles.skills"]),
    ("private_dot_config/opencode/AGENTS.md", "affected", ["dotfiles.opencode"]),
    ("private_dot_config/dotfiles-ai/codex-managed/README.md", "affected", ["dotfiles.codex"]),
    ("private_dot_config/dotfiles-ai/integration_coordinator/cli.py", "affected", ["dotfiles.coordinator"]),
    ("dot_bashrc", "affected", ["dotfiles.distribution"]),
    (".github/workflows/test.yml", "broad", BROAD),
    (".github/actions/integration-coordinator/action.yml", "broad", BROAD),
    ("uv.lock", "broad", BROAD),
    ("pyproject.toml", "broad", BROAD),
    (".chezmoidata.toml", "broad", BROAD),
    (".chezmoiignore", "broad", BROAD),
    ("tests/ci_shard.py", "broad", BROAD),
    ("unowned.py", "broad", BROAD),
])
def test_selection_follows_changed_paths_through_the_ownership_table(adapter, path, basis, checks):
    for trigger in ("edit", "affected"):
        value = _select(adapter, trigger, [path])
        assert (value["basis"], value["checks"], value["complete"]) == (basis, checks, False)


@pytest.mark.parametrize("path", LIFECYCLE_PATHS)
def test_lifecycle_paths_select_the_focused_pytest_check(adapter, path):
    for trigger in ("edit", "affected"):
        value = _select(adapter, trigger, [path])
        assert (value["basis"], value["checks"], value["complete"]) == (
            "affected", ["dotfiles.lifecycle"], False)
    check = _check(adapter, "dotfiles.lifecycle")
    assert check["backend"] == "native"
    assert check["configuration"]["test_identity"] == "pytest-junit-v1"
    assert check["configuration"]["argv"][-4:] == ["pytest", "tests/test_dbsctrctl.py", "tests/test_evidence_reuse.py", "-q"]


@pytest.mark.parametrize("path", ["uv.lock", "tests/fixtures/sample.py", "unowned.py"])
def test_lifecycle_changes_do_not_override_broad_fallback(adapter, path):
    value = _select(adapter, "affected", [LIFECYCLE_PATHS[0], path])
    assert (value["basis"], value["checks"], value["complete"]) == ("broad", BROAD, False)


def test_selection_without_changed_paths_selects_nothing(adapter):
    value = _select(adapter, "affected", [])
    assert (value["basis"], value["checks"], value["complete"]) == ("affected", [], False)


def test_commit_trigger_selects_the_affected_ownership(adapter):
    value = _select(adapter, "commit", [".github/continuous_validation.py"])
    assert (value["basis"], value["checks"], value["complete"]) == ("affected", ["dotfiles.adapter"], False)


def test_changes_request_cheap_checks_and_keep_full_validation_pending(adapter):
    value = _select(adapter, "edit", ["unowned.py"])
    assert {"dotfiles.syntax", "dotfiles.instructions", "dotfiles.full"} <= set(value["checks"])
    assert value["complete"] is False and value["basis"] == "broad"


def test_checkpoint_includes_native_and_portable_comparators(adapter):
    value = _select(adapter, "checkpoint", [])
    assert {"dotfiles.full", "dotfiles.portable"} <= set(value["checks"])
    assert value["complete"] is True and value["basis"] == "full"


@pytest.mark.parametrize("trigger", ["checkpoint", "manual"])
def test_checkpoint_and_manual_select_the_complete_obligation(adapter, trigger):
    value = _select(adapter, trigger, [".github/continuous_validation.py"])
    assert (value["basis"], value["checks"], value["complete"]) == ("full", FULL, True)
    assert value["reason"] == "full_validation_at_checkpoint"


def test_affected_includes_expensive_checks_and_edit_keeps_the_deferral(adapter, monkeypatch, tmp_path):
    _serve(adapter, monkeypatch, [{"id": "core", "owned_path_patterns": ["src/**"], "check_ids": ["dotfiles.full"]}])
    assert _select(adapter, "affected", ["src/module.py"])["checks"] == ["dotfiles.full"]
    monkeypatch.setattr(adapter.platform, "system", lambda: "Darwin")
    request = {"schema_version": 1, "snapshot": str(tmp_path), "base": "a" * 40, "check": _check(adapter, "dotfiles.full"),
               "log_path": str(tmp_path / "log"), "config": {}}
    deferred = adapter.execute({**request, "trigger": "edit"})
    assert (deferred["status"], deferred["diagnostic_codes"]) == ("unavailable", ["checkpoint_required"])
    monkeypatch.setattr(adapter, "_snapshot", lambda _: tmp_path)
    monkeypatch.setattr(adapter, "_changed", lambda root, base: ["src/module.py"])
    included = adapter.execute({**request, "trigger": "affected"})
    assert (included["status"], included["diagnostic_codes"]) == ("unavailable", ["native_lane_unavailable"])


def test_dependency_edges_add_consumer_checks(adapter, monkeypatch):
    _serve(adapter, monkeypatch, [
        {"id": "library", "owned_path_patterns": ["lib/**"], "check_ids": ["dotfiles.instructions"]},
        {"id": "service", "owned_path_patterns": ["svc/**"], "check_ids": ["dotfiles.full"]}],
        dependencies=[{"consumer": "service", "dependency": "library"}])
    assert _select(adapter, "affected", ["lib/core.py"])["checks"] == ["dotfiles.instructions", "dotfiles.full"]
    assert _select(adapter, "affected", ["svc/main.py"])["checks"] == ["dotfiles.full"]


@pytest.mark.parametrize("pattern, path, expected", [
    ("tests/**/*.py", "tests/a/b/c.py", True),
    ("tests/**/*.py", "tests/c.py", True),
    ("tests/*.py", "tests/a/b.py", False),
    ("tests/*.py", "tests/b.py", True),
    ("*.py", "a/b.py", False),
    ("**", "a/b/c", True),
    (".github/workflows/**", ".github/workflows/test.yml", True),
    (".github/workflows/**", ".github/workflows", True),
    (".github/continuous_validation.py", ".github/continuous_validation.py", True),
    ("docs/**/README.md", "docs/a/b/README.md", True),
])
def test_pattern_matching_follows_the_lifecycle_ci_mapping_rules(adapter, pattern, path, expected):
    assert adapter._matches(pattern, path) is expected


def test_ownership_table_change_requires_a_new_adapter_digest(adapter, monkeypatch, tmp_path):
    (tmp_path / "continuous_validation.py").write_text("# relocated adapter\n")
    table = tmp_path / "validation-ownership.json"
    table.write_bytes(SOURCE.with_name("validation-ownership.json").read_bytes() + b"\n")
    monkeypatch.setattr(adapter, "__file__", str(tmp_path / "continuous_validation.py"))
    with pytest.raises(ValueError, match="ownership_table_changed"):
        adapter._ownership()
    table.write_text(json.dumps({"schema_version": 1, "components": "none", "dependencies": [], "broad_check_ids": BROAD}))
    monkeypatch.setattr(adapter, "OWNERSHIP_DIGEST", hashlib.sha256(table.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="invalid_ownership_table"):
        adapter._ownership()


@pytest.mark.parametrize("trigger", ["affected", "edit", "checkpoint"])
def test_unknown_triggers_and_paths_are_rejected(adapter, trigger):
    with pytest.raises(ValueError):
        _select(adapter, "continuous", [])
    with pytest.raises(ValueError):
        _select(adapter, trigger, ["../escape.py"])
    with pytest.raises(ValueError):
        _select(adapter, trigger, ["a.py", "a.py"])


def test_execute_refuses_a_check_outside_the_derived_selection(adapter, snapshot, tmp_path, monkeypatch):
    root, base = snapshot
    monkeypatch.setattr(adapter.platform, "system", lambda: "Darwin")

    def execute(identity, trigger="affected"):
        return adapter.execute({"schema_version": 1, "snapshot": str(root), "base": base, "trigger": trigger,
                                "check": _check(adapter, identity), "log_path": str(tmp_path / "log"), "config": {}})

    refused = execute("dotfiles.instructions")
    assert (refused["status"], refused["diagnostic_codes"]) == ("unavailable", ["selection_mismatch"])
    # A mapped change selects its own check; execution then stops at the lane rule, not at selection.
    selected = execute("dotfiles.adapter")
    assert (selected["status"], selected["diagnostic_codes"]) == ("unavailable", ["native_lane_unavailable"])
    assert execute("dotfiles.instructions", "checkpoint")["diagnostic_codes"] == ["native_lane_unavailable"]


def test_unknown_adapter_configuration_is_rejected(adapter):
    with pytest.raises(ValueError):
        adapter.describe({"shell": "unexpected"})


def test_missing_dagger_pins_are_visible_instead_of_native_fallback(adapter, tmp_path):
    check = _check(adapter, "dotfiles.portable")
    result = adapter.execute({"schema_version": 1, "snapshot": str(tmp_path), "base": "a" * 40, "trigger": "checkpoint", "check": check, "log_path": str(tmp_path / "log"), "config": {}})
    assert result["status"] == "unavailable"
    assert result["diagnostic_codes"] == ["dagger_runtime_unconfigured"]


def test_unreachable_engine_result_is_returned_once_without_a_native_substitution(adapter, snapshot, monkeypatch):
    root, base = snapshot
    calls = []
    original = adapter.subprocess.run

    def run(argv, **options):
        if argv[0] != "/fixture/helper":
            return original(argv, **options)
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, json.dumps(
            adapter._result("dotfiles.portable", "unavailable", "dagger_engine_unavailable")), "")

    monkeypatch.setattr(adapter.subprocess, "run", run)
    monkeypatch.setattr(adapter, "_native", lambda *args: pytest.fail("native substitution"))
    # A synthetic unmapped change selects the Dagger check alongside the native ones.
    monkeypatch.setattr(adapter, "_snapshot", lambda request: root)
    monkeypatch.setattr(adapter, "_changed", lambda root, base: ["unowned.py"])
    result = adapter.execute({"schema_version": 1, "snapshot": str(root), "base": base, "trigger": "affected",
                              "check": _check(adapter, "dotfiles.portable", DAGGER), "config": DAGGER,
                              "log_path": str(root.parent / "portable.log")})
    assert (result["status"], result["diagnostic_codes"]) == ("unavailable", ["dagger_engine_unavailable"])
    assert len(calls) == 1 and calls[0][0] == "/fixture/helper"


def test_rejected_hardlinked_log_does_not_truncate_existing_data(adapter, tmp_path):
    root = tmp_path / "snapshot"
    root.mkdir()
    private = tmp_path / "logs"
    private.mkdir()
    original = private / "original"
    original.write_text("preserve existing private data")
    target = private / "check.log"
    target.hardlink_to(original)
    with pytest.raises(ValueError):
        adapter._run(["unused"], root, target, 1)
    assert original.read_text() == "preserve existing private data"


def test_native_output_is_drained_to_the_bounded_private_log(adapter, tmp_path, monkeypatch):
    root = tmp_path / "snapshot"
    root.mkdir()
    log = tmp_path / "result.log"
    monkeypatch.setattr(adapter, "LIMIT", 8)
    for count, result in [(8, (0, None)), (9, (None, "check_output_limit"))]:
        cmd = [sys.executable, "-IB", "-c", f"import os; os.write(2, b'x' * {count})"]
        assert adapter._run(cmd, root, log, 10) == result
        assert log.read_bytes() == b"x" * 8 and log.stat().st_mode & 0o777 == 0o600


def test_syntax_checks_concrete_python_and_leaves_templates_to_rendering_authority(adapter, tmp_path, monkeypatch):
    import subprocess

    (tmp_path / "concrete.py").write_text("def invalid(:\n")
    (tmp_path / "script.tmpl").write_text("#!/usr/bin/env python3\nvalue = {{ .configured_value }}\n")
    monkeypatch.setattr(adapter.subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, 0, b"concrete.py\0script.tmpl\0", b""))
    assert adapter._syntax(tmp_path) == ["concrete.py"]


def test_native_signal_preserves_crash_diagnostic_in_protocol_exit_range(adapter, tmp_path, monkeypatch):
    monkeypatch.setattr(adapter.platform, "system", lambda: "Linux")
    monkeypatch.setattr(adapter, "_snapshot", lambda request: tmp_path)
    monkeypatch.setattr(adapter, "_changed", lambda root, base: ["unowned.py"])
    monkeypatch.setattr(adapter.shutil, "which", lambda name: "/prepared/" + name)
    monkeypatch.setattr(adapter, "_run", lambda *args: (-9, None))
    check = _check(adapter, "dotfiles.instructions")
    result = adapter.execute({"schema_version": 1, "snapshot": str(tmp_path), "base": "a" * 40,
                              "trigger": "edit", "check": check, "log_path": str(tmp_path.parent / "log"), "config": {}})
    assert result["status"] == "unavailable"
    assert result["diagnostic_codes"] == ["native_process_crashed"]
    assert result["exit_code"] == 137


@pytest.fixture
def checkout(tmp_path, adapter, monkeypatch):
    """A plain clean checkout whose only change from its base is the owned adapter path."""
    root, base = _repository(tmp_path)
    monkeypatch.setattr(adapter, "ROOT", root)
    return root, base


def test_plan_reports_basis_and_commands_without_executing(adapter, checkout, monkeypatch, capsys):
    root, base = checkout
    original = adapter.subprocess.run

    def run(argv, *args, **options):
        assert argv[0] != "uv", argv
        return original(argv, *args, **options)

    monkeypatch.setattr(adapter.subprocess, "run", run)
    assert adapter.main(["plan", "--base", base, "--json"]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["schema_version"] == 1 and value["base"] == base
    assert value["head"] == _git(root, "rev-parse", "HEAD")
    assert value["selection"] == {"basis": "affected", "checks": ["dotfiles.adapter"], "complete": False}
    assert [item["id"] for item in value["checks"]] == ["dotfiles.adapter"]
    assert value["checks"][0]["argv"] == _check(adapter, "dotfiles.adapter")["configuration"]["argv"]
    assert adapter.main(["plan", "--base", base]) == 0
    text = capsys.readouterr().out
    assert "basis: affected" in text and "dotfiles.adapter" in text and "uv run" in text
    assert adapter.main(["plan", "--base", base, "--trigger", "checkpoint", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["selection"] == {"basis": "full", "checks": FULL, "complete": True}


def test_run_executes_linux_native_checks_and_writes_one_result(adapter, checkout, tmp_path, monkeypatch, capsys):
    root, base = checkout
    executed = []

    def native(check, root, log_path):
        executed.append(check["id"])
        return adapter._result(check["id"], "failed", "pytest_failed", exit_code=1)

    monkeypatch.setattr(adapter, "_native", native)
    output = tmp_path / "results" / "validation.json"
    assert adapter.main(["run", "--base", base, "--output", str(output)]) == 1
    summary = json.loads(capsys.readouterr().out)
    value = json.loads(output.read_text())
    assert value["schema_version"] == 1 and (value["base"], value["head"]) == (base, _git(root, "rev-parse", "HEAD"))
    assert value["selection"] == {"basis": "affected", "checks": ["dotfiles.adapter"], "complete": False}
    assert [item["check_id"] for item in value["executed"]] == executed == ["dotfiles.adapter"]
    assert value["executed"][0]["diagnostic_codes"] == ["pytest_failed"]
    assert value["not_executed"] == []
    assert output.stat().st_mode & 0o077 == 0
    assert (summary["output"], summary["executed"], summary["not_executed"]) == (str(output), ["dotfiles.adapter"], [])


def test_run_leaves_dagger_lane_and_deferred_checks_unexecuted(adapter, checkout, tmp_path, monkeypatch):
    root, base = checkout
    (root / "README").write_text("base\nunowned change\n")
    _git(root, "commit", "-q", "-am", "unowned change")
    executed = []
    monkeypatch.setattr(adapter, "_native", lambda check, *args: executed.append(check["id"]) or adapter._result(check["id"], "passed", exit_code=0))
    monkeypatch.setattr(adapter, "ALWAYS_BROAD", ("README",))
    output = tmp_path / "validation.json"
    assert adapter.main(["run", "--base", base, "--output", str(output), "--trigger", "edit"]) == 0
    value = json.loads(output.read_text())
    assert value["selection"]["basis"] == "broad"
    assert executed == ["dotfiles.syntax", "dotfiles.instructions", "dotfiles.adapter"]
    assert value["not_executed"] == [{"id": "dotfiles.full", "reason": "checkpoint_required"},
                                     {"id": "dotfiles.portable", "reason": "dagger_lane"}]


def test_unavailable_result_exits_two(adapter, checkout, tmp_path, monkeypatch):
    _, base = checkout
    monkeypatch.setattr(adapter, "_native", lambda check, *args: adapter._result(check["id"], "unavailable", "native_lane_unavailable"))
    output = tmp_path / "validation.json"
    assert adapter.main(["run", "--base", base, "--output", str(output)]) == 2
    assert json.loads(output.read_text())["executed"][0]["diagnostic_codes"] == ["native_lane_unavailable"]


@pytest.mark.parametrize("budget", ["0", "-1", "901", "1.5"])
def test_run_rejects_out_of_range_or_noninteger_budget(adapter, tmp_path, capsys, budget):
    output = tmp_path / "validation.json"
    assert adapter.main(["run", "--base", "HEAD", "--output", str(output), "--budget-seconds", budget]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "arguments_invalid"
    assert not output.exists()


@pytest.mark.parametrize("completed_status, exit_code", [("passed", 2), ("failed", 1)])
def test_budget_preserves_completed_results_and_deferral_reasons(adapter, checkout, tmp_path, monkeypatch,
                                                              completed_status, exit_code):
    _, base = checkout
    monkeypatch.setattr(adapter, "ALWAYS_BROAD", (ADAPTER_PATHS[0],))
    output = tmp_path / "validation.json"
    calls = []

    def native(check, root, log_path, deadline):
        calls.append(check["id"])
        if len(calls) == 1:
            return adapter._result(check["id"], completed_status)
        assert [item["check_id"] for item in json.loads(output.read_text())["executed"]] == ["dotfiles.syntax"]
        assert output.stat().st_mode & 0o777 == 0o600
        return None

    monkeypatch.setattr(adapter, "_budgeted_native", native)
    code, value, _ = adapter.run(base, output, "edit", budget_seconds=900)
    assert code == exit_code
    assert json.loads(output.read_text()) == value
    assert value["selection"] == adapter.plan(base, "edit")["selection"]
    assert calls == ["dotfiles.syntax", "dotfiles.instructions"]
    assert [item["check_id"] for item in value["executed"]] == ["dotfiles.syntax"]
    assert value["not_executed"] == [
        {"id": "dotfiles.instructions", "reason": "budget_exhausted"},
        {"id": "dotfiles.adapter", "reason": "budget_exhausted"},
        {"id": "dotfiles.full", "reason": "checkpoint_required"},
        {"id": "dotfiles.portable", "reason": "dagger_lane"},
    ]


@pytest.mark.skipif(sys.platform != "linux", reason="Linux native process-group regression")
def test_budget_terminates_the_inflight_check_and_its_descendant(adapter, checkout, tmp_path, monkeypatch, capsys):
    _, base = checkout
    output = tmp_path / "validation.json"
    pids = tmp_path / "pids"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for executable in ("uv", "python3.14"):
        (bin_dir / executable).symlink_to(sys.executable)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])
    monkeypatch.setattr(adapter, "ALWAYS_BROAD", (ADAPTER_PATHS[0],))
    script = (
        "import os, subprocess, sys, time; from pathlib import Path; "
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(10)']); "
        "Path(sys.argv[1]).write_text(f'{os.getpid()} {child.pid}'); time.sleep(10)"
    )
    monkeypatch.setattr(adapter, "INSTRUCTIONS", [sys.executable, "-c", script, str(pids)])
    assert adapter.main(["run", "--base", base, "--output", str(output), "--budget-seconds", "2"]) == 2
    assert json.loads(capsys.readouterr().out)["executed"] == ["dotfiles.syntax"]
    value = json.loads(output.read_text())
    assert [item["check_id"] for item in value["executed"]] == ["dotfiles.syntax"]
    assert value["not_executed"] == [
        *({"id": identity, "reason": "budget_exhausted"} for identity in BROAD[1:-1]),
        {"id": "dotfiles.portable", "reason": "dagger_lane"},
    ]

    def running(pid):
        try:
            # An orphan can briefly remain as a zombie until the host reaps it.
            return Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1][0] != "Z"
        except FileNotFoundError:
            return False

    group_pids = pids.read_text().split()
    assert len(group_pids) == 2
    until = time.monotonic() + 1
    while any(map(running, group_pids)) and time.monotonic() < until:
        time.sleep(0.01)
    assert not any(map(running, group_pids))


def test_plan_and_run_refuse_unsafe_checkouts_before_running_a_check(adapter, checkout, tmp_path, monkeypatch, capsys):
    root, base = checkout
    monkeypatch.setattr(adapter, "_native", lambda *args: pytest.fail("check executed"))
    foreign = _git(root, "commit-tree", _git(root, "rev-parse", "HEAD^{tree}"))
    output = tmp_path / "validation.json"
    cases = [
        (["plan", "--base", "f" * 40, "--json"], "base_unknown"),
        (["plan", "--base=--output=x", "--json"], "base_unknown"),
        (["plan", "--base", "--output=x", "--json"], "arguments_invalid"),
        (["plan", "--base", foreign, "--json"], "base_not_in_history"),
        (["plan", "--base", base, "--budget-seconds", "1"], "arguments_invalid"),
        (["run", "--base", base], "arguments_invalid"),
        (["run", "--base", base, "--output", str(root / "result.json")], "output_inside_checkout"),
        (["run", "--base", base, "--output", str(output), "--extra"], "arguments_invalid"),
    ]
    for argv, code in cases:
        assert adapter.main(argv) == 2, argv
        assert json.loads(capsys.readouterr().out) == {"schema_version": 1, "error": code}
    output.write_text("preserve existing result")
    assert adapter.main(["run", "--base", base, "--output", str(output)]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "output_exists"
    assert output.read_text() == "preserve existing result"
    (root / "README").write_text("dirty\n")
    for argv in (["plan", "--base", base, "--json"], ["run", "--base", base, "--output", str(tmp_path / "other.json")]):
        assert adapter.main(argv) == 2
        assert json.loads(capsys.readouterr().out)["error"] == "checkout_dirty"
    assert not (tmp_path / "other.json").exists()
