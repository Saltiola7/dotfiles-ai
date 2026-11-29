"""The Forgejo consumer Initiative and the parity amendment stay coherent."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
CONSUMER = ROOT / "docs/initiatives/dbsctr-forgejo-consumer-auto"
PARITY = ROOT / "docs/initiatives/dbsctr-auto-forge-parity"
SPECIFICATION = CONSUMER / "CONSUMER-AUTO.md"
DOCUMENTS = (SPECIFICATION, CONSUMER / "README.md", PARITY / "README.md")


def checked(initiative: Path) -> dict:
    run = subprocess.run(
        [sys.executable, str(ROOT / "dot_local/bin/executable_dbsctrctl"), "initiative-check",
         "--manifest", str(initiative / "MANIFEST.json"), "--json"],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    return json.loads(run.stdout)


def test_consumer_slices_wait_for_their_sources_and_github_is_no_longer_deferred():
    consumer = checked(CONSUMER)
    assert set(consumer["ready_slices"]) == {"forgejo-guard", "forgejo-ci-producer", "forgejo-owner-provider"}
    slices = {item["id"]: item for item in json.loads((CONSUMER / "MANIFEST.json").read_text())["slices"]}
    assert set(slices["forgejo-consumer-enrollment"]["depends_on"]) == set(consumer["ready_slices"])
    assert slices["forgejo-consumer-qualification"]["depends_on"] == ["forgejo-consumer-enrollment"]

    assert checked(PARITY)["ready_slices"] == ["github-auto-qualification"]
    parity = json.loads((PARITY / "MANIFEST.json").read_text())
    states = {item["id"]: item["state"] for item in parity["slices"]}
    assert "deferred" not in states.values()
    assert states["auto-qualification"] == "delivered"


def test_listed_artifacts_and_relative_links_resolve():
    for directory in (CONSUMER, PARITY):
        manifest = json.loads((directory / "MANIFEST.json").read_text())
        listed = [artifact for item in (*manifest["statements"], *manifest["slices"]) for artifact in item["artifacts"]]
        for artifact in listed:
            assert (ROOT / artifact).is_file(), artifact
    for document in DOCUMENTS:
        for target in re.findall(r"\]\(([^)\s]+)\)", document.read_text()):
            path = target.split("#", 1)[0]
            if path and "://" not in path:
                assert (document.parent / path).resolve().exists(), (document.name, target)


def test_consumer_specification_has_accessible_visual_evidence():
    body = SPECIFICATION.read_text()
    assert "## Visual Evidence" in body
    assert "quantitative" in body.lower()
    assert "**Text Equivalent.**" in body
    for diagram in re.findall(r"```mermaid\n(.*?)```", body, re.DOTALL):
        assert "accTitle:" in diagram and "accDescr:" in diagram
