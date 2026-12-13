#!/usr/bin/env python3
"""Root-run F01 check on a disposable privileged runner ONLY; never on a live host.

Another Unix user's listener holds the endpoint named by the fixture user's
registration. The fixture sample must stay `unknown`, and that listener may
receive only the 4-byte method token. Prints fixed labels and counts only.
"""
import json
import os
import re
import socket
import subprocess
import sys

FOREIGN_UID = 65534  # nobody: neither root nor the fixture user
PRESENTER = '/home/fixture/.local/share/dotfiles-ai/remote-agent-hold.py'
SAMPLE = r'''
import json, os, subprocess, sys, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory(dir=Path.home()) as root:
    work = Path(root)
    for name in ('state', 'spool', 'requests'):
        (work / name).mkdir(mode=0o700)
    registration = work / 'service.json'
    # A live process of this user that does not hold the foreign listener's socket.
    registration.write_text(json.dumps({'pid': os.getpid(), 'url': 'http://127.0.0.1:' + sys.argv[1],
                                        'password': 'fixture-foreign-only'}))
    registration.chmod(0o600)
    result = subprocess.run(
        [sys.executable, '-I', sys.argv[2], '--state', str(work / 'state'), '--spool', str(work / 'spool'),
         '--requests', str(work / 'requests'), '--registration', str(registration)],
        capture_output=True, text=True, timeout=30,
        env={'PATH': '/usr/bin:/bin', 'DOTFILES_AI_IDLE_HOLD_ENABLED': '1', 'DOTFILES_AI_IDLE_OBSERVATION_V1': '1'})
    slot = work / 'requests' / str(os.getuid())
    print(json.dumps({'code': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr,
                      'idle': slot.exists() and b'idle' in slot.read_bytes()}))
'''


def fail(label):
    print(f'F01: foreign-listener invariant failed: {label}', file=sys.stderr)
    sys.exit(1)


def listen(ready, captured):
    """Child: drop to the foreign user, then accept one connection and keep its bytes."""
    status = 1
    try:
        os.setgroups([])
        os.setgid(FOREIGN_UID)
        os.setuid(FOREIGN_UID)
        with socket.create_server(('127.0.0.1', 0)) as server:
            server.settimeout(60)
            os.write(ready, str(server.getsockname()[1]).encode())
            conn, _ = server.accept()
            with conn:
                conn.settimeout(30)
                received = b''
                while chunk := conn.recv(64):
                    received += chunk
            os.write(captured, received[:4096])
        status = 0
    finally:
        os._exit(status)


def main():
    if os.geteuid() != 0:
        fail('not-root')
    ready_read, ready_write = os.pipe()
    data_read, data_write = os.pipe()
    child = os.fork()
    if child == 0:
        os.close(ready_read)
        os.close(data_read)
        listen(ready_write, data_write)
    os.close(ready_write)
    os.close(data_write)
    port = os.read(ready_read, 16).decode()
    if not port.isdigit():
        fail('listener-unavailable')
    ids = [subprocess.run(['id', flag, 'fixture'], capture_output=True, text=True, check=True).stdout.strip()
           for flag in ('-u', '-g')]
    result = subprocess.run(
        ['setpriv', '--reuid', ids[0], '--regid', ids[1], '--init-groups', 'env', '-i',
         'HOME=/home/fixture', 'PATH=/usr/bin:/bin', 'python3', '-I', '-c', SAMPLE, port, PRESENTER],
        capture_output=True, text=True, timeout=60, cwd='/')
    received = b''
    while chunk := os.read(data_read, 4096):
        received += chunk
    _, status = os.waitpid(child, 0)
    if result.returncode or status:
        fail('process-failed')
    try:
        sample = json.loads(result.stdout)
    except ValueError:
        fail('sample-unavailable')
    if received != b'GET ':
        fail('foreign-listener-received-more-than-the-method-token')
    if (sample['code'], sample['stdout'], sample['idle']) != (75, 'unknown\n', False):
        fail('foreign-listener-sample-not-unknown')
    if not re.fullmatch(r'observation=unknown reason=peer elapsed_ms=\d+ locations=0\n', sample['stderr']):
        fail('foreign-listener-reason')
    print(f'F01: foreign listener uid={FOREIGN_UID} received {len(received)} bytes; '
          'fixture sample unknown reason=peer', flush=True)


if __name__ == '__main__':
    main()
