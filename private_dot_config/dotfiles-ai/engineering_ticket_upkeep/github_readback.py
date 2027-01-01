"""Offline projection of a raw GitHub Cloud issue read. No transport."""

from dataclasses import dataclass
from datetime import datetime
import json
import re

from .declaration import Destination
from .reconciliation import Issue, StoryKey
from .render import _unique_object
from .story_effects import NativeStory, Workflow, digest


@dataclass(frozen=True)
class NativeIssue:
    repository: str
    repository_id: int
    number: int
    issue_id: int
    node_id: str


def _read_issue(
    payload: bytes, *, response_status: int, response_url: str,
    verified_repository_id: int, expected: NativeIssue,
) -> tuple[dict, str]:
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
    if (not isinstance(issue, dict) or "pull_request" in issue
            or issue.get("html_url") == f"https://github.com/{expected.repository}/pull/{expected.number}"):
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
    return issue, body


def project_raw_issue(
    payload: bytes, *, response_status: int, response_url: str,
    verified_repository_id: int, expected: NativeIssue,
) -> str:
    """Project the exact Markdown body after checking identity and response provenance."""
    _, body = _read_issue(
        payload, response_status=response_status, response_url=response_url,
        verified_repository_id=verified_repository_id, expected=expected,
    )
    return body


def _labels(value: object) -> frozenset[str]:
    if not isinstance(value, list):
        raise ValueError("github_invalid_issue_labels")
    labels: dict[str, str] = {}
    for item in value:
        name = item.get("name") if isinstance(item, dict) else None
        if (not isinstance(name, str) or not name or name != name.strip()
                or not name.isprintable() or name.casefold() in labels):
            raise ValueError("github_invalid_issue_labels")
        labels[name.casefold()] = name
    return frozenset(labels.values())


def _updated_at(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|\+00:00)", value,
    ):
        raise ValueError("github_invalid_issue_updated_at")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("github_invalid_issue_updated_at") from None
    return value


def project_mapped_issue(
    payload: bytes, *, response_status: int, response_url: str,
    verified_repository_id: int, expected: NativeIssue,
    key: StoryKey, workflow: Workflow | None = None,
    excluded_numbers: frozenset[int] = frozenset({439}),
) -> NativeStory:
    """Observe an approved mapping; a single issue cannot establish complete coverage."""
    if expected.number == 439 or expected.number in excluded_numbers:
        raise ValueError("github_excluded_issue")
    destination = Destination("github", "https://github.com", repository=expected.repository)
    if (key.destination != destination.issue_identity()
            or not all(isinstance(part, str) and part.strip() for part in (key.consumer, key.work_id))):
        raise ValueError("github_issue_identity_mismatch")
    issue, body = _read_issue(
        payload, response_status=response_status, response_url=response_url,
        verified_repository_id=verified_repository_id, expected=expected,
    )
    title, state = issue.get("title"), issue.get("state")
    if not isinstance(title, str) or not title.strip() or not title.isprintable():
        raise ValueError("github_invalid_issue_title")
    if state not in ("open", "closed"):
        raise ValueError("github_invalid_issue_state")
    labels = _labels(issue.get("labels"))
    revision = digest((vars(expected), state, sorted(labels), _updated_at(issue.get("updated_at")), title, body))
    story = NativeStory(
        Issue(key, str(expected.number), revision, state == "closed", exact=True,
              fields=frozenset({("title", title), ("description", body)})),
        str(expected.issue_id), "issue", labels=labels,
    )
    if workflow is not None:
        if (len({status for status, _ in workflow}) != len(workflow)
                or len({label.casefold() for _, label in workflow}) != len(workflow)
                or story.lifecycle(workflow) is None):
            raise ValueError("github_unmapped_lifecycle")
    return story
