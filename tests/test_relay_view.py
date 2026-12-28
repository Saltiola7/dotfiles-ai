"""Projection boundaries: service-local filtering and independently sourced task facts."""
from argparse import Namespace
from dataclasses import asdict, replace
import json
import os
import runpy
import shutil
import subprocess
import sys

import pytest

from test_session_relay import A, B, HEAD, ORIGIN, ROOT, Service, core, ic, session, wire
from test_draft_batch_enroll import NOW, HeldWriter, accept, batch, enrolled, launch, managed_publication
from integration_coordinator import relay_cli, relay_view as view


def test_two_service_search_ranks_exact_matches_without_prompting_or_assuming_ownership():
    local, peer = Service(), Service("rhel")
    local.sessions[A].update(title="Release CI", parentID=ORIGIN)
    local.sessions[B].update(title="Other project", projectID="other")
    local.busy[A] = {"type": "waiting"}
    peer.sessions = {B: session(B, title="Release CI", agent="review")}
    peer.busy[B] = {"type": "running"}
    readers = {s.client.host: view.Reader(s.client) for s in (local, peer)}
    report = view.search(readers, view.Query(text="release"))
    assert report["coverage"] == "complete" and len(report["items"]) == 2
    assert {(r["host"], r["state"]) for r in report["items"]} == {("omarchy", "waiting"), ("rhel", "running")}
    assert all(row["owner"] is None for row in report["items"])
    assert next(r for r in report["items"] if r["session"] == A)["parent"] == ORIGIN
    assert view.search(readers, view.Query(session=B, role="review"))["items"][0]["host"] == "rhel"
    assert not local.posts and not peer.posts
    assert not any("/message" in path for path in local.reads + peer.reads)
    del readers["rhel"]
    report = view.search(readers, view.Query(text="no matches"))
    assert not report["items"] and report["coverage"] == "partial" and "rhel" in report["gaps"]
    assert view.search({}, view.Query())["coverage"] == "unavailable"


def test_search_is_bounded_utf8_cursor_resumes_at_record_boundaries_and_reports_gaps():
    s = Service()
    s.sessions = {f"ses_Row{i}": session(f"ses_Row{i}", title=f"資料 {i} " + "é" * 60) for i in range(16)}
    readers = {"omarchy": view.Reader(s.client)}
    query = view.Query(text="資料", host="omarchy")
    report = view.search(readers, query)
    assert report["cursor"]
    with pytest.raises(core.Invalid):
        view.search(readers, replace(query, text="changed"), report["cursor"])
    seen = []
    for _ in range(16):
        assert 0 < len(report["items"]) <= 8 and len(view.encode(report)) <= 4096
        seen.extend(row["session"] for row in report["items"])
        if not report["cursor"]:
            break
        report = view.search(readers, query, report["cursor"])
    assert len(seen) == len(set(seen)) == 16
    s.next_page = "not/a/cursor"
    assert view.search(readers, query)["coverage"] == "unavailable"


def test_excerpts_require_narrow_permission_and_filter_tools_and_private_data():
    s = Service()
    s.sessions[A]["title"] = "password: not_for_export"
    for i, text in enumerate(("fact one", "fact two", "fact three", "secret: not_for_export", "fact" * 129)):
        mid = f"msg_Example{i}"
        s.messages[A, mid] = {"id": mid, "type": "user", "text": text}
    answer = s.answer(A, "x")
    answer["content"][1]["text"] = "fact from final"
    tool = s.answer(A, "x")
    tool.update(finish="tool-calls")
    tool["content"][1]["text"] = "do not export"
    query = view.Query(host="omarchy", session=A, excerpts=True)
    report = view.search({"omarchy": view.Reader(s.client)}, query)
    assert "excerpt" in str(report["gaps"]) and not any("/message" in path for path in s.reads)
    report = view.search({"omarchy": view.Reader(s.client, permit=lambda sid, mid: sid == A)}, query)
    snippets = report["items"][0]["excerpts"]
    assert len(snippets) == 2 and "fact from final" in snippets
    assert all(len(s.encode()) <= 512 for s in snippets)
    assert not any(secret in str(report) for secret in ("not_for_export", "do not export", "hidden", "/private/"))
    with pytest.raises(ValueError):
        view.Query(excerpts=True)


@pytest.mark.parametrize("label", ["cwd=/private/checkout", "see '/private/checkout'", "source=~/private/checkout",
                                   "-I/private/checkout/include", "cd ../private/checkout"])
def test_embedded_local_paths_are_not_titles_or_excerpts(label):
    s = Service()
    s.sessions[A]["title"] = label
    s.messages[A, "msg_Path"] = {"id": "msg_Path", "type": "user", "text": label}
    query = view.Query(host="omarchy", session=A, excerpts=True)
    result = view.search({"omarchy": view.Reader(s.client, permit=lambda *_: True)}, query)
    row, = result["items"]
    assert row["title"] is None and row["excerpts"] == []


@pytest.mark.parametrize("excerpts", [False, True])
def test_empty_read_completing_after_deadline_is_a_coverage_gap(monkeypatch, excerpts):
    service = Service()
    service.sessions = {A: session(A)}
    page = service.client.page
    now = 0

    def delayed(sid=None, *args, **kwargs):
        nonlocal now
        if (sid is not None) == excerpts:
            now = 16
            return [], None
        return page(sid, *args, **kwargs)

    monkeypatch.setattr(view.time, "monotonic", lambda: now)
    monkeypatch.setattr(service.client, "page", delayed)
    query = view.Query(host="omarchy", session=A, excerpts=excerpts)
    report = view.search({"omarchy": view.Reader(service.client, permit=lambda *_: True)}, query)
    assert report["coverage"] != "complete" and report["gaps"]["omarchy"]


def test_archive_opt_in_and_native_pagination_do_not_mix_scopes(monkeypatch):
    s = Service()
    get = s.request

    def pages(method, path, payload=None):
        if "limit=" in path:
            s.sessions = {A: session(A, title="Meet")}
            s.next_page = "next" if "cursor=" not in path else None
            if "cursor=" in path:
                s.sessions = {B: session(B, title="Meet")}
            if "archived=true" in path:
                s.next_page = None
                s.sessions = {ORIGIN: session(ORIGIN, title="Meet", time={"created": 100, "archived": 200})}
        return get(method, path, payload)

    monkeypatch.setattr(s, "request", pages)
    readers = {"omarchy": view.Reader(s.client)}
    query = view.Query(text="Meet", host="omarchy", archived=True)
    page = view.search(readers, query)
    seen = []
    for _ in range(4):
        seen.extend(r["session"] for r in page["items"])
        if page["cursor"] is None:
            break
        assert page["coverage"] == "partial"
        page = view.search(readers, query, page["cursor"])
    assert seen == [A, B, ORIGIN]
    assert page["items"][0]["state"] == "archived"


def test_last_page_cannot_erase_an_unavailable_service():
    client = Service().client
    readers = {"omarchy": view.Reader(client)}
    query = view.Query(archived=True)
    first = view.search(readers, query)
    last = view.search(readers, query, first["cursor"])
    assert last["cursor"] is None and last["coverage"] == "partial"
    assert last["scope"] == ["omarchy", "rhel"] and last["gaps"] == first["gaps"]


def test_split_search_is_bound_to_its_private_grant_selector():
    service = Service()
    service.sessions = {f"ses_Row{i}": session(f"ses_Row{i}") for i in range(12)}
    readers = {"omarchy": view.Reader(service.client)}
    grant = "a" * 64
    args = Namespace(**asdict(view.Query(host="omarchy")), grant=grant, draft_grant=None, cursor=None)
    first = relay_cli.search(args, readers)
    assert first["cursor"] and grant not in str(first)
    args.cursor = json.dumps(first["cursor"])
    last = relay_cli.search(args, readers)
    assert last["coverage"] == "partial" and last["gaps"] == {"omarchy": ["task_context_unavailable"]}
    for args.grant, args.draft_grant in ((None, None), ("b" * 64, None), (None, grant)):
        with pytest.raises(core.Invalid):
            relay_cli.search(args, readers)


def test_linked_task_joins_only_verified_authorities_and_never_exports_local_join_keys():
    target = ic.Target("https://forge.example.invalid", "example/fixture", "refs/heads/main")
    service = Service()
    approval = ic.Approval("1" * 64, target, "b" * 64, service.witness.writer_digest, (ic.Slice("index"),))
    launch = ic.Launch("d" * 64, "2" * 40, "/private/linked", "cycle", "build")
    activation = ic.Activation.from_launch(approval, "index", launch, managed=True)
    git = view.Checkout("/private/linked", target.repository, "main", "task", HEAD, "origin/main", "2" * 40, None,
                        target.origin)
    record = {"cycle_id": "cycle", "context": "docs", "state": "active", "risk": "critical",
              "delivery_intent": "draft_pr", "worktree": {"branch": "task", "base_commit": launch.base_head},
              "initiative_approval": {"launch_digest": launch.launch_digest},
              "initiative": {"initiative_id": "book", "slice_id": "index", "repository": target.repository,
                             "manifest_commit": "a" * 40, "depends_on": ["plan"], "execution_owner": "build"},
              "gates": {"review_integrate": {"result": "pending"}}, "evidence": "private_body"}
    grant = {"initiative_id": "book", "slices": [{"slice_id": "index", "state": "waiting",
             "reason": "await_ci", "next_action": "wait", "required_ci": "pending", "read_outcome": "verified",
             "candidate": {"base": "2" * 40, "head": HEAD}, "last_verified_age_seconds": 4,
             "pull_url": "https://forge.example.invalid/example/fixture/pull/12"}],
             "repair": {"remaining": 0}, "private": "private_body"}
    facts = view.task(10, git, record, activation=activation, grant=grant,
                      claims={"write_set": ["cli.py"], "shared_resources": ["cli"]})
    assert facts["owner"] == activation.session_id and facts["cycle"]["pending"] == "review_integrate"
    assert facts["delivery"]["status"] == "verified" and facts["delivery"]["pr"] == 12
    assert facts["discovery"]["depends_on"] == ["plan"] and facts["execution"]["remaining"] == 0
    assert facts["discovery"]["write_set"] == ["cli.py"]
    assert all(v not in str(facts) for v in ("private_body", launch.checkout, approval.grant_id, "https://"))
    sid = activation.session_id
    worker = session(sid, agent=launch.agent, location={"directory": launch.checkout})
    reader = view.Reader(service.client, tasks={sid: (activation, facts)})
    query = view.Query(host="omarchy", session=sid, archived=True)
    for change in ({}, {"agent": "plan"}, {"parentID": A}, {"fork": A},
                   {"location": {"directory": "/different"}}, {"time": {"created": 100, "archived": 200}}):
        service.sessions = {sid: {**worker, **change}}
        page = view.search({"omarchy": reader}, query)
        match, = page["items"]
        if change:
            assert match["owner"] is None and match["task"] is None
            assert "task_context_unavailable" in page["gaps"]["omarchy"]
        else:
            assert match["owner"] == sid and match["task"] == "index"
        assert launch.checkout not in str(page)
    service.sessions = {A: session(A)}
    for selection in (view.Query(host="omarchy"), view.Query(host="omarchy", session=sid)):
        missing = view.search({"omarchy": reader}, selection)
        assert missing["coverage"] == "partial" and "task_context_unavailable" in missing["gaps"]["omarchy"]
    service.sessions = {sid: worker}
    service.witness = replace(service.witness, writer_digest="d" * 64)
    reader.client = type(service.client)("omarchy", service.witness, service)
    changed = view.search({"omarchy": reader}, query)
    assert changed["items"][0]["owner"] is None and "task_context_unavailable" in changed["gaps"]["omarchy"]
    assert view.task(10, git, record)["owner"] is None
    assert view.task(10, git, None)["cycle"]["status"] == "unknown"
    moved = view.task(10, replace(git, checkout="/different"), record, activation=activation)
    assert moved["owner"] is None and moved["cycle"]["status"] == "conflicting"
    row = grant["slices"][0]
    for outcome, status in (("stale", "stale"), ("untrusted", "unknown"), ("unavailable", "unknown")):
        # A successful read four seconds ago doesn't verify the latest observation.
        row.update(read_outcome=outcome, required_ci="stale" if outcome == "stale" else "unavailable")
        changed = view.task(10, git, record, activation=activation, grant=grant)
        assert changed["delivery"]["status"] == status
    row.update(read_outcome="verified", required_ci="pending")
    grant["slices"][0]["candidate"]["head"] = "0" * 40
    assert view.task(10, git, record, activation=activation, grant=grant)["delivery"]["status"] == "stale"
    grant["initiative_id"] = "other"
    assert view.task(10, git, record, activation=activation, grant=grant)["owner"] is None


@pytest.mark.parametrize("present_on", [None, 0, 1])
def test_inventory_checks_assignment_presence_across_native_pages(monkeypatch, present_on):
    service = Service()
    target = ic.Target("https://forge.example.invalid", "example/fixture", "refs/heads/main")
    approval = ic.Approval("1" * 64, target, "b" * 64, service.witness.writer_digest, (ic.Slice("index"),))
    launch = ic.Launch("d" * 64, "2" * 40, "/private/checkout", "cycle", "build")
    activation = ic.Activation.from_launch(approval, "index", launch, managed=True)
    sid = activation.session_id
    facts = {"owner": sid, "cycle": {"status": "verified"}, "discovery": {"slice": "index"}}
    readers = {"omarchy": view.Reader(service.client, tasks={sid: (activation, facts)})}

    def page(*, cursor, archived):
        index = int(cursor is not None)
        rows = [session(sid)] if present_on == index else [session(A if index else B)]
        return rows, None if index else "next"

    monkeypatch.setattr(service.client, "page", page)
    query = view.Query(host="omarchy", session=sid)
    first = view.search(readers, query)
    assert first["cursor"] and not first["gaps"]
    if present_on is None:
        altered = json.loads(json.dumps(first["cursor"]))
        altered["pages"]["omarchy"]["found"] = "1"
        with pytest.raises(core.Invalid):
            view.search(readers, query, altered)
    last = view.search(readers, query, first["cursor"])
    if present_on is None:
        assert last["coverage"] == "partial" and last["gaps"] == {"omarchy": ["task_context_unavailable"]}
    else:
        assert last["coverage"] == "complete" and not last["gaps"]
        assert [row["owner"] for row in first["items"] + last["items"]] == [sid]
    if present_on == 0:
        # A new writer or a different worker recipe invalidates earlier ownership.
        service.witness = replace(service.witness, writer_digest="c" * 64)
        readers["omarchy"].client = type(service.client)("omarchy", service.witness, service)
        with pytest.raises(core.Invalid, match="relay_search_changed"):
            view.search(readers, query, first["cursor"])
        assert "task_context_unavailable" in view.search(readers, query)["gaps"]["omarchy"]


@pytest.mark.parametrize("draft", [True, False])
def test_managed_task_requires_exact_begin_proof_in_the_selected_journal(enrolled, monkeypatch, draft):
    helper, fixture, request, spec, _, task = enrolled
    if draft:
        runtime = helper.DraftWorkerRuntime(fixture.native_task, request=request)
        _, grant = accept(runtime, spec)
        writer = HeldWriter(batch.journal(runtime.custody, grant, "slice-a"))
        writer.release_locked = True
        monkeypatch.setattr(helper.DraftWorkerRuntime, "worker_writer", lambda self, item: writer)
        batch.build(runtime, grant, lambda: NOW)
        assert writer.release_receipt is not None
        writer.release_receipt = replace(writer.release_receipt, delivered=True)
        assert batch.build(runtime, grant, lambda: NOW)["slice-a"]["state"] == "dispatched"
    else:
        # The shared enrollment fixture stubs native identity. Use the real
        # installed writer and recipe composition for this integration test.
        bind = relay_cli.service.bind_recipe

        def installed_binding(recipe, native):
            runtime = helper.ManagedInitiativeRuntime(task)
            witness = replace(Service().witness, writer_digest=runtime.running_identities()[1])
            writer = runtime.writer_qualification(recipe, witness)
            return bind(recipe, {**native, "writer_digest": writer.writer_digest})

        monkeypatch.setattr(relay_cli.service, "bind_recipe", installed_binding)
        runtime, grant, writer = managed_publication(helper, fixture, spec, task, monkeypatch)
        manager, _ = helper.initiative_managed_service(task)
        manager.protected_tick = None
        assert manager.resume(grant).state == "dispatched"

    record = helper.load(task, bindings=False)[1]
    activation, = writer.created
    checkout = replace(helper.relay_checkout(task, record), repository=activation.target.repository,
                       origin=activation.target.origin)
    custody = runtime.custody
    approval = record["initiative_approval"]
    proof = custody.read("initiative_begin", approval["authorization_digest"])

    def project(authorization):
        selected = {**record, "initiative_approval": {**approval, "authorization_digest": authorization}}
        return relay_cli.project(checkout, selected, custody, grant, helper.now, draft=draft)

    history = writer.store.history(activation.activation_id)
    result, binding = project(approval["authorization_digest"])
    assert binding == activation
    assert result["owner"] == activation.session_id and result["execution"]["status"] == "verified"
    assert grant not in str(result) and str(task) not in str(result)
    if draft:
        assert result["discovery"]["write_set"] == spec["slice-a"]["write_set"]
    inventory = Service()
    sid = activation.session_id
    inventory.sessions = {sid: session(sid, agent=activation.launch.agent, location={"directory": str(task)})}
    connection = {"endpoint": inventory.witness.origin, "pid": inventory.witness.pid,
                  "version": inventory.witness.version, "environment": {"OPENCODE_PASSWORD": "fixture"}}
    with monkeypatch.context() as local:
        local.setattr(relay_cli.platform, "freedesktop_os_release", lambda: {"ID": "omarchy"})
        local.setattr(relay_cli.runpy, "run_path", lambda _: {"_opencode_service": lambda _: connection})
        local.setattr(wire.LoopbackTransport, "request", lambda _, *args: inventory.request(*args))
        args = Namespace(**asdict(view.Query(host="omarchy", session=sid)), cursor=None,
                         grant=None if draft else grant, draft_grant=grant if draft else None)
        page = relay_cli.search(args, assignment=(binding, result), custody=custody)
        assert page["coverage"] == "complete" and page["items"][0]["owner"] == sid
        assert grant not in str(page) and not inventory.posts
    for field in ("session_digest", "grant_digest", "activation_digest", "launch_digest", "cycle_id"):
        changed = {**proof, field: "other" if field == "cycle_id" else "a" * 64}
        report, binding = project(custody.write("initiative_begin", changed))
        assert binding is None
        assert report["owner"] is None and report["execution"]["status"] == "conflicting", field
    assert writer.store.history(activation.activation_id) == history


def test_cli_read_only_task_outside_of_a_cycle_and_missing_status(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    subprocess.run(["git", "-c", "user.email=test@example.invalid", "-c", "user.name=test", "commit",
                    "--quiet", "--allow-empty", "-m", "fixture"], cwd=tmp_path, check=True)
    cli = [sys.executable, "-IB", str(ROOT / "dot_local/bin/executable_dbsctrctl"), "session-relay"]
    result = subprocess.run([*cli, "task"], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["git"]["branch"] == "main" and report["cycle"]["status"] == "unknown"
    assert str(tmp_path) not in result.stdout
    assert subprocess.run([*cli, "status", "e" * 64], cwd=tmp_path, capture_output=True).returncode != 0
    assert not (tmp_path / ".git/dbsctr").exists()


@pytest.mark.parametrize(
    ("layout", "reason"),
    [
        ("source", "relay_send_text"),
        ("installed", "relay_send_text"),
        ("missing-owner", "integration_owner_unavailable"),
    ],
)
def test_cli_send_loads_managed_owner_before_validating_input(tmp_path, layout, reason):
    home = tmp_path / "home"
    home.mkdir()
    package_root = ROOT / "private_dot_config/dotfiles-ai"
    launcher = ROOT / "dot_local/bin/executable_dbsctrctl"
    if layout != "source":
        launcher = home / ".local/bin/dbsctrctl"
        launcher.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "dot_local/bin/executable_dbsctrctl", launcher)
        core_dir = home / ".local/share/dotfiles-ai"
        core_dir.mkdir(parents=True)
        shutil.copyfile(ROOT / "dot_local/share/dotfiles-ai/dbsctrctl_core.py", core_dir / "dbsctrctl_core.py")
        if layout == "installed":
            shutil.copytree(
                package_root / "integration_coordinator",
                home / ".config/dotfiles-ai/integration_coordinator",
                ignore=shutil.ignore_patterns("__pycache__"),
            )

    env = {**os.environ, "HOME": str(home)}
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, "-IB", str(launcher), "session-relay", "send",
         "--to", A, "--request", "fixture", "--purpose", "test"],
        cwd=tmp_path, env=env, input="", capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == f"dbsctrctl: session relay send unavailable: {reason}\n"


def test_cli_send_preserves_structured_refusal(monkeypatch):
    helper = runpy.run_path(str(ROOT / "dot_local/bin/executable_dbsctrctl"))

    def send(_args):
        raise relay_cli.Refused("relay_project_mismatch", {"session": A})

    monkeypatch.setattr(relay_cli, "send", send)
    with pytest.raises(RuntimeError) as refused:
        helper["command_session_relay"](Namespace(relay_action="send"))
    assert str(refused.value) == f'session relay send refused: relay_project_mismatch {{"session": "{A}"}}'
