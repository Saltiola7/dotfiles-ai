"""Offline projection of a raw Forgejo issue GET. No transport or board capability."""

from dataclasses import dataclass
import json
import re

from .render import _unique_object


@dataclass(frozen=True)
class NativeIssue:
    origin: str
    repository: str
    repository_id: int
    number: int
    issue_id: int


def project_raw_issue(
    payload: bytes, *, response_status: int, response_url: str,
    verified_repository_id: int, expected: NativeIssue,
) -> str:
    """Return the exact Markdown body of a bound issue on a root HTTPS instance."""
    if (not re.fullmatch(r"https://[a-z0-9][a-z0-9.-]*(?::[0-9]{1,5})?", expected.origin)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", expected.repository)
            or any(type(value) is not int or value <= 0 for value in (
                expected.repository_id, expected.number, expected.issue_id, verified_repository_id,
            ))):
        raise ValueError("forgejo_invalid_issue_binding")
    if response_status != 200:
        raise ValueError("forgejo_issue_unavailable")
    issue_url = f"{expected.origin}/api/v1/repos/{expected.repository}/issues/{expected.number}"
    if response_url != issue_url or verified_repository_id != expected.repository_id:
        raise ValueError("forgejo_issue_destination_mismatch")
    if not isinstance(payload, bytes) or not 0 < len(payload) <= 1024 * 1024:
        raise ValueError("forgejo_raw_json_required")
    try:
        issue = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as error:
        raise ValueError("forgejo_invalid_raw_json") from error
    if not isinstance(issue, dict) or "pull_request" not in issue or issue["pull_request"] is not None:
        raise ValueError("forgejo_not_a_verified_issue")
    repository = issue.get("repository")
    owner, name = expected.repository.split("/")
    if (not isinstance(repository, dict)
            or type(repository.get("id")) is not int or repository["id"] != expected.repository_id
            or repository.get("full_name") != expected.repository
            or repository.get("owner") != owner or repository.get("name") != name
            or issue.get("url") != issue_url
            or type(issue.get("id")) is not int or issue["id"] != expected.issue_id
            or type(issue.get("number")) is not int or issue["number"] != expected.number):
        raise ValueError("forgejo_issue_identity_mismatch")
    body = issue.get("body")
    if not isinstance(body, str):
        raise ValueError("forgejo_raw_markdown_required")
    try:
        body.encode("utf-8")
    except UnicodeError as error:
        raise ValueError("forgejo_raw_markdown_required") from error
    return body
