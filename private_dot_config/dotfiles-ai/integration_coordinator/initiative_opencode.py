"""Bound OpenCode v2 session and queue writer for approved Initiative activations."""

from __future__ import annotations

from base64 import b64encode
from collections.abc import Callable
from dataclasses import dataclass
import http.client
import json
import re
import time
from typing import Protocol
from urllib.parse import urlsplit

from . import core
from .initiative_controller import Activation, NativeDispatch, NativeRelease, NativeSession


_MAX_RESPONSE = 2 * 1024 * 1024
_SECONDS = 5.0
_DELIVERY_SECONDS = 15.0
_SESSION_ID = r"ses_[A-Za-z0-9]{1,80}"
_MESSAGE_ID = r"msg_[A-Za-z0-9]{1,80}"
_SESSION_ROUTE = rf"/api/session/{_SESSION_ID}"
_ACTIVE_ROUTE = "/api/session/active"
_INBOX_ROUTE = _SESSION_ROUTE + "/inbox"
_MODEL_ROUTE = "/api/model"
_MESSAGE_ROUTE = _SESSION_ROUTE + "/message/" + _MESSAGE_ID
_PAGE = r"\?limit=16(?:&cursor=[A-Za-z0-9_=-]{1,512})?"
_INVENTORY_ROUTE = r"/api/session" + _PAGE + r"(?:&archived=true)?"
_ANSWERS_ROUTE = _SESSION_ROUTE + "/message" + _PAGE
# Permissions an operator answered "always" for. Listing and removal are the only effects here.
SAVED_ROUTE = "/api/permission/saved"
SAVED_ID = r"[A-Za-z0-9_-]{1,128}"
PROJECT_ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}"
_SAVED_MEMBER_ROUTE = SAVED_ROUTE + "/" + SAVED_ID


def project_id(value: object) -> str:
    core._require(isinstance(value, str) and re.fullmatch(PROJECT_ID, value) is not None,
                  "opencode_project_id")
    assert isinstance(value, str)
    return value


@dataclass(frozen=True, slots=True)
class Qualification:
    origin: str
    pid: int
    version: str
    writer_digest: str

    def __post_init__(self) -> None:
        _endpoint(self.origin)
        core._integer(self.pid)
        core._require(isinstance(self.version, str)
                      and re.fullmatch(r"2\.[0-9]{1,5}\.[0-9]{1,5}", self.version) is not None,
                      "opencode_writer_version")
        core._digest(self.writer_digest)


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    value: object


class Transport(Protocol):
    def qualification(self) -> Qualification: ...

    def request(self, method: str, path: str, payload: dict[str, object] | None = None) -> Response: ...


def _endpoint(origin: str) -> tuple[str, int]:
    core._require(isinstance(origin, str), "opencode_loopback_origin")
    try:
        parsed = urlsplit(origin)
        host, port = parsed.hostname, parsed.port
    except ValueError:
        raise core.Invalid("opencode_loopback_origin") from None
    expected_host = "[::1]" if host == "::1" else "127.0.0.1"
    if (host not in {"127.0.0.1", "::1"} or port is None or port == 0
            or origin != f"http://{expected_host}:{port}"):
        raise core.Invalid("opencode_loopback_origin")
    return host, port


def _json(raw: bytes | str) -> object:
    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def invalid_constant(_: str) -> object:
        raise ValueError("invalid JSON constant")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)


class LoopbackTransport:
    """Authenticated, bounded HTTP to one already-qualified local service."""

    def __init__(self, approved: Qualification, password: str, *, project: str | None = None) -> None:
        self._approved = approved
        self._host, self._port = _endpoint(approved.origin)
        core._require(isinstance(password, str) and 0 < len(password) <= 4096,
                      "opencode_loopback_credential")
        self._credential = "Basic " + b64encode(("opencode:" + password).encode()).decode("ascii")
        self._project = None if project is None else project_id(project)

    def bind_project(self, project: str) -> None:
        self._project = project_id(project)

    def qualification(self) -> Qualification:
        response = self.request("GET", "/api/info")
        info = response.value
        if (response.status != 200 or not isinstance(info, dict)
                or type(info.get("pid")) is not int or info["pid"] != self._approved.pid
                or info.get("version") != self._approved.version):
            raise core.Unavailable("opencode_service_binding_changed")
        return self._approved

    def request(self, method: str, path: str, payload: dict[str, object] | None = None) -> Response:
        if method == "GET":
            saved = self._project is not None and path == SAVED_ROUTE + "?projectID=" + self._project
            core._require(payload is None and (path in {"/api/info", _MODEL_ROUTE, _ACTIVE_ROUTE} or saved
                          or any(re.fullmatch(route, path) is not None
                                 for route in (_SESSION_ROUTE, _INBOX_ROUTE, _MESSAGE_ROUTE,
                                               _INVENTORY_ROUTE, _ANSWERS_ROUTE))), "opencode_writer_route")
        elif method == "PATCH":
            core._require(payload == {"delivery": "steer"}
                          and re.fullmatch(_INBOX_ROUTE + "/" + _MESSAGE_ID, path) is not None,
                          "opencode_writer_route")
        elif method == "DELETE":
            core._require(self._project is not None and payload is None
                          and re.fullmatch(_SAVED_MEMBER_ROUTE, path) is not None,
                          "opencode_writer_route")
        else:
            core._require(method == "POST" and isinstance(payload, dict) and (path == "/api/session"
                          or re.fullmatch(_SESSION_ROUTE + "/prompt", path) is not None), "opencode_writer_route")
        headers = {"Authorization": self._credential, "Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=True, allow_nan=False).encode("utf-8")
            core._require(len(body) <= 8192, "opencode_writer_body")
            headers["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection(self._host, self._port, timeout=_SECONDS)
        deadline = time.monotonic() + _SECONDS
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            data = bytearray()
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError("native response deadline")
                chunk = response.read1(min(65536, _MAX_RESPONSE + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > _MAX_RESPONSE:
                    raise ValueError("native response too large")
            if not data:
                return Response(response.status, None)
            media_type = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
            if media_type != "application/json":
                raise ValueError("unexpected native response type")
            return Response(response.status, _json(bytes(data)))
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            raise core.Unavailable("opencode_native_response_unavailable") from None
        finally:
            connection.close()


def _data(response: Response) -> dict[str, object]:
    if response.status != 200 or not isinstance(response.value, dict):
        raise core.Unavailable("opencode_native_response_unavailable")
    data = response.value.get("data")
    if not isinstance(data, dict):
        raise core.Unavailable("opencode_native_response_unavailable")
    return data


def _session(data: dict[str, object], activation: Activation) -> NativeSession:
    checkout, agent = activation.launch.checkout, activation.launch.agent
    location = data.get("location")
    if (data.get("id") != activation.session_id or data.get("agent") != agent
            or not isinstance(location, dict) or location.get("directory") != checkout
            or data.get("parentID") is not None or location.get("subpath") not in (None, "")
            or data.get("subpath") not in (None, "")):
        raise core.Ambiguous("opencode_session_identity_unconfirmed")
    lifetime = data.get("time")
    if isinstance(lifetime, dict) and lifetime.get("archived") is not None:
        raise core.Ambiguous("opencode_session_archived")
    return NativeSession(activation.session_id, checkout, agent)


def _prompt(activation: Activation) -> tuple[str, dict[str, str]]:
    text = (f"Continue the approved DBSCTR Initiative activation {activation.activation_id}. "
            "Resolve its exact launch and scope from the private coordinator.")
    return text, {"dbsctrInitiativeActivation": activation.activation_id}


def _matches_prompt(item: object, activation: Activation, delivery: tuple[str, ...] | None = ("queue",)) -> bool:
    if not isinstance(item, dict) or item.get("type") != "user" or item.get("id") != activation.message_id:
        return False
    if delivery is None:
        # Session.Message.User is scoped by the verified session's exact GET
        # path. It omits sessionID; never accept a contradictory echo.
        if ("delivery" in item or "payload" in item
                or item.get("sessionID", activation.session_id) != activation.session_id):
            return False
        payload = item
    else:
        if item.get("sessionID") != activation.session_id or item.get("delivery") not in delivery:
            return False
        payload = item.get("payload")
    text, metadata = _prompt(activation)
    return (isinstance(payload, dict) and payload.get("text") == text and payload.get("metadata") == metadata
            and all(payload.get(key) in (None, []) for key in ("files", "agents", "skills")))


class OpenCodeWriter:
    """Verify native identity and queue evidence for the controller's exact activation.

    Parked, released and delivered are proven from the session inbox and its
    exact message, never from an event log. The proof therefore does not depend
    on the installed OpenCode release: a release that behaves differently fails
    closed at that step with a fixed reason.
    """

    def __init__(self, approved: Qualification, transport: Transport, *, managed: bool = False,
                 before_issue: Callable[[Activation], None] | None = None) -> None:
        core._require(type(approved) is Qualification and type(managed) is bool, "opencode_writer_unqualified")
        self._approved = approved
        self._transport = transport
        self._managed = managed
        self._before_issue = before_issue

    def _check(self, activation: Activation) -> None:
        core._require(type(activation) is Activation, "opencode_writer_activation_unqualified")
        if activation.writer_digest != self._approved.writer_digest or activation.managed != self._managed:
            raise core.Conflict("opencode_writer_activation_drift")
        try:
            witness = self._transport.qualification()
        except OSError:
            raise core.Unavailable("opencode_service_binding_unavailable") from None
        if witness != self._approved:
            raise core.Conflict("opencode_service_binding_changed")

    def _request(self, method: str, path: str, payload: dict[str, object] | None = None) -> Response:
        try:
            response = self._transport.request(method, path, payload)
        except OSError:
            raise core.Unavailable("opencode_native_response_unavailable") from None
        if type(response) is not Response:
            raise core.Unavailable("opencode_native_response_unavailable")
        return response

    def _issue(self, activation: Activation, method: str, path: str, payload: dict[str, object]) -> Response:
        if self._before_issue is not None:
            try:
                self._before_issue(activation)
            except (RuntimeError, OSError, ValueError, KeyError):
                raise core.Unavailable("opencode_issue_authority_unavailable") from None
        return self._request(method, path, payload)

    def observe_session(self, activation: Activation) -> NativeSession | None:
        self._check(activation)
        response = self._request("GET", f"/api/session/{activation.session_id}")
        native = response.value
        if (response.status == 404 and isinstance(native, dict) and native.get("_tag") == "SessionNotFoundError"
                and native.get("sessionID") == activation.session_id and isinstance(native.get("message"), str)):
            return None
        return _session(_data(response), activation)

    def create_session(self, activation: Activation) -> NativeSession:
        self._check(activation)
        payload: dict[str, object] = {
            "id": activation.session_id,
            "agent": activation.launch.agent,
            "location": {"directory": activation.launch.checkout},
        }
        try:
            _session(_data(self._issue(activation, "POST", "/api/session", payload)), activation)
            confirmed = self.observe_session(activation)
            if confirmed is None:
                raise core.Ambiguous("opencode_session_identity_unconfirmed")
            return confirmed
        except (core.Ambiguous, core.Conflict, core.Invalid, core.Unavailable):
            raise core.Ambiguous("opencode_session_create_unconfirmed") from None

    def _inbox(self, activation: Activation) -> list[dict[str, object]]:
        response = self._request("GET", f"/api/session/{activation.session_id}/inbox")
        data = response.value.get("data") if response.status == 200 and isinstance(response.value, dict) else None
        if not isinstance(data, list) or len(data) > 256 or not all(isinstance(item, dict) for item in data):
            raise core.Ambiguous("opencode_dispatch_inbox_unproved")
        return data

    def _require_parked(self, activation: Activation) -> None:
        """The exact prompt is the only waiting item and the session has not started."""
        waiting = self._inbox(activation)
        if len(waiting) != 1 or not _matches_prompt(waiting[0], activation):
            raise core.Ambiguous("opencode_dispatch_inbox_unproved")
        active = _data(self._request("GET", _ACTIVE_ROUTE))
        if activation.session_id in active:
            raise core.Ambiguous("opencode_dispatch_executed_before_release")

    def _started(self, activation: Activation) -> bool:
        response = self._request("GET", f"/api/session/{activation.session_id}/message/{activation.message_id}")
        if response.status == 404:
            return False
        data = response.value.get("data") if response.status == 200 and isinstance(response.value, dict) else None
        if not _matches_prompt(data, activation, delivery=None):
            raise core.Ambiguous("opencode_release_unconfirmed")
        return True

    def _queued(self, activation: Activation) -> dict[str, object] | None:
        matches = [item for item in self._inbox(activation) if item.get("id") == activation.message_id]
        if not matches:
            return None
        if len(matches) != 1 or not _matches_prompt(matches[0], activation, delivery=("queue", "steer")):
            raise core.Ambiguous("opencode_release_unconfirmed")
        return matches[0]

    def observe_dispatch(self, activation: Activation) -> NativeDispatch:
        if self.observe_session(activation) is None:
            raise core.Unavailable("opencode_dispatch_session_unavailable")
        if self._managed:
            self._require_parked(activation)
        elif self._queued(activation) is None and not self._started(activation):
            raise core.Ambiguous("opencode_dispatch_unconfirmed")
        return NativeDispatch(activation.session_id, activation.message_id, activation.activation_id)

    def dispatch(self, activation: Activation) -> NativeDispatch:
        if self.observe_session(activation) is None:
            raise core.Unavailable("opencode_dispatch_session_unavailable")
        text, metadata = _prompt(activation)
        payload: dict[str, object] = {
            "id": activation.message_id,
            "text": text,
            "metadata": metadata,
            "delivery": "queue",
            "resume": not self._managed,
        }
        path = f"/api/session/{activation.session_id}/prompt"
        try:
            admission = _data(self._issue(activation, "POST", path, payload))
            if not _matches_prompt(admission, activation):
                raise core.Ambiguous("opencode_dispatch_identity_unconfirmed")
            return self.observe_dispatch(activation)
        except (core.Ambiguous, core.Conflict, core.Invalid, core.Unavailable):
            raise core.Ambiguous("opencode_dispatch_unconfirmed") from None

    def observe_release(self, activation: Activation) -> NativeRelease | None:
        """None until the release takes effect; then whether the session has taken the prompt."""
        if not self._managed:
            raise core.Unavailable("opencode_managed_release_unavailable")
        if self.observe_session(activation) is None:
            raise core.Unavailable("opencode_dispatch_session_unavailable")
        entry = self._queued(activation)
        if entry is not None and entry.get("delivery") == "queue":
            return None
        return NativeRelease(activation.session_id, activation.message_id, activation.activation_id,
                             entry is None and self._started(activation))

    def release(self, activation: Activation) -> NativeRelease:
        if not self._managed or self.observe_dispatch(activation) is None:
            raise core.Unavailable("opencode_managed_release_unavailable")
        path = f"/api/session/{activation.session_id}/inbox/{activation.message_id}"
        try:
            response = self._issue(activation, "PATCH", path, {"delivery": "steer"})
            if response.status != 204 or response.value is not None:
                raise core.Ambiguous("opencode_release_response_unconfirmed")
            observed = self.observe_release(activation)
            deadline = time.monotonic() + _DELIVERY_SECONDS
            # Delivery usually follows at once; wait briefly so one call reports the settled state.
            while observed is not None and not observed.delivered and time.monotonic() < deadline:
                time.sleep(0.5)
                observed = self.observe_release(activation)
            if observed is None:
                raise core.Ambiguous("opencode_release_response_unconfirmed")
            return observed
        except (core.Ambiguous, core.Conflict, core.Invalid, core.Unavailable):
            raise core.Ambiguous("opencode_release_unconfirmed") from None
