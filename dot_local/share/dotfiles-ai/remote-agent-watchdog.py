"""Report, never terminate, managed Linux OpenCode attach clients. No server credentials."""
import argparse
from dataclasses import asdict, dataclass
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
import time
from typing import BinaryIO, TypedDict


ABSENCE = 600
MAX_GAP = 90
INTERVAL = 60
LIMIT = 4096
LOOPBACK = '0100007F'  # RHEL x86-64 /proc/net/tcp
COUNTS = ('healthy', 'pending', 'retained', 'unverified')


@dataclass(frozen=True)
class Attach:
    pid: int
    start: int
    server: int
    generation: int
    port: int
    device: int
    inode: int
    boot: str

    def filename(self) -> str:
        return f'{self.pid}-{self.start}.attach'


class Window(TypedDict):
    first: float
    last: float


Windows = dict[Attach, Window]
Report = dict[str, str | int | float]


def runtime_dir() -> Path:
    return Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))


def private_dir(path: Path) -> None:
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('private user runtime unavailable')


def store(runtime: Path) -> Path:
    private_dir(runtime)
    directory = runtime / 'dotfiles-ai-opencode-watchdog'
    directory.mkdir(mode=0o700, exist_ok=True)
    private_dir(directory)
    return directory


def write_json(path: Path, value: object) -> None:
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, allow_nan=False)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def read_json(path: Path) -> dict:
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size > 1024):
            raise ValueError('untrusted monitoring record')
        value = json.loads(stream.read(1025))
    if not isinstance(value, dict):
        raise ValueError('invalid monitoring record')
    return value


def start_time(directory: Path) -> int:
    # comm can contain spaces and right parentheses. Field 22 follows 19 fields after comm.
    return int((directory / 'stat').read_bytes().rpartition(b')')[2].split()[19])


def boot_id(proc: Path) -> str:
    value = (proc / 'sys/kernel/random/boot_id').read_text().strip()
    if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value):
        raise ValueError('boot identity unavailable')
    return value


def register_attach(runtime: Path, native: Path, pid: int, server: int, port: int,
                    proc: Path = Path('/proc')) -> None:
    """Called only by the authenticated attach path immediately before same-PID exec."""
    process, service = proc / str(pid), proc / str(server)
    if (not 1024 <= port <= 65535 or pid <= 1 or server <= 1 or pid == server
            or any(d.stat().st_uid != os.getuid() for d in (process, service))
            or not (service / 'exe').samefile(native)):
        raise ValueError('unverified attachment')
    target = native.stat()
    attach = Attach(pid, start_time(process), server, start_time(service), port,
                    target.st_dev, target.st_ino, boot_id(proc))
    write_json(store(runtime) / attach.filename(), asdict(attach))


def token(stream: BinaryIO, limit: int) -> bytes:
    result = bytearray()
    for _ in range(limit):
        c = stream.read(1)
        if c in (b'\0', b''):
            return bytes(result)
        result.extend(c)
    raise ValueError('unbounded process token')


def possible_launcher(directory: Path, native: Path) -> bool:
    """The wrapper execs with the native path in argv[0]. A hint is never positive proof."""
    try:
        with (directory / 'cmdline').open('rb') as stream:
            first = token(stream, 4096)
        return not first or os.path.basename(first) == os.fsencode(native.name)
    except (PermissionError, ValueError):
        return True


def is_service_role(directory: Path) -> bool:
    """True only for the managed `opencode serve --service ...` shared server."""
    with (directory / 'cmdline').open('rb') as stream:
        token(stream, 4096)
        if token(stream, 256) != b'serve':
            return False
        for _ in range(16):
            arg = token(stream, 256)
            if not arg:
                return False
            if arg == b'--service':
                return True
        return False


def endpoint_arg(directory: Path) -> bytes | None:
    # Read only argv[0], the leading role, and (for attach only) the endpoint.
    with (directory / 'cmdline').open('rb') as stream:
        token(stream, 4096)
        role = token(stream, 256)
        if role == b'--server':
            return token(stream, 256)
        if role.startswith(b'--server='):
            return role.removeprefix(b'--server=')
        # Only known non-TUI roles can be ignored. Unknown interactive forms
        # (including a native client without managed attachment) are unverified.
        if role in {b'serve', b'api', b'run', b'debug', b'service', b'--version', b'-v',
                    b'auth', b'models', b'mcp', b'plugin', b'session', b'upgrade', b'update'}:
            return None
        return b''


def sockets(directory: Path) -> set[str]:
    found = set()
    for fd in (directory / 'fd').iterdir():
        try:
            link = os.readlink(fd)
        except FileNotFoundError:
            continue
        if link.startswith('socket:['):
            found.add(link[8:-1])
    return found


def network(proc: Path) -> tuple[dict[int, set[tuple[str, int, str]]], dict[int, list[tuple[str, str]]]]:
    listeners: dict[int, set[tuple[str, int, str]]] = {}
    streams: dict[tuple[str, str], str] = {}
    for table in ('tcp', 'tcp6'):
        with (proc / 'net' / table).open() as rows:
            header = next(rows, '').split()
            if not {'local_address', 'st', 'uid', 'inode'} <= set(header):
                raise ValueError('incomplete socket inventory')
            for index, row in enumerate(rows):
                if index >= 65536:
                    raise ValueError('socket inventory exceeds bound')
                fields = row.split()
                local, remote, state = fields[1:4]
                address, port = local.split(':')
                uid, inode = int(fields[7]), fields[9]
                if state == '0A':
                    listeners.setdefault(int(port, 16), set()).add((address, uid, inode))
                elif (state == '01' and uid == os.getuid() and inode != '0' and address == LOOPBACK
                      and remote.startswith(LOOPBACK + ':')):
                    streams[local, remote] = inode
    pairs: dict[int, list[tuple[str, str]]] = {}
    for (client, service), client_inode in streams.items():
        server_inode = streams.get((service, client))
        port = int(service.split(':')[1], 16)
        if server_inode and port in listeners:
            pairs.setdefault(port, []).append((client_inode, server_inode))
    return listeners, pairs


def live_receipts(directory: Path, proc: Path) -> dict[int, int]:
    """Keep same-process receipts visible across binary upgrades; reap only tracker files."""
    result = {}
    for index, path in enumerate(directory.glob('*.attach')):
        if index >= LIMIT:
            raise ValueError('receipt inventory exceeds bound')
        match = re.fullmatch(r'([0-9]+)-([0-9]+)\.attach', path.name)
        if not match:
            raise ValueError('invalid receipt name')
        pid, started = int(match[1]), int(match[2])
        try:
            if start_time(proc / match[1]) == started:
                result[pid] = started
                continue
        except (FileNotFoundError, ProcessLookupError):
            pass
        path.unlink(missing_ok=True)
    return result


def sample(runtime: Path, native: Path, previous: Windows, now: float,
           proc: Path = Path('/proc')) -> tuple[Windows, Report]:
    windows: Windows = {}
    try:
        directory, boot = store(runtime), boot_id(proc)
        if not math.isfinite(now) or now < 0:
            raise ValueError('clock unavailable')
        report: Report = {'status': 'ok', 'boot': boot, 'at': now}
        counts = dict.fromkeys(COUNTS, 0)
        listeners, pairs = network(proc)
        native_path, native_info = str(native.resolve(strict=True)), native.stat()
        known = live_receipts(directory, proc)

        @lru_cache(maxsize=128)
        def server_fds(pid: int) -> set[str]:
            return sockets(proc / str(pid))

        def owns_connection(owner_pid: int, listening: set[tuple[str, int, str]],
                            client_fds: set[str], port: int) -> bool:
            owner_fds = server_fds(owner_pid)
            return (
                all(address == LOOPBACK and uid == os.getuid() and inode in owner_fds
                    for address, uid, inode in listening)
                and any(c in client_fds and s in owner_fds for c, s in pairs.get(port, ()))
            )

        clients: list[tuple[Path, int, bytes, int]] = []
        services: list[int] = []
        for process in proc.iterdir():
            if not process.name.isdigit():
                continue
            try:
                if process.stat().st_uid != os.getuid():
                    continue
                pid = int(process.name)
                try:
                    exe = os.readlink(process / 'exe')
                except PermissionError:
                    # A same-UID system helper may deliberately be non-dumpable.
                    # An unreadable possible client blocks clearance for its owner.
                    # The watcher never controls or excludes any process's CPU.
                    if pid in known or possible_launcher(process, native):
                        counts['unverified'] += 1
                    continue
                if exe not in (native_path, native_path + ' (deleted)'):
                    if pid in known and start_time(process) == known[pid]:
                        counts['unverified'] += 1
                    continue
                endpoint = endpoint_arg(process)
                if endpoint is None:
                    if exe == native_path:
                        try:
                            if (os.path.samestat(native_info, (process / 'exe').stat())
                                    and is_service_role(process)):
                                services.append(pid)
                        except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError):
                            pass
                    continue
                clients.append((process, pid, endpoint, start_time(process)))
            except (FileNotFoundError, ProcessLookupError):
                continue  # Departed during this sample.

        for process, pid, endpoint, started in clients:
            disposition = 'unverified'
            try:
                receipt = Attach(**read_json(directory / f'{pid}-{started}.attach'))
                target = (process / 'exe').stat()
                if (any(type(v) is not int for k, v in asdict(receipt).items() if k != 'boot')
                        or receipt.boot != boot or (receipt.pid, receipt.start) != (pid, started)
                        or (receipt.device, receipt.inode) != (target.st_dev, target.st_ino)
                        or endpoint != f'http://127.0.0.1:{receipt.port}'.encode()
                        or not 1024 <= receipt.port <= 65535 or receipt.server <= 1):
                    raise ValueError('attachment identity mismatch')
                service = proc / str(receipt.server)
                try:
                    generation_exists = start_time(service) == receipt.generation
                except (FileNotFoundError, ProcessLookupError):
                    generation_exists = False
                listening = listeners.get(receipt.port, set())
                if not listening and not generation_exists:
                    window = previous.get(receipt)
                    first = window['first'] if window and 0 <= now - window['last'] <= MAX_GAP else now
                    windows[receipt] = {'first': first, 'last': now}
                    disposition = 'retained' if now - first >= ABSENCE else 'pending'
                elif listening and os.path.samestat(native_info, target):
                    client_fds = sockets(process)
                    if generation_exists:
                        if (service.stat().st_uid == os.getuid()
                                and os.path.samestat((service / 'exe').stat(), target)
                                and owns_connection(receipt.server, listening, client_fds, receipt.port)):
                            disposition = 'healthy'
                    elif any(owns_connection(cand_pid, listening, client_fds, receipt.port)
                             for cand_pid in services):
                        disposition = 'healthy'
            except (OSError, ValueError, TypeError, IndexError):
                pass  # No receipt, unreadable identity or an unqualified legacy client.
            counts[disposition] += 1
        if sum(counts.values()) > LIMIT:
            raise ValueError('attachment inventory exceeds bound')
        report.update(counts)
        return windows, report
    except (OSError, ValueError, TypeError, IndexError):
        return {}, {'status': 'unavailable'}


def save_report(runtime: Path, report: Report) -> None:
    write_json(store(runtime) / 'report.json', report)


def status(runtime: Path, now: float, proc: Path = Path('/proc')) -> Report:
    try:
        report = read_json(store(runtime) / 'report.json')
        if (set(report) == {'status', 'boot', 'at', *COUNTS} and report['status'] == 'ok'
                and report['boot'] == boot_id(proc) and type(report['at']) in (float, int)
                and 0 <= now - report['at'] <= MAX_GAP
                and all(type(report[k]) is int and 0 <= report[k] <= LIMIT for k in COUNTS)):
            return report
    except (OSError, ValueError, TypeError):
        pass
    return {'status': 'unavailable'}


def public_counts(report: Report) -> Report:
    return {k: report[k] for k in ('status', *COUNTS) if k in report}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch', action='store_true', help='sample once a minute under the user manager')
    args = parser.parse_args()
    runtime = runtime_dir()
    if not args.watch:
        report = status(runtime, time.monotonic())
        print(json.dumps(public_counts(report), sort_keys=True))
        return 0 if report['status'] == 'ok' else 75
    windows: Windows = {}
    last = None
    while True:
        windows, report = sample(runtime, Path.home() / '.opencode/bin/opencode', windows, time.monotonic())
        save_report(runtime, report)
        summary = public_counts(report)
        if summary != last:
            print(json.dumps(summary, sort_keys=True), flush=True)
        last = summary
        time.sleep(INTERVAL)


if __name__ == '__main__':
    raise SystemExit(main())
