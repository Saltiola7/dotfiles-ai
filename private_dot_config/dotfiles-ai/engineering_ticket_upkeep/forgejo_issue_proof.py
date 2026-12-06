"""One-shot Forgejo issue proof, deliberately outside the writer and lifecycle."""

from dataclasses import dataclass, field
from datetime import datetime
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import stat
import re
from typing import Callable, Literal
from urllib.parse import urlsplit

from .forgejo_readback import NativeIssue, project_raw_issue
from .render import _unique_object

MAX_BODY = 1024 * 1024
OPERATION = "forgejo.issue.read"


@dataclass(frozen=True)
class Enrollment:
    issue: NativeIssue
    account: str
    operation: str = OPERATION


@dataclass(frozen=True)
class Permit:
    enrollment: Enrollment
    expires_at: datetime


@dataclass(frozen=True)
class Credential:
    enrollment: Enrollment
    token: str = field(repr=False)


@dataclass(frozen=True)
class Request:
    url: str
    authorization: str = field(repr=False)
    method: Literal["GET"] = "GET"


@dataclass(frozen=True)
class Response:
    status: int
    url: str
    body: bytes = field(repr=False)


def _endpoint(issue: NativeIssue) -> str | None:
    if (not re.fullmatch(r"https://[a-z0-9][a-z0-9.-]*(?::[0-9]{1,5})?", issue.origin)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", issue.repository)
            or any(type(value) is not int or value <= 0 for value in (
                issue.repository_id, issue.number, issue.issue_id,
            ))):
        return None
    try:
        if urlsplit(issue.origin).port == 0:
            return None
    except ValueError:
        return None
    return f"{issue.origin}/api/v1/repos/{issue.repository}/issues/{issue.number}"


def send_direct(request: Request) -> Response:
    """Perform one HTTPS GET using system TLS roots. No redirects or proxy discovery."""
    parsed = urlsplit(request.url)
    if (request.method != "GET" or parsed.scheme != "https" or not parsed.hostname
            or parsed.username is not None or parsed.query or parsed.fragment):
        raise ValueError("invalid_proof_request")
    conn = HTTPSConnection(parsed.hostname, parsed.port, timeout=5)
    try:
        conn.request("GET", parsed.path, headers={
            "Authorization": request.authorization, "Accept": "application/json",
        })
        response = conn.getresponse()
        body = response.read(MAX_BODY + 1) if response.status == 200 else b""
        return Response(response.status, request.url, body)
    finally:
        conn.close()


def prove(
    enrollments: tuple[Enrollment, ...], permits: tuple[Permit, ...], *,
    now: datetime, load: Callable[[Enrollment], Credential | None],
    send: Callable[[Request], Response],
    enabled: bool = False,
) -> str:
    """Use trusted enrollment and permit inputs. Return a stable, redacted result."""
    if not enabled or len(enrollments) != 1 or len(permits) != 1:
        return "held_authority"
    binding, permit = enrollments[0], permits[0]
    if (binding != permit.enrollment or binding.operation != OPERATION
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", binding.account)
            or now.utcoffset() is None or permit.expires_at.utcoffset() is None
            or now >= permit.expires_at):
        return "held_authority"
    endpoint = _endpoint(binding.issue)
    if endpoint is None:
        return "held_authority"
    try:
        credential = load(binding)
    except (OSError, ValueError):
        return "held_credential"
    if (credential is None or credential.enrollment != binding
            or not re.fullmatch(r"[A-Za-z0-9._~-]{1,4096}", credential.token)):
        return "held_credential"
    try:
        response = send(Request(endpoint, "token " + credential.token))
        if response.status != 200:
            return "held_status"
        project_raw_issue(
            response.body, response_status=response.status, response_url=response.url,
            verified_repository_id=binding.issue.repository_id, expected=binding.issue,
        )
    except (OSError, HTTPException):
        return "held_transport"
    except ValueError:
        return "held_readback"
    return "verified"


def _decode_credential(raw: bytes, binding: Enrollment) -> Credential | None:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        return None
    issue = binding.issue
    expected = {
        "schema_version": 1, "operation": binding.operation, "account": binding.account,
        "origin": issue.origin, "repository": issue.repository, "repository_id": issue.repository_id,
        "number": issue.number, "issue_id": issue.issue_id,
    }
    if (not isinstance(value, dict) or value.keys() != (expected.keys() | {"token"})
            or any(type(value[k]) is not type(v) or value[k] != v for k, v in expected.items())
            or not isinstance(value["token"], str)):
        return None
    return Credential(binding, value["token"])


def load_systemd(binding: Enrollment) -> Credential | None:
    """Use only the dedicated system service's fixed, read-only credential file."""
    directory = Path("/run/credentials/dbsctr-forgejo-issue-proof.service")
    if os.environ.get("CREDENTIALS_DIRECTORY") != str(directory):
        return None
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    parent = os.open(directory, flags | os.O_DIRECTORY)
    try:
        fd = os.open("forgejo-issue-read", flags | os.O_NONBLOCK, dir_fd=parent)
    finally:
        os.close(parent)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o400
                or not 0 < info.st_size <= 8192):
            return None
        raw = stream.read(8193)
        if len(raw) != info.st_size:
            return None
    return _decode_credential(raw, binding)
