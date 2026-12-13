"""Read-only, bounded views. Filter on the owning host before returning matches."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
import json
import re
import time
from urllib.parse import urlsplit

from . import core, initiative_controller as ic, initiative_opencode as wire, lifecycle as l
from .relay_native import HOSTS, UNAVAILABLE, Native, final_text, identifier
from .session_relay import public_text


def encode(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()


def _label(value: object, limit: int = 128) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return public_text(value, limit)
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class Checkout:
    checkout: str
    repository: str | None
    target: str | None
    branch: str | None
    head: str
    upstream: str | None
    base: str | None
    operation: str | None
    origin: str | None = None


def task(now: int, git: Checkout, record: dict | None, *, activation: ic.Activation | None = None,
         grant: dict | None = None, claims: dict | None = None) -> dict:
    """Join only the verified checkout and explicitly selected private authorities.

    `record` is the lifecycle status owner's validated record, not a transcript or
    a search result. Neither the checkout nor the grant alone identifies a session.
    """
    core._integer(now)
    core._oid(git.head)

    def group(source: str, revision: str | None = None, status: str = "unknown", **facts) -> dict:
        return {"source": source, "observed_at": now, "revision": revision, "status": status, **facts}

    report = {"schema_version": 1, "owner": None,
              "git": group("git", git.head, "verified", repository=_label(git.repository), target=_label(git.target),
                           branch=_label(git.branch), upstream=_label(git.upstream), base=git.base,
                           operation=_label(git.operation)),
              "cycle": group("status"), "discovery": group("receipt"), "execution": group("initiative-auto"),
              "delivery": group("candidate")}
    if record is None:
        return report
    worktree, receipt = record["worktree"], record.get("initiative") or {}
    repository = receipt.get("repository")
    if isinstance(repository, dict):
        same_repo = (repository.get("origin"), repository.get("repository")) == (git.origin, git.repository)
    else:
        same_repo = repository == git.repository
    conflict = worktree["branch"] != git.branch or (receipt and not same_repo)
    if activation is not None:
        launch, target = activation.launch, activation.target
        conflict = conflict or not (
            activation.managed and launch.checkout == git.checkout and launch.cycle_id == record["cycle_id"]
            and worktree.get("base_commit") == launch.base_head and activation.slice_id == receipt.get("slice_id")
            and (record.get("initiative_approval") or {}).get("launch_digest") == launch.launch_digest
            and (target.repository, target.target_ref) == (git.repository, f"refs/heads/{git.target}")
            and target.origin == git.origin)
        if not conflict:
            report["owner"] = activation.session_id
    if conflict:
        report["cycle"] = group("status", git.head, "conflicting")
        return report
    pending = next((name for name, gate in record["gates"].items()
                    if gate.get("applicability", "required") == "required" and gate["result"] != "passed"), None)
    gates = {k: _label(v.get("result")) for k, v in record["gates"].items() if _label(k)}
    report["cycle"] = group("status", git.head, "verified", pending=_label(pending), gates=gates,
                            **{k: _label(record.get(k)) for k in ("context", "state", "risk", "delivery_intent")})
    if not receipt:
        return report
    scope = group("receipt", receipt["manifest_commit"], "verified",
                  initiative=_label(receipt["initiative_id"]), slice=_label(receipt["slice_id"]),
                  role=_label(receipt["execution_owner"]), release_group=_label(receipt.get("release_group")))
    for name, values in (("depends_on", receipt["depends_on"]),
                         ("write_set", (claims or {}).get("write_set", [])),
                         ("shared_resources", (claims or {}).get("shared_resources", []))):
        if name != "depends_on" and (not claims or not report["owner"]):
            continue
        scope[name] = [safe for v in values[:6] if (safe := _label(v, 80))]
        scope[name + "_omitted"] = len(values) - len(scope[name])
    report["discovery"] = scope
    if grant is not None and report["owner"]:
        matches = [v for v in grant["slices"] if v["slice_id"] == receipt["slice_id"]]
        if len(matches) != 1 or grant["initiative_id"] != receipt["initiative_id"]:
            report["owner"] = None
            report["execution"] = group("initiative-auto", git.head, "conflicting")
            return report
        row = matches[0]
        report["execution"] = group("initiative-auto", git.head, "verified",
                                    remaining=grant["repair"]["remaining"],
                                    **{k: _label(row.get(k)) for k in ("state", "reason", "next_action")})
        candidate = row.get("candidate")
        if candidate:
            age = row.get("last_verified_age_seconds")
            # Age is measured from the last successful read, which may not be
            # the observation currently reported by the Initiative owner.
            outcome = row.get("read_outcome")
            status = "unknown"
            if outcome in ("verified", "stale"):
                fresh = (outcome == "verified" and type(age) is int and 0 <= age <= 300
                         and candidate.get("head") == git.head and git.base is not None
                         and candidate.get("base") == git.base)
                status = "verified" if fresh else "stale"
            url = urlsplit(row.get("pull_url") or "")
            pr = re.fullmatch(rf"/{re.escape(git.repository or '')}/pulls?/([1-9][0-9]{{0,9}})", url.path)
            number = int(pr[1]) if pr and "https://" + url.netloc == git.origin and url.scheme == "https" else None
            report["delivery"] = group("candidate", candidate.get("head"), status,
                                       base=candidate.get("base"), pr=number, required_ci=_label(row.get("required_ci")),
                                       age_seconds=age)
    return report


@dataclass(frozen=True, slots=True)
class Query:
    text: str = ""
    host: str | None = None
    session: str | None = None
    role: str | None = None
    project: str | None = None
    state: str | None = None
    branch: str | None = None
    owner: str | None = None
    pr: int | None = None
    archived: bool = False
    excerpts: bool = False

    def __post_init__(self) -> None:
        core._require((self.host is None or self.host in HOSTS) and type(self.archived) is bool
                      and type(self.excerpts) is bool and (not self.excerpts or bool(self.host and self.session)),
                      "relay_search_scope")
        for field in (self.session, self.owner):
            if field is not None:
                identifier(wire._SESSION_ID, field)
        for field in (self.text, self.role, self.project, self.state, self.branch):
            if field is not None and field != "":
                l.text(field, 256)
        if self.pr is not None:
            core._integer(self.pr)


def _state(row: dict, active: dict, cycle: dict) -> str:
    if row["time"].get("archived") is not None:
        return "archived"
    if row["id"] in active:
        state = l.object_value(active[row["id"]]).get("type")
        return {"running": "running", "busy": "running", "waiting": "waiting", "retry": "waiting"}.get(state, "unknown")
    if cycle.get("pending") or cycle.get("state") in ("active", "finalizing", "awaiting_merge"):
        return "idle_unfinished"
    if row.get("outcome") is not None or row["time"].get("idle") is not None:
        return "inactive"
    return "unknown"


def _match(query: Query, row: dict, active: dict, facts: dict) -> dict | None:
    sid = identifier(wire._SESSION_ID, row["id"])
    parent = row.get("parentID")
    if parent is not None:
        identifier(wire._SESSION_ID, parent)
    times = l.object_value(row["time"])
    core._integer(times["created"])
    if times.get("archived") is not None and not query.archived:
        return None
    owner = sid if not parent and facts.get("owner") == sid and facts["cycle"]["status"] == "verified" else None
    git, scope, cycle = (facts.get(k, {}) for k in ("git", "discovery", "cycle"))
    state = _state(row, active, cycle)
    project = row.get("projectID")
    if not isinstance(project, str) or not re.fullmatch(r"[0-9a-f]{40}", project):
        project = _label(project)
    labels = {"session": sid, "role": _label(row.get("agent")), "project": project,
              "state": state, "owner": owner, "branch": git.get("branch"), "pr": facts.get("delivery", {}).get("pr")}
    if any(getattr(query, k) is not None and getattr(query, k) != v for k, v in labels.items()):
        return None
    title = _label(row.get("title"), 192)
    terms = [title, *labels.values(), git.get("repository"), scope.get("slice"), scope.get("initiative"),
             cycle.get("context"), cycle.get("pending"), *scope.get("write_set", []), *scope.get("shared_resources", [])]
    if query.text and not any(query.text.casefold() in str(t).casefold() for t in terms if t is not None):
        return None
    if (state == "inactive" and not any((query.text, query.session, query.owner, query.branch, query.pr,
                                         query.state, query.role, query.project))):
        return None
    updated = times.get("updated")
    if updated is not None:
        core._integer(updated)
    return {**labels, "parent": parent, "title": title, "updated": updated,
            "task": scope.get("slice"), "pending": cycle.get("pending"),
            "reason": "exact_session" if query.session else "verified_task" if owner else "metadata"}


Assignment = tuple[ic.Activation, dict]


def _check_time(deadline: float) -> None:
    if time.monotonic() >= deadline:
        raise core.Unavailable("relay_deadline")


class Reader:
    """Run locally at each service. Only sanitized matches cross the host boundary."""
    def __init__(self, client: Native, *, tasks: Mapping[str, Assignment] | None = None,
                 permit: Callable[[str, str | None], bool] | None = None):
        self.client, self.tasks, self.permit = client, tasks or {}, permit

    def _task(self, row: dict) -> dict:
        assignment = self.tasks.get(row["id"])
        if assignment is None:
            return {}
        activation, facts = assignment
        if (not activation.managed or activation.writer_digest != self.client.witness.writer_digest
                or row.get("parent") is not None or row.get("fork") is not None
                or facts.get("owner") != activation.session_id or facts["cycle"]["status"] != "verified"):
            return {}
        try:
            wire._session(row, activation)
        except core.Ambiguous:
            return {}
        return facts

    def _excerpts(self, sid: str, deadline: float) -> list[str]:
        if self.permit is None or self.permit(sid, None) is not True:
            raise core.Unavailable("relay_excerpt_denied")
        _check_time(deadline)
        rows, _ = self.client.page(sid)
        selected = []
        for row in rows:
            if len(selected) == 2:
                break
            _check_time(deadline)
            mid = identifier(wire._MESSAGE_ID, row["id"])
            if self.permit(sid, mid) is not True:
                continue
            _check_time(deadline)
            item = self.client.message(sid, mid)
            text = item.get("text") if item.get("type") == "user" and not item.get("metadata") else final_text(item)
            if safe := _label(text, 512):
                selected.append(safe)
        _check_time(deadline)
        return selected

    def read(self, query: Query, host: str, page: dict, deadline: float) -> tuple[list[dict], dict | None, list[str]]:
        core._require(self.client.host == host, "relay_wrong_host")
        active = self.client.activity()
        _check_time(deadline)
        archived = page["archived"]
        rows, following = self.client.page(cursor=page["cursor"], archived=archived)
        _check_time(deadline)
        matches, gaps = [], []
        seen = set()
        # Carry a bitmap, not private task IDs. Count verified assignments
        # before applying display filters, across all native inventory pages.
        expected = {sid: n for n, sid in enumerate(sorted(self.tasks))}
        found = int(page["found"], 16)
        core._require(found.bit_length() <= len(expected), "relay_search_assignments")
        for row in rows:
            _check_time(deadline)
            sid = identifier(wire._SESSION_ID, row["id"])
            core._require(sid not in seen, "relay_ambiguous_session")
            seen.add(sid)
            facts = self._task(row)
            if facts:
                found |= 1 << expected[sid]
            if (not facts and (sid in self.tasks or any((query.branch, query.pr, query.owner)))
                    and "task_context_unavailable" not in gaps):
                gaps.append("task_context_unavailable")
            value = _match(query, row, active, facts)
            if not value:
                continue
            if query.excerpts:
                try:
                    value["excerpts"] = self._excerpts(sid, deadline)
                except UNAVAILABLE:
                    gaps.append("excerpts_unavailable")
            matches.append({"host": host, **value})
        next_page = None
        if following:
            next_page = {"archived": archived, "cursor": following, "found": f"{found:x}"}
        elif query.archived and not archived:
            next_page = {"archived": True, "cursor": None, "found": f"{found:x}"}
        elif found.bit_count() != len(expected):
            gaps.append("task_context_unavailable")
        return matches, next_page, gaps


def search(readers: Mapping[str, Reader], query: Query, cursor: dict | None = None, *,
           selection: str | None = None) -> dict:
    """One finite native page per service. Resuming a split page verifies its membership."""
    hosts = (query.host,) if query.host else HOSTS
    # Earlier presence bits belong to this service and its qualified writer,
    # including the worker recipe. A new reader must start a fresh inventory.
    bindings = {host: (readers[host].client.service, sorted(a.activation_id for a, _ in readers[host].tasks.values()))
                for host in hosts if host in readers and readers[host].tasks}
    scope = l.digest([asdict(query), selection, bindings])
    pages = {host: {"archived": False, "cursor": None, "found": "0"} for host in hosts}
    offset = 0
    gaps: dict[str, list[str]] = {}
    if cursor is not None:
        core._require(set(cursor) == {"scope", "pages", "offset", "snapshot", "gaps"}
                      and cursor["scope"] == l.digest([scope, cursor["pages"], cursor["offset"],
                                                      cursor["snapshot"], cursor["gaps"]]),
                      "relay_search_changed")
        for host, codes in l.object_value(cursor["gaps"]).items():
            if (host not in hosts or not isinstance(codes, list) or not 0 < len(codes) <= 3
                    or any(code not in ("service_unavailable", "task_context_unavailable", "excerpts_unavailable")
                           for code in codes)):
                raise core.Invalid("relay_search_gaps")
            gaps[host] = list(codes)
        pages, offset = cursor["pages"], cursor["offset"]
        core._integer(offset, 0)
        core._require(isinstance(pages, dict) and 0 < len(pages) <= 2 and set(pages) <= set(hosts)
                      and len(encode(pages)) <= 1400, "relay_search_cursor")
        for page in pages.values():
            core._require(isinstance(page, dict) and set(page) == {"archived", "cursor", "found"}
                          and isinstance(page["found"], str) and re.fullmatch(r"[0-9a-f]{1,128}", page["found"]) is not None
                          and type(page["archived"]) is bool and (query.archived or not page["archived"]),
                          "relay_archive_cursor")
    matches, next_pages = [], {}
    deadline = time.monotonic() + 15
    count = 0
    for host, page in pages.items():
        try:
            _check_time(deadline)
            reader = readers[host]
            hits, following, problems = reader.read(query, host, page, deadline)
            if selection is not None and not reader.tasks:
                problems.append("task_context_unavailable")
            matches.extend(hits)
            count += 1
            if following:
                next_pages[host] = following
            if problems:
                gaps[host] = sorted(set(gaps.get(host, []) + problems))
        except UNAVAILABLE:
            gaps[host] = sorted(set(gaps.get(host, []) + ["service_unavailable"]))
    matches.sort(key=lambda v: (v["owner"] is None, v["parent"] is not None, v["host"], v["session"]))
    snapshot = l.digest([(m["host"], m["session"], m["owner"], m["role"], m["parent"], m["task"]) for m in matches])
    if cursor and offset and (cursor["snapshot"] != snapshot or offset >= len(matches)):
        raise core.Conflict("relay_search_snapshot_changed")
    report = {"schema_version": 1, "scope": list(hosts), "observed_at": int(time.time()), "gaps": gaps,
               "coverage": "unavailable" if not count else "partial" if gaps or next_pages else "complete",
               "items": [], "page_matches": len(matches), "omitted": 0, "cursor": None}

    def continuation(remaining: dict, position: int, membership: str | None) -> dict:
        return {"scope": l.digest([scope, remaining, position, membership, gaps]), "pages": remaining,
                "offset": position, "snapshot": membership, "gaps": gaps}

    if next_pages:
        report["cursor"] = continuation(next_pages, 0, None)
    for n, hit in enumerate(matches[offset:], offset):
        more = continuation(pages, n + 1, snapshot)
        candidate = {**report, "items": [*report["items"], hit], "cursor": more}
        if len(report["items"]) == 8 or max(len(encode(candidate)), len(encode({**candidate, "cursor": report["cursor"]}))) > 4080:
            core._require(bool(report["items"]), "relay_record_over_budget")
            report.update(coverage="partial", omitted=len(matches) - n, cursor=continuation(pages, n, snapshot))
            break
        report["items"].append(hit)
    core._require(len(encode(report)) <= 4096, "relay_page_over_budget")
    return report
