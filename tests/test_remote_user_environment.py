import base64
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import stat
import sys
import subprocess
import threading

from typing import Any

import pytest


ROOT = Path(__file__).parents[1]


def test_remote_user_ci_uses_ubi10_and_tracks_its_runtime_inputs() -> None:
    workflow = (ROOT / ".github/workflows/rhel-remote-user.yml").read_text()
    assert "container: registry.access.redhat.com/ubi10/ubi" in workflow
    for path in (".github/workflows/rhel-remote-user.yml", "install/rhel.py",
                 "tests/rhel_target_smoke.sh", "private_dot_config/systemd/user/herdr.service"):
        assert f'"{path}"' in workflow
    assert not (ROOT / ".github/workflows/centos-remote-user.yml").exists()


def _render(path: str, **overrides: object) -> str:
    data: dict[str, Any] = {
        "chezmoi": {"os": "linux", "arch": "amd64"},
        "dotfiles_ai": {
            "remote_user_environment": {"enabled": True},
            "state": {"root": "/shared/state"},
            "codex": {"channel": "stable"},
            "opencode": {
                "version": "1.18.25",
                "vertex_project": "local-project",
                "vertex_location": "global",
                "vertex_credentials": "/shared/application_default_credentials.json",
                "vertex_account": "",
            },
            "herdr": {"host_enabled": False},
        }
    }
    for dotted, value in overrides.items():
        node = data
        parts = dotted.split(".")
        for part in parts[:-1]:
            node = node[part]
        node[parts[-1]] = value
    return subprocess.run(
        [
            "chezmoi", "-S", str(ROOT), "--config", "/dev/null",
            "--config-format", "toml", "--override-data", json.dumps(data),
            "execute-template",
        ],
        input=(ROOT / path).read_text(), text=True, capture_output=True, check=True,
    ).stdout


def test_remote_user_environment_has_distinct_pinned_assets() -> None:
    defaults = (ROOT / ".chezmoidata.toml").read_text()
    example = (ROOT / "config.example.toml").read_text()
    remote_example = (ROOT / "config.remote-user.example.toml").read_text()
    ignore = (ROOT / ".chezmoiignore").read_text()
    tools = (ROOT / "run_onchange_after_install-guest-development-tools.sh.tmpl").read_text()
    starship = (ROOT / "run_onchange_after_install-starship.sh.tmpl").read_text()
    atuin = (ROOT / "run_onchange_after_install-atuin.sh.tmpl").read_text()
    codex = (ROOT / "dot_local/bin/executable_codex-update-all").read_text()
    opencode = (ROOT / "dot_local/bin/executable_opencode-install.tmpl").read_text()
    assert "opencode-package/release-lock.json" in opencode
    assert "managed OpenCode release lock is unsafe" in opencode
    herdr = (ROOT / "run_onchange_after_install-00-remote-herdr.sh.tmpl").read_text()

    assert "[dotfiles_ai.remote_user_environment]" in defaults
    assert "[data.dotfiles_ai.remote_user_environment]" in example
    assert "[data.dotfiles_ai.remote_user_environment]" in remote_example
    assert 'enabled = true' in remote_example
    assert "role =" not in remote_example
    for forbidden in ("password =", "token =", "api_key =", "secret ="):
        assert forbidden not in remote_example.lower()
    assert "remote_user_environment.enabled" in ignore
    assert "remote_workspace.enabled" in ignore
    assert "docker-compose-linux-x86_64" in tools
    assert "dba9d98e1ba5bfe11d88c99b9bd32fc4a0624a30fafe68eea34d61a3e42fd372" in tools
    assert "op_linux_amd64_v2.39.0.zip" in tools
    assert "6fba7f376b6c6dec49f41b06408930a43ad064cce103c6a2ce5b3d0413a86434" in tools
    assert "google-cloud-cli-580.0.0-linux-x86_64.tar.gz" in tools
    assert "e580c04b45dfa2e537b8dc0cf7c828e46a65bc77ef61de69161e1f3a124d7480" in tools
    assert "asset=starship-x86_64-unknown-linux-musl.tar.gz" in starship
    assert "b7c232b0e8249d8e55a40beb79c5c43a7d370f3f9408bd215deb0170daeaadf3" in starship
    assert "asset=atuin-x86_64-unknown-linux-musl.tar.gz" in atuin
    assert "5772df4121174a9f0b71c17260727794fde22a71b5a3ee5ac07b227eebcbfa9a" in atuin
    assert "codex-x86_64-unknown-linux-musl" in codex
    assert "api.github.com/repos/openai/codex/releases/latest" in codex
    assert 'channel = "stable"' in defaults
    assert "opencode-linux-x64.tar.gz" in defaults
    assert "linux_amd64_asset_url" in opencode
    assert "58a3729a6f3432dd6d2917fcc4a949788891a035818646ad480e12c947f56e78" in defaults
    assert "herdr-linux-x86_64" in defaults
    assert "linux_amd64_asset_url" in herdr
    assert "14d9e8bc8b4a9e0118d77c32266f76d461f09b40342eb23752960bd89f59929d" in defaults
    for source in (tools, starship, atuin, opencode, herdr):
        assert "remote_user_environment.enabled" in source
        assert "uname -m" in source
    assert "DOTFILES_AI_REMOTE_USER_ENVIRONMENT" in codex
    assert "platform.machine" in codex
    rendered_tools = _render("run_onchange_after_install-guest-development-tools.sh.tmpl")
    assert 'exec "$HOME/.local/share/google-cloud-sdk-580.0.0/bin/gcloud" "$@"' in rendered_tools
    assert 'ln -sfn "$destination/bin/gcloud"' not in rendered_tools
    assert "DOTFILES_AI_SYSTEMCTL" in tools
    assert "install-00-remote-herdr.sh" in ignore
    assert "install-01-remote-opencode.sh" in ignore
    wrapper = (ROOT / "dot_local/bin/executable_opencode.tmpl").read_text()
    assert 'herdr-opencode-restore' not in wrapper
    assert 'herdr_host' not in wrapper
    assert 'exec "$HOME/.local/bin/opencode-update-all" exec-managed "$@"' in wrapper


def test_opencode_bootstrap_ignores_legacy_lock_and_preserves_native_binary(tmp_path: Path) -> None:
    home = tmp_path / "home"
    binary = home / ".opencode/bin/opencode"
    lock = home / ".local/state/dotfiles-ai/opencode-package/release-lock.json"
    binary.parent.mkdir(parents=True)
    lock.parent.mkdir(parents=True)
    binary.write_text('#!/bin/sh\nprintf "opencode v2.0.99\\n"\n')
    binary.chmod(0o700)
    before = binary.read_bytes()
    script = tmp_path / "opencode-install"
    script.write_text(_render("dot_local/bin/executable_opencode-install.tmpl"))
    script.chmod(0o755)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    curl = fake_bin / "curl"
    curl.write_text('#!/bin/sh\nexit 93\n')
    curl.chmod(0o755)
    environment = {**os.environ, "HOME": str(home),
                   "PATH": f"{fake_bin}:{os.environ['PATH']}"}
    lock.write_text("{}")

    result = subprocess.run([script], text=True, capture_output=True,
                            env=environment)
    assert result.returncode == 0
    assert binary.read_bytes() == before

    lock.unlink()
    lock.symlink_to(tmp_path / "missing")
    result = subprocess.run([script], text=True, capture_output=True,
                            env=environment)
    assert result.returncode == 0, result.stderr
    assert binary.read_bytes() == before
    lock.unlink()
    lock.mkdir()
    result = subprocess.run([script], text=True, capture_output=True,
                            env=environment)
    assert result.returncode == 0, result.stderr
    assert binary.read_bytes() == before
    assert not (home / '.local/state/opencode').exists()


def test_remote_agent_wrappers_force_per_user_state_and_adc(monkeypatch) -> None:
    # Local answers only: the machine environment case is covered in test_rhel_target.py.
    monkeypatch.delenv("GOOGLE_VERTEX_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_VERTEX_LOCATION", raising=False)
    opencode = _render("dot_local/bin/executable_opencode.tmpl")
    codex = _render("dot_local/bin/executable_codex.tmpl")
    vertex = _render("dot_local/bin/executable_vertex-reauth.tmpl")
    config = json.loads(_render(".chezmoitemplates/opencode.json.tmpl"))

    assert 'export XDG_CONFIG_HOME="$HOME/.config"' in opencode
    assert 'export XDG_DATA_HOME="$HOME/.local/share"' in opencode
    assert 'export XDG_STATE_HOME="$HOME/.local/state"' in opencode
    assert 'export XDG_CACHE_HOME="$HOME/.cache"' in opencode
    installer = _render('dot_local/bin/executable_opencode-install.tmpl')
    assert '/shared/state' not in installer
    assert 'export XDG_STATE_HOME="$HOME/.local/state"' in installer
    assert 'target="$HOME/.opencode/bin/opencode"' in opencode + installer
    assert 'exec-managed' not in opencode
    assert "/shared/state" not in opencode + codex
    assert 'export CODEX_HOME="$HOME/.local/state/dotfiles-ai/codex"' in codex
    # The private binding and login helper select the same explicit file.
    binding = json.loads(_render("private_dot_config/dotfiles-ai/opencode-vertex/private_binding.json.tmpl"))
    assert binding["credentials"] == "/shared/application_default_credentials.json"
    assert f'ADC="{binding["credentials"]}"' in vertex
    assert binding["credentials"] not in json.dumps(config)
    assert '$HOME/.config/gcloud/application_default_credentials.json' not in vertex
    assert 'refusing the default ADC' in vertex
    # RHEL target (INT-107): the built-in google-vertex provider; the old ID is gone.
    assert not {"google-vertex", "google-vertex-anthropic"} & config["provider"].keys()
    assert config["providers"]["google-vertex"]["settings"] == {
        "project": "local-project", "location": "global",
        "transport": "http", "accessToken": "dotfiles-ai.isolated-vertex.v1",
    }


def test_remote_vertex_credential_defaults_to_an_isolated_path(monkeypatch) -> None:
    # Local answers only: the machine environment case is covered in test_rhel_target.py.
    monkeypatch.delenv("GOOGLE_VERTEX_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_VERTEX_LOCATION", raising=False)
    unconfigured = {"dotfiles_ai.opencode.vertex_credentials": ""}
    vertex = _render("dot_local/bin/executable_vertex-reauth.tmpl", **unconfigured)
    config = json.loads(_render(".chezmoitemplates/opencode.json.tmpl", **unconfigured))

    isolated = ".config/gcloud-vertex/application_default_credentials.json"
    # Both renders resolve the same isolated credential on remote.
    assert f'ADC="$HOME/{isolated}"' in vertex
    binding = json.loads(_render("private_dot_config/dotfiles-ai/opencode-vertex/private_binding.json.tmpl",
                                 **unconfigured))
    assert binding["credentials"] == str(Path.home() / isolated)
    assert isolated not in json.dumps(config)
    # Nothing in the remote render touches the default ADC: the only permitted
    # reference is vertex-reauth's own refusal of it.
    default_adc = "gcloud/application_default_credentials.json"
    assert vertex.count(default_adc) == 1 and "refusing the default ADC" in vertex
    assert default_adc not in json.dumps(config)


def _commit(repository: Path, content: str) -> str:
    (repository / "managed.txt").write_text(content)
    subprocess.run(["git", "add", "managed.txt"], cwd=repository, check=True)
    subprocess.run(["git", "commit", "-m", content], cwd=repository, check=True,
                   capture_output=True)
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repository, check=True,
        text=True, capture_output=True,
    ).stdout.strip()
