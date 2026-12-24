"""The CI executor bootstrap reports without changing anything and fails closed."""
import errno
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import tarfile
import tomllib
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "dot_local/bin/executable_ci-executor"
SPEC = ROOT / "docs/specs/dotfiles_ai_distribution/features/ci-executor-bootstrap.md"
RUNTIME = ROOT / "private_dot_config/dotfiles-ai/continuous_validation/dagger_runtime"
GIB = 2 ** 30
MIB = 2 ** 20
UID = 2000
PYPROJECT = (
    '[project]\n'
    'name = "dotfiles-ai-continuous-validation-dagger"\n'
    'version = "0.1.0"\n'
    'requires-python = ">=3.12,<3.15"\n'
    'dependencies = ["dagger-io==0.21.10"]\n'
)
LOCKFILE = (
    'version = 1\n\n'
    '[[package]]\n'
    'name = "dagger-io"\n'
    'version = "0.21.10"\n\n'
    '[[package]]\n'
    'name = "dotfiles-ai-continuous-validation-dagger"\n'
    'version = "0.1.0"\n'
    'dependencies = [{ name = "dagger-io" }]\n\n'
    '[package.metadata]\n'
    'requires-dist = [{ name = "dagger-io", specifier = "==0.21.10" }]\n'
)
PAYLOAD = {"pyproject.toml": PYPROJECT, "uv.lock": LOCKFILE}
BINARY = b"#!/bin/sh\necho dagger\n"
FS_UUID = "d7006720-1788-4bcd-9ff2-142419c8b1f3"
PART_UUID = "b86b2a78-947d-4e8c-8db7-946ed3591516"
IMAGE_ID = "a" * 64
# States `podman ps --filter status=` accepts on Podman 6.2.1; "restarting" and "dead" are rejected.
PODMAN_CONTAINER_STATES = frozenset({
    "created", "running", "paused", "stopping", "removing", "exited", "unknown",
})


def load():
    loader = importlib.machinery.SourceFileLoader("ci_executor", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def archive_with(binary):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        member = tarfile.TarInfo("dagger")
        member.size, member.mode = len(binary), 0o755
        archive.addfile(member, io.BytesIO(binary))
    return buffer.getvalue()


def gpt_devices(
    *,
    disk: int = 150 * GIB,
    part_size: int | None = None,
    fs_size: int | None = None,
    fstype: str = "btrfs",
    name: str = "vda",
    efi_size: int = 2 * GIB,
    trailing_part_size: int = 0,
    fs_uuid: str = FS_UUID,
    part_uuid: str = PART_UUID,
    extra_devices: list[dict] | None = None,
) -> str:
    """Realistic GPT block device tree with an EFI partition before the CI partition."""
    log_sec = 512
    efi_start = 2048
    part_start = efi_start + (efi_size // log_sec)
    gpt_reserve = 33 * log_sec
    if part_size is None:
        part_size = disk - (part_start * log_sec) - trailing_part_size - gpt_reserve
    if fs_size is None:
        fs_size = part_size
    children = [
        {
            "name": f"{name}1", "path": f"/dev/{name}1", "type": "part",
            "size": efi_size, "start": efi_start, "log-sec": log_sec,
            "pttype": "gpt", "partn": 1, "pkname": name, "fstype": "vfat",
            "uuid": "B6F3-67C1", "partuuid": "891f57bc-fff4-48b5-af46-f3245d0a7859",
            "fssize": efi_size,
        },
        {
            "name": f"{name}2", "path": f"/dev/{name}2", "type": "part",
            "size": part_size, "start": part_start, "log-sec": log_sec,
            "pttype": "gpt", "partn": 2, "pkname": name, "fstype": fstype,
            "uuid": fs_uuid, "partuuid": part_uuid, "fssize": fs_size,
        },
    ]
    if trailing_part_size:
        next_start = part_start + (part_size // log_sec)
        children.append({
            "name": f"{name}3", "path": f"/dev/{name}3", "type": "part",
            "size": trailing_part_size, "start": next_start, "log-sec": log_sec,
            "pttype": "gpt", "partn": 3, "pkname": name, "fstype": "swap",
            "uuid": "99999999-9999-4999-8999-999999999999",
            "partuuid": "88888888-8888-4888-8888-888888888888", "fssize": None,
        })
    devices = [{
        "name": name, "path": f"/dev/{name}", "type": "disk",
        "size": disk, "start": None, "log-sec": log_sec, "pttype": "gpt",
        "partn": None, "pkname": None, "fstype": None, "uuid": None,
        "partuuid": None, "fssize": None, "children": children,
    }]
    if extra_devices:
        devices.extend(extra_devices)
    return json.dumps({"blockdevices": devices})


def findmnt_json(target: str = "/home", source: str = "/dev/vda2[/@home]", fstype: str = "btrfs") -> str:
    return json.dumps({"filesystems": [{"target": target, "source": source, "fstype": fstype}]})


def bind_unix_socket(path: Path) -> socket.socket | None:
    """Create a real AF_UNIX socket inode (listening when AF_UNIX is not seccomp-filtered)."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(0o700)
    path.unlink(missing_ok=True)
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    except OSError as error:
        if error.errno != errno.EPERM:
            raise
        os.mknod(path, stat.S_IFSOCK | 0o660)
        path.chmod(0o660)
        return None
    dirfd: int | None = None
    try:
        target = str(path)
        if len(target.encode()) >= 100:
            dirfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            target = f"/proc/self/fd/{dirfd}/{path.name}"
        sock.bind(target)
        sock.listen(1)
    except BaseException:
        sock.close()
        raise
    finally:
        if dirfd is not None:
            os.close(dirfd)
    path.chmod(0o660)
    return sock


class Host:
    """The owner's side of one workstation: read-only probes answered, every command recorded."""

    def __init__(self, module, monkeypatch, tmp_path, *, account=None, free=10 * GIB,
                 disk=150 * GIB, part_size=None, fs_size=None, fstype="btrfs",
                 mountpoint="/home", source="/dev/vda2[/@home]", disk_name="vda",
                 trailing_part_size=0, fs_uuid=FS_UUID, part_uuid=PART_UUID):
        self.module, self.calls, self.ci_phases, self.free, self.account = module, [], [], free, account
        self.linger, self.subid, self.answers = "no", "", {}
        self.fs_total = fs_size if fs_size is not None else (
            part_size if part_size is not None else disk - 2 * GIB - 2048 * 512 - 33 * 512
        )
        self.mountpoint = mountpoint
        self.source = source
        self.fstype = fstype
        self.devices_json = gpt_devices(
            disk=disk, part_size=part_size, fs_size=self.fs_total, fstype=fstype,
            name=disk_name, trailing_part_size=trailing_part_size,
            fs_uuid=fs_uuid, part_uuid=part_uuid,
        )
        self.layout_enabled = True
        monkeypatch.setattr(module, "run", self.run)
        monkeypatch.setattr(module, "read_text", self.read)
        monkeypatch.setattr(module, "filesystem_usage", lambda path: (self.free, self.fs_total))
        monkeypatch.setattr(module, "account_of", lambda name: self.account)
        monkeypatch.setattr(module, "system", lambda name: "/usr/bin/" + name)
        monkeypatch.setattr(module, "as_ci", self.as_ci)
        monkeypatch.setattr(module, "run_with_stderr", self.no_probe)
        monkeypatch.setattr(module.platform, "machine", lambda: "aarch64")
        monkeypatch.setenv("HOME", str(tmp_path))

    def read(self, path):
        if os.fspath(path) in ("/etc/subuid", "/etc/subgid"):
            return self.subid
        try:
            return Path(path).read_text()
        except OSError:
            return None

    def as_ci(self, phase, payload):
        self.ci_phases.append((phase, payload))
        return {"schema_version": 1, "result": "applied" if phase == "apply" else "stopped", "components": {}}

    @staticmethod
    def no_probe(*_, **__):
        raise AssertionError("the owner's side never probes CI containers")

    def run(self, argv, *, check=True, **_):
        self.calls.append(list(argv))
        if tuple(argv) in self.answers:
            return self.answers[tuple(argv)]
        name = Path(argv[0]).name
        if name == "loginctl":
            return 0, self.linger + "\n"
        if argv[1:] == ["--version"]:
            return 0, "podman version 6.2.1\n" if name == "podman" else "uv 0.13.13\n"
        if name == "findmnt":
            if not self.layout_enabled:
                return 1, ""
            return 0, findmnt_json(self.mountpoint, self.source, self.fstype)
        if name == "lsblk":
            if not self.layout_enabled:
                return 1, ""
            return 0, self.devices_json
        raise AssertionError(f"unexpected command {argv}")

    def answer_layout(self, source, devices, *, mountpoint="/home", fstype="btrfs", fs_total=None):
        self.source = source
        self.mountpoint = mountpoint
        self.fstype = fstype
        self.devices_json = devices
        self.layout_enabled = True
        if fs_total is not None:
            self.fs_total = fs_total


class Executor(Host):
    """The CI user's side: fake Podman, Quadlet-generated systemd, uv and Dagger around a real home."""

    def __init__(self, module, monkeypatch, tmp_path, *, free=50 * GIB, disk=190 * GIB,
                 part_size=None, fs_size=None, used_bytes=2 * GIB, fs_uuid=FS_UUID, part_uuid=PART_UUID):
        super().__init__(
            module, monkeypatch, tmp_path, free=free, disk=disk,
            part_size=part_size, fs_size=fs_size, fs_uuid=fs_uuid, part_uuid=part_uuid,
        )
        home = tmp_path / "ci"
        home.mkdir(mode=0o700)
        self.home, self.mutating = home, []
        self.used_bytes = used_bytes
        self.image_present = False
        self.image_id = IMAGE_ID
        # Podman records the pull reference's digest (the pinned index) as Digest
        # and both the index and the selected arm64 manifest as repo digests.
        self.image_digest = module.ENGINE_INDEX_DIGEST
        self.image_repo_digests = [module.ENGINE_IMAGE, module.ENGINE_MANIFEST_IMAGE]
        self.image_os = "linux"
        self.image_arch = "arm64"
        self.container_image_id: str | None = None
        self.container_image_digest: str | None = None
        self.container_extra_mounts: list[dict] = []
        self.container_ports: dict = {}
        self.generated = False
        self.wanted_by_default = False
        self.need_reload = False
        self.active = False
        self.active_state = "inactive"
        self.sub_state = "dead"
        self.installed = False
        self.extra_units: list[str] = []
        self.os_units: list[str] = ["init.scope", "dbus-broker.service"]
        self.pause_scope_present = False
        self.running_containers: list[str] = []
        self.podman_ps_rc = 0
        self.podman_ps_stderr = ""
        self.list_units_rc = 0
        self.ci_processes: list[str] | None = []
        self.archive = archive_with(BINARY)
        self.probe = f"{module.DAGGER_VERSION} linux/arm64"
        self.probe_rc = 0
        self.socket_path = home / ".local/share/dagger-ci/run/engine.sock"
        self._listeners: list[socket.socket] = []
        self.create_socket_on_start = True
        self.socket_kind = "unix"  # "unix", "file", "symlink"
        self.download_count = 0
        runtime = tmp_path / "runtime"
        runtime.mkdir()
        self.runtime = runtime
        monkeypatch.setattr(module, "account_of", lambda name: SimpleNamespace(pw_uid=os.getuid(), pw_dir=str(home)))
        monkeypatch.setattr(module, "download", self._download)
        monkeypatch.setattr(module, "CLI_ARCHIVE_SHA256", hashlib.sha256(self.archive).hexdigest())
        monkeypatch.setattr(module, "CLI_BINARY_SHA256", hashlib.sha256(BINARY).hexdigest())
        monkeypatch.setattr(module, "SOCKET_WAIT_SECONDS", 0)
        monkeypatch.setattr(module, "ci_usage_bytes", self.usage)
        monkeypatch.setattr(module, "run_with_stderr", self.run_with_stderr)
        monkeypatch.setattr(module, "unexpected_ci_processes", lambda uid: self.ci_processes)
        environment = module.ci_environment
        monkeypatch.setattr(module, "ci_environment",
                            lambda path: {**environment(path), "XDG_RUNTIME_DIR": str(runtime)})

    def close(self):
        for sock in self._listeners:
            sock.close()
        self._listeners.clear()

    def _download(self, url):
        self.download_count += 1
        return self.archive

    def usage(self, home, env):
        self.calls.append(["podman", "unshare", "du", "-s", "-B1", "-x", str(home)])
        return self.used_bytes

    def run_with_stderr(self, argv, **_):
        self.calls.append(list(argv))
        self.pause_scope_present = True
        ids = list(self.running_containers) + (["cid-dagger-engine"] if self.active else [])
        return self.podman_ps_rc, ("\n".join(ids) + "\n") if ids else "", self.podman_ps_stderr.strip()[-300:]

    def _start_engine(self):
        self.active = True
        self.active_state = "active"
        self.sub_state = "running"
        self.pause_scope_present = True
        if self.container_image_id is None:
            self.container_image_id = self.image_id
        if self.container_image_digest is None:
            self.container_image_digest = self.image_digest
        if not self.create_socket_on_start:
            return
        self.socket_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.socket_kind == "unix":
            listener = bind_unix_socket(self.socket_path)
            if listener is not None:
                self._listeners.append(listener)
        elif self.socket_kind == "file":
            self.socket_path.unlink(missing_ok=True)
            self.socket_path.write_text("not a socket")
        elif self.socket_kind == "symlink":
            target = self.socket_path.parent / "real.sock"
            listener = bind_unix_socket(target)
            if listener is not None:
                self._listeners.append(listener)
            self.socket_path.unlink(missing_ok=True)
            self.socket_path.symlink_to(target)

    def _stop_engine(self):
        self.active = False
        self.active_state = "inactive"
        self.sub_state = "dead"
        self.close()
        self.socket_path.unlink(missing_ok=True)

    def _container_json(self):
        state = self.home / ".local/share/dagger-ci"
        mounts = [
            {"Type": "volume", "Name": "dagger-engine", "Source": str(self.home / ".local/share/containers/storage/volumes/dagger-engine/_data"), "Destination": "/var/lib/dagger"},
            {"Type": "bind", "Source": str(state / "engine.json"), "Destination": "/etc/dagger/engine.json"},
            {"Type": "bind", "Source": str(state / "run"), "Destination": "/run/dagger"},
            *self.container_extra_mounts,
        ]
        return json.dumps([{
            "Name": "dagger-engine",
            "Image": self.container_image_id or self.image_id,
            "ImageDigest": self.container_image_digest or self.image_digest,
            "ImageName": self.module.ENGINE_IMAGE,
            "State": {"Status": "running" if self.active else "exited", "Running": self.active},
            "Mounts": mounts,
            "HostConfig": {"PortBindings": self.container_ports},
            "NetworkSettings": {"Ports": self.container_ports},
        }])

    def _image_json(self):
        return json.dumps([{
            "Id": self.image_id,
            "Digest": self.image_digest,
            "RepoDigests": self.image_repo_digests,
            "Os": self.image_os,
            "Architecture": self.image_arch,
        }])

    def run(self, argv, *, check=True, **_):
        self.calls.append(list(argv))
        name, arguments = Path(argv[0]).name, argv[1:]
        if arguments == ["--version"]:
            return super().run(argv, check=check)
        if name == "dagger":
            return 0, f"dagger v{self.module.DAGGER_VERSION} linux/arm64/v8\n"
        if name == "uv":
            self.mutating.append(list(argv))
            self.installed = True
            venv_py = self.home / ".local/share/dagger-ci/sdk/.venv/bin/python"
            venv_py.parent.mkdir(parents=True, exist_ok=True)
            venv_py.write_text("#!/bin/sh\n")
            venv_py.chmod(0o755)
            return 0, ""
        if arguments and "importlib.metadata" in arguments[-1]:
            return (0, self.module.DAGGER_VERSION + "\n") if self.installed else (1, "")
        if self.module.PROBE in arguments:
            return self.probe_rc, self.probe + "\n"
        if name == "podman":
            if arguments[:2] == ["image", "inspect"]:
                return (0, self._image_json()) if self.image_present else (125, "")
            if arguments[:2] == ["container", "inspect"]:
                return (0, self._container_json()) if self.active else (125, "")
            if arguments[:1] == ["ps"]:
                self.pause_scope_present = True
                # Podman 6.2.1 rejects other states, including "restarting" and "dead".
                for argument in arguments:
                    if argument.startswith("status=") and argument[7:] not in PODMAN_CONTAINER_STATES:
                        raise AssertionError(f"unknown container state: {argument[7:]}")
                if self.podman_ps_rc != 0:
                    return self.podman_ps_rc, ""
                ids = list(self.running_containers)
                if self.active:
                    ids.append("cid-dagger-engine")
                return 0, ("\n".join(ids) + "\n") if ids else ""
            if arguments[:1] == ["pull"]:
                self.mutating.append(list(argv))
                self.image_present = True
                return 0, ""
            raise AssertionError(f"unexpected podman command {argv}")
        if name == "systemctl" and arguments[:1] == ["--user"]:
            return self.systemctl(argv, arguments[1:], check=check)
        return super().run(argv, check=check)

    def systemctl(self, argv, args, *, check=True):
        verb = args[0]
        if verb == "enable":
            raise AssertionError("generated Quadlet units must never be enabled with systemctl enable")
        if verb == "is-enabled":
            raise AssertionError("generated Quadlet units must not rely on is-enabled == enabled")
        if verb == "show":
            unit = args[-1]
            if unit == "default.target":
                wants = "dagger-engine.service" if self.wanted_by_default else ""
                return 0, f"Wants={wants}\n"
            units_dir = self.home / ".config/containers/systemd"
            if unit == "dagger-engine.service":
                if not self.generated:
                    return 0, (
                        "LoadState=not-found\nUnitFileState=\nFragmentPath=\nSourcePath=\n"
                        "WantedBy=\nActiveState=inactive\nSubState=dead\nNeedDaemonReload=no\n"
                    )
                return 0, (
                    f"LoadState=loaded\n"
                    f"UnitFileState=generated\n"
                    f"FragmentPath={self.runtime}/systemd/generator/dagger-engine.service\n"
                    f"SourcePath={units_dir}/dagger-engine.container\n"
                    f"WantedBy={'default.target' if self.wanted_by_default else ''}\n"
                    f"ActiveState={self.active_state}\n"
                    f"SubState={self.sub_state}\n"
                    f"NeedDaemonReload={'yes' if self.need_reload else 'no'}\n"
                )
            if unit == "dagger-engine-volume.service":
                if not self.generated:
                    return 0, (
                        "LoadState=not-found\nUnitFileState=\nFragmentPath=\nSourcePath=\n"
                        "WantedBy=\nActiveState=inactive\nSubState=dead\nNeedDaemonReload=no\n"
                    )
                return 0, (
                    f"LoadState=loaded\n"
                    f"UnitFileState=generated\n"
                    f"FragmentPath={self.runtime}/systemd/generator/dagger-engine-volume.service\n"
                    f"SourcePath={units_dir}/dagger-engine.volume\n"
                    f"WantedBy=\nActiveState=inactive\nSubState=dead\n"
                    f"NeedDaemonReload={'yes' if self.need_reload else 'no'}\n"
                )
            raise AssertionError(f"unexpected systemctl show {argv}")
        if verb == "list-units":
            if self.list_units_rc != 0:
                return self.list_units_rc, ""
            units = list(self.os_units)
            if self.active:
                units.append("dagger-engine.service")
            if self.pause_scope_present:
                units.append("podman-pause-deadbeef.scope")
            units.extend(self.extra_units)
            return 0, "\n".join(f"{u} loaded active running {u}" for u in units) + ("\n" if units else "")
        if verb == "daemon-reload":
            self.mutating.append(list(argv))
            units_dir = self.home / ".config/containers/systemd"
            if (units_dir / "dagger-engine.container").is_file() and (units_dir / "dagger-engine.volume").is_file():
                self.generated = True
                self.wanted_by_default = True
                self.need_reload = False
            return 0, ""
        if verb == "stop":
            target = args[-1]
            self.mutating.append(list(argv))
            if target == "dagger-engine.service":
                self._stop_engine()
            elif target.startswith("podman-pause-"):
                self.pause_scope_present = False
            return 0, ""
        if verb in ("start", "restart"):
            self.mutating.append(list(argv))
            self.container_image_id = self.image_id
            self.container_image_digest = self.image_digest
            self._start_engine()
            return 0, ""
        raise AssertionError(f"unexpected systemctl {argv}")


def outcome(capsys):
    captured = capsys.readouterr()
    assert captured.err == ""
    return json.loads(captured.out)


def ready_host(module, monkeypatch, tmp_path, *, free=50 * GIB, disk=190 * GIB,
               part_size=None, fs_size=None, fstype="btrfs", mountpoint="/home",
               source="/dev/vda2[/@home]", trailing_part_size=0):
    ci_home = tmp_path / "ci"
    ci_home.mkdir(mode=0o700, exist_ok=True)
    host = Host(
        module, monkeypatch, tmp_path,
        account=SimpleNamespace(pw_uid=UID, pw_dir=str(ci_home)),
        free=free, disk=disk, part_size=part_size, fs_size=fs_size,
        fstype=fstype, mountpoint=mountpoint, source=source,
        trailing_part_size=trailing_part_size,
    )
    host.linger, host.subid = "yes", "ci-executor:165536:65536\n"
    return host


# --- Report-only, unknown state, and owner root-step planning ---

def test_report_lists_root_steps_and_changes_nothing(tmp_path, monkeypatch, capsys):
    module = load()
    host = Host(module, monkeypatch, tmp_path, free=5 * GIB, disk=150 * GIB)
    assert module.main([]) == 0
    report = outcome(capsys)
    assert report["result"] == "reported"
    assert [step["id"] for step in report["root_steps"] if not step["done"]] == ["ci_user", "linger", "disk"]
    assert report["root_steps"][0]["commands"] == [
        "sudo useradd --create-home --shell /usr/bin/nologin --user-group ci-executor"
    ]
    disk = report["root_steps"][2]
    assert disk["commands"] == [] and disk["note"] == "grow_the_virtual_disk_first"
    # 2 GiB EFI partition is occupied space, never counted as unallocated.
    assert disk["grow_bytes"] == 40 * GIB
    assert report["pin_drift"] == {"status": "not_applied", "last_apply": None}
    assert report["host"]["podman"] == "podman version 6.2.1"
    assert host.ci_phases == [] and not (tmp_path / ".local").exists()
    assert {command[0] for command in host.calls} <= {
        "/usr/bin/loginctl", "/usr/bin/podman", "/usr/bin/uv", "/usr/bin/findmnt", "/usr/bin/lsblk"
    }


def test_report_distinguishes_inaccessible_receipt_as_unknown(tmp_path, monkeypatch, capsys):
    module = load()
    ci_home = tmp_path / "ci"
    ci_home.mkdir(mode=0o700)
    host = ready_host(module, monkeypatch, tmp_path, free=50 * GIB, disk=190 * GIB)
    orig_read = Path.read_text

    def deny_ci_receipt(self, *args, **kwargs):
        if self == ci_home / module.LAST_SUCCESS:
            raise PermissionError("permission denied")
        return orig_read(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", deny_ci_receipt)
    assert module.main([]) == 0
    report = outcome(capsys)
    assert report["pin_drift"]["status"] == "unknown"
    assert report["pin_drift"]["last_apply"] is None
    assert not (tmp_path / ".local").exists()
    assert host.ci_phases == []


def test_report_prints_subordinate_ranges_linger_and_resolved_mount_commands(tmp_path, monkeypatch, capsys):
    module = load()
    ci_home = tmp_path / "ci"
    ci_home.mkdir(mode=0o700)
    host = Host(
        module, monkeypatch, tmp_path,
        account=SimpleNamespace(pw_uid=UID, pw_dir=str(ci_home)),
        free=10 * GIB, disk=190 * GIB, part_size=148 * GIB, fs_size=148 * GIB,
        mountpoint="/home", source="/dev/vda2[/@home]",
    )
    host.subid = "ci-executor:100000:1024\nother:101024:65536\n"
    assert module.main([]) == 0
    user, linger, disk = outcome(capsys)["root_steps"]
    assert user["commands"] == [
        "sudo usermod --add-subuids 166560-232095 ci-executor",
        "sudo usermod --add-subgids 166560-232095 ci-executor",
    ]
    assert linger["commands"] == ["sudo loginctl enable-linger ci-executor"]
    assert disk["commands"] == [
        "sudo parted --script /dev/vda resizepart 2 100%",
        "sudo partx --update /dev/vda",
        "sudo btrfs filesystem resize max /home",
    ]
    assert not any(step["done"] for step in (user, linger, disk))


def test_disk_step_refuses_free_space_alone_without_actual_growth(tmp_path, monkeypatch, capsys):
    module = load()
    host = ready_host(module, monkeypatch, tmp_path, free=60 * GIB, disk=150 * GIB)
    assert module.main(["--apply"]) == 2
    result = outcome(capsys)
    assert (result["result"], result["reason"]) == ("root_step_required", "disk")
    step = result["root_steps"][2]
    assert step["commands"] == [] and step["note"] == "grow_the_virtual_disk_first"
    assert step["grow_bytes"] == 40 * GIB
    assert host.ci_phases == []


@pytest.mark.parametrize("disk, expected_grow", [(150 * GIB, 40 * GIB), (160 * GIB, 30 * GIB), (189 * GIB, 1 * GIB)])
def test_disk_step_computes_exact_virtual_disk_shortfall_ignoring_efi(tmp_path, monkeypatch, capsys, disk, expected_grow):
    module = load()
    # Realistic 150 GiB guest root/home partition after 1 MiB GPT alignment + 2 GiB EFI + 33-sector backup GPT.
    real_part = 150 * GIB - 2 * GIB - 2048 * 512 - 33 * 512
    host = ready_host(module, monkeypatch, tmp_path, free=10 * GIB, disk=disk, part_size=real_part, fs_size=real_part)
    assert module.main(["--apply"]) == 2
    result = outcome(capsys)
    assert (result["result"], result["reason"]) == ("root_step_required", "disk")
    step = result["root_steps"][2]
    assert step["commands"] == [] and step["note"] == "grow_the_virtual_disk_first"
    assert step["grow_bytes"] == expected_grow
    assert host.ci_phases == []


def test_disk_step_prints_only_filesystem_resize_after_partial_growth(tmp_path, monkeypatch, capsys):
    module = load()
    # Disk grown to 190 GiB and partition extended to full ~188 GiB, but filesystem still at 148 GiB.
    host = ready_host(module, monkeypatch, tmp_path, free=10 * GIB, disk=190 * GIB, fs_size=148 * GIB, mountpoint="/srv/ci")
    assert module.main(["--apply"]) == 2
    result = outcome(capsys)
    step = result["root_steps"][2]
    assert step["note"] == "extend_filesystem_only"
    assert step["commands"] == ["sudo btrfs filesystem resize max /srv/ci"]
    assert host.ci_phases == []


def test_disk_step_refuses_commands_for_non_final_partition_and_unrecognized_layouts(tmp_path, monkeypatch, capsys):
    module = load()
    host = ready_host(
        module, monkeypatch, tmp_path, free=10 * GIB, disk=200 * GIB,
        part_size=148 * GIB, fs_size=148 * GIB, trailing_part_size=1 * GIB,
    )
    assert module.main([]) == 0
    step = outcome(capsys)["root_steps"][2]
    assert step["done"] is False and step["commands"] == [] and step["note"] == "partition_not_last"

    host.answer_layout("/dev/mapper/root", gpt_devices(disk=300 * GIB))
    assert module.main([]) == 0
    step = outcome(capsys)["root_steps"][2]
    assert step["done"] is False and step["commands"] == [] and (step["note"], step["source"]) == (
        "layout_unrecognized", "/dev/mapper/root"
    )

    # Multi-device btrfs shares one fs_uuid across two disks -> refuse commands.
    extra = [{
        "name": "vdb", "path": "/dev/vdb", "type": "disk", "size": 100 * GIB,
        "start": None, "log-sec": 512, "pttype": "gpt", "partn": None,
        "pkname": None, "fstype": "btrfs", "uuid": FS_UUID, "partuuid": None, "fssize": 100 * GIB,
    }]
    host.answer_layout("/dev/vda2[/@home]", gpt_devices(disk=200 * GIB, part_size=148 * GIB, extra_devices=extra))
    assert module.main([]) == 0
    step = outcome(capsys)["root_steps"][2]
    assert step["done"] is False and step["commands"] == [] and step["note"] == "layout_unrecognized"


def test_every_printed_root_command_passes_shell_syntax(tmp_path, monkeypatch):
    module = load()
    commands = set()
    for absent in (True, False):
        if absent:
            host = Host(module, monkeypatch, tmp_path, free=10 * GIB, disk=190 * GIB, part_size=148 * GIB, fs_size=148 * GIB)
        else:
            host = ready_host(module, monkeypatch, tmp_path, free=10 * GIB, disk=190 * GIB, part_size=148 * GIB, fs_size=148 * GIB)
            host.subid = "ci-executor:100000:1024\nother:101024:65536\n"
            host.linger = "no"
        for mount, source, fstype, name in (
            ("/home", "/dev/vda2[/@home]", "btrfs", "vda"),
            ("/srv/ci home", "/dev/vda2[/@ci]", "btrfs", "vda"),
            ("/home", "/dev/sda2", "ext4", "sda"),
        ):
            host.answer_layout(
                source,
                gpt_devices(disk=200 * GIB, part_size=148 * GIB, fs_size=148 * GIB, fstype=fstype, name=name),
                mountpoint=mount, fstype=fstype, fs_total=148 * GIB,
            )
            commands.update(command for step in module.root_steps() for command in step["commands"])
            # Also partial-growth filesystem-only command.
            host.answer_layout(
                source,
                gpt_devices(disk=200 * GIB, fs_size=148 * GIB, fstype=fstype, name=name),
                mountpoint=mount, fstype=fstype, fs_total=148 * GIB,
            )
            commands.update(command for step in module.root_steps() for command in step["commands"])
    assert len(commands) >= 11 and all(command.startswith("sudo ") for command in commands)
    subprocess.run(["bash", "-n"], input="\n".join(sorted(commands)), text=True, check=True)


def test_apply_stops_at_an_outstanding_root_step_without_escalating(tmp_path, monkeypatch, capsys):
    module = load()
    host = Host(module, monkeypatch, tmp_path)
    assert module.main(["--apply"]) == 2
    result = outcome(capsys)
    assert (result["result"], result["reason"]) == ("root_step_required", "ci_user")
    assert host.ci_phases == []
    assert not (tmp_path / ".local").exists()
    assert all("sudo" not in command[0] and "systemctl" not in command[0] for command in host.calls)


def test_apply_refuses_an_unsupported_machine_before_touching_the_ci_user(tmp_path, monkeypatch, capsys):
    module = load()
    host = ready_host(module, monkeypatch, tmp_path)
    monkeypatch.setattr(module.platform, "machine", lambda: "x86_64")
    assert module.main(["--apply"]) == 1
    result = outcome(capsys)
    assert (result["result"], result["reason"], result["detail"]) == ("refused", "unsupported_platform", "x86_64")
    assert host.ci_phases == []
    assert not (tmp_path / ".local").exists()


def test_owner_apply_never_writes_owner_receipt_and_enters_ci_phase_on_unknown_reapply_headroom(tmp_path, monkeypatch, capsys):
    module = load()
    # Disk/part/fs extended to 190 GiB, but only 17 GiB free (< 40 GiB) and owner cannot read CI receipt.
    host = ready_host(module, monkeypatch, tmp_path, free=17 * GIB, disk=190 * GIB)
    assert module.main(["--apply"]) == 0
    result = outcome(capsys)
    assert result["result"] == "applied"
    [(phase, files)] = host.ci_phases
    assert phase == "apply" and files == {name: (RUNTIME / name).read_text() for name in PAYLOAD}
    # Owner home NEVER gets a mirror receipt.
    assert not (tmp_path / ".local").exists()


def test_stop_runs_under_disk_pressure_and_without_runtime_files(tmp_path, monkeypatch, capsys):
    module = load()
    Host(module, monkeypatch, tmp_path)
    assert module.main(["--stop"]) == 2
    assert outcome(capsys)["result"] == "root_step_required"

    host = ready_host(module, monkeypatch, tmp_path, free=0, disk=150 * GIB)
    host.layout_enabled = False
    monkeypatch.setattr(module, "runtime_files", lambda: (_ for _ in ()).throw(AssertionError("stop must not read runtime files")))
    assert module.main(["--stop"]) == 0
    assert outcome(capsys)["result"] == "stopped"
    assert host.ci_phases == [("stop", {})]
    assert not (tmp_path / ".local").exists()


@pytest.mark.parametrize("stderr, reason", [
    ("sudo: a password is required\n", "sudo_credential_required"),
    ("sudo: unknown user: ci-executor\n", "ci_phase_failed"),
])
def test_the_ci_phase_never_prompts_for_a_password(monkeypatch, stderr, reason):
    module = load()
    seen = []

    def sudo(argv, **options):
        seen.append((argv, options))
        return SimpleNamespace(returncode=1, stdout="", stderr=stderr)

    monkeypatch.setattr(module.subprocess, "run", sudo)
    with pytest.raises(module.Refused, match=f"^{reason}$"):
        module.as_ci("apply", PAYLOAD)
    argv, options = seen[0]
    assert argv[:7] == ["sudo", "-n", "-H", "-u", "ci-executor", "--", "/usr/bin/python3"]
    assert argv[7:10] == ["-I", "-c", SCRIPT.read_text()] and argv[10:] == ["--as-ci", "apply"]
    assert options["input"] == json.dumps(PAYLOAD) and options["env"]["PATH"] == "/usr/bin:/bin"


def test_the_ci_phase_starts_from_a_neutral_directory_not_the_owner_cwd(monkeypatch, tmp_path):
    module = load()
    # The first live apply ran from a project directory the CI user cannot read:
    # sudo keeps the caller's directory and `podman pull` failed with "cannot chdir".
    owner_cwd = tmp_path / "owner-project"
    owner_cwd.mkdir(mode=0o700)
    monkeypatch.chdir(owner_cwd)
    seen = []

    def sudo(argv, **options):
        seen.append(options)
        return SimpleNamespace(returncode=0, stdout=json.dumps({"schema_version": 1, "result": "applied"}), stderr="")

    monkeypatch.setattr(module.subprocess, "run", sudo)
    assert module.as_ci("apply", PAYLOAD)["result"] == "applied"
    assert seen[0]["cwd"] == "/" and set(seen[0]["env"]) == {"PATH", "HOME", "LANG"}


@pytest.mark.parametrize("returncode, payload_out, phase", [
    (1, {"schema_version": 1, "result": "applied"}, "apply"),
    (0, {"schema_version": 1, "result": "applied"}, "stop"),
    (0, {"schema_version": 2, "result": "applied"}, "apply"),
])
def test_as_ci_rejects_inconsistent_phase_results(monkeypatch, returncode, payload_out, phase):
    module = load()
    monkeypatch.setattr(
        module.subprocess, "run",
        lambda argv, **options: SimpleNamespace(returncode=returncode, stdout=json.dumps(payload_out), stderr=""),
    )
    with pytest.raises(module.Refused, match="^ci_phase_failed$"):
        module.as_ci(phase, PAYLOAD if phase == "apply" else {})


def test_the_ci_phase_refuses_any_account_but_the_ci_user(tmp_path, monkeypatch):
    module = load()
    monkeypatch.setattr(module, "account_of", lambda name: SimpleNamespace(pw_uid=os.getuid() + 1, pw_dir=str(tmp_path)))
    with pytest.raises(module.Refused, match="^wrong_user$"):
        module.ci("apply", PAYLOAD)


# --- CI-user apply, generated Quadlets, receipt, budget, no-op, and failure regressions ---

def test_apply_installs_each_pinned_component_generates_quadlets_and_writes_ci_receipt(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        result = module.ci_apply(executor.home, PAYLOAD)
        assert result["result"] == "applied"
        assert {name: item["result"] for name, item in result["components"].items()} == {
            "cli": "applied", "sdk": "applied", "engine": "applied"
        }
        binary = executor.home / ".local/bin/dagger"
        assert binary.read_bytes() == BINARY and stat.S_IMODE(binary.stat().st_mode) == 0o755
        state = executor.home / ".local/share/dagger-ci"
        assert (state / "sdk/uv.lock").read_text() == LOCKFILE
        assert json.loads((state / "engine.json").read_text()) == module.CACHE_CAP
        units = executor.home / ".config/containers/systemd"
        assert (units / "dagger-engine.container").read_text() == module.CONTAINER_UNIT
        assert (units / "dagger-engine.volume").read_text() == module.VOLUME_UNIT
        assert stat.S_IMODE(executor.home.stat().st_mode) == 0o700
        assert stat.S_IMODE(state.stat().st_mode) == 0o700
        # No systemctl enable! Only uv sync, podman pull, daemon-reload, start.
        assert [[Path(cmd[0]).name, cmd[1]] for cmd in executor.mutating] == [
            ["uv", "sync"], ["podman", "pull"], ["systemctl", "--user"], ["systemctl", "--user"]
        ]
        assert [cmd[2] for cmd in executor.mutating if Path(cmd[0]).name == "systemctl"] == [
            "daemon-reload", "start"
        ]
        # Usage is measured where Podman's subordinate-ID-owned storage is readable.
        assert ["podman", "unshare", "du", "-s", "-B1", "-x", str(executor.home)] in executor.calls
        # CI-owned last-success receipt with private permissions and provisioning proof.
        receipt_path = executor.home / module.LAST_SUCCESS
        assert stat.S_IMODE(receipt_path.stat().st_mode) == 0o600
        assert stat.S_IMODE(receipt_path.parent.stat().st_mode) == 0o700
        receipt = json.loads(receipt_path.read_text())
        assert receipt["schema_version"] == 1 and receipt["result"] == "applied"
        assert receipt["verified_at"] == result["verified_at"]
        assert receipt["pins"]["engine_manifest_digest"] == module.ENGINE_MANIFEST_DIGEST
        assert receipt["provisioning"]["original_disk_bytes"] == 150 * GIB
        assert receipt["provisioning"]["expanded_disk_bytes"] == 190 * GIB
        assert receipt["provisioning"]["initial_free_bytes"] == 50 * GIB
        assert receipt["provisioning"]["backing_storage"]["fs_uuid"] == FS_UUID
        assert not (tmp_path / ".local").exists()
        engine = result["components"]["engine"]
        assert (engine["version"], engine["platform"], engine["image_manifest_digest"]) == (
            "0.21.10", "linux/arm64", module.ENGINE_MANIFEST_DIGEST
        )
    finally:
        executor.close()


def test_second_apply_is_true_noop_and_leaves_receipt_bytes_and_mtime_untouched(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        first = module.ci_apply(executor.home, PAYLOAD)
        assert first["result"] == "applied"
        receipt_path = executor.home / module.LAST_SUCCESS
        receipt_bytes = receipt_path.read_bytes()
        before = {path: path.stat().st_mtime_ns for path in executor.home.rglob("*") if path != executor.socket_path}
        executor.mutating.clear()
        executor.download_count = 0

        second = module.ci_apply(executor.home, PAYLOAD)
        assert second["result"] == "already_current"
        assert executor.mutating == [] and executor.download_count == 0
        assert {name: item["result"] for name, item in second["components"].items()} == {
            "cli": "already_current", "sdk": "already_current", "engine": "already_current"
        }
        assert receipt_path.read_bytes() == receipt_bytes
        after = {path: path.stat().st_mtime_ns for path in executor.home.rglob("*") if path != executor.socket_path}
        assert after == before
    finally:
        executor.close()


def test_reapply_enforces_25_gib_budget_plus_8_gib_floor_and_retains_provisioning_proof(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path, free=50 * GIB, disk=190 * GIB, used_bytes=2 * GIB)
    try:
        first = module.ci_apply(executor.home, PAYLOAD)
        original_provisioning = json.loads((executor.home / module.LAST_SUCCESS).read_text())["provisioning"]
        assert first["result"] == "applied"

        # Worked example: 16 GiB used -> 9 GiB remaining budget + 8 GiB floor = 17 GiB required.
        executor.used_bytes = 16 * GIB
        executor.free = 17 * GIB
        executor.mutating.clear()
        assert module.ci_apply(executor.home, PAYLOAD)["result"] == "already_current"
        assert executor.mutating == []

        # Upgrade retains original provisioning proof across upgrades.
        upgraded = module.ci_apply(executor.home, {**PAYLOAD, "uv.lock": LOCKFILE + "# refreshed\n"})
        assert upgraded["result"] == "applied"
        assert {name: item["result"] for name, item in upgraded["components"].items()} == {
            "cli": "already_current", "sdk": "applied", "engine": "already_current"
        }
        receipt = json.loads((executor.home / module.LAST_SUCCESS).read_text())
        assert receipt["provisioning"] == original_provisioning

        # 1 byte below 17 GiB free -> refused, previous receipt preserved!
        before_bytes = (executor.home / module.LAST_SUCCESS).read_bytes()
        executor.free = 17 * GIB - 1
        with pytest.raises(module.Refused, match="^disk_headroom_lost$"):
            module.ci_apply(executor.home, PAYLOAD)
        assert (executor.home / module.LAST_SUCCESS).read_bytes() == before_bytes

        # Over 25 GiB CI usage even with ample free space -> refused!
        executor.used_bytes = 25 * GIB + 1
        executor.free = 40 * GIB
        with pytest.raises(module.Refused, match="^disk_headroom_lost$"):
            module.ci_apply(executor.home, PAYLOAD)
        assert (executor.home / module.LAST_SUCCESS).read_bytes() == before_bytes

        # Unknown CI usage measurement -> fail closed!
        executor.used_bytes = None
        executor.free = 50 * GIB
        with pytest.raises(module.Refused, match="^disk_headroom_lost$"):
            module.ci_apply(executor.home, PAYLOAD)
        assert (executor.home / module.LAST_SUCCESS).read_bytes() == before_bytes
    finally:
        executor.close()


def test_corrupt_or_different_storage_receipt_cannot_authorize_reapply_budget(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path, free=50 * GIB, disk=190 * GIB, used_bytes=2 * GIB)
    try:
        assert module.ci_apply(executor.home, PAYLOAD)["result"] == "applied"
        receipt_path = executor.home / module.LAST_SUCCESS

        # Different backing filesystem UUID -> cannot reuse old provisioning, needs initial 40 GiB.
        executor.free = 17 * GIB
        executor.used_bytes = 16 * GIB
        executor.devices_json = gpt_devices(disk=190 * GIB, fs_uuid="11111111-1111-4111-8111-111111111111")
        result = module.ci_apply(executor.home, PAYLOAD)
        assert (result["result"], result["reason"]) == ("root_step_required", "disk")

        # Restore UUID, corrupt receipt -> cannot reuse old provisioning.
        executor.devices_json = gpt_devices(disk=190 * GIB, fs_uuid=FS_UUID)
        receipt_path.write_text("{corrupt")
        result = module.ci_apply(executor.home, PAYLOAD)
        assert (result["result"], result["reason"]) == ("root_step_required", "disk")

        # Unsupported receipt schema -> cannot reuse old provisioning.
        receipt_path.write_text(json.dumps({"schema_version": 99, "result": "applied"}))
        result = module.ci_apply(executor.home, PAYLOAD)
        assert (result["result"], result["reason"]) == ("root_step_required", "disk")
    finally:
        executor.close()


def test_apply_rejects_stale_or_unlinked_generated_unit(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        # Simulate daemon-reload failing to produce default.target dependency.
        orig_systemctl = executor.systemctl

        def broken_reload(argv, args, *, check=True):
            result = orig_systemctl(argv, args, check=check)
            if args[0] == "daemon-reload":
                executor.wanted_by_default = False
            return result

        monkeypatch.setattr(executor, "systemctl", broken_reload)
        with pytest.raises(module.Refused, match="^command_failed$"):
            module.ci_apply(executor.home, PAYLOAD)
        assert not (executor.home / module.LAST_SUCCESS).exists()
    finally:
        executor.close()


def test_engine_image_check_matches_how_podman_records_a_pinned_index_pull(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        executor.image_present = True
        # Observed on Podman 6.2.1 (graphroot store): Digest is the pull
        # reference's digest, the index, and RepoDigests lists the index and the
        # selected linux/arm64 manifest. The first live apply was refused here.
        assert (executor.image_digest, executor.image_repo_digests) == (
            module.ENGINE_INDEX_DIGEST, [module.ENGINE_IMAGE, module.ENGINE_MANIFEST_IMAGE]
        )
        assert module.inspect_engine_image({}) == {"id": IMAGE_ID}
        executor.image_digest = module.ENGINE_MANIFEST_DIGEST
        assert module.inspect_engine_image({}) == {"id": IMAGE_ID}

        original = {"image_repo_digests": executor.image_repo_digests, "image_arch": executor.image_arch,
                    "image_os": executor.image_os}
        for label, attribute, value in (
            ("selected arm64 manifest digest missing", "image_repo_digests", [module.ENGINE_IMAGE]),
            ("pinned index digest missing", "image_repo_digests", [module.ENGINE_MANIFEST_IMAGE]),
            ("another manifest stands in for arm64", "image_repo_digests",
             [module.ENGINE_IMAGE, "registry.dagger.io/engine@sha256:" + "f" * 64]),
            ("amd64 image", "image_arch", "amd64"),
            ("non-linux image", "image_os", "darwin"),
        ):
            setattr(executor, attribute, value)
            assert module.inspect_engine_image({}) is None, label
            setattr(executor, attribute, original[attribute])
    finally:
        executor.close()


def test_apply_verifies_index_and_platform_manifest_digests_and_restarts_drifted_container(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        # RepoDigests without the pinned index -> refused!
        executor.image_repo_digests = [module.ENGINE_MANIFEST_IMAGE]
        with pytest.raises(module.Refused, match="^engine_image_mismatch$"):
            module.ci_apply(executor.home, PAYLOAD)

        # Valid image succeeds.
        executor.image_repo_digests = [module.ENGINE_IMAGE, module.ENGINE_MANIFEST_IMAGE]
        assert module.ci_apply(executor.home, PAYLOAD)["result"] == "applied"

        # The same image ID reported with a `sha256:` prefix is still the same image.
        executor.mutating.clear()
        executor.container_image_id = "sha256:" + IMAGE_ID
        assert module.ci_apply(executor.home, PAYLOAD)["result"] == "already_current"
        assert executor.mutating == []

        # Already-active container running a different image ID triggers restart to reconcile!
        executor.mutating.clear()
        executor.container_image_id = "f" * 64
        reconciled = module.ci_apply(executor.home, PAYLOAD)
        assert reconciled["result"] == "applied"
        assert reconciled["components"]["engine"]["result"] == "applied"
        assert [cmd[2] for cmd in executor.mutating if Path(cmd[0]).name == "systemctl"] == ["restart"]
    finally:
        executor.close()


@pytest.mark.parametrize("socket_kind, create_sock, expected", [
    ("unix", False, "engine_socket_missing"),
    ("file", True, "engine_socket_exposed"),
    ("symlink", True, "engine_socket_exposed"),
])
def test_apply_rejects_missing_non_socket_and_symlink_endpoints(tmp_path, monkeypatch, socket_kind, create_sock, expected):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        executor.socket_kind = socket_kind
        executor.create_socket_on_start = create_sock
        with pytest.raises(module.Refused, match=f"^{expected}$"):
            module.ci_apply(executor.home, PAYLOAD)
        assert not (executor.home / module.LAST_SUCCESS).exists()
    finally:
        executor.close()


def test_apply_rejects_exposed_socket_dir_external_bind_and_exposed_ports(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        # Exposed socket directory permissions.
        executor.socket_path.parent.mkdir(parents=True, exist_ok=True)
        orig_start = executor._start_engine

        def start_exposed_dir():
            orig_start()
            executor.socket_path.parent.chmod(0o755)

        monkeypatch.setattr(executor, "_start_engine", start_exposed_dir)
        with pytest.raises(module.Refused, match="^engine_socket_exposed$"):
            module.ci_apply(executor.home, PAYLOAD)

        # External bind mount outside CI home.
        monkeypatch.setattr(executor, "_start_engine", orig_start)
        executor.socket_path.parent.chmod(0o700)
        executor.container_extra_mounts = [{"Type": "bind", "Source": "/etc/passwd", "Destination": "/host-passwd"}]
        with pytest.raises(module.Refused, match="^engine_socket_exposed$"):
            module.ci_apply(executor.home, PAYLOAD)

        # Exposed TCP port.
        executor.container_extra_mounts = []
        executor.container_ports = {"1234/tcp": [{"HostIp": "127.0.0.1", "HostPort": "1234"}]}
        with pytest.raises(module.Refused, match="^engine_socket_exposed$"):
            module.ci_apply(executor.home, PAYLOAD)
    finally:
        executor.close()


def test_apply_refuses_cli_checksum_mismatch_before_next_component(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        monkeypatch.setattr(module, "CLI_ARCHIVE_SHA256", "0" * 64)
        with pytest.raises(module.Refused, match="^cli_checksum_mismatch$") as refused:
            module.ci_apply(executor.home, PAYLOAD)
        assert refused.value.components == {"cli": {"result": "refused", "reason": "cli_checksum_mismatch"}}
        assert list((executor.home / ".local/bin").iterdir()) == []
        assert executor.mutating == [] and not (executor.home / ".local/share/dagger-ci/sdk/uv.lock").exists()
    finally:
        executor.close()


@pytest.mark.parametrize("probe, probe_rc, reason", [
    ("0.21.11 linux/arm64", 0, "engine_version_mismatch"),
    ("0.21.10 linux/amd64", 0, "engine_platform_mismatch"),
    ("", 0, "engine_version_mismatch"),
    ("0.21.10 linux/arm64", 1, "engine_version_mismatch"),
])
def test_apply_refuses_wrong_engine_version_platform_or_failed_probe(tmp_path, monkeypatch, probe, probe_rc, reason):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        executor.probe = probe
        executor.probe_rc = probe_rc
        with pytest.raises(module.Refused, match=f"^{reason}$") as refused:
            module.ci_apply(executor.home, PAYLOAD)
        assert refused.value.components["engine"] == {"result": "refused", "reason": reason}
        assert not (executor.home / module.LAST_SUCCESS).exists()
    finally:
        executor.close()


def test_apply_refuses_without_the_ci_users_system_manager(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        monkeypatch.setattr(module, "ci_environment", lambda home: {"XDG_RUNTIME_DIR": str(tmp_path / "absent")})
        with pytest.raises(module.Refused, match="^user_manager_unavailable$"):
            module.ci_apply(executor.home, PAYLOAD)
        assert executor.calls == []
    finally:
        executor.close()


# --- Verified stop, OS runtime tolerance, failure probes, and restart after stop ---

def test_stop_permits_lingering_os_services_preserves_state_and_reapply_restarts_cleanly(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        assert module.ci_apply(executor.home, PAYLOAD)["result"] == "applied"
        receipt_path = executor.home / module.LAST_SUCCESS
        receipt_before = receipt_path.read_bytes()
        executor.mutating.clear()
        executor.download_count = 0

        # Low space does not block stop; lingering init.scope + dbus-broker.service + systemd-* are allowed,
        # as is Podman's own network-wait unit, which is still activating during an engine start.
        executor.free = 0
        executor.os_units = ["init.scope", "dbus-broker.service", "systemd-tmpfiles-clean.service",
                             "podman-user-wait-network-online.service"]
        stopped = module.ci_stop(executor.home, {})
        assert stopped == {"schema_version": 1, "result": "stopped", "components": {"engine": {"result": "stopped"}}}
        assert not executor.socket_path.exists()
        assert (executor.home / ".local/share/dagger-ci/engine.json").exists()
        assert receipt_path.read_bytes() == receipt_before
        # Only states Podman accepts are queried; the first live stop was refused on "restarting".
        query = [cmd for cmd in executor.calls if Path(cmd[0]).name == "podman" and cmd[1] == "ps"][-1]
        assert [argument for argument in query if argument.startswith("status=")] == [
            "status=running", "status=paused", "status=stopping", "status=removing"
        ]

        # Reapply after stop restores service without redownloading, resyncing, pulling, or reloading.
        # With 2 GiB used, (25 - 2) + 8 = 31 GiB free is required; 30 GiB refuses cleanly.
        executor.free = 30 * GIB
        with pytest.raises(module.Refused, match="^disk_headroom_lost$"):
            module.ci_apply(executor.home, PAYLOAD)
        executor.free = 31 * GIB
        executor.mutating.clear()
        restarted = module.ci_apply(executor.home, PAYLOAD)
        assert restarted["result"] == "applied"
        assert {name: item["result"] for name, item in restarted["components"].items()} == {
            "cli": "already_current", "sdk": "already_current", "engine": "applied"
        }
        assert executor.download_count == 0
        assert executor.mutating == [["systemctl", "--user", "start", "dagger-engine.service"]]
    finally:
        executor.close()


def test_stop_refusal_reports_why_the_container_probe_failed(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        assert module.ci_apply(executor.home, PAYLOAD)["result"] == "applied"
        executor.podman_ps_rc = 125
        executor.podman_ps_stderr = "Error: unknown container state: restarting: invalid argument\n"
        with pytest.raises(module.Refused, match="^executor_still_running$") as refused:
            module.ci_stop(executor.home, {})
        assert refused.value.detail == "podman_probe_failed: Error: unknown container state: restarting: invalid argument"
    finally:
        executor.close()


def test_usage_is_measured_inside_the_ci_users_podman_namespace_and_retried(monkeypatch):
    module = load()
    calls = []
    answers = iter([
        (1, "", "du: cannot access '/home/ci-executor/.local/share/dagger-ci/run/x': No such file or directory"),
        (0, "640479232\t/home/ci-executor\n", ""),
    ])

    def unshare(argv, **options):
        calls.append(list(argv))
        return next(answers)

    monkeypatch.setattr(module, "run_with_stderr", unshare)
    # Rootless Podman and the engine own parts of the home through subordinate IDs
    # that the CI user itself cannot read; the first live applies refused on that.
    home = Path("/home/ci-executor")
    assert module.ci_usage_bytes(home, {}) == 640479232
    assert [[Path(cmd[0]).name, *cmd[1:2], Path(cmd[2]).name, *cmd[3:]] for cmd in calls] == [
        ["podman", "unshare", "du", "-s", "-B1", "-x", str(home)]
    ] * 2

    # A partial total from a failed walk is never used; the cause is named.
    failures = iter([
        (1, "1\t/home/ci-executor\n", "du: cannot read directory '/home/ci-executor/work': Permission denied"),
        (125, "", ""),
        (1, "", "du: last"),
    ])
    monkeypatch.setattr(module, "run_with_stderr", lambda argv, **options: next(failures))
    with pytest.raises(module.CapacityUnknown, match="^du: last$"):
        module.ci_usage_bytes(home, {})


def test_stop_fails_closed_on_active_scope_container_process_live_socket_or_failed_probes(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    try:
        assert module.ci_apply(executor.home, PAYLOAD)["result"] == "applied"

        # 1. Running executor scope remains.
        executor.extra_units = ["libpod-abc123.scope"]
        with pytest.raises(module.Refused, match="^executor_still_running$"):
            module.ci_stop(executor.home, {})
        executor.extra_units = []

        # 2. Failed podman ps probe cannot prove stop.
        executor.podman_ps_rc = 125
        with pytest.raises(module.Refused, match="^executor_still_running$"):
            module.ci_stop(executor.home, {})
        executor.podman_ps_rc = 0

        # 3. Failed systemctl list-units probe cannot prove stop.
        executor.list_units_rc = 1
        with pytest.raises(module.Refused, match="^executor_still_running$"):
            module.ci_stop(executor.home, {})
        executor.list_units_rc = 0

        # 4. Rogue CI workload process remains.
        executor.ci_processes = ["pid:4242:dagger-engine"]
        with pytest.raises(module.Refused, match="^executor_still_running$"):
            module.ci_stop(executor.home, {})
        executor.ci_processes = []

        # 5. Live listening socket remains even if systemd claims inactive.
        live = bind_unix_socket(executor.socket_path)
        try:
            orig_stop = executor._stop_engine

            def stop_leaving_socket():
                executor.active = False
                executor.active_state = "inactive"
                executor.sub_state = "dead"

            monkeypatch.setattr(executor, "_stop_engine", stop_leaving_socket)
            with pytest.raises(module.Refused, match="^executor_still_running$"):
                module.ci_stop(executor.home, {})
            monkeypatch.setattr(executor, "_stop_engine", orig_stop)
        finally:
            if live is not None:
                live.close()
    finally:
        executor.close()


def test_unexpected_ci_processes_allows_os_units_and_catches_workload_processes(tmp_path):
    module = load()
    proc = tmp_path / "proc"
    proc.mkdir()
    uid = 2000

    def add_proc(pid: int, ppid: int, proc_uid: int, name: str, cgroup: str):
        d = proc / str(pid)
        d.mkdir()
        (d / "status").write_text(f"Name:\t{name}\nPPid:\t{ppid}\nUid:\t{proc_uid}\t{proc_uid}\t{proc_uid}\t{proc_uid}\n")
        (d / "cgroup").write_text(f"0::{cgroup}\n")

    # Allowed OS units for uid 2000.
    add_proc(100, 1, uid, "systemd", f"/user.slice/user-{uid}.slice/user@{uid}.service/init.scope")
    add_proc(101, 100, uid, "(sd-pam)", f"/user.slice/user-{uid}.slice/user@{uid}.service/init.scope")
    add_proc(102, 100, uid, "dbus-broker", f"/user.slice/user-{uid}.slice/user@{uid}.service/session.slice/dbus-broker.service")
    # Self process (running ci_stop) and other user's process.
    add_proc(500, 499, uid, "python3", "/user.slice/user-1000.slice/user@1000.service/app.slice/herdr.service")
    add_proc(600, 1, 1000, "chrome", "/user.slice/user-1000.slice/user@1000.service/app.slice/chrome.scope")

    assert module.unexpected_ci_processes(uid, proc_root=proc, self_pid=500) == []

    # Rogue workload process in dagger-engine or libpod scope -> caught!
    add_proc(700, 100, uid, "buildkitd", f"/user.slice/user-{uid}.slice/user@{uid}.service/libpod-123.scope")
    assert module.unexpected_ci_processes(uid, proc_root=proc, self_pid=500) == ["pid:700:buildkitd"]

    # Missing /proc -> None (fail closed).
    assert module.unexpected_ci_processes(uid, proc_root=tmp_path / "missing", self_pid=500) is None


# --- SDK runtime inputs, pins, contract, Quadlet dry-run, and isolated chezmoi install ---

def test_runtime_files_verify_pyproject_and_lock_together(monkeypatch, tmp_path):
    module = load()
    assert module.validate_runtime_files(PAYLOAD)["pyproject_sha256"] == hashlib.sha256(PYPROJECT.encode()).hexdigest()

    # Mismatched pyproject.toml even when uv.lock matches -> refused!
    bad_pyproject = PYPROJECT.replace("0.21.10", "0.21.11")
    with pytest.raises(module.Refused, match="^sdk_pin_mismatch$"):
        module.validate_runtime_files({"pyproject.toml": bad_pyproject, "uv.lock": LOCKFILE})

    # Mismatched uv.lock -> refused!
    bad_lock = LOCKFILE.replace('version = "0.21.10"', 'version = "0.21.11"')
    with pytest.raises(module.Refused, match="^sdk_pin_mismatch$"):
        module.validate_runtime_files({"pyproject.toml": PYPROJECT, "uv.lock": bad_lock})

    # Unrelated project name in uv.lock -> refused!
    unlinked_lock = LOCKFILE.replace("dotfiles-ai-continuous-validation-dagger", "other-project")
    with pytest.raises(module.Refused, match="^sdk_pin_mismatch$"):
        module.validate_runtime_files({"pyproject.toml": PYPROJECT, "uv.lock": unlinked_lock})


def test_pins_match_the_inventory_the_backend_and_the_runtime_lockfile():
    module = load()
    inventory = next(line for line in (ROOT / "docs/UPDATES.md").read_text().splitlines()
                     if line.startswith("| Dagger CI executor |"))
    for pin in (
        module.DAGGER_VERSION, module.CLI_ARCHIVE_SHA256, module.CLI_BINARY_SHA256,
        module.ENGINE_IMAGE, module.ENGINE_MANIFEST_DIGEST,
    ):
        assert pin in inventory
    backend = ROOT / "private_dot_config/dotfiles-ai/continuous_validation/dagger_backend.py"
    assert f'DAGGER_VERSION = "{module.DAGGER_VERSION}"' in backend.read_text()
    assert tomllib.loads((RUNTIME / "pyproject.toml").read_text())["project"]["dependencies"] == [
        f"dagger-io=={module.DAGGER_VERSION}"
    ]
    locked = tomllib.loads((RUNTIME / "uv.lock").read_text())["package"]
    assert [package["version"] for package in locked if package["name"] == "dagger-io"] == [module.DAGGER_VERSION]
    assert module.runtime_files() == {name: (RUNTIME / name).read_text() for name in PAYLOAD}


def test_every_refusal_reason_is_documented_in_the_contract():
    raised = set(re.findall(r'(?:Refused\(|"reason": )"([a-z_]+)"', SCRIPT.read_text()))
    section = SPEC.read_text().split("## Failure semantics\n", 1)[1].split("\n## ", 1)[0]
    documented = re.findall(r"^\| `([a-z_]+)` \|", section, re.M)
    assert len(documented) == len(set(documented)) and set(documented) == raised


def test_quadlet_units_pass_generator_dry_run_when_installed(tmp_path):
    quadlet = Path("/usr/lib/podman/quadlet")
    if not quadlet.is_file():
        pytest.skip("podman quadlet generator not installed")
    module = load()
    (tmp_path / "dagger-engine.volume").write_text(module.VOLUME_UNIT)
    (tmp_path / "dagger-engine.container").write_text(module.CONTAINER_UNIT)
    result = subprocess.run(
        [str(quadlet), "-user", "-dryrun"],
        env={"QUADLET_UNIT_DIRS": str(tmp_path), "PATH": "/usr/bin:/bin"},
        capture_output=True, text=True, check=True,
    )
    assert "---dagger-engine-volume.service---" in result.stdout
    assert "---dagger-engine.service---" in result.stdout
    assert "WantedBy=default.target" in result.stdout
    assert "Requires=dagger-engine-volume.service" in result.stdout


def test_installer_and_sdk_runtime_selection_for_linux_arm64_workstation_only():
    def managed(data):
        return set(subprocess.run(
            ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
             "--override-data", json.dumps(data), "managed"],
            check=True, capture_output=True, text=True,
        ).stdout.splitlines())

    def workstation(**dotfiles_ai):
        return {
            "chezmoi": {"os": "linux", "arch": "arm64"},
            "dotfiles_ai": {"linux_workstation": {"enabled": True}, **dotfiles_ai},
        }

    ws_managed = managed(workstation())
    expected_assets = {
        ".local/bin/ci-executor",
        ".config/dotfiles-ai/continuous_validation/dagger_runtime/pyproject.toml",
        ".config/dotfiles-ai/continuous_validation/dagger_runtime/uv.lock",
    }
    assert expected_assets <= ws_managed
    # Keep root manifests and unrelated continuous_validation adapters outside selection.
    assert "pyproject.toml" not in ws_managed and "uv.lock" not in ws_managed
    assert ".config/dotfiles-ai/continuous_validation/dagger_backend.py" not in ws_managed
    assert ".config/dotfiles-ai/continuous_validation/runner.py" not in ws_managed

    # Other targets gain no executor.
    for other in (
        {**workstation(), "chezmoi": {"os": "linux", "arch": "amd64"}},
        {**workstation(), "chezmoi": {"os": "darwin", "arch": "arm64"}},
        {**workstation(), "dotfiles_ai": {"linux_workstation": {"enabled": False}, "remote_user_environment": {"enabled": True}}},
        {**workstation(), "dotfiles_ai": {"linux_workstation": {"enabled": False}, "headless_server": {"enabled": True}}},
    ):
        other_managed = managed(other)
        assert ".local/bin/ci-executor" not in other_managed
        if other["chezmoi"]["os"] == "linux":
            assert ".config/dotfiles-ai/continuous_validation/dagger_runtime/uv.lock" not in other_managed


def test_clean_isolated_chezmoi_render_runs_installed_command_without_checkout(tmp_path):
    dest = tmp_path / "home"
    dest.mkdir(mode=0o700)
    data = {
        "chezmoi": {"os": "linux", "arch": "arm64"},
        "dotfiles_ai": {"linux_workstation": {"enabled": True}},
    }
    targets = [
        dest / ".local/bin/ci-executor",
        dest / ".config/dotfiles-ai/continuous_validation/dagger_runtime",
    ]
    subprocess.run(
        ["chezmoi", "-S", str(ROOT), "-D", str(dest),
         "--persistent-state", str(tmp_path / "chezmoi-state.boltdb"),
         "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data), "apply", "--no-tty", "--exclude", "scripts", "-P",
         *(str(t) for t in targets)],
        check=True, capture_output=True, text=True,
    )
    installed_script = dest / ".local/bin/ci-executor"
    installed_pyproject = dest / ".config/dotfiles-ai/continuous_validation/dagger_runtime/pyproject.toml"
    installed_lock = dest / ".config/dotfiles-ai/continuous_validation/dagger_runtime/uv.lock"
    assert installed_script.is_file() and os.access(installed_script, os.X_OK)
    assert installed_pyproject.read_text() == (RUNTIME / "pyproject.toml").read_text()
    assert installed_lock.read_text() == (RUNTIME / "uv.lock").read_text()

    # Compile rendered script under isolated Python and run from an isolated cwd outside the repo.
    compile(installed_script.read_text(), str(installed_script), "exec")
    before = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*"))
    result = subprocess.run(
        [sys.executable, "-I", str(installed_script)],
        cwd=str(dest), env={"HOME": str(dest), "PATH": "/usr/bin:/bin"},
        capture_output=True, text=True, timeout=60, check=True,
    )
    report = json.loads(result.stdout)
    assert report["result"] == "reported" and result.stderr == ""
    assert [step["id"] for step in report["root_steps"]] == ["ci_user", "linger", "disk"]
    assert report["pins"]["sdk_pyproject_sha256"] == hashlib.sha256(installed_pyproject.read_bytes()).hexdigest()
    assert report["pins"]["sdk_lock_sha256"] == hashlib.sha256(installed_lock.read_bytes()).hexdigest()
    assert sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*")) == before


def test_disk_step_accepts_verified_luks_crypt_volume_with_4k_sectors(tmp_path, monkeypatch, capsys):
    module = load()
    host = ready_host(module, monkeypatch, tmp_path, free=90 * GIB, disk=465 * GIB)

    def luks_tree(vol_size: int, fs_size: int) -> str:
        # Apple Silicon 4K-sector NVMe: lsblk START is in 512-byte sectors and an APFS stub follows p6.
        return json.dumps({"blockdevices": [{
            "name": "nvme0n1", "path": "/dev/nvme0n1", "type": "disk",
            "size": 500277792768, "start": None, "log-sec": 4096, "pttype": "gpt",
            "partn": None, "pkname": None, "fstype": None, "uuid": None, "partuuid": None, "fssize": None,
            "children": [
                {
                    "name": "nvme0n1p6", "path": "/dev/nvme0n1p6", "type": "part",
                    "size": vol_size + (16 << 20), "start": 441931992, "log-sec": 4096,
                    "pttype": "gpt", "partn": 6, "pkname": "nvme0n1", "fstype": "crypto_LUKS",
                    "uuid": "afeaff5b-15d6-4364-be96-29d8598250e1", "partuuid": PART_UUID, "fssize": None,
                    "children": [{
                        "name": "root", "path": "/dev/mapper/root", "type": "crypt",
                        "size": vol_size, "start": None, "log-sec": 4096,
                        "pttype": None, "partn": None, "pkname": "nvme0n1p6", "fstype": "btrfs",
                        "uuid": FS_UUID, "partuuid": None, "fssize": fs_size,
                    }],
                },
                {
                    "name": "nvme0n1p7", "path": "/dev/nvme0n1p7", "type": "part",
                    "size": 5368664064, "start": 966619352, "log-sec": 4096,
                    "pttype": "gpt", "partn": 7, "pkname": "nvme0n1", "fstype": "apfs",
                    "uuid": "40567da7-3b61-416b-a25a-d28667a62b3a",
                    "partuuid": "47627403-fbdf-4861-a5e6-d83680412588", "fssize": None,
                },
            ],
        }]})

    # Sized >= 190 GiB, filesystem fills LUKS volume, >= 40 GiB free -> done without raw parted commands.
    host.fs_total = 250 * GIB
    host.answer_layout("/dev/mapper/root[/@home]", luks_tree(250 * GIB, 250 * GIB))
    assert module.main([]) == 0
    step = outcome(capsys)["root_steps"][2]
    assert step["done"] is True and step["commands"] == []

    # Undersized encrypted volume fails closed without unsafe parted commands.
    host.fs_total = 150 * GIB
    host.answer_layout("/dev/mapper/root[/@home]", luks_tree(150 * GIB, 150 * GIB))
    assert module.main([]) == 0
    step = outcome(capsys)["root_steps"][2]
    assert step["done"] is False and step["commands"] == [] and step["note"] == "grow_encrypted_volume_first"
