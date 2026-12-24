"""Generic RHEL target (RRW-007L, docs/specs/dotfiles_ai_distribution/features/rhel-target.md).

Renders, the user-run installer, the update command, the Herdr service script and the
cutover command, all against stubs: no network, no systemd, no real home.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

import pytest

ROOT = Path(__file__).resolve().parents[1]
GIT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": "/dev/null"}


def rhel_data(**dotfiles_ai):
    data = tomllib.loads((ROOT / ".chezmoidata.toml").read_text())
    data["chezmoi"] = {"os": "linux", "arch": "amd64"}
    data["dotfiles_ai"]["remote_user_environment"]["enabled"] = True
    data["dotfiles_ai"]["linux_workstation"]["enabled"] = False
    for table, values in dotfiles_ai.items():
        data["dotfiles_ai"].setdefault(table, {}).update(values)
    return data


def render(data, *arguments, template=None, env=None, check=True):
    base = {k: v for k, v in os.environ.items() if not k.startswith("GOOGLE_VERTEX_")}
    return subprocess.run(
        ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data), *arguments],
        input=template, text=True, capture_output=True, check=check, env={**base, **(env or {})})


def managed(data, env=None):
    return set(render(data, "managed", "--include", "files,scripts,symlinks", env=env).stdout.splitlines())


def opencode_config(data, env=None):
    template = (ROOT / ".chezmoitemplates/opencode.json.tmpl").read_text()
    return json.loads(render(data, "execute-template", template=template, env=env).stdout)


MACHINE = {"GOOGLE_VERTEX_PROJECT": "demo-project", "GOOGLE_VERTEX_LOCATION": "global"}


# --- Rendering -----------------------------------------------------------------------------

def test_rhel_target_adds_drop_ins_and_leaves_shell_files_to_personal_dotfiles():
    targets = managed(rhel_data())
    for path in (".bashrc", ".bash_profile", ".common_profile", ".config/starship.toml",
                 ".config/atuin/config.toml", "install-starship.sh", "install-atuin.sh",
                 "install-bash-preexec.sh"):
        assert path not in targets, path
    for path in (".bashrc.d/00-dotfiles-ai-env.sh", ".bashrc.d/00-dotfiles-ai-mise.sh",
                 ".bashrc.d/10-dotfiles-ai-worktrunk.sh"):
        assert path in targets, path
    env = (ROOT / "dot_bashrc.d/00-dotfiles-ai-env.sh").read_text()
    assert "UV_PYTHON_DOWNLOADS=never" in env and '"$HOME/.local/share/mise/shims"' in env


def test_rhel_target_installs_stock_herdr_service_and_retires_the_controller():
    targets = managed(rhel_data())
    for path in (".config/systemd/user/herdr.service", "install-05-herdr-service.sh",
                 ".local/bin/dotfiles-ai-update", ".local/bin/dotfiles-ai-herdr-cutover",
                 "install-graphify.sh"):
        assert path in targets, path
    for path in (".local/bin/remote-herdr", ".local/bin/remote-herdr-core", ".local/bin/remote-user-bootstrap",
                 ".local/bin/remote-user-foundation", ".local/bin/remote-agent-readiness",
                 ".local/bin/herdr-server-owner", ".local/bin/herdr-opencode-restore",
                 ".config/systemd/user/remote-herdr-tui.service", ".config/dotfiles-ai/herdr-core.json",
                 ".config/dotfiles-ai/herdr-runtime.json"):
        assert path not in targets, path
    assert not any(path.startswith("install/") for path in targets)
    pins = tomllib.loads((ROOT / ".chezmoidata.toml").read_text())["dotfiles_ai"]
    assert "herdr_core" not in pins and "runtime" not in pins["herdr"]
    assert not any(key.startswith("remote_linux_amd64") for key in pins["herdr"])


def test_rhel_commands_are_not_rendered_on_other_targets():
    data = rhel_data()
    data["dotfiles_ai"]["remote_user_environment"]["enabled"] = False
    data["dotfiles_ai"]["linux_workstation"]["enabled"] = True
    targets = managed(data)
    for path in (".config/systemd/user/herdr.service", ".local/bin/dotfiles-ai-update",
                 ".local/bin/dotfiles-ai-herdr-cutover", ".bashrc.d/00-dotfiles-ai-env.sh"):
        assert path not in targets, path


def test_idle_plugin_opt_in_preserves_other_server_plugins_and_can_be_removed(tmp_path, monkeypatch):
    from test_opencode_v2_control_plane import project

    monkeypatch.delenv("GOOGLE_VERTEX_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_VERTEX_LOCATION", raising=False)
    config = tmp_path / '.config/opencode/opencode.json'
    config.parent.mkdir(parents=True)
    other = {'package': 'fixture-plugin', 'options': {'local': True}}
    config.write_text(json.dumps({'plugins': [other]}))
    enable = rhel_data(remote_user_environment={'idle_hold': True})
    added = project(tmp_path, 'opencode.json', enable)['plugins']
    assert added[0] == other and len(added) == 2
    assert added[1]['package'].endswith('/.config/dotfiles-ai/opencode-idle-hold')
    assert project(tmp_path, 'opencode.json', enable)['plugins'] == added
    assert project(tmp_path, 'opencode.json', rhel_data())['plugins'] == [other]


def test_herdr_unit_and_config_resume_agents_without_a_client():
    unit = (ROOT / "private_dot_config/systemd/user/herdr.service").read_text()
    assert "ExecStart=%h/.local/bin/herdr server" in unit
    assert "Environment=PATH=%h/.local/bin:" in unit and "HERDR_CONFIG_PATH=%h/.config/herdr/config.toml" in unit
    assert "Restart=on-failure" in unit and "KillMode=mixed" in unit and "WantedBy=default.target" in unit
    template = (ROOT / "private_dot_config/herdr/config.toml.tmpl").read_text()
    config = tomllib.loads(render(rhel_data(), "execute-template", template=template).stdout)
    assert config["session"] == {"resume_agents_on_restore": True, "startup_per_agent_delay_ms": 250}


def test_google_vertex_follows_the_machine_environment():
    config = opencode_config(rhel_data(opencode={"vertex_project": ""}), env=MACHINE)
    assert not {"google-vertex", "google-vertex-anthropic"} & config["provider"].keys()
    assert config["providers"]["google-vertex"]["settings"] == {
        "project": "{env:GOOGLE_VERTEX_PROJECT}", "location": "{env:GOOGLE_VERTEX_LOCATION}",
        "transport": "http", "accessToken": "dotfiles-ai.isolated-vertex.v1",
    }
    targets = managed(rhel_data(opencode={"vertex_project": ""}), env=MACHINE)
    assert {".config/opencode/agents/build-claude.md", ".local/bin/vertex-reauth",
            ".config/dotfiles-ai/opencode-vertex/binding.json"} <= targets
    reauth = render(rhel_data(opencode={"vertex_project": ""}), "execute-template", env=MACHINE,
                    template=(ROOT / "dot_local/bin/executable_vertex-reauth.tmpl").read_text()).stdout
    assert 'PROJECT=${GOOGLE_VERTEX_PROJECT:-""}' in reauth


def test_google_vertex_uses_local_answers_or_is_omitted():
    local = opencode_config(rhel_data(opencode={"vertex_project": "personal-project", "vertex_location": "europe-west4"}))
    assert local["providers"]["google-vertex"]["settings"]["project"] == "personal-project"
    assert local["providers"]["google-vertex"]["settings"]["location"] == "europe-west4"
    neither = opencode_config(rhel_data(opencode={"vertex_project": ""}))
    assert not {"google-vertex", "google-vertex-anthropic"} & set(neither["provider"])
    assert "google-vertex" not in neither.get("providers", {})
    assert ".config/opencode/agents/build-claude.md" not in managed(rhel_data(opencode={"vertex_project": ""}))


def test_other_targets_keep_their_vertex_provider_unchanged():
    data = rhel_data(opencode={"vertex_project": "personal-project"})
    data["dotfiles_ai"]["remote_user_environment"]["enabled"] = False
    data["chezmoi"] = {"os": "darwin", "arch": "arm64"}
    provider = opencode_config(data, env=MACHINE)["provider"]
    assert provider["google-vertex-anthropic"]["options"]["project"] == "personal-project"
    assert "google-vertex" not in provider


@pytest.mark.parametrize("enabled", [False, True])
def test_personal_ai_gates_codex_and_openai_defaults(enabled):
    data = rhel_data(personal_ai={"enabled": enabled})
    targets = managed(data, env=MACHINE)
    assert (".local/bin/codex" in targets) is enabled
    assert ("install-codex.sh" in targets) is enabled
    assert (".config/dotfiles-ai/codex-managed/config.toml" in targets) is enabled
    config = opencode_config(data, env=MACHINE)
    if enabled:
        assert config["model"].startswith("openai/") and config["agent"]["build"]["model"].startswith("openai/")
    else:
        assert config["model"] == "google-vertex/claude-opus-5-5@default"
        assert config["small_model"] == "google-vertex/claude-sonnet-5-5@default"
        assert config["agent"]["build"]["model"] == "google-vertex/claude-opus-5-5@default"


@pytest.mark.parametrize("table", ["knowledge_store", "hermes", "rnd"])
def test_dks_hermes_and_rnd_are_refused_with_the_follow_up(table):
    result = render(rhel_data(**{table: {"enabled": True}}), "managed", check=False)
    assert result.returncode != 0
    assert "INT-109" in result.stderr


def test_no_company_values_in_rhel_sources():
    patterns = ("m" + "gm", "seo" + "-data-science", "enterprise" + "-seo", "ai-tools" + "-d52b")
    # The render embeds the test machine's own home directory; only source values matter.
    texts = [repr(opencode_config(rhel_data(), env=MACHINE)).replace(str(Path.home()), "~")]
    for relative in ("install/rhel.py", "docs/RHEL_INSTALL.md", ".chezmoidata.toml",
                     ".chezmoitemplates/vertex-project.tmpl", ".chezmoitemplates/opencode.json.tmpl",
                     "private_dot_config/opencode/modify_private_opencode.json.tmpl",
                     "private_dot_config/dotfiles-ai/opencode-vertex/private_binding.json.tmpl",
                     "private_dot_config/dotfiles-ai/opencode-vertex/vertex.ts",
                     "dot_local/bin/executable_dotfiles-ai-update", "run_after_install-05-herdr-service.sh.tmpl",
                     "dot_local/bin/executable_dotfiles-ai-herdr-cutover.tmpl",
                     "dot_local/share/dotfiles-ai/opencode-idle-hold-tick.py",
                     "private_dot_config/systemd/user/opencode-idle-hold.service",
                     "private_dot_config/systemd/user/opencode-idle-hold.timer",
                     "private_dot_config/systemd/user/herdr.service", "config.remote-user.example.toml",
                     "dot_agents/skills/dotfiles-ai-install/SKILL.md",
                     "docs/specs/dotfiles_ai_distribution/features/rhel-target.md"):
        texts.append((ROOT / relative).read_text())
    for text in texts:
        for pattern in patterns:
            assert pattern not in text.lower().replace("demo-project", ""), pattern


@pytest.mark.parametrize("remote", [True, False])
def test_live_opencode_config_drops_the_old_vertex_entry_only_on_rhel(remote):
    data = rhel_data(opencode={"vertex_project": "local-project"})
    data["dotfiles_ai"]["remote_user_environment"]["enabled"] = remote
    script = render(data, "execute-template", env=MACHINE,
                    template=(ROOT / "private_dot_config/opencode/modify_private_opencode.json.tmpl").read_text()).stdout
    # The pre-RHEL declaration used local answers even on a machine with overrides.
    old = {"project": "local-project", "location": "global",
           "googleAuthOptions": {"keyFilename": str(Path.home() / ".config/gcloud-vertex/application_default_credentials.json")}}
    live = {"provider": {"google-vertex-anthropic": {"options": old}, "local-only": {"name": "kept"}},
            "theme": "kept"}
    result = subprocess.run([sys.executable, "-"], input=script.replace("sys.stdin.read()", repr(json.dumps(live))),
                            text=True, capture_output=True, check=True)
    config = json.loads(result.stdout)
    assert config["provider"]["local-only"] == {"name": "kept"} and config["theme"] == "kept"
    assert ("google-vertex-anthropic" in config["provider"]) is not remote
    assert ("google-vertex" in config.get("providers", {})) is remote


# --- Installer -----------------------------------------------------------------------------

@pytest.fixture
def installer(monkeypatch):
    spec = importlib.util.spec_from_file_location("rhel_install", ROOT / "install/rhel.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], text=True, capture_output=True, check=True,
                          env={**os.environ, **GIT}).stdout.strip()


@pytest.fixture
def public(tmp_path):
    repo = tmp_path / "public"
    repo.mkdir()
    git(repo, "init", "-q", "--initial-branch=main")
    (repo / "README.md").write_text("one\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "one")
    return repo


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    for key, value in GIT.items():
        monkeypatch.setenv(key, value)
    return path


def fake_chezmoi(home, calls):
    binary = home / ".local/bin/chezmoi"
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {calls}\n")
    binary.chmod(0o755)
    return binary


def test_missing_prerequisites_stop_before_any_write(installer, home, tmp_path, monkeypatch, capsys):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "systemctl").write_text("#!/bin/sh\nexit 0\n")
    (bin_dir / "loginctl").write_text("#!/bin/sh\necho no\n")
    for tool in ("systemctl", "loginctl"):
        (bin_dir / tool).chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    unsafe = tmp_path / "bwrap"
    unsafe.write_text("")
    unsafe.chmod(0o775)  # group-writable: refused whoever owns it (CI runs as root)
    monkeypatch.setattr(installer, "BWRAP", unsafe)
    assert installer.main(["--feature", "pm-kernel"]) == 2
    err = capsys.readouterr().err
    assert "bubblewrap" in err and "linger" in err and "nothing was written" in err
    assert list(home.iterdir()) == []


@pytest.mark.parametrize("name,reason", [("dks", "retired"), ("hermes", "INT-109"), ("rnd", "INT-109"),
                                         ("unknown", "unknown feature")])
def test_refused_and_unknown_features(installer, home, capsys, name, reason):
    assert installer.main(["--feature", name]) == 1
    assert reason in capsys.readouterr().err
    assert list(home.iterdir()) == []


def test_changed_chezmoi_download_installs_nothing(installer, home, monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return b"not the pinned archive"
    monkeypatch.setattr(installer.urllib.request, "urlopen", lambda *a, **k: Response())
    with pytest.raises(installer.InstallError, match="SHA-256"):
        installer.install_chezmoi(home)
    assert not (home / ".local/bin/chezmoi").exists()


@pytest.mark.parametrize("atlassian", [False, True])
def test_fresh_install_clones_main_writes_answers_and_applies(installer, home, public, tmp_path, monkeypatch, capsys,
                                                            atlassian):
    calls = tmp_path / "calls"
    monkeypatch.setattr(installer, "PUBLIC_SOURCE", str(public))
    monkeypatch.setattr(installer, "missing_prerequisites", lambda features: [])
    monkeypatch.setattr(installer, "install_chezmoi", lambda base: fake_chezmoi(base, calls))
    choices = ["--feature", "personal-ai", "--feature", "pm-kernel"]
    if atlassian:
        choices.extend(["--feature", "atlassian-mcp"])
    assert installer.main(choices) == 0
    source = home / ".local/share/chezmoi-dotfiles-ai"
    assert git(source, "symbolic-ref", "--short", "HEAD") == "main"
    config_path = home / ".config/dotfiles-ai/chezmoi.toml"
    assert oct(config_path.stat().st_mode & 0o777) == "0o600"
    config = tomllib.loads(config_path.read_text())
    data = config["data"]["dotfiles_ai"]
    assert config["sourceDir"] == str(source)
    assert data["remote_user_environment"]["enabled"] is True
    assert data["personal_ai"]["enabled"] is True and data["pm_kernel"] == {"enabled": True, "postgres_enabled": True}
    assert data["onepassword"]["enabled"] is False and data["jfrog_cli"]["enabled"] is False
    assert data["atlassian_mcp"] == {"enabled": atlassian}
    servers = opencode_config(rhel_data(atlassian_mcp=data["atlassian_mcp"]))["mcp"]["servers"]
    assert ("atlassian" in servers) is atlassian
    for directory in (".local/state/worktrees", ".cache/dotfiles-ai/dvc"):
        assert oct((home / directory).stat().st_mode & 0o777) == "0o700"
    assert calls.read_text().splitlines() == [f"--config {config_path} apply"]
    out = capsys.readouterr().out
    assert "source: cloned, tracking main" in out and "shell: no ~/.bashrc" in out
    before = config_path.read_bytes()
    assert installer.main([] if atlassian else ["--feature", "atlassian-mcp"]) == 0
    assert config_path.read_bytes() == before
    assert "config: existing answers kept" in capsys.readouterr().out


def test_revision_pinned_install_converts_in_place(installer, home, public, tmp_path, monkeypatch, capsys):
    source = home / ".local/share/chezmoi-dotfiles-ai"
    subprocess.run(["git", "clone", "-q", str(public), str(source)], check=True)
    old = git(source, "rev-parse", "HEAD")
    git(source, "checkout", "-q", "--detach", old)
    (public / "README.md").write_text("two\n")
    git(public, "commit", "-q", "-am", "two")
    config_path = home / ".config/dotfiles-ai/chezmoi.toml"
    config_path.parent.mkdir(parents=True)
    original = 'sourceDir = "x"\n[data.dotfiles_ai.herdr]\nruntime = "tui"\n[data.dotfiles_ai.herdr_core]\nversion = "0.1.18"\n'
    config_path.write_text(original)
    (home / ".bashrc").write_text("for f in ~/.bashrc.d/*; do . $f; done\n")
    monkeypatch.setattr(installer, "PUBLIC_SOURCE", str(public))
    monkeypatch.setattr(installer, "missing_prerequisites", lambda features: [])
    monkeypatch.setattr(installer, "install_chezmoi", lambda base: fake_chezmoi(base, tmp_path / "calls"))
    assert installer.main([]) == 0
    assert git(source, "symbolic-ref", "--short", "HEAD") == "main"
    assert git(source, "rev-parse", "HEAD") == git(public, "rev-parse", "HEAD")
    assert config_path.read_text() == original
    out = capsys.readouterr().out
    assert "converted from a pinned revision to main" in out
    assert "herdr.runtime is ignored" in out and "herdr_core is ignored" in out
    assert "shell:" not in out


def test_ensure_managed_python_installs_314_via_uv_when_missing(installer, home, monkeypatch):
    bin_dir = home / ".local/bin"
    bin_dir.mkdir(parents=True)
    uv = bin_dir / "uv"
    uv.write_text("#!/bin/sh\nexit 0\n")
    uv.chmod(0o755)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setattr(installer.shutil, "which", lambda name: None)
    seen = []

    def fake_run(args, **kwargs):
        seen.append((args, kwargs.get("env", {})))
        target = bin_dir / "python3.14"
        target.write_text("#!/bin/sh\necho Python 3.14.10\n")
        target.chmod(0o755)
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(installer, "run", fake_run)
    assert installer.ensure_managed_python(home) == "python: 3.14 (uv-managed)"
    assert seen[0][0] == [str(uv), "python", "install", "3.14"]
    assert seen[0][1]["UV_PYTHON_DOWNLOADS"] == "manual"
    assert seen[0][1]["XDG_BIN_HOME"] == str(bin_dir)
    # Second call reuses the installed binary without invoking uv again.
    assert installer.ensure_managed_python(home) == "python: 3.14 (uv-managed)"
    assert len(seen) == 1


def test_changed_source_checkout_is_refused_unchanged(installer, home, public, tmp_path, monkeypatch, capsys):
    source = home / ".local/share/chezmoi-dotfiles-ai"
    subprocess.run(["git", "clone", "-q", str(public), str(source)], check=True)
    (source / "README.md").write_text("local edit\n")
    monkeypatch.setattr(installer, "PUBLIC_SOURCE", str(public))
    monkeypatch.setattr(installer, "missing_prerequisites", lambda features: [])
    monkeypatch.setattr(installer, "install_chezmoi", lambda base: fake_chezmoi(base, tmp_path / "calls"))
    assert installer.main([]) == 1
    assert "local changes" in capsys.readouterr().err
    assert (source / "README.md").read_text() == "local edit\n"
    assert not (home / ".config/dotfiles-ai/chezmoi.toml").exists()


# --- Update command ------------------------------------------------------------------------

@pytest.fixture
def updatable(home, public, tmp_path):
    source = home / ".local/share/chezmoi-dotfiles-ai"
    subprocess.run(["git", "clone", "-q", str(public), str(source)], check=True)
    first = git(source, "rev-parse", "HEAD")
    (public / "README.md").write_text("two\n")
    git(public, "commit", "-q", "-am", "two")
    git(source, "pull", "-q", "--ff-only")
    config = home / ".config/dotfiles-ai/chezmoi.toml"
    config.parent.mkdir(parents=True)
    config.write_text(f'sourceDir = "{source}"\n')
    calls = tmp_path / "calls"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "chezmoi").write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {calls}\n")
    (bin_dir / "chezmoi").chmod(0o755)

    def update(*args):
        return subprocess.run([sys.executable, str(ROOT / "dot_local/bin/executable_dotfiles-ai-update"), *args],
                              text=True, capture_output=True,
                              env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "HOME": str(home)})
    return source, first, calls, update, config


def test_update_wraps_chezmoi_update(updatable):
    source, _, calls, update, config = updatable
    result = update()
    assert result.returncode == 0, result.stderr
    assert calls.read_text().splitlines() == [f"--config {config} update"]


def test_update_refuses_local_changes(updatable):
    source, _, calls, update, _ = updatable
    (source / "new-file").write_text("x")
    result = update()
    assert result.returncode == 1 and "local changes" in result.stderr
    assert not calls.exists()


def test_rollback_then_update_returns_to_main(updatable):
    source, first, calls, update, config = updatable
    assert update("--rollback", first[:7]).returncode == 1
    assert update("--rollback", "f" * 40).returncode == 1
    result = update("--rollback", first)
    assert result.returncode == 0, result.stderr
    assert git(source, "rev-parse", "HEAD") == first
    assert subprocess.run(["git", "-C", str(source), "symbolic-ref", "-q", "HEAD"]).returncode != 0
    assert update().returncode == 0
    assert git(source, "symbolic-ref", "--short", "HEAD") == "main"
    assert calls.read_text().splitlines() == [f"--config {config} apply", f"--config {config} update"]


# --- Scoped update and preview-safe state database guard -----------------------------------

FAKE_CHEZMOI = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
state = source = cache = include = command = None
targets = []
i = 0
while i < len(args):
    a = args[i]
    if a in ("--config", "--source", "--persistent-state", "--cache"):
        value = args[i + 1] if i + 1 < len(args) else None
        if a == "--persistent-state":
            state = value
        elif a == "--source":
            source = value
        elif a == "--cache":
            cache = value
        i += 2
        continue
    if a == "--include":
        include = args[i + 1] if i + 1 < len(args) else None
        i += 2
        continue
    if a in ("managed", "diff", "apply") and command is None:
        command = a
    elif not a.startswith("-"):
        targets.append(a)
    i += 1
with open(os.environ["FAKE_CHEZMOI_LOG"], "a") as log:
    log.write(json.dumps({"args": args, "command": command, "state": state, "source": source,
                          "cache": cache, "include": include, "targets": targets}, sort_keys=True) + "\n")
with open(os.environ["FAKE_CHEZMOI_CONTROL"]) as stream:
    control = json.load(stream)
configured_state = control["persistent_state"]
if command == "managed":
    if state is None or state == configured_state:
        os.makedirs(os.path.dirname(configured_state), exist_ok=True)
        with open(configured_state, "a") as stream:
            stream.write("managed-touched")
    if include == "files":
        print("\n".join(control["managed_files"]))
    elif include == "dirs":
        print("\n".join(control["managed_dirs"]))
    else:
        print("\n".join(control["managed_files"] + control["managed_dirs"]))
elif command == "diff":
    if state is None or state == configured_state:
        os.makedirs(os.path.dirname(configured_state), exist_ok=True)
        with open(configured_state, "a") as stream:
            stream.write("diff-touched")
    lines = []
    for rel, entry in sorted(control["desired"].items()):
        absolute = os.path.join(control["home"], rel)
        if not any(absolute == target or absolute.startswith(target.rstrip("/") + "/") for target in targets):
            continue
        if entry["kind"] == "file":
            current = open(absolute, "rb").read() if os.path.isfile(absolute) else None
            if current != entry["content"].encode():
                lines.append("diff --git a/" + rel + " b/" + rel)
        elif entry["kind"] == "dir" and not os.path.isdir(absolute):
            lines.append("diff --git a/" + rel + " b/" + rel)
    print("\n".join(lines))
elif command == "apply":
    if state is not None:
        os.makedirs(os.path.dirname(state), exist_ok=True)
        with open(state, "a") as stream:
            stream.write(control.get("state_touch", "apply-touched"))
    fail_after = os.environ.get("FAKE_CHEZMOI_FAIL_AFTER")
    count = 0
    for rel, entry in sorted(control["desired"].items()):
        absolute = os.path.join(control["home"], rel)
        if not any(absolute == target or absolute.startswith(target.rstrip("/") + "/") for target in targets):
            continue
        if entry["kind"] == "file":
            os.makedirs(os.path.dirname(absolute), exist_ok=True)
            with open(absolute, "w") as stream:
                stream.write(entry["content"])
            os.chmod(absolute, int(entry.get("mode", "644"), 8))
        elif entry["kind"] == "dir":
            os.makedirs(absolute, exist_ok=True)
            os.chmod(absolute, int(entry.get("mode", "755"), 8))
        count += 1
        if fail_after and count >= int(fail_after):
            sys.exit(1)
    sys.exit(0)
'''


def home_snapshot(home):
    result = {}
    for path in sorted(home.rglob("*")):
        rel = path.relative_to(home).as_posix()
        info = path.lstat()
        if path.is_symlink():
            result[rel] = ("link", os.readlink(path))
        elif path.is_dir():
            result[rel] = ("dir", info.st_mode & 0o777)
        elif path.is_file():
            result[rel] = ("file", info.st_mode & 0o777, hashlib.sha256(path.read_bytes()).hexdigest())
        else:
            result[rel] = ("other", info.st_mode)
    return result


@pytest.fixture
def scoped(tmp_path, home, monkeypatch):
    public = tmp_path / "scoped-origin"
    public.mkdir()
    git(public, "init", "-q", "--initial-branch=main")
    (public / "dot_config/dotfiles-ai/scoped").mkdir(parents=True)
    (public / "dot_config/dotfiles-ai/scoped/file.txt").write_text("new-file\n")
    (public / "dot_config/dotfiles-ai/scoped_dir").mkdir()
    (public / "dot_config/dotfiles-ai/scoped_dir/file.txt").write_text("new-dir-file\n")
    git(public, "add", "-A")
    git(public, "commit", "-q", "-m", "scoped target")
    source = home / ".local/share/chezmoi-dotfiles-ai"
    subprocess.run(["git", "clone", "-q", str(public), str(source)], check=True)
    pin = git(source, "rev-parse", "HEAD")
    config = home / ".config/dotfiles-ai/chezmoi.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    state = home / ".local/state/dotfiles-ai/chezmoi.boltdb"
    state.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    config.write_text(f'sourceDir = "{source}"\npersistentState = "{state}"\n')
    home.joinpath(".config/dotfiles-ai/scoped").mkdir(parents=True)
    home.joinpath(".config/dotfiles-ai/scoped/file.txt").write_text("old-file\n")
    home.joinpath(".config/dotfiles-ai/scoped_dir").mkdir()
    home.joinpath(".config/dotfiles-ai/scoped_dir/file.txt").write_text("old-dir-file\n")
    home.joinpath(".config/dotfiles-ai/scoped_dir/keep.txt").write_text("keep\n")
    home.joinpath(".local/bin").mkdir(parents=True, exist_ok=True)
    bin_dir = tmp_path / "scoped-bin"
    bin_dir.mkdir()
    fake = bin_dir / "chezmoi"
    fake.write_text(FAKE_CHEZMOI)
    fake.chmod(0o755)
    calls = tmp_path / "scoped-calls.jsonl"
    control = tmp_path / "scoped-control.json"
    managed_files = [".config/dotfiles-ai/scoped/file.txt", ".local/bin/scoped-helper"]
    managed_dirs = [".config/dotfiles-ai/scoped_dir"]
    desired = {
        ".config/dotfiles-ai/scoped/file.txt": {"kind": "file", "content": "new-file\n", "mode": "644"},
        ".config/dotfiles-ai/scoped_dir/file.txt": {"kind": "file", "content": "new-dir-file\n", "mode": "644"},
        ".local/bin/scoped-helper": {"kind": "file", "content": "#!/bin/sh\necho new\n", "mode": "755"},
    }
    control.write_text(json.dumps({"home": str(home), "persistent_state": str(state),
                                   "managed_files": managed_files, "managed_dirs": managed_dirs,
                                   "desired": desired, "state_touch": "state-after\n"}))
    monkeypatch.setenv("FAKE_CHEZMOI_CONTROL", str(control))
    monkeypatch.setenv("FAKE_CHEZMOI_LOG", str(calls))
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")

    def update(*args, env=None):
        return subprocess.run(
            [sys.executable, str(ROOT / "dot_local/bin/executable_dotfiles-ai-update"), *args],
            text=True, capture_output=True,
            env={**os.environ, "HOME": str(home), **(env or {})})

    def calls_list():
        return [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []

    return {"tmp_path": tmp_path, "home": home, "source": source, "public": public, "pin": pin,
            "config": config, "state": state, "control": control, "calls": calls,
            "update": update, "calls_list": calls_list}


def test_scoped_preview_isolates_state_and_preserves_home(scoped):
    before = home_snapshot(scoped["home"])
    result = scoped["update"]("--scoped", "preview", "--pin", scoped["pin"],
                              "--target", ".config/dotfiles-ai/scoped/file.txt",
                              "--target", ".config/dotfiles-ai/scoped_dir")
    assert result.returncode == 0, result.stderr
    assert "diff --git" in result.stdout and ".local/bin/scoped-helper" not in result.stdout
    assert home_snapshot(scoped["home"]) == before
    assert not scoped["state"].exists()
    calls = scoped["calls_list"]()
    assert calls and any(call["command"] == "managed" for call in calls)
    assert any(call["command"] == "diff" for call in calls)
    for call in calls:
        assert call["state"] and call["state"] != str(scoped["state"])
        assert call["cache"]
        assert call["source"] != str(scoped["source"])
        assert "--force" not in call["args"] and "--parent-dirs" not in call["args"]


def test_scoped_preview_leaves_existing_state_unchanged(scoped):
    scoped["state"].write_bytes(b"state-before\n")
    scoped["state"].chmod(0o600)
    before = home_snapshot(scoped["home"])
    result = scoped["update"]("--scoped", "preview", "--pin", scoped["pin"],
                              "--target", ".config/dotfiles-ai/scoped/file.txt")
    assert result.returncode == 0, result.stderr
    assert scoped["state"].read_bytes() == b"state-before\n"
    assert home_snapshot(scoped["home"]) == before


@pytest.mark.parametrize("case,extra,message", [
    ("abbrev", ["--pin", "abc1234"], "--pin"),
    ("unknown", ["--pin", "f" * 40], "--pin"),
    ("dirty", ["--dirty-source"], "local changes"),
    ("absolute", ["--target", "/etc/passwd"], "unsafe target"),
    ("traversal", ["--target", "../escape"], "unsafe target"),
    ("duplicate", ["--target", ".config/dotfiles-ai/scoped/file.txt"], "duplicate"),
    ("unmanaged", ["--target", ".config/not-managed"], "managed"),
    ("wrong-type", ["--wrong-type"], "wrong target type"),
    ("symlink", ["--symlink-target"], "symlink"),
    ("force", ["--force"], "--force"),
    ("parent-dirs", ["--parent-dirs"], "--parent-dirs"),
    ("conflict", ["--rollback", "f" * 40], "scoped"),
])
def test_scoped_contract_refusals_are_side_effect_free(scoped, case, extra, message):
    args = ["--scoped", "preview", "--pin", scoped["pin"],
            "--target", ".config/dotfiles-ai/scoped/file.txt"]
    if case == "abbrev":
        args[3:4] = ["abc1234"]
    if case == "unknown":
        args[3:4] = ["f" * 40]
    if case == "dirty":
        scoped["source"].joinpath("untracked").write_text("x")
        args += []
    if case in ("absolute", "traversal", "unmanaged"):
        args.extend(extra)
    if case == "duplicate":
        args.extend(extra)
    if case == "wrong-type":
        target = scoped["home"] / ".config/dotfiles-ai/scoped/file.txt"
        target.unlink()
        target.mkdir()
    if case == "symlink":
        target = scoped["home"] / ".local/bin/scoped-helper"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(scoped["tmp_path"] / "outside")
        args.extend(["--target", ".local/bin/scoped-helper"])
    if case in ("force", "parent-dirs"):
        args.append("--force" if case == "force" else "--parent-dirs")
    if case == "conflict":
        args.extend(extra)
    before = home_snapshot(scoped["home"])
    result = scoped["update"](*args)
    assert result.returncode == 1, (case, result.returncode, result.stderr)
    assert message in result.stderr.lower() or message in result.stderr
    after = home_snapshot(scoped["home"])
    # Only the deliberate fixture setup may differ; no updater write is allowed.
    assert after == before
    assert not any(call["command"] in ("diff", "apply") for call in scoped["calls_list"]())


def test_scoped_apply_captures_preimage_second_apply_empty_and_rollback(scoped):
    scoped["state"].write_bytes(b"state-before\n")
    scoped["state"].chmod(0o600)
    preimage = scoped["tmp_path"] / "preimage"
    target_file = scoped["home"] / ".config/dotfiles-ai/scoped/file.txt"
    target_dir = scoped["home"] / ".config/dotfiles-ai/scoped_dir"
    helper = scoped["home"] / ".local/bin/scoped-helper"
    before_home = home_snapshot(scoped["home"])
    preview = scoped["update"]("--scoped", "preview", "--pin", scoped["pin"],
                               "--target", ".config/dotfiles-ai/scoped/file.txt",
                               "--target", ".config/dotfiles-ai/scoped_dir",
                               "--target", ".local/bin/scoped-helper")
    assert preview.returncode == 0, preview.stderr
    assert home_snapshot(scoped["home"]) == before_home
    args = ["--scoped", "apply", "--pin", scoped["pin"],
            "--target", ".config/dotfiles-ai/scoped/file.txt",
            "--target", ".config/dotfiles-ai/scoped_dir",
            "--target", ".local/bin/scoped-helper",
            "--preimage", str(preimage)]
    result = scoped["update"](*args)
    assert result.returncode == 0, result.stderr
    assert target_file.read_text() == "new-file\n"
    assert (target_dir / "file.txt").read_text() == "new-dir-file\n"
    assert (target_dir / "keep.txt").read_text() == "keep\n"
    assert helper.read_text() == "#!/bin/sh\necho new\n"
    assert helper.stat().st_mode & 0o777 == 0o755
    assert scoped["state"].read_bytes() == b"state-before\nstate-after\n"
    manifest_path = preimage / "manifest.json"
    assert preimage.stat().st_mode & 0o777 == 0o700
    assert manifest_path.stat().st_mode & 0o777 == 0o600
    manifest = json.loads(manifest_path.read_text())
    assert manifest["pin"] == scoped["pin"]
    assert manifest["targets"] == [".config/dotfiles-ai/scoped/file.txt",
                                   ".config/dotfiles-ai/scoped_dir", ".local/bin/scoped-helper"]
    assert manifest["before"][".config/dotfiles-ai/scoped/file.txt"]["kind"] == "file"
    assert manifest["before"][".local/bin/scoped-helper"]["kind"] == "absent"
    assert manifest["after"][".local/bin/scoped-helper"]["kind"] == "file"
    assert manifest["state_precondition"]["exists"] is True
    assert manifest["state_precondition"]["sha256"] == hashlib.sha256(b"state-before\n").hexdigest()
    assert manifest["state_after"]["exists"] is True
    after_apply = home_snapshot(scoped["home"])
    preimage_snapshot = home_snapshot(preimage)
    second = scoped["update"](*args)
    assert second.returncode == 0, second.stderr
    assert home_snapshot(scoped["home"]) == after_apply
    assert home_snapshot(preimage) == preimage_snapshot
    rollback = scoped["update"]("--scoped", "rollback", "--pin", scoped["pin"],
                                "--target", ".config/dotfiles-ai/scoped/file.txt",
                                "--target", ".config/dotfiles-ai/scoped_dir",
                                "--target", ".local/bin/scoped-helper",
                                "--preimage", str(preimage))
    assert rollback.returncode == 0, rollback.stderr
    assert target_file.read_text() == "old-file\n"
    assert (target_dir / "file.txt").read_text() == "old-dir-file\n"
    assert (target_dir / "keep.txt").read_text() == "keep\n"
    assert not helper.exists()
    assert scoped["state"].read_bytes() == b"state-before\n"


def test_scoped_apply_records_absent_state_precondition_and_rollback_removes_it(scoped):
    preimage = scoped["tmp_path"] / "preimage-absent"
    result = scoped["update"]("--scoped", "apply", "--pin", scoped["pin"],
                              "--target", ".config/dotfiles-ai/scoped/file.txt",
                              "--preimage", str(preimage))
    assert result.returncode == 0, result.stderr
    manifest = json.loads((preimage / "manifest.json").read_text())
    assert manifest["state_precondition"]["exists"] is False
    assert manifest["state_after"]["exists"] is True
    assert scoped["state"].exists()
    rollback = scoped["update"]("--scoped", "rollback", "--pin", scoped["pin"],
                                "--target", ".config/dotfiles-ai/scoped/file.txt",
                                "--preimage", str(preimage))
    assert rollback.returncode == 0, rollback.stderr
    assert not scoped["state"].exists()
    assert scoped["home"].joinpath(".config/dotfiles-ai/scoped/file.txt").read_text() == "old-file\n"


@pytest.mark.parametrize("kind", ["nonempty", "symlink"])
def test_scoped_apply_refuses_unsafe_preimage(scoped, kind):
    preimage = scoped["tmp_path"] / "unsafe-preimage"
    if kind == "nonempty":
        preimage.mkdir(mode=0o700)
        (preimage / "existing").write_text("x")
    else:
        preimage.symlink_to(scoped["tmp_path"] / "outside")
    before = home_snapshot(scoped["home"])
    result = scoped["update"]("--scoped", "apply", "--pin", scoped["pin"],
                              "--target", ".config/dotfiles-ai/scoped/file.txt",
                              "--preimage", str(preimage))
    assert result.returncode == 1 and "unsafe preimage" in result.stderr.lower()
    assert home_snapshot(scoped["home"]) == before


def test_scoped_preview_refuses_unsafe_state_path(scoped):
    scoped["state"].symlink_to(scoped["tmp_path"] / "outside-state")
    before = home_snapshot(scoped["home"])
    result = scoped["update"]("--scoped", "preview", "--pin", scoped["pin"],
                              "--target", ".config/dotfiles-ai/scoped/file.txt")
    assert result.returncode == 1 and "unsafe state" in result.stderr.lower()
    assert home_snapshot(scoped["home"]) == before
    assert not scoped["calls"].exists()


def test_scoped_apply_partial_failure_retains_preimage_without_replay(scoped):
    preimage = scoped["tmp_path"] / "partial-preimage"
    result = scoped["update"]("--scoped", "apply", "--pin", scoped["pin"],
                              "--target", ".config/dotfiles-ai/scoped/file.txt",
                              "--target", ".config/dotfiles-ai/scoped_dir",
                              "--preimage", str(preimage),
                              env={"FAKE_CHEZMOI_FAIL_AFTER": "1"})
    assert result.returncode == 1, result.stderr
    assert "preimage retained" in result.stderr.lower()
    manifest = preimage / "manifest.json"
    assert manifest.is_file() and manifest.stat().st_mode & 0o777 == 0o600
    data = json.loads(manifest.read_text())
    assert data["pin"] == scoped["pin"] and "after" not in data
    assert any(call["command"] == "apply" for call in scoped["calls_list"]())


@pytest.mark.parametrize("change", ["target", "unmanaged", "state"])
def test_scoped_rollback_refuses_intervening_edits_and_preserves_them(scoped, change):
    if change == "state":
        scoped["state"].write_bytes(b"state-before\n")
        scoped["state"].chmod(0o600)
    preimage = scoped["tmp_path"] / "rollback-preimage"
    args = ["--scoped", "apply", "--pin", scoped["pin"],
            "--target", ".config/dotfiles-ai/scoped/file.txt",
            "--target", ".config/dotfiles-ai/scoped_dir",
            "--preimage", str(preimage)]
    result = scoped["update"](*args)
    assert result.returncode == 0, result.stderr
    target = scoped["home"] / ".config/dotfiles-ai/scoped/file.txt"
    if change == "target":
        target.write_text("intervening\n")
    elif change == "unmanaged":
        (scoped["home"] / ".config/dotfiles-ai/scoped_dir/new.txt").write_text("new\n")
    else:
        scoped["state"].write_bytes(b"state-intervening\n")
    before_rollback = home_snapshot(scoped["home"])
    rollback = scoped["update"]("--scoped", "rollback", "--pin", scoped["pin"],
                                "--target", ".config/dotfiles-ai/scoped/file.txt",
                                "--target", ".config/dotfiles-ai/scoped_dir",
                                "--preimage", str(preimage))
    assert rollback.returncode == 1 and "intervening" in rollback.stderr.lower()
    assert home_snapshot(scoped["home"]) == before_rollback


def test_scoped_rollback_refuses_changed_pin(scoped):
    preimage = scoped["tmp_path"] / "changed-pin-preimage"
    result = scoped["update"]("--scoped", "apply", "--pin", scoped["pin"],
                              "--target", ".config/dotfiles-ai/scoped/file.txt",
                              "--preimage", str(preimage))
    assert result.returncode == 0, result.stderr
    before = home_snapshot(scoped["home"])
    rollback = scoped["update"]("--scoped", "rollback", "--pin", "0" * 40,
                                "--target", ".config/dotfiles-ai/scoped/file.txt",
                                "--preimage", str(preimage))
    assert rollback.returncode == 1 and "pin" in rollback.stderr.lower()
    assert home_snapshot(scoped["home"]) == before


def test_scoped_preview_refuses_local_unpushed_commit_uses_origin_main(scoped):
    source = scoped["source"]
    origin_main = scoped["pin"]
    source_file = source / "dot_config/dotfiles-ai/scoped/file.txt"
    source_file.write_text("local-unpushed\n")
    git(source, "add", "-A")
    git(source, "commit", "-q", "-m", "local unpushed commit")
    local_pin = git(source, "rev-parse", "HEAD")
    assert local_pin != origin_main
    before = home_snapshot(scoped["home"])
    refused = scoped["update"]("--scoped", "preview", "--pin", local_pin,
                               "--target", ".config/dotfiles-ai/scoped/file.txt")
    assert refused.returncode == 1, (refused.returncode, refused.stderr)
    assert "--pin" in refused.stderr
    assert home_snapshot(scoped["home"]) == before
    assert not scoped["calls"].exists()
    accepted = scoped["update"]("--scoped", "preview", "--pin", origin_main,
                                "--target", ".config/dotfiles-ai/scoped/file.txt")
    assert accepted.returncode == 0, accepted.stderr
    assert "new-file" in accepted.stdout or "diff --git" in accepted.stdout
    assert home_snapshot(scoped["home"]) == before
    assert git(source, "rev-parse", "HEAD") == local_pin


def _apply_for_tamper(scoped):
    preimage = scoped["tmp_path"] / "tamper-preimage"
    result = scoped["update"](
        "--scoped", "apply", "--pin", scoped["pin"],
        "--target", ".config/dotfiles-ai/scoped/file.txt",
        "--target", ".config/dotfiles-ai/scoped_dir",
        "--target", ".local/bin/scoped-helper",
        "--preimage", str(preimage))
    assert result.returncode == 0, result.stderr
    return preimage


@pytest.mark.parametrize("mutation", [
    "escape-key", "unlisted-key", "abs-key", "after-escape-key",
    "sha-traversal", "sha-hash-mismatch", "state-sha-traversal",
])
def test_scoped_rollback_refuses_tampered_preimage_manifest(scoped, mutation):
    preimage = _apply_for_tamper(scoped)
    manifest_path = preimage / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    target_rel = ".config/dotfiles-ai/scoped/file.txt"
    original_entry = manifest["before"][target_rel]
    file_sha = original_entry["sha256"]
    if mutation == "escape-key":
        manifest["before"]["../outside"] = {"kind": "dir", "mode": 0o755}
    elif mutation == "unlisted-key":
        manifest["before"][".config/dotfiles-ai/outside.txt"] = {
            "kind": "file", "mode": 0o644, "size": original_entry["size"], "sha256": file_sha}
    elif mutation == "abs-key":
        manifest["before"]["/etc/passwd"] = {
            "kind": "file", "mode": 0o644, "size": original_entry["size"], "sha256": file_sha}
    elif mutation == "after-escape-key":
        manifest["after"]["../outside"] = {"kind": "absent"}
    elif mutation == "sha-traversal":
        manifest["before"][target_rel]["sha256"] = "../manifest.json"
    elif mutation == "sha-hash-mismatch":
        bad_digest = "0" * 64
        bad_blob = preimage / "blobs" / bad_digest
        bad_blob.write_bytes(b"tampered blob\n")
        bad_blob.chmod(0o600)
        manifest["before"][target_rel]["sha256"] = bad_digest
        manifest["before"][target_rel]["size"] = len(b"tampered blob\n")
    elif mutation == "state-sha-traversal":
        manifest["state_precondition"] = {
            "path": str(scoped["state"]), "exists": True, "kind": "file",
            "mode": 0o600, "size": 12, "sha256": "../manifest.json"}
    manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    manifest_path.chmod(0o600)
    before_home = home_snapshot(scoped["home"])
    before_preimage = home_snapshot(preimage)
    rollback = scoped["update"](
        "--scoped", "rollback", "--pin", scoped["pin"],
        "--target", ".config/dotfiles-ai/scoped/file.txt",
        "--target", ".config/dotfiles-ai/scoped_dir",
        "--target", ".local/bin/scoped-helper",
        "--preimage", str(preimage))
    assert rollback.returncode == 1, (mutation, rollback.returncode, rollback.stderr)
    assert "unsafe preimage" in rollback.stderr.lower()
    assert home_snapshot(scoped["home"]) == before_home
    assert home_snapshot(preimage) == before_preimage


# --- Herdr service script and cutover ------------------------------------------------------

def herdr_fixture(tmp_path, running=False):
    fake = tmp_path / "herdr-release"
    fake.write_text("#!/bin/sh\n[ \"$1\" = --version ] && { echo 'herdr 0.9.5'; exit 0; }\n"
                    f"[ \"$1\" = status ] && {{ echo '{{\"running\": {str(running).lower()}}}'; exit 0; }}\nexit 0\n")
    fake.chmod(0o755)
    digest = hashlib.sha256(fake.read_bytes()).hexdigest()
    data = rhel_data(herdr={"version": "0.9.5", "linux_amd64_asset_url": f"file://{fake}",
                            "linux_amd64_asset_sha256": digest})
    return data, digest


def stub_bin(tmp_path, retired_enabled=False):
    bin_dir = tmp_path / "stub"
    bin_dir.mkdir()
    calls = tmp_path / "systemctl.calls"
    enabled = "remote-herdr-tui.service" if retired_enabled else "none"
    (bin_dir / "systemctl").write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$*\" >> {calls}\n"
        'case "$*" in\n'
        f"  *'is-enabled --quiet {enabled}') exit 0 ;;\n"
        "  *is-enabled*|*is-active*) exit 1 ;;\n"
        "esac\nexit 0\n")
    (bin_dir / "systemctl").chmod(0o755)
    (bin_dir / "uname").write_text('#!/bin/sh\n[ "$1" = -s ] && echo Linux || echo x86_64\n')
    (bin_dir / "uname").chmod(0o755)
    return bin_dir, calls


def run_service_script(data, tmp_path, bin_dir):
    script = render(data, "execute-template",
                    template=(ROOT / "run_after_install-05-herdr-service.sh.tmpl").read_text()).stdout
    subprocess.run(["bash", "-n"], input=script, text=True, check=True)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return home, subprocess.run(["/bin/bash"], input=script, text=True, capture_output=True,
                                env={"HOME": str(home), "PATH": f"{bin_dir}:/usr/bin:/bin",
                                     "TMPDIR": os.environ.get("TMPDIR", "/tmp")})


def test_service_script_waits_while_the_retired_runtime_is_in_use(tmp_path):
    data, _ = herdr_fixture(tmp_path)
    bin_dir, calls = stub_bin(tmp_path, retired_enabled=True)
    home, result = run_service_script(data, tmp_path, bin_dir)
    assert result.returncode == 0, result.stderr
    assert "dotfiles-ai-herdr-cutover" in result.stderr
    assert not (home / ".local/bin/herdr").exists()
    assert not any("herdr.service" in line for line in calls.read_text().splitlines())


def test_service_script_installs_stock_herdr_and_starts_the_unit(tmp_path):
    data, digest = herdr_fixture(tmp_path)
    bin_dir, calls = stub_bin(tmp_path)
    home, result = run_service_script(data, tmp_path, bin_dir)
    assert result.returncode == 0, result.stderr
    assert hashlib.sha256((home / ".local/bin/herdr").read_bytes()).hexdigest() == digest
    lines = calls.read_text().splitlines()
    assert "--user enable --quiet herdr.service" in lines and "--user start herdr.service" in lines


def test_service_script_never_starts_beside_a_foreign_server(tmp_path):
    data, _ = herdr_fixture(tmp_path, running=True)
    bin_dir, calls = stub_bin(tmp_path)
    _, result = run_service_script(data, tmp_path, bin_dir)
    assert result.returncode == 0
    assert "runs outside herdr.service" in result.stderr
    assert "--user start herdr.service" not in calls.read_text().splitlines()


def test_cutover_rollback_and_retire_refuse_unsafe_states(tmp_path):
    script = render(rhel_data(), "execute-template",
                    template=(ROOT / "dot_local/bin/executable_dotfiles-ai-herdr-cutover.tmpl").read_text()).stdout
    subprocess.run(["bash", "-n"], input=script, text=True, check=True)
    path = tmp_path / "cutover"
    path.write_text(script)
    bin_dir, calls = stub_bin(tmp_path)
    home = tmp_path / "home"
    (home / ".local/state/dotfiles-ai/herdr-runtime").mkdir(parents=True)
    env = {"HOME": str(home), "PATH": f"{bin_dir}:/usr/bin:/bin", "TMPDIR": os.environ.get("TMPDIR", "/tmp")}
    for args, message in ((["--rollback"], "rollback is unavailable"), (["--retire"], "nothing was deleted"),
                          ([], "herdr.service is not installed"), (["--bogus"], "usage")):
        result = subprocess.run(["/bin/bash", str(path), *args], text=True, capture_output=True, env=env)
        assert result.returncode == 1 and message in result.stderr, (args, result.stderr)
    assert (home / ".local/state/dotfiles-ai/herdr-runtime").is_dir()
