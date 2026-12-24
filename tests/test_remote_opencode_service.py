"""Boot service owns the native shared process, not a second watchdog."""
import configparser
import os
import subprocess
import json
import tomllib
import importlib.util
import ast
import socket
import sys
import time

import pytest
from test_remote_personalisation import ROOT, render


def test_remote_unit_uses_native_foreground_loopback_service():
    unit = configparser.ConfigParser(interpolation=None, strict=False)
    unit.read(ROOT / 'private_dot_config/systemd/user/opencode-shared.service')
    assert unit['Install']['WantedBy'] == 'default.target'
    assert unit['Service']['ExecStart'] == (
        '/usr/bin/python3 -I %h/.local/share/dotfiles-ai/opencode-shared-server.py '
        '%h/.local/bin/opencode'
    )
    assert unit['Service']['EnvironmentFile'] == '-%h/.config/dotfiles-ai/opencode-shared.env'
    assert unit['Service']['Restart'] == 'on-failure'
    assert 'service start' not in unit['Service']['ExecStart']


def test_remote_service_port_is_stable_and_can_be_assigned_locally():
    path = ROOT / 'dot_local/share/dotfiles-ai/opencode-shared-server.py'
    spec = importlib.util.spec_from_file_location('shared_server', path)
    assert spec and spec.loader
    server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(server)
    assert server.port_for_user(1000, None) == server.port_for_user(1000, None)
    assert server.port_for_user(1000, None) != server.port_for_user(1001, None)
    assert server.port_for_user(1000, '28391') == 28391
    for invalid in ('0', '1023', '65536', '12 34', '١٢٣٤', ''):
        with pytest.raises(ValueError):
            server.port_for_user(1000, invalid)


@pytest.mark.parametrize('override, status', [('28391', 42), ('0', 78)])
def test_server_launcher_execs_once_or_refuses_invalid_port(tmp_path, override, status):
    binary = tmp_path / 'opencode'
    log = tmp_path / 'args'
    binary.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >"{log}"\nexit 42\n')
    binary.chmod(0o700)
    result = subprocess.run(
        [sys.executable, '-I', str(ROOT / 'dot_local/share/dotfiles-ai/opencode-shared-server.py'), str(binary)],
        env={**os.environ, 'DOTFILES_AI_OPENCODE_SHARED_PORT': override},
        check=False,
    )
    assert result.returncode == status
    if status == 42:
        assert log.read_text().splitlines() == [
            'serve', '--service', '--hostname', '127.0.0.1', '--port', override,
        ]
    else:
        assert not log.exists()


def test_server_launcher_refuses_an_occupied_loopback_port():
    launcher = ROOT / 'dot_local/share/dotfiles-ai/opencode-shared-server.py'
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        result = subprocess.run(
            [sys.executable, '-I', str(launcher), '/nonexistent-native-binary'],
            env={**os.environ, 'DOTFILES_AI_OPENCODE_SHARED_PORT': str(listener.getsockname()[1])},
            capture_output=True, text=True, check=False,
        )
    assert result.returncode == 75
    assert 'loopback port is unavailable' in result.stderr


@pytest.mark.parametrize('state', ['unit-active', 'unit-unhealthy', 'native-active', 'stopped',
                                  'stopped-success', 'start-fails'])
def test_remote_service_reapply_preserves_healthy_processes(tmp_path, state):
    home = tmp_path / 'home'
    binary = home / '.local/bin'
    binary.mkdir(parents=True)
    log = tmp_path / 'calls'
    started = tmp_path / 'started'
    systemctl = binary / 'systemctl'
    systemctl.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >>"$CALLS"\n'
        'case "$2" in\n'
        'is-active) [ "$STATE" = unit-active ] || [ "$STATE" = unit-unhealthy ];;\n'
        'start) [ "$STATE" != start-fails ] || exit 23; [ "$STATE" = unit-unhealthy ] || touch "$STARTED";;\n'
        '*) exit 0;;\nesac\n')
    systemctl.chmod(0o755)
    opencode = binary / 'opencode'
    opencode.write_text('#!/bin/sh\nif [ "$*" = "service status" ]; then\n'
        '  if [ "$STATE" = stopped-success ] && [ ! -f "$STARTED" ]; then echo stopped; exit 0; fi\n'
        '  [ "$STATE" = native-active ] || [ "$STATE" = unit-active ] || '
        '[ "$STATE" = unit-unhealthy ] || [ -f "$STARTED" ] || exit 1\n'
        '  echo http://127.0.0.1:12345\n'
        'elif [ "$*" = "api --server http://127.0.0.1:12345 get /api/info" ]; then\n'
        '  [ "$STATE" != unit-unhealthy ] || exit 1\n'
        '  [ "$OPENCODE_PASSWORD" = fixture-service-password ] || exit 99\n'
        '  echo \'{"pid":12345,"version":"2.0.99"}\'\n'
        'else exit 99; fi\n')
    opencode.chmod(0o755)
    registration = home / '.local/state/opencode/service.json'
    registration.parent.mkdir(parents=True)
    registration.write_text(json.dumps({'pid': 12345, 'url': 'http://127.0.0.1:12345',
                                        'password': 'fixture-service-password'}))
    registration.chmod(0o600)
    sleep = binary / 'sleep'
    sleep.write_text('#!/bin/sh\nexit 0\n')
    sleep.chmod(0o755)
    result = subprocess.run(['/bin/bash'], text=True, capture_output=True,
        input=render('run_after_install-04-remote-opencode-service.sh.tmpl'),
        env={**os.environ, 'HOME': str(home), 'PATH': str(binary) + ':/usr/bin:/bin',
             'STATE': state, 'CALLS': str(log), 'STARTED': str(started)})
    expected = 23 if state == 'start-fails' else 75 if state == 'unit-unhealthy' else 0
    assert result.returncode == expected, result.stderr
    calls = log.read_text().splitlines()
    assert '--user daemon-reload' in calls
    assert '--user enable opencode-shared.service' in calls
    assert '--user enable --now opencode-client-watchdog.service' in calls
    assert not any('restart' in call or 'stop ' in call for call in calls)
    assert ('--user start opencode-shared.service' in calls) is (
        state in {'stopped', 'stopped-success', 'start-fails', 'unit-unhealthy'})


def test_nonremote_service_hook_has_no_effects(tmp_path):
    result = subprocess.run(['/bin/bash'], text=True, capture_output=True,
        input=render('run_after_install-04-remote-opencode-service.sh.tmpl', remote=False),
        env={'HOME': str(tmp_path), 'PATH': '/unavailable'})
    assert result.returncode == 0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(('remote', 'workstation', 'headless', 'os_id', 'arch', 'desktop'), [
    (False, False, False, 'omarchy', 'amd64', False),
    (True, False, False, 'rhel', 'amd64', False),
    (False, True, False, 'omarchy', 'amd64', True),
    (False, True, False, 'omarchy', 'arm64', True),
    (False, True, False, 'archarm', 'arm64', True),
    (False, True, False, 'arch', 'arm64', True),
    (False, True, False, 'archarm', 'amd64', False),
    (False, True, False, 'arch', 'amd64', False),
    (False, True, False, 'fedora', 'arm64', False),
    (False, False, True, 'archarm', 'arm64', False),
])
def test_remote_unit_and_hook_target_selection(remote, workstation, headless, os_id, arch, desktop):
    data = tomllib.loads((ROOT / '.chezmoidata.toml').read_text())
    data['chezmoi'] = {'os': 'linux', 'arch': arch, 'osRelease': {'id': os_id, 'idLike': 'arch'}}
    data['dotfiles_ai']['remote_user_environment']['enabled'] = remote
    data['dotfiles_ai']['linux_workstation']['enabled'] = workstation
    data['dotfiles_ai']['headless_server']['enabled'] = headless
    result = subprocess.run(['chezmoi', '-S', str(ROOT), '--config', '/dev/null',
        '--config-format', 'toml', '--override-data', json.dumps(data), 'managed'],
        text=True, capture_output=True, check=True)
    targets = set(result.stdout.splitlines())
    assert ('.config/systemd/user/opencode-shared.service' in targets) is (remote or desktop)
    assert ('.local/bin/opencode-upgrade' in targets) is (remote or desktop)
    assert ('.config/systemd/user/opencode-shared.service.d/desktop.conf' in targets) is desktop
    assert ('.config/systemd/user/opencode-client-watchdog.service' in targets) is remote
    assert ('.config/systemd/user/opencode-idle-hold.service' in targets) is remote
    assert ('.config/systemd/user/opencode-idle-hold.timer' in targets) is remote
    assert ('.local/share/dotfiles-ai/opencode-shared-server.py' in targets) is remote
    assert ('.local/share/dotfiles-ai/opencode-idle-hold-tick.py' in targets) is remote
    assert ('.config/dotfiles-ai/opencode-idle-hold/index.ts' in targets) is remote
    assert ('install-04-remote-opencode-service.sh' in targets) is remote


def test_desktop_service_uses_the_native_stable_port():
    dropin = ROOT / 'private_dot_config/systemd/user/opencode-shared.service.d/desktop.conf'
    assert 'ExecStart=%h/.local/bin/opencode serve --service --hostname 127.0.0.1\n' in dropin.read_text()


def test_desktop_shared_service_checks_existing_and_delayed_start(monkeypatch, capsys):
    path = ROOT / 'dot_local/share/dotfiles-ai/opencode-shared-client.py'
    spec = importlib.util.spec_from_file_location('shared_client', path)
    assert spec and spec.loader
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    endpoint = 'http://127.0.0.1:43210'
    statuses = iter(['stopped', endpoint, endpoint, 'stopped', endpoint, endpoint])
    monkeypatch.setattr(client, 'read', lambda *args: '43210' if args[-1] == 'port' else next(statuses))
    elapsed = [0.0]
    monkeypatch.setattr(client.time, 'monotonic', lambda: elapsed[0])
    monkeypatch.setattr(client.time, 'sleep', lambda seconds: elapsed.__setitem__(0, elapsed[0] + seconds))
    probes = []

    def connect(_, deadline, url, pid=None):
        probes.append((url, pid))
        if url != endpoint or len(probes) in {2, 3}:
            raise ValueError('private diagnostic')

    monkeypatch.setattr(client, 'connection', connect)
    assert client.check_start('fake', 'before-start') == 0
    assert client.check_start('fake', 'before-start') == 1
    assert client.check_start('fake', 'before-start') == 255
    assert client.check_start('fake', '1234') == 0
    assert probes[-2:] == [(endpoint, 1234), (endpoint, 1234)]

    monkeypatch.setattr(client, 'read', lambda *_: 'stopped')
    assert client.check_start('fake', '1234') == 75
    assert elapsed[0] == 31.0
    assert 'private diagnostic' not in capsys.readouterr().err


def test_idle_hold_timer_and_reapply_preserve_healthy_service(tmp_path):
    timer = configparser.ConfigParser(interpolation=None, strict=False)
    timer.read(ROOT / 'private_dot_config/systemd/user/opencode-idle-hold.timer')
    assert timer['Unit']['BindsTo'] == 'opencode-shared.service'
    assert timer['Unit']['After'] == 'opencode-shared.service'
    assert timer['Timer']['OnActiveSec'] == '10s'
    assert timer['Timer']['OnUnitActiveSec'] == '60s'
    assert timer['Timer']['AccuracySec'] == '5s'
    assert timer['Install']['UpheldBy'] == 'opencode-shared.service'

    service = configparser.ConfigParser(interpolation=None, strict=False)
    service.read(ROOT / 'private_dot_config/systemd/user/opencode-idle-hold.service')
    assert service['Service']['Type'] == 'oneshot'
    assert service['Service']['EnvironmentFile'] == '-%h/.config/dotfiles-ai/opencode-shared.env'
    assert service['Service']['UMask'] == '0077'
    assert service['Service']['NoNewPrivileges'] == 'yes'
    assert service['Service']['ExecStart'] == (
        '/usr/bin/python3 -I %h/.local/share/dotfiles-ai/opencode-idle-hold-tick.py'
    )

    home = tmp_path / 'home'
    binary = home / '.local/bin'
    binary.mkdir(parents=True)
    log = tmp_path / 'calls'
    systemctl = binary / 'systemctl'
    systemctl.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >>"$CALLS"\n'
        'case "$*" in\n'
        '  "--user is-active --quiet opencode-shared.service") [ "$ACTIVE" = 1 ];;\n'
        '  *) exit 0;;\n'
        'esac\n'
    )
    systemctl.chmod(0o755)
    opencode = binary / 'opencode'
    opencode.write_text(
        '#!/bin/sh\n'
        'if [ "$*" = "service status" ]; then echo http://127.0.0.1:12345; exit 0; fi\n'
        'echo \'{"pid":12345,"version":"2.4.6"}\'\n'
    )
    opencode.chmod(0o755)
    registration = home / '.local/state/opencode/service.json'
    registration.parent.mkdir(parents=True)
    registration.write_text(json.dumps({
        'pid': 12345, 'url': 'http://127.0.0.1:12345', 'password': 'fixture-service-password',
    }))
    registration.chmod(0o600)

    enabled = render('run_after_install-04-remote-opencode-service.sh.tmpl',
                     options={'remote_user_environment': {'idle_hold': True}})
    subprocess.run(['/bin/bash'], input=enabled, text=True, check=True,
                   env={**os.environ, 'HOME': str(home), 'PATH': str(binary) + ':/usr/bin:/bin',
                        'ACTIVE': '1', 'CALLS': str(log)})
    calls = log.read_text().splitlines()
    assert '--user enable opencode-idle-hold.timer' in calls
    assert '--user start opencode-idle-hold.timer' in calls
    assert not any('restart' in call or 'opencode-shared.service' in call and 'start' in call for call in calls)

    log.write_text('')
    disabled = render('run_after_install-04-remote-opencode-service.sh.tmpl',
                      options={'remote_user_environment': {'idle_hold': False}})
    subprocess.run(['/bin/bash'], input=disabled, text=True, check=True,
                   env={**os.environ, 'HOME': str(home), 'PATH': str(binary) + ':/usr/bin:/bin',
                        'ACTIVE': '1', 'CALLS': str(log)})
    off_calls = log.read_text().splitlines()
    assert '--user disable --now opencode-idle-hold.timer' in off_calls
    assert not any('restart' in call or 'stop ' in call for call in off_calls)


def test_service_contract_reserves_lingering_and_rollout_for_host_owner():
    feature = (ROOT / 'docs/specs/dotfiles_ai_distribution/features/remote-opencode-service.md').read_text()
    assert 'Fork A owns host user declaration' in feature
    assert 'Ordinary UBI smoke uses' in feature
    assert 'stubbed pass cannot replace' in feature
    assert 'No automatic service restart' in feature
    assert '## Visual Evidence' in feature and '**Text Equivalent:**' in feature
    assert 'OpenCode after remote boot (RRW-F01)' in (ROOT / 'docs/UPDATES.md').read_text()


def test_boot_proof_is_native_isolated_and_ubi10():
    directory = ROOT / 'tests/remote_opencode_systemd'
    container = (directory / 'Containerfile').read_text()
    assert 'FROM registry.access.redhat.com/ubi10/ubi' in container
    assert 'systemd' in container and 'python3 ' in container
    assert container.index('systemctl unmask systemd-logind.service') < container.index(
        'systemctl add-wants multi-user.target systemd-logind.service dbus.socket')
    assert '\nCOPY . ' not in container
    workflow = (ROOT / '.github/workflows/remote-opencode-service.yml').read_text()
    assert 'persist-credentials: false' in workflow
    assert 'contents: read' in workflow
    assert 'pull_request_target' not in workflow
    assert '--cgroupns=private' in workflow
    assert 'docker restart' in workflow
    assert '/sys/fs/cgroup:/sys/fs/cgroup' not in workflow
    boot = (directory / 'boot-smoke.sh').read_text()
    assert 'loginctl enable-linger fixture' in boot
    assert 'setpriv --reuid' in boot
    assert 'Sessions --value' in boot
    assert 'opencode service start' not in boot
    for label in ('not-systemd-root', 'wrong-architecture', 'missing-preparation',
                  'restart-marker-retained', 'linger-not-enabled', 'login-session-present'):
        assert "fail '" + label + "'" in boot
    assert 'timeout 5 loginctl show-user' in boot
    # A second Unix user's listener is part of the hosted proof, run as root after the fixture stage.
    assert 'tests/remote_opencode_systemd/verify-foreign.py' in container
    assert boot.index('verify-user.py "$1"') < boot.index('timeout 90 python3 /opt/f01/verify-foreign.py')
    assert 'prepare-desktop' in boot and 'verify-desktop' in boot
    foreign = (directory / 'verify-foreign.py').read_text()
    assert 'FOREIGN_UID = 65534' in foreign and "received != b'GET '" in foreign


def native_fixture():
    path = ROOT / 'tests/remote_opencode_systemd/verify-user.py'
    spec = importlib.util.spec_from_file_location('f01_fixture', path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_userland_service_fixture_keeps_reaping_parent(tmp_path):
    smoke = (ROOT / 'tests/rhel_target_smoke.sh').read_text()
    stub = smoke.split('cat >"$DOTFILES_AI_SYSTEMCTL" <<\'STUB\'\n', 1)[1].split('\nSTUB', 1)[0]
    assert 'wait "$service_pid"' in stub
    binary = tmp_path / '.local/bin'
    binary.mkdir(parents=True)
    launcher = tmp_path / '.local/share/dotfiles-ai/opencode-shared-server.py'
    launcher.parent.mkdir(parents=True)
    launcher.write_bytes((ROOT / 'dot_local/share/dotfiles-ai/opencode-shared-server.py').read_bytes())
    native = binary / 'opencode'
    native.write_text(f'#!{sys.executable}\n'
        'import os, pathlib, time\n'
        'home = pathlib.Path.home()\n'
        '(home / "child.pid").write_text(str(os.getpid()))\n'
        'while not (home / "exit-child").exists(): time.sleep(0.01)\n')
    native.chmod(0o700)
    process = subprocess.Popen(['/bin/bash', '-c', stub, 'fixture-systemctl', '--user', 'start',
                                'opencode-shared.service'],
        env={**os.environ, 'HOME': str(tmp_path)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert process.wait(timeout=5) == 0
        deadline = time.monotonic() + 5
        while not (tmp_path / 'child.pid').exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        child = int((tmp_path / 'child.pid').read_text())
        os.kill(child, 0)
    finally:
        (tmp_path / 'exit-child').touch()
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=5)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            break
        time.sleep(0.01)
    else:
        pytest.fail('fixture service child was not reaped')


@pytest.mark.parametrize('kind,accepted', [('manager', True), ('empty', True),
    ('user', False), ('background', False), ('unknown', False), ('wrong-service', False),
    ('wrong-uid', False), ('wrong-leader', False), ('query-fails', False)])
def test_no_login_check_admits_only_verified_manager(kind, accepted):
    script = (ROOT / 'tests/remote_opencode_systemd/boot-smoke.sh').read_text()
    function = script.split('check_no_login() {', 1)[1].split('wait_system() {', 1)[0]
    harness = '''set -euo pipefail
uid=1000
fail() { exit 1; }
timeout() { shift; "$@"; }
systemctl() { echo 12345; }
loginctl() {
  [ "$KIND" != query-fails ] || return 1
  if [ "$1" = show-user ]; then
    [ "$KIND" = empty ] || echo fixture-session
    return 0
  fi
  case "$4" in
    Class) case "$KIND" in user|background|unknown) echo "$KIND";; *) echo manager;; esac;;
    Service) [ "$KIND" != wrong-service ] && echo systemd-user || echo sshd;;
    User) [ "$KIND" != wrong-uid ] && echo 1000 || echo 1001;;
    Leader) [ "$KIND" != wrong-leader ] && echo 12345 || echo 12346;;
    *) return 1;;
  esac
}
'''
    result = subprocess.run(['/bin/bash'], input=harness + 'check_no_login() {' + function + '\ncheck_no_login\n',
        text=True, capture_output=True, env={**os.environ, 'KIND': kind}, timeout=10)
    assert (result.returncode == 0) is accepted, result.stderr


def test_boot_fixture_preserves_failure_without_exposing_child_output(tmp_path, monkeypatch):
    fixture = native_fixture()
    monkeypatch.setattr(fixture, 'HOME', tmp_path)
    with pytest.raises(fixture.QualificationFailure) as error:
        fixture.run('/bin/sh', '-c', 'echo fixture-private-output; echo fixture-private-error >&2; exit 23')
    assert error.value.status == 23
    assert 'fixture-private' not in str(error.value)
    assert fixture.failure_reason(error.value) == 'native-tool-exit-23'
    assert 'fixture-private' not in fixture.failure_reason(RuntimeError('fixture-private-error'))
    assert fixture.failure_reason(FileNotFoundError(2, 'fixture-private-error', '/private-fixture')) == 'native-filesystem-errno-2'
    assert fixture.failure_reason(FileExistsError(17, 'fixture-private-error', '/private-fixture')) == 'native-filesystem-errno-17'


def test_boot_invariant_labels_are_source_literals():
    tree = ast.parse((ROOT / 'tests/remote_opencode_systemd/verify-user.py').read_text())
    for call in ast.walk(tree):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == 'require':
            assert isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, str)


def test_boot_readiness_retains_only_sanitized_last_reason(monkeypatch):
    fixture = native_fixture()
    ticks = iter([0, 0, 61])
    monkeypatch.setattr(fixture.time, 'monotonic', lambda: next(ticks))
    monkeypatch.setattr(fixture.time, 'sleep', lambda _: None)
    def inspect():
        raise fixture.InvariantFailure('service registration mismatch')
    monkeypatch.setattr(fixture, 'inspect', inspect)
    with pytest.raises(fixture.InvariantFailure) as error:
        fixture.ready()
    assert fixture.failure_reason(error.value) == 'bounded readiness: service registration mismatch'


def test_boot_readiness_retries_native_command_failures(monkeypatch):
    fixture = native_fixture()
    calls = []
    def inspect():
        calls.append(None)
        if len(calls) == 1:
            raise fixture.QualificationFailure(1)
        return 12345, 'http://127.0.0.1:12345'
    monkeypatch.setattr(fixture, 'inspect', inspect)
    monkeypatch.setattr(fixture.time, 'sleep', lambda _: None)
    assert fixture.ready() == (12345, 'http://127.0.0.1:12345')
    assert len(calls) == 2


@pytest.mark.parametrize('state,inode,address,port,expected', [
    ('01', '42', '0100007F', '3039', True),
    ('0A', '42', '0100007F', '3039', False),
    ('01', '43', '0100007F', '3039', False),
    ('01', '42', '00000000', '3039', False),
    ('01', '42', '0100007F', '3038', False),
])
def test_tui_witness_requires_client_owned_established_service_socket(
        tmp_path, monkeypatch, state, inode, address, port, expected):
    fixture = native_fixture()
    descriptors = tmp_path / '12345/fd'
    descriptors.mkdir(parents=True)
    (descriptors / '7').symlink_to('socket:[42]')
    net = tmp_path / 'net'
    net.mkdir()
    (net / 'tcp').write_text('header\n' +
        f'0: 0100007F:C000 {address}:{port} {state} 0:0 00:0 0 1000 0 {inode}\n')
    (net / 'tcp6').write_text('header\n')
    monkeypatch.setattr(fixture, 'Path', lambda value: tmp_path / value.removeprefix('/proc/'))
    assert fixture.connected(12345, 12345) is expected
