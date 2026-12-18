"""Exercise stock config migration, shell scanning and permission evaluation.

OPENCODE_NATIVE_CORE selects the already installed @opencode/core package used
for qualification. No packages are installed. This tests native policy primitives,
not interactive approval UI, actor authentication or deployed configuration.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest
from test_opencode_control_plane import DATA, OC, ROOT, rendered_config


@pytest.mark.skipif(not os.environ.get("OPENCODE_NATIVE_CORE"), reason="native OpenCode core authority not selected")
@pytest.mark.parametrize("projected", [False, True])
def test_stock_permission_engine_respects_native_role_boundaries(tmp_path, projected):
    package = Path(os.environ["OPENCODE_NATIVE_CORE"]).resolve(strict=True)
    assert json.loads((package / "package.json").read_text())["version"] == "2.0.21"
    modules = {name: str(package / "dist" / path) for name, path in {
        "migration": "v1/config/migrate.js", "permission": "permission.js",
        "shell": "shell/parse.js", "markdown": "config/markdown.js",
    }.items()}
    effect = package.parent.parent / "effect/dist/index.js"
    cases = [
        ["general", "git rev-parse origin/main", ["allow"]],
        ["general", "git rev-parse origin/main HEAD", ["deny"]],
        ["general", "git fetch origin", ["deny"]],
        ["general", "git commit -m fixture", ["deny"]],
        ["general", "wt switch --create fixture", ["deny"]],
        ["general", "dbsctrctl begin --plan fixture.json", ["deny"]],
        ["build", "dbsctrctl begin --plan fixture.json", ["allow"]],
        ["plan", "dbsctrctl status --json", ["allow"]],
        ["plan", "dbsctrctl start --cycle-id fixture", ["deny"]],
        ["plan", "dbsctrctl record-evidence domain --authority fixture -- true", ["deny"]],
        ["plan", "dbsctr-rnd reserve", ["deny"]],
        ["plan", "wt list --format=json", ["allow"]],
        ["plan", "wt switch --create fixture", ["deny"]],
        ["build", "wt remove fixture", ["ask"]],
        ["build", "wt -C /tmp/fixture remove fixture", ["ask"]],
        ["build", "wt remove fixture --force", ["deny"]],
        ["build", "wt remove fixture --no-hooks", ["deny"]],
        ["build", "wt --config fixture.toml remove fixture", ["deny"]],
        ["build", "wt -C /tmp/fixture remove fixture --no-hooks", ["deny"]],
        ["plan", "wt list --config fixture.toml", ["deny"]],
        ["swarm", "wt list --config fixture.toml", ["deny"]],
        ["build", "agent-worktree --override-busy -- codex", ["deny"]],
        ["build", "dbsctrctl knowledge-export", ["deny"]],
        ["swarm", "dbsctrctl begin --plan fixture.json --preflight", ["deny"]],
        ["swarm", "dbsctrctl set-gate domain --result passed", ["deny"]],
        ["builder-openai", "dbsctrctl begin --plan fixture.json", ["deny"]],
        ["builder-vertex", "dbsctr-rnd reserve", ["deny"]],
        ["builder-openai", "dksctl export", ["deny"]],
        ["reviewer-openai", "dbsctrctl status", ["deny"]],
        ["plan", "dbsctrctl status --json; dbsctrctl start --cycle-id fixture", ["allow", "deny"]],
        ["build", "dbsctrctl draft-worker-batch build --grant fixture", ["ask"]],
        ["build", "dbsctrctl initiative-auto start --grant fixture", ["ask"]],
        ["build", "dbsctrctl initiative-auto resume --grant fixture", ["ask"]],
        ["build", "dbsctrctl initiative-auto status --grant fixture", ["allow"]],
        # The runtime matches the raw command text, so spacing between words must not skip the ask.
        ["build", "dbsctrctl initiative-auto  start --grant fixture", ["ask"]],
        ["build", "dbsctrctl session-relay\tsend --to ses_fixture --request r1 --purpose fixture", ["ask"]],
        ["build", "dbsctrctl  draft-worker-batch   build --grant fixture", ["ask"]],
        ["build-claude", "dbsctrctl initiative-auto\tresume --grant fixture", ["ask"]],
        # The opencode run ask, with the spacing variants, for each family the template rules reach.
        ["build", "opencode run --agent build", ["ask"]],
        ["build", "opencode  run --agent build", ["ask"]],
        ["build-claude", "opencode run --agent build", ["ask"]],
        # swarm answers as Plan does for every command Plan already has a case for.
        ["swarm", "dbsctrctl status --json", ["allow"]],
        ["swarm", "dbsctrctl session-relay search relay", ["allow"]],
        ["swarm", "dbsctrctl session-relay send --to ses_fixture --request r1 --purpose fixture", ["deny"]],
        ["swarm", "dbsctrctl start --cycle-id fixture", ["deny"]],
        ["swarm", "dbsctrctl draft-worker-batch build --grant fixture", ["deny"]],
        ["build", "dbsctrctl session-relay send --to ses_fixture --request r1 --purpose fixture", ["ask"]],
        ["build", "dbsctrctl session-relay search relay", ["allow"]],
        ["plan", "dbsctrctl session-relay search relay", ["allow"]],
        ["plan", "dbsctrctl session-relay task", ["allow"]],
        ["plan", "dbsctrctl session-relay status msg_fixture", ["allow"]],
        ["plan", "dbsctrctl session-relay preview", ["deny"]],
        ["plan", "dbsctrctl session-relay send --to ses_fixture --request r1 --purpose fixture", ["deny"]],
        ["plan", "dbsctrctl draft-worker-batch build --grant fixture", ["deny"]],
        ["plan", "dbsctrctl initiative-auto start --grant fixture", ["deny"]],
        ["plan", "dbsctrctl session-relay search relay && dbsctrctl start --cycle-id fixture", ["allow", "deny"]],
        ["general", "dbsctrctl session-relay search relay", ["deny"]],
        ["general", "dbsctrctl session-relay send --to ses_fixture", ["deny"]],
        ["build-rnd", "dbsctrctl draft-worker-batch build --grant fixture", ["ask"]],
        ["build-rnd", "dbsctrctl session-relay send --to ses_fixture --request r1 --purpose fixture", ["ask"]],
        ["build-gpt", "dbsctrctl initiative-auto start --grant fixture", ["ask"]],
        ["build-gpt", "dbsctrctl initiative-auto resume --grant fixture", ["ask"]],
        ["build-claude", "dbsctrctl initiative-auto start --grant fixture", ["ask"]],
        ["build-claude", "dbsctrctl session-relay send --to ses_fixture --request r1 --purpose fixture", ["ask"]],
        ["build-claude", "dbsctrctl session-relay search relay", ["allow"]],
        # A read allow starts at the command. A refused verb, a wrapper, an interpreter or a file
        # operation that carries the text of a read is not a read.
        ["swarm", 'FOO="dbsctrctl status" dbsctrctl session-relay send --to ses_fixture --request r1 --purpose fixture', ["deny"]],
        ["swarm", 'FOO="dbsctrctl status" dbsctrctl  start --cycle-id fixture', ["deny"]],
        ["swarm", "opencode run --agent build", ["deny"]],
        ["swarm", "opencode  run --agent build", ["deny"]],
        ["swarm", "swarm-home open", ["deny"]],
        ["plan", 'dbsctrctl session-relay send --to ses_fixture --request r1 --purpose fixture > "/tmp/dbsctrctl status"', ["deny"]],
        ["plan", 'bash -c "dbsctrctl status; make test"', ["deny"]],
        ["plan", 'rm -rf build "dbsctrctl status"', ["deny"]],
        ["plan", "python3 -B dot_local/bin/executable_dbsctrctl status --json", ["deny"]],
        ["plan", "wt -C /tmp/fixture list", ["deny"]],
        ["plan", "opencode run --agent build", ["ask"]],
        ["build-rnd", "opencode run --agent build", ["ask"]],
        ["build-gpt", "opencode run --agent build", ["ask"]],
        # The document edit and every other edit, under the same engine.
        ["swarm", "docs/specs/x.md", ["allow"], "edit"],
        ["swarm", "src/app.py", ["deny"], "edit"],
        ["plan", "docs/x.md", ["deny"], "edit"],
        # Build's allows start at the command too: a carried verb no longer skips the operator's ask.
        ["build", 'git push "dbsctrctl begin"', ["ask"]],
        ["build", 'rm -rf build "dbsctrctl start"', ["ask"]],
        ["build", "python3 -B dot_local/bin/executable_dbsctrctl begin --plan fixture.json", ["allow"]],
        ["build-gpt", 'git push "dbsctrctl begin"', ["ask"]],
        ["build-claude", 'git push "dbsctrctl begin"', ["ask"]],
        # Plan and swarm refuse every redirection: an allowed read must not write anywhere.
        ["plan", "dbsctrctl status > /tmp/out", ["deny"]],
        ["plan", "ls 2>/dev/null", ["deny"]],
        ["swarm", "dbsctrctl audit HEAD >> /tmp/out", ["deny"]],
        ["swarm", "dbsctrctl status < /tmp/in", ["deny"]],
        # The global scan allows stand beside the default allow, so a carrier takes its own verdict.
        ["build", 'git push --force origin main "/dbsctrctl review-history"', ["deny"]],
        ["build", 'git push origin main "/dbsctrctl review-history"', ["ask"]],
        ["build", 'rm -rf build "/dbsctrctl review-history"', ["ask"]],
        ["build", "dbsctrctl review-history", ["allow"]],
        ["build", "/home/tis/.local/bin/dbsctrctl incident-scan", ["allow"]],
        ["build", "timeout 5 wt list", ["ask"]],
        ["general", 'git push --force origin main "/dbsctrctl review-history"', ["deny"]],
        ["build", 'dbsctrctl knowledge-export "wt list"', ["deny"]],
        ["build", 'dksctl x "wt list"', ["deny"]],
        # A prefix before the command word takes the command's own verdict: assignments, wrapper
        # programs and chains of them, a copy inside bash -c, and a path-qualified command word.
        ["build", "FOO=1 git push --force origin main", ["deny"]],
        ["build", "nohup git push --force origin main", ["deny"]],
        ["build", "xargs git push --force origin main", ["deny"]],
        ["build", "FOO=1 nohup exec git commit --no-verify -m x", ["deny"]],
        ["build", 'bash -c "git push --force origin main"', ["deny"]],
        ["build", "/usr/bin/git push --force origin main", ["deny"]],
        ["build", "FOO=1 git commit -m x", ["ask"]],
        ["build", "nice git push origin main", ["ask"]],
        ["build", "nohup rm -rf build", ["ask"]],
        ["build", "timeout 5 rm -rf build", ["ask"]],
        ["build", "setsid rm -rf build", ["ask"]],
        # An allowed command keeps its verdict, plain or prefixed.
        ["build", "FOO=1 git status", ["allow"]],
        ["build", "FOO=1 dbsctrctl begin --plan fixture.json", ["allow"]],
        # The rm twin asks for two reads that carry its letters: accepted cost (D5).
        ["build", "git rm --cached x", ["ask"]],
        ["build", "echo confirm done", ["ask"]],
        # A quoted command word stays allowed in Build: stated residual (D3).
        ["build", '"git" push --force origin main', ["allow"]],
        # general and the builders: their own anchored refuses carry the twin after the rule.
        ["general", "FOO=1 git push --force origin main", ["deny"]],
        ["general", "FOO=1 rm -rf build", ["ask"]],
        ["general", "FOO=1 git rev-parse origin/main", ["deny"]],
        ["general", "FOO=1 git status", ["deny"]],
        ["general", "echo confirm done", ["ask"]],
        ["general", 'grep -rn "git push" docs/', ["deny"]],
        ["builder-openai", "FOO=1 git push --force origin main", ["deny"]],
        ["builder-openai", "nohup rm -rf build", ["allow"]],
        ["builder-openai", "FOO=1 chezmoi apply", ["deny"]],
        ["builder-openai", "nohup npm publish", ["deny"]],
        ["builder-vertex", "FOO=1 git commit -m x", ["deny"]],
        # Plan and swarm already ask or refuse whatever no rule matches; the twins change nothing there.
        ["plan", "FOO=1 git push --force origin main", ["ask"]],
        ["plan", "nohup rm -rf build", ["ask"]],
        ["swarm", "FOO=1 git push --force origin main", ["ask"]],
    ]
    config = rendered_config()
    if projected:
        target = tmp_path / ".config/opencode/opencode.json"
        target.parent.mkdir(parents=True)
        target.write_text("{}\n")
        applied = subprocess.run(["chezmoi", "-S", str(ROOT), "-D", str(tmp_path),
                        "--config", "/dev/null", "--config-format", "toml",
                        "--override-data", json.dumps(DATA), "--cache", str(tmp_path / "cache"),
                        "--persistent-state", str(tmp_path / "state"), "apply", str(target)],
                       capture_output=True, text=True, timeout=30)
        assert applied.returncode == 0, applied.stderr
        config = json.loads(target.read_text())
    payload = {"config": config, "cases": cases,
               "agents": {path.stem: path.read_text() for path in (OC / "agents").glob("*.md")}}
    script = f'''
import {{ConfigMigrateV1}} from {json.dumps(modules['migration'])};
import {{Permission}} from {json.dumps(modules['permission'])};
import {{ShellParse}} from {json.dumps(modules['shell'])};
import {{ConfigMarkdown}} from {json.dumps(modules['markdown'])};
import {{Effect}} from {json.dumps(str(effect))};
import assert from "node:assert/strict";
const input=await new Response(Bun.stdin.stream()).json();
const config=ConfigMigrateV1.migrate(input.config);
const agents={{...config.agents}};
for (const [id, text] of Object.entries(input.agents)) {{
  const markdown=ConfigMarkdown.parseOption(text);
  assert(markdown);
  agents[id]=ConfigMigrateV1.migrateAgent({{...markdown.data,prompt:markdown.content}});
}}
for (const [id, command, expected, action="shell"] of input.cases) {{
  assert(agents[id]);
  const parsed = action === "edit" ? {{commands: [{{resource: command}}]}}
    : await Effect.runPromise(ShellParse.scan(command,"/bin/bash",process.cwd()));
  const actual=parsed.commands.map(item=>Permission.evaluate(action,item.resource,
    config.permissions ?? [],agents[id].permissions ?? []).effect);
  assert.deepEqual(actual,expected,`native policy case: ${{id}} / ${{command}}`);
}}
console.log(JSON.stringify({{cases:input.cases.length,core:"2.0.21"}}));
'''
    environment = {"PATH": os.defpath, "HOME": str(tmp_path), "OPENCODE_TEST_HOME": str(tmp_path),
                   "XDG_CONFIG_HOME": str(tmp_path / "config"), "XDG_DATA_HOME": str(tmp_path / "data"),
                   "XDG_STATE_HOME": str(tmp_path / "state"), "XDG_CACHE_HOME": str(tmp_path / "cache")}
    result = subprocess.run([shutil.which("bun"), "-e", script], input=json.dumps(payload),
                            cwd=tmp_path, env=environment, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"cases": len(cases), "core": "2.0.21"}
