"""Plugin transition tests; run where the full suite installs bun, not the UBI smoke lane."""
import json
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
