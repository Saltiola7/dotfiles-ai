#!/usr/bin/env python3
"""Install dotfiles-ai's generic RHEL target for the invoking user (RRW-007L).

    python3 rhel.py [--feature NAME ...] [--yes]

Checks the host prerequisites before writing anything, installs checksum-pinned
chezmoi into ~/.local/bin, clones (or converts) the public source tracking main,
writes ~/.config/dotfiles-ai/chezmoi.toml from the chosen features when none
exists, and applies the target. Never calls sudo, never writes outside $HOME and
never asks for a credential. See docs/RHEL_INSTALL.md.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.request

PUBLIC_SOURCE = "https://github.com/Saltiola7/dotfiles-ai.git"
CHEZMOI_VERSION = "2.75.0"
CHEZMOI_URL = (
    "https://github.com/twpayne/chezmoi/releases/download/v2.75.0/"
    "chezmoi_2.75.0_linux_amd64.tar.gz"
)
CHEZMOI_SHA256 = "b98d9f3b398399417924a8f999b36a3bad6f970d0758897f7299abf437e18f84"
BWRAP = Path("/usr/bin/bwrap")

# Optional features (INT-097, INT-108): setup name -> chezmoi data table.
FEATURES = {
    "personal-ai": "personal_ai",
    "onepassword": "onepassword",
    "pm-kernel": "pm_kernel",
    "atlassian-mcp": "atlassian_mcp",
    "prefect-mcp": "prefect_mcp",
    "jfrog-cli": "jfrog_cli",
    "history-projection": "history_projection",
}
REFUSED = {
    "dks": "DKS (knowledge services) is retired pending a redesign",
    "knowledge-store": "DKS (knowledge services) is retired pending a redesign",
    "hermes": "Hermes is macOS-only until its systemd port (INT-109)",
    "rnd": "the R&D worker is macOS-only until its systemd port (INT-109)",
}
# Keys earlier revision-pinned installs wrote that this target no longer reads.
IGNORED_KEYS = (("herdr", "runtime"), ("herdr_core", None))


class InstallError(Exception):
    pass


def run(args, **kwargs):
    return subprocess.run(args, text=True, capture_output=True, check=False, **kwargs)


def home() -> Path:
    value = os.environ.get("HOME", "")
    if not value or not Path(value).is_absolute():
        raise InstallError("HOME must be an absolute path")
    return Path(value)


def missing_prerequisites(features: set[str]) -> list[str]:
    """Return one line per missing host prerequisite (INT-093); never mutates anything."""
    missing = []
    try:
        st = BWRAP.stat()
        if st.st_uid != 0 or st.st_mode & 0o6022:
            missing.append("bubblewrap: /usr/bin/bwrap must be root-owned without setuid/setgid or group/other write")
    except OSError:
        missing.append("bubblewrap: install the bubblewrap package (/usr/bin/bwrap)")
    for tool in ("git", "curl", "tar"):
        if shutil.which(tool) is None:
            missing.append(f"{tool}: install the {tool} package")
    if not ((3, 12) <= sys.version_info[:2] <= (3, 14)):
        missing.append("python3: system Python 3.12 to 3.14 is required to run the installer")
    if run(["systemctl", "--user", "show-environment"]).returncode != 0:
        missing.append("systemd user manager: log in through a session that starts your user manager")
    linger = run(["loginctl", "show-user", str(os.getuid()), "--property=Linger", "--value"])
    if linger.returncode != 0 or linger.stdout.strip() != "yes":
        missing.append("linger: an administrator runs `loginctl enable-linger <your user>`")
    if "pm_kernel" in features and shutil.which("podman") is None:
        missing.append("podman: rootless Podman with subordinate IDs is required for PM Kernel")
    return missing


def install_chezmoi(base: Path) -> Path:
    target = base / ".local/bin/chezmoi"
    if target.is_file() and CHEZMOI_VERSION in run([str(target), "--version"]).stdout:
        return target
    with urllib.request.urlopen(CHEZMOI_URL, timeout=120) as response:  # noqa: S310 - pinned HTTPS release
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != CHEZMOI_SHA256:
        raise InstallError("chezmoi download does not match the pinned SHA-256; nothing installed")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        member = tar.getmember("chezmoi")
        if not member.isfile() or (executable := tar.extractfile(member)) is None:
            raise InstallError("chezmoi archive has no regular chezmoi file")
        data = executable.read()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        handle.write(data)
    os.chmod(handle.name, 0o755)
    os.replace(handle.name, target)
    return target


def prepare_source(source: Path, report: list[str]) -> None:
    """Clone the public source, or convert an existing checkout to track main (INT-106)."""
    if not source.exists():
        source.parent.mkdir(parents=True, exist_ok=True)
        if run(["git", "clone", "--quiet", "--branch", "main", PUBLIC_SOURCE, str(source)]).returncode != 0:
            raise InstallError("cloning the dotfiles-ai source failed")
        report.append("source: cloned, tracking main")
        return
    if run(["git", "-C", str(source), "status", "--porcelain"]).stdout.strip():
        raise InstallError(f"{source} has local changes; nothing was changed")
    if run(["git", "-C", str(source), "fetch", "--quiet", "origin", "main"]).returncode != 0:
        raise InstallError("fetching the dotfiles-ai source failed")
    branch = run(["git", "-C", str(source), "symbolic-ref", "--quiet", "--short", "HEAD"]).stdout.strip()
    if branch != "main":
        if run(["git", "-C", str(source), "checkout", "--quiet", "-B", "main", "origin/main"]).returncode != 0:
            raise InstallError("moving the source to main failed")
        run(["git", "-C", str(source), "branch", "--quiet", "--set-upstream-to=origin/main", "main"])
        report.append("source: converted from a pinned revision to main")
    elif run(["git", "-C", str(source), "merge", "--quiet", "--ff-only", "origin/main"]).returncode != 0:
        raise InstallError("the source cannot fast-forward to main; nothing was changed")
    else:
        report.append("source: kept, up to date with main")


def render_config(base: Path, source: Path, features: set[str]) -> str:
    lines = [
        "# Written by dotfiles-ai's RHEL installer (docs/RHEL_INSTALL.md). No credentials here.",
        f'sourceDir = "{source}"',
        f'persistentState = "{base}/.local/state/dotfiles-ai/chezmoi.boltdb"',
        "",
        "[data.dotfiles_ai.remote_user_environment]",
        "enabled = true",
        "",
        "[data.dotfiles_ai.workspaces]",
        "schema_version = 1",
        f'root = "{base}/.local/state/worktrees"',
    ]
    for table in FEATURES.values():
        lines += ["", f"[data.dotfiles_ai.{table}]", f"enabled = {'true' if table in features else 'false'}"]
        if table == "pm_kernel":
            lines.append(f"postgres_enabled = {'true' if table in features else 'false'}")
    return "\n".join(lines) + "\n"


def prepare_config(config: Path, base: Path, source: Path, features: set[str], report: list[str]) -> None:
    if config.exists():
        try:
            data = tomllib.loads(config.read_text()).get("data", {}).get("dotfiles_ai", {})
        except tomllib.TOMLDecodeError as error:
            raise InstallError(f"{config} is not valid TOML: {error}") from None
        for table, key in IGNORED_KEYS:
            value = data.get(table)
            if isinstance(value, dict) and (key is None or key in value):
                report.append(f"config: {table}{'.' + key if key else ''} is ignored on the RHEL target (kept)")
        report.append("config: existing answers kept")
        return
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(render_config(base, source, features))
    os.chmod(config, 0o600)
    report.append("config: written from the chosen features")


def ensure_managed_python(base: Path) -> str | None:
    """Ensure uv-managed CPython 3.14 is present for root managed CLI helpers."""
    bin_dir = base / ".local/bin"
    python314 = bin_dir / "python3.14"
    uv = bin_dir / "uv"
    if python314.is_file() and os.access(python314, os.X_OK):
        return "python: 3.14 (uv-managed)"
    if shutil.which("python3.14") is not None:
        return "python: 3.14 (on PATH)"
    if not (uv.is_file() and os.access(uv, os.X_OK)):
        return None
    env = {**os.environ, "UV_PYTHON_DOWNLOADS": "manual", "XDG_BIN_HOME": str(bin_dir)}
    installed = run([str(uv), "python", "install", "3.14"], env=env)
    if installed.returncode != 0 or not (python314.is_file() and os.access(python314, os.X_OK)):
        raise InstallError("installing uv-managed Python 3.14 failed")
    return "python: 3.14 (uv-managed)"


def bashrc_note(base: Path) -> str | None:
    bashrc = base / ".bashrc"
    try:
        text = bashrc.read_text()
    except OSError:
        return "shell: no ~/.bashrc; create one that sources ~/.bashrc.d/* to load dotfiles-ai's drop-ins"
    if ".bashrc.d" not in text:
        return "shell: ~/.bashrc does not source ~/.bashrc.d/*; add that loop (RHEL's default .bashrc has it)"
    return None


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--feature", action="append", default=[], metavar="NAME",
                        help="optional feature: " + ", ".join(FEATURES))
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse(argv)
    try:
        for name in args.feature:
            if name in REFUSED:
                raise InstallError(f"{name}: {REFUSED[name]}")
            if name not in FEATURES:
                raise InstallError(f"unknown feature {name!r}; choose from: {', '.join(FEATURES)}")
        features = {FEATURES[name] for name in args.feature}
        missing = missing_prerequisites(features)
        if missing:
            print("dotfiles-ai: missing host prerequisites (nothing was written):", file=sys.stderr)
            for line in missing:
                print(f"  - {line}", file=sys.stderr)
            return 2
        base = home()
        source = base / ".local/share/chezmoi-dotfiles-ai"
        config = base / ".config/dotfiles-ai/chezmoi.toml"
        report: list[str] = []
        chezmoi = install_chezmoi(base)
        report.append(f"chezmoi: {CHEZMOI_VERSION} (SHA-256 verified)")
        prepare_source(source, report)
        prepare_config(config, base, source, features, report)
        # User-owned roots the target expects before its first apply (worktree policy, DVC cache).
        for directory in (base / ".local/state/worktrees", base / ".cache/dotfiles-ai/dvc"):
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        applied = subprocess.run([str(chezmoi), "--config", str(config), "apply"], check=False)
        if applied.returncode != 0:
            raise InstallError("chezmoi apply failed; rerun the installer after fixing the reported error")
        report.append("apply: done")
        python_note = ensure_managed_python(base)
        if python_note:
            report.append(python_note)
        note = bashrc_note(base)
        if note:
            report.append(note)
        for line in report:
            print(f"dotfiles-ai: {line}")
        print("dotfiles-ai: update later with `dotfiles-ai-update`; sign in to providers yourself")
        return 0
    except InstallError as error:
        print(f"dotfiles-ai: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
