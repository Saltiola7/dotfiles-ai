"""Keep Initiative diagnostics and one repair reservation in the existing journal."""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import json
from sqlite3 import Connection, OperationalError, SQLITE_BUSY, SQLITE_INTERRUPT, SQLITE_LOCKED
from typing import TYPE_CHECKING

from . import core, initiative_ci as ci, initiative_controller as controller, initiative_opencode as wire
from . import session_relay as relay
from .lifecycle import canonical, digest

if TYPE_CHECKING:
    from .initiative_repair import Request


@dataclass(frozen=True, slots=True)
class DecisionRef:
    """Original private locator. The display ID is only a correlation label."""

    exchange: str
    request: str
    message: str
    kind: str

    @property
    def display_id(self) -> str:
        return digest(["relay_decision", self.exchange, self.request, self.message])


@dataclass(frozen=True, slots=True)
class AssignmentRead:
    plan: relay.Plan
    state: str
    hold: str | None
    conflict: bool


@dataclass(frozen=True, slots=True)
class NoticeWindow:
    members: dict[str, tuple[DecisionRef, ...]]
    following: int | None = None


@dataclass(frozen=True, slots=True)
class View:
    executions: dict[str, controller.Execution]
    reports: dict[str, controller.Report]
    telemetry: dict[str, ci.Telemetry]
    verified_dependencies: frozenset[str]
    repair_used: int
    assignments: dict[str, AssignmentRead] | None = None
    event_sequence: int | None = None
    notice_watermark: int | None = None
    notices: NoticeWindow | None = None


@dataclass(frozen=True, slots=True)
class ReadBudget:
    deadline: float
    monotonic: Callable[[], float]

    def remaining(self) -> float:
        seconds = self.deadline - self.monotonic()
        if seconds <= 0:
            raise core.Unavailable("relay_deadline")
        return seconds

    def expired(self) -> int:
        return int(self.monotonic() >= self.deadline)


def _assignment(database: Connection, activation: controller.Activation) -> AssignmentRead | None:
    key = digest(["assignment", activation.activation_id])
    if database.execute("SELECT 1 FROM relay_exchange WHERE id=?", (key,)).fetchone() is None:
        return None
    plan = relay._read(database, key)
    if ((plan.operation, plan.activation, plan.task) != ("assignment", activation.activation_id, activation.slice_id)
            or plan.origin.agent not in {"build", "build-gpt", "build-claude", "swarm"}):
        raise core.Conflict("relay_assignment_changed")
    recipient, = plan.recipients
    if (recipient.session, recipient.agent) != (activation.session_id, activation.launch.agent):
        raise core.Conflict("relay_assignment_changed")
    rows = database.execute("""
        SELECT ordinal, request, message, state, hold, conflict FROM relay_send
        WHERE exchange_id=? ORDER BY ordinal LIMIT 3
    """, (key,)).fetchall()
    if (len(rows) != 2 or any((row["ordinal"], row["request"]) != (index, plan.request(route))
                              for index, (row, route) in enumerate(zip(rows, (plan.origin, recipient))))
            or rows[1]["message"] != activation.message_id):
        raise core.Conflict("relay_recipient_changed")
    worker = rows[1]
    core._require(worker["state"] in {"claimed", "queued", "consumed"}, "relay_assignment_state")
    return AssignmentRead(plan, worker["state"], worker["hold"], bool(worker["conflict"]))


def _notice_window(database: Connection, assignments: dict[str, AssignmentRead],
                   watermark: int, after: int) -> NoticeWindow:
    """Keyset read over the existing (request, message) index, including rejected rows."""
    requests = {row.plan.request(row.plan.recipients[0]): (member, row)
                for member, row in sorted(assignments.items())}
    start, message = "", ""
    if after:
        # The public continuation carries distance from the private watermark,
        # never a request or message key. Resolve the anchor by rowid once.
        anchor = database.execute("SELECT request,message FROM relay_answer WHERE rowid=?",
                                  (watermark - after + 1,)).fetchone()
        if anchor is None or anchor["request"] not in requests:
            raise core.Conflict("relay_status_snapshot_changed")
        start, message = anchor["request"], anchor["message"]
    remaining, last = 8, None
    members = {}
    for request, (member, assignment) in sorted(requests.items()):
        if request < start or database.execute("""
                SELECT 1 FROM relay_answer WHERE request=? AND accepted=1 AND kind='result'
        """, (request,)).fetchone() is not None:
            continue
        rows = database.execute("""
            SELECT rowid, message, sequence, kind, payload, accepted, late
            FROM relay_answer WHERE request=? AND message>? ORDER BY message LIMIT ?
        """, (request, message if request == start else "", remaining + 1)).fetchall()
        refs = []
        for row in rows[:remaining]:
            last = row["rowid"]
            if not row["accepted"] or row["late"] or row["kind"] not in {"blocker", "question"}:
                continue
            identifier = relay.identifier(wire._MESSAGE_ID, row["message"])
            answer = relay.Answer(**relay._fields(wire._json(row["payload"]), relay.Answer))
            core._require(assignment.state == "consumed" and (answer.request, answer.revision, answer.kind, answer.sequence)
                          == (request, assignment.plan.revision, row["kind"], row["sequence"]), "relay_stored_answer_changed")
            refs.append(DecisionRef(assignment.plan.key, request, identifier, answer.kind))
        if refs:
            members[member] = tuple(refs)
        if len(rows) > remaining:
            assert last is not None
            return NoticeWindow(members, watermark - last + 1)
        remaining -= len(rows)
    return NoticeWindow(members)


@dataclass(frozen=True, slots=True)
class Reservation:
    request: Request
    state: str


class Evidence:
    def __init__(self, journal: controller.ExecutionStore) -> None:
        self.journal = journal

    def initialize(self) -> None:
        """Add the evidence tables during write-side Resume. Status never migrates."""
        with self.journal._connect(write=True) as database:
            database.execute("""
                CREATE TABLE IF NOT EXISTS initiative_progress (
                    grant_id TEXT NOT NULL, slice_id TEXT NOT NULL,
                    activation_id TEXT, state TEXT NOT NULL, reason TEXT,
                    PRIMARY KEY (grant_id, slice_id)
                )
            """)
            database.execute("""
                CREATE TABLE IF NOT EXISTS initiative_ci (
                    activation_id TEXT PRIMARY KEY REFERENCES activation(id), payload BLOB NOT NULL
                )
            """)
            database.execute("""
                CREATE TABLE IF NOT EXISTS initiative_dependency (
                    grant_id TEXT NOT NULL, slice_id TEXT NOT NULL, proved INTEGER NOT NULL,
                    PRIMARY KEY (grant_id, slice_id)
                )
            """)
            database.execute("""
                CREATE TABLE IF NOT EXISTS initiative_repair (
                    grant_id TEXT PRIMARY KEY,
                    activation_id TEXT NOT NULL REFERENCES activation(id), request BLOB NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('reserved', 'claimed', 'settled')),
                    outcome BLOB
                )
            """)

    def report(self, grant_id: str, report: controller.Report) -> None:
        with self.journal._connect(write=True) as database:
            if report.slice_id is not None:
                database.execute("DELETE FROM initiative_progress WHERE grant_id=? AND slice_id=''", (grant_id,))
            activation_id = None if report.state == "target_busy" else report.activation_id
            database.execute("""
                INSERT INTO initiative_progress (grant_id, slice_id, activation_id, state, reason)
                VALUES (?, ?, ?, ?, ?) ON CONFLICT(grant_id, slice_id) DO UPDATE SET
                activation_id=excluded.activation_id, state=excluded.state, reason=excluded.reason
            """, (grant_id, report.slice_id or "", activation_id, report.state, report.reason))

    def dependency(self, grant_id: str, slice_id: str, proved: bool) -> bool:
        with self.journal._connect(write=True) as database:
            database.execute("""
                INSERT INTO initiative_dependency VALUES (?, ?, ?) ON CONFLICT(grant_id, slice_id)
                DO UPDATE SET proved=excluded.proved
            """, (grant_id, slice_id, proved))
        return proved

    def reverified_delivery(self, activation: controller.Activation) -> None:
        with self.journal._connect(write=True) as database:
            database.execute("""
                DELETE FROM initiative_progress WHERE grant_id=? AND slice_id=? AND activation_id=?
                AND reason='worker_delivery_unverified'
            """, (activation.grant_id, activation.slice_id, activation.activation_id))

    @staticmethod
    def _ci(database: Connection, activation_id: str) -> ci.Telemetry | None:
        row = database.execute("SELECT payload FROM initiative_ci WHERE activation_id=?", (activation_id,)).fetchone()
        return None if row is None else ci.Telemetry.load(row["payload"])

    def telemetry(self, activation_id: str) -> ci.Telemetry | None:
        with self.journal._connect() as database:
            return self._ci(database, activation_id)

    def observe(self, activation: controller.Activation, previous: ci.Telemetry | None,
                observed: ci.Telemetry) -> ci.Telemetry:
        with self.journal._connect(write=True) as database:
            current = self._ci(database, activation.activation_id)
            if current != previous and current is not None:
                return current
            database.execute("""
                INSERT INTO initiative_ci VALUES (?, ?) ON CONFLICT(activation_id)
                DO UPDATE SET payload=excluded.payload
            """, (activation.activation_id, canonical(asdict(observed))))
        return observed

    @contextmanager
    def _read_snapshot(self, budget: ReadBudget | None) -> Generator[Connection]:
        if budget is None:
            with self.journal._connect() as database:
                yield database
            return

        try:
            with self.journal._connect(timeout=min(0.05, budget.remaining())) as database:
                budget.remaining()
                database.set_progress_handler(budget.expired, 1000)
                yield database
                budget.remaining()
        except OperationalError as error:
            code = getattr(error, "sqlite_errorcode", 0) & 0xFF
            if code in (SQLITE_BUSY, SQLITE_LOCKED, SQLITE_INTERRUPT):
                budget.remaining()
                reason = "initiative_status_interrupted" if code == SQLITE_INTERRUPT else "initiative_status_busy"
                raise core.Unavailable(reason) from None
            raise

    def snapshot(self, grant_id: str, *, include_assignments: bool = False, notice_after: int = 0,
                 budget: ReadBudget | None = None) -> View:
        core._digest(grant_id)
        core._integer(notice_after, 0)
        with self._read_snapshot(budget) as database:
            database.execute("BEGIN")
            tables = {row["name"] for row in database.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
            executions = {}
            for row in database.execute("SELECT * FROM activation WHERE grant_id=? AND state <> 'superseded'", (grant_id,)):
                if budget is not None:
                    budget.remaining()
                if (execution := self.journal._decode(row)) is not None:
                    executions[execution.activation.slice_id] = execution
            reports = {}
            if "initiative_progress" in tables:
                for row in database.execute("SELECT * FROM initiative_progress WHERE grant_id=?", (grant_id,)):
                    identifier = row["slice_id"]
                    execution = executions.get(identifier)
                    if row["activation_id"] is None or (
                            execution is not None and execution.activation.activation_id == row["activation_id"]):
                        reports[identifier] = controller.Report(row["state"], identifier or None,
                                                                row["activation_id"], row["reason"])
            if "worker_result" in tables:
                for key, execution in executions.items():
                    if self.journal._result_conflicts(database, execution):
                        reports[key] = controller.Report("uncertain", key, execution.activation.activation_id,
                                                          "worker_result_conflict")
                    elif self.journal._failed_delivery(database, execution):
                        reports[key] = controller.Report("blocked", key, execution.activation.activation_id,
                                                          controller.PUSH_FAILURE_REASON)
            telemetry = {}
            if "initiative_ci" in tables:
                telemetry = {key: value for key, execution in executions.items()
                             if (value := self._ci(database, execution.activation.activation_id)) is not None}
            dependencies = frozenset()
            if "initiative_dependency" in tables:
                dependencies = frozenset(row["slice_id"] for row in database.execute(
                    "SELECT slice_id FROM initiative_dependency WHERE grant_id=? AND proved=1", (grant_id,)))
            used = int("initiative_repair" in tables and database.execute(
                "SELECT 1 FROM initiative_repair WHERE grant_id=?", (grant_id,)).fetchone() is not None)
            assignments = None
            sequence = None
            watermark = None
            notices = None
            if include_assignments:
                assignments = {}
                if "relay_exchange" in tables:
                    for key, execution in executions.items():
                        if budget is not None:
                            budget.remaining()
                        if execution.activation.managed and (row := _assignment(database, execution.activation)):
                            if execution.state not in {"dispatched", "admitted", "delivered", "stopped"}:
                                raise core.Conflict("relay_assignment_changed")
                            assignments[key] = row
                sequence = database.execute("""
                    SELECT max(event.seq) FROM event JOIN activation ON event.activation_id=activation.id
                    WHERE activation.grant_id=?
                """, (grant_id,)).fetchone()[0]
                if "relay_answer" in tables:
                    watermark = database.execute("SELECT max(rowid) FROM relay_answer").fetchone()[0]
                if watermark is not None:
                    if budget is not None:
                        budget.remaining()
                    notices = _notice_window(database, assignments, watermark, notice_after)
                elif notice_after:
                    raise core.Conflict("relay_status_snapshot_changed")
            return View(executions, reports, telemetry, dependencies, used, assignments, sequence, watermark, notices)

    @staticmethod
    def _reservation(database: Connection, grant_id: str) -> Reservation | None:
        from .initiative_repair import Request

        row = database.execute("SELECT * FROM initiative_repair WHERE grant_id=?", (grant_id,)).fetchone()
        if row is None:
            return None
        request = Request.load(json.loads(row["request"]))
        core._require((request.grant_id, request.activation_id) == (grant_id, row["activation_id"]),
                      "initiative_repair_reservation_changed")
        return Reservation(request, row["state"])

    def reservation(self, grant_id: str) -> Reservation | None:
        with self.journal._connect() as database:
            return self._reservation(database, grant_id)

    def _failed_admission(self, database: Connection, request: Request) -> None:
        execution = self.journal._decode(database.execute(
            "SELECT * FROM activation WHERE id=?", (request.activation_id,)).fetchone())
        telemetry = self._ci(database, request.activation_id)
        if (execution is None or execution.state != "admitted" or execution.admission is None
                or (execution.activation.grant_id, execution.activation.slice_id,
                    execution.admission.obligation_handle, execution.admission.ticket_handle)
                != (request.grant_id, request.slice_id, request.failure.obligation, request.failure.predecessor)
                or telemetry is None or not request.failure.matches(telemetry.observation)):
            raise core.Conflict("initiative_repair_predecessor_changed")

    def reserve(self, request: Request) -> bool:
        with self.journal._connect(write=True) as database:
            retained = self._reservation(database, request.grant_id)
            if retained is not None:
                if retained.request != request:
                    raise core.Conflict("initiative_repair_budget_spent")
                return False
            self._failed_admission(database, request)
            database.execute("INSERT INTO initiative_repair VALUES (?, ?, ?, 'reserved', NULL)",
                             (request.grant_id, request.activation_id, canonical(asdict(request))))
        return True

    def claim(self, request: Request) -> None:
        with self.journal._connect(write=True) as database:
            self._failed_admission(database, request)
            result = database.execute("""
                UPDATE initiative_repair SET state='claimed'
                WHERE grant_id=? AND request=? AND state='reserved'
            """, (request.grant_id, canonical(asdict(request))))
            if result.rowcount != 1:
                raise core.Conflict("initiative_repair_effect_claimed")

    def settle(self, request: Request, outcome: str, *, submitted: bool = True) -> None:
        core._digest(outcome)
        expected = "claimed" if submitted else "reserved"
        with self.journal._connect(write=True) as database:
            result = database.execute("""
                UPDATE initiative_repair SET state='settled', outcome=?
                WHERE grant_id=? AND request=? AND state=?
            """, (outcome, request.grant_id, canonical(asdict(request)), expected))
            if result.rowcount != 1:
                retained = database.execute(
                    "SELECT request, state, outcome FROM initiative_repair WHERE grant_id=?",
                    (request.grant_id,)).fetchone()
                if retained is None or tuple(retained) != (canonical(asdict(request)), "settled", outcome):
                    raise core.Conflict("initiative_repair_outcome_changed")
