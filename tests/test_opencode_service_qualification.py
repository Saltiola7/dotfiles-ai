"""The service connection accepts the installed release and admits only owned, protected state aliases."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "service_feedback", ROOT / "private_dot_config/dotfiles-ai/continuous_validation/feedback.py")
feedback = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feedback)

ENDPOINT = "http://127.0.0.1:43127"
REFUSED = (ValueError,)
OVERFLOW_UID = 65534


@pytest.fixture(autouse=True)
def kernel_owned_ancestors(monkeypatch):
    """In an unmapped user namespace, root-owned directories report the overflow id."""
    real = Path.stat

    def stat(self, *args, **kwargs):
        item = real(self, *args, **kwargs)
        if item.st_uid != OVERFLOW_UID:
            return item
        return os.stat_result((item.st_mode, item.st_ino, item.st_dev, item.st_nlink, 0, item.st_gid,
                               item.st_size, item.st_atime, item.st_mtime, item.st_ctime))

    monkeypatch.setattr(Path, "stat", stat)


def service(monkeypatch, state, *, reported=None, version="2.4.2", answering=9132):
    """Answer OpenCode's service discovery for a registration stored in ``state``."""
    (state / "service.json").write_text(json.dumps({"url": ENDPOINT, "pid": 9132, "password": "PRIVATE"}))
    (state / "service.json").chmod(0o600)

    def run(argv, worktree, env=None):
        if argv[:3] == ["opencode", "service", "status"]:
            return subprocess.CompletedProcess(argv, 0, ENDPOINT + "\n", "")
        if argv[:4] == ["opencode", "debug", "paths", "state"]:
            return subprocess.CompletedProcess(argv, 0, str(reported or state) + "\n", "")
        assert argv[:4] == ["opencode", "api", "--server", ENDPOINT] and argv[-1] == "/api/info"
        assert env["OPENCODE_PASSWORD"] == "PRIVATE"
        return subprocess.CompletedProcess(argv, 0, json.dumps({"version": version, "pid": answering}), "")

    monkeypatch.setattr(feedback, "_command", run)


def unshielded(monkeypatch, root):
    """Make ``root`` and its ancestors look traversable, so nothing above it protects it."""
    real = Path.stat

    def stat(self, *args, **kwargs):
        item = real(self, *args, **kwargs)
        if self == root or self in root.parents:
            return os.stat_result((0o40755, item.st_ino, item.st_dev, item.st_nlink, item.st_uid, item.st_gid,
                                   item.st_size, item.st_atime, item.st_mtime, item.st_ctime))
        return item

    monkeypatch.setattr(Path, "stat", stat)


@pytest.mark.parametrize("version", ["2.3.2", "2.4.2", "2.99.0"])
def test_service_connection_reports_whichever_release_is_installed(tmp_path, monkeypatch, version):
    state = tmp_path / "shield" / "state"
    state.parent.mkdir(mode=0o700)
    state.mkdir(mode=0o755)
    work = tmp_path / "work"
    work.mkdir()
    service(monkeypatch, state, version=version)
    connection = feedback._opencode_service(work)
    assert (connection["version"], connection["pid"], connection["endpoint"]) == (version, 9132, ENDPOINT)
    assert connection["environment"]["OPENCODE_PASSWORD"] == "PRIVATE" and len(connection["identity"]) == 64
    # Callers that still expect one release keep their exact check.
    assert feedback._opencode_connection(work, version) == connection
    with pytest.raises(REFUSED):
        feedback._opencode_connection(work, "0.0.1")


def test_owned_state_alias_into_a_protected_directory_is_admitted(tmp_path, monkeypatch):
    state = tmp_path / "shield" / "state"
    state.parent.mkdir(mode=0o700)
    state.mkdir(mode=0o755)
    links = tmp_path / "links"
    links.mkdir(mode=0o700)
    alias = links / "opencode"
    alias.symlink_to(state, target_is_directory=True)
    unshielded(monkeypatch, tmp_path / "links")
    service(monkeypatch, state, reported=alias)
    assert feedback._opencode_service(tmp_path)["version"] == "2.4.2"
    assert feedback._service_directory(alias) == state


def test_directory_without_a_private_ancestor_is_refused(tmp_path, monkeypatch):
    exposed = tmp_path / "exposed"
    exposed.mkdir(mode=0o755)
    unshielded(monkeypatch, exposed)
    with pytest.raises(REFUSED, match="owned private directory"):
        feedback._service_directory(exposed)
    shield = tmp_path / "shield"
    shield.mkdir(mode=0o700)
    protected = shield / "state"
    protected.mkdir(mode=0o755)
    unshielded(monkeypatch, tmp_path)
    assert feedback._service_directory(protected) == protected
    assert feedback._service_directory(protected) != exposed
    service(monkeypatch, exposed)
    with pytest.raises(REFUSED, match="owned private directory"):
        feedback._opencode_service(tmp_path)


def test_alias_owned_by_someone_else_is_refused(tmp_path, monkeypatch):
    state = tmp_path / "shield" / "state"
    state.parent.mkdir(mode=0o700)
    state.mkdir(mode=0o755)
    alias = state.parent / "opencode"
    alias.symlink_to(state, target_is_directory=True)
    real = os.lstat

    def lstat(path, *args, **kwargs):
        item = real(path, *args, **kwargs)
        if os.fspath(path) == str(alias):
            return os.stat_result((item.st_mode, item.st_ino, item.st_dev, item.st_nlink, 31337, item.st_gid,
                                   item.st_size, item.st_atime, item.st_mtime, item.st_ctime))
        return item

    monkeypatch.setattr(os, "lstat", lstat)
    with pytest.raises(REFUSED, match="must not follow aliases"):
        feedback._service_directory(alias)


def test_registration_must_belong_to_the_answering_process(tmp_path, monkeypatch):
    state = tmp_path / "shield" / "state"
    state.parent.mkdir(mode=0o700)
    state.mkdir()
    service(monkeypatch, state, answering=9999)
    with pytest.raises(REFUSED, match="native_service_unavailable"):
        feedback._opencode_service(tmp_path)
