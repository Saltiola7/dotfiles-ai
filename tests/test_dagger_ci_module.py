"""The native Dagger checks stay pinned, argument-free and equal to the hosted workflow.

These tests need no engine: they verify the module's data, the workspace lock,
its check registration and its command lines against ``test.yml`` itself.
"""

import asyncio
import hashlib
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
RUNTIME_PARENT = RUNTIME.parent


@pytest.fixture(scope="module")
def toolchain():
    spec = importlib.util.spec_from_file_location("dagger_ci_toolchain", MODULE / "src/dotfiles_ci/toolchain.py")
    assert spec is not None and spec.loader is not None, "Toolchain data must load"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_module(monkeypatch, dag):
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
        Container=object, Directory=object, dag=dag,
        ReturnType=types.SimpleNamespace(ANY="ANY"),
        function=function, check=check, object_type=lambda cls: cls,
    )
    monkeypatch.setitem(sys.modules, "dagger", sdk)
    # ``main`` binds ``dag`` when it is imported: a submodule left by an earlier test would keep
    # that test's stand-in, so every load imports it again under this one.
    monkeypatch.delitem(sys.modules, "dotfiles_ci.main", raising=False)
    spec = importlib.util.spec_from_file_location(
        "dotfiles_ci", MODULE / "src/dotfiles_ci/__init__.py",
        submodule_search_locations=[str(MODULE / "src/dotfiles_ci")])
    assert spec is not None and spec.loader is not None, "Dagger module must load without an engine"
    package = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "dotfiles_ci", package)
    spec.loader.exec_module(package)
    monkeypatch.setitem(sys.modules, "dotfiles_ci.main", sys.modules["dotfiles_ci.main"])
    return package


@pytest.fixture
def object_type(monkeypatch):
    return _load_module(monkeypatch, None).DotfilesCi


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
                toolchain.OPENCODE, toolchain.BUBBLEWRAP, toolchain.SOURCES["bubblewrap"]["sha256"],
                toolchain.UV_IMAGE.rsplit(":", 1)[1]):
        assert pin in runbook, f"{pin} is missing from the pin inventory"
    lines = raw.decode().splitlines()
    assert lines[0] == '[["version","1"]]', "The header is a one-element array holding the version pair"
    rows = [json.loads(line) for line in lines[1:]]
    assert [row[0] for row in rows] == ["", "", "", ""]
    assert {row[2][0] for row in rows} == {toolchain.UBI_IMAGE, toolchain.UV_IMAGE}
    assert {row[2][1] for row in rows} == set(toolchain.QUALIFIED_PLATFORMS)
    assert all(row[1] == "container.from" and row[4] == "pin" for row in rows)
    digests = {(row[2][0], row[2][1]): row[3] for row in rows}
    assert digests == {
        (toolchain.UBI_IMAGE, platform): toolchain.UBI_INDEX_DIGEST
        for platform in toolchain.QUALIFIED_PLATFORMS
    } | {
        (toolchain.UV_IMAGE, platform): toolchain.UV_INDEX_DIGEST
        for platform in toolchain.QUALIFIED_PLATFORMS
    }
    assert "linux/arm64" in runbook and "linux/amd64" in runbook
    # A lock entry records the tag's index digest, never one platform's manifest.
    for digest in digests.values():
        assert re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
    assert not raw.endswith(b"\n"), "The CLI writes no trailing newline"


def read_lock(data: bytes) -> dict:
    """A model of the pinned CLI's lockfile reader, written from its rules, not from our writer.

    Each non-empty line is decoded separately. The first must be an array with
    exactly one element, which itself decodes to the two strings "version" and
    "1". Every later line is a five-tuple: string namespace, string operation,
    list of inputs, a non-empty string value and a policy of "pin" or "float".
    A lookup is keyed by namespace, operation and the canonical JSON of inputs.
    """
    entries, header = {}, False
    for number, raw_line in enumerate(data.decode().split("\n"), 1):
        line = raw_line.strip()
        if not line:
            continue
        if not header:
            header_rows = json.loads(line)
            assert isinstance(header_rows, list) and len(header_rows) == 1, f"line {number}: missing version header"
            pair = header_rows[0]
            assert isinstance(pair, list) and len(pair) == 2 and pair[0] == "version", "missing version header"
            assert pair[1] == "1", f"unsupported lockfile version {pair[1]!r}"
            header = True
            continue
        row = json.loads(line)
        assert isinstance(row, list) and len(row) == 5, f"invalid tuple length {len(row)}: expected 5"
        namespace, operation, inputs, value, policy = row
        assert isinstance(namespace, str) and isinstance(operation, str) and isinstance(inputs, list)
        for item in inputs:
            assert not isinstance(item, dict), "unordered object/map/dict in lock inputs"
        assert isinstance(value, str) and value, "value is required"
        assert policy in {"pin", "float"}, f"invalid policy {policy!r}"
        entries[(namespace, operation, json.dumps(inputs, separators=(",", ":")))] = (value, policy)
    return entries


def lookup(entries: dict, image: str, platform: str):
    return entries.get(("", "container.from", json.dumps([image, platform], separators=(",", ":"))))


def test_workspace_lock_answers_the_lookups_the_runtime_makes(toolchain):
    """The two tag lookups a module load performs must resolve; nothing else may."""
    entries = read_lock((MODULE / ".dagger/lock").read_bytes())
    for platform in toolchain.QUALIFIED_PLATFORMS:
        assert lookup(entries, toolchain.UV_IMAGE, platform) == (toolchain.UV_INDEX_DIGEST, "pin")
        assert lookup(entries, toolchain.UBI_IMAGE, platform) == (toolchain.UBI_INDEX_DIGEST, "pin")
    assert lookup(entries, toolchain.UBI_IMAGE, "linux/riscv64") is None, "an unqualified platform has no entry"
    assert lookup(entries, toolchain.UV_IMAGE.rsplit(":", 1)[0], "linux/arm64") is None, "a tagless ref is a miss"
    assert len(entries) == 4


HEADER = '[["version","1"]]'
ENTRY = '["","container.from",["a:1","linux/arm64"],"sha256:x","pin"]'


@pytest.mark.parametrize("data, message", [
    ('["version","1"]\n', "missing version header"),  # the header the first real run rejected
    ("[]\n", "missing version header"),
    ('[["version","1"],["version","1"]]\n', "missing version header"),
    ('[["version","2"]]\n', "unsupported lockfile version"),
    ('[["pinned","1"]]\n', "missing version header"),
    (HEADER[:-1] + "," + ENTRY + "]\n", "missing version header"),  # an entry may not share the header line
    ("\n", None),  # nothing at all: no header, no entries, nothing to look up
    (HEADER + '\n["","container.from",["a:1","linux/arm64"],"sha256:x"]\n', "invalid tuple length"),
    (HEADER + '\n["","container.from",["a:1","linux/arm64"],"","pin"]\n', "value is required"),
    (HEADER + '\n["","container.from",["a:1","linux/arm64"],"sha256:x","sometimes"]\n', "invalid policy"),
    (HEADER + '\n["","container.from",[{"a": "b"},"linux/arm64"],"sha256:x","pin"]\n', "unordered object"),
])
def test_the_lock_reader_rejects_malformed_lines(toolchain, data, message):
    if message is None:
        assert read_lock(data.encode()) == {}, "an empty lock answers every lookup with a miss"
        return
    with pytest.raises(AssertionError, match=message):
        read_lock(data.encode())
    assert len(read_lock(toolchain.lock_lines().encode())) == 4, "the lock we ship is read without complaint"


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
    assert set(checks) <= documented, f"The contract must list every check by name: {sorted(set(checks) - documented)}"
    assert {"shard-0", "shard-7"} <= documented, "The contract names the partition range"


def test_only_the_recorded_checks_run_with_root_capabilities(toolchain):
    """Owner decisions of 2026-12-16 and 2026-12-24: partitions 0 to 7 and the contracts check,
    each on evidence that its tests need the evidence sandbox."""
    assert tuple(toolchain.QUALIFIED_PLATFORMS) == ("linux/arm64", "linux/amd64")
    assert toolchain.PARTITIONS == 8
    assert toolchain.PRIVILEGED_PARTITIONS == frozenset(range(8))
    assert toolchain.PRIVILEGED_CHECKS == frozenset({"contracts"})
    contract = (ROOT / "docs/specs/continuous_validation/features/dagger-ci-cutover.md").read_text()
    records = contract.split("#### Escalation records\n", 1)[1].split("\n#### ", 1)[0]
    for check in [*sorted(toolchain.PRIVILEGED_PARTITIONS), *sorted(toolchain.PRIVILEGED_CHECKS)]:
        assert f"| {check} |" in records, f"{check} has no escalation record"


def test_dagger_contract_command_keeps_the_hosted_early_selectors(toolchain):
    # GitHub executes these as one partition; Dagger still invokes them directly.
    source = (ROOT / "tests/ci_shard.py").read_text()
    early = source.split("EARLY_SELECTION = (\n", 1)[1].split("\n)", 1)[0]
    assert re.findall(r'"([^"]+)"', early) == toolchain.contract_command()[-6:-1]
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
    hosted.remove("--hosted")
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
        f"pytest-{toolchain.LANE_PYTHON}-{toolchain.WORKTRUNK}-{shard}" for shard in range(8)]
    assert core.PARTITIONS == toolchain.PARTITIONS == 8


def test_toolchain_versions_and_digests_match_the_hosted_workflow(toolchain):
    """test.yml is the external anchor for every version and for the digests it also pins."""
    assert toolchain.DOWNLOADS["chezmoi"]["sha256"]["amd64"] in WORKFLOW
    assert toolchain.DOWNLOADS["chezmoi"]["sha256"]["arm64"] in WORKFLOW
    assert toolchain.DOWNLOADS["worktrunk"]["sha256"]["arm64"] in WORKFLOW
    assert toolchain.DOWNLOADS["worktrunk"]["sha256"]["amd64"] in WORKFLOW
    worktrunk = re.search(r'worktrunk-version: \["([0-9.]+)"\]', WORKFLOW)
    chezmoi_step = WORKFLOW.split("      - name: Install pinned chezmoi\n", 1)[1].split("\n      - ", 1)[0]
    chezmoi = re.search(r"\n\s+version=([0-9.]+)\n", chezmoi_step)
    assert worktrunk and chezmoi, "The hosted workflow pins Worktrunk and chezmoi by version"
    assert toolchain.WORKTRUNK == worktrunk[1]
    assert toolchain.CHEZMOI == chezmoi[1]
    for pin in (toolchain.NODE, toolchain.BUN, toolchain.OPENCODE, toolchain.LANE_PYTHON):
        assert pin in WORKFLOW, f"{pin} is not what the hosted workflow installs"
    assert toolchain.PYTHON.startswith(toolchain.LANE_PYTHON + ".")
    for spec in toolchain.DOWNLOADS.values():
        assert set(spec["sha256"]) == set(toolchain.ASSET_ARCH), "Every supported architecture has a digest"
        assert all(re.fullmatch(r"[0-9a-f]{64}", value) for value in spec["sha256"].values())


# Verified on 2026-12-15 against the aarch64 metadata of the three repositories the
# pinned image enables. UBI publishes no bubblewrap and no python3.12 package; the
# image itself already carries python3.
UBI_10_AARCH64_PACKAGES = frozenset({
    "libseccomp", "ca-certificates", "git-core", "unzip", "diffutils", "findutils", "lsof", "xz",
    "util-linux", "procps-ng", "gcc", "make", "openssh-clients", "shadow-utils", "sudo", "hostname",
    "meson", "ninja-build", "libcap-devel",
    # Git's build dependencies, resolved by dnf inside the pinned image on 2026-12-16.
    "zlib-devel", "curl-devel", "openssl-devel", "expat-devel", "pcre2-devel",
    "catatonit", "perl", "patch", "jq", "podman", "python3-pyyaml",
})


def test_every_dnf_package_is_published_for_the_pinned_base(toolchain):
    assert set(toolchain.DNF_PACKAGES) <= UBI_10_AARCH64_PACKAGES
    assert len(set(toolchain.DNF_PACKAGES)) == len(toolchain.DNF_PACKAGES)
    assert not {"bubblewrap", "python3.12"} & set(toolchain.DNF_PACKAGES)


def test_bubblewrap_is_built_from_one_verified_release(toolchain):
    source = toolchain.SOURCES["bubblewrap"]
    assert toolchain.BUBBLEWRAP == "0.9.0" and "bubblewrap" in WORKFLOW
    assert re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
    assert source["sha256"] not in {spec["sha256"][arch] for spec in toolchain.DOWNLOADS.values()
                                    for arch in spec["sha256"]}
    script = toolchain.toolchain_script("arm64")
    archive = f"bubblewrap-{toolchain.BUBBLEWRAP}.tar.xz"
    order = [script.index(token) for token in (
        source["url"].format(version=toolchain.BUBBLEWRAP), source["sha256"], f'tar -xJf "{archive}"',
        "CFLAGS=-std=gnu17 meson setup", "ninja -C", "build\" install",
        f'" = "bubblewrap {toolchain.BUBBLEWRAP}"')]
    assert toolchain.SANDBOX_PROBE.startswith("bwrap --unshare-user --disable-userns"), (
        "the installed binary is the one the lane's gate opens: the build's own probe is gone, it "
        "measured root in a filtered exec and was refused on the executor")
    assert order == sorted(order), "verify, then unpack, then build, then install, then probe"
    assert "-perm -4000" in script, "bwrap must stay non-setuid for the evidence sandbox"
    assert "CFLAGS=-std=gnu17 meson setup" in script, "the 0.9.0 sources are C17: typedef int bool"
    # The script runs from /tmp, where meson would read one positional path as the source directory.
    tree = f"bubblewrap-{toolchain.BUBBLEWRAP}"
    assert f'CFLAGS=-std=gnu17 meson setup "{tree}/build" "{tree}" --prefix=/usr' in script, (
        "name the build directory and the source directory explicitly")
    assert "cd /tmp\n" in script, "the build runs outside the source tree"


def test_git_is_built_from_the_release_the_hosted_image_carries(toolchain):
    """The Forgejo transport requires Git 2.56.0 or newer with `git credential capability`.
    UBI 10 ships 2.52.1 and the hosted image carries 2.56.1; the first executor run that
    reached such a test stopped there."""
    assert toolchain.GIT == "2.56.1"
    source = toolchain.SOURCES["git"]
    assert re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
    assert source["sha256"] != toolchain.SOURCES["bubblewrap"]["sha256"]
    script = toolchain.toolchain_script("arm64")
    tree = f"git-{toolchain.GIT}"
    order = [script.index(token) for token in (
        source["url"].format(version=toolchain.GIT), source["sha256"], f'tar -xzf "{tree}.tar.gz"',
        f'make -C "{tree}" -j', "NO_INSTALL_HARDLINKS=1 install",
        f'" = "git version {toolchain.GIT}"', "/usr/local/bin/git credential capability",
        "/usr/local/bin/git -perm -022")]
    assert order == sorted(order), "verify, then unpack, then build, then install, then prove"
    # The transport reads /usr/local/bin/git before the distribution's /usr/bin/git.
    assert "prefix=/usr/local " in script and "/usr/bin/git" not in script
    assert "NO_RUST=YesPlease" in script and "NO_PERL" not in script, (
        "the image carries no Cargo and Git makes Rust optional until 3.0; perl is installed")
    assert "/usr/local/etc/gitconfig" in script, "`git config --system` needs a present system file"


def test_the_lane_runs_its_tests_as_an_ordinary_user(staged, toolchain):
    """The hosted runner runs its tests as an ordinary user. As root, two tests of partition 3
    never see the refusal they expect. Root stays for the toolchain and the sweeps. The exec
    carries the capability only because its mode lifts the engine's syscall filter, under which
    no id can create a user namespace; the same mode grants the whole capability set to
    whichever id the engine starts, so the lane exec starts as root and becomes the user
    itself (executor run 6, 2026-12-16: started through with_user, the user reached the
    evidence sandbox with every capability and bwrap refused it)."""
    main, container, _, _ = staged
    stage = asyncio.run(main._stage())
    asyncio.run(main._partition(0, stage))
    calls = container.calls
    lane_at = next(i for i, (method, args, _) in enumerate(calls)
                   if method == "with_exec" and "ci_shard.py" in " ".join(args[0]))
    identity = [stage["identity"][key] for key in (
        "repository", "commit", "run_id", "attempt", "snapshot_sha256")]
    assert [args[0] for method, args, _ in calls if method == "with_user"] == [], (
        "the engine never switches the user: with the capability on the exec it hands the whole set to the id it starts")
    assert calls[lane_at][0] == "with_exec" and list(calls[lane_at][1][0]) == [
        *toolchain.INIT_ARGS, *toolchain.as_lane_user(toolchain.partition_command(*identity, 0), sandbox=True)]
    assert ("with_env_variable", (toolchain.LANE_HOME_ENV, toolchain.LANE_HOME), {}) in calls[:lane_at], (
        "the user needs its own home: the entry changes the uid and its capabilities, nothing else")
    # The lifecycle helper refuses an adapter or a runtime file owned by another user, so the
    # lane user owns a copy of the verified tree, as the hosted runner owns its checkout. The
    # committed tree itself stays a read-only mount owned by root.
    assert toolchain.SOURCE.startswith(toolchain.SCRATCH + "/") and toolchain.STAGED == "/src"
    assert [args[0] for method, args, _ in calls if method == "with_mounted_directory" and args[0] == toolchain.STAGED] == [
        toolchain.STAGED], "the tree is mounted once, read-only"
    prepare_at = next(i for i, (method, args, _) in enumerate(calls)
                      if method == "with_exec" and toolchain.PREPARE[2] in args[0])
    assert ("with_workdir", (toolchain.SOURCE,), {}) in calls[prepare_at + 1:lane_at], "the lane runs in the copy"
    prep_cmd = toolchain.PREPARE[2]
    assert prep_cmd.startswith("set -e;"), "a failed preparation must fail the lane"
    compile_targets = (
        f"{toolchain.PROJECT_ENVIRONMENT}/bin/python -m compileall -q"
        f" {toolchain.SOURCE}/dot_local/share/dotfiles-ai/dbsctrctl_core.py"
        f" {toolchain.SOURCE}/tests {toolchain.SOURCE}/.github"
    )
    prep_order = [prep_cmd.index(token) for token in (
        f"cp -a {toolchain.STAGED} {toolchain.SOURCE}",
        compile_targets,
        f"chown -R {toolchain.LANE_USER}:{toolchain.LANE_USER} {toolchain.SOURCE}",
    )]
    assert prep_order == sorted(prep_order), "copy staged tree, precompile targeted bytecode, then chown to runner"
    assert f"compileall -q {toolchain.SOURCE} " not in prep_cmd and not prep_cmd.endswith(f"compileall -q {toolchain.SOURCE}")
    assert "private_dot_config" not in prep_cmd and "dot_agents" not in prep_cmd, (
        "never precompile chezmoi-managed private_dot_config or dot_agents trees")
    script = toolchain.toolchain_script("arm64")
    order = [script.index(token) for token in (
        "systemd-machine-id-setup", "useradd --create-home --uid 1001 --user-group --shell /bin/bash runner",
        "runner ALL=(ALL) NOPASSWD:ALL", f"chown {toolchain.LANE_USER}:{toolchain.LANE_USER} {toolchain.RESULTS}")]
    assert order == sorted(order), "the machine ID, the user, its sudo rule, then a results directory it owns"
    assert "grep -Eq '^[0-9a-f]{32}$' /etc/machine-id" in script, "nine tests of partition 1 read the machine ID"
    assert "systemd --user" not in script, "no user manager: it never delivered credentials (named gap)"
    assert "podman" in " ".join(toolchain.DNF_PACKAGES) and "jq" in toolchain.DNF_PACKAGES
    assert "test -x /usr/lib/podman/quadlet" in script, "one test of partition 1 dry-runs the Quadlet generator"


@pytest.mark.parametrize("arch", ["arm64", "amd64"])
def test_toolchain_script_verifies_every_download_before_using_it(toolchain, arch):
    script = toolchain.toolchain_script(arch)
    other = "amd64" if arch == "arm64" else "arm64"
    assert script.startswith("set -euo pipefail\n")
    assert " ".join(toolchain.DNF_PACKAGES) in script
    for name, spec in toolchain.DOWNLOADS.items():
        url = spec["url"].format(version={"node": toolchain.NODE, "bun": toolchain.BUN,
                                          "chezmoi": toolchain.CHEZMOI, "worktrunk": toolchain.WORKTRUNK}[name],
                                 asset=toolchain.ASSET_ARCH[arch][name])
        archive = url.rsplit("/", 1)[1]
        fetch = script.index(url)
        check = script.index(f'"{spec["sha256"][arch]}" "{archive}" | sha256sum --check --strict -')
        use = min(script.index(token, check) for token in (f'-xzf "{archive}"', f'-xJf "{archive}"', f'-q "{archive}"')
                  if token in script)
        assert fetch < check < use, f"{name} must be verified before extraction"
        assert spec["sha256"][other] not in script, "Another architecture's digest cannot be used here"
    for version, probe in ((toolchain.NODE, "node/bin/node --version"), (toolchain.BUN, "bun/bin/bun --version"),
                           (toolchain.CHEZMOI, 'chezmoi/chezmoi" --version'), (toolchain.WORKTRUNK, "worktrunk/wt --version"),
                           (toolchain.OPENCODE, "bin/opencode --version"), (toolchain.PYTHON, "uv python find")):
        assert probe in script and version in script
    # chezmoi prints its commit and build time after the version; test.yml matches with grep too.
    assert f'--version | grep -q "chezmoi version v{toolchain.CHEZMOI}"' in script
    assert f'= "chezmoi version v{toolchain.CHEZMOI}"' not in script
    for exact in (f'= "v{toolchain.NODE}"', f'= "{toolchain.BUN}"', f'= "wt v{toolchain.WORKTRUNK}"',
                  f'= "{toolchain.OPENCODE}"', f'= "bubblewrap {toolchain.BUBBLEWRAP}"'):
        assert exact in script, exact
    assert "bubblewrap-unprivileged" not in script and "/opt/census" not in script, (
        "the build's own probe measured root in a filtered exec: refused on the executor, it said nothing "
        "about the lane. The lane's gate measures the lane user in the lane's own exec")
    # The container forbids downloads by default; only the explicit install may fetch the interpreter.
    assert script.index("UV_PYTHON_DOWNLOADS=manual UV_PYTHON_INSTALL_DIR=") < script.index("uv python find")
    assert script.count("UV_PYTHON_DOWNLOADS=manual") == 1 and "UV_PYTHON_DOWNLOADS=never" not in script
    # The repository's own test states what the pinned OpenCode prints; the build asserts the same text.
    consumer = (ROOT / "tests/test_dbsctr_rnd.py").read_text()
    assert 'found == "1.19.4"' in consumer, "the native OpenCode consumer moved or changed version"
    assert f'"$({toolchain.OPENCODE_EXECUTABLE} --version)" = "{toolchain.OPENCODE}"' in script
    assert f"opencode v{toolchain.OPENCODE}" not in script, "that prefix is the 2.x line, not the pinned binary"
    # The build never sleeps and never touches AppArmor.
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


@pytest.fixture
def staged(monkeypatch):
    """The real module over a recording stand-in: (main, container, files read, cache volumes)."""
    manifest = '{"commit": "c0ffee", "repository": "Saltiola7/dotfiles-ai"}'
    run_record = json.dumps({"run_id": "7", "attempt": "1",
                             "snapshot_sha256": hashlib.sha256(manifest.encode()).hexdigest()})
    contents = {"snapshot/snapshot.json": manifest, "snapshot/run.json": run_record}
    read = []

    class File:
        def __init__(self, path):
            self.path = path

        async def contents(self):
            return contents[self.path]

    class Tree:
        def __init__(self, path=""):
            self.path = path

        def file(self, name):
            path = f"{self.path}/{name}".lstrip("/")
            read.append(path)
            return File(path)

        def directory(self, name):
            return Tree(f"{self.path}/{name}".lstrip("/"))

    class Flow:
        """A Container: every chained call is recorded once, in one shared log, and returns a new
        stand-in that remembers the call that made it, so a test can follow one chain. A flat log
        shows that a call happened, never what it was chained on."""

        def __init__(self, calls, made_by=None, parent=None):
            self.calls, self.made_by, self.parent = calls, made_by, parent

        def __getattr__(self, method):
            def call(*args, **kwargs):
                self.calls.append((method, args, kwargs))
                return Flow(self.calls, (method, args, kwargs), self)
            return call

        def chain(self):
            """The calls that led here, from the root."""
            calls, node = [], self
            while node is not None and node.made_by is not None:
                calls.append(node.made_by)
                assert node.parent is not None, "a chained call must retain the container it received"
                node = node.parent
            return calls[::-1]

        @staticmethod
        async def exit_code():
            return 0

        async def stdout(self):
            return " ".join(self.calls[-1][1][0])

        stderr = stdout

    container = Flow([])
    volumes = []

    async def default_platform():
        return "linux/arm64"

    dag = types.SimpleNamespace(
        default_platform=default_platform, container=lambda: container,
        cache_volume=lambda key: volumes.append(key) or key,
        current_module=lambda: types.SimpleNamespace(source=lambda: Tree()))
    _load_module(monkeypatch, dag)
    return importlib.import_module("dotfiles_ci.main"), container, read, volumes


def test_dependencies_come_from_the_committed_tree_not_the_module(staged):
    """The first executor run of a partition installed the module's own manifest and exited 2:
    the module defines no test group; the committed tree does."""
    main, container, read, _ = staged
    asyncio.run(main._stage())
    assert read == ["snapshot/snapshot.json", "snapshot/run.json", "source/pyproject.toml", "source/uv.lock"]
    installed = {args[0]: args[1].path for method, args, _ in container.calls
                 if method == "with_file" and args[0].startswith("/deps/")}
    assert installed == {"/deps/pyproject.toml": "source/pyproject.toml", "/deps/uv.lock": "source/uv.lock"}


def test_qualified_platforms_include_amd64_and_refuse_others(staged, monkeypatch, toolchain):
    main, container, _, _ = staged

    async def amd64():
        return "linux/amd64"

    monkeypatch.setattr(main.dag, "default_platform", amd64)
    stage = asyncio.run(main._stage())
    assert stage["platform"] == "linux/amd64"
    execs = [args[0] for method, args, _ in container.calls if method == "with_exec"]
    assert ["bash", "-c", toolchain.toolchain_script("amd64")] in execs

    async def riscv64():
        return "linux/riscv64"

    monkeypatch.setattr(main.dag, "default_platform", riscv64)
    with pytest.raises(ValueError):
        asyncio.run(main._stage())


def test_root_capabilities_are_requested_for_exactly_the_recorded_partitions(staged, toolchain):
    """The capability flag reaches the SDK for the approved partitions only."""
    main, container, _, _ = staged
    stage = asyncio.run(main._stage())
    for shard in range(toolchain.PARTITIONS):
        asyncio.run(main._partition(shard, stage))
    lanes = [kwargs["insecure_root_capabilities"] for method, args, kwargs in container.calls
             if method == "with_exec" and "ci_shard.py" in " ".join(args[0])]
    assert lanes == [shard in toolchain.PRIVILEGED_PARTITIONS for shard in range(toolchain.PARTITIONS)]
    asyncio.run(main._contracts(stage))
    contracts = [kwargs["insecure_root_capabilities"] for method, args, kwargs in container.calls
                 if method == "with_exec" and toolchain.CONTRACT_TESTS[0] in " ".join(args[0])]
    assert contracts == ["contracts" in toolchain.PRIVILEGED_CHECKS]
    # A lane promises an evidence sandbox exactly when it runs with the capability.
    promises = ["/usr/bin/bwrap --unshare-user" in " ".join(args[0])
                for method, args, kwargs in container.calls
                if method == "with_exec" and ("ci_shard.py" in " ".join(args[0]) or toolchain.CONTRACT_TESTS[0] in " ".join(args[0]))]
    assert promises == [shard in toolchain.PRIVILEGED_PARTITIONS for shard in range(toolchain.PARTITIONS)] + [
        "contracts" in toolchain.PRIVILEGED_CHECKS]


def test_the_lane_runs_under_an_init_and_keeps_its_scratch_off_the_layer(staged, toolchain):
    """As PID 1 a plain command never reaps exited children: a partition filled its process
    slots with zombies. With scratch on the layer, the engine keeps every test's temporary files."""
    main, container, _, volumes = staged
    stage = asyncio.run(main._stage())
    asyncio.run(main._partition(2, stage))
    execs = [args[0] for method, args, _ in container.calls if method == "with_exec"]
    lane = [command for command in execs if "ci_shard.py" in " ".join(command)]
    init = list(toolchain.INIT_ARGS)
    assert lane == [[*init, *toolchain.as_lane_user(toolchain.partition_command(*[stage["identity"][key] for key in (
        "repository", "commit", "run_id", "attempt", "snapshot_sha256")], 2), sandbox=True)]], (
        "the lane command itself is unchanged, behind the entry that becomes the user")
    # The sweep before the lane carries the run's identity (run 7, attempt 1 in the stand-in):
    # with the same command in every run the engine would serve it from cache, and the scratch
    # of a run that was stopped would survive into the next one.
    # Root prepares an empty, world-writable scratch and a results directory; the lane runs as
    # the ordinary user; root sweeps after it, because sandboxes leave files owned by other ids.
    assert execs[-3:] == [[*init, *toolchain.PREPARE, "sweep", "7-1"], lane[0], [*init, *toolchain.SWEEP]], (
        "the lane's three execs, prepare, lane and sweep, each under the init")
    assert [args[0] for method, args, _ in container.calls if method == "with_user"] == []
    scratch = [args for method, args, _ in container.calls if method == "with_mounted_cache" and args[0] == toolchain.SCRATCH]
    assert len(scratch) == 1 and scratch[0][1] in volumes and "shard-2" in scratch[0][1]
    # The failure report keeps the lane's own output, not the sweep's.
    _, _, stdout, _ = asyncio.run(main._lane(stage["container"], ["bash", "-c", "echo lane-marker; exit 3"], {},
                                             scratch="scratch-key", sweep_key="7-1"))
    assert "lane-marker" in stdout


def test_the_lane_gate_refuses_a_user_that_holds_a_capability(toolchain, tmp_path):
    """Executor run 6 (2026-12-16): the user reached the evidence sandbox with every capability
    and bwrap refused it at the test that first opened it. The gate names the reason first.
    A developer machine may carry an inheritable capability of its own, so the gate reads a
    status file written here."""
    status = tmp_path / "status"
    gate = toolchain.LANE_GATE.replace("/proc/self/status", str(status))
    bash = ["bash", "-ec", gate + '\nexec "$@"', "lane", "sh", "-c", "echo ran"]
    ordinary = {"CapInh": "0" * 16, "CapPrm": "0" * 16, "CapEff": "0" * 16, "CapAmb": "0" * 16}
    for held in (None, *ordinary):
        values = dict(ordinary)
        if held:
            values[held] = "%016x" % (1 << 31)
        status.write_text("Uid:\t1001\t1001\t1001\t1001\n" + "".join(f"{name}:\t{value}\n" for name, value in values.items()))
        done = subprocess.run(bash, text=True, capture_output=True)
        if held:
            assert (done.returncode, done.stdout) == (3, ""), "a refused lane runs nothing"
            assert done.stderr.strip() == (
                f"lane refused: the lane user holds {held}={values[held]}; the tests run as an ordinary user")
        else:
            assert (done.returncode, done.stderr) == (0, ""), done.stderr
            assert done.stdout.splitlines() == ["lane gate: the lane user holds no capability", "ran"], done.stdout
    # An ordinary user is proven, never assumed: a status without the answer refuses too.
    status.write_text("Uid:\t1001\t1001\t1001\t1001\n")
    done = subprocess.run(bash, text=True, capture_output=True)
    assert done.returncode == 3 and "lane refused: the lane user holds CapInh=" in done.stderr, done.stderr


def test_the_entry_drops_every_capability_and_leaves_the_users_sudo_alone(toolchain):
    """The entry clears the inheritable set as well, and leaves the bounding set alone: the lane
    user's passwordless sudo raises what it needs from that set, as on the hosted runner."""
    assert toolchain.LANE_ENTRY == ["setpriv", f"--reuid={toolchain.LANE_USER}", f"--regid={toolchain.LANE_USER}",
                                    "--init-groups", "--inh-caps=-all"]
    assert "--bounding-set" not in toolchain.LANE_ENTRY and "--no-new-privs" not in toolchain.LANE_ENTRY
    plain, sandbox = (toolchain.as_lane_user(["uv", "run", "x"], sandbox=promised) for promised in (False, True))
    assert plain == [*toolchain.LANE_ENTRY, "bash", "-ec", toolchain.LANE_GATE + '\nexec "$@"', "lane", "uv", "run", "x"]
    assert sandbox == [*toolchain.LANE_ENTRY, "bash", "-ec",
                       toolchain.LANE_GATE + "\n" + toolchain.SANDBOX_GATE + '\nexec "$@"', "lane", "uv", "run", "x"]
    assert subprocess.run(["bash", "-n"], input=sandbox[len(toolchain.LANE_ENTRY) + 2], text=True).returncode == 0
    script = sandbox[len(toolchain.LANE_ENTRY) + 2]
    assert script.index("done\n") < script.index(toolchain.SANDBOX_PROBE), "the user is proven ordinary first"


@pytest.mark.skipif(not Path("/usr/bin/bwrap").is_file(), reason="the evidence sandbox's backend is not installed here")
def test_the_evidence_sandbox_opens_for_an_ordinary_user_here(toolchain):
    """What a lane with the capability promises, run here, where this process is ordinary."""
    done = subprocess.run(["bash", "-ec", toolchain.SANDBOX_GATE], text=True, capture_output=True)
    assert (done.returncode, done.stderr) == (0, ""), done.stderr
    assert done.stdout.splitlines() == ["lane gate: the evidence sandbox opens for the lane user"], done.stdout


def test_the_dependency_cache_is_mounted_where_the_lane_user_can_stat_it(staged, toolchain):
    """Executor census, 2026-12-16: lsof warns about a mounted file system it cannot stat, and the
    workspace removal checker then refuses to trust its inventory inside a container. The cache sat
    under /root, which the lane user cannot search, and one test of partition 2 skipped."""
    main, container, _, _ = staged
    asyncio.run(main._stage())
    calls = container.calls
    mounts = [args[0] for method, args, _ in calls if method == "with_mounted_cache"]
    assert toolchain.UV_CACHE in mounts and not any(path.startswith("/root") for path in mounts), (
        "a mount under /root is invisible to the lane user")
    sync = next(i for i, (method, args, _) in enumerate(calls)
                if method == "with_exec" and list(args[0]) == toolchain.dependency_command())
    named = [i for i, (method, args, _) in enumerate(calls)
             if method == "with_env_variable" and tuple(args) == (toolchain.UV_CACHE_ENV, toolchain.UV_CACHE)]
    assert len(named) == 1 and named[0] < sync, "uv uses the cache for the dependency step"
    after = calls[sync + 1]
    assert after[0] == "without_env_variable" and tuple(after[1]) == (toolchain.UV_CACHE_ENV,), (
        "and is unnamed right after it: the lane's own uv keeps its default cache")
    environments = [*toolchain.base_environment().values(), *toolchain.base_environment(),
                    *toolchain.lane_environment("a" * 64, 0)]
    assert toolchain.UV_CACHE_ENV not in environments and toolchain.UV_CACHE not in environments


def test_the_results_of_a_lane_are_in_the_container_it_hands_back(staged, toolchain):
    """Executor run 7 (2026-12-17): the check passed and the evidence export found no results. The
    sweep after the lane had been chained on the container from before the lane, and that earlier
    container was what the lane returned. The results a lane writes must be in the container the
    lane hands back, and the export must read from that chain."""
    main, container, _, _ = staged
    stage = asyncio.run(main._stage())
    lane_command = toolchain.as_lane_user(toolchain.partition_command(*[stage["identity"][key] for key in (
        "repository", "commit", "run_id", "attempt", "snapshot_sha256")], 0), sandbox=True)
    returned = asyncio.run(main._partition(0, stage))
    execs = [list(args[0]) for method, args, _ in returned.chain() if method == "with_exec"]
    assert execs[-3:] == [[*toolchain.INIT_ARGS, *toolchain.PREPARE, "sweep", "7-1"],
                          [*toolchain.INIT_ARGS, *lane_command], [*toolchain.INIT_ARGS, *toolchain.SWEEP]], (
        "on the chain the lane returns: the preparation, the lane, then the sweep")
    exported = asyncio.run(main.DotfilesCi().partition(0))
    tail = [(method, args) for method, args, _ in exported.chain()][-2:]
    assert tail == [("with_exec", ([*toolchain.INIT_ARGS, *toolchain.SWEEP],)),
                    ("directory", (f"{toolchain.RESULTS}/{toolchain.artifact_name(0)}",))], (
        "the export reads the results from the chain that ends with the lane and its sweep")


def test_the_executor_names_the_artifact_directory_of_each_partition(toolchain):
    """The pinned CLI writes a directory's contents into --output and adds no directory of its
    own (engine census, 2026-12-17), so the executor names it: the hosted workflow's artifact and
    the shard verifier's receipt search both read pytest-<python>-<worktrunk>-<shard>."""
    spec = importlib.util.spec_from_file_location("ci_executor_for_artifacts", ROOT / RUNTIME_PARENT / "ci_executor_run.py")
    assert spec is not None and spec.loader is not None, "The executor command must load"
    executor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(executor)
    for shard in range(toolchain.PARTITIONS):
        assert executor.evidence_directory(Path("/run/export"), f"shard-{shard}") == (
            Path("/run/export/ci-results") / toolchain.artifact_name(shard)), "one pin, one name, both sides"
    with pytest.raises(executor.Refused):
        executor.evidence_directory(Path("/run/export"), "contracts")


def test_dependency_audit_rhel_smoke_and_x86_nightly_mirror_hosted_ci(staged, monkeypatch, toolchain):
    main, container, _, _ = staged
    spec = importlib.util.spec_from_file_location("ci_executor_for_checks", ROOT / RUNTIME_PARENT / "ci_executor_run.py")
    assert spec is not None and spec.loader is not None
    executor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(executor)
    assert set(toolchain.check_names()) == set(executor.CHECKS)
    assert {"dependency-audit", "rhel-smoke"} <= set(toolchain.check_names())

    env = toolchain.lane_environment("a" * 64)
    assert env["TMPDIR"] == toolchain.SCRATCH
    assert "PYTHONPYCACHEPREFIX" not in env
    assert "python3-pyyaml" in toolchain.DNF_PACKAGES

    asyncio.run(main.DotfilesCi().dependency_audit())
    with pytest.raises(ValueError, match="linux/amd64"):
        asyncio.run(main.DotfilesCi().rhel_smoke())

    async def amd64():
        return "linux/amd64"

    monkeypatch.setattr(main.dag, "default_platform", amd64)
    asyncio.run(main.DotfilesCi().rhel_smoke())
    rhel_workflow = (ROOT / ".github/workflows/rhel-remote-user.yml").read_text()
    rhel_cmd = " ".join(toolchain.rhel_smoke_command())
    for module_name in (
        "tests/test_codex_runtime_state.py",
        "tests/rhel_target_smoke.sh",
        "tests/test_rhel_target.py",
        "tests/test_remote_user_environment.py",
        "tests/test_remote_agent_hold.py",
        "tests/test_remote_agent_watchdog.py",
    ):
        assert module_name in rhel_workflow and module_name in rhel_cmd

    nightly = (ROOT / ".github/workflows/dagger-x86-nightly.yml").read_text()
    assert "cancel-in-progress: false" in nightly
    assert "contents: read" in nightly and "secrets." not in nightly
    assert not re.search(r"\bwrite\b\s*(?:#.*)?$", nightly, re.MULTILINE)
    assert 'cron: "23 4 * * *"' in nightly
    assert "f9ee083767dd12cdac583f9db3fedbebbbb3064f69152998be1f121d1a6cc103" in nightly
    assert "registry.dagger.io/engine@sha256:2a7c054e0864e297671c24a0726ebf1c9747d70291b8843b1726daaff200a334" in nightly
    assert "--lock=frozen" in nightly
    actions = re.findall(r"^\s*(?:-\s+)?uses:\s+(\S+)", nightly, re.MULTILINE)
    assert actions and all(re.fullmatch(r"[\w-]+/[\w-]+@[0-9a-f]{40}", action) for action in actions)


def test_full_and_aggregate_run_lanes_concurrently_on_disjoint_scratches_and_cancel_on_failure(
        staged, monkeypatch, toolchain):
    main, container, _, volumes = staged
    in_flight = 0
    peak_shards = 0
    all_started = asyncio.Event()
    real_partition = main._partition

    async def tracked_partition(shard, stage):
        nonlocal in_flight, peak_shards
        in_flight += 1
        peak_shards = max(peak_shards, in_flight)
        if in_flight == toolchain.PARTITIONS:
            all_started.set()
        await asyncio.wait_for(all_started.wait(), timeout=2.0)
        try:
            return await real_partition(shard, stage)
        finally:
            in_flight -= 1

    monkeypatch.setattr(main, "_partition", tracked_partition)
    asyncio.run(main.DotfilesCi().full())
    assert peak_shards == toolchain.PARTITIONS == 8, "all eight partitions must run concurrently"
    scratch_keys = [key for key in volumes if "-scratch-" in key]
    assert len(scratch_keys) == len(set(scratch_keys)) == toolchain.PARTITIONS + 3
    mounts = [args[0] for method, args, _ in container.calls
              if method == "with_mounted_directory" and args[0].startswith(f"{toolchain.RESULTS}/")]
    assert mounts == [f"{toolchain.RESULTS}/{toolchain.artifact_name(s)}" for s in range(toolchain.PARTITIONS)]

    # A failing shard cancels pending sibling tasks cleanly and surfaces CheckFailed.
    cancelled_shards = []

    async def failing_partition(shard, stage):
        if shard == 1:
            await asyncio.sleep(0)
            raise main.CheckFailed("shard-1 exited 1")
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled_shards.append(shard)
            raise
        return await real_partition(shard, stage)

    monkeypatch.setattr(main, "_partition", failing_partition)
    with pytest.raises(main.CheckFailed, match="shard-1 exited 1"):
        asyncio.run(main.DotfilesCi().aggregate())
    assert sorted(cancelled_shards) == [0, 2, 3, 4, 5, 6, 7]
