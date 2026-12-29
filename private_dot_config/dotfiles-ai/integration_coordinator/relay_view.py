"""Read-only, bounded views. Filter on the owning host before returning matches."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import re
import time
from typing import Protocol
from urllib.parse import urlsplit

from . import core, github, initiative_ci, initiative_controller as ic, initiative_opencode as wire
from . import initiative_service, lifecycle as l, runtime
from .controller import UNDECODABLE_ANSWERS
from .initiative_evidence import ReadBudget
from .relay_native import HOSTS, UNAVAILABLE, Native, Route, final_text, identifier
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


def _read_timeout(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise core.Unavailable("relay_deadline")
    return min(2.0, remaining)


class RouteSource(Protocol):
    """Service-local GETs supplied by the native owner, using one page deadline."""

    def qualification(self, *, deadline: float, timeout: float) -> wire.Qualification: ...
    def get(self, path: str, *, deadline: float, timeout: float) -> wire.Response: ...


@dataclass(frozen=True, slots=True)
class _RouteTransport:
    source: RouteSource
    session: str
    deadline: float

    def qualification(self) -> wire.Qualification:
        result = self.source.qualification(deadline=self.deadline, timeout=_read_timeout(self.deadline))
        _check_time(self.deadline)
        return result

    def request(self, method: str, path: str, payload: dict[str, object] | None = None) -> wire.Response:
        if method != "GET" or path != f"/api/session/{self.session}" or payload is not None:
            raise core.Invalid("swarm_route_read_only")
        result = self.source.get(path, deadline=self.deadline, timeout=_read_timeout(self.deadline))
        _check_time(self.deadline)
        return result


class Reader:
    """Run locally at each service. Only sanitized matches cross the host boundary."""
    def __init__(self, client: Native, *, tasks: Mapping[str, Assignment] | None = None,
                 permit: Callable[[str, str | None], bool] | None = None, route_source: RouteSource | None = None):
        self.client, self.tasks, self.permit = client, tasks or {}, permit
        self.route_source = route_source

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

    def verify_assignment(self, route: Route, deadline: float, activation: ic.Activation | None = None) -> None:
        """Verify only the retained service and route. No inventory fallback."""
        if (self.client.host, self.client.service) != (route.host, route.service):
            raise core.Unavailable("relay_service_changed")
        if self.route_source is None:
            raise core.Unavailable("swarm_route_source_unavailable")
        client = Native(self.client.host, self.client.witness, _RouteTransport(self.route_source, route.session, deadline))
        client.verify(route, activation)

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


class ControlGet(Protocol):
    def __call__(self, path: str, *, deadline: float, timeout: float) -> object: ...


class ControlTransport:
    """One budget for the inventory, pinned object reads and final ref check."""

    def __init__(self, get: ControlGet, repository: str, deadline: float):
        self.get, self.deadline = get, deadline
        self.prefix = f"repos/{repository}/git/"
        self.remaining = 4 * (runtime.MAX_TICKETS + runtime.MAX_ARCHIVE_CONTEXT)

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        if method != "GET" or body is not None or not path.startswith(self.prefix):
            raise core.Invalid("swarm_control_read_only")
        _check_time(self.deadline)
        if self.remaining <= 0:
            raise core.Unavailable("swarm_control_read_budget")
        self.remaining -= 1
        try:
            result = self.get(path, deadline=self.deadline, timeout=_read_timeout(self.deadline))
        except OSError:
            raise core.Unavailable("swarm_control_read_unavailable") from None
        _check_time(self.deadline)
        return result

    def archive(self, path: str) -> bytes:
        raise core.Invalid("swarm_control_read_only")


@dataclass(frozen=True, slots=True)
class ControlSource:
    """Internal composition supplied by the selected-policy owner.

    `selected` returns the owner's validated integration_policy_snapshot.
    The enrolled GitHub reader uses only the deadline-aware GET and root
    exclusion proof. Neither port receives a credential or an effect interface.
    """

    selected: Callable[[float], dict | None]
    enrollment: github.Enrollment
    get: ControlGet
    excludes_root: RootProbe


class RootProbe(Protocol):
    def __call__(self, root: str, head: str, *, deadline: float, timeout: float) -> bool: ...


@dataclass(frozen=True, slots=True)
class _ControlProof:
    source: ControlSource
    deadline: float

    def excludes_root(self, root: str, heads: tuple[str, ...], /) -> bool:
        core._require(root == self.source.enrollment.root_oid and len(heads) == 1, "swarm_root_proof_unbound")
        try:
            result = self.source.excludes_root(root, heads[0], deadline=self.deadline, timeout=_read_timeout(self.deadline))
        except OSError:
            raise core.Unavailable("swarm_root_proof_unavailable") from None
        _check_time(self.deadline)
        core._require(type(result) is bool, "swarm_root_proof_unbound")
        return result

    def prove_refresh(self, source: runtime.SourceSeries, head: str, base: str, /) -> runtime.Projection:
        raise core.Invalid("swarm_control_read_only")

    def prove_delivery(self, source: runtime.SourceSeries, projection: runtime.Projection, merge_oid: str,
                       /) -> tuple[core.CommitPair, ...]:
        raise core.Invalid("swarm_control_read_only")


def _selected_control(source: ControlSource, binding: dict, deadline: float) -> dict:
    _check_time(deadline)
    selected = source.selected(deadline)
    _check_time(deadline)
    if selected is None:
        raise core.Unavailable("swarm_control_policy_unavailable")
    delivery = l.object_value(selected.get("delivery"))
    nested = l.object_value(delivery.get("coordinator"))
    # integration_policy_snapshot uses continuation_digest, without a final newline.
    identity = hashlib.sha256(core._canonical(delivery)).hexdigest()
    repository = binding["repository"]
    if (delivery.get("schema_version") != 2 or delivery.get("enabled") is not True
            or nested.get("enabled") is not True or nested.get("schema_version") != 1
            or nested.get("protocol_version") != 2 or selected.get("coordinator") != nested
            or (selected.get("policy_digest"), selected.get("enrollment_digest"), identity)
            != (binding["policy_digest"], binding["enrollment_digest"], binding["enrollment_digest"])
            or (repository["provider"], repository["origin"]) != ("github", "https://github.com")
            or (nested.get("remote_repository"), nested.get("target_ref")) != (repository["repository"], binding["target_ref"])):
        raise core.Conflict("swarm_control_unbound")
    core._digest(nested.get("policy_digest"))
    return dict(nested)


def _bound_control(enrollment: github.Enrollment, nested: dict, binding: dict) -> None:
    if (type(enrollment) is not github.Enrollment or not enrollment.enabled
            or (enrollment.repository, f"refs/heads/{enrollment.default_branch}",
                f"refs/heads/{enrollment.control_branch}", enrollment.root_oid, enrollment.policy_digest)
            != (nested["remote_repository"], nested["target_ref"], nested.get("control_ref"),
                binding["root_oid"], nested["policy_digest"])):
        raise core.Conflict("swarm_control_unbound")


def _add_archive_context(adapter: github.GitHub, head: str, records: dict[str, bytes],
                         handles: tuple[str, ...], deadline: float) -> set[str]:
    """Add whole archive/obligation bundles without exceeding the pinned view's record budget."""
    prefix = "integration/v2/"
    archive = prefix + "archive/tickets/"
    limit = runtime.MAX_ARCHIVE_CONTEXT
    remaining = limit - sum(path.startswith(archive) for path in records)
    pending = [handle for handle in handles
               if f"{prefix}tickets/{handle}.json" not in records and f"{archive}{handle}.json" not in records]
    gaps = {"archive_context_omitted"} if len(pending) > limit else set()
    for handle in pending[:limit]:
        _check_time(deadline)
        path = f"{archive}{handle}.json"
        if path in records:
            continue  # A previous lookup already loaded this current revision.
        if remaining == 0:
            gaps.add("archive_context_omitted")
            break
        try:
            payload = adapter.file_at(head, path)
            if payload is None:
                continue
            entry = runtime.decode("archive", payload)
            assert isinstance(entry, runtime.Archive)
            core._require(entry.ticket.handle == handle, "archive_path_identity")
            obligation_path = f"{prefix}obligations/{entry.ticket.obligation_handle}.json"
            raw = records.get(obligation_path)
            if raw is None:
                raw = adapter.file_at(head, obligation_path)
            if raw is None:
                raise core.Invalid("archive_obligation_missing")
            obligation = runtime.decode("obligation", raw)
            assert isinstance(obligation, runtime.Obligation)
            core._require(obligation.handle == entry.ticket.obligation_handle, "obligation_path_identity")
            current = f"{archive}{obligation.current_ticket}.json"
            needs_current = (current != path and current not in records
                             and f"{prefix}tickets/{obligation.current_ticket}.json" not in records)
            cost = 1 + int(needs_current)
            if cost > remaining:
                gaps.add("archive_context_omitted")
                continue
            additions = {path: payload, obligation_path: raw}
            if needs_current:
                current_raw = adapter.file_at(head, current)
                if current_raw is None:
                    raise core.Invalid("current_ticket_missing")
                additions[current] = current_raw
        except (OSError, core.Unavailable) as error:
            if isinstance(error, core.Unavailable) and str(error) not in {
                "swarm_control_read_unavailable", "native_read_unavailable", "native_api_unavailable",
            }:
                raise
            gaps.add("archive_context_unavailable")
        else:
            records.update(additions)
            remaining -= cost
    _check_time(deadline)
    return gaps


def _control_snapshot(adapter: github.GitHub, enrollment: github.Enrollment, binding: dict, handles: tuple[str, ...],
                      deadline: float) -> tuple[str, runtime.RuntimeSnapshot, set[str]]:
    expected = (enrollment.repository, enrollment.default_branch, enrollment.root_oid, enrollment.policy_digest)
    head, records = adapter.read_control()
    core._oid(head)
    gaps = _add_archive_context(adapter, head, records, handles, deadline)
    prefix = "integration/v2/turns/"
    turns = {}
    try:
        paths = adapter.list_turns(head)
    except core.Unavailable:
        paths = ()
        gaps.add("turn_unobserved")
    if len(paths) > runtime.MAX_TICKETS + runtime.MAX_ARCHIVE_CONTEXT:
        raise core.Unavailable("invalid_population")
    core._require(len(set(paths)) == len(paths), "tracked_turn_duplicate")
    for path in paths:
        core._require(re.fullmatch(re.escape(prefix) + r"[0-9a-f]{16,64}\.json", path) is not None,
                      "tracked_turn_path_identity")
        _check_time(deadline)
        try:
            raw = adapter.file_at(head, path)
        except core.Unavailable:
            raw = None
        if raw is None:
            gaps.add("turn_unobserved")
        else:
            turns[path] = raw
    state = runtime.load_snapshot({**{p: raw for p, raw in records.items() if not p.startswith(prefix)}, **turns})
    target = state.target
    if ((target.repository, target.default_branch, target.root_oid, target.policy_digest) != expected
            or (target.repository, f"refs/heads/{target.default_branch}", target.root_oid)
            != (binding["repository"]["repository"], binding["target_ref"], binding["root_oid"])):
        raise core.Conflict("swarm_control_unbound")
    return head, state, gaps


def _route_observed(readers: Mapping[str, Reader], route: Route, deadline: float,
                    activation: ic.Activation | None = None) -> bool:
    _check_time(deadline)
    try:
        readers[route.host].verify_assignment(route, deadline, activation)
    except UNAVAILABLE:
        return False
    _check_time(deadline)
    return True


def _matched_ticket(state: runtime.RuntimeSnapshot | None, execution: ic.Execution | None) -> runtime.Ticket | None:
    if state is None or execution is None or execution.admission is None:
        return None
    admission = execution.admission
    try:
        ticket = state.lookup_ticket(admission.ticket_handle)
    except core.Conflict:
        return None
    if (ticket.obligation_handle, ticket.admission_digest) != (admission.obligation_handle, admission.receipt_digest):
        raise core.Conflict("swarm_ticket_unbound")
    if execution.delivery is not None and (ticket.delivery is None or ticket.delivery.merge_oid != execution.delivery.merge_oid):
        raise core.Conflict("swarm_delivery_changed")
    return ticket


def _prior_ci(ticket: runtime.Ticket | None, observation: initiative_ci.Telemetry) -> bool:
    candidate = observation.observation.candidate
    if candidate is None:
        return False
    if ticket is None:
        return True
    if ticket.candidate is not None and candidate == initiative_ci.Candidate.exact(ticket.candidate):
        return False
    # The journal binds telemetry to this activation/admission. A lower
    # generation on its retained source or refresh lineage is safe to discard,
    # but cannot qualify any aspect of the current candidate.
    lineage = (ticket.source, ticket.projection, *(row.projection for row in ticket.refresh_results))
    if candidate.generation < ticket.generation and any(
            row is not None and (candidate.head, candidate.base) == (row.head, row.base) for row in lineage):
        return True
    raise core.Conflict("swarm_candidate_changed")


# Match the coordinator's shared provider diagnostics as well as its explicit
# completion holds. An admitted report can also carry an unclassified detail.
_COMPLETION_HOLDS = UNDECODABLE_ANSWERS | frozenset({
    "completion_capacity", "record_size_limit", "tracked_turn_unavailable", "native_push_checks_adapter_missing",
    "native_check_plan_missing", "native_push_checks_binding", "native_push_checks_unenrolled",
    "native_push_checks_repository_unbound", "native_read_unavailable", "native_api_unavailable",
    "native_push_workflow_unbound", "native_push_workflow_source_changed",
    "native_push_job_missing_or_ambiguous", "native_push_job_check_unbound",
    "native_push_check_missing", "native_push_check_attempt_changed",
})


def _public_ref(ref: str) -> str | None:
    return _label(ref, 300)  # The runtime bound applies to the full ref, including refs/heads/.


def _member_control(state: runtime.RuntimeSnapshot | None, ticket: runtime.Ticket | None,
                    progress: ic.Report | None, execution: ic.Execution | None) -> dict:
    result: dict = {"queue_position": None, "turn": None, "ledger_merge": None,
                    "completion": {"state": "unobserved", "source": None}}
    if state is None or ticket is None:
        return result
    if ticket.handle == state.target.active:
        result["queue_position"] = 0
    elif ticket.handle in state.target.queue:
        result["queue_position"] = state.target.queue.index(ticket.handle) + 1
    turn = next((entry for entry in state.turns if entry.handle == ticket.handle), None)
    if turn is not None and turn.generation > ticket.generation:
        raise core.Conflict("swarm_turn_changed")
    # Refresh can advance the ticket before recording settlement of its old turn.
    if turn is not None and (turn.generation == ticket.generation or turn.state == "hold released"):
        if turn.state in ("refreshing", "CI running") and (
            turn.head != ticket.current_head or turn.base != ticket.base
        ):
            raise core.Conflict("swarm_turn_changed")
        if turn.state == "landed" and (ticket.delivery is None or turn.merge_oid != ticket.delivery.merge_oid):
            raise core.Conflict("swarm_turn_changed")
        result["turn"] = {"state": turn.state, "generation": turn.generation,
                          "expires_at": turn.expires_at, "head": turn.head,
                          "refs": [_public_ref(turn.head_ref), _public_ref(turn.base_ref)],
                          "holder": l.digest(["exclusion_holder", turn.owner]),
                          "run_id": turn.run_id if turn.state == "CI running" else None, "merge": turn.merge_oid}
    completion = next((entry for entry in state.target.completions if entry.ticket_handle == ticket.handle), None)
    if ticket.delivery is not None:
        result["ledger_merge"] = ticket.delivery.merge_oid
    if completion is not None:
        if ticket.delivery is None or completion.delivery_digest != runtime.identity(ticket.delivery):
            raise core.Conflict("swarm_completion_changed")
        ledger_completion: dict = {
            "state": "blocked" if completion.failure_digest else "completed" if completion.receipt_digest else "pending",
            "source": "control_ledger",
        }
        if completion.failure_digest:
            ledger_completion["reason"] = "native_push_checks_failed"
        result["completion"] = ledger_completion
    if (ticket.delivery is not None and execution is not None and execution.state == "admitted" and progress is not None
            and (progress.activation_id, progress.slice_id, progress.state)
            == (execution.activation.activation_id, execution.activation.slice_id, "admitted")
            and result["completion"]["state"] in {"unobserved", "pending"}):
        if progress.reason in _COMPLETION_HOLDS:
            result["completion"] = {
                **result["completion"],
                "hold": {"state": "held", "reason": _label(progress.reason), "source": "initiative_journal"},
            }
        elif progress.reason == "native_push_checks_pending":
            if completion is None:
                result["completion"] = {"state": "pending", "source": "initiative_journal", "reason": progress.reason}
        else:
            result["completion"] = {
                **result["completion"],
                "report": {"state": "admitted", "source": "initiative_journal", "cause": "unobserved"},
            }
    return result


# Only actions that need attention are grouped. Waiting and refresh progress
# are still shown per member and cannot themselves request a model turn.
_DECISION_PROOF = {
    "resolve_prerequisite": "verified_prerequisite",
    "review_authority": "current_exact_authority",
    "review_discovery": "reviewed_material_scope",
    "review_execution": "verified_execution_outcome",
    "investigate_missing_ci": "required_check_observation",
    "restore_observation": "authoritative_readback",
    "verify_producer": "qualified_producer_and_attempt",
    "review_repair": "qualified_recovery_evidence",
    "reconcile_effect": "verified_effect_readback",
    "review_repair_authority": "qualified_repair_authority",
}


def read_initiative(
    readers: Mapping[str, Reader], custody: l.Custody, grant: str, *, clock: Callable[[], str],
    control: ControlSource | None = None, cursor: str | int | None = None,
) -> dict:
    """Read an explicitly selected grant through service-local relay readers.

    The optional control port and its binding come from the enrolled target
    owner. This interface does not discover services or obtain credentials.
    """
    deadline = time.monotonic() + 15
    budget = ReadBudget(deadline, time.monotonic)
    position, notice_after, signature = _initiative_cursor(cursor)
    initial = initiative_service.read_status(custody, grant, clock=clock, include_assignments=True,
                                             notice_after=notice_after, budget=budget)
    retained, binding = initial.evidence, initial.binding
    state, tip, adapter, selected = None, None, None, None
    gaps = set()
    if control is not None:
        handles = tuple(sorted({row.admission.ticket_handle for row in retained.executions.values()
                                if row.admission is not None}))
        try:
            selected = _selected_control(control, binding, deadline)
            _bound_control(control.enrollment, selected, binding)
            transport = ControlTransport(control.get, control.enrollment.repository, deadline)
            adapter = github.GitHub(transport, control.enrollment, _ControlProof(control, deadline))
            tip, state, control_gaps = _control_snapshot(adapter, control.enrollment, binding, handles, deadline)
        except (OSError, core.Unavailable) as error:
            gaps.add("invalid_population" if str(error) == "invalid_population" else "control_unavailable")
        else:
            gaps.update(control_gaps)
    if state is None:
        gaps.add("queue_unobserved")

    generation = l.digest([grant, initial.authority_stop, tip,
                           {**asdict(replace(retained, notices=None)),
                            "verified_dependencies": sorted(retained.verified_dependencies)}])
    target = {"repository": _label(binding["repository"]["repository"], 201),
              "ref": _public_ref(binding["target_ref"])}
    if target["ref"] is None:
        gaps.add("target_ref_unobserved")
    assignments = retained.assignments or {}
    tickets = {key: _matched_ticket(state, execution) for key, execution in retained.executions.items()}
    if state is not None and any(tickets[key] is None and execution.admission is not None
                                 for key, execution in retained.executions.items()):
        gaps.add("selected_ticket_unobserved")
    prior_ci = {key for key, observation in retained.telemetry.items()
                if state is not None and _prior_ci(tickets.get(key), observation)}
    if prior_ci:
        gaps.add("current_ci_unobserved")
    summary = initial.without_prior_ci(prior_ci)
    observed_owners: dict[Route, bool] = {}
    groups: dict[tuple[str, str], dict] = {}
    notice_groups: dict[tuple[str, str], dict] = {}
    members = []
    for row in summary["slices"]:
        _check_time(deadline)
        key = row["slice_id"]
        execution = retained.executions.get(key)
        assignment = assignments.get(key)
        origin = None if assignment is None else assignment.plan.origin
        worker = None
        if assignment is not None and execution is not None:
            recipient, = assignment.plan.recipients
            assert origin is not None
            if origin not in observed_owners:
                observed_owners[origin] = _route_observed(readers, origin, deadline)
                if not observed_owners[origin]:
                    gaps.add("owner_unavailable")
            if (execution.state in ("dispatched", "admitted", "delivered") and not assignment.conflict
                    and _route_observed(readers, recipient, deadline, execution.activation)):
                worker = {"host": recipient.host, "session": recipient.session}
        if worker is None and execution is not None and execution.activation.managed:
            gaps.add("worker_unavailable")
        telemetry = retained.telemetry.get(key) if row["candidate"] is not None else None
        control_facts = _member_control(state, tickets.get(key), retained.reports.get(key), execution)
        if control_facts["queue_position"] == 0 and control_facts["turn"] is None:
            gaps.add("turn_unobserved")
        if (turn := control_facts["turn"]) is not None and None in turn["refs"]:
            gaps.add("turn_ref_unobserved")
        seen = None if telemetry is None or row["read_outcome"] != "verified" else telemetry.observation
        check = None if row["required_ci"] is None else {
            "state": row["required_ci"], "check": _label(row["check"]), "read_outcome": row["read_outcome"],
            "observed_at": row["last_read_at"], "last_verified_at": row["last_verified_at"],
            "attempt": None if seen is None else seen.attempt,
            "run_id": None if seen is None else seen.run_id, "reuse": None,
            "rerun": None if seen is None or seen.attempt is None or binding["repository"]["provider"] != "github"
            else seen.attempt > 1,
        }
        if key in prior_ci:
            check = {"state": "unobserved"}
        action, reason = row["next_action"], row["reason"]
        members.append({"slice": _label(key), "worker": worker, "state": row["state"], "reason": reason,
                        "activation_state": execution.state if execution is not None else None,
                        "dispatch": assignment.state if worker is not None and assignment is not None else None,
                        "next_action": action, "ci": check, **control_facts})
        refs = () if retained.notices is None else retained.notices.members.get(key, ())
        notices = {
            kind: [{"member": _label(key), "id": ref.display_id, "observed_at": None} for ref in refs if ref.kind == kind]
            for kind in sorted({ref.kind for ref in refs})
        }
        attention = [(f"relay_{kind}", "review_original_notice", "originating_owner_decision", refs)
                     for kind, refs in notices.items()]
        if action in _DECISION_PROOF:
            attention.append((reason, action, _DECISION_PROOF[action], []))
        for reason, action, proof, refs in attention:
            # A missing origin is kept separate; unknown owners are not equal.
            subject = key if origin is None else l.digest(asdict(origin))
            owner_seen = origin is not None and observed_owners[origin]
            if origin is None:
                gaps.add("owner_unavailable")
            collection = notice_groups if refs else groups
            decision = collection.setdefault((subject, reason), {
                "id": l.digest([grant, subject, target, reason]), "reason": reason, "next_action": action,
                "owner": {"host": origin.host if origin else None, "session": origin.session if owner_seen else None,
                          "status": "verified" if owner_seen else "unavailable"},
                "evidence": {"source": "relay_journal" if refs else "initiative_journal"},
                "missing_proof": proof, "members": [],
            })
            decision["members"].append((_label(key), refs))

    if control is not None and adapter is not None and selected is not None:
        if tip is not None:
            try:
                final_tip = adapter.ref(control.enrollment.control_branch)
            except (OSError, core.Unavailable):
                raise core.Conflict("swarm_control_unverified") from None
            if final_tip != tip:
                raise core.Conflict("swarm_control_changed")
        try:
            current_selection = _selected_control(control, binding, deadline)
        except (OSError, core.Unavailable):
            raise core.Conflict("swarm_control_unverified") from None
        if current_selection != selected:
            raise core.Conflict("swarm_control_changed")
    current = initiative_service.read_status(custody, grant, clock=clock, include_assignments=True,
                                             notice_after=notice_after, budget=budget)
    if (current.binding, current.evidence, current.authority_stop) != (binding, retained, initial.authority_stop):
        raise core.Conflict("swarm_snapshot_changed")
    fields = ("slice_id", "state", "reason", "next_action", "candidate")
    if any(tuple(before[k] for k in fields) != tuple(after[k] for k in fields)
           for before, after in zip(summary["slices"], current.without_prior_ci(prior_ci)["slices"], strict=True)):
        raise core.Conflict("swarm_snapshot_changed")
    _check_time(deadline)

    exclusions = [] if state is None else [
        {"ref": safe, "holder": l.digest(["exclusion_holder", claim.owner]) if safe else None}
        for claim in state.target.exclusions for ref in claim.refs for safe in (_public_ref(ref),)
    ]
    if any(row["ref"] is None for row in exclusions):
        gaps.add("exclusion_ref_unobserved")
    report: dict = {"schema_version": 1, "generation": generation, "observed_at": int(initial.now.timestamp()), "target": target,
              "coverage": "partial" if gaps else "complete", "gaps": sorted(gaps),
              "selected_total": summary["selected_total"], "state_counts": summary["state_counts"],
              "delivered_total": summary["delivered_total"], "repair_remaining": summary["repair"]["remaining"],
              "authority_stop": initial.authority_stop,
              "queue": None if state is None else {"tip": tip, "generation": state.target.generation,
                                                  "waiting": len(state.target.queue), "active": state.target.active is not None,
                                                  "owner": None, "owner_status": "unobserved"},
               "items": [], "decisions": [], "status_decision_total": len(groups),
              "exclusion_ref_total": len(exclusions) if state is not None else None,
              "exclusions": None if state is None else [], "cursor": None}
    base = ([("items", member) for member in members] + _decision_entries(groups)
            + [("exclusions", claim) for claim in sorted(exclusions, key=lambda claim: claim["ref"] or "")])
    snapshot = l.digest([generation, base, report["gaps"], [(asdict(route), seen) for route, seen in observed_owners.items()]])
    if signature is not None and signature != l.digest([snapshot, position, notice_after]):
        raise core.Conflict("relay_status_snapshot_changed")
    next_window = None if retained.notices is None else retained.notices.following
    page = _initiative_page(report, base, _decision_entries(notice_groups, complete=notice_after == 0 and next_window is None),
                            snapshot, position, notice_after, next_window)
    _check_time(deadline)
    return page


def _decision_entries(groups: dict[tuple[str, str], dict], *, complete: bool = True) -> list[tuple[str, dict]]:
    # Split large member lists, retaining the same decision ID on each page.
    entries = []
    for decision in sorted(groups.values(), key=lambda group: (group["reason"], group["id"])):
        affected = decision["members"]
        counts = {"member_total": len(affected)} if complete else {
            "member_total": None, "window_member_count": len(affected),
        }
        for index in range(0, len(affected), 4):
            part = affected[index:index + 4]
            entries.append(("decisions", {**decision, **counts,
                                          "members": [member for member, _ in part],
                                          "notices": [ref for _, refs in part for ref in refs]}))
    return entries


def _initiative_cursor(cursor: str | int | None) -> tuple[int, int, str | None]:
    if cursor is None or cursor == "0" or type(cursor) is int and cursor == 0:
        return 0, 0, None
    if not isinstance(cursor, str) or not re.fullmatch(r"[0-9]{1,16}:[0-9]{1,16}:[0-9a-f]{64}", cursor):
        raise core.Invalid("relay_cursor")
    position, after, signature = cursor.split(":")
    core._integer(int(position), 0)
    core._integer(int(after), 0)
    return int(position), int(after), signature


def _initiative_page(report: dict, base: list[tuple[str, dict]], notices: list[tuple[str, dict]],
                     snapshot: str, start: int, after: int, next_window: int | None) -> dict:
    entries = base + notices
    core._require(start <= len(entries), "relay_cursor")
    following = start
    for kind, value in entries[start:]:
        if following - start >= 8 or len(encode({**report, kind: [*report[kind], value]})) > 3990:
            break
        report[kind].append(value)
        following += 1
    if following < len(entries):
        core._require(following > start, "relay_record_over_budget")
    elif next_window is not None:
        following, after = len(base), next_window
    else:
        following = None
    if following is not None:
        report["cursor"] = f"{following}:{after}:{l.digest([snapshot, following, after])}"
    core._require(len(encode(report)) <= 4096, "relay_page_over_budget")
    return report
