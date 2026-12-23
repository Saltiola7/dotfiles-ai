"""Linux process/endpoint snapshots with an injected monotonic clock; never signal a process."""
import os
from pathlib import Path
import runpy
import shutil

import pytest

from test_remote_personalisation import ROOT

WATCH = runpy.run_path(str(ROOT / 'dot_local/share/dotfiles-ai/remote-agent-watchdog.py'))
HEADER = 'sl local_address rem_address st tx_queue rx_queue tr tm->when retrnsmt uid timeout inode\n'


@pytest.fixture
def host(tmp_path):
    class Host:
        runtime = tmp_path / 'runtime'
        proc = tmp_path / 'proc'
        binary = tmp_path / 'opencode'

        def process(self, pid, started, role):
            directory = self.proc / str(pid)
            directory.mkdir(exist_ok=True)
            exe = directory / 'exe'
            if not exe.exists():
                exe.symlink_to(self.binary)
            (directory / 'fd').mkdir(exist_ok=True)
            (directory / 'stat').write_text(f'{pid} (client (fixture)) S ' + '0 ' * 18 + f'{started} 0\n')
            (directory / 'cmdline').write_bytes(b'opencode\0' + role)

        def listener(self, port, inode):
            local = f'0100007F:{port:04X}'
            peer = '0100007F:C001'
            (self.proc / 'net/tcp').write_text(
                HEADER + (f'0: {local} 00000000:0000 0A 0 0 0 {os.getuid()} 0 {inode}\n'
                              f'1: {local} {peer} 01 0 0 0 {os.getuid()} 0 102\n'
                              f'2: {peer} {local} 01 0 0 0 {os.getuid()} 0 101\n' if port else '')
            )

        def sample(self, previous, at):
            return WATCH['sample'](self.runtime, self.binary, previous, at, self.proc)

        def register(self):
            WATCH['register_attach'](self.runtime, self.binary, 100, 200, 24000, self.proc)

    h = Host()
    h.runtime.mkdir(mode=0o700)
    h.binary.write_bytes(b'fixture')
    (h.proc / 'net').mkdir(parents=True)
    (h.proc / 'net/tcp6').write_text(HEADER)
    (h.proc / 'sys/kernel/random').mkdir(parents=True)
    (h.proc / 'sys/kernel/random/boot_id').write_text('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa\n')
    h.process(100, 10, b'--server\0http://127.0.0.1:24000\0--session\0fixture-private-id\0')
    h.process(200, 20, b'serve\0--service\0')
    (h.proc / '200/fd/4').symlink_to('socket:[90]')
    (h.proc / '200/fd/5').symlink_to('socket:[102]')
    (h.proc / '100/fd/4').symlink_to('socket:[101]')
    h.listener(24000, 90)
    return h


def test_live_registered_attach_absent_for_ten_minutes_is_only_reported(host):
    host.register()
    prev, report = host.sample({}, 0)
    assert report['healthy'] == 1 and not report['retained']
    shutil.rmtree(host.proc / '200')
    host.listener(0, 0)
    for minute in range(11):
        prev, report = host.sample(prev, 60 + 60 * minute)
        assert report['retained'] == (minute == 10)
        assert report['pending'] == (minute < 10)
    # Read-only disposition; the native client is still there.
    assert (host.proc / '100/stat').exists()
    assert 'fixture-private-id' not in repr(report)
    host.process(201, 21, b'serve\0--service\0')
    host.listener(24000, 91)
    prev, report = host.sample(prev, 721)
    assert not prev and report['unverified'] == 1 and not report['retained']


def test_gaps_and_pid_reuse_reset_absence_without_claiming_recovery(host):
    host.register()
    shutil.rmtree(host.proc / '200')
    host.listener(0, 0)
    prev, _ = host.sample({}, 10)
    prev, report = host.sample(prev, 610)
    assert report['pending'] == 1 and not report['retained']
    host.process(100, 11, b'--server\0http://127.0.0.1:24000\0')
    prev, report = host.sample(prev, 670)
    assert not prev and report['unverified'] == 1


def test_legacy_attach_and_uncertain_service_never_count_as_healthy(host):
    _, report = host.sample({}, 60)
    assert report['unverified'] == 1 and report['healthy'] == 0
    host.register()
    host.listener(0, 0)  # Original service still exists; endpoint alone cannot prove absence.
    prev, report = host.sample({}, 120)
    assert not prev and report['unverified'] == 1
    host.process(100, 10, b'--server\0http://127.0.0.1:24001\0')
    _, report = host.sample({}, 180)
    assert report['unverified'] == 1 and not report['healthy']


def test_stale_or_partial_sample_is_unavailable(host):
    host.register()
    _, report = host.sample({}, 60)
    WATCH['save_report'](host.runtime, report)
    assert WATCH['status'](host.runtime, 120, host.proc) == report
    assert set(WATCH['public_counts'](report)) == {'status', 'healthy', 'pending', 'retained', 'unverified'}
    assert WATCH['status'](host.runtime, 151, host.proc)['status'] == 'unavailable'
    (host.proc / 'net/tcp').unlink()
    prev, unavailable = host.sample({}, 180)
    assert not prev and unavailable['status'] == 'unavailable'


def test_live_connection_requires_the_same_service_image_and_both_socket_owners(host):
    host.register()
    (host.proc / '100/fd/4').unlink()
    _, report = host.sample({}, 10)
    assert report['unverified'] == 1 and not report['healthy']
    (host.proc / '100/fd/4').symlink_to('socket:[101]')
    # exec preserves PID, start time and inherited open sockets.
    other = host.binary.with_name('ordinary-work')
    other.write_bytes(b'fixture')
    service = host.proc / '200/exe'
    service.unlink()
    service.symlink_to(other)
    _, report = host.sample({}, 20)
    assert report['unverified'] == 1 and not report['healthy']


def test_empty_network_observation_cannot_advance_an_absence_window(host):
    host.register()
    shutil.rmtree(host.proc / '200')
    host.listener(0, 0)
    prev, report = host.sample({}, 60)
    assert report['pending'] == 1
    (host.proc / 'net/tcp').write_text('')
    prev, report = host.sample(prev, 120)
    assert report['status'] == 'unavailable' and not prev


def test_binary_upgrade_keeps_old_attachment_visible_for_owner(host):
    host.register()
    old = host.binary.rename(host.binary.with_suffix('.previous'))
    for proc_id in ('100', '200'):
        exe = host.proc / proc_id / 'exe'
        exe.unlink()
        exe.symlink_to(old)
    host.binary.write_bytes(b'new fixture')
    _, report = host.sample({}, 60)
    assert report['unverified'] == 1 and not report['healthy']


def test_protected_sibling_does_not_hide_other_clients_or_gain_clearance(host, monkeypatch):
    host.register()
    private = host.proc / '301'
    private.mkdir()
    (private / 'cmdline').write_bytes(b'(sd-pam)\0')
    original = os.readlink
    def protected(path, *args, **kwargs):
        if Path(path) == private / 'exe':
            raise PermissionError('private fixture process')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(os, 'readlink', protected)
    _, report = host.sample({}, 10)
    assert report['healthy'] == 1 and not report['unverified']
    # Reading the executable is required for positive attribution. A client
    # launcher hint alone can only add uncertainty, never a healthy client.
    (private / 'cmdline').write_bytes(b'/unverified/opencode\0--server\0')
    _, report = host.sample({}, 20)
    assert report['healthy'] == 1 and report['unverified'] == 1
    (private / 'cmdline').write_bytes(b'')
    _, report = host.sample({}, 30)
    assert report['healthy'] == 1 and report['unverified'] == 1


def test_receipts_are_user_private_and_disappear_after_client_exits(host):
    host.register()
    receipts = list((host.runtime / 'dotfiles-ai-opencode-watchdog').glob('*.attach'))
    assert len(receipts) == 1 and receipts[0].stat().st_mode & 0o077 == 0
    assert b'fixture-private-id' not in receipts[0].read_bytes()
    shutil.rmtree(host.proc / '100')
    _, report = host.sample({}, 60)
    assert report['status'] == 'ok' and not any(report[k] for k in ('healthy', 'unverified', 'pending', 'retained'))
    assert not receipts[0].exists()


def test_reconnected_client_after_same_binary_service_restart_is_healthy(host):
    host.register()
    prev, report = host.sample({}, 0)
    assert report['healthy'] == 1 and not report['unverified']
    # Service exits and stays absent past the 10-minute retention boundary.
    shutil.rmtree(host.proc / '200')
    host.listener(0, 0)
    for minute in range(11):
        prev, report = host.sample(prev, 60 + 60 * minute)
    assert report['retained'] == 1 and not report['healthy']
    # Managed service restarts under a new PID on the same loopback port with the same binary.
    host.process(201, 21, b'serve\0--service\0--hostname\0127.0.0.1\0--port\024000\0')
    (host.proc / '201/fd/4').symlink_to('socket:[91]')
    (host.proc / '201/fd/5').symlink_to('socket:[102]')
    host.listener(24000, 91)
    prev, report = host.sample(prev, 720)
    assert not prev and report['healthy'] == 1 and not report['unverified'] and not report['retained']


def test_restarted_listener_must_be_same_binary_managed_service_and_connected(host):
    host.register()
    shutil.rmtree(host.proc / '200')
    host.listener(24000, 91)

    # Non-service serve invocation cannot verify a reconnected client.
    host.process(201, 21, b'serve\0--hostname\0127.0.0.1\0')
    (host.proc / '201/fd/4').symlink_to('socket:[91]')
    (host.proc / '201/fd/5').symlink_to('socket:[102]')
    _, report = host.sample({}, 60)
    assert report['unverified'] == 1 and not report['healthy']

    # Managed service role without an established peer socket with the client stays unverified.
    host.process(201, 21, b'serve\0--service\0')
    (host.proc / '201/fd/5').unlink()
    _, report = host.sample({}, 120)
    assert report['unverified'] == 1 and not report['healthy']

    # Different executable on the replacement PID stays unverified.
    (host.proc / '201/fd/5').symlink_to('socket:[102]')
    other = host.binary.with_name('ordinary-work')
    other.write_bytes(b'fixture')
    (host.proc / '201/exe').unlink()
    (host.proc / '201/exe').symlink_to(other)
    _, report = host.sample({}, 180)
    assert report['unverified'] == 1 and not report['healthy']

    # Extra unowned/foreign listener on the same port fails closed.
    (host.proc / '201/exe').unlink()
    (host.proc / '201/exe').symlink_to(host.binary)
    local = f'0100007F:{24000:04X}'
    peer = '0100007F:C001'
    (host.proc / 'net/tcp').write_text(
        HEADER
        + f'0: {local} 00000000:0000 0A 0 0 0 {os.getuid()} 0 91\n'
        + f'1: {local} 00000000:0000 0A 0 0 0 {os.getuid() + 1} 0 99\n'
        + f'2: {local} {peer} 01 0 0 0 {os.getuid()} 0 102\n'
        + f'3: {peer} {local} 01 0 0 0 {os.getuid()} 0 101\n'
    )
    _, report = host.sample({}, 240)
    assert report['unverified'] == 1 and not report['healthy']

    # Binary upgrade (client still on previous inode, replacement server on new inode) fails closed.
    host.listener(24000, 91)
    old = host.binary.rename(host.binary.with_suffix('.previous'))
    (host.proc / '100/exe').unlink()
    (host.proc / '100/exe').symlink_to(old)
    host.binary.write_bytes(b'new fixture')
    (host.proc / '201/exe').unlink()
    (host.proc / '201/exe').symlink_to(host.binary)
    _, report = host.sample({}, 300)
    assert report['unverified'] == 1 and not report['healthy']


def test_live_original_generation_never_falls_back_to_sibling_service(host):
    host.register()
    # Original PID 200 stays alive with a swapped binary while PID 201 holds the port.
    other = host.binary.with_name('ordinary-work')
    other.write_bytes(b'fixture')
    (host.proc / '200/exe').unlink()
    (host.proc / '200/exe').symlink_to(other)
    host.process(201, 21, b'serve\0--service\0')
    (host.proc / '201/fd/4').symlink_to('socket:[91]')
    (host.proc / '201/fd/5').symlink_to('socket:[102]')
    host.listener(24000, 91)
    _, report = host.sample({}, 60)
    assert report['unverified'] == 1 and not report['healthy']
