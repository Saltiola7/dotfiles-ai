"""Draft-only batches derive their recipe and qualification without Auto enrollment.

Real Git checkouts, grants and journals; synthetic GitHub transport and a
stand-in for the qualified loopback service. No owner recipe or witness file
is written by the fixture.
"""
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace

import pytest

import test_dbsctrctl as fixtures
import test_post_delivery_receipts as post
from test_draft_worker_batch import Fixture, selection
from test_initiative_local_launch import launch
from test_initiative_managed_registration import HeldWriter
from test_integration_initiative_authority import APPROVED_AT, NOW, EXPIRES
from integration_coordinator import draft_worker_batch as batch, initiative_opencode as native, initiative_service


MANIFEST = "docs/initiatives/test/MANIFEST.json"
PLAN = "docs/initiatives/test/cycle.plan.json"
ROUTE = {"providerID": "fixture", "modelID": "model", "variants": [{"id": "medium"}]}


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
    monkeypatch.setattr(helper, "github_json", lambda *args: "example")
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


@pytest.mark.parametrize("variants", [None, [], "medium", [{}], [{"id": "high"}], [{"id": ["medium"]}]])
def test_model_without_exact_variant_cannot_enter_preview(enrolled, variants):
    helper, fixture, request, spec, service, _ = enrolled
    service.models = [dict(ROUTE, variants=variants)]
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    with pytest.raises(RuntimeError, match="route is unavailable"):
        batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    assert not runtime.custody.directory.exists()


def test_disappearing_variant_before_prompt_holds_existing_session(enrolled, monkeypatch):
    helper, fixture, request, spec, service, task = enrolled
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    _, grant = accept(runtime, spec)
    store = batch.journal(runtime.custody, grant, "slice-a")
    writer = HeldWriter(store)
    writer.release_locked = True
    create = writer.create_session

    def disappear(activation):
        session = create(activation)
        service.models = [dict(ROUTE, variants=[])]
        return session

    monkeypatch.setattr(writer, "create_session", disappear)
    monkeypatch.setattr(runtime, "worker_writer", lambda item: writer)
    assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "blocked"
    assert len(writer.created) == 1 and not writer.prompted
    retained = store.execution(grant, "slice-a")
    assert retained is not None and retained.state == "session_ready"
    assert not helper.resolved_active_path(task).exists()
    service.models = [ROUTE]
    assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "release_accepted"
    assert len(writer.created) == len(writer.prompted) == 1


def managed_publication(helper, fixture, spec, task, monkeypatch):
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
            "root_oid": "1" * 40, "target_ref": "refs/heads/main", "policy_digest": "a" * 64,
            "enrollment_digest": "b" * 64, "controller_digest": "c" * 64,
            "writer_digest": "d" * 64, "qualification_digest": "e" * 64}
    policy = {"policy_digest": live["policy_digest"], "enrollment_digest": live["enrollment_digest"],
              "delivery": {"role": "operator", "mode": "ordinary"},
              "coordinator": {"target_ref": live["target_ref"], "remote_repository": "example/test",
                              "control_ref": "refs/heads/control"}}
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
    for expected in ("session_ready", "held", "registered", "release_accepted"):
        report = manager.resume(grant)
        assert report.state == expected, report
    assert writer.release_receipt is not None
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    return runtime, grant, writer


@pytest.mark.parametrize("ordinary", [False, True])
def test_real_publication_recovers_both_lost_responses(enrolled, monkeypatch, ordinary):
    helper, fixture, request, spec, service, task = enrolled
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
    path, record = helper.load(task)
    assert helper.integration_publication_mode(task, record) == ("ordinary" if ordinary else "draft_pr")
    effects = []
    visible = set()
    branch = record["delivery"]["branch"]
    pull = {"number": 17, "url": "https://github.com/example/test/pull/17", "isDraft": not ordinary,
            "state": "OPEN", "baseRefName": "main", "headRefName": branch, "headRefOid": ws.head,
            "headRepositoryOwner": {"login": "example"}, "headRepository": {"name": "test"}}
    original = helper.subprocess.run

    def push(*args):
        effects.append("push")
        raise TimeoutError("push reply lost")

    def gh(args, *a, **kwargs):
        if args[:3] == ["gh", "pr", "create"]:
            assert ("--draft" in args) is not ordinary
            effects.append("create")
            raise TimeoutError("create reply lost")
        return original(args, *a, **kwargs)

    def read(root, env, *args):
        if args[:2] == ("pr", "list"):
            return [pull] if "create" in visible else []
        assert "user" in args
        return "example"

    monkeypatch.setattr(helper, "github_json", read)
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env:
                        [ws.head, ref] if "push" in visible else [])
    monkeypatch.setattr(helper, "push_github_branch", push)
    monkeypatch.setattr(helper.subprocess, "run", gh)
    monkeypatch.setattr(helper, "link_improvement_pull_request", lambda *args: None)
    command = helper.parser().parse_args(["final-push"])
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
    assert proof["state"] == "completed" and proof["delivery"]["pull_request"]["number"] == 17
    assert proof["delivery"]["pull_request"]["draft"] is not ordinary
    assert helper.git(task, "rev-parse", "origin/main").stdout.strip() == newer
    assert len(writer.created) == len(writer.prompted) == len(writer.release_calls) == 1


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
