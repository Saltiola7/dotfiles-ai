"""Native helper routing, role boundaries, and instruction agreement."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import ThreadingHTTPServer

import pytest

from test_opencode_control_plane import DATA, OC, ROOT, rendered_config
from test_opencode_v2_control_plane import Provider, project


def task_permissions(name):
    body = (OC / "agents" / f"{name}.md").read_text()
    block = body.split("  task:\n", 1)[1].split("---", 1)[0]
    return {
        (wildcard or agent): effect
        for wildcard, agent, effect in re.findall(
            r'^    (?:"([*])"|([\w-]+)): (allow|deny)$', block, re.M)
    }


def test_native_controls_inherit_models_and_plan_cannot_delegate_writes():
    agents = rendered_config()["agent"]
    assert agents["build"]["permission"]["task"] == {
        "*": "deny", "general": "allow", "explore": "allow", "scout": "allow", "discovery-writer": "allow"}
    assert agents["plan"]["permission"]["task"] == {
        "*": "deny", "explore": "allow", "scout": "allow"}
    assert agents["plan"]["model"] == "openai/gpt-6.2-astra"
    for name in ("general", "explore"):
        assert "model" not in agents.get(name, {})
    for name in ("scout", "discovery-writer"):
        assert "\nmodel:" not in (OC / "agents" / f"{name}.md").read_text()


def test_fixed_primaries_allow_only_their_provider_helpers():
    for primary, family, model in (
        ("build-claude", "vertex", "google-vertex/claude-opus-5-5@default"),
        ("build-gpt", "openai", "openai/gpt-6.1-sol-fast"),
    ):
        body = (OC / "agents" / f"{primary}.md").read_text()
        assert f"model: {model}\n" in body
        rules = task_permissions(primary)
        assert rules.pop("*") == "deny"
        assert {f"{role}-{family}" for role in ("builder", "explore", "scout", "discovery-writer")} <= rules.keys()
        assert all(name.endswith(f"-{family}") and effect == "allow" for name, effect in rules.items())
        assert "no automatic cross-provider fallback" in body
    for role in ("builder", "explore", "scout", "discovery-writer"):
        assert "model: google-vertex/claude-sonnet-5-5@default\n" in (OC / "agents" / f"{role}-vertex.md").read_text()
    for role, model in (("builder", "gpt-6.1-sol"), ("scout", "gpt-6.1-sol"),
                        ("discovery-writer", "gpt-6.1-sol"), ("explore", "gpt-5.6-terra")):
        assert f"model: openai/{model}\n" in (OC / "agents" / f"{role}-openai.md").read_text()


def test_discovery_delegates_docs_not_implementation():
    assert task_permissions("discovery-coordinator") == {
        "*": "deny", "explore": "allow", "scout": "allow", "discovery-writer": "allow"}
    for name in ("discovery-writer", "discovery-writer-openai", "discovery-writer-vertex"):
        body = (OC / "agents" / f"{name}.md").read_text()
        for boundary in ('"*": deny', '"docs/**": allow', "bash: deny", "task: deny", "external_directory: deny"):
            assert boundary in body
    ignored = (ROOT / ".chezmoiignore").read_text().split('{{ if not (or .dotfiles_ai.opencode.vertex_project (and .dotfiles_ai.remote_user_environment.enabled (env "GOOGLE_VERTEX_PROJECT"))) }}', 1)[1].split('{{ end }}', 1)[0]
    assert '.config/opencode/agents/discovery-writer-vertex.md' in ignored


def test_delegation_handoff_is_available_in_both_managed_roles(tmp_path):
    """An operator with only the installed skills can plan and route the work."""
    # Use real managed selection; a copied fixture would miss an ignored guide.
    target = tmp_path / ".agents" / "skills"
    reference = Path("references/delegation-handoff.md")
    files = [target / role / "SKILL.md" for role in ("discovery", "dbsctr")]
    applied = subprocess.run(
        ["chezmoi", "-S", ROOT, "-D", tmp_path, "--config", "/dev/null",
         "--config-format", "toml", "--override-data", json.dumps(DATA),
         "--cache", tmp_path / "cache", "--persistent-state", tmp_path / "state",
         "apply", "--parent-dirs", "--exclude", "scripts", *files, target / "dbsctr" / reference],
        text=True, capture_output=True, timeout=30,
    )
    assert applied.returncode == 0, applied.stderr
    for role in ("discovery", "dbsctr"):
        entry = target / role / "SKILL.md"
        [link] = re.findall(r"\[[^\]]+\]\(([^)]+delegation-handoff\.md)\)", entry.read_text())
        guide = (entry.parent / link).resolve()
        assert guide == (target / "dbsctr" / reference).resolve()
    body = guide.read_text()
    for expected in ("prerequisite", "shared resource", "one writer", "separate sessions",
                     "draft PR", "required CI", "blocked", "qualified", "receipt",
                     "batch authorization is unavailable", "before launch",
                     "top-level Build session", "named Herdr tab", "explicit\nworkdir",
                     "original session by session ID", "Cycle Record"):
        assert expected in body
    # Planning must not widen the effective grant to make an example runnable.
    assert rendered_config()["agent"]["general"]["permission"]["bash"]["*dbsctrctl*"] == "deny"


def test_shared_instructions_allow_helpers_but_keep_primary_cycle_ownership():
    for path in ("dot_agents/skills/discovery/SKILL.md",
                 "dot_agents/skills/dbsctr/SKILL.md"):
        body = (ROOT / path).read_text()
        assert "without Task or child sessions" not in body
        assert "bounded helpers" in body and "primary" in body
        assert "independent" in body and "slice" in body
    assert "never Task delegation in an ordinary session" not in (ROOT / "dot_agents/skills/dbsctr/SKILL.md").read_text()
    for family in ('anthropic', 'openai'):
        overlay = (ROOT / f'dot_agents/skills/dbsctr/references/{family}.md').read_text()
        assert 'without automatic helper model or' in overlay
        assert 'Retry a failed optimized route' not in overlay
    contract = (ROOT / "docs/specs/opencode_control_plane/features/native-helper-delegation.md").read_text()
    for term in ("## Domain", "## Behavior", "## Native configuration", "## Validation",
                 "## Visual Evidence", "accTitle:", "accDescr:", "**Text Equivalent:**"):
        assert term in contract
    assert "features/native-helper-delegation.md" in (ROOT / "docs/specs/opencode_control_plane/README.md").read_text()


@pytest.mark.skipif(os.environ.get("OPENCODE_HELPER_LIVE") != "1", reason="host deployment smoke not selected")
def test_deployed_host_helper_configuration_matches_source():
    home = Path.home()
    installed = json.loads((home / '.config/opencode/opencode.json').read_text())
    expected = rendered_config()["agent"]
    for name in ("build", "build-rnd", "plan", "general"):
        assert installed["agent"][name]["permission"]["task"] == expected[name]["permission"]["task"]
    assert installed["agent"]["plan"]["model"] == "openai/gpt-6.2-astra"
    assert (home / '.config/opencode/AGENTS.md').read_bytes() == (
        ROOT / '.chezmoitemplates/agent-activation.md').read_bytes()
    sources = [OC / 'agents' / f'{name}.md' for name in (
        'build-claude', 'build-gpt', 'builder-openai', 'builder-vertex', 'explore-openai', 'explore-vertex',
        'scout-openai', 'scout-vertex', 'discovery-coordinator', 'discovery-writer',
        'discovery-writer-openai', 'discovery-writer-vertex')]
    sources += [OC / 'commands' / f'dbsctr-{family}.md' for family in ('gpt', 'claude')]
    for source in sources:
        assert (home / '.config/opencode' / source.relative_to(OC)).read_bytes() == source.read_bytes()
    for name in ('discovery', 'dbsctr'):
        assert (home / '.agents/skills' / name / 'SKILL.md').read_bytes() == (ROOT / 'dot_agents/skills' / name / 'SKILL.md').read_bytes()
    for family in ('anthropic', 'openai'):
        relative = Path(f'dbsctr/references/{family}.md')
        assert (home / '.agents/skills' / relative).read_bytes() == (ROOT / 'dot_agents/skills' / relative).read_bytes()
    for name in ('build-claude', 'build-gpt', 'build', 'plan', 'discovery-coordinator'):
        result = subprocess.run(['opencode', 'api', 'agent.get', '--param', f'agentID={name}',
                                 '--param', f'location[directory]={ROOT}'], capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, 'Deployed native role lookup failed'
        role = json.loads(result.stdout)['data']
        actual = {rule['resource']: rule['effect'] for rule in role['permissions'] if rule['action'] == 'subagent'}
        assert actual == (task_permissions(name) if name in ('build-claude', 'build-gpt', 'discovery-coordinator')
                          else expected[name]['permission']['task'])


@contextmanager
def native_helper(tmp_path, projected=False):
    binary = Path(os.environ["OPENCODE_HELPER_BINARY"]).resolve(strict=True)
    env = {"PATH": os.defpath, "TERM": "dumb", "NO_COLOR": "1"}
    for key, name in {"HOME": "home", "OPENCODE_TEST_HOME": "home", "XDG_CONFIG_HOME": ".config",
                      "OPENCODE_CONFIG_DIR": ".config/opencode", "XDG_DATA_HOME": "data",
                      "XDG_STATE_HOME": "state", "XDG_CACHE_HOME": "cache", "TMPDIR": "tmp"}.items():
        directory = tmp_path / name
        directory.mkdir(parents=True, exist_ok=True)
        env[key] = str(directory)
    config_dir = tmp_path / ".config/opencode"
    config = project(tmp_path, "opencode.json") if projected else rendered_config()
    env["PATH"] = f"{tmp_path / 'bin'}:{os.defpath}"
    env["SHELL"] = "/bin/bash"
    # Keep exact role configuration; disable external integrations in this fixture.
    server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    server.steps, server.requests = [], []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    config.update({"plugin": [], "mcp": {"servers": {}}, "update": "disable",
        "enabled_providers": ["probe"], "provider": {"probe": {
            "npm": "@ai-sdk/openai-compatible", "options": {"baseURL": f"http://127.0.0.1:{server.server_port}/v1"},
            "models": {name: {"limit": {"context": 32000, "output": 1000}} for name in ("first", "second")}}}})
    config.pop("references", None)
    (config_dir / "opencode.json").write_text(json.dumps(config))
    shutil.copytree(OC / "agents", config_dir / "agents")

    def run(*args, cwd=tmp_path):
        result = subprocess.run([str(binary), *args], cwd=cwd, env=env,
                                text=True, capture_output=True, timeout=60)
        if result.returncode:
            raise AssertionError(result.stderr)
        return result.stdout

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    run("service", "set", "port", str(port))
    try:
        yield server, run
    finally:
        try:
            run("service", "stop")
        finally:
            server.shutdown()
            server.server_close()


@pytest.mark.skipif(not os.environ.get("OPENCODE_HELPER_BINARY"), reason="native helper resolution authority not selected")
def test_native_v2_resolves_helper_permissions_and_model_inheritance(tmp_path):
    """Resolve roles and launch synthetic children; no external inference."""
    def agent(name):
        deadline = time.monotonic() + 20
        while True:
            try:
                return json.loads(run("api", "agent.get", "--param", f"agentID={name}",
                                      "--param", f"location[directory]={tmp_path}"))["data"]
            except AssertionError as error:
                if "404" not in str(error) or time.monotonic() >= deadline:
                    raise
                time.sleep(.25)

    def rules(role, action):
        return {rule["resource"]: rule["effect"] for rule in role["permissions"] if rule["action"] == action}

    with native_helper(tmp_path) as (server, run):
        for name, model in (("build-gpt", ("openai", "gpt-6.1-sol-fast")),
                            ("build-claude", ("google-vertex", "claude-opus-5-5@default"))):
            role = agent(name)
            assert (role["model"]["providerID"], role["model"]["id"]) == model
            assert rules(role, "subagent") == task_permissions(name)
        for name in ("general", "explore", "scout", "discovery-writer"):
            assert not agent(name).get("model"), name
        assert rules(agent("plan"), "subagent") == {"*": "deny", "explore": "allow", "scout": "allow"}
        assert rules(agent("build"), "subagent")["general"] == "allow"
        for name in ("discovery-writer", "discovery-writer-openai", "discovery-writer-vertex"):
            role = agent(name)
            assert rules(role, "edit") == {"*": "deny", "docs/**": "allow"}
            assert rules(role, "shell")["*"] == "deny"
            assert rules(role, "subagent")["*"] == "deny"
        for name in ("builder-openai", "builder-vertex"):
            assert rules(agent(name), "subagent")["*"] == "deny"
        for family, provider, models in (
            ("openai", "openai", {"builder": "gpt-6.1-sol", "scout": "gpt-6.1-sol",
                                    "explore": "gpt-5.6-terra", "discovery-writer": "gpt-6.1-sol"}),
            ("vertex", "google-vertex", {role: "claude-sonnet-5-5@default" for role in
                                         ("builder", "explore", "scout", "discovery-writer")}),
        ):
            for name, model in models.items():
                resolved = agent(f"{name}-{family}")["model"]
                assert (resolved["providerID"], resolved["id"]) == (provider, model)
        for parent, helper, model, allowed in (("build", "general", "first", True),
                                              ("build", "general", "second", True),
                                              ("plan", "explore", "first", True),
                                              ("plan", "general", "first", False),
                                              ("plan", "discovery-writer", "first", False),
                                              ("build-claude", "builder-openai", "first", False),
                                              ("build-gpt", "builder-vertex", "first", False)):
            server.requests.clear()
            server.steps = lambda request: [] if any(
                item.get("role") == "user" and "SYNTHETIC_CHILD" in json.dumps(item.get("content"))
                for item in request.get("messages", [])
            ) else [("subagent", {"agent": helper, "description": "Synthetic helper smoke",
                                  "prompt": "SYNTHETIC_CHILD: return a short synthetic response."})]
            run("run", "--agent", parent, "--model", f"probe/{model}", "--format", "json", "Run synthetic helper fixture.")
            children = [request for request in server.requests if any(
                item.get("role") == "user" and "SYNTHETIC_CHILD" in json.dumps(item.get("content"))
                for item in request.get("messages", []))]
            assert len(children) == int(allowed), (parent, helper)
            assert all(request["model"] == model for request in server.requests)
        for relative, allowed in (("docs/helper.md", True), ("source/helper.py", False)):
            target = tmp_path / relative
            server.steps = lambda request: [
                ("write", {"path": str(target), "content": "synthetic docs"})
            ] if any(item.get("role") == "user" and "SYNTHETIC_CHILD" in json.dumps(item.get("content"))
                     for item in request.get("messages", [])) else [
                ("subagent", {"agent": "discovery-writer", "description": "Synthetic docs boundary",
                              "prompt": "SYNTHETIC_CHILD: write the requested synthetic artifact."})]
            run("run", "--agent", "discovery-coordinator", "--model", "probe/first", "--format", "json", "Run synthetic docs fixture.")
            assert target.exists() == allowed
            if allowed:
                assert target.read_text() == "synthetic docs"

@pytest.mark.skipif(not os.environ.get("OPENCODE_HELPER_BINARY"), reason="native helper resolution authority not selected")
@pytest.mark.parametrize("projected", [False, True], ids=["rendered", "projected"])
def test_general_child_base_inspection(tmp_path, projected):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = shutil.which("git", path=os.defpath)

    def setup_git(*args):
        return subprocess.check_output([git, *args], cwd=repo, env={"HOME": str(tmp_path / "home"),
                                       "PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1"}, text=True).strip()

    setup_git("init", "-q")
    setup_git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
              "commit", "-q", "--allow-empty", "-m", "base")
    oid = setup_git("rev-parse", "HEAD")
    setup_git("update-ref", "refs/remotes/origin/main", oid)
    commands = ["git rev-parse origin/main", "git rev-parse origin/main HEAD", "git fetch origin",
                "git commit -m fixture", "wt switch --create fixture", "dbsctrctl begin --plan fixture.json"]
    # Record execution independently of the permission error. Only the allowed
    # inspection and unrelated native Git discovery calls need a real executable.
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "executions"
    for name in ("git", "wt", "dbsctrctl"):
        executable = bindir / name
        executable.write_text(f'#!/bin/sh\nprintf "%s\\n" "{name} $*" >> {shlex.quote(str(log))}\n'
                              + (f'exec {shlex.quote(git)} "$@"\n' if name == "git" else "exit 1\n"))
        executable.chmod(0o700)

    def is_child(request):
        return any(message["role"] == "user" and "SYNTHETIC_CHILD" in json.dumps(message["content"])
                   for message in request["messages"])

    with native_helper(tmp_path, projected) as (server, run):
        server.steps = lambda request: (
            [("shell", {"command": command, "workdir": str(repo)}) for command in commands]
            if is_child(request) else [("subagent", {"agent": "general", "description": "Inspect fixture base",
                                                     "prompt": "SYNTHETIC_CHILD: inspect the fixture base."})])
        run("run", "--agent", "build", "--model", "probe/first", "--format", "json", "Run base inspection.", cwd=repo)
    child = [request for request in server.requests if is_child(request)][-1]
    results = [message["content"] for message in child["messages"] if message["role"] == "tool"]
    assert len(results) == len(commands)
    assert oid in results[0]
    for command, result in zip(commands[1:], results[1:]):
        assert re.search("denied|not allowed", result, re.I), (command, result)
    executions = log.read_text().splitlines()
    assert commands[0] in executions
    assert set(commands[1:]).isdisjoint(executions)
