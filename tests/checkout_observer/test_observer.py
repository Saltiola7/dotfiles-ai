import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest


FIXTURE = runpy.run_path(str(
    Path(__file__).resolve().parents[2]
    / "docs/specs/dotfiles_ai_distribution/fixtures/checkout-observer/observer.py"
))
Identity = FIXTURE["Identity"]
Observation = FIXTURE["Observation"]
Enrollment = FIXTURE["Enrollment"]
Request = FIXTURE["Request"]
serve = FIXTURE["serve"]
query = FIXTURE["query"]
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux mount and peer identity")


@pytest.fixture
def checkout(tmp_path):
    primary = tmp_path / "primary"
    worktrees = tmp_path / "trees"
    worktrees.mkdir()
    target = worktrees / "target"

    def git(*args):
        subprocess.run(["git", "-C", str(primary), *args], check=True, capture_output=True)

    primary.mkdir()
    git("init", "--template=")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--allow-empty", "-m", "fixture")
    git("worktree", "add", "-b", "fixture", str(target))
    with Enrollment(os.getuid(), worktrees, primary / ".git") as enrollment:
        fd = os.open(target, os.O_RDONLY | os.O_DIRECTORY)
        try:
            identity = Identity.from_fd(fd)
        finally:
            os.close(fd)
        yield enrollment, target, Request("a" * 32, target.name, target.name, identity)


def exchange(handler, client):
    # Private connected Unix endpoints need no listener in the evidence sandbox.
    incoming, peer = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    with incoming, ThreadPoolExecutor(max_workers=1) as executor:
        peer.settimeout(2)
        task = executor.submit(handler, incoming)
        with peer:
            result = client(peer)
        task.result(timeout=3)
        return result


@pytest.mark.parametrize(("evidence", "state"), [
    ((True, True, True), "busy"),
    ((True, False, False), "busy"),
    ((False, True, True), "idle"),
    ((False, False, True), "unknown"),
    ((False, True, False), "unknown"),
])
def test_three_states(checkout, evidence, state):
    enrollment, target, request = checkout

    def observe(bound):
        assert bound == request.identity
        return Observation(*evidence)

    assert exchange(lambda peer: serve(peer, enrollment, observe),
                    lambda peer: query(peer, os.getuid(), request)) == state
    assert target.is_dir()


@pytest.mark.parametrize("change", ["peer", "identity", "checkout-link", "target-symlink", "admin-backlink"])
def test_unbound_request_discloses_nothing(checkout, change):
    enrollment, target, request = checkout
    if change == "peer":
        enrollment.uid = os.getuid() + 1
    elif change == "identity":
        request = Request(request.nonce, request.leaf, request.admin,
                          Identity(request.identity.device, request.identity.inode + 1, request.identity.mount))
    elif change == "checkout-link":
        path = target / ".git"
        path.rename(target / "old-link")
        path.symlink_to(target / "old-link")
    elif change == "target-symlink":
        target.rename(target.with_name("moved"))
        target.symlink_to(target.with_name("moved"))
    else:
        (enrollment.common / "worktrees" / request.admin / "gitdir").write_text("/not-the-target/.git\n")

    def no_observation(_):
        pytest.fail("unbound request reached the observer")

    def client(peer):
        peer.sendall(request.encode())
        peer.shutdown(socket.SHUT_WR)
        return peer.recv(4096)

    assert exchange(lambda peer: serve(peer, enrollment, no_observation), client) == b""


@pytest.mark.parametrize(("holder", "state"), [(False, "unknown"), (True, "busy")])
def test_replacement_invalidates_idle_but_not_known_use(checkout, holder, state):
    enrollment, target, request = checkout

    def observe(_):
        target.rename(target.with_name("moved"))
        target.mkdir()
        return Observation(holder, True, True)

    assert exchange(lambda peer: serve(peer, enrollment, observe),
                    lambda peer: query(peer, os.getuid(), request)) == state


@pytest.mark.parametrize("fault", ["reader", "overload", "wrong-listener"])
def test_lost_authority_never_clears(checkout, fault):
    enrollment, _, request = checkout

    def observe(_):
        assert fault == "reader"
        raise PermissionError("synthetic visibility denied")

    lock_held = fault == "overload"
    if lock_held:
        enrollment.lock.acquire()
    try:
        expected_uid = os.getuid() + (fault == "wrong-listener")
        assert exchange(lambda peer: serve(peer, enrollment, observe),
                        lambda peer: query(peer, expected_uid, request)) == "unknown"
    finally:
        if lock_held:
            enrollment.lock.release()


@pytest.mark.parametrize("name", ["../outside", ".", "path\x00tail"])
def test_invalid_target_component_gets_no_reply(checkout, name):
    enrollment, _, request = checkout

    def client(peer):
        value = json.loads(request.encode())
        value["leaf"] = name
        peer.sendall(json.dumps(value).encode() + b"\n")
        peer.shutdown(socket.SHUT_WR)
        return peer.recv(4096)

    def must_not_observe(_):
        pytest.fail("invalid name reached the observer")

    assert exchange(lambda peer: serve(peer, enrollment, must_not_observe), client) == b""


@pytest.mark.parametrize("response", ["stale", "extra", "truncated", "duplicate", "oversized", "closed"])
def test_bad_or_missing_reply_never_clears(checkout, response):
    _, _, request = checkout

    def handler(peer):
        with peer.makefile("rb") as stream:
            command = json.loads(stream.readline(4097))
        if response == "closed":
            peer.shutdown(socket.SHUT_WR)
            return
        reply = {key: command[key] for key in ("version", "nonce", "identity")}
        reply["state"] = "idle"
        if response == "stale":
            reply["nonce"] = "b" * 32
        if response == "extra":
            reply["extra"] = 1
        wire = json.dumps(reply).encode()
        if response == "duplicate":
            wire = wire[:-1] + b', "state": "idle"}'
        if response == "oversized":
            wire += b" " * 4096
        peer.sendall(wire + (b"" if response == "truncated" else b"\n"))
        peer.shutdown(socket.SHUT_WR)

    assert exchange(handler, lambda peer: query(peer, os.getuid(), request)) == "unknown"
