"""Committed Discovery records for the Forgejo consumer Auto Initiative.

Reads committed documents and the helper's offline `initiative-check` only. It
asserts nothing about other slices' artifacts: later slices import them.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def committed_inventory() -> list[str]:
    """The tested commit's paths: Git in a checkout, the verified snapshot manifest in a staged tree."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("ci_shard_committed", ROOT / "tests/ci_shard.py")
    assert spec is not None and spec.loader is not None, "CI helper must have an executable module spec"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.committed_paths(ROOT)


HELPER = ROOT / "dot_local/bin/executable_dbsctrctl"
CONSUMER = "docs/initiatives/dbsctr-forgejo-consumer-auto/MANIFEST.json"
CONSUMER_SPEC = "docs/initiatives/dbsctr-forgejo-consumer-auto/CONSUMER-AUTO.md"
PARITY = "docs/initiatives/dbsctr-auto-forge-parity/MANIFEST.json"
FOLLOWUP = "docs/specs/dbsctr_v3_lifecycle/features/published-feature-followup.md"
SLICE = "draft-followup-route"


def manifest(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def slices(value, state):
    return sorted(item["id"] for item in value["slices"] if item["state"] == state)


def checked(relative):
    report = subprocess.run(
        [sys.executable, str(HELPER), "initiative-check", "--manifest", str(ROOT / relative), "--json"],
        cwd=ROOT, text=True, capture_output=True, check=True, timeout=90,
    )
    return json.loads(report.stdout)


def test_consumer_initiative_records_delivered_prerequisites_and_readies_one_core_launcher():
    value = manifest(CONSUMER)
    report = checked(CONSUMER)
    assert report["initiative_id"] == "dbsctr-forgejo-consumer-auto"
    assert slices(value, "delivered") == [
        "draft-followup-route", "forgejo-ci-producer", "forgejo-controller-consumer",
        "forgejo-guard", "forgejo-owner-provider"]
    assert report["ready_slices"] == slices(value, "ready") == [
        "forgejo-ci-one-core"]


def test_consumer_specification_states_the_controller_for_a_real_repository():
    spec = (ROOT / CONSUMER_SPEC).read_text(encoding="utf-8")
    assert "## Controller for a real repository\n" in spec
    section = spec.split("## Controller for a real repository\n", 1)[1].split("\n## ", 1)[0]
    rows = [line.split("|")[1].strip() for line in section.splitlines() if line.startswith("|")]
    assert {"Merge grant", "Review before merge"} <= set(rows)


def test_parity_initiative_record_is_brought_up_to_date():
    value = manifest(PARITY)
    report = checked(PARITY)
    assert report["initiative_id"] == "dbsctr-auto-forge-parity"
    assert report["ready_slices"] == slices(value, "ready") == [
        "discovery-approval-reuse", "github-qualification-source",
    ]
    assert "github-recipe-tooling" in slices(value, "delivered")
    assert "github-protection-reader" in slices(value, "delivered")
    by_id = {item["id"]: item for item in value["slices"]}
    assert "github-protection-reader" in by_id["github-auto-qualification"]["depends_on"]
    assert set(by_id["github-qualification-source"]["depends_on"]) == {
        "github-recipe-tooling", "github-protection-reader"}
    assert by_id["github-qualification-source"]["requirements"] == ["INT-036", "INT-037"]
    assert slices(value, "discovering") == ["github-auto-qualification"]
    assert slices(value, "deferred") == []


def test_follow_up_slice_closure_artifacts_exist_and_are_committed():
    by_id = {item["id"]: item for item in manifest(CONSUMER)["slices"]}
    closure, pending = set(), [SLICE]
    while pending:
        for identifier in by_id[pending.pop()]["depends_on"]:
            if identifier not in closure:
                closure.add(identifier)
                pending.append(identifier)
    artifacts = sorted({path for identifier in (SLICE, *closure) for path in by_id[identifier]["artifacts"]})
    assert artifacts == [FOLLOWUP]
    for path in artifacts:
        target = ROOT / path
        assert target.is_file() and not target.is_symlink(), path
        if os.environ.get("CI_SNAPSHOT_MANIFEST"):
            # A staged tree is one commit: its verified manifest says what is committed.
            assert path in committed_inventory(), path
            continue
        for arguments in (["ls-files", "--error-unmatch", "--", path], ["cat-file", "-e", f"HEAD:{path}"]):
            subprocess.run(["git", *arguments], cwd=ROOT, check=True, capture_output=True, timeout=90)


def test_follow_up_specification_states_four_plain_draft_follow_up_rules():
    spec = (ROOT / FOLLOWUP).read_text(encoding="utf-8")
    section = spec.split("## Plain draft follow-up\n", 1)[1].split("\n## ", 1)[0]
    assert re.findall(r"^(\d)\. ", section, flags=re.MULTILINE) == ["1", "2", "3", "4"]
    readme = (ROOT / "docs/specs/dbsctr_v3_lifecycle/README.md").read_text(encoding="utf-8")
    assert "plain cycle" in readme


def test_follow_up_specification_relative_links_resolve():
    spec = (ROOT / FOLLOWUP).read_text(encoding="utf-8")
    relative = [link for link in re.findall(r"\]\(([^)]+)\)", spec)
                if "://" not in link and not link.startswith(("#", "/"))]
    assert relative
    for link in relative:
        assert ((ROOT / FOLLOWUP).parent / link.split("#", 1)[0]).resolve().is_file(), link
