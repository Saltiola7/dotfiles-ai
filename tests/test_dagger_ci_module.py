"""The native Dagger checks stay pinned, argument-free and equal to the hosted workflow.

These tests need no engine: they verify the module's data, the workspace lock,
its check registration and its command lines against ``test.yml`` itself.
"""

import importlib.util
import inspect
import json
import re
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path
import types

import pytest


ROOT = Path(__file__).parents[1]
MODULE = ROOT / ".github/ci/dagger"
WORKFLOW = (ROOT / ".github/workflows/test.yml").read_text()
RUNTIME = ROOT / "private_dot_config/dotfiles-ai/continuous_validation/dagger_runtime"


@pytest.fixture(scope="module")
def toolchain():
    spec = importlib.util.spec_from_file_location("dagger_ci_toolchain", MODULE / "src/dotfiles_ci/toolchain.py")
    assert spec is not None and spec.loader is not None, "Toolchain data must load"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def object_type(monkeypatch):
    """Import the real module source with a recording stand-in for the Dagger SDK."""
    def function(func=None, *, name=None, **_):
        def decorate(target):
            target.__dagger_name__ = name or target.__name__
            return target
        return decorate if func is None else decorate(func)

    def check(target):
        target.__dagger_check__ = True
        return target

    sdk = types.SimpleNamespace(
        Container=object, Directory=object, dag=None,
        ReturnType=types.SimpleNamespace(ANY="ANY"),
        function=function, check=check, object_type=lambda cls: cls,
    )
    monkeypatch.setitem(sys.modules, "dagger", sdk)
    spec = importlib.util.spec_from_file_location(
        "dotfiles_ci", MODULE / "src/dotfiles_ci/__init__.py",
        submodule_search_locations=[str(MODULE / "src/dotfiles_ci")])
    assert spec is not None and spec.loader is not None, "Dagger module must load without an engine"
    package = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "dotfiles_ci", package)
    spec.loader.exec_module(package)
    return package.DotfilesCi


def step(name: str) -> str:
    """The folded command of one workflow step, with hosted variables left symbolic."""
    lines = WORKFLOW.splitlines()
    start = next(index for index, line in enumerate(lines) if line.strip() == f"- name: {name}")
    indent = len(lines[start]) - len(lines[start].lstrip())
    command, collecting = [], False
    for line in lines[start + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        if collecting:
            command.append(line.strip())
        elif line.strip().startswith("run:"):
            collecting = True
    return " ".join(command)


def test_workspace_lock_is_exactly_the_pinned_tags(toolchain):
    raw = (MODULE / ".dagger/lock").read_bytes()
    assert raw == toolchain.lock_lines().encode(), "The committed lock must be the module's data"
    # The update runbook is the canonical pin inventory; it carries the same two index digests.
    runbook = next(line for line in (ROOT / "docs/UPDATES.md").read_text().splitlines()
                   if line.startswith("| Dagger CI module toolchain |"))
    assert toolchain.UBI_INDEX_DIGEST in runbook and toolchain.UV_INDEX_DIGEST in runbook
    assert toolchain.UBI_IMAGE.rsplit(":", 1)[1] in runbook
    for pin in (toolchain.PYTHON, toolchain.NODE, toolchain.BUN, toolchain.CHEZMOI, toolchain.WORKTRUNK,
                toolchain.OPENCODE, toolchain.UV_IMAGE.rsplit(":", 1)[1]):
        assert pin in runbook, f"{pin} is missing from the pin inventory"
    rows = [json.loads(line) for line in raw.decode().splitlines()]
    assert rows[0] == ["version", "1"]
    assert [row[0] for row in rows[1:]] == ["", ""]
    assert {row[2][0] for row in rows[1:]} == {toolchain.UBI_IMAGE, toolchain.UV_IMAGE}
    assert {row[2][1] for row in rows[1:]} == {toolchain.QUALIFIED_PLATFORM}
    assert all(row[1] == "container.from" and row[4] == "pin" for row in rows[1:])
    digests = {row[2][0]: row[3] for row in rows[1:]}
    assert digests == {toolchain.UBI_IMAGE: toolchain.UBI_INDEX_DIGEST, toolchain.UV_IMAGE: toolchain.UV_INDEX_DIGEST}
    # A lock entry records the tag's index digest, never one platform's manifest.
    for digest in digests.values():
        assert re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
    assert not (MODULE / ".dagger/lock").read_bytes().endswith(b"\n"), "The CLI writes no trailing newline"


def test_module_manifest_pins_the_sdk_and_the_runtime_uv(toolchain):
    manifest = json.loads((MODULE / "dagger.json").read_text())
    assert manifest == {"name": "dotfiles-ci", "engineVersion": "v0.21.10", "sdk": {"source": "python"}}
    project = tomllib.loads((MODULE / "pyproject.toml").read_text())
    assert project["project"]["dependencies"] == ["dagger-io==0.21.10"]
    runtime = tomllib.loads((RUNTIME / "pyproject.toml").read_text())
    assert project["project"]["dependencies"] == runtime["project"]["dependencies"], "One SDK pin with the executor"
    assert project["tool"]["dagger"]["uv-version"] == toolchain.UV_IMAGE.rsplit(":", 1)[1]
    assert "uv_build==" in " ".join(project["tool"]["uv"]["build-constraint-dependencies"])
    lock = (MODULE / "uv.lock").read_text()
    assert lock.startswith("version = 1\nrevision = 5\nrequires-python = \">=3.14\"\n")
    assert '[manifest]\nbuild-constraints = [{ name = "uv-build", specifier = "==0.8.24" }]' in lock
    assert 'name = "dagger-io"\nversion = "0.21.10"' in lock
    assert 'name = "dotfiles-ci"\nversion = "0.1.0"\nsource = { editable = "." }' in lock
    assert (RUNTIME / "uv.lock").read_text().startswith("version = 1\nrevision = 5\n"), \
        "The module lock uses the lockfile revision the executor's uv already reads"


def test_every_check_is_registered_argument_free_and_documented(toolchain, object_type):
    methods = {name: member for name, member in inspect.getmembers(object_type, inspect.isfunction)
               if not name.startswith("_")}
    checks = {getattr(method, "__dagger_name__"): method for method in methods.values()
              if getattr(method, "__dagger_check__", False)}
    assert sorted(checks) == sorted(toolchain.check_names())
    for name, method in checks.items():
        assert list(inspect.signature(method).parameters) == ["self"], f"{name} must run without arguments"
        assert inspect.iscoroutinefunction(method) and method.__doc__, f"{name} needs a docstring for `dagger check -l`"
    assert not getattr(methods["partition"], "__dagger_check__", False), "Evidence export is not a check"
    assert list(inspect.signature(methods["partition"]).parameters) == ["self", "shard"]
    contract = (ROOT / "docs/specs/continuous_validation/features/dagger-ci-cutover.md").read_text()
    documented = set(re.findall(r"`([a-z0-9-]+)`", contract))
    assert set(checks) - documented <= {"shard-1", "shard-2"}, "The contract lists every check by name"
    assert {"shard-0", "shard-3"} <= documented, "The contract names the partition range"


def test_partition_is_unprivileged_until_the_census_says_otherwise(toolchain):
    assert toolchain.PRIVILEGED_PARTITIONS == frozenset()
    assert toolchain.QUALIFIED_PLATFORM == "linux/arm64"


def test_contract_command_equals_the_hosted_step(toolchain):
    hosted = step("Check publication and instruction contracts")
    hosted = hosted.replace("${{ matrix.python-version }}", toolchain.LANE_PYTHON)
    assert shlex.split(hosted) == toolchain.contract_command()
    env = toolchain.lane_environment("a" * 64)
    assert env["PYTEST_ADDOPTS"] == "" and env["PYTEST_PLUGINS"] == ""
    assert env["CI_SNAPSHOT_SHA256"] == "a" * 64
    assert "CI_SHARD" not in env and "DBSCTR_OPENCODE_NATIVE_TEST_EXECUTABLE" not in env


def test_partition_command_matches_the_hosted_step_and_adds_only_the_snapshot(toolchain):
    hosted = step("Check full-suite partition").replace("${{ matrix.python-version }}", toolchain.LANE_PYTHON)
    values = {"$CI_SHARD": "2", "$CI_PYTHON_VERSION": toolchain.LANE_PYTHON,
              "$CI_WORKTRUNK_VERSION": toolchain.WORKTRUNK, "$GITHUB_REPOSITORY": "example/project",
              "$GITHUB_SHA": "b" * 40, "$GITHUB_RUN_ID": "987654", "$GITHUB_RUN_ATTEMPT": "3"}
    for symbol, value in values.items():
        hosted = hosted.replace(symbol, value)
    hosted = shlex.split(hosted)
    assert hosted[0].startswith("DBSCTR_OPENCODE_NATIVE_TEST_EXECUTABLE="), "The hosted step opts into OpenCode"
    native = toolchain.partition_command("example/project", "b" * 40, "987654", "3", "c" * 64, 2)
    snapshot_only = {"--snapshot", "--snapshot-sha256", "--source"}
    kept, index = [], 0
    while index < len(native):
        if native[index] in snapshot_only:
            index += 2
            continue
        kept.append(native[index])
        index += 1
    output = kept.index("--output")
    kept[output + 1] = "ci-results"
    assert sorted(kept) == sorted(hosted[1:]), "Same program, lane and identity arguments as the hosted step"
    env = toolchain.lane_environment("c" * 64, 2)
    assert env["CI_SHARD"] == "2" and env["CI_PYTHON_VERSION"] == toolchain.LANE_PYTHON
    assert env["CI_WORKTRUNK_VERSION"] == toolchain.WORKTRUNK
    assert env["DBSCTR_OPENCODE_NATIVE_TEST_EXECUTABLE"].endswith("/opencode")
    assert toolchain.partition_command(*(values[key] for key in ("$GITHUB_REPOSITORY", "$GITHUB_SHA", "$GITHUB_RUN_ID")),
                                       "3", "c" * 64, 0)[-1] == f"/ci-results/{toolchain.artifact_name(0)}"
    aggregate = toolchain.aggregate_command("example/project", "b" * 40, "987654", "3", "c" * 64)
    assert aggregate[aggregate.index("verify") - 1] == "tests/ci_shard.py"
    assert aggregate[-4:] == ["--output", "/ci-results", "--workers-result", "success"]


def test_artifact_names_are_the_ones_the_verifier_requires(toolchain):
    spec = importlib.util.spec_from_file_location("ci_shard_for_names", ROOT / "tests/ci_shard.py")
    assert spec is not None and spec.loader is not None
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    source = inspect.getsource(core.verify)
    naming = "{expected['python_version']}-{expected['worktrunk_version']}"
    assert source.count(f'f"pytest-{naming}-') == 2, "The verifier derives and requires this exact name"
    assert [toolchain.artifact_name(shard) for shard in range(core.PARTITIONS)] == [
        f"pytest-{toolchain.LANE_PYTHON}-{toolchain.WORKTRUNK}-{shard}" for shard in range(4)]
    assert core.PARTITIONS == toolchain.PARTITIONS


def test_toolchain_versions_and_digests_match_the_hosted_workflow(toolchain):
    """test.yml is the external anchor for every version and for the digests it also pins."""
    assert toolchain.DOWNLOADS["chezmoi"]["sha256"]["amd64"] in WORKFLOW
    assert toolchain.DOWNLOADS["worktrunk"]["sha256"]["arm64"] in WORKFLOW
    assert toolchain.DOWNLOADS["worktrunk"]["sha256"]["amd64"] in WORKFLOW
    worktrunk = re.search(r'worktrunk-version: \["([0-9.]+)"\]', WORKFLOW)
    chezmoi = re.search(r"\n\s+version=([0-9.]+)\n\s+sha256=", WORKFLOW)
    assert worktrunk and chezmoi, "The hosted workflow pins Worktrunk and chezmoi by version"
    assert toolchain.WORKTRUNK == worktrunk[1]
    assert toolchain.CHEZMOI == chezmoi[1]
    for pin in (toolchain.NODE, toolchain.BUN, toolchain.OPENCODE, toolchain.LANE_PYTHON):
        assert pin in WORKFLOW, f"{pin} is not what the hosted workflow installs"
    assert toolchain.PYTHON.startswith(toolchain.LANE_PYTHON + ".")
    for spec in toolchain.DOWNLOADS.values():
        assert set(spec["sha256"]) == set(toolchain.ASSET_ARCH), "Every supported architecture has a digest"
        assert all(re.fullmatch(r"[0-9a-f]{64}", value) for value in spec["sha256"].values())


def test_toolchain_script_verifies_every_download_before_using_it(toolchain):
    script = toolchain.toolchain_script("arm64")
    assert script.startswith("set -euo pipefail\n")
    assert " ".join(toolchain.DNF_PACKAGES) in script
    for name, spec in toolchain.DOWNLOADS.items():
        url = spec["url"].format(version={"node": toolchain.NODE, "bun": toolchain.BUN,
                                          "chezmoi": toolchain.CHEZMOI, "worktrunk": toolchain.WORKTRUNK}[name],
                                 asset=toolchain.ASSET_ARCH["arm64"][name])
        archive = url.rsplit("/", 1)[1]
        fetch = script.index(url)
        check = script.index(f'"{spec["sha256"]["arm64"]}" "{archive}" | sha256sum --check --strict -')
        use = min(script.index(token, check) for token in (f'-xzf "{archive}"', f'-xJf "{archive}"', f'-q "{archive}"')
                  if token in script)
        assert fetch < check < use, f"{name} must be verified before extraction"
        assert spec["sha256"]["amd64"] not in script, "Another architecture's digest cannot be used here"
    for version, probe in ((toolchain.NODE, "node/bin/node --version"), (toolchain.BUN, "bun/bin/bun --version"),
                           (toolchain.CHEZMOI, "chezmoi/chezmoi --version"), (toolchain.WORKTRUNK, "worktrunk/wt --version"),
                           (toolchain.OPENCODE, "bin/opencode --version"), (toolchain.PYTHON, "uv python find")):
        assert probe in script and version in script
    assert "bubblewrap-unprivileged" in script, "The isolation probe is recorded for the census"
    # The container forbids downloads by default; only the explicit install may fetch the interpreter.
    assert script.index("UV_PYTHON_DOWNLOADS=manual UV_PYTHON_INSTALL_DIR=") < script.index("uv python find")
    assert script.count("UV_PYTHON_DOWNLOADS=manual") == 1 and "UV_PYTHON_DOWNLOADS=never" not in script
    assert "apparmor" not in script and "sleep" not in script
    syntax = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True, timeout=30)
    assert syntax.returncode == 0, syntax.stderr
    with pytest.raises(ValueError):
        toolchain.toolchain_script("riscv64")


def test_environment_keeps_generated_output_out_of_the_source(toolchain):
    environment = toolchain.base_environment()
    assert environment["UV_PROJECT_ENVIRONMENT"] == "/opt/venv"
    assert not environment["UV_PROJECT_ENVIRONMENT"].startswith(toolchain.SOURCE)
    assert environment["UV_PYTHON_DOWNLOADS"] == "never"
    assert environment["PATH"].startswith("/opt/tools/node/bin:/opt/tools/bun/bin")
    assert toolchain.dependency_command() == ["uv", "sync", "--frozen", "--group", "test", "--python", toolchain.PYTHON]
