"""Draft-only batches derive their recipe and qualification without Auto enrollment.

Real Git checkouts, grants and journals; synthetic GitHub transport and a
stand-in for the qualified loopback service. No owner recipe or witness file
is written by the fixture.
"""
import hashlib
import io
import json
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest

import test_dbsctrctl as fixtures
import test_post_delivery_receipts as post
from test_draft_worker_batch import Fixture, selection
from test_initiative_local_launch import launch
from test_initiative_cli_approval import Operator
from test_initiative_managed_registration import HeldWriter
from test_integration_initiative_authority import APPROVED_AT, NOW, EXPIRES
from integration_coordinator import draft_worker_batch as batch, initiative_opencode as native, initiative_service


MANIFEST = "docs/initiatives/test/MANIFEST.json"
PLAN = "docs/initiatives/test/cycle.plan.json"
ROUTE = {"providerID": "fixture", "id": "model", "modelID": "model", "enabled": True, "variants": [{"id": "medium"}]}


def offline_claim(path, resource=None):
    return {"write_set": [path], "shared_resources": [] if resource is None else [resource],
            "agent": "build", "model": "fixture/model", "variant": "medium"}


def offline_slice(*depends_on, state="captured", artifacts=()):
    return {"state": state, "depends_on": depends_on, "artifacts": artifacts, "requirements": []}


def test_offline_plan_schedules_dependencies_and_reports_cross_wave_overlap():
    slices = {"a": offline_slice(), "b": offline_slice(),
              "c": offline_slice("a", "b"), "d": offline_slice("external"),
              "e": offline_slice("d"), "external": offline_slice()}
    selected = {"e": offline_claim("e"), "d": offline_claim("d"), "c": offline_claim("pkg/file"),
                "b": offline_claim("b"), "a": offline_claim("pkg")}
    report = batch.plan_waves(selected, slices, {})
    assert report == {
        "valid": True,
        "waves": [
            {"wave": 0, "slices": ["a", "b"], "waiting_on": {"a": [], "b": []}},
            {"wave": 1, "slices": ["c"], "waiting_on": {"c": ["a", "b"]}},
        ],
        "external_blockers": ["external"],
        "conflicts": [],
        "cross_wave_conflicts": [{"slices": ["a", "c"], "kind": "path_overlap"}],
    }
    assert batch.plan_waves(dict(reversed(tuple(selected.items()))), slices, {}) == report


def test_offline_plan_reports_same_wave_write_artifact_and_resource_conflicts():
    slices = {"a": offline_slice(artifacts=["docs/spec.md"]), "b": offline_slice()}
    selected = {"b": offline_claim("docs", "repo:cache"), "a": offline_claim("src", "repo:cache")}
    report = batch.plan_waves(selected, slices, {})
    assert not report["valid"]
    assert report["conflicts"] == [
        {"slices": ["a", "b"], "kind": "path_overlap"},
        {"slices": ["a", "b"], "kind": "shared_resource"},
    ]
    with pytest.raises(ValueError, match="overlapping shared resource"):
        batch.claims(selected)


def test_offline_plan_cli_needs_no_checkout_or_service(tmp_path):
    launcher = fixtures.SCRIPT.resolve()
    relative = "docs/initiatives/agentic-platform-engineering/MANIFEST.json"
    manifest = tmp_path / relative
    manifest.parent.mkdir(parents=True)
    shutil.copyfile(launcher.parents[2] / relative, manifest)
    args = [sys.executable, "-IB", str(launcher), "draft-worker-batch", "plan",
            "--source", str(tmp_path), "--manifest", relative, "--claims", "-", "--json"]
    selected = {"dbsctr-worktrunk-dag": offline_claim("src")}
    inputs = set(tmp_path.rglob("*"))
    result = subprocess.run(args, input=json.dumps(selected), text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["schema_version"] == 1 and len(report["manifest_digest"]) == 64
    assert report["waves"][0]["slices"] == ["dbsctr-worktrunk-dag"]
    result = subprocess.run(args, input='{"unknown": {}}', text=True, capture_output=True, timeout=15)
    assert result.returncode == 1
    assert not json.loads(result.stdout)["valid"]
    assert str(tmp_path) not in result.stdout + result.stderr
    assert set(tmp_path.rglob("*")) == inputs

    document = json.loads(manifest.read_text())
    for item in document["slices"]:
        if item["id"] == "session-relay-send-owner":
            item["depends_on"] = ["dbsctr-worktrunk-dag"]
    manifest.write_text(json.dumps(document))
    result = subprocess.run(args, input=json.dumps(selected), text=True, capture_output=True, timeout=15)
    assert result.returncode == 1
    assert json.loads(result.stdout)["conflicts"] == [
        {"kind": "dependency_cycle", "slices": ["session-relay-send-owner"]},
    ]


def test_offline_plan_reads_exact_committed_claims_directory(tmp_path):
    launcher = fixtures.SCRIPT.resolve()
    relative = "docs/initiatives/agentic-platform-engineering/MANIFEST.json"
    manifest = tmp_path / relative
    directory = manifest.parent / "claims"
    directory.mkdir(parents=True)
    claim = directory / "dbsctr-worktrunk-dag.json"
    claim.write_text(json.dumps(offline_claim("src")))
    shutil.copyfile(launcher.parents[2] / relative, manifest)

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, timeout=15)

    git("init")
    git("add", "docs")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "fixture")
    args = [sys.executable, "-IB", str(launcher), "draft-worker-batch", "plan",
            "--source", str(tmp_path), "--manifest", relative, "--claims", str(directory)]
    result = subprocess.run(args, text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["waves"][0]["slices"] == ["dbsctr-worktrunk-dag"]
    manifest.write_text(manifest.read_text() + "\n")
    result = subprocess.run(args, text=True, capture_output=True, timeout=15)
    assert result.returncode == 1
    assert json.loads(result.stdout)["conflicts"] == [{"kind": "invalid_claims", "slices": []}]


class Service:
    """One qualified loopback service instance and the models it serves."""

    def __init__(self):
        self.pid, self.endpoint, self.models = 4321, "http://127.0.0.1:8400", [ROUTE]
        self.version = "2.5.0"
        self.real_discover = None

    def discover(self):
        return self.version, {"endpoint": self.endpoint, "pid": self.pid,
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
    monkeypatch.setattr(helper, "github_json", lambda *args: {"login": "example"})
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env:
                        [helper.git(root, "rev-parse", "origin/main").stdout.strip(), ref]
                        if ref == "refs/heads/main" else [])
    monkeypatch.setattr(helper, "now", lambda: NOW)
    monkeypatch.setattr(helper, "integration_policy_snapshot", lambda root: None)
    spec = {"slice-a": {"cycle_id": "local-1", "risk": "critical", "write_set": ["tests/owned"],
                        "shared_resources": [], "agent": "build", "model": "fixture/model", "variant": "medium"}}
    request = {"source": str(repo), "manifest": MANIFEST, "base_branch": "main",
               "github_account": "example", "writer_agent": "build", "claims": spec}
    return helper, fixture, request, spec, service, task


def accept(runtime, spec):
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    return review, batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"],
                                 lambda: NOW, approval="agent-confirmed")


@pytest.fixture
def wave_pair(enrolled, monkeypatch):
    """Two Git worktrees on a base that already contains the shared Discovery artifacts."""
    from integration_coordinator import relay_cli

    helper, fixture, request, spec, service, first = enrolled
    repo = fixture.repo
    manifest = json.loads((repo / MANIFEST).read_bytes())
    manifest["slices"].append(dict(manifest["slices"][0], id="slice-b", tickets=[]))
    manifest["release_groups"][0]["members"].append("slice-b")
    (repo / MANIFEST).write_text(json.dumps(manifest))
    spec["slice-b"] = dict(spec["slice-a"], cycle_id="local-2", write_set=["tests/other"])
    (repo / "claims.json").write_text(json.dumps(spec))
    helper.git(repo, "add", MANIFEST, "claims.json")
    helper.git(repo, "commit", "-m", "Two independent reviewed slices")
    helper.git(repo, "push", "origin", "HEAD:refs/heads/main")
    helper.git(first, "merge", "--ff-only", "origin/main")
    second = first.parent / "second-task"
    helper.git(repo, "worktree", "add", "-b", "dbsctr/test/local-2", str(second), "origin/main")
    helper.git(second, "branch", "--set-upstream-to", "origin/main")
    runtime = helper.DraftWorkerRuntime(first, request=request)
    controller, writer = runtime.running_identities()
    witness = {"schema_version": 2, "origin": service.endpoint, "pid": service.pid, "version": service.version,
               "writer_digest": writer, "controller_digest": controller, "evidence_digest": "e" * 64,
               "common_digest": batch.l.digest(str(runtime.custody.common)), "project": "project1",
               "native_capacity": 2, "resource_limit": 2, "valid_from": APPROVED_AT, "valid_until": EXPIRES}
    runtime.custody._write(runtime.custody.directory / "initiative-native-qualification.json", batch.l.canonical(witness))
    connection = SimpleNamespace(witness=runtime._witness()[1], project="project1", saved=[],
                                  actor={"login": "example", "id": 43})
    connection.locations = {
        str(task): {"directory": str(task), "project": {
            "id": "project1", "directory": str(repo), "canonical": str(repo)}}
        for task in (first, second)
    }
    connection.location_reads = []
    paths = {"/api/location?" + urlencode({"location[directory]": path}): path for path in connection.locations}

    def request_location(method, path, payload=None):
        if (method, path) == ("GET", "/api/model"):
            return native.Response(200, {"data": service.models})
        assert method == "GET" and payload is None and path in paths, (method, path)
        directory = paths[path]
        connection.location_reads.append(directory)
        return native.Response(200, connection.locations[directory])

    connection.request = request_location
    monkeypatch.setattr(native.LoopbackTransport, "request", lambda self, *args: request_location(*args))
    connection.transport = SimpleNamespace(qualification=lambda: connection.witness)
    monkeypatch.setattr(helper, "github_json", lambda *args: connection.actor)
    monkeypatch.setattr(relay_cli, "_connected", lambda reader=None: connection)
    monkeypatch.setattr(relay_cli, "_selected_project", lambda client, project=None: client.project)
    monkeypatch.setattr(relay_cli, "_saved_allows", lambda client, *_: {"matched": client.saved, "unrecognized": []})
    monkeypatch.setattr(helper, "activated_workflow_policy", lambda _: None)
    monkeypatch.chdir(first)
    return helper, runtime, spec, connection, (first, second)


@pytest.fixture
def draft_wave_cli(wave_pair, capsys):
    helper, runtime, _, _, _ = wave_pair

    def invoke(action, *args, claims="claims.json", wave=True):
        flags = [] if action == "build" else [
            "--source", runtime.request["source"], "--claims", claims, "--manifest", MANIFEST,
            "--base-branch", "main", "--github-account", "example", "--writer-agent", "build",
            "--approved-at", APPROVED_AT, "--expires-at", EXPIRES, *(["--wave-limit", "2"] if wave else [])]
        parsed = helper.parser().parse_args(["draft-worker-batch", action, *flags, *args])
        helper.command_draft_worker_batch(parsed)
        return json.loads(capsys.readouterr().out)

    return invoke


@pytest.mark.parametrize("wrong", [{"project": {"id": "other"}}, {"directory": "/wrong"}])
def test_draft_wave_worker_location_refused_before_acceptance_and_reservation(
        wave_pair, draft_wave_cli, monkeypatch, tmp_path, wrong):
    helper, runtime, spec, connection, tasks = wave_pair
    before = tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks)
    review = draft_wave_cli("preview")
    digest = review["approval_digest"]
    original = dict(connection.locations)
    wrong_worker = str(tasks[0])
    connection.locations[wrong_worker] = {**original[wrong_worker], **wrong}
    with pytest.raises(RuntimeError, match="opencode_worker_(project_changed|location_unconfirmed)"):
        draft_wave_cli("preview")
    connection.locations.update(original)

    class LocationChangesAfterReview(Operator):
        def readline(self, *args):
            confirmation = super().readline(*args)
            connection.locations[wrong_worker] = {**original[wrong_worker], **wrong}
            return confirmation

    monkeypatch.setattr(helper.sys, "stdin", LocationChangesAfterReview("ACCEPT " + digest + "\n"))
    with pytest.raises(RuntimeError, match="opencode_worker_(project_changed|location_unconfirmed)"):
        draft_wave_cli("accept", "--approval-digest", digest)
    serial_claims = tmp_path / "serial-claims.json"
    serial_claims.write_text(json.dumps({"slice-a": spec["slice-a"]}))
    connection.location_reads.clear()
    serial = draft_wave_cli("preview", claims=str(serial_claims), wave=False)
    assert "wave" not in serial["proposal"] and not connection.location_reads
    assert not list(runtime.custody.directory.glob("draft-batch-*"))
    assert tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks) == before

    connection.locations.update(original)
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = draft_wave_cli("accept", "--approval-digest", digest)["grant_digest"]
    connection.locations.update({path: {**row, **wrong} for path, row in original.items()})
    connection.location_reads.clear()
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer",
                        lambda *_: pytest.fail("worker writer opened for a mismatched directory or project"))
    reports = draft_wave_cli("build", "--grant", grant)
    assert all(report["state"] == "blocked" for report in reports.values())
    assert set(connection.location_reads) == set(original)
    assert connection.project == "project1"
    assert all(batch.journal(runtime.custody, grant, key).execution(grant, key) is None for key in spec)
    assert all(not helper.resolved_active_path(task).exists() for task in tasks)
    assert tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks) == before


def test_draft_wave_actor_change_during_acceptance(wave_pair, draft_wave_cli, monkeypatch):
    helper, runtime, _, connection, _ = wave_pair
    digest = draft_wave_cli("preview")["approval_digest"]

    class ActorChangesAfterReview(Operator):
        def readline(self, *args):
            confirmation = super().readline(*args)
            connection.actor = {"login": "example", "id": 44}
            return confirmation

    monkeypatch.setattr(helper.sys, "stdin", ActorChangesAfterReview("ACCEPT " + digest + "\n"))
    with pytest.raises(RuntimeError, match="actor changed|approval changed"):
        draft_wave_cli("accept", "--approval-digest", digest)
    assert not list(runtime.custody.directory.glob("draft-batch-*"))


@pytest.mark.parametrize("identity", [{}, {"id": None}, {"id": True}, {"id": 0}, {"id": -1},
                                      {"id": "43"}, {"id": 43.0}, {"id": 2**53}])
def test_draft_wave_actor_requires_numeric_id(wave_pair, draft_wave_cli, identity):
    _, runtime, _, connection, _ = wave_pair
    connection.actor = {"login": "example", **identity}
    with pytest.raises(RuntimeError, match="GitHub actor"):
        draft_wave_cli("preview")
    assert not list(runtime.custody.directory.glob("draft-batch-*"))


def test_draft_wave_actor_change_blocks_fresh_resume(wave_pair, draft_wave_cli, monkeypatch):
    helper, runtime, spec, connection, tasks = wave_pair
    digest = draft_wave_cli("preview")["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = draft_wave_cli("accept", "--approval-digest", digest)["grant_digest"]
    connection.actor = {"login": "example", "id": 44}
    writers = {key: HeldWriter(batch.journal(runtime.custody, grant, key)) for key in spec}
    for writer in writers.values():
        writer.release_locked = True
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer",
                        lambda self, item: writers[item["plan"]["receipt"]["slice_id"]])
    with pytest.raises(RuntimeError, match="actor changed|binding changed"):
        draft_wave_cli("build", "--grant", grant)
    assert all(not writer.created for writer in writers.values())
    assert all(not batch.journal(runtime.custody, grant, key).active(grant) for key in spec)
    assert all(not helper.resolved_active_path(task).exists() for task in tasks)


@pytest.mark.parametrize("historic", [False, True])
@pytest.mark.parametrize("observe_only", [False, True], ids=["fresh-permission-cli", "observe-only"])
def test_draft_wave_actor_not_read_for_observation(wave_pair, draft_wave_cli, monkeypatch, historic, observe_only):
    helper, runtime, spec, connection, tasks = wave_pair
    with monkeypatch.context() as patch:
        if historic:
            # Write and launch with the historical login-only binding, then
            # reopen with the current implementation and no actor transport.
            adopt = helper.DraftWorkerRuntime.adopt
            patch.setattr(helper.DraftWorkerRuntime, "adopt", lambda self, graph, **_: adopt(self, graph))
        review = draft_wave_cli("preview")
        assert review["proposal"]["operator_id"] == ("github-actor-example" if historic else "github-actor-43")
        digest = review["approval_digest"]
        patch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
        grant = draft_wave_cli("accept", "--approval-digest", digest)["grant_digest"]
        writers = {key: HeldWriter(batch.journal(runtime.custody, grant, key)) for key in spec}
        for writer in writers.values():
            writer.release_locked = True
        monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer",
                            lambda self, item: writers[item["plan"]["receipt"]["slice_id"]])
        issued = draft_wave_cli("build", "--grant", grant)
    assert {row["state"] for row in issued.values()} == {"release_accepted"}, issued
    reads = {key: [] for key in writers}
    for key, writer in writers.items():
        assert writer.release_receipt is not None
        writer.release_receipt = replace(writer.release_receipt, delivered=True)

        def observe_release(activation, *, key=key, writer=writer):
            reads[key].append(activation)
            return writer.release_receipt

        monkeypatch.setattr(writer, "observe_release", observe_release)
    # pytest.fail is not an ordinary transport exception; even a caller that
    # substitutes blocked status on failed transport must not perform this read.
    monkeypatch.setattr(helper, "github_json", lambda *args: pytest.fail("observation read the GitHub actor"))
    connection.location_reads.clear()
    if observe_only:
        resumed = helper.DraftWorkerRuntime(tasks[0])
        observed = batch.build(resumed, grant, lambda: NOW, observe_only=True)
    else:
        build = batch.build

        def fresh_permission_build(resumed, grant_id, clock, **kwargs):
            assert resumed is not runtime and not kwargs.get("observe_only")
            return build(resumed, grant_id, clock, **kwargs)

        monkeypatch.setattr(batch, "build", fresh_permission_build)
        observed = draft_wave_cli("build", "--grant", grant)
    assert not connection.location_reads
    for key, writer in writers.items():
        assert len(writer.created) == len(writer.prompted) == len(writer.release_calls) == 1
        activation = writer.release_calls[0]
        assert reads[key] and all(item == activation for item in reads[key])
        execution = writer.store.activation(activation.activation_id)
        assert execution is not None and execution.state == "dispatched"
        assert observed[key]["state"] == "dispatched" and observed[key]["session_id"] == activation.session_id


def test_legacy_draft_actor_approval_is_login_bound(wave_pair):
    helper, runtime, spec, connection, tasks = wave_pair
    singleton = {"slice-a": spec["slice-a"]}
    preview = batch.prepare(runtime, singleton, APPROVED_AT, EXPIRES)
    assert "wave" not in preview["proposal"]
    assert preview["proposal"]["operator_id"] == "github-actor-example"
    connection.actor = {"login": "example"}
    grant = batch.accept(runtime, singleton, APPROVED_AT, EXPIRES, preview["approval_digest"],
                         lambda: NOW, approval="agent-confirmed")
    resumed = helper.DraftWorkerRuntime(tasks[0])
    assert batch.read_graph(resumed, grant) == preview["graph"]


def test_existing_supervised_begin_holds_separate_managed_admission(wave_pair, monkeypatch, capsys):
    helper, runtime, spec, _, tasks = wave_pair
    direct = runtime.arguments(runtime.recipe(), "slice-a")[2]
    direct.preflight = True
    helper.command_begin(direct)
    direct.expected_launch_digest = json.loads(capsys.readouterr().out)["launch_digest"]
    direct.preflight = False
    monkeypatch.setattr(helper.sys, "stdin", Operator(f"BEGIN local-1 {direct.expected_launch_digest}\n"))
    helper.command_begin(direct)
    assert helper.resolved_active_path(tasks[0]).exists()
    with pytest.raises(RuntimeError, match="ordinary Initiative"):
        runtime.preview_slice(runtime.recipe(), "slice-b")
    assert not helper.resolved_active_path(tasks[1]).exists()


@pytest.fixture
def ordinary_begin(enrolled, monkeypatch, capsys):
    helper, fixture, *_ = enrolled
    direct = helper.parser().parse_args([*fixture.launch_argv, "--preflight"])
    direct.cycle_id = "ordinary-1"
    direct.initiative_digest = helper.initiative_receipt(fixture.repo / MANIFEST, "slice-a",
                                                         fixture.repo)["manifest_digest"]
    helper.command_begin(direct)
    direct.expected_launch_digest = json.loads(capsys.readouterr().out)["launch_digest"]
    direct.preflight = False

    def begin():
        with monkeypatch.context() as patch:
            patch.setattr(helper.sys, "stdin", Operator(f"BEGIN ordinary-1 {direct.expected_launch_digest}\n"))
            helper.command_begin(direct)

    return begin


def test_first_batch_accept_cannot_pass_an_ordinary_registration(enrolled, ordinary_begin, monkeypatch):
    helper, fixture, request, spec, _, task = enrolled
    runtime = helper.DraftWorkerRuntime(task, request=request)
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)

    def accept_review():
        return batch.accept(runtime, spec, APPROVED_AT, EXPIRES, review["approval_digest"],
                            lambda: NOW, approval="agent-confirmed")

    start = helper.start_cycle
    claim_lock = batch.claim_lock

    def start_with_contender(*args, **kwargs):
        assert not runtime.custody.directory.exists()
        assert not helper.resolved_active_path(fixture.native_task).exists()
        with monkeypatch.context() as patch:
            patch.setattr(batch, "claim_lock", lambda store, **kwargs: claim_lock(store, timeout=0, **kwargs))
            with pytest.raises(batch.core.Unavailable, match="initiative_effect_lock_busy"):
                accept_review()
        assert not runtime.custody.directory.exists()
        return start(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(helper, "start_cycle", start_with_contender)
        patch.setattr(helper, "integration_lifecycle_owner",
                      lambda: pytest.fail("ordinary registration loaded the integration owner"))
        ordinary_begin()

    assert helper.resolved_active_path(fixture.native_task).exists()
    assert not runtime.custody.directory.exists()
    with pytest.raises(RuntimeError, match="ordinary Initiative registration still owns the worker slot"):
        accept_review()
    assert not runtime.custody.directory.exists()
    assert not helper.resolved_active_path(task).exists()


def test_ordinary_begin_cannot_pass_first_batch_acceptance(enrolled, ordinary_begin, monkeypatch, capsys):
    helper, fixture, request, spec, _, task = enrolled
    (fixture.repo / "claims.json").write_text(json.dumps(spec))
    flags = ["--source", request["source"], "--claims", "claims.json", "--manifest", MANIFEST,
             "--base-branch", "main", "--github-account", "example", "--writer-agent", "build",
             "--approved-at", APPROVED_AT, "--expires-at", EXPIRES]
    parser = helper.parser()
    helper.command_draft_worker_batch(parser.parse_args(["draft-worker-batch", "preview", *flags]))
    digest = json.loads(capsys.readouterr().out)["approval_digest"]
    require_slot = helper.DraftWorkerRuntime.require_no_ordinary_initiative
    effect_lock = batch.authority.initiative_effect_lock
    contenders = []

    def ordinary_is_blocked():
        with pytest.raises(RuntimeError, match="initiative_effect_lock_busy"):
            ordinary_begin()
        assert not helper.resolved_active_path(fixture.native_task).exists()

    def check_with_contender(runtime):
        assert not runtime.custody.directory.exists()
        contenders.append("before custody creation")
        ordinary_is_blocked()
        assert not runtime.custody.directory.exists()
        require_slot(runtime)

    def claim_with_contender(store, identity, **kwargs):
        if identity == batch.l.digest("draft-batch-acceptance") and len(contenders) == 1:
            assert store.directory.is_dir()
            contenders.append("before historical claim lock")
            ordinary_is_blocked()
        return effect_lock(store, identity, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(helper.DraftWorkerRuntime, "require_no_ordinary_initiative", check_with_contender)
        patch.setattr(batch.authority, "initiative_effect_lock", claim_with_contender)
        patch.setattr(helper.sys, "stdin", Operator(f"ACCEPT {digest}\n"))
        helper.command_draft_worker_batch(parser.parse_args(
            ["draft-worker-batch", "accept", *flags, "--approval-digest", digest]))

    grant = json.loads(capsys.readouterr().out)["grant_digest"]
    assert contenders == ["before custody creation", "before historical claim lock"]
    runtime = helper.DraftWorkerRuntime(task)
    assert batch.read_retained_graph(runtime.custody, grant)["workers"]["slice-a"]["checkout"] == str(task)
    with pytest.raises(RuntimeError, match="registration conflicts with retained worker claims"):
        ordinary_begin()
    assert not helper.resolved_active_path(fixture.native_task).exists()
    assert not helper.resolved_active_path(task).exists()


@pytest.mark.parametrize("late_variant", [False, True])
def test_cli_accepts_only_exact_draft_wave_and_recovers_both_cycles(wave_pair, draft_wave_cli, monkeypatch, capsys,
                                                                  late_variant):
    helper, runtime, spec, connection, tasks = wave_pair
    invoke = draft_wave_cli

    preview = invoke("preview")
    digest = preview["approval_digest"]
    assert preview["review"]["wave"]["origin"] == "draft-worker-batch"
    for denied in ("agent-confirmed", "pipe", "saved", "project", "service"):
        with monkeypatch.context() as p:
            text = "ACCEPT " + digest + "\n"
            p.setattr(helper.sys, "stdin", io.StringIO(text) if denied == "pipe" else Operator(text))
            if denied == "project":
                p.setattr(connection, "project", "project2")
            if denied == "service":
                p.setattr(connection, "witness", replace(connection.witness, pid=92))
            if denied == "saved":
                p.setattr(connection, "saved", [{"id": "permit"}])
            with pytest.raises(RuntimeError):
                invoke("accept", "--approval-digest", digest, "--approval",
                       "agent-confirmed" if denied == "agent-confirmed" else "interactive")
            assert not list(runtime.custody.directory.glob("draft-batch-*"))
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = invoke("accept", "--approval-digest", digest)["grant_digest"]
    # A separate CLI registration cannot occupy even a waiting member's checkout.
    direct = runtime.arguments(runtime.recipe(), "slice-a")[2]
    direct.preflight = True
    helper.command_begin(direct)
    direct.expected_launch_digest = json.loads(capsys.readouterr().out)["launch_digest"]
    direct.preflight = False
    monkeypatch.setattr(helper.sys, "stdin", Operator(f"BEGIN local-1 {direct.expected_launch_digest}\n"))
    with pytest.raises(RuntimeError, match="retained worker"):
        helper.command_begin(direct)
    assert not helper.resolved_active_path(tasks[0]).exists()
    writers = {key: HeldWriter(batch.journal(runtime.custody, grant, key)) for key in spec}
    for writer in writers.values():
        writer.release_locked = True
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer",
                        lambda self, item: writers[item["plan"]["receipt"]["slice_id"]])
    if late_variant:
        original = helper.ManagedInitiativeLaunch.verify_registration
        checks = []

        def drift(self, source, plan, digest):
            verified = original(self, source, plan, digest)
            if source == tasks[0]:
                checks.append(verified)
                if len(checks) == 2:
                    monkeypatch.setattr(native.LoopbackTransport, "request", lambda *args:
                        native.Response(200, {"data": [
                            dict(ROUTE, variants=[{"id": "other"}]), dict(ROUTE, id="sibling")]}))
            return verified

        monkeypatch.setattr(helper.ManagedInitiativeLaunch, "verify_registration", drift)
        invoke("build", "--grant", grant)
        row = batch.journal(runtime.custody, grant, "slice-a").execution(grant, "slice-a")
        assert len(checks) == 2 and row.state == "registration_claimed"
        assert not helper.resolved_active_path(tasks[0]).exists()
        assert not (helper.cycle_dir(tasks[0]) / "cycles" / "local-1.json").exists()
        assert not writers["slice-a"].release_calls
        return
    launched = invoke("build", "--grant", grant)
    assert {row["state"] for row in launched.values()} == {"release_accepted"}, launched
    for writer in writers.values():
        assert writer.release_receipt is not None
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    for _ in range(2):
        rows = invoke("build", "--grant", grant)
        assert {row["state"] for row in rows.values()} == {"dispatched"}
        assert len({row["session_id"] for row in rows.values()}) == 2
    for task, (key, writer) in zip(tasks, writers.items(), strict=True):
        assert helper.load(task)[1]["cycle_id"] == spec[key]["cycle_id"]
        assert len(writer.created) == len(writer.prompted) == len(writer.release_calls) == 1
    # Native registrations own prepared checkouts. A worker with no commits
    # does not gain a retirement receipt from the legacy cleanup command.
    retire = helper.parser().parse_args(["cycle-retire", "--cycle-id", "local-1", "--confirm", "local-1",
                                         "--reason", "empty worker", "--disposition", "empty"])
    with pytest.raises(RuntimeError, match="only removes DBSCTR-created"):
        retire.func(retire)
    assert tasks[0].is_dir()
    worker = batch.retained_graph(runtime, grant)["workers"]["slice-a"]
    assert runtime.terminal_stop(writers["slice-a"].created[0], worker) is None


def check_wave_create_position(helper, runtime, grant, launch, worker, store, connection, monkeypatch, change,
                               *, key="slice-a", global_config=None):
    proposal, scope = batch.authority.read_grant(runtime.custody, grant)
    approval = batch.authority.CustodyAuthority._review(grant, proposal, scope, None)
    activation = batch.controller.Activation.from_launch(approval, key, launch, managed=True)
    if store.execution(grant, key) is None:
        assert store._reserve(activation)
    reserved = store.execution(grant, key)
    assert reserved is not None and reserved.activation == activation and reserved.state == "reserved"
    assert store._append(reserved, "session_claimed")
    checkout = Path(launch.checkout)
    location_path = "/api/location?" + urlencode({"location[directory]": launch.checkout})
    session_path = f"/api/session/{activation.session_id}"
    reads, writes = [], []
    session = {}

    def exchange(method, path, payload=None):
        if (method, path) == ("GET", location_path):
            reply = connection.request(method, path, payload)
            reads.append(path)
            if change == "branch":
                helper.git(checkout, "switch", "-c", "wrong-session-branch")
            elif change == "head":
                helper.git(checkout, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                           "commit", "--allow-empty", "-m", "move worker HEAD during location read")
            elif change == "upstream":
                branch = helper.git(checkout, "branch", "--show-current").stdout.strip()
                helper.git(checkout, "config", f"branch.{branch}.merge", "refs/heads/wrong-base")
            elif change in {"dirty", "hidden_untracked", "global_ignore"}:
                (checkout / "untracked-after-location").write_text("worker checkout changed")
                if change in {"hidden_untracked", "global_ignore"}:
                    assert not helper.status_paths(checkout, read_only=True)
                    visible = helper.git(checkout, "status", "--porcelain=v1", "--untracked-files=all").stdout
                    assert ("?? untracked-after-location" in visible) == (change == "hidden_untracked")
            elif change in {"global_fetch_rewrite", "global_push_rewrite"}:
                assert global_config is not None
                origin = helper.git(checkout, "config", "--get", "remote.origin.url").stdout.strip()
                directive = "insteadOf" if change == "global_fetch_rewrite" else "pushInsteadOf"
                global_config.write_text(f'[url "https://elsewhere.invalid/repo"]\n\t{directive} = {origin}\n')
                mode = ["--push"] if change == "global_push_rewrite" else []
                assert helper.git(checkout, "remote", "get-url", *mode, "origin").stdout.strip() == (
                    "https://elsewhere.invalid/repo")
            return reply
        if (method, path) == ("POST", "/api/session"):
            assert payload is not None
            writes.append(path)
            session.update(payload, projectID=proposal["wave"]["project"])
            return native.Response(200, {"data": session})
        if (method, path) == ("GET", session_path):
            reads.append(path)
            return native.Response(200, {"data": session})
        return connection.request(method, path, payload)

    monkeypatch.setattr(runtime, "_transport", lambda qualified: SimpleNamespace(
        request=exchange, qualification=lambda: qualified))
    if isinstance(runtime, helper.DraftWorkerRuntime):
        writer = runtime.worker_writer(worker)
    else:
        writer = runtime.writer(store)
    if change in (None, "global_ignore"):
        assert writer.create_session(activation).session_id == activation.session_id
        assert writes == ["/api/session"]
        assert reads == [location_path, session_path]
    else:
        with pytest.raises(batch.core.Ambiguous, match="opencode_session_create_unconfirmed"):
            writer.create_session(activation)
        assert reads == [location_path]
        assert not writes
        assert store.execution(grant, key).state == "session_claimed"


def private_wave_git_config(helper, monkeypatch, tmp_path):
    home = tmp_path / "wave-git-home"
    home.mkdir()
    for key, value in {"HOME": home, "XDG_CONFIG_HOME": home / "config"}.items():
        monkeypatch.setenv(key, str(value))
        monkeypatch.setitem(helper.GIT_REPOSITORY_ENV, key, str(value))
    return home / ".gitconfig"


@pytest.mark.parametrize("change", [None, "head", "branch", "upstream", "dirty", "hidden_untracked", "global_ignore",
                                   "global_fetch_rewrite", "global_push_rewrite"])
def test_draft_session_create_rechecks_checkout_after_location(wave_pair, monkeypatch, tmp_path, change):
    helper, runtime, spec, connection, tasks = wave_pair
    config = private_wave_git_config(helper, monkeypatch, tmp_path)
    if change == "hidden_untracked":
        helper.git(tasks[0], "config", "--local", "status.showUntrackedFiles", "no")
    elif change == "global_ignore":
        excludes = config.with_name("ignore")
        excludes.write_text("ignored-before-review\nuntracked-after-location\n")
        config.write_text(f"[core]\n\texcludesFile = {excludes}\n")
        (tasks[0] / "ignored-before-review").write_text("globally ignored")
        assert not helper.status_paths(tasks[0], read_only=True)
        assert not helper.git(tasks[0], "status", "--porcelain=v1", "--untracked-files=all").stdout
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    graph = review["graph"]
    launch = runtime.launch(grant, graph, "slice-a")
    store = batch.journal(runtime.custody, grant, "slice-a")
    check_wave_create_position(helper, runtime, grant, launch, graph["workers"]["slice-a"],
                               store, connection, monkeypatch, change, global_config=config)


def test_draft_wave_refuses_hidden_untracked_files_before_reservation(wave_pair, monkeypatch, tmp_path):
    helper, runtime, spec, _, tasks = wave_pair
    private_wave_git_config(helper, monkeypatch, tmp_path)
    helper.git(tasks[0], "config", "--local", "status.showUntrackedFiles", "no")
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    for task in tasks:
        (task / "worker-untracked").write_text("hidden by status configuration")
        assert not helper.status_paths(task, read_only=True)
        assert "?? worker-untracked" in helper.git(task, "status", "--porcelain=v1", "--untracked-files=all").stdout
    monkeypatch.setattr(runtime, "worker_writer", lambda *_: pytest.fail("reserved a dirty worker"))
    assert {row["state"] for row in batch.build(runtime, grant, lambda: NOW).values()} == {"blocked"}
    assert all(batch.journal(runtime.custody, grant, key).execution(grant, key) is None for key in spec)


def test_wave_offline_cleanliness_allows_unused_global_lfs_filter(wave_pair, monkeypatch, tmp_path):
    helper, _, _, _, tasks = wave_pair
    config = private_wave_git_config(helper, monkeypatch, tmp_path)
    config.write_text('[filter "lfs"]\n'
                      '\tclean = git-lfs clean -- %f\n'
                      '\tsmudge = git-lfs smudge -- %f\n'
                      '\tprocess = git-lfs filter-process\n'
                      '\trequired = true\n')
    assert helper.git(tasks[0], "config", "--get", "filter.lfs.process").stdout.strip() == "git-lfs filter-process"
    for task in tasks:
        helper.require_clean_wave_checkout(task)


def test_wave_offline_cleanliness_refuses_without_running_git_filter(wave_pair, monkeypatch, tmp_path):
    helper, _, _, _, tasks = wave_pair
    private_wave_git_config(helper, monkeypatch, tmp_path)
    checkout = tasks[0]
    marker = tmp_path / "filter-ran"
    (checkout / ".gitattributes").write_text(f"/{PLAN} filter=wave-test\n")
    (checkout / PLAN).write_text("content changed after checkout\n")
    helper.git(checkout, "config", "--local", "filter.wave-test.clean",
               f"touch {shlex.quote(str(marker))} && cat")
    with pytest.raises(RuntimeError, match="executable Git filters"):
        helper.require_clean_wave_checkout(checkout)
    assert not marker.exists()


@pytest.mark.parametrize(("origin", "movement"), [
    ("BEGIN", None), ("discovery-approval", None), ("BEGIN", "changed"), ("BEGIN", "registration_claimed"),
    ("BEGIN", "registration_drift"), ("BEGIN", "registration_position"), ("discovery-approval", "refresh_drift"),
    ("discovery-approval", "cycle_id_taken_at_refresh_lock"),
    ("discovery-approval", "disposable_environment"),
    ("discovery-approval", "expired_after_staging"), ("discovery-approval", "conflict_after_staging"),
    ("discovery-approval", "base_moves_during_staged_location"),
    ("discovery-approval", "feature_appears_during_staged_location"),
    ("discovery-approval", "branch_switch_after_copy"),
    ("discovery-approval", "lost_reply"), ("discovery-approval", "expired_after_refresh_claim"),
    ("discovery-approval", "conflict_after_refresh_claim"),
    ("BEGIN", "session_branch"), ("discovery-approval", "session_head"),
    ("discovery-approval", "session_after_refresh"), ("BEGIN", "session_global_push_rewrite")])
def test_cli_auto_wave_binds_each_ordinary_launch_and_separate_start(
        wave_pair, monkeypatch, capsys, origin, tmp_path, movement):
    helper, draft, spec, connection, tasks = wave_pair
    runtime = helper.ManagedInitiativeRuntime(tasks[0])
    config = private_wave_git_config(helper, monkeypatch, tmp_path) if movement == "session_global_push_rewrite" else None
    remote = helper.git(runtime.root, "remote", "get-url", "origin").stdout.strip()

    def remote_head(root, url, ref, env):
        return helper.git(root, "ls-remote", "--refs", url, ref, env=env).stdout.split()

    monkeypatch.setattr(helper, "github_remote_head", remote_head)
    late_refresh = movement in {"expired_after_refresh_claim", "conflict_after_refresh_claim"}
    staging_stop = movement in {"expired_after_staging", "conflict_after_staging"}
    staged_ref_drift = movement in {"base_moves_during_staged_location", "feature_appears_during_staged_location"}
    discovery_refresh = movement in {"lost_reply", "refresh_drift", "disposable_environment", "session_after_refresh",
                                     "cycle_id_taken_at_refresh_lock",
                                     "branch_switch_after_copy"} or late_refresh or staging_stop or staged_ref_drift
    if discovery_refresh:
        manifest = json.loads((runtime.root / MANIFEST).read_bytes())
        manifest["slices"][1]["depends_on"] = ["slice-a"]
        (runtime.root / MANIFEST).write_text(json.dumps(manifest))
        helper.git(runtime.root, "commit", "-m", "B requires A", "--", MANIFEST)
        helper.git(runtime.root, "push", "origin", "HEAD:refs/heads/main")
        for task in tasks:
            helper.git(task, "merge", "--ff-only", "origin/main")
    recipe = batch.recipe_document(draft.recipe())
    recipe.update(schema_version=6, workers={key: {k: v for k, v in item.items() if k not in {"cycle_id", "risk"}}
                                             for key, item in spec.items()})
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", batch.l.canonical(recipe))
    writer = runtime.writer_qualification(runtime.recipe(), runtime._witness()[1])
    live = {"repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"},
            "root_oid": "1" * 40, "target_ref": "refs/heads/main", "policy_digest": "a" * 64,
            "enrollment_digest": "b" * 64, "controller_digest": "c" * 64, "writer_digest": writer.writer_digest,
            "qualification_digest": "e" * 64}
    policy = {"policy_digest": live["policy_digest"], "enrollment_digest": live["enrollment_digest"],
              "delivery": {"role": "operator", "mode": "ordinary"},
              "coordinator": {"target_ref": live["target_ref"], "remote_repository": "example/test",
                              "control_ref": "refs/heads/control", "policy_digest": "f" * 64}}
    monkeypatch.setattr(helper, "integration_policy_snapshot", lambda root: policy)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda root: "auto")
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "live_binding", lambda self, recipe: live)
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "operator_identity", lambda self: "github-actor-1")
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "_transport", lambda self, qualified: SimpleNamespace(
        request=connection.request))
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "protected_tick", lambda *args: pytest.fail("protected effect"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "private"))
    monkeypatch.setattr(helper, "activated_workflow_policy", lambda _: {})
    monkeypatch.setattr(helper, "workflow_policy_discovery_reuse", lambda _: True)
    monkeypatch.setattr(helper, "workflow_policy_yolo", lambda _: False)

    def invoke(*args):
        parsed = helper.parser().parse_args(args)
        parsed.func(parsed)
        return json.loads(capsys.readouterr().out)

    flags = ["initiative-auto", "start", "--slice", "slice-a", "--slice", "slice-b",
             "--expires-at", EXPIRES, "--wave-limit", "2"]
    launch_lines = []
    previews = []
    for key in spec:
        checkout, args = runtime._begin_args(runtime.recipe(), key)
        monkeypatch.chdir(checkout)
        args[args.index("ordinary")] = "draft_pr"
        result = invoke(*args, "--preflight", *(["--review-discovery"] if origin != "BEGIN" else []))
        launch_lines.append(f"BEGIN {spec[key]['cycle_id']} {result['launch_digest']}\n")
        path = tmp_path / (key + ".json")
        path.touch(mode=0o600)
        path.write_text(json.dumps(result))
        previews.extend(["--launch-preview", str(path)])
    if origin != "BEGIN":
        discovery_approval = helper.discovery_approval_owner()
        approval_home = tmp_path / "approval-home"
        approval_home.mkdir(mode=0o700)
        # Discovery approval custody uses the account home, independently of XDG_STATE_HOME.
        monkeypatch.setattr(discovery_approval, "pwd", SimpleNamespace(
            getpwuid=lambda _uid: SimpleNamespace(pw_dir=str(approval_home))))
        approval_root = approval_home / ".local/state/dbsctr/discovery-approvals"
        assert discovery_approval._UserCustody().directory == approval_root
        scope = invoke("discovery-approval", *previews, "--preflight")["scope_digest"]
        monkeypatch.setattr(helper.sys, "stdin", Operator("APPROVE DISCOVERY " + scope + "\n"))
        proof = invoke("discovery-approval", *previews, "--expected-scope-digest", scope)
        approval_digest = proof["approval_digest"]
        record = approval_root / "objects" / f"{approval_digest}.json"
        assert hashlib.sha256(record.read_bytes()).hexdigest() == approval_digest
        flags.extend(["--discovery-approval", approval_digest])
        launch_lines = []
    review = invoke(*flags, "--preview")
    assert review["proposal"]["wave"]["origin"] == origin
    monkeypatch.setattr(helper.sys, "stdin", Operator("".join(launch_lines)))
    with pytest.raises(ValueError, match="confirmation"):
        invoke(*flags)
    assert not (runtime.custody.directory / "initiative-execution.sqlite").exists()
    confirmation = "".join(launch_lines) + review["confirmation"] + "\n"
    if movement is None:
        with monkeypatch.context() as patch:
            patch.setattr(helper.sys, "stdin", io.StringIO(confirmation))
            with pytest.raises(RuntimeError, match="requires interactive"):
                invoke(*flags)
        for attr, value, diagnostic in (
            ("saved", [{"id": "retained-allow"}], "fresh native command permission"),
            ("project", "wrong-project", "worker wave project changed"),
            ("witness", replace(connection.witness, pid=92), "worker wave project changed"),
        ):
            with monkeypatch.context() as patch:
                patch.setattr(helper.sys, "stdin", Operator(confirmation))
                patch.setattr(connection, attr, value)
                with pytest.raises(RuntimeError, match=diagnostic):
                    invoke(*flags)
        original = dict(connection.locations)
        wrong_worker = str(tasks[0])
        before = tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks)
        for wrong in ({"project": {"id": "other"}}, {"directory": "/wrong"}):
            class LocationChangesDuringConfirmation(Operator):
                def readline(self, *args):
                    confirmation_line = super().readline(*args)
                    connection.locations[wrong_worker] = {**original[wrong_worker], **wrong}
                    return confirmation_line

            monkeypatch.setattr(helper.sys, "stdin", LocationChangesDuringConfirmation(confirmation))
            with pytest.raises(RuntimeError, match="opencode_worker_(project_changed|location_unconfirmed)"):
                invoke(*flags)
            assert connection.project == "project1"
            connection.location_reads.clear()
            serial = invoke("initiative-auto", "start", "--slice", "slice-a", "--expires-at", EXPIRES, "--preview")
            assert "wave" not in serial["proposal"] and not connection.location_reads
            connection.locations.update(original)

        launch = helper.ManagedInitiativeRuntime.wave_launch
        qualify = helper.ManagedInitiativeRuntime.wave_qualification
        projections = []
        confirmed = []
        final_guard = []

        class ConfirmWave(Operator):
            def readline(self, *args):
                confirmed.append(True)
                return super().readline(*args)

        def project(self, recipe, key, discovery):
            result = launch(self, recipe, key, discovery)
            if confirmed:
                projections.append(key)
            return result

        def remap_after_final_guard(self):
            qualification = qualify(self)
            if set(projections) == set(spec):
                final_guard.append(True)
                connection.locations[wrong_worker] = {**original[wrong_worker], "project": {"id": "other"}}
            return qualification

        with monkeypatch.context() as patch:
            patch.setattr(helper.ManagedInitiativeRuntime, "wave_launch", project)
            patch.setattr(helper.ManagedInitiativeRuntime, "wave_qualification", remap_after_final_guard)
            patch.setattr(helper.sys, "stdin", ConfirmWave(confirmation))
            with pytest.raises(RuntimeError, match="opencode_worker_project_changed"):
                invoke(*flags)
        assert final_guard
        connection.locations.update(original)
        assert tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks) == before
        assert not (runtime.custody.directory / "initiative-execution.sqlite").exists()
        with pytest.raises(FileNotFoundError):
            batch.authority.read_grant(runtime.custody, review["grant_digest"])
        assert all(not helper.resolved_active_path(task).exists() for task in tasks)
    monkeypatch.setattr(helper.sys, "stdin", Operator(confirmation))
    grant = invoke(*flags)["grant_digest"]
    assert grant == review["grant_digest"]
    for key in spec:
        assert runtime.preflight(runtime.recipe(), grant, key).cycle_id == spec[key]["cycle_id"]
    assert all(not helper.resolved_active_path(task).exists() for task in tasks)
    store = initiative_service.open_execution(runtime.custody)
    if movement in {"session_branch", "session_head", "session_global_push_rewrite"}:
        launch = runtime.preflight(runtime.recipe(), grant, "slice-a")
        check_wave_create_position(helper, runtime, grant, launch, None, store, connection, monkeypatch,
                                   movement.removeprefix("session_"), global_config=config)
        return
    writers = {key: HeldWriter(store) for key in spec}
    for writer in writers.values():
        writer.release_locked = True
    native_writer = helper.ManagedInitiativeWriter.native
    monkeypatch.setattr(helper.ManagedInitiativeWriter, "native", lambda self, a: writers[a.slice_id])

    def git_state():
        tracking = helper.git(runtime.root, "for-each-ref", "refs/remotes/origin").stdout
        fetch_heads = [helper.git_dir(checkout) / "FETCH_HEAD" for checkout in (runtime.root, *tasks)]
        heads = [helper.git(task, "rev-parse", "HEAD").stdout for task in tasks]
        return tracking, [path.read_bytes() if path.exists() else None for path in fetch_heads], heads

    def publish(publisher, message):
        helper.git(publisher, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                   "commit", "--allow-empty", "-m", message)
        helper.git(publisher, "push", "origin", "HEAD:refs/heads/main")

    if movement is None:
        before = tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks)
        with monkeypatch.context() as patch:
            patch.setattr(helper.ManagedInitiativeRuntime, "_wave_projection",
                          lambda *_, **__: pytest.fail("wave projection reached with a worker location mismatch"))
            for wrong in ({"project": {"id": "other"}}, {"directory": "/wrong"}):
                connection.locations.update({path: {**row, **wrong} for path, row in original.items()})
                connection.location_reads.clear()
                result = invoke("initiative-auto", "resume", grant)
                assert result["state"] == "blocked", result
                assert connection.location_reads and connection.project == "project1"
                assert all(store.execution(grant, key) is None for key in spec)
                assert all(not writer.created and not writer.prompted and not writer.release_calls
                           for writer in writers.values())
                assert all(not helper.resolved_active_path(task).exists() for task in tasks)
                assert tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks) == before
        connection.locations.update(original)
        guard = helper.ManagedInitiativeRuntime._require_effect_authority
        guarded = []

        def remap_in_late_guard(self, grant_id, key, *args, **kwargs):
            recheck = guard(self, grant_id, key, *args, **kwargs)
            directory = str(tasks[0] if key == "slice-a" else tasks[1])
            connection.locations[directory] = {**original[directory], "project": {"id": "other"}}
            guarded.append(key)
            return recheck

        with monkeypatch.context() as patch:
            patch.setattr(helper.ManagedInitiativeRuntime, "_require_effect_authority", remap_in_late_guard)
            result = invoke("initiative-auto", "resume", grant)
            assert result["state"] == "blocked", result
            assert set(guarded) == set(spec)
            assert all(store.execution(grant, key) is None for key in spec)
            assert all(not writer.created and not writer.prompted and not writer.release_calls
                       for writer in writers.values())
            assert tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks) == before
        connection.locations.update(original)
    if movement == "changed":
        before = git_state()
        publisher = tmp_path / "publisher"
        helper.git(tmp_path, "clone", "--branch", "main", remote, str(publisher))
        publish(publisher, "move shared base")
        assert git_state() == before
        blocked = invoke("initiative-auto", "resume", grant)
        assert blocked["reason"] == "initiative_wave_new_review_required"
        assert git_state() == before
        assert not store.active(grant)
        assert all(store.execution(grant, key) is None for key in spec)
        assert all(not writer.created and not writer.prompted and not writer.release_calls for writer in writers.values())
        assert all(not helper.resolved_active_path(task).exists() for task in tasks)
        return
    if movement == "registration_claimed":
        for state in ("session_ready", "held"):
            assert invoke("initiative-auto", "resume", grant)["state"] == state
        before = tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks)
        writer = writers["slice-a"]
        observe = writer.observe_dispatch
        moved = []

        def move_after_claim(activation):
            execution = store.activation(activation.activation_id)
            assert execution is not None
            if not moved and execution.state == "registration_claimed":
                helper.git(runtime.root, "commit", "--allow-empty", "-m", "move after registration claim")
                helper.git(runtime.root, "push", "origin", "HEAD:refs/heads/main")
                moved.append(True)
            return observe(activation)

        monkeypatch.setattr(writer, "observe_dispatch", move_after_claim)
        invoke("initiative-auto", "resume", grant)
        execution = store.execution(grant, "slice-a")
        assert execution is not None
        assert moved and execution.state == "registration_claimed"
        assert tuple(helper.git(task, "rev-parse", "HEAD").stdout for task in tasks) == before
        assert not helper.resolved_active_path(tasks[0]).exists()
        assert not writer.release_calls
        return
    if movement == "registration_drift":
        for state in ("session_ready", "held"):
            assert invoke("initiative-auto", "resume", grant)["state"] == state
        parked = {}
        for key, writer in writers.items():
            assert len(writer.created) == 1
            assert writer.prompted == writer.created
            assert not writer.release_calls
            parked[key] = writer.created[0]
        publisher = tmp_path / "publisher"
        helper.git(tmp_path, "clone", "--branch", "main", remote, str(publisher))
        before = git_state()
        verify = helper.ManagedInitiativeLaunch.verify_registration
        moved = []

        def move_after_verification(self, source, plan, digest):
            result = verify(self, source, plan, digest)
            if source == tasks[0] and not moved:
                publish(publisher, "move between registration checks")
                moved.append(True)
            return result

        monkeypatch.setattr(helper.ManagedInitiativeLaunch, "verify_registration", move_after_verification)
        invoke("initiative-auto", "resume", grant)
        execution = store.execution(grant, "slice-a")
        assert moved and execution is not None and execution.state == "registration_claimed"
        assert git_state() == before
        for task, (key, writer) in zip(tasks, writers.items(), strict=True):
            assert writer.created == writer.prompted == [parked[key]]
            assert not writer.release_calls
            assert not helper.resolved_active_path(task).exists()
            assert not (helper.cycle_dir(task) / "cycles" / f"{spec[key]['cycle_id']}.json").exists()
            assert all(event.state != "registered" for event in store.history(parked[key].activation_id))
        return
    if movement == "registration_position":
        for state in ("session_ready", "held"):
            assert invoke("initiative-auto", "resume", grant)["state"] == state
        task = tasks[0]
        base = helper.git(task, "rev-parse", "HEAD").stdout.strip()
        alternate = "dbsctr/test/unapproved"
        helper.git(task, "branch", "--track", alternate, "origin/main")
        request = helper.ManagedInitiativeRuntime._registration_request
        calls = []

        def change_before_record(self, activation, controller):
            checkout, args, launch = request(self, activation, controller)
            if activation.slice_id == "slice-a":
                before_issue = launch.before_issue

                def change():
                    before_issue()
                    calls.append(True)
                    if len(calls) == 2:  # Authorization is first; this launch does not import.
                        helper.git(task, "switch", alternate)

                launch.before_issue = change
            return checkout, args, launch

        monkeypatch.setattr(helper.ManagedInitiativeRuntime, "_registration_request", change_before_record)
        invoke("initiative-auto", "resume", grant)
        assert calls == [True, True] and helper.branch(task) == alternate
        assert helper.git(task, "rev-parse", "HEAD").stdout.strip() == base
        execution = store.execution(grant, "slice-a")
        assert execution is not None and execution.state == "registration_claimed"
        assert not (helper.cycle_dir(task) / "cycles/local-1.json").exists()
        assert not helper.resolved_active_path(task).exists()
        assert not writers["slice-a"].release_calls
        return
    for state in ("session_ready", "held", "registered", "release_accepted"):
        result = invoke("initiative-auto", "resume", grant)
        assert result["state"] == state, result
    if discovery_refresh:
        from test_integration_initiative_controller import Provider

        assert not writers["slice-b"].created
        provider = Provider()
        monkeypatch.setattr(helper.GitHubInitiativeEvidence, "observe_admission",
                            lambda self, a: provider.observe_admission(a))
        monkeypatch.setattr(helper.GitHubInitiativeEvidence, "observe_delivery",
                            lambda self, a, admission: provider.observe_delivery(a, admission))
        monkeypatch.setattr(helper.ManagedInitiativeRuntime, "protected_tick", lambda *_: None)
        first = writers["slice-a"]
        assert first.release_receipt is not None
        first.release_receipt = replace(first.release_receipt, delivered=True)
        assert invoke("initiative-auto", "resume", grant)["state"] == "dispatched"
        admission = provider.admit(first.created[0])
        assert invoke("initiative-auto", "resume", grant)["state"] == "admitted"
        assert not writers["slice-b"].created
        delivery = provider.land(admission)
        publisher = tmp_path / "publisher"
        helper.git(tmp_path, "clone", "--branch", "main", remote, str(publisher))
        (publisher / "predecessor.txt").write_text("Outside the waiting slice's reviewed inputs.\n")
        helper.git(publisher, "add", "predecessor.txt")
        publish(publisher, "verified predecessor")
        expected = helper.git(publisher, "rev-parse", "HEAD").stdout.strip()
        previous = helper.git(tasks[1], "rev-parse", "HEAD").stdout.strip()
        before = git_state()
        assert store.execution(grant, "slice-b") is None
        with monkeypatch.context() as patch:
            environments = []
            if movement == "disposable_environment":
                redirects = helper.GIT_REPOSITORY_REDIRECTS
                synthetic_env = dict.fromkeys(redirects, str(tmp_path / "redirect"))
                synthetic_env["TEST_AUTH_MARKER"] = "retained"
                fetch = helper.fetch_github_branch

                def observe_fetch(root, name, url, ref, env):
                    assert root not in (runtime.root, *tasks)
                    environments.append(env)
                    return fetch(root, name, url, ref, {k: v for k, v in env.items() if k not in redirects})

                patch.setattr(helper, "github_environment", lambda _: synthetic_env)
                patch.setattr(helper, "github_remote_head", lambda root, url, ref, env: remote_head(root, url, ref, {}))
                patch.setattr(helper, "fetch_github_branch", observe_fetch)
            projected = runtime.preflight(runtime.recipe(), grant, "slice-b")
            if movement == "disposable_environment":
                assert environments == [{"TEST_AUTH_MARKER": "retained"}]
        assert projected.base_head == expected
        assert git_state() == before
        assert helper.git(tasks[1], "cat-file", "-e", expected, check=False).returncode
        assert store.execution(grant, "slice-b") is None
        if movement == "session_after_refresh":
            proposal, scope = batch.authority.read_grant(runtime.custody, grant)
            approval = batch.authority.CustodyAuthority._review(grant, proposal, scope, None)
            activation = batch.controller.Activation.from_launch(approval, "slice-b", projected, managed=True)
            assert store._reserve(activation, disjoint=frozenset(spec), limit=2)
            prepared = runtime.preflight(runtime.recipe(), grant, "slice-b")
            assert prepared == projected and helper.git(tasks[1], "rev-parse", "HEAD").stdout.strip() == expected
            monkeypatch.setattr(helper.ManagedInitiativeWriter, "native", native_writer)
            check_wave_create_position(helper, runtime, grant, prepared, None, store, connection, monkeypatch,
                                       None, key="slice-b")
            return
        if movement == "disposable_environment":
            return
        if movement == "cycle_id_taken_at_refresh_lock":
            checkout = tasks[1]
            competing = tmp_path / "competing-start"
            helper.git(runtime.root, "worktree", "add", "-b", "dbsctr/test/competing-start", str(competing), previous)
            refs = helper.git(checkout, "for-each-ref").stdout
            proposal, scope = batch.authority.read_grant(runtime.custody, grant)
            approval = batch.authority.CustodyAuthority._review(grant, proposal, scope, None)
            activation = batch.controller.Activation.from_launch(approval, "slice-b", projected, managed=True)
            assert store._reserve(activation, disjoint=frozenset(spec), limit=2)
            reservation = store.execution(grant, "slice-b")
            assert reservation is not None and reservation.state == "reserved"
            record_path = helper.cycle_dir(checkout) / "cycles" / f"{projected.cycle_id}.json"
            plain_start = helper.parser().parse_args([
                "start", "--cycle-id", projected.cycle_id, "--context", "test", "--risk", "routine",
                "--delivery-intent", "local", "--plan", str(competing / PLAN),
            ])
            registration_lock = helper.registration_lock
            claim_refresh = type(store).claim_refresh
            competing_records = []
            claims = []

            @contextmanager
            def register_during_handoff(root, args, **kwargs):
                if root == checkout and args.cycle_id == projected.cycle_id:
                    assert not record_path.exists()
                    assert store.execution(grant, "slice-b") == reservation
                    with monkeypatch.context() as patch:
                        patch.chdir(competing)
                        plain_start.func(plain_start)
                    competing_records.append(record_path.read_bytes())
                with registration_lock(root, args, **kwargs):
                    yield

            def observe_claim(self, activation, head):
                claims.append(activation)
                return claim_refresh(self, activation, head)

            monkeypatch.setattr(helper, "registration_lock", register_during_handoff)
            monkeypatch.setattr(type(store), "claim_refresh", observe_claim)
            blocked = None
            try:
                runtime.preflight(runtime.recipe(), grant, "slice-b")
            except batch.core.Unavailable as error:
                blocked = str(error)
            assert competing_records == [record_path.read_bytes()]
            assert helper.load(competing)[1]["cycle_id"] == projected.cycle_id
            assert git_state() == before
            assert helper.git(checkout, "for-each-ref").stdout == refs
            assert helper.git(checkout, "cat-file", "-e", expected, check=False).returncode
            assert blocked == "managed_initiative_launch_unavailable"
            assert not claims and store.execution(grant, "slice-b") == reservation
            assert not helper.resolved_active_path(checkout).exists()
            return
        if movement == "refresh_drift":
            git = helper.git
            moved = []

            def move_before_fetch(root, *argv, **kwargs):
                if root == tasks[1] and "fetch" in argv and not moved:
                    row = store.execution(grant, "slice-b")
                    assert row and row.state == "reserved" and row.activation.launch.base_head == expected
                    moved.append(True)
                    publish(publisher, "move after refresh observation")
                return git(root, *argv, **kwargs)

            monkeypatch.setattr(helper, "git", move_before_fetch)
            invoke("initiative-auto", "resume", grant)
            assert moved and git_state() == before
            second = writers["slice-b"]
            assert not second.created and not second.prompted and not second.release_calls
            assert not helper.resolved_active_path(tasks[1]).exists()
            retained = store.execution(grant, "slice-b")
            assert retained is not None and retained.state == "reserved"
            return

        def record_result_conflict():
            delivered = store.execution(grant, "slice-a")
            assert delivered is not None and delivered.delivery == delivery
            contradictory = Provider()
            contradictory.deliveries[delivered.activation.activation_id] = replace(delivery, merge_oid="f" * 40)
            with pytest.raises(batch.core.Conflict, match="worker_result_conflict"):
                batch.controller.verify_delivery(store, contradictory, delivered)
            with pytest.raises(batch.core.Conflict, match="worker_result_conflict"):
                store.require_uncontested()

        if staging_stop or staged_ref_drift:
            fetch = helper.fetch_github_branch
            claim = type(store).claim_refresh
            claimed = []
            staged = []
            interrupted = []

            def observe_claim(self, activation, head):
                claim(self, activation, head)
                claimed.append(activation)

            def stop_after_staging(root, name, url, ref, env):
                result = fetch(root, name, url, ref, env)
                if claimed and not staged:
                    retained = store.execution(grant, "slice-b")
                    assert root not in (runtime.root, *tasks)
                    assert retained is not None and retained.state == "reserved"
                    assert retained.activation.launch.base_head == expected and claimed == [retained.activation]
                    assert helper.git(root, "cat-file", "-e", expected, check=False).returncode == 0
                    staged.append(retained.activation)
                    if movement == "expired_after_staging":
                        interrupted.append(retained.activation)
                        monkeypatch.setattr(helper, "now", lambda: EXPIRES)
                    elif movement == "conflict_after_staging":
                        interrupted.append(retained.activation)
                        record_result_conflict()
                return result

            if staged_ref_drift:
                checkout = tasks[1]
                location = "/api/location?" + urlencode({"location[directory]": str(checkout)})
                feature = "refs/heads/" + helper.branch(checkout)
                request = connection.request

                def move_during_location(method, path, payload=None):
                    result = request(method, path, payload)
                    if (method, path) == ("GET", location) and staged and not interrupted:
                        assert helper.git(checkout, "cat-file", "-e", expected, check=False).returncode
                        if movement == "base_moves_during_staged_location":
                            publish(publisher, "move base during refresh location GET")
                        else:
                            helper.git(publisher, "push", "origin", f"HEAD:{feature}")
                        interrupted.extend(staged)
                    return result

                monkeypatch.setattr(connection, "request", move_during_location)

            monkeypatch.setattr(type(store), "claim_refresh", observe_claim)
            monkeypatch.setattr(helper, "fetch_github_branch", stop_after_staging)
            invoke("initiative-auto", "resume", grant)
            retained = store.execution(grant, "slice-b")
            assert retained is not None and retained.state == "reserved" and interrupted == [retained.activation]
            assert git_state() == before
            assert helper.git(tasks[1], "cat-file", "-e", expected, check=False).returncode
            assert not helper.resolved_active_path(tasks[1]).exists()
            second = writers["slice-b"]
            assert not second.created and not second.prompted and not second.release_calls
            return
        if movement == "branch_switch_after_copy":
            checkout = tasks[1]
            original_branch = helper.branch(checkout)
            alternate_branch = "dbsctr/test/same-base"
            helper.git(checkout, "branch", "--track", alternate_branch, "origin/main")
            switched = []

            def switch_during_feature_read(root, url, ref, env):
                result = remote_head(root, url, ref, env)
                if (root == checkout and ref == f"refs/heads/{original_branch}" and not switched
                        and helper.git(checkout, "cat-file", "-e", expected, check=False).returncode == 0):
                    helper.git(checkout, "switch", alternate_branch)
                    assert helper.git(checkout, "rev-parse", "HEAD").stdout.strip() == previous
                    switched.append(True)
                return result

            monkeypatch.setattr(helper, "github_remote_head", switch_during_feature_read)
            invoke("initiative-auto", "resume", grant)
            assert switched and helper.branch(checkout) == alternate_branch
            assert git_state() == before
            for name in (original_branch, alternate_branch):
                assert helper.git(checkout, "rev-parse", f"refs/heads/{name}").stdout.strip() == previous
            retained = store.execution(grant, "slice-b")
            assert retained is not None and retained.state == "reserved"
            second = writers["slice-b"]
            assert not second.created and not second.prompted and not second.release_calls
            return
        movements = []
        git = helper.git

        def lose_reply(root, *args, **kwargs):
            if "merge" in args and "--ff-only" in args:
                row = store.execution(grant, "slice-b")
                assert row and row.state == "reserved" and row.activation.launch.base_head == expected
                movements.append(git(root, *args, **kwargs))
                raise OSError("lost refresh response")
            return git(root, *args, **kwargs)

        monkeypatch.setattr(helper, "git", lose_reply)
        if late_refresh:
            claim = type(store).claim_refresh
            claimed = []

            def interrupt_after_claim(self, activation, before):
                with pytest.raises(batch.core.Unavailable, match="effect_lock_busy"):
                    with batch.authority.initiative_effect_lock(runtime.custody, grant, timeout=0):
                        pytest.fail("worker refresh claim was outside the grant lock")
                claim(self, activation, before)
                claimed.append(activation)
                if movement == "expired_after_refresh_claim":
                    monkeypatch.setattr(helper, "now", lambda: EXPIRES)
                else:
                    record_result_conflict()

            monkeypatch.setattr(type(store), "claim_refresh", interrupt_after_claim)
            invoke("initiative-auto", "resume", grant)
            assert len(claimed) == 1 and claimed[0].slice_id == "slice-b"
            monkeypatch.setattr(helper, "now", lambda: NOW)
            invoke("initiative-auto", "resume", grant)
            second = writers["slice-b"]
            assert len(claimed) == 1 and not movements
            assert not second.created and not second.prompted and not second.release_calls
            assert git_state() == before
            assert git(tasks[1], "rev-parse", "HEAD").stdout.strip() == previous
            assert not helper.resolved_active_path(tasks[1]).exists()
            return
        assert invoke("initiative-auto", "resume", grant)["state"] == "uncertain"
        assert not writers["slice-b"].created
        for state in ("session_ready", "held", "registered", "release_accepted"):
            assert invoke("initiative-auto", "resume", grant)["state"] == state
        assert len(movements) == 1
        assert git(tasks[1], "rev-parse", "HEAD").stdout.strip() == expected
        assert (tasks[1] / "predecessor.txt").read_bytes() == (publisher / "predecessor.txt").read_bytes()
    for task, (key, writer) in zip(tasks, writers.items(), strict=True):
        assert len(writer.created) == len(writer.prompted) == len(writer.release_calls) == 1
        cycle = helper.load(task)[1]
        assert cycle["cycle_id"] == spec[key]["cycle_id"]
        assert cycle["initiative_approval"]["method"] == "initiative_auto"
        assert runtime.observed(writer.created[0]).cycle_id == cycle["cycle_id"]


def test_direct_draft_accept_refuses_worker_remap_during_confirmation(wave_pair, monkeypatch):
    helper, runtime, spec, connection, tasks = wave_pair
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    directory = str(tasks[0])

    class WorkerRemaps(Operator):
        def readline(self, *args):
            line = super().readline(*args)
            connection.locations[directory] = {**connection.locations[directory], "project": {"id": "other"}}
            return line

    monkeypatch.setattr(helper.sys, "stdin", WorkerRemaps("ACCEPT " + digest + "\n"))
    with pytest.raises(RuntimeError, match="opencode_worker_project_changed"):
        batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    grant = batch.l.digest({"schema_version": 1, "kind": "initiative_grant", "value": review["proposal"]})
    assert not list(runtime.custody.directory.glob("draft-batch-*"))
    with pytest.raises(FileNotFoundError):
        batch.authority.read_grant(runtime.custody, grant)


def test_draft_remap_in_late_reservation_guard_leaves_no_claim(wave_pair, monkeypatch):
    helper, runtime, spec, connection, _ = wave_pair
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    authorize = batch.authorize
    checks = {}

    def remap_after_guard(*args):
        proposal = authorize(*args)
        graph, key = args[2:4]
        checks[key] = checks.get(key, 0) + 1
        if checks[key] == 2:
            directory = graph["workers"][key]["checkout"]
            connection.locations[directory] = {**connection.locations[directory], "project": {"id": "other"}}
        return proposal

    monkeypatch.setattr(batch, "authorize", remap_after_guard)
    monkeypatch.setattr(runtime, "worker_writer", lambda *_: pytest.fail("reserved remapped worker"))
    reports = batch.build(runtime, grant, lambda: NOW)
    assert checks == dict.fromkeys(spec, 2)
    assert {row["state"] for row in reports.values()} == {"blocked"}
    assert all(batch.journal(runtime.custody, grant, key).execution(grant, key) is None for key in spec)


def test_draft_initial_persistence_rejects_renewal_after_recomputation(wave_pair, monkeypatch):
    helper, runtime, spec, _, _ = wave_pair
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    original = runtime.wave_qualification
    observed = original()
    fresh = {**observed, "proof": {"evidence_digest": "6" * 64, "valid_from": NOW,
                                    "valid_until": "2026-11-24T21:00:00Z"}}
    checks = iter((observed, observed, fresh))
    monkeypatch.setattr(runtime, "wave_qualification", lambda: next(checks))
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    with pytest.raises(ValueError, match="initiative_wave_qualification_changed"):
        batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    grant = batch.l.digest({"schema_version": 1, "kind": "initiative_grant", "value": review["proposal"]})
    assert not list(runtime.custody.directory.glob("draft-batch-*"))
    with pytest.raises(FileNotFoundError):
        batch.authority.read_grant(runtime.custody, grant)


@pytest.mark.parametrize("late_change", ["mapping", "witness"])
def test_direct_draft_accept_rechecks_after_final_live_guard(wave_pair, monkeypatch, late_change):
    helper, runtime, spec, connection, _ = wave_pair
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    qualify = runtime.wave_qualification
    calls = []
    request = connection.request
    last_directory = review["graph"]["workers"]["slice-b"]["checkout"]
    last_path = "/api/location?" + urlencode({"location[directory]": last_directory})
    witness = runtime.custody.directory / "initiative-native-qualification.json"
    initial = json.loads(witness.read_bytes())

    def final_live_guard():
        value = qualify()
        calls.append(value)
        if len(calls) == 3 and late_change == "mapping":
            connection.locations[last_directory] = {**connection.locations[last_directory], "project": {"id": "other"}}
        return value

    def exchange(self, method, path, payload=None):
        response = request(method, path, payload)
        if len(calls) == 3 and path == last_path and late_change == "witness":
            renewed = dict(initial, valid_from=NOW, valid_until="2026-11-24T21:00:00Z", evidence_digest="6" * 64)
            witness.write_bytes(batch.l.canonical(renewed))
        return response

    monkeypatch.setattr(runtime, "wave_qualification", final_live_guard)
    monkeypatch.setattr(native.LoopbackTransport, "request", exchange)
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    with pytest.raises((RuntimeError, ValueError), match="opencode_worker_project_changed|initiative_wave_qualification_changed"):
        batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    assert len(calls) == 3
    grant = batch.l.digest({"schema_version": 1, "kind": "initiative_grant", "value": review["proposal"]})
    assert not list(runtime.custody.directory.glob("draft-batch-*"))
    with pytest.raises(FileNotFoundError):
        batch.authority.read_grant(runtime.custody, grant)


@pytest.mark.parametrize("late_change", ["withdraw", "replace", "expire_at_journal_check"])
def test_draft_checks_local_witness_and_clock_last_before_reservation(wave_pair, monkeypatch, late_change):
    helper, runtime, spec, connection, _ = wave_pair
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    witness = runtime.custody.directory / "initiative-native-qualification.json"
    initial = json.loads(witness.read_bytes())
    authorize = batch.authorize
    request = connection.request
    reads = []
    checks = []
    clock = [NOW]

    def late_guard(*args):
        proposal = authorize(*args)
        if args[3] == "slice-a":
            checks.append(args[3])
        return proposal

    def exchange(self, method, path, payload=None):
        response = request(method, path, payload)
        if len(checks) == 2 and path.startswith("/api/location?") and not reads:
            reads.append(path)
            sibling = review["graph"]["workers"]["slice-b"]["checkout"]
            connection.locations[sibling] = {**connection.locations[sibling], "project": {"id": "other"}}
            if late_change == "replace":
                renewed = dict(initial, valid_from=NOW, valid_until="2026-11-24T21:00:00Z", evidence_digest="6" * 64)
                witness.write_bytes(batch.l.canonical(renewed))
            elif late_change == "withdraw":
                witness.unlink()
        return response

    auto_busy = batch._auto_busy

    def check_journal(custody):
        busy = auto_busy(custody)
        if reads and late_change == "expire_at_journal_check":
            clock[0] = EXPIRES
        return busy

    monkeypatch.setattr(batch, "authorize", late_guard)
    monkeypatch.setattr(batch, "_auto_busy", check_journal)
    monkeypatch.setattr(native.LoopbackTransport, "request", exchange)
    monkeypatch.setattr(runtime, "worker_writer", lambda *_: pytest.fail("reserved worker after witness changed"))
    assert batch.build(runtime, grant, lambda: clock[0])["slice-a"]["state"] == "blocked"
    assert len(reads) == 1
    if late_change == "expire_at_journal_check":
        assert clock[0] == EXPIRES
    assert batch.journal(runtime.custody, grant, "slice-a").execution(grant, "slice-a") is None


def test_wave_renewal_retains_exact_decision_but_never_expands_capacity(wave_pair, monkeypatch):
    helper, runtime, spec, connection, _ = wave_pair
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    witness = runtime.custody.directory / "initiative-native-qualification.json"
    initial = json.loads(witness.read_bytes())
    monkeypatch.setattr(helper, "now", lambda: EXPIRES)
    with pytest.raises(RuntimeError, match="expired"):
        runtime.require_worker_admission(grant)
    fresh = dict(initial, valid_from=EXPIRES, valid_until="2026-11-24T21:00:00Z", evidence_digest="6" * 64)
    for drift in ({"native_capacity": 3}, {"resource_limit": True}, {"evidence_digest": initial["evidence_digest"]}):
        witness.write_bytes(batch.l.canonical(fresh | drift))
        with pytest.raises(ValueError):
            runtime.require_worker_admission(grant)
    witness.write_bytes(batch.l.canonical(fresh))
    assert runtime.require_worker_admission(grant) == review["proposal"]["wave"]
    assert batch.authority.read_grant(runtime.custody, grant)[0] == review["proposal"]
    batch.authority.revoke_grant(runtime.custody, grant, reason_digest="a" * 64, revoked_at=EXPIRES)
    reports = batch.build(runtime, grant, lambda: EXPIRES)
    assert {row["reason"] for row in reports.values()} == {"initiative_grant_revoked"}


def test_capacity_witness_change_after_claim_sends_nothing(wave_pair, monkeypatch):
    helper, runtime, spec, connection, _ = wave_pair
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    directory = review["graph"]["workers"]["slice-a"]["checkout"]
    location_path = "/api/location?" + urlencode({"location[directory]": directory})
    writes = []
    original = runtime.require_launch_issue

    def change(a, worker):
        store = batch.journal(runtime.custody, grant, a.slice_id)
        assert store.history(a.activation_id)[-1].state == "session_claimed"
        connection.project = "project2"
        original(a, worker)

    def exchange(self, method, path, payload=None):
        if path == "/api/model":
            return native.Response(200, {"data": [ROUTE]})
        if (method, path) == ("GET", location_path):
            return native.Response(200, {"directory": directory, "project": {"id": "project1"}})
        if method != "GET":
            writes.append(method)
        return native.Response(404, {"_tag": "SessionNotFoundError", "message": "not found",
                                     "sessionID": path.split("/")[-1]})

    monkeypatch.setattr(native.LoopbackTransport, "request", exchange)
    monkeypatch.setattr(runtime, "require_launch_issue", change)
    for _ in range(2):
        result = batch.build(runtime, grant, lambda: NOW)
        assert result["slice-a"]["state"] == "uncertain"
        assert not writes
    assert not batch.journal(runtime.custody, grant, "slice-b").active(grant) or not any(
        event.state == "session_claimed" for a in batch.journal(runtime.custody, grant, "slice-b").active(grant)
        for event in batch.journal(runtime.custody, grant, "slice-b").history(a.activation.activation_id))


@pytest.mark.parametrize("expires_at_read", ["actor", "location", "journal"])
def test_draft_wave_proof_expiring_during_last_remote_reads_denies_session_create(
        wave_pair, monkeypatch, expires_at_read):
    helper, runtime, spec, connection, _ = wave_pair
    grant_expires = "2026-11-24T21:00:00Z"
    review = batch.prepare(runtime, spec, APPROVED_AT, grant_expires, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, grant_expires, digest, lambda: NOW, wave_limit=2)
    proposal, scope = batch.authority.read_grant(runtime.custody, grant)
    assert proposal["wave"]["proof"]["valid_until"] == EXPIRES < proposal["expires_at"]
    graph = review["graph"]
    approval = batch.authority.CustodyAuthority._review(grant, proposal, scope, None)
    activation = batch.controller.Activation.from_launch(
        approval, "slice-a", runtime.launch(grant, graph, "slice-a"), managed=True)
    store = batch.journal(runtime.custody, grant, "slice-a")
    assert store._reserve(activation)
    assert store._append(store.execution(grant, "slice-a"), "session_claimed")
    writer = runtime.worker_writer(graph["workers"]["slice-a"])
    directory = activation.launch.checkout
    location_path = "/api/location?" + urlencode({"location[directory]": directory})
    assert batch.authority.require_wave(proposal, runtime.wave_qualification, helper.now) == 2
    assert runtime.operator_identity() == proposal["operator_id"]

    actor_reads = []
    location_reads = []
    writes = []

    def slow_actor(*args):
        actor_reads.append(connection.actor)
        if expires_at_read == "actor":
            monkeypatch.setattr(helper, "now", lambda: EXPIRES)
        return connection.actor

    def exchange(self, method, path, payload=None):
        if method == "GET" and path == "/api/model":
            return native.Response(200, {"data": [ROUTE]})
        if (method, path) == ("GET", location_path):
            assert actor_reads
            location_reads.append(path)
            if expires_at_read == "location":
                monkeypatch.setattr(helper, "now", lambda: EXPIRES)
            return native.Response(200, {"directory": directory, "project": {"id": proposal["wave"]["project"]}})
        if method != "GET":
            writes.append((method, path))
        return native.Response(503, {})

    monkeypatch.setattr(helper, "github_json", slow_actor)
    monkeypatch.setattr(native.LoopbackTransport, "request", exchange)
    journal_reads = []
    if expires_at_read == "journal":
        execution = type(store).execution

        def slow_execution(self, *args):
            row = execution(self, *args)
            assert location_reads and row is not None and row.state == "session_claimed"
            journal_reads.append(row)
            monkeypatch.setattr(helper, "now", lambda: EXPIRES)
            return row

        monkeypatch.setattr(type(store), "execution", slow_execution)
    with pytest.raises(batch.core.Ambiguous, match="opencode_session_create_unconfirmed"):
        writer.create_session(activation)
    assert actor_reads and all(actor == {"login": "example", "id": 43} for actor in actor_reads)
    assert location_reads == ([] if expires_at_read == "actor" else [location_path])
    assert bool(journal_reads) == (expires_at_read == "journal")
    assert not writes


def test_draft_actor_reads_native_json_before_selecting_login(launch, monkeypatch):
    helper, fixture, _ = launch
    runtime = helper.DraftWorkerRuntime(fixture.native_task)
    recipe = SimpleNamespace(github_account="example")
    actor = {"login": "example", "id": 43}

    def gh(args, **kwargs):
        assert args[:5] == ["gh", "api", "--hostname", "github.com", "user"]
        stdout = actor["login"] if "--jq" in args else json.dumps(actor)
        return SimpleNamespace(returncode=0, stdout=f"{stdout}\n")

    monkeypatch.setattr(helper.subprocess, "run", gh)
    assert runtime._draft_actor(recipe) == "example"
    actor["login"] = "another"
    with pytest.raises(RuntimeError, match="authenticated GitHub actor"):
        runtime._draft_actor(recipe)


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
        monkeypatch.setattr(runpy, "run_path", lambda path: {"_opencode_service": unavailable})
    elif missing == "actor":
        monkeypatch.setattr(helper, "github_json", lambda *args: {"login": "someone-else"})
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


def enroll_proof(helper, fixture, tmp_path, monkeypatch):
    from test_draft_merge_completion import configure_tree_proof

    plan = tmp_path / "proof-plan.json"
    plan.write_bytes((fixture.repo / PLAN).read_bytes())
    configure_tree_proof(helper, fixture.repo, plan, monkeypatch, repository="example/test")
    (fixture.repo / PLAN).write_bytes(plan.read_bytes())
    helper.git(fixture.repo, "commit", "-am", "Enroll worker profile")


@pytest.mark.parametrize("with_proof", [False, True])
def test_one_approval_registers_real_cycle_and_resumes_across_a_service_restart(
        enrolled, monkeypatch, tmp_path, with_proof):
    helper, fixture, request, spec, service, task = enrolled
    if with_proof:
        enroll_proof(helper, fixture, tmp_path, monkeypatch)
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    review, grant = accept(runtime, spec)
    writer = HeldWriter(batch.journal(runtime.custody, grant, "slice-a"))
    writer.release_locked = True
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer", lambda self, item: writer)
    assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "release_accepted"
    record = helper.load(task)[1]
    assert record["execution"]["schema_version"] == (2 if with_proof else 1)
    if with_proof:
        assert record["tree_proof"]["launch"] == review["graph"]["workers"]["slice-a"]["plan"]["tree_proof"]
    assert record["initiative_approval"]["method"] == "initiative_auto"
    assert record["delivery_intent"] == "draft_pr" and record["risk"] == "critical"
    assert writer.release_receipt is not None
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    first = batch.build(runtime, grant, lambda: NOW)
    assert {item["state"] for item in first.values()} == {"dispatched"}

    # A later process, a restarted service and no request arguments reattach the same worker.
    service.pid, service.endpoint = 8765, "http://127.0.0.1:8500"
    service.version = "2.5.1"
    resumed = helper.DraftWorkerRuntime(fixture.native_task)
    assert batch.build(resumed, grant, lambda: NOW) == first
    assert len(writer.created) == 1
    activation = batch.journal(resumed.custody, grant, "slice-a").execution(grant, "slice-a").activation
    assert resumed.require_operation(activation, "launch").cycle_id == "local-1"
    assert not (resumed.custody.directory / "initiative-runtime.json").exists()
    assert not (resumed.custody.directory / "initiative-native-qualification.json").exists()
    assert resumed.custody.optional_link("birth", "local-1") is None
    assert helper.integration_publication_mode(task, record) == "draft_pr"


@pytest.mark.parametrize(("issue", "change"), [
    (1, "branch"), (2, "branch"), (3, "branch"), (4, "branch"), (3, "index"),
], ids=["authorization", "restore", "commit", "cycle-record", "unrelated-staged-path"])
def test_draft_begin_holds_after_late_local_drift(enrolled, monkeypatch, issue, change):
    helper, fixture, request, spec, _, task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    review, grant = accept(runtime, spec)
    artifacts = review["graph"]["workers"]["slice-a"]["plan"]["artifacts"]
    assert artifacts
    store = batch.journal(runtime.custody, grant, "slice-a")
    writer = HeldWriter(store)
    monkeypatch.setattr(runtime, "worker_writer", lambda *_: writer)
    base = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    approved_branch = helper.branch(task)
    alternate = "dbsctr/test/unapproved"
    helper.git(task, "branch", "--track", alternate, "origin/main")
    registration = runtime._registration_request
    write = type(runtime.custody).write
    authorizations = []
    calls = []

    def observe_write(self, kind, value, *args, **kwargs):
        digest = write(self, kind, value, *args, **kwargs)
        if kind == "initiative_begin":
            authorizations.append(digest)
        return digest

    def change_registration(activation, controller):
        checkout, args, launch = registration(activation, controller)
        before_issue = launch.before_issue

        def drift():
            before_issue()
            calls.append(helper.git(task, "rev-parse", "HEAD").stdout.strip())
            if len(calls) != issue:
                return
            if change == "branch":
                helper.git(task, "update-ref", f"refs/heads/{alternate}", calls[-1])
                helper.git(task, "switch", alternate)
            else:
                (task / "unrelated.txt").write_text("Keep this staged change.\n")
                helper.git(task, "add", "unrelated.txt")

        launch.before_issue = drift
        return checkout, args, launch

    monkeypatch.setattr(type(runtime.custody), "write", observe_write)
    monkeypatch.setattr(runtime, "_registration_request", change_registration)
    batch.build(runtime, grant, lambda: NOW)
    assert len(calls) == issue and len(authorizations) == int(issue > 1)
    expected_head = calls[-1] if issue == 4 else base
    if issue == 4:
        assert helper.git(task, "rev-parse", "HEAD^").stdout.strip() == base
    staged = {entry["path"] for entry in artifacts} if issue == 3 else set()
    if change == "index":
        staged.add("unrelated.txt")

    def assert_held():
        assert store.execution(grant, "slice-a").state == "registration_claimed"
        assert helper.branch(task) == (alternate if change == "branch" else approved_branch)
        assert helper.git(task, "rev-parse", "HEAD").stdout.strip() == expected_head
        assert set(helper.git(task, "diff", "--cached", "--name-only").stdout.splitlines()) == staged
        assert not (helper.cycle_dir(task) / "cycles/local-1.json").exists()
        assert not helper.resolved_active_path(task).exists()
        assert not writer.release_calls

    assert_held()
    batch.build(runtime, grant, lambda: NOW)
    assert len(calls) == issue and len(authorizations) == int(issue > 1)
    assert_held()


def test_preview_selects_exact_native_route_among_backend_aliases(enrolled):
    helper, fixture, request, spec, service, _ = enrolled
    service.models = [dict(ROUTE, id="model-fast"), ROUTE, dict(ROUTE, id="model-ultrafast")]
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    assert review["graph"]["workers"]["slice-a"]["model"] == "fixture/model"
    assert not runtime.custody.directory.exists()


def test_review_binds_exact_worker_model_and_variant(enrolled):
    helper, fixture, request, spec, service, _ = enrolled
    service.models = [dict(ROUTE, providerID="openai", id="gpt-6.2-sol"),
                      dict(ROUTE, providerID="zai-coding-plan", id="glm-5.4",
                           variants=[{"id": "low"}, {"id": "high"}, {"id": "max"}])]
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    spec["slice-a"].update(model="openai/gpt-6.2-sol")
    sol = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    spec["slice-a"].update(model="zai-coding-plan/glm-5.4", variant="high")
    high = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    with pytest.raises(ValueError, match="approval changed"):
        batch.accept(runtime, spec, APPROVED_AT, EXPIRES, sol["approval_digest"], lambda: NOW)
    spec["slice-a"]["variant"] = "max"
    with pytest.raises(ValueError, match="approval changed"):
        batch.accept(runtime, spec, APPROVED_AT, EXPIRES, high["approval_digest"], lambda: NOW)
    spec["slice-a"]["variant"] = "high"
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, high["approval_digest"], lambda: NOW)
    worker = batch.read_retained_graph(runtime.custody, grant)["workers"]["slice-a"]
    assert (worker["agent"], worker["model"], worker["variant"]) == ("build", "zai-coding-plan/glm-5.4", "high")


@pytest.mark.parametrize("variant", [None, False, 1, [], {}, "", " high", "high\n", "high/max", "x" * 257])
def test_claim_requires_one_bounded_variant_id(variant):
    spec = selection()
    spec["first"]["variant"] = variant
    with pytest.raises(ValueError):
        batch.claims(spec)


@pytest.mark.parametrize("catalog", [
    [dict(ROUTE, id="model-fast")], [dict(ROUTE, enabled=False)], [dict(ROUTE, enabled="true")],
    [{k: v for k, v in ROUTE.items() if k != "enabled"}],
    [ROUTE, dict(ROUTE, modelID="other")],
    [dict(ROUTE, variants=[]), dict(ROUTE, id="model-fast")],
])
def test_preview_cannot_borrow_a_route_or_variant(enrolled, catalog):
    helper, fixture, request, spec, service, _ = enrolled
    service.models = catalog
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    with pytest.raises(RuntimeError, match="route is unavailable"):
        batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    assert not runtime.custody.directory.exists()


@pytest.mark.parametrize("variants", [None, [], "medium", [{}], [{"id": "high"}], [{"id": ["medium"]}],
                                      [{"id": "medium"}, {"id": "medium"}]])
def test_model_without_exact_variant_cannot_enter_preview(enrolled, variants):
    helper, fixture, request, spec, service, _ = enrolled
    service.models = [dict(ROUTE, variants=variants)]
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    with pytest.raises(RuntimeError, match="route is unavailable"):
        batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    assert not runtime.custody.directory.exists()


@pytest.mark.parametrize("variant", ["medium", "high"])
def test_disappearing_variant_before_prompt_holds_existing_session(enrolled, monkeypatch, variant):
    helper, fixture, request, spec, service, task = enrolled
    spec["slice-a"]["variant"] = variant
    route = dict(ROUTE, variants=[{"id": variant}, {"id": "low"}])
    service.models = [route]
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    store = batch.journal(runtime.custody, grant, "slice-a")
    writer = HeldWriter(store)
    writer.release_locked = True
    create = writer.create_session

    def disappear(activation):
        session = create(activation)
        service.models = [dict(ROUTE, variants=[{"id": "low"}])]
        return session

    monkeypatch.setattr(writer, "create_session", disappear)
    monkeypatch.setattr(runtime, "worker_writer", lambda item: writer)
    assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "blocked"
    assert len(writer.created) == 1 and not writer.prompted
    retained = store.execution(grant, "slice-a")
    assert retained is not None and retained.state == "session_ready"
    assert not helper.resolved_active_path(task).exists()
    service.models = [route]
    assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "release_accepted"
    assert len(writer.created) == len(writer.prompted) == 1


@pytest.mark.parametrize("effect", ["create_session", "dispatch", "release"])
@pytest.mark.parametrize("expires", [True, False])
def test_last_catalog_read_precedes_final_grant_check(enrolled, monkeypatch, effect, expires):
    helper, fixture, request, spec, service, task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    review, grant = accept(runtime, spec)
    graph = review["graph"]
    approval = batch.authority.CustodyAuthority._review(grant, *batch.authority.read_grant(runtime.custody, grant), None)
    activation = batch.controller.Activation.from_launch(
        approval, "slice-a", runtime.launch(grant, graph, "slice-a"), managed=True)
    writer = runtime.worker_writer(graph["workers"]["slice-a"])
    session = {"id": activation.session_id, "agent": "build", "location": {"directory": str(task)},
               "model": {"providerID": "fixture", "id": "model", "variant": "medium"}}
    text, metadata = native._prompt(activation)
    queued = {"type": "user", "sessionID": activation.session_id, "id": activation.message_id,
              "payload": {"text": text, "metadata": metadata}, "delivery": "queue"}
    calls = []

    def exchange(self, method, path, payload=None):
        calls.append((method, path))
        if method != "GET":
            return native.Response(503, {})
        if path == "/api/model":
            if expires:
                monkeypatch.setattr(helper, "now", lambda: EXPIRES)
            return native.Response(200, {"data": service.models})
        data = [queued] if path.endswith("/inbox") else {} if path.endswith("/active") else session
        return native.Response(200, {"data": data})

    monkeypatch.setattr(native.LoopbackTransport, "request", exchange)
    with pytest.raises((batch.core.Ambiguous, batch.core.Unavailable)):
        getattr(writer, effect)(activation)
    assert ("GET", "/api/model") in calls
    writes = [method for method, _ in calls if method != "GET"]
    assert writes == ([] if expires else ["PATCH" if effect == "release" else "POST"])


def managed_publication(helper, fixture, spec, task, monkeypatch, *, root_oid="1" * 40, after_confirm=None):
    """Real managed composition through registration, with offline identity and effect ports."""
    runtime = helper.ManagedInitiativeRuntime(task)
    branch = helper.branch(task)
    plan = (fixture.repo / PLAN).read_bytes()
    key = "slice-a"
    worker = {k: v for k, v in spec[key].items() if k not in {"cycle_id", "risk"}}
    worker["write_set"].extend(["docs/initiatives/test", "docs/specs/test/BACKLOG.md"])
    recipe = {"schema_version": 6, "authority_checkout": str(fixture.repo), "manifest_path": MANIFEST,
              "github_account": "example", "writer_agent": "build", "workers": {key: worker},
              "slices": {key: {"branch": branch, "cycle_id": "local-1", "context": "test",
                               "risk": "critical", "plan_path": PLAN, "plan_digest": hashlib.sha256(plan).hexdigest()}}}
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", batch.l.canonical(recipe))
    live = {"repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"},
            "root_oid": root_oid, "target_ref": "refs/heads/main", "policy_digest": "a" * 64,
            "enrollment_digest": "b" * 64, "controller_digest": "c" * 64,
            "writer_digest": "d" * 64, "qualification_digest": "e" * 64}
    policy = {"policy_digest": live["policy_digest"], "enrollment_digest": live["enrollment_digest"],
              "delivery": {"role": "operator", "mode": "ordinary"},
              "coordinator": {"target_ref": live["target_ref"], "remote_repository": "example/test",
                               "control_ref": "refs/heads/control", "policy_digest": "f" * 64}}
    cls = helper.ManagedInitiativeRuntime
    monkeypatch.setattr(helper, "integration_policy_snapshot", lambda root: policy)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda root: "auto")
    monkeypatch.setattr(cls, "live_binding", lambda self, recipe: live)
    monkeypatch.setattr(cls, "_witness", lambda self: ({}, None))
    monkeypatch.setattr(cls, "_transport", lambda self, qualified: SimpleNamespace(
        request=lambda method, path: native.Response(200, {"data": [ROUTE]})))
    monkeypatch.setattr(cls, "protected_tick", lambda *args: pytest.fail("unapproved protected tick"))
    writer = HeldWriter(None)
    writer.release_locked = True
    monkeypatch.setattr(cls, "writer", lambda self, store: writer)
    manager, _ = helper.initiative_managed_service(task)
    review = manager.preview((key,), operator_id="github-actor-1", expires_at=EXPIRES)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda root: "draft_pr")
    with pytest.raises(RuntimeError, match="new selections"):
        manager.confirm(review, review.confirmation)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda root: "auto")
    grant = manager.confirm(review, review.confirmation)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda root: "draft_pr")
    writer.store = initiative_service.open_execution(runtime.custody)
    states = ("session_ready", "held", "registered", "release_accepted")
    if after_confirm is not None:
        after_confirm(grant, writer)
        states = states[1:]
    for expected in states:
        report = manager.resume(grant)
        assert report.state == expected, report
    assert writer.release_receipt is not None
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    return runtime, grant, writer


def release_draft_workers(helper, runtime, grant, spec, monkeypatch):
    writers = {key: HeldWriter(batch.journal(runtime.custody, grant, key)) for key in spec}
    for writer in writers.values():
        writer.release_locked = True
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer",
                        lambda self, item: writers[item["plan"]["receipt"]["slice_id"]])
    reports = batch.build(runtime, grant, lambda: NOW)
    assert {key: row["state"] for key, row in reports.items()} == dict.fromkeys(spec, "release_accepted"), reports
    for writer in writers.values():
        assert writer.release_receipt is not None
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
    return writers


def gate_commit_with_evidence(helper, task, changed, monkeypatch):
    monkeypatch.chdir(task)
    ws = SimpleNamespace(core=helper, root=task)
    gate = post.required_gates(ws)[0]
    post.evidence(ws, gate, paths=[changed], code=0)
    path, record = helper.load(task)
    assert record["state"] == "active"
    monkeypatch.setattr(helper.sys, "argv", ["dbsctrctl", "gate-commit", "--message", "worker change",
                                            "--gates", gate, "--paths", changed])
    return path, record, gate


def gate_commit_state(helper, task, record_path, changed):
    return (helper.git(task, "rev-parse", "HEAD").stdout,
            (helper.git_dir(task) / "index").read_bytes(), record_path.read_bytes(),
            (task / changed).read_bytes())


def assert_worker_gate_commit(helper, task, changed, previous_head, previous_record, gate, *, staged=()):
    commit = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    assert helper.git(task, "rev-parse", "HEAD^").stdout == previous_head
    assert helper.git(task, "show", "--format=", "--name-only", "HEAD").stdout.strip() == changed
    assert helper.git(task, "diff", "--cached", "--name-only", "HEAD", "--").stdout.splitlines() == list(staged)
    _, saved = helper.load(task)
    assert saved["commits"] == previous_record["commits"] + [{"id": commit, "gates": [gate]}]
    evidence = previous_record["gates"][gate]["evidence"]
    assert saved["gates"][gate]["evidence"] == evidence
    item = saved["evidence"]["items"][evidence]
    assert item["commit"] == commit
    assert item["paths"] == previous_record["evidence"]["items"][evidence]["paths"] == {
        changed: helper.git(task, "rev-parse", f"HEAD:{changed}").stdout.strip()
    }


@pytest.mark.parametrize("case", ["valid", "index-install-failure"])
def test_draft_worker_gate_commit_preserves_state_on_index_install_failure(enrolled, monkeypatch, capsys, case):
    helper, fixture, request, spec, _, task = enrolled
    changed = "tracked.txt"
    spec["slice-a"]["write_set"].append(changed)
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    work_file = task / changed
    work_file.write_text("legitimate prestaged change\n")
    helper.git(task, "add", "--", changed)
    work_file.write_text("draft worker change validated for commit\n")
    path, record, gate = gate_commit_with_evidence(helper, task, changed, monkeypatch)
    assert helper.git(task, "show", f":{changed}").stdout == "legitimate prestaged change\n"
    head, index_bytes, record_bytes, work_bytes = gate_commit_state(helper, task, path, changed)
    git_dir = helper.git_dir(task)
    index, lock = (git_dir / "index").resolve(), git_dir / "index.lock"
    capsys.readouterr()

    if case == "index-install-failure":
        replace_index = helper.os.replace
        faulted = False

        def refuse_index_install(source, destination, **kwargs):
            nonlocal faulted
            if Path(destination).resolve() == index:
                faulted = True
                raise OSError("injected registered task index installation failure")
            return replace_index(source, destination, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(helper.os, "replace", refuse_index_install)
            status = helper.main()
        output = capsys.readouterr()
        assert faulted, output
        assert status == 1 and output.err.strip() and "Traceback" not in output.err, output
        assert index.read_bytes() == index_bytes
        assert path.read_bytes() == record_bytes
        assert work_file.read_bytes() == work_bytes
        assert not lock.exists()
        assert helper.git(task, "rev-parse", "HEAD").stdout == head, output.err

    assert helper.main() == 0, capsys.readouterr().err
    assert not lock.exists()
    assert_worker_gate_commit(helper, task, changed, head, record, gate)


@pytest.mark.parametrize("interruption", ["before-replace", "after-replace"])
def test_registered_draft_gate_commit_recovers_failed_record_save(enrolled, monkeypatch, capsys, interruption):
    helper, fixture, request, spec, _, task = enrolled
    changed = "tracked.txt"
    spec["slice-a"]["write_set"].append(changed)
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    (task / changed).write_text("legitimate prestaged change\n")
    helper.git(task, "add", "--", changed)
    (task / changed).write_text("worker change validated for commit\n")
    path, record, gate = gate_commit_with_evidence(helper, task, changed, monkeypatch)
    _, receipt = helper.worker_gate_custody(task, record)
    before = gate_commit_state(helper, task, path, changed)
    reflog = helper.git(task, "reflog", "show", "--format=%H", "HEAD").stdout
    git_dir = helper.git_dir(task)
    index, lock = git_dir / "index", git_dir / "index.lock"
    index_stat = index.stat()
    replace_file = helper.os.replace
    git = helper.git
    save_heads, retry_commits = [], []

    def fail_first_record_replace(source, destination, **kwargs):
        if Path(destination) == path and not save_heads:
            save_heads.append(git(task, "rev-parse", "HEAD").stdout)
            if interruption == "after-replace":
                replace_file(source, destination, **kwargs)
            raise OSError("injected worker Cycle Record save failure")
        return replace_file(source, destination, **kwargs)

    capsys.readouterr()
    with monkeypatch.context() as patch:
        patch.setattr(helper.os, "replace", fail_first_record_replace)
        status = helper.main()
    output = capsys.readouterr()
    assert len(save_heads) == 1, output
    assert status == 1 and "injected worker Cycle Record save failure" in output.err, output
    failed_head, failed_index, failed_record, failed_work = gate_commit_state(helper, task, path, changed)
    assert failed_head == save_heads[0]
    assert failed_work == before[3]
    assert not lock.exists()
    if interruption == "after-replace":
        assert failed_head != before[0]
        assert failed_record != before[2]
        assert receipt.is_file()
        assert_worker_gate_commit(helper, task, changed, before[0], record, gate)
    else:
        assert failed_record == before[2]
    if failed_head == before[0]:
        assert failed_index == before[1]
        restored = index.stat()
        assert (restored.st_mode, restored.st_mtime_ns) == (index_stat.st_mode, index_stat.st_mtime_ns)
        assert git(task, "reflog", "show", "--format=%H", "HEAD").stdout == reflog
    else:
        assert git(task, "rev-parse", "HEAD^").stdout == before[0]
        assert git(task, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").stdout.splitlines() == [changed]
        assert git(task, "show", f"HEAD:{changed}").stdout.encode() == before[3]
        assert git(task, "reflog", "show", "--format=%H", "HEAD").stdout == failed_head + reflog

    def observe_retry_git(root, *args, **kwargs):
        if args[0] in {"commit", "commit-tree"}:
            retry_commits.append(args[0])
        return git(root, *args, **kwargs)

    # Match the saved inode even when its file fsync preceded the rename.
    fsync, unlink, samestat = helper.os.fsync, Path.unlink, helper.os.path.samestat
    record_directory = path.parent.stat()
    synced_files, directory_synced_for, retired_after_sync = [], [], []

    def observe_fsync(fd):
        info = helper.os.fstat(fd)
        fsync(fd)
        if samestat(info, record_directory):
            directory_synced_for.append(path.stat())
        else:
            synced_files.append(info)

    def observe_receipt_unlink(target, *args, **kwargs):
        if target == receipt:
            saved_record = path.stat()
            retired_after_sync.append((
                any(samestat(info, saved_record) for info in synced_files),
                any(samestat(info, saved_record) for info in directory_synced_for),
            ))
        return unlink(target, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(helper, "git", observe_retry_git)
        patch.setattr(helper.os, "fsync", observe_fsync)
        patch.setattr(Path, "unlink", observe_receipt_unlink)
        status = helper.main()
    output = capsys.readouterr()
    final_head = git(task, "rev-parse", "HEAD").stdout
    assert git(task, "reflog", "show", "--format=%H", "HEAD").stdout == final_head + reflog
    if failed_head != before[0]:
        assert final_head == failed_head and not retry_commits
    assert not lock.exists()
    assert status == 0, output
    assert_worker_gate_commit(helper, task, changed, before[0], record, gate)
    assert retired_after_sync == [(True, True)], "receipt must outlive file and directory fsync"
    assert not receipt.exists()
    if interruption == "after-replace":
        (task / changed).write_text("freshly validated follow-up change\n")
        _, next_record, next_gate = gate_commit_with_evidence(helper, task, changed, monkeypatch)
        capsys.readouterr()
        assert helper.main() == 0, capsys.readouterr().err
        assert_worker_gate_commit(helper, task, changed, final_head, next_record, next_gate)


@pytest.mark.parametrize("case", [
    "valid", "unvalidated-stage", "native-ref-veto", "prepared-expiry", "post-commit-stage", "configured-ref-hook",
    "configured-post-commit-notes", "configured-post-commit-python-notes",
    "configured-post-commit-copied-git-notes", "configured-post-commit-nonmatching-git-notes",
])
def test_registered_draft_gate_commit_honors_native_hooks(enrolled, monkeypatch, capsys, tmp_path, case):
    helper, fixture, request, spec, _, task = enrolled
    copied_git_cases = {"configured-post-commit-copied-git-notes", "configured-post-commit-nonmatching-git-notes"}
    nonmatching_git = case == "configured-post-commit-nonmatching-git-notes"
    notes_cases = {"configured-post-commit-notes", "configured-post-commit-python-notes"} | copied_git_cases
    if case == "configured-ref-hook" or case in notes_cases:
        version = helper.git(task, "version").stdout.split()[2]
        if tuple(map(int, version.split(".")[:2])) < (2, 56):
            pytest.skip("configured Git hooks require Git 2.56")
    changed, extra = "tracked.txt", "extra.txt"
    spec["slice-a"]["write_set"].extend([changed, extra])
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    (task / changed).write_text("legitimate prestaged change\n")
    helper.git(task, "add", "--", changed)
    (task / changed).write_text("worker change validated for commit\n")
    path, record, gate = gate_commit_with_evidence(helper, task, changed, monkeypatch)

    hooks = tmp_path / "configured-hooks"
    hooks.mkdir()
    helper.git(task, "config", "--local", "core.hooksPath", str(hooks))
    pre_commit = hooks / "pre-commit"
    prelude = "#!/bin/sh\nset -eu\n"
    stage_extra = "printf 'unvalidated hook edit\\n' > extra.txt\ngit add -- extra.txt\n"
    pre_commit.write_text(
        prelude + (stage_extra if case == "unvalidated-stage" else "")
        + 'printf "ran\\n" >> "$(dirname "$0")/pre-commit-runs"\n'
    )
    pre_commit.chmod(0o755)
    reference = hooks / "reference-transaction"
    reference.write_text(
        prelude + '[ "$1" = prepared ] || exit 0\n'
        'cat >> "$(dirname "$0")/prepared-refs"\n'
        + ("echo 'fixture rejected ref update' >&2\nexit 1\n" if case == "native-ref-veto" else "")
    )
    reference.chmod(0o755)
    if case == "configured-ref-hook":
        configured = hooks / "configured-ref-hook"
        configured.write_text(prelude + 'printf "%s\\n" "$1" >> "$(dirname "$0")/configured-ref-phases"\n')
        configured.chmod(0o755)
        helper.git(task, "config", "--local", "hook.fixture-ref.command", shlex.quote(str(configured)))
        helper.git(task, "config", "--local", "hook.fixture-ref.event", "reference-transaction")
    if case in notes_cases:
        command = "git notes add -m 'configured post-commit note' HEAD"
        if case == "configured-post-commit-python-notes":
            script = hooks / "add-note.py"
            script.write_text(
                "import subprocess\n\n"
                "subprocess.run(['git', 'notes', 'add', '-m', 'configured post-commit note', 'HEAD'], check=True)\n"
            )
            command = shlex.join([sys.executable, str(script)])
        elif case in copied_git_cases:
            git_path = shutil.which("git", path=helper.GIT_REPOSITORY_ENV.get("PATH", helper.os.defpath))
            assert git_path is not None
            nested_git = tmp_path / "git"
            shutil.copyfile(git_path, nested_git)
            nested_git.chmod(0o700)
            assert not nested_git.samefile(git_path)
            if nonmatching_git:
                # A trailer changes the file bytes without changing Linux ELF execution.
                with nested_git.open("ab") as executable:
                    executable.write(b"\nnonmatching Git fixture\n")
            note_args = ["add", "-m", "configured post-commit note", "HEAD"]
            subprocess.run([str(nested_git), "notes", "--ref=refs/notes/native-control", *note_args],
                           cwd=task, env=helper.GIT_REPOSITORY_ENV, check=True)
            command = shlex.join([str(nested_git), "notes", *note_args])
            command += " 2>" + shlex.quote(str(hooks / "nested-git-errors"))
        helper.git(task, "config", "--local", "hook.fixture-notes.command", command)
        helper.git(task, "config", "--local", "hook.fixture-notes.event", "post-commit")
    if case == "post-commit-stage":
        post_commit = hooks / "post-commit"
        post_commit.write_text(
            prelude + "printf 'follow-up hook edit\\n' > extra.txt\ngit add -- extra.txt\n"
            'printf "ran\\n" >> "$(dirname "$0")/post-commit-runs"\n'
        )
        post_commit.chmod(0o755)
    index = helper.git_dir(task) / "index"
    expired_checks = []
    if case == "prepared-expiry":
        def now_at_prepared_hook():
            if (hooks / "prepared-refs").exists():
                expired_checks.append(EXPIRES)
                return EXPIRES
            return NOW

        monkeypatch.setattr(helper, "now", now_at_prepared_hook)
        helper.os.utime(index, ns=(index.stat().st_atime_ns, 1_700_000_000_123_456_789))
    index_stat = index.stat()
    branch = helper.git(task, "symbolic-ref", "HEAD").stdout.strip()
    reflog = helper.git(task, "reflog", "show", "--format=%H", "HEAD").stdout
    before = gate_commit_state(helper, task, path, changed)
    capsys.readouterr()

    status = helper.main()
    output = capsys.readouterr()
    assert (hooks / "pre-commit-runs").read_text() == "ran\n", output
    git_dir = helper.git_dir(task)
    assert not (git_dir / "index.lock").exists()
    assert not list(git_dir.glob("dbsctr-gate-*"))
    assert helper.git(task, "symbolic-ref", "HEAD").stdout.strip() == branch
    if case != "unvalidated-stage":
        prepared = (hooks / "prepared-refs").read_text().splitlines()
        updates = [row.split() for row in prepared if row.split()[-1] == branch]
        assert len(updates) == 1 and updates[0][0] == before[0].strip()
    if case in {"valid", "post-commit-stage", "configured-ref-hook"} or case in notes_cases:
        assert status == 0, output
        if case == "post-commit-stage":
            assert (hooks / "post-commit-runs").read_text() == "ran\n"
            assert (task / extra).read_bytes() == b"follow-up hook edit\n"
            staged = helper.git(task, "show", f":{extra}", check=False)
            assert staged.stdout == "follow-up hook edit\n", staged.stderr
        else:
            assert not (task / extra).exists()
        assert_worker_gate_commit(helper, task, changed, before[0], record, gate,
                                  staged=(extra,) if case == "post-commit-stage" else ())
        assert updates[0][1] == helper.git(task, "rev-parse", "HEAD").stdout.strip()
        assert (task / changed).read_bytes() == before[3]
        if case == "configured-ref-hook":
            phases = (hooks / "configured-ref-phases").read_text().splitlines()
            assert {"prepared", "committed"} <= set(phases) <= {"preparing", "prepared", "committed", "aborted"}, phases
        if case in notes_cases:
            note = helper.git(task, "notes", "show", "HEAD", check=False)
            diagnostic = (hooks / "nested-git-errors").read_text() if case in copied_git_cases else ""
            if nonmatching_git:
                assert note.returncode == 1 and not note.stdout, (note, output)
                assert "worker gate hook caller is not Git" in diagnostic, diagnostic
            else:
                assert note.returncode == 0 and note.stdout == "configured post-commit note\n", (
                    note.stderr, diagnostic, output)
        if case in copied_git_cases:
            note_updates = [row.split() for row in prepared if row.split()[-1] == "refs/notes/commits"]
            if nonmatching_git:
                assert not note_updates, prepared
            else:
                note_tip = helper.git(task, "rev-parse", "refs/notes/commits").stdout.strip()
                assert note_updates == [["0" * len(note_tip), note_tip, "refs/notes/commits"]], prepared
        if case == "configured-post-commit-python-notes":
            assert any(row.split()[-1] == "refs/notes/commits" for row in prepared), prepared
    else:
        assert status == 1 and output.err and "Traceback" not in output.err, output
        if case == "prepared-expiry":
            assert expired_checks
            restored = index.stat()
            assert (restored.st_mode, restored.st_mtime_ns) == (index_stat.st_mode, index_stat.st_mtime_ns)
        else:
            diagnostic = {"unvalidated-stage": "validated HEAD or tree",
                          "native-ref-veto": "fixture rejected ref update"}[case]
            assert diagnostic in output.err
        assert gate_commit_state(helper, task, path, changed) == before
        assert helper.git(task, "reflog", "show", "--format=%H", "HEAD").stdout == reflog
        if case == "unvalidated-stage":
            assert (task / extra).read_bytes() == b"unvalidated hook edit\n"
        else:
            assert not (task / extra).exists()


@pytest.mark.skipif(sys.platform != "linux", reason="the worker hook interposer uses Linux procfs")
@pytest.mark.parametrize("case", ["same", "copied", "nonmatching"])
def test_worker_gate_hooks_match_running_git_bytes(tmp_path, case):
    from runpy import run_path

    core_path = fixtures.SCRIPT.parents[2] / "dot_local/share/dotfiles-ai/dbsctrctl_core.py"
    helper = SimpleNamespace(**run_path(str(core_path)))
    version = helper.git(tmp_path, "version").stdout.split()[2]
    if tuple(map(int, version.split(".")[:2])) < (2, 56):
        pytest.skip("configured Git hooks require Git 2.56")
    git = shutil.which("git", path=helper.GIT_REPOSITORY_ENV.get("PATH", helper.os.defpath))
    assert git is not None
    git = str(Path(git).absolute())

    root = tmp_path / "repo"
    root.mkdir()
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    helper.git(root, "init", "--template=", "--initial-branch=fixture")
    helper.git(root, "config", "--local", "user.name", "Fixture")
    helper.git(root, "config", "--local", "user.email", "fixture@example.org")
    helper.git(root, "config", "--local", "commit.gpgsign", "false")
    helper.git(root, "config", "--local", "core.hooksPath", str(hooks))
    helper.git(root, "commit", "--allow-empty", "-m", "base")
    old = helper.git(root, "rev-parse", "HEAD").stdout.strip()

    note_args = ["add", "-m", "configured post-commit note", "HEAD"]
    nested_git = git
    if case != "same":
        copy = tmp_path / "git"
        shutil.copyfile(git, copy)
        copy.chmod(0o700)
        assert copy.read_bytes() == Path(git).read_bytes()
        assert not copy.samefile(git)
        nested_git = str(copy)
        if case == "nonmatching":
            with copy.open("ab") as executable:
                executable.write(b"\nnonmatching Git fixture\n")
            subprocess.run([nested_git, "notes", "--ref=refs/notes/native-control", *note_args],
                           cwd=root, env=helper.GIT_REPOSITORY_ENV, check=True)

    prepared_refs = hooks / "prepared-refs"
    reference = hooks / "reference-transaction"
    reference.write_text(
        '#!/bin/sh\nset -eu\n[ "$1" = prepared ] || exit 0\n'
        f"cat >> {shlex.quote(str(prepared_refs))}\n"
    )
    reference.chmod(0o755)
    helper.git(root, "config", "--local", "hook.fixture-notes.command", shlex.join([nested_git, "notes", *note_args]))
    helper.git(root, "config", "--local", "hook.fixture-notes.event", "post-commit")

    guard = tmp_path / "guard"
    guard.mkdir()
    branch = "refs/heads/fixture"
    env = helper.worker_gate_commit_hooks(root, guard, branch, helper.GIT_REPOSITORY_ENV)
    requests = []
    outcome = helper.worker_gate_process([git, "commit", "--allow-empty", "-m", "candidate"], root, env, requests.append)
    assert outcome.returncode == 0, outcome.stderr
    new = helper.git(root, "rev-parse", "HEAD").stdout.strip()
    assert new != old
    assert requests == [[old, new]]
    prepared = [line.split() for line in prepared_refs.read_text().splitlines()]
    assert [row for row in prepared if row[-1] == branch] == [[old, new, branch]]

    notes_ref = "refs/notes/commits"
    note = helper.git(root, "notes", "show", "HEAD", check=False)
    notes_updates = [row for row in prepared if row[-1] == notes_ref]
    if case == "nonmatching":
        assert note.returncode == 1 and not note.stdout, note
        assert not notes_updates, prepared
        assert "worker gate hook caller is not Git" in outcome.stderr, outcome.stderr
    else:
        assert note.returncode == 0 and note.stdout == "configured post-commit note\n", outcome.stderr
        notes_tip = helper.git(root, "rev-parse", notes_ref).stdout.strip()
        assert notes_updates == [["0" * len(notes_tip), notes_tip, notes_ref]], prepared


def test_worker_gate_commit_retries_refusal_after_receipt_expiry(enrolled, monkeypatch, capsys, tmp_path):
    helper, fixture, request, spec, _, task = enrolled
    changed = "tracked.txt"
    spec["slice-a"]["write_set"].append(changed)
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    (task / changed).write_text("legitimate prestaged change\n")
    helper.git(task, "add", "--", changed)
    (task / changed).write_text("worker change validated for commit\n")
    path, record, gate = gate_commit_with_evidence(helper, task, changed, monkeypatch)
    before = gate_commit_state(helper, task, path, changed)
    branch = helper.git(task, "symbolic-ref", "HEAD").stdout.strip()
    reflog = helper.git(task, "reflog", "show", "--format=%H", branch).stdout
    hooks = tmp_path / "receipt-hooks"
    hooks.mkdir()
    helper.git(task, "config", "--local", "core.hooksPath", str(hooks))
    reference = hooks / "reference-transaction"
    reference.write_text('#!/bin/sh\nset -eu\ncat >> "$(dirname "$0")/$1-refs"\n')
    reference.chmod(0o755)

    custody_type = type(runtime.custody)
    write = custody_type._write
    persisted = []

    def expire_after_receipt(custody, destination, raw):
        write(custody, destination, raw)
        if destination.parent.name == "worker-gates":
            assert destination.read_bytes() == raw
            persisted.append(destination)

    capsys.readouterr()
    with monkeypatch.context() as patch:
        patch.setattr(custody_type, "_write", expire_after_receipt)
        patch.setattr(helper, "now", lambda: EXPIRES if persisted else NOW)
        status = helper.main()
    output = capsys.readouterr()
    assert len(persisted) == 1, output
    assert gate_commit_state(helper, task, path, changed) == before, output
    assert helper.git(task, "show", f":{changed}").stdout == "legitimate prestaged change\n"
    assert helper.git(task, "reflog", "show", "--format=%H", branch).stdout == reflog
    assert status == 1 and "Traceback" not in output.err, output
    assert "inactive" in output.err or "expired" in output.err, output
    aborted = (hooks / "aborted-refs").read_text().splitlines()
    assert any(row.split()[0] == before[0].strip() and row.split()[-1] == branch for row in aborted)

    # The retry gets a fresh live authority check under the fixture's valid clock.
    assert helper.main() == 0, capsys.readouterr().err
    assert_worker_gate_commit(helper, task, changed, before[0], record, gate)


def test_worker_gate_commit_refuses_same_tip_branch_rename(enrolled, monkeypatch, capsys, tmp_path):
    helper, fixture, request, spec, _, task = enrolled
    changed = "tracked.txt"
    spec["slice-a"]["write_set"].append(changed)
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    (task / changed).write_text("legitimate prestaged change\n")
    helper.git(task, "add", "--", changed)
    (task / changed).write_text("worker change validated for commit\n")
    path, _, _ = gate_commit_with_evidence(helper, task, changed, monkeypatch)
    before = gate_commit_state(helper, task, path, changed)
    branch = helper.git(task, "symbolic-ref", "HEAD").stdout.strip()
    hooks = tmp_path / "rename-hooks"
    hooks.mkdir()
    helper.git(task, "config", "--local", "core.hooksPath", str(hooks))
    pre_commit = hooks / "pre-commit"
    pre_commit.write_text(
        '#!/bin/sh\nset -eu\ngit branch -m hook-renamed\n'
        'git rev-parse HEAD > "$(dirname "$0")/renamed-tip"\n'
    )
    pre_commit.chmod(0o755)

    capsys.readouterr()
    status = helper.main()
    output = capsys.readouterr()
    renamed_tip = hooks / "renamed-tip"
    assert renamed_tip.exists(), output
    assert renamed_tip.read_text() == before[0]
    assert helper.git(task, "symbolic-ref", "HEAD").stdout.strip() == "refs/heads/hook-renamed"
    assert helper.git(task, "show-ref", "--verify", "--quiet", branch, check=False).returncode == 1
    assert gate_commit_state(helper, task, path, changed) == before, output
    assert status == 1 and output.err and "Traceback" not in output.err, output


@pytest.mark.parametrize("case", [
    "installation-failure", "installation-failure-user-stage", "outside-write-set",
    "stage-receipt-failure", "stage-and-disposition-failure", "hook-expiry",
])
def test_worker_gate_commit_post_hook_stage_authority(enrolled, monkeypatch, capsys, tmp_path, case):
    helper, fixture, request, spec, _, task = enrolled
    changed, extra = "tracked.txt", "extra.txt"
    approved = case != "outside-write-set"
    spec["slice-a"]["write_set"].append(changed)
    if approved:
        spec["slice-a"]["write_set"].append(extra)
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    (task / changed).write_text("worker change validated for commit\n")
    path, record, gate = gate_commit_with_evidence(helper, task, changed, monkeypatch)
    head = helper.git(task, "rev-parse", "HEAD").stdout
    before_reflog = helper.git(task, "reflog", "show", "--format=%H", "HEAD").stdout
    index = helper.git_dir(task) / "index"
    hooks = tmp_path / "followup-hooks"
    hooks.mkdir()
    helper.git(task, "config", "--local", "core.hooksPath", str(hooks))
    post_commit = hooks / "post-commit"
    runs = hooks / "post-commit-runs"
    post_commit.write_text(
        "#!/bin/sh\nset -eu\n"
        "printf 'hook staged bytes\\n' > extra.txt\n"
        "git add -- extra.txt\n"
        "printf 'different working bytes\\n' > extra.txt\n"
        'printf "ran\\n" >> "$(dirname "$0")/post-commit-runs"\n'
    )
    post_commit.chmod(0o755)
    replace_file = helper.os.replace
    custody_type = type(runtime.custody)
    write = custody_type._write
    installation_failure = case in {"installation-failure", "installation-failure-user-stage"}
    both_writes_fail = case == "stage-and-disposition-failure"
    hook_installs, stage_write_heads, disposition_write_heads = [], [], []

    def observe_hook_install(source, destination, **kwargs):
        if Path(destination) == index and runs.exists():
            hook_installs.append(destination)
            if installation_failure and len(hook_installs) == 1:
                raise OSError("injected post-commit index installation failure")
        return replace_file(source, destination, **kwargs)

    def fail_first_stage_receipt(custody, destination, raw):
        if destination.parent.name == "worker-gates":
            if destination.suffix == ".stage" and not stage_write_heads:
                stage_write_heads.append(helper.git(task, "rev-parse", "HEAD").stdout)
                raise OSError("injected post-commit stage receipt write failure")
            if both_writes_fail and destination.suffix == ".disposition":
                disposition_write_heads.append(helper.git(task, "rev-parse", "HEAD").stdout)
                raise OSError("injected post-commit disposition write failure")
        return write(custody, destination, raw)

    capsys.readouterr()
    with monkeypatch.context() as patch:
        if installation_failure or both_writes_fail or case == "hook-expiry":
            patch.setattr(helper.os, "replace", observe_hook_install)
        if both_writes_fail or case == "stage-receipt-failure":
            patch.setattr(custody_type, "_write", fail_first_stage_receipt)
        if case == "hook-expiry":
            patch.setattr(helper, "now", lambda: EXPIRES if runs.exists() else NOW)
        status = helper.main()
    output = capsys.readouterr()
    assert runs.read_text() == "ran\n", output
    assert (task / extra).read_bytes() == b"different working bytes\n"
    stage = helper.git(task, "show", f":{extra}", check=False)
    if approved:
        commit = helper.git(task, "rev-parse", "HEAD").stdout
        reflog = helper.git(task, "reflog", "show", "--format=%H", "HEAD").stdout
        assert commit != head and reflog == commit + before_reflog, output
        assert helper.git(task, "rev-parse", "HEAD^").stdout == head
    if case == "hook-expiry":
        assert not hook_installs, (hook_installs, status, stage.stdout, output)
    assert status == 1 and stage.returncode != 0, (status, stage.stdout, output)
    assert output.err and "Traceback" not in output.err, output
    if not approved:
        assert helper.load(task)[1]["commits"] == record["commits"]
        return

    if installation_failure:
        assert hook_installs == [index], output
        assert "injected post-commit index installation failure" in output.err
    if both_writes_fail or case == "stage-receipt-failure":
        assert stage_write_heads == [commit], output
    if case == "hook-expiry":
        assert "inactive" in output.err or "expired" in output.err, output

    if both_writes_fail or case == "installation-failure-user-stage":
        _, receipt = helper.worker_gate_custody(task, record)
        proof = json.loads(receipt.read_bytes())
        retained = helper.worker_gate_artifact(receipt, proof, "index")
        evidence_paths = [receipt, retained]
        if both_writes_fail:
            assert disposition_write_heads == [commit], output
            assert "injected post-commit disposition write failure" in output.err
            assert not hook_installs, output
            assert not helper.worker_gate_artifact(receipt, proof, "stage").exists()
            assert not helper.worker_gate_artifact(receipt, proof, "disposition").exists()
            candidate = index.parent / proof["scratch"] / "index"
            assert candidate.read_bytes() == retained.read_bytes()
            evidence_paths.append(candidate)
            retry_diagnostic = "post-commit staging is unresolved"
        else:
            evidence_paths.append(helper.worker_gate_artifact(receipt, proof, "stage"))
            (task / extra).write_text("user staged bytes\n")
            helper.git(task, "add", "--", extra)
            retry_diagnostic = "worker gate index changed"
        evidence_before = {item: item.read_bytes() for item in evidence_paths}
        before_retry = gate_commit_state(helper, task, path, changed)
        assert helper.load(task)[1]["commits"] == record["commits"]

        with monkeypatch.context() as patch:
            patch.setattr(helper.os, "replace", observe_hook_install)
            retry_status = helper.main()
        retry_output = capsys.readouterr()
        assert retry_status == 1 and retry_diagnostic in retry_output.err, retry_output
        assert "Traceback" not in retry_output.err, retry_output
        assert hook_installs == ([] if both_writes_fail else [index]), retry_output
        assert gate_commit_state(helper, task, path, changed) == before_retry
        assert {item: item.read_bytes() for item in evidence_paths} == evidence_before
        assert helper.git(task, "reflog", "show", "--format=%H", "HEAD").stdout == reflog
        assert runs.read_text() == "ran\n"
        if not both_writes_fail:
            assert helper.git(task, "show", f":{extra}").stdout == "user staged bytes\n"
        return

    retry_status = helper.main()
    retry_output = capsys.readouterr()
    assert helper.git(task, "rev-parse", "HEAD").stdout == commit
    assert helper.git(task, "reflog", "show", "--format=%H", "HEAD").stdout == reflog
    assert runs.read_text() == "ran\n"
    assert retry_status == 0, retry_output
    stage = helper.git(task, "show", f":{extra}", check=False)
    assert stage.returncode == 0 and stage.stdout.encode() == b"hook staged bytes\n", stage
    assert (task / extra).read_bytes() == b"different working bytes\n"
    assert_worker_gate_commit(helper, task, changed, head, record, gate, staged=(extra,))


@pytest.mark.parametrize("late_change", ["expiry", "wrong_message"])
def test_registered_draft_gate_commit_rechecks_observed_release(enrolled, monkeypatch, capsys, late_change):
    helper, fixture, request, spec, _, task = enrolled
    spec["slice-a"]["write_set"].append("tracked.txt")
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    writer = release_draft_workers(helper, runtime, grant, spec, monkeypatch)["slice-a"]
    consumed = writer.release_receipt
    assert consumed is not None
    (task / "tracked.txt").write_text("draft worker change\n")
    path, _, _ = gate_commit_with_evidence(helper, task, "tracked.txt", monkeypatch)
    before = gate_commit_state(helper, task, path, "tracked.txt")
    reads = []

    def observe_release(activation):
        reads.append(activation)
        assert activation == writer.release_calls[0]
        if late_change == "expiry":
            monkeypatch.setattr(helper, "now", lambda: EXPIRES)
            return consumed
        return replace(consumed, message_id="other-message")

    monkeypatch.setattr(writer, "observe_release", observe_release)
    capsys.readouterr()
    status = helper.main()
    assert reads == writer.release_calls
    assert gate_commit_state(helper, task, path, "tracked.txt") == before
    assert status == 1, capsys.readouterr().err


def test_draft_gate_commit_refuses_changed_numeric_actor(wave_pair, draft_wave_cli, monkeypatch, capsys):
    helper, runtime, spec, connection, (task, _) = wave_pair
    digest = draft_wave_cli("preview")["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = draft_wave_cli("accept", "--approval-digest", digest)["grant_digest"]
    release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    changed = "tests/owned"
    (task / changed).parent.mkdir(exist_ok=True)
    (task / changed).write_text("draft worker change\n")
    path, _, _ = gate_commit_with_evidence(helper, task, changed, monkeypatch)
    before = gate_commit_state(helper, task, path, changed)

    proposal, _ = batch.authority.read_grant(runtime.custody, grant)
    assert proposal["operator_id"] == "github-actor-43"
    connection.actor = {"login": connection.actor["login"], "id": 44}
    fresh = helper.DraftWorkerRuntime(task)
    graph = batch.retained_graph(fresh, grant)
    binding = batch.binding(fresh, fresh.recipe(), graph)
    assert {key for key, value in binding.items() if value != proposal["binding"][key]} == {"qualification_digest"}

    capsys.readouterr()
    status = helper.main()
    output = capsys.readouterr()
    assert status == 1, output
    assert any(reason in output.err for reason in ("binding changed", "authority unavailable", "actor changed"))
    assert "Traceback" not in output.err
    assert gate_commit_state(helper, task, path, changed) == before


@pytest.mark.parametrize("delivery", ["auto", "draft"])
@pytest.mark.parametrize("expiry_at", ["verified-envelope", "verified-index"])
def test_worker_gate_commit_refuses_late_grant_expiry(enrolled, monkeypatch, capsys, delivery, expiry_at):
    helper, fixture, request, spec, _, task = enrolled
    changed = "tracked.txt"
    spec["slice-a"]["write_set"].append(changed)
    if delivery == "auto":
        managed_publication(helper, fixture, spec, task, monkeypatch)
    else:
        runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
        _, grant = accept(runtime, spec)
        release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    (task / changed).write_text("legitimate prestaged change\n")
    helper.git(task, "add", "--", changed)
    (task / changed).write_text("worker change validated for commit\n")
    path, record, gate = gate_commit_with_evidence(helper, task, changed, monkeypatch)
    before = gate_commit_state(helper, task, path, changed)
    expected_blobs = record["evidence"]["items"][record["gates"][gate]["evidence"]]["paths"]
    assert helper.git(task, "show", f":{changed}").stdout == "legitimate prestaged change\n"

    clock = NOW
    expired_at = []
    git_writes_after_expiry = []
    git = helper.git
    verify_envelope = helper.verify_envelope
    evidence_path_blobs = helper.evidence_path_blobs

    def expire_after(point):
        nonlocal clock
        if expiry_at == point and not expired_at:
            expired_at.append(point)
            clock = EXPIRES

    def verify_gate(*args, **kwargs):
        item = verify_envelope(*args, **kwargs)
        if item["gate"] == gate:
            expire_after("verified-envelope")
        return item

    def verify_blobs(root, paths, index=False, commit=None):
        blobs = evidence_path_blobs(root, paths, index=index, commit=commit)
        if index and blobs == expected_blobs:
            expire_after("verified-index")
        return blobs

    def observe_git(root, *args, **kwargs):
        command = args[1] if args[0] == "--literal-pathspecs" else args[0]
        if clock == EXPIRES and command in {"add", "commit"}:
            git_writes_after_expiry.append(command)
        return git(root, *args, **kwargs)

    monkeypatch.setattr(helper, "now", lambda: clock)
    monkeypatch.setattr(helper, "verify_envelope", verify_gate)
    monkeypatch.setattr(helper, "evidence_path_blobs", verify_blobs)
    monkeypatch.setattr(helper, "git", observe_git)
    capsys.readouterr()
    status = helper.main()
    output = capsys.readouterr()
    assert expired_at == [expiry_at]
    assert status == 1, (output, git_writes_after_expiry)
    assert "inactive" in output.err or "expired" in output.err
    assert "Traceback" not in output.err
    assert not git_writes_after_expiry
    assert gate_commit_state(helper, task, path, changed) == before


@pytest.mark.parametrize("case", ["valid", "revoked", "uncovered", "unconsumed", "wrong_message"])
def test_supervised_auto_worker_gate_commit_checks_release_and_write_set(enrolled, monkeypatch, capsys, case):
    helper, fixture, _, spec, _, task = enrolled
    spec["slice-a"]["write_set"].append("tracked.txt")
    runtime, grant, writer = managed_publication(helper, fixture, spec, task, monkeypatch)
    path = "outside.txt" if case == "uncovered" else "tracked.txt"
    (task / path).write_text("worker change\n")
    _, record, gate = gate_commit_with_evidence(helper, task, path, monkeypatch)
    if case == "revoked":
        batch.authority.revoke_grant(runtime.custody, grant, reason_digest="e" * 64, revoked_at=NOW)
    if case == "unconsumed":
        writer.release_receipt = replace(writer.release_receipt, delivered=False)
    if case == "wrong_message":
        writer.release_receipt = replace(writer.release_receipt, message_id="wrong")
    head = helper.git(task, "rev-parse", "HEAD").stdout
    index = (helper.git_dir(task) / "index").read_bytes()
    capsys.readouterr()
    status = helper.main()
    if case == "valid":
        assert status == 0, capsys.readouterr().err
        assert_worker_gate_commit(helper, task, path, head, record, gate)
    else:
        assert status == 1
        reason = {"revoked": "initiative_grant_revoked", "uncovered": "exceeds approved",
                  "unconsumed": "lacks observed release", "wrong_message": "lacks observed release"}
        assert reason[case] in capsys.readouterr().err
        assert (helper.git_dir(task) / "index").read_bytes() == index
        assert helper.git(task, "rev-parse", "HEAD").stdout == head


def test_supervised_auto_worker_refresh_reuses_reservation_lock(enrolled, monkeypatch, capsys):
    from integration_coordinator import relay_cli

    helper, fixture, _, spec, _, task = enrolled
    monkeypatch.setattr(helper, "activated_workflow_policy", lambda _: None)
    monkeypatch.setattr(relay_cli, "dispatch_allows", lambda: {"matched": [], "unrecognized": []})

    def after_confirm(grant, writer):
        helper.git(fixture.native_task, "commit", "--allow-empty", "-m", "unrelated base advance")
        helper.git(fixture.native_task, "push", "origin", "HEAD:refs/heads/main")
        expected = helper.git(fixture.native_task, "rev-parse", "HEAD").stdout
        moves = []
        git = helper.git

        def track_refresh(root, *args, **kwargs):
            if "merge" in args and "--ff-only" in args:
                assert writer.store.execution(grant, "slice-a") is None
                custody = helper.ManagedInitiativeRuntime(task).custody
                with pytest.raises(batch.core.Unavailable, match="effect_lock_busy"):
                    with batch.authority.initiative_effect_lock(custody, grant, timeout=0):
                        pytest.fail("serial refresh was outside the grant lock")
                moves.append(args[-1])
            return git(root, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(helper, "git", track_refresh)
            patch.setattr(helper.sys, "argv", ["dbsctrctl", "initiative-auto", "resume", grant])
            capsys.readouterr()
            assert helper.main() == 0
            report = json.loads(capsys.readouterr().out)
        assert report["state"] == "session_ready", report
        assert moves == [expected.strip()]
        assert git(task, "rev-parse", "HEAD").stdout == expected
        assert len(writer.store.active(grant)) == 1
        assert len(writer.created) == 1

    managed_publication(helper, fixture, spec, task, monkeypatch, after_confirm=after_confirm)


def published_facts(head, branch, base):
    repo = {"full_name": "example/test"}
    return {"user": {"id": 43, "login": "example"},
            "repos/example/test/pulls/17": {
                "number": 17, "state": "open", "html_url": "https://github.com/example/test/pull/17",
                "draft": False, "merged": False, "head": {"sha": head, "repo": repo, "ref": branch},
                "base": {"ref": "main", "repo": repo}},
            "repos/example/test/git/ref/heads/main": {"ref": "refs/heads/main",
                "object": {"type": "commit", "sha": base}}}


@pytest.mark.parametrize("push_result", ["success", "failure"])
def test_managed_verified_merge_submits_the_frozen_publication_once(enrolled, monkeypatch, tmp_path, push_result):
    """One managed merge from the frozen publication to its outcome, wired only through production code.

    The ledger is a real Git control branch behind a fake GitHub transport. Every
    ledger row, including the completion, is appended by the production coordinator.
    """
    from integration_coordinator import client as integration_client, operator, runtime as coordinator_runtime
    from integration_coordinator.gitproof import GitObjects, ProofPort
    from test_draft_merge_completion import verified_delivery
    from test_integration_initiative_github import GitLedger, ManagedLedgerTransport, managed_ledger_policy

    helper, fixture, _, spec, _, task = enrolled
    plan = fixture.repo / PLAN
    plan.write_text(json.dumps({**json.loads(plan.read_text()), "completion": helper.MERGE_COMPLETION}))
    helper.git(fixture.repo, "commit", "-m", "verify protected merge", "--", PLAN)
    spec["slice-a"]["write_set"] += ["tracked.txt", "docs/specs/test/CHANGELOG.md"]
    # The coordinator's control ledger is an orphan root in the task's own object store.
    repository, control, actor = "example/test", "control", 43
    ledger = GitLedger(task, tmp_path)
    empty = ledger.text("hash-object", "-w", "-t", "tree", "--stdin", data=b"")
    root = ledger.commit_tree(empty, (), "control ledger root")
    config, policy = managed_ledger_policy(repository, control, root, actor)
    assert config.enrollment is not None
    protected_tick = helper.ManagedInitiativeRuntime.protected_tick
    runtime, grant, writer = managed_publication(helper, fixture, spec, task, monkeypatch, root_oid=root)
    # The grant is confirmed: the production protected tick, not the pre-approval tripwire, drives what follows.
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "protected_tick", protected_tick)
    monkeypatch.chdir(task)
    ws = SimpleNamespace(core=helper, root=task)
    post.prepare(ws, deferred=())
    path, _ = helper.load(task)
    heads = {}
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env: heads.get(ref, []))

    def push(root, url, branch, env, head, before_issue):
        before_issue()
        ref = "refs/heads/" + branch
        heads[ref] = [head, ref]

    monkeypatch.setattr(helper, "push_github_branch", push)
    monkeypatch.setattr(helper, "deliver_draft_pr", lambda *_: {
        "number": 17, "url": "https://github.com/example/test/pull/17", "state": "OPEN",
        "draft": False, "verified_at": NOW})
    monkeypatch.setattr(helper, "link_improvement_pull_request", lambda *_: None)
    helper.command_final_push(helper.parser().parse_args(["final-push"]))
    frozen = path.read_bytes()
    publication = json.loads(frozen)
    assert publication["state"] == "awaiting_merge"
    facts = published_facts(ws.head, helper.branch(task), publication["delivery"]["base_head"])
    monkeypatch.setattr(helper, "github_json", lambda *args: facts[args[-1]])
    # Native merge facts are real Git objects: the tested merge and the merge commit itself.
    base, head = publication["delivery"]["base_head"], ws.head
    tree = ledger.text("rev-parse", head + "^{tree}")
    tested = ledger.commit_tree(tree, (base, head), "tested merge")
    merge = ledger.commit_tree(tree, (base, head), "actual merge")
    helper.git(task, "push", "origin", f"{head}:refs/pull/17/head")
    transport = ManagedLedgerTransport(
        ledger, coordinator_runtime.Target(repository, "main", root, config.enrollment.policy_digest),
        root=root, repository=repository, actor=actor, number=17, head_ref=helper.branch(task),
        base=base, head=head, tested=tested, merge=merge, control=control, policy=policy)
    table = {"schema_version": 1, "enabled": True, "protocol_version": 2, "strategy": "merge",
             "remote_repository": repository, "target_ref": "refs/heads/main",
             "control_ref": "refs/heads/" + control, "policy_path": ".github/integration.json",
             "policy_digest": config.enrollment.policy_digest}

    def native_client(root, selected, record, *, initiative_guard=None):
        # The production construction site: only the credential and mirror are the fixture's.
        local = integration_client.LocalClient(transport, table, ProofPort(lambda _ids: GitObjects(task)),
                                               initiative_guard=initiative_guard)
        return nullcontext(local)

    monkeypatch.setattr(helper, "integration_native_client", native_client)
    tickets = []
    real_tick = operator.initiative_tick

    def observing_tick(client, store, binding, ticket, obligation, ready):
        tickets.append((ticket, obligation))
        return real_tick(client, store, binding, ticket, obligation, ready)

    monkeypatch.setattr(operator, "initiative_tick", observing_tick)

    # The managed admission's ready transition is this publication's effect: its exact feature
    # ref is claimed through the enrolled publication port before the mutation and released after.
    port_events: list[tuple[object, ...]] = []
    effects: list[str] = []
    stopped: list[bool] = []

    class Port:
        def claim(self, *, owner, repository, refs):
            port_events.append(("claim", owner, repository, tuple(refs)))
            stopped.append(True)

        def release(self, *, owner, repository, refs):
            port_events.append(("release", owner, repository, tuple(refs)))

    facts["repos/example/test/pulls/17"].update(draft=True, node_id="PR_" + "a" * 20)
    facts_github_json = helper.github_json

    def flipping(*args):
        if "graphql" in args:
            effects.append("ready")
            facts["repos/example/test/pulls/17"]["draft"] = False
            return {"data": {}}
        return facts_github_json(*args)

    monkeypatch.setattr(helper, "integration_publication_port", lambda *args, **kwargs: Port())
    monkeypatch.setattr(helper, "github_json", flipping)
    other = "https://github.com/example/test/pull/18"
    facts["repos/example/test/pulls/18"] = dict(facts["repos/example/test/pulls/17"], number=18, html_url=other)
    changed = json.loads(frozen)
    changed["delivery"]["pull_request"].update(number=18, url=other)
    path.write_text(json.dumps(changed))
    with pytest.raises(batch.core.Unavailable, match="registration_unverified"):
        runtime._protected_tick(runtime.recipe(), writer.created[0])
    assert not tickets and runtime.custody.optional_link("outbox", "local-1") is None
    path.write_bytes(frozen)
    # The grant stops right after the publication's claim and before its effect. The ready
    # transition is then refused before it is issued, so the claim is released, not kept with no
    # step left to settle.
    from integration_coordinator import initiative_authority
    grant_stop = initiative_authority._grant_stop
    monkeypatch.setattr(initiative_authority, "_grant_stop",
                        lambda *_args: "stopped before the effect" if stopped else None)
    with pytest.raises(RuntimeError, match="^managed Initiative effect authority stopped$"):
        runtime._protected_tick(runtime.recipe(), writer.created[0])
    monkeypatch.setattr(initiative_authority, "_grant_stop", grant_stop)
    owner = helper.publication_subject(task, json.loads(frozen),
                                       helper.integration_publication_mode(task, json.loads(frozen)))
    feature = (f"refs/heads/{helper.branch(task)}",)
    assert port_events == [("claim", owner, repository, feature), ("release", owner, repository, feature)]
    assert effects == [] and transport.target().retained_count == 0
    stopped.clear()
    port_events.clear()
    with monkeypatch.context() as patch:
        def catalog(*_):
            models = [dict(ROUTE, variants=[{"id": "other"}]), dict(ROUTE, id="sibling")] if stopped else [ROUTE]
            return native.Response(200, {"data": models})

        patch.setattr(helper.ManagedInitiativeRuntime, "_transport",
                      lambda *args: SimpleNamespace(request=catalog))
        with pytest.raises(RuntimeError, match="worker route is unavailable"):
            runtime._protected_tick(runtime.recipe(), writer.created[0])
    assert port_events == [("claim", owner, repository, feature), ("release", owner, repository, feature)]
    assert effects == [] and transport.target().retained_count == 0
    port_events.clear()
    for _ in range(3):
        runtime._protected_tick(runtime.recipe(), writer.created[0])
    assert len(tickets) == 5 and all(ticket == tickets[0] for ticket in tickets)
    ticket, obligation = tickets[0]
    assert ticket.source.head == ws.head and ticket.source.pr_number == 17
    frozen_record = json.loads(frozen)
    assert port_events == [("claim", owner, repository, feature), ("release", owner, repository, feature)]
    assert effects == ["ready"]
    packet = runtime.custody.linked("outbox", "local-1")
    assert packet["record_digest"] == publication["publication"]["digest"]
    assert packet["ticket_handle"] == ticket.handle and path.read_bytes() == frozen
    stale = json.loads(json.dumps(packet))
    stale["request"]["ticket"]["source"]["pr_number"] = 18
    with pytest.raises(RuntimeError, match="publication"):
        helper.integration_outbox(task, "local-1", SimpleNamespace(linked=lambda *_: stale), publication, frozen)
    # Three ticks admitted, qualified and merged the exact publication exactly once. The main
    # push check is still running, so the delivery is recorded and its completion is not.
    delivered = transport.record("ticket", "integration/v2/tickets/" + ticket.handle + ".json")
    assert isinstance(delivered, coordinator_runtime.Ticket)
    assert delivered.state is coordinator_runtime.State.DELIVERED and transport.merges == 1
    assert transport.target().completions == ()

    # A different pull request can never complete this publication.
    verified = verified_delivery(task, ticket, obligation)
    wrong = verified_delivery(task, replace(ticket, source=replace(ticket.source, pr_number=18)), obligation)
    with pytest.raises(RuntimeError, match="publication"):
        helper.coordinated_merge_completion(task, path, wrong, "1" * 64, lock=True)
    assert path.read_bytes() == frozen
    manager, _ = helper.initiative_managed_service(task)
    for state in ("dispatched", "admitted", "admitted"):
        report = manager.resume(grant)
        assert writer.store.execution(grant, "slice-a").state == state, report
    assert path.read_bytes() == frozen and runtime.custody.optional_link("outcome", "local-1") is None
    # Completion is pending, not uncertain: the managed route keeps ticking its own delivery.
    waiting = manager.resume(grant)
    assert (waiting.state, waiting.reason) == ("admitted", "native_push_checks_pending")
    assert transport.target().completions == () and transport.merges == 1

    transport.push_status, transport.push_conclusion = "completed", push_result
    helper.git(task, "push", "origin", f"{merge}:refs/heads/main")
    manager.resume(grant)
    # Every row below was appended by the coordinator's own completion step during that resume.
    rows = transport.target().completions
    assert len(rows) == 1 and rows[0].ticket_handle == ticket.handle
    assert rows[0].delivery_digest == batch.core.identity(delivered.delivery)
    assert rows[0].push_checks_digest is not None
    assert transport.merges == 1

    # Even a stopped controller can finish the exact observed result. An unverified ledger
    # entry cannot close the Cycle Record or release a consumer.
    batch.authority.revoke_grant(runtime.custody, grant, reason_digest="e" * 64, revoked_at=NOW)
    final = manager.resume(grant)
    execution = writer.store.execution(grant, "slice-a")
    if push_result == "failure":
        assert rows[0].failure_digest == rows[0].push_checks_digest and rows[0].receipt_digest is None
        assert (final.state, final.reason) == ("blocked", "native_push_checks_failed")
        assert path.read_bytes() == frozen
        assert runtime.custody.optional_link("outcome", "local-1") is None
        assert execution.state == "admitted" and execution.delivery is None
        assert transport.record("ticket", "integration/v2/tickets/" + ticket.handle + ".json") is None
    else:
        assert rows[0].failure_digest is None and rows[0].receipt_digest is not None
        completed = path.read_bytes()
        assert json.loads(completed)["state"] == "completed"
        assert json.loads(completed)["merge_completion"]["publication_digest"] == packet["record_digest"]
        assert json.loads(completed)["merge_completion"]["observation_digest"] == rows[0].push_checks_digest
        assert final.state == "delivered"
        assert execution.state == "delivered" and execution.delivery.merge_oid == merge
        assert runtime.provider.observe_delivery(execution.activation, execution.admission) == execution.delivery
        assert path.read_bytes() == completed
        _, scope = batch.authority.read_grant(runtime.custody, grant)
        scope = scope["slices"]["slice-a"]
        approval = SimpleNamespace(target=execution.activation.target)
        observed = []

        def contradictory(activation, admission):
            observed.append((activation, admission))
            return replace(execution.delivery, merge_oid=tested)

        monkeypatch.setattr(runtime.provider, "observe_delivery", contradictory)
        assert not runtime.prior_delivery(runtime.recipe(), approval, "slice-a", scope | {"cycle_id": "other"})
        assert not observed
        with pytest.raises(batch.core.Conflict, match="worker_result_conflict"):
            runtime.prior_delivery(runtime.recipe(), approval, "slice-a", scope)
        assert not runtime.prior_delivery(runtime.recipe(), approval, "slice-a", scope)
        assert observed == [(execution.activation, execution.admission)]
    assert transport.merges == 1


@pytest.mark.parametrize("ordinary", [False, True])
@pytest.mark.parametrize("expire_during,with_proof", [
    (None, False), ("claim", False), ("url", False), ("last_catalog_variant", False),
    (None, True), ("claim", True)])
def test_real_publication_recovers_both_lost_responses(
        enrolled, monkeypatch, tmp_path, ordinary, expire_during, with_proof):
    helper, fixture, request, spec, service, task = enrolled
    if with_proof:
        enroll_proof(helper, fixture, tmp_path, monkeypatch)
    spec["slice-a"]["write_set"] += ["tracked.txt", "docs/specs/test/CHANGELOG.md"]
    if ordinary:
        runtime, grant, writer = managed_publication(helper, fixture, spec, task, monkeypatch)
    else:
        runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
        _, grant = accept(runtime, spec)
        writer = HeldWriter(batch.journal(runtime.custody, grant, "slice-a"))
        writer.release_locked = True
        monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer", lambda self, item: writer)
        batch.build(runtime, grant, lambda: NOW)
        assert writer.release_receipt is not None
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
        batch.build(runtime, grant, lambda: NOW)
    monkeypatch.chdir(task)
    ws = SimpleNamespace(core=helper, root=task)
    post.prepare(ws, deferred=())
    if with_proof:
        from test_draft_merge_completion import produce

        ws.result, ws.executions = tmp_path / "result", 0
        produce(ws, repository="example/test")
        helper.command_record_tree_proof(helper.parser().parse_args(["record-tree-proof", "--json"]))
    path, record = helper.load(task)
    assert helper.integration_publication_mode(task, record) == ("ordinary" if ordinary else "draft_pr")
    effects = []
    visible = set()
    branch = record["delivery"]["branch"]
    pull = {"number": 17, "url": "https://github.com/example/test/pull/17", "isDraft": not ordinary,
            "state": "OPEN", "baseRefName": "main", "headRefName": branch, "headRefOid": ws.head,
            "headRepositoryOwner": {"login": "example"}, "headRepository": {"name": "test"}}
    original = helper.subprocess.run
    drifted = []

    if expire_during == "last_catalog_variant":
        def catalog():
            return native.Response(200, {"data": [
                dict(ROUTE, variants=[{"id": "other"}]), dict(ROUTE, id="sibling")] if drifted else [ROUTE]})

        monkeypatch.setattr(native.LoopbackTransport, "request", lambda *args: catalog())
        if ordinary:
            monkeypatch.setattr(helper.ManagedInitiativeRuntime, "_transport",
                                lambda *args: SimpleNamespace(request=lambda *_: catalog()))

    def gh(args, *a, **kwargs):
        if args[:3] == ["git", "ls-remote", "--get-url"] and expire_during in {"url", "last_catalog_variant"}:
            result = original(args, *a, **kwargs)
            if expire_during == "url":
                monkeypatch.setattr(helper, "now", lambda: EXPIRES)
            else:
                drifted.append(True)
            return result
        if args[:2] == ["git", "push"]:
            assert args[-1] == f"{ws.head}:refs/heads/{branch}"
            effects.append("push")
            raise TimeoutError("push reply lost")
        if args[:3] == ["gh", "pr", "create"]:
            assert ("--draft" in args) is not ordinary
            effects.append("create")
            raise TimeoutError("create reply lost")
        return original(args, *a, **kwargs)

    def read(root, env, *args):
        if args[:2] == ("pr", "list"):
            return [pull] if "create" in visible else []
        assert "user" in args
        return {"login": "example"}

    monkeypatch.setattr(helper, "github_json", read)
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env:
                        [record["delivery"]["base_head"], ref] if ref == "refs/heads/main" else
                        [ws.head, ref] if "push" in visible else [])
    monkeypatch.setattr(helper.subprocess, "run", gh)
    monkeypatch.setattr(helper, "link_improvement_pull_request", lambda *args: None)
    command = helper.parser().parse_args(["final-push"])
    if expire_during:
        record_step = helper.FeaturePublication.record_step

        def expire(self, operation):
            record_step(self, operation)
            if operation == "push" and expire_during == "claim":
                monkeypatch.setattr(helper, "now", lambda: EXPIRES)

        monkeypatch.setattr(helper.FeaturePublication, "record_step", expire)
        error = "worker route is unavailable" if expire_during == "last_catalog_variant" else "authority stopped"
        with pytest.raises(RuntimeError, match=error):
            helper.command_final_push(command)
        assert not effects and helper.load(task)[1]["state"] == "finalizing"
        return

    for effect in ("push", "create"):
        barrier = Barrier(2, timeout=10)

        def wake(_):
            current_path, current = helper.load(task)
            barrier.wait()
            try:
                helper.final_push_locked(task, current_path, current)
            except (TimeoutError, RuntimeError) as error:
                return str(error)
            pytest.fail("lost publication acknowledgement produced completion")

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(wake, range(2)))
        assert outcomes.count(effect + " reply lost") == 1
        assert any("locked" in result or "subject changed" in result or "unresolved" in result for result in outcomes)
        with pytest.raises(RuntimeError, match="unresolved"):
            helper.command_final_push(command)
        assert effects.count(effect) == 1
        visible.add(effect)
    assert helper.load(task)[1]["state"] == "finalizing"
    batch.authority.revoke_grant(runtime.custody, grant, reason_digest="e" * 64, revoked_at=NOW)
    service.models = []
    # Another checkout has already fetched a newer default. The original
    # publication remains observable; this cannot authorize a refresh.
    base = record["delivery"]["base_head"]
    tree = helper.git(task, "rev-parse", base + "^{tree}").stdout.strip()
    newer = helper.git(task, "commit-tree", tree, "-p", base, "-m", "sibling").stdout.strip()
    helper.git(task, "update-ref", "refs/remotes/origin/main", newer, base)
    pull["headRefOid"] = "f" * 40
    with pytest.raises(RuntimeError):
        helper.command_final_push(command)
    assert helper.load(task)[1]["state"] == "finalizing"
    pull["headRefOid"] = ws.head
    if ordinary:
        for _ in range(2):
            manager, _ = helper.initiative_managed_service(task)
            assert manager.resume(grant).reason == "initiative_grant_revoked"
        assert runtime.custody.optional_link("outbox", "local-1") is None
    else:
        resumed = helper.DraftWorkerRuntime(fixture.native_task)
        assert batch.build(resumed, grant, lambda: NOW)["slice-a"]["state"] == "dispatched"
        assert batch.build(resumed, grant, lambda: NOW)["slice-a"]["state"] == "dispatched"
        assert runtime.custody.optional_link("birth", "local-1") is None
    assert effects == ["push", "create"]
    proof = helper.read_cycle_record(task, path, historical=True)
    if with_proof:
        assert ws.executions == 1 and proof["tree_proof"]["frozen"]["tree_sha"] == ws.tree
    assert proof["state"] == "completed" and proof["delivery"]["pull_request"]["number"] == 17
    assert proof["delivery"]["pull_request"]["draft"] is not ordinary
    assert helper.git(task, "rev-parse", "origin/main").stdout.strip() == newer
    assert len(writer.created) == len(writer.prompted) == len(writer.release_calls) == 1
    if not ordinary:
        worker = batch.retained_graph(resumed, grant)["workers"]["slice-a"]
        native_facts = published_facts(ws.head, branch, newer)
        native_pr = native_facts["repos/example/test/pulls/17"]
        monkeypatch.setattr(helper, "external_github", lambda root, env, endpoint: native_facts[endpoint])
        assert resumed.terminal_delivery(writer.created[0], worker)
        assert writer.store.result(writer.created[0]) is None
        native_pr.update(state="closed")
        with pytest.raises(RuntimeError):
            resumed.terminal_delivery(writer.created[0], worker)
        native_pr.update(state="closed", merged=True, merged_at=NOW, merge_commit_sha=newer)
        assert resumed.terminal_delivery(writer.created[0], worker)
        with pytest.raises(RuntimeError):
            helper.observe_follow_up(task, {}, "example", "example/test", 17, branch, "main", ws.head)
        # Only common custody and the historical PR survive normal task retirement.
        monkeypatch.chdir(fixture.repo)
        helper.git(fixture.repo, "worktree", "remove", str(task))
        assert not task.exists()
        # A later Auto reservation consults the same draft inventory before preflight.
        recipe = batch.retained_graph(resumed, grant)["recipe"]
        recipe["slices"]["other"] = dict(recipe["slices"].pop("slice-a"), cycle_id="local-2",
                                         branch="dbsctr/test/local-2")
        runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", batch.l.canonical(recipe))
        manager, _ = helper.initiative_managed_service(fixture.repo)
        publication = helper.FeaturePublication(fixture.repo, proof, "draft_pr")
        saved = publication.directory.rename(publication.directory.with_suffix(".saved"))
        try:
            with pytest.raises(batch.core.Unavailable, match="initiative_draft_claim_unverified"):
                with manager._reserve_guard("a" * 64, "other"):
                    pytest.fail("native PR without a publication claim released the retired worker")
            assert not publication.directory.exists()
        finally:
            saved.rename(publication.directory)
        with manager._reserve_guard("a" * 64, "other"):
            assert not task.exists()
        wrong = {**worker, "plan": {**worker["plan"], "checkout": {
            **worker["plan"]["checkout"], "identity_digest": "e" * 64}}}
        assert not resumed.terminal_delivery(writer.created[0], wrong)
        # Same head and branch on a different PR cannot release the retained claim.
        other = "https://github.com/example/test/pull/18"
        native_facts["repos/example/test/pulls/18"] = dict(native_pr, number=18, html_url=other)
        original_record = path.read_bytes()
        changed = json.loads(original_record)
        changed["delivery"]["pull_request"].update(number=18, url=other)
        path.write_text(json.dumps(changed))
        with pytest.raises(batch.core.Unavailable, match="initiative_draft_claim_unverified"):
            with manager._reserve_guard("a" * 64, "other"):
                pytest.fail("a different PR released the retired worker claim")
        path.write_bytes(original_record)
        native_pr["head"]["sha"] = newer
        with pytest.raises(RuntimeError, match="head changed"):
            resumed.terminal_delivery(writer.created[0], worker)


def complete_draft_for_readback(helper, task, actor, monkeypatch):
    monkeypatch.chdir(task)
    ws = SimpleNamespace(core=helper, root=task)
    post.prepare(ws, deferred=())
    path, record = helper.load(task)
    base, branch = record["delivery"]["base_head"], record["delivery"]["branch"]
    url = "https://github.com/example/test/pull/17"
    pull = {"number": 17, "url": url, "isDraft": True, "state": "OPEN", "baseRefName": "main",
            "headRefName": branch, "headRefOid": ws.head, "headRepositoryOwner": {"login": "example"},
            "headRepository": {"name": "test"}}
    effects = []
    original = helper.subprocess.run

    def native_command(args, *positional, **kwargs):
        if args[:2] == ["git", "push"]:
            assert args[-1] == f"{ws.head}:refs/heads/{branch}"
            effects.append("push")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if args[:3] == ["gh", "pr", "create"]:
            assert "--draft" in args
            effects.append("create")
            return SimpleNamespace(returncode=0, stdout=url + "\n", stderr="")
        return original(args, *positional, **kwargs)

    def github_read(root, env, *args):
        if args[:2] == ("pr", "list"):
            return []
        if args[:2] == ("pr", "view"):
            assert args[2] == url
            return pull
        assert "user" in args
        return actor

    monkeypatch.setattr(helper.subprocess, "run", native_command)
    monkeypatch.setattr(helper, "github_json", github_read)
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env:
                        [base, ref] if ref == "refs/heads/main" else
                        [ws.head, ref] if ref == f"refs/heads/{branch}" and "push" in effects else [])
    monkeypatch.setattr(helper, "link_improvement_pull_request", lambda *args: None)
    helper.command_final_push(helper.parser().parse_args(["final-push"]))
    completed = helper.read_cycle_record(task, path, historical=True)
    assert completed["state"] == "completed"
    native_facts = published_facts(ws.head, branch, base)
    native_facts["repos/example/test/pulls/17"]["draft"] = True
    assert effects == ["push", "create"]
    return path, completed, native_facts, effects


@pytest.mark.parametrize("controller_digest,allows_absence", [
    pytest.param("0905921be6def43a9304c38cab5097c548af6b165793e7fb73878d9b9191af8b", True, id="pre-claim"),
    pytest.param("449fb2e753dbda7a60f13478ea4b75a722a37dd12bd188d71af7fc7769c00645", False, id="first-with-claim"),
    pytest.param("f" * 64, False, id="unknown"),
])
def test_retired_sequential_draft_capacity_requires_authenticated_preclaim_controller(
        enrolled, monkeypatch, controller_digest, allows_absence):
    helper, fixture, request, spec, _, task = enrolled
    spec["slice-a"]["write_set"] += ["tracked.txt", "docs/specs/test/CHANGELOG.md"]
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    current_controller, writer_digest = runtime.running_identities()
    with monkeypatch.context() as issued:
        # Only the installed identity at issuance is simulated. The grant,
        # registration, journal and completed Cycle Record are retained normally.
        issued.setattr(helper.DraftWorkerRuntime, "running_identities",
                       lambda self: (controller_digest, writer_digest))
        _, grant = accept(runtime, spec)
        writer = release_draft_workers(helper, runtime, grant, spec, issued)["slice-a"]
        assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "dispatched"
        path, completed, native_facts, _ = complete_draft_for_readback(helper, task, {"login": "example"}, issued)

    proposal, snapshot = batch.authority.read_grant(runtime.custody, grant)
    assert proposal["binding"]["controller_digest"] == controller_digest
    assert "wave" not in proposal and runtime.running_identities()[0] == current_controller
    batch.authority.revoke_grant(runtime.custody, grant, reason_digest="e" * 64, revoked_at=NOW)
    graph = batch.retained_graph(runtime, grant)
    recipe = graph["recipe"]
    recipe["slices"]["other"] = dict(recipe["slices"].pop("slice-a"), cycle_id="local-2",
                                     branch="dbsctr/test/local-2")
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", batch.l.canonical(recipe))
    monkeypatch.chdir(fixture.repo)
    helper.git(fixture.repo, "worktree", "remove", str(task))
    assert not task.exists()

    manager, _ = helper.initiative_managed_service(fixture.repo)
    monkeypatch.setattr(helper, "external_github", lambda root, env, endpoint: native_facts[endpoint])
    retired_runtime = helper.DraftWorkerRuntime(fixture.repo)
    activation, worker = writer.created[0], graph["workers"]["slice-a"]
    publication = helper.FeaturePublication(fixture.repo, completed, "draft_pr")
    frozen_record = path.read_bytes()
    saved = publication.directory.rename(publication.directory.with_suffix(".saved"))

    def require_capacity():
        with manager._reserve_guard("a" * 64, "other"):
            pass

    with pytest.raises(FileNotFoundError):
        retired_runtime.terminal_evidence(activation, worker)
    if allows_absence:
        require_capacity()
        assert not publication.directory.exists()
        approval = batch.authority.CustodyAuthority._review(grant, proposal, snapshot, None)
        other_launch = replace(activation.launch,
                               launch_digest=batch.l.digest(["other launch", activation.launch.launch_digest]))
        other_activation = batch.controller.Activation.from_launch(
            approval, activation.slice_id, other_launch, managed=activation.managed)
        with pytest.raises(RuntimeError, match="registration identity changed"):
            retired_runtime.terminal_delivery(other_activation, worker)
        native_pr = native_facts["repos/example/test/pulls/17"]
        exact_head = native_pr["head"]["sha"]
        native_pr["head"]["sha"] = "f" * 40
        with pytest.raises(batch.core.Unavailable, match="initiative_draft_claim_unverified"):
            require_capacity()
        native_pr["head"]["sha"] = exact_head

        publication.directory.mkdir(mode=0o700)
        with pytest.raises(batch.core.Unavailable, match="initiative_draft_claim_unverified"):
            require_capacity()
        wrong_url = "https://github.com/example/test/pull/18"
        publication.bind_pull(wrong_url)
        with pytest.raises(batch.core.Unavailable, match="initiative_draft_claim_unverified"):
            require_capacity()
        assert (publication.directory / "pull").read_bytes() == publication._pull_claim(wrong_url)
        publication.directory.rename(publication.directory.with_suffix(".mismatched"))
    else:
        with pytest.raises(batch.core.Unavailable, match="initiative_draft_claim_unverified"):
            require_capacity()
        assert not publication.directory.exists()
    saved.rename(publication.directory)
    require_capacity()
    assert writer.store.result(activation) is None
    assert path.read_bytes() == frozen_record


def test_draft_wave_requires_exact_pull_claim_on_first_observation_and_recheck(wave_pair, monkeypatch):
    helper, runtime, spec, connection, (task, _) = wave_pair
    spec["slice-a"]["write_set"] += ["tracked.txt", "docs/specs/test/CHANGELOG.md"]
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES, wave_limit=2)
    digest = review["approval_digest"]
    monkeypatch.setattr(helper.sys, "stdin", Operator("ACCEPT " + digest + "\n"))
    grant = batch.accept(runtime, spec, APPROVED_AT, EXPIRES, digest, lambda: NOW, wave_limit=2)
    writers = release_draft_workers(helper, runtime, grant, spec, monkeypatch)
    rows = batch.build(runtime, grant, lambda: NOW)
    assert {key: row["state"] for key, row in rows.items()} == dict.fromkeys(spec, "dispatched")

    _, completed, native_facts, effects = complete_draft_for_readback(helper, task, connection.actor, monkeypatch)
    monkeypatch.setattr(helper, "external_github", lambda root, env, endpoint: native_facts[endpoint])
    publication = helper.FeaturePublication(task, completed, "draft_pr")
    claim = publication.directory / "pull"
    exact = claim.read_bytes()
    batch.authority.revoke_grant(runtime.custody, grant, reason_digest="e" * 64, revoked_at=NOW)
    activation = writers["slice-a"].created[0]
    store = writers["slice-a"].store

    def observe():
        return batch.build(runtime, grant, lambda: NOW, observe_only=True)["slice-a"]

    hold = {"state": "blocked", "reason": "draft_worker_unverified"}
    assert store.result(activation) is None
    saved = publication.directory.rename(publication.directory.with_suffix(".saved"))
    try:
        assert observe() == hold
        # Even membership in the pre-claim set cannot permit a wave readback.
        proposal, _ = batch.authority.read_grant(runtime.custody, grant)
        worker = batch.retained_graph(runtime, grant)["workers"]["slice-a"]
        with monkeypatch.context() as historical:
            historical.setattr(helper, "_PRE_PULL_CLAIM_DRAFT_CONTROLLERS",
                               helper._PRE_PULL_CLAIM_DRAFT_CONTROLLERS | {proposal["binding"]["controller_digest"]})
            with pytest.raises(FileNotFoundError):
                runtime.terminal_delivery(activation, worker)
            with pytest.raises(FileNotFoundError):
                runtime.terminal_evidence(activation, worker, capacity_readback=True)
        assert store.result(activation) is None
        assert not publication.directory.exists()
    finally:
        saved.rename(publication.directory)
    assert observe()["state"] == "published"
    retained = store.result(activation)
    assert retained is not None and retained[0] == "published"

    saved = claim.rename(claim.with_suffix(".saved"))
    try:
        assert observe() == hold
        assert not claim.exists()
        different_pull = publication._pull_claim("https://github.com/example/test/pull/18")
        publication.custody._write(claim, different_pull)
        assert observe() == hold
        assert store.result(activation) == retained
        assert claim.read_bytes() == different_pull
    finally:
        if claim.exists():
            claim.rename(claim.with_suffix(".mismatched"))
        saved.rename(claim)
    assert observe()["state"] == "published"
    assert store.result(activation) == retained
    assert claim.read_bytes() == exact
    assert effects == ["push", "create"]


def test_historical_draft_without_claim_directory_is_still_readable(enrolled):
    helper, _, _, _, _, task = enrolled
    head = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    record = {"cycle_id": "legacy", "state": "completed", "commits": [{"id": head}],
              "delivery": {"github": {"repository": "example/test"}, "branch": helper.branch(task),
                           "base_branch": "main"}}
    publication = helper.FeaturePublication(task, record, "draft_pr")
    url = "https://github.com/example/test/pull/17"
    publication.verify_pull(url)
    assert not publication.directory.exists()


def test_legacy_finalizing_only_observes_and_pins_the_existing_pull(enrolled, monkeypatch):
    helper, _, _, _, _, task = enrolled
    head = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    delivery = {"github": {"repository": "example/test"}, "branch": helper.branch(task), "base_branch": "main"}
    record = {"cycle_id": "legacy", "context": "test", "state": "finalizing",
              "commits": [{"id": head}], "delivery": delivery}
    listing = []
    monkeypatch.setattr(helper, "github_json", lambda *_: listing)

    def recover():
        publication = helper.FeaturePublication(task, record, None)
        return helper.deliver_draft_pr(task, record, {"offline": "fixture"}, publication)

    with pytest.raises(RuntimeError, match="create unresolved"):
        recover()
    listing.append({"number": 17, "url": "https://github.com/example/test/pull/17", "state": "OPEN",
                    "isDraft": True, "baseRefName": "main", "headRefName": delivery["branch"],
                    "headRefOid": head, "headRepositoryOwner": {"login": "example"}, "headRepository": {"name": "test"}})
    assert recover()["number"] == 17
    listing[0].update(number=18, url="https://github.com/example/test/pull/18")
    with pytest.raises(ValueError, match="immutable_conflict"):
        recover()


def test_retained_push_cannot_be_reissued_or_rebound(enrolled):
    helper, _, _, _, _, task = enrolled
    head = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    record = {"cycle_id": "interrupted", "state": "active", "commits": [{"id": head}],
              "delivery": {"branch": helper.branch(task), "base_branch": "main"}}
    publication = helper.FeaturePublication(task, record, None)
    publication.record_step("prepared")
    record["state"] = "finalizing"
    with pytest.raises(TimeoutError), publication.claim("push"):
        raise TimeoutError
    with pytest.raises(RuntimeError, match="push unresolved"), helper.FeaturePublication(task, record, None).claim("push"):
        pytest.fail("issued a duplicate push")
    for changed in ({"commits": [{"id": "a" * 40}]}, {"delivery": {**record["delivery"], "base_branch": "other"}}):
        with pytest.raises(RuntimeError, match="claim does not match"):
            helper.FeaturePublication(task, {**record, **changed}, None)


def test_changed_installed_writer_cannot_resume(enrolled, monkeypatch):
    helper, fixture, request, spec, _service, _task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    monkeypatch.setattr(runtime, "running_identities", lambda: ("f" * 64, "0" * 64))
    with pytest.raises(ValueError, match="binding changed"):
        batch.build(runtime, grant, lambda: NOW)


def test_changed_installed_discovery_reader_invalidates_wave_qualification(wave_pair, monkeypatch):
    _, runtime, _, connection, _ = wave_pair
    controller, writer = runtime.running_identities()
    assert runtime.wave_local_qualification()["project"] == connection.project
    reader = Path(runtime.owner.__file__).resolve().with_name("discovery_approval.py")
    read_bytes = Path.read_bytes

    def changed_reader(path):
        data = read_bytes(path)
        return data + b"\n# Changed Discovery reader\n" if path == reader else data

    monkeypatch.setattr(Path, "read_bytes", changed_reader)
    changed_controller, unchanged_writer = runtime.running_identities()
    assert changed_controller != controller
    assert unchanged_writer == writer
    with pytest.raises(batch.core.Unavailable, match="initiative_wave_qualification_changed"):
        runtime.wave_local_qualification()


def test_material_route_change_cannot_reinterpret_a_retained_managed_session(enrolled, monkeypatch):
    helper, _, _, spec, _, task = enrolled
    from integration_coordinator import core, initiative_controller as controller

    runtime = helper.ManagedInitiativeRuntime(task)
    selected = {"delivery": {"role": "operator", "mode": "ordinary"}, "policy_digest": "1" * 64,
                "enrollment_digest": "2" * 64, "coordinator": {"target_ref": "refs/heads/main"}}
    repository = {"provider": "github", "origin": "https://github.com", "repository": "example/test"}
    recipe = SimpleNamespace(forgejo=None, workers=spec, digest=batch.l.digest(spec))
    qualified = native.Qualification("http://127.0.0.1:8400", 4321, "2.5.1", "d" * 64)
    witness = {"writer_digest": qualified.writer_digest, "controller_digest": "c" * 64}
    monkeypatch.setattr(runtime, "_selected", lambda: selected)
    monkeypatch.setattr(runtime, "_native_enrollment", lambda *_: (repository, "f" * 40, 1, "e" * 64))
    monkeypatch.setattr(runtime, "_task", lambda *_: (None, task))
    monkeypatch.setattr(runtime, "_witness", lambda: (witness, qualified))
    monkeypatch.setattr(runtime, "recipe", lambda: recipe)
    monkeypatch.setattr(runtime, "_transport", lambda proof: SimpleNamespace(qualification=lambda: proof))
    approved = runtime.live_binding(recipe)
    target = controller.Target(repository["origin"], repository["repository"], "refs/heads/main")
    approval = controller.Approval("b" * 64, target, witness["controller_digest"], approved["writer_digest"],
                                   (controller.Slice("slice-a"),))
    launch = controller.Launch("f" * 64, "e" * 40, str(task), "local-1", "build")
    activation = controller.Activation.from_launch(approval, "slice-a", launch, managed=True)
    writer = runtime.writer(None)
    writer.native(activation)._check(activation)
    spec["slice-a"]["model"] = "another/model"
    recipe.digest = batch.l.digest(spec)
    with pytest.raises(core.Conflict):
        writer.native(activation)._check(activation)
    recipe.workers = None
    with pytest.raises(core.Conflict):
        writer.native(activation)._check(activation)


def test_unsupported_service_protocol_cannot_start_a_retained_worker(enrolled):
    helper, fixture, request, spec, service, _ = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    service.version = "3.0.0"
    resumed = helper.DraftWorkerRuntime(fixture.native_task)
    with pytest.raises(ValueError, match="opencode_writer_version"):
        batch.build(resumed, grant, lambda: NOW)
    assert not batch.journal(runtime.custody, grant, "slice-a").active(grant)


def test_refusing_parallel_draft_does_not_reserve_the_sequential_fallback(enrolled, monkeypatch):
    helper, fixture, _, _, _, task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task)
    # A fully reviewed offline graph, with the production permission boundary.
    offline = Fixture(helper.common_git_dir(task).resolve())
    for method in ("recipe", "preview_slice", "committed_scope", "binding", "operator_identity", "require_routes"):
        monkeypatch.setattr(runtime, method, getattr(offline, method))
    claims = selection()
    with pytest.raises(RuntimeError, match="native multi-session permission unavailable"):
        accept(runtime, claims)
    assert not list(runtime.custody.directory.glob("draft-batch-*"))
    assert accept(runtime, {"first": claims["first"]})[1]


def test_unqualified_multi_session_admission_is_held_without_blocking_private_readback(enrolled):
    helper, fixture, _, _, _, task = enrolled
    runtime = Fixture(helper.common_git_dir(task).resolve())
    claims = selection()
    review = batch.prepare(runtime, claims, APPROVED_AT, EXPIRES)
    grant = batch.accept(runtime, claims, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    for cls in (helper.ManagedInitiativeRuntime, helper.DraftWorkerRuntime):
        with pytest.raises(RuntimeError, match="native multi-session permission unavailable"):
            cls(fixture.native_task).require_worker_admission(grant)
    assert batch.retained_graph(runtime, grant) == review["graph"]
    assert all(not batch.journal(runtime.custody, grant, key).active(grant) for key in claims)


@pytest.mark.parametrize("change", ["lineage", "unowned", "reverted"])
def test_owned_publication_checks_each_commit_from_the_reviewed_base(enrolled, change):
    helper, _, _, _, _, task = enrolled
    base = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    record = {"delivery": {"branch": helper.branch(task)}}
    worker = {"write_set": ["tracked.txt"]}
    (task / "tracked.txt").write_text("reviewed change\n")
    helper.git(task, "commit", "-am", "owned")
    launch = SimpleNamespace(base_head=base)
    activation = SimpleNamespace(launch=launch)
    helper.require_worker_lineage(task, record, activation, worker)
    if change == "lineage":
        tree = helper.git(task, "rev-parse", "HEAD^{tree}").stdout.strip()
        launch.base_head = helper.git(task, "commit-tree", tree, "-m", "other root").stdout.strip()
    else:
        (task / "unowned.txt").write_text("unapproved change\n")
        helper.git(task, "add", "unowned.txt")
        helper.git(task, "commit", "-m", "out of scope")
        if change == "reverted":
            helper.git(task, "revert", "--no-edit", "HEAD")
    with pytest.raises(RuntimeError, match="lineage changed|write set"):
        helper.require_worker_lineage(task, record, activation, worker)


def test_claims_directory_and_file_share_approval_and_refuse_drift(enrolled, capsys, monkeypatch):
    helper, fixture, request, spec, _, _ = enrolled
    directory = "docs/initiatives/test/claims"
    source = fixture.repo
    (source / directory).mkdir()
    entry = source / directory / "slice-a.json"
    entry.write_text(json.dumps(spec["slice-a"], sort_keys=True))
    (source / "CLAIMS.json").write_text(json.dumps(spec))
    helper.git(source, "add", directory, "CLAIMS.json")
    helper.git(source, "commit", "-m", "Equivalent claim representations")

    def command(action, claims, *extra):
        args = helper.parser().parse_args(["draft-worker-batch", action, "--claims", claims,
            "--source", request["source"], "--manifest", MANIFEST, "--base-branch", "main",
            "--github-account", "example", "--writer-agent", "build",
            "--approved-at", APPROVED_AT, "--expires-at", EXPIRES, *extra])
        helper.command_draft_worker_batch(args)
        return json.loads(capsys.readouterr().out)

    legacy = command("preview", "CLAIMS.json")
    assert command("preview", directory) == legacy
    assert all(not item["path"].startswith(directory) for item in
               legacy["graph"]["workers"]["slice-a"]["plan"]["artifacts"])
    approval = ["--approval", "agent-confirmed", "--approval-digest", legacy["approval_digest"]]
    prepare = batch.prepare

    def change_during_accept(*args, **kwargs):
        preview = prepare(*args, **kwargs)
        entry.write_text("{}")
        return preview

    with monkeypatch.context() as patch:
        patch.setattr(batch, "prepare", change_during_accept)
        with pytest.raises(RuntimeError, match="claim"):
            command("accept", directory, *approval)
    entry.write_text(json.dumps({**spec["slice-a"], "write_set": ["other"]}))
    with pytest.raises(RuntimeError, match="claim"):
        command("accept", directory, *approval)
    helper.git(source, "commit", "-am", "Changed selection")
    with pytest.raises(RuntimeError, match="approval changed"):
        command("accept", directory, *approval)
    custody = helper.DraftWorkerRuntime(fixture.native_task).custody
    assert not list(custody.directory.glob("draft-batch-*"))
    updated = command("preview", directory)
    accepted = command("accept", directory, "--approval", "agent-confirmed",
                       "--approval-digest", updated["approval_digest"])
    grant = accepted["grant_digest"]
    writer = HeldWriter(batch.journal(custody, grant, "slice-a"))
    writer.release_locked = True
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer", lambda self, item: writer)
    for _ in range(2):
        resumed = helper.DraftWorkerRuntime(fixture.native_task)
        assert batch.build(resumed, grant, lambda: NOW)["slice-a"]["state"] == "release_accepted"
    assert len(writer.created) == len(writer.release_calls) == 1


def test_claims_directory_cannot_fall_back_to_a_replacement_file(enrolled):
    helper, fixture, _, spec, _, _ = enrolled
    directory = "docs/initiatives/test/claims"
    (fixture.repo / directory).write_text(json.dumps(spec))
    helper.git(fixture.repo, "add", directory)
    helper.git(fixture.repo, "commit", "-m", "Replaced directory")
    args = helper.parser().parse_args(["draft-worker-batch", "preview", "--claims", directory,
        "--source", str(fixture.repo), "--manifest", MANIFEST, "--base-branch", "main",
        "--github-account", "example", "--writer-agent", "build",
        "--approved-at", APPROVED_AT, "--expires-at", EXPIRES])
    with pytest.raises(RuntimeError, match="claim"):
        helper.command_draft_worker_batch(args)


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
                     "Continue the approved DBSCTR Initiative\nactivation <id>.", "not pinned to an OpenCode release"):
        assert required in handoff, required
    build = (root / "dot_agents/skills/dbsctr/SKILL.md").read_text()
    discovery = (root / "dot_agents/skills/discovery/SKILL.md").read_text()
    assert "Continue the approved DBSCTR\nInitiative activation <id>" in build
    assert "draft-worker-batch scope" in build and "claims document" in discovery
    template = (root / ".chezmoitemplates/opencode.json.tmpl").read_text()
    plan = template.split('"plan": {', 1)[1].split('"general": {', 1)[0]
    assert '"dbsctrctl draft-worker-batch preview *": "allow"' in plan
    assert '"draft-worker-batch accept' not in plan and '"draft-worker-batch build' not in plan
