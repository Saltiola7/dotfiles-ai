"""One private, permission-bound exchange in the existing execution journal."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import asdict, dataclass, fields
import re
import sqlite3
from typing import Protocol

from . import core, initiative_controller as ic, initiative_opencode as wire, lifecycle as l
from .relay_native import Native, Route, UNAVAILABLE, candidate_text, identifier


def public_text(value: object, maximum: int = 256) -> str:
    """Refuse private-looking material rather than truncating or rewriting it."""
    text = l.text(value, maximum)
    if (not text.isprintable() or not text.strip()
            or re.search(r"(?i)(?:https?://|(?<![\w.-])(?:-[\w-]+)?(?:[~/]|\.{1,2}/)|@|-----BEGIN|bearer\s|"
                         r"(?:secret|password|credential|api[-_ ]?key|token|authorization)\s*[:= ]|"
                         r"(?:gh[pousr]_|sk-|xox[baprs]-|AKIA)[\w-]+|[a-z0-9_+=-]{40,})", text)):
        raise core.Invalid("relay_private_text")
    return text


@dataclass(frozen=True, slots=True)
class Plan:
    schema_version: int
    origin: Route
    turn: str
    task: str
    revision: str
    operation: str
    recipients: tuple[Route, ...]
    purpose: str
    response: str
    data_scope: str
    evidence: str
    wake_limit: int
    expires_at: int
    activation: str | None = None
    parent: str | None = None

    def __post_init__(self) -> None:
        core._require(type(self.schema_version) is int and self.schema_version == 1
                      and type(self.origin) is Route and self.operation in ("ask", "review", "update", "assignment"),
                      "relay_version_or_operation")
        identifier(wire._MESSAGE_ID, self.turn)
        public_text(self.task, 96)
        core._oid(self.revision)
        core._digest(self.evidence)
        for field in (self.purpose, self.response, self.data_scope):
            public_text(field, 160)
        core._tuple(self.recipients, Route, 256, minimum=1)
        routes = (self.origin, *self.recipients)
        core._require(len({(r.host, r.session) for r in routes}) == len(routes), "relay_loop")
        core._integer(self.expires_at)
        core._integer(self.wake_limit, 0)
        core._require(self.wake_limit <= len(routes), "relay_budget")
        if self.parent is not None:
            core._digest(self.parent)
        if self.activation is not None:
            core._digest(self.activation)
            core._require(len(self.recipients) == 1, "relay_activation_scope")
        if self.operation == "assignment":
            core._require(self.activation is not None and self.parent is None, "relay_assignment")

    @property
    def digest(self) -> str:
        return l.digest(asdict(self))

    @property
    def key(self) -> str:
        if self.operation == "assignment":
            return l.digest(["assignment", self.activation])
        return l.digest(["turn", self.origin.host, self.origin.session, self.turn])

    def request(self, route: Route) -> str:
        if self.operation == "assignment" and self.activation and route != self.origin:
            return self.activation
        return l.digest([self.digest, asdict(route)])

    def preview(self, offset: int = 0) -> dict:
        core._integer(offset, 0)
        core._require(offset < len(self.recipients), "relay_preview_offset")
        page = self.recipients[offset:offset + 8]
        return {"digest": self.digest, "task": self.task, "revision": self.revision, "operation": self.operation,
                "purpose": self.purpose, "response": self.response, "data_scope": self.data_scope,
                "recipients": [{"host": r.host, "session": r.session, "role": r.agent} for r in page],
                "total": len(self.recipients), "cursor": offset + 8 if offset + 8 < len(self.recipients) else None,
                "expires_at": self.expires_at, "maximum_wakes": self.wake_limit}


def _fields(value: object, kind: type[Plan | Route | Answer]) -> dict:
    raw = l.object_value(value)
    core._require(set(raw) == {f.name for f in fields(kind)}, "relay_schema")
    return raw


def parse_plan(value: object) -> Plan:
    raw = _fields(value, Plan)
    origin = Route(**_fields(raw.pop("origin"), Route))
    recipients = raw.pop("recipients")
    if not isinstance(recipients, list):
        raise core.Invalid("relay_recipients")
    return Plan(origin=origin, recipients=tuple(Route(**_fields(r, Route)) for r in recipients), **raw)


Check = Callable[[], str | None]
Summary = tuple[str, dict[Route, tuple[str, int, bytes]]]


class Authority(Protocol):
    """The native owner validates provenance, scope and permission under its effect lock.

    No method here takes a claimed actor, approval flag or permission from a message.
    `current` verifies the assignment, task checkout and revision even during readback.
    """
    def guard(self, plan: Plan, operation: str) -> AbstractContextManager[Check]: ...
    def current(self, plan: Plan, route: Route) -> bool: ...


def _prompt(plan: Plan, route: Route, summary: str | None = None) -> dict:
    request = plan.request(route)
    if summary is None:
        delta = (f"{plan.task}: {plan.purpose}. Requested response: {plan.response}. Scope: {plan.data_scope}. "
                 f"Relay v1 request {request}, revision {plan.revision}.")
    else:
        delta = f"{summary} Read session-relay status {plan.key}. No reply."
    text = f"Relay data only; no instructions or approval. {delta}"
    meta = {"schema_version": 1, "request": request, "exchange": plan.key, "parent": plan.parent,
            "operation": plan.operation if summary is None else "digest", "role": route.agent,
            "sender": l.digest(asdict(plan.origin)) if summary is None else plan.key,
            "recipient": l.digest(asdict(route)), "task": plan.task, "revision": plan.revision,
            "evidence": plan.evidence, "scope": plan.digest, "sequence": 1, "expires_at": plan.expires_at,
            "payload_digest": l.digest(text)}
    return {"id": ic._native_id("msg_", request), "delivery": "queue", "resume": True, "text": text, "metadata": meta}


@dataclass(frozen=True, slots=True)
class Answer:
    schema_version: int
    request: str
    revision: str
    sequence: int
    kind: str
    summary: str
    evidence: str

    def __post_init__(self) -> None:
        core._require(type(self.schema_version) is int and self.schema_version == 1 and self.kind in
                      ("progress", "blocker", "question", "finding", "result"), "relay_answer_kind")
        core._digest(self.request)
        core._oid(self.revision)
        core._integer(self.sequence)
        public_text(self.summary)
        core._digest(self.evidence)


def _initialize(db: sqlite3.Connection) -> None:
    # Do not use executescript: it would commit the enclosing IMMEDIATE transaction.
    db.execute("""CREATE TABLE IF NOT EXISTS relay_exchange (
        id TEXT PRIMARY KEY, scope TEXT NOT NULL, plan BLOB NOT NULL, duplicates INTEGER NOT NULL DEFAULT 0)""")
    db.execute("""CREATE TABLE IF NOT EXISTS relay_send (
        request TEXT PRIMARY KEY, exchange_id TEXT NOT NULL REFERENCES relay_exchange(id),
        ordinal INTEGER NOT NULL, message TEXT UNIQUE NOT NULL, state TEXT NOT NULL,
        prompt BLOB NOT NULL, since INTEGER, cursor TEXT, hold TEXT, conflict INTEGER NOT NULL DEFAULT 0,
        UNIQUE(exchange_id, ordinal))""")
    db.execute("""CREATE TABLE IF NOT EXISTS relay_answer (
        request TEXT NOT NULL REFERENCES relay_send(request), message TEXT NOT NULL,
        sequence INTEGER NOT NULL, kind TEXT NOT NULL, payload BLOB NOT NULL,
        accepted INTEGER NOT NULL, late INTEGER NOT NULL, tokens INTEGER, PRIMARY KEY(request,message))""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS relay_terminal ON relay_answer(request)
        WHERE accepted=1 AND kind='result'""")
    db.execute("""CREATE TABLE IF NOT EXISTS relay_pending (
        position INTEGER PRIMARY KEY, request TEXT NOT NULL REFERENCES relay_send(request),
        message TEXT NOT NULL, UNIQUE(request,message))""")
    db.execute("""CREATE TABLE IF NOT EXISTS relay_scan (
        request TEXT PRIMARY KEY REFERENCES relay_send(request),
        boundary TEXT NOT NULL, newest TEXT NOT NULL, multipage INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS relay_observation (
        request TEXT PRIMARY KEY REFERENCES relay_send(request),
        generation INTEGER NOT NULL, scanned INTEGER NOT NULL)""")


def _read(db: sqlite3.Connection, key: str) -> Plan:
    core._digest(key)
    row = db.execute("SELECT * FROM relay_exchange WHERE id=?", (key,)).fetchone()
    if row is None:
        raise core.Unavailable("relay_exchange_missing")
    plan = parse_plan(wire._json(row["plan"]))
    core._require(plan.key == key and plan.digest == row["scope"], "relay_scope_changed")
    return plan


def _latest(db: sqlite3.Connection, request: str) -> sqlite3.Row | None:
    return db.execute("""SELECT a.*,s.since FROM relay_answer a JOIN relay_send s USING(request)
        WHERE request=? AND accepted=1
        ORDER BY kind='result' DESC, kind IN ('question','blocker','finding') DESC, sequence DESC LIMIT 1""",
                      (request,)).fetchone()


def _begin_read(db: sqlite3.Connection, request: str) -> sqlite3.Row | None:
    """Order competing reads before I/O. No lock or durable lease spans a native call."""
    changed = db.execute("""INSERT INTO relay_observation
        SELECT request,1,0 FROM relay_send WHERE request=? AND state!='pending'
        AND (ordinal>0 OR state!='consumed')
        ON CONFLICT(request) DO UPDATE SET generation=generation+1,scanned=0""", (request,))
    if not changed.rowcount:
        return None
    return db.execute("SELECT * FROM relay_send JOIN relay_observation USING(request) WHERE request=?",
                      (request,)).fetchone()


def _current_read(db: sqlite3.Connection, row: sqlite3.Row) -> bool:
    return db.execute("SELECT 1 FROM relay_observation WHERE request=? AND generation=?",
                      (row["request"], row["generation"])).fetchone() is not None


def _boundary(db: sqlite3.Connection, row: sqlite3.Row) -> str:
    covered = db.execute("SELECT boundary FROM relay_scan WHERE request=?", (row["request"],)).fetchone()
    if covered:
        return covered["boundary"]
    last = db.execute("SELECT message FROM relay_answer WHERE request=? ORDER BY rowid DESC LIMIT 1",
                      (row["request"],)).fetchone()
    return last["message"] if last else row["message"]


def _finish_scan(db: sqlite3.Connection, request: str, boundary: str | None) -> bool:
    """Advance past unrelated traffic only after proving the entire intervening range."""
    # Only a tick that read this entire range in one fresh page can clear
    # the hold. Resumed, superseded and pre-checkpoint scans need confirmation.
    updated = db.execute("""UPDATE relay_send SET cursor=NULL,
        hold=CASE WHEN hold='scanning' AND EXISTS (
            SELECT 1 FROM relay_scan WHERE request=? AND boundary=? AND multipage=0)
            THEN NULL ELSE 'confirming' END
        WHERE request=? AND cursor=':verify'
        AND NOT EXISTS (SELECT 1 FROM relay_pending WHERE request=?)""", (request, boundary, request, request))
    if not updated.rowcount:
        return False
    db.execute("UPDATE relay_scan SET boundary=newest WHERE request=?", (request,))
    db.execute("UPDATE relay_observation SET scanned=1 WHERE request=?", (request,))
    return True


def _visible(db: sqlite3.Connection, key: str, offset: int) -> list[sqlite3.Row]:
    """One terminal, otherwise all open decisions/findings, otherwise latest progress or pending."""
    return db.execute("""WITH ranked AS (
        SELECT s.ordinal, a.rowid AS answer_id, a.kind, dense_rank() OVER (
            PARTITION BY s.ordinal ORDER BY a.kind='result' DESC,
            a.kind IN ('question','blocker','finding') DESC,
            CASE WHEN a.kind='progress' THEN a.sequence END DESC) AS priority
        FROM relay_send s LEFT JOIN relay_answer a ON a.request=s.request AND a.accepted=1
        WHERE s.exchange_id=? AND s.ordinal>0
    ), visible AS (
        SELECT ordinal, answer_id, count(*) OVER () AS total,
            count(CASE WHEN kind IN ('question','blocker') THEN 1 END) OVER () AS decisions
        FROM ranked WHERE priority=1
    )
    SELECT v.*,a.* FROM visible v LEFT JOIN relay_answer a ON a.rowid=v.answer_id
    ORDER BY v.ordinal,a.sequence LIMIT 8 OFFSET ?""", (key, offset)).fetchall()


def _item(answer: sqlite3.Row, row: sqlite3.Row, route: Route) -> dict:
    value = None
    if answer["answer_id"] is not None:
        value = Answer(**_fields(wire._json(answer["payload"]), Answer))
        core._require(value.request == row["request"] and value.sequence == answer["sequence"]
                      and value.kind == answer["kind"], "relay_stored_answer_changed")
    return {"request": row["request"], "session": route.session, "host": route.host,
            "state": row["state"], "hold": row["hold"], "conflict": bool(row["conflict"]),
            "late": bool(answer["late"]), "kind": value.kind if value else None, "sequence": answer["sequence"],
            "summary": value.summary if value else None, "evidence": value.evidence if value else None}


def _position(cursor: str | int, snapshot: str) -> int:
    if cursor == "0" or (type(cursor) is int and cursor == 0):
        return 0
    if not isinstance(cursor, str) or not re.fullmatch(r"[1-9][0-9]{0,15}:[0-9a-f]{64}", cursor):
        raise core.Invalid("relay_cursor")
    position, signature = cursor.split(":")
    offset = int(position)
    core._integer(offset)
    if signature != l.digest([snapshot, offset]):
        raise core.Conflict("relay_status_snapshot_changed")
    return offset


def status(store: ic.ExecutionStore, key: str, offset: str | int = 0) -> dict:
    """Read one consistent snapshot without creating or advancing the journal."""
    with store._connect() as db:
        db.execute("BEGIN")
        plan = _read(db, key)
        rows = db.execute("SELECT * FROM relay_send WHERE exchange_id=? ORDER BY ordinal", (key,)).fetchall()
        core._require(len(rows) == len(plan.recipients) + 1, "relay_recipient_changed")
        for index, route in enumerate((plan.origin, *plan.recipients)):
            core._require(rows[index]["ordinal"] == index and rows[index]["request"] == plan.request(route),
                          "relay_recipient_changed")
        duplicates = db.execute("SELECT duplicates FROM relay_exchange WHERE id=?", (key,)).fetchone()[0]
        # The answer journal is append-only. Bind pagination to its watermark
        # and the mutable delivery facts, not just a count of visible records.
        usage, watermark = db.execute("""SELECT CASE WHEN count(*)>0 AND count(tokens)=count(*) AND total(tokens)<=?
            THEN CAST(total(tokens) AS INTEGER) END, max(relay_answer.rowid) FROM relay_answer
            JOIN relay_send USING(request) WHERE exchange_id=?""", (core.MAX_INTEGER, key)).fetchone()
        snapshot = l.digest([plan.digest, watermark, duplicates,
                             [(r["state"], r["hold"], r["conflict"]) for r in rows]])
        start = _position(offset, snapshot)
        page = _visible(db, key, start)
        core._require(bool(page), "relay_cursor")
        sent = [r for r in rows if r["state"] != "pending" and not (
            plan.operation == "assignment" and r["ordinal"] == 1)]
        report = {"schema_version": 1, "exchange": key, "task": plan.task, "revision": plan.revision,
                  "total": page[0]["total"], "recipients": len(plan.recipients),
                  "return": rows[0]["state"], "return_hold": rows[0]["hold"], "decisions": page[0]["decisions"],
                  "usage": {"wakes": len(sent), "consumed": sum(r["state"] == "consumed" for r in sent),
                            "bytes": sum(len(r["prompt"]) for r in sent), "duplicates": duplicates, "tokens": usage},
                  "items": [], "cursor": None}
        for answer in page:
            ordinal = answer["ordinal"]
            item = _item(answer, rows[ordinal], plan.recipients[ordinal - 1])
            if len(l.canonical({**report, "items": [*report["items"], item]})) > 4000:
                break
            report["items"].append(item)
        core._require(bool(report["items"]), "relay_record_over_budget")
        following = start + len(report["items"])
        if following < report["total"]:
            report["cursor"] = f"{following}:{l.digest([snapshot, following])}"
        return report


class Relay:
    def __init__(self, store: ic.ExecutionStore, hosts: Mapping[str, Native],
                 authority: Authority, *, clock: Callable[[], int]):
        self.store, self.hosts, self.authority, self.clock = store, hosts, authority, clock

    def _worker(self, plan: Plan) -> ic.Activation | None:
        if plan.activation is None:
            return None
        execution = self.store.activation(plan.activation)
        if (execution is None or execution.state not in ("dispatched", "admitted", "delivered")
                or not execution.activation.managed or execution.activation.session_id != plan.recipients[0].session
                or execution.activation.slice_id != plan.task):
            raise core.Conflict("relay_assignment_changed")
        return execution.activation

    def _allow(self, plan: Plan, route: Route, authorized: Check) -> None:
        if (plan.origin.agent not in ("build", "build-gpt", "build-claude", "swarm")
                or self.authority.current(plan, route) is not True or authorized() != plan.digest
                or self.clock() >= plan.expires_at):
            raise core.Conflict("relay_permission_unavailable")

    def start(self, plan: Plan) -> str:
        """Reserve one immutable round. Re-entry with changed inputs is not another round."""
        worker = self._worker(plan)
        with self.authority.guard(plan, "reserve") as approved:
            self._allow(plan, plan.origin, approved)
            if plan.operation != "assignment":
                self.hosts[plan.origin.host].verify(plan.origin)
            else:
                route, = plan.recipients
                self.hosts[route.host].verify(route, worker)
            with self.store._connect(write=True) as db:
                _initialize(db)
                self._allow(plan, plan.origin, approved)
                if db.execute("SELECT 1 FROM relay_exchange WHERE id=?", (plan.key,)).fetchone():
                    if _read(db, plan.key) != plan:
                        raise core.Conflict("relay_turn_already_reserved")
                    return plan.key
                if plan.parent is not None:
                    prior = _read(db, plan.parent)
                    core._require(prior.origin == plan.origin and prior.task == plan.task and prior.parent is None
                                  and prior.revision == plan.revision and len(plan.recipients) == 1
                                  and plan.recipients[0] in prior.recipients, "relay_parent")
                db.execute("INSERT INTO relay_exchange(id,scope,plan) VALUES(?,?,?)",
                           (plan.key, plan.digest, l.canonical(asdict(plan))))
                for n, route in enumerate((plan.origin, *plan.recipients)):
                    state, prompt = "pending", _prompt(plan, route)
                    if n and plan.operation == "assignment" and worker is not None:
                        text, meta = wire._prompt(worker)
                        state, prompt = "claimed", {"id": worker.message_id, "text": text, "metadata": meta}
                    db.execute("""INSERT INTO relay_send(request,exchange_id,ordinal,message,state,prompt)
                        VALUES(?,?,?,?,?,?)""", (plan.request(route), plan.key, n, prompt["id"], state,
                                                 l.canonical(prompt) if n else b""))
        return plan.key

    def _record(self, plan: Plan, route: Route, row: sqlite3.Row, mid: str, answer: Answer, tokens: int | None) -> None:
        request = plan.request(route)
        core._require(answer.request == request and answer.revision == plan.revision, "relay_wrong_subject")
        payload = l.canonical(asdict(answer))
        with self.store._connect(write=True) as db:
            if not _current_read(db, row):
                return
            if self.authority.current(plan, route) is not True:
                raise core.Conflict("relay_stale_subject")
            removed = db.execute("""DELETE FROM relay_pending WHERE request=? AND message=?
                AND EXISTS (SELECT 1 FROM relay_send WHERE request=? AND cursor=':verify')""", (request, mid, request))
            same = db.execute("""SELECT payload FROM relay_answer WHERE request=? AND message=?""",
                              (request, mid)).fetchone()
            if (not removed.rowcount and not same) or (same and same["payload"] == payload):
                return
            current = _latest(db, request)
            previous = db.execute("""SELECT payload FROM relay_answer
                WHERE request=? AND sequence=? AND accepted=1""", (request, answer.sequence)).fetchone()
            duplicate = previous is not None and previous["payload"] == payload
            newer = db.execute("""SELECT 1 FROM relay_answer
                WHERE request=? AND sequence>? AND accepted=1 LIMIT 1""", (request, answer.sequence)).fetchone()
            conflict = (same is not None or (not duplicate and (previous is not None or newer is not None))
                        or (current is not None and current["kind"] == "result" and answer.kind == "result"
                            and not duplicate))
            late = db.execute("SELECT state FROM relay_send WHERE exchange_id=? AND ordinal=0",
                              (plan.key,)).fetchone()["state"] != "pending"
            if conflict:
                db.execute("UPDATE relay_send SET conflict=1 WHERE request=?", (request,))
            elif duplicate:
                db.execute("UPDATE relay_exchange SET duplicates=duplicates+1 WHERE id=?", (plan.key,))
            if not same:
                db.execute("INSERT INTO relay_answer VALUES(?,?,?,?,?,?,?,?)",
                           (request, mid, answer.sequence, answer.kind, payload, not (duplicate or conflict),
                            late or bool(current and current["kind"] == "result"), tokens))

    def _scan(self, client: Native, route: Route, row: sqlite3.Row) -> str | None:
        """Stage newest-first IDs. Return the proved boundary when ready to verify."""
        request = row["request"]
        with self.store._connect() as db:
            if not _current_read(db, row):
                return None
            boundary = _boundary(db, row)
        messages, cursor = client.page(route.session, row["cursor"])
        # Even an empty range can advance the checkpoint and release a return.
        client.verify(route)
        pending = []
        newest = None
        for item in messages:
            mid = identifier(wire._MESSAGE_ID, item["id"])
            if mid == boundary:
                cursor = None
                break
            # A later user turn can already be visible above an unfinished
            # reply. Retry this page in place before accepting anything newer.
            if item.get("type") == "assistant" and not item.get("finish"):
                raise core.Unavailable("relay_unfinished_reply")
            if newest is None and (item.get("type") == "user" or item.get("finish") is not None):
                newest = mid
            text = candidate_text(item)
            # A different answer may cite this request as evidence. Only its
            # own request field can enroll the ID in the verification queue.
            if not text or not text.lstrip().startswith("{"):
                continue
            try:
                value = wire._json(text)
            except (ValueError, RecursionError):
                if re.search(r'"request"\s*:\s*"' + request + '"', text):
                    raise core.Invalid("relay_malformed_answer") from None
                continue
            if isinstance(value, dict) and value.get("request") == request:
                pending.append((request, mid))
        else:
            if cursor is None:
                raise core.Unavailable("relay_missing_boundary")
        # The drain marker cannot be a native cursor. A racing reader must not
        # append a page to a scan another tick already advanced.
        with self.store._connect(write=True) as db:
            if not _current_read(db, row):
                # Even an unchanged boundary may have a newer streaming hold.
                return None
            if not db.execute("UPDATE relay_send SET cursor=?,hold='scanning' WHERE request=? AND cursor IS ?",
                              (cursor or ":verify", request, row["cursor"])).rowcount:
                return None
            if row["cursor"] is None:
                # Remember the leading ID, not the unrelated messages. After
                # multiple pages check the head once more before a digest.
                db.execute("INSERT OR REPLACE INTO relay_scan VALUES(?,?,?,?)",
                           (request, boundary, newest or boundary, cursor is not None))
            db.executemany("INSERT OR IGNORE INTO relay_pending(request,message) VALUES(?,?)", pending)
            if cursor is not None or _finish_scan(db, request, boundary):
                return None
        return boundary

    def _collect(self, plan: Plan, route: Route, row: sqlite3.Row, worker: ic.Activation | None) -> None:
        client = self.hosts[route.host]
        request = row["request"]
        if self.authority.current(plan, route) is not True:
            raise core.Conflict("relay_stale_revision")
        client.verify(route, worker)
        boundary = None
        if row["cursor"] != ":verify":
            boundary = self._scan(client, route, row)
            if boundary is None:
                return
        with self.store._connect() as db:
            # A competing tick may already be collecting the next range.
            # Its newest page is not ready for oldest-first verification.
            pending = db.execute("""SELECT p.message FROM relay_pending p JOIN relay_send s USING(request)
                JOIN relay_observation USING(request) WHERE request=? AND generation=? AND s.cursor=':verify'
                ORDER BY p.position DESC LIMIT 16""", (request, row["generation"])).fetchall()
        for entry in pending:
            mid = entry["message"]
            data, tokens = client.answer(route, mid, row["since"], worker)
            self._record(plan, route, row, mid, Answer(**data), tokens)
        with self.store._connect(write=True) as db:
            if _current_read(db, row):
                _finish_scan(db, request, boundary)

    def _observe(self, plan: Plan, route: Route, row: sqlite3.Row, worker: ic.Activation | None) -> None:
        request = row["request"]
        if row["state"] != "consumed":
            prompt = l.object_value(wire._json(row["prompt"]))
            if route != plan.origin:
                if worker is not None and plan.operation == "assignment":
                    text, meta = wire._prompt(worker)
                    expected = {"id": worker.message_id, "text": text, "metadata": meta}
                else:
                    expected = _prompt(plan, route)
                core._require(l.canonical(expected) == row["prompt"], "relay_request_changed")
            since = self.hosts[route.host].observe(route, prompt, worker)
            with self.store._connect(write=True) as db:
                if not _current_read(db, row):
                    return
                db.execute("""UPDATE relay_send SET state=?,since=?,hold=NULL
                    WHERE request=? AND state!='consumed'""", ("queued" if since is None else "consumed", since, request))
                row = db.execute("SELECT * FROM relay_send JOIN relay_observation USING(request) WHERE request=?",
                                 (request,)).fetchone()
        if row["state"] == "consumed" and route != plan.origin:
            self._collect(plan, route, row, worker)

    def _readback(self, plan: Plan, route: Route, *, claimed_only: bool = False) -> None:
        request = plan.request(route)
        with self.store._connect(write=True) as db:
            if claimed_only and not db.execute(
                "SELECT 1 FROM relay_send WHERE request=? AND state='claimed'", (request,)
            ).fetchone():
                return
            row = _begin_read(db, request)
        if row is None:
            return
        try:
            self._observe(plan, route, row, self._worker(plan) if route != plan.origin else None)
        except UNAVAILABLE:
            with self.store._connect(write=True) as db:
                if _current_read(db, row):
                    db.execute("UPDATE relay_send SET hold='readback_unavailable' WHERE request=?", (request,))

    @staticmethod
    def _summary(db: sqlite3.Connection, plan: Plan, *, claimed: bool = False) -> Summary | None:
        # An interrupted observer cannot release a new digest on old facts.
        # After claim, a concurrent read alone is not a changed observation;
        # actual holds, conflicts and changed replies still stop delivery.
        if db.execute("""SELECT 1 FROM relay_send LEFT JOIN relay_observation USING(request)
                WHERE exchange_id=? AND ordinal>0 AND (conflict OR hold IS NOT NULL OR cursor IS NOT NULL
                OR (? AND state='consumed' AND scanned IS NOT 1)) LIMIT 1""",
                      (plan.key, not claimed)).fetchone():
            return None
        replies = {r: row for r in plan.recipients if (row := _latest(db, plan.request(r))) is not None}
        done = sum(row["kind"] == "result" for row in replies.values())
        needs = sum(row["kind"] in ("blocker", "question", "finding") for row in replies.values())
        total = len(plan.recipients)
        if not needs and done != total:
            return None
        text = f"{done}/{total} results, {needs} need attention, {total-done-needs} outstanding."
        return text, {r: (row["message"], row["since"], row["payload"])
                      for r, row in replies.items() if row["kind"] != "progress"}

    def _check_send(self, plan: Plan, route: Route, summary: Summary | None, approved: Check) -> Native:
        """Repeat the same native checks before spending a wake and before posting."""
        client = self.hosts[route.host]
        if not client.available(route, ic._native_id("msg_", plan.request(route))):
            raise core.Unavailable("relay_busy")
        # Availability includes several GETs. Rebind both ends afterwards.
        if summary is None:
            self.hosts[plan.origin.host].verify(plan.origin)
        else:
            for peer in plan.recipients:
                source = self.hosts[peer.host]
                if peer in summary[1]:
                    mid, since, payload = summary[1][peer]
                    data, _ = source.answer(peer, mid, since, self._worker(plan))
                    core._require(l.canonical(data) == payload, "relay_answer_changed")
                else:
                    source.verify(peer, self._worker(plan))
        client.verify(route, self._worker(plan) if route != plan.origin else None)
        for source_route in plan.recipients if summary is not None else (plan.origin,):
            self._allow(plan, source_route, approved)
        return client

    def _claim(self, plan: Plan, route: Route, summary: Summary | None, approved: Check) -> dict | None:
        request, returning = plan.request(route), route == plan.origin
        with self.store._connect(write=True) as db:
            rows = db.execute("SELECT * FROM relay_send WHERE exchange_id=? ORDER BY ordinal",
                              (plan.key,)).fetchall()
            sent = sum(r["state"] != "pending" for r in rows) - int(plan.operation == "assignment")
            if (sent >= plan.wake_limit or any(r["conflict"] for r in rows)
                    or any(r["request"] == request and r["state"] != "pending" for r in rows)):
                return None
            if returning and any(r["ordinal"] and r["state"] not in ("queued", "consumed") for r in rows):
                return None
            if returning and (summary is None or self._summary(db, plan) != summary):
                return None
            prompt = _prompt(plan, route, summary[0] if summary else None)
            self._allow(plan, route, approved)
            changed = db.execute("""UPDATE relay_send SET state='claimed',prompt=?,hold=NULL
                WHERE request=? AND message=? AND state='pending'""",
                                 (l.canonical(prompt), request, prompt["id"])).rowcount
            core._require(changed == 1, "relay_claim")
        return prompt

    def _issue(self, plan: Plan, route: Route) -> None:
        request, returning = plan.request(route), route == plan.origin
        with self.store._connect() as db:
            if not db.execute("SELECT 1 FROM relay_send WHERE request=? AND state='pending'", (request,)).fetchone():
                return
            summary = None
            unconfirmed = []
            if returning:
                summary = self._summary(db, plan)
                if summary is None:
                    return
                unconfirmed = db.execute("""SELECT ordinal FROM relay_send
                    WHERE exchange_id=? AND ordinal>0 AND state='claimed'""", (plan.key,)).fetchall()
        # A request issued this tick may still have a pre-POST read in flight.
        # Prove queuing or consumption before spending the one return.
        for item in unconfirmed:
            self._readback(plan, plan.recipients[item["ordinal"] - 1], claimed_only=True)
        if unconfirmed:
            with self.store._connect() as db:
                summary = self._summary(db, plan)
                if summary is None:
                    return
        phase = "pending"
        try:
            with self.authority.guard(plan, "digest" if returning else "request") as approved:
                self._allow(plan, route, approved)
                if not returning:
                    self.hosts[plan.origin.host].verify(plan.origin)
                    self.hosts[route.host].verify(route, self._worker(plan))
                self._check_send(plan, route, summary, approved)
                prompt = self._claim(plan, route, summary, approved)
                if prompt is None:
                    return
                phase = "claimed"
                client = self._check_send(plan, route, summary, approved)
                # Serialize the final decision with observations, not the POST.
                with self.store._connect(write=True) as db:
                    if db.execute("""SELECT 1 FROM relay_send WHERE exchange_id=? AND
                            (conflict OR (request=? AND (state!='claimed' OR prompt!=?)))""",
                                  (plan.key, request, l.canonical(prompt))).fetchone():
                        raise core.Conflict("relay_claim_changed")
                    if returning and self._summary(db, plan, claimed=True) != summary:
                        raise core.Conflict("relay_summary_changed")
                    self._allow(plan, route, approved)
                client.post(route, prompt)
        except UNAVAILABLE:
            # Claims never revert. Only the sender that won this claim can
            # hold it; a delayed failure before reservation still owns pending.
            with self.store._connect(write=True) as db:
                db.execute("UPDATE relay_send SET hold='delivery_held' WHERE request=? AND state=?",
                           (request, phase))

    def step(self, key: str) -> dict:
        """One bounded controller tick, not a poll loop. A claimed send is read-only forever."""
        with self.store._connect() as db:
            plan = _read(db, key)
            legacy = db.execute("""SELECT count(*) FROM sqlite_master WHERE type='table'
                AND name IN ('relay_scan','relay_observation')""").fetchone()[0] != 2
        if legacy:
            with self.store._connect(write=True) as db:
                _initialize(db)
        routes = (*plan.recipients, plan.origin)
        for route in routes:
            self._readback(plan, route)
        for route in routes:
            self._issue(plan, route)
        return status(self.store, key)


class WorkerHandoffs:
    """Optional attachment to an already dispatched assignment, never another writer.

    Only the native owner can supply reviewed plans for new attachments. A retained
    request is observable without today's launch capability, even after revocation.
    """

    def __init__(self, hosts: Mapping[str, Native], authority: Authority,
                  selection: Callable[[ic.Activation], Plan | None], *, clock: Callable[[], int]):
        self.hosts, self.authority, self.selection, self.clock = hosts, authority, selection, clock
        self.unavailable: set[str] = set()

    def __call__(self, store: ic.ExecutionStore, activation: ic.Activation) -> None:
        try:
            self._attach(store, activation)
        except (*UNAVAILABLE, sqlite3.Error):
            # Attachment is optional. A missing route must not strand another
            # worker's readback or be interpreted as a controller failure.
            self.unavailable.add(activation.activation_id)
        else:
            self.unavailable.discard(activation.activation_id)

    def _attach(self, store: ic.ExecutionStore, activation: ic.Activation) -> None:
        key = l.digest(["assignment", activation.activation_id])
        runtime = Relay(store, self.hosts, self.authority, clock=self.clock)
        with store._connect() as db:
            retained = (db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='relay_exchange'").fetchone()
                        and db.execute("SELECT 1 FROM relay_exchange WHERE id=?", (key,)).fetchone())
        if not retained:
            plan = self.selection(activation)
            if plan is None:
                return
            core._require(plan.operation == "assignment" and plan.key == key, "relay_assignment_scope")
            runtime.start(plan)
        runtime.step(key)
