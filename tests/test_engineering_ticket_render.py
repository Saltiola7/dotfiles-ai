"""Jira description rendering uses only approved synthetic artifacts."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.render import (
    ArtifactPin, RenderApproval, RenderError, render_description,
)


WORK = "synthetic/work"
TASK = {
    "outcome": "Project the approved work.",
    "scope": "Only the fixture.",
    "acceptance_criteria": "- Given approved input, render it.",
    "dependencies_and_risks": "No synthetic dependencies.",
}


def artifact(sections, *, work_id=WORK, schema_version=1):
    return json.dumps({
        "schema_version": schema_version, "work_id": work_id, "sections": sections,
    }).encode()


def approval(artifacts, issue_type="Task"):
    return RenderApproval(WORK, issue_type, tuple(
        ArtifactPin(name, sha256(payload).hexdigest())
        for name, payload in artifacts.items()
    ))


def test_task_body_is_complete_and_order_independent():
    artifacts = {
        "spec": artifact({"acceptance_criteria": TASK["acceptance_criteria"], "scope": TASK["scope"]}),
        "discovery": artifact({"dependencies_and_risks": TASK["dependencies_and_risks"],
                               "outcome": TASK["outcome"]}),
    }
    approved = approval(artifacts)
    expected = (
        "## Outcome\n\nProject the approved work.\n\n"
        "## Scope\n\nOnly the fixture.\n\n"
        "## Acceptance criteria\n\n- Given approved input, render it.\n\n"
        "## Dependencies and risks\n\nNo synthetic dependencies.\n"
    )
    assert render_description(WORK, approved, artifacts) == expected
    assert render_description(
        WORK, replace(approved, artifacts=approved.artifacts[::-1]),
        dict(reversed(list(artifacts.items()))),
    ) == expected


@pytest.mark.parametrize(("issue_type", "fields", "headings"), [
    ("Story", ("context", "acceptance_criteria", "evidence_and_constraints"),
     ("Context", "Acceptance criteria", "Evidence and constraints")),
    ("Bug", ("observed", "expected", "reproduction", "impact", "acceptance_criteria"),
     ("Observed", "Expected", "Reproduction", "Impact", "Acceptance criteria")),
    ("Spike", ("question", "time_box", "method", "deliverable", "exit_criteria"),
     ("Question", "Time box", "Method", "Deliverable", "Exit criteria")),
    ("Epic", ("problem_and_value", "scope_boundary", "success_evidence", "decomposition"),
     ("Problem and value", "Scope boundary", "Success evidence", "Decomposition")),
])
def test_supported_templates_agree_with_jira_ticket_reference(issue_type, fields, headings):
    reference = (ROOT / "dot_agents/skills/jira-ticket/references/issue-types.md").read_text()
    section = reference.split(f"## {issue_type}\n", 1)[1].split("\n## ", 1)[0]
    reference_headings = re.findall(r"^- \*\*(.+?):\*\*", section, flags=re.MULTILINE)
    assert tuple(heading for heading in reference_headings if heading in headings) == headings
    artifacts = {"spec": artifact(dict.fromkeys(reversed(fields), "Synthetic text"))}
    body = render_description(WORK, approval(artifacts, issue_type), artifacts)
    assert body == "\n\n".join(f"## {heading}\n\nSynthetic text" for heading in headings) + "\n"


def test_render_holds_when_approved_bytes_change():
    original = {"spec": artifact(TASK)}
    changed = {"spec": artifact({**TASK, "scope": "Changed without approval."})}
    with pytest.raises(RenderError, match="artifact_revision_mismatch"):
        render_description(WORK, approval(original), changed)


def test_selection_rejects_missing_extra_and_duplicate_pins():
    artifacts = {"spec": artifact(TASK)}
    approved = approval(artifacts)
    for supplied in ({}, {**artifacts, "extra": artifact(TASK)}):
        with pytest.raises(RenderError, match="artifact_inventory_mismatch"):
            render_description(WORK, approved, supplied)
    duplicated = replace(approved, artifacts=approved.artifacts * 2)
    with pytest.raises(RenderError, match="artifact_inventory_mismatch"):
        render_description(WORK, duplicated, artifacts)


@pytest.mark.parametrize(("payload", "reason"), [
    (artifact(TASK, work_id="other/work"), "invalid_artifact_scope_or_schema"),
    (artifact(TASK, schema_version=True), "invalid_artifact_scope_or_schema"),
    (artifact({"outcome": "Present"}), "missing_required_section"),
    (artifact({**TASK, "status": "Unrelated"}), "unknown_section"),
    (artifact({**TASK, "scope": "  "}), "invalid_section"),
    (artifact({**TASK, "scope": "\ud800"}), "invalid_section"),
    (b'{"schema_version":1,"schema_version":1}', "duplicate_artifact_key"),
    (b"not json", "invalid_artifact"),
])
def test_invalid_or_stale_scope_fails_closed(payload, reason):
    artifacts = {"spec": payload}
    with pytest.raises(RenderError, match=reason):
        render_description(WORK, approval(artifacts), artifacts)


def test_conflicting_sections_fail_even_when_both_artifacts_are_approved():
    artifacts = {"spec": artifact(TASK), "other": artifact({"outcome": "Competing source"})}
    with pytest.raises(RenderError, match="ambiguous_section"):
        render_description(WORK, approval(artifacts), artifacts)


@pytest.mark.parametrize(("work_id", "issue_type", "reason"), [
    ("wrong/work", "Task", "approval_scope_mismatch"),
    (WORK, "Subtask", "unsupported_template"),
])
def test_approval_does_not_transfer_to_different_scope_or_unapproved_template(work_id, issue_type, reason):
    artifacts = {"spec": artifact(TASK)}
    with pytest.raises(RenderError, match=reason):
        render_description(work_id, approval(artifacts, issue_type), artifacts)


def test_body_normalizes_line_endings_and_retains_indentation():
    artifacts = {"spec": artifact({**TASK, "scope": "First\r\n  - nested detail\rSecond\r\n"})}
    body = render_description(WORK, approval(artifacts), artifacts)
    assert "## Scope\n\nFirst\n  - nested detail\nSecond\n\n## Acceptance criteria" in body
    assert "\r" not in body
