"""A consumer controller starts as a transient systemd user service holding two credentials.

The operator's `initiative-auto start` and `resume` never run a consumer controller in their
own process. They read the recipe and the grant, refuse before any effect when the user
service manager cannot run the unit, start one transient user unit with the two encrypted
credential files by path, and relay that unit's output and exit status unchanged. Inside the
unit the controller binds only its credential directory and only two names; the provider
receives that directory's path and never a token; Build and writer children receive neither.
Fixture recipes (schemas 2 to 4) keep their in-process launch.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from test_forgejo_controller_consumer import (  # noqa: E402
    FIXTURE_ENV, TOKENS, consumer_block, credentials, fixture_document, managed, provider_environment, recipe_document,
    relax, server_files, service_directory, service_root)
from test_initiative_local_launch import launch  # noqa: E402
from test_integration_forgejo_merge import Fixture  # noqa: E402
from integration_coordinator import core, gitproof, initiative_authority as authority  # noqa: E402
from integration_coordinator import initiative_controller as controller  # noqa: E402
from integration_coordinator import initiative_forgejo as auto, initiative_forgejo_bridge as bridge_module  # noqa: E402
from integration_coordinator import initiative_service, lifecycle  # noqa: E402


SCRIPT = ROOT / "dot_local/bin/executable_dbsctrctl"
FEEDBACK = ROOT / "private_dot_config/dotfiles-ai/continuous_validation/feedback.py"
LOCATORS = ("CREDENTIALS_DIRECTORY", "DBSCTR_CREDENTIALS_DIRECTORY")
SYSTEMCTL = "/usr/bin/systemctl"
SYSTEMD_RUN = "/usr/bin/systemd-run"
PROBE = [SYSTEMCTL, "--user", "--no-pager", "--no-ask-password", "show", "--property=Version", "--value"]
HEAD = [SYSTEMD_RUN, "--user", "--quiet", "--collect", "--wait", "--pipe"]
GRANT = "a" * 64
INCOMPLETE = "dbsctrctl: managed Initiative consumer service did not complete\n"
DIRECTORY_INVALID = "^initiative_forgejo_credential_directory_invalid$"


def refuse(reason):
    return pytest.raises(RuntimeError, match="^managed Initiative consumer " + reason + "$")


def unit_status(action, *arguments):
    """A CLI action that starts a unit ends this process with the unit's own exit status."""
    with pytest.raises(SystemExit) as stopped:
        action(*arguments)
    return stopped.value.code


@pytest.fixture
def helper():
    loader = importlib.machinery.SourceFileLoader("consumer_service_helper", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def systemd(monkeypatch):
    """Answer like the user service manager and like the started unit; record exactly what was run."""
    calls, real, answer = [], subprocess.run, {SYSTEMCTL: 0, SYSTEMD_RUN: 0}

    def run(argv, *args, **kwargs):
        if not argv or argv[0] not in answer:
            return real(argv, *args, **kwargs)
        calls.append((argv, kwargs))
        outcome = answer[argv[0]]
        if isinstance(outcome, BaseException):
            raise outcome
        return SimpleNamespace(returncode=outcome)

    monkeypatch.setattr(subprocess, "run", run)
    return SimpleNamespace(calls=calls, answer=answer,
                           launched=lambda: [argv for argv, _ in calls if argv[0] == SYSTEMD_RUN])


@pytest.fixture
def provider(monkeypatch):
    """Record the environment of every provider child; answer each call with an unbound reply."""
    environments = []
    real = subprocess.run

    def run(argv, *args, **kwargs):
        if not argv[-1].endswith("provider.py"):
            return real(argv, *args, **kwargs)
        environments.append(dict(kwargs["env"]))
        kwargs["stdout"].write(lifecycle.canonical(
            {"schema_version": 1, "fixture_digest": json.loads(kwargs["input"])["fixture_digest"], "result": None}))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(bridge_module.subprocess, "run", run)
    return environments


def write_recipe(runtime, document):
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", lifecycle.canonical(document))


@pytest.fixture
def consumer(launch, monkeypatch, tmp_path, credentials):
    """An enrolled consumer repository whose recipe, credential files and provider program all exist."""
    helper, fixture, _ = launch
    name, program = managed(monkeypatch, tmp_path)
    block = consumer_block(Fixture(), credentials, provider_program=name,
                           bridge_digest=hashlib.sha256(program).hexdigest())
    runtime = helper.ManagedInitiativeRuntime(fixture.native_task)
    write_recipe(runtime, recipe_document(tmp_path, block, credential_source="systemd"))
    return SimpleNamespace(helper=helper, fixture=fixture, runtime=runtime, paths=credentials)


def store_grant(helper, fixture, custody, *, seconds, before=60):
    """One retained grant approved `before` seconds and expiring `seconds` after one whole-second clock."""
    snapshot = helper.initiative_committed_snapshot(fixture.repo, "docs/initiatives/test/MANIFEST.json", ("slice-a",))
    clock = datetime.now(timezone.utc).replace(microsecond=0)
    binding = {"repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"},
               "root_oid": "1" * 40, "target_ref": "refs/heads/main", "policy_digest": "a" * 64,
               "enrollment_digest": "b" * 64, "controller_digest": "c" * 64, "writer_digest": "d" * 64,
               "qualification_digest": "e" * 64}
    proposal = authority.grant_proposal(
        snapshot, binding=binding, operator_id="owner",
        approved_at=(clock - timedelta(seconds=before)).isoformat(),
        expires_at=(clock + timedelta(seconds=seconds)).isoformat(),
        allowed_operations=("launch",), repair_limit=0)
    grant = authority.store_grant(custody, snapshot, proposal, expected_approval_digest=lifecycle.digest(proposal))
    return grant, clock


def freeze(monkeypatch, moment, offset=5):
    now = moment.timestamp() + offset
    monkeypatch.setattr(time, "time", lambda: now)
    return datetime.fromtimestamp(now, timezone.utc)


def option(argv, prefix):
    (item,) = [item for item in argv if item.startswith(prefix)]
    return item.removeprefix(prefix)


def custody_names(custody):
    return sorted(str(path) for path in custody.directory.rglob("*"))


# The service credential directory: only this directory, only the two names, a token only when needed.


def test_the_directory_binds_exactly_two_names_without_reading_a_token(service_directory):
    (service_directory / "forgejo-ci").chmod(0o600)
    (service_directory / "forgejo-ci").write_bytes(b"\x00 not a token \xff")
    (service_directory / "forgejo-ci").chmod(0o400)
    opened = []
    real = os.open

    def open_(path, *args, **kwargs):
        opened.append(str(path))
        return real(path, *args, **kwargs)

    with pytest.MonkeyPatch.context() as scoped:
        scoped.setattr(auto.os, "open", open_)
        directory = auto.CredentialDirectory(str(service_directory))

    assert directory.path == service_directory and directory.names == ("forgejo-ci", "forgejo-operator")
    assert opened == [str(service_directory)]  # the directory itself: neither token was opened


def test_a_token_is_read_once_when_needed_and_then_kept_in_memory(service_directory):
    directory = auto.CredentialDirectory(str(service_directory))

    assert directory.token("forgejo-operator") == "not-a-token-operator"
    service_directory.chmod(0o700)  # the file changes behind the bound directory
    (service_directory / "forgejo-operator").chmod(0o600)
    (service_directory / "forgejo-operator").write_text("rotated-after-the-first-read")
    (service_directory / "forgejo-operator").chmod(0o400)
    service_directory.chmod(0o500)

    assert directory.token("forgejo-operator") == "not-a-token-operator"
    assert directory.token("forgejo-ci") == "not-a-token-ci"
    assert str(directory) == repr(directory) and str(service_directory) not in repr(directory)
    assert all(token not in repr(directory) for token in TOKENS.values())


@pytest.mark.parametrize("name", ["forgejo-admin", "dbsctr-forgejo", "forgejo-operator/", "", "OPERATOR", "../forgejo-ci"])
def test_only_the_two_names_may_be_read(service_directory, name):
    with pytest.raises(ValueError, match="^initiative_forgejo_credential_name_invalid$"):
        auto.CredentialDirectory(str(service_directory)).token(name)


def fill(directory):
    """Two private token files in a directory that is still writable; the caller closes the directory."""
    for name, token in TOKENS.items():
        (directory / name).write_text(token + "\n")
        (directory / name).chmod(0o400)


@pytest.mark.parametrize("problem", [
    "extra", "missing_operator", "missing_ci", "renamed", "mode_700", "mode_755", "root_group_writable",
    "outside_root", "not_a_directory", "symlink", "relative", "parent_reference", "not_a_unit",
])
def test_the_directory_is_the_private_service_manager_directory_holding_exactly_the_two_names(
        service_root, service_directory, problem):
    path = service_directory
    if problem == "extra":
        path.chmod(0o700)
        (path / "forgejo-admin").write_text("not-a-token\n")
        (path / "forgejo-admin").chmod(0o400)
        path.chmod(0o500)
    elif problem in {"missing_operator", "missing_ci", "renamed"}:
        path.chmod(0o700)
        name = "forgejo-operator" if problem == "missing_operator" else "forgejo-ci"
        if problem == "renamed":
            (path / name).rename(path / "forgejo-status")
        else:
            (path / name).unlink()
        path.chmod(0o500)
    elif problem == "mode_700":
        path.chmod(0o700)
    elif problem == "mode_755":
        path.chmod(0o755)
    elif problem == "root_group_writable":
        service_root.chmod(0o775)
    elif problem == "outside_root":
        path = service_root.parent / "dbsctr-initiative-outside.service"
        path.mkdir(mode=0o700)
        fill(path)
        path.chmod(0o500)
    elif problem == "not_a_directory":
        path = service_root / "dbsctr-initiative-file.service"
        path.write_text("PRIVATE_PATH_SENTINEL")
    elif problem == "symlink":
        path = service_root / "dbsctr-initiative-link.service"
        path.symlink_to(service_directory, target_is_directory=True)
    elif problem == "relative":
        path = "dbsctr-initiative-relative.service"
    elif problem == "parent_reference":
        path = str(service_directory.parent / ".." / service_directory.parent.name / service_directory.name)
    else:
        path = service_root / "dbsctr-initiative-not-a-unit"
        path.mkdir(mode=0o500)

    with pytest.raises(ValueError, match=DIRECTORY_INVALID) as refused:
        auto.CredentialDirectory(str(path))
    assert str(refused.value) == "initiative_forgejo_credential_directory_invalid"


@pytest.mark.parametrize("problem", [
    "symlink", "hardlink", "mode_600", "mode_440", "empty", "too_long", "control", "not_utf8", "leading_space",
    "trailing_space", "two_lines", "directory", "foreign_owner",
])
def test_a_token_is_a_private_printable_value_of_one_line(service_directory, tmp_path, monkeypatch, problem):
    path = service_directory / "forgejo-operator"
    content = {"mode_600": b"not-a-token", "mode_440": b"not-a-token", "empty": b"", "too_long": b"t" * 4097,
               "control": b"not-a-token\x07", "not_utf8": b"not-a-token\xff", "leading_space": b" not-a-token",
               "trailing_space": b"not-a-token ", "two_lines": b"not-a-token\nnot-a-token\n",
               "foreign_owner": b"not-a-token"}
    outside = tmp_path / "PRIVATE_PATH_SENTINEL"
    service_directory.chmod(0o700)
    path.chmod(0o600)
    if problem == "symlink":
        outside.write_text("not-a-token-operator")
        path.unlink()
        path.symlink_to(outside)  # the directory still lists exactly the two names
    elif problem == "hardlink":
        os.link(path, outside)  # a second link outside the directory
    elif problem == "directory":
        path.unlink()
        path.mkdir(mode=0o400)
    else:
        path.write_bytes(content[problem])
        path.chmod({"mode_600": 0o600, "mode_440": 0o440}.get(problem, 0o400))
    service_directory.chmod(0o500)
    directory = auto.CredentialDirectory(str(service_directory))
    if problem == "foreign_owner":
        uid = os.getuid()
        monkeypatch.setattr(auto.os, "getuid", lambda: uid + 1)

    with pytest.raises(ValueError, match="^initiative_forgejo_credential_unavailable$") as refused:
        directory.token("forgejo-operator")
    assert str(refused.value) == "initiative_forgejo_credential_unavailable"


@pytest.mark.parametrize("trailing", ["", "\n", "\r\n"])
def test_one_trailing_line_end_is_not_part_of_the_token(service_directory, trailing):
    service_directory.chmod(0o700)
    (service_directory / "forgejo-ci").chmod(0o600)
    (service_directory / "forgejo-ci").write_text("not-a-token-ci" + trailing)
    (service_directory / "forgejo-ci").chmod(0o400)
    service_directory.chmod(0o500)

    assert auto.CredentialDirectory(str(service_directory)).token("forgejo-ci") == "not-a-token-ci"


@pytest.mark.parametrize("variable", LOCATORS)
def test_the_directory_is_found_from_either_variable_and_never_from_an_unbound_path(service_directory, monkeypatch, variable):
    monkeypatch.setenv(variable, str(service_directory))
    assert auto.credential_directory(variable).path == service_directory

    monkeypatch.delenv(variable)
    with pytest.raises(ValueError, match=DIRECTORY_INVALID):
        auto.credential_directory(variable)
    monkeypatch.setenv(variable, str(service_directory) + "/../" + service_directory.name)
    with pytest.raises(ValueError, match=DIRECTORY_INVALID):
        auto.credential_directory(variable)


def test_the_package_never_decrypts():
    assert "subprocess" not in vars(auto)
    source = Path(auto.__file__).read_text()
    assert "import subprocess" not in source and "systemd-creds" not in source


# The transient user service.


def test_the_vector_is_one_collected_waited_piped_user_unit_with_two_encrypted_credentials(helper, credentials):
    environment = {"PATH": "/usr/bin:/bin", "HOME": "/home/nobody", "GITHUB_TOKEN": "not-a-token",
                   "DBSCTR_WORKTREE_ROOT": "/w/t", "LANG": "C",
                   **{key: "/run/user/1000/credentials/x.service" for key in LOCATORS}}

    arguments = helper.consumer_service_arguments(
        "dbsctr-initiative-" + GRANT + ".service", 3600,
        ((auto.OPERATOR_CREDENTIAL, credentials["operator"]), (auto.CI_CREDENTIAL, credentials["ci"])),
        ["/usr/bin/python3", "-I", "-B", "/home/nobody/bin/dbsctrctl", "initiative-auto", "resume", GRANT],
        environment=environment, working_directory="/repo")

    assert arguments == [
        *HEAD,
        "--unit=dbsctr-initiative-" + GRANT + ".service",
        "--working-directory=/repo",
        "--property=RuntimeMaxSec=3600",
        "--property=LoadCredentialEncrypted=forgejo-operator:" + credentials["operator"],
        "--property=LoadCredentialEncrypted=forgejo-ci:" + credentials["ci"],
        "--setenv=PATH=/usr/bin:/bin", "--setenv=HOME=/home/nobody", "--setenv=LANG=C", "--setenv=DBSCTR_WORKTREE_ROOT=/w/t",
        "/usr/bin/python3", "-I", "-B", "/home/nobody/bin/dbsctrctl", "initiative-auto", "resume", GRANT,
    ]
    passed = {item.removeprefix("--setenv=").partition("=")[0] for item in arguments if item.startswith("--setenv=")}
    assert passed <= set(helper.CONSUMER_SERVICE_VARIABLES) and passed.isdisjoint(LOCATORS)
    assert not any("systemd-creds" in item or "decrypt" in item.lower() for item in arguments)


def test_resume_replays_the_exact_action_in_a_unit_named_by_the_grant_and_returns_its_status(
        consumer, systemd, monkeypatch, capfd):
    helper, fixture, paths = consumer.helper, consumer.fixture, consumer.paths
    grant, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    freeze(monkeypatch, clock)
    systemd.answer[SYSTEMD_RUN] = 7
    monkeypatch.chdir(fixture.native_task)
    monkeypatch.setenv("DBSCTR_CREDENTIALS_DIRECTORY", "/must/not/be/passed/into/the/unit.service")

    def resume(*extra):
        return unit_status(helper.command_initiative_auto,
                           helper.parser().parse_args(["initiative-auto", "resume", grant, *extra]))

    assert resume("--wakeup", "--watch") == 7
    (probe, probe_options), (launch, launch_options) = systemd.calls
    assert probe == PROBE and probe_options == {"capture_output": True, "check": False, "timeout": 10}
    assert launch == [
        *HEAD, "--unit=dbsctr-initiative-" + grant + ".service",
        "--working-directory=" + str(fixture.native_task.resolve()),
        "--property=RuntimeMaxSec=3595",
        "--property=LoadCredentialEncrypted=forgejo-operator:" + paths["operator"],
        "--property=LoadCredentialEncrypted=forgejo-ci:" + paths["ci"],
        *("--setenv=" + name + "=" + os.environ[name] for name in helper.CONSUMER_SERVICE_VARIABLES if name in os.environ),
        str(Path(helper.sys.executable).resolve()), "-I", "-B", str(SCRIPT.resolve()),
        "initiative-auto", "resume", grant, "--wakeup", "--watch",
    ]
    # The operator's terminal is the unit's terminal: nothing is captured, replaced or added.
    assert launch_options == {"check": False}
    assert capfd.readouterr() == ("", INCOMPLETE)


def test_start_replays_the_reviewed_action_in_a_unit_named_by_its_scope_and_relays_a_clean_run(
        consumer, systemd, monkeypatch, capfd):
    helper, fixture, paths = consumer.helper, consumer.fixture, consumer.paths
    moment = datetime.now(timezone.utc).replace(microsecond=0)
    freeze(monkeypatch, moment)
    expires = (moment + timedelta(hours=2)).isoformat()

    def start(*extra, selection="slice-a"):
        return unit_status(helper.command_initiative_auto, helper.parser().parse_args(
            ["initiative-auto", "start", "--slice", selection, "--expires-at", expires, "--repair", "none", *extra]))

    assert start("--preview") == 0
    (launch, options), = [call for call in systemd.calls if call[0][0] == SYSTEMD_RUN]
    unit = option(launch, "--unit=")
    assert re.fullmatch(r"dbsctr-initiative-start-[0-9a-f]{16}\.service", unit)
    assert launch == [
        *HEAD, "--unit=" + unit, "--working-directory=" + str(Path(os.getcwd())),
        "--property=RuntimeMaxSec=7195",
        "--property=LoadCredentialEncrypted=forgejo-operator:" + paths["operator"],
        "--property=LoadCredentialEncrypted=forgejo-ci:" + paths["ci"],
        *("--setenv=" + name + "=" + os.environ[name] for name in helper.CONSUMER_SERVICE_VARIABLES if name in os.environ),
        str(Path(helper.sys.executable).resolve()), "-I", "-B", str(SCRIPT.resolve()),
        "initiative-auto", "start", "--slice", "slice-a", "--expires-at", expires, "--repair", "none", "--preview",
    ]
    assert options == {"check": False} and capfd.readouterr() == ("", "")

    assert start() == 0 and option(systemd.launched()[-1], "--unit=") == unit  # the same scope is the same unit
    assert start(selection="slice-b") == 0
    assert option(systemd.launched()[-1], "--unit=") != unit  # another scope is another unit


def test_the_cli_returns_the_unit_status(consumer, systemd, monkeypatch):
    helper, fixture = consumer.helper, consumer.fixture
    grant, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    freeze(monkeypatch, clock)
    systemd.answer[SYSTEMD_RUN] = 7
    monkeypatch.setattr(helper.sys, "argv", ["dbsctrctl", "initiative-auto", "resume", grant])

    assert unit_status(helper.main) == 7


@pytest.mark.parametrize("status,expected", [(0, 0), (1, 1), (7, 7), (243, 243), (255, 255), (-15, 1), (256, 1)])
def test_the_unit_status_is_returned_with_one_bounded_line_unless_it_ran_clean(
        consumer, systemd, monkeypatch, capfd, status, expected):
    helper, fixture = consumer.helper, consumer.fixture
    grant, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    freeze(monkeypatch, clock)
    systemd.answer[SYSTEMD_RUN] = status

    code = unit_status(helper.command_initiative_auto,
                       helper.parser().parse_args(["initiative-auto", "resume", grant]))

    assert code == expected
    assert capfd.readouterr() == ("", "" if status == 0 else INCOMPLETE)


@pytest.mark.parametrize("outcome", [1, FileNotFoundError("PRIVATE_PATH_SENTINEL"), subprocess.TimeoutExpired(SYSTEMCTL, 10)])
def test_start_refuses_with_no_effect_when_the_user_manager_cannot_run_transient_units(
        consumer, systemd, monkeypatch, capfd, outcome):
    helper, fixture = consumer.helper, consumer.fixture
    grant, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    frozen = freeze(monkeypatch, clock)
    systemd.answer[SYSTEMCTL] = outcome
    before = custody_names(consumer.runtime.custody)

    for argv in (["initiative-auto", "resume", grant],
                 ["initiative-auto", "start", "--slice", "slice-a", "--expires-at", (frozen + timedelta(hours=1)).isoformat()]):
        with refuse("service manager is unavailable"):
            helper.command_initiative_auto(helper.parser().parse_args(argv))
    assert [argv for argv, _ in systemd.calls] == [PROBE, PROBE]  # only the read-only probe ran
    assert custody_names(consumer.runtime.custody) == before
    assert capfd.readouterr() == ("", "")
    assert helper.FORGEJO_SYSTEMD_LOCATOR.get() is None


def test_start_refuses_when_systemd_run_itself_fails(consumer, systemd, monkeypatch, capfd):
    helper, fixture = consumer.helper, consumer.fixture
    grant, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    freeze(monkeypatch, clock)
    systemd.answer[SYSTEMD_RUN] = FileNotFoundError(SYSTEMD_RUN)

    assert unit_status(helper.command_initiative_auto,
                       helper.parser().parse_args(["initiative-auto", "resume", grant])) == 1
    assert capfd.readouterr() == ("", INCOMPLETE) and len(systemd.calls) == 2


@pytest.mark.parametrize("platform", ["darwin", "win32"])
def test_a_consumer_controller_needs_a_linux_user_service_manager(consumer, systemd, monkeypatch, platform):
    helper, fixture = consumer.helper, consumer.fixture
    grant, _ = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    monkeypatch.setattr(helper.sys, "platform", platform)

    with refuse("service requires a Linux user service manager"):
        helper.command_initiative_auto(helper.parser().parse_args(["initiative-auto", "resume", grant]))
    assert systemd.calls == []


def test_an_expired_unknown_or_malformed_grant_refuses_before_any_launch(consumer, systemd, monkeypatch):
    helper, fixture = consumer.helper, consumer.fixture
    expired, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=-60, before=3600)
    frozen = freeze(monkeypatch, clock)

    for grant, reason in ((expired, "grant is inactive"), ("b" * 64, "grant is unavailable"),
                          ("not-a-digest", "grant is unavailable")):
        with refuse(reason):
            helper.command_initiative_auto(helper.parser().parse_args(["initiative-auto", "resume", grant]))
    for expires in ((frozen - timedelta(seconds=3600)).isoformat(), "not-a-time",
                    (frozen + timedelta(hours=1)).isoformat().replace("+00:00", "+01:00")):
        with refuse("approval expiry is invalid"):
            helper.command_initiative_auto(helper.parser().parse_args(
                ["initiative-auto", "start", "--slice", "slice-a", "--expires-at", expires]))
    assert systemd.calls == []


@pytest.mark.parametrize("offset,expected", [(5, 3595), (5.2, 3595), (5.999, 3595), (0.001, 3600), (3599.999, 1)])
def test_runtime_max_seconds_is_the_whole_seconds_until_the_grant_expires(consumer, systemd, monkeypatch, offset, expected):
    helper, fixture = consumer.helper, consumer.fixture
    grant, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    freeze(monkeypatch, clock, offset)

    unit_status(helper.command_initiative_auto, helper.parser().parse_args(["initiative-auto", "resume", grant]))

    launch, = systemd.launched()
    assert option(launch, "--property=RuntimeMaxSec=") == str(expected)


# Composition: outside its service a consumer is only launched; inside it binds its directory.


def test_outside_its_service_a_consumer_recipe_is_never_composed_in_this_process(consumer, systemd, monkeypatch):
    helper, fixture, paths = consumer.helper, consumer.fixture, consumer.paths
    monkeypatch.delenv("CREDENTIALS_DIRECTORY", raising=False)

    service, identity = helper.initiative_managed_service(fixture.native_task)

    assert isinstance(service, helper.ConsumerServiceLaunch)
    assert service.runtime is identity.__self__ and service.runtime.credentials is None
    assert service.recipe.consumer.credentials == auto.Credentials(paths["operator"], paths["ci"])
    assert systemd.calls == []


def inside(helper, monkeypatch, directory):
    """This process stands in for the controller running inside its transient user service."""
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(directory))
    monkeypatch.setattr(helper, "_forgejo_systemd_directory", lambda: directory)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda _root: "auto")
    monkeypatch.setattr(helper, "require_repository_home", lambda *_args: None)


def test_inside_its_service_the_controller_binds_its_directory_and_gives_the_provider_only_its_path(
        consumer, systemd, provider, monkeypatch, service_directory):
    helper, fixture = consumer.helper, consumer.fixture
    inside(helper, monkeypatch, service_directory)

    service, identity = helper.initiative_managed_service(fixture.native_task)

    assert type(service) is initiative_service.InitiativeService and not hasattr(service, "service_launch")
    bridge = service.provider.ports
    assert isinstance(bridge.credentials_directory, auto.CredentialDirectory)
    assert bridge.credentials_directory.path == service_directory
    assert bridge.credentials_directory.names == ("forgejo-ci", "forgejo-operator")
    assert bridge.environment == provider_environment(service_directory)
    runtime = identity.__self__
    assert runtime.credentials.path == service_directory and provider == []
    with pytest.raises(core.Conflict, match="^initiative_forgejo_native_enrollment_changed$"):
        runtime._forgejo_enrollment(runtime.recipe().forgejo)
    (environment,) = provider
    assert environment == provider_environment(service_directory)
    assert all(token not in json.dumps(environment) for token in TOKENS.values())


def test_inside_its_service_a_directory_without_exactly_the_two_names_refuses_before_any_work(
        consumer, systemd, provider, monkeypatch, tmp_path, request):
    helper, fixture = consumer.helper, consumer.fixture
    request.addfinalizer(lambda: relax(tmp_path))
    root = tmp_path / "run" / "credentials"
    root.parent.mkdir(mode=0o700)
    root.mkdir(mode=0o755)
    directory = root / "dbsctr-initiative-incomplete.service"
    directory.mkdir(mode=0o700)
    (directory / "forgejo-operator").write_text("not-a-token-operator\n")
    (directory / "forgejo-operator").chmod(0o400)
    directory.chmod(0o500)
    monkeypatch.setattr(auto, "credential_root", lambda: root)
    inside(helper, monkeypatch, directory)

    with refuse("credentials are unavailable"):
        helper.initiative_managed_service(fixture.native_task)
    assert systemd.calls == [] and provider == []


def test_a_credential_directory_in_the_callers_environment_is_never_a_launch(consumer, systemd, monkeypatch):
    """A shell that was itself given some credential directory is bound like a service, not trusted as one."""
    helper, fixture = consumer.helper, consumer.fixture
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", "/run/user/1000/credentials/another.service")

    with refuse("credentials are unavailable"):
        helper.command_initiative_auto(helper.parser().parse_args(["initiative-auto", "resume", GRANT]))
    assert systemd.calls == []


def test_the_cli_launches_a_consumer_and_never_composes_it_outside_the_service(consumer, systemd, monkeypatch):
    helper, fixture = consumer.helper, consumer.fixture
    grant, clock = store_grant(helper, fixture, consumer.runtime.custody, seconds=3600)
    freeze(monkeypatch, clock)
    composed = []
    monkeypatch.setattr(initiative_service.InitiativeService, "resume",
                        lambda self, grant_id, **options: composed.append(grant_id) or controller.Report("held"))

    assert unit_status(helper.command_initiative_auto,
                       helper.parser().parse_args(["initiative-auto", "resume", grant])) == 0

    assert composed == [] and len(systemd.launched()) == 1


# Fixture recipes keep their in-process launch.


@pytest.mark.parametrize("version", [2, 3, 4])
@pytest.mark.parametrize("located", [False, True])
def test_fixture_recipes_keep_their_in_process_composition_and_three_variable_provider(
        launch, systemd, provider, monkeypatch, tmp_path, capsys, version, located):
    helper, fixture, _ = launch
    runtime = helper.ManagedInitiativeRuntime(fixture.native_task)
    write_recipe(runtime, recipe_document(tmp_path, fixture_document(Fixture()), version))
    if located:  # another service's credential directory is bound: still no consumer launch
        monkeypatch.setenv("CREDENTIALS_DIRECTORY", "/run/user/1000/credentials/another.service")
    monkeypatch.setattr(initiative_service.InitiativeService, "resume",
                        lambda self, grant_id, **options: controller.Report("held", "slice-a", GRANT, None))

    service, identity = helper.initiative_managed_service(fixture.native_task)

    assert type(service) is initiative_service.InitiativeService and not hasattr(service, "service_launch")
    bridge = service.provider.ports
    assert type(bridge.fixture) is auto.Fixture and bridge.credentials_directory is None
    assert bridge.environment == FIXTURE_ENV and identity.__self__.credentials is None
    assert helper.command_initiative_auto(helper.parser().parse_args(["initiative-auto", "resume", GRANT])) is None
    assert '"state": "held"' in capsys.readouterr().out and systemd.calls == [] and provider == []


# Every child environment the controller builds.


def test_the_managed_entrypoint_keeps_both_locators_out_of_every_child_environment(helper, monkeypatch, tmp_path):
    repository = tmp_path / "repository"
    repository.mkdir()
    subprocess.run(["git", "init", "-q", str(repository)], check=True)
    sentinel = str(tmp_path / "credentials.service")
    for key in LOCATORS:
        monkeypatch.setenv(key, sentinel)
        monkeypatch.setitem(helper.GIT_REPOSITORY_ENV, key, sentinel)
        monkeypatch.setitem(helper.INSPECT_ENV, key, sentinel)
    seen, built = [], {}
    real = subprocess.run

    def record(argv, *args, **kwargs):
        if argv[0] == "gh":
            return SimpleNamespace(returncode=0, stdout="INERT_GH_TOKEN\n", stderr="")
        environment = kwargs.get("env") or os.environ
        seen.append(environment)
        return real(argv, *args, **kwargs)

    def scrubbed(environment):
        assert environment is not None and all(key not in environment for key in LOCATORS)
        assert all(sentinel not in str(value) for value in environment.values())

    monkeypatch.setattr(subprocess, "run", record)
    monkeypatch.chdir(repository)

    with helper._forgejo_systemd_scope():
        assert helper.FORGEJO_SYSTEMD_LOCATOR.get() == sentinel
        for environment in (os.environ, helper.GIT_REPOSITORY_ENV, helper.INSPECT_ENV):
            scrubbed(environment)
        assert helper.root_dir() == repository  # a child inheriting the whole environment
        helper.git(repository, "rev-parse", "--show-toplevel")
        helper.git_read(repository, "rev-parse", "--show-toplevel")
        helper.inspect_git(repository, "rev-parse", "--show-toplevel")
        helper.inspect_git_bytes(repository, "rev-parse", "--show-toplevel")
        scrubbed(helper.github_environment("fixture-account"))
        with helper.local_completion_git_context():
            helper.git(repository, "rev-parse", "--show-toplevel")
            scrubbed(helper.LOCAL_COMPLETION_GIT.get())
        built["forgejo"] = helper._forgejo_environment()
        # Real children: one inheriting the whole environment, and the controller's own Git child.
        built["inherited"] = real([sys.executable, "-I", "-c",
                                   "import json, os, sys; sys.stdout.write(json.dumps(dict(os.environ)))"],
                                  capture_output=True, text=True, check=True).stdout
        built["git"] = real(["git", "-c", "alias.environment=!env", "environment"], cwd=repository,
                            env=helper.GIT_REPOSITORY_ENV, capture_output=True, text=True, check=True).stdout

    assert len(seen) == 6
    scrubbed(json.loads(built["inherited"]))
    scrubbed(built["forgejo"])
    assert all(key + "=" not in built["git"] for key in LOCATORS) and sentinel not in built["git"]
    assert helper.FORGEJO_SYSTEMD_LOCATOR.get() is None
    for environment in (os.environ, helper.GIT_REPOSITORY_ENV, helper.INSPECT_ENV):
        assert [environment[key] for key in LOCATORS] == [sentinel, sentinel]


def test_package_git_children_get_a_closed_environment_without_locators(tmp_path, monkeypatch):
    for key in LOCATORS:
        monkeypatch.setenv(key, "/run/user/1000/credentials/x.service")
    seen = []

    def run(argv, **kwargs):
        seen.append(kwargs["env"])
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(gitproof.subprocess, "run", run)

    assert gitproof.GitObjects(tmp_path).read("rev-parse", "--verify", "HEAD") == ""

    (environment,) = seen
    assert set(environment) == {"PATH", "TMPDIR", "LANG"} & set(os.environ) | {
        "LC_ALL", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_NO_REPLACE_OBJECTS", "GIT_OPTIONAL_LOCKS",
        "GIT_TERMINAL_PROMPT", "GIT_ATTR_NOSYSTEM"}
    assert all("/credentials/" not in value for value in environment.values())


def test_opencode_transport_children_copy_the_scrubbed_environment(helper, monkeypatch, tmp_path):
    feedback = runpy.run_path(str(FEEDBACK))
    namespace = feedback["_opencode_service"].__globals__
    endpoint = "http://127.0.0.1:8400"
    replies = iter([SimpleNamespace(stdout=endpoint + "\n", returncode=0),
                    SimpleNamespace(stdout=str(tmp_path / "state") + "\n", returncode=0),
                    SimpleNamespace(stdout=json.dumps({"version": "2.3.2", "pid": 1}), returncode=0)])
    seen = []
    monkeypatch.setitem(namespace, "_service_directory", lambda path: path)
    monkeypatch.setitem(namespace, "_read", lambda path: {"url": endpoint, "pid": 1, "password": "not-a-token"})
    monkeypatch.setitem(namespace, "run_command", lambda argv, **kwargs: (seen.append(kwargs.get("env")), next(replies))[1])
    for key in LOCATORS:
        monkeypatch.setenv(key, "/run/user/1000/credentials/x.service")

    with helper._forgejo_systemd_scope():
        connection = feedback["_opencode_service"](tmp_path)

    assert connection["endpoint"] == endpoint and connection["environment"]["OPENCODE_PASSWORD"] == "not-a-token"
    assert seen[:2] == [None, None]  # the first two children inherit the controller's scrubbed environment
    (copied,) = [item for item in seen if item is not None]
    assert all(key not in copied for key in LOCATORS) and all(key not in connection["environment"] for key in LOCATORS)


# A real transient user service on this Linux host.


def requires_user_services(helper):
    if sys.platform != "linux":
        pytest.skip("transient user services are a systemd facility on Linux")
    for tool in ("/usr/bin/systemd-creds", SYSTEMCTL, SYSTEMD_RUN):
        if not os.access(tool, os.X_OK):
            pytest.skip(tool + " is not installed")
    if not helper.user_service_manager_available():
        pytest.skip("the systemd user manager is not reachable from this session")


def encrypted_credentials(directory):
    """Two inert credentials enrolled the way an operator enrolls them: user-scoped, owner-only files.

    Keyed by the recipe's roles; encrypted under the service's credential IDs.
    """
    paths = {}
    for role, name in (("operator", "forgejo-operator"), ("ci", "forgejo-ci")):
        path = directory / (name + ".credential")
        try:
            subprocess.run(["systemd-creds", "encrypt", "--user", "--name=" + name, "-", str(path)],
                           input=b"not-a-token-" + name.encode(), check=True, capture_output=True, timeout=30)
        except (subprocess.CalledProcessError, OSError) as error:  # A reachable manager is not enough:
            pytest.skip("user-scoped credential encryption is unavailable on this host (exit %s)" % (getattr(error, "returncode", None),))
        path.chmod(0o600)
        paths[role] = str(path)
    return paths


PROBE_PROGRAM = r'''
import json, os, stat, subprocess, sys
from pathlib import Path
locator = os.environ["CREDENTIALS_DIRECTORY"]
directory = Path(locator)
child = subprocess.run([sys.executable, "-I", "-c", "import json, os, sys; sys.stdout.write(json.dumps(dict(os.environ)))"],
    env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "PYTHONIOENCODING": "utf-8"},
    capture_output=True, text=True, check=True)
environment = json.loads(child.stdout)
names = sorted(os.listdir(directory))
json.dump({"locator": locator, "names": names, "directory_mode": oct(stat.S_IMODE(directory.lstat().st_mode)),
           "modes": {name: oct(stat.S_IMODE((directory / name).lstat().st_mode)) for name in names},
           "child_keys": sorted(environment), "child_sees_locator": locator in environment.values(),
           "service_locator_keys": sorted(k for k in os.environ if "CREDENTIAL" in k)}, sys.stdout)
'''


def test_a_real_transient_user_service_holds_exactly_the_two_names_and_a_scrubbed_child_sees_neither(helper, tmp_path, capfd):
    requires_user_services(helper)
    import uuid

    paths = encrypted_credentials(tmp_path)
    program = tmp_path / "probe.py"
    program.write_text(PROBE_PROGRAM)
    unit = "dbsctr-initiative-test-" + uuid.uuid4().hex[:16] + ".service"

    arguments = helper.consumer_service_arguments(
        unit, 60, ((auto.OPERATOR_CREDENTIAL, paths["operator"]), (auto.CI_CREDENTIAL, paths["ci"])),
        [helper.sys.executable, "-I", "-B", str(program)], environment={"PATH": "/usr/bin:/bin"},
        working_directory=str(tmp_path))

    assert helper.run_transient_service(arguments) == 0
    captured = capfd.readouterr()
    report = json.loads(captured.out)
    assert captured.err == ""
    assert report["locator"] == f"/run/user/{os.getuid()}/credentials/{unit}"
    assert report["names"] == ["forgejo-ci", "forgejo-operator"] and report["directory_mode"] == "0o500"
    assert report["modes"] == {"forgejo-ci": "0o400", "forgejo-operator": "0o400"}
    assert report["child_keys"] == ["LC_ALL", "PATH", "PYTHONIOENCODING"] and report["child_sees_locator"] is False
    assert report["service_locator_keys"] == ["CREDENTIALS_DIRECTORY"]
    assert "not-a-token" not in captured.out + captured.err


def test_the_real_cli_runs_the_real_helper_inside_a_unit_holding_the_two_decrypted_credentials(launch, tmp_path, capfd, monkeypatch):
    """No stand-in: the operator's command starts this checkout's helper in a real unit."""
    helper, fixture, _ = launch
    requires_user_services(helper)
    paths = encrypted_credentials(tmp_path)
    program = (auto.package_directory() / "core.py").read_bytes()
    runtime = helper.ManagedInitiativeRuntime(fixture.native_task)
    write_recipe(runtime, recipe_document(
        tmp_path, consumer_block(Fixture(), paths, bridge_digest=hashlib.sha256(program).hexdigest()),
        credential_source="systemd"))
    grant, _ = store_grant(helper, fixture, runtime.custody, seconds=3600)
    monkeypatch.chdir(fixture.native_task)
    monkeypatch.setattr(helper.sys, "argv", ["dbsctrctl", "initiative-auto", "resume", grant])

    assert unit_status(helper.main) == 1

    captured = capfd.readouterr()
    # The unit's controller bound its real credential directory, composed itself with it and
    # reached the execution journal, which this fixture deliberately lacks: its own diagnostic
    # for that arrived unchanged, followed by this process's one bounded line.
    assert "initiative-execution.json" in captured.err and captured.err.endswith(INCOMPLETE)
    assert captured.out == "" and "not-a-token" not in captured.err
    assert helper.FORGEJO_SYSTEMD_LOCATOR.get() is None and "CREDENTIALS_DIRECTORY" not in os.environ
