#!/usr/bin/env python3
"""Credential-free F01 fixture only; never print native output or registration."""
import importlib.util
from contextlib import contextmanager, ExitStack
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import pty
import re
import runpy
import shlex
import select
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import termios
from threading import Event, Thread
import time
from urllib.parse import urlencode, urlsplit


HOME = Path('/home/fixture')
SOURCE = HOME / '.local/share/chezmoi-dotfiles-ai'
CONFIG = HOME / '.config/dotfiles-ai/chezmoi.toml'
NATIVE = HOME / '.opencode/bin/opencode'
WRAPPER = HOME / '.local/bin/opencode'
UNIT = 'opencode-shared.service'
WATCH_UNIT = 'opencode-client-watchdog.service'
TIMER_UNIT = 'opencode-idle-hold.timer'
PLUGIN = HOME / '.config/dotfiles-ai/opencode-idle-hold'
FIXTURE_HOLD = HOME / 'fixture-hold'
PREVIOUS = '2.6.5'
PREVIOUS_ASSETS = {
    'x86_64': ('x64', 'cf5c94301005eb2691aa526a1fb5f2295ad87cea960b8c10af1efa3e0857c668'),
    'aarch64': ('arm64', '4e0eff937a94ea45a354ad91b8de361893e339b6dd8ee75551f2f4ced71bcb00'),
}


class QualificationFailure(RuntimeError):
    def __init__(self, status, operation='tool'):
        self.status = status if 0 < status < 256 else 1
        self.operation = operation if operation in {'git', 'chezmoi', 'opencode', 'systemctl'} else 'tool'


class InvariantFailure(RuntimeError):
    """Only source-literal fixture invariant labels, never native output."""
    def __init__(self, reason):
        self.reason = reason


def failure_reason(error):
    if isinstance(error, QualificationFailure):
        return f'native-{error.operation}-exit-{error.status}'
    if isinstance(error, InvariantFailure):
        return error.reason
    if isinstance(error, OSError):
        return f'native-filesystem-errno-{error.errno}' if type(error.errno) is int else 'native-filesystem-error'
    return 'native-state-unavailable; output suppressed'


def require(condition, message):
    if not condition:
        raise InvariantFailure(message)


def run(*args, timeout=10, env=None):
    # Captured output is intentionally never included in exceptions/diagnostics.
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                            env=env, cwd=HOME)
    if result.returncode:
        raise QualificationFailure(result.returncode if result.returncode > 0
                                   else 128 - result.returncode, Path(args[0]).name)
    return result.stdout.strip()


def systemctl(*args):
    return run('systemctl', '--user', *args)


def apply():
    run(str(HOME / '.local/bin/chezmoi'), '-c', str(CONFIG), '-S', str(SOURCE),
        'apply', timeout=180)
    require(not run('git', '-C', str(SOURCE), 'status', '--porcelain'),
            'fixture source generation changed')


def install_previous():
    arch, sha256 = PREVIOUS_ASSETS[platform.machine()]
    with tempfile.TemporaryDirectory(dir=HOME) as scratch:
        archive = Path(scratch) / 'opencode.tar.gz'
        run('curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL',
            '--retry', '2', '--max-time', '90', '-o', str(archive),
            f'https://github.com/anomalyco/opencode/releases/download/v{PREVIOUS}/opencode-linux-{arch}.tar.gz',
            timeout=100)
        with archive.open('rb') as stream:
            require(hashlib.file_digest(stream, 'sha256').hexdigest() == sha256,
                    'previous native fixture checksum mismatch')
        with tarfile.open(archive) as tar:
            member = tar.getmember('opencode')
            require(member.isfile(), 'previous native fixture is not a regular file')
            NATIVE.parent.mkdir(parents=True, mode=0o700)
            tar.extract(member, NATIVE.parent, filter='data')
        require(run(str(NATIVE), '--version') == f'opencode v{PREVIOUS}',
                'previous native fixture version mismatch')


def prepare(desktop=False):
    require(not (SOURCE / '.git').exists(), 'fixture already initialized')
    if desktop:
        dropin = SOURCE / 'private_dot_config/systemd/user/opencode-shared.service.d/desktop.conf'
        dropin.parent.mkdir()
        dropin.write_bytes(Path('/opt/f01/desktop.conf').read_bytes())
    # Only the allowlisted public source is committed, once, in this disposable HOME.
    run('git', '-C', str(SOURCE), 'init', '--initial-branch=fixture')
    run('git', '-C', str(SOURCE), 'add', '.')
    run('git', '-C', str(SOURCE), '-c', 'user.name=F01 fixture',
        '-c', 'user.email=f01@example.invalid', '-c', 'commit.gpgsign=false',
        'commit', '-m', 'Public disposable F01 source')
    run('git', '-C', str(SOURCE), 'remote', 'add', 'origin',
        'https://github.com/Saltiola7/dotfiles-ai.git')
    run('git', '-C', str(SOURCE), 'checkout', '--detach')
    CONFIG.parent.mkdir(parents=True, mode=0o700)
    # The public RHEL installer's checksum-verified chezmoi download only. No stubs.
    spec = importlib.util.spec_from_file_location('rhel_install', '/opt/f01/rhel.py')
    if spec is None or spec.loader is None:
        raise InvariantFailure('installer loader unavailable')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    print('F01: prepare example-config', flush=True)
    example = (SOURCE / 'config.remote-user.example.toml').read_text().replace('/home/you', str(HOME))
    if desktop:
        example = example.replace('[data.dotfiles_ai.remote_user_environment]\nenabled = true',
                                  '[data.dotfiles_ai.linux_workstation]\nenabled = true')
        example += '\n[data.chezmoi.osRelease]\nid = "omarchy"\n'
    else:
        example = example.replace('idle_hold = false', 'idle_hold = true')
    CONFIG.write_text(example)
    CONFIG.chmod(0o600)
    print('F01: prepare install-chezmoi', flush=True)
    if desktop and platform.machine() == 'aarch64':
        settings = module.__dict__
        settings['CHEZMOI_URL'] = settings['CHEZMOI_URL'].replace('linux_amd64', 'linux_arm64')
        settings['CHEZMOI_SHA256'] = '560fb76182a3da7db7d445953cfa82fefbdc59284c8c673bb22363db9122ee4e'
    module.install_chezmoi(HOME)
    install_previous()
    # Only the idle plugin is enabled. No provider credentials or real requests.
    config_dir = HOME / '.config/opencode'
    print('F01: prepare isolated native config', flush=True)
    config_dir.mkdir(mode=0o700, exist_ok=True)
    (config_dir / 'opencode.json').write_text(json.dumps(
        {} if desktop else {'plugins': [{'package': str(PLUGIN)}]}))
    for name in ('state', 'spool', 'requests'):
        (FIXTURE_HOLD / name).mkdir(parents=True, mode=0o700)
    environment = CONFIG.parent / 'opencode-shared.env'
    environment.write_text(
        'OPENCODE_DISABLE_MODELS_FETCH=true\n'
        'HTTP_PROXY=http://127.0.0.1:9\nHTTPS_PROXY=http://127.0.0.1:9\nNO_PROXY=127.0.0.1,localhost\n'
        'DOTFILES_AI_IDLE_HOLD_ENABLED=1\n'
        'DOTFILES_AI_IDLE_OBSERVATION_V1=1\n'
        f'DOTFILES_AI_IDLE_HOLD_STATE={FIXTURE_HOLD / "state"}\n'
        f'DOTFILES_AI_IDLE_HOLD_SPOOL={FIXTURE_HOLD / "spool"}\n'
        f'DOTFILES_AI_IDLE_HOLD_REQUESTS={FIXTURE_HOLD / "requests"}\n'
        f'DOTFILES_AI_IDLE_HOLD_REGISTRATION={HOME / ".local/state/opencode/service.json"}\n'
    )
    environment.chmod(0o600)
    print('F01: prepare apply', flush=True)
    if desktop:
        unit_dir = HOME / '.config/systemd/user'
        (unit_dir / 'opencode-shared.service.d').mkdir(parents=True)
        targets = [WRAPPER, HOME / '.local/bin/opencode-upgrade',
                   unit_dir / UNIT, unit_dir / 'opencode-shared.service.d/desktop.conf',
                   HOME / '.local/share/dotfiles-ai']
        run(str(HOME / '.local/bin/chezmoi'), '-c', str(CONFIG), '-S', str(SOURCE),
            'apply', '--exclude=scripts', *(str(target) for target in targets), timeout=180)
        systemctl('set-environment', 'OPENCODE_DISABLE_MODELS_FETCH=true',
                  'HTTP_PROXY=http://127.0.0.1:9', 'HTTPS_PROXY=http://127.0.0.1:9',
                  'NO_PROXY=127.0.0.1,localhost')
        systemctl('daemon-reload')
        systemctl('enable', '--now', UNIT)
    else:
        apply()  # The managed hook alone may start the initial service.
    _, server = ready()
    (HOME / 'fixture-boot-port').write_text(str(urlsplit(server).port))
    require(systemctl('is-enabled', UNIT) == 'enabled', 'unit not enabled')
    require((HOME / '.config/systemd/user/default.target.wants' / UNIT).is_symlink(),
            'unit not enabled under default.target')
    # A fresh /run is the restart witness; written by root-side prepare.


def owner(pid):
    proc = Path(f'/proc/{pid}')
    require(pid > 1 and proc.stat().st_uid == os.getuid(), 'service PID not fixture-owned')
    require((proc / 'exe').resolve() == NATIVE, 'service PID is not managed native binary')
    require(UNIT in (proc / 'cgroup').read_text(), 'service PID outside systemd unit')


def listening(pid, port):
    sockets = set()
    for fd in Path(f'/proc/{pid}/fd').iterdir():
        try:
            target = os.readlink(fd)
        except FileNotFoundError:
            continue
        if target.startswith('socket:['):
            sockets.add(target[8:-1])
    found = False
    for table in ('tcp', 'tcp6'):
        for row in Path(f'/proc/net/{table}').read_text().splitlines()[1:]:
            fields = row.split()
            if fields[3] != '0A' or fields[9] not in sockets:
                continue
            address, raw_port = fields[1].split(':')
            require(address in {'0100007F', '00000000000000000000000001000000'},
                    'service has a non-loopback TCP listener')
            found |= int(raw_port, 16) == port
    require(found, 'registered service port not owned/listening')


def connected(pid, port):
    sockets = set()
    for fd in Path(f'/proc/{pid}/fd').iterdir():
        try:
            target = os.readlink(fd)
        except FileNotFoundError:
            continue
        if target.startswith('socket:['):
            sockets.add(target[8:-1])
    for table in ('tcp', 'tcp6'):
        for row in Path(f'/proc/net/{table}').read_text().splitlines()[1:]:
            fields = row.split()
            if fields[3] == '01' and fields[9] in sockets:
                address, raw_port = fields[2].split(':')
                if (address in {'0100007F', '00000000000000000000000001000000'}
                        and int(raw_port, 16) == port):
                    return True
    return False


def service_environment(pid, server):
    registration = HOME / '.local/state/opencode/service.json'
    with os.fdopen(os.open(registration, os.O_RDONLY | os.O_NOFOLLOW)) as stream:
        metadata = os.fstat(stream.fileno())
        require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.getuid()
                and not metadata.st_mode & 0o077 and metadata.st_size <= 65536,
                'unsafe service registration')
        service = json.load(stream)
    require(service.get('pid') == pid and service.get('url') == server
            and isinstance(service.get('password'), str) and service['password'],
            'service registration mismatch')
    return dict(os.environ, OPENCODE_PASSWORD=service['password'])


def inspect():
    require(systemctl('is-active', UNIT) == 'active', 'service not active')
    pid = int(systemctl('show', UNIT, '-p', 'MainPID', '--value'))
    owner(pid)
    server = run(str(WRAPPER), 'service', 'status', timeout=5)
    endpoint = urlsplit(server)
    require(endpoint.scheme == 'http' and endpoint.hostname == '127.0.0.1'
            and endpoint.port and not endpoint.username and not endpoint.password,
            'invalid service endpoint')
    environment = service_environment(pid, server)
    info = json.loads(run(str(NATIVE), 'api', '--server', server, 'get', '/api/info',
                          env=environment, timeout=5))
    version = run(str(NATIVE), '--version').removeprefix('opencode v')
    require(info.get('version') == version and info.get('pid') == pid,
            'explicit authenticated API identity mismatch')
    listening(pid, endpoint.port)
    return pid, server


def ready(previous=None):
    deadline = time.monotonic() + 60
    reason = 'service not observed'
    while time.monotonic() < deadline:
        try:
            pid, server = inspect()
            if pid != previous:
                return pid, server
        except (QualificationFailure, InvariantFailure) as error:
            reason = failure_reason(error)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            reason = 'native-state-unavailable; output suppressed'
        time.sleep(1)
    raise InvariantFailure('bounded readiness: ' + reason)


def fixture_session(pid, server, session_id=None):
    args = ('get', f'/api/session/{session_id}') if session_id else (
        'post', '/api/session', '--data', '{"title":"Disposable service restart fixture"}',
    )
    response = json.loads(run(str(NATIVE), 'api', '--server', server, *args, timeout=5,
                              env=service_environment(pid, server)))
    saved_id = response.get('data', response).get('id')
    require(isinstance(saved_id, str) and saved_id.startswith('ses'), 'fixture session unavailable')
    require(session_id is None or saved_id == session_id, 'fixture session identity changed')
    return saved_id


def idle_record(request, pid, earliest=0):
    """Consumer-side oracle using the known fixture service, never its registration secret."""
    try:
        line = request.read_bytes()
    except FileNotFoundError:
        return False
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    ticks = Path(f'/proc/{pid}/stat').read_bytes().rpartition(b')')[2].split()[19].decode()
    tag = hashlib.sha256('\0'.join(('opencode-idle-v1', boot, str(os.getuid()), str(pid), ticks)).encode()).hexdigest()[:32]
    parts = line.split()
    if len(parts) != 3 or not parts[2].isdigit() or len(parts[2]) > 16:
        return False
    observed = int(parts[2])
    now = time.monotonic_ns() // 1_000_000
    return (line == f'idle-v1 {tag} {observed}\n'.encode()
            and max(earliest, now - 90_000) <= observed <= now)


def numeric_hold(request):
    try:
        value = request.read_bytes().strip()
    except FileNotFoundError:
        return 0
    return int(value) if value.isdigit() else 0


def verify_quiet_shell_hold(pid, server):
    env = service_environment(pid, server)
    api = (str(NATIVE), 'api', '--server', server)
    presenter = runpy.run_path(str(HOME / '.local/share/dotfiles-ai/remote-agent-hold.py'))
    refresh = presenter['refresh_activity']

    def query_path(route, query):
        return route + ('?' + urlencode(query) if query else '')

    def sample(state, spool, request, now):
        read = presenter['runtime_reader'](HOME / '.local/state/opencode/service.json')
        return refresh(state, spool, request, read, now)

    with tempfile.TemporaryDirectory(dir=HOME) as root:
        work = Path(root)
        state, spool, requests, location = (work / name for name in (
            'state', 'spool', 'requests', 'second location',
        ))
        for path in (state, spool, requests, location):
            path.mkdir(mode=0o700)
        request = requests / str(os.getuid())
        now = 100_000
        require(sample(state, spool, request, now) == 'idle', 'parked runtime not idle')
        live_fixture_request = FIXTURE_HOLD / 'requests' / str(os.getuid())
        scope = {'location[directory]': str(location)}
        run(*api, 'get', query_path('/api/config', scope), timeout=5, env=env)
        deadline = time.monotonic() + 16
        while not idle_record(live_fixture_request, pid) and time.monotonic() < deadline:
            time.sleep(0.1)
        require(idle_record(live_fixture_request, pid), 'parked plugin lacked current service idle proof')
        response = json.loads(run(*api, 'post', '/api/session', '--data', json.dumps({
            'title': 'Quiet shell fixture', 'location': {'directory': str(location)},
        }), timeout=5, env=env))
        session = response.get('data', response)
        require(session.get('location') == {'directory': str(location)}, 'wrong fixture shell location')
        session_id = session.get('id')
        require(isinstance(session_id, str) and session_id.startswith('ses'), 'fixture session unavailable')
        release = work / 'release-shell'
        wait = f'while [ ! -e {shlex.quote(str(release))} ]; do sleep 0.1; done'
        with subprocess.Popen(
            (*api, 'post', f'/api/session/{session_id}/shell', '--data', json.dumps({'command': wait})),
            cwd=HOME, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as command:
            try:
                deadline = time.monotonic() + 15
                while not numeric_hold(live_fixture_request) and command.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.2)
                require(live_fixture_request.is_file(), 'native shell event did not renew fixture hold')
                expiry = int(live_fixture_request.read_text())
                require(0 < expiry - time.time() <= 600, 'plugin hold expiry is not bounded')
                default = json.loads(run(*api, 'get', '/api/shell', timeout=5, env=env))
                other = json.loads(run(*api, 'get', query_path('/api/shell', scope), timeout=5, env=env))
                require(not any(s['status'] == 'running' for s in default['data'])
                        and any(s['status'] == 'running' for s in other['data']),
                        'shell isolation was not observed')
                release.touch()
                require(command.wait(timeout=25) == 0, 'fixture shell did not settle')
            finally:
                release.touch(exist_ok=True)
                if command.poll() is None:
                    command.terminate()
        require(sample(state, spool, request, now + 1) == 'idle', 'settled fixture not idle')
        require(not request.exists(), 'idle observation renewed hold')


def verify_provider_wait_hold(pid, server):
    env = service_environment(pid, server)
    api = (str(NATIVE), 'api', '--server', server)
    waiting, finish = Event(), Event()

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, format: str, *_args: object) -> None:
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length']))
            waiting.set()
            finish.wait(timeout=95)
            # Fail the synthetic request without streaming a token or calling any real provider.
            self.send_response(400)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"error":{"type":"invalid_request_error","message":"fixture finished"}}')

    with ThreadingHTTPServer(('127.0.0.1', 0), Provider) as provider, tempfile.TemporaryDirectory(dir=HOME) as root:
        thread = Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        try:
            location = Path(root)
            base = f'http://127.0.0.1:{provider.server_port}/v1'
            # A fresh install need not have a hosted model catalog. Declare the
            # fixture's only provider, model and transport in this workspace.
            (location / 'opencode.json').write_text(json.dumps({
                'enabled_providers': ['fixture'], 'model': 'fixture/mock', 'small_model': 'fixture/mock',
                'provider': {'fixture': {
                    'npm': '@ai-sdk/openai-compatible',
                    'options': {'baseURL': base, 'apiKey': 'fixture-only'},
                    'models': {'mock': {'limit': {'context': 32000, 'output': 1000}}},
                }},
            }))
            scope = '?' + urlencode({'location[directory]': str(location)})
            sources = json.loads(run(*api, 'get', '/api/config' + scope, timeout=5, env=env))
            require(any(source.get('path') == str(location / 'opencode.json') and
                        source.get('info', {}).get('providers', {}).get('fixture', {}).get('settings', {}).get('baseURL') == base
                        for source in sources), 'mock provider routing not loaded in second workspace')
            response = json.loads(run(*api, 'post', '/api/session', '--data', json.dumps({
                'title': 'Quiet provider fixture', 'location': {'directory': str(location)},
                'model': {'providerID': 'fixture', 'id': 'mock'},
            }), timeout=5, env=env))
            session = response.get('data', response)
            require(session.get('location') == {'directory': str(location)}, 'wrong fixture provider location')
            session_id = session.get('id')
            require(isinstance(session_id, str) and session_id.startswith('ses'), 'fixture session unavailable')
            request = FIXTURE_HOLD / 'requests' / str(os.getuid())
            active = json.loads(run(*api, 'get', '/api/session/active', timeout=5, env=env))
            require(not active['data'], 'provider fixture has unrelated active work')
            previous = request.stat().st_mtime_ns if request.exists() else 0

            def renewed():
                return numeric_hold(request) > time.time() and request.stat().st_mtime_ns != previous

            # Independent presenter slots and an injectable wall clock for expiry.
            # Only this reader loses its registration; the provider and plugin keep running.
            state, spool, slots = (location / name for name in ('sources', 'spool', 'requests'))
            for directory in (state, spool, slots):
                directory.mkdir(mode=0o700)
            slot = slots / str(os.getuid())
            registration = HOME / '.local/state/opencode/service.json'
            unavailable = location / 'no-registration'
            sample = runpy.run_path(str(HOME / '.local/share/dotfiles-ai/remote-agent-hold.py'))['sample_registered']
            wall = int(time.time())

            def observe(registry, epoch):
                return sample(state, spool, slot, registry, wall=lambda: epoch)

            with subprocess.Popen(
                (*api, 'post', f'/api/session/{session_id}/prompt', '--data',
                 '{"text":"Synthetic liveness fixture"}'),
                cwd=HOME, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ) as prompt:
                try:
                    require(waiting.wait(timeout=8), 'local fixture provider was not reached')
                    deadline = time.monotonic() + 6
                    while not renewed() and time.monotonic() < deadline:
                        time.sleep(0.1)
                    require(renewed(), 'no keep-awake hold during quiet provider wait')
                    first = int(request.read_text())
                    require(0 < first - time.time() <= 600, 'provider hold not bounded')
                    require(observe(registration, wall) == 'busy' and int(slot.read_bytes()) == wall + 600,
                            'independent provider wait not held')
                    require(observe(unavailable, wall + 599) == 'unknown' and int(slot.read_bytes()) == wall + 600,
                            'lost reader changed live provider deadline')
                    require(observe(unavailable, wall + 600) == 'unknown' and slot.read_bytes() == b'0\n',
                            'lost reader certified idle on hold expiry')
                    require(session_id in json.loads(run(*api, 'get', '/api/session/active', timeout=5, env=env))['data'],
                            'provider not running at injected expiry')
                    # Startup events can arrive in a burst. Stay silent across the
                    # minute heartbeat and require a genuinely later deadline.
                    deadline = time.monotonic() + 85
                    while int(request.read_text()) < first + 20 and time.monotonic() < deadline:
                        time.sleep(0.25)
                    expiry = int(request.read_text())
                    require(expiry >= first + 20 and 0 < expiry - time.time() <= 600,
                            'quiet provider wait did not renew its bounded hold')
                finally:
                    finish.set()
                    if prompt.poll() is None:
                        prompt.terminate()
            deadline = time.monotonic() + 15
            while session_id in json.loads(run(*api, 'get', '/api/session/active', timeout=5, env=env))['data']:
                require(time.monotonic() < deadline, 'provider fixture did not settle')
                time.sleep(0.1)
            start = time.monotonic_ns() // 1_000_000
            require(observe(registration, wall + 601) == 'idle' and idle_record(slot, pid, earliest=start),
                    'recovered observer did not certify the settled service')
        finally:
            finish.set()
            provider.shutdown()
            thread.join()


def verify_prompt_wait_idle(pid, server):
    """Prove prompt-blocked permission/form turns publish idle-v1 once sibling tools settle."""
    env = service_environment(pid, server)
    api = (str(NATIVE), 'api', '--server', server)
    presenter = runpy.run_path(str(HOME / '.local/share/dotfiles-ai/remote-agent-hold.py'))
    sample_registered = presenter['sample_registered']
    registration = HOME / '.local/state/opencode/service.json'

    with tempfile.TemporaryDirectory(dir=HOME) as root:
        work = Path(root)
        release = work / 'release'
        started = work / 'started'
        state, spool, slots = (work / name for name in ('state', 'spool', 'requests'))
        for directory in (state, spool, slots):
            directory.mkdir(mode=0o700)
        slot = slots / str(os.getuid())
        mode = {'kind': 'permission'}

        class PromptProvider(BaseHTTPRequestHandler):
            def log_message(self, format: str, *_args: object) -> None:
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                tools = [t.get('function', {}).get('name') for t in body.get('tools', [])]
                shell_tool = 'shell' if 'shell' in tools else 'bash'
                if mode['kind'] == 'permission':
                    cmd_allowed = (
                        f'touch {shlex.quote(str(started))}; '
                        f'while [ ! -e {shlex.quote(str(release))} ]; do sleep 0.1; done'
                    )
                    tool_calls = [
                        {'index': 0, 'id': 'call_allowed', 'type': 'function',
                         'function': {'name': shell_tool, 'arguments': json.dumps({
                             'command': cmd_allowed, 'description': 'fixture allowed',
                         })}},
                        {'index': 1, 'id': 'call_ask', 'type': 'function',
                         'function': {'name': shell_tool, 'arguments': json.dumps({
                             'command': 'echo fixture_ask_permission', 'description': 'fixture ask',
                         })}},
                    ]
                else:
                    tool_calls = [
                        {'index': 0, 'id': 'call_q', 'type': 'function',
                         'function': {'name': 'question', 'arguments': json.dumps({'questions': [{
                             'header': 'Fixture', 'question': 'Proceed?',
                             'options': [{'label': 'Yes', 'description': 'Continue'}],
                         }]})}},
                    ]
                chunks = [
                    {'id': 'chatcmpl-prompt', 'object': 'chat.completion.chunk', 'created': 1_700_000_000,
                     'model': 'mock', 'choices': [{'index': 0, 'delta': {
                         'role': 'assistant', 'tool_calls': tool_calls,
                     }, 'finish_reason': None}]},
                    {'id': 'chatcmpl-prompt', 'object': 'chat.completion.chunk', 'created': 1_700_000_000,
                     'model': 'mock', 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}]},
                ]
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                for chunk in chunks:
                    self.wfile.write(f'data: {json.dumps(chunk)}\n\n'.encode())
                self.wfile.write(b'data: [DONE]\n\n')
                self.wfile.flush()

        with ThreadingHTTPServer(('127.0.0.1', 0), PromptProvider) as provider:
            thread = Thread(target=provider.serve_forever, daemon=True)
            thread.start()
            try:
                base = f'http://127.0.0.1:{provider.server_port}/v1'
                (work / 'opencode.json').write_text(json.dumps({
                    'enabled_providers': ['fixture'], 'model': 'fixture/mock', 'small_model': 'fixture/mock',
                    'permission': {
                        'shell': {'*': 'allow', 'echo fixture_ask_permission': 'ask'},
                        'bash': {'*': 'allow', 'echo fixture_ask_permission': 'ask'},
                    },
                    'provider': {'fixture': {
                        'npm': '@ai-sdk/openai-compatible',
                        'options': {'baseURL': base, 'apiKey': 'fixture-only'},
                        'models': {'mock': {'limit': {'context': 32000, 'output': 1000}}},
                    }},
                }))
                wall = int(time.time())

                # Phase 1: parallel running shell + permission ask stays busy; sole permission ask turns idle.
                resp = json.loads(run(*api, 'post', '/api/session', '--data', json.dumps({
                    'title': 'Prompt permission fixture', 'location': {'directory': str(work)},
                    'model': {'providerID': 'fixture', 'id': 'mock'},
                }), timeout=5, env=env))
                perm_sid = resp.get('data', resp).get('id')
                require(isinstance(perm_sid, str) and perm_sid.startswith('ses_'), 'permission fixture session unavailable')
                with subprocess.Popen(
                    (*api, 'post', f'/api/session/{perm_sid}/prompt', '--data', '{"text":"run parallel tools"}'),
                    cwd=HOME, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                ) as prompt:
                    try:
                        deadline = time.monotonic() + 15
                        perms = []
                        while time.monotonic() < deadline:
                            perms = json.loads(run(*api, 'get', f'/api/session/{perm_sid}/permission',
                                                   timeout=5, env=env)).get('data', [])
                            if started.exists() and perms:
                                break
                            time.sleep(0.2)
                        require(started.exists() and bool(perms), 'parallel shell + permission ask did not appear')
                        require(
                            sample_registered(state, spool, slot, registration, wall=lambda: wall) == 'busy'
                            and int(slot.read_bytes()) == wall + 600,
                            'parallel running shell alongside permission ask did not stay busy',
                        )
                        release.touch()
                        deadline = time.monotonic() + 15
                        while time.monotonic() < deadline:
                            msg = json.loads(run(*api, 'get', f'/api/session/{perm_sid}/message?limit=1',
                                                 timeout=5, env=env))['data'][0]
                            statuses = {
                                item.get('id'): item.get('state', {}).get('status')
                                for item in msg.get('content', []) if item.get('type') == 'tool'
                            }
                            if statuses.get('call_allowed') != 'running' and statuses.get('call_ask') == 'running':
                                break
                            time.sleep(0.2)
                        start = time.monotonic_ns() // 1_000_000
                        require(
                            sample_registered(state, spool, slot, registration, wall=lambda: wall + 601) == 'idle'
                            and idle_record(slot, pid, earliest=start),
                            'sole permission-blocked session did not publish idle-v1',
                        )
                    finally:
                        release.touch(exist_ok=True)
                        run(*api, 'post', f'/api/session/{perm_sid}/interrupt', timeout=5, env=env)
                        if prompt.poll() is None:
                            prompt.terminate()
                deadline = time.monotonic() + 15
                while perm_sid in json.loads(run(*api, 'get', '/api/session/active', timeout=5, env=env))['data']:
                    require(time.monotonic() < deadline, 'permission fixture did not settle')
                    time.sleep(0.1)

                # Phase 2: sole question form prompt publishes idle-v1.
                mode['kind'] = 'form'
                resp = json.loads(run(*api, 'post', '/api/session', '--data', json.dumps({
                    'title': 'Prompt form fixture', 'location': {'directory': str(work)},
                    'model': {'providerID': 'fixture', 'id': 'mock'},
                }), timeout=5, env=env))
                form_sid = resp.get('data', resp).get('id')
                require(isinstance(form_sid, str) and form_sid.startswith('ses_'), 'form fixture session unavailable')
                with subprocess.Popen(
                    (*api, 'post', f'/api/session/{form_sid}/prompt', '--data', '{"text":"ask question"}'),
                    cwd=HOME, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                ) as prompt:
                    try:
                        deadline = time.monotonic() + 15
                        forms = []
                        while time.monotonic() < deadline:
                            forms = json.loads(run(*api, 'get', f'/api/session/{form_sid}/form',
                                                   timeout=5, env=env)).get('data', [])
                            if forms:
                                break
                            time.sleep(0.2)
                        require(bool(forms), 'question form prompt did not appear')
                        start = time.monotonic_ns() // 1_000_000
                        require(
                            sample_registered(state, spool, slot, registration, wall=lambda: wall + 602) == 'idle'
                            and idle_record(slot, pid, earliest=start),
                            'sole form-blocked session did not publish idle-v1',
                        )
                    finally:
                        run(*api, 'post', f'/api/session/{form_sid}/interrupt', timeout=5, env=env)
                        if prompt.poll() is None:
                            prompt.terminate()
                deadline = time.monotonic() + 15
                while form_sid in json.loads(run(*api, 'get', '/api/session/active', timeout=5, env=env))['data']:
                    require(time.monotonic() < deadline, 'form fixture did not settle')
                    time.sleep(0.1)
            finally:
                release.touch(exist_ok=True)
                provider.shutdown()
                thread.join()


def verify_many_locations(pid, server):
    """The native listener defers accept until data; sample time must not grow per location."""
    env = service_environment(pid, server)
    api = (str(NATIVE), 'api', '--server', server)
    with tempfile.TemporaryDirectory(dir=HOME) as root:
        work = Path(root)
        for index in range(16):
            location = work / f'location-{index:02}'
            location.mkdir(mode=0o700)
            run(*api, 'get', '/api/config?' + urlencode({'location[directory]': str(location)}),
                timeout=10, env=env)
        for name in ('state', 'spool', 'requests'):
            (work / name).mkdir(mode=0o700)
        sample = subprocess.run(
            [sys.executable, '-I', str(HOME / '.local/share/dotfiles-ai/remote-agent-hold.py'),
             '--state', str(work / 'state'), '--spool', str(work / 'spool'),
             '--requests', str(work / 'requests'),
             '--registration', str(HOME / '.local/state/opencode/service.json')],
            capture_output=True, text=True, timeout=30, cwd=HOME,
            env=dict(os.environ, DOTFILES_AI_IDLE_HOLD_ENABLED='1', DOTFILES_AI_IDLE_OBSERVATION_V1='1'))
    # Parse only the bounded diagnostic grammar; never print presenter output.
    match = re.fullmatch(r'observation=idle reason=none elapsed_ms=(\d+) locations=(\d+)\n', sample.stderr)
    require(sample.returncode == 0 and sample.stdout == 'idle\n' and match is not None
            and int(match[2]) >= 16, 'many-location observation was not idle')
    assert match is not None
    print(f'F01: many-location observation locations={match[2]} elapsed_ms={match[1]}', flush=True)


@contextmanager
def attached_tui(server, session_id, marker=None):
    master, slave = pty.openpty()
    termios.tcsetwinsize(slave, (36, 120))
    process = None
    try:
        process = subprocess.Popen([str(WRAPPER), '--session', session_id], stdin=slave, stdout=slave,
                                   stderr=slave, cwd=HOME, start_new_session=True)
        os.close(slave)
        slave = None
        deadline = time.monotonic() + 12
        attached = False
        connection = False
        output = False
        baseline = bytearray()
        while time.monotonic() < deadline:
            require(process.poll() is None, 'wrapper TUI exited before idle proof')
            proc = Path(f'/proc/{process.pid}')
            argv = (proc / 'cmdline').read_bytes().split(b'\0')
            if b'--server' in argv:
                index = argv.index(b'--server')
                attached |= (argv[index + 1] == server.encode()
                              and (proc / 'exe').resolve() == NATIVE)
                connection |= connected(process.pid, urlsplit(server).port)
            if select.select([master], [], [], 0.2)[0]:
                chunk = os.read(master, 65536)
                output |= bool(chunk)
                if marker is not None:
                    baseline.extend(chunk)
            if attached and connection and output and (marker is None or marker in baseline):
                break
        require(attached and connection and output and (marker is None or marker in baseline),
                'managed wrapper did not connect the expected live TUI')
        yield process, master
    finally:
        os.close(master)
        if process is not None and process.poll() is None:
            # Closing the disposable PTY first prevents a blocked final redraw.
            try:
                process.send_signal(signal.SIGINT)
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        if slave is not None:
            os.close(slave)


def attach(pid, server, session_id):
    with attached_tui(server, session_id):
        require(inspect()[0] == pid, 'TUI replaced the boot-owned service')


def verify_retained_activity(pid, server, upgrade):
    def marker_request(parent, session_id, marker):
        run(str(NATIVE), 'api', '--server', server, 'post', f'/api/session/{session_id}/prompt',
            '--data', json.dumps({'text': marker, 'resume': False}), timeout=5,
            env=service_environment(parent, server))

    def identity(client, master):
        proc = Path('/proc') / str(client.pid)
        return (
            (proc / 'stat').read_bytes().rpartition(b') ')[2].split()[19],
            (proc / 'fd/0').stat().st_rdev, os.ttyname(master),
        )

    with ExitStack() as stack:
        sessions = [fixture_session(pid, server) for _ in range(2)]
        clients = []
        for session, marker in zip(sessions, ('RetainedBaselineAlpha', 'RetainedBaselineBeta')):
            marker_request(pid, session, marker)
            clients.append(stack.enter_context(attached_tui(server, session, marker.encode())))
        identities = [identity(*client) for client in clients]
        if upgrade:
            before = run(str(NATIVE), '--version')
            run(str(HOME / '.local/bin/opencode-upgrade'), timeout=325)
            after = run(str(NATIVE), '--version')
            require(before == f'opencode v{PREVIOUS}' and after != before,
                    'native installation did not change versions')
            require(re.fullmatch(r'opencode v2\.[0-9]+\.[0-9]+', after), 'invalid fixture version')
            print(f'F01: native replacement {before} to {after}', flush=True)
        else:
            systemctl('restart', UNIT)
        replacement, endpoint = ready(previous=pid)
        require(endpoint == server, 'retained terminal endpoint changed')
        pending = [bytearray(), bytearray()]
        masters = [master for _, master in clients]
        fresh = ['RetainedFreshAlpha', 'RetainedFreshBeta']
        for session, marker in zip(sessions, fresh):
            marker_request(replacement, session, marker)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            for master in select.select(masters, [], [], 0.2)[0]:
                pending[masters.index(master)].extend(os.read(master, 65536))
            require(all(client.poll() is None for client, _ in clients), 'an original terminal exited')
            if all(marker.encode() in output for marker, output in zip(fresh, pending)):
                break
        require(all(marker.encode() in output and fresh[1 - index].encode() not in output
                    for index, (marker, output) in enumerate(zip(fresh, pending))),
                'original terminals did not render their own fresh activity')
        require([identity(*client) for client in clients] == identities, 'terminal identity changed')
        observer = runpy.run_path(str(HOME / '.local/share/dotfiles-ai/remote-agent-watchdog.py'))
        _, report = observer['sample'](observer['runtime_dir'](), NATIVE, {}, time.monotonic())
        if upgrade:
            require(report.get('healthy') == 0 and report.get('unverified') == 2,
                    'binary upgrade failed to mark pre-upgrade terminals unverified')
        else:
            require(report.get('healthy') == 2 and report.get('unverified') == 0,
                    'same-binary service restart left reconnected terminals unverified')
        print('F01: both original terminals displayed distinct fresh activity', flush=True)
        return replacement, endpoint


def measure_client(client, state):
    path = Path('/proc') / str(client.pid) / 'stat'

    def ticks():
        fields = path.read_bytes().rpartition(b')')[2].split()
        return int(fields[11]) + int(fields[12])

    start, before = time.monotonic(), ticks()
    time.sleep(1)  # Report a rate; no CPU threshold or speed assertion.
    duration = time.monotonic() - start
    cpu_percent = 100 * (ticks() - before) / os.sysconf('SC_CLK_TCK') / duration
    print(f'F01: {state} clients=1 seconds={duration:.2f} cpu_percent_of_one_core={cpu_percent:.2f}')


def verify_retention(pid, server, session_id, stop_fixture):
    """Stop only the disposable server, retaining its live attached client."""
    observer = runpy.run_path(str(HOME / '.local/share/dotfiles-ai/remote-agent-watchdog.py'))
    runtime = observer['runtime_dir']()
    api = (str(NATIVE), 'api', '--server', server)
    env = service_environment(pid, server)
    with attached_tui(server, session_id) as (client, _), tempfile.TemporaryDirectory(dir=HOME) as root:
        _, report = observer['sample'](runtime, NATIVE, {}, time.monotonic())
        if report.get('healthy') != 1:
            # Fixed labels and counts only; never dump argv, sockets, or registration.
            client_proc = Path('/proc') / str(client.pid)
            started = observer['start_time'](client_proc)
            receipt = observer['store'](runtime) / f'{client.pid}-{started}.attach'
            port = urlsplit(server).port
            listeners, pairs = observer['network'](Path('/proc'))
            fds = observer['sockets'](client_proc)
            peers = observer['sockets'](Path('/proc') / str(pid))
            counts = {k: report.get(k) for k in ('status', 'healthy', 'retained', 'pending', 'unverified')}
            print('F01: attachment snapshot', counts, 'receipt', receipt.is_file(),
                  'role', observer['endpoint_arg'](client_proc) == server.encode(),
                  'listener', any(inode in peers for _, _, inode in listeners.get(port, ())),
                  'connection', any(c in fds and s in peers for c, s in pairs.get(port, ())), flush=True)
        require(report.get('healthy') == 1, 'fixture attach receipt not verified')
        measure_client(client, 'parked')
        release = Path(root) / 'done'
        started = Path(root) / 'started'
        wait = (f'touch {shlex.quote(str(started))}; '
                f'while [ ! -e {shlex.quote(str(release))} ]; do sleep 0.1; done')
        with subprocess.Popen((*api, 'post', f'/api/session/{session_id}/shell', '--data',
                               json.dumps({'command': wait})),
                              cwd=HOME, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as shell:
            try:
                deadline = time.monotonic() + 12
                while shell.poll() is None and not started.exists() and time.monotonic() < deadline:
                    time.sleep(0.1)
                require(started.exists(), 'attached fixture session shell did not start')
                measure_client(client, 'working')
                release.touch()
                require(shell.wait(timeout=10) == 0, 'attached fixture shell did not settle')
            finally:
                release.touch(exist_ok=True)
                if shell.poll() is None:
                    shell.terminate()
        stop_fixture()
        measure_client(client, 'absent-endpoint')
        windows = {}
        for minute in range(11):
            windows, report = observer['sample'](runtime, NATIVE, windows, minute * 60.0)
            disposition = 'pending' if minute < 10 else 'retained'
            require(report.get(disposition) == 1, 'fixture absence disposition incorrect')
            require(client.poll() is None, 'reporting terminated the fixture client')
        print('F01: absent fixture client retained at the ten-minute injected clock boundary')


def verify():
    require(systemctl('is-enabled', UNIT) == 'enabled', 'unit not boot enabled')
    require(systemctl('is-enabled', WATCH_UNIT) == 'enabled' and systemctl('is-active', WATCH_UNIT) == 'active',
            'owner reporting service unavailable after boot')
    require(systemctl('is-enabled', TIMER_UNIT) == 'enabled' and systemctl('is-active', TIMER_UNIT) == 'active',
            'zero-location heartbeat timer unavailable after boot')
    require(systemctl('show', UNIT, '-p', 'Restart', '--value') == 'on-failure',
            'unit restart policy mismatch')
    pid, server = ready()  # No apply/start before boot readiness proof.
    live_fixture_request = FIXTURE_HOLD / 'requests' / str(os.getuid())
    zero_deadline = time.monotonic() + 25
    while not idle_record(live_fixture_request, pid) and time.monotonic() < zero_deadline:
        time.sleep(0.2)
    require(idle_record(live_fixture_request, pid),
            'zero-location boot service lacked timer idle proof')
    require(str(urlsplit(server).port) == (HOME / 'fixture-boot-port').read_text(),
            'managed service port changed across boot')
    pid, server = verify_retained_activity(pid, server, upgrade=False)
    pid, server = verify_retained_activity(pid, server, upgrade=True)
    session_id = fixture_session(pid, server)
    attach(pid, server, session_id)
    apply()
    require(inspect()[0] == pid, 'reapply replaced healthy service')
    before = int(systemctl('show', UNIT, '-p', 'NRestarts', '--value'))
    require(int(systemctl('show', UNIT, '-p', 'MainPID', '--value')) == pid,
            'service PID changed before crash injection')
    owner(pid)
    # pidfd makes the single owned MainPID the target, never a reused process ID.
    descriptor = os.pidfd_open(pid)
    try:
        owner(pid)
        signal.pidfd_send_signal(descriptor, signal.SIGKILL)
    finally:
        os.close(descriptor)
    new_pid, new_server = ready(previous=pid)
    require(new_pid != pid and int(systemctl('show', UNIT, '-p', 'NRestarts', '--value')) > before,
            'systemd did not recover the failed MainPID')
    require(new_server == server, 'managed service endpoint changed after restart')
    restart_deadline = time.monotonic() + 25
    while not idle_record(live_fixture_request, new_pid) and time.monotonic() < restart_deadline:
        time.sleep(0.2)
    require(idle_record(live_fixture_request, new_pid),
            'restarted zero-location service lacked timer idle proof')
    require(fixture_session(new_pid, new_server, session_id) == session_id,
            'persisted fixture session unavailable after restart')
    attach(new_pid, new_server, session_id)
    verify_quiet_shell_hold(new_pid, new_server)
    verify_provider_wait_hold(new_pid, new_server)
    verify_prompt_wait_idle(new_pid, new_server)
    print('F01: bounded activity holds verified for second-workspace shell, local provider wait and prompt-wait idle', flush=True)
    verify_many_locations(new_pid, new_server)
    verify_retention(new_pid, new_server, session_id, lambda: systemctl('stop', UNIT))
    require(systemctl('show', TIMER_UNIT, '-p', 'ActiveState', '--value') == 'inactive',
            'heartbeat timer remained active after service stop')
    print('F01: boot, API identity, stable loopback, TUI reattach, reapply, crash recovery verified')


def verify_desktop():
    pid, server = ready()
    require(urlsplit(server).port == 49374, 'desktop default port was not stable')
    pid, server = verify_retained_activity(pid, server, upgrade=False)
    verify_retained_activity(pid, server, upgrade=True)


if __name__ == '__main__':
    try:
        require(os.getuid() == 1000 and Path.home() == HOME, 'wrong fixture identity')
        actions = {'prepare': prepare, 'verify': verify, 'prepare-desktop': lambda: prepare(True),
                   'verify-desktop': verify_desktop}
        require(len(sys.argv) == 2 and sys.argv[1] in actions, 'invalid stage')
        print('F01: stage ' + sys.argv[1], flush=True)
        actions[sys.argv[1]]()
    except Exception as error:
        # Neither subprocess output nor exception values can leak registration auth.
        print('F01: qualification failed (' + failure_reason(error) + ')', file=sys.stderr)
        sys.exit(error.status if isinstance(error, QualificationFailure)
                 else 124 if isinstance(error, subprocess.TimeoutExpired) else 1)
