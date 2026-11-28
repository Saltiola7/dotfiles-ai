"""Draft-only batches derive their recipe and qualification without Auto enrollment.

Real Git checkouts, grants and journals; synthetic GitHub transport and a
stand-in for the qualified loopback service. No owner recipe or witness file
is written by the fixture.
"""
import hashlib
import io
import json
from dataclasses import replace
from pathlib import Path

import pytest

import test_dbsctrctl as fixtures
from test_draft_worker_batch import Fixture, selection
from test_initiative_local_launch import launch
from test_initiative_managed_registration import HeldWriter
from test_integration_initiative_authority import APPROVED_AT, NOW, EXPIRES
from integration_coordinator import draft_worker_batch as batch, initiative_opencode as native


MANIFEST = "docs/initiatives/test/MANIFEST.json"
PLAN = "docs/initiatives/test/cycle.plan.json"
ROUTE = {"providerID": "fixture", "modelID": "model", "variants": [{"id": "medium"}]}


class Service:
    """One qualified loopback service instance and the models it serves."""

    def __init__(self):
        self.pid, self.endpoint, self.models = 4321, "http://127.0.0.1:8400", [ROUTE]
        self.real_discover = None

    def discover(self):
        return "2.3.2", {"endpoint": self.endpoint, "pid": self.pid,
                         "environment": {"OPENCODE_PASSWORD": "fixture"},
                         "identity": hashlib.sha256(f"{self.endpoint}:{self.pid}".encode()).hexdigest()}


@pytest.fixture
def enrolled(launch, monkeypatch):
    helper, fixture, args = launch
    repo = fixture.repo
    (repo / PLAN).write_bytes(Path(args.plan).read_bytes())
    manifest = json.loads((repo / MANIFEST).read_text())
    manifest["slices"][0]["artifacts"].append(PLAN)
    (repo / MANIFEST).write_text(json.dumps(manifest))
    helper.git(repo, "add", str(repo / PLAN), MANIFEST)
    helper.git(repo, "commit", "-m", "committed slice plan")
    task = fixture.native_task.parent / "slice-task"
    helper.git(repo, "worktree", "add", "-b", "dbsctr/test/local-1", str(task), "origin/main")
    helper.git(task, "branch", "--set-upstream-to", "origin/main")
    service = Service()
    service.real_discover = helper.DraftWorkerRuntime._discover_service
    monkeypatch.setattr(helper.DraftWorkerRuntime, "_discover_service", service.discover)
    # The launch fixture pins root_dir to one checkout; registration follows the real cwd.
    monkeypatch.setattr(helper, "root_dir", lambda: Path(helper.subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], text=True).strip()))
    monkeypatch.setattr(native.LoopbackTransport, "qualification", lambda self: self._approved)
    monkeypatch.setattr(native.LoopbackTransport, "request", lambda self, method, path, payload=None:
                        native.Response(200, {"data": service.models}))
    monkeypatch.setattr(helper, "github_json", lambda *args: "example")
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env:
                        [helper.git(root, "rev-parse", "origin/main").stdout.strip(), ref]
                        if ref == "refs/heads/main" else [])
    monkeypatch.setattr(helper, "now", lambda: NOW)
    monkeypatch.setattr(helper, "integration_birth_enrollment", lambda *a, **kw: None)
    spec = {"slice-a": {"cycle_id": "local-1", "risk": "critical", "write_set": ["tests/owned"],
                        "shared_resources": [], "agent": "build", "model": "fixture/model", "variant": "medium"}}
    request = {"source": str(repo), "manifest": MANIFEST, "base_branch": "main",
               "github_account": "example", "writer_agent": "build", "claims": spec}
    return helper, fixture, request, spec, service, task


def accept(runtime, spec):
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    return review, batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"],
                                lambda: NOW, approval="agent-confirmed")


def test_preview_derives_recipe_without_owner_files_and_writes_nothing(enrolled):
    helper, fixture, request, spec, _service, task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    graph, recipe = review["graph"], review["graph"]["recipe"]
    committed = subprocess_bytes(helper, fixture, PLAN)
    assert graph["schema_version"] == 3 and graph["enrollment"] == "draft_only"
    assert graph["base_branch"] == "main" and graph["root_oid"] == review["proposal"]["binding"]["root_oid"]
    assert recipe["schema_version"] == 1 and recipe["authority_checkout"] == str(fixture.repo)
    assert recipe["github_account"] == "example" and recipe["writer_agent"] == "build"
    assert recipe["slices"] == {"slice-a": {
        "branch": "dbsctr/test/local-1", "cycle_id": "local-1", "context": "test",
        "risk": "critical", "plan_path": PLAN, "plan_digest": hashlib.sha256(committed.encode()).hexdigest()}}
    assert graph["workers"]["slice-a"]["checkout"] == str(task)
    assert review["proposal"]["allowed_operations"] == ["launch"]
    assert review["proposal"]["operator_id"] == "github-actor-example"
    assert not runtime.custody.directory.exists()
    assert not (fixture.repo / ".git/dbsctr/cycles/local-1.json").exists()


def subprocess_bytes(helper, fixture, path):
    return helper.git(fixture.repo, "--no-replace-objects", "show", "HEAD:" + path).stdout


@pytest.mark.parametrize("missing,error", [
    ("service", RuntimeError), ("actor", RuntimeError), ("route", RuntimeError), ("cycle", ValueError),
    ("plan", RuntimeError), ("checkout", RuntimeError)])
def test_unqualified_preview_refuses_before_any_private_write(enrolled, monkeypatch, missing, error):
    helper, fixture, request, spec, service, task = enrolled
    expected = {"service": "qualification is unavailable", "actor": "authenticated GitHub actor",
                "route": "route is unavailable", "cycle": "invalid draft slice claims",
                "plan": "exactly one committed applicability plan",
                "checkout": "exactly one prepared Worktrunk checkout"}[missing]
    if missing == "service":
        def unavailable(*_):
            raise ValueError("native_service_unavailable")
        import runpy
        monkeypatch.setattr(helper.DraftWorkerRuntime, "_discover_service", service.real_discover)
        monkeypatch.setattr(runpy, "run_path", lambda path: {"_opencode_connection": unavailable})
    elif missing == "actor":
        monkeypatch.setattr(helper, "github_json", lambda *args: "someone-else")
    elif missing == "route":
        service.models = []
    elif missing == "cycle":
        spec["slice-a"].pop("cycle_id")
    elif missing == "plan":
        manifest = json.loads((fixture.repo / MANIFEST).read_text())
        manifest["slices"][0]["artifacts"].remove(PLAN)
        (fixture.repo / MANIFEST).write_text(json.dumps(manifest))
        helper.git(fixture.repo, "commit", "-am", "plan no longer declared")
    else:
        helper.git(fixture.repo, "worktree", "remove", str(task))
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    with pytest.raises(error, match=expected):
        batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    assert not runtime.custody.directory.exists()


def test_one_approval_registers_real_cycle_and_resumes_across_a_service_restart(enrolled, monkeypatch):
    helper, fixture, request, spec, service, task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    writer = HeldWriter(batch.journal(runtime.custody, grant, "slice-a"))
    writer.release_locked = True
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer", lambda self, item: writer)
    assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "release_accepted"
    record = helper.load(task)[1]
    assert record["initiative_approval"]["method"] == "initiative_auto"
    assert record["delivery_intent"] == "draft_pr" and record["risk"] == "critical"
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    first = batch.build(runtime, grant, lambda: NOW)
    assert {item["state"] for item in first.values()} == {"dispatched"}

    # A later process, a restarted service and no request arguments reattach the same worker.
    service.pid, service.endpoint = 8765, "http://127.0.0.1:8500"
    resumed = helper.DraftWorkerRuntime(fixture.native_task)
    assert batch.build(resumed, grant, lambda: NOW) == first
    assert len(writer.created) == 1
    activation = batch.journal(resumed.custody, grant, "slice-a").execution(grant, "slice-a").activation
    assert resumed.require_operation(activation, "launch").cycle_id == "local-1"
    assert not (resumed.custody.directory / "initiative-runtime.json").exists()
    assert not (resumed.custody.directory / "initiative-native-qualification.json").exists()
    assert resumed.custody.optional_link("birth", "local-1") is None


def test_changed_installed_writer_cannot_resume(enrolled, monkeypatch):
    helper, fixture, request, spec, _service, _task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    monkeypatch.setattr(runtime, "running_identities", lambda: ("f" * 64, "0" * 64))
    with pytest.raises(ValueError, match="binding changed"):
        batch.build(runtime, grant, lambda: NOW)


def test_cli_passes_draft_only_request_and_reads_claims_from_stdin(launch, tmp_path, monkeypatch, capsys):
    helper, fixture, _ = launch
    seen = []
    monkeypatch.setattr(helper, "DraftWorkerRuntime",
                        lambda root, request=None: seen.append(request) or Fixture(tmp_path))
    monkeypatch.setattr(helper, "now", lambda: NOW)
    monkeypatch.setattr(helper.sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(selection()).encode())))
    options = ["--source", str(fixture.repo), "--manifest", MANIFEST, "--base-branch", "main",
               "--github-account", "example", "--writer-agent", "build"]
    command = helper.parser().parse_args(["draft-worker-batch", "preview", "--claims", "-", *options])
    helper.command_draft_worker_batch(command)
    review = json.loads(capsys.readouterr().out)
    assert seen == [{"source": str(fixture.repo.resolve()), "manifest": MANIFEST, "base_branch": "main",
                     "github_account": "example", "writer_agent": "build", "claims": selection()}]
    assert [item["slice"] for item in review["review"]["workers"]] == sorted(selection())
    assert review["review"]["approval_digest"] == review["approval_digest"]
    partial = helper.parser().parse_args(["draft-worker-batch", "preview", "--claims", "-", "--source", str(fixture.repo)])
    with pytest.raises(RuntimeError, match="together"):
        helper.command_draft_worker_batch(partial)
    assert len(seen) == 1


def test_only_a_live_qualified_writer_version_is_admitted():
    assert native.QUALIFIED_VERSIONS == ("2.3.2",)
    for version, admitted in (("2.3.2", True), ("2.4.2", False), ("2.3.0", False)):
        approved = native.Qualification("http://127.0.0.1:8400", 4321, version, "a" * 64)
        if admitted:
            assert native.OpenCodeWriter(approved, native.LoopbackTransport(approved, "fixture"), managed=True)
        else:
            with pytest.raises(native.core.Invalid, match="opencode_writer_version_unqualified"):
                native.OpenCodeWriter(approved, native.LoopbackTransport(approved, "fixture"), managed=True)


def test_feedback_connection_exposes_the_registered_service_pid():
    source = (fixtures.SCRIPT.parents[2] / "private_dot_config/dotfiles-ai/continuous_validation/feedback.py").read_text()
    assert '"pid": registration["pid"]' in source


def test_model_catalog_is_readable_and_other_routes_stay_closed(monkeypatch):
    attempted = []

    class Offline:
        def __init__(self, *_args, **_kwargs):
            pass

        def request(self, method, path, body=None, headers=None):
            attempted.append((method, path))
            raise OSError("offline")

        def close(self):
            pass

    monkeypatch.setattr(native.http.client, "HTTPConnection", Offline)
    transport = native.LoopbackTransport(native.Qualification("http://127.0.0.1:8400", 4321, "2.3.2", "a" * 64), "fixture")
    for path in ("/api/model", "/api/info"):
        with pytest.raises(native.core.Unavailable):
            transport.request("GET", path)
    assert attempted == [("GET", "/api/model"), ("GET", "/api/info")]
    for method, path in (("POST", "/api/model"), ("GET", "/api/provider"), ("GET", "/api/provider/models")):
        with pytest.raises(native.core.Invalid, match="opencode_writer_route"):
            transport.request(method, path)
    assert len(attempted) == 2


def test_instructions_describe_draft_only_enrollment_and_worker_activation():
    root = fixtures.SCRIPT.parents[2]
    handoff = (root / "dot_agents/skills/dbsctr/references/delegation-handoff.md").read_text()
    for required in ("--source", "--claims -", "accept --approval agent-confirmed", "build --grant GRANT",
                     "dbsctr/<context>/<cycle_id>", "draft-worker-batch scope",
                     "Continue the approved DBSCTR Initiative\nactivation <id>.", "restarted OpenCode service"):
        assert required in handoff, required
    build = (root / "dot_agents/skills/dbsctr/SKILL.md").read_text()
    discovery = (root / "dot_agents/skills/discovery/SKILL.md").read_text()
    assert "Continue the approved DBSCTR\nInitiative activation <id>" in build
    assert "draft-worker-batch scope" in build and "claims document" in discovery
    template = (root / ".chezmoitemplates/opencode.json.tmpl").read_text()
    plan = template.split('"plan": {', 1)[1].split('"general": {', 1)[0]
    assert '"dbsctrctl draft-worker-batch preview *": "allow"' in plan
    assert '"draft-worker-batch accept' not in plan and '"draft-worker-batch build' not in plan
