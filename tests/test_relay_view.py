"""Projection boundaries: service-local filtering and independently sourced task facts."""
from argparse import Namespace
import base64
from contextlib import closing, contextmanager
from dataclasses import asdict, replace
import hashlib
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
from types import SimpleNamespace
from typing import cast

import pytest

from test_session_relay import A, B, HEAD, ORIGIN, ROOT, Policy, Service, core, ic, session, wire
from test_session_relay import REMOTE_ROLE, WORKSTATION_ROLE, managed_relay_host, managed_relay_platform, write_relay_role
from test_draft_batch_enroll import NOW, HeldWriter, accept, batch, enrolled, launch, managed_publication
from integration_coordinator import relay_cli, relay_view as view
from integration_coordinator import github, initiative_authority, initiative_ci, initiative_service
from integration_coordinator import lifecycle, runtime, session_relay
from integration_coordinator.initiative_evidence import Evidence
from test_initiative_status import NOW as VIEW_NOW, POLICY, approved, digest, oid
from test_integration_runtime import admission, delivered_state, handle, preparing, qualified, requested
from test_integration_initiative_github import TreeStore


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


@pytest.mark.parametrize("configured", [True, False], ids=["archarm", "unconfigured"])
def test_managed_relay_search_requires_current_role(managed_relay_host, configured):
    host = managed_relay_host
    if configured:
        write_relay_role(host.role, WORKSTATION_ROLE)
    else:
        host.release.write_text("ID=omarchy\n")
    args = Namespace(**asdict(view.Query()), grant=None, draft_grant=None, cursor=None)
    page = relay_cli.search(args)
    if configured:
        assert page["coverage"] == "partial" and page["gaps"] == {"rhel": ["service_unavailable"]}
        assert {item["host"] for item in page["items"]} == {"omarchy"}
        assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    else:
        assert page["coverage"] == "unavailable" and page["items"] == []
        assert page["gaps"] == {"omarchy": ["service_unavailable"], "rhel": ["service_unavailable"]}
        assert host.lookups == host.inventory.reads == []
    assert host.inventory.posts == []


@pytest.mark.parametrize(("role_text", "release", "machine", "requested"), [
    (WORKSTATION_ROLE, "ID=archarm\n", "aarch64", "rhel"),
    (REMOTE_ROLE, "ID=rhel\nVERSION_ID=10.2\n", "x86_64", "omarchy"),
])
def test_managed_relay_other_host_skips_service(managed_relay_host, role_text, release, machine, requested):
    host = managed_relay_host
    write_relay_role(host.role, role_text)
    host.release.write_text(release)
    host.kernel.machine = machine
    args = Namespace(**asdict(view.Query(host=requested)), grant=None, draft_grant=None, cursor=None)
    page = relay_cli.search(args)
    assert page["scope"] == [requested] and page["coverage"] == "unavailable" and page["items"] == []
    assert page["gaps"] == {requested: ["service_unavailable"]}
    assert host.lookups == host.transports == host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("change", ["new-role", "same-role", "os-release", "service-open", "missing-service",
                                   "changed-and-missing"])
def test_managed_relay_search_discards_changed_evidence(managed_relay_host, change):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    host.release.write_text("ID=omarchy\n")

    def replace_role(contents):
        replacement = host.role.with_suffix(".new")
        write_relay_role(replacement, contents)
        replacement.replace(host.role)

    if change == "new-role":
        def switch_host():
            replace_role(REMOTE_ROLE)
            host.release.write_text("ID=rhel\nVERSION_ID=10\n")
            host.kernel.machine = "x86_64"

        host.before_writer = switch_host
    elif change == "same-role":
        host.before_writer = lambda: replace_role(WORKSTATION_ROLE)
    elif change == "os-release":
        host.before_writer = lambda: host.release.write_text("ID=archarm\n")
    elif change in ("service-open", "changed-and-missing"):
        host.on_connection = lambda: replace_role(REMOTE_ROLE)
    if change in ("missing-service", "changed-and-missing"):
        host.connection_error = OSError("private service failure")

    args = Namespace(**asdict(view.Query()), grant=None, draft_grant=None, cursor=None)
    page = relay_cli.search(args)
    assert page["coverage"] == "unavailable" and page["items"] == []
    assert page["gaps"] == {"omarchy": ["service_unavailable"], "rhel": ["service_unavailable"]}
    expected = ["service", "credential"] if change in ("service-open", "missing-service", "changed-and-missing") else []
    assert [kind for kind, _ in host.lookups] == expected
    assert host.transports == host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("change", ["os-sample", "service-witness"])
def test_managed_relay_search_reports_new_reader_refusal(managed_relay_host, monkeypatch, change):
    host = managed_relay_host
    write_relay_role(host.role, REMOTE_ROLE)
    host.release.write_text('ID=rhel\nVERSION_ID="10.2"\n')
    host.kernel.machine = "x86_64"
    if change == "os-sample":
        read_release = relay_cli._current_os_release

        def os_read():
            evidence = read_release()
            if host.lookups:
                write_relay_role(host.role, WORKSTATION_ROLE)
            return evidence

        monkeypatch.setattr(relay_cli, "_current_os_release", os_read)
    else:
        host.on_qualification = lambda: replace(host.inventory.witness, version="2.6.0")

    args = Namespace(**asdict(view.Query(host="rhel")), grant=None, draft_grant=None, cursor=None)
    page = relay_cli.search(args)
    assert page["coverage"] == "unavailable" and page["items"] == []
    assert page["gaps"] == {"rhel": ["service_unavailable"]}
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert len(host.transports) == int(change == "service-witness")
    assert host.inventory.reads == host.inventory.posts == []


@pytest.mark.parametrize("mismatch", [None, "pid", "version"])
def test_managed_relay_search_qualifies_loopback_with_get(managed_relay_host, monkeypatch, mismatch):
    host = managed_relay_host
    write_relay_role(host.role, WORKSTATION_ROLE)
    witness = host.inventory.witness
    info = {"pid": witness.pid, "version": witness.version}
    if mismatch == "pid":
        info["pid"] = witness.pid + 1
    elif mismatch == "version":
        info["version"] = "2.6.0"
    requests = []

    def request(_, method, path, payload=None):
        requests.append((method, path, payload))
        assert method == "GET" and payload is None
        if path == "/api/info":
            return wire.Response(200, info)
        return host.inventory.request(method, path, payload)

    monkeypatch.setattr(wire, "LoopbackTransport", host.loopback_transport)
    monkeypatch.setattr(wire.LoopbackTransport, "request", request)
    args = Namespace(**asdict(view.Query(host="omarchy")), grant=None, draft_grant=None, cursor=None)
    page = relay_cli.search(args)
    assert requests[0] == ("GET", "/api/info", None)
    if mismatch is None:
        assert page["coverage"] == "complete"
        assert {item["host"] for item in page["items"]} == {"omarchy"}
        assert host.inventory.reads
    else:
        assert page["coverage"] == "unavailable" and page["items"] == []
        assert page["gaps"] == {"omarchy": ["service_unavailable"]}
        assert requests == [("GET", "/api/info", None)]
        assert host.inventory.reads == []
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert host.inventory.posts == []


@pytest.mark.parametrize("binding", ["verified", "conflicting", "missing-custody", "draft-only"])
def test_managed_relay_search_retains_assignment_checks(managed_relay_host, monkeypatch, binding):
    host = managed_relay_host
    write_relay_role(host.role, REMOTE_ROLE)
    host.release.write_text('ID=rhel\nVERSION_ID="10.2"\n')
    host.kernel.machine = "x86_64"
    target = ic.Target("https://forge.example.invalid", "example/fixture", "refs/heads/main")
    approved_writer = host.inventory.witness.writer_digest
    if binding == "conflicting":
        approved_writer = "b" * 64
    approval = ic.Approval("1" * 64, target, "b" * 64, approved_writer, (ic.Slice("index"),))
    launch = ic.Launch("d" * 64, "2" * 40, "/private/checkout", "cycle", "build")
    activation = ic.Activation.from_launch(approval, "index", launch, managed=True)
    sid = activation.session_id
    host.inventory.sessions = {sid: session(sid)}
    facts = {"owner": sid, "cycle": {"status": "verified"}, "discovery": {"slice": "index"}}
    lookups = []
    recipe = object()
    custody = cast(lifecycle.Custody, object()) if binding != "missing-custody" else None

    def read_recipe(selected):
        assert selected is custody
        lookups.append("recipe")
        return recipe

    def bind_recipe(selected, writer):
        assert selected is recipe and writer == host.inventory.witness.writer_digest
        lookups.append("bind")
        return writer

    def retained_graph(selected, grant):
        assert selected is custody and grant == "a" * 64
        lookups.append("graph")
        return {"enrollment": "draft_only"}

    monkeypatch.setattr(relay_cli.service, "read_recipe", read_recipe)
    monkeypatch.setattr(relay_cli.service, "recipe_writer_digest", bind_recipe)
    monkeypatch.setattr(relay_cli.draft_worker_batch, "read_retained_graph", retained_graph)
    draft = binding == "draft-only"
    args = Namespace(**asdict(view.Query(host="rhel", session=sid)), cursor=None,
                     grant=None if draft else "a" * 64, draft_grant="a" * 64 if draft else None)
    page = relay_cli.search(args, assignment=(activation, facts), custody=custody)
    assert page["items"][0]["host"] == "rhel"
    if binding in ("verified", "draft-only"):
        assert page["coverage"] == "complete" and page["items"][0]["owner"] == sid
    else:
        assert page["gaps"] == {"rhel": ["task_context_unavailable"]} and page["items"][0]["owner"] is None
    assert lookups == (["graph"] if draft else [] if custody is None else ["recipe", "bind"])
    assert [kind for kind, _ in host.lookups] == ["service", "credential"]
    assert host.inventory.posts == []


def test_split_search_is_bound_to_its_private_grant_selector(monkeypatch):
    service = Service()
    service.sessions = {f"ses_Row{i}": session(f"ses_Row{i}") for i in range(12)}
    readers = {"omarchy": view.Reader(service.client)}
    grant = "a" * 64

    def unexpected_discovery():
        pytest.fail("injected readers must bypass local discovery")

    monkeypatch.setattr(relay_cli, "_local_host", unexpected_discovery)
    args = Namespace(**asdict(view.Query(host="omarchy")), grant=grant, draft_grant=None, cursor=None)
    first = relay_cli.search(args, readers)
    assert first["cursor"] and grant not in str(first)
    args.cursor = json.dumps(first["cursor"])
    last = relay_cli.search(args, readers)
    assert last["coverage"] == "partial" and last["gaps"] == {"omarchy": ["task_context_unavailable"]}
    for args.grant, args.draft_grant in ((None, None), ("b" * 64, None), (None, grant)):
        with pytest.raises(core.Invalid):
            relay_cli.search(args, readers)
    assert service.posts == []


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
def test_managed_task_requires_exact_begin_proof_in_the_selected_journal(enrolled, monkeypatch, tmp_path, draft):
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
        _, role, release, _ = managed_relay_platform(local, tmp_path)
        write_relay_role(role, WORKSTATION_ROLE)
        release.write_text("ID=omarchy\n")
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


@pytest.fixture
def swarm_read(tmp_path, approved, request):
    proposal, scope = approved
    origin, worker = Service(), Service("rhel")
    worker.witness = replace(worker.witness, pid=173)
    worker.client = type(worker.client)("rhel", worker.witness, worker)
    ledger = preparing(2)
    branch = getattr(request, "param", ledger.target.default_branch)
    ledger = replace(ledger, target=replace(ledger.target, default_branch=branch))
    repository = {"provider": "github", "origin": "https://github.com", "repository": ledger.target.repository}
    for member in scope["slices"].values():
        member["repository"] = repository
    selected_policy = swarm_policy(ledger)
    binding = {**proposal["binding"], "repository": repository, "root_oid": ledger.target.root_oid,
               "target_ref": runtime.full_ref(branch),
               "policy_digest": selected_policy["policy_digest"], "enrollment_digest": selected_policy["enrollment_digest"],
               "writer_digest": worker.witness.writer_digest}
    proposal = initiative_authority.grant_proposal(
        scope, binding=binding, operator_id="private-operator", approved_at="2026-01-01T00:00:00Z",
        expires_at="2026-01-03T00:00:00Z", allowed_operations=("launch", "admit", "merge"), repair_limit=0,
    )
    custody = lifecycle.Custody(tmp_path)
    custody.write("initiative_snapshot", scope)
    grant = custody.write("initiative_grant", proposal)
    journal = initiative_service.open_execution(custody, create=True)
    Evidence(journal).initialize()
    target = ic.Target(repository["origin"], repository["repository"], lifecycle.text(binding["target_ref"]))
    approval = ic.Approval(grant, target, lifecycle.text(binding["controller_digest"]), worker.witness.writer_digest,
                           tuple(ic.Slice(key) for key in scope["selected"]))
    plans = {}
    with journal._connect(write=True) as db:
        session_relay._initialize(db)
        for key, ticket_number in (("first", 1), ("separate", 2)):
            launch = ic.Launch(digest(9), oid(3), "/private/checkout", f"cycle-{key}", "build")
            activation = ic.Activation.from_launch(approval, key, launch, managed=True)
            worker.sessions[activation.session_id] = session(activation.session_id)
            plan = session_relay.Plan(
                1, origin.client.route(ORIGIN), "msg_OriginTurn", key, launch.base_head, "assignment",
                (worker.client.route(activation.session_id),), "Review", "Return status", "Closed scope",
                digest(77), 1, core.MAX_INTEGER, activation.activation_id,
            )
            plans[key] = plan
            ticket = ledger.ticket(handle(ticket_number))
            assert ticket.admission_digest is not None
            admission = ic.Admission(activation.activation_id, target, ticket.handle,
                                     ticket.obligation_handle, ticket.admission_digest)
            db.execute("INSERT INTO activation VALUES (?,?,?,?,?,'admitted',?,NULL,NULL)",
                       (activation.activation_id, ic._target_key(target), grant, key,
                        lifecycle.canonical(asdict(activation)), lifecycle.canonical(asdict(admission))))
            db.execute("INSERT INTO relay_exchange(id,scope,plan) VALUES (?,?,?)",
                       (plan.key, plan.digest, lifecycle.canonical(asdict(plan))))
            for n, route in enumerate((plan.origin, *plan.recipients)):
                db.execute("""INSERT INTO relay_send(request,exchange_id,ordinal,message,state,prompt)
                              VALUES (?,?,?,?,?,?)""",
                           (plan.request(route), plan.key, n, activation.message_id if n else f"msg_{key}",
                            "consumed" if n else "pending", b""))
            db.execute("INSERT INTO initiative_progress VALUES (?,?,?,'blocked','initiative_repair_unapproved')",
                       (grant, key, activation.activation_id))
        db.execute("INSERT INTO initiative_dependency VALUES (?,'historical',1)", (grant,))
    origin.reads.clear()
    worker.reads.clear()
    return custody, grant, journal, binding, ledger, plans, origin, worker


def swarm_policy(ledger):
    nested = {"schema_version": 1, "protocol_version": 2, "enabled": True, "control_ref": "refs/heads/control",
              "target_ref": f"refs/heads/{ledger.target.default_branch}", "policy_digest": ledger.target.policy_digest,
              "remote_repository": ledger.target.repository}
    delivery = {"schema_version": 2, "enabled": True, "coordinator": nested}
    return {"delivery": delivery, "coordinator": nested, "policy_digest": digest(600),
            "enrollment_digest": hashlib.sha256(core._canonical(delivery)).hexdigest()}


class SwarmControl:
    def __init__(self, ledger):
        self.ledger = ledger
        target = ledger.target
        self.enrollment = github.Enrollment(target.repository, 123, target.default_branch, "control",
                                            target.root_oid, target.policy_digest, enabled=True)
        self.tip = HEAD
        self.requests = []
        self.proofs = []
        self.turn = None
        self.tree = TreeStore()

    def source(self, selected, history=None):
        records = {"integration/v2/target.json": runtime.encode(self.ledger.target)}
        for directory, items in (("tickets", self.ledger.tickets), ("obligations", self.ledger.obligations)):
            records.update({f"integration/v2/{directory}/{item.handle}.json": runtime.encode(item) for item in items})
        records.update({f"integration/v2/archive/tickets/{item.ticket.handle}.json": runtime.encode(item)
                        for item in self.ledger.archives})
        records.update(history or {})
        if self.turn is not None:
            records[f"integration/v2/turns/{handle(1)}.json"] = self.turn
        root = self.ledger.target.root_oid
        self.tree.commit(root, (), {})
        self.tree.commit(HEAD, (root,), records)
        return view.ControlSource(lambda deadline: selected, self.enrollment, self.get, self.excludes_root)

    def get(self, path, *, deadline, timeout):
        assert 0 < timeout <= 2 and timeout <= deadline - view.time.monotonic() + 0.01
        self.requests.append(path)
        prefix = f"repos/{self.enrollment.repository}/git/"
        assert path.startswith(prefix)
        resource, value = path.removeprefix(prefix).split("/", 1)
        if resource == "ref":
            return {"ref": f"refs/{value}",
                    "object": {"type": "commit", "sha": self.tip if value == "heads/control" else oid(1)}}
        if resource == "commits":
            return self.tree.commits[value]
        if resource == "trees":
            return {"sha": value, "truncated": False, "tree": self.tree.trees[value]}
        assert resource == "blobs"
        blob = self.tree.blobs[value]
        return {"sha": value, "size": len(blob), "encoding": "base64", "content": base64.b64encode(blob).decode()}

    def excludes_root(self, root, head, *, deadline, timeout):
        assert root == self.ledger.target.root_oid and head in (HEAD, oid(1))
        assert 0 < timeout <= 2 and timeout <= deadline - view.time.monotonic() + 0.01
        self.proofs.append((root, head))
        return head != HEAD


class SwarmRoutes:
    def __init__(self, service):
        self.service = service

    def qualification(self, *, deadline, timeout):
        assert 0 < timeout <= 2 and timeout <= deadline - view.time.monotonic() + 0.01
        return self.service.qualification()

    def get(self, path, *, deadline, timeout):
        assert 0 < timeout <= 2 and timeout <= deadline - view.time.monotonic() + 0.01
        return self.service.request("GET", path)


def swarm_page(fixture, *, clock=lambda: VIEW_NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), control=None, cursor=None, routes=None):
    custody, grant, _, _, ledger, _, origin, worker = fixture
    sources = {s.client.host: SwarmRoutes(s) for s in (origin, worker)} if routes is None else routes
    readers = {s.client.host: view.Reader(s.client, route_source=sources.get(s.client.host)) for s in (origin, worker)}
    return view.read_initiative(readers, custody, grant, clock=clock, cursor=cursor,
                                control=control.source(swarm_policy(ledger)) if isinstance(control, SwarmControl) else control)


def test_swarm_view_groups_current_members_and_keeps_offline_owner(swarm_read):
    _, grant, journal, _, _, plans, origin, worker = swarm_read
    before = journal.path.read_bytes()
    result = swarm_page(swarm_read)
    assert result["selected_total"] == sum(result["state_counts"].values()) == 3
    assert result["repair_remaining"] == 0
    assert result["queue"] is None
    decision, = [item for item in result["decisions"] if item["reason"] == "repair_unapproved"]
    assert decision["owner"] == {"host": "omarchy", "session": ORIGIN, "status": "verified"}
    assert decision["members"] == ["first", "separate"]
    assert decision["member_total"] == 2
    assert decision["reason"] == "repair_unapproved" and decision["next_action"] == "review_repair_authority"
    assert decision["evidence"] and decision["missing_proof"]
    worker.disconnected.add(plans["first"].recipients[0].session)
    origin.disconnected.add(ORIGIN)
    offline = swarm_page(swarm_read)
    decision, = [item for item in offline["decisions"] if item["reason"] == "repair_unapproved"]
    assert decision["owner"] == {"host": "omarchy", "session": None, "status": "unavailable"}
    assert offline["coverage"] == "partial"
    public = view.encode(offline)
    assert all(value.encode() not in public for value in (grant, "/private/checkout", "private-operator",
                                                         plans["first"].key, plans["first"].activation))
    assert journal.path.read_bytes() == before and not origin.posts and not worker.posts


def test_swarm_view_wrong_recipient_and_other_service_do_not_bind(swarm_read):
    _, _, _, _, _, plans, origin, worker = swarm_read
    assigned = plans["first"].recipients[0]
    origin.sessions[assigned.session] = worker.sessions[assigned.session]
    worker.sessions[assigned.session] = session(B)
    result = swarm_page(swarm_read)
    rows = {row["slice"]: row for row in result["items"]}
    assert rows["first"]["worker"] is None
    assert rows["separate"]["worker"]["host"] == "rhel"
    assert f"/api/session/{assigned.session}" not in origin.reads
    worker.witness = replace(worker.witness, pid=174)
    worker.client = type(worker.client)("rhel", worker.witness, worker)
    worker.sessions[assigned.session] = session(assigned.session)
    worker.reads.clear()
    assert all(row["worker"] is None for row in swarm_page(swarm_read)["items"])
    assert not worker.reads
    assert not origin.posts and not worker.posts


def test_swarm_view_native_verification_requires_bounded_get_and_requalifies(swarm_read, monkeypatch):
    _, _, _, _, _, plans, origin, worker = swarm_read
    sid = plans["first"].recipients[0].session
    assert swarm_page(swarm_read, routes={})["items"][0]["worker"] is None
    assert not origin.reads and not worker.reads
    elapsed = 0.0
    monkeypatch.setattr(view, "time", SimpleNamespace(monotonic=lambda: elapsed))
    calls = []

    class Routes(SwarmRoutes):
        def qualification(self, *, deadline, timeout):
            nonlocal elapsed
            calls.append(("qualification", deadline, timeout))
            if len(calls) == 1:
                elapsed = 13.5
                return self.service.qualification()
            return replace(self.service.witness, pid=175)

        def get(self, path, *, deadline, timeout):
            nonlocal elapsed
            calls.append((path, deadline, timeout))
            result = super().get(path, deadline=deadline, timeout=timeout)
            elapsed = 14.5
            return result

    routes = {"rhel": Routes(worker)}
    assert swarm_page(swarm_read, routes=routes)["items"][0]["worker"] is None
    assert calls[:3] == [("qualification", 15, 2), (f"/api/session/{sid}", 15, 1.5), ("qualification", 15, 0.5)]
    assert not origin.posts and not worker.posts

    class SlowRoutes(Routes):
        def get(self, path, *, deadline, timeout):
            nonlocal elapsed
            result = super().get(path, deadline=deadline, timeout=timeout)
            elapsed = deadline
            return result

    elapsed = 0.0
    calls.clear()
    with pytest.raises(core.Unavailable, match="relay_deadline"):
        swarm_page(swarm_read, routes={"rhel": SlowRoutes(worker)})
    assert calls == [("qualification", 15, 2), (f"/api/session/{sid}", 15, 1.5)]


def test_swarm_view_withholds_join_after_operator_stop(swarm_read, monkeypatch):
    _, _, journal, _, _, plans, origin, worker = swarm_read
    original = worker.request
    with journal._connect(write=True) as db:
        db.execute("UPDATE activation SET state='dispatch_claimed', admission=NULL WHERE id=?",
                   (plans["first"].activation,))
        db.execute("DELETE FROM relay_send WHERE exchange_id=?", (plans["first"].key,))
        db.execute("DELETE FROM relay_exchange WHERE id=?", (plans["first"].key,))

    def stop(method, path, payload=None):
        assert method == "GET"
        with journal._connect(write=True) as db:
            db.execute("""UPDATE activation SET state='stopped', admission=NULL,
                          reason='initiative_execution_cancelled' WHERE id=?""", (plans["first"].activation,))
        monkeypatch.setattr(worker, "request", original)
        return original(method, path, payload)

    monkeypatch.setattr(worker, "request", stop)
    with pytest.raises(core.Conflict, match="swarm_snapshot_changed"):
        swarm_page(swarm_read)
    result = swarm_page(swarm_read)
    assert result["state_counts"]["cancelled"] == 1 and result["delivered_total"] == 0
    decision, = [item for item in result["decisions"] if item["reason"] == "repair_unapproved"]
    assert decision["members"] == ["separate"]
    assert not origin.posts and not worker.posts


def test_swarm_view_pins_control_and_preserves_queue_when_turn_is_missing(swarm_read):
    _, _, _, _, ledger, _, _, _ = swarm_read
    control = SwarmControl(runtime.claim_exclusion(ledger, digest(99), ledger.target.repository,
                                                  ("refs/heads/excluded",)))
    report = swarm_page(swarm_read, control=control)
    assert "turn_unobserved" in report["gaps"]
    assert report["queue"]["waiting"] == 1 and report["queue"]["generation"] == ledger.target.generation
    assert report["queue"]["owner"] is None
    rows = {row["slice"]: row for row in report["items"]}
    assert rows["separate"]["queue_position"] == 1
    assert rows["first"]["turn"] is None and rows["first"]["completion"]["state"] == "unobserved"
    ticket = ledger.ticket(handle(1))
    control.turn = runtime.encode(runtime.begin_tracked_turn(
        ticket.handle, ticket.generation, digest(99), "refs/heads/task", "refs/heads/main",
        ticket.current_head, oid(900), now=10,
    ))
    running = swarm_page(swarm_read, control=control)["items"][0]["turn"]
    assert running["state"] == "refreshing" and running["run_id"] is None and running["merge"] is None
    path = "repos/example/repo/git/blobs/" + hashlib.sha1(control.turn).hexdigest()
    source = control.source(swarm_policy(ledger))

    def lose_turn(resource, *, deadline, timeout):
        if resource == path:
            raise TimeoutError
        return control.get(resource, deadline=deadline, timeout=timeout)

    partial = swarm_page(swarm_read, control=replace(source, get=lose_turn))
    assert partial["queue"] == report["queue"] and partial["exclusions"] == report["exclusions"]
    assert [row["ref"] for row in partial["exclusions"]] == ["refs/heads/excluded"]
    assert "turn_unobserved" in partial["gaps"] and partial["items"][0]["turn"] is None

    def move(resource, *, deadline, timeout):
        if resource == path:
            control.tip = oid(777)
        return control.get(resource, deadline=deadline, timeout=timeout)

    with pytest.raises(core.Conflict, match="swarm_control_changed"):
        swarm_page(swarm_read, control=replace(source, get=move))


def test_swarm_view_restart_terminal_and_late_replayed_notices_have_zero_effects(swarm_read, monkeypatch):
    _, _, journal, _, _, plans, origin, worker = swarm_read
    plan = plans["first"]
    request = plan.request(plan.recipients[0])
    terminal_clock = lambda: "2026-01-04T00:00:00Z"
    before_notices = swarm_page(swarm_read, clock=terminal_clock)
    with journal._connect(write=True) as db:
        for sequence, accepted, late in ((3, 0, 0), (1, 0, 0), (3, 0, 1), (4, 1, 1)):
            answer = session_relay.Answer(1, request, plan.revision, sequence, "blocker", "Fixture notice", digest(70))
            db.execute("INSERT INTO relay_answer VALUES (?,?,?, 'blocker', ?,?,?, NULL)",
                       (request, f"msg_Notice{accepted}{sequence}{late}", sequence,
                        lifecycle.canonical(asdict(answer)), accepted, late))
    before = journal.path.read_bytes()
    saved = [{"id": "saved_Fixture", "action": "shell", "resource": "dbsctrctl *"}]

    def unexpected(*args, **kwargs):
        pytest.fail("read attempted an effect")

    monkeypatch.setattr(relay_cli, "_home_record", unexpected)
    monkeypatch.setattr(relay_cli, "_forget_dispatch_allows", unexpected)
    monkeypatch.setattr(session_relay.Relay, "step", unexpected)
    monkeypatch.setattr(ic.InitiativeController, "advance", unexpected)
    monkeypatch.setattr(wire.OpenCodeWriter, "create_session", unexpected)
    monkeypatch.setattr(ic.ExecutionStore, "_append", unexpected)
    connect = ic.ExecutionStore._connect

    def read_only(store, *, write=False, timeout=5):
        assert not write
        return connect(store, timeout=timeout)

    monkeypatch.setattr(ic.ExecutionStore, "_connect", read_only)
    request = origin.request
    permission_reads = []

    def origin_with_remembered_permission(method, path, payload=None):
        assert method == "GET"
        if "permission" in path:
            permission_reads.append(path)
            return wire.Response(200, {"data": saved})
        return request(method, path, payload)

    monkeypatch.setattr(origin, "request", origin_with_remembered_permission)
    first = swarm_page(swarm_read, clock=terminal_clock)
    decision, = [item for item in first["decisions"] if item["reason"] == "grant_expired"]
    assert first == swarm_page(swarm_read, clock=terminal_clock)
    assert first["generation"] != before_notices["generation"]
    assert {**first, "generation": before_notices["generation"]} == before_notices
    assert decision["members"] == ["first", "separate"]
    assert journal.path.read_bytes() == before and not origin.posts and not worker.posts
    assert not permission_reads


def test_swarm_view_pages_full_ref_domains_and_rejects_a_stale_cursor(swarm_read):
    _, _, _, _, ledger, _, origin, _ = swarm_read
    refs = tuple(f"refs/heads/feature-{n:02}" for n in range(12))
    owner = digest(9999)
    control = SwarmControl(runtime.claim_exclusion(ledger, owner, ledger.target.repository, refs))
    first = page = swarm_page(swarm_read, control=control)
    assert first["cursor"]
    observed = []
    while True:
        assert len(view.encode(page)) <= 4096 and page["selected_total"] == 3
        assert owner not in str(page)
        observed.extend(row["ref"] for row in page["exclusions"])
        if page["cursor"] is None:
            break
        page = swarm_page(swarm_read, control=control, cursor=page["cursor"])
    assert observed == list(refs)
    origin.disconnected.add(ORIGIN)
    with pytest.raises(core.Conflict, match="relay_status_snapshot_changed"):
        swarm_page(swarm_read, control=control, cursor=first["cursor"])


def test_swarm_view_check_attempt_is_bound_to_the_pinned_candidate(swarm_read):
    _, _, journal, _, _, plans, _, _ = swarm_read
    control = SwarmControl(qualified(2))
    ticket = control.ledger.ticket(handle(1))
    assert ticket.candidate is not None
    candidate = initiative_ci.Candidate.exact(ticket.candidate)
    initial = initiative_ci.Observation(candidate, "running", "fixture_running", int(VIEW_NOW.timestamp()) - 5,
                                        check="Tests / linux", run_id=21, attempt=2)

    def retain(observation):
        telemetry = initiative_ci.advance(None, observation, POLICY)
        with journal._connect(write=True) as db:
            db.execute("INSERT OR REPLACE INTO initiative_ci VALUES (?,?)",
                       (plans["first"].activation, lifecycle.canonical(asdict(telemetry))))

    with journal._connect(write=True) as db:
        db.execute("DELETE FROM initiative_progress WHERE slice_id='first'")
    retain(initial)
    first = swarm_page(swarm_read, control=control)["items"][0]
    assert first["ci"]["rerun"] is True and first["ci"]["attempt"] == 2 and first["ci"]["reuse"] is None
    assert first["ci"]["observed_at"] == initial.read_at
    retain(replace(initial, state="failed", failure_digest=digest(66)))
    assert swarm_page(swarm_read, control=control)["items"][0]["reason"] == "repair_limit_used"
    advanced = runtime.invalidate(control.ledger, ticket.handle, ticket.generation, oid(899), digest(7))
    turnover = swarm_page(swarm_read, control=SwarmControl(advanced))
    assert turnover["queue"]["generation"] == advanced.target.generation
    item = turnover["items"][0]
    assert (item["ci"]["state"], item["reason"], item["next_action"]) == ("unobserved", "admitted", "observe_integration")
    assert turnover["state_counts"]["awaiting_ci_or_integration"] == 1
    assert not any(row["reason"] == "repair_limit_used" for row in turnover["decisions"])
    retain(replace(initial, candidate=replace(candidate, base=oid(777))))
    with pytest.raises(core.Conflict, match="swarm_candidate_changed"):
        swarm_page(swarm_read, control=SwarmControl(advanced))
    retain(replace(initial, candidate=replace(candidate, generation=candidate.generation + 1)))
    with pytest.raises(core.Conflict, match="swarm_candidate_changed"):
        swarm_page(swarm_read, control=control)


@pytest.mark.parametrize("substitution", [
    {"control_branch": "alternate"}, {"policy_digest": digest(22)}, {"root_oid": oid(777)},
])
def test_swarm_view_refuses_substitution_of_control_enrollment(swarm_read, substitution):
    _, _, _, _, ledger, _, _, _ = swarm_read
    control = SwarmControl(ledger)
    control.enrollment = replace(control.enrollment, **substitution)
    with pytest.raises(core.Conflict, match="swarm_control_unbound"):
        swarm_page(swarm_read, control=control)
    assert not control.requests and not control.proofs
    selected = swarm_policy(ledger)
    selected["delivery"] = {**selected["delivery"], "different_policy": True}
    with pytest.raises(core.Conflict, match="swarm_control_unbound"):
        swarm_page(swarm_read, control=control.source(selected))
    assert not control.requests


def test_swarm_view_ledger_receipt_does_not_depend_on_journal_delivery(swarm_read):
    custody, grant, journal, _, _, plans, _, _ = swarm_read
    ledger, delivery = delivered_state()
    with journal._connect(write=True) as db:
        db.execute("UPDATE initiative_progress SET state='admitted', reason=? WHERE activation_id=?",
                   ("native_push_checks_pending", plans["first"].activation))
    control = SwarmControl(ledger)
    assert swarm_page(swarm_read, control=control)["items"][0]["completion"] == {
        "state": "pending", "source": "initiative_journal", "reason": "native_push_checks_pending",
    }
    with journal._connect(write=True) as db:
        db.execute("UPDATE initiative_progress SET reason=? WHERE activation_id=?",
                   ("tracked_turn_unavailable", plans["first"].activation))
    held = swarm_page(swarm_read, control=control)["items"][0]
    assert held["ledger_merge"] == delivery.merge_oid and held["activation_state"] == "admitted"
    assert held["completion"]["hold"] == {
        "state": "held", "source": "initiative_journal", "reason": "tracked_turn_unavailable",
    }
    # The coordinator's unavailable/invalid catch records a waiting detail.
    # Use the real Initiative mapping from that detail to an admitted report.
    with pytest.raises(core.Invalid, match="native_object_invalid") as invalid:
        github._object([])
    fixture_service = cast(initiative_service.InitiativeService, SimpleNamespace(
        custody=custody, repair_route=None, _authorize_repair=None, _authorize_tick=lambda *_: None,
        protected_tick=lambda *_: SimpleNamespace(status="waiting", detail=str(invalid.value)),
    ))
    active = journal.activation(plans["first"].activation)
    assert active is not None
    evidence = Evidence(journal)
    pending = ic.Report("admitted", "first", active.activation.activation_id, "native_push_checks_pending")
    retained = initiative_service.InitiativeService._advance_protected(
        fixture_service, cast(initiative_service.RuntimeRecipe, None), {}, evidence, active, pending, False,
    )
    assert retained.state == "admitted" and retained.reason == "native_object_invalid"
    evidence.report(grant, retained)
    held = swarm_page(swarm_read, control=control)["items"][0]
    assert held["completion"]["hold"]["reason"] == "native_object_invalid"
    private = "/private/owner/provider-response.txt"
    with journal._connect(write=True) as db:
        db.execute("UPDATE initiative_progress SET reason=? WHERE activation_id=?",
                   (private, plans["first"].activation))
    held = swarm_page(swarm_read, control=control)["items"][0]
    assert private not in str(held)
    assert held["completion"]["report"] == {"state": "admitted", "source": "initiative_journal", "cause": "unobserved"}
    evidence.report(grant, replace(retained, state="blocked"))
    assert swarm_page(swarm_read, control=control)["items"][0]["completion"] == {"state": "unobserved", "source": None}
    evidence.report(grant, replace(retained, activation_id=digest(823)))
    assert swarm_page(swarm_read, control=control)["items"][0]["completion"] == {"state": "unobserved", "source": None}
    failed = runtime.record_push_check_failure(ledger, handle(1), runtime.identity(delivery), digest(83))
    assert swarm_page(swarm_read, control=SwarmControl(failed))["items"][0]["completion"] == {
        "state": "blocked", "source": "control_ledger", "reason": "native_push_checks_failed",
    }
    control.ledger = runtime.record_push_checks(ledger, handle(1), runtime.identity(delivery), digest(81))
    assert swarm_page(swarm_read, control=control)["items"][0]["completion"]["state"] == "pending"
    control.ledger = runtime.record_completion(control.ledger, handle(1), runtime.identity(delivery), digest(81), digest(82))
    closed = runtime.close_tracked_turn_state(control.ledger, handle(1), outcome="landed", merge_oid=delivery.merge_oid)
    control.turn = runtime.encode(closed.turns[0])
    result = swarm_page(swarm_read, control=control)
    assert result["delivered_total"] == 0
    assert result["items"][0]["completion"] == {"state": "completed", "source": "control_ledger"}
    assert result["items"][0]["ledger_merge"] == delivery.merge_oid
    assert result["items"][0]["turn"]["state"] == "landed"


def test_swarm_view_retains_released_turn_at_previous_generation(swarm_read):
    _, _, _, _, _, _, _, _ = swarm_read
    state = qualified(2)
    ticket = state.ticket(handle(1))
    state = runtime.confirm_tracked_turn(state, ticket.handle, "task", "main", ticket.current_head, oid(900),
                                         digest(99), now=10)
    state = runtime.invalidate(state, ticket.handle, ticket.generation, oid(899), digest(7))
    state = runtime.close_tracked_turn_state(state, ticket.handle, outcome="hold released", now=11)
    control = SwarmControl(state)
    control.turn = runtime.encode(state.turns[0])
    turn = swarm_page(swarm_read, control=control)["items"][0]["turn"]
    assert turn["state"] == "hold released" and turn["generation"] < state.target.generation


@pytest.fixture
def swarm_writer(swarm_read):
    _, _, journal, _, _, plans, origin, worker = swarm_read
    plan = plans["first"]
    with journal._connect(write=True) as db:
        db.execute("DELETE FROM relay_send WHERE exchange_id=?", (plan.key,))
        db.execute("DELETE FROM relay_exchange WHERE id=?", (plan.key,))
    policy = Policy()
    policy.revision, policy.allowed = plan.revision, plan.digest
    relay = session_relay.Relay(journal, {"omarchy": origin.client, "rhel": worker.client}, policy,
                               clock=lambda: policy.now)
    assert relay.start(plan) == plan.key
    execution = journal.activation(plan.activation)
    assert execution is not None
    activation = execution.activation
    sid, mid = activation.session_id, activation.message_id
    prompt, metadata = wire._prompt(activation)
    worker.messages[sid, mid] = {"id": mid, "type": "user", "text": prompt, "metadata": metadata,
                                 "time": {"created": 1000}}
    origin.disconnected.add(ORIGIN)
    return relay, plan, activation


def test_swarm_view_reads_writer_qualified_notice_and_terminal_closure(swarm_read, swarm_writer):
    custody, grant, journal, _, _, _, origin, worker = swarm_read
    relay, plan, activation = swarm_writer
    sid = activation.session_id
    answer = worker.answer(sid, activation.activation_id, 3, "blocker", "Fixture notice", revision=plan.revision)
    relay.step(plan.key)
    assert session_relay.status(journal, plan.key)["decisions"] == 1
    view_page = swarm_page(swarm_read)
    decision, = [item for item in view_page["decisions"] if item["reason"] == "relay_blocker"]
    assert decision["owner"]["status"] == "unavailable" and decision["members"] == ["first"]
    assert answer["id"] not in str(view_page) and "Fixture notice" not in str(view_page)
    retained = initiative_service.read_status(custody, grant, clock=lambda: "2026-01-02T00:00:00Z",
                                              include_assignments=True)
    assert retained.evidence.notices is not None
    ref, = retained.evidence.notices.members["first"]
    assert (ref.exchange, ref.request, ref.message) == (plan.key, activation.activation_id, answer["id"])
    assert decision["notices"] == [{"member": "first", "id": ref.display_id, "observed_at": None}]

    origin.disconnected.clear()
    worker.answer(sid, activation.activation_id, 3, "blocker", "Fixture notice", revision=plan.revision)
    assert relay.step(plan.key)["usage"]["duplicates"] == 1
    assert len(origin.posts) == 1 and not worker.posts  # Fixture writer's authorized return.
    worker.answer(sid, activation.activation_id, 4, "question", "Late notice", revision=plan.revision)
    worker.answer(sid, activation.activation_id, 1, "blocker", "Reordered notice", revision=plan.revision)
    relay.step(plan.key)
    with journal._connect() as db:
        assert [tuple(row) for row in db.execute(
            "SELECT sequence, accepted, late FROM relay_answer ORDER BY rowid"
        )] == [(3, 1, 0), (3, 0, 0), (4, 1, 1), (1, 0, 1)]
    origin.disconnected.add(ORIGIN)
    before, posts = journal.path.read_bytes(), len(origin.posts)
    restarted = swarm_page(swarm_read)
    pending, = [item for item in restarted["decisions"] if item["reason"].startswith("relay_")]
    assert pending == decision
    assert journal.path.read_bytes() == before and len(origin.posts) == posts and not worker.posts
    worker.answer(sid, activation.activation_id, 5, "result", revision=plan.revision)
    relay.step(plan.key)
    assert not any(item["reason"] == "relay_blocker" for item in swarm_page(swarm_read)["decisions"])


def test_swarm_view_archives_use_only_remaining_bounded_history_budget(swarm_read):
    _, _, _, binding, ledger, _, _, _ = swarm_read
    control = SwarmControl(ledger)
    deadline = view.time.monotonic() + 15
    source = control.source(swarm_policy(ledger))
    transport = view.ControlTransport(source.get, ledger.target.repository, deadline)
    adapter = github.GitHub(transport, source.enrollment, view._ControlProof(source, deadline))
    missing = tuple(handle(number) for number in range(10, 44))
    _, snapshot, gaps = view._control_snapshot(adapter, adapter.enrollment, binding,
                                              (handle(1), handle(2), *missing), deadline)
    assert snapshot.target.queue == ledger.target.queue
    assert sum(path.endswith("/git/ref/heads/control") for path in control.requests) == 1
    assert "archive_context_omitted" in gaps


@pytest.mark.parametrize(("pairs", "working_archive", "last_current", "archive_total"), [
    (16, False, False, 32),
    (17, False, False, 32),
    (16, True, False, 31),
    (16, True, True, 32),
])
def test_swarm_view_archive_budget_counts_distinct_archived_successors(swarm_read, pairs, working_archive,
                                                                      last_current, archive_total):
    _, _, _, binding, ledger, _, _, _ = swarm_read
    ledger = runtime.claim_exclusion(ledger, digest(90), ledger.target.repository, ("refs/heads/excluded",))
    requested_handles = []
    history = {}
    for n in range(10, 10 + pairs + working_archive):
        old = requested(n)
        obligation = runtime.Obligation(old.obligation_handle, old.handle, digest(90))
        state = runtime.admit_authenticated(ledger, old, obligation, admission(old))
        state = runtime.park_queued(state, old.handle, digest(91))
        state = runtime.reserve_repair(state, obligation.handle, old.handle, digest(92))
        successor = replace(old, handle=handle(1000 + n), predecessor=old.handle)
        state = runtime.supersede(state, obligation.handle, old.handle, successor, admission(successor), digest(92))
        state = runtime.reject_queued(state, successor.handle, digest(93))
        if n == 10 and working_archive:
            # A retained superseded ticket makes read_control() load its archived current revision.
            ledger = runtime.archive(state, successor.handle)
            continue
        state = runtime.archive(runtime.archive(state, old.handle), successor.handle)
        history.update({f"integration/v2/archive/tickets/{entry.ticket.handle}.json": runtime.encode(entry)
                        for entry in state.archives if entry.ticket.obligation_handle == obligation.handle})
        history[f"integration/v2/obligations/{obligation.handle}.json"] = runtime.encode(state.obligation(obligation.handle))
        ledger = replace(ledger, target=state.target)
        requested_handles.append(old.handle)

    control = SwarmControl(ledger)
    deadline = view.time.monotonic() + 15
    source = control.source(swarm_policy(ledger), history)
    reader = github.GitHub(view.ControlTransport(source.get, ledger.target.repository, deadline),
                           source.enrollment, view._ControlProof(source, deadline))
    lookups = tuple(requested_handles)
    if last_current:
        lookups = (*lookups[:-1], handle(1000 + int(lookups[-1], 16)))
    tip, snapshot, gaps = view._control_snapshot(reader, source.enrollment, binding, lookups, deadline)
    assert tip == HEAD and snapshot.target == ledger.target
    assert len(snapshot.archives) == archive_total
    expected_pairs = (archive_total - working_archive) // 2
    seen = {entry.ticket.handle for entry in snapshot.archives}
    for index, predecessor in enumerate(requested_handles):
        successor_handle = handle(1000 + int(predecessor, 16))
        assert (predecessor in seen) == (index < expected_pairs)
        assert (successor_handle in seen) == (index < expected_pairs or (last_current and index == pairs - 1))
    assert ("archive_context_omitted" in gaps) == (expected_pairs + int(last_current) < pairs)

    if expected_pairs == pairs:
        # A wrong blob under a requested archive path is corruption, not an omitted record.
        first = f"integration/v2/archive/tickets/{lookups[0]}.json"
        last = f"integration/v2/archive/tickets/{lookups[-1]}.json"
        source = control.source(swarm_policy(ledger), {**history, first: history[last]})
        reader = github.GitHub(view.ControlTransport(source.get, ledger.target.repository, deadline),
                               source.enrollment, view._ControlProof(source, deadline))
        with pytest.raises(core.Invalid, match="archive_path_identity"):
            view._control_snapshot(reader, source.enrollment, binding, lookups, deadline)


def test_swarm_view_rechecks_selected_policy_before_return(swarm_read):
    _, _, _, _, ledger, _, _, _ = swarm_read
    control = SwarmControl(ledger)
    policies = iter((swarm_policy(ledger), {**swarm_policy(ledger), "policy_digest": digest(777)}))
    source = replace(control.source(swarm_policy(ledger)), selected=lambda deadline: next(policies))
    with pytest.raises(core.Conflict, match="swarm_control_unbound"):
        swarm_page(swarm_read, control=source)
    assert control.requests[-1].endswith("/git/ref/heads/control")


def test_swarm_view_initial_policy_absence_is_partial(swarm_read):
    _, _, _, _, ledger, _, _, _ = swarm_read
    control = SwarmControl(ledger)
    source = replace(control.source(swarm_policy(ledger)), selected=lambda deadline: None)
    page = swarm_page(swarm_read, control=source)
    assert page["selected_total"] == 3 and page["queue"] is None
    assert "control_unavailable" in page["gaps"] and not control.requests

    policies = iter((swarm_policy(ledger), None))
    with pytest.raises(core.Conflict, match="swarm_control_unverified"):
        swarm_page(swarm_read, control=replace(source, selected=lambda deadline: next(policies)))


def test_swarm_view_ninth_notice_is_reachable_and_cursor_is_invalidated(swarm_read, swarm_writer):
    _, _, journal, _, _, _, origin, worker = swarm_read
    relay, plan, activation = swarm_writer

    def retain(start, stop, kind):
        for sequence in range(start, stop):
            worker.answer(activation.session_id, activation.activation_id, sequence, kind,
                          "Fixture notice", revision=plan.revision)
        relay.step(plan.key)

    retain(1, 10, "blocker")
    assert session_relay.status(journal, plan.key)["decisions"] == 9
    before = journal.path.read_bytes()
    first = page = swarm_page(swarm_read)
    notices, groups = [], set()
    for _ in range(10):
        assert len(view.encode(page)) <= 4096
        assert "Fixture notice" not in str(page)
        notices.extend(ref for group in page["decisions"] if group["reason"] == "relay_blocker"
                       for ref in group["notices"])
        groups.update(group["id"] for group in page["decisions"] if group["reason"] == "relay_blocker")
        if page["cursor"] is None:
            break
        page = swarm_page(swarm_read, cursor=page["cursor"])
    assert len(notices) == 9
    assert all(ref["member"] == "first" and ref["observed_at"] is None for ref in notices)
    assert len({ref["id"] for ref in notices}) == 9
    assert len(groups) == 1 and journal.path.read_bytes() == before and not origin.posts and not worker.posts
    retain(10, 11, "blocker")
    with pytest.raises(core.Conflict, match="relay_status_snapshot_changed"):
        swarm_page(swarm_read, cursor=first["cursor"])
    current = swarm_page(swarm_read)
    retain(11, 12, "result")
    with pytest.raises(core.Conflict, match="relay_status_snapshot_changed"):
        swarm_page(swarm_read, cursor=current["cursor"])
    assert not any(group["reason"] == "relay_blocker" for group in swarm_page(swarm_read)["decisions"])


@pytest.mark.parametrize("first_count", [1, 8])
def test_swarm_view_notice_groups_do_not_confuse_window_with_total(swarm_read, first_count):
    _, _, journal, _, _, plans, _, _ = swarm_read
    first, second = sorted(plans.values(), key=lambda plan: plan.request(plan.recipients[0]))
    with journal._connect(write=True) as db:
        for plan, count in ((first, first_count), (second, 1)):
            request = plan.request(plan.recipients[0])
            for index in range(count):
                answer = session_relay.Answer(1, request, plan.revision, index + 1, "blocker",
                                             "Private fixture summary", digest(70))
                db.execute("INSERT INTO relay_answer VALUES (?,?,?,?,?,1,0,NULL)",
                           (request, f"msg_Window{index}", index + 1, "blocker", lifecycle.canonical(asdict(answer))))
    page = swarm_page(swarm_read)
    fragments = []
    for _ in range(8):
        assert len(view.encode(page)) <= 4096
        assert "msg_Window" not in str(page) and "Private fixture summary" not in str(page)
        fragments.extend(group for group in page["decisions"] if group["reason"] == "relay_blocker")
        if page["cursor"] is None:
            break
        page = swarm_page(swarm_read, cursor=page["cursor"])
    assert len({group["id"] for group in fragments}) == 1
    if first_count == 8:
        assert [group["members"] for group in fragments] == [[first.task], [second.task]]
        assert [group["window_member_count"] for group in fragments] == [1, 1]
        assert all(group["member_total"] is None for group in fragments)
    else:
        group, = fragments
        assert group["member_total"] == 2 and set(group["members"]) == {first.task, second.task}
    assert len({ref["id"] for group in fragments for ref in group["notices"]}) == first_count + 1


@pytest.mark.parametrize("redacted", [False, True])
def test_swarm_view_full_ref_bounds_and_redaction(swarm_read, redacted):
    _, _, _, _, ledger, _, _, _ = swarm_read
    branch = "x" * 50 if redacted else "/".join(["short-section"] * 16 + ["last-section-component-doc"])
    ref = runtime.full_ref(branch)
    assert redacted or len(ref) > 256
    ticket = ledger.ticket(handle(1))
    claim = runtime.claim_exclusion(ledger, digest(99), ledger.target.repository, (ref,))
    control = SwarmControl(claim)
    control.turn = runtime.encode(runtime.begin_tracked_turn(
        ticket.handle, ticket.generation, digest(99), ref, "refs/heads/main", ticket.current_head, oid(900), now=10,
    ))
    page = swarm_page(swarm_read, control=control)
    turn = page["items"][0]["turn"]
    if redacted:
        assert ref not in str(page)
        assert {"turn_ref_unobserved", "exclusion_ref_unobserved"} <= set(page["gaps"])
        assert turn["refs"] == [None, "refs/heads/main"]
    else:
        assert turn["refs"] == [ref, "refs/heads/main"]
        assert page["exclusions"][0]["ref"] == ref and page["exclusions"][0]["holder"] == turn["holder"]


@pytest.mark.parametrize("swarm_read", ["x" * 50], indirect=True)
def test_swarm_view_redacted_target_ref_has_explicit_gap(swarm_read):
    page = swarm_page(swarm_read)
    assert page["target"]["ref"] is None and "target_ref_unobserved" in page["gaps"]
    assert "x" * 50 not in str(page)


def test_swarm_view_final_journal_lock_respects_remaining_deadline(swarm_read, monkeypatch):
    _, _, journal, _, _, _, _, worker = swarm_read
    elapsed = 0.0
    monkeypatch.setattr(view, "time", SimpleNamespace(monotonic=lambda: elapsed))
    original = ic.ExecutionStore._connect
    timeouts = []

    def connect(store, *, write=False, timeout=5):
        assert not write
        timeouts.append(timeout)
        assert timeout < 1
        if len(timeouts) == 2:
            assert timeout <= 0.001
        return original(store, timeout=timeout)

    with closing(sqlite3.connect(journal.path, timeout=0)) as lock:
        class LastRead(SwarmRoutes):
            def get(self, path, *, deadline, timeout):
                nonlocal elapsed
                result = super().get(path, deadline=deadline, timeout=timeout)
                if path.endswith(worker_session):
                    lock.execute("BEGIN EXCLUSIVE")
                    elapsed = 14.9995
                return result

        worker_session = swarm_read[5]["separate"].recipients[0].session
        monkeypatch.setattr(ic.ExecutionStore, "_connect", connect)
        with pytest.raises(core.Unavailable, match="initiative_status_busy"):
            swarm_page(swarm_read, routes={"rhel": LastRead(worker)})
    assert len(timeouts) == 2


@pytest.mark.parametrize("deadline_expires", [False, True])
def test_swarm_view_sqlite_progress_interruption_is_typed(swarm_read, monkeypatch, deadline_expires):
    elapsed = 0.0
    monkeypatch.setattr(view, "time", SimpleNamespace(monotonic=lambda: elapsed))
    original = ic.ExecutionStore._connect
    progress = []

    @contextmanager
    def connect(store, *, write=False, timeout=5):
        assert not write and timeout < 1
        with original(store, timeout=timeout) as db:
            class SlowSnapshot:
                def set_progress_handler(self, check, interval):
                    def interrupt():
                        nonlocal elapsed
                        if deadline_expires:
                            elapsed = 15
                        progress.append(check())
                        return 1
                    db.set_progress_handler(interrupt, interval)

                def execute(self, sql, *args):
                    if sql.startswith("SELECT name FROM sqlite_schema"):
                        return db.execute("""WITH RECURSIVE slow(i) AS (
                            VALUES (1) UNION ALL SELECT i+1 FROM slow WHERE i < 10000
                        ) SELECT sum(i) FROM slow""")
                    return db.execute(sql, *args)

            yield SlowSnapshot()

    monkeypatch.setattr(ic.ExecutionStore, "_connect", connect)
    reason = "relay_deadline" if deadline_expires else "initiative_status_interrupted"
    with pytest.raises(core.Unavailable, match=reason):
        swarm_page(swarm_read)
    assert progress == [int(deadline_expires)]


@pytest.mark.parametrize("case", ["verified", "inventory_deadline", "proof_deadline", "lost_tip"])
def test_swarm_view_enforces_get_budget_inside_real_inventory(swarm_read, monkeypatch, case):
    _, _, _, _, ledger, _, _, _ = swarm_read
    control = SwarmControl(ledger)
    elapsed = 0.0
    monkeypatch.setattr(view, "time", SimpleNamespace(monotonic=lambda: elapsed))
    source = control.source(swarm_policy(ledger))
    control_ref = f"repos/{ledger.target.repository}/git/ref/heads/control"

    def get(path, *, deadline, timeout):
        nonlocal elapsed
        if case == "lost_tip" and path == control_ref and path in control.requests:
            raise TimeoutError
        value = control.get(path, deadline=deadline, timeout=timeout)
        if case == "inventory_deadline" and "/git/blobs/" in path:
            elapsed = deadline
        return value

    def excludes_root(root, head, *, deadline, timeout):
        nonlocal elapsed
        excluded = control.excludes_root(root, head, deadline=deadline, timeout=timeout)
        if case == "proof_deadline":
            elapsed = deadline
        return excluded

    source = replace(source, get=get, excludes_root=excludes_root)
    with pytest.raises(core.Invalid, match="swarm_control_read_only"):
        view.ControlTransport(get, ledger.target.repository, 15).request("PATCH", control_ref)
    if case in {"inventory_deadline", "proof_deadline"}:
        with pytest.raises(core.Unavailable, match="relay_deadline"):
            swarm_page(swarm_read, control=source)
        assert sum("/git/blobs/" in path for path in control.requests) == (1 if case == "inventory_deadline" else 0)
        assert len(control.proofs) == (2 if case == "inventory_deadline" else 1)
    elif case == "lost_tip":
        with pytest.raises(core.Conflict, match="swarm_control_unverified"):
            swarm_page(swarm_read, control=source)
        assert control.requests.count(control_ref) == 1
    else:
        assert swarm_page(swarm_read, control=source)["queue"]["waiting"] == 1
        assert control.requests.count(control_ref) == 2
