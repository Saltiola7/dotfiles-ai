"""Render complete Jira descriptions from approved offline artifact projections."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json


class RenderError(ValueError):
    """Approved artifacts do not establish a complete description."""


@dataclass(frozen=True)
class ArtifactPin:
    artifact_id: str
    digest: str


@dataclass(frozen=True)
class RenderApproval:
    work_id: str
    issue_type: str
    artifacts: tuple[ArtifactPin, ...]


@dataclass(frozen=True)
class Section:
    key: str
    heading: str
    required: bool = True


# Mirrors the body fields in jira-ticket/references/issue-types.md.
# Title is a native issue field and is outside description rendering.
_TEMPLATES = {
    "Story": (
        Section("context", "Context"),
        Section("user_outcome", "User outcome", required=False),
        Section("acceptance_criteria", "Acceptance criteria"),
        Section("evidence_and_constraints", "Evidence and constraints"),
    ),
    "Bug": (
        Section("observed", "Observed"),
        Section("expected", "Expected"),
        Section("reproduction", "Reproduction"),
        Section("impact", "Impact"),
        Section("acceptance_criteria", "Acceptance criteria"),
    ),
    "Task": (
        Section("outcome", "Outcome"),
        Section("scope", "Scope"),
        Section("acceptance_criteria", "Acceptance criteria"),
        Section("dependencies_and_risks", "Dependencies and risks"),
    ),
    "Spike": (
        Section("question", "Question"),
        Section("time_box", "Time box", required=False),
        Section("method", "Method"),
        Section("deliverable", "Deliverable"),
        Section("exit_criteria", "Exit criteria"),
    ),
    "Epic": (
        Section("problem_and_value", "Problem and value"),
        Section("scope_boundary", "Scope boundary"),
        Section("success_evidence", "Success evidence"),
        Section("decomposition", "Decomposition"),
    ),
}
_MAX_ARTIFACT_BYTES = 64 * 1024
_MAX_ARTIFACTS = 16


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise RenderError("duplicate_artifact_key")
        result[key] = value
    return result


def _parse_artifact(payload: bytes, work_id: str) -> dict[str, str]:
    try:
        artifact = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise RenderError("invalid_artifact") from error
    if (not isinstance(artifact, dict)
            or artifact.keys() != {"schema_version", "work_id", "sections"}
            or type(artifact["schema_version"]) is not int
            or artifact["schema_version"] != 1
            or artifact["work_id"] != work_id
            or not isinstance(artifact["sections"], dict)
            or not artifact["sections"]):
        raise RenderError("invalid_artifact_scope_or_schema")
    result: dict[str, str] = {}
    for key, value in artifact["sections"].items():
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise RenderError("invalid_section")
        try:
            value.encode("utf-8")
        except UnicodeError as error:
            raise RenderError("invalid_section") from error
        result[key] = value.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    return result


def render_description(
    work_id: str, approval: RenderApproval, artifacts: Mapping[str, bytes],
) -> str:
    """Return a complete body for one approved identity, or fail before rendering."""
    if not work_id.strip() or work_id != approval.work_id:
        raise RenderError("approval_scope_mismatch")
    template = _TEMPLATES.get(approval.issue_type)
    if template is None:
        raise RenderError("unsupported_template")
    pins = {pin.artifact_id: pin.digest for pin in approval.artifacts}
    if (not 0 < len(pins) <= _MAX_ARTIFACTS
            or len(pins) != len(approval.artifacts)
            or any(not artifact_id.strip() for artifact_id in pins)
            or pins.keys() != artifacts.keys()):
        raise RenderError("artifact_inventory_mismatch")
    sections: dict[str, str] = {}
    for artifact_id in sorted(pins):
        payload = artifacts[artifact_id]
        if len(payload) > _MAX_ARTIFACT_BYTES or sha256(payload).hexdigest() != pins[artifact_id]:
            raise RenderError("artifact_revision_mismatch")
        updates = _parse_artifact(payload, work_id)
        if sections.keys() & updates.keys():
            raise RenderError("ambiguous_section")
        sections.update(updates)
    if sections.keys() - {section.key for section in template}:
        raise RenderError("unknown_section")
    if any(section.required and section.key not in sections for section in template):
        raise RenderError("missing_required_section")
    return "\n\n".join(
        f"## {section.heading}\n\n{sections[section.key]}"
        for section in template if section.key in sections
    ) + "\n"


def render_completion(work_id: str, pin: ArtifactPin, payload: bytes) -> str:
    """Render the pinned report separately from the mutable Story description."""
    if len(payload) > _MAX_ARTIFACT_BYTES or sha256(payload).hexdigest() != pin.digest:
        raise RenderError("completion_revision_mismatch")
    sections = _parse_artifact(payload, work_id)
    if sections.keys() != {"delivered", "deployment", "validation", "deviations_and_risks", "blockers_and_follow_up"}:
        raise RenderError("incomplete_completion")
    return (
        "## Status\n\nCompleted\n\n"
        f"## Delivered\n\n- {sections['delivered']}\n- Deployment: {sections['deployment']}\n\n"
        f"## Validation\n\n- {sections['validation']}\n\n"
        f"## Deviations And Risks\n\n- {sections['deviations_and_risks']}\n\n"
        f"## Blockers And Follow-up\n\n- {sections['blockers_and_follow_up']}\n"
    )
