"""The personal GitHub pilot: two service credentials, one GET-only verifier, no ambient fallback.

Every value here is an inert sentinel. No test contacts GitHub, a service manager or an account.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from test_dbsctrctl import SCRIPT
from test_forgejo_consumer_service import LOCATORS, auto as forgejo, helper  # noqa: F401 - `helper` is a fixture
from test_initiative_local_launch import launch  # noqa: F401 - fixture
from test_initiative_service import l, service
from test_integration_github import BASE, PROBE, c, g

ROOT = Path(__file__).resolve().parents[1]
WRITER, VERIFIER = service.GITHUB_CREDENTIAL_ROLES
COORDINATOR = {"schema_version": 1, "protocol_version": 2, "enabled": True, "strategy": "rebase",
               "remote_repository": "example/repo", "target_ref": "refs/heads/main",
               "control_ref": "refs/heads/integration-state", "policy_path": ".github/integration.json",
               "policy_digest": "d" * 64, "guarded_refresh": False}
RECORD = {"delivery": {"github": {"account": "fixture", "repository": "example/repo"}}}


class Held:
    """An inert stand-in for the bound service directory: two sentinels and a count of reads."""

    def __init__(self) -> None:
        self.reads: list[str] = []

    def token(self, name: str) -> str:
        self.reads.append(name)
        return {"github-writer": "inert-writer-sentinel", "github-verifier": "inert-verifier-sentinel"}[name]


def ambient(*_args: object, **_options: object) -> SimpleNamespace:
    return SimpleNamespace(returncode=0, stdout="ambient-sentinel\n", stderr="")


def refuse_ambient(*_args: object, **_options: object) -> None:
    raise AssertionError("the ambient account login must not be consulted")


def pilot(tmp_path: Path, **changes: object) -> dict[str, object]:
    held = tmp_path / "held"
    held.mkdir(exist_ok=True)
    for role in service.GITHUB_CREDENTIAL_ROLES:
        path = held / (role + ".cred")
        path.write_text("inert\n")
        path.chmod(0o600)
    checkout = tmp_path / "authority"
    checkout.mkdir(exist_ok=True)
    document: dict[str, object] = {
        "schema_version": 7, "authority_checkout": str(checkout),
        "manifest_path": "docs/initiatives/pilot/MANIFEST.json", "github_account": "fixture",
        "credentials": {"schema_version": 1, "writer": str(held / (WRITER + ".cred")),
                        "verifier": str(held / (VERIFIER + ".cred"))},
        "writer_agent": "build", "slices": {"slice-a": {
            "branch": "topic", "cycle_id": "PILOT-A", "context": "fixture", "risk": "critical",
            "plan_path": "docs/initiatives/pilot/A.plan.json", "plan_digest": "c" * 64}}}
    document.update(changes)
    return document


def test_schema_seven_binds_two_distinct_operator_created_files_into_the_recipe_digest(tmp_path: Path) -> None:
    recipe = service.parse_recipe(pilot(tmp_path))
    held = tmp_path / "held"
    assert recipe.credentials == service.GitHubCredentials(str(held / (WRITER + ".cred")), str(held / (VERIFIER + ".cred")))
    assert recipe.forgejo is None and recipe.workers is None and recipe.github_account == "fixture"
    legacy = pilot(tmp_path, schema_version=1)
    del legacy["credentials"]
    plain = service.parse_recipe(legacy)
    assert plain.credentials is None and plain.digest != recipe.digest
    swapped = service.parse_recipe(pilot(tmp_path, credentials={
        "schema_version": 1, "writer": str(held / (VERIFIER + ".cred")), "verifier": str(held / (WRITER + ".cred"))}))
    assert swapped.digest != recipe.digest


@pytest.mark.parametrize("defect", ["same", "schema", "boolean", "missing", "relative", "open", "link", "extra"])
def test_unqualified_credential_blocks_are_refused(tmp_path: Path, defect: str) -> None:
    document = pilot(tmp_path)
    held = tmp_path / "held"
    writer, verifier = str(held / (WRITER + ".cred")), str(held / (VERIFIER + ".cred"))
    block: dict[str, object] = {"schema_version": 1, "writer": writer, "verifier": verifier}
    if defect == "same": block["verifier"] = writer
    if defect == "schema": block["schema_version"] = 2
    if defect == "boolean": block["schema_version"] = True
    if defect == "missing": del block["verifier"]
    if defect == "relative": block["writer"] = "held/" + WRITER + ".cred"
    if defect == "open": (held / (VERIFIER + ".cred")).chmod(0o644)
    if defect == "link":
        link = held / "link.cred"
        link.symlink_to(held / (WRITER + ".cred"))
        block["verifier"] = str(link)
    if defect == "extra": block["token"] = "inert"
    document["credentials"] = block
    with pytest.raises(ValueError, match="^initiative_recipe_credentials_invalid$"):
        service.parse_recipe(document)
    document = pilot(tmp_path, workers={})
    with pytest.raises(ValueError, match="^initiative_recipe_invalid$"):
        service.parse_recipe(document)


def test_a_pilot_unit_loads_exactly_two_role_credentials_and_no_token_value(helper, tmp_path: Path) -> None:
    recipe = service.parse_recipe(pilot(tmp_path))
    pairs = ((WRITER, recipe.credentials.writer), (VERIFIER, recipe.credentials.verifier))
    assert helper.service_credentials(recipe) == pairs
    consumer = SimpleNamespace(forgejo=object(), credentials=None,
                               consumer=SimpleNamespace(credentials=forgejo.Credentials("/a.cred", "/b.cred")))
    assert helper.service_credentials(consumer) == (("forgejo-operator", "/a.cred"), ("forgejo-ci", "/b.cred"))
    environment = {"PATH": "/usr/bin:/bin", "HOME": "/home/nobody", "DBSCTR_WORKTREE_ROOT": "/w/t",
                   "DBSCTR_CREDENTIALS_DIRECTORY": "/run/user/1000/credentials/x.service", "GITHUB_TOKEN": "not-a-token"}
    command = ["/usr/bin/python3", "-I", "-B", "/home/nobody/bin/dbsctrctl", "initiative-auto", "start",
               "--slice", "slice-a", "--expires-at", "2026-12-15T00:00:00Z"]
    arguments = helper.consumer_service_arguments("dbsctr-initiative-start-abc.service", 60, pairs, command,
                                                  environment=environment, working_directory="/repo")
    assert arguments == [
        "/usr/bin/systemd-run", "--user", "--quiet", "--collect", "--wait", "--pipe",
        "--unit=dbsctr-initiative-start-abc.service", "--working-directory=/repo", "--property=RuntimeMaxSec=60",
        "--property=LoadCredentialEncrypted=" + WRITER + ":" + pairs[0][1],
        "--property=LoadCredentialEncrypted=" + VERIFIER + ":" + pairs[1][1],
        "--setenv=PATH=/usr/bin:/bin", "--setenv=HOME=/home/nobody", "--setenv=DBSCTR_WORKTREE_ROOT=/w/t", *command]
    assert not any("inert" in argument or "not-a-token" in argument or "/credentials/" in argument for argument in arguments)


def test_a_bound_controller_authenticates_with_the_writer_sentinel_and_strips_locators(helper, monkeypatch) -> None:
    monkeypatch.setattr(subprocess, "run", refuse_ambient)
    for key in LOCATORS:
        monkeypatch.setenv(key, "/run/user/1000/credentials/x.service")
    monkeypatch.setenv("GH_TOKEN", "not-a-token")
    monkeypatch.setenv("GITHUB_TOKEN", "ambient-other-credential")
    monkeypatch.setenv("GH_DEBUG", "api")
    bound = Held()
    token = helper.GITHUB_SERVICE_CREDENTIALS.set(bound)
    try:
        env = helper.github_environment("fixture")
    finally:
        helper.GITHUB_SERVICE_CREDENTIALS.reset(token)
    assert env["GH_TOKEN"] == "inert-writer-sentinel" and bound.reads == [WRITER]
    assert not set(LOCATORS) & set(env) and env["GIT_CONFIG_COUNT"] == "3"
    # Exactly one credential and no gh verbose output reaches a child of a bound controller.
    assert not {"GITHUB_TOKEN", "GH_DEBUG"} & set(env)


def test_without_a_pilot_binding_the_existing_account_login_is_unchanged(helper, monkeypatch) -> None:
    monkeypatch.setattr(subprocess, "run", ambient)
    monkeypatch.setenv("DBSCTR_CREDENTIALS_DIRECTORY", "/run/user/1000/credentials/x.service")
    monkeypatch.setenv("GH_DEBUG", "api")
    monkeypatch.setenv("GITHUB_TOKEN", "ambient-other-credential")
    env = helper.github_environment("fixture")
    assert env["GH_TOKEN"] == "ambient-sentinel" and "DBSCTR_CREDENTIALS_DIRECTORY" not in env
    assert env["GH_DEBUG"] == "api" and env["GITHUB_TOKEN"] == "ambient-other-credential"


def store(tmp_path: Path, document: dict[str, object] | None) -> None:
    if document is None:
        return
    custody = l.Custody(tmp_path)
    custody.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = custody.directory / "initiative-runtime.json"
    target.unlink(missing_ok=True)  # Custody never replaces a differing private file.
    custody._write(target, l.canonical(document))


def test_a_credential_recipe_never_falls_back_to_the_ambient_account(helper, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(helper, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(helper, "integration_lifecycle_owner", lambda: l)
    token = helper.GITHUB_SERVICE_CREDENTIALS.set(None)
    try:
        assert helper.integration_pilot_credentials(ROOT) is None
        legacy = pilot(tmp_path, schema_version=1)
        del legacy["credentials"]
        store(tmp_path, legacy)
        assert helper.integration_pilot_credentials(ROOT) is None
        store(tmp_path, pilot(tmp_path))
        with pytest.raises(RuntimeError, match="^integration_native_credential_source_unavailable$"):
            helper.integration_pilot_credentials(ROOT)
    finally:
        helper.GITHUB_SERVICE_CREDENTIALS.reset(token)
    bound = Held()
    token = helper.GITHUB_SERVICE_CREDENTIALS.set(bound)
    try:
        assert helper.integration_pilot_credentials(ROOT) is bound
    finally:
        helper.GITHUB_SERVICE_CREDENTIALS.reset(token)


def test_the_bound_controller_builds_a_get_only_verifier_for_the_two_enrolled_branches(helper, monkeypatch) -> None:
    bound = Held()
    monkeypatch.setattr(helper, "integration_lifecycle_owner", lambda: l)
    monkeypatch.setattr(helper, "integration_pilot_credentials", lambda root: bound)
    monkeypatch.setattr(subprocess, "run", refuse_ambient)
    with helper.integration_native_client(ROOT, {"coordinator": COORDINATOR}, RECORD) as client:
        verifier = client.verifier
        assert type(verifier) is g.ReaderTransport and bound.reads == [WRITER, VERIFIER]
        allowed = ("user", "repos/example/repo", "repos/example/repo/rulesets", "repos/example/repo/rulesets/21",
                   "repos/example/repo/code-scanning/default-setup",
                   "repos/example/repo/branches/main/protection",
                   "repos/example/repo/branches/integration-state/protection",
                   "repos/example/repo/rules/branches/integration-state?per_page=100&page=1",
                   "repos/example/repo/collaborators?affiliation=all&per_page=100&page=3")
        assert all(verifier._routes.fullmatch(path) for path in allowed)
        for method, path, body in (("GET", "repos/example/repo/pulls/5", None), ("GET", "repos/example/repo/branches/dev/protection", None),
                                   ("POST", "user", None), ("GET", "user", {"query": "mutation{}"}),
                                   ("GET", "repos/example/repo/git/ref/heads/main", None)):
            with pytest.raises(c.Invalid, match="^native_reader_route$"):
                verifier.request(method, path, body)
    monkeypatch.setattr(helper, "integration_pilot_credentials", lambda root: None)
    monkeypatch.setattr(subprocess, "run", ambient)
    with helper.integration_native_client(ROOT, {"coordinator": COORDINATOR}, RECORD) as client:
        assert client.verifier is None and bound.reads == [WRITER, VERIFIER]


@pytest.fixture
def service_directory(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "credentials"
    root.mkdir(mode=0o700)
    unit = root / "dbsctr-initiative-start-abc.service"
    unit.mkdir(mode=0o700)
    monkeypatch.setattr(forgejo, "credential_root", lambda: root)
    return unit


def fill(unit: Path, *names: str) -> None:
    for name in names:
        path = unit / name
        path.write_text("inert-" + name + "\n")
        path.chmod(0o400)
    unit.chmod(0o500)


def test_the_bound_directory_holds_exactly_the_two_github_roles(service_directory: Path) -> None:
    fill(service_directory, VERIFIER, WRITER)
    held = forgejo.CredentialDirectory(str(service_directory), names=service.GITHUB_CREDENTIAL_ROLES)
    assert held.names == tuple(sorted(service.GITHUB_CREDENTIAL_ROLES))
    assert held.token(WRITER) == "inert-" + WRITER and held.token(VERIFIER) == "inert-" + VERIFIER
    with pytest.raises(ValueError, match="^initiative_forgejo_credential_name_invalid$"):
        held.token("forgejo-operator")
    with pytest.raises(ValueError, match="^initiative_forgejo_credential_directory_invalid$"):
        forgejo.CredentialDirectory(str(service_directory))
    service_directory.chmod(0o700)
    (service_directory / "forgejo-operator").write_text("inert\n")
    (service_directory / "forgejo-operator").chmod(0o400)
    service_directory.chmod(0o500)
    with pytest.raises(ValueError, match="^initiative_forgejo_credential_directory_invalid$"):
        forgejo.CredentialDirectory(str(service_directory), names=service.GITHUB_CREDENTIAL_ROLES)
    other = service_directory.parent / "dbsctr-initiative-start-def.service"
    other.mkdir(mode=0o700)
    fill(other, WRITER)
    with pytest.raises(ValueError, match="^initiative_forgejo_credential_directory_invalid$"):
        forgejo.CredentialDirectory(str(other), names=service.GITHUB_CREDENTIAL_ROLES)


def test_reader_contracts_name_the_roles_routes_and_recipe_and_link_each_other() -> None:
    lifecycle = ROOT / "docs/specs/dbsctr_v3_lifecycle"
    feature = (lifecycle / "features/github-protection-reader.md").read_text()
    adapter = (lifecycle / "features/integration-runtime-adapters.md").read_text()
    rollout = (ROOT / "docs/specs/dotfiles_ai_distribution/features/integration-coordinator-rollout.md").read_text()
    readme = (lifecycle / "README.md").read_text()
    for text in (feature, rollout):
        for token in (WRITER, VERIFIER, "schema 7"):
            assert token in text
    for token in ("ReaderTransport", "native_writer_overprivileged", "native_verifier_scope_unavailable",
                  "integration_native_credential_source_unavailable", "## Domain", "## Behavior", "## Spec",
                  "## Contract", "## Acceptance", "## Visual Evidence", "Text Equivalent"):
        assert token in feature
    for text in (adapter, rollout, readme):
        assert "github-protection-reader.md" in text
    assert "LoadCredentialEncrypted=github-verifier" in rollout and "credential_roles" in rollout
    assert "inert-writer-sentinel" not in feature and WRITER + ".cred" not in feature


FRESH_INTERPRETER = r'''
import os, runpy, subprocess, sys
path, remote = sys.argv[1:3]
sys.argv = [path, *sys.argv[3:]]
entry = runpy.run_path(path)["main"]
original = subprocess.run


def synthetic(argv, *args, **options):
    if argv[:3] == ["gh", "auth", "token"]:
        return subprocess.CompletedProcess(argv, 0, "inert-writer\n", "")
    if argv[:4] == ["git", "ls-remote", "--symref", "origin"]:
        return subprocess.CompletedProcess(argv, 0, "ref: refs/heads/main\tHEAD\n", "")
    if argv[0] == "git" and "fetch" in argv:
        assert options["env"]["GH_TOKEN"] == "inert-writer"
        argv = [remote if arg == "https://github.com/example/test.git" else arg for arg in argv]
    return original(argv, *args, **options)


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise AssertionError(event)
    if event == "subprocess.Popen":
        assert os.path.basename(str(args[0])) == "git" and "push" not in args[1]


subprocess.run = synthetic
sys.addaudithook(offline)
sys.exit(entry())
'''


def test_an_ordinary_github_begin_preflight_starts_in_a_fresh_interpreter(launch) -> None:
    """The legacy draft path reaches its first account lookup before any coordinator package is loaded."""
    helper, fixture, _argv = launch
    remote = helper.git(fixture.repo, "remote", "get-url", "origin").stdout.strip()
    helper.git(fixture.repo, "remote", "set-url", "origin", "https://github.com/example/test.git")
    environment = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTEST_CURRENT_TEST"}}
    result = subprocess.run([sys.executable, "-I", "-B", "-c", FRESH_INTERPRETER, str(SCRIPT), remote,
                             *fixture.launch_argv, "--preflight"],
                            env=environment, text=True, capture_output=True, cwd=fixture.native_task, timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]
    assert json.loads(result.stdout)["launch_digest"]


class LegacySelected(Exception):
    """Raised where the existing account login would be looked up."""


def test_a_retained_credential_selection_never_becomes_the_ambient_login(helper, monkeypatch, tmp_path: Path) -> None:
    """A missing recipe, a valid one without credentials, or a readable earlier schema with its own
    validation error selects the existing account login. A schema 7 document and anything
    unreadable never do."""
    monkeypatch.setattr(helper, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(helper, "integration_lifecycle_owner", lambda: l)

    def legacy(account: str) -> dict[str, str]:
        raise LegacySelected(account)

    monkeypatch.setattr(helper, "github_environment", legacy)
    token = helper.GITHUB_SERVICE_CREDENTIALS.set(None)
    try:
        selected, record = {"coordinator": COORDINATOR}, RECORD

        def native() -> object:
            # The client is produced by a context manager that selects its credential before it yields.
            with helper.integration_native_client(ROOT, selected, record) as client:
                return client

        # No recipe at all, and a valid recipe without credentials: the existing account login.
        with pytest.raises(LegacySelected):
            native()
        legacy_recipe = pilot(tmp_path, schema_version=1)
        del legacy_recipe["credentials"]
        store(tmp_path, legacy_recipe)
        assert helper.integration_pilot_credentials(ROOT) is None
        with pytest.raises(LegacySelected):
            native()
        # A recipe that keeps its credentials is refused when a file is withdrawn...
        withdrawn = pilot(tmp_path)
        store(tmp_path, withdrawn)
        credentials = withdrawn["credentials"]
        assert isinstance(credentials, dict)
        Path(str(credentials["verifier"])).unlink()
        with pytest.raises(RuntimeError, match="^integration_native_credential_source_unavailable$"):
            native()
        # ...when it fails validation for another reason...
        store(tmp_path, pilot(tmp_path, credentials=pilot(tmp_path)["credentials"], unexpected="field"))
        with pytest.raises(RuntimeError, match="^integration_native_credential_source_unavailable$"):
            native()
        # ...and when it cannot be read at all.
        unreadable = l.Custody(tmp_path).directory / "initiative-runtime.json"
        unreadable.chmod(0o400)
        try:
            with pytest.raises(RuntimeError, match="^integration_native_credential_source_unavailable$"):
                native()
        finally:
            unreadable.chmod(0o600)
        # A recipe that is invalid for a reason of its own and carries no credentials is not a selection.
        own = pilot(tmp_path, schema_version=1)
        del own["credentials"]
        own["unexpected"] = "field"
        store(tmp_path, own)
        with pytest.raises(LegacySelected):
            native()
    finally:
        helper.GITHUB_SERVICE_CREDENTIALS.reset(token)


def test_a_schema_seven_document_is_a_retained_selection_without_its_credentials(helper, monkeypatch,
                                                                                tmp_path: Path) -> None:
    """Every reader refuses a schema 7 recipe that lacks only its credentials, before any lookup or role read."""
    monkeypatch.setattr(helper, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(helper, "integration_lifecycle_owner", lambda: l)
    monkeypatch.setattr(subprocess, "run", refuse_ambient)

    def legacy(account: str) -> dict[str, str]:
        raise LegacySelected(account)

    monkeypatch.setattr(helper, "github_environment", legacy)
    stripped = pilot(tmp_path)
    del stripped["credentials"]
    store(tmp_path, stripped)
    with pytest.raises(ValueError, match="^initiative_recipe_invalid$"):
        service.read_recipe(l.Custody(tmp_path))
    selected, record = {"coordinator": COORDINATOR}, RECORD
    for bound in (None, Held()):
        token = helper.GITHUB_SERVICE_CREDENTIALS.set(bound)
        try:
            # Unbound, nothing may be looked up; bound, no role may be read.
            with pytest.raises(RuntimeError, match="^integration_native_credential_source_unavailable$"):
                helper.integration_pilot_credentials(ROOT)
            with pytest.raises(RuntimeError, match="^integration_native_credential_source_unavailable$"):
                with helper.integration_native_client(ROOT, selected, record):
                    pass
            assert bound is None or bound.reads == []
        finally:
            helper.GITHUB_SERVICE_CREDENTIALS.reset(token)


@pytest.mark.parametrize("version", [1, 2, 3, 4, 5, 6])
def test_a_readable_earlier_schema_with_its_own_error_keeps_the_existing_login(helper, monkeypatch,
                                                                              tmp_path: Path, version: int) -> None:
    """An earlier schema that is invalid for a reason of its own and carries no credentials is no selection."""
    monkeypatch.setattr(helper, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(helper, "integration_lifecycle_owner", lambda: l)
    monkeypatch.setattr(subprocess, "run", refuse_ambient)
    token = helper.GITHUB_SERVICE_CREDENTIALS.set(None)
    try:
        broken = pilot(tmp_path, schema_version=version, unexpected="field")
        del broken["credentials"]
        store(tmp_path, broken)
        with pytest.raises(ValueError):
            service.read_recipe(l.Custody(tmp_path))
        assert helper.integration_pilot_credentials(ROOT) is None
    finally:
        helper.GITHUB_SERVICE_CREDENTIALS.reset(token)


def test_a_recipe_that_is_not_an_object_never_becomes_the_ambient_login(helper, monkeypatch, tmp_path: Path) -> None:
    """A recipe that cannot be read as an object may select the pilot, so the selector refuses it."""
    monkeypatch.setattr(helper, "common_git_dir", lambda root: tmp_path)
    monkeypatch.setattr(helper, "integration_lifecycle_owner", lambda: l)
    token = helper.GITHUB_SERVICE_CREDENTIALS.set(None)
    try:
        custody = l.Custody(tmp_path)
        custody.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        custody._write(custody.directory / "initiative-runtime.json", b"[]\n")
        with pytest.raises(ValueError):
            service.read_recipe(custody)
        with pytest.raises(RuntimeError, match="^integration_native_credential_source_unavailable$"):
            helper.integration_pilot_credentials(ROOT)
    finally:
        helper.GITHUB_SERVICE_CREDENTIALS.reset(token)
