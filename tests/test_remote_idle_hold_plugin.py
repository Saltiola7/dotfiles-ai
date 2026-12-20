"""Plugin transition tests; run where the full suite installs bun, not the UBI smoke lane."""
import json
import os
import shutil
import subprocess

from test_remote_personalisation import ROOT


def test_plugin_logs_bounded_observer_transitions_without_raw_output():
    bun = shutil.which('bun')
    assert bun is not None
    module = ROOT / 'private_dot_config/dotfiles-ai/opencode-idle-hold/diagnostics.ts'

    def line(outcome, reason, elapsed, locations):
        return f'observation={outcome} reason={reason} elapsed_ms={elapsed} locations={locations}\n'

    steps = [
        (False, line('idle', 'none', 812, 9)),
        (True, line('unknown', 'deadline', 15012, 9)),
        (True, line('unknown', 'deadline', 15020, 9)),
        (False, line('idle', 'none', 8100, 9)),
        (False, line('busy', 'none', 900, 9)),
        (True, 'Traceback: /home/fixture/private ' + line('unknown', 'peer', 3, 0)),
        (False, 'fixture-unparsed-output\n'),
    ]
    script = (f'import {{nextObserverState}} from {json.dumps(str(module))};\n'
              'let state = "ok"; const messages = [];\n'
              f'for (const [failed, stderr] of {json.dumps(steps)}) {{\n'
              '  const [next, message] = nextObserverState(state, failed, stderr);\n'
              '  state = next; messages.push(message ?? null);\n'
              '}\nconsole.log(JSON.stringify(messages));')
    result = subprocess.run([bun, '-e', script], text=True, capture_output=True, check=True)
    assert json.loads(result.stdout) == [
        None,
        'OpenCode idle hold unavailable (reason=deadline, elapsed_ms=15012, locations=9)',
        None,
        'OpenCode idle observation slow (elapsed_ms=8100 of 15000, locations=9)',
        'OpenCode idle hold restored (elapsed_ms=900, locations=9)',
        'OpenCode idle hold unavailable (reason=unreported)',
        'OpenCode idle hold restored',
    ]


def test_plugin_location_eviction_keeps_process_coordination_alive(tmp_path):
    bun = shutil.which('bun')
    assert bun is not None
    entry = ROOT / 'private_dot_config/dotfiles-ai/opencode-idle-hold/index.ts'
    share = tmp_path / '.local/share/dotfiles-ai'
    share.mkdir(parents=True)
    log = tmp_path / 'samples'
    presenter = share / 'remote-agent-hold.py'
    presenter.write_text(
        'import pathlib, sys\n'
        f'p = pathlib.Path({str(log)!r})\n'
        'p.write_text(p.read_text() + "1" if p.exists() else "1")\n'
        'sys.stderr.write("observation=idle reason=none elapsed_ms=12 locations=0\\n")\n'
    )
    script = f"""
import {{ mock }} from "bun:test";
mock.module("@opencode/plugin", () => ({{ Plugin: {{ define: x => x }} }}));
const mod = await import({json.dumps(str(entry))});
const signals = [];
function makeCtx() {{
  return {{
    event: {{
      async *subscribe({{ signal }}) {{
        signals.push(signal);
        await new Promise((resolve) => signal.addEventListener("abort", resolve, {{ once: true }}));
      }},
    }},
  }};
}}
const stop1 = mod.default.setup(makeCtx());
const stop2 = mod.default.setup(makeCtx());
await Bun.sleep(60);
stop1();
stop2();
await Bun.sleep(30);
const key = Symbol.for("dotfiles-ai.opencode-idle-hold");
const retainedAfterEviction = Boolean(globalThis[key]);
const abortedAllLocations = signals.length === 2 && signals.every((s) => s.aborted);
const stop3 = mod.default.setup(makeCtx());
globalThis[key]?.sample();
await Bun.sleep(80);
stop3();
console.log(JSON.stringify({{ retainedAfterEviction, abortedAllLocations }}));
"""
    env = {
        **os.environ,
        'HOME': str(tmp_path),
        'DOTFILES_AI_IDLE_HOLD_ENABLED': '1',
        'DOTFILES_AI_IDLE_HOLD_STATE': str(tmp_path / 'state'),
        'DOTFILES_AI_IDLE_HOLD_SPOOL': str(tmp_path / 'spool'),
        'DOTFILES_AI_IDLE_HOLD_REQUESTS': str(tmp_path / 'requests'),
        'DOTFILES_AI_IDLE_HOLD_REGISTRATION': str(tmp_path / 'service.json'),
    }
    result = subprocess.run([bun, '--no-install', '-e', script], env=env, text=True, capture_output=True, check=True)
    parsed = json.loads(result.stdout.strip())
    assert parsed == {'retainedAfterEviction': True, 'abortedAllLocations': True}
    assert len(log.read_text()) >= 2


def test_plugin_subscribes_to_prompt_lifecycle_events_and_samples(tmp_path):
    bun = shutil.which('bun')
    assert bun is not None
    entry = ROOT / 'private_dot_config/dotfiles-ai/opencode-idle-hold/index.ts'
    share = tmp_path / '.local/share/dotfiles-ai'
    share.mkdir(parents=True)
    log = tmp_path / 'samples'
    presenter = share / 'remote-agent-hold.py'
    presenter.write_text(
        'import pathlib, sys\n'
        f'p = pathlib.Path({str(log)!r})\n'
        'p.write_text(p.read_text() + "1" if p.exists() else "1")\n'
        'sys.stderr.write("observation=idle reason=none elapsed_ms=12 locations=0\\n")\n'
    )
    prompt_events = [
        'permission.asked',
        'permission.replied',
        'form.created',
        'form.replied',
        'form.cancelled',
    ]
    script = f"""
import {{ mock }} from "bun:test";
mock.module("@opencode/plugin", () => ({{ Plugin: {{ define: x => x }} }}));
const mod = await import({json.dumps(str(entry))});
let subscribed = [];
const events = {json.dumps(prompt_events)};
const ctx = {{
  event: {{
    async *subscribe({{ types, signal }}) {{
      subscribed = [...types];
      for (const type of events) {{
        if (signal.aborted) break;
        await Bun.sleep(40);
        yield {{ type }};
      }}
      await new Promise((resolve) => signal.addEventListener("abort", resolve, {{ once: true }}));
    }},
  }},
}};
const stop = mod.default.setup(ctx);
await Bun.sleep(350);
stop();
console.log(JSON.stringify({{ subscribed }}));
"""
    env = {
        **os.environ,
        'HOME': str(tmp_path),
        'DOTFILES_AI_IDLE_HOLD_ENABLED': '1',
        'DOTFILES_AI_IDLE_HOLD_STATE': str(tmp_path / 'state'),
        'DOTFILES_AI_IDLE_HOLD_SPOOL': str(tmp_path / 'spool'),
        'DOTFILES_AI_IDLE_HOLD_REQUESTS': str(tmp_path / 'requests'),
        'DOTFILES_AI_IDLE_HOLD_REGISTRATION': str(tmp_path / 'service.json'),
    }
    result = subprocess.run([bun, '--no-install', '-e', script], env=env, text=True, capture_output=True, check=True)
    parsed = json.loads(result.stdout.strip())
    for event_name in prompt_events:
        assert event_name in parsed['subscribed']
    assert len(log.read_text()) >= 3
