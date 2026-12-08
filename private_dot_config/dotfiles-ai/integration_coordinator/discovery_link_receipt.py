"""Separate private Discovery custody for an exact GitHub link/read receipt.

Unwired. Only a trusted Discovery owner may supply approval or select the
current receipt and issuer policy. A content digest itself is not consent.
"""

from dataclasses import dataclass
import re
from typing import Callable

from engineering_ticket_upkeep.github_link_read import Link, Receipt
from engineering_ticket_upkeep.github_public_link import read_public_link

from .discovery_approval import _read, _write
from .lifecycle import Custody

_KIND = "discovery_github_issue_link_read"
_HASH = re.compile(r"[a-f0-9]{64}")


def issue_link(
    store: Custody, link: Link, issuer_revision: str, *,
    approve_exact: Callable[[bytes, str], bool],
) -> Receipt:
    """Internal only. Retain the exact approval after the owner attests it."""
    payload = link.signed_bytes()
    if (len(payload) > 4096 or not _HASH.fullmatch(issuer_revision)
            or approve_exact(payload, issuer_revision) is not True):
        raise ValueError("link_discovery_approval_unavailable")
    identity = _write(store, _KIND, {
        "issuer_revision": issuer_revision, "canonical_link": payload.decode("ascii"),
    })
    return Receipt(link, identity.encode("ascii"))


@dataclass(frozen=True)
class LinkVerifier:
    """Verify one receipt selected by the trusted owner, not by the request."""

    store: Custody
    current_issuer_revision: str
    selected_receipts: tuple[str, ...]

    def __call__(self, payload: bytes, proof: bytes) -> bool:
        if (len(self.selected_receipts) != 1
                or not _HASH.fullmatch(self.current_issuer_revision) or len(payload) > 4096):
            return False
        try:
            identity = proof.decode("ascii")
            if identity != self.selected_receipts[0] or not _HASH.fullmatch(identity):
                return False
            return _read(self.store, _KIND, identity) == {
                "issuer_revision": self.current_issuer_revision,
                "canonical_link": payload.decode("ascii"),
            }
        except (OSError, ValueError, RecursionError):
            return False


@dataclass(frozen=True)
class CurrentLinkSelection:
    """Current exact scope and receipt locators from an authenticated owner."""

    link: Link
    issuer_revision: str
    selected_receipts: tuple[str, ...]


def consume_public_link(
    store: Custody, request: Link, *,
    select_current: Callable[[], CurrentLinkSelection | None],
    enabled: bool = False,
) -> str:
    """Opt-in composition seam, not a dispatcher route or authorization issuer."""
    if enabled is not True:
        return "held_authority"
    try:
        current = select_current()
        if (current is None or current.link != request
                or len(current.selected_receipts) != 1
                or not _HASH.fullmatch(current.selected_receipts[0])):
            return "held_authority"
        proof = current.selected_receipts[0].encode("ascii")
    except (OSError, ValueError, RuntimeError):
        return "held_authority"
    return read_public_link(
        request, current.link.scope_sha256, (Receipt(current.link, proof),),
        verify_discovery=LinkVerifier(store, current.issuer_revision, current.selected_receipts),
        enabled=True,
    )
