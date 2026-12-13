"""Offline projection of a raw GitHub Cloud issue read. No transport."""

from dataclasses import dataclass
import json
import re

from .render import _unique_object


@dataclass(frozen=True)
class NativeIssue:
    repository: str
    repository_id: int
    number: int
    issue_id: int
    node_id: str


def project_raw_issue(
    payload: bytes, *, response_status: int, response_url: str,
    verified_repository_id: int, expected: NativeIssue,
) -> str:
    """Project the exact Markdown body after checking identity and response provenance."""
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", expected.repository)
            or expected.repository.split("/")[1] in {".", ".."}
            or not expected.node_id
            or any(type(value) is not int or value <= 0 for value in (
                expected.repository_id, expected.number, expected.issue_id, verified_repository_id,
            ))):
        raise ValueError("github_invalid_issue_binding")
    if response_status != 200:
        raise ValueError("github_issue_unavailable")
    repo_url = f"https://api.github.com/repos/{expected.repository}"
    issue_url = f"{repo_url}/issues/{expected.number}"
    if response_url != issue_url or verified_repository_id != expected.repository_id:
        raise ValueError("github_issue_destination_mismatch")
    if not isinstance(payload, bytes) or not 0 < len(payload) <= 1024 * 1024:
        raise ValueError("github_raw_json_required")
    try:
        issue = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as error:
        raise ValueError("github_invalid_raw_json") from error
    if not isinstance(issue, dict) or "pull_request" in issue:
        raise ValueError("github_not_an_issue")
    if (issue.get("url") != issue_url or issue.get("repository_url") != repo_url
            or type(issue.get("id")) is not int or issue["id"] != expected.issue_id
            or type(issue.get("number")) is not int or issue["number"] != expected.number
            or issue.get("node_id") != expected.node_id):
        raise ValueError("github_issue_identity_mismatch")
    body = issue.get("body")
    if not isinstance(body, str):
        raise ValueError("github_raw_markdown_required")
    try:
        body.encode("utf-8")
    except UnicodeError as error:
        raise ValueError("github_raw_markdown_required") from error
    return body
