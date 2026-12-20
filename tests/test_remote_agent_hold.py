"""Fixture-only tests for the per-user OpenCode keep-awake presenter."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
import re
import runpy
import socket
import subprocess
import sys
from threading import Event, Thread
from urllib.parse import parse_qs

import pytest

from test_remote_personalisation import ROOT


HOLD = runpy.run_path(str(
    ROOT / 'dot_local/share/dotfiles-ai/remote-agent-hold.py',
))
PRESENT = HOLD['present']
OBSERVE = HOLD['observe_activity']
REFRESH = HOLD['refresh_activity']
READ_RUNTIME = HOLD['runtime_reader']


@pytest.fixture
def paths(tmp_path):
    state = tmp_path / 'state'
    spool = tmp_path / 'spool'
    requests = tmp_path / 'requests'
    for path in (state, spool, requests):
        path.mkdir(mode=0o700)
    return state, spool, requests / '1000'


def test_spool_inside_host_scan_is_refused(paths):
    state, _, request = paths
    nested = request.parent / 'private'
    nested.mkdir(mode=0o700)
    with pytest.raises(ValueError, match='outside the scan'):
        PRESENT(state, nested, request, 'agent', 600, 100_000)
    assert not request.exists()


def test_manual_cancel_and_sequence_exit_preserve_the_other_sources(paths):
    state, spool, request = paths
    now = 100_000
    assert PRESENT(state, spool, request, 'manual', 7200, now) == now + 7200
    assert PRESENT(state, spool, request, 'agent', 600, now + 1) == now + 7200
    assert PRESENT(state, spool, request, 'sequence', 1200, now + 2) == now + 7200
    assert PRESENT(state, spool, request, 'manual', 0, now + 3) == now + 1202
    assert PRESENT(state, spool, request, 'sequence', 0, now + 4) == now + 601
    assert request.read_text() == f'{now + 601}\n'
    assert PRESENT(state, spool, request, 'agent', 0, now + 601) == 0
    assert request.read_text() == '0\n'


def test_cli_clients_use_same_arbiter_without_server_registration(paths):
    state, spool, request = paths
    user_request = request.parent / str(os.getuid())
    command = [
        sys.executable, '-I', str(ROOT / 'dot_local/share/dotfiles-ai/remote-agent-hold.py'),
        '--state', str(state), '--spool', str(spool), '--requests', str(request.parent),
    ]
    expiry = subprocess.check_output([*command, '--manual', '3600'], text=True)
    assert int(expiry) > 0 and user_request.read_text() == expiry
    assert subprocess.check_output([*command, '--sequence', '60'], text=True) == expiry
    remaining = subprocess.check_output([*command, '--manual', '0'], text=True)
    assert 0 < int(remaining) < int(expiry) and user_request.read_text() == remaining
    assert subprocess.run([*command, '--sequence', '86401'], capture_output=True).returncode != 0
    assert user_request.read_text() == remaining
    assert subprocess.check_output([*command, '--sequence', '0'], text=True) == '0\n'


def test_concurrent_refresh_never_shortens_a_manual_hold(paths):
    state, spool, request = paths
    now = 100_000
    with ThreadPoolExecutor(max_workers=2) as pool:
        longer = pool.submit(PRESENT, state, spool, request, 'manual', 3600, now)
        refresh = pool.submit(PRESENT, state, spool, request, 'agent', 600, now)
        assert longer.result() == now + 3600
        assert refresh.result() in (now + 600, now + 3600)
    assert request.read_text() == f'{now + 3600}\n'
    assert not list(spool.iterdir())


def test_existing_manual_expiry_is_preserved_without_a_sliding_extension(paths):
    state, spool, request = paths
    now = int(request.parent.stat().st_ctime)
    request.write_text(f'{now + 3600}\n')
    request.chmod(0o600)
    assert PRESENT(state, spool, request, 'agent', 600, now) == now + 3600
    assert PRESENT(state, spool, request, 'agent', 600, now + 10) == now + 3600


def test_indeterminate_or_unsafe_state_never_replaces_an_existing_hold(paths):
    state, spool, request = paths
    foreign = request.parent / 'foreign'
    foreign.write_text('protected content')
    request.symlink_to(foreign)
    with pytest.raises(OSError):
        PRESENT(state, spool, request, 'agent', 600, 100_000)
    assert request.is_symlink() and foreign.read_text() == 'protected content'


@pytest.mark.parametrize('source, seconds', [('foreign', 600), ('agent', 601), ('manual', 86401), ('sequence', -1)])
def test_unrecognized_sources_and_out_of_bounds_expiries_do_not_write(paths, source, seconds):
    state, spool, request = paths
    with pytest.raises(ValueError):
        PRESENT(state, spool, request, source, seconds, 100_000)
    assert not request.exists()
    assert not list(state.iterdir())


def runtime(locations, shells, sessions=None, jobs=None, session_data=None, seen_routes=None):
    session_data = {} if session_data is None else session_data

    def read(route, query: dict[str, str] | None = None):
        if seen_routes is not None:
            seen_routes.append((route, query))
        if route == '/api/session/active':
            return {'data': {} if sessions is None else sessions}
        if route == '/api/experimental/job':
            assert query == {'status': 'running'}
            return {'data': [] if jobs is None else jobs}
        if route == '/api/debug/location':
            return [{'directory': directory} for directory in next(locations)]
        if route.startswith('/api/session/'):
            _, _, _, session_id, leaf = route.split('/')
            record = session_data.get(session_id, {})
            value = record.get(leaf, [])
            if callable(value):
                return value(query)
            return {'data': value}
        assert route == '/api/shell' and query is not None
        directory = query['location[directory]']
        return {'location': {'directory': directory}, 'data': shells[directory]}
    return read


def test_quiet_shell_in_nondefault_location_renews_the_agent_hold(paths):
    state, spool, request = paths
    locations = ['/first', '/second workspace']
    read = runtime(iter([locations, locations]), {
        '/first': [{'status': 'exited'}],
        '/second workspace': [{'status': 'running'}],
    })
    assert REFRESH(state, spool, request, read, 100_000) == 'busy'
    assert request.read_text() == '100600\n'


def test_location_churn_and_incomplete_shell_data_are_not_idle():
    read = runtime(iter([['/first'], ['/first', '/second']]), {'/first': []})
    assert OBSERVE(read) == 'unknown'
    read = runtime(iter([['/first']]), {'/first': [{'status': 'unexpected'}]})
    assert OBSERVE(read) == 'unknown'


def test_idle_or_unavailable_snapshot_never_extends_a_stale_hold(paths):
    state, spool, request = paths
    PRESENT(state, spool, request, 'agent', 600, 100_000)
    read = runtime(iter([['/first'], ['/first']]), {'/first': [{'status': 'exited'}]})
    assert REFRESH(state, spool, request, read, 100_100) == 'idle'
    def unavailable(*_args):
        raise OSError('fixture source unavailable')
    assert REFRESH(state, spool, request, unavailable, 100_120) == 'unknown'
    assert request.read_text() == '100600\n'


def test_quiet_turn_and_background_child_each_hold_without_a_shell():
    assert OBSERVE(runtime(iter([]), {}, sessions={'ses_fixture': {'type': 'running'}})) == 'busy'
    assert OBSERVE(runtime(iter([]), {}, jobs=[{'status': 'running'}])) == 'busy'


def test_native_reader_checks_identity_and_encodes_location_inside_the_request(tmp_path):
    registration = tmp_path / 'service.json'
    registration.write_text('{"pid":200,"url":"http://127.0.0.1:24000","password":"fixture-only"}')
    registration.chmod(0o600)
    seen = []

    def send(target, pid, method, path, authorization, timeout):
        assert target == ('127.0.0.1', 24000)
        assert pid == 200
        assert method == 'GET' and authorization.startswith('Basic ')
        assert 'fixture-only' not in path and timeout > 0
        seen.append(path)
        return {'pid': 200, 'version': '2.3.2'} if path == '/api/info' else {'data': []}

    read = READ_RUNTIME(registration, send=send)
    assert read('/api/shell', {'location[directory]': '/test/a & b'}) == {'data': []}
    assert seen == ['/api/info', '/api/shell?location%5Bdirectory%5D=%2Ftest%2Fa+%26+b']


def test_native_reader_refuses_a_listener_with_the_wrong_owner_identity(tmp_path):
    registration = tmp_path / 'service.json'
    registration.write_text('{"pid":200,"url":"http://127.0.0.1:24000","password":"fixture-only"}')
    registration.chmod(0o600)
    with pytest.raises(ValueError, match='identity'):
        READ_RUNTIME(registration, send=lambda *_: {'pid': 201, 'version': '2.3.2'})


@pytest.mark.parametrize('url', ['http://127.0.0.1:24000/path', 'http://localhost:24000',
                                'http://user@127.0.0.1:24000', 'http://192.0.2.1:24000'])
def test_native_reader_never_connects_to_an_unqualified_endpoint(tmp_path, url):
    registration = tmp_path / 'service.json'
    registration.write_text(f'{{"pid":200,"url":"{url}","password":"fixture-only"}}')
    registration.chmod(0o600)
    with pytest.raises(ValueError, match='loopback'):
        READ_RUNTIME(registration, send=lambda *_: pytest.fail('unqualified connection'))


REASONS = ('none', 'registration', 'peer', 'identity', 'deadline', 'response',
           'location_changed', 'generation_changed', 'publication')


def read_request(conn):
    data = b''
    while b'\r\n\r\n' not in data and (chunk := conn.recv(4096)):
        data += chunk
    return data


def reply(conn, body):
    payload = json.dumps(body).encode()
    conn.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n'
                 b'Content-Length: %d\r\nConnection: close\r\n\r\n' % len(payload) + payload)


def test_credentials_follow_successful_peer_verification(monkeypatch):
    """An HTTP reply cannot attest the listener; only the method token precedes proof."""
    send = HOLD['send_local']
    seen = {}
    with socket.create_server(('127.0.0.1', 0)) as server:
        def serve(conn):
            with conn:
                seen['rest'] = read_request(conn)
                reply(conn, {'pid': 200, 'version': '2.3.2'})

        def verify(_sock, pid, _deadline):
            assert pid == 200
            conn, _ = server.accept()
            conn.settimeout(5)
            seen['before'] = conn.recv(64)
            Thread(target=serve, args=(conn,), daemon=True).start()

        monkeypatch.setitem(send.__globals__, 'verify_connected_peer', verify)
        result = send(server.getsockname(), 200, 'GET', '/api/info', 'Basic fixture-only', 3)
    assert result == {'pid': 200, 'version': '2.3.2'}
    assert seen['before'] == b'GET '
    assert seen['rest'].startswith(b'/api/info HTTP/1.1\r\n')
    assert b'\r\nAuthorization: Basic fixture-only\r\n' in seen['rest']


def test_unverified_listener_receives_only_the_method_token(paths, tmp_path):
    """Another process on the registered endpoint never gets a path, location or credential."""
    state, spool, request = paths
    received = []
    with socket.create_server(('127.0.0.1', 0)) as server, \
            subprocess.Popen(['sleep', '30']) as registered:
        def listen():
            conn, _ = server.accept()
            with conn:
                conn.settimeout(10)
                data = b''
                while chunk := conn.recv(64):
                    data += chunk
                received.append(data)

        thread = Thread(target=listen, daemon=True)
        thread.start()
        registration = tmp_path / 'service.json'
        registration.write_text(json.dumps({
            'pid': registered.pid, 'url': f'http://127.0.0.1:{server.getsockname()[1]}',
            'password': 'fixture-secret'}))
        registration.chmod(0o600)
        note = {'reason': 'none', 'locations': 0}
        try:
            assert HOLD['sample_registered'](state, spool, request, registration, note=note) == 'unknown'
        finally:
            registered.kill()
        thread.join(10)
    assert received == [b'GET ']
    assert note == {'reason': 'peer', 'locations': 0}
    assert not request.exists() or b'idle' not in request.read_bytes()


@pytest.mark.skipif(not hasattr(socket, 'TCP_DEFER_ACCEPT'), reason='Linux listener option')
def test_deferred_accept_listener_completes_a_many_location_idle_observation():
    """Like the native service, accept only after client data; 50 locations fit the deadline."""
    locations = [f'/fixture/location-{index:02}' for index in range(50)]
    shells = []

    def body(path):
        route, _, query = path.partition('?')
        if route == '/api/info':
            return {'pid': os.getpid(), 'version': '2.3.2'}
        if route == '/api/session/active':
            return {'data': {}}
        if route == '/api/experimental/job':
            return {'data': []}
        if route == '/api/debug/location':
            return [{'directory': directory} for directory in locations]
        shells.append(directory := parse_qs(query)['location[directory]'][0])
        return {'location': {'directory': directory}, 'data': [{'status': 'exited'}]}

    with socket.create_server(('127.0.0.1', 0)) as server:
        server.setsockopt(socket.IPPROTO_TCP, socket.TCP_DEFER_ACCEPT, 1)
        server.settimeout(0.2)
        stop = Event()

        def serve():
            while not stop.is_set():
                try:
                    conn, _ = server.accept()
                except TimeoutError:
                    continue
                with conn:
                    conn.settimeout(5)
                    reply(conn, body(read_request(conn).split(b' ', 2)[1].decode()))

        thread = Thread(target=serve, daemon=True)
        thread.start()
        try:
            service = HOLD['Service'](server.getsockname(), os.getpid(), 'Basic fixture-only')
            assert OBSERVE(HOLD['authenticated_reader'](service, HOLD['send_local'])) == 'idle'
        finally:
            stop.set()
            thread.join(5)
    assert sorted(shells) == locations


def test_observer_lost_before_authentication_revokes_idle_but_not_a_hold(paths):
    state, spool, slot = paths
    request = slot.with_name(str(os.getuid()))
    marker = b'idle-v1 ' + b'a' * 32 + b' 123456\n'
    request.write_bytes(marker)
    request.chmod(0o600)
    command = [sys.executable, '-I', str(ROOT / 'dot_local/share/dotfiles-ai/remote-agent-hold.py'),
               '--state', str(state), '--spool', str(spool), '--requests', str(request.parent)]
    sample = [*command, '--registration', str(state / 'missing')]
    env = dict(os.environ, DOTFILES_AI_IDLE_HOLD_ENABLED='1', DOTFILES_AI_IDLE_OBSERVATION_V1='1')
    lost = subprocess.run(sample, env=env, capture_output=True, text=True)
    assert (lost.returncode, lost.stdout.strip()) == (75, 'unknown')
    assert re.fullmatch(r'observation=unknown reason=registration elapsed_ms=\d+ locations=0\n', lost.stderr)
    assert request.read_bytes() == b'0\n'
    deadline = subprocess.check_output([*command, '--manual', '1800'], env=env)
    assert int(deadline) > 0
    info = request.stat()
    assert subprocess.run(sample, env=env, capture_output=True).returncode == 75
    assert request.read_bytes() == deadline
    assert (request.stat().st_ino, request.stat().st_ctime_ns) == (info.st_ino, info.st_ctime_ns)

    for flag in ('DOTFILES_AI_IDLE_HOLD_ENABLED', 'DOTFILES_AI_IDLE_OBSERVATION_V1'):
        request.write_bytes(marker)
        legacy = env.copy()
        del legacy[flag]
        assert subprocess.run(sample, env=legacy, capture_output=True).returncode == 75
        assert request.read_bytes() == marker  # Default-off sampling never writes an idle record.


def test_cli_reports_a_publication_failure_in_one_bounded_line(paths):
    state, _, request = paths
    nested = request.parent / 'private'
    nested.mkdir(mode=0o700)
    command = [sys.executable, '-I', str(ROOT / 'dot_local/share/dotfiles-ai/remote-agent-hold.py'),
               '--state', str(state), '--spool', str(nested), '--requests', str(request.parent),
               '--registration', str(state / 'missing')]
    env = dict(os.environ, DOTFILES_AI_IDLE_HOLD_ENABLED='1', DOTFILES_AI_IDLE_OBSERVATION_V1='1')
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    assert (result.returncode, result.stdout) == (75, 'unknown\n')
    assert re.fullmatch(r'observation=unknown reason=publication elapsed_ms=\d+ locations=0\n', result.stderr)


def test_writers_can_recover_from_a_marker_but_cannot_attest_idle(paths):
    state, spool, request = paths
    request.write_bytes(b'idle-v1 ' + b'1' * 32 + b' 0\n')
    request.chmod(0o600)
    assert PRESENT(state, spool, request, 'sequence', 120, 100_000) == 100120
    assert PRESENT(state, spool, request, 'manual', 1200, 100_001) == 101201
    assert PRESENT(state, spool, request, 'sequence', 0, 100_002) == 101201
    assert PRESENT(state, spool, request, 'manual', 0, 100_003) == 0
    assert request.read_bytes() == b'0\n'


@pytest.mark.parametrize('body', [b'A'*32 + b' 1\n', b'a'*31 + b' 1\n', b'a'*32 + b' 01\n',
                                  b'a'*32 + b' 1', b'a'*32 + b' 1\n0\n', b'a'*32 + b' ' + b'1'*17 + b'\n'])
def test_malformed_marker_is_not_an_empty_deadline(paths, body):
    state, spool, request = paths
    original = b'idle-v1 ' + body
    request.write_bytes(original)
    request.chmod(0o600)
    with pytest.raises(ValueError):
        PRESENT(state, spool, request, 'manual', 60, 100_000)
    assert request.read_bytes() == original


@pytest.fixture
def native(tmp_path, paths):
    """Controlled native API and kernel identity, with independent wall and monotonic clocks."""
    state, spool, request = paths
    proc = tmp_path / 'proc'
    boot = '12345678-abcd-1234-89ab-0123456789ef'
    boot_file = proc / 'sys/kernel/random/boot_id'
    boot_file.parent.mkdir(parents=True)
    boot_file.write_text(boot + '\n')
    stat_file = proc / '42/stat'
    stat_file.parent.mkdir()
    stat_file.write_text('42 (UI ) service) S ' + '0 ' * 18 + '98765 0\n')
    reg = tmp_path / 'registration'
    reg.write_text(json.dumps(dict(pid=42, url='http://127.0.0.1:27000', password='fixture')))
    reg.chmod(0o600)
    clock = {'wall': 100_000, 'start': 1234, 'end': 1258}
    tag = sha256(b'\0'.join(x.encode() for x in
                 ('opencode-idle-v1', boot, str(os.getuid()), '42', '98765'))).hexdigest()[:32]

    def idle(_target, pid, _method, path, _auth, _timeout):
        if path == '/api/info':
            return {'pid': pid, 'version': '2.3.2'}
        if path == '/api/session/active':
            return {'data': {}}
        if path == '/api/experimental/job?status=running':
            return {'data': []}
        assert path == '/api/debug/location'
        return []

    def sample(send=idle, **kwargs):
        clock_ms = iter((clock['start'], clock['end']))
        return HOLD['sample_registered'](state, spool, request, reg, proc=proc, send=send,
                                         wall=lambda: clock['wall'],
                                         monotonic_ns=lambda: next(clock_ms) * 1_000_000, **kwargs)
    return sample, idle, clock, tag, reg, stat_file


@pytest.mark.parametrize('reason', [reason for reason in REASONS if reason != 'publication'])
def test_each_sample_reports_one_bounded_reason(native, reason):
    sample, idle, _, _, reg, stat_file = native
    inventories = iter((['/a'], ['/a', '/b']))

    def send(*args):
        path = args[3]
        if reason == 'identity' and path == '/api/info':
            return {'pid': 41, 'version': '2.3.2'}
        if reason == 'peer' and path == '/api/info':
            raise ConnectionRefusedError('fixture listener absent')
        if reason == 'deadline' and path == '/api/session/active':
            raise TimeoutError('fixture deadline')
        if reason == 'response' and path == '/api/session/active':
            return {'unexpected': {}}
        if reason == 'location_changed' and path == '/api/debug/location':
            return [{'directory': directory} for directory in next(inventories)]
        if reason == 'location_changed' and path.startswith('/api/shell?'):
            return {'location': {'directory': '/a'}, 'data': []}
        if reason == 'generation_changed' and path == '/api/info':
            stat_file.write_bytes(stat_file.read_bytes().replace(b'98765', b'98766'))
        return idle(*args)

    if reason == 'registration':
        reg.unlink()
    note = {'reason': 'none', 'locations': 0}
    expected = ('idle', 'none') if reason == 'none' else ('unknown', reason)
    assert (sample(send, note=note), note['reason']) == expected
    assert note['locations'] == (1 if reason == 'location_changed' else 0)


def test_diagnostic_vocabulary_matches_the_contract_and_plugin():
    spec = (ROOT / 'docs/specs/dotfiles_ai_distribution/features/remote-agent-idle.md').read_text()
    listed = spec.split('`REASON` is one of', 1)[1].split('.', 1)[0]
    assert tuple(re.findall(r'`([a-z_]+)`', listed)) == REASONS
    plugin = ROOT / 'private_dot_config/dotfiles-ai/opencode-idle-hold'
    grammar = re.search(r'reason=\(([a-z_|]+)\)', (plugin / 'diagnostics.ts').read_text())
    assert grammar is not None and tuple(grammar[1].split('|')) == REASONS
    assert 'nextObserverState(state, Boolean(error), stderr)' in (plugin / 'index.ts').read_text()


def test_idle_marker_uses_start_of_complete_sample_and_yields_to_every_deadline(paths, native):
    state, spool, request = paths
    sample, idle, clock, tag, _, _ = native
    assert sample() == 'idle'
    assert request.read_text() == f'idle-v1 {tag} 1234\n'
    def busy(*args):
        if args[3] == '/api/session/active':
            return {'data': {'ses_fixture': {'type': 'running'}}}
        if args[3].startswith('/api/session/ses_fixture/'):
            return {'data': []}
        return idle(*args)
    assert sample(busy) == 'busy' and request.read_bytes() == b'100600\n'
    PRESENT(state, spool, request, 'manual', 1800, clock['wall'])
    assert sample() == 'idle' and request.read_bytes() == b'101800\n'
    clock['wall'] += 1800
    clock['start'] = clock['end'] = 1_801_234
    assert sample() == 'idle' and request.read_text() == f'idle-v1 {tag} 1801234\n'


@pytest.mark.parametrize(('start', 'end', 'outcome'), [(50, 90_050, 'idle'), (50, 90_051, 'unknown'),
                                                       (50, 49, 'unknown'), (10**16, 10**16, 'unknown')])
def test_unusable_sample_clock_cannot_certify_idle(paths, native, start, end, outcome):
    sample, _, clock, tag, _, _ = native
    clock.update(start=start, end=end)
    assert sample() == outcome
    assert paths[2].read_text() == (f'idle-v1 {tag} {start}\n' if outcome == 'idle' else '0\n')


@pytest.mark.parametrize('change', ['pid-reuse', 'registration-rotation', 'vanished'])
def test_changed_generation_or_binding_during_observation_revokes_previous_idle(paths, native, change):
    sample, idle, _, _, reg, stat_file = native
    assert sample() == 'idle'
    def replace(*args):
        if args[3] == '/api/info':
            if change == 'pid-reuse':
                stat_file.write_bytes(stat_file.read_bytes().replace(b'98765', b'98766'))
            elif change == 'registration-rotation':
                reg.write_bytes(reg.read_bytes().replace(b'fixture', b'rotated'))
            else:
                stat_file.unlink()
        return idle(*args)
    assert sample(replace) == 'unknown' and paths[2].read_bytes() == b'0\n'


def test_slow_sample_cannot_hide_a_concurrent_writer_or_restore_idle_after_loss(paths, native):
    state, spool, request = paths
    sample, idle, clock, _, _, _ = native
    reading, finish, requested = Event(), Event(), Event()
    def slow_idle(*args):
        if args[3] == '/api/info':
            reading.set()
            assert finish.wait(5)
        return idle(*args)
    def lost(*_):
        raise OSError('observer unavailable')
    def later_sample():
        requested.set()
        return sample(lost)
    with ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(sample, slow_idle)
        assert reading.wait(5)
        try:
            second = pool.submit(later_sample)
            assert requested.wait(5)
            # Both source changes must complete while authenticated observation is blocked.
            assert pool.submit(PRESENT, state, spool, request, 'sequence', 600, clock['wall']).result(3) == 100600
            assert pool.submit(PRESENT, state, spool, request, 'manual', 300, clock['wall']).result(3) == 100600
            assert pool.submit(PRESENT, state, spool, request, 'sequence', 0, clock['wall']).result(3) == 100300
        finally:
            finish.set()
        assert first.result(5) == 'idle' and second.result(5) == 'unknown'
    assert request.read_bytes() == b'100300\n'
    clock['wall'] = 100300
    with ThreadPoolExecutor(max_workers=2) as pool:
        reading.clear(); finish.clear(); requested.clear()
        first = pool.submit(sample, slow_idle)
        assert reading.wait(5)
        second = pool.submit(later_sample)
        assert requested.wait(5)
        finish.set()
        assert first.result(5) == 'idle' and second.result(5) == 'unknown'
    assert request.read_bytes() == b'0\n'


def test_interrupted_publication_cannot_replace_or_refresh_previous_record(paths, native, monkeypatch):
    sample, _, clock, _, _, _ = native
    assert sample() == 'idle'
    request = paths[2]
    token = request.read_bytes(), request.stat().st_ino, request.stat().st_mtime_ns
    clock.update(start=7777, end=7780)
    replace = os.replace
    def interrupt(src, dest):
        if dest == request:
            raise OSError('fixture publication interrupted')
        replace(src, dest)
    monkeypatch.setattr(os, 'replace', interrupt)
    with pytest.raises(OSError, match='interrupted'):
        sample()
    assert (request.read_bytes(), request.stat().st_ino, request.stat().st_mtime_ns) == token
    assert not list(paths[1].iterdir())


def test_presenter_digest_remains_pinned_for_host_writers():
    presenter = ROOT / 'dot_local/share/dotfiles-ai/remote-agent-hold.py'
    assert sha256(presenter.read_bytes()).hexdigest() == (
        'c6d26df04ff08b89c370ce7f1c519a1e8d87a2a124903ddf2bdef6b1d4b62f39'
    )


def test_heartbeat_tick_is_inert_without_complete_opt_in(tmp_path):
    tick = ROOT / 'dot_local/share/dotfiles-ai/opencode-idle-hold-tick.py'
    assert tick.is_file()
    base = {
        'HOME': str(tmp_path),
        'DOTFILES_AI_IDLE_HOLD_ENABLED': '1',
        'DOTFILES_AI_IDLE_HOLD_STATE': str(tmp_path / 'state'),
        'DOTFILES_AI_IDLE_HOLD_SPOOL': str(tmp_path / 'spool'),
        'DOTFILES_AI_IDLE_HOLD_REQUESTS': str(tmp_path / 'requests'),
        'DOTFILES_AI_IDLE_HOLD_REGISTRATION': str(tmp_path / 'service.json'),
    }
    for change in (
        {'DOTFILES_AI_IDLE_HOLD_ENABLED': '0'},
        {'DOTFILES_AI_IDLE_HOLD_ENABLED': ''},
        {'DOTFILES_AI_IDLE_HOLD_STATE': 'relative/state'},
        {'DOTFILES_AI_IDLE_HOLD_REGISTRATION': ''},
    ):
        result = subprocess.run(
            [sys.executable, '-I', str(tick)],
            env=base | change, text=True, capture_output=True, check=False,
        )
        assert result.returncode == 0
        assert result.stdout == '' and result.stderr == ''
    assert not list(tmp_path.iterdir())


def test_heartbeat_tick_publishes_zero_location_marker_and_logs_only_state_transitions(tmp_path):
    from http.server import BaseHTTPRequestHandler, HTTPServer

    tick_path = ROOT / 'dot_local/share/dotfiles-ai/opencode-idle-hold-tick.py'
    assert tick_path.is_file()
    tick = runpy.run_path(str(tick_path))
    steps = [
        (False, 'observation=idle reason=none elapsed_ms=812 locations=0\n'),
        (True, 'observation=unknown reason=deadline elapsed_ms=15012 locations=0\n'),
        (True, 'observation=unknown reason=deadline elapsed_ms=15020 locations=0\n'),
        (False, 'observation=idle reason=none elapsed_ms=8100 locations=0\n'),
        (False, 'observation=busy reason=none elapsed_ms=900 locations=0\n'),
        (True, 'Traceback: /home/fixture/private observation=unknown reason=peer elapsed_ms=3 locations=0\n'),
        (False, 'fixture-unparsed-output\n'),
    ]
    state_name = 'ok'
    messages = []
    for failed, stderr in steps:
        state_name, message = tick['next_observer_state'](state_name, failed, stderr)
        messages.append(message)
    assert messages == [
        None,
        'OpenCode idle hold unavailable (reason=deadline, elapsed_ms=15012, locations=0)',
        None,
        'OpenCode idle observation slow (elapsed_ms=8100 of 15000, locations=0)',
        'OpenCode idle hold restored (elapsed_ms=900, locations=0)',
        'OpenCode idle hold unavailable (reason=unreported)',
        'OpenCode idle hold restored',
    ]

    home = tmp_path / 'home'
    share = home / '.local/share/dotfiles-ai'
    share.mkdir(parents=True, mode=0o700)
    (share / 'remote-agent-hold.py').write_bytes(
        (ROOT / 'dot_local/share/dotfiles-ai/remote-agent-hold.py').read_bytes()
    )
    state, spool, requests = (tmp_path / name for name in ('state', 'spool', 'requests'))
    for directory in (state, spool, requests):
        directory.mkdir(mode=0o700)

    class ZeroLocations(BaseHTTPRequestHandler):
        def log_message(self, format: str, *_args: object) -> None:
            pass

        def do_GET(self):
            bodies = {
                '/api/info': {'pid': os.getpid(), 'version': '2.4.6'},
                '/api/session/active': {'data': {}},
                '/api/debug/location': [],
                '/api/experimental/job?status=running': {'data': []},
            }
            payload = json.dumps(bodies[self.path]).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    registration = tmp_path / 'service.json'
    env = {
        'HOME': str(home),
        'DOTFILES_AI_IDLE_HOLD_ENABLED': '1',
        'DOTFILES_AI_IDLE_HOLD_OBSERVATION_V1': '1',
        'DOTFILES_AI_IDLE_HOLD_V1_IGNORE': '1',
        'DOTFILES_AI_IDLE_OBSERVATION_V1': '1',
        'DOTFILES_AI_IDLE_HOLD_STATE': str(state),
        'DOTFILES_AI_IDLE_HOLD_SPOOL': str(spool),
        'DOTFILES_AI_IDLE_HOLD_REQUESTS': str(requests),
        'DOTFILES_AI_IDLE_HOLD_REGISTRATION': str(registration),
    }
    slot = requests / str(os.getuid())
    with HTTPServer(('127.0.0.1', 0), ZeroLocations) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            registration.write_text(json.dumps({
                'pid': os.getpid(),
                'url': f'http://127.0.0.1:{server.server_port}',
                'password': 'fixture-zero-location-password',
            }))
            registration.chmod(0o600)
            first = subprocess.run([sys.executable, '-I', str(tick_path)],
                                   env=env, text=True, capture_output=True, check=False)
            assert first.returncode == 0 and first.stderr == ''
            assert re.fullmatch(r'idle-v1 [0-9a-f]{32} \d+\n', slot.read_text())

            registration.unlink()
            second = subprocess.run([sys.executable, '-I', str(tick_path)],
                                    env=env, text=True, capture_output=True, check=False)
            assert second.returncode == 0
            assert slot.read_bytes() == b'0\n'
            assert re.fullmatch(
                r'OpenCode idle hold unavailable \(reason=registration, elapsed_ms=\d+, locations=0\)\n',
                second.stderr,
            )
            third = subprocess.run([sys.executable, '-I', str(tick_path)],
                                   env=env, text=True, capture_output=True, check=False)
            assert third.returncode == 0 and third.stderr == ''

            registration.write_text(json.dumps({
                'pid': os.getpid(),
                'url': f'http://127.0.0.1:{server.server_port}',
                'password': 'fixture-zero-location-password',
            }))
            registration.chmod(0o600)
            fourth = subprocess.run([sys.executable, '-I', str(tick_path)],
                                   env=env, text=True, capture_output=True, check=False)
            assert fourth.returncode == 0
            assert re.fullmatch(
                r'OpenCode idle hold restored \(elapsed_ms=\d+, locations=0\)\n',
                fourth.stderr,
            )
            assert re.fullmatch(r'idle-v1 [0-9a-f]{32} \d+\n', slot.read_text())
        finally:
            server.shutdown()
            worker.join()


def _blocked_session(kind, message_id='msg_1', call_id='call_1', extra_content=()):
    permission = (
        [{'id': 'perm_1', 'source': {'type': 'tool', 'messageID': message_id, 'id': call_id}}]
        if kind == 'permission' else []
    )
    form = (
        [{'id': 'form_1', 'metadata': {'tool': {'messageID': message_id, 'id': call_id}}}]
        if kind == 'form' else []
    )
    content = [
        {'type': 'tool', 'id': call_id, 'executed': False, 'state': {'status': 'running'}},
        *extra_content,
    ]
    return {
        'inbox': [],
        'permission': permission,
        'form': form,
        'message': [{
            'id': message_id,
            'type': 'assistant',
            'time': {'created': 1_700_000_000, 'streamed': 1_700_000_001, 'completed': None},
            'content': content,
        }],
    }


@pytest.mark.parametrize('cases', [
    {'ses_perm1': _blocked_session('permission')},
    {'ses_form1': _blocked_session('form', message_id='msg_2', call_id='call_2')},
    {
        'ses_perm1': _blocked_session('permission', message_id='msg_1', call_id='call_1'),
        'ses_form2': _blocked_session('form', message_id='msg_2', call_id='call_2'),
    },
])
def test_prompt_blocked_sessions_classify_idle_and_publish_marker(paths, native, cases):
    _, _, request = paths
    sample, idle, _, tag, _, _ = native

    def send(*args):
        path = args[3]
        if path == '/api/session/active':
            return {'data': {sid: {'type': 'running'} for sid in cases}}
        if path.startswith('/api/session/'):
            route, _, query = path.partition('?')
            _, _, _, sid, leaf = route.split('/')
            if leaf == 'message':
                assert query == 'limit=1'
            else:
                assert query == ''
            return {'data': cases[sid][leaf]}
        return idle(*args)

    assert sample(send) == 'idle'
    assert request.read_text() == f'idle-v1 {tag} 1234\n'


def test_unblocked_and_transitioning_sessions_stay_busy_and_short_circuit():
    # Empty blocker set short-circuits to busy without fetching /message.
    short_seen = []
    short_read = runtime(
        iter([]), {},
        sessions={'ses_active1': {'type': 'running'}},
        session_data={'ses_active1': {'inbox': [], 'permission': [], 'form': []}},
        seen_routes=short_seen,
    )
    assert OBSERVE(short_read) == 'busy'
    assert not any(route.endswith('/message') for route, _ in short_seen)

    # Non-empty inbox short-circuits to busy before /message.
    inbox_seen = []
    inbox_data = _blocked_session('permission') | {'inbox': [{'id': 'inb_1'}]}
    inbox_read = runtime(
        iter([]), {},
        sessions={'ses_inbox1': {'type': 'running'}},
        session_data={'ses_inbox1': inbox_data},
        seen_routes=inbox_seen,
    )
    assert OBSERVE(inbox_read) == 'busy'
    assert not any(route.endswith('/message') for route, _ in inbox_seen)

    # Non-dict permission/form entry fails safe as busy without reading /message.
    nondict_seen = []
    nondict_perm = _blocked_session('permission') | {'permission': ['not-a-dict']}
    nondict_read = runtime(
        iter([]), {},
        sessions={'ses_nondict': {'type': 'running'}},
        session_data={'ses_nondict': nondict_perm},
        seen_routes=nondict_seen,
    )
    assert OBSERVE(nondict_read) == 'busy'
    assert not any(route.endswith('/message') for route, _ in nondict_seen)

    # Parallel sibling running tool without matching blocker stays busy.
    parallel = _blocked_session(
        'permission',
        extra_content=[{'type': 'tool', 'id': 'call_sibling', 'executed': False, 'state': {'status': 'running'}}],
    )
    assert OBSERVE(runtime(
        iter([]), {},
        sessions={'ses_par1': {'type': 'running'}},
        session_data={'ses_par1': parallel},
    )) == 'busy'

    # Non-tool running content stays busy.
    non_tool = _blocked_session(
        'permission',
        extra_content=[{'type': 'reasoning', 'id': 'r_1', 'state': {'status': 'running'}}],
    )
    assert OBSERVE(runtime(
        iter([]), {},
        sessions={'ses_nontool': {'type': 'running'}},
        session_data={'ses_nontool': non_tool},
    )) == 'busy'

    # Unstreamed turn (missing or bool streamed), completed message, non-assistant, or zero running items stay busy.
    for mutate in (
        lambda m: m['time'].pop('streamed'),
        lambda m: m['time'].__setitem__('streamed', True),
        lambda m: m['time'].__setitem__('completed', 1_700_000_009),
        lambda m: m.__setitem__('type', 'user'),
        lambda m: m.__setitem__('content', [{'type': 'tool', 'id': 'call_1', 'state': {'status': 'completed'}}]),
    ):
        record = _blocked_session('permission')
        mutate(record['message'][0])
        assert OBSERVE(runtime(
            iter([]), {},
            sessions={'ses_trans': {'type': 'running'}},
            session_data={'ses_trans': record},
        )) == 'busy'

    # Mixed multi-session: one prompt-blocked + one unblocked stays busy.
    assert OBSERVE(runtime(
        iter([]), {},
        sessions={'ses_blocked1': {'type': 'running'}, 'ses_active2': {'type': 'running'}},
        session_data={
            'ses_blocked1': _blocked_session('permission'),
            'ses_active2': {'inbox': [], 'permission': [], 'form': []},
        },
    )) == 'busy'

    # Prompt-blocked session still yields busy when a job or location shell is running.
    blocked = {'ses_perm1': _blocked_session('permission')}
    assert OBSERVE(runtime(
        iter([]), {},
        sessions={'ses_perm1': {'type': 'running'}},
        jobs=[{'status': 'running'}],
        session_data=blocked,
    )) == 'busy'
    assert OBSERVE(runtime(
        iter([['/work'], ['/work']]),
        {'/work': [{'status': 'running'}]},
        sessions={'ses_perm1': {'type': 'running'}},
        session_data=blocked,
    )) == 'busy'


def test_session_route_allowlist_cap_404_and_malformed_shapes_fail_unknown(tmp_path):
    # Invalid session IDs return unknown.
    for bad_id in ('fixture', 'ses_', 'ses_../x', 'ses_a/b', 'ses_a?x=1', 'ses_bad-id'):
        assert OBSERVE(runtime(iter([]), {}, sessions={bad_id: {'type': 'running'}})) == 'unknown'

    # > 64 active sessions return unknown.
    too_many = {f'ses_{i}': {'type': 'running'} for i in range(65)}
    assert OBSERVE(runtime(iter([]), {}, sessions=too_many)) == 'unknown'

    # Mid-sample 404 (OSError) returns unknown with bounded reason and no session ID leakage.
    def vanished(_query):
        raise OSError('local OpenCode response unavailable')

    note = {'reason': 'none', 'locations': 0}
    assert OBSERVE(runtime(
        iter([]), {},
        sessions={'ses_secret123': {'type': 'running'}},
        session_data={'ses_secret123': {'inbox': [], 'permission': vanished}},
    ), note) == 'unknown'
    assert note == {'reason': 'response', 'locations': 0}

    # Malformed envelopes and content shapes return unknown.
    for bad_data in (
        {'inbox': 'not-a-list'},
        {'inbox': [], 'permission': 'not-a-list', 'form': []},
        {'inbox': [], 'permission': [], 'form': {}},
        _blocked_session('permission') | {'message': []},
        _blocked_session('permission') | {'message': ['not-a-dict']},
        _blocked_session('permission') | {'message': [{
            'id': 'msg_1', 'type': 'assistant',
            'time': {'streamed': 1, 'completed': None},
            'content': 'not-a-list',
        }]},
        _blocked_session('permission') | {'message': [{
            'id': 'msg_1', 'type': 'assistant',
            'time': {'streamed': 1, 'completed': None},
            'content': ['not-a-dict'],
        }]},
    ):
        assert OBSERVE(runtime(
            iter([]), {},
            sessions={'ses_malformed1': {'type': 'running'}},
            session_data={'ses_malformed1': bad_data},
        )) == 'unknown'

    # authenticated_reader enforces exact session route allowlist and query shapes.
    reg = tmp_path / 'service.json'
    reg.write_text('{"pid":200,"url":"http://127.0.0.1:24000","password":"fixture-only"}')
    reg.chmod(0o600)
    read = READ_RUNTIME(reg, send=lambda *_args: {'pid': 200, 'version': '2.5.1', 'data': []})
    for route, query in (
        ('/api/session/ses_abc123/inbox', None),
        ('/api/session/ses_abc123/permission', None),
        ('/api/session/ses_abc123/form', None),
        ('/api/session/ses_abc123/message', {'limit': '1'}),
    ):
        assert read(route, query)['data'] == []
    for route, query in (
        ('/api/session/ses_abc123/inbox', {'limit': '1'}),
        ('/api/session/ses_abc123/permission', {'a': '1'}),
        ('/api/session/ses_abc123/form', {}),
        ('/api/session/ses_abc123/message', None),
        ('/api/session/ses_abc123/message', {'limit': '2'}),
        ('/api/session/ses_abc123/shell', None),
        ('/api/session/bad_id/inbox', None),
        ('/api/session/ses_../inbox', None),
    ):
        with pytest.raises(ValueError, match='activity route'):
            read(route, query)


def test_oversized_session_response_fails_unknown_with_bounded_stderr(paths, tmp_path):
    state, spool, slot = paths
    request = slot.with_name(str(os.getuid()))
    oversized = b'{"data":[{"id":"msg_1","blob":"' + b'x' * (1_048_576 + 64) + b'"}]}'

    with socket.create_server(('127.0.0.1', 0)) as server:
        server.settimeout(0.2)
        stop = Event()

        def serve():
            while not stop.is_set():
                try:
                    conn, _ = server.accept()
                except TimeoutError:
                    continue
                with conn:
                    conn.settimeout(5)
                    path = read_request(conn).split(b' ', 2)[1].decode()
                    if path == '/api/info':
                        reply(conn, {'pid': os.getpid(), 'version': '2.5.1'})
                    elif path == '/api/session/active':
                        reply(conn, {'data': {'ses_oversized99': {'type': 'running'}}})
                    elif path == '/api/session/ses_oversized99/inbox':
                        reply(conn, {'data': []})
                    elif path == '/api/session/ses_oversized99/permission':
                        reply(conn, {'data': [{'source': {'type': 'tool', 'messageID': 'msg_1', 'id': 'call_1'}}]})
                    elif path == '/api/session/ses_oversized99/form':
                        reply(conn, {'data': []})
                    else:
                        conn.sendall(
                            b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n'
                            b'Content-Length: %d\r\nConnection: close\r\n\r\n' % len(oversized) + oversized
                        )

        thread = Thread(target=serve, daemon=True)
        thread.start()
        try:
            reg = tmp_path / 'service.json'
            reg.write_text(json.dumps({
                'pid': os.getpid(),
                'url': f'http://127.0.0.1:{server.getsockname()[1]}',
                'password': 'fixture-oversized-password',
            }))
            reg.chmod(0o600)
            command = [
                sys.executable, '-I', str(ROOT / 'dot_local/share/dotfiles-ai/remote-agent-hold.py'),
                '--state', str(state), '--spool', str(spool), '--requests', str(request.parent),
                '--registration', str(reg),
            ]
            env = dict(os.environ, DOTFILES_AI_IDLE_HOLD_ENABLED='1', DOTFILES_AI_IDLE_OBSERVATION_V1='1')
            result = subprocess.run(command, env=env, capture_output=True, text=True, check=False)
        finally:
            stop.set()
            thread.join(5)

    assert (result.returncode, result.stdout) == (75, 'unknown\n')
    assert re.fullmatch(r'observation=unknown reason=response elapsed_ms=\d+ locations=0\n', result.stderr)
    assert 'ses_oversized99' not in result.stderr
    assert not request.exists() or b'idle' not in request.read_bytes()
