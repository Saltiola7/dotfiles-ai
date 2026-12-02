"""Recipe schema 5 adapts the maintained Forgejo controller to a real repository.

Fixture recipes keep their exact field sets, their marker grant, their port
refusal, their child environment and their fixed title. A consumer block inside
`forgejo` selects the counterpart of each for one enrolled real repository.
"""
from dataclasses import asdict, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
from types import SimpleNamespace

import pytest

from test_initiative_forgejo import BASE, HEAD, PREVIOUS, SOURCE, TARGET, TREE, custody, fixture_document
from test_integration_forgejo_merge import ACTOR, AUTHOR, MERGED, PULL, PULL_ID, REPOSITORY, REPOSITORY_ID, REVIEWER, Fixture
from integration_coordinator import core, forgejo, forgejo_merge as merge, initiative_ci as ci
from integration_coordinator import initiative_controller as controller, initiative_forgejo as auto, initiative_service
from integration_coordinator import initiative_forgejo_bridge as bridge_module, lifecycle, runtime


CONSUMER_SPEC = "docs/initiatives/dbsctr-forgejo-consumer-auto/CONSUMER-AUTO.md"
# Recorded for fixture_document(Fixture()) before schema 5 existed.
FIXTURE_DIGEST = "c71e49a03ae71ffdd941ba35ea4c0b96e11d510a363071f4d09d42b0e53ecd32"
STANDARD = "https://forge.example.invalid"
CONSUMER_ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "PYTHONIOENCODING": "utf-8"}
FIXTURE_ENV = {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "PYTHONIOENCODING": "utf-8"}
POLICY = ci.Policy(no_progress_seconds=30, recheck_seconds=15, max_unavailable_backoff_seconds=60,
                   retention_seconds=1_800)
ACTIVATION = "b" * 64
GRANT = {"repository_id": REPOSITORY_ID, "ref": TARGET, "base": BASE, "head": HEAD, "tested_tree": TREE,
         "actor_id": ACTOR, "pull_request_id": PULL_ID, "expires_at": 4_000_000_000}
MARKER_GRANT = {**GRANT, "schema_version": 1, "synthetic": True}
ACTIVATION_GRANT = {**GRANT, "schema_version": 1, "activation_id": ACTIVATION}
CONSUMER_FIELDS = {"kind": "consumer", "provider_program": "core.py", "pull_request_title": "Consumer candidate",
                   "server": None}
# The consumer's server trust, filled per test by `server_files`: two owner-only files must exist for it.
SERVER = {}


@pytest.fixture(autouse=True)
def server_files(tmp_path):
    """One owner-only identity file and one owner-only pinned host-key file for the consumer's server trust."""
    directory = tmp_path / "server"
    directory.mkdir(mode=0o700)
    files = {}
    for name in ("identity", "known_hosts"):
        path = directory / name
        path.write_text("inert\n")
        path.chmod(0o600)
        files[name] = str(path)
    SERVER.clear()
    SERVER.update({"account": "owner", "port": 22, **files})
    yield SERVER
    SERVER.clear()


@pytest.fixture
def credentials(tmp_path):
    """Two owner-only credential files. Their content is inert and never read."""
    directory = tmp_path / "credentials"
    directory.mkdir(mode=0o700)
    paths = {}
    for role in ("operator", "ci"):
        path = directory / f"{role}.credential"
        path.write_text(f"inert {role} credential\n")
        path.chmod(0o600)
        paths[role] = str(path)
    return paths


def relax(root):
    """Make every directory below `root` writable again, so pytest can remove its temporary files."""
    for path in sorted(root.rglob("*"), reverse=True):
        if path.is_dir() and not path.is_symlink():
            path.chmod(0o700)


@pytest.fixture
def service_root(tmp_path, monkeypatch, request):
    """A stand-in for the service manager's per-user credential root, with its ownership and modes."""
    root = tmp_path / "run" / "credentials"
    root.parent.mkdir(mode=0o700)
    root.mkdir(mode=0o755)
    request.addfinalizer(lambda: relax(tmp_path))
    monkeypatch.setattr(auto, "credential_root", lambda: root)
    return root


# The decrypted tokens of the two names. Inert; a test never reads them into its output.
TOKENS = {"forgejo-operator": "not-a-token-operator", "forgejo-ci": "not-a-token-ci"}


@pytest.fixture
def service_directory(service_root):
    """A stand-in for the in-memory directory of one transient user service: exactly the two names."""
    directory = service_root / ("dbsctr-initiative-" + "a" * 64 + ".service")
    directory.mkdir(mode=0o700)
    for name, token in TOKENS.items():
        (directory / name).write_text(token + "\n")
        (directory / name).chmod(0o400)
    directory.chmod(0o500)
    return directory


def bound(directory):
    return auto.CredentialDirectory(str(directory))


def provider_environment(directory):
    """The exact provider environment of a consumer recipe: the three variables and the directory path."""
    return {**CONSUMER_ENV, auto.CREDENTIAL_VARIABLE: str(directory)}


def consumer_block(native, paths, **changes):
    block = {**fixture_document(native), **CONSUMER_FIELDS, "credentials": dict(paths), "server": dict(SERVER)}
    block.update(changes)
    return block


def recipe_document(tmp_path, block, version=5, *, credential_source=None):
    common = {"authority_checkout": str(tmp_path.resolve()), "manifest_path": "docs/initiatives/consumer/MANIFEST.json",
              "writer_agent": "build", "forgejo": block, "slices": {"slice-a": {
                  "branch": "topic", "cycle_id": "LOCAL-A", "context": "fixture", "risk": "critical",
                  "plan_path": "docs/initiatives/consumer/A.plan.json", "plan_digest": "c" * 64}}}
    if version in (3, 4, 5):
        common["credential_source"] = "systemd" if version == 3 and credential_source is None else credential_source
        common = {key: value for key, value in common.items() if value is not None or key != "credential_source"}
    if version < 4:
        return {"schema_version": version, **common}
    return {"schema_version": version, **common, "ci_policy": asdict(POLICY), "repair_policy": None}


def parse(tmp_path, block, version=5, **options):
    return initiative_service.parse_recipe(recipe_document(tmp_path, block, version, **options))


def refused(document):
    with pytest.raises(ValueError, match="^initiative_recipe_(?:invalid|forgejo_invalid)$"):
        initiative_service.parse_recipe(document)


def code(block, reason, *, consumer=True):
    with pytest.raises(ValueError, match=f"^{reason}$"):
        auto.parse_fixture(block, consumer=consumer)


def source():
    return auto.Source(SOURCE, BASE, HEAD, TREE, (
        runtime.SourceEntry(PREVIOUS, "discovery_import"), runtime.SourceEntry(HEAD, "phase", ("refactor",)),
    ), "e" * 64)


def delivery_for(config):
    return auto.FixtureDelivery(SimpleNamespace(), config, None, None, None)


# Recipe schema 5.


def test_schema5_accepts_a_consumer_recipe_and_binds_the_consumer_block_in_its_digest(tmp_path, credentials):
    block = consumer_block(Fixture(), credentials)
    recipe = parse(tmp_path, block, credential_source="systemd")

    assert recipe.credential_source == "systemd" and recipe.ci_policy == POLICY and recipe.repair_policy is None
    assert isinstance(recipe.forgejo, auto.Consumer) and recipe.consumer is recipe.forgejo
    assert recipe.forgejo.provider_program == "core.py"
    assert recipe.forgejo.pull_request_title == "Consumer candidate"
    assert asdict(recipe.forgejo.credentials) == credentials
    assert recipe.digest == lifecycle.digest({
        "schema_version": 5, "authority_checkout": str(tmp_path.resolve()),
        "manifest_path": "docs/initiatives/consumer/MANIFEST.json", "writer_agent": "build",
        "forgejo": recipe.forgejo.digest, "credential_source": "systemd", "ci_policy": asdict(POLICY),
        "repair_policy": None, "slices": [asdict(recipe.slice("slice-a"))],
    })
    review = initiative_service.StartPreview(
        recipe, {"initiative_id": "consumer", "selected": ["slice-a"]}, {}, "1" * 64, "2" * 64).review
    assert review["forgejo_fixture_digest"] == recipe.forgejo.digest and review["credential_source"] == "systemd"

    for changed in (consumer_block(Fixture(), credentials, pull_request_title="Another candidate"),
                    consumer_block(Fixture(), credentials, provider_program="lifecycle.py"),
                    consumer_block(Fixture(), credentials, credentials={**credentials, "ci": credentials["operator"]})):
        assert parse(tmp_path, changed, credential_source="systemd").digest != recipe.digest


def test_schema5_without_the_comparison_credential_source_is_a_schema_four_shaped_recipe(tmp_path, credentials):
    recipe = parse(tmp_path, consumer_block(Fixture(), credentials))

    assert recipe.credential_source == "osxkeychain" and recipe.consumer is recipe.forgejo
    assert recipe.digest == lifecycle.digest({
        "schema_version": 5, "authority_checkout": str(tmp_path.resolve()),
        "manifest_path": "docs/initiatives/consumer/MANIFEST.json", "writer_agent": "build",
        "forgejo": recipe.forgejo.digest, "ci_policy": asdict(POLICY), "repair_policy": None,
        "slices": [asdict(recipe.slice("slice-a"))],
    })
    assert recipe.digest != parse(tmp_path, consumer_block(Fixture(), credentials),
                                  credential_source="systemd").digest


def test_schema5_recipe_reads_back_from_private_custody(tmp_path, custody, credentials):
    document = recipe_document(tmp_path, consumer_block(Fixture(), credentials), credential_source="systemd")
    custody._write(custody.directory / "initiative-runtime.json", lifecycle.canonical(document))

    recipe = initiative_service.read_recipe(custody)

    assert recipe.consumer is recipe.forgejo and recipe.forgejo.pull_request_title == "Consumer candidate"


@pytest.mark.parametrize("kind", ["fixture", "Consumer", "CONSUMER", " consumer", "", None, True])
def test_consumer_kind_must_be_exactly_consumer(tmp_path, credentials, kind):
    block = consumer_block(Fixture(), credentials, kind=kind)
    refused(recipe_document(tmp_path, block))
    code(block, "initiative_forgejo_consumer_invalid")


@pytest.mark.parametrize("name", [
    "missing_provider.py", "Provider.py", "forgejo-fixture-provider.py", "../core.py", "/core.py", "core.pyc",
    "core.py ", " core.py", "core.py\n", "_provider.py", "7provider.py", "core", "", None, 7,
])
def test_provider_program_must_be_a_regular_package_module(tmp_path, credentials, name):
    refused(recipe_document(tmp_path, consumer_block(Fixture(), credentials, provider_program=name)))


def test_provider_program_name_and_package_presence_have_distinct_refusals(credentials):
    code(consumer_block(Fixture(), credentials, provider_program="Provider.py"), "initiative_forgejo_provider_invalid")
    code(consumer_block(Fixture(), credentials, provider_program="missing_provider.py"),
         "initiative_forgejo_provider_unavailable")


def test_absent_pull_request_title_keeps_the_fixed_candidate_title(tmp_path, credentials):
    block = consumer_block(Fixture(), credentials)
    del block["pull_request_title"]
    recipe = parse(tmp_path, block)

    assert recipe.forgejo.pull_request_title is None
    assert recipe.forgejo.title(source()) == auto.publication_title(source()) == f"DBSCTR candidate {HEAD[:12]}"
    assert recipe.digest != parse(tmp_path, consumer_block(Fixture(), credentials)).digest


@pytest.mark.parametrize("title", [
    "", "x" * 121, " leading space", "trailing space ", "line\nbreak", "tab\ttitle", "zero\u200bwidth",
    "WIP: not ready", "draft: lowercase prefix", None, 7,
])
def test_pull_request_title_must_be_1_to_120_printable_characters(tmp_path, credentials, title):
    block = consumer_block(Fixture(), credentials, pull_request_title=title)
    refused(recipe_document(tmp_path, block))
    code(block, "initiative_forgejo_title_invalid")


@pytest.mark.parametrize("title", ["x", "x" * 120, "DBSCTR candidate cccccccccccc", "Ünïcödé ✓ title"])
def test_pull_request_title_bounds_and_printable_text_are_accepted(tmp_path, credentials, title):
    recipe = parse(tmp_path, consumer_block(Fixture(), credentials, pull_request_title=title))

    assert recipe.forgejo.pull_request_title == title
    forgejo._validate(delivery_for(recipe.forgejo)._publication(source()),
                      SimpleNamespace(binding=recipe.forgejo.binding))


@pytest.mark.parametrize("change", [
    "not_object", "extra_role", "missing_ci", "missing_operator", "relative", "tilde", "parent_reference",
    "missing_file", "directory", "symlink", "symlinked_directory", "mode_644", "mode_400", "mode_660", "not_text",
])
def test_credentials_are_exactly_two_absolute_owner_only_private_files(tmp_path, credentials, change):
    block = consumer_block(Fixture(), credentials)
    paths, path = block["credentials"], credentials["ci"]
    if change == "not_object":
        block["credentials"] = list(credentials.values())
    elif change == "extra_role":
        paths["admin"] = credentials["operator"]
    elif change == "missing_ci":
        del paths["ci"]
    elif change == "missing_operator":
        del paths["operator"]
    elif change == "relative":
        paths["ci"] = "relative/credential"
    elif change == "tilde":
        paths["ci"] = "~/.credential"
    elif change == "parent_reference":
        paths["ci"] = path.replace("/credentials/", "/credentials/../credentials/")
    elif change == "missing_file":
        paths["ci"] = path + ".missing"
    elif change == "directory":
        paths["ci"] = str(Path(path).parent)
    elif change == "symlink":
        link = Path(path).with_name("link.credential")
        link.symlink_to(path)
        paths["ci"] = str(link)
    elif change == "symlinked_directory":
        alias = Path(path).parent.parent / "alias"
        alias.symlink_to(Path(path).parent, target_is_directory=True)
        paths["ci"] = str(alias / Path(path).name)
    elif change == "mode_644":
        os.chmod(path, 0o644)
    elif change == "mode_400":
        os.chmod(path, 0o400)
    elif change == "mode_660":
        os.chmod(path, 0o660)
    elif change == "not_text":
        paths["ci"] = 7
    refused(recipe_document(tmp_path, block))
    code(block, "initiative_forgejo_credential_invalid")


def test_credential_file_may_be_at_most_64_kib(tmp_path, credentials):
    for size, accepted in ((64 * 1024, True), (64 * 1024 + 1, False)):
        Path(credentials["ci"]).write_bytes(b"c" * size)
        Path(credentials["ci"]).chmod(0o600)
        block = consumer_block(Fixture(), credentials)
        if accepted:
            assert parse(tmp_path, block).consumer is not None
        else:
            refused(recipe_document(tmp_path, block))


def test_credential_file_owned_by_another_user_is_refused(credentials, monkeypatch):
    """Use a real foreign owner-only file when the host has one; lstat needs no read access."""
    foreign = None
    for candidate in (Path("/etc/shadow"), Path("/etc/gshadow")):
        try:
            info = candidate.lstat()
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600 and info.st_uid != os.getuid():
            foreign = str(candidate)
            break
    if foreign is None:  # Not root and no foreign 0600 file: move the running identity instead.
        running_uid = os.getuid()  # captured first: the patch replaces the function the lambda would call
        monkeypatch.setattr(auto.os, "getuid", lambda: running_uid + 1)
        foreign = credentials["ci"]

    code(consumer_block(Fixture(), credentials, credentials={**credentials, "ci": foreign}),
         "initiative_forgejo_credential_invalid")


# Fixture schemas are unchanged.


@pytest.mark.parametrize("version", [2, 3, 4])
def test_fixture_schemas_still_parse_the_unchanged_fixture_block(tmp_path, version):
    recipe = parse(tmp_path, fixture_document(Fixture()), version)

    assert recipe.consumer is None and type(recipe.forgejo) is auto.Fixture


@pytest.mark.parametrize("version", [2, 3, 4])
@pytest.mark.parametrize("field", sorted(CONSUMER_FIELDS) + ["credentials", "all"])
def test_fixture_schemas_reject_the_consumer_fields(tmp_path, credentials, version, field):
    block = fixture_document(Fixture())
    if field == "all":
        block = consumer_block(Fixture(), credentials)
    elif field == "credentials":
        block["credentials"] = dict(credentials)
    else:
        block[field] = CONSUMER_FIELDS[field]
    refused(recipe_document(tmp_path, block, version))
    code(block, "initiative_forgejo_fixture_invalid", consumer=False)


@pytest.mark.parametrize("change", ["github_account", "no_recovery_fields", "missing_ci_policy", "version_six"])
def test_schema5_requires_the_forgejo_block_and_the_schema_four_fields(tmp_path, credentials, change):
    document = recipe_document(tmp_path, consumer_block(Fixture(), credentials))
    if change == "github_account":
        del document["forgejo"]
        document["github_account"] = "test-user"
    elif change == "no_recovery_fields":
        document = recipe_document(tmp_path, consumer_block(Fixture(), credentials), version=3)
        document["schema_version"] = 5
    elif change == "missing_ci_policy":
        del document["ci_policy"]
    else:
        document["schema_version"] = 6
    with pytest.raises(ValueError, match="^initiative_recipe_invalid$"):
        initiative_service.parse_recipe(document)


def test_fixture_block_keeps_its_recorded_digest_and_shape():
    fixture = auto.parse_fixture(fixture_document(Fixture()))

    assert fixture.digest == FIXTURE_DIGEST
    assert type(fixture) is auto.Fixture and fixture.consumer is None
    assert set(asdict(fixture)) == {"target", "operator_id", "root_oid", "plan", "bridge_digest", "draft_prefixes"}
    assert fixture.title(source()) == auto.publication_title(source())
    assert fixture.environment == FIXTURE_ENV


# Forge origin.


@pytest.mark.parametrize("version", [2, 3, 4])
def test_fixture_schemas_still_refuse_the_explicit_standard_port(tmp_path, version):
    block = fixture_document(Fixture())
    block["binding"]["origin"] = STANDARD + ":443"
    refused(recipe_document(tmp_path, block, version))


def test_generic_origin_refusals_of_the_explicit_standard_port_are_untouched():
    with pytest.raises(core.Invalid, match="^forgejo_origin_invalid$"):
        forgejo._validate_binding(forgejo.Binding(STANDARD + ":443", REPOSITORY, REPOSITORY_ID, "git-actor", "merge-actor"))
    with pytest.raises(core.Invalid, match="^initiative_execution_origin$"):
        controller.Target(STANDARD + ":443", REPOSITORY, TARGET)
    with pytest.raises(ValueError, match="^initiative_repository_invalid$"):
        lifecycle.initiative_repository({"provider": "forgejo", "origin": STANDARD + ":443", "repository": "a/b"})


@pytest.mark.parametrize("spelling", [STANDARD + ":443", STANDARD])
def test_consumer_binding_accepts_the_standard_port_in_both_spellings(tmp_path, credentials, spelling):
    binding = {**asdict(Fixture().transport.binding), "origin": spelling}
    recipe = parse(tmp_path, consumer_block(Fixture(), credentials, binding=binding))

    assert recipe.forgejo.binding.origin == STANDARD
    assert recipe.forgejo.repository == {"provider": "forgejo", "origin": STANDARD, "repository": REPOSITORY}
    assert recipe.digest == parse(tmp_path, consumer_block(
        Fixture(), credentials, binding={**binding, "origin": STANDARD})).digest
    assert recipe.digest != parse(tmp_path, consumer_block(Fixture(), credentials)).digest


@pytest.mark.parametrize("spelling", [STANDARD + ":443", STANDARD])
def test_consumer_binding_keeps_the_version_pin(tmp_path, credentials, spelling):
    for version in ("15.0.11", "14.0.10", "15.0.10 ", 15):
        binding = {**asdict(Fixture().transport.binding), "origin": spelling, "version": version}
        refused(recipe_document(tmp_path, consumer_block(Fixture(), credentials, binding=binding)))
    binding = {**asdict(Fixture().transport.binding), "origin": spelling, "version": "15.0.10"}
    assert parse(tmp_path, consumer_block(Fixture(), credentials, binding=binding)).forgejo.binding.version == "15.0.10"


@pytest.mark.parametrize("origin", [
    "https://FORGE.example.invalid:443", STANDARD + ":0443", STANDARD + ":443/", STANDARD + ":443:443",
    "http://" + STANDARD.removeprefix("https://") + ":443", STANDARD + "/path",
])
def test_consumer_binding_still_refuses_malformed_origins(tmp_path, credentials, origin):
    refused(recipe_document(tmp_path, consumer_block(
        Fixture(), credentials, binding={**asdict(Fixture().transport.binding), "origin": origin})))


# Merge grant.


def grant_form(form):
    if form == "marker":
        return dict(MARKER_GRANT)
    if form == "activation":
        return dict(ACTIVATION_GRANT)
    changes = {
        "other_activation": {"activation_id": "d" * 64},
        "uppercase_activation": {"activation_id": ACTIVATION.upper()},
        "short_activation": {"activation_id": ACTIVATION[:63]},
        "long_activation": {"activation_id": ACTIVATION + "0"},
        "marker_and_activation": {"synthetic": True},
        "false_marker_and_activation": {"synthetic": False},
        "schema_two": {"schema_version": 2},
        "boolean_version": {"schema_version": True},
        "no_version": None,
    }[form]
    grant = dict(ACTIVATION_GRANT)
    if changes is None:
        del grant["schema_version"]
    else:
        grant.update(changes)
    return grant


@pytest.fixture
def bridges(custody, monkeypatch, credentials, service_directory):
    """One fixture bridge and one consumer bridge whose provider replies are supplied by the test."""
    native, built, replies = Fixture(), {}, {}
    for kind, consumer in (("fixture", False), ("consumer", True)):
        block = fixture_document(native) if kind == "fixture" else consumer_block(native, credentials)
        # Each kind pins the program its own recipe names: the custody script, or the package module.
        program = b"# Inert owner; subprocess output is supplied by the test.\n" if kind == "fixture" else (
            auto.package_directory() / "core.py").read_bytes()
        config = replace(auto.parse_fixture(block, consumer=consumer), bridge_digest=sha256(program).hexdigest())
        if kind == "fixture":
            custody._write(custody.directory / "forgejo-fixture-provider.py", program)
        # Only the consumer bridge is ever given a credential directory.
        built[kind] = bridge_module.Bridge(custody, config, credentials_directory=(
            bound(service_directory) if consumer else None))

    def run(argv, *, input, stdout, **kwargs):
        call = json.loads(input)
        stdout.write(lifecycle.canonical({
            "schema_version": 1, "fixture_digest": call["fixture_digest"],
            "result": replies[call["fixture_digest"]]}))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(bridge_module.subprocess, "run", run)
    activation = SimpleNamespace(activation_id=ACTIVATION, grant_id="c" * 64)

    def preconditions(kind, row):
        bridge = built[kind]
        replies[bridge.fixture.digest] = row
        return bridge.preconditions(Fixture().intent, Fixture().reservation, activation, 4_000_000_000)

    return built, preconditions


def precondition_row(bridge, grant, reviewer=REVIEWER, head=HEAD, **extra):
    row = {"target": asdict(bridge.fixture.target), "policy_digest": bridge.fixture.plan.policy_digest,
           "reviewer_id": reviewer, "reviewed_head": head, "grant": grant}
    row.update(extra)
    return row


@pytest.mark.parametrize("consumer,form,accepted", [
    (False, "marker", True), (True, "activation", True), (True, "other_activation", True),
    *[(False, form, False) for form in ("activation", "other_activation", "marker_and_activation", "schema_two")],
    *[(True, form, False) for form in (
        "marker", "uppercase_activation", "short_activation", "long_activation", "marker_and_activation",
        "false_marker_and_activation", "schema_two", "boolean_version", "no_version")],
])
def test_bridge_accepts_only_the_grant_form_of_its_recipe(bridges, consumer, form, accepted):
    built, preconditions = bridges
    kind = "consumer" if consumer else "fixture"
    bridge = built[kind]
    row = precondition_row(bridge, grant_form(form), **({"required_approvals": 1} if consumer else {}))

    if not accepted:
        with pytest.raises(core.Invalid, match="^initiative_forgejo_bridge_guard_invalid$"):
            preconditions(kind, row)
        return
    observed = preconditions(kind, row)
    assert observed.grant.schema_version == 1
    assert observed.grant.synthetic is (None if consumer else True)
    assert observed.grant.activation_id == (grant_form(form)["activation_id"] if consumer else None)
    assert observed.required_approvals == (1 if consumer else None)


@pytest.mark.parametrize("grant", [
    {**ACTIVATION_GRANT, "extra": 1}, {k: v for k, v in ACTIVATION_GRANT.items() if k != "repository_id"},
])
def test_consumer_grant_form_is_closed_at_the_bridge(bridges, grant):
    _, preconditions = bridges
    with pytest.raises(core.Invalid, match="^initiative_forgejo_bridge_guard_invalid$"):
        preconditions("consumer", precondition_row(bridges[0]["consumer"], grant, required_approvals=1))


@pytest.mark.parametrize("consumer,extra", [
    (True, {}), (True, {"required_approvals": None}), (True, {"required_approvals": -1}),
    (True, {"required_approvals": True}), (True, {"required_approvals": 1.0}), (True, {"required_approvals": "1"}),
    (True, {"required_approvals": 0}), (True, {"required_approvals": 2, "reviewer_id": None}),
    (True, {"required_approvals": 2, "reviewed_head": None}),
    (False, {"required_approvals": 1}), (False, {"required_approvals": 0, "reviewer_id": None, "reviewed_head": None}),
])
def test_review_fields_follow_the_form_of_their_recipe(bridges, consumer, extra):
    _, preconditions = bridges
    kind = "consumer" if consumer else "fixture"
    with pytest.raises((core.Invalid, core.Conflict),
                       match="^initiative_forgejo_bridge_guard_(?:invalid|unbound)$"):
        preconditions(kind, precondition_row(bridges[0][kind], grant_form("activation" if consumer else "marker"),
                                             **extra))


@pytest.mark.parametrize("required", [0, 1, 2, 7])
def test_bridge_reads_the_full_consumer_review_row(bridges, required):
    _, preconditions = bridges
    reviewer, head = (None, None) if required == 0 else (REVIEWER, HEAD)

    observed = preconditions("consumer", precondition_row(
        bridges[0]["consumer"], grant_form("activation"), reviewer, head, required_approvals=required))

    assert (observed.required_approvals, observed.reviewer_id, observed.reviewed_head) == (required, reviewer, head)


def submit(native, activation_id=None):
    return merge.merge(native.intent, native.reservation, native.plan, native.transport, native.objects,
                       native.authority, native.reader, **({"activation_id": activation_id} if activation_id else {}))


CHANGED = "^forgejo_guarded_merge_preconditions_changed$"
CHANGED_OR_INTEGER = "^(?:forgejo_guarded_merge_preconditions_changed|invalid_integer)$"


def consumer_preconditions(native, form="activation", *, required=1, reviewer=REVIEWER, head=HEAD, **changes):
    identity = {"schema_version": 1, "activation_id": ACTIVATION, "synthetic": None} if form == "activation" else {}
    grant = merge.GuardGrant(**{**GRANT, **identity, **changes})
    return merge.MergePreconditions(native.intent.target, native.plan.policy_digest, reviewer, head, grant, required)


@pytest.mark.parametrize("form,activation_id", [("marker", ACTIVATION), ("activation", "d" * 64),
                                                ("activation", None)])
def test_consumer_merge_accepts_only_its_own_activation_grant(form, activation_id):
    native = Fixture()
    native.authority.preconditions = consumer_preconditions(native, form)

    with pytest.raises(core.Conflict, match=CHANGED):
        submit(native, activation_id)
    assert native.transport.writes == [] and native.authority.claimed is None


@pytest.mark.parametrize("changes", [
    {"synthetic": True}, {"synthetic": False}, {"activation_id": None}, {"activation_id": ACTIVATION.upper()},
    {"activation_id": ACTIVATION[:63]}, {"schema_version": 2}, {"schema_version": True}, {"actor_id": AUTHOR},
    {"pull_request_id": 7}, {"tested_tree": "9" * 40}, {"expires_at": 1}, {"expires_at": "4_000_000_000"},
])
def test_consumer_merge_refuses_an_altered_grant(changes):
    native = Fixture()
    native.authority.preconditions = consumer_preconditions(native, **changes)

    with pytest.raises((core.Invalid, core.Conflict), match=CHANGED_OR_INTEGER):
        submit(native, ACTIVATION)
    assert native.transport.writes == [] and native.authority.claimed is None


@pytest.mark.parametrize("required", [None, -1, True, 1.0, "1"])
def test_consumer_merge_requires_an_integer_count_of_required_approvals(required):
    native = Fixture()
    native.authority.preconditions = consumer_preconditions(native, required=required)

    with pytest.raises(core.Conflict, match=CHANGED):
        submit(native, ACTIVATION)
    assert native.transport.writes == [] and native.authority.claimed is None


@pytest.mark.parametrize("reviewer,head", [(REVIEWER, None), (None, HEAD), (AUTHOR, HEAD), (ACTOR, HEAD)])
def test_zero_required_approvals_needs_null_reviewer_fields(reviewer, head):
    native = Fixture()
    native.authority.preconditions = consumer_preconditions(native, required=0, reviewer=reviewer, head=head)

    with pytest.raises(core.Conflict, match=CHANGED):
        submit(native, ACTIVATION)
    assert native.transport.writes == [] and native.authority.claimed is None


def test_zero_required_approvals_accepts_the_operator_approval_of_the_exact_run():
    native = Fixture()
    native.authority.preconditions = consumer_preconditions(native, required=0, reviewer=None, head=None)

    result = submit(native, ACTIVATION)

    assert (result.merge_oid, result.target_oid) == (MERGED, MERGED)
    assert len(native.transport.writes) == 1 and native.authority.claimed == (native.intent, native.reservation)


@pytest.mark.parametrize("required", [1, 2, 7])
@pytest.mark.parametrize("reviewer,accepted", [
    (REVIEWER, True), (AUTHOR, False), (ACTOR, False), (61, False), (None, False),
])
def test_one_or_more_required_approvals_keeps_the_independent_reviewer_rule(required, reviewer, accepted):
    native = Fixture()
    native.authority.preconditions = consumer_preconditions(
        native, required=required, reviewer=reviewer, head=None if reviewer is None else HEAD)

    if accepted:
        assert submit(native, ACTIVATION).merge_oid == MERGED
    else:
        with pytest.raises((core.Invalid, core.Conflict), match=CHANGED_OR_INTEGER):
            submit(native, ACTIVATION)
        assert native.transport.writes == [] and native.authority.claimed is None


def test_one_or_more_required_approvals_still_requires_the_reviewed_head():
    native = Fixture()
    native.authority.preconditions = consumer_preconditions(native, required=1, head=PREVIOUS)

    with pytest.raises(core.Conflict, match=CHANGED):
        submit(native, ACTIVATION)
    assert native.transport.writes == []


@pytest.mark.parametrize("form,accepted", [("marker", True), ("absent_marker", False), ("marker_with_activation", False)])
def test_fixture_merge_still_requires_the_marker(form, accepted):
    native = Fixture()
    changes = {"absent_marker": {"synthetic": None}, "marker_with_activation": {"activation_id": ACTIVATION}}.get(form, {})
    grant = merge.GuardGrant(**{**GRANT, **changes})
    native.authority.preconditions = merge.MergePreconditions(
        native.intent.target, native.plan.policy_digest, REVIEWER, HEAD, grant)

    if accepted:
        assert submit(native).merge_oid == MERGED
    else:
        with pytest.raises(core.Conflict, match=CHANGED):
            submit(native)
        assert native.transport.writes == []


def test_fixture_merge_refuses_a_consumer_count_and_a_null_reviewer():
    native = Fixture()
    grant = merge.GuardGrant(**GRANT)
    native.authority.preconditions = merge.MergePreconditions(
        native.intent.target, native.plan.policy_digest, REVIEWER, HEAD, grant, 1)
    with pytest.raises(core.Conflict, match=CHANGED):
        submit(native)
    native.authority.preconditions = merge.MergePreconditions(
        native.intent.target, native.plan.policy_digest, None, None, grant)
    with pytest.raises(core.Invalid, match="^invalid_integer$"):
        submit(native)
    assert native.transport.writes == []


# Provider program and child environment.


def fake_children(monkeypatch, results):
    """Replace the provider child and record exactly what the bridge would have run."""
    calls = []

    def run(argv, *, input, timeout, stdout, **kwargs):
        call = json.loads(input)
        calls.append({"argv": argv, "call": call, "timeout": timeout, "program": Path(argv[3]).read_bytes(), **kwargs})
        stdout.write(lifecycle.canonical({
            "schema_version": 1, "fixture_digest": call["fixture_digest"], "result": results.get(call["operation"])}))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(bridge_module.subprocess, "run", run)
    return calls


def managed(monkeypatch, tmp_path, name="managed_provider.py", program=b"# Managed provider program.\n"):
    """A provider program that exists as a regular file in a stand-in package directory."""
    package = tmp_path / "package"
    package.mkdir(exist_ok=True)
    (package / name).write_bytes(program)
    monkeypatch.setattr(auto, "package_directory", lambda: package)
    return name, program


def enrolled(tmp_path, credentials, monkeypatch, program=b"# Managed provider program.\n", **changes):
    """A parsed consumer whose managed provider program exists in the stand-in package directory."""
    name, program = managed(monkeypatch, tmp_path, program=program)
    return parse(tmp_path, consumer_block(Fixture(), credentials, provider_program=name,
                                          bridge_digest=sha256(program).hexdigest(), **changes)).forgejo


def test_consumer_bridge_runs_the_package_program_digest_pinned_with_exactly_four_variables(
    tmp_path, custody, monkeypatch, credentials, service_directory,
):
    program = (auto.package_directory() / "core.py").read_bytes()
    config = parse(tmp_path, consumer_block(
        Fixture(), credentials, bridge_digest=sha256(program).hexdigest())).forgejo
    calls = fake_children(monkeypatch, {"ref": BASE})
    bridge = bridge_module.Bridge(custody, config, credentials_directory=bound(service_directory))

    assert bridge.ref(config.binding, TARGET) == BASE
    (call,) = calls
    assert call["env"] == provider_environment(service_directory)
    assert call["cwd"] == custody.directory and call["argv"][1:3] == ["-I", "-B"]
    assert call["program"] == program and call["timeout"] == 25
    assert call["call"]["fixture_digest"] == config.digest and call["call"]["binding"]["origin"] == config.binding.origin
    with pytest.raises(core.Conflict, match="^initiative_forgejo_bridge_changed$"):
        bridge_module.Bridge(custody, replace(config, bridge_digest="0" * 64),
                             credentials_directory=bound(service_directory)).ref(config.binding, TARGET)
    assert len(calls) == 1


def test_consumer_bridge_never_reads_the_custody_fixture_script(tmp_path, custody, monkeypatch, credentials,
                                                                 service_directory):
    program = (auto.package_directory() / "lifecycle.py").read_bytes()
    config = parse(tmp_path, consumer_block(
        Fixture(), credentials, provider_program="lifecycle.py", bridge_digest=sha256(program).hexdigest())).forgejo
    calls = fake_children(monkeypatch, {"attest": None})

    with pytest.raises(core.Conflict, match="^initiative_forgejo_native_enrollment_changed$"):
        bridge_module.Bridge(custody, config, credentials_directory=bound(service_directory)).attest()
    (call,) = calls
    assert call["program"] == program and call["env"] == provider_environment(service_directory)
    assert not (custody.directory / "forgejo-fixture-provider.py").exists()


def test_consumer_provider_child_sees_exactly_four_variables(tmp_path, custody, monkeypatch, credentials,
                                                              service_directory):
    config = enrolled(tmp_path, credentials, monkeypatch, program=b"""import json, os, sys
call = json.load(sys.stdin)
json.dump({"schema_version": 1, "fixture_digest": call["fixture_digest"], "result": {
    "keys": sorted(os.environ), "values": dict(os.environ), "home": os.environ.get("HOME"),
    "isolated": sys.flags.isolated, "bytecode": sys.flags.dont_write_bytecode,
    "script_dir_on_path": any("forgejo-fixture-" in entry for entry in sys.path)}}, sys.stdout)
""")
    custody._write(custody.directory / "initiative-runtime.json", b"{}\n")
    for name, value in (("HOME", "/home/nobody"), ("DBSCTR_TOKEN", "must-not-leak"), ("PYTHONPATH", "/tmp"),
                        ("CREDENTIALS_DIRECTORY", "/must/not/reach/the/provider"),
                        ("DBSCTR_CREDENTIALS_DIRECTORY", "/must/not/reach/the/provider")):
        monkeypatch.setenv(name, value)

    result = bridge_module.Bridge(custody, config, credentials_directory=bound(service_directory))._call("ref", ref=TARGET)

    assert result["keys"] == ["DBSCTR_CREDENTIALS_DIRECTORY", "LC_ALL", "PATH", "PYTHONIOENCODING"]
    assert result["values"] == provider_environment(service_directory) and result["home"] is None
    assert (result["isolated"], result["bytecode"], result["script_dir_on_path"]) == (1, 1, False)
    assert all(token not in json.dumps(result) for token in TOKENS.values())


def test_consumer_bridge_is_never_composed_without_its_credential_directory(tmp_path, custody, monkeypatch,
                                                                              credentials):
    config = enrolled(tmp_path, credentials, monkeypatch)
    calls = fake_children(monkeypatch, {"ref": BASE})

    for supplied in (None, str(custody.directory), custody.directory):
        with pytest.raises(core.Unavailable, match="^initiative_forgejo_credentials_unavailable$"):
            bridge_module.Bridge(custody, config, credentials_directory=supplied)
    assert calls == []


def test_fixture_bridge_refuses_a_credential_directory(tmp_path, custody, monkeypatch, service_directory):
    config = auto.parse_fixture(fixture_document(Fixture()))

    with pytest.raises(core.Invalid, match="^initiative_forgejo_credentials_unexpected$"):
        bridge_module.Bridge(custody, config, credentials_directory=bound(service_directory))


def test_consumer_program_must_stay_a_regular_file_in_the_package(tmp_path, monkeypatch, credentials):
    managed(monkeypatch, tmp_path)
    (tmp_path / "package" / "link.py").symlink_to(auto.package_directory() / "core.py")
    (tmp_path / "package" / "directory.py").mkdir()
    for name in ("link.py", "directory.py", "missing.py"):
        code(consumer_block(Fixture(), credentials, provider_program=name), "initiative_forgejo_provider_unavailable")
    assert enrolled(tmp_path, credentials, monkeypatch).provider_program == "managed_provider.py"


def test_fixture_bridge_keeps_its_custody_program_and_environment(custody, monkeypatch):
    program = b"# Inert fixture owner.\n"
    config = replace(auto.parse_fixture(fixture_document(Fixture())), bridge_digest=sha256(program).hexdigest())
    custody._write(custody.directory / "forgejo-fixture-provider.py", program)
    calls = fake_children(monkeypatch, {"ref": BASE})

    assert bridge_module.Bridge(custody, config).ref(config.binding, TARGET) == BASE

    (call,) = calls
    assert call["env"] == FIXTURE_ENV and call["program"] == program and call["cwd"] == custody.directory


# Title, and the controller end to end for both kinds.


def test_pull_request_title_comes_from_the_recipe(credentials):
    native = Fixture()
    config = auto.parse_fixture(consumer_block(native, credentials, pull_request_title="Real repository candidate"),
                                consumer=True)

    assert delivery_for(config)._publication(source()).title == "Real repository candidate"
    assert delivery_for(auto.parse_fixture(fixture_document(native)))._publication(source()).title == (
        f"DBSCTR candidate {HEAD[:12]}")


def staged(custody, config, reply):
    """Publish one candidate through the package controller over fixture ports, then hand over the run."""
    native, proof = Fixture(), source()
    native.objects.binding = native.transport.binding = config.binding  # the fakes pin one binding; follow the enrollment
    bound = controller.Target(config.binding.origin, config.binding.repository, TARGET)
    approval = controller.Approval("a" * 64, bound, "b" * 64, "c" * 64, (controller.Slice("slice-a"),))
    launch = controller.Launch("d" * 64, BASE, str(custody.common.parent), "LOCAL-A", "build")
    run = SimpleNamespace(activation=controller.Activation.from_launch(approval, "slice-a", launch, managed=True),
                          native=native, pushes=[], creates=0, identities=[])
    native.objects.refs[SOURCE] = None
    underlying = native.transport

    class Ports:
        binding = config.binding

        def __init__(self):
            self.pull_exists = False

        def pull(self):
            return {**underlying.pull(), "html_url": f"{config.binding.origin}/{config.binding.repository}/pulls/7",
                    "title": config.title(proof), "user": {"id": ACTOR}}

        def ref(self, binding, ref):
            return native.objects.ref(binding, ref)

        def commit(self, binding, oid):
            return native.objects.commit(binding, oid)

        def is_ancestor(self, binding, older, newer):
            return native.objects.is_ancestor(binding, older, newer)

        def current_execution(self, subject, check):
            old = native.reader.execution
            return replace(old, subject=subject, receipts=(replace(old.receipts[0], subject=subject),))

        def preconditions(self, intent, reservation, subject, expires_at):
            run.identities.append((subject, expires_at))
            return reply(config, subject)

        def push(self, checkout, ref, oid, expires_at):
            run.pushes.append((ref, oid))
            native.objects.refs[ref] = oid

        def request(self, method, path, body=None, *, expires_at=None, expected_base=None, expected_head=None):
            if method == "POST":
                assert (expected_base, expected_head) == (BASE, HEAD)
            if path == PULL.rsplit("/", 1)[0] + "?state=all&page=1&limit=50":
                return forgejo.Response(200, [self.pull()] if self.pull_exists else [],
                                        {"X-Total-Count": str(int(self.pull_exists))})
            if path == PULL.rsplit("/", 1)[0] and method == "POST":
                run.creates += 1
                self.pull_exists = True
                return forgejo.Response(201, self.pull())
            if path == PULL and method == "GET":
                return forgejo.Response(200, self.pull())
            if path == PULL + "/merge" and method == "POST":
                underlying.authority.claimed = True
            return underlying.request(method, path, body)

    run.delivery = auto.FixtureDelivery(custody, config, Ports(), lambda current: proof,
                                        lambda subject, operation: 4_000_000_000)
    run.delivery.advance(run.activation)  # publishes the candidate; the merge is the caller's step
    run.admission = run.delivery.observe_admission(run.activation)
    assert run.admission is not None and run.pushes == [(SOURCE, HEAD)] and run.creates == 1
    return run


def merged(run):
    run.delivery.advance(run.activation)
    return run.delivery.observe_delivery(run.activation, run.admission)


def marker_reply(config, subject):
    return merge.MergePreconditions(config.target, config.plan.policy_digest, REVIEWER, HEAD, merge.GuardGrant(**GRANT))


def activation_reply(config, subject, activation_id=None):
    return merge.MergePreconditions(config.target, config.plan.policy_digest, None, None, merge.GuardGrant(
        **GRANT, synthetic=None,
        activation_id=subject.activation_id if activation_id is None else activation_id), 0)


def reviewed_activation_reply(config, subject):
    return replace(activation_reply(config, subject), reviewer_id=REVIEWER, reviewed_head=HEAD, required_approvals=1)


def test_fixture_controller_end_to_end_keeps_the_marker_grant_and_the_fixed_title(custody):
    config = auto.parse_fixture(fixture_document(Fixture()))

    run = staged(custody, config, marker_reply)

    assert merged(run).merge_oid == MERGED
    assert run.creates == len(run.native.transport.writes) == 1
    assert run.identities == [(run.activation, 4_000_000_000)]
    assert config.title(source()) == f"DBSCTR candidate {HEAD[:12]}"


@pytest.mark.parametrize("origin", [None, STANDARD, STANDARD + ":443"])
@pytest.mark.parametrize("reply", [activation_reply, reviewed_activation_reply])
def test_consumer_controller_end_to_end_merges_once_under_either_review_policy(
    custody, monkeypatch, tmp_path, credentials, origin, reply,
):
    binding = {**asdict(Fixture().transport.binding), **({"origin": origin} if origin else {})}
    config = enrolled(tmp_path, credentials, monkeypatch, binding=binding)

    run = staged(custody, config, reply)
    outcome = merged(run)

    assert outcome.merge_oid == MERGED and outcome.activation_id == run.activation.activation_id
    assert run.creates == len(run.native.transport.writes) == 1 and run.pushes == [(SOURCE, HEAD)]
    assert run.identities == [(run.activation, 4_000_000_000)]


@pytest.mark.parametrize("reply", [
    marker_reply, lambda config, subject: activation_reply(config, subject, "d" * 64),
    lambda config, subject: replace(activation_reply(config, subject), reviewer_id=REVIEWER),
])
def test_consumer_controller_refuses_a_marker_foreign_or_reviewed_zero_approval_grant_before_the_merge_claim(
    custody, monkeypatch, tmp_path, credentials, reply,
):
    config = enrolled(tmp_path, credentials, monkeypatch)
    run = staged(custody, config, reply)

    with pytest.raises(core.Conflict, match=CHANGED):
        run.delivery.advance(run.activation)

    assert run.native.transport.writes == [] and run.creates == 1  # published, never merged
    assert run.delivery._read(run.activation, "merge-claim") is None
