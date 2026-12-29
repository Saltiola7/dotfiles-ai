"""Managed user hooks guard native Worktrunk; no custom allocator participates."""
import ast
import os
import importlib.machinery
import importlib.util
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tomllib

import pytest
from test_native_workspace_records import core
from test_worktrunk_registration import fixture, git


ROOT = Path(__file__).parents[1]
CONFIG = ROOT / "private_dot_config/worktrunk/config.toml.tmpl"
# Exactly the versions both guards accept; each one is pinned on some host.
QUALIFIED_VERSIONS = ("wt v0.80.0", "wt v0.81.0", "wt v0.83.0")


@pytest.fixture
def policy():
    path = ROOT / "dot_local/bin/executable_workflow-policy"
    loader = importlib.machinery.SourceFileLoader("workflow_policy", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def storage_home(tmp_path):
    home = tmp_path.resolve() / "home"
    (home / "Worktrees").mkdir(parents=True)
    (home / ".cache/dotfiles-ai/dvc").mkdir(parents=True)
    return home


@pytest.fixture
def generation_source(tmp_path, monkeypatch):
    # Rendering must never inspect the operator's deployed XDG policy/config.
    monkeypatch.delenv('XDG_CONFIG_HOME', raising=False)
    source = tmp_path.resolve() / "source"
    source.mkdir()
    for relative in ("dot_local/bin/executable_workflow-policy", ".chezmoitemplates/workflow-policy.tmpl",
                     "private_dot_config/worktrunk/config.toml.tmpl",
                     "private_dot_config/dotfiles-ai/private_workflow-policy.json.tmpl"):
        destination = source / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    git(source, "init")
    git(source, "add", ".")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "fixture")
    return source


def render_generation(source, home, template, options=None, *, profile=None):
    data = {"chezmoi": {"homeDir": str(home)}, "dotfiles_ai": dict(profile or {})}
    if options is not None:
        data["dotfiles_ai"]["workspaces"] = options
    result = subprocess.run(["chezmoi", "-S", str(source), "--config", "/dev/null", "--config-format", "toml", "--override-data",
                           json.dumps(data), "execute-template"], input=template, text=True,
                          capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("role", ["linux_workstation", "remote_user_environment", "headless_server"])
@pytest.mark.parametrize("literal", ['"false"', '""', "1", "0", "[]"])
def test_invalid_linux_profile_flag_refuses_policy_render(generation_source, storage_home, role, literal):
    # A valid workstation must not short-circuit validation of the other flags.
    config = storage_home / "chezmoi.toml"
    workstation = "linux_workstation.enabled = true\n" if role != "linux_workstation" else ""
    config.write_text(f"[data.dotfiles_ai]\n{workstation}{role}.enabled = {literal}\n")
    result = subprocess.run(
        ["chezmoi", "-S", str(generation_source), "--config", str(config), "--override-data",
         json.dumps({"chezmoi": {"homeDir": str(storage_home)}}), "execute-template"],
        input='{{ includeTemplate "workflow-policy.tmpl" . }}', text=True, capture_output=True, timeout=20,
    )
    assert result.returncode != 0
    assert f"{role}.enabled must be boolean" in result.stderr
    assert not result.stdout


@pytest.mark.parametrize("role", ["linux_workstation", "remote_user_environment"])
def test_managed_worker_preferences_are_independent_of_storage(generation_source, storage_home, role):
    template = '{{ includeTemplate "workflow-policy.tmpl" . }}'
    profile = {role: {"enabled": True}}
    legacy = json.loads(render_generation(generation_source, storage_home, template))
    disabled = {role: {"enabled": False}}
    assert json.loads(render_generation(generation_source, storage_home, template, profile=disabled)) == legacy
    headless = {**profile, "headless_server": {"enabled": True}}
    assert json.loads(render_generation(generation_source, storage_home, template, profile=headless)) == legacy
    defaults = {"reuse_discovery_approval": True, "yolo": True, "delivery_preference": "auto"}
    for overrides in (None, {}, {"yolo": False}, {"delivery_preference": "draft_pr"},
                      {"reuse_discovery_approval": False}, {"yolo": False, "delivery_preference": "draft_pr"}):
        options = None if overrides is None else {"schema_version": 1, **overrides}
        rendered = json.loads(render_generation(generation_source, storage_home, template, options, profile=profile))
        for name, expected in (defaults | (overrides or {})).items():
            assert rendered["policy"].pop(name)["value"] == expected
        assert rendered == legacy
    for bad in ({}, {"schema_version": 1, "yolo": "false"}, {"schema_version": 1, "yolo": 0},
                {"schema_version": 1, "yolo": []}, {"schema_version": 1, "delivery_preference": ""}):
        with pytest.raises(AssertionError, match="invalid_or_unavailable"):
            render_generation(generation_source, storage_home, template, bad, profile=profile)


def test_worker_preference_bindings_round_trip_without_granting_authority(policy, core):
    # Exercise the wire contract independently of host storage qualification.
    base = {"schema_version": 1, "source_commit": "a" * 40, "repositories": []}
    digest = policy.digest(base)
    for reuse, yolo, delivery in product((None, False, True), (None, False, True), (None, "auto", "draft_pr")):
        values = {"reuse_discovery_approval": reuse, "yolo": yolo, "delivery_preference": delivery}
        document = {**base, "policy_digest": digest}
        for key, value in values.items():
            if value is not None:
                document[key] = policy.preference_binding(key, value, digest)
        core.validate_workflow_preferences(document)
        assert core.workflow_policy_discovery_reuse(document) is (reuse is True)
        assert core.workflow_policy_yolo(document) is (yolo is True)
        assert core.workflow_policy_delivery_preference(document) == delivery
        assert core.workflow_policy_authority_digest(document) == policy.digest(document) == digest
        assert policy.semantic(document) == policy.semantic(base)
        if reuse is not None and yolo is not None:
            for key, other in (("yolo", "reuse_discovery_approval"), ("reuse_discovery_approval", "yolo")):
                with pytest.raises(RuntimeError, match="preference binding"):
                    core.validate_workflow_preferences({**document, key: document[other]})
        if any(value is not None for value in values.values()):
            with pytest.raises(RuntimeError, match="preference binding"):
                core.validate_workflow_preferences({**document, "policy_digest": "b" * 64})


def test_policy_defaults_are_not_legacy_state_roots(policy, storage_home):
    value = policy.resolve(None, storage_home)
    assert value["root"] == str(storage_home / "Worktrees")
    assert value["cache_root"] == str(storage_home / ".cache/dotfiles-ai/dvc")
    assert value["repositories"] == []
    assert value["naming"] == dict(task="dbsctr", discovery="discovery", integration="integration")


@pytest.mark.skipif(not shutil.which("wt"), reason="native policy qualification tool unavailable")
def test_pr_review_uses_actual_disposable_validator_without_requiring_activation_for_birth(
        fixture, policy, core, storage_home, generation_source, monkeypatch):
    home = storage_home
    helper = home / ".local/bin/workflow-policy"
    helper.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "dot_local/bin/executable_workflow-policy", helper)
    helper.chmod(0o700)
    config = home / ".config/worktrunk/config.toml"
    config.parent.mkdir(parents=True)
    options = {"schema_version": 1, "repositories": [{"repository": str(fixture.repo.resolve()),
               "delivery": {"schema_version": 1}}]}
    config.write_text(render_generation(generation_source, home, CONFIG.read_text(), options))
    path = home / ".config/dotfiles-ai/workflow-policy.json"
    path.parent.mkdir(parents=True)
    path.write_text(render_generation(generation_source, home,
        (ROOT / "private_dot_config/dotfiles-ai/private_workflow-policy.json.tmpl").read_text(), options))
    path.chmod(0o600)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "DVC_", "DBSCTR_", "WORKTRUNK_"))}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
               WORKTRUNK_CONFIG_PATH=str(config), WORKTRUNK_SYSTEM_CONFIG_PATH=str(home / "no-system-config"))
    monkeypatch.setattr(core, "INSPECT_ENV", env)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    before = git(fixture.repo, "worktree", "list", "--porcelain")
    assert core.pr_review_birth_policy(fixture.repo) is None
    assert core.birth_policy_snapshot(fixture.repo, core.preservation_policy_snapshot) is None
    with pytest.raises(RuntimeError):
        core.pr_review_policy_snapshot(fixture.repo)
    activation = path.with_name("workflow-policy.activation.json")
    activation.write_text(json.dumps(policy.snapshot(json.loads(path.read_text()), home)))
    activation.chmod(0o600)
    selected = core.pr_review_policy_snapshot(fixture.repo)
    assert not selected["delivery"]["enabled"]
    repositories, roots, fingerprint = core.inventory_policy_sources()
    assert str(fixture.repo.resolve()) in repositories and roots and fingerprint
    assert core.pr_review_birth_policy(fixture.repo) == selected
    assert git(fixture.repo, "worktree", "list", "--porcelain") == before
    linked = home / "Worktrees/linked"
    git(fixture.repo, "worktree", "add", "-b", "linked", str(linked))
    assert core.pr_review_policy_snapshot(linked) == selected
    original = path.read_bytes()
    assert core.initiative_delivery_preference(linked) == "draft_pr"
    assert core.workflow_policy_yolo(core.activated_workflow_policy(linked)) is False
    existing_authority = core._preservation_policy_snapshot(linked, section=None)
    path.write_text(render_generation(generation_source, home,
        (ROOT / "private_dot_config/dotfiles-ai/private_workflow-policy.json.tmpl").read_text(),
        {**options, "delivery_preference": "auto", "yolo": True, "reuse_discovery_approval": False}))
    assert core.initiative_delivery_preference(linked) == "auto"
    active = core.activated_workflow_policy(linked)
    assert core.workflow_policy_yolo(active) is True
    assert core.workflow_policy_discovery_reuse(active) is False
    assert core._preservation_policy_snapshot(linked, section=None) == existing_authority
    assert core.pr_review_policy_snapshot(linked) == selected
    assert core.inventory_policy_sources()[:2] == (repositories, roots)
    invalid = {**active, "yolo": active["reuse_discovery_approval"]}
    path.write_text(json.dumps(invalid))
    with pytest.raises(RuntimeError):
        core.inventory_policy_sources()
    with pytest.raises(RuntimeError):
        core.activated_workflow_policy(linked)
    with pytest.raises(RuntimeError):
        core.pr_review_policy_snapshot(linked)
    invalid = active
    invalid["delivery_preference"]["value"] = "draft_pr"
    path.write_text(json.dumps(invalid))
    with pytest.raises(RuntimeError, match="delivery preference unavailable"):
        core.initiative_delivery_preference(linked)
    path.write_bytes(original)
    changed = json.loads(original)
    changed["repositories"] = []
    changed["activation_binding"] = {"schema_version": 1, "semantic_digest": policy.semantic_digest(changed)}
    changed["policy_digest"] = policy.digest(changed)
    path.write_text(json.dumps(changed))
    assert core.pr_review_birth_policy(fixture.repo) is None  # Activation no longer matches.
    activation.write_text(json.dumps(policy.snapshot(changed, home)))
    config.write_text("")  # Replace only this fixture's generated project selector.
    config.write_text(render_generation(generation_source, home, CONFIG.read_text(), {"schema_version": 1}))
    # An absent exact repository entry stays disabled; no global delivery fallback.
    assert core.pr_review_policy_snapshot(linked)["delivery"]["enabled"] is False


@pytest.mark.parametrize("value", [{}, {"schema_version": True}, {"schema_version": 2},
    {"schema_version": 1, "automatic_remove": True}, {"schema_version": 1, "root": ""},
    {"schema_version": 1, "root": "$HOME/tasks"}, {"schema_version": 1, "root": "/a/../b"},
    {"schema_version": 1, "naming": {"task": "Bad prefix"}},
    {"schema_version": 1, "repositories": "wrong"}])
def test_policy_rejects_invalid_schema_without_writes(policy, storage_home, value):
    before = sorted(str(p) for p in storage_home.rglob("*"))
    with pytest.raises(ValueError):
        policy.resolve(value, storage_home)
    assert sorted(str(p) for p in storage_home.rglob("*")) == before


def test_exact_repository_override_and_full_cache_identity(policy, storage_home, fixture):
    value = policy.resolve({"schema_version": 1, "repositories": [{
        "repository": str(fixture.repo.resolve()), "naming": {"task": "task"}}]}, storage_home)
    selected = policy.effective(value, fixture.repo)
    common = Path(git(fixture.repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()).resolve()
    assert selected["cache"] == str(storage_home / ".cache/dotfiles-ai/dvc" /
                                   hashlib.sha256(str(common).encode()).hexdigest())
    assert selected["naming"]["task"] == "task"
    assert selected["naming"]["discovery"] == "discovery"
    with pytest.raises(ValueError):
        policy.resolve({"schema_version": 1, "repositories": [
            {"repository": str(fixture.repo.resolve())},
            {"repository": str(fixture.repo.resolve())}]}, storage_home)


def test_existing_registered_children_allow_rerender_and_share_cache(policy, storage_home, fixture):
    linked = storage_home / "Worktrees/registered-task"
    git(fixture.repo, "worktree", "add", "-b", "registered-task", str(linked))
    value = policy.resolve({"schema_version": 1, "repositories": [
        {"repository": str(fixture.repo.resolve())}]}, storage_home)
    assert policy.effective(value, linked) == policy.effective(value, fixture.repo)
    nested = linked / "nested-root"
    nested.mkdir()
    with pytest.raises(ValueError):
        policy.resolve({"schema_version": 1, "root": str(nested), "repositories": [
            {"repository": str(fixture.repo.resolve())}]}, storage_home)


def test_storage_refuses_nested_or_symlink_roots(policy, storage_home, fixture):
    nested = fixture.repo / "tasks"
    nested.mkdir()
    linked = storage_home / "linked"
    linked.symlink_to(storage_home / "Worktrees", target_is_directory=True)
    for root in (str(nested), str(linked), str(storage_home / "missing-external")):
        with pytest.raises(ValueError):
            policy.resolve({"schema_version": 1, "root": root,
                            "repositories": [{"repository": str(fixture.repo.resolve())}]}, storage_home)


def test_storage_refuses_replaceable_ancestor_even_when_leaf_is_owned(policy, storage_home):
    unsafe = storage_home.parent / "unsafe"
    leaf = unsafe / "owned"
    leaf.mkdir(parents=True)
    unsafe.chmod(0o777)
    try:
        with pytest.raises(ValueError):
            policy.resolve({"schema_version": 1, "root": str(leaf)}, storage_home)
    finally:
        unsafe.chmod(0o700)


@pytest.mark.parametrize("version", [None, True, 2, "1"])
def test_preservation_requires_exact_schema_version(policy, version):
    value = {"automatic_remove": False}
    if version is not None:
        value["schema_version"] = version
    with pytest.raises(ValueError):
        policy.consent("preservation", value)
    policy.consent("preservation", {"schema_version": 1, "automatic_remove": False})


def test_native_config_preserves_unrelated_values_and_safety(policy, storage_home):
    value = policy.resolve(None, storage_home)
    previous = {"list": {"full": True}, "pre-switch": {"user": "true"},
                "remove": {"delete-branch": True}, "commit": {"stage": "all", "generation": {"command": "true"}}}
    native = policy.native_config(value, storage_home, previous)
    assert native["worktree-path"] == str(storage_home / "Worktrees") + "/{{ repo }}-{{ repo_path | hash }}/{{ branch | sanitize }}"
    assert native["list"]["full"] is True and native["pre-switch"]["user"] == "true"
    assert native["commit"]["generation"] == {"command": "true"}
    assert native["remove"]["delete-branch"] is False
    assert native["pre-remove"]["preservation"] == "exec dbsctrctl workspace-remove-check --json"
    assert "workflow-policy" in native["pre-switch"]["workflow-storage"]
    assert "pre-start" not in native and "post-start" not in native


def test_copy_ignored_excludes_rebuildable_paths_and_preserves_user_patterns(policy, storage_home):
    previous = {"step": {"copy-ignored": {"exclude": ["private-cache/"]}}}
    value = {"root": str(storage_home / "Worktrees"), "repositories": []}
    native = policy.native_config(value, storage_home, previous)
    exclusions = native["step"]["copy-ignored"]["exclude"]
    assert exclusions == sorted({
        ".dvc/", ".mypy_cache/", ".nox/", ".pytest_cache/", ".ruff_cache/", ".tox/",
        ".ty/", ".uv-cache/", ".venv/", "__pycache__/", "artifacts/", "build/",
        "data/", "dist/", "node_modules/", "outputs/", "private-cache/",
    })
    assert previous["step"]["copy-ignored"]["exclude"] == ["private-cache/"]
    assert policy.native_config(value, storage_home, native) == native


@pytest.mark.parametrize("activation", ["valid", "missing", "invalid"])
def test_explain_reports_private_policy_without_creating_state(policy, storage_home, tmp_path,
                                                               monkeypatch, activation):
    monkeypatch.setattr(policy, "worktrunk_version", lambda: "wt v0.80.0")
    git(tmp_path, "init")
    config = storage_home / ".config"
    state = config / "dotfiles-ai"
    state.mkdir(parents=True)
    value = policy.resolve(None, storage_home)
    value["source_commit"] = "a" * 40
    value["policy_digest"] = policy.digest(value)

    def write(name, data):
        path = state / name
        path.write_text(json.dumps(data))
        path.chmod(0o600)

    write("workflow-policy.json", value)
    if activation != "missing":
        snapshot = policy.snapshot(value, storage_home)
        if activation == "invalid":
            snapshot["semantic_digest"] = "0" * 64
        write("workflow-policy.activation.json", snapshot)
    before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in state.iterdir()}
    report = policy.explain(storage_home, config, tmp_path)
    assert report == {
        "schema_version": 1,
        "activation": activation,
        "worktrunk_version_supported": True,
        "root_class": "default_home",
        "copy_ignored_exclude": sorted(policy.COPY_IGNORED_EXCLUDES),
        "policy_digest": value["policy_digest"],
    }
    assert str(storage_home) not in json.dumps(report)
    assert {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in state.iterdir()} == before


def test_explain_cli_reports_missing_policy_without_creating_config(storage_home, tmp_path):
    config = storage_home / ".config"
    launcher = ROOT / "dot_local/bin/executable_workflow-policy"
    result = subprocess.run([sys.executable, "-IB", str(launcher), "explain", "--checkout", str(tmp_path)],
                            env={**os.environ, "HOME": str(storage_home), "XDG_CONFIG_HOME": str(config)},
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["activation"] == "missing"
    assert report["root_class"] == "unavailable"
    assert isinstance(report["worktrunk_version_supported"], bool)
    assert report["copy_ignored_exclude"] is None and report["policy_digest"] is None
    assert str(tmp_path) not in result.stdout
    assert not config.exists()


def test_mount_replacement_and_partial_generation_refuse(policy, storage_home, monkeypatch):
    monkeypatch.setattr(policy, 'worktrunk_version', lambda: 'wt v0.80.0')
    value = policy.resolve(None, storage_home)
    external = storage_home.parent / "external"
    external.mkdir()
    value["root"] = str(external)
    value["source_commit"] = "a" * 40
    value["policy_digest"] = policy.digest(value)
    monkeypatch.setattr(policy, "mount_identity", lambda path: ("uuid-one", "/mounted"))
    snapshot = policy.snapshot(value, storage_home)
    policy.verify_snapshot(value, snapshot, storage_home)
    monkeypatch.setattr(policy, "mount_identity", lambda path: ("uuid-two", "/mounted"))
    with pytest.raises(ValueError):
        policy.verify_snapshot(value, snapshot, storage_home)
    snapshot["semantic_digest"] = "b" * 64
    with pytest.raises(ValueError):
        policy.verify_snapshot(value, snapshot, storage_home)


@pytest.mark.parametrize("system,version,accepted", [
    ("Darwin", "wt v0.80.0", True), ("Darwin", "wt v0.81.0", True),
    ("Linux", "wt v0.80.0", True), ("Linux", "wt v0.81.0", True),
    # v0.83.0 is the workstation pin; it is not qualified on macOS here.
    ("Linux", "wt v0.83.0", True),
    ("Darwin", "wt v0.82.0", False), ("Darwin", "private-output\nsecret", False),
    ("Linux", "wt v0.82.0", False), ("Linux", "wt v0.84.0", False),
    ("Linux", "wt v0.83", False), ("Linux", "wt v0.83.0-dev", False),
])
def test_qualified_snapshot_binds_actual_platform_version(policy, storage_home, monkeypatch,
                                                         system, version, accepted):
    value = policy.resolve(None, storage_home)
    value["source_commit"] = "a" * 40
    value["policy_digest"] = policy.digest(value)
    monkeypatch.setattr(policy.platform, "system", lambda: system)
    monkeypatch.setattr(policy, "run", lambda *args, **kwargs: version.encode())
    if not accepted:
        with pytest.raises(ValueError, match="unsupported_worktrunk_version") as failure:
            policy.snapshot(value, storage_home)
        assert "private-output" not in str(failure.value)
        assert "secret" not in str(failure.value)
        return
    snapshot = policy.snapshot(value, storage_home)
    assert snapshot["worktrunk_version"] == version
    policy.verify_snapshot(value, snapshot, storage_home)
    snapshot["worktrunk_version"] = "wt v0.79.0"
    with pytest.raises(ValueError):
        policy.verify_snapshot(value, snapshot, storage_home)


def test_guards_enumerate_exactly_the_qualified_worktrunk_versions():
    for guard in ("executable_workflow-policy", "executable_agent-worktree"):
        tree = ast.parse((ROOT / "dot_local/bin" / guard).read_text())
        enumerated = [ast.literal_eval(node.value) for node in ast.walk(tree)
                      if isinstance(node, ast.Assign)
                      and any(isinstance(target, ast.Name) and target.id == "supported"
                              for target in node.targets)]
        assert enumerated == [QUALIFIED_VERSIONS], guard


def test_every_qualified_worktrunk_version_is_pinned_on_a_host():
    # The guards accept exactly what the installer, CI, the RHEL target's guest-tools
    # installer and the macOS bundle hook require, so no host loses its version.
    installer = (ROOT / "run_onchange_after_install-00-workstation-tools.sh.tmpl").read_text()
    workflow = (ROOT / ".github/workflows/test.yml").read_text()
    guest_tools = (ROOT / "run_onchange_after_install-guest-development-tools.sh.tmpl").read_text()
    bundle = (ROOT / "run_onchange_before_install-opencode.sh.tmpl").read_text()
    pinned = {"wt v" + re.search(r"(?m)^version=(\S+)$", installer).group(1)}
    pinned.update("wt v" + json.loads(axis)[0] for axis in
                  re.findall(r"(?m)^        worktrunk-version: (\[[^\n]*\])\s*$", workflow))
    pinned.add(re.search(r"(?m)--version\)\" = '(wt v[0-9.]+)'$", guest_tools).group(1))
    pinned.add(re.search(r"(?m)^expected='(wt v[0-9.]+)'$", bundle).group(1))
    assert pinned == set(QUALIFIED_VERSIONS)


def test_native_selector_conflict_refuses_whole_generation(policy, storage_home, fixture):
    other = fixture.repo.parent / "clone"
    subprocess.run(["git", "clone", str(fixture.repo), str(other)], check=True, capture_output=True)
    git(fixture.repo, "remote", "add", "origin", "https://example.invalid/team/repository.git")
    git(other, "remote", "set-url", "origin", "https://example.invalid/team/repository.git")
    different = storage_home.parent / "other-tasks"
    different.mkdir()
    with pytest.raises(ValueError):
        policy.resolve({"schema_version": 1, "repositories": [
            {"repository": str(fixture.repo.resolve())},
            {"repository": str(other.resolve()), "root": str(different)}]}, storage_home)


def test_mount_parsers_use_uuid_and_mountpoint_not_device_name(policy):
    assert policy.parse_mount("darwin", policy.plistlib.dumps({
        "VolumeUUID": "UUID", "MountPoint": "/volume"})) == ("UUID", "/volume")
    assert policy.parse_mount("linux", json.dumps({"filesystems": [
        {"uuid": "UUID", "target": "/volume"}]}).encode()) == ("UUID", "/volume")
    for system, output in (("darwin", policy.plistlib.dumps({"DeviceIdentifier": "disk1"})),
                           ("linux", b'{"filesystems":[{"uuid":null,"target":"/"}]}')):
        with pytest.raises(ValueError):
            policy.parse_mount(system, output)


def test_macos_nested_root_queries_containing_mount_with_spaces(policy, tmp_path, monkeypatch):
    mount = tmp_path / "volume with spaces"
    nested = mount / "state/cache"
    nested.mkdir(parents=True)
    calls = []
    def native(*args):
        calls.append(args)
        if args == ("df", "-P", str(nested)):
            return f"Filesystem 512-blocks Used Available Capacity Mounted on\n/dev/disk7s1 1000 10 990 1% {mount}\n".encode()
        assert args == ("diskutil", "info", "-plist", str(mount))
        return policy.plistlib.dumps({"VolumeUUID": "UUID", "MountPoint": str(mount)})
    monkeypatch.setattr(policy.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(policy, "run", native)
    assert policy.mount_identity(nested) == ("UUID", str(mount))
    assert len(calls) == 2


@pytest.mark.parametrize("df_output", [b"", b"header\npartial\n", b"header\na b c d e relative\n", b"header\nrow\nextra\n"])
def test_macos_mount_discovery_refuses_incomplete_native_output(policy, tmp_path, monkeypatch, df_output):
    monkeypatch.setattr(policy.platform, "system", lambda: "Darwin")
    def native(*args):
        assert args[0] == "df"
        return df_output
    monkeypatch.setattr(policy, "run", native)
    with pytest.raises(ValueError):
        policy.mount_identity(tmp_path)


def test_native_macos_nested_root_volume_identity(policy, tmp_path):
    if sys.platform != "darwin":
        pytest.skip("native macOS mount qualification")
    nested = tmp_path / "nested volume probe/cache"
    nested.mkdir(parents=True)
    uuid, mount = policy.mount_identity(nested)
    assert uuid and Path(mount).is_absolute()
    assert Path(mount).stat().st_dev == nested.stat().st_dev


def test_macos_mount_discovery_refuses_disagreeing_native_mount(policy, tmp_path, monkeypatch):
    monkeypatch.setattr(policy.platform, "system", lambda: "Darwin")
    def native(*args):
        if args[0] == "df":
            return f"header\n/dev/disk7s1 1000 10 990 1% {tmp_path}\n".encode()
        return policy.plistlib.dumps({"VolumeUUID": "UUID", "MountPoint": str(tmp_path.parent)})
    monkeypatch.setattr(policy, "run", native)
    with pytest.raises(ValueError):
        policy.mount_identity(tmp_path)


def test_private_render_binds_clean_source_and_rejects_dirty_or_invalid_input(generation_source, storage_home):
    template = (ROOT / "private_dot_config/dotfiles-ai/private_workflow-policy.json.tmpl").read_text()
    value = json.loads(render_generation(generation_source, storage_home, template))
    assert value["source_commit"] == git(generation_source, "rev-parse", "HEAD").strip()
    assert len(value["policy_digest"]) == 64
    with pytest.raises(AssertionError, match="invalid_or_unavailable"):
        render_generation(generation_source, storage_home, template, {"schema_version": True})
    (generation_source / "uncommitted").write_text("not a release")
    with pytest.raises(AssertionError, match="invalid_or_unavailable"):
        render_generation(generation_source, storage_home, template)


@pytest.mark.parametrize('selection', ['default', 'empty', 'xdg', 'explicit'])
def test_render_cli_uses_one_private_config_context(policy, generation_source, storage_home,
                                                   monkeypatch, capsys, selection):
    home = storage_home
    config = home / ('.config' if selection in {'default', 'empty'} else 'selected-config')
    (config / 'worktrunk').mkdir(parents=True)
    (config / 'worktrunk/config.toml').write_text('[list]\nfull = true\n')
    directory = config / 'dotfiles-ai'
    directory.mkdir()
    prior = policy.resolve(None, home)
    prior.update(source_commit='a' * 40)
    prior['policy_digest'] = policy.digest(prior)
    path = directory / 'workflow-policy.json'
    path.write_text(json.dumps(prior))
    path.chmod(0o600)
    monkeypatch.setattr(sys, 'argv', ['workflow-policy', 'render', '--source', str(generation_source),
                                    '--home', str(home), '--options', 'null'] +
                        (['--config-home', str(config)] if selection == 'explicit' else []))
    if selection == 'xdg':
        monkeypatch.setenv('XDG_CONFIG_HOME', str(config))
    elif selection == 'empty':
        monkeypatch.setenv('XDG_CONFIG_HOME', '')
    elif selection == 'explicit':
        monkeypatch.setenv('XDG_CONFIG_HOME', str(home / 'unused'))
    before = sorted(home.rglob('*'))
    policy.main()
    result = json.loads(capsys.readouterr().out)
    assert result['worktrunk']['list']['full'] is True
    assert result['policy']['activation_binding']['legacy_policy_digest'] == prior['policy_digest']
    assert sorted(home.rglob('*')) == before
    path.write_text(json.dumps(result['policy']))
    policy.main()
    assert json.loads(capsys.readouterr().out) == result


@pytest.mark.parametrize('preference', [None, 'auto'])
def test_independent_template_includes_have_deployment_fixed_point(generation_source, storage_home, preference):
    home = storage_home
    options = {'schema_version': 1, 'delivery_preference': preference} if preference else None
    document_template = (ROOT / 'private_dot_config/dotfiles-ai/private_workflow-policy.json.tmpl').read_text()
    combined = '{{ includeTemplate "workflow-policy.tmpl" . }}'
    first = json.loads(render_generation(generation_source, home, combined, options))
    assert first['policy'].get('delivery_preference', {}).get('value') == preference
    assert json.loads(render_generation(generation_source, home, document_template, options)) == first['policy']
    assert tomllib.loads(render_generation(generation_source, home, CONFIG.read_text(), options)) == first['worktrunk']
    directory = home / '.config/dotfiles-ai'
    directory.mkdir(parents=True)
    path = directory / 'workflow-policy.json'
    path.write_text(json.dumps(first['policy']))
    path.chmod(0o600)
    assert tomllib.loads(render_generation(generation_source, home, CONFIG.read_text(), options)) == first['worktrunk']
    assert json.loads(render_generation(generation_source, home, combined, options)) == first


def test_clean_source_bumps_and_rollback_preserve_legacy_file(policy, generation_source, storage_home, monkeypatch):
    home, source = storage_home, generation_source
    root = home / '.local/state/worktrees'
    root.mkdir(parents=True)
    options = {'schema_version': 1, 'root': str(root)}
    monkeypatch.setattr(policy.platform, 'system', lambda: 'Linux')
    monkeypatch.setattr(policy, 'worktrunk_version', lambda: 'wt v0.80.0')
    monkeypatch.setattr(policy, 'mount_identity', lambda *a, **kw: ('fixture-home', '/'))
    directory = home / '.config/dotfiles-ai'
    directory.mkdir(parents=True)
    path = directory / 'workflow-policy.json'
    old = policy.resolve(options, home)
    old.update(source_commit='a' * 40)
    old['policy_digest'] = policy.digest(old)
    path.write_text(json.dumps(old))
    path.chmod(0o600)
    saved = policy.snapshot(old, home)
    saved.pop('semantic_digest')
    saved.update(schema_version=1, policy_digest=old['policy_digest'])
    activation = directory / 'workflow-policy.activation.json'
    activation.write_text(json.dumps(saved))
    activation.chmod(0o600)
    before, inode = activation.read_bytes(), activation.stat().st_ino
    original = git(source, 'rev-parse', 'HEAD').strip()
    for step in ('first', 'bump', 'another', 'rollback'):
        if step in {'bump', 'another'}:
            git(source, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-m', step)
        elif step == 'rollback':
            git(source, 'checkout', '--detach', original)
        fresh = policy.render(source, home, options, {},
                              previous_policy=policy.previous_policy(home / '.config', home))['policy']
        assert fresh['source_commit'] == git(source, 'rev-parse', 'HEAD').strip()
        path.write_text(json.dumps(fresh))
        policy.initialize_default_home(fresh, home, home / '.config')
        assert activation.read_bytes() == before and activation.stat().st_ino == inode


def test_private_template_has_real_chezmoi_private_attribute(generation_source, storage_home):
    data = {"chezmoi": {"homeDir": str(storage_home)}, "dotfiles_ai": {}}
    dump = subprocess.run(["chezmoi", "-S", str(generation_source), "--config", "/dev/null", "--config-format", "toml",
                           "--override-data", json.dumps(data), "dump", "--format=json"],
                          capture_output=True, text=True, timeout=20)
    assert dump.returncode == 0, dump.stderr
    entries = json.loads(dump.stdout)
    target = next(value for name, value in entries.items() if name.endswith("/workflow-policy.json"))
    assert target["perm"] == 0o600


@pytest.mark.parametrize("hook", ["true", [{"user": "true"}]])
def test_native_config_preserves_non_table_hook_forms_idempotently(policy, storage_home, hook):
    value = policy.resolve(None, storage_home)
    native = policy.native_config(value, storage_home, {"pre-switch": hook})
    assert native["pre-switch"][1:] == ([{"user-preserved": hook}] if isinstance(hook, str) else hook)
    assert policy.native_config(value, storage_home, native) == native


def test_string_hook_roundtrips_through_real_toml(generation_source, storage_home):
    local = storage_home / ".config/worktrunk/config.toml"
    local.parent.mkdir(parents=True)
    local.write_text('pre-switch = "true"\n')
    native = tomllib.loads(render_generation(generation_source, storage_home, CONFIG.read_text()))
    assert native["pre-switch"][1] == {"user-preserved": "true"}


@pytest.mark.parametrize("kind, value", [("delivery", {"schema_version": 1, "enabled": "yes"}),
    ("preservation", {"automatic_remove": "true"}), ("feedback", {"schema_version": 1, "external_enabled": True}),
    ("delivery", {"schema_version": 1, "targets": ["refs/heads/main*?"]}),
    ("feedback", {"schema_version": 1, "unknown": True})])
def test_exact_consent_declarations_do_not_accept_misspelled_or_untyped_switches(policy, kind, value):
    with pytest.raises((ValueError, subprocess.SubprocessError)):
        policy.consent(kind, value)


def test_managed_policy_keeps_branches_and_uses_blocking_user_hook(generation_source, storage_home):
    value = tomllib.loads(render_generation(generation_source, storage_home, CONFIG.read_text()))
    assert value["worktree-path"] == str(storage_home / "Worktrees") + "/{{ repo }}-{{ repo_path | hash }}/{{ branch | sanitize }}"
    assert value["remove"]["delete-branch"] is False
    assert value["pre-remove"]["preservation"] == "exec dbsctrctl workspace-remove-check --json"
    assert "post-start" not in value and "pre-start" not in value
    assert value["commit"]["stage"] == "none"


@pytest.mark.skipif(not shutil.which("wt") or not shutil.which("lsof"), reason="native Worktrunk/process authority unavailable")
def test_native_user_hook_blocks_forced_dirty_removal_then_preserves_branch(fixture, policy, storage_home, generation_source):
    base = fixture.repo.parent
    home, tools = storage_home, base / "bin"
    tools.mkdir()
    shim = tools / "dbsctrctl"
    shim.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} "
                    f"{shlex.quote(str(ROOT / 'dot_local/bin/executable_dbsctrctl'))} \"$@\"\n")
    shim.chmod(0o755)
    helper = home / ".local/bin/workflow-policy"
    helper.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "dot_local/bin/executable_workflow-policy", helper)
    helper.chmod(0o755)
    config = home / ".config/worktrunk/config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(render_generation(generation_source, home, CONFIG.read_text()))
    policy_path = home / ".config/dotfiles-ai/workflow-policy.json"
    policy_path.parent.mkdir(parents=True)
    policy_path.write_text(render_generation(generation_source, home,
        (ROOT / "private_dot_config/dotfiles-ai/private_workflow-policy.json.tmpl").read_text()))
    policy_path.chmod(0o600)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "DVC_", "DBSCTR_", "WORKTRUNK_"))}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), XDG_CACHE_HOME=str(home / "cache"),
               XDG_DATA_HOME=str(home / "data"), XDG_STATE_HOME=str(home / "state"),
               PATH=f"{tools}:{os.environ['PATH']}", WORKTRUNK_CONFIG_PATH=str(config),
               WORKTRUNK_SYSTEM_CONFIG_PATH=str(base / "no-system-config"))

    wt_binary = shutil.which("wt")
    assert wt_binary is not None
    def wt(*argv, ok=True):
        value = subprocess.run([wt_binary, *argv], cwd=fixture.repo, env=env,
                               text=True, capture_output=True, timeout=90)
        assert (value.returncode == 0) is ok, value.stderr + value.stdout
        return value

    # Missing activation must fail in native pre-switch before branch/directory writes.
    before = git(fixture.repo, "worktree", "list", "--porcelain")
    refused = wt("switch", "--create", "task", "--no-cd", "--yes", ok=False)
    assert "invalid_or_unavailable" in refused.stderr + refused.stdout
    assert git(fixture.repo, "worktree", "list", "--porcelain") == before
    wt("switch", "master", "--no-cd", "--yes")
    assert not subprocess.run(["git", "show-ref", "--verify", "refs/heads/task"], cwd=fixture.repo,
                              capture_output=True).returncode == 0
    activation = policy_path.with_name("workflow-policy.activation.json")
    activation.write_text(json.dumps(policy.snapshot(json.loads(policy_path.read_text()), home)))
    activation.chmod(0o600)
    for path, damaged in ((policy_path, '{"schema_version":2}'),
                          (config, config.read_text().replace(str(home / "Worktrees"), str(base / "bypass")))):
        original_bytes = path.read_bytes()
        path.write_text(damaged)
        try:
            wt("switch", "--create", "task", "--no-cd", "--yes", ok=False)
            assert git(fixture.repo, "worktree", "list", "--porcelain") == before
        finally:
            path.write_bytes(original_bytes)
    alternate = base / "alternate.toml"
    shutil.copyfile(config, alternate)
    for key, value in (("WORKTRUNK_CONFIG_PATH", str(alternate)),
                       ("WORKTRUNK_WORKTREE_PATH", str(base / "bypass"))):
        original = env.get(key)
        env[key] = value
        wt("switch", "--create", "task", "--no-cd", "--yes", ok=False)
        assert git(fixture.repo, "worktree", "list", "--porcelain") == before
        if original is None:
            del env[key]
        else:
            env[key] = original
    wt("switch", "--create", "task", "--no-cd", "--yes")
    members = git(fixture.repo, "worktree", "list", "--porcelain").splitlines()
    target = next(Path(line.removeprefix("worktree ")) for line in members
                  if line.startswith("worktree ") and Path(line.removeprefix("worktree ")) != fixture.repo.resolve())
    assert target.is_relative_to(home / "Worktrees")
    assert target.is_dir()
    # Existing membership remains reachable by path even with stale activation.
    detached = home / "Worktrees/detached"
    git(fixture.repo, "worktree", "add", "--detach", str(detached), "HEAD")
    activated = activation.read_bytes()
    activation.write_text('{}')
    try:
        wt("switch", str(target), "--no-cd", "--yes")
        wt("switch", str(detached), "--no-cd", "--yes")
    finally:
        activation.write_bytes(activated)
    wt("switch", "--create", "collision/a", "--no-cd", "--yes")
    collision = next(p for p in target.parent.iterdir() if p.name == "collision-a")
    wt("switch", "--create", "collision-a", "--no-cd", "--yes", ok=False)
    assert collision.is_dir() and git(collision, "branch", "--show-current").strip() == "collision/a"
    (target / "tracked.txt").write_text("disposable dirty fixture\n")
    refused = wt("remove", "task", "--force", "--yes", ok=False)
    assert "dirty_worktree" in refused.stdout + refused.stderr
    assert (target / "tracked.txt").read_text() == "disposable dirty fixture\n"
    git(target, "restore", "tracked.txt")
    # Wait for native removal/log writes before the fixture cleans its repository.
    outcome = subprocess.run([wt_binary, "remove", "task", "--yes", "--foreground"], cwd=fixture.repo,
                             env=env, text=True, capture_output=True, timeout=90)
    if outcome.returncode:
        combined = outcome.stdout + outcome.stderr
        # The managed hook legitimately retains on a busy host (live processes
        # inside the checkout) or when the process inventory itself is
        # unavailable; both must preserve the worktree.
        assert "process_inventory_unavailable" in combined or "running_processes" in combined
        assert target.exists()
    else:
        assert not target.exists()
    assert git(fixture.repo, "branch", "--show-current").strip() == "master"
    git(fixture.repo, "show-ref", "--verify", "refs/heads/task")
