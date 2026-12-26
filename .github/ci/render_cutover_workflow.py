"""Render the production ``.github/workflows/test.yml`` from the rehearsal workflow.

Applies only the closed set of declared delta markers:
``workflow-name``, ``triggers``, ``job-name``, ``scenario``,
``evidence-source``, and ``expectation``.

Refuses any unknown delta id, malformed marker, leaked rehearsal construct, or
unmarked difference against a checked target file.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path
import re
import sys

ALLOWED_DELTA_IDS: frozenset[str] = frozenset(
    {
        "workflow-name",
        "triggers",
        "job-name",
        "scenario",
        "evidence-source",
        "expectation",
    }
)

_DELTA_DIRECTIVE_RE = re.compile(r"^(\s*)# delta:(start|replace|end)\s+([A-Za-z0-9_-]+)\s*$")
_ANY_DELTA_MENTION_RE = re.compile(r"#\s*delta:")
_REHEARSAL_TOKEN_RE = re.compile(r"rehearsal", re.IGNORECASE)


class RenderError(ValueError):
    """Fail-closed rendering or diff-verification refusal."""


def _uncomment_replacement_line(line: str, lineno: int) -> str:
    stripped = line.lstrip(" ")
    if not stripped.startswith("#"):
        raise RenderError(f"line {lineno}: replacement line inside delta block must be commented")
    indent = line[: len(line) - len(stripped)]
    rest = stripped[1:]
    if rest == "":
        return ""
    if rest.startswith(" "):
        return indent + rest[1:]
    raise RenderError(f"line {lineno}: replacement comment must start with '# ' or be empty '#'")


def render_workflow(rehearsal_text: str) -> str:
    """Render production workflow YAML from a delta-annotated rehearsal workflow."""
    has_trailing_newline = rehearsal_text.endswith("\n")
    lines = rehearsal_text.splitlines()
    output: list[str] = []

    state = "outside"  # outside | rehearsal | production
    active_id: str | None = None
    rehearsal_buf: list[str] = []
    production_buf: list[str] = []
    seen_ids: set[str] = set()

    for lineno, line in enumerate(lines, start=1):
        match = _DELTA_DIRECTIVE_RE.match(line)
        if match is None and _ANY_DELTA_MENTION_RE.search(line):
            raise RenderError(f"line {lineno}: malformed delta directive")

        if match is not None:
            action = match.group(2)
            delta_id = match.group(3)
            if delta_id not in ALLOWED_DELTA_IDS:
                raise RenderError(f"line {lineno}: unknown delta id {delta_id!r}")

            if action == "start":
                if state != "outside":
                    raise RenderError(f"line {lineno}: nested delta block {delta_id!r}")
                state = "rehearsal"
                active_id = delta_id
                rehearsal_buf = []
                production_buf = []
                seen_ids.add(delta_id)
                continue

            if action == "replace":
                if state != "rehearsal" or delta_id != active_id:
                    raise RenderError(f"line {lineno}: unexpected delta:replace for {delta_id!r}")
                state = "production"
                continue

            if action == "end":
                if state not in ("rehearsal", "production") or delta_id != active_id:
                    raise RenderError(f"line {lineno}: unexpected delta:end for {delta_id!r}")
                if rehearsal_buf == production_buf:
                    raise RenderError(f"line {lineno}: no-op delta block {delta_id!r}")
                output.extend(production_buf)
                state = "outside"
                active_id = None
                rehearsal_buf = []
                production_buf = []
                continue

        if state == "outside":
            output.append(line)
        elif state == "rehearsal":
            rehearsal_buf.append(line)
        else:
            production_buf.append(_uncomment_replacement_line(line, lineno))

    if state != "outside":
        raise RenderError(f"unclosed delta block {active_id!r}")
    if not seen_ids:
        raise RenderError("rehearsal workflow declares no delta blocks")

    rendered = "\n".join(output) + ("\n" if has_trailing_newline else "")
    for out_lineno, out_line in enumerate(rendered.splitlines(), start=1):
        if _ANY_DELTA_MENTION_RE.search(out_line):
            raise RenderError(f"rendered line {out_lineno}: unprocessed delta marker")
        if _REHEARSAL_TOKEN_RE.search(out_line):
            raise RenderError(
                f"rendered line {out_lineno}: unmarked rehearsal difference leaked into production render"
            )
    return rendered


def check_workflow(rehearsal_text: str, target_text: str) -> None:
    """Verify rendered output matches ``target_text`` byte for byte with no unmarked difference."""
    rendered = render_workflow(rehearsal_text)
    if rendered != target_text:
        raise RenderError("unmarked difference between rendered production workflow and target file")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Rehearsal workflow YAML path")
    parser.add_argument("--output", type=Path, default=None, help="Write rendered workflow to PATH")
    parser.add_argument(
        "--check",
        type=Path,
        default=None,
        help="Fail closed unless rendered output equals PATH byte for byte",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.output is not None and args.check is not None:
        print("render_cutover_workflow: --output and --check are mutually exclusive", file=sys.stderr)
        return 1

    try:
        rehearsal_text = args.input.read_text(encoding="utf-8")
        if args.check is not None:
            target_text = args.check.read_text(encoding="utf-8")
            check_workflow(rehearsal_text, target_text)
            return 0
        rendered = render_workflow(rehearsal_text)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        else:
            sys.stdout.write(rendered)
        return 0
    except (RenderError, OSError) as exc:
        print(f"render_cutover_workflow refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
