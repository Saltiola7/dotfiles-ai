"""Unwired issue-create candidate. Only injected transport; no credential or activation path."""

from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
from typing import Callable, Literal

from . import forgejo_readback, github_readback
from .core import Coverage, Issue, TrackerUnavailable
from .declaration import Destination
from .render import _unique_object

MAX_JSON = 1024 * 1024
PAGE_SIZE = 25
MAX_PAGES = 5
MAX_ROWS = 500
FORGEJO_MAX_ROWS = 100
GITHUB_MAX_SCANNED_ROWS = 5000
GITHUB_MAX_PAGES = GITHUB_MAX_SCANNED_ROWS // PAGE_SIZE + 1


class PermissionDenied(TrackerUnavailable):
    """The provider refused this operation; never broaden credentials or retry."""


@dataclass(frozen=True)
class Reply:
    status: int
    url: str
    body: bytes = field(repr=False)


@dataclass(frozen=True)
class Binding:
    provider: Literal["github", "forgejo"]
    origin: str
    repository: str
    repository_id: int
    account: str


class IssueCreateCandidate:
    def __init__(
        self, binding: Binding, *, work_id: str, description: str,
        send: Callable[[str, str, bytes | None], Reply],
    ):
        if (binding.provider not in {"github", "forgejo"}
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*",
                                    binding.repository)
                or type(binding.repository_id) is not int or binding.repository_id <= 0
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", binding.account)
                or not re.fullmatch(r"https://[a-z0-9][a-z0-9.-]*", binding.origin)
                or (binding.provider == "github" and binding.origin != "https://github.com")):
            raise ValueError("invalid_issue_create_binding")
        if not work_id or len(work_id) > 512 or not description or len(description) > 64 * 1024:
            raise ValueError("invalid_issue_create_scope")
        self.binding = binding
        self.work_id = work_id
        self.description = description
        origin = "https://api.github.com" if binding.provider == "github" else binding.origin + "/api/v1"
        self.repository_url = f"{origin}/repos/{binding.repository}"
        self.collection = self.repository_url + "/issues"
        self.destination = Destination(binding.provider, binding.origin,
                                       repository=binding.repository).issue_identity()
        self._send = send
        self._pins: dict[str, tuple[int, int, str, str]] = {}

    def _title(self, work_id: str) -> str:
        identity = json.dumps([self.destination, self.binding.repository_id, work_id], separators=(",", ":"))
        return "DBSCTR work " + sha256(identity.encode()).hexdigest()

    @staticmethod
    def _json(raw: bytes) -> object:
        try:
            if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_JSON:
                raise ValueError()
            return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        except (ValueError, RecursionError):
            raise TrackerUnavailable("invalid_issue_json") from None

    @classmethod
    def _parse(cls, raw: bytes) -> dict:
        result = cls._json(raw)
        if not isinstance(result, dict):
            raise TrackerUnavailable("invalid_issue_object")
        return result

    def _scan_all_states(self) -> list[dict]:
        """Walk literal bounded pages; an empty page, not a short page, ends the scan."""
        repo = self._parse(self._request("GET", self.repository_url, None, 200).body)
        if (repo.get("full_name") != self.binding.repository
                or type(repo.get("id")) is not int or repo["id"] != self.binding.repository_id):
            raise TrackerUnavailable("issue_listing_repository_mismatch")
        size_parameter = "per_page" if self.binding.provider == "github" else "limit"
        rows: list[dict] = []
        ids: set[int] = set()
        numbers: set[int] = set()
        github = self.binding.provider == "github"
        page_limit = GITHUB_MAX_PAGES if github else MAX_PAGES
        issue_limit = MAX_ROWS if github else FORGEJO_MAX_ROWS
        for page in range(1, page_limit + 1):
            url = f"{self.collection}?state=all&{size_parameter}={PAGE_SIZE}&page={page}"
            data = self._json(self._request("GET", url, None, 200).body)
            if not isinstance(data, list) or len(data) > PAGE_SIZE:
                raise TrackerUnavailable("invalid_issue_page")
            if not data:
                return rows
            for row in data:
                if not isinstance(row, dict) or not isinstance(row.get("title"), str):
                    raise TrackerUnavailable("invalid_issue_list_row")
                native_id, number = row.get("id"), row.get("number")
                if (type(native_id) is not int or type(number) is not int
                        or native_id <= 0 or number <= 0 or native_id in ids or number in numbers
                        or row.get("url") != f"{self.collection}/{number}"):
                    raise TrackerUnavailable("unstable_issue_inventory")
                ids.add(native_id)
                numbers.add(number)
                if github and len(ids) > GITHUB_MAX_SCANNED_ROWS:
                    raise TrackerUnavailable("github_combined_inventory_budget_exceeded")
                if github and row.get("repository_url", self.repository_url) != self.repository_url:
                    raise TrackerUnavailable("issue_listing_repository_mismatch")
                if github and ("pull_request" in row
                               or row.get("html_url") == f"https://github.com/{self.binding.repository}/pull/{number}"):
                    pr = row.get("pull_request")
                    if (not isinstance(pr, dict)
                            or pr.get("url") != f"{self.repository_url}/pulls/{number}"):
                        raise TrackerUnavailable("ambiguous_github_pull_request_row")
                    continue
                rows.append(row)
                if len(rows) > issue_limit:
                    raise TrackerUnavailable("issue_inventory_budget_exceeded")
        raise TrackerUnavailable("issue_inventory_incomplete")

    def _request(self, method: str, url: str, body: bytes | None, status: int) -> Reply:
        try:
            reply = self._send(method, url, body)
        except (OSError, TimeoutError):
            raise TrackerUnavailable("issue_transport_outcome_unknown") from None
        if reply.url != url:
            raise TrackerUnavailable("unexpected_issue_response_origin")
        if reply.status in {401, 403}:
            raise PermissionDenied("issue_permission_denied")
        if reply.status != status:
            raise TrackerUnavailable("unexpected_issue_status")
        return reply

    def _pin(self, row: dict, title: str) -> tuple[int, int, str, str]:
        number, native_id, node = row.get("number"), row.get("id"), row.get("node_id", "")
        user = row.get("user")
        if (any(type(v) is not int or v <= 0 for v in (number, native_id))
                or not isinstance(number, int) or not isinstance(native_id, int)
                or not isinstance(node, str) or (self.binding.provider == "github" and not node)
                or not isinstance(user, dict) or user.get("login") != self.binding.account
                or row.get("title") != title or row.get("url") != f"{self.collection}/{number}"):
            raise TrackerUnavailable("issue_owner_or_identity_mismatch")
        return number, native_id, node, title

    def search(self, work_id: str) -> Coverage:
        self._pins.clear()
        if work_id != self.work_id:
            return Coverage(False)
        title = self._title(work_id)
        try:
            rows = self._scan_all_states()
            matches = [row for row in rows if row.get("title") == title]
            if len(matches) > 1:
                return Coverage(True, ambiguous=True)
            if not matches:
                return Coverage(True)
            pin = self._pin(matches[0], title)
            key = str(pin[0])
            self._pins[key] = pin
            # Confirm the independently listed native issue through an exact GET.
            issue = self.read(key)
            if issue.description != self.description:
                self._pins.clear()
                return Coverage(False)
            return Coverage(True, (issue,))
        except TrackerUnavailable:
            self._pins.clear()
            return Coverage(False)

    def create(self, work_id: str, description: str) -> None:
        if work_id != self.work_id or description != self.description:
            raise TrackerUnavailable("issue_create_scope_mismatch")
        title = self._title(work_id)
        body = json.dumps({"title": title, "body": description}, ensure_ascii=False).encode()
        if len(body) > 64 * 1024:
            raise TrackerUnavailable("issue_create_payload_too_large")
        reply = self._request("POST", self.collection, body, 201)
        pin = self._pin(self._parse(reply.body), title)
        key = str(pin[0])
        self._pins[key] = pin
        if self.read(key).description != description:
            raise TrackerUnavailable("issue_create_readback_mismatch")

    def read(self, key: str) -> Issue:
        if key not in self._pins:
            raise TrackerUnavailable("native_issue_not_pinned")
        number, native_id, node, title = self._pins[key]
        url = f"{self.collection}/{number}"
        result = self._request("GET", url, None, 200)
        if self._pin(self._parse(result.body), title) != self._pins[key]:
            raise TrackerUnavailable("native_issue_pin_changed")
        b = self.binding
        try:
            if b.provider == "github":
                description = github_readback.project_raw_issue(
                    result.body, response_status=result.status, response_url=result.url,
                    verified_repository_id=b.repository_id,
                    expected=github_readback.NativeIssue(b.repository, b.repository_id, number, native_id, node),
                )
            else:
                description = forgejo_readback.project_raw_issue(
                    result.body, response_status=result.status, response_url=result.url,
                    verified_repository_id=b.repository_id,
                    expected=forgejo_readback.NativeIssue(b.origin, b.repository, b.repository_id, number, native_id),
                )
        except ValueError:
            raise TrackerUnavailable("native_issue_readback_refused") from None
        return Issue(key, "unqualified", description)

    def replace_description(self, key: str, revision: str, description: str) -> bool:
        # Neither candidate has a qualified atomic server-side stale-write precondition.
        return False
