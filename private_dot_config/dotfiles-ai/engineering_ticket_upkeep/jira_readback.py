"""Offline Jira v3 description and mapped Story projections."""

from dataclasses import dataclass, field
from datetime import datetime
import json
import re
from typing import Never, get_args

from .declaration import Destination, WorkScope, _origin
from .reconciliation import Issue, Status, StoryKey
from .render import _unique_object
from .story_effects import (
    TERMINAL, TerminalResolutions as TerminalResolutions, Workflow, approved_resolutions, digest, identifier,
)


PLAIN = r"[^\[\]()*_~`<>#&!\\\n\r]+"
LINK = r"https://[A-Za-z0-9.-]+/[A-Za-z0-9./_-]+"
PROGRESS_HEADING = "## Progress"
MEMBER_ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}"
PROGRESS_ROW = re.compile(
    rf"\[ \] {MEMBER_ID}: (?:awaiting evidence|planned|active|review|retired)"
    rf"|\[x\] {MEMBER_ID}: delivered"
)


def require(condition):
    if not condition:
        raise ValueError("outside fixture subset")


def text(value, href=None):
    result = {"type": "text", "text": value}
    if href:
        result["marks"] = [{"type": "link", "attrs": {"href": href}}]
    return result


def block(kind, children, **attrs):
    result = {"type": kind, "content": children}
    if attrs:
        result["attrs"] = attrs
    return result


def code_text(value):
    require(bool(value) and all(ord(char) >= 32 and ord(char) != 127 for char in value))
    return {"type": "text", "text": value, "marks": [{"type": "code"}]}


def code_span(value):
    longest = max((len(run) for run in re.findall(r"`+", value)), default=0)
    fence = "`" * (longest + 1)
    if (value.startswith("`") or value.endswith("`")
            or (value.startswith(" ") and value.endswith(" ") and value.strip(" "))):
        value = f" {value} "
    return fence + value + fence


def inline(markdown):
    tokens = re.compile(
        rf"(?<!`)(?P<fence>`+)(?!`)(?P<code>[^\n\r]+?)(?<!`)(?P=fence)(?!`)"
        rf"|\[(?P<label>{PLAIN})\]\((?P<href>{LINK})\)"
    )
    nodes = []
    cursor = 0
    for match in tokens.finditer(markdown):
        plain = markdown[cursor:match.start()]
        if plain:
            require(re.fullmatch(PLAIN, plain) is not None)
            nodes.append(text(plain))
        value = match["code"]
        if value is None:
            nodes.append(text(match["label"], match["href"]))
        else:
            if value.startswith(" ") and value.endswith(" ") and value.strip(" "):
                value = value[1:-1]
            nodes.append(code_text(value))
        cursor = match.end()
    tail = markdown[cursor:]
    if tail:
        require(re.fullmatch(PLAIN, tail) is not None)
        nodes.append(text(tail))
    require(bool(nodes))
    return nodes


def encode(markdown):
    blocks = []
    progress = False
    for segment in markdown.removesuffix("\n").split("\n\n"):
        if segment.startswith("## "):
            blocks.append(block("heading", inline(segment[3:]), level=2))
        elif segment.startswith("- "):
            lines = segment.split("\n")
            require(all(line.startswith("- ") for line in lines))
            items = []
            for line in lines:
                # Keep markers literal. The readback below validates the complete row.
                runs = [text(line[2:])] if progress else inline(line[2:])
                items.append(block("listItem", [block("paragraph", runs)]))
            blocks.append(block("bulletList", items))
        else:
            blocks.append(block("paragraph", inline(segment)))
        progress = segment == PROGRESS_HEADING
    document = block("doc", blocks)
    document["version"] = 1
    require(readback(document) == markdown)
    return document


def children(node, kind, **attrs):
    require(isinstance(node, dict))
    require(set(node) == ({"type", "content", "attrs"} if attrs else {"type", "content"}))
    require(node["type"] == kind and node.get("attrs", {}) == attrs)
    require(isinstance(node["content"], list) and bool(node["content"]))
    return node["content"]


def read_inline(nodes):
    runs = []
    for node in nodes:
        require(isinstance(node, dict) and set(node) in ({"type", "text"}, {"type", "text", "marks"}))
        require(node["type"] == "text" and isinstance(node["text"], str))
        signature = ("plain", None)
        if "marks" in node:
            marks = node["marks"]
            require(isinstance(marks, list) and len(marks) == 1 and isinstance(marks[0], dict))
            mark = marks[0]
            if mark == {"type": "code"}:
                code_text(node["text"])
                signature = ("code", None)
            else:
                require(set(mark) == {"type", "attrs"} and mark["type"] == "link")
                attrs = mark["attrs"]
                require(isinstance(attrs, dict) and set(attrs) == {"href"})
                href = attrs["href"]
                require(isinstance(href, str) and re.fullmatch(LINK, href) is not None)
                signature = ("link", href)
        if signature[0] != "code":
            require(re.fullmatch(PLAIN, node["text"]) is not None)
        if runs and runs[-1][0] == signature:
            runs[-1] = (signature, runs[-1][1] + node["text"])
        else:
            runs.append((signature, node["text"]))
    result = "".join(
        code_span(value) if kind == "code" else f"[{value}]({href})" if href else value
        for (kind, href), value in runs
    )
    require(inline(result) == [
        code_text(value) if kind == "code" else text(value, href)
        for (kind, href), value in runs
    ])
    return result


def read_progress_row(nodes: list[object]) -> str:
    parts = []
    for node in nodes:
        match node:
            case {"type": "text", "text": str(value)} if len(node) == 2 and value:
                parts.append(value)
            case _:
                raise ValueError("expected unmarked progress text")
    row = "".join(parts)
    require(PROGRESS_ROW.fullmatch(row) is not None)
    return row


def readback(document):
    require(isinstance(document, dict) and set(document) == {"type", "version", "content"})
    require(type(document["version"]) is int and document["version"] == 1)
    blocks = children({"type": document["type"], "content": document["content"]}, "doc")
    segments = []
    for item in blocks:
        require(isinstance(item, dict))
        kind = item.get("type")
        if kind == "heading":
            segments.append("## " + read_inline(children(item, kind, level=2)))
        elif kind == "paragraph":
            value = read_inline(children(item, kind))
            require(not value.startswith("- "))
            segments.append(value)
        elif kind == "bulletList":
            lines = []
            read_row = read_progress_row if segments and segments[-1] == PROGRESS_HEADING else read_inline
            for list_item in children(item, kind):
                paragraphs = children(list_item, "listItem")
                require(len(paragraphs) == 1)
                lines.append("- " + read_row(children(paragraphs[0], "paragraph")))
            segments.append("\n".join(lines))
        else:
            raise ValueError("unsupported block")
    return "\n\n".join(segments) + "\n"


@dataclass(frozen=True)
class NativeIssue:
    site: str
    project_id: str
    issue_id: str
    key: str


def _invalid_constant(_: str) -> Never:
    raise ValueError("nonstandard JSON number")


def _native_fields(payload: bytes, response_site: str, expected: NativeIssue) -> dict[str, object]:
    if not isinstance(expected, NativeIssue) or response_site != expected.site or not all(vars(expected).values()):
        raise ValueError("jira_issue_identity_mismatch")
    if not isinstance(payload, bytes) or not 0 < len(payload) <= 256 * 1024:
        raise ValueError("jira_raw_json_required")
    try:
        issue = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object,
                           parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        raise ValueError("jira_invalid_raw_json") from None
    if not isinstance(issue, dict):
        raise ValueError("jira_invalid_issue_shape")
    fields = issue.get("fields")
    if not isinstance(fields, dict):
        raise ValueError("jira_invalid_issue_shape")
    project = fields.get("project")
    if (not isinstance(project, dict) or project.get("id") != expected.project_id
            or issue.get("id") != expected.issue_id or issue.get("key") != expected.key):
        raise ValueError("jira_issue_identity_mismatch")
    if not isinstance(fields.get("description"), dict):
        raise ValueError("jira_raw_adf_required")
    return fields


def _managed_body(fields: dict[str, object]) -> str:
    try:
        body = readback(fields["description"])
        body.encode("utf-8")
    except ValueError:
        raise ValueError("jira_unsupported_adf") from None
    return body


def project_raw_issue(
    payload: bytes, *, response_site: str, expected: NativeIssue,
) -> str:
    """Return canonical Markdown only. The caller establishes response provenance."""
    return _managed_body(_native_fields(payload, response_site, expected))


def _decimal_id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,127}", value):
        raise ValueError("jira_invalid_native_id")
    return value


def _observed_status(
    workflow: Workflow, status: object, approved: dict[Status, str] | None,
) -> tuple[str, tuple[Status, ...]]:
    """The native status ID and the lifecycle states it can mean, in lifecycle order."""
    states = get_args(Status)
    if not isinstance(workflow, tuple) or len(workflow) != len(states):
        raise ValueError("jira_invalid_workflow")
    bound: dict[Status, str] = {}
    for entry in workflow:
        if not isinstance(entry, tuple) or len(entry) != 2 or entry[0] not in states:
            raise ValueError("jira_invalid_workflow")
        bound[entry[0]] = _decimal_id(entry[1])
    # A repeated state would leave at least one lifecycle state unmapped.
    if set(bound) != set(states):
        raise ValueError("jira_invalid_workflow")
    opens = [bound[state] for state in states if state not in TERMINAL]
    terminals = {bound[state] for state in states if state in TERMINAL}
    # The whole map is validated before any read. Open states never share a
    # status with one another or with a terminal state. Done and Won't Do may
    # share one only when each carries its own approved resolution, because
    # that resolution then selects between the outcomes.
    if (len(set(opens)) != len(opens) or set(opens) & terminals
            or len(terminals) != len(TERMINAL) and approved is None):
        raise ValueError("jira_invalid_workflow")
    if not isinstance(status, dict):
        raise ValueError("jira_invalid_status")
    native_id = _decimal_id(status.get("id"))
    matches = tuple(state for state in states if bound[state] == native_id)
    if not matches:
        raise ValueError("jira_unmapped_status")
    if "statusCategory" in status:
        category = status["statusCategory"]
        # A shared status can only mean a terminal state.
        allowed = ("done",) if matches[0] in TERMINAL else ("new", "indeterminate")
        if not isinstance(category, dict) or category.get("key") not in allowed:
            raise ValueError("jira_inconsistent_status")
    return native_id, matches


def _terminal_outcome(
    matches: tuple[Status, ...], resolution: object, approved: dict[Status, str],
) -> tuple[Status, str]:
    """On one shared terminal status, the approved resolution selects the outcome."""
    native = resolution.get("id") if isinstance(resolution, dict) else None
    if isinstance(native, str):
        for state in matches:
            if native == approved.get(state):
                return state, native
    raise ValueError("jira_unapproved_terminal_resolution")


def _resolution_id(resolution: object, closed: bool) -> str | None:
    if closed and isinstance(resolution, dict):
        return _decimal_id(resolution.get("id"))
    if not closed and resolution is None:
        return None
    raise ValueError("jira_inconsistent_resolution")


def _updated(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d{4}", value, re.ASCII,
    ):
        raise ValueError("jira_invalid_updated")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%f%z")
    except ValueError:
        raise ValueError("jira_invalid_updated") from None
    return value


def _mapped_fields(
    payload: bytes, response_site: str, expected: NativeIssue, key: StoryKey,
) -> dict[str, object]:
    if not isinstance(key, StoryKey) or not isinstance(expected, NativeIssue):
        raise ValueError("jira_missing_mapping")
    try:
        site = _origin(expected.site)
    except ValueError:
        raise ValueError("jira_invalid_site") from None
    destination = Destination("jira", site, project_id=_decimal_id(expected.project_id))
    if (key.destination != destination.issue_identity() or not identifier(expected.key)
            or not all(isinstance(part, str) and part.strip() for part in (key.consumer, key.work_id))):
        raise ValueError("jira_issue_identity_mismatch")
    _decimal_id(expected.issue_id)
    return _native_fields(payload, response_site, expected)


def _story_facts(
    fields: dict[str, object], story_type_id: str, workflow: Workflow,
    terminal_resolutions: TerminalResolutions | None,
) -> tuple[Status, str, str | None, str, str]:
    kind = fields.get("issuetype")
    if (not isinstance(kind, dict) or kind.get("id") != _decimal_id(story_type_id)
            or kind.get("name") != "Story" or kind.get("subtask", False) is not False):
        raise ValueError("jira_story_type_mismatch")
    title = fields.get("summary")
    if not isinstance(title, str) or not title.strip() or not title.isprintable():
        raise ValueError("jira_invalid_summary")
    approved = approved_resolutions(terminal_resolutions)
    native_status, matches = _observed_status(workflow, fields.get("status"), approved)
    resolution = fields.get("resolution", ...)
    if len(matches) == 1:
        state = matches[0]
        # With separate terminal statuses the resolution only checks consistency.
        resolution_id = _resolution_id(resolution, state in TERMINAL)
    else:
        state, resolution_id = _terminal_outcome(matches, resolution, approved or {})
    return state, native_status, resolution_id, _updated(fields.get("updated")), title


def project_mapped_story(
    payload: bytes, *, response_site: str, expected: NativeIssue,
    key: StoryKey, story_type_id: str, workflow: Workflow,
    terminal_resolutions: TerminalResolutions | None = None,
) -> Issue:
    """Observe one caller-approved mapping. Neither coverage nor write proof."""
    fields = _mapped_fields(payload, response_site, expected, key)
    body = _managed_body(fields)
    state, native_status, resolution_id, updated, title = _story_facts(
        fields, story_type_id, workflow, terminal_resolutions,
    )

    # Fingerprint observed facts, not the wire encoding or a server precondition.
    revision = digest((vars(expected), story_type_id, native_status, resolution_id, updated, title, body))
    return Issue(key, expected.key, revision, state in TERMINAL, exact=True, fields=frozenset({
        ("title", title), ("description", body), ("status", state),
    }))


@dataclass(frozen=True)
class StatusObservation:
    """Read-only evidence. Never a planner Issue or a server precondition."""

    key: StoryKey
    native: NativeIssue
    status: Status
    revision: str
    adf: bytes = field(repr=False)


def _human_inline(nodes: list[object]) -> None:
    for node in nodes:
        if not isinstance(node, dict) or node.get("type") != "text":
            raise ValueError("expected text")
        require(set(node) in ({"type", "text"}, {"type", "text", "marks"}))
        value = node["text"]
        require(isinstance(value, str) and bool(value) and all(ord(c) >= 32 and ord(c) != 127 for c in value))
        if "marks" in node:
            require(node["marks"] in ([{"type": "strong"}], [{"type": "code"}]))


def _human_list(node: object, depth: int) -> None:
    require(depth <= 8)
    for item in children(node, "bulletList"):
        first, *nested = children(item, "listItem")
        _human_inline(children(first, "paragraph"))
        for child in nested:
            _human_list(child, depth + 1)


def _human_document(doc: object) -> bytes:
    """Validate without flattening text runs, mark boundaries or list order."""
    try:
        if not isinstance(doc, dict) or set(doc) != {"type", "version", "content"}:
            raise ValueError("expected document")
        require(type(doc["version"]) is int and doc["version"] == 1)
        for node in children({"type": doc["type"], "content": doc["content"]}, "doc"):
            require(isinstance(node, dict))
            if node.get("type") == "heading":
                runs = children(node, "heading", level=2)
                require(type(node["attrs"]["level"]) is int)
                _human_inline(runs)
            elif node.get("type") == "paragraph":
                _human_inline(children(node, "paragraph"))
            else:
                _human_list(node, 1)
        return json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    except ValueError:
        raise ValueError("jira_unsupported_adf") from None


def observe_status_only(
    payload: bytes, *, response_site: str, expected: NativeIssue, key: StoryKey,
    scope: WorkScope, story_type_id: str, workflow: Workflow,
    terminal_resolutions: TerminalResolutions | None = None,
) -> StatusObservation:
    """The caller supplies a previously approved scope and verified response site."""
    fields = _mapped_fields(payload, response_site, expected, key)
    if scope != WorkScope(key.work_id, "issues", frozenset({"status"}), expected.key):
        raise ValueError("jira_status_scope_mismatch")
    facts = _story_facts(fields, story_type_id, workflow, terminal_resolutions)
    adf = _human_document(fields["description"])
    revision = digest(("jira-status-v1", vars(key), vars(expected), story_type_id, facts, adf.decode()))
    return StatusObservation(key, expected, facts[0], revision, adf)
