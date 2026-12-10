"""Invoke the enrolled OpenCode idle presenter from the user timer and log only state transitions."""
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

LINE = re.compile(
    r'^observation=(?:idle|busy|unknown) '
    r'reason=(none|registration|peer|identity|deadline|response|location_changed|generation_changed|publication) '
    r'elapsed_ms=(\d{1,9}) locations=(\d{1,4})$'
)
SLOW_MS = 7_500
STATES = {'ok', 'slow', 'unavailable'}


def next_observer_state(previous: str, failed: bool, stderr: str) -> tuple[str, str | None]:
    """Match private_dot_config/dotfiles-ai/opencode-idle-hold/diagnostics.ts."""
    lines = (stderr or '').strip().splitlines()
    match = LINE.match(lines[-1]) if lines else None
    fields = f'elapsed_ms={match[2]}, locations={match[3]}' if match else None
    state = 'unavailable' if failed else 'slow' if match and int(match[2]) > SLOW_MS else 'ok'
    if state == previous:
        return state, None
    if state == 'unavailable':
        reason = match[1] if match else 'unreported'
        suffix = f', {fields}' if fields else ''
        return state, f'OpenCode idle hold unavailable (reason={reason}{suffix})'
    if state == 'slow':
        assert match is not None
        return state, f'OpenCode idle observation slow (elapsed_ms={match[2]} of 15000, locations={match[3]})'
    return state, f'OpenCode idle hold restored ({fields})' if fields else 'OpenCode idle hold restored'


def private_dir(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not (info.st_mode & 0o077)


def load_previous(record: Path) -> str:
    try:
        with os.fdopen(os.open(record, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_size > 64):
                return 'ok'
            value = json.loads(stream.read(65)).get('state')
    except (OSError, ValueError, TypeError, AttributeError):
        return 'ok'
    return value if value in STATES else 'ok'


def save_state(state_dir: Path, state: str) -> None:
    fd, temp = tempfile.mkstemp(dir=state_dir)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump({'state': state}, stream)
        os.replace(temp, state_dir / 'observer-state.json')
    finally:
        Path(temp).unlink(missing_ok=True)


def main() -> int:
    env = os.environ
    values = [
        env.get('HOME', ''),
        env.get('DOTFILES_AI_IDLE_HOLD_STATE', ''),
        env.get('DOTFILES_AI_IDLE_HOLD_SPOOL', ''),
        env.get('DOTFILES_AI_IDLE_HOLD_REQUESTS', ''),
        env.get('DOTFILES_AI_IDLE_HOLD_REGISTRATION', ''),
    ]
    if env.get('DOTFILES_AI_IDLE_HOLD_ENABLED') != '1' or not all(v and os.path.isabs(v) for v in values):
        return 0
    home, state, spool, requests, registration = values
    presenter = Path(home) / '.local/share/dotfiles-ai/remote-agent-hold.py'
    try:
        completed = subprocess.run(
            ['/usr/bin/python3', '-I', str(presenter),
             '--state', state, '--spool', spool, '--requests', requests, '--registration', registration],
            capture_output=True, text=True, timeout=18, check=False,
        )
        failed, stderr = completed.returncode != 0, completed.stderr
    except subprocess.TimeoutExpired as error:
        raw = error.stderr
        failed, stderr = True, raw.decode(errors='replace') if isinstance(raw, bytes) else (raw or '')
    except OSError:
        failed, stderr = True, ''

    state_dir = Path(state)
    if not private_dir(state_dir):
        _, message = next_observer_state('ok', True, stderr)
        if message:
            print(message, file=sys.stderr)
        return 0

    lock_fd = os.open(state_dir / 'observer-state.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        previous = load_previous(state_dir / 'observer-state.json')
        current, message = next_observer_state(previous, failed, stderr)
        if current != previous:
            save_state(state_dir, current)
        if message:
            print(message, file=sys.stderr)
    finally:
        os.close(lock_fd)
    return 0


if __name__ == '__main__':
    sys.exit(main())
