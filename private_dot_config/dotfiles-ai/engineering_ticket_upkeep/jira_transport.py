"""Supervised Jira Cloud transport. No automatic hook or credential fallback."""
from contextlib import closing
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
from time import monotonic, time
from urllib.parse import urlencode

from .core import Coordinator
from .declaration import VerifiedTarget, _origin
from .event_preview import Notice, ReadFacts
from .host import _read, read_host
from .jira_https import CLOUD, LIMIT, TOKEN
from .jira_readback import NativeIssue, _invalid_constant, _unique_object, _updated
from .jira_writer import JiraWriter, Route
from .reconciliation import StoryKey
from .story_effects import Grant, Grants, Qualification, Result, digest, identifier
from .story_journal import Journal


class Unavailable(Exception):
    """Never return a credential, request, child diagnostic or provider body."""


@dataclass(frozen=True)
class Target:
    cloud: str
    site: str
    actor: str
    project: str
    story_type: str
    marker: str


def binding(target: Target, route: Route | None = None, grant: Grant | None = None,
            journal: Path | None = None) -> str:
    """Publicly computable scope fingerprint. Authority comes from the service owner."""
    if (not CLOUD.fullmatch(target.cloud) or _origin(target.site) != target.site or not identifier(target.actor)
            or not all(re.fullmatch("[1-9][0-9]{0,31}", n) for n in (target.project, target.story_type))
            or not re.fullmatch("dbsctr-pilot-[a-z0-9-]{3,48}", target.marker)):
        raise Unavailable
    if route is None and grant is None and journal is None:
        return digest(("jira-probe-v1", asdict(target)))
    if (not route or not grant or not journal or not journal.is_absolute() or journal.resolve() != journal
            or route.native.site != target.site or route.native.project_id != target.project
            or route.story_type != target.story_type or grant.actor != target.actor
            or grant.story.approval.declaration.destination.project_id != target.project
            or grant.story.request.issue_key != route.native.key or grant.native_id != route.native.issue_id
            or grant.operations != {"status"} or not re.fullmatch("[A-Z][A-Z0-9_]*-[1-9][0-9]*", route.native.key)):
        raise Unavailable
    info = journal.stat()
    parent = journal.parent.stat()
    if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
            or info.st_uid != os.getuid() or parent.st_uid != os.getuid() or parent.st_mode & 0o077):
        raise Unavailable
    return digest(("jira-disposable-v1", asdict(target), asdict(route), grant.scope,
                   grant.story.work.source_revision, str(journal), info.st_dev, info.st_ino))


def _credential_bytes(name: str = "jira-pilot") -> bytes:
    if name not in {"jira-pilot", "jira-scope"}:
        raise Unavailable
    directory = f"/run/user/{os.getuid()}/credentials/dbsctr-jira-pilot.service"
    if os.environ.get("CREDENTIALS_DIRECTORY") != directory:
        raise Unavailable
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    parent = os.open(directory, flags | os.O_DIRECTORY)
    try:
        return _read(parent, name, 0o400, 16384)
    finally:
        os.close(parent)


def _object(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= LIMIT:
        raise Unavailable
    value = json.loads(raw.decode(), object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    if not isinstance(value, dict):
        raise Unavailable
    return value


def _token(scope: str, remaining: float) -> str:
    try:
        data = _object(_credential_bytes())
        if (data.keys() == {"schema_version", "binding", "expires_at", "token"}
                and type(data["schema_version"]) is int and data["schema_version"] == 1
                and type(data["expires_at"]) is int and time() + remaining < data["expires_at"] <= time() + 3600
                and data["binding"] == scope and TOKEN.fullmatch(data["token"])):
            return data["token"]
    except (OSError, ValueError, TypeError, RecursionError):
        pass
    raise Unavailable


def _exchange(cloud: str, token: str, method: str, path: str, body: dict | None, timeout: float) -> bytes:
    try:
        result = subprocess.run(
            [sys.executable, "-IB", str(Path(__file__).with_name("jira_https.py"))],
            input=json.dumps([cloud, token, method, path, body, timeout]).encode(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, env={}, cwd="/",
        )
        if result.returncode == 0 and len(result.stdout) <= LIMIT:
            return result.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    raise Unavailable


def _deadline(timeout: int) -> float:
    if type(timeout) is not int or not 0 < timeout <= 60:
        raise Unavailable
    return monotonic() + timeout


@dataclass
class _Session:
    target: Target
    scope: str
    _identity: str | None = field(default=None, init=False, repr=False)

    def call(self, path: str, deadline: float, body: dict | None = None) -> bytes:
        token = _token(self.scope, max(0, deadline - monotonic()))
        if self._identity is None:
            self._identity = digest(token)
        elif self._identity != digest(token):
            raise Unavailable
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise Unavailable
        return _exchange(self.target.cloud, token, "GET" if body is None else "POST", path, body, remaining)

    def identify(self, deadline: float) -> None:
        if read_host().enabled is not True:
            raise Unavailable
        info = _object(self.call("/rest/api/3/serverInfo", deadline))
        if info.get("baseUrl") != self.target.site:
            raise Unavailable
        actor = _object(self.call("/rest/api/3/myself", deadline))
        if actor.get("accountId") != self.target.actor or actor.get("active") is not True:
            raise Unavailable

    def scan(self, deadline: float) -> dict[str, tuple[str, str, bool]]:
        """Only the disposable marker defines overlap. Never infer coverage for real work."""
        t = self.target
        query = {"jql": f"project = {t.project} AND issuetype = {t.story_type} ORDER BY key ASC",
                 "fields": "project,issuetype,summary,labels,updated", "maxResults": "100"}
        seen: set[str] = set()
        ids: set[str] = set()
        rows: dict[str, tuple[str, str, bool]] = {}
        for _ in range(50):
            page = _object(self.call("/rest/api/3/search/jql?" + urlencode(query), deadline))
            issues = page["issues"]
            if (not isinstance(issues, list) or not 0 < len(issues) <= 100
                    or page.get("warningMessages") or page.get("errors")):
                raise Unavailable
            for row in issues:
                key, number, fields = row["key"], row["id"], row["fields"]
                if (not identifier(key) or key in rows or not identifier(number) or number in ids
                        or fields["project"]["id"] != t.project or fields["issuetype"]["id"] != t.story_type):
                    raise Unavailable
                ids.add(number)
                rows[key] = (number, _updated(fields["updated"]), _marked(fields, t.marker))
            if page.get("isLast") is True and not page.get("nextPageToken"):
                return rows
            token = page.get("nextPageToken")
            if (page.get("isLast") is not False or not isinstance(token, str)
                    or not 0 < len(token) <= 2048 or token in seen):
                raise Unavailable
            seen.add(token)
            query["nextPageToken"] = token
        raise Unavailable

    def matches(self, timeout: int) -> tuple[tuple[NativeIssue, str], ...]:
        deadline = _deadline(timeout)
        self.identify(deadline)
        rows = self.scan(deadline)
        if rows != self.scan(deadline):
            raise Unavailable
        return tuple((NativeIssue(self.target.site, self.target.project, number, key), updated)
                     for key, (number, updated, match) in rows.items() if match)


def _marked(fields: dict, marker: str) -> bool:
    labels, summary = fields["labels"], fields["summary"]
    if not isinstance(summary, str) or not isinstance(labels, list) or not all(isinstance(v, str) for v in labels):
        raise Unavailable
    if marker.casefold() not in summary.casefold() and marker not in (v.casefold() for v in labels):
        return False
    if summary != "[TEST] " + marker or sorted(labels) != sorted(["synthetic-test", marker]):
        raise Unavailable
    return True


def probe(target: Target, *, timeout: int = 30) -> bool:
    """A read-only permit can verify a visible gap, never send a transition."""
    try:
        return _Session(target, binding(target)).matches(timeout) == ()
    except Exception:
        return False


@dataclass
class _Client:
    session: _Session
    grant: Grant
    route: Route
    journal: Path
    grants: Grants
    indexed_revision: str | None = None
    sent: bool = False
    retries: int = 0
    redirects: bool = False

    @property
    def actor(self) -> str:
        return self.session.target.actor

    @property
    def site(self) -> str:
        return self.session.target.site

    def coverage(self, key: StoryKey, timeout: int) -> tuple[NativeIssue, ...] | None:
        if key != self.grant.story.work.key:
            return None
        matches = self.session.matches(timeout)
        if len(matches) != 1 or matches[0][0] != self.route.native:
            return None
        self.indexed_revision = matches[0][1]
        return (self.route.native,)

    def request(self, method: str, path: str, body: dict | None, timeout: int) -> bytes:
        deadline = _deadline(timeout)
        prefix = "/rest/api/3/issue/" + self.route.native.issue_id
        fields = "?fields=project,issuetype,summary,description,status,resolution,updated"
        if method == "GET" and body is None:
            if path == prefix + fields:
                raw = self.session.call(path + ",labels,creator", deadline)
                snapshot = _object(raw)["fields"]
                if (not _marked(snapshot, self.session.target.marker)
                        or (self.indexed_revision is not None and snapshot["updated"] != self.indexed_revision)
                        or snapshot["creator"]["accountId"] != self.actor):
                    raise Unavailable
                return raw
            if path == prefix + "/transitions?expand=transitions.fields":
                self.session.identify(deadline)
                return self.session.call(path, deadline)
            if re.fullmatch(re.escape(prefix) + r"/changelog\?startAt=[0-9]{1,4}&maxResults=50", path):
                return self.session.call(path, deadline)
        if self.sent or method != "POST" or path != prefix + "/transitions" or not body:
            raise Unavailable
        journal = Journal(self.journal)
        pending = journal.load(self.grant.story.work.key).pending
        if (not pending or pending.operation != "status" or pending.scope != self.grant.scope
                or pending.actor != self.actor or pending.native_id != self.route.native.issue_id
                or pending.reference != self.route.native.key or pending.payload != digest((("status", self.route.target),))):
            raise Unavailable
        updated = _updated(body["historyMetadata"]["extraData"]["updated"])
        expected = {"transition": {"id": self.route.transition}, "historyMetadata": {
            "type": "dbsctr:transition", "extraData": {"attempt": pending.attempt, "updated": updated}}}
        if body != expected:
            raise Unavailable
        # A dedicated exercise journal can never fund a second POST, even
        # if another actor restores the original status after verification.
        with closing(sqlite3.connect(journal.uri, uri=True, timeout=1)) as db:
            attempts = db.execute("SELECT attempt FROM story_attempt WHERE disposition != 'unsent' LIMIT 2")
            if attempts.fetchall() != [(pending.attempt,)]:
                raise Unavailable
        if (self.grants() != (self.grant,) or not read_host().enabled
                or binding(self.session.target, self.route, self.grant, self.journal) != self.session.scope):
            raise Unavailable
        self.sent = True
        self.session.call(path, deadline, expected)
        # Deliberately drop the response. Only a fresh coordinator invocation can recover.
        raise Unavailable


def sync(journal: Path, notice: Notice, facts: ReadFacts, grants: Grants, target: Target, route: Route,
         *, timeout: int = 30, enabled: bool = False) -> tuple[Result, ...]:
    """Trusted service entry point. Scope one invocation to one synthetic outcome."""
    if enabled is not True:
        return (Result(None, "skipped", "disabled"),)
    try:
        grant, = grants()
        session = _Session(target, binding(target, route, grant, journal))
        session.identify(_deadline(timeout))
        port = Qualification(VerifiedTarget("issues", grant.story.approval.declaration.destination),
                             target.actor, grant.operations, grant.workflow, timeout, True, True, True,
                             False, grant.terminal_resolutions)
        writer = JiraWriter(port, grant, route, _Client(session, grant, route, journal, grants))
        return Coordinator(journal).sync_stories(notice, facts, grants, writer, enabled=True)
    except Exception:
        return (Result(None, "held", "jira_transport_unavailable"),)
