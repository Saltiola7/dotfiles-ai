"""Offline contracts for the portable data platform skill catalog."""

import hashlib
import json
import re
import runpy
import shutil
import subprocess
from pathlib import Path
from typing import NotRequired, TypedDict
from urllib.parse import unquote, urlsplit

import pytest

from test_opencode_control_plane import DATA, ROOT
from test_python_data_specialists import DATABRICKS
from test_python_specialists import digest, inventory, markdown_destinations, portable_path


SKILLS = ROOT / "dot_agents/skills"
TOOLKIT = "data-platform-toolkit"
REFERENCES = SKILLS / TOOLKIT / "references"
DATABASE = Path("dbsctr/references/database-specialists.md")


class LockedFile(TypedDict):
    source_path: str
    installed_path: str
    upstream_sha256: str
    packaged_sha256: str
    upstream_git_blob: str
    upstream_mode: str
    mode: str
    patch: NotRequired[str]


class LockedSource(TypedDict):
    roots: list[str]
    commit: str
    license: str
    files: dict[str, LockedFile]
    reverse_patch: str
    patch_sha256: str


def sources() -> list[LockedSource]:
    return json.loads((REFERENCES / "sources.lock.json").read_text())["sources"]


def roots() -> set[str]:
    return {Path(root).name for source in sources() for root in source["roots"]}


def test_router_covers_catalog_and_offline_cases() -> None:
    routing = (REFERENCES / "routing.md").read_text()
    database = (SKILLS / DATABASE).read_text()
    router = (SKILLS / TOOLKIT / "SKILL.md").read_text()
    assert "references/routing.md" in router
    assert "offline" in router and "directly" in router
    assert "../../dbsctr/references/database-specialists.md#databricks" in routing
    assert "../../data-platform-toolkit/references/routing.md" in database
    assert set(re.findall(r"^\| .+ \| `([a-z][\w-]+)` \|$", routing, re.M)) == roots()
    databricks = database.split("## Databricks\n", 1)[1].split("\n## ", 1)[0]
    assert {name for name in DATABRICKS if f"`{name}`" in databricks} == DATABRICKS
    fixtures = json.loads((Path(__file__).parent / "fixtures/data_platform_routes.json").read_text())
    assert {name for case in fixtures for name in case["routes"]} == roots() | DATABRICKS
    assert {"direct", "incidental", "mixed", "unavailable", "read-only"} <= {
        case.get("mode") for case in fixtures
    }


def test_pinned_bundles_match_installed_inventory(tmp_path: Path) -> None:
    packages = sources()
    assert [len(source["roots"]) for source in packages] == [28, 2, 1]
    assert len(roots()) == 31
    assert roots().isdisjoint(DATABRICKS)
    names = roots() | {TOOLKIT}
    expected_vendor = set()
    for source in packages:
        assert re.fullmatch(r"[0-9a-f]{40}", source["commit"])
        assert source["license"] == "MIT"
        for upstream, entry in source["files"].items():
            portable_path(upstream)
            relative = portable_path(entry["source_path"])
            assert relative not in expected_vendor
            expected_vendor.add(relative)
            data = (SKILLS / relative).read_bytes()
            assert digest(data) == entry["packaged_sha256"]
            if entry["upstream_sha256"] != entry["packaged_sha256"]:
                assert entry["patch"] == source["reverse_patch"]
            assert entry["mode"] == entry["upstream_mode"] == "100644"
        assert any(path == "LICENSE" for path in source["files"])
    observed_vendor = {
        path.relative_to(SKILLS)
        for directory in [*(SKILLS / name for name in roots()), REFERENCES / "common",
                          REFERENCES / "licenses"]
        for path in directory.rglob("*") if path.is_file()
    }
    assert observed_vendor == expected_vendor
    for name in names:
        text = (SKILLS / name / "SKILL.md").read_text()
        assert re.search(rf"^name: {name}$", text, re.M)

    destination = tmp_path / "destination"
    live = destination / ".agents/skills"
    sentinel = live / "unrelated/keep.md"
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text("Independent local file.\n")
    for name in DATABRICKS:
        shutil.copytree(SKILLS / name, live / name)
    before = {name: inventory(live / name) for name in DATABRICKS}
    command = ["chezmoi", "-S", str(ROOT), "-D", str(destination), "--config", "/dev/null",
               "--config-format", "toml", "--override-data", json.dumps(DATA),
               "--cache", str(tmp_path / "cache"), "--persistent-state", str(tmp_path / "state"),
               "--exclude", "scripts"]
    targets = [*(str(live / name) for name in sorted(names)), str(live / DATABASE)]
    for _ in range(2):
        subprocess.run([*command, "apply", "--parent-dirs", *targets], check=True, capture_output=True)
    assert not subprocess.run(
        [*command, "diff", "--recursive", *targets], check=True, capture_output=True
    ).stdout
    assert before == {name: inventory(live / name) for name in DATABRICKS}
    assert sentinel.read_text() == "Independent local file.\n"
    assert {path.name for path in live.iterdir()} == names | DATABRICKS | {"unrelated", "dbsctr"}
    assert (live / DATABASE).read_bytes() == (SKILLS / DATABASE).read_bytes()
    for source in packages:
        for entry in source["files"].values():
            target = live / portable_path(entry["installed_path"])
            assert digest(target.read_bytes()) == entry["packaged_sha256"]
            assert bool(target.stat().st_mode & 0o111) == (entry["mode"] == "100755")
    for name in names:
        for document in (live / name).rglob("*.md"):
            prose = re.sub(r"^\[\^[^\]]+\]: .*$", "", document.read_text(), flags=re.M)
            for link in markdown_destinations(prose):
                parsed = urlsplit(link)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                target = (document.parent / unquote(parsed.path)).resolve()
                assert target.is_relative_to(live) and target.exists(), (document, link)


def test_vendor_patches_reconstruct_pinned_files(tmp_path: Path) -> None:
    for source in sources():
        patch = REFERENCES / portable_path(source["reverse_patch"])
        assert digest(patch.read_bytes()) == source["patch_sha256"]
        for entry in source["files"].values():
            path = portable_path(entry["source_path"])
            target = tmp_path / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SKILLS / path, target)
        command = ["patch", "--batch", "--fuzz=0", "-p1", "-i", str(patch)]
        for direction in ("-R", "--forward"):
            subprocess.run([*command, direction], cwd=tmp_path, check=True, capture_output=True)
            for entry in source["files"].values():
                target = tmp_path / portable_path(entry["source_path"])
                data = target.read_bytes()
                original = direction == "-R"
                assert digest(data) == (
                    entry["upstream_sha256"] if original else entry["packaged_sha256"]
                ), target
                if original:
                    blob = f"blob {len(data)}\0".encode() + data
                    assert hashlib.sha1(blob).hexdigest() == entry["upstream_git_blob"], target


def test_fab_health_check_only_uses_requested_workspace(monkeypatch: pytest.MonkeyPatch) -> None:
    helper = runpy.run_path(str(SKILLS / "fabric-cli-core/scripts/health_check.py"))
    health = helper["run_health_checks"]
    calls: list[list[str]] = []

    def fake_fab(arguments: list[str]) -> tuple[int, str, str]:
        calls.append(arguments)
        return 0, "success", ""

    monkeypatch.setitem(health.__globals__, "run_fab_command", fake_fab)
    health()
    assert calls == [["--version"]]
    calls.clear()
    health("Sales")
    assert calls == [["--version"], ["auth", "status"], ["exists", "Sales.Workspace"]]
