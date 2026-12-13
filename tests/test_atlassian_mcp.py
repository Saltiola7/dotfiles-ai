"""Opt-in remote registration through the normal OpenCode projector."""
import json
import os
from pathlib import Path
import socket
import subprocess
import time

import pytest

from test_opencode_v2_control_plane import project as apply_current
from test_opencode_vertex_native import ready
from test_portable_distribution import data
from test_prefect_mcp_clients import project, render_config


ORIGIN = "https://mcp.atlassian.com"
V2 = {"type": "remote", "url": ORIGIN + "/v2/mcp", "disabled": False}
V1 = {"type": "remote", "url": ORIGIN + "/v1/mcp/authv2"}


def configured(home, enabled=True, platform="linux"):
    values = data(personal_ai=False)
    values["chezmoi"] = {"os": platform, "arch": "arm64", "homeDir": str(home)}
    values["dotfiles_ai"]["atlassian_mcp"] = {"enabled": enabled}
    return values


@pytest.mark.parametrize("platform", ["darwin", "linux"])
def test_atlassian_adds_only_the_native_remote_when_selected(tmp_path, platform):
    values = configured(tmp_path, False, platform)
    off = render_config(values)
    del values["dotfiles_ai"]["atlassian_mcp"]
    assert render_config(values) == off
    assert "atlassian" not in off["mcp"]["servers"]
    on = render_config(configured(tmp_path, True, platform))
    assert on["mcp"]["servers"].pop("atlassian") == V2
    assert on == off


@pytest.mark.parametrize("section", [
    False, [], "private-canary", {"enabled": "false"}, {"enabled": 1}, {"enabled": 0},
    {"enabled": True, "url": "private-canary"},
])
def test_bad_private_answers_do_not_replace_the_target(tmp_path, section):
    values = configured(tmp_path)
    values["dotfiles_ai"]["atlassian_mcp"] = section
    result, target = project(tmp_path, values, {})
    assert result.returncode != 0
    assert "atlassian_mcp" in result.stderr
    assert "private-canary" not in result.stdout + result.stderr
    assert target.read_text() == "{}\n"


@pytest.mark.parametrize("native", [True, False])
@pytest.mark.parametrize("route,flags", [
    ("/v1/mcp", {}), ("/v1/mcp/", {"enabled": True}),
    ("/v1/mcp/authv2", {"disabled": False}), ("/v1/mcp/authv2/", {}),
    ("/v2/mcp", {}), ("/v2/mcp", {"enabled": True}), ("/v2/mcp", {"disabled": False}),
])
def test_plain_entry_is_adopted_or_upgraded_once(tmp_path, native, route, flags):
    servers = {"atlassian": {"type": "remote", "url": ORIGIN + route, **flags},
               "other": {"type": "local", "command": ["example"], "enabled": False}}
    original = {"mcp": {"servers": servers} if native else servers}
    result, target = project(tmp_path, configured(tmp_path), original)
    assert result.returncode == 0, result.stderr
    before = target.read_bytes()
    projected = json.loads(before)["mcp"]["servers"]
    assert projected["atlassian"] == V2
    assert projected["other"] == {"type": "local", "command": ["example"], "disabled": True}
    assert target.stat().st_mode & 0o777 == 0o600
    apply_current(tmp_path, "opencode.json", configured(tmp_path))
    assert target.read_bytes() == before


@pytest.mark.parametrize("difference", [
    {"url": ORIGIN + "/v2/mcp/"}, {"url": ORIGIN + "/v1/mcp//"},
    {"url": ORIGIN + "/v1/mcp?private-canary"}, {"url": V2["url"] + "#private-canary"},
    {"url": "https://private-canary.invalid/v2/mcp"}, {"url": []},
    {"type": "local", "command": ["private-canary"]}, {"oauth": False},
    {"headers": {}}, {"headers": {"X-Private": "private-canary"}}, {"timeout": 5},
    {"disabled": 0}, {"disabled": True}, {"enabled": False}, {"enabled": 1},
    {"enabled": True, "disabled": False}, {"enabled": False, "disabled": False},
])
def test_private_or_ambiguous_declaration_stops_before_normalization(tmp_path, difference):
    original = {"mcp": {"atlassian": {**V1, **difference}}}
    result, target = project(tmp_path, configured(tmp_path), original)
    assert result.returncode != 0
    assert "atlassian" in result.stderr and "original left unchanged" in result.stderr
    assert "private-canary" not in result.stderr + result.stdout
    assert target.read_text() == json.dumps(original, indent=2) + "\n"


@pytest.mark.parametrize("servers", [
    {"private-canary": V2}, {"atlassian": V2, "private-canary": {**V1, "headers": {}}},
])
def test_alias_is_neither_duplicated_nor_renamed(tmp_path, servers):
    original = {"mcp": {"servers": servers}}
    result, target = project(tmp_path, configured(tmp_path), original)
    assert result.returncode != 0
    assert "private-canary" not in result.stderr + result.stdout
    assert target.read_text() == json.dumps(original, indent=2) + "\n"


def test_duplicate_declaration_preserves_original_bytes(tmp_path):
    target = tmp_path / ".config/opencode/opencode.json"
    target.parent.mkdir(parents=True)
    original = '{"mcp":{"atlassian":{"private-canary":1},"atlassian":' + json.dumps(V1) + '}}'
    target.write_text(original)
    with pytest.raises(AssertionError, match="original left unchanged"):
        apply_current(tmp_path, "opencode.json", configured(tmp_path))
    assert target.read_text() == original


def test_private_edit_after_opt_in_is_held_and_survives_opt_out(tmp_path):
    values = configured(tmp_path)
    result, target = project(tmp_path, values, {})
    assert result.returncode == 0, result.stderr
    edited = json.loads(target.read_bytes())
    entry = edited["mcp"]["servers"]["atlassian"]
    entry["headers"] = {"X-Private": "private-canary"}
    before = json.dumps(edited, indent=2) + "\n"
    target.write_text(before)
    with pytest.raises(AssertionError, match="original left unchanged"):
        apply_current(tmp_path, "opencode.json", values)
    assert target.read_text() == before
    off = apply_current(tmp_path, "opencode.json", configured(tmp_path, False))
    assert off["mcp"]["servers"]["atlassian"] == entry


def test_scoped_projection_and_withdrawal_preserve_unrelated_edits(tmp_path):
    original = {
        "mcp": {"timeout": {"startup": 45000}, "servers": {
            "private": {"type": "remote", "url": "https://example.invalid/", "headers": {"X": "a"}}}},
        "providers": {"private": {"settings": {"name": "local"}}},
        "plugins": [{"package": "private"}], "permission": {"bash": {"*": "ask", "foo": "deny"}},
        "references": {"example": {"path": "/example"}},
    }
    disabled = configured(tmp_path, False)
    off, target = project(tmp_path, disabled, original)
    assert off.returncode == 0, off.stderr
    baseline = target.read_bytes()
    on, target = project(tmp_path, configured(tmp_path), original)
    assert on.returncode == 0, on.stderr
    projected = json.loads(target.read_bytes())
    entry = projected["mcp"]["servers"].pop("atlassian")
    assert entry == V2
    assert json.dumps(projected, indent=2) + "\n" == baseline.decode()
    # Transfer just the verified delta over an older generation, then stop managing.
    original["mcp"]["servers"]["atlassian"] = entry
    original["providers"]["private"]["settings"]["name"] = "newer edit"
    retained, target = project(tmp_path, disabled, original)
    assert retained.returncode == 0, retained.stderr
    kept = json.loads(target.read_bytes())
    assert kept["providers"]["private"] == original["providers"]["private"]
    assert kept["mcp"]["servers"].pop("atlassian") == entry
    removed, target = project(tmp_path, disabled, kept)
    assert removed.returncode == 0, removed.stderr
    assert json.loads(target.read_bytes()) == kept


@pytest.mark.skipif(not os.environ.get("OPENCODE_V2_BINARY"), reason="requires isolated native V2")
def test_native_selection_with_and_without_project_override(tmp_path):
    # Run in the same loopback-only namespace as the native Vertex fixtures.
    assert {name for _, name in socket.if_nameindex()} == {"lo"}
    binary = Path(os.environ["OPENCODE_V2_BINARY"]).resolve(strict=True)
    config = apply_current(tmp_path, "opencode.json", configured(tmp_path))
    servers = config["mcp"]["servers"]
    assert servers["atlassian"] == V2
    browsers = {"chrome-devtools", "playwright"}
    selected = {name: servers[name] for name in browsers | {"atlassian"}}
    (tmp_path / ".config/opencode/opencode.json").write_text(json.dumps({
        "mcp": {"servers": selected}, "update": "disable"}))
    env = {"HOME": str(tmp_path), "OPENCODE_TEST_HOME": str(tmp_path), "PATH": os.defpath,
           "OPENCODE_DISABLE_MODELS_FETCH": "true", "NO_COLOR": "1", "SHELL": "/bin/bash",
           "OPENCODE_PASSWORD": "fixture-local-only", "TMPDIR": str(tmp_path)}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    address = f"http://127.0.0.1:{port}"

    def selection(name):
        cwd = tmp_path / name
        cwd.mkdir()
        if name != "neutral":
            subprocess.run(["git", "init", "-q"], cwd=cwd, env=env, check=True)
        if name == "override":
            (cwd / "opencode.json").write_text(json.dumps({"mcp": {"atlassian": V1}}))
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            response = subprocess.run([binary, "api", "--server", address, "mcp.list", "--param",
                                       f"location[directory]={cwd}"], cwd=cwd, env=env, timeout=10,
                                      capture_output=True, text=True, check=True)
            result = json.loads(response.stdout)
            assert result["location"]["directory"] == str(cwd)
            if result["data"]:
                break
            time.sleep(.1)
        else:
            pytest.fail("native MCP inventory unavailable")
        entries = result["data"]
        assert sorted(s["name"] for s in entries) == sorted(selected)
        for item in entries:
            if item["name"] in browsers:
                assert item["status"]["status"] == "disabled"
        return next(s["integrationID"] for s in entries if s["name"] == "atlassian")

    with subprocess.Popen([binary, "serve", "--hostname", "127.0.0.1", "--port", port],
                          env=env, cwd=tmp_path, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as server:
        try:
            ready(server, address)
            v2 = selection("neutral")
            assert v2 and selection("override") != v2
            assert selection("clean") == v2
        finally:
            server.terminate()
