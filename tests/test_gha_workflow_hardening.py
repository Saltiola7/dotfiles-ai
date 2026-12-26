"""Regression contracts for companion GitHub Actions workflow hardening.

Verifies least-privilege permissions, non-cancelling concurrency, bounded job
timeouts, credential-free checkouts, 40-SHA action pins, and UBI 10 digest
parity with ``.github/ci/dagger/src/dotfiles_ci/toolchain.py`` and
``.github/ci/dagger/.dagger/lock`` across the four companion workflows.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = ROOT / ".github/workflows"
TOOLCHAIN_PATH = ROOT / ".github/ci/dagger/src/dotfiles_ci/toolchain.py"
DAGGER_LOCK_PATH = ROOT / ".github/ci/dagger/.dagger/lock"

COMPANION_WORKFLOWS: dict[str, dict[str, Any]] = {
    "rhel-remote-user.yml": {
        "top_level_permissions": True,
        "concurrency_group": "rhel-remote-user-${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}",
        "job_timeouts": {"smoke": 20},
    },
    "remote-opencode-service.yml": {
        "top_level_permissions": True,
        "concurrency_group": "remote-opencode-service-${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}",
        "job_timeouts": {"shared-service-boot": 20},
    },
    "dependency-lane-audit.yml": {
        "top_level_permissions": True,
        "concurrency_group": "dependency-lane-audit-${{ github.workflow }}-${{ github.ref }}",
        "job_timeouts": {"report": 5},
    },
    "semgrep.yml": {
        "top_level_permissions": False,
        "concurrency_group": "semgrep-${{ github.workflow }}-${{ github.ref }}",
        "job_timeouts": {"semgrep": 20},
    },
    "test-cutover-rehearsal.yml": {
        "top_level_permissions": True,
        "concurrency_group": "${{ github.workflow }}-${{ github.event_name }}-${{ github.pull_request.number || github.run_id }}",
        "job_timeouts": {
            "rehearsal-gate": 10,
            "rehearsal-shard": 150,
            "rehearsal-aggregate": 10,
        },
    },
}

ACTION_SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$")
IMAGE_DIGEST_RE = re.compile(r"^[^@\s]+@sha256:[0-9a-f]{64}$")


def _strip_comment(raw: str) -> str:
    """Strip an unquoted trailing ``# ...`` comment from a YAML scalar line."""
    in_single = False
    in_double = False
    for index, char in enumerate(raw):
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif char == "#" and not in_single and not in_double:
            if index == 0 or raw[index - 1].isspace():
                return raw[:index].rstrip()
    return raw.rstrip()


def _parse_scalar(text: str) -> Any:
    """Parse a YAML scalar or simple inline flow sequence/mapping."""
    value = _strip_comment(text).strip()
    if value == "":
        return ""
    if value == "{}":
        return {}
    if value == "[]":
        return []
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        return [] if not inner else [_parse_scalar(item) for item in inner.split(",")]
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    if value == "true":
        return True
    if value == "false":
        return False
    if value in {"null", "~"}:
        return None
    if re.fullmatch(r"-?[0-9]+", value):
        return int(value)
    return value


def _split_mapping(line: str) -> tuple[str, str] | None:
    """Split ``key: value`` outside quotes/expressions; return None if not a mapping entry."""
    in_single = False
    in_double = False
    for index, char in enumerate(line):
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif char == ":" and not in_single and not in_double:
            if index + 1 == len(line) or line[index + 1].isspace():
                key = line[:index].strip()
                if not key:
                    raise ValueError(f"empty mapping key in YAML line: {line!r}")
                if (key.startswith('"') and key.endswith('"')) or (
                    key.startswith("'") and key.endswith("'")
                ):
                    key = key[1:-1]
                return key, line[index + 1 :].strip()
    return None


def parse_workflow_yaml(text: str) -> dict[str, Any]:
    """Parse a GitHub Actions workflow YAML document using Python stdlib only.

    Supports the block mappings, block sequences, block scalars (``|``, ``>-``),
    inline lists/maps, and scalars used in repository workflows while rejecting
    tabs, duplicate sibling mapping keys, and malformed indentation.
    """
    raw_lines = text.splitlines()
    for lineno, line in enumerate(raw_lines, start=1):
        stripped = line.lstrip(" ")
        if stripped.startswith("\t"):
            raise ValueError(f"line {lineno}: tab indentation is not allowed in YAML")

    def next_significant(index: int) -> int:
        while index < len(raw_lines):
            stripped = raw_lines[index].strip()
            if stripped and not stripped.startswith("#"):
                return index
            index += 1
        return len(raw_lines)

    def read_block_scalar(index: int, parent_indent: int, folded: bool) -> tuple[str, int]:
        lines: list[str] = []
        block_indent: int | None = None
        while index < len(raw_lines):
            line = raw_lines[index]
            if not line.strip():
                lines.append("")
                index += 1
                continue
            indent = len(line) - len(line.lstrip(" "))
            if indent <= parent_indent:
                break
            if block_indent is None:
                block_indent = indent
            lines.append(line[block_indent:])
            index += 1
        joined = " ".join(part.strip() for part in lines if part.strip()) if folded else "\n".join(lines)
        return joined, index

    def parse_block(index: int, expected_indent: int) -> tuple[Any, int]:
        index = next_significant(index)
        if index >= len(raw_lines):
            return None, index
        line = raw_lines[index]
        indent = len(line) - len(line.lstrip(" "))
        if indent != expected_indent:
            raise ValueError(f"line {index + 1}: expected indent {expected_indent}, got {indent}")
        stripped = line[indent:]
        if stripped == "-" or stripped.startswith("- "):
            return parse_sequence(index, expected_indent)
        return parse_mapping(index, expected_indent)

    def parse_sequence(index: int, seq_indent: int) -> tuple[list[Any], int]:
        items: list[Any] = []
        while True:
            index = next_significant(index)
            if index >= len(raw_lines):
                break
            line = raw_lines[index]
            indent = len(line) - len(line.lstrip(" "))
            if indent < seq_indent:
                break
            if indent > seq_indent:
                raise ValueError(f"line {index + 1}: unexpected sequence indentation {indent}")
            stripped = line[indent:]
            if not (stripped == "-" or stripped.startswith("- ")):
                break
            rest = stripped[1:].lstrip(" ")
            item_indent = indent + 2
            if not rest or rest.startswith("#"):
                index = next_significant(index + 1)
                if index >= len(raw_lines):
                    items.append(None)
                    break
                child_indent = len(raw_lines[index]) - len(raw_lines[index].lstrip(" "))
                if child_indent <= seq_indent:
                    items.append(None)
                else:
                    value, index = parse_block(index, child_indent)
                    items.append(value)
                continue

            entry = _split_mapping(rest)
            if entry is None:
                items.append(_parse_scalar(rest))
                index += 1
                continue

            item_map: dict[str, Any] = {}
            key, val_text = entry
            val_clean = _strip_comment(val_text)
            if val_clean in {"|", ">", ">-", "|-"}:
                value, index = read_block_scalar(index + 1, item_indent, folded=val_clean.startswith(">"))
                item_map[key] = value
            elif val_clean == "":
                next_idx = next_significant(index + 1)
                if next_idx < len(raw_lines):
                    next_ind = len(raw_lines[next_idx]) - len(raw_lines[next_idx].lstrip(" "))
                    if next_ind > item_indent:
                        value, index = parse_block(next_idx, next_ind)
                        item_map[key] = value
                    else:
                        item_map[key] = None
                        index = next_idx
                else:
                    item_map[key] = None
                    index = next_idx
            else:
                item_map[key] = _parse_scalar(val_text)
                index += 1

            # Collect remaining mapping keys belonging to this sequence item.
            next_idx = next_significant(index)
            if next_idx < len(raw_lines):
                next_ind = len(raw_lines[next_idx]) - len(raw_lines[next_idx].lstrip(" "))
                if next_ind > item_indent:
                    raise ValueError(f"line {next_idx + 1}: unexpected mapping indent {next_ind}")
                if next_ind == item_indent:
                    item_map, index = parse_mapping(next_idx, item_indent, target=item_map)
                else:
                    index = next_idx
            else:
                index = next_idx
            items.append(item_map)
        return items, index

    def parse_mapping(
        index: int,
        map_indent: int,
        *,
        target: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], int]:
        mapping: dict[str, Any] = {} if target is None else target
        while True:
            index = next_significant(index)
            if index >= len(raw_lines):
                break
            line = raw_lines[index]
            indent = len(line) - len(line.lstrip(" "))
            if indent < map_indent:
                break
            if indent > map_indent:
                raise ValueError(f"line {index + 1}: unexpected mapping indent {indent} (expected {map_indent})")
            stripped = line[indent:]
            if stripped == "-" or stripped.startswith("- "):
                break
            entry = _split_mapping(stripped)
            if entry is None:
                raise ValueError(f"line {index + 1}: expected mapping entry, got {stripped!r}")
            key, val_text = entry
            if key in mapping:
                raise ValueError(f"line {index + 1}: duplicate mapping key {key!r}")
            val_clean = _strip_comment(val_text)
            if val_clean in {"|", ">", ">-", "|-"}:
                value, index = read_block_scalar(index + 1, map_indent, folded=val_clean.startswith(">"))
                mapping[key] = value
            elif val_clean == "":
                next_idx = next_significant(index + 1)
                if next_idx < len(raw_lines):
                    next_ind = len(raw_lines[next_idx]) - len(raw_lines[next_idx].lstrip(" "))
                    if next_ind > map_indent:
                        value, index = parse_block(next_idx, next_ind)
                        mapping[key] = value
                    else:
                        mapping[key] = None
                        index = next_idx
                else:
                    mapping[key] = None
                    index = next_idx
            else:
                mapping[key] = _parse_scalar(val_text)
                index += 1
        return mapping, index

    parsed, end_index = parse_block(0, 0)
    if next_significant(end_index) != len(raw_lines):
        raise ValueError(f"unparsed trailing YAML content at line {end_index + 1}")
    if not isinstance(parsed, dict):
        raise ValueError("workflow document root must be a YAML mapping")
    return parsed


def _load_workflow(name: str) -> dict[str, Any]:
    path = WORKFLOWS_DIR / name
    assert path.is_file(), f"missing companion workflow: {path}"
    return parse_workflow_yaml(path.read_text(encoding="utf-8"))


def _load_toolchain() -> Any:
    spec = importlib.util.spec_from_file_location("dagger_ci_toolchain_hardening", TOOLCHAIN_PATH)
    assert spec is not None and spec.loader is not None, f"cannot load {TOOLCHAIN_PATH}"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_workflow_yaml_parser_rejects_duplicate_keys_and_tabs() -> None:
    with pytest.raises(ValueError, match="duplicate mapping key"):
        parse_workflow_yaml("name: one\nname: two\n")
    with pytest.raises(ValueError, match="tab indentation"):
        parse_workflow_yaml("jobs:\n\tsmoke:\n    runs-on: ubuntu-latest\n")


@pytest.mark.parametrize("workflow_name", sorted(COMPANION_WORKFLOWS))
def test_companion_workflow_permissions_are_read_only(workflow_name: str) -> None:
    raw = (WORKFLOWS_DIR / workflow_name).read_text(encoding="utf-8")
    assert "pull_request_target" not in raw

    workflow = _load_workflow(workflow_name)
    expected = COMPANION_WORKFLOWS[workflow_name]
    top_permissions = workflow.get("permissions")
    if expected["top_level_permissions"]:
        assert top_permissions == {"contents": "read"}
    elif top_permissions is not None:
        assert top_permissions == {"contents": "read"}

    jobs = workflow.get("jobs")
    assert isinstance(jobs, dict) and jobs
    for job_name, job in jobs.items():
        assert isinstance(job, dict), f"{workflow_name}:{job_name} must be a mapping"
        effective_permissions = job.get("permissions", top_permissions)
        assert effective_permissions == {"contents": "read"}, (
            f"{workflow_name}:{job_name} must enforce contents: read only"
        )


@pytest.mark.parametrize("workflow_name", sorted(COMPANION_WORKFLOWS))
def test_companion_workflow_concurrency_is_non_cancelling(workflow_name: str) -> None:
    workflow = _load_workflow(workflow_name)
    expected = COMPANION_WORKFLOWS[workflow_name]
    concurrency = workflow.get("concurrency")
    assert isinstance(concurrency, dict), f"{workflow_name} must define top-level concurrency"
    assert concurrency.get("group") == expected["concurrency_group"]
    assert concurrency.get("cancel-in-progress") is False


@pytest.mark.parametrize("workflow_name", sorted(COMPANION_WORKFLOWS))
def test_companion_workflow_jobs_enforce_bounded_timeouts(workflow_name: str) -> None:
    workflow = _load_workflow(workflow_name)
    expected_timeouts = COMPANION_WORKFLOWS[workflow_name]["job_timeouts"]
    jobs = workflow["jobs"]
    assert set(jobs) == set(expected_timeouts)
    for job_name, expected_minutes in expected_timeouts.items():
        timeout = jobs[job_name].get("timeout-minutes")
        assert type(timeout) is int and timeout == expected_minutes, (
            f"{workflow_name}:{job_name} expected timeout-minutes: {expected_minutes}, got {timeout!r}"
        )


@pytest.mark.parametrize("workflow_name", sorted(COMPANION_WORKFLOWS))
def test_companion_workflow_actions_are_sha_pinned_and_checkouts_disable_credentials(
    workflow_name: str,
) -> None:
    workflow = _load_workflow(workflow_name)
    checkout_count = 0
    for job_name, job in workflow["jobs"].items():
        steps = job.get("steps")
        assert isinstance(steps, list) and steps, f"{workflow_name}:{job_name} must define steps"
        for step in steps:
            assert isinstance(step, dict)
            uses = step.get("uses")
            if uses is None:
                continue
            assert isinstance(uses, str)
            assert ACTION_SHA_RE.fullmatch(uses), (
                f"{workflow_name}:{job_name} uses unpinned action {uses!r}"
            )
            if uses.startswith("actions/checkout@"):
                checkout_count += 1
                step_with = step.get("with")
                assert isinstance(step_with, dict), (
                    f"{workflow_name}:{job_name} actions/checkout must define with.persist-credentials: false"
                )
                assert step_with.get("persist-credentials") is False
    assert checkout_count >= 1, f"{workflow_name} must exercise actions/checkout hardening"


def test_rhel_remote_user_container_matches_toolchain_ubi_digest_and_dagger_lock() -> None:
    toolchain = _load_toolchain()
    expected_container = f"{toolchain.UBI_IMAGE}@{toolchain.UBI_INDEX_DIGEST}"
    assert IMAGE_DIGEST_RE.fullmatch(expected_container)

    workflow = _load_workflow("rhel-remote-user.yml")
    container = workflow["jobs"]["smoke"].get("container")
    assert container == expected_container

    lock_lines = [json.loads(line) for line in DAGGER_LOCK_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    ubi_entries = [
        entry
        for entry in lock_lines[1:]
        if isinstance(entry, list)
        and len(entry) >= 4
        and entry[1] == "container.from"
        and isinstance(entry[2], list)
        and entry[2][0] == toolchain.UBI_IMAGE
    ]
    assert ubi_entries, f"expected {toolchain.UBI_IMAGE} pin in {DAGGER_LOCK_PATH}"
    for entry in ubi_entries:
        assert entry[3] == toolchain.UBI_INDEX_DIGEST
