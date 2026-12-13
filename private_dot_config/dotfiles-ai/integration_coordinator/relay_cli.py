"""Read-only session-relay CLI. Native effect permissions are not shell arguments."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import platform
import runpy
import sqlite3
import subprocess
import sys
import time

from . import core, draft_worker_batch, initiative_opencode as wire, initiative_service as service
from . import lifecycle as l, relay_view as view, session_relay as relay
from .initiative_controller import Activation
from .relay_native import HOSTS, UNAVAILABLE, Native


def _local_reader(recipe: service.RuntimeRecipe | None = None) -> view.Reader:
    """Use the existing service-local credential owner, never an endpoint from the request."""
    host = platform.freedesktop_os_release()["ID"]
    core._require(host in HOSTS, "relay_host_unavailable")
    package = Path(__file__).absolute().parent
    source = package.parent / "continuous_validation" / "feedback.py"
    writer = service.installed_writer_digest(package)
    if recipe is not None:
        writer = service.recipe_writer_digest(recipe, writer)
    connection = runpy.run_path(str(source))["_opencode_service"](Path.home())
    approved = wire.Qualification(connection["endpoint"], connection["pid"], connection["version"], writer)
    transport = wire.LoopbackTransport(approved, connection["environment"]["OPENCODE_PASSWORD"])
    return view.Reader(Native(host, approved, transport))


def search(args: argparse.Namespace, readers: dict[str, view.Reader] | None = None, *,
           assignment: view.Assignment | None = None, custody: l.Custody | None = None) -> dict:
    query = view.Query(**{k: getattr(args, k) for k in ("text", "host", "session", "role", "state", "project",
                                                        "owner", "branch", "pr", "archived")})
    cursor = None
    if args.cursor is not None:
        cursor = l.object_value(wire._json(l.text(args.cursor, 2048)))
    selection = None
    if args.grant is not None or args.draft_grant is not None:
        selection = l.digest(["draft" if args.draft_grant is not None else "auto",
                              l.hex_value(args.grant or args.draft_grant),
                              assignment[0].activation_id if assignment else None])
    if readers is None:
        readers = {}
        try:
            host = platform.freedesktop_os_release()["ID"]
            if query.host in (None, host):
                recipe = None
                if assignment is not None:
                    try:
                        if custody is None:
                            raise core.Unavailable("relay_custody_unavailable")
                        graph = (draft_worker_batch.read_retained_graph(custody, args.draft_grant)
                                 if args.draft_grant else {})
                        if graph.get("enrollment") != "draft_only":
                            recipe = service.read_recipe(custody)
                    except UNAVAILABLE:
                        assignment = None  # Keep the inventory, report the missing task proof.
                reader = _local_reader(recipe)
                if assignment is not None:
                    reader.tasks = {assignment[0].session_id: assignment}
                readers[host] = reader
        except (*UNAVAILABLE, subprocess.SubprocessError):
            pass  # The view reports the missing service explicitly.
    return view.search(readers, query, cursor, selection=selection)


def existing(args: argparse.Namespace, custody: l.Custody) -> dict:
    if args.draft:
        grant, key = args.draft
        store = draft_worker_batch.journal(custody, l.hex_value(grant), l.initiative_slice_id(key))
    else:
        store = service.open_execution(custody)
    return relay.status(store, l.hex_value(args.exchange), args.offset)


def project(checkout: view.Checkout, record: dict | None, custody: l.Custody, grant: str | None, clock, *,
            draft: bool = False) -> tuple[dict, Activation | None]:
    """Keep the private join proof separate from the only report safe to emit."""
    observed = int(time.time())
    if grant is None or not record or not record.get("initiative"):
        return view.task(observed, checkout, record), None
    try:
        key = record["initiative"]["slice_id"]
        grant = l.hex_value(grant)
        if draft:
            graph = draft_worker_batch.read_retained_graph(custody, grant)
            claims, report = graph["workers"][key], None
            store = draft_worker_batch.journal(custody, grant, key)
        else:
            claims, report = None, service.read_status(custody, grant, clock=clock)
            store = service.open_execution(custody)
        execution = store.execution(grant, key)
        if execution is not None and execution.state in ("dispatched", "admitted", "delivered"):
            activation = execution.activation
            approval = record["initiative_approval"]
            core._require(approval["method"] == "initiative_auto", "relay_begin_unavailable")
            proof = custody.read("initiative_begin", approval["authorization_digest"])
            # Begin uses continuation_digest (canonical JSON without a trailing newline).
            session = hashlib.sha256(core._canonical(activation.session_id)).hexdigest()
            if (proof["grant_digest"], proof["activation_digest"], proof["session_digest"],
                    proof["launch_digest"], proof["cycle_id"]) != (
                    grant, activation.activation_id, session, activation.launch.launch_digest, record["cycle_id"]):
                facts = view.task(observed, checkout, record)
                facts["execution"].update(status="conflicting", gap="registration_changed")
                return facts, None
            facts = view.task(observed, checkout, record, activation=activation, grant=report, claims=claims)
            if facts["owner"]:
                facts["execution"]["activation_state"] = execution.state
                if draft:
                    facts["execution"].update(source="draft-worker-batch", revision=checkout.head, status="verified")
                return facts, activation
            return facts, None
    except (*UNAVAILABLE, sqlite3.Error):
        pass
    report = view.task(observed, checkout, record)
    report["execution"]["gap"] = "grant_unavailable"
    return report, None


def preview(offset: int) -> dict:
    raw = sys.stdin.buffer.read(core.RECORD_LIMIT + 1)
    core._require(len(raw) <= core.RECORD_LIMIT, "relay_input_size")
    return relay.parse_plan(wire._json(raw)).preview(offset)


def emit(report: dict) -> None:
    raw = view.encode(report)
    core._require(len(raw) <= 4096, "relay_output_size")
    sys.stdout.buffer.write(raw)
