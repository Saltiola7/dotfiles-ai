"""Inert Linux fixture. No listener setup, host enrollment, or live task reader."""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import socket
import stat
import struct
from threading import Lock
import time
from typing import Callable, Generator, Literal


State = Literal["busy", "idle", "unknown"]
LIMIT = 4096
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
PEER = struct.Struct("3i")


def require(condition: bool) -> None:
    if not condition:
        raise ValueError("unavailable fixture evidence")


def fields(value: object, *keys: str) -> dict[str, object]:
    if not isinstance(value, dict) or value.keys() != set(keys):
        raise ValueError("unexpected fields")
    return value


def distinct(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value = dict(pairs)
    require(len(value) == len(pairs))
    return value


def component(value: object) -> str:
    if (not isinstance(value, str) or not 1 <= len(os.fsencode(value)) <= 255
            or value in {".", ".."} or "/" in value or any(ord(c) < 32 for c in value)):
        raise ValueError("invalid component")
    return value


def frame(value: object) -> bytes:
    data = json.dumps(value, separators=(",", ":")).encode("ascii") + b"\n"
    require(len(data) <= LIMIT)
    return data


def read_frame(peer: socket.socket, deadline: float) -> object:
    data = bytearray()
    while True:
        peer.settimeout(deadline - time.monotonic())
        chunk = peer.recv(LIMIT + 1 - len(data))
        if not chunk:
            break
        data.extend(chunk)
        require(len(data) <= LIMIT)
    require(data.endswith(b"\n") and data.count(b"\n") == 1)
    return json.loads(data.decode("utf-8"), object_pairs_hook=distinct)


def uid(peer: socket.socket) -> int:
    return PEER.unpack(peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, PEER.size))[1]


@dataclass(frozen=True)
class Identity:
    device: int
    inode: int
    mount: int

    @classmethod
    def from_fd(cls, fd: int) -> "Identity":
        info = os.fstat(fd)
        content = Path(f"/proc/self/fdinfo/{fd}").read_bytes()
        matches = re.findall(rb"(?m)^mnt_id:\s*(\d+)$", content)
        require(len(matches) == 1)
        return cls(info.st_dev, info.st_ino, int(matches[0]))

    @classmethod
    def parse(cls, value: object) -> "Identity":
        if (not isinstance(value, list) or len(value) != 3
                or any(type(item) is not int or not 0 <= item < 2**64 for item in value)
                or not value[1] or not value[2]):
            raise ValueError("invalid identity")
        return cls(*value)

    def wire(self) -> list[int]:
        return [self.device, self.inode, self.mount]


@dataclass(frozen=True)
class Request:
    nonce: str
    leaf: str
    admin: str
    identity: Identity

    @classmethod
    def parse(cls, value: object) -> "Request":
        data = fields(value, "version", "nonce", "leaf", "admin", "identity")
        nonce = data["nonce"]
        if type(data["version"]) is not int or data["version"] != 1:
            raise ValueError("invalid protocol version")
        if not isinstance(nonce, str) or re.fullmatch("[0-9a-f]{32}", nonce) is None:
            raise ValueError("invalid nonce")
        return cls(nonce, component(data["leaf"]), component(data["admin"]), Identity.parse(data["identity"]))

    def binding(self) -> dict[str, object]:
        return {"version": 1, "nonce": self.nonce, "identity": self.identity.wire()}

    def encode(self) -> bytes:
        return frame({**self.binding(), "leaf": self.leaf, "admin": self.admin})


@contextmanager
def directory(name: str, parent: int | None = None) -> Generator[int]:
    fd = os.open(name, DIRECTORY, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def anchor(path: Path) -> Generator[int]:
    require(path.is_absolute() and path.anchor == "/" and path != Path("/"))
    fd = os.open("/", DIRECTORY)
    try:
        for part in path.parts[1:]:
            child = os.open(component(part), DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def metadata(parent: int, name: str, mount: int) -> bytes:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    try:
        require(stat.S_ISREG(os.fstat(fd).st_mode) and Identity.from_fd(fd).mount == mount)
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(LIMIT + 1)
        require(len(data) <= LIMIT)
        return data
    finally:
        os.close(fd)


class Enrollment:
    """Trusted fixture setup, never populated from the request or from Git config."""

    def __init__(self, uid: int, parent: Path, common: Path) -> None:
        self.uid = uid
        self.parent = parent
        self.common = common
        self.lock = Lock()
        self.handles = ExitStack()

    def __enter__(self) -> "Enrollment":
        with ExitStack() as opened:
            self.parent_fd = opened.enter_context(anchor(self.parent))
            self.common_fd = opened.enter_context(anchor(self.common))
            self.admin_fd = opened.enter_context(directory("worktrees", self.common_fd))
            self.handles = opened.pop_all()
        return self

    def __exit__(self, *_: object) -> None:
        self.handles.close()

    @contextmanager
    def bind(self, request: Request) -> Generator[Identity]:
        with anchor(self.parent) as parent, anchor(self.common) as common:
            with directory("worktrees", common) as admins, \
                    directory(request.leaf, parent) as target, directory(request.admin, admins) as admin:
                parent_id, common_id, admins_id, target_id, admin_id = (
                    Identity.from_fd(fd) for fd in (parent, common, admins, target, admin)
                )
                require(parent_id == Identity.from_fd(self.parent_fd)
                        and common_id == Identity.from_fd(self.common_fd)
                        and admins_id == Identity.from_fd(self.admin_fd))
                require(target_id == request.identity and target_id.mount == parent_id.mount
                        and admin_id.mount == admins_id.mount == common_id.mount)
                require(metadata(target, ".git", target_id.mount)
                        == b"gitdir: " + os.fsencode(self.common / "worktrees" / request.admin) + b"\n"
                        and metadata(admin, "gitdir", admin_id.mount)
                        == os.fsencode(self.parent / request.leaf / ".git") + b"\n"
                        and metadata(admin, "commondir", admin_id.mount) == b"../..\n")
                yield admin_id


@dataclass(frozen=True)
class Observation:
    holder: bool
    tasks_complete: bool
    mounts_complete: bool

    def decide(self) -> State:
        if self.holder is True:
            return "busy"
        return "idle" if (self.holder is False and self.tasks_complete is True
                          and self.mounts_complete is True) else "unknown"


def serve(peer: socket.socket, enrollment: Enrollment,
          observe: Callable[[Identity], Observation]) -> None:
    """Serve one already accepted connection; observe is an inert fixture input."""
    deadline = time.monotonic() + 10
    try:
        require(uid(peer) == enrollment.uid)
        request = Request.parse(read_frame(peer, deadline))
        state: State = "unknown"
        with enrollment.bind(request) as admin_identity:
            if enrollment.lock.acquire(blocking=False):
                try:
                    started = time.monotonic()
                    evidence = observe(request.identity).decide()
                    if time.monotonic() - started <= 5:
                        if evidence == "busy":
                            state = "busy"
                        else:
                            with enrollment.bind(request) as current_admin:
                                if current_admin == admin_identity:
                                    state = evidence
                except (OSError, ValueError):
                    pass
                finally:
                    enrollment.lock.release()
        peer.settimeout(deadline - time.monotonic())
        peer.sendall(frame({**request.binding(), "state": state}))
    except (OSError, ValueError):
        pass
    finally:
        try:
            peer.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def query(peer: socket.socket, expected_uid: int, request: Request) -> State:
    """Consume a single connected fixture reply; live endpoint trust is not implemented."""
    deadline = time.monotonic() + 10
    try:
        require(uid(peer) == expected_uid)
        peer.settimeout(deadline - time.monotonic())
        peer.sendall(request.encode())
        peer.shutdown(socket.SHUT_WR)
        reply = fields(read_frame(peer, deadline), "version", "nonce", "identity", "state")
        require(type(reply["version"]) is int and reply["version"] == 1
                and reply["nonce"] == request.nonce and Identity.parse(reply["identity"]) == request.identity)
        state = reply["state"]
        if state == "busy":
            return "busy"
        if state == "idle":
            return "idle"
    except (OSError, ValueError):
        pass
    return "unknown"
