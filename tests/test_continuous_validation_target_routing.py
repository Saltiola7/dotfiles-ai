"""Portable validation target routing and cross-architecture refusal tests."""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from continuous_validation import runner, target_routing


def test_omarchy_try_arm64_routes_neutral_repos_locally_and_amd64_repos_remotely(
    tmp_path: Path,
) -> None:
    amd64_repo = tmp_path / "service-amd64"
    personal_repo = tmp_path / "personal-tool"
    cfg = {
        "schema_version": 1,
        "default_target": "local-podman",
        "podman_socket": "unix:///run/user/1000/podman/podman.sock",
        "repositories": [
            {
                "repository": str(amd64_repo),
                "target": "auto",
                "required_arch": "amd64",
                "adapter_command": ["python3", "ci/gate.py", "validate"],
            }
        ],
    }
    # Neutral repo on arm64 Omarchy uses rootless local-podman socket.
    local = target_routing.resolve_target(
        cfg,
        repository=personal_repo,
        decision="selected",
        host_arch="aarch64",
        podman_available=True,
    )
    assert local["selected_target"] == "local-podman"
    assert local["engine_uri"] == "unix:///run/user/1000/podman/podman.sock"

    # amd64-pinned repo on arm64 Omarchy routes auto -> remote-gke (never silent arm64 substitution).
    remote = target_routing.resolve_target(
        cfg,
        repository=amd64_repo,
        decision="selected",
        host_arch="aarch64",
        podman_available=True,
    )
    assert remote["selected_target"] == "remote-gke"
    assert remote["engine_uri"] is None
    assert remote["adapter_command"] == ["python3", "ci/gate.py", "validate"]


def test_explicit_local_or_vm_target_refuses_architecture_mismatch(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "strict-amd64"
    for target in ("local-podman", "vm-podman"):
        cfg = {
            "schema_version": 1,
            "default_target": "auto",
            "repositories": [
                {"repository": str(repo), "target": target, "required_arch": "amd64"}
            ],
        }
        with pytest.raises(
            runner.ValidationError, match="validation_target_arch_mismatch"
        ):
            target_routing.resolve_target(
                cfg,
                repository=repo,
                host_arch="arm64",
                podman_available=True,
                vm_runner_available=True,
            )


def test_amd64_remote_workstation_routes_affected_to_vm_podman_and_full_to_remote_gke(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "service-amd64"
    cfg = {
        "schema_version": 1,
        "default_target": "auto",
        "repositories": [
            {"repository": str(repo), "target": "auto", "required_arch": "amd64"}
        ],
    }
    affected = target_routing.resolve_target(
        cfg,
        repository=repo,
        decision="selected",
        host_arch="x86_64",
        vm_runner_available=True,
    )
    assert affected["selected_target"] == "vm-podman"

    full = target_routing.resolve_target(
        cfg,
        repository=repo,
        decision="full",
        host_arch="x86_64",
        vm_runner_available=True,
    )
    assert full["selected_target"] == "remote-gke"


def test_cli_resolve_target_and_example_profiles_parse_cleanly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in (
        "config.omarchy.example.toml",
        "config.omarchy-try.example.toml",
        "config.remote-user.example.toml",
    ):
        parsed = tomllib.loads((ROOT / name).read_text())["data"]["dotfiles_ai"][
            "validation"
        ]
        validated = target_routing.validate_routing_config(parsed)
        assert validated["schema_version"] == 1

    cfg_path = tmp_path / "routing.json"
    cfg_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "default_target": "auto",
                "repositories": [],
            }
        )
    )
    code = runner.main(
        [
            "resolve-target",
            "--config",
            str(cfg_path),
            "--decision",
            "selected",
            "--host-arch",
            "x86_64",
            "--vm-runner-available",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "resolved"
    assert payload["selected_target"] == "vm-podman"
