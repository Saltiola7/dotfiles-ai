"""Report duplicate full-suite dependency pins in declared GitHub Actions jobs."""
from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path
import re
import sys
import tomllib

import yaml


# Deliberately accept only local static axes and the event-list fromJSON form
# used by the main workflow. Never execute expressions or guess at unfamiliar YAML.
EVENT_AXIS = re.compile(
    r"""^\$\{\{\s*fromJSON\(\((?P<events>github\.event_name == '[a-z_]+'"""
    r"""(?: \|\| github\.event_name == '[a-z_]+')*)\) && '(?P<match>[^']+)'"""
    r""" \|\| '(?P<other>[^']+)'\)\s*\}\}$"""
)


def axis_values(value, event: str) -> list:
    if isinstance(value, str):
        match = EVENT_AXIS.fullmatch(value)
        if match is None:
            raise ValueError(f"unsupported dynamic axis: {value!r}")
        event_names = re.findall(r"'([a-z_]+)'", match["events"])
        value = json.loads(match["match" if event in event_names else "other"])
    if not isinstance(value, list) or not value or any(
        not isinstance(item, SCALAR) or (isinstance(item, str) and "${{" in item)
        for item in value
    ):
        raise ValueError("axis must contain one or more scalar choices")
    return value


MAX_MATRIX_ROWS = 256
SCALAR = (str, int, bool, float)


def literal_overrides(matrix: dict, key: str) -> list[dict]:
    value = matrix.get(key, [])
    if not isinstance(value, list) or len(value) > MAX_MATRIX_ROWS:
        raise ValueError(f"{key} must be a bounded list of literal mappings")
    if any(not isinstance(row, dict) or any(
        not isinstance(name, str) or not isinstance(item, SCALAR)
        or (isinstance(item, str) and "${{" in item)
        for name, item in row.items()
    ) for row in value):
        raise ValueError(f"{key} must contain literal mappings")
    return value


def matrix_rows(matrix: dict, event: str) -> list[dict]:
    axes = {key: axis_values(value, event) for key, value in matrix.items()
            if key not in {"include", "exclude"}}
    inclusions = literal_overrides(matrix, "include")
    exclusions = literal_overrides(matrix, "exclude")
    if math.prod(map(len, axes.values())) > MAX_MATRIX_ROWS:
        raise ValueError("matrix expansion exceeds advisory row limit")
    originals = [
        dict(zip(axes, choices, strict=True))
        for choices in itertools.product(*axes.values())
        if axes
    ]
    # Exclude matches a subset of keys. GitHub processes include afterward:
    # an include updates compatible original combinations, or adds a new one.
    # Additions are not candidates for later includes.
    for exclusion in exclusions:
        originals = [
            row for row in originals
            if not all(key in row and row[key] == value for key, value in exclusion.items())
        ]
    rows = [row.copy() for row in originals]
    for inclusion in inclusions:
        matched = False
        for original, row in zip(originals, rows, strict=False):
            if all(key not in original or original[key] == value
                   for key, value in inclusion.items()):
                row.update(inclusion)
                matched = True
        if not matched:
            if len(rows) >= MAX_MATRIX_ROWS:
                raise ValueError("matrix expansion exceeds advisory row limit")
            rows.append(inclusion.copy())
    return rows


def check_classification(matrix: dict, pins: list[str], shards: list[str],
                         profiles: list[str]) -> None:
    axes = pins + shards + profiles
    if not pins or len(set(axes)) != len(axes):
        raise ValueError("each dependency, shard, and profile axis must be classified exactly once")
    present = set(matrix) - {"include", "exclude"}
    for setting in ("include", "exclude"):
        for row in literal_overrides(matrix, setting):
            present.update(row)
    unclassified = present - set(axes)
    if unclassified:
        raise ValueError(f"unclassified matrix axes: {', '.join(sorted(unclassified))}")


def duplicate_profiles(rows: list[dict], pin_axes: list[str], shard_axes: list[str],
                       profile_axes: list[str]) -> list:
    profiles: dict[tuple, set[tuple]] = {}
    for row in rows:
        if set(pin_axes + shard_axes + profile_axes) != row.keys():
            raise ValueError(f"matrix row does not match declared axes: {row}")
        profile = tuple(sorted((key, str(row[key])) for key in profile_axes))
        pins = tuple((key, str(row[key])) for key in pin_axes)
        profiles.setdefault(profile, set()).add(pins)
    return [(profile, sorted(pins)) for profile, pins in sorted(profiles.items())
            if len(pins) > 1]


def show_fields(fields) -> str:
    return ", ".join(f"{key}={value}" for key, value in fields) or "default"


def audit(root: Path) -> list[str]:
    findings = []
    config = tomllib.loads((root / ".github/ci/dependency-lanes.toml").read_text(encoding="utf-8"))
    entries = config["full_suite"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("inventory must declare at least one full-suite job")
    for entry in entries:
        label = f"{entry['workflow']}:{entry['job']}"
        try:
            workflow = yaml.safe_load((root / entry["workflow"]).read_text(encoding="utf-8"))
            job = workflow["jobs"][entry["job"]]
            matrix = job["strategy"]["matrix"]
            if not isinstance(matrix, dict):
                raise ValueError("job matrix is not an inline mapping")
            pins = entry["dependency_axes"]
            shards = entry["shard_axes"]
            profiles = entry["profile_axes"]
            check_classification(matrix, pins, shards, profiles)
            for event in entry["events"]:
                rows = matrix_rows(matrix, event)
                if not rows:
                    raise ValueError(f"{event}: no matrix rows resolved")
                for profile, combinations in duplicate_profiles(rows, pins, shards, profiles):
                    options = " / ".join(show_fields(pin) for pin in combinations)
                    findings.append(f"DUPLICATE {label} [{event}; {show_fields(profile)}]: {options}")
        except (ValueError, TypeError, KeyError, OSError, yaml.YAMLError) as error:
            findings.append(f"UNREVIEWED {label}: {error}")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    try:
        findings = audit(args.root)
    except (ValueError, KeyError, TypeError, OSError) as error:
        findings = [f"UNREVIEWED inventory: {error}"]
    if findings:
        print(*findings, sep="\n")
    else:
        print("No duplicate dependency pins in the declared full-suite matrices.")
    if any(finding.startswith("UNREVIEWED ") for finding in findings):
        print("Manual review required for unresolved entries.", file=sys.stderr)
    return 0  # Advisory only; native required checks still decide merge eligibility.


if __name__ == "__main__":
    raise SystemExit(main())
