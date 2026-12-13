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


@pytest.mark.parametrize("platform", ["darwin", "linux"])
def test_other_targets_keep_their_legacy_vertex_registration(tmp_path, platform):
    options = dict(platform=platform, workstation=False, machine={"GOOGLE_VERTEX_PROJECT": "machine-ai"})
    config = configure(tmp_path, **options)
    assert config["provider"]["google-vertex-anthropic"]["options"] == {
        "project": "fixture-ai", "location": "global", "googleAuthOptions": {"keyFilename": str(tmp_path / ADC)},
    }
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


@pytest.mark.parametrize("machine", [
    {"GOOGLE_VERTEX_PROJECT": "machine-ai", "GOOGLE_VERTEX_LOCATION": "europe-west4"},
    {"GOOGLE_VERTEX_PROJECT": "machine-ai", "GOOGLE_VERTEX_LOCATION": ""},
    {"GOOGLE_VERTEX_LOCATION": "europe-west4"},
])
def test_remote_machine_fields_migrate_and_bind_independently(tmp_path, machine):
    path = tmp_path / CONFIG
    path.parent.mkdir(parents=True)
    route = {"project": "{env:GOOGLE_VERTEX_PROJECT}" if machine.get("GOOGLE_VERTEX_PROJECT") else "fixture-ai",
             "location": "{env:GOOGLE_VERTEX_LOCATION}" if machine.get("GOOGLE_VERTEX_LOCATION") else "global"}
    old = {**route, "googleAuthOptions": {"keyFilename": str(tmp_path / ADC)}}
    idle = {"package": str(tmp_path / PACKAGE.with_name("opencode-idle-hold"))}
    plugins = ["*", idle, {"package": "./other", "options": {"keep": True}}]
    path.write_text(json.dumps({"provider": {"google-vertex": {"options": old}}, "plugins": [*plugins, idle]}))
    options = dict(remote=True, workstation=False, machine=machine, credentials="", personal=True)
    config = install(tmp_path, idle=True, **options)
    assert config["providers"]["google-vertex"]["settings"] == {**route, "transport": "http", "accessToken": MARKER}
    assert "google-vertex" not in config["provider"] and str(tmp_path / ADC) not in path.read_text()
    assert config["model"].startswith("openai/")
    assert config["plugins"] == [*plugins, {"package": str(tmp_path / PACKAGE)}]
    assert install(tmp_path, idle=True, **options) == config
    binding = json.loads((tmp_path / PACKAGE / "binding.json").read_text())
    assert binding["project"] == (machine.get("GOOGLE_VERTEX_PROJECT") or "fixture-ai")
    assert binding["location"] == (machine.get("GOOGLE_VERTEX_LOCATION") or "global")
    assert binding["credentials"] == str(tmp_path / ADC)
    assert binding["projectFromEnv"] is bool(machine.get("GOOGLE_VERTEX_PROJECT"))
    assert binding["locationFromEnv"] is bool(machine.get("GOOGLE_VERTEX_LOCATION"))
    assert configure(tmp_path, **options)["plugins"] == [p for p in config["plugins"] if p != idle]
    assert configure(tmp_path, remote=True, workstation=False, project="", idle=True)["plugins"] == [
        plugins[0], plugins[2], idle,
    ]


@pytest.mark.parametrize("answers", [
    {"project": "bad/project"}, {"location": "bad/location"},
    {"project": False}, {"project": 0},
    {"machine": {"GOOGLE_VERTEX_PROJECT": "bad/project"}},
    {"machine": {"GOOGLE_VERTEX_LOCATION": "bad/location"}},
])
def test_remote_malformed_route_preserves_last_generation(tmp_path, answers):
    role = dict(remote=True, workstation=False)
    install(tmp_path, **role)
    for target in (tmp_path / PACKAGE / "binding.json", tmp_path / CONFIG):
        before = target.read_bytes()
        result = chezmoi(tmp_path, "apply", str(target), **role, **answers, check=False)
        assert result.returncode and "Invalid remote Vertex" in result.stderr and "bad/" not in result.stderr
        assert target.read_bytes() == before


@pytest.mark.parametrize("project", ["fixture-ai", ""])
def test_workstation_can_correct_or_retire_an_invalid_location(tmp_path, project):
    install(tmp_path, location="us-central")
    config = configure(tmp_path, project=project, location="us-central1")
    if project:
        assert config["providers"]["google-vertex"]["settings"]["location"] == "us-central1"
    else:
        assert "google-vertex" not in config["providers"]
        assert config["plugins"] == []


@pytest.mark.parametrize("remote", [False, True])
def test_vertex_migration_replacement_and_rollback(tmp_path, remote):
    role = dict(remote=remote, workstation=not remote)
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
    name = "google-vertex" if remote else "google-vertex-anthropic"
    local = {"provider": {name: legacy, "custom": {"name": "Local"}},
             "providers": {"other": {"settings": {"keep": 1}}}, "plugins": plugins,
             "permission": {"local-rule": "ask"}, "local": [1]}
    path.write_text(json.dumps(local))
    path.chmod(0o600)
    preimage = path.read_bytes()
    config = install(tmp_path, **role)
    settings = {"project": "fixture-ai", "location": "global", "transport": "http", "accessToken": MARKER}
    assert config["providers"]["google-vertex"] == {"settings": settings}
    assert not {"google-vertex", "google-vertex-anthropic"} & config["provider"].keys()
    assert config["provider"]["custom"] == local["provider"]["custom"]
    assert config["plugins"] == [*plugins, {"package": str(package)}]
    assert str(adc) not in path.read_text() and "fixture@example.com" not in path.read_text()
    assert (package / "binding.json").stat().st_mode & 0o777 == 0o600
    binding = json.loads((package / "binding.json").read_text())
    expected = {"project": "fixture-ai", "location": "global", "credentials": str(adc), "account": "fixture@example.com"}
    if remote:
        expected.update(projectFromEnv=False, locationFromEnv=False)
    assert binding == expected
    assert {item.name for item in package.iterdir()} == {"package.json", "index.ts", "vertex.ts", "binding.json"}
    generation = path.read_bytes()
    assert install(tmp_path, **role) == config
    assert path.read_bytes() == generation
    config["plugins"].append("./last")
    path.write_text(json.dumps(config))
    old_config = path.read_bytes()
    old_package = {p.name: (p.read_bytes(), p.stat().st_mode) for p in package.iterdir()}
    other = {"project": "another-ai", "location": "us-central1"}
    updated = install(tmp_path, **role, **other)
    assert updated["plugins"] == config["plugins"]
    assert updated["providers"]["google-vertex"]["settings"] == {**settings, **other}
    assert json.loads((package / "binding.json").read_text())["project"] == "another-ai"
    retired = configure(tmp_path, **role, project="")
    assert retired["providers"] == local["providers"]
    assert retired["plugins"] == [*plugins, "./last"]
    assert retired["local"] == [1] and retired["permission"]["local-rule"] == "ask"
    assert configure(tmp_path, **role, project="") == retired
    assert str(PACKAGE) not in chezmoi(tmp_path, "managed", **role, project="").stdout
    # Recover the matched package before putting its caller back.
    for name, (data, mode) in old_package.items():
        (package / name).write_bytes(data)
        (package / name).chmod(mode)
    path.write_bytes(old_config)
    assert install(tmp_path, **role) == config
    assert old_package == {p.name: (p.read_bytes(), p.stat().st_mode) for p in package.iterdir()}
    assert configure(tmp_path, **role, project="") == retired
    # Retire the fixture-owned package only after withdrawing its registration.
    shutil.rmtree(package)
    path.write_bytes(preimage)
    assert json.loads(path.read_text()) == local and path.stat().st_mode & 0o777 == 0o600
    assert history.read_text() == "existing session" and adc.read_text() == "untouched"


@pytest.mark.parametrize("remote", [False, True])
@pytest.mark.parametrize("conflict", [
    {"provider": {"google-vertex": {"options": {}}}},
    {"provider": {"google-vertex-anthropic": {"options": {"project": "private-project"}}}},
    {"providers": {"google-vertex": {"settings": {"location": "global"}}}},
    {"providers": {"google-vertex": {"settings": {"accessToken": MARKER}}}},
    {"providers": []}, {"plugins": {}}, {"plugins": ["-dotfiles-ai.opencode-vertex"]},
    {"plugins": [{"package": "../dotfiles-ai/./opencode-vertex/"}]},
    {"plugin": ["../dotfiles-ai/opencode-vertex"]},
    {"plugins": ["-dotfiles-ai.*"]},
    '{"providers":{"google-vertex":{}},"providers":{}}',
])
def test_conflicting_configuration_is_preserved(tmp_path, conflict, remote):
    target = tmp_path / CONFIG
    target.parent.mkdir(parents=True)
    before = conflict if isinstance(conflict, str) else json.dumps(conflict)
    target.write_text(before)
    result = chezmoi(tmp_path, "apply", str(target), remote=remote, workstation=not remote, check=False)
    assert result.returncode and "original left unchanged" in result.stderr
    assert target.read_text() == before and "private-project" not in result.stderr


@pytest.mark.parametrize("remote", [False, True])
def test_conflicting_managed_route_cannot_be_overwritten_or_retired(tmp_path, remote):
    role = dict(remote=remote, workstation=not remote, credentials="")
    target = tmp_path / CONFIG
    target.parent.mkdir(parents=True)
    legacy: dict[str, dict[str, object]] = {"options": {"project": "fixture-ai", "location": "global"}}
    if remote:
        legacy["options"]["googleAuthOptions"] = {"keyFilename": str(tmp_path / ADC)}
    target.write_text(json.dumps({"provider": {"google-vertex-anthropic": legacy}}))
    config = install(tmp_path, **role)
    assert "google-vertex-anthropic" not in config["provider"]
    assert config["providers"]["google-vertex"]["settings"]["accessToken"] == MARKER
    mutations = ["options", "duplicate", "endpoint", "orphan"]
    if remote:
        mutations.extend(["mixed", "excluded", "project", "location", "unclean-path", "file-url"])
    for mutation in mutations:
        edited = json.loads(json.dumps(config))
        if mutation == "options":
            edited["plugins"][0]["options"] = {"other": 1}
        elif mutation == "duplicate":
            edited["plugins"].append(str(tmp_path / PACKAGE))
        elif mutation == "endpoint":
            edited["providers"]["google-vertex"]["settings"]["baseURL"] = "https://example.invalid/"
        elif mutation == "mixed":
            edited["provider"]["google-vertex-anthropic"] = legacy
        elif mutation == "excluded":
            edited["plugins"].append("-dotfiles-ai.opencode-vertex")
        elif mutation in ("project", "location"):
            edited["providers"]["google-vertex"]["settings"][mutation] = "{env:PRIVATE_PROJECT}"
        elif mutation == "unclean-path":
            edited["plugins"].append("/" + str(tmp_path / PACKAGE))
        elif mutation == "file-url":
            edited["plugins"].append({"package": "file://localhost" + str(tmp_path / PACKAGE / "index.ts")})
        else:
            edited.pop("plugins")
        before = json.dumps(edited)
        target.write_text(before)
        for project in ("fixture-ai", ""):
            result = chezmoi(tmp_path, "apply", str(target), **role, project=project, check=False)
            assert result.returncode and "original left unchanged" in result.stderr
            assert target.read_text() == before


@pytest.mark.parametrize("change,answers", [
    ({"project": "different"}, {}),
    ({"location": "us-central1"}, {}),
    ({"googleAuthOptions": {"keyFilename": "/different"}}, {}),
    ({"custom": True}, {}),
    ({}, {"project": ""}),
    ({}, {"machine": {"GOOGLE_VERTEX_PROJECT": "fixture-ai"}}),
])
def test_remote_legacy_conflict_requires_reconciliation(tmp_path, change, answers):
    target = tmp_path / CONFIG
    target.parent.mkdir(parents=True)
    old = {"project": "fixture-ai", "location": "global", "googleAuthOptions": {"keyFilename": str(tmp_path / ADC)}}
    before = json.dumps({"provider": {"google-vertex": {"options": {**old, **change}}}})
    target.write_text(before)
    result = chezmoi(tmp_path, "apply", str(target), workstation=False, remote=True, check=False, **answers)
    assert result.returncode and "original left unchanged" in result.stderr
    assert target.read_text() == before


@pytest.mark.parametrize("remote", [False, True])
def test_isolated_vertex_requests(tmp_path, remote):
    machine = {"GOOGLE_VERTEX_PROJECT": "fixture-ai", "GOOGLE_VERTEX_LOCATION": "global"} if remote else {}
    install(tmp_path, remote=remote, workstation=not remote, machine=machine, project="" if remote else "fixture-ai")
    result = subprocess.run(
        ["bun", "--no-install", str(ROOT / "tests/fixtures/opencode-vertex.ts")], cwd=tmp_path,
        env={"HOME": str(tmp_path), "TMPDIR": str(tmp_path), "PATH": os.environ["PATH"],
             "GOOGLE_CLOUD_PROJECT": "fixture-work", **machine},
        text=True, capture_output=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "isolated Vertex requests passed"
