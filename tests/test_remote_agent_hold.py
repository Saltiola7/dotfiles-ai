"""Fixture-only tests for the per-user OpenCode keep-awake presenter."""
from concurrent.futures import ThreadPoolExecutor
import os
import runpy
import subprocess
import sys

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


def runtime(locations, shells, sessions=None, jobs=None):
    def read(route, query=None):
        if route == '/api/session/active':
            return {'data': {} if sessions is None else sessions}
        if route == '/api/experimental/job':
            assert query == {'status': 'running'}
            return {'data': [] if jobs is None else jobs}
        if route == '/api/debug/location':
            return [{'directory': directory} for directory in next(locations)]
        assert route == '/api/shell'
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


def test_no_authorization_sent_before_connected_peer_is_verified(monkeypatch):
    """An HTTP reply cannot by itself attest the identity of the listener."""
    send = HOLD['send_local']
    events = []

    class Connection:
        sock = object()

        def __init__(self, *_args, **_kwargs): pass
        def connect(self): events.append('connect')
        def request(self, *_args, **_kwargs): pytest.fail('sent authorization before proving peer')
        def close(self): events.append('close')

    def reject(_sock, pid, _deadline):
        assert pid == 200
        events.append('verify')
        raise ValueError('connected peer identity unavailable')

    monkeypatch.setitem(send.__globals__, 'HTTPConnection', Connection)
    monkeypatch.setitem(send.__globals__, 'verify_connected_peer', reject)
    with pytest.raises(ValueError, match='peer'):
        send(('127.0.0.1', 24000), 200, 'GET', '/api/info', 'fixture', 3)
    assert events == ['connect', 'verify', 'close']
