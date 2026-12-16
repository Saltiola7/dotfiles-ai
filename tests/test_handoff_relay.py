"""The read-only /handoff-relay skill stays bound to its Discovery contract."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
SKILL = ROOT / "dot_agents/skills/handoff-relay/SKILL.md"
CONTRACT = ROOT / "docs/initiatives/native-slice-builders/HANDOFF-RELAY.md"
HANDOFF = ROOT / "dot_agents/skills/dbsctr/references/delegation-handoff.md"
READ_ONLY = {"search", "task", "status"}


def split_frontmatter(path):
    _, block, body = path.read_text().split("---\n", 2)
    return dict(line.split(": ", 1) for line in block.splitlines()), body


def table(text, header):
    """Rows of the first Markdown table whose header row starts with header."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(header))
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def test_skill_metadata_and_invocations_are_read_only():
    meta, body = split_frontmatter(SKILL)
    assert set(meta) == {"name", "description", "trigger"}
    assert meta["name"] == SKILL.parent.name
    assert meta["trigger"] == "/" + SKILL.parent.name
    assert 0 < len(meta["description"]) <= 1024
    assert set(re.findall(r"session-relay ([a-z]+)", body)) == READ_ONLY
    assert "Sending is not available in this release" in body


def test_intent_table_matches_the_contract():
    intents = [row[0] for row in table(CONTRACT.read_text(), "| Operator intent")]
    rows = table(SKILL.read_text(), "| Operator intent")
    assert [row[0] for row in rows] == intents
    route = {row[0]: row[1] for row in rows}
    assert "sends nothing" in route[intents[0]]
    assert "Sending is not available" in route["Ask for a missing fact or send an update"]


def test_answer_budget_is_the_contract_budget():
    contract = CONTRACT.read_text()
    _, body = split_frontmatter(SKILL)
    for limit in ("at most eight summaries", "4 KiB", "two excerpts of 512 bytes"):
        assert limit in contract and limit in body


def test_dbsctr_delegation_handoff_names_the_relay_route():
    body = HANDOFF.read_text()
    assert "`/handoff-relay`" in body
    assert "cannot send" in body
