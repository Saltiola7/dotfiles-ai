"""Unwired read-only GitHub Discovery link. Trust and GET are injected separately."""

from dataclasses import dataclass, field
import json
import re
from typing import Callable

from .github_readback import NativeIssue, project_raw_issue


@dataclass(frozen=True)
class Link:
    work_id: str
    scope_sha256: str
    native: NativeIssue

    def signed_bytes(self) -> bytes:
        """Canonical domain-separated payload for an independently trusted issuer."""
        i = self.native
        return json.dumps(
            ["dbsctr.discovery.github.issue.link_read.v1", self.work_id, self.scope_sha256,
             "https://github.com", i.repository, i.repository_id, i.number, i.issue_id, i.node_id],
            separators=(",", ":"), ensure_ascii=True,
        ).encode("ascii")


@dataclass(frozen=True)
class Receipt:
    link: Link
    proof: bytes = field(repr=False)


@dataclass(frozen=True)
class ReadResult:
    status: int
    response_url: str
    independently_verified_repository_id: int
    body: bytes = field(repr=False)


def link_read(
    request: Link, current_scope_sha256: str, receipts: tuple[Receipt, ...], *,
    verify_discovery: Callable[[bytes, bytes], bool],
    get_issue: Callable[[str], ReadResult],
    enabled: bool = False,
) -> str:
    """One exact issue read, with no coordinator, search, fallback or write surface.

    The verifier must authenticate an eligible, current Discovery issuer and reject
    revoked authority. No runtime verifier or transport is supplied by this module.
    """
    if enabled is not True or len(receipts) != 1 or receipts[0].link != request:
        return "held_authority"
    i = request.native
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/_.-]{0,511}", request.work_id)
            or not re.fullmatch(r"[a-f0-9]{64}", current_scope_sha256)
            or request.scope_sha256 != current_scope_sha256
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", i.repository)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", i.node_id)
            or any(type(value) is not int or value <= 0 for value in (
                i.repository_id, i.number, i.issue_id,
            ))):
        return "held_authority"
    proof = receipts[0].proof
    if not isinstance(proof, bytes) or not 0 < len(proof) <= 4096:
        return "held_authority"
    try:
        if verify_discovery(request.signed_bytes(), proof) is not True:
            return "held_authority"
    except (OSError, ValueError, RuntimeError):
        return "held_authority"
    url = f"https://api.github.com/repos/{i.repository}/issues/{i.number}"
    try:
        result = get_issue(url)
        project_raw_issue(
            result.body, response_status=result.status, response_url=result.response_url,
            verified_repository_id=result.independently_verified_repository_id, expected=i,
        )
    except (OSError, ValueError, RuntimeError):
        return "held_readback"
    return "verified_link_read"
