"""The CLI composes only owner-managed Initiative operations."""
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from functools import partial
import json
from types import SimpleNamespace

import pytest

from test_draft_batch_enroll import ROUTE, accept as accept_draft, enrolled, native, ordinary_begin, wave_pair
from test_draft_worker_batch import APPROVED_AT, EXPIRES, NOW, Fixture, batch, ic, selection
from test_initiative_cli_approval import Operator
from test_initiative_forgejo import fixture_document
from test_initiative_local_launch import launch
from test_initiative_managed_registration import HeldWriter, Registration
from test_initiative_service import managed as service_enrolled, preview, service
from test_integration_forgejo_merge import Fixture as ForgejoFixture
from test_launch_decision import helper as decision_helper, relay_cli
from test_worker_continuation import effects, seed


def test_missing_managed_recipe_refuses_before_provider_credentials(launch, monkeypatch):
    helper, _, _ = launch

    def forbidden(*_args):
        pytest.fail("Unenrolled Start reached provider authentication")

    monkeypatch.setattr(helper, "github_environment", forbidden)
    args = helper.parser().parse_args(["initiative-auto", "start", "--slice", "slice-a",
                                      "--expires-at", "2026-12-23T01:00:00Z", "--preview"])
    with pytest.raises(RuntimeError, match="managed Initiative runtime is unavailable"):
        helper.command_initiative_auto(args)


def test_start_prints_exact_confirmation_before_private_grant_write(launch, monkeypatch, capsys):
    helper, _, _ = launch
    grant_id = "a" * 64
    approved = "b" * 64
    preview = SimpleNamespace(approval_digest=approved, grant_digest=grant_id,
                              confirmation=f"START test {approved}",
                              review={"initiative_id": "test", "approval_digest": approved})
    applied = []

    class Service:
        def preview(self, selected, *, operator_id, expires_at):
            assert selected == ("slice-a",)
            assert (operator_id, expires_at) == ("github-actor-1", "2026-12-23T01:00:00Z")
            return preview

        def confirm(self, subject, line):
            applied.append((subject, line))
            return grant_id

    monkeypatch.setattr(helper, "initiative_managed_service",
                        lambda root: (Service(), lambda: "github-actor-1"), raising=False)
    args = ["initiative-auto", "start", "--slice", "slice-a", "--expires-at", "2026-12-23T01:00:00Z"]
    helper.command_initiative_auto(helper.parser().parse_args([*args, "--preview"]))
    assert approved in capsys.readouterr().out
    assert not applied

    class Interactive:
        def isatty(self):
            return True

        def readline(self, _size):
            assert approved in capsys.readouterr().err
            return preview.confirmation + "\n"

    monkeypatch.setattr(helper.sys, "stdin", Interactive())
    helper.command_initiative_auto(helper.parser().parse_args(args))
    assert applied == [(preview, preview.confirmation)]
    assert grant_id in capsys.readouterr().out


def test_resume_uses_only_persisted_grant_and_rejects_caller_session(launch, monkeypatch, capsys):
    helper, _, _ = launch
    target = "a" * 64
    results = []

    class Service:
        def resume(self, grant_id):
            results.append(grant_id)
            return SimpleNamespace(state="held", slice_id="slice-a", activation_id="b" * 64, reason=None)

    monkeypatch.setattr(helper, "initiative_managed_service",
                        lambda root: (Service(), lambda: "unused"), raising=False)
    parser = helper.parser()
    helper.command_initiative_auto(parser.parse_args(["initiative-auto", "resume", target]))
    assert results == [target]
    assert "held" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        parser.parse_args(["initiative-auto", "resume", target, "--session", "ses_untrusted"])


def test_direct_begin_does_not_strand_parked_auto_registration(wave_pair, monkeypatch, capsys, tmp_path):
    helper, draft, spec, _, (task, _) = wave_pair
    runtime = helper.ManagedInitiativeRuntime(task)
    recipe = batch.recipe_document(draft.recipe())
    recipe.update(schema_version=6, workers={
        key: {field: value for field, value in claim.items() if field not in {"cycle_id", "risk"}}
        for key, claim in spec.items()
    })
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", batch.l.canonical(recipe))
    live = {
        "repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"},
        "root_oid": "1" * 40, "target_ref": "refs/heads/main", "policy_digest": "a" * 64,
        "enrollment_digest": "b" * 64, "controller_digest": "c" * 64, "writer_digest": "d" * 64,
        "qualification_digest": "e" * 64,
    }
    policy = {
        "policy_digest": live["policy_digest"], "enrollment_digest": live["enrollment_digest"],
        "delivery": {"role": "operator", "mode": "ordinary"},
        "coordinator": {"target_ref": live["target_ref"], "remote_repository": "example/test",
                        "control_ref": "refs/heads/control", "policy_digest": "f" * 64},
    }
    monkeypatch.setattr(helper, "integration_policy_snapshot", lambda _: policy)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda _: "auto")
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "live_binding", lambda self, recipe: live)
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "operator_identity", lambda self: "github-actor-1")
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "_transport", lambda self, qualified: SimpleNamespace(
        request=lambda *_: native.Response(200, {"data": [ROUTE]})))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "private"))
    monkeypatch.setattr(helper, "activated_workflow_policy", lambda _: {})
    monkeypatch.setattr(helper, "workflow_policy_discovery_reuse", lambda _: True)
    monkeypatch.setattr(helper, "workflow_policy_yolo", lambda _: False)
    parser = helper.parser()

    def invoke(*argv):
        parsed = parser.parse_args(argv)
        parsed.func(parsed)
        return json.loads(capsys.readouterr().out)

    _, direct = runtime._begin_args(runtime.recipe(), "slice-a")
    direct[direct.index("ordinary")] = "draft_pr"
    launch_digest = invoke(*direct, "--preflight")["launch_digest"]
    confirmation = f"BEGIN local-1 {launch_digest}\n"
    start = ("initiative-auto", "start", "--slice", "slice-a", "--expires-at", EXPIRES)
    review = invoke(*start, "--preview")
    monkeypatch.setattr(helper.sys, "stdin", Operator(review["confirmation"] + "\n"))
    grant = invoke(*start)["grant_digest"]
    store = service.open_execution(runtime.custody)
    writer = HeldWriter(store)
    monkeypatch.setattr(helper.ManagedInitiativeWriter, "native", lambda self, activation: writer)
    resume = ("initiative-auto", "resume", grant)
    for state in ("session_ready", "held"):
        assert invoke(*resume)["state"] == state
    parked, = writer.prompted

    evidence_lock = helper.evidence_lock
    start_cycle = helper.start_cycle
    issued = []

    def immediate_evidence_lock(root, cycle, *, timeout=None):
        return evidence_lock(root, cycle, timeout=0 if timeout is not None else None)

    def record_issue(*args, **kwargs):
        issued.append(kwargs["initiative_approval"])
        return start_cycle(*args, **kwargs)

    class ResumeDuringConfirmation(Operator):
        def readline(self, *args):
            # BEGIN is paused at the human-input boundary. The nested CLI opens its
            # own flock descriptors; this interleaves the two commands without threads.
            helper.command_initiative_auto(parser.parse_args(resume))
            return super().readline(*args)

    monkeypatch.setattr(helper, "evidence_lock", immediate_evidence_lock)
    monkeypatch.setattr(helper, "start_cycle", record_issue)
    monkeypatch.setattr(helper.sys, "stdin", ResumeDuringConfirmation(confirmation))
    with pytest.raises(RuntimeError):
        helper.command_begin(parser.parse_args([*direct, "--expected-launch-digest", launch_digest]))
    capsys.readouterr()

    retained = store.execution(grant, "slice-a")
    assert retained is not None and retained.activation == parked
    if retained.state != "registered":
        assert not issued
        assert not helper.resolved_active_path(task).exists()
        retried = invoke(*resume)
        assert (retained.state, retried["state"]) == ("held", "registered"), retried
    receipt = runtime.observed(parked)
    assert receipt is not None and receipt.activation_id == parked.activation_id
    approval, = issued
    assert approval["method"] == "initiative_auto"
    assert approval["authorization_digest"] == receipt.receipt_digest
    assert [event.state for event in store.history(parked.activation_id)].count("registered") == 1
    assert writer.created == writer.prompted == [parked]


def test_serial_auto_does_not_refresh_or_reserve_while_another_checkout_has_ordinary_begin(
        enrolled, ordinary_begin, monkeypatch, capsys):
    helper, fixture, request, _, _, task = enrolled
    draft = helper.DraftWorkerRuntime(task, request=request)
    runtime = helper.ManagedInitiativeRuntime(task)
    recipe = {"schema_version": 1, **batch.recipe_document(draft.recipe())}
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", batch.l.canonical(recipe))
    assert runtime.recipe().workers is None
    original = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    live = {
        "repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"},
        "root_oid": original, "target_ref": "refs/heads/main", "policy_digest": "a" * 64,
        "enrollment_digest": "b" * 64, "controller_digest": "c" * 64, "writer_digest": "d" * 64,
        "qualification_digest": "e" * 64,
    }
    policy = {
        "policy_digest": live["policy_digest"], "enrollment_digest": live["enrollment_digest"],
        "delivery": {"role": "operator", "mode": "ordinary"},
        "coordinator": {"target_ref": live["target_ref"], "remote_repository": "example/test"},
    }
    monkeypatch.setattr(helper, "integration_policy_snapshot",
                        lambda root: None if root == fixture.native_task else policy)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda _: "auto")
    monkeypatch.setattr(helper, "require_fresh_launch_decision", lambda _: None)
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "live_binding", lambda self, recipe: live)
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "operator_identity", lambda self: "github-actor-1")
    parser = helper.parser()

    def invoke(*argv):
        args = parser.parse_args(argv)
        helper.command_initiative_auto(args)
        return json.loads(capsys.readouterr().out)

    start = ("initiative-auto", "start", "--slice", "slice-a", "--expires-at", EXPIRES)
    review = invoke(*start, "--preview")
    monkeypatch.setattr(helper.sys, "stdin", Operator(review["confirmation"] + "\n"))
    grant = invoke(*start)["grant_digest"]
    assert runtime.preflight(runtime.recipe(), grant, "slice-a").cycle_id == "local-1"

    ordinary_begin()
    capsys.readouterr()
    tree = helper.git(task, "rev-parse", "HEAD^{tree}").stdout.strip()
    newer = helper.git(task, "commit-tree", tree, "-p", original, "-m", "advance main").stdout.strip()
    helper.git(task, "push", "origin", newer + ":refs/heads/main")
    store = service.open_execution(runtime.custody)
    writer = HeldWriter(store)
    monkeypatch.setattr(helper.ManagedInitiativeWriter, "native", lambda self, activation: writer)

    result = invoke("initiative-auto", "resume", grant)
    assert result["state"] == "blocked", result
    assert store.execution(grant, "slice-a") is None
    assert helper.git(task, "rev-parse", "HEAD").stdout.strip() == original
    assert not writer.created
    assert helper.resolved_active_path(fixture.native_task).exists()


@pytest.mark.parametrize("drift_at", ["authorization", "restore", "commit", "cycle-record", None],
                         ids=["authorization", "restore", "staged-index", "cycle-record", "exact-import"])
def test_serial_auto_begin_checks_position_after_authority(enrolled, monkeypatch, capsys, drift_at):
    helper, _, request, _, _, task = enrolled
    draft = helper.DraftWorkerRuntime(task, request=request)
    runtime = helper.ManagedInitiativeRuntime(task)
    recipe = batch.recipe_document(draft.recipe())
    runtime.custody._write(runtime.custody.directory / "initiative-runtime.json", batch.l.canonical(recipe))
    assert runtime.recipe().workers is None
    base = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    live = {
        "repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"},
        "root_oid": base, "target_ref": "refs/heads/main", "policy_digest": "a" * 64,
        "enrollment_digest": "b" * 64, "controller_digest": "c" * 64, "writer_digest": "d" * 64,
        "qualification_digest": "e" * 64,
    }
    policy = {
        "policy_digest": live["policy_digest"], "enrollment_digest": live["enrollment_digest"],
        "delivery": {"role": "operator", "mode": "ordinary"},
        "coordinator": {"target_ref": live["target_ref"], "remote_repository": "example/test",
                        "control_ref": "refs/heads/control", "policy_digest": "f" * 64},
    }
    monkeypatch.setattr(helper, "integration_policy_snapshot", lambda _: policy)
    monkeypatch.setattr(helper, "initiative_delivery_preference", lambda _: "auto")
    monkeypatch.setattr(helper, "require_fresh_launch_decision", lambda _: None)
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "live_binding", lambda self, recipe: live)
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "operator_identity", lambda self: "github-actor-1")

    def invoke(*argv):
        helper.command_initiative_auto(helper.parser().parse_args(argv))
        return json.loads(capsys.readouterr().out)

    start = ("initiative-auto", "start", "--slice", "slice-a", "--expires-at", EXPIRES)
    review = invoke(*start, "--preview")
    assert "wave" not in review["proposal"]
    monkeypatch.setattr(helper.sys, "stdin", Operator(review["confirmation"] + "\n"))
    grant = invoke(*start)["grant_digest"]
    store = service.open_execution(runtime.custody)
    writer = HeldWriter(store)
    writer.release_locked = True
    monkeypatch.setattr(helper.ManagedInitiativeWriter, "native", lambda self, activation: writer)
    resume = ("initiative-auto", "resume", grant)
    for state in ("session_ready", "held"):
        assert invoke(*resume)["state"] == state
    parked, = writer.prompted

    alternate = "dbsctr/test/unapproved"
    helper.git(task, "branch", "--track", alternate, "origin/main")
    registration = helper.ManagedInitiativeRuntime._registration_request
    write = type(runtime.custody).write
    authorizations = []
    checkpoints = ("authorization", "restore", "commit", "cycle-record")
    reached = []

    def observe_write(self, kind, value, *args, **kwargs):
        digest = write(self, kind, value, *args, **kwargs)
        if kind == "initiative_begin":
            authorizations.append(digest)
        return digest

    def change_registration(self, activation, controller):
        checkout, args, launch = registration(self, activation, controller)
        before_issue = launch.before_issue

        def drift():
            before_issue()
            checkpoint = checkpoints[len(reached)]
            reached.append(checkpoint)
            if drift_at != checkpoint:
                return
            if checkpoint == "commit":
                (task / "unrelated.txt").write_text("Keep this staged change.\n")
                helper.git(task, "add", "unrelated.txt")
            else:
                head = helper.git(task, "rev-parse", "HEAD").stdout.strip()
                helper.git(task, "update-ref", f"refs/heads/{alternate}", head)
                helper.git(task, "switch", alternate)

        launch.before_issue = drift
        return checkout, args, launch

    monkeypatch.setattr(type(runtime.custody), "write", observe_write)
    monkeypatch.setattr(helper.ManagedInitiativeRuntime, "_registration_request", change_registration)
    report = invoke(*resume)
    if drift_at is None:
        assert report["state"] == "registered", report
        assert tuple(reached) == checkpoints and len(authorizations) == 1
        receipt = runtime.observed(parked)
        assert receipt is not None and receipt.receipt_digest == authorizations[0]
        record = helper.load(task)[1]
        assert record["discovery_import"]["base_head"] == base
        helper.verify_discovery_import(task, record)
        return

    expected_checkpoints = list(checkpoints[:checkpoints.index(drift_at) + 1])
    expected_authorizations = int(drift_at != "authorization")
    head = helper.git(task, "rev-parse", "HEAD").stdout.strip()
    staged = helper.git(task, "diff", "--cached", "--name-only").stdout.splitlines()
    if drift_at == "cycle-record":
        assert helper.git(task, "rev-parse", "HEAD^").stdout.strip() == base
    else:
        assert head == base
    if drift_at == "commit":
        assert "unrelated.txt" in staged and len(staged) > 1
    else:
        assert not staged and helper.branch(task) == alternate

    invoke(*resume)
    execution = store.execution(grant, "slice-a")
    assert execution is not None and execution.activation == parked and execution.state == "registration_claimed"
    assert reached == expected_checkpoints and len(authorizations) == expected_authorizations
    assert helper.git(task, "rev-parse", "HEAD").stdout.strip() == head
    assert helper.git(task, "diff", "--cached", "--name-only").stdout.splitlines() == staged
    assert not (helper.cycle_dir(task) / "cycles/local-1.json").exists()
    assert not helper.resolved_active_path(task).exists()
    assert writer.created == writer.prompted == [parked] and not writer.release_calls


def test_serial_forgejo_auto_checks_ordinary_ownership_before_refresh(enrolled, ordinary_begin, monkeypatch):
    helper, fixture, request, _, _, task = enrolled
    draft = helper.DraftWorkerRuntime(task, request=request)
    document = batch.recipe_document(draft.recipe())
    del document["github_account"]
    document.update(schema_version=2, forgejo=fixture_document(ForgejoFixture()))
    recipe = service.parse_recipe(document)
    assert recipe.workers is None and recipe.forgejo is not None
    runtime = helper.ManagedInitiativeRuntime(task)
    ordinary_begin()
    assert helper.resolved_active_path(fixture.native_task).exists()
    assert not helper.resolved_active_path(task).exists()

    def unexpected_refresh(*_args, **_kwargs):
        pytest.fail("serial Forgejo preflight reached refresh while an ordinary Initiative owns the slot")

    monkeypatch.setattr(runtime, "_refresh_task_base", unexpected_refresh)
    with pytest.raises(batch.core.Unavailable, match="^managed_initiative_launch_unavailable$") as blocked:
        runtime.preflight(recipe, "a" * 64, "slice-a")
    assert str(blocked.value.__context__) == "ordinary Initiative registration still owns the worker slot"


@pytest.mark.parametrize("provider", ["github", "forgejo"])
def test_serial_auto_rejects_a_completed_cycle_id_before_refresh(enrolled, monkeypatch, provider):
    helper, _, request, _, _, task = enrolled
    draft = helper.DraftWorkerRuntime(task, request=request)
    document = batch.recipe_document(draft.recipe())
    if provider == "forgejo":
        del document["github_account"]
        document.update(schema_version=2, forgejo=fixture_document(ForgejoFixture()))
    runtime = helper.ManagedInitiativeRuntime(task)
    recipe = service.parse_recipe(document)
    cycle = helper.cycle_dir(task) / "cycles" / "local-1.json"
    cycle.parent.mkdir(parents=True, exist_ok=True)
    cycle.write_text(json.dumps({"cycle_id": "local-1", "state": "completed"}))
    monkeypatch.setattr(runtime, "_github_target", lambda _: ("main", "example/test"))

    def unexpected_refresh(*_args, **_kwargs):
        pytest.fail("serial preflight reached refresh with a retained cycle ID")

    monkeypatch.setattr(runtime, "_refresh_task_base", unexpected_refresh)
    with pytest.raises(batch.core.Unavailable, match="^managed_initiative_launch_unavailable$") as blocked:
        runtime.preflight(recipe, "a" * 64, "slice-a")
    assert str(blocked.value.__context__) == "cycle record already exists: local-1"


def test_cycle_lock_contention_does_not_strand_parked_draft_registration(wave_pair, monkeypatch, capsys):
    helper, runtime, spec, _, (task, _) = wave_pair
    key = "slice-a"
    review, grant = accept_draft(runtime, {key: spec[key]})
    graph = review["graph"]
    proposed, snapshot = batch.authority.read_grant(runtime.custody, grant)
    approval = batch.authority.CustodyAuthority._review(grant, proposed, snapshot, None)
    parked = ic.Activation.from_launch(approval, key, runtime.launch(grant, graph, key), managed=True)
    store = batch.journal(runtime.custody, grant, key)
    writer = HeldWriter(store)
    writer.release_locked = True
    monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer", lambda *_: writer)
    seed(store, parked, writer, None, None, "dispatch_claimed")
    assert batch.build(runtime, grant, lambda: NOW, observe_only=True)[key]["state"] == "held"

    evidence_lock = helper.evidence_lock
    registration_lock = helper.registration_lock
    registration_request = helper.DraftWorkerRuntime._registration_request
    draft_actor = helper.DraftWorkerRuntime._draft_actor
    start_cycle = helper.start_cycle
    issued = []
    actor_reads = []
    registration_phase = None

    def immediate_evidence_lock(root, cycle, *, timeout=None):
        return evidence_lock(root, cycle, timeout=0 if timeout is not None else None)

    def record_issue(*args, **kwargs):
        issued.append(kwargs["initiative_approval"])
        return start_cycle(*args, **kwargs)

    def construct_request(*args):
        nonlocal registration_phase
        registration_phase = "request"
        try:
            return registration_request(*args)
        finally:
            registration_phase = None

    @contextmanager
    def track_registration_lock(*args, **kwargs):
        nonlocal registration_phase
        with registration_lock(*args, **kwargs):
            registration_phase = "locked"
            try:
                yield
            finally:
                registration_phase = None

    def observe_actor(*args):
        # Earlier tick preflight is independent of the registrar's lock boundary.
        if registration_phase is not None:
            actor_reads.append((registration_phase, store.execution(grant, key).state))
        return draft_actor(*args)

    monkeypatch.setattr(helper, "evidence_lock", immediate_evidence_lock)
    monkeypatch.setattr(helper, "registration_lock", track_registration_lock)
    monkeypatch.setattr(helper.DraftWorkerRuntime, "_registration_request", construct_request)
    monkeypatch.setattr(helper.DraftWorkerRuntime, "_draft_actor", observe_actor)
    monkeypatch.setattr(helper, "start_cycle", record_issue)
    args = helper.parser().parse_args(["draft-worker-batch", "build", "--grant", grant])

    def build():
        helper.command_draft_worker_batch(args)
        return json.loads(capsys.readouterr().out)[key]

    # Another BEGIN holds this cycle lock until the attempt through an independent
    # descriptor has exhausted its acquisition budget.
    with evidence_lock(task, parked.launch.cycle_id):
        build()
        assert not issued and not helper.resolved_active_path(task).exists()
        retained = store.execution(grant, key)
        assert retained is not None and retained.activation == parked
        assert not actor_reads

    retried = build()
    assert (retained.state, retried["state"]) == ("held", "release_accepted"), retried
    assert set(actor_reads) == {("locked", "held"), ("locked", "registration_claimed")}
    assert retried["session_id"] == parked.session_id
    receipt = runtime.observed(parked)
    assert receipt is not None and receipt.activation_id == parked.activation_id
    registration, = issued
    assert registration["authorization_digest"] == receipt.receipt_digest
    assert writer.created == writer.prompted == writer.release_calls == [parked]


def forbidden_recovery_effect(*_args, **_kwargs):
    pytest.fail("blocked launch decision allowed a new effect")


@pytest.fixture(params=["saved", "unreadable"])
def blocked_cli(decision_helper, monkeypatch, tmp_path, request):
    def dispatch_allows():
        if request.param == "unreadable":
            raise OSError("fixture permission inventory unavailable")
        return {"matched": [{"id": "fixture-saved-dispatch"}], "unrecognized": []}

    monkeypatch.setattr(decision_helper, "root_dir", lambda: tmp_path)
    monkeypatch.setattr(decision_helper, "now", lambda: NOW)
    monkeypatch.setattr(relay_cli, "dispatch_allows", dispatch_allows)
    monkeypatch.setattr(relay_cli, "forget_dispatch_allows", forbidden_recovery_effect)
    monkeypatch.setattr(relay_cli, "forget_grant_dispatch_allows", forbidden_recovery_effect)
    return decision_helper


def test_draft_build_recovers_consumed_release_under_blocked_launch(blocked_cli, monkeypatch, tmp_path, capsys):
    runtime = Fixture(tmp_path)
    claims = {key: selection()[key] for key in ("first", "independent")}
    review = batch.prepare(runtime, claims, APPROVED_AT, EXPIRES)
    grant = runtime.grant = batch.accept(runtime, claims, APPROVED_AT, EXPIRES, review["approval_digest"], lambda: NOW)
    graph = review["graph"]
    proposed, snapshot = batch.authority.read_grant(runtime.custody, grant)
    approval = batch.authority.CustodyAuthority._review(grant, proposed, snapshot, None)
    activation = ic.Activation.from_launch(approval, "first", runtime.launch(grant, graph, "first"), managed=True)
    writer = runtime.worker_writer(graph["workers"]["first"])
    registration = runtime.registrars["first"]
    monkeypatch.setattr(blocked_cli, "DraftWorkerRuntime", lambda *_args, **_kwargs: runtime)
    monkeypatch.setattr(runtime, "launch", forbidden_recovery_effect)
    monkeypatch.setattr(batch, "build", partial(batch.build, handoffs=forbidden_recovery_effect))
    args = blocked_cli.parser().parse_args(["draft-worker-batch", "build", "--grant", grant])

    with pytest.raises(RuntimeError, match="remembered launch permission is unreadable|blocked by a remembered allow"):
        blocked_cli.command_draft_worker_batch(args)
    capsys.readouterr()
    assert writer.store.execution(grant, "first") is None

    seed(writer.store, activation, writer, registration, runtime.provider, "release_accepted")
    before = effects(writer, registration)
    blocked_cli.command_draft_worker_batch(args)
    result = json.loads(capsys.readouterr().out)
    assert result["first"]["state"] == "dispatched"
    retained = writer.store.execution(grant, "first")
    assert retained is not None and retained.state == "dispatched"
    assert batch.journal(runtime.custody, grant, "independent").execution(grant, "independent") is None
    assert set(runtime.workers) == {"first"} and effects(writer, registration) == before


def test_auto_resume_recovers_consumed_release_under_blocked_launch(blocked_cli, service_enrolled, monkeypatch, capsys):
    custody, _, _, _, _, build = service_enrolled
    writer = HeldWriter(None)
    registration = Registration(writer)
    manager = build(lambda store: writer, registration=registration, protected_tick=forbidden_recovery_effect)
    review = preview(manager)
    grant = manager.confirm(review, review.confirmation)
    writer.store = service.open_execution(custody)
    approval = batch.authority.CustodyAuthority._review(grant, review.proposal, review.snapshot, None)
    launch_plan = manager.preflight(service.read_recipe(custody), grant, "independent")
    activation = ic.Activation.from_launch(approval, "independent", launch_plan, managed=True)
    monkeypatch.setattr(blocked_cli, "initiative_managed_service", lambda _root: (manager, forbidden_recovery_effect))
    monkeypatch.setattr(manager, "handoffs", forbidden_recovery_effect)
    monkeypatch.setattr(manager, "live_binding", forbidden_recovery_effect)
    monkeypatch.setattr(manager, "preflight", forbidden_recovery_effect)
    resume = manager.resume

    def observe_only(selected_grant, *, observe_only=False, wakeup=False):
        assert observe_only and not wakeup
        return resume(selected_grant, observe_only=True)

    monkeypatch.setattr(manager, "resume", observe_only)
    monkeypatch.setattr(blocked_cli, "time", SimpleNamespace(sleep=forbidden_recovery_effect))
    args = blocked_cli.parser().parse_args(["initiative-auto", "resume", grant, "--watch", "--wakeup"])

    with pytest.raises(RuntimeError, match="remembered launch permission is unreadable|blocked by a remembered allow"):
        blocked_cli.command_initiative_auto(args)
    capsys.readouterr()
    assert writer.store.execution(grant, "independent") is None

    seed(writer.store, activation, writer, registration, manager.provider, "release_accepted")
    before = effects(writer, registration)
    blocked_cli.command_initiative_auto(args)
    result = json.loads(capsys.readouterr().out)
    assert result["state"] == "dispatched"
    retained = writer.store.execution(grant, "independent")
    assert retained is not None and retained.state == "dispatched"
    assert effects(writer, registration) == before


def test_load_private_installed_writer_witness(launch):
    helper, fixture, _ = launch
    managed = helper.ManagedInitiativeRuntime(fixture.native_task)
    driver, writer = managed.running_identities()
    value = {"schema_version": 1, "origin": "http://127.0.0.1:8400", "pid": 4321, "version": "2.3.2",
             "writer_digest": writer, "controller_digest": driver, "evidence_digest": "c" * 64}
    managed.custody._write(managed.custody.directory / "initiative-native-qualification.json",
                           json.dumps(value).encode())
    _, actual = managed._witness()
    assert (actual.origin, actual.pid, actual.version, actual.writer_digest) == (
        value["origin"], value["pid"], value["version"], value["writer_digest"])


@pytest.mark.parametrize("mode", [None, "draft_pr", "admin"])
def test_managed_publication_cannot_fall_back_to_an_unbound_mode(launch, mode):
    helper, fixture, _ = launch
    auto = {"initiative_approval": {"method": "initiative_auto"}}
    with pytest.raises(RuntimeError, match="ordinary birth enrollment"):
        with helper.initiative_publication_fence(fixture.native_task, auto, mode):
            pytest.fail("Unenrolled Auto reached the publication effect")
    with helper.initiative_publication_fence(fixture.native_task, {}, mode):
        pass


def test_idle_writer_can_be_composed_without_touching_opencode(launch, monkeypatch):
    helper, fixture, _ = launch
    managed = helper.ManagedInitiativeRuntime(fixture.native_task)

    def forbidden():
        pytest.fail("Provider-only reconciliation touched the writer")

    monkeypatch.setattr(managed, "_witness", forbidden)
    assert callable(managed.writer(None).observe_release)


@pytest.fixture
def prepared_refresh(launch):
    helper, fixture, args = launch
    target = fixture.native_task
    original = helper.git(target, "rev-parse", "HEAD").stdout.strip()
    tree = helper.git(target, "rev-parse", "HEAD^{tree}").stdout.strip()
    newer = helper.git(fixture.repo, "commit-tree", tree, "-p", original, "-m", "delivered prerequisite").stdout.strip()
    helper.git(fixture.repo, "push", "origin", newer + ":refs/heads/main")
    return helper, fixture, args, original, newer


def test_refresh_prepared_dependent_to_verified_new_base(prepared_refresh, monkeypatch):
    helper, fixture, args, original, newer = prepared_refresh
    target = fixture.native_task
    scope = SimpleNamespace(verify_scope=lambda *_args: None)
    managed = helper.ManagedInitiativeRuntime(target)
    git = helper.git
    events = []

    def traced_git(root, *argv, **kwargs):
        events.append(argv)
        return git(root, *argv, **kwargs)

    def refresh(head, target_oid, apply_refresh):
        assert (head, target_oid) == (original, newer)
        apply_refresh(lambda: events.append(("issue gate",)))

    monkeypatch.setattr(helper, "git", traced_git)
    managed._refresh_task_base(target, args, scope, refresh, expected_branch="native-task")
    assert ("issue gate",) in events[:-1]
    assert events[-1] == (
        "--no-replace-objects", "merge", "--ff-only", "--no-overwrite-ignore", "--no-autostash", newer)
    assert helper.git(target, "rev-parse", "HEAD").stdout.strip() == newer
    assert helper.git(target, "status", "--porcelain").stdout == ""
    unique = helper.git(target, "commit", "--allow-empty", "-m", "independent task work")
    assert unique.returncode == 0
    retained = helper.git(target, "rev-parse", "HEAD").stdout.strip()

    def reject_unique_history(head, target_oid, apply_refresh):
        assert (head, target_oid) == (retained, newer)
        apply_refresh(lambda: pytest.fail("unique history reached the issue gate"))

    with pytest.raises(RuntimeError, match="unique local history"):
        managed._refresh_task_base(target, args, scope, reject_unique_history, expected_branch="native-task")
    assert helper.git(target, "rev-parse", "HEAD").stdout.strip() == retained


@pytest.mark.parametrize(("when", "change"), [
    ("fetch", "branch"), ("fetch", "cycle"), ("issue", "branch"), ("issue", "cycle"), ("issue", "dirty"),
])
def test_serial_refresh_rechecks_checkout_position_and_cycle(prepared_refresh, monkeypatch, when, change):
    helper, fixture, args, original, newer = prepared_refresh
    target = fixture.native_task
    runtime = helper.ManagedInitiativeRuntime(target)
    scope = SimpleNamespace(verify_scope=lambda *_args: None)
    cycle = helper.cycle_dir(target) / "cycles" / f"{args.cycle_id}.json"

    def move_position():
        if change == "branch":
            helper.git(target, "switch", "-c", "unrelated")
            helper.git(target, "branch", "--set-upstream-to", "origin/main")
        elif change == "cycle":
            cycle.parent.mkdir(parents=True, exist_ok=True)
            cycle.write_text(json.dumps({"cycle_id": args.cycle_id, "state": "completed"}))
        else:
            (target / "late-work.txt").write_text("keep local content\n")

    def refresh(head, target_oid, apply_refresh):
        assert (head, target_oid) == (original, newer)
        apply_refresh(move_position if when == "issue" else lambda: None)

    if when == "fetch":
        fetch = helper.fetch_github_branch

        def fetch_and_change(*args):
            fetch(*args)
            move_position()

        monkeypatch.setattr(helper, "fetch_github_branch", fetch_and_change)

    reasons = {"branch": "checkout changed during refresh", "cycle": "cycle record already exists",
               "dirty": "cycle must start with a clean worktree"}
    with pytest.raises(RuntimeError, match=reasons[change]):
        runtime._refresh_task_base(target, args, scope, refresh, expected_branch="native-task")
    assert helper.git(target, "rev-parse", "HEAD").stdout.strip() == original
    if change == "branch":
        assert helper.branch(target) == "unrelated"
        assert helper.git(target, "rev-parse", "native-task").stdout.strip() == original
    elif change == "dirty":
        assert (target / "late-work.txt").read_text() == "keep local content\n"


def test_serial_refresh_does_not_overwrite_ignored_work(prepared_refresh):
    helper, fixture, args, original, newer = prepared_refresh
    target = fixture.native_task
    runtime = helper.ManagedInitiativeRuntime(target)
    scope = SimpleNamespace(verify_scope=lambda *_args: None)
    name = "ignored-refresh.txt"
    (fixture.repo / name).write_text("upstream content\n")
    helper.git(fixture.repo, "add", name)
    tree = helper.git(fixture.repo, "write-tree").stdout.strip()
    updated = helper.git(fixture.repo, "commit-tree", tree, "-p", newer, "-m", "Track an ignored path").stdout.strip()
    helper.git(fixture.repo, "push", "origin", updated + ":refs/heads/main")
    with (helper.common_git_dir(target) / "info/exclude").open("a") as exclude:
        exclude.write(f"\n/{name}\n")
    private = target / name
    private.write_text("keep local content\n")
    assert helper.git(target, "check-ignore", name).stdout.strip() == name

    def refresh(head, target_oid, apply_refresh):
        assert (head, target_oid) == (original, updated)
        apply_refresh(lambda: None)

    with pytest.raises(RuntimeError, match="would be overwritten by merge"):
        runtime._refresh_task_base(target, args, scope, refresh, expected_branch="native-task")
    assert helper.git(target, "rev-parse", "HEAD").stdout.strip() == original
    assert private.read_text() == "keep local content\n"


@pytest.mark.parametrize("changed", [None, "root_oid", "policy_digest", "default_branch", "repository"])
def test_managed_enrollment_reads_native_control_before_launch(launch, monkeypatch, changed):
    helper, fixture, _ = launch
    managed = helper.ManagedInitiativeRuntime(fixture.native_task)
    from integration_coordinator import core, runtime
    from test_initiative_protected_delivery import local_config

    config = local_config()
    enrollment = config.enrollment
    assert enrollment is not None
    values = {"root_oid": "9" * 40, "policy_digest": "9" * 64,
              "default_branch": "unapproved", "repository": "elsewhere/project"}
    ledger = runtime.Target(enrollment.repository, enrollment.default_branch, enrollment.root_oid,
                            enrollment.policy_digest)
    if changed is not None:
        ledger = replace(ledger, **{changed: values[changed]})
    observations = []

    def read_control(handles):
        observations.append(handles)
        return "f" * 40, {"integration/v2/target.json": runtime.encode(ledger)}

    native = SimpleNamespace(enrollment=enrollment, plan=config.check_plan, read_control=read_control,
        observe_policy=lambda: SimpleNamespace(digest=enrollment.native_guard_digest))
    actor = config.requester_ids[0]
    transport = SimpleNamespace(request=lambda method, path: {"id": actor, "type": "User"})
    target_ref = "refs/heads/" + enrollment.default_branch
    client = SimpleNamespace(configuration=lambda: (config, native), transport=transport, target_ref=target_ref)
    monkeypatch.setattr(helper, "require_repository_home", lambda *_args: None)
    monkeypatch.setattr(helper, "integration_native_client", lambda *_args: nullcontext(client))
    selected = {"coordinator": {"remote_repository": enrollment.repository, "target_ref": target_ref}}
    recipe = SimpleNamespace(github_account="fixture")
    if changed is None:
        identity, root, requester, policy = managed._native_enrollment(recipe, selected)
        assert (identity["repository"], root, requester, policy) == (
            enrollment.repository, enrollment.root_oid, actor, enrollment.policy_digest)
    else:
        with pytest.raises(core.Unavailable, match="native_ledger_authority_changed"):
            managed._native_enrollment(recipe, selected)
    assert observations == [()]
