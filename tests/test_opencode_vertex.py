"""Render only the Vertex package and OpenCode config in a disposable home."""
import json
import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(".config/opencode/opencode.json")
PACKAGE = Path(".config/dotfiles-ai/opencode-vertex")
ADC = Path(".config/gcloud-vertex/application_default_credentials.json")


def chezmoi(home, *args, project="fixture-ai", location="global", platform="linux",
            workstation=True, remote=False, credentials=None, check=True):
    data = {
        "chezmoi": {"os": platform, "arch": "arm64"},
        "dotfiles_ai": {
            "linux_workstation": {"enabled": workstation},
            "remote_user_environment": {"enabled": remote},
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
    ], env={"HOME": str(home), "TMPDIR": str(home), "PATH": os.environ["PATH"]}, cwd=home,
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


@pytest.mark.parametrize("platform,remote", [("darwin", False), ("linux", True), ("linux", False)])
def test_other_targets_keep_their_legacy_vertex_registration(tmp_path, platform, remote):
    options = dict(platform=platform, remote=remote, workstation=False)
    config = configure(tmp_path, **options)
    name = "google-vertex" if remote else "google-vertex-anthropic"
    assert config["provider"][name]["options"]["googleAuthOptions"] == {"keyFilename": str(tmp_path / ADC)}
    assert "google-vertex" not in config.get("providers", {})
    assert str(PACKAGE) not in chezmoi(tmp_path, "managed", **options).stdout


def test_no_project_preserves_independent_configuration(tmp_path):
    path = tmp_path / CONFIG
    path.parent.mkdir(parents=True)
    independent = {"google-vertex": {"settings": {"project": "personal-project"}}}
    plugins = ["*", "-example.*", {"package": "./other", "options": {"local": True}}]
    path.write_text(json.dumps({"providers": independent, "plugins": plugins}))
    config = configure(tmp_path, project="")
    assert config["providers"] == independent
    assert config["plugins"] == plugins
    assert str(PACKAGE) not in chezmoi(tmp_path, "managed", project="").stdout
