"""Offline Jira v3 description projection for a deliberately bounded ADF subset."""

from dataclasses import dataclass
import json
import re

from .render import _unique_object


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


def project_raw_issue(
    payload: bytes, *, response_site: str, expected: NativeIssue,
) -> str:
    """Return canonical Markdown for one raw response or refuse with a bounded reason.

    The caller establishes response provenance. This function performs no I/O
    and grants no edit capability.
    """
    if response_site != expected.site or not all(vars(expected).values()):
        raise ValueError("jira_issue_identity_mismatch")
    if not isinstance(payload, bytes) or not 0 < len(payload) <= 256 * 1024:
        raise ValueError("jira_raw_json_required")
    try:
        issue = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as error:
        raise ValueError("jira_invalid_raw_json") from error
    if not isinstance(issue, dict):
        raise ValueError("jira_invalid_issue_shape")
    fields = issue.get("fields")
    if not isinstance(fields, dict):
        raise ValueError("jira_invalid_issue_shape")
    project = fields.get("project")
    if (not isinstance(project, dict) or project.get("id") != expected.project_id
            or issue.get("id") != expected.issue_id or issue.get("key") != expected.key):
        raise ValueError("jira_issue_identity_mismatch")
    description = fields.get("description")
    if not isinstance(description, dict):
        raise ValueError("jira_raw_adf_required")
    try:
        return readback(description)
    except ValueError as error:
        raise ValueError("jira_unsupported_adf") from error
