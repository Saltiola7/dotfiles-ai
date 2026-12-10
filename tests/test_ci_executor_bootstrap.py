"""The CI executor bootstrap reports without changing anything and fails closed."""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import re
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
UID = 2000
LOCKFILE = 'version = 1\n\n[[package]]\nname = "dagger-io"\nversion = "0.21.10"\n'
PAYLOAD = {"pyproject.toml": '[project]\ndependencies = ["dagger-io==0.21.10"]\n', "uv.lock": LOCKFILE}
BINARY = b"#!/bin/sh\necho dagger\n"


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


def block_devices(disk=150 * GIB, partition=148 * GIB, fstype="btrfs", name="vda"):
    partition = {"name": name + "2", "path": "/dev/" + name + "2", "type": "part", "size": partition,
                 "pkname": name, "fstype": fstype}
    return json.dumps({"blockdevices": [
        {"name": name, "path": "/dev/" + name, "type": "disk", "size": disk, "children": [partition]}]})


def bind_socket(path):
    """Stand in for the engine socket; the probe answer below is what proves it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    path.chmod(0o660)


class Host:
    """The owner's side of one workstation: read-only probes answered, every command recorded."""

    def __init__(self, module, monkeypatch, tmp_path, *, account=None, free=10 * GIB):
        self.module, self.calls, self.ci_phases, self.free, self.account = module, [], [], free, account
        self.linger, self.subid, self.answers = "no", "", {}
        monkeypatch.setattr(module, "run", self.run)
        monkeypatch.setattr(module, "read_text", self.read)
        monkeypatch.setattr(module, "free_bytes", lambda path: self.free)
        monkeypatch.setattr(module, "account_of", lambda name: self.account)
        monkeypatch.setattr(module, "system", lambda name: "/usr/bin/" + name)
        monkeypatch.setattr(module, "as_ci", self.as_ci)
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
        return {"result": "applied" if phase == "apply" else "stopped", "components": {}}

    def run(self, argv, *, check=True, **_):
        self.calls.append(list(argv))
        if tuple(argv) in self.answers:
            return self.answers[tuple(argv)]
        if argv[0].endswith("loginctl"):
            return 0, self.linger + "\n"
        if argv[1:] == ["--version"]:
            return 0, "podman version 6.2.1\n" if "podman" in argv[0] else "uv 0.13.13\n"
        if argv[0].endswith(("findmnt", "lsblk")):
            return 1, ""
        raise AssertionError(f"unexpected command {argv}")

    def answer_layout(self, source, devices):
        for target in ("/home", str(self.account.pw_dir) if self.account else None):
            if target:
                self.answers[("/usr/bin/findmnt", "-n", "-o", "SOURCE", "-T", target)] = (0, source + "\n")
        self.answers[("/usr/bin/lsblk", "--json", "--bytes", "--output", "NAME,PATH,TYPE,SIZE,PKNAME,FSTYPE")] = (0, devices)


class Executor(Host):
    """The CI user's side: fake Podman, systemd, uv and Dagger answers around a real home directory."""

    def __init__(self, module, monkeypatch, tmp_path, free=50 * GIB):
        super().__init__(module, monkeypatch, tmp_path, free=free)
        home = tmp_path / "ci"
        home.mkdir(mode=0o700)
        self.home, self.mutating = home, []
        self.image = self.enabled = self.active = self.installed = self.running = False
        self.archive = archive_with(BINARY)
        self.probe = f"{module.DAGGER_VERSION} linux/arm64"
        self.socket = home / ".local/share/dagger-ci/run/engine.sock"
        runtime = tmp_path / "runtime"
        runtime.mkdir()
        monkeypatch.setattr(module, "account_of", lambda name: SimpleNamespace(pw_uid=UID, pw_dir=str(home)))
        monkeypatch.setattr(module, "download", lambda url: self.archive)
        monkeypatch.setattr(module, "CLI_ARCHIVE_SHA256", hashlib.sha256(self.archive).hexdigest())
        monkeypatch.setattr(module, "CLI_BINARY_SHA256", hashlib.sha256(BINARY).hexdigest())
        monkeypatch.setattr(module, "SOCKET_WAIT_SECONDS", 0)
        environment = module.ci_environment
        monkeypatch.setattr(module, "ci_environment",
                            lambda path: {**environment(path), "XDG_RUNTIME_DIR": str(runtime)})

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
            return 0, ""
        if "importlib.metadata" in arguments[-1]:
            return (0, self.module.DAGGER_VERSION + "\n") if self.installed else (1, "")
        if self.module.PROBE in arguments:
            return 0, self.probe + "\n"
        if name == "podman":
            if arguments[0] == "image":
                return (0, self.module.ENGINE_IMAGE.split("@", 1)[1] + "\n") if self.image else (1, "")
            if arguments[0] == "ps":
                return 0, ""
            self.mutating.append(list(argv))
            self.image = True
            return 0, ""
        return self.systemctl(argv, arguments[1]) if arguments[:1] == ["--user"] else super().run(argv, check=check)

    def systemctl(self, argv, verb):
        if verb == "is-enabled":
            return 0, "enabled\n" if self.enabled else "disabled\n"
        if verb == "is-active":
            return (0, "active\n") if self.active else (3, "inactive\n")
        if verb == "list-units":
            return 0, "unit.service running unit\n" if self.running else ""
        if verb == "stop":
            self.active = False
            self.socket.unlink(missing_ok=True)
        elif verb in ("start", "restart"):
            bind_socket(self.socket)
            self.active = True
        elif verb == "enable":
            self.enabled = True
        self.mutating.append(list(argv))
        return 0, ""


def outcome(capsys):
    captured = capsys.readouterr()
    assert captured.err == ""
    return json.loads(captured.out)


def ready_host(module, monkeypatch, tmp_path, free=50 * GIB):
    host = Host(module, monkeypatch, tmp_path, account=SimpleNamespace(pw_uid=UID, pw_dir=str(tmp_path / "ci")), free=free)
    host.linger, host.subid = "yes", "ci-executor:165536:65536\n"
    return host


def test_report_lists_root_steps_and_changes_nothing(tmp_path, monkeypatch, capsys):
    module = load()
    host = Host(module, monkeypatch, tmp_path)
    assert module.main([]) == 0
    report = outcome(capsys)
    assert report["result"] == "reported"
    assert [step["id"] for step in report["root_steps"] if not step["done"]] == ["ci_user", "linger", "disk"]
    assert report["root_steps"][0]["commands"] == [
        "sudo useradd --create-home --shell /usr/bin/nologin --user-group ci-executor"]
    assert report["pin_drift"] == {"status": "not_applied", "last_apply": None}
    assert report["host"]["podman"] == "podman version 6.2.1"
    assert host.ci_phases == [] and not (tmp_path / ".local").exists()
    assert {command[0] for command in host.calls} <= {
        "/usr/bin/loginctl", "/usr/bin/podman", "/usr/bin/uv", "/usr/bin/findmnt", "/usr/bin/lsblk"}
    assert all(command[1:] == ["--version"] for command in host.calls if command[0] in ("/usr/bin/podman", "/usr/bin/uv"))


def test_report_prints_subordinate_ranges_linger_and_disk_commands(tmp_path, monkeypatch, capsys):
    module = load()
    host = Host(module, monkeypatch, tmp_path, account=SimpleNamespace(pw_uid=UID, pw_dir=str(tmp_path / "ci")))
    host.subid = "ci-executor:100000:1024\nother:101024:65536\n"
    host.answer_layout("/dev/vda2[/@home]", block_devices(disk=200 * GIB))
    assert module.main([]) == 0
    user, linger, disk = outcome(capsys)["root_steps"]
    assert user["commands"] == ["sudo usermod --add-subuids 166560-232095 ci-executor",
                                "sudo usermod --add-subgids 166560-232095 ci-executor"]
    assert linger["commands"] == ["sudo loginctl enable-linger ci-executor"]
    assert disk["commands"] == ["sudo parted --script /dev/vda resizepart 2 100%", "sudo partx --update /dev/vda",
                                "sudo btrfs filesystem resize max /"]
    assert not any(step["done"] for step in (user, linger, disk))


@pytest.mark.parametrize("disk", [150 * GIB, 160 * GIB])
def test_disk_step_names_the_hypervisor_when_the_virtual_disk_is_too_small(tmp_path, monkeypatch, capsys, disk):
    module = load()
    host = ready_host(module, monkeypatch, tmp_path, free=10 * GIB)
    host.answer_layout("/dev/vda2[/@home]", block_devices(disk=disk))
    assert module.main(["--apply"]) == 2
    result = outcome(capsys)
    assert (result["result"], result["reason"]) == ("root_step_required", "disk")
    step = result["root_steps"][2]
    assert step["commands"] == [] and step["note"] == "grow_the_virtual_disk_first"
    assert step["grow_bytes"] == 40 * GIB - (disk - 148 * GIB)
    assert host.ci_phases == []


def test_disk_step_refuses_commands_for_a_layout_it_does_not_recognize(tmp_path, monkeypatch, capsys):
    module = load()
    host = ready_host(module, monkeypatch, tmp_path, free=10 * GIB)
    host.answer_layout("/dev/mapper/root", block_devices(disk=300 * GIB))
    assert module.main([]) == 0
    step = outcome(capsys)["root_steps"][2]
    assert step["commands"] == [] and (step["note"], step["source"]) == ("layout_unrecognized", "/dev/mapper/root")


def test_every_printed_root_command_passes_shell_syntax(tmp_path, monkeypatch, capsys):
    module = load()
    commands = set()
    for absent in (True, False):
        host = Host(module, monkeypatch, tmp_path) if absent else ready_host(module, monkeypatch, tmp_path, free=10 * GIB)
        host.subid = "ci-executor:100000:1024\nother:101024:65536\n"
        for source, devices in (("/dev/vda2[/@home]", block_devices(disk=200 * GIB)),
                                ("/dev/sda2", block_devices(disk=200 * GIB, fstype="ext4", name="sda"))):
            host.answer_layout(source, devices)
            commands.update(command for step in module.root_steps() for command in step["commands"])
    assert len(commands) == 10 and all(command.startswith("sudo ") for command in commands)
    subprocess.run(["bash", "-n"], input="\n".join(sorted(commands)), text=True, check=True)


def test_apply_stops_at_an_outstanding_root_step_without_escalating(tmp_path, monkeypatch, capsys):
    module = load()
    host = Host(module, monkeypatch, tmp_path)
    assert module.main(["--apply"]) == 2
    result = outcome(capsys)
    assert (result["result"], result["reason"]) == ("root_step_required", "ci_user")
    assert host.ci_phases == []
    assert all("sudo" not in command[0] and "systemctl" not in command[0] for command in host.calls)


def test_apply_refuses_an_unsupported_machine_before_touching_the_ci_user(tmp_path, monkeypatch, capsys):
    module = load()
    host = ready_host(module, monkeypatch, tmp_path)
    monkeypatch.setattr(module.platform, "machine", lambda: "x86_64")
    assert module.main(["--apply"]) == 1
    result = outcome(capsys)
    assert (result["result"], result["reason"], result["detail"]) == ("refused", "unsupported_platform", "x86_64")
    assert host.ci_phases == []


def test_apply_passes_the_lockfile_to_one_ci_phase_and_records_a_private_receipt(tmp_path, monkeypatch, capsys):
    module = load()
    host = ready_host(module, monkeypatch, tmp_path)
    monkeypatch.setattr(module.platform, "machine", lambda: "aarch64")
    assert module.main(["--apply"]) == 0
    result = outcome(capsys)
    assert result["result"] == "applied" and result["pins"] == module.pins()
    [(phase, files)] = host.ci_phases
    assert phase == "apply" and files == {name: (RUNTIME / name).read_text() for name in PAYLOAD}
    receipt = tmp_path / ".local/state/dagger-ci/last-run.json"
    assert json.loads(receipt.read_text()) == result
    assert stat.S_IMODE(receipt.stat().st_mode) == 0o600 and stat.S_IMODE(receipt.parent.stat().st_mode) == 0o700
    assert module.main([]) == 0
    report = outcome(capsys)
    assert report["pin_drift"]["status"] == "none" and report["planned_changes"] == []
    monkeypatch.setattr(module, "ENGINE_IMAGE", "registry.dagger.io/engine@sha256:" + "0" * 64)
    assert module.main([]) == 0
    report = outcome(capsys)
    assert report["pin_drift"]["status"] == "installer_pins_changed"
    assert report["planned_changes"] == ["apply the installer pins to the executor"]


def test_stop_stops_at_the_account_root_step_and_otherwise_runs_one_ci_phase(tmp_path, monkeypatch, capsys):
    module = load()
    Host(module, monkeypatch, tmp_path)
    assert module.main(["--stop"]) == 2
    assert outcome(capsys)["result"] == "root_step_required"
    host = ready_host(module, monkeypatch, tmp_path, free=1 * GIB)
    assert module.main(["--stop"]) == 0
    assert outcome(capsys)["result"] == "stopped"
    assert host.ci_phases == [("stop", {})]


@pytest.mark.parametrize("stderr, reason", [("sudo: a password is required\n", "sudo_credential_required"),
                                            ("sudo: unknown user: ci-executor\n", "ci_phase_failed")])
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


def test_the_ci_phase_refuses_any_account_but_the_ci_user(tmp_path, monkeypatch):
    module = load()
    monkeypatch.setattr(module, "account_of", lambda name: SimpleNamespace(pw_uid=UID + 1, pw_dir=str(tmp_path)))
    with pytest.raises(module.Refused, match="^wrong_user$"):
        module.ci("apply", PAYLOAD)


def test_apply_installs_each_pinned_component_and_verifies_the_engine(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    result = module.ci_apply(executor.home, PAYLOAD)
    assert result["result"] == "applied"
    assert {name: item["result"] for name, item in result["components"].items()} == {
        "cli": "applied", "sdk": "applied", "engine": "applied"}
    binary = executor.home / ".local/bin/dagger"
    assert binary.read_bytes() == BINARY and stat.S_IMODE(binary.stat().st_mode) == 0o755
    state = executor.home / ".local/share/dagger-ci"
    assert (state / "sdk/uv.lock").read_text() == LOCKFILE
    assert json.loads((state / "engine.json").read_text()) == module.CACHE_CAP
    units = executor.home / ".config/containers/systemd"
    assert (units / "dagger-engine.container").read_text() == module.CONTAINER_UNIT
    assert (units / "dagger-engine.volume").read_text() == module.VOLUME_UNIT
    assert module.ENGINE_IMAGE in module.CONTAINER_UNIT and "/run/dagger" in module.CONTAINER_UNIT
    assert stat.S_IMODE(executor.home.stat().st_mode) == 0o700 and stat.S_IMODE(state.stat().st_mode) == 0o700
    # One SDK sync, then the engine: image, manager reload, enablement, start.
    assert [[Path(command[0]).name, command[1]] for command in executor.mutating] == [
        ["uv", "sync"], ["podman", "pull"], ["systemctl", "--user"], ["systemctl", "--user"], ["systemctl", "--user"]]
    assert [command[2] for command in executor.mutating if command[0] == "systemctl"] == [
        "daemon-reload", "enable", "start"]
    sync = next(command for command in executor.mutating if command[0].endswith("uv"))
    assert sync[1:4] == ["sync", "--frozen", "--project"]
    engine = result["components"]["engine"]
    assert (engine["version"], engine["platform"], engine["socket_mode"], engine["directory_mode"]) == (
        "0.21.10", "linux/arm64", "0o660", "0o700")


def test_second_apply_changes_nothing_and_reports_already_current(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    assert module.ci_apply(executor.home, PAYLOAD)["result"] == "applied"
    before = {path: path.stat().st_mtime_ns for path in executor.home.rglob("*")}
    executor.mutating.clear()
    result = module.ci_apply(executor.home, PAYLOAD)
    assert result["result"] == "already_current" and executor.mutating == []
    assert {name: item["result"] for name, item in result["components"].items()} == {
        "cli": "already_current", "sdk": "already_current", "engine": "already_current"}
    assert {path: path.stat().st_mtime_ns for path in executor.home.rglob("*")} == before


def test_a_changed_lockfile_resyncs_only_the_sdk_environment(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    module.ci_apply(executor.home, PAYLOAD)
    executor.mutating.clear()
    result = module.ci_apply(executor.home, {**PAYLOAD, "uv.lock": LOCKFILE + "# one new line\n"})
    assert {name: item["result"] for name, item in result["components"].items()} == {
        "cli": "already_current", "sdk": "applied", "engine": "already_current"}
    assert [Path(command[0]).name for command in executor.mutating] == ["uv"]


def test_apply_refuses_a_cli_checksum_mismatch_before_the_next_component(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    monkeypatch.setattr(module, "CLI_ARCHIVE_SHA256", "0" * 64)
    with pytest.raises(module.Refused, match="^cli_checksum_mismatch$") as refused:
        module.ci_apply(executor.home, PAYLOAD)
    assert refused.value.components == {"cli": {"result": "refused", "reason": "cli_checksum_mismatch"}}
    assert list((executor.home / ".local/bin").iterdir()) == []
    assert executor.mutating == [] and not (executor.home / ".local/share/dagger-ci/sdk/uv.lock").exists()


@pytest.mark.parametrize("probe, reason", [("0.21.11 linux/arm64\n", "engine_version_mismatch"),
                                           ("0.21.10 linux/amd64\n", "engine_platform_mismatch"),
                                           ("", "engine_version_mismatch")])
def test_apply_refuses_an_engine_that_reports_another_version_or_platform(tmp_path, monkeypatch, probe, reason):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    executor.probe = probe.strip()
    with pytest.raises(module.Refused, match=f"^{reason}$") as refused:
        module.ci_apply(executor.home, PAYLOAD)
    assert refused.value.components["engine"] == {"result": "refused", "reason": reason}


def test_apply_refuses_a_socket_another_account_can_reach(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    executor.socket.parent.mkdir(parents=True, exist_ok=True)
    executor.socket.parent.chmod(0o755)
    with pytest.raises(module.Refused, match="^engine_socket_exposed$"):
        module.ci_apply(executor.home, PAYLOAD)


def test_apply_refuses_without_the_ci_users_system_manager(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    monkeypatch.setattr(module, "ci_environment", lambda home: {"XDG_RUNTIME_DIR": str(tmp_path / "absent")})
    with pytest.raises(module.Refused, match="^user_manager_unavailable$"):
        module.ci_apply(executor.home, PAYLOAD)
    assert executor.calls == []


def test_stop_proves_no_unit_and_no_container_remains(tmp_path, monkeypatch):
    module = load()
    executor = Executor(module, monkeypatch, tmp_path)
    module.ci_apply(executor.home, PAYLOAD)
    executor.mutating.clear()
    assert module.ci_stop(executor.home, {}) == {"result": "stopped", "components": {"engine": {"result": "stopped"}}}
    assert executor.mutating == [["systemctl", "--user", "stop", "dagger-engine.service"]] and not executor.socket.exists()
    assert (executor.home / ".local/share/dagger-ci/engine.json").exists()
    executor.running = True
    with pytest.raises(module.Refused, match="^executor_still_running$"):
        module.ci_stop(executor.home, {})


def test_runtime_files_must_pin_the_installed_sdk_version(monkeypatch):
    module = load()
    monkeypatch.setattr(module, "DAGGER_VERSION", "0.21.11")
    with pytest.raises(module.Refused, match="^sdk_pin_mismatch$"):
        module.runtime_files()


def test_pins_match_the_inventory_the_backend_and_the_runtime_lockfile():
    module = load()
    inventory = next(line for line in (ROOT / "docs/UPDATES.md").read_text().splitlines()
                     if line.startswith("| Dagger CI executor |"))
    for pin in (module.DAGGER_VERSION, module.CLI_ARCHIVE_SHA256, module.CLI_BINARY_SHA256, module.ENGINE_IMAGE):
        assert pin in inventory
    backend = ROOT / "private_dot_config/dotfiles-ai/continuous_validation/dagger_backend.py"
    assert f'DAGGER_VERSION = "{module.DAGGER_VERSION}"' in backend.read_text()
    assert tomllib.loads((RUNTIME / "pyproject.toml").read_text())["project"]["dependencies"] == [
        f"dagger-io=={module.DAGGER_VERSION}"]
    locked = tomllib.loads((RUNTIME / "uv.lock").read_text())["package"]
    assert [package["version"] for package in locked if package["name"] == "dagger-io"] == [module.DAGGER_VERSION]
    assert module.runtime_files() == {name: (RUNTIME / name).read_text() for name in PAYLOAD}


def test_every_refusal_reason_is_documented_in_the_contract():
    raised = set(re.findall(r'(?:Refused\(|"reason": )"([a-z_]+)"', SCRIPT.read_text()))
    section = SPEC.read_text().split("## Failure semantics\n", 1)[1].split("\n## ", 1)[0]
    documented = re.findall(r"^\| `([a-z_]+)` \|", section, re.M)
    assert len(documented) == len(set(documented)) and set(documented) == raised


def test_installer_is_managed_only_on_the_linux_arm64_workstation():
    def managed(data):
        return subprocess.run(["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
                               "--override-data", json.dumps(data), "managed"], check=True, capture_output=True,
                              text=True).stdout.splitlines()

    def workstation(**dotfiles_ai):
        return {"chezmoi": {"os": "linux", "arch": "arm64"},
                "dotfiles_ai": {"linux_workstation": {"enabled": True}, **dotfiles_ai}}

    assert ".local/bin/ci-executor" in managed(workstation())
    assert ".local/bin/ci-executor" not in managed({**workstation(), "chezmoi": {"os": "linux", "arch": "amd64"}})
    assert ".local/bin/ci-executor" not in managed({**workstation(), "chezmoi": {"os": "darwin", "arch": "arm64"}})
    assert ".local/bin/ci-executor" not in managed({
        **workstation(), "dotfiles_ai": {"linux_workstation": {"enabled": False}, "remote_user_environment": {"enabled": True}}})


def test_installed_script_reports_as_a_process_without_side_effects(tmp_path):
    before = sorted(path.name for path in tmp_path.iterdir())
    result = subprocess.run([sys.executable, "-I", str(SCRIPT)], env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"},
                            capture_output=True, text=True, timeout=60, check=True)
    report = json.loads(result.stdout)
    assert report["result"] == "reported" and result.stderr == ""
    assert [step["id"] for step in report["root_steps"]] == ["ci_user", "linger", "disk"]
    assert sorted(path.name for path in tmp_path.iterdir()) == before
    compile(SCRIPT.read_text(), str(SCRIPT), "exec")
