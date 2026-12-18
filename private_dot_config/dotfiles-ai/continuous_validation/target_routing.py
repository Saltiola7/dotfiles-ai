"""Portable validation target routing across Linux/macOS hosts and container backends.

Resolves ``[data.dotfiles_ai.validation]`` policy without embedding organization-specific
identifiers, endpoints, or credentials. Enforces architecture parity so an ``arm64`` host
never silently substitutes local execution for an ``amd64``-pinned repository contract.
"""

from __future__ import annotations

import json
import os
import platform
import stat
import tomllib
from pathlib import Path
from typing import Any

from . import runner

SCHEMA_VERSION = 1
TARGETS = frozenset({"auto", "local-podman", "vm-podman", "remote-gke"})
REQUIRED_ARCHS = frozenset({"any", "amd64", "arm64"})
DECISIONS = frozenset({"none", "selected", "affected", "full"})
TOP_FIELDS = {"schema_version", "default_target", "podman_socket", "repositories"}
REPO_FIELDS = {"repository", "target", "required_arch", "adapter_command"}
ARCH_ALIASES = {
    "x86_64": "amd64",
    "amd64": "amd64",
    "aarch64": "arm64",
    "arm64": "arm64",
}


def normalize_arch(machine: str | None = None) -> str:
    raw = (machine or platform.machine()).strip().lower()
    return ARCH_ALIASES.get(raw, raw)


def default_podman_socket(
    *, uid: int | None = None, runtime_dir: str | None = None
) -> str:
    user_id = os.getuid() if uid is None else uid
    xdg = (
        runtime_dir
        if runtime_dir is not None
        else os.environ.get("XDG_RUNTIME_DIR", "")
    )
    base = xdg.strip() or f"/run/user/{user_id}"
    return f"unix://{base.rstrip('/')}/podman/podman.sock"


def socket_exists(engine_uri: str) -> bool:
    if not engine_uri.startswith("unix://"):
        return False
    sock_path = Path(engine_uri.removeprefix("unix://"))
    try:
        mode = sock_path.lstat().st_mode
    except OSError:
        return False
    return stat.S_ISSOCK(mode)


def validate_routing_config(value: Any) -> dict[str, Any]:
    """Validate closed ``[data.dotfiles_ai.validation]`` table; empty/None yields defaults."""
    if value is None:
        return {
            "schema_version": SCHEMA_VERSION,
            "default_target": "auto",
            "podman_socket": None,
            "repositories": [],
        }
    if not isinstance(value, dict) or not set(value) <= TOP_FIELDS:
        raise runner.ValidationError("validation_routing_schema_invalid")
    version = value.get("schema_version", SCHEMA_VERSION)
    if type(version) is not int or version != SCHEMA_VERSION:
        raise runner.ValidationError("validation_routing_schema_invalid")
    default_target = value.get("default_target", "auto")
    if default_target not in TARGETS:
        raise runner.ValidationError("validation_routing_target_invalid")
    podman_socket = value.get("podman_socket")
    if podman_socket is not None and (
        not isinstance(podman_socket, str)
        or not podman_socket.startswith("unix:///")
        or any(ch.isspace() for ch in podman_socket)
    ):
        raise runner.ValidationError("validation_routing_socket_invalid")
    raw_repos = value.get("repositories", [])
    if not isinstance(raw_repos, list) or len(raw_repos) > 128:
        raise runner.ValidationError("validation_routing_repositories_invalid")
    repos: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw_repos:
        if not isinstance(item, dict) or not {"repository"} <= set(item) <= REPO_FIELDS:
            raise runner.ValidationError("validation_routing_repository_invalid")
        repo_path = item["repository"]
        if not isinstance(repo_path, str) or not repo_path.strip():
            raise runner.ValidationError("validation_routing_repository_invalid")
        normalized_repo = str(Path(repo_path).expanduser().resolve(strict=False))
        if normalized_repo in seen:
            raise runner.ValidationError("validation_routing_duplicate_repository")
        seen.add(normalized_repo)
        target = item.get("target", default_target)
        if target not in TARGETS:
            raise runner.ValidationError("validation_routing_target_invalid")
        req_arch = item.get("required_arch", "any")
        if req_arch not in REQUIRED_ARCHS:
            raise runner.ValidationError("validation_routing_arch_invalid")
        adapter_cmd = item.get("adapter_command")
        if adapter_cmd is not None and (
            not isinstance(adapter_cmd, list)
            or not (1 <= len(adapter_cmd) <= 32)
            or any(
                not isinstance(arg, str) or not arg or "\0" in arg
                for arg in adapter_cmd
            )
        ):
            raise runner.ValidationError("validation_routing_adapter_invalid")
        repos.append(
            {
                "repository": normalized_repo,
                "target": target,
                "required_arch": req_arch,
                "adapter_command": list(adapter_cmd)
                if adapter_cmd is not None
                else None,
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "default_target": default_target,
        "podman_socket": podman_socket,
        "repositories": repos,
    }


def load_routing_config(path: Path) -> dict[str, Any]:
    """Load bounded JSON or chezmoi TOML routing configuration."""
    raw = path.read_bytes()
    if len(raw) > 65536:
        raise runner.ValidationError("validation_routing_config_limit")
    if path.suffix == ".toml":
        parsed = tomllib.loads(raw.decode("utf-8"))
        table = parsed.get("data", {}).get("dotfiles_ai", {}).get("validation", parsed)
        return validate_routing_config(table)
    return validate_routing_config(json.loads(raw.decode("utf-8")))


def resolve_target(
    config: Any = None,
    *,
    repository: str | Path | None = None,
    decision: str = "selected",
    host_arch: str | None = None,
    podman_available: bool | None = None,
    vm_runner_available: bool = False,
) -> dict[str, Any]:
    """Resolve concrete execution target while refusing silent cross-architecture substitution."""
    validated = validate_routing_config(config)
    if decision not in DECISIONS:
        raise runner.ValidationError("validation_routing_decision_invalid")

    arch = normalize_arch(host_arch)
    engine_uri = validated["podman_socket"] or default_podman_socket()
    has_podman = (
        socket_exists(engine_uri) if podman_available is None else podman_available
    )

    matched: dict[str, Any] | None = None
    if repository is not None:
        candidate = str(Path(repository).expanduser().resolve(strict=False))
        for entry in validated["repositories"]:
            if candidate == entry["repository"] or candidate.startswith(
                entry["repository"] + "/"
            ):
                matched = entry
                break

    requested = (
        matched["target"] if matched is not None else validated["default_target"]
    )
    required_arch = matched["required_arch"] if matched is not None else "any"
    adapter_command = matched["adapter_command"] if matched is not None else None
    arch_matches = required_arch in {"any", arch}

    if requested == "remote-gke":
        selected = "remote-gke"
    elif requested == "vm-podman":
        if not arch_matches:
            raise runner.ValidationError("validation_target_arch_mismatch")
        if not vm_runner_available:
            raise runner.ValidationError("validation_vm_runner_unavailable")
        selected = "vm-podman"
    elif requested == "local-podman":
        if not arch_matches:
            raise runner.ValidationError("validation_target_arch_mismatch")
        if not has_podman:
            raise runner.ValidationError("validation_podman_socket_unavailable")
        selected = "local-podman"
    else:
        # requested == "auto"
        if (
            not arch_matches
            or decision == "full"
            and (required_arch == "amd64" or adapter_command is not None)
        ):
            selected = "remote-gke"
        elif vm_runner_available:
            selected = "vm-podman"
        elif has_podman:
            selected = "local-podman"
        else:
            selected = "remote-gke"

    return {
        "schema_version": SCHEMA_VERSION,
        "status": "resolved",
        "requested_target": requested,
        "selected_target": selected,
        "host_arch": arch,
        "required_arch": required_arch,
        "engine_uri": engine_uri if selected == "local-podman" else None,
        "adapter_command": adapter_command,
    }
