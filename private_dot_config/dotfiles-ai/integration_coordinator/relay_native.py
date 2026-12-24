"""Service-local OpenCode v2 readback for existing sessions. No session creation."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import re

from . import core, initiative_opencode as wire, lifecycle as l
from .initiative_controller import Activation


HOSTS = ("omarchy", "rhel")
UNAVAILABLE = (OSError, RuntimeError, ValueError, KeyError, TypeError, OverflowError, RecursionError)


def identifier(pattern: str, value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise core.Invalid("relay_identifier")
    return value


@dataclass(frozen=True, slots=True)
class Route:
    host: str
    service: str
    session: str
    agent: str
    binding: str

    def __post_init__(self) -> None:
        core._require(self.host in HOSTS, "relay_host")
        core._digest(self.service)
        core._digest(self.binding)
        identifier(wire._SESSION_ID, self.session)
        identifier(r"[A-Za-z0-9._-]{1,80}", self.agent)


def candidate_text(message: dict) -> str | None:
    """Identify a submitted reply before validating its native timestamps."""
    parts = message.get("content")
    if (message.get("type") != "assistant" or message.get("finish") != "stop"
            or not isinstance(parts, list) or any(not isinstance(p, dict)
                or p.get("type") not in ("reasoning", "text") for p in parts)):
        return None
    values = [p.get("text") for p in parts if p["type"] == "text"]
    return values[0] if len(values) == 1 and isinstance(values[0], str) else None


def final_text(message: dict) -> str | None:
    """Only one explicit text part in a completed answer, never tools or reasoning."""
    stamp = message.get("time")
    if (not isinstance(stamp, dict) or type(stamp.get("created")) is not int
            or type(stamp.get("completed")) is not int
            or not 0 < stamp["created"] <= stamp["completed"] <= core.MAX_INTEGER):
        return None
    return candidate_text(message)


class Native:
    def __init__(self, host: str, witness: wire.Qualification, transport: wire.Transport):
        core._require(host in HOSTS and type(witness) is wire.Qualification, "relay_service")
        self.host, self.witness, self.transport = host, witness, transport
        self.service = l.digest([host, asdict(witness)])

    def _read(self, path: str) -> wire.Response:
        # The service at the same endpoint can change between /api/info
        # and a GET, including a session lookup or a message-not-found.
        if self.transport.qualification() != self.witness:
            raise core.Unavailable("relay_service_changed")
        response = self.transport.request("GET", path)
        if self.transport.qualification() != self.witness:
            raise core.Unavailable("relay_service_changed")
        return response

    def _get(self, path: str) -> dict:
        response = self._read(path)
        if response.status != 200 or not isinstance(response.value, dict):
            raise core.Unavailable("relay_native_read")
        return response.value

    def activity(self) -> dict:
        return l.object_value(self._get("/api/session/active")["data"])

    def page(self, sid: str | None = None, cursor: str | None = None, *,
             archived: bool = False) -> tuple[list[dict], str | None]:
        path = "/api/session"
        if sid is not None:
            path += "/" + identifier(wire._SESSION_ID, sid) + "/message"
        path += "?limit=16"
        pattern = r"[A-Za-z0-9_=-]{1,512}"
        if cursor is not None:
            path += "&cursor=" + identifier(pattern, cursor)
        if archived:
            core._require(sid is None, "relay_archive_search_only")
            path += "&archived=true"
        page = self._get(path)
        data, cursors = page["data"], l.object_value(page["cursor"])
        core._require(isinstance(data, list) and len(data) <= 16
                      and all(isinstance(v, dict) for v in data), "relay_page")
        following = cursors.get("next")
        if following is not None:
            following = identifier(pattern, following)
            core._require(bool(data) and following != cursor, "relay_pagination")
        return data, following

    def _session(self, sid: str) -> tuple[Route, dict]:
        path = "/api/session/" + identifier(wire._SESSION_ID, sid)
        row = l.object_value(self._get(path)["data"])
        times, location, model = (l.object_value(row[k]) for k in ("time", "location", "model"))
        core._require(row["id"] == sid and times.get("archived") is None
                      and all(row.get(k) is None for k in ("parentID", "parent", "fork"))
                      and row.get("subpath") in (None, "") and location.get("subpath") in (None, ""),
                      "relay_top_level")
        core._integer(times["created"])
        for field in ("providerID", "id"):
            l.text(model[field])
        project = wire.project_id(row.get("projectID"))
        binding = l.digest([times["created"], project, l.text(location["directory"], 4096), model])
        return Route(self.host, self.service, sid, l.text(row["agent"]), binding), row

    def route(self, sid: str) -> Route:
        return self._session(sid)[0]

    def verify(self, route: Route, worker: Activation | None = None) -> dict:
        actual, row = self._session(route.session)
        if actual != route:
            raise core.Conflict("relay_route_changed")
        if worker is not None:
            wire._session(row, worker)
            core._require(worker.writer_digest == self.witness.writer_digest, "relay_writer_changed")
        return row

    def _inbox(self, route: Route) -> list[dict]:
        rows = self._get(f"/api/session/{route.session}/inbox")["data"]
        core._require(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "relay_inbox")
        return rows

    def available(self, route: Route, message: str) -> bool:
        self.verify(route)
        if route.session in self.activity() or self._inbox(route):
            return False
        # A lost or replaced journal must not turn a retained item into a fresh wake.
        path = f"/api/session/{route.session}/message/" + identifier(wire._MESSAGE_ID, message)
        response = self._read(path)
        return (response.status == 404 and isinstance(response.value, dict)
                and response.value.get("_tag") == "MessageNotFoundError")

    def post(self, route: Route, prompt: dict) -> None:
        # The caller owns the claim and live permission guard. Only GET proves delivery.
        self.transport.request("POST", f"/api/session/{route.session}/prompt", prompt)

    def message(self, sid: str, mid: str) -> dict:
        path = "/api/session/" + identifier(wire._SESSION_ID, sid) + "/message/" + identifier(wire._MESSAGE_ID, mid)
        item = l.object_value(self._get(path)["data"])
        core._require(item.get("id") == mid and item.get("sessionID", sid) == sid, "relay_message")
        return item

    def observe(self, route: Route, prompt: dict, worker: Activation | None = None) -> int | None:
        """None means positively queued. A timestamp means exact consumed readback."""
        self.verify(route, worker)
        rows = [row for row in self._inbox(route) if row.get("id") == prompt["id"]]
        if rows:
            core._require(len(rows) == 1 and rows[0].get("sessionID") == route.session
                          and rows[0].get("delivery") == "queue", "relay_queued")
            row = rows[0]
            payload = l.object_value(row["payload"])
        else:
            row = self.message(route.session, prompt["id"])
            core._require("delivery" not in row and "payload" not in row, "relay_consumed")
            payload = row
        core._require(row.get("type") == "user" and payload.get("text") == prompt["text"]
                      and l.canonical(payload.get("metadata")) == l.canonical(prompt["metadata"])
                      and all(payload.get(k) in (None, []) for k in ("files", "agents", "skills")), "relay_payload")
        # The same service may have moved the session during either GET.
        self.verify(route, worker)
        if rows:
            return None
        created = l.object_value(row["time"])["created"]
        if type(created) is not int or not 0 < created <= core.MAX_INTEGER:
            raise core.Invalid("relay_native_timestamp")
        return created

    def answer(self, route: Route, mid: str, since: int, worker: Activation | None = None) -> tuple[dict, int | None]:
        item = self.message(route.session, mid)
        # Collection verifies the route before scanning. Rebind after the
        # exact GET so a concurrent move cannot validate an old answer.
        producer = self.verify(route, worker)
        text = final_text(item)
        core._require(text is not None and len(text.encode()) <= 2048 and item["time"]["created"] >= since
                      and item["agent"] == route.agent and item["model"] == producer["model"], "relay_answer")
        usage = item.get("tokens")
        total = usage.get("total") if isinstance(usage, dict) else None
        if text is None:
            raise core.Invalid("relay_missing_text")
        return l.object_value(wire._json(text)), total if type(total) is int and 0 <= total <= core.MAX_INTEGER else None
