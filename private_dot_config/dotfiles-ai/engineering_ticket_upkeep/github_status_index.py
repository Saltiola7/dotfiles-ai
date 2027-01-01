"""Offline Markdown projection of approved public tracker facts."""

from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from html import escape
import re
from typing import Literal, get_args


Status = Literal["Active", "Parked", "Blocked", "In Review", "Closed"]
PublicationPatterns = tuple[tuple[str, ...], tuple[str, ...]]
REPOSITORY = "https://github.com/Saltiola7/dotfiles-ai"
CANONICAL_ISSUES = frozenset(range(450, 455))
PRIVATE_TEXT = re.compile(
    r"\b(?:ses_|msg_|aut_|sh_)[a-z0-9_-]+|\b[a-z][a-z0-9+.-]*://|\bwww\."
    r"|(?<![a-z0-9])(?:[a-z]:[/\\]|~[/\\]|\.{0,2}/+|\\\\)(?=[^\s])",
    re.IGNORECASE,
)
MARKDOWN_TEXT = str.maketrans({char: f"&#{ord(char)};" for char in r"\|`*_[]!~@#"})


@dataclass(frozen=True)
class IndexRow:
    reference: int | str  # Canonical GitHub issue number or an uncovered outcome slug.
    title: str
    status: Status
    note: str
    next_action: str
    verified_prs: tuple[int, ...] = ()


def _public_text(value: str, patterns: PublicationPatterns) -> str:
    banned, legacy = patterns
    if (not isinstance(value, str) or not value.strip() or not value.isprintable()
            or PRIVATE_TEXT.search(value)
            or any(pattern in value for pattern in banned)
            or any(pattern.casefold() in value.casefold() for pattern in legacy)):
        raise ValueError("github_index_unsafe_text")
    return escape(value.strip(), quote=False).translate(MARKDOWN_TEXT)


def render_status_index(
    snapshot_date: date, rows: tuple[IndexRow, ...], *,
    publication_patterns: PublicationPatterns, anchor: int = 450, max_active: int = 1,
    replace_description: bool = False,
) -> str:
    """Render a comment for #450 using the repository owner's publication patterns."""
    if type(snapshot_date) is not date or type(anchor) is not int or anchor != 450:
        raise ValueError("github_index_invalid_snapshot")
    if replace_description is not False:
        raise ValueError("github_index_comment_only")
    if (len(publication_patterns) != 2 or not all(publication_patterns)
            or any(not isinstance(pattern, str) or not pattern
                   for group in publication_patterns for pattern in group)):
        raise ValueError("github_index_publication_policy_required")
    if (type(max_active) is not int or max_active < 1
            or not 1 <= sum(row.status == "Active" for row in rows) <= max_active):
        raise ValueError("github_index_active_count")

    canonical: dict[int, str] = {}
    uncovered: dict[str, str] = {}
    for row in rows:
        reference = row.reference
        if row.status not in get_args(Status):
            raise ValueError("github_index_invalid_status")
        if isinstance(reference, int) and not isinstance(reference, bool):
            if reference not in CANONICAL_ISSUES or reference in canonical:
                raise ValueError("github_index_invalid_issue")
            if reference == 451 and row.status != "Closed":
                raise ValueError("github_index_closed_history")
            label = f"[#{reference}]({REPOSITORY}/issues/{reference})"
        elif isinstance(reference, str):
            if (not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", reference)
                    or reference in uncovered or row.status == "Closed"):
                raise ValueError("github_index_invalid_outcome")
            label = _public_text(reference, publication_patterns)
        else:
            raise ValueError("github_index_invalid_reference")
        if any(type(pr) is not int or pr <= 0 or pr == 439 for pr in row.verified_prs):
            raise ValueError("github_index_invalid_pr")
        prs = ", ".join(f"[#{pr}]({REPOSITORY}/pull/{pr})" for pr in sorted(set(row.verified_prs)))
        title, note, action = (_public_text(value, publication_patterns)
                               for value in (row.title, row.note, row.next_action))
        line = f"| {label} | {title} | {row.status} | {note} | {action} | {prs or '—'} |"
        if isinstance(reference, int):
            canonical[reference] = line
        else:
            uncovered[reference] = line
    if canonical.keys() != CANONICAL_ISSUES:
        raise ValueError("github_index_missing_canonical_issues")
    table = "\n".join((
        "| Outcome | Title | Status | Blocker or dependency | Next action | Verified PRs |",
        "| --- | --- | --- | --- | --- | --- |",
        *(canonical[key] for key in sorted(canonical)),
        *(uncovered[key] for key in sorted(uncovered)),
    ))
    state = sha256(table.encode()).hexdigest()
    return f"## Tracker status — {snapshot_date.isoformat()}\n\n{table}\n\n<!-- status-index-sha256: {state} -->\n"
