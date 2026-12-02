"""The managed owner-side provider of one enrolled Forgejo consumer repository.

The program is standalone and the controller runs its bytes in isolated mode. Each test
drives it one of three ways: its logic through recorded native channels, its native
channels against local repositories and a recorded Secure Shell stand-in, or the real file
exactly as the controller runs it.
"""
from dataclasses import asdict, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from test_forgejo_controller_consumer import (  # noqa: E402
    ACTIVATION, TOKENS, consumer_block, credentials, recipe_document, server_files, service_directory,
    service_root)
from test_initiative_forgejo import BASE, HEAD, PREVIOUS, SOURCE, TARGET, TREE  # noqa: E402
from test_integration_forgejo_merge import (  # noqa: E402
    ACTOR, AUTHOR, ORIGIN, PULL_ID, REPOSITORY, REPOSITORY_ID, REVIEWER, Fixture)
from integration_coordinator import core  # noqa: E402
from integration_coordinator import forgejo_provider as provider, initiative_forgejo as auto  # noqa: E402
from integration_coordinator import initiative_forgejo_bridge as bridge_module, initiative_service, lifecycle  # noqa: E402

NOW = 1_800_000_000
API = f"/api/v1/repos/{REPOSITORY}/"
PROGRAM = ROOT / "private_dot_config/dotfiles-ai/integration_coordinator/forgejo_provider.py"
RULE = {"required_approvals": 0, "enable_merge_whitelist": False, "apply_to_admins": True, "enable_push": False,
        "block_on_outdated_branch": True, "enable_status_check": True, "status_check_contexts": ["fixture/required"]}
SOURCE_RECORD = {"ref": SOURCE, "base": BASE, "head": HEAD, "tree": TREE, "entries": [], "record_digest": "e" * 64}
ADMISSION = {"source": "f" * 64, "number": 7, "pull_id": PULL_ID}
PULL_ROW = {"id": PULL_ID, "number": 7, "state": "open", "draft": False, "merged": False, "mergeable": True,
            "user": {"id": ACTOR, "login": "merge-actor"}, "head": {"ref": "topic", "sha": HEAD},
            "base": {"ref": "main", "sha": BASE}, "title": "DBSCTR candidate cccccccccccc"}
GRANT = {"schema_version": 1, "repository_id": REPOSITORY_ID, "ref": TARGET, "base": BASE, "head": HEAD,
         "tested_tree": TREE, "actor_id": ACTOR, "pull_request_id": PULL_ID, "activation_id": ACTIVATION,
         "expires_at": NOW + 300}
REFUSAL = r"forgejo provider refused: [a-z_]+\.\n"
CREATOR = Fixture().plan.checks[0].creator_id


def write(path, value):
    """One owner-only regular file, as custody places them."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(provider._canonical(value))
    return path


def claim(custody, fixture, activation, kind, value):
    """One record in the envelope the controller writes for an activation."""
    root = custody / "forgejo-initiative"
    root.mkdir(mode=0o700, exist_ok=True)
    return write(custody / "forgejo-initiative" / activation / f"{kind}.json",
                 {"activation": activation, "fixture": fixture, "value": value})


def forget_claims(enrolled):
    """Leave the activation family empty again, so the next case starts clean."""
    shutil.rmtree(enrolled.custody / "forgejo-initiative", ignore_errors=True)


@pytest.fixture
def enrolled(tmp_path, credentials):
    """Private custody holding a recipe the controller accepts, next to the provider's reading of it."""
    custody = tmp_path / "custody"
    custody.mkdir(mode=0o700)
    block = consumer_block(Fixture(), credentials)
    recipe = initiative_service.parse_recipe(recipe_document(tmp_path, block))
    write(custody / "initiative-runtime.json", recipe_document(tmp_path, block))
    return SimpleNamespace(custody=custody, recipe=recipe, scope=provider.enrollment(custody),
                           fixture=recipe.forgejo, digest=recipe.forgejo.digest)


def wire(enrolled, operation, request):
    return {"schema_version": 1, "fixture_digest": enrolled.digest, "binding": enrolled.scope["binding"],
            "target_ref": TARGET, "operation": operation, "request": request}


def serve(enrolled, operation, request, native, *, claims=None, now=NOW):
    """Serve one envelope exactly as the program would after reading the recipe."""
    program = provider.Provider(enrolled.scope, claims if claims is not None else provider.claims(
        enrolled.custody, enrolled.digest), native, now=now)
    return program.serve(provider._decode(provider._canonical(wire(enrolled, operation, request))))


def intent(enrolled):
    """The controller's own intent of the fixture, in the generation the initiative controller issues."""
    value = json.loads(provider._canonical(asdict(Fixture().intent)))
    value["subject"]["candidate"]["generation"] = 1
    return value


def reservation():
    native = Fixture()
    candidate = replace(native.intent.subject.candidate, generation=1)
    return asdict(replace(native.reservation, generation=1, subject_digest=core.identity(candidate)))


def admitted(enrolled, native, *, rule=RULE, pull=PULL_ROW):
    """An activation the controller has admitted: its source, admission and reservation are claimed."""
    for kind, value in (("source", SOURCE_RECORD), ("admission", ADMISSION), ("reservation", reservation())):
        claim(enrolled.custody, enrolled.digest, ACTIVATION, kind, value)
    native.remote.update({TARGET: BASE, SOURCE: HEAD})
    native.answers.update({("GET", "/api/v1/user"): (200, {}, {"id": ACTOR, "login": "merge-actor"}),
                           ("GET", API + "branch_protections/main"): (200, {}, rule),
                           ("GET", API + "pulls/7"): (200, {}, pull)})


def preconditions(enrolled, *, deadline=NOW + 300):
    return {"intent": intent(enrolled), "reservation": reservation(), "activation_id": ACTIVATION,
            "grant_id": "a" * 64, "expires_at": deadline}


def create(enrolled):
    return {"method": "POST", "path": API + "pulls", "expires_at": NOW + 300, "expected_base": BASE,
            "expected_head": HEAD,
            "body": {"head": "topic", "base": "main", "title": "Consumer candidate", "body": ""}}


def merge_request(enrolled, **changes):
    return {"method": "POST", "path": API + "pulls/7/merge", "expires_at": NOW + 300, "expected_base": BASE,
            "expected_head": HEAD, "body": {"Do": "merge", "head_commit_id": HEAD, "force_merge": False,
                                            "merge_when_checks_succeed": False,
                                            "delete_branch_after_merge": False}, **changes}


def push(enrolled, **changes):
    return {"checkout": "/work/checkout", "ref": SOURCE, "oid": HEAD, "expected_old": None,
            "expires_at": NOW + 60, **changes}


def execution(enrolled):
    """One execution record as the producer writes it, with the subject and check it belongs to."""
    subject, check = intent(enrolled)["subject"], asdict(enrolled.fixture.plan.checks[0])
    record = {"subject": subject, "context": check["context"], "producer_digest": check["producer_digest"],
              "invocation": {"run_id": 1, "attempt": 1, "invocation_id": "5" * 32, "workflow_digest": "8" * 64},
              "phase": "completed", "receipts": [], "started_at": "2026-12-01T00:00:00+00:00"}
    return subject, check, record


def review(identifier, **changes):
    return {"id": identifier + 500, "user": {"id": identifier, "login": f"u{identifier}"}, "state": "APPROVED",
            "stale": False, "dismissed": False, "commit_id": HEAD, **changes}


class FakeNative:
    """Recorded answers of the three server channels. Every call is kept in order."""

    def __init__(self, custody):
        self.custody, self.calls, self.answers, self.remote, self.objects = custody, [], {}, {}, {}
        self.healthy, self.outcome = True, "created"

    def token(self):
        return "not-a-token-operator"

    def refs(self, wanted):
        self.calls.append(("refs", *wanted))
        return {ref: self.remote[ref] for ref in wanted if ref in self.remote}

    def fetch(self, refs):
        self.calls.append(("fetch", *refs))

    def object(self, oid):
        self.calls.append(("object", oid))
        return self.objects[oid]

    def ancestor(self, ancestor, descendant):
        self.calls.append(("ancestor", ancestor, descendant))
        return True

    def push(self, checkout, ref, oid):
        self.calls.append(("push", checkout, ref, oid))
        self.remote[ref] = oid

    def http(self, method, path, body=None):
        self.calls.append(("http", method, path, body))
        status, headers, value = self.answers.get((method, path), (503, {}, None))
        return status, {key.lower(): item for key, item in headers.items()
                        if key.lower() in {"link", "x-total-count"}}, value

    def health(self):
        self.calls.append(("health",))
        if not self.healthy:
            raise provider.Refusal("guard_unverified")

    def grant(self, document):
        self.calls.append(("grant", document))
        if self.outcome == "refused":
            raise provider.Refusal("grant_refused")
        return self.outcome


# ---- the recipe and the wire


def test_the_enrolment_is_the_controller_own_recipe(enrolled):
    fixture, scope = enrolled.fixture, enrolled.scope

    assert (scope["actor_id"], scope["operator_id"]) == (fixture.target.actor_id, fixture.operator_id)
    assert (scope["guard_digest"], scope["dispatcher_digest"], scope["policy_digest"]) == (
        fixture.target.guard_digest, fixture.target.dispatcher_digest, fixture.plan.policy_digest)
    assert scope["check_plan_digest"] == core.identity(fixture.plan)  # what the controller compares in attest
    assert scope["server"] == {"account": fixture.server.account, "port": fixture.server.port,
                               "identity": fixture.server.identity, "known_hosts": fixture.server.known_hosts}
    assert (scope["host"], scope["repository"]) == (ORIGIN.removeprefix("https://"), REPOSITORY)
    assert intent(enrolled)["target"] == {"binding": scope["binding"], "target_ref": TARGET,
                                          "actor_id": scope["actor_id"], "guard_digest": scope["guard_digest"],
                                          "dispatcher_digest": scope["dispatcher_digest"]}


@pytest.mark.parametrize("fault", ["schema", "kind", "missing_server", "account_in_origin", "version",
                                   "path_with_parent", "check_shape", "public_file", "link"])
def test_a_recipe_that_is_not_one_consumer_block_in_custody_is_refused(enrolled, fault):
    recipe = enrolled.custody / "initiative-runtime.json"
    document = json.loads(recipe.read_text())
    block = document["forgejo"]
    if fault == "schema":
        document["schema_version"] = 4
    elif fault == "kind":
        block["kind"] = "fixture"
    elif fault == "missing_server":
        del block["server"]
    elif fault == "account_in_origin":
        block["binding"]["origin"] = "https://user@forge.example.invalid"
    elif fault == "version":
        block["binding"]["version"] = "15.0.11"
    elif fault == "path_with_parent":
        block["server"]["identity"] = "/keys/../etc/passwd"
    elif fault == "check_shape":
        block["checks"][0].pop("definition_digest")
    if fault not in ("public_file", "link"):
        recipe.write_text(json.dumps(document))
    elif fault == "public_file":
        recipe.chmod(0o640)
    if fault == "link":
        recipe.rename(enrolled.custody / "moved.json")
        recipe.symlink_to(enrolled.custody / "moved.json")

    with pytest.raises(provider.Refusal):
        provider.enrollment(enrolled.custody)


@pytest.mark.parametrize("operation", ["attest", "ref", "commit", "ancestor", "http", "ci_execution",
                                       "merge_preconditions"])
def test_each_operation_is_served_through_one_validated_envelope(enrolled, operation):
    native = FakeNative(enrolled.custody)
    request: dict = {}
    if operation == "attest":
        enrolled_server(native)
    if operation == "ref":
        request, native.remote = {"ref": TARGET}, {TARGET: BASE}
    if operation in ("commit", "ancestor"):
        request = {"oid": HEAD} if operation == "commit" else {"ancestor": BASE, "descendant": HEAD}
        native.objects[HEAD] = {"oid": HEAD, "parents": [BASE], "tree": TREE}
        native.remote = {TARGET: BASE}
    if operation == "http":
        request = {"method": "GET", "path": API + "pulls/7", "body": None}
        native.answers[("GET", API + "pulls/7")] = (200, {}, PULL_ROW)
    if operation == "ci_execution":
        request = dict(zip(("subject", "check"), execution(enrolled)[:2]))
    if operation == "merge_preconditions":
        admitted(enrolled, native)
        request = preconditions(enrolled)

    serve(enrolled, operation, request, native)


@pytest.mark.parametrize("fault, code", [
    ("operation", "unknown_operation"), ("binding", "scope_unbound"), ("target", "scope_unbound"),
    ("schema", "scope_unbound"), ("digest", "invalid_value"), ("float", "invalid_number"),
    ("duplicate", "duplicate_field"), ("not_json", "invalid_json"),
])
def test_an_envelope_that_is_not_this_enrolment_is_refused_before_any_channel_is_used(enrolled, fault, code):
    native = FakeNative(enrolled.custody)
    envelope = wire(enrolled, "attest", {})
    raw = provider._canonical(envelope)
    if fault == "operation":
        envelope["operation"] = "retry_submit"
    elif fault == "binding":
        envelope["binding"] = {**envelope["binding"], "api_account": "another-actor"}
    elif fault == "target":
        envelope["target_ref"] = "refs/heads/release"
    elif fault == "schema":
        envelope["schema_version"] = 2
    elif fault == "digest":
        envelope["fixture_digest"] = "not-a-digest"
    elif fault == "float":
        raw = raw.replace(b'"schema_version":1', b'"schema_version":1.0')
    elif fault == "duplicate":
        raw = raw[:-1] + b',"schema_version":1}'
    elif fault == "not_json":
        raw = b"{"
    if fault not in {"float", "duplicate", "not_json"}:
        raw = provider._canonical(envelope)
    program = provider.Provider(enrolled.scope, {}, native, now=NOW)

    with pytest.raises(provider.Refusal, match=f"^{code}$"):
        program.serve(provider._decode(raw))
    assert native.calls == []


@pytest.mark.parametrize("operation, payload, code", [
    ("attest", {"ref": TARGET}, "invalid_fields"),
    ("ref", {"ref": "refs/tags/v1"}, "invalid_ref"),
    ("ref", {"ref": "refs/heads/../main"}, "invalid_ref"),
    ("ref", {"ref": TARGET, "extra": 1}, "invalid_fields"),
    ("commit", {"oid": "z" * 40}, "invalid_value"),
    ("commit", {"oid": "0" * 40}, "invalid_object_id"),
    ("ancestor", {"ancestor": BASE}, "invalid_fields"),
])
def test_a_malformed_request_is_refused_before_any_channel_is_used(enrolled, operation, payload, code):
    native = FakeNative(enrolled.custody)

    with pytest.raises(provider.Refusal, match=f"^{code}$"):
        serve(enrolled, operation, payload, native)
    assert native.calls == []


# ---- attest


def enrolled_server(native, rule=RULE, *, repository=None):
    native.answers.update({("GET", "/api/v1/user"): (200, {}, {"id": ACTOR}),
                           ("GET", API.rstrip("/")): (200, {}, repository or {"id": REPOSITORY_ID, "private": True}),
                           ("GET", API + "branch_protections/main"): (200, {}, rule)})


def test_attest_returns_exactly_what_the_controller_compares_after_proving_the_enrolment_live(enrolled):
    native = FakeNative(enrolled.custody)
    enrolled_server(native)
    fixture, binding = enrolled.fixture, enrolled.scope["binding"]

    result = serve(enrolled, "attest", {}, native)

    expected = {"private": True, "actor_id": fixture.target.actor_id, "operator_id": fixture.operator_id,
                "repository_id": binding["repository_id"], "role": "ordinary", "root_oid": fixture.root_oid,
                "guard_digest": fixture.target.guard_digest, "dispatcher_digest": fixture.target.dispatcher_digest,
                "policy_digest": fixture.plan.policy_digest, "check_plan_digest": core.identity(fixture.plan),
                "version": binding["version"]}
    assert provider._canonical(result) == provider._canonical(expected)
    assert [call[0] for call in native.calls] == ["http", "http", "http", "health"]


@pytest.mark.parametrize("fault, code", [
    ("token_of_another_account", "principal_unproved"), ("public_repository", "repository_unproved"),
    ("other_repository", "repository_unproved"), ("no_rule", "native_read_untrusted"),
    ("admins_unbound", "protection_unproved"), ("direct_push", "protection_unproved"),
])
def test_attest_refuses_when_the_live_enrolment_does_not_hold_and_never_asks_the_guard(enrolled, fault, code):
    native = FakeNative(enrolled.custody)
    rule, repository, user = dict(RULE), None, {"id": ACTOR}
    if fault == "token_of_another_account":
        user = {"id": REVIEWER}
    elif fault == "public_repository":
        repository = {"id": REPOSITORY_ID, "private": False}
    elif fault == "other_repository":
        repository = {"id": REPOSITORY_ID + 1, "private": True}
    elif fault == "admins_unbound":
        rule["apply_to_admins"] = False
    elif fault == "direct_push":
        rule["enable_push"] = True
    enrolled_server(native, rule, repository=repository)
    native.answers[("GET", "/api/v1/user")] = (200, {}, user)
    if fault == "no_rule":
        native.answers[("GET", API + "branch_protections/main")] = (404, {}, {"message": "404"})

    with pytest.raises(provider.Refusal, match=f"^{code}$"):
        serve(enrolled, "attest", {}, native)
    assert all(call[0] != "health" for call in native.calls)


def test_attest_refuses_when_the_installed_guard_no_longer_matches_its_receipt(enrolled):
    native = FakeNative(enrolled.custody)
    enrolled_server(native)
    native.healthy = False

    with pytest.raises(provider.Refusal, match="^guard_unverified$"):
        serve(enrolled, "attest", {}, native)
    assert native.calls[-1] == ("health",)


# ---- server objects


def test_refs_come_from_the_server_and_objects_from_the_private_store(enrolled):
    native = FakeNative(enrolled.custody)
    native.remote = {TARGET: BASE}
    native.objects[HEAD] = {"oid": HEAD, "parents": [PREVIOUS], "tree": TREE}

    assert serve(enrolled, "ref", {"ref": TARGET}, native) == BASE
    assert serve(enrolled, "ref", {"ref": SOURCE}, native) is None
    assert serve(enrolled, "commit", {"oid": HEAD}, native) == {"oid": HEAD, "parents": [PREVIOUS], "tree": TREE}
    assert serve(enrolled, "ancestor", {"ancestor": BASE, "descendant": HEAD}, native) is True
    assert ("fetch", TARGET) in native.calls


def test_object_reads_fetch_the_heads_that_carry_every_claimed_source(enrolled):
    native = FakeNative(enrolled.custody)
    native.objects[HEAD] = {"oid": HEAD, "parents": [PREVIOUS], "tree": TREE}
    other = "c" * 64
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "source", SOURCE_RECORD)
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "admission", ADMISSION)
    claim(enrolled.custody, enrolled.digest, other, "source", {**SOURCE_RECORD, "ref": "refs/heads/other"})
    native.remote = {TARGET: BASE, SOURCE: HEAD, "refs/heads/other": HEAD, "refs/pull/7/head": HEAD}

    serve(enrolled, "commit", {"oid": HEAD}, native)

    assert ("fetch", TARGET, "refs/heads/other", SOURCE, "refs/pull/7/head") in native.calls


def test_a_source_claim_with_a_malformed_reference_is_skipped_not_sent(enrolled):
    native = FakeNative(enrolled.custody)
    native.objects[HEAD] = {"oid": HEAD, "parents": [PREVIOUS], "tree": TREE}
    native.remote = {TARGET: BASE}
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "source", {**SOURCE_RECORD, "ref": "+refs/x:refs/y"})

    serve(enrolled, "commit", {"oid": HEAD}, native)

    assert ("fetch", TARGET) in native.calls and all("refs/x" not in call for call in native.calls)


@pytest.mark.parametrize("proof, code", [
    ({"oid": HEAD, "parents": [BASE] * 65, "tree": TREE}, "commit_unbound"),
    ({"oid": PREVIOUS, "parents": [BASE], "tree": TREE}, "object_unbound"),
    ({"oid": HEAD, "parents": [BASE], "tree": "g" * 40}, "invalid_value"),
])
def test_an_object_proof_that_does_not_bind_is_refused(enrolled, proof, code):
    native = FakeNative(enrolled.custody)
    native.objects[HEAD] = proof
    native.remote = {TARGET: BASE}

    with pytest.raises(provider.Refusal, match=f"^{code}$"):
        serve(enrolled, "commit", {"oid": HEAD}, native)


def test_a_claim_of_another_enrolment_or_a_public_file_is_refused(enrolled):
    native = FakeNative(enrolled.custody)
    native.remote = {TARGET: BASE}
    claim(enrolled.custody, "0" * 64, ACTIVATION, "source", SOURCE_RECORD)
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "push-claim", {"source": "f" * 64})

    with pytest.raises(provider.Refusal, match="^claim_changed$"):
        provider.claims(enrolled.custody, enrolled.digest)
    (enrolled.custody / "forgejo-initiative" / ACTIVATION / "source.json").unlink()
    (enrolled.custody / "forgejo-initiative" / ACTIVATION / "push-claim.json").chmod(0o644)
    with pytest.raises(provider.Refusal, match="^private_file_invalid$"):
        provider.claims(enrolled.custody, enrolled.digest)


# ---- bounded HTTP


def test_reads_are_the_three_the_controller_admits_projected_and_bounded(enrolled):
    native = FakeNative(enrolled.custody)
    status = {"id": 5, "status": "success", "context": "fixture/required", "creator": {"id": 61, "login": "ci",
               "admin": True}, "created_at": "2026-12-01T00:00:00Z", "target_url": ORIGIN + "/fixture/reference/pulls/7",
               "internal": "dropped"}
    native.answers.update({
        ("GET", API + "pulls/7"): (200, {"Link": "<next>", "X-Total-Count": "1", "Set-Cookie": "secret"}, PULL_ROW),
        ("GET", API + "pulls?state=all&page=1&limit=50"): (200, {}, [PULL_ROW]),
        ("GET", API + f"statuses/{HEAD}?page=1&limit=50"): (200, {}, [status]),
    })

    one = serve(enrolled, "http", {"method": "GET", "path": API + "pulls/7", "body": None}, native)
    listed = serve(enrolled, "http", {"method": "GET", "path": API + "pulls?state=all&page=1&limit=50", "body": None},
                   native)
    statuses = serve(enrolled, "http", {"method": "GET", "path": API + f"statuses/{HEAD}?page=1&limit=50", "body": None},
                     native)

    assert one == {"status": 200, "headers": {"link": "<next>", "x-total-count": "1"}, "value": PULL_ROW}
    assert listed == {"status": 200, "headers": {}, "value": [PULL_ROW]}
    assert statuses["value"] == [{**{key: value for key, value in status.items() if key != "internal"},
                                  "creator": {"id": 61, "login": "ci"}}]


@pytest.mark.parametrize("method, path, body", [
    ("GET", "/api/v1/user", None), ("GET", API + "pulls/7/reviews", None), ("GET", API + "branches", None),
    ("GET", API + "pulls?state=closed&page=1&limit=50", None), ("GET", API + "pulls?state=all&page=1&limit=25", None),
    ("GET", API + "pulls/7", {"x": 1}), ("DELETE", API + "pulls/7", None), ("GET", "https://another.invalid/", None),
    ("POST", API + "branches", {"name": "x"}), ("POST", API + "pulls", {}),
])
def test_any_other_request_is_refused_before_it_is_sent(enrolled, method, path, body):
    native = FakeNative(enrolled.custody)

    with pytest.raises(provider.Refusal):
        serve(enrolled, "http", {"method": method, "path": path, "body": body}, native)
    assert native.calls == []


def test_a_native_refusal_carries_no_rows_and_an_untrusted_projection_is_refused(enrolled):
    native = FakeNative(enrolled.custody)
    native.answers[("GET", API + "pulls/7")] = (404, {"X-Total-Count": "0"}, {"message": "not found"})
    native.answers[("GET", API + "pulls?state=all&page=1&limit=50")] = (200, {}, "not a row")

    assert serve(enrolled, "http", {"method": "GET", "path": API + "pulls/7", "body": None}, native) == {
        "status": 404, "headers": {"x-total-count": "0"}, "value": None}
    with pytest.raises(provider.Refusal, match="^native_projection_untrusted$"):
        serve(enrolled, "http", {"method": "GET", "path": API + "pulls?state=all&page=1&limit=50", "body": None}, native)


def test_a_pull_request_is_created_only_for_a_claimed_source_with_the_recipe_title(enrolled):
    native = FakeNative(enrolled.custody)
    native.answers[("POST", API + "pulls")] = (201, {}, PULL_ROW)
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "source", SOURCE_RECORD)
    for extra in ({}, {"push-claim": {"source": "f" * 64}}):  # the push claim does not admit a pull request
        for kind, value in extra.items():
            claim(enrolled.custody, enrolled.digest, ACTIVATION, kind, value)
        native.calls.clear()
        with pytest.raises(provider.Refusal, match="^effect_authority_unproved$"):
            serve(enrolled, "http", create(enrolled), native)
        assert native.calls == []
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "publication-claim", {"source": "f" * 64})
    native.remote.update({TARGET: BASE, SOURCE: HEAD})

    assert serve(enrolled, "http", create(enrolled), native)["status"] == 201
    assert native.calls[-1] == ("http", "POST", API + "pulls", create(enrolled)["body"])
    default_title = {**create(enrolled), "body": {**create(enrolled)["body"], "title": "DBSCTR candidate cccccccccccc"}}
    with pytest.raises(provider.Refusal, match="^create_scope$"):  # the recipe names another title
        serve(enrolled, "http", default_title, native)
    native.remote[SOURCE] = PREVIOUS
    with pytest.raises(provider.Refusal, match="^native_refs_changed$"):
        serve(enrolled, "http", create(enrolled), native)
    assert native.calls.count(("http", "POST", API + "pulls", create(enrolled)["body"])) == 1


def test_a_merge_is_submitted_only_for_the_claimed_submission_of_the_admitted_pull(enrolled):
    native = FakeNative(enrolled.custody)
    message = "PushRejected with remote message: exact-base guard denied: authority"
    native.answers[("POST", API + "pulls/7/merge")] = (409, {}, {"message": message})
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "source", SOURCE_RECORD)
    for kinds in (("admission",), ("merge-claim",)):  # each claim alone admits nothing
        for kind in kinds:
            value = ADMISSION if kind == "admission" else {"operation_id": "6" * 32, "intent": "f" * 64}
            claim(enrolled.custody, enrolled.digest, ACTIVATION, kind, value)
        native.calls.clear()
        with pytest.raises(provider.Refusal, match="^effect_authority_unproved$"):
            serve(enrolled, "http", merge_request(enrolled), native)
        assert native.calls == []
        if kinds == ("admission",):
            (enrolled.custody / "forgejo-initiative" / ACTIVATION / "admission.json").unlink()
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "admission", ADMISSION)
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "grant", GRANT)
    native.remote.update({TARGET: BASE, SOURCE: HEAD})
    enrolled_server(native)

    assert serve(enrolled, "http", merge_request(enrolled), native) == {
        "status": 409, "headers": {}, "value": {"message": message}}
    refusal = enrolled.custody / "forgejo-initiative" / ACTIVATION / "merge-refusal.json"
    assert json.loads(refusal.read_bytes())["value"] == {"status": 409, "message": message}
    assert native.calls[-1][:3] == ("http", "POST", API + "pulls/7/merge")
    forced = merge_request(enrolled, body={**merge_request(enrolled)["body"], "force_merge": True})
    with pytest.raises(provider.Refusal, match="^merge_scope$"):
        serve(enrolled, "http", forced, native)
    with pytest.raises(provider.Refusal, match="^expired$"):
        serve(enrolled, "http", merge_request(enrolled, expires_at=NOW), native)
    with pytest.raises(provider.Refusal, match="^effect_authority_unproved$"):
        serve(enrolled, "http", {**merge_request(enrolled), "path": API + "pulls/8/merge"}, native)
    assert len([call for call in native.calls if call[:2] == ("http", "POST")]) == 1


# ---- the feature push


def test_a_feature_head_is_pushed_once_for_a_claimed_source_and_read_back(enrolled):
    native = FakeNative(enrolled.custody)
    native.remote = {TARGET: BASE}
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "source", SOURCE_RECORD)
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "push-claim", {"source": "f" * 64})

    assert serve(enrolled, "push_feature", push(enrolled), native) == HEAD
    assert native.calls[-2] == ("push", "/work/checkout", SOURCE, HEAD)
    assert native.calls[-1] == ("refs", SOURCE)


@pytest.mark.parametrize("fault, code", [
    ("unclaimed", "effect_authority_unproved"), ("expected_old", "push_scope"), ("parent_in_path", "push_scope"),
    ("expired", "expired"), ("exists", "native_refs_changed"), ("base_moved", "native_refs_changed"),
])
def test_a_push_that_is_not_the_claimed_creation_of_one_absent_head_is_refused(enrolled, fault, code):
    native = FakeNative(enrolled.custody)
    native.remote = {TARGET: BASE}
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "source", SOURCE_RECORD)
    if fault != "unclaimed":
        claim(enrolled.custody, enrolled.digest, ACTIVATION, "push-claim", {"source": "f" * 64})
    changes: dict = {}
    if fault == "expected_old":
        changes = {"expected_old": BASE}
    elif fault == "parent_in_path":
        changes = {"checkout": "/work/../checkout"}
    elif fault == "expired":
        changes = {"expires_at": NOW}
    elif fault == "exists":
        native.remote[SOURCE] = HEAD
    elif fault == "base_moved":
        native.remote[TARGET] = PREVIOUS

    with pytest.raises(provider.Refusal, match=f"^{code}$"):
        serve(enrolled, "push_feature", push(enrolled, **changes), native)
    assert ("push", "/work/checkout", SOURCE, HEAD) not in native.calls


# ---- the CI execution record


def test_the_execution_record_is_read_for_the_exact_subject_and_check(enrolled):
    native = FakeNative(enrolled.custody)
    subject, check, record = execution(enrolled)
    request = {"subject": subject, "check": check}

    assert serve(enrolled, "ci_execution", request, native) is None  # nothing recorded yet
    write(enrolled.custody / "forgejo-ci" / (
        provider._identity({"schema_version": 1, "subject": subject, "check": check}) + ".json"),
        {"schema_version": 1, "execution": record})
    assert serve(enrolled, "ci_execution", request, native) == record
    assert native.calls == []


@pytest.mark.parametrize("fault, code", [
    ("check", "ci_check_unbound"), ("plan", "ci_candidate_unbound"), ("generation", "ci_candidate_unbound"),
    ("record_of_another_subject", "ci_execution_unbound"),
])
def test_an_execution_record_that_is_not_bound_to_this_enrolment_is_refused(enrolled, fault, code):
    subject, check, record = execution(enrolled)
    request = {"subject": subject, "check": check}
    name = provider._identity({"schema_version": 1, "subject": subject, "check": check}) + ".json"
    write(enrolled.custody / "forgejo-ci" / name, {"schema_version": 1, "execution": record})
    if fault == "check":
        request["check"] = {**check, "context": "another/required"}
    elif fault == "plan":
        request["subject"]["candidate"]["plan_digest"] = "0" * 64
    elif fault == "generation":
        request["subject"]["candidate"]["generation"] = 2
    elif fault == "record_of_another_subject":
        record = {**record, "subject": {**record["subject"], "pull_number": 8}}
        (enrolled.custody / "forgejo-ci" / name).write_bytes(provider._canonical(
            {"schema_version": 1, "execution": record}))

    with pytest.raises(provider.Refusal, match=f"^{code}$"):
        serve(enrolled, "ci_execution", request, FakeNative(enrolled.custody))


def test_an_execution_record_of_another_schema_is_refused(enrolled):
    subject, check, record = execution(enrolled)
    write(enrolled.custody / "forgejo-ci" / (
        provider._identity({"schema_version": 1, "subject": subject, "check": check}) + ".json"),
        {"schema_version": 2, "execution": record})

    with pytest.raises(provider.Refusal, match="^ci_execution_unbound$"):
        serve(enrolled, "ci_execution", {"subject": subject, "check": check}, FakeNative(enrolled.custody))


# ---- merge preconditions and the grant


def test_preconditions_provision_one_grant_and_return_what_the_controller_reverifies(enrolled):
    native = FakeNative(enrolled.custody)
    admitted(enrolled, native)

    result = serve(enrolled, "merge_preconditions", preconditions(enrolled), native)

    assert result == {"target": intent(enrolled)["target"], "policy_digest": enrolled.fixture.plan.policy_digest,
                      "reviewer_id": None, "reviewed_head": None, "required_approvals": 0, "grant": GRANT}
    assert native.calls[-1] == ("grant", GRANT)
    stored = enrolled.custody / "forgejo-initiative" / ACTIVATION / "grant.json"
    assert stat.S_IMODE(stored.stat().st_mode) == 0o600 and stored.stat().st_nlink == 1
    assert json.loads(stored.read_text()) == {"activation": ACTIVATION, "fixture": enrolled.digest, "value": GRANT}


def test_a_grant_never_outlives_the_ceiling_whichever_deadline_the_controller_sends(enrolled):
    native = FakeNative(enrolled.custody)
    admitted(enrolled, native)

    result = serve(enrolled, "merge_preconditions", preconditions(enrolled, deadline=NOW + 10_000_000), native)

    assert result["grant"] == {**GRANT, "expires_at": NOW + provider.GRANT_CEILING}


def test_a_grant_already_present_is_used_only_while_it_is_this_exact_grant(enrolled):
    native = FakeNative(enrolled.custody)
    admitted(enrolled, native)
    native.outcome = "exists"

    # Present on the server and never recorded here: a conflict, not a retry.
    with pytest.raises(provider.Refusal, match="^grant_conflicts$"):
        serve(enrolled, "merge_preconditions", preconditions(enrolled), native)
    assert not (enrolled.custody / "forgejo-initiative" / ACTIVATION / "grant.json").exists()
    claim(enrolled.custody, enrolled.digest, ACTIVATION, "grant", GRANT)
    # A shorter authorization cannot reuse a grant with a later expiry.
    with pytest.raises(provider.Refusal, match="^grant_conflicts$"):
        serve(enrolled, "merge_preconditions", preconditions(enrolled, deadline=NOW + 200), native)
    result = serve(enrolled, "merge_preconditions", preconditions(enrolled, deadline=NOW + 400), native)
    assert result["grant"] == GRANT and native.calls[-1] == ("grant", GRANT)


@pytest.mark.parametrize("fault, code, granted", [
    ("reservation", "effect_authority_unproved", False), ("expired", "expired", False),
    ("whitelist", "merge_not_allowed_by_rule", False), ("pull_moved", "native_candidate_changed", False),
    ("no_admission", "effect_authority_unproved", False), ("writer", "grant_refused", True),
])
def test_preconditions_refuse_before_any_grant_unless_the_whole_path_holds(enrolled, fault, code, granted):
    native = FakeNative(enrolled.custody)
    rule, pull = dict(RULE), dict(PULL_ROW)
    if fault == "whitelist":
        rule.update(enable_merge_whitelist=True, merge_whitelist_usernames=["someone-else"])
    if fault == "pull_moved":
        pull["head"] = {"ref": "topic", "sha": PREVIOUS}
    admitted(enrolled, native, rule=rule, pull=pull)
    request = preconditions(enrolled)
    if fault == "reservation":
        request["reservation"]["expected_head"] = PREVIOUS
    if fault == "expired":
        request["expires_at"] = NOW
    if fault == "no_admission":
        (enrolled.custody / "forgejo-initiative" / ACTIVATION / "admission.json").unlink()
    if fault == "writer":
        native.outcome = "refused"

    with pytest.raises(provider.Refusal, match=f"^{code}$"):
        serve(enrolled, "merge_preconditions", request, native)
    assert any(call[0] == "grant" for call in native.calls) is granted
    assert not (enrolled.custody / "forgejo-initiative" / ACTIVATION / "grant.json").exists()


def test_a_whitelist_that_names_the_operator_admits_the_merge(enrolled):
    native = FakeNative(enrolled.custody)
    admitted(enrolled, native, rule={**RULE, "enable_merge_whitelist": True,
                                     "merge_whitelist_usernames": ["someone-else", "merge-actor"]})

    result = serve(enrolled, "merge_preconditions", preconditions(enrolled), native)

    assert (result["required_approvals"], result["reviewer_id"], result["reviewed_head"]) == (0, None, None)


@pytest.mark.parametrize("rows, reviewer", [
    ([], None),
    ([review(REVIEWER), review(ACTOR)], None),  # the author's and the merge actor's approval does not count
    ([review(REVIEWER), review(CREATOR)], None),  # nor a CI producer's
    ([review(REVIEWER), review(AUTHOR)], AUTHOR),  # one more independent approver is enough
    ([review(REVIEWER), review(AUTHOR, stale=True)], None),
    ([review(REVIEWER), review(AUTHOR, commit_id=PREVIOUS)], None),
    ([review(REVIEWER), review(AUTHOR, dismissed=True)], None),
])
def test_required_approvals_need_enough_independent_approvals_of_the_exact_head(enrolled, rows, reviewer):
    native = FakeNative(enrolled.custody)
    admitted(enrolled, native, rule={**RULE, "required_approvals": 2})
    native.answers[("GET", API + "pulls/7/reviews")] = (200, {}, rows)

    result = serve(enrolled, "merge_preconditions", preconditions(enrolled), native)

    if reviewer is None:
        assert result is None and all(call[0] != "grant" for call in native.calls)
    else:
        assert (result["reviewer_id"], result["reviewed_head"], result["required_approvals"]) == (AUTHOR, HEAD, 2)
        assert native.calls[-1] == ("grant", GRANT)


# ---- the native channels against a local repository and a recorded stand-in


def git(*arguments, cwd=None):
    environment = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                   "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
    return subprocess.run(["git", *(("-C", str(cwd)) if cwd else ()), *arguments], check=True, capture_output=True,
                          text=True, env=environment, timeout=60).stdout.strip()


@pytest.fixture
def native(enrolled, tmp_path, monkeypatch):
    """The real channels against a local bare repository standing in for the server."""
    server, checkout = tmp_path / "server.git", tmp_path / "checkout"
    git("init", "--bare", "--quiet", str(server))
    git("clone", "--quiet", str(server), str(checkout))
    (checkout / "file").write_text("one\n")
    git("add", "file", cwd=checkout)
    git("commit", "--quiet", "-m", "one", cwd=checkout)
    base = git("rev-parse", "HEAD", cwd=checkout)
    git("branch", "-M", "main", cwd=checkout)
    git("push", "--quiet", "origin", "main", cwd=checkout)
    git("checkout", "--quiet", "-b", "topic", cwd=checkout)
    (checkout / "file").write_text("two\n")
    git("commit", "--quiet", "-am", "two", cwd=checkout)
    head = git("rev-parse", "HEAD", cwd=checkout)
    directory = tmp_path / "credentials.service"
    directory.mkdir(mode=0o700)
    (directory / "forgejo-operator").write_text("not-a-token-operator\n")
    (directory / "forgejo-operator").chmod(0o400)
    # The program allows only HTTPS to a remote; the stand-in server is a local path.
    monkeypatch.setitem(provider.GIT_ENVIRONMENT, "GIT_ALLOW_PROTOCOL", "https:file")
    channels = provider.Native(enrolled.scope, enrolled.custody, directory, remote=str(server))
    return SimpleNamespace(channels=channels, server=server, checkout=checkout, base=base, head=head,
                           directory=directory, work=tmp_path)


def test_the_store_reads_server_heads_and_raw_objects_with_nothing_substituted(native):
    channels, base, head = native.channels, native.base, native.head

    assert channels.refs(["refs/heads/main", "refs/heads/topic"]) == {"refs/heads/main": base}
    channels.fetch(["refs/heads/main"])
    assert channels.object(base) == {"oid": base, "parents": [],
                                     "tree": git("rev-parse", f"{base}^{{tree}}", cwd=native.checkout)}
    assert channels.ancestor(base, base) is True
    store = channels.store
    assert not (store / "info" / "grafts").exists()
    assert stat.S_IMODE(store.stat().st_mode) == 0o700 and not any(
        (Path(root) / name).lstat().st_mode & 0o077
        for root, names, files in os.walk(store) for name in (*names, *files))
    # The commit that only the checkout has is not in the store until the server has it.
    with pytest.raises(provider.Refusal, match="^git_refused$"):
        channels.object(head)


def test_a_head_is_pushed_from_the_checkout_objects_and_cannot_replace_an_existing_head(native):
    channels, head = native.channels, native.head

    channels.push(str(native.checkout), "refs/heads/topic", head)

    assert channels.refs(["refs/heads/topic"]) == {"refs/heads/topic": head}
    assert git("rev-parse", "refs/heads/topic", cwd=native.server) == head
    git("update-ref", "refs/heads/topic", native.base, cwd=native.checkout)
    with pytest.raises(provider.Refusal, match="^git_refused$"):  # the lease: the head must not exist
        channels.push(str(native.checkout), "refs/heads/topic", native.base)
    assert git("rev-parse", "refs/heads/topic", cwd=native.server) == head
    with pytest.raises(subprocess.CalledProcessError):  # it served the push, but the store did not keep it
        git("--git-dir", str(channels.store), "cat-file", "-t", head)
    with pytest.raises(provider.Refusal, match="^checkout_unbound$"):
        channels.push(str(native.checkout), "refs/heads/absent", head)
    (channels.store / "info" / "grafts").write_text("")
    with pytest.raises(provider.Refusal, match="^store_substituted$"):
        channels.fetch(["refs/heads/main"])


def test_the_helper_answers_one_host_from_the_credential_file_and_carries_no_token(native):
    setting = native.channels._credential()
    helper = setting["GIT_CONFIG_VALUE_1"]

    assert setting["GIT_CONFIG_KEY_0"] == "credential.helper" and setting["GIT_CONFIG_VALUE_0"] == ""
    assert str(native.directory) in helper and "not-a-token" not in helper
    answer = subprocess.run(["git", "credential", "fill"], env={**provider.GIT_ENVIRONMENT, **setting},
                            input=f"protocol=https\nhost={ORIGIN.removeprefix('https://')}\npath=x\n",
                            capture_output=True, text=True, check=True, timeout=30).stdout
    assert answer.endswith("username=git-actor\npassword=not-a-token-operator\n")
    for operation, description in (("get", "protocol=https\nhost=another.invalid\n"),
                                   ("store", f"protocol=https\nhost={ORIGIN.removeprefix('https://')}\n")):
        assert subprocess.run(["sh", "-c", helper.removeprefix("!") + ' "$1"', "helper", operation],
                              input=description, capture_output=True,
                              text=True, check=True, timeout=30).stdout == ""


def stand_in(work, *, code=0, out="", err=""):
    """A stand-in for the Secure Shell client that records how it was called and answers as told."""
    record, script = work / "ssh.json", work / "ssh"
    script.write_text(f"#!{sys.executable}\nimport json, os, sys\nsys.stdout.write({out!r})\nsys.stderr.write({err!r})\n"
                      f"open({str(record)!r}, 'w').write(json.dumps({{'argv': sys.argv[1:], 'stdin': sys.stdin.read(), "
                      "'environment': dict(os.environ)}))\n"
                      f"sys.exit({code})\n")
    script.chmod(0o700)
    return script, record


def test_the_guard_is_verified_and_the_grant_submitted_over_one_fixed_ssh_trust(enrolled, native, monkeypatch):
    script, record = stand_in(native.work, out=json.dumps(
        {"checks": {"config": True, "generated_hooks": True, "guard": True, "wrapper": True}, "status": "ok"}))
    monkeypatch.setattr(provider, "SSH", str(script))
    server, hostname = enrolled.scope["server"], enrolled.scope["hostname"]
    native.channels.health()
    health = json.loads(record.read_text())
    native.channels.grant(GRANT)
    granted = json.loads(record.read_text())
    options = list(provider.SSH_OPTIONS)

    for call in (health, granted):
        assert call["argv"][:len(options)] == options
        assert call["argv"][len(options):-1] == [
            "-p", str(server["port"]), "-i", server["identity"], "-o",
            'UserKnownHostsFile="' + server["known_hosts"] + '"',
            f"{server['account']}@{hostname}"]
        assert {"HOME", "SSH_AUTH_SOCK", provider.CREDENTIAL_VARIABLE}.isdisjoint(call["environment"])
        assert call["environment"]["PATH"] == "/usr/local/bin:/usr/bin:/bin"
    assert health["argv"][-1] == '"$HOME/.local/bin/pi-forgejo-guard" --repository fixture/reference health'
    assert health["stdin"] == ""
    assert granted["argv"][-1] == '"$HOME/.local/bin/pi-forgejo-guard" --repository fixture/reference grant'
    assert granted["stdin"] == provider._canonical(GRANT).decode()
    for option in ("BatchMode=yes", "StrictHostKeyChecking=yes", "IdentitiesOnly=yes", "IdentityAgent=none",
                   "ControlPath=none", "ProxyCommand=none", "ForwardAgent=no", "PermitLocalCommand=no"):
        assert option in options


@pytest.mark.parametrize("code, err, expected", [
    (0, "", "created"),
    (1, "pi-forgejo-guard refused: the grant already exists.\n", "exists"),
    (1, "pi-forgejo-guard refused: a grant field that must be an integer is not one.\n", "grant_refused"),
    (255, "ssh: connect to host port 22: Connection refused\n", "grant_refused"),
])
def test_the_writer_answer_is_read_from_its_own_line_and_nothing_else(enrolled, native, monkeypatch, code, err,
                                                                     expected):
    script, _ = stand_in(native.work, code=code, err=err)
    monkeypatch.setattr(provider, "SSH", str(script))

    if expected in ("created", "exists"):
        assert native.channels.grant(GRANT) == expected
    else:
        with pytest.raises(provider.Refusal, match=f"^{expected}$"):
            native.channels.grant(GRANT)


@pytest.mark.parametrize("code, out", [
    (0, "not json"), (0, json.dumps({"status": "drift"})),
    (0, json.dumps({"checks": {"config": True}, "status": "ok"})), (1, ""),
])
def test_a_guard_health_that_is_not_the_full_receipt_check_is_refused(enrolled, native, monkeypatch, code, out):
    script, _ = stand_in(native.work, code=code, out=out)
    monkeypatch.setattr(provider, "SSH", str(script))

    with pytest.raises(provider.Refusal, match="^guard_unverified$"):
        native.channels.health()


# ---- the real program, as the controller runs it


def program_for_test(service_root):
    # The isolated child cannot inherit pytest monkeypatches. Substitute the
    # systemd-owned directory root in a copy of the byte-pinned program.
    source = PROGRAM.read_text()
    original = 'return Path("/run/user") / str(os.getuid()) / "credentials"'
    assert source.count(original) == 1
    return source.replace(original, f"return Path({str(service_root)!r})").encode()


def run(enrolled, executable, directory, operation, request, *, raw=None, variable=True):
    environment = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "PYTHONIOENCODING": "utf-8"}
    if variable:
        environment[provider.CREDENTIAL_VARIABLE] = str(directory)
    envelope = raw if raw is not None else provider._canonical(wire(enrolled, operation, request))
    return subprocess.run([sys.executable, "-I", "-B", str(executable)], input=envelope, capture_output=True,
                          cwd=enrolled.custody, env=environment, timeout=120)


def test_the_real_program_reads_its_recipe_and_answers_in_isolated_mode(enrolled, service_root, service_directory,
                                                                      tmp_path):
    executable = tmp_path / "provider.py"
    executable.write_bytes(program_for_test(service_root))
    subject, check, record = execution(enrolled)
    write(enrolled.custody / "forgejo-ci" / (
        provider._identity({"schema_version": 1, "subject": subject, "check": check}) + ".json"),
        {"schema_version": 1, "execution": record})

    result = run(enrolled, executable, service_directory, "ci_execution", {"subject": subject, "check": check})

    assert (result.returncode, result.stderr) == (0, b"")
    assert result.stdout == provider._canonical(
        {"schema_version": 1, "fixture_digest": enrolled.digest, "result": record})


@pytest.mark.parametrize("fault", ["variable", "directory", "unknown_operation", "empty"])
def test_the_real_program_refuses_with_one_fixed_code_and_nothing_else(enrolled, service_root, service_directory,
                                                                     tmp_path, fault):
    executable = tmp_path / "provider.py"
    executable.write_bytes(program_for_test(service_root))
    subject, check, _ = execution(enrolled)
    directory, raw = service_directory, None
    if fault == "variable":
        directory = None
    elif fault == "directory":
        directory = tmp_path / "missing.service"
    elif fault == "unknown_operation":
        raw = provider._canonical(wire(enrolled, "retry_verify", {}))
    else:
        raw = b""

    result = run(enrolled, executable, directory, "ci_execution", {"subject": subject, "check": check}, raw=raw,
                 variable=directory is not None)

    assert (result.returncode, result.stdout) == (1, b"")
    assert re.fullmatch(REFUSAL, result.stderr.decode()) is not None
    text = result.stderr.decode()
    assert str(enrolled.custody) not in text and str(service_directory) not in text
    assert TOKENS["forgejo-operator"] not in text


def test_the_controller_bridge_drives_the_real_program_for_one_read(tmp_path, credentials, service_root,
                                                                  service_directory, monkeypatch):
    name = "forgejo_provider.py"
    program = program_for_test(service_root)
    monkeypatch.setattr(auto, "package_program", lambda _: program)
    block = consumer_block(Fixture(), credentials, provider_program=name,
                           bridge_digest=sha256(auto.package_program(name)).hexdigest())
    fixture = initiative_service.parse_recipe(recipe_document(tmp_path, block)).forgejo
    (tmp_path / ".git").mkdir()
    custody = lifecycle.Custody(tmp_path / ".git")
    custody._write(custody.directory / "initiative-runtime.json", provider._canonical(recipe_document(tmp_path, block)))
    bridge = bridge_module.Bridge(custody, fixture, auto.CredentialDirectory(str(service_directory)))
    native = Fixture()
    candidate = replace(native.intent.subject.candidate, generation=1)

    assert bridge.current_execution(replace(native.intent.subject, candidate=candidate), fixture.plan.checks[0]) is None


def test_the_managed_source_names_no_prototype_identity():
    source = PROGRAM.read_text()

    for identifier in ("fixture/reference", "dbsctr-fixture-", "merge-actor", "git-actor", "pi400", "ts.net",
                       "tommi", "Saltiola7", "/run/user/1000"):
        assert identifier not in source, identifier
