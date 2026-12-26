"""Draft-only batches derive their recipe and qualification without Auto enrollment.

Real Git checkouts, grants and journals; synthetic GitHub transport and a
stand-in for the qualified loopback service. No owner recipe or witness file
is written by the fixture.
"""
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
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
ROUTE = {"providerID": "fixture", "id": "model", "modelID": "model", "enabled": True, "variants": [{"id": "medium"}]}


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


def test_preview_selects_exact_native_route_among_backend_aliases(enrolled):
    helper, fixture, request, spec, service, _ = enrolled
    service.models = [dict(ROUTE, id="model-fast"), ROUTE, dict(ROUTE, id="model-ultrafast")]
    runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
    review = batch.prepare(runtime, spec, APPROVED_AT, EXPIRES)
    assert review["graph"]["workers"]["slice-a"]["model"] == "fixture/model"
    assert not runtime.custody.directory.exists()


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


def managed_publication(helper, fixture, spec, task, monkeypatch, *, root_oid="1" * 40):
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
    for expected in ("session_ready", "held", "registered", "release_accepted"):
        report = manager.resume(grant)
        assert report.state == expected, report
    assert writer.release_receipt is not None
    writer.release_receipt = replace(writer.release_receipt, delivered=True)
    return runtime, grant, writer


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
    port_events.clear()
    for _ in range(3):
        runtime._protected_tick(runtime.recipe(), writer.created[0])
    assert len(tickets) == 4 and tickets[0] == tickets[1] == tickets[2] == tickets[3]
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
    assert transport.merges == 1


@pytest.mark.parametrize("ordinary", [False, True])
@pytest.mark.parametrize("expire_during,with_proof", [
    (None, False), ("claim", False), ("url", False), (None, True), ("claim", True)])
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

    def gh(args, *a, **kwargs):
        if args[:3] == ["git", "ls-remote", "--get-url"] and expire_during == "url":
            result = original(args, *a, **kwargs)
            monkeypatch.setattr(helper, "now", lambda: EXPIRES)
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
        with pytest.raises(RuntimeError, match="authority stopped"):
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

    def change_during_accept(*args):
        preview = prepare(*args)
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
