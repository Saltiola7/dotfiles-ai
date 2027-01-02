"""Status-only Jira v3 adapter for Coordinator.sync_stories. No default transport."""
from dataclasses import asdict, dataclass
import json
import re
from typing import Protocol

from .declaration import WorkScope
from .jira_readback import NativeIssue, _invalid_constant, _unique_object, _updated, observe_status_only
from .reconciliation import Inventory, Issue, StoryKey
from .story_effects import (
    Changes, Effect, Grant, Intent, NativeStory, Observation, Qualification, TERMINAL, digest, identifier,
)


class Transport(Protocol):
    """Trusted authenticated client. Enforce a total deadline per call, including reads.

    Select the account and site outside the repository. Return raw v3 JSON
    only on success. Coverage must include closed issues, all pages and
    overlapping work; return None for uncertainty or incomplete visibility.
    """

    @property
    def site(self) -> str: ...
    @property
    def actor(self) -> str: ...
    retries: int
    redirects: bool

    def coverage(self, key: StoryKey, timeout: int) -> tuple[NativeIssue, ...] | None: ...
    def request(self, method: str, path: str, body: dict | None, timeout: int) -> bytes: ...


@dataclass(frozen=True)
class Route:
    native: NativeIssue
    story_type: str
    source: str
    target: str
    transition: str


@dataclass(frozen=True)
class _StatusStory(NativeStory):
    """No title or description is exposed as planner input."""

    updated: str = ""

    def matches(self, key: StoryKey, jira: bool) -> bool:
        return (jira and self.issue.key == key and self.issue.exact is True
                and self.issue.closed is False and not self.issue.fields
                and self.kind == "Story" and self.resolution_id is None
                and all(identifier(v) for v in (self.issue.reference, self.native_id,
                                                 self.issue.revision, self.status)))


@dataclass(frozen=True)
class JiraWriter:
    port: Qualification
    grant: Grant
    route: Route
    client: Transport

    @property
    def qualification(self) -> Qualification:
        p, g, r, client = self.port, self.grant, self.route, self.client
        active = {value for state, value in p.workflow if state not in TERMINAL}
        if (not p.accepts(g) or p.operations != g.operations or p.operations != {"status"}
                or p.conditional is not False or p.target.destination.provider != "jira"
                or p.target.destination.origin != r.native.site or client.site != r.native.site
                or client.actor != p.actor or client.retries != 0 or client.redirects is not False
                or g.native_id != r.native.issue_id or g.story.request != WorkScope(
                    g.story.work.key.work_id, "issues", frozenset({"status"}), r.native.key)
                or g.story.work.predecessor or g.remainder or g.completion
                or r.source not in active or r.target not in active or r.source == r.target
                or not re.fullmatch(r"[1-9][0-9]{0,127}", r.transition)
                or not re.fullmatch(r"[1-9][0-9]{0,127}", r.native.issue_id)):
            raise ValueError("unqualified_jira_route")
        return p

    def _path(self, suffix: str) -> str:
        return "/rest/api/3/issue/" + self.route.native.issue_id + suffix

    def _get(self, suffix: str) -> dict:
        port = self.qualification
        raw = self.client.request("GET", self._path(suffix), None, port.timeout_seconds)
        if not isinstance(raw, bytes) or not 0 < len(raw) <= 1024 * 1024:
            raise ValueError("invalid_jira_response")
        data = json.loads(raw.decode(), object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
        if not isinstance(data, dict):
            raise ValueError("invalid_jira_response")
        return data

    def _revision(self, status: str, updated: str, content: str) -> str:
        return digest(("jira-transition-v1", asdict(self.route), status, _updated(updated), content))

    def _snapshot(self) -> tuple[_StatusStory, str]:
        p, r, story = self.qualification, self.route, self.grant.story
        key = story.work.key
        raw = self.client.request("GET", self._path(
            "?fields=project,issuetype,summary,description,status,resolution,updated"), None, p.timeout_seconds)
        observed = observe_status_only(
            raw, response_site=self.client.site, expected=r.native, key=key, scope=story.request,
            story_type_id=r.story_type, workflow=p.workflow, terminal_resolutions=p.terminal_resolutions,
        )
        if observed.status in TERMINAL:
            raise ValueError("closed_jira_story")
        fields = json.loads(raw)["fields"]
        status = dict(p.workflow)[observed.status]
        content = digest((fields["summary"], observed.adf.decode()))
        revision = self._revision(status, fields["updated"], content)
        issue = Issue(key, r.native.key, revision, False, True, frozenset())
        return _StatusStory(issue, r.native.issue_id, "Story", status, updated=fields["updated"]), content

    def inventory(self, key: StoryKey) -> Inventory:
        if (key != self.grant.story.work.key
                or self.client.coverage(key, self.qualification.timeout_seconds) != (self.route.native,)):
            return Inventory(key, False)
        return Inventory(key, True, frozenset({self._snapshot()[0].issue}))

    def read(self, key: StoryKey, reference: str) -> NativeStory | None:
        if key != self.grant.story.work.key or reference != self.route.native.key:
            return None
        return self._snapshot()[0]

    def _bound(self, intent: Intent) -> bool:
        r = self.route
        return (intent.key == self.grant.story.work.key and intent.scope == self.grant.scope
                and intent.actor == self.qualification.actor and intent.operation == "status"
                and intent.native_id == r.native.issue_id and intent.reference == r.native.key
                and intent.payload == digest((("status", r.target),))
                and re.fullmatch("[0-9a-f]{32}", intent.attempt) is not None)

    def ready(self, grant: Grant, native: NativeStory, changes: Changes) -> bool:
        r = self.route
        if (grant != self.grant or changes != (("status", r.target),) or native.status != r.source
                or not isinstance(native, _StatusStory)):
            return False
        options = self._get("/transitions?expand=transitions.fields")["transitions"]
        transition, = (t for t in options if t["id"] == r.transition)
        if (transition["to"]["id"] != r.target or transition["isAvailable"] is not True
                or any(field["required"] is not False for field in transition["fields"].values())):
            return False
        return native == self._snapshot()[0]

    def apply(self, effect: Effect) -> None:
        raise ValueError("reserved_jira_snapshot_required")

    def send_reserved(self, effect: Effect, native: NativeStory | None) -> None:
        intent, r = effect.intent, self.route
        if (not self._bound(intent) or effect.changes != (("status", r.target),)
                or not isinstance(native, _StatusStory) or native.status != r.source
                or native.issue.revision != intent.revision):
            raise ValueError("unexpected_jira_effect")
        body = {"transition": {"id": r.transition}, "historyMetadata": {
            "type": "dbsctr:transition", "extraData": {"attempt": intent.attempt, "updated": native.updated},
        }}
        self.client.request("POST", self._path("/transitions"), body, self.qualification.timeout_seconds)

    def _history(self) -> list[dict]:
        entries: list[dict] = []
        total = None
        seen: set[str] = set()
        for _ in range(100):
            page = self._get(f"/changelog?startAt={len(entries)}&maxResults=50")
            if total is None:
                total = page["total"]
            rows = page["values"]
            if (type(page["total"]) is not int or page["total"] != total
                    or type(page["startAt"]) is not int or page["startAt"] != len(entries)
                    or not isinstance(rows, list) or not 0 < len(rows) <= 50):
                break
            for row in rows:
                if not identifier(row["id"]) or row["id"] in seen:
                    raise ValueError("ambiguous_jira_history")
                seen.add(row["id"])
            entries.extend(rows)
            if page["isLast"] is True and len(entries) == total:
                return entries
            if page["isLast"] is not False or len(entries) >= total:
                break
        raise ValueError("incomplete_jira_history")

    def observe(self, intent: Intent) -> Observation | None:
        if not self._bound(intent):
            return None
        before = self._snapshot()
        history = self._history()
        matches = [h for h in history if h.get("historyMetadata", {}).get(
            "extraData", {}).get("attempt") == intent.attempt]
        if len(matches) != 1 or matches[0] is not history[-1]:
            return None
        entry = matches[0]
        meta = entry["historyMetadata"]
        item, = entry["items"]
        native, content = before
        prior = meta["extraData"]["updated"]
        r = self.route
        if (meta["type"] != "dbsctr:transition" or entry["author"]["accountId"] != intent.actor
                or item["field"] != "status" or item["from"] != r.source or item["to"] != r.target
                or native.status != r.target or native.updated == prior
                or self._revision(r.source, prior, content) != intent.revision or self._snapshot() != before):
            return None
        return Observation("applied", intent.key, intent.attempt, intent.actor, entry["id"], native)
