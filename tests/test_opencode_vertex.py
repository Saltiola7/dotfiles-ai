"""Render only the Vertex package and OpenCode config in a disposable home."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(".config/opencode/opencode.json")
PACKAGE = Path(".config/dotfiles-ai/opencode-vertex")
ADC = Path(".config/gcloud-vertex/application_default_credentials.json")
MARKER = "dotfiles-ai.isolated-vertex.v1"


def chezmoi(home, *args, project="fixture-ai", location="global", platform="linux",
            workstation=True, remote=False, credentials=None, check=True, machine=None,
            idle=False, personal=False, headless=False):
    data = {
        "chezmoi": {"os": platform, "arch": "amd64" if remote else "arm64"},
        "dotfiles_ai": {
            "linux_workstation": {"enabled": workstation},
            "headless_server": {"enabled": headless},
            "remote_user_environment": {"enabled": remote, "idle_hold": idle},
            "personal_ai": {"enabled": personal},
            "opencode": {
                "vertex_project": project, "vertex_location": location,
                "vertex_account": "fixture@example.com",
                "vertex_credentials": str(home / ADC) if credentials is None else credentials,
            },
        },
    }
    result = subprocess.run([
        "chezmoi", "-S", str(ROOT), "-D", str(home), "--config", "/dev/null",
        "--config-format", "toml", "--override-data", json.dumps(data),
        "--cache", str(home / "cache"), "--persistent-state", str(home / "state"), *args,
    ], env={"HOME": str(home), "TMPDIR": str(home), "PATH": os.environ["PATH"], **(machine or {})}, cwd=home,
        capture_output=True, text=True, timeout=25)
    if check:
        assert result.returncode == 0, result.stderr
    return result


def configure(home, **options):
    path = home / CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    chezmoi(home, "apply", str(path), **options)
    assert path.stat().st_mode & 0o777 == 0o600
    return json.loads(path.read_text())


def install(home, **options):
    package = home / PACKAGE
    package.parent.mkdir(parents=True, exist_ok=True)
    chezmoi(home, "apply", str(package), **options)
    return configure(home, **options)


@pytest.mark.parametrize("platform,remote", [("darwin", False), ("linux", True), ("linux", False)])
def test_other_targets_keep_their_legacy_vertex_registration(tmp_path, platform, remote):
    options = dict(platform=platform, remote=remote, workstation=False)
    config = configure(tmp_path, **options)
    name = "google-vertex" if remote else "google-vertex-anthropic"
    assert config["provider"][name]["options"]["googleAuthOptions"] == {"keyFilename": str(tmp_path / ADC)}
    assert "google-vertex" not in config.get("providers", {})
    assert str(PACKAGE) not in chezmoi(tmp_path, "managed", **options).stdout


@pytest.mark.parametrize("remote", [False, True])
def test_no_project_preserves_independent_configuration(tmp_path, remote):
    options = dict(project="", remote=remote, workstation=not remote, machine={"GOOGLE_VERTEX_LOCATION": "us-central1"})
    path = tmp_path / CONFIG
    path.parent.mkdir(parents=True)
    independent = {"google-vertex": {"settings": {"project": "personal-project"}}}
    plugins = ["*", "-example.*", {"package": "./other", "options": {"local": True}}]
    path.write_text(json.dumps({"providers": independent, "plugins": plugins}))
    config = configure(tmp_path, **options)
    assert config["providers"] == independent
    assert config["plugins"] == plugins
    assert str(PACKAGE) not in chezmoi(tmp_path, "managed", **options).stdout


def test_headless_server_does_not_adopt_machine_vertex(tmp_path):
    targets = chezmoi(tmp_path, "managed", headless=True, workstation=False,
                      machine={"GOOGLE_VERTEX_PROJECT": "another-ai"}).stdout
    assert str(PACKAGE) not in targets and str(CONFIG) not in targets


def test_workstation_migration_replacement_and_rollback(tmp_path):
    path = tmp_path / CONFIG
    package = tmp_path / PACKAGE
    path.parent.mkdir(parents=True)
    adc = tmp_path / ADC
    adc.parent.mkdir(parents=True)
    adc.write_text("untouched")
    history = tmp_path / "history"
    history.write_text("existing session")
    legacy = {"options": {"project": "fixture-ai", "location": "global",
                          "googleAuthOptions": {"keyFilename": str(adc)}}}
    plugins = ["*", "-example.*", {"package": "./other", "options": {"keep": True}}]
    local = {"provider": {"google-vertex-anthropic": legacy, "custom": {"name": "Local"}},
             "providers": {"other": {"settings": {"keep": 1}}}, "plugins": plugins,
             "permission": {"local-rule": "ask"}, "local": [1]}
    path.write_text(json.dumps(local))
    path.chmod(0o600)
    preimage = path.read_bytes()
    config = install(tmp_path)
    settings = {"project": "fixture-ai", "location": "global", "transport": "http", "accessToken": MARKER}
    assert config["providers"]["google-vertex"] == {"settings": settings}
    assert not {"google-vertex", "google-vertex-anthropic"} & config["provider"].keys()
    assert config["provider"]["custom"] == local["provider"]["custom"]
    assert config["plugins"] == [*plugins, {"package": str(package)}]
    assert str(adc) not in path.read_text() and "fixture@example.com" not in path.read_text()
    assert (package / "binding.json").stat().st_mode & 0o777 == 0o600
    assert json.loads((package / "binding.json").read_text()) == {
        "project": "fixture-ai", "location": "global", "credentials": str(adc), "account": "fixture@example.com",
    }
    assert {item.name for item in package.iterdir()} == {"package.json", "index.ts", "vertex.ts", "binding.json"}
    generation = path.read_bytes()
    assert install(tmp_path) == config
    assert path.read_bytes() == generation
    config["plugins"].append("./last")
    path.write_text(json.dumps(config))
    old_config = path.read_bytes()
    old_package = {p.name: (p.read_bytes(), p.stat().st_mode) for p in package.iterdir()}
    other = {"project": "another-ai", "location": "us-central1"}
    updated = install(tmp_path, **other)
    assert updated["plugins"] == config["plugins"]
    assert updated["providers"]["google-vertex"]["settings"] == {**settings, **other}
    assert json.loads((package / "binding.json").read_text())["project"] == "another-ai"
    retired = configure(tmp_path, project="")
    assert retired["providers"] == local["providers"]
    assert retired["plugins"] == [*plugins, "./last"]
    assert retired["local"] == [1] and retired["permission"]["local-rule"] == "ask"
    assert configure(tmp_path, project="") == retired
    assert str(PACKAGE) not in chezmoi(tmp_path, "managed", project="").stdout
    # Recover the matched package before putting its caller back.
    for name, (data, mode) in old_package.items():
        (package / name).write_bytes(data)
        (package / name).chmod(mode)
    path.write_bytes(old_config)
    assert install(tmp_path) == config
    assert old_package == {p.name: (p.read_bytes(), p.stat().st_mode) for p in package.iterdir()}
    assert configure(tmp_path, project="") == retired
    # Retire the fixture-owned package only after withdrawing its registration.
    shutil.rmtree(package)
    path.write_bytes(preimage)
    assert json.loads(path.read_text()) == local and path.stat().st_mode & 0o777 == 0o600
    assert history.read_text() == "existing session" and adc.read_text() == "untouched"


@pytest.mark.parametrize("conflict", [
    {"provider": {"google-vertex": {"options": {}}}},
    {"provider": {"google-vertex-anthropic": {"options": {"project": "private-project"}}}},
    {"providers": {"google-vertex": {"settings": {"location": "global"}}}},
    {"providers": {"google-vertex": {"settings": {"accessToken": MARKER}}}},
    {"providers": []}, {"plugins": {}}, {"plugins": ["-dotfiles-ai.opencode-vertex"]},
    {"plugins": [{"package": "../dotfiles-ai/./opencode-vertex/"}]},
    {"plugin": ["../dotfiles-ai/opencode-vertex"]},
    '{"providers":{"google-vertex":{}},"providers":{}}',
])
def test_conflicting_configuration_is_preserved(tmp_path, conflict):
    target = tmp_path / CONFIG
    target.parent.mkdir(parents=True)
    before = conflict if isinstance(conflict, str) else json.dumps(conflict)
    target.write_text(before)
    result = chezmoi(tmp_path, "apply", str(target), check=False)
    assert result.returncode and "original left unchanged" in result.stderr
    assert target.read_text() == before and "private-project" not in result.stderr


def test_conflicting_managed_route_cannot_be_overwritten_or_retired(tmp_path):
    target = tmp_path / CONFIG
    target.parent.mkdir(parents=True)
    legacy = {"options": {"project": "fixture-ai", "location": "global"}}
    target.write_text(json.dumps({"provider": {"google-vertex-anthropic": legacy}}))
    config = install(tmp_path, credentials="")
    assert "google-vertex-anthropic" not in config["provider"]
    assert config["providers"]["google-vertex"]["settings"]["accessToken"] == MARKER
    for mutation in ("options", "duplicate", "endpoint", "orphan"):
        edited = json.loads(json.dumps(config))
        if mutation == "options":
            edited["plugins"][0]["options"] = {"other": 1}
        elif mutation == "duplicate":
            edited["plugins"].append(str(tmp_path / PACKAGE))
        elif mutation == "endpoint":
            edited["providers"]["google-vertex"]["settings"]["baseURL"] = "https://example.invalid/"
        else:
            edited.pop("plugins")
        before = json.dumps(edited)
        target.write_text(before)
        for project in ("fixture-ai", ""):
            result = chezmoi(tmp_path, "apply", str(target), project=project, check=False)
            assert result.returncode and "original left unchanged" in result.stderr
            assert target.read_text() == before


def test_isolated_vertex_requests(tmp_path):
    install(tmp_path)
    result = subprocess.run(
        ["bun", str(ROOT / "tests/fixtures/opencode-vertex.ts")], cwd=tmp_path,
        env={"HOME": str(tmp_path), "TMPDIR": str(tmp_path), "PATH": os.environ["PATH"],
             "GOOGLE_CLOUD_PROJECT": "fixture-work", "BUN_INSTALL_AUTO": "disable"},
        text=True, capture_output=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "isolated Vertex requests passed"
