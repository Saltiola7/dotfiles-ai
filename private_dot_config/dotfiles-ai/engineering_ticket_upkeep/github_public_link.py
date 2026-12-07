"""Unwired anonymous GitHub public link/read. No credential selection or writer."""

from http.client import HTTPSConnection, HTTPException
import json
from typing import Callable

from .github_link_read import Link, ReadResult, Receipt, link_read
from .render import _unique_object

HOST = "api.github.com"
ORIGIN = f"https://{HOST}"
_MAX_BODY = 1024 * 1024


def _get(path: str) -> bytes:
    # http.client does not follow redirects or read proxy/auth environment.
    connection = HTTPSConnection(HOST, timeout=5)
    try:
        connection.request("GET", path, headers={
            "Accept": "application/vnd.github.raw+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DBSCTR-public-link-read",
        })
        reply = connection.getresponse()
        if reply.status != 200:
            raise ValueError("github_public_read_unavailable")
        if reply.getheader("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("github_public_read_requires_json")
        body = reply.read(_MAX_BODY + 1)
        if not 0 < len(body) <= _MAX_BODY:
            raise ValueError("github_public_read_invalid_size")
        return body
    except HTTPException:
        raise ValueError("github_public_read_transport_held") from None
    finally:
        connection.close()


def read_public_link(
    request: Link, current_scope_sha256: str, receipts: tuple[Receipt, ...], *,
    verify_discovery: Callable[[bytes, bytes], bool],
    enabled: bool = False,
) -> str:
    """Verify the receipt first, then one public repository GET and one issue GET."""

    def get_issue(url: str) -> ReadResult:
        # The resolver validates all path components before invoking this callback.
        native = request.native
        repo_path = f"/repos/{native.repository}"
        issue_path = f"{repo_path}/issues/{native.number}"
        if url != ORIGIN + issue_path:
            raise ValueError("github_public_issue_url_mismatch")
        try:
            repo = json.loads(_get(repo_path).decode("utf-8"), object_pairs_hook=_unique_object)
        except RecursionError:
            raise ValueError("github_public_read_invalid_json") from None
        if (not isinstance(repo, dict) or repo.get("full_name") != native.repository
                or repo.get("url") != ORIGIN + repo_path
                or type(repo.get("id")) is not int or repo["id"] != native.repository_id
                or repo.get("private") is not False or repo.get("visibility") != "public"):
            raise ValueError("github_public_repository_mismatch")
        return ReadResult(200, url, repo["id"], _get(issue_path))

    return link_read(
        request, current_scope_sha256, receipts,
        verify_discovery=verify_discovery, get_issue=get_issue, enabled=enabled,
    )
