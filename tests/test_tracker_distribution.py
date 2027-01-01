"""Exercise the installed surface in disposable homes, without a Jira session."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile

import pytest

from test_omarchy_try_distribution import profile_data
from test_portable_distribution import ROOT


CONFIG = Path(".config/dotfiles-ai")
SETTING = CONFIG / "engineering-ticket-upkeep.json"
PACKAGE = CONFIG / "engineering_ticket_upkeep"
RECEIPT = CONFIG / "integration_coordinator/discovery_link_receipt.py"
HOOK = Path("install-tracker-acli.sh")
SOURCE = ROOT / "private_dot_config/dotfiles-ai/engineering_ticket_upkeep"
INSTALLER = Path("run_after_install-tracker-acli.sh.tmpl")
ARCH = {"x86_64": "amd64", "aarch64": "arm64"}.get(os.uname().machine)
pytestmark = pytest.mark.skipif(sys.platform != "linux" or ARCH is None, reason="Linux tracker host required")
VERSION = "1.3.42-stable"
GENERATION = Path(f".local/share/dotfiles-ai/acli/{VERSION}-linux-{ARCH}")
ACTIVATED = {"schema_version": 1, "enabled": True, "install_acli": True}


def environment(home: Path) -> dict[str, str]:
    return {"HOME": str(home), "TMPDIR": str(home),
            "PATH": f"{home}/bin:{Path(sys.executable).parent}:{os.environ['PATH']}"}


def project(home: Path, data: dict, *args: str, template: str | None = None, source: Path = ROOT) -> str:
    return subprocess.run(
        ["chezmoi", "-S", source, "-D", home, "--config", "/dev/null", "--config-format", "toml",
         "--cache", home / "cache", "--persistent-state", home / "db",
         "--override-data", json.dumps(data), *args],
        input=template, text=True, capture_output=True, check=True, timeout=30, env=environment(home), cwd=home,
    ).stdout


def select(data: dict, enabled: object, install: object) -> None:
    data["dotfiles_ai"]["engineering_ticket_upkeep"] = {"enabled": enabled, "install_acli": install}


@pytest.mark.parametrize("profile,arch", [("omarchy-try", "arm64"), ("remote-user", "amd64")])
def test_managed_jira_reads_are_exact_and_revocable(tmp_path, profile, arch):
    data = profile_data(profile, "linux", arch)
    select(data, True, True)
    options = data["dotfiles_ai"]["engineering_ticket_upkeep"]
    options["read_keys"] = ["TEST-7"]
    target = tmp_path / ".config/opencode/opencode.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"permission": {"bash": {"local-tool *": "ask"}}}))
    binary = f"{tmp_path}/.local/share/dotfiles-ai/acli/{VERSION}-linux-{arch}/acli "

    def apply(expected):
        project(tmp_path, data, "apply", str(target))
        config = json.loads(target.read_text())
        assert config["permission"]["bash"]["local-tool *"] == "ask"
        for scope in (config, config["agent"]["plan"], config["agent"]["swarm"]):
            rules = scope["permission"]["bash"]
            assert rules["*/acli *"] == "deny"
            grants = {k.removeprefix(binary) for k, v in rules.items() if k.startswith(binary) and v == "allow"}
            assert grants == expected

    reads = {"--version", "jira auth status", "jira workitem view --help",
             "jira workitem view TEST-7 --fields project,issuetype,summary,description,status,resolution,updated --json"}
    apply(reads)
    apply(reads)
    options["read_keys"] = ["TEST-7; echo invalid"]
    with pytest.raises(subprocess.CalledProcessError):
        project(tmp_path, data, "apply", str(target))
    options["read_keys"] = []
    apply(set())
    options["read_keys"] = ["TEST-7"]
    apply(reads)
    select(data, False, False)
    apply(set())


@pytest.mark.parametrize("profile,system,arch,eligible", [
    ("omarchy-try", "linux", "arm64", True),
    ("omarchy", "linux", "amd64", True),
    ("remote-user", "linux", "amd64", True),
    ("remote-user", "linux", "arm64", False),
    ("omarchy", "linux", "386", False),
    ("omarchy-try", "darwin", "arm64", False),
    ("", "darwin", "arm64", False),
    ("omarchy", "freebsd", "amd64", False),
    ("headless-server", "linux", "arm64", False),
    ("", "linux", "amd64", False),
])
def test_managed_profiles(tmp_path: Path, profile: str, system: str, arch: str, eligible: bool) -> None:
    data = profile_data(profile, system, arch)

    def managed() -> set[Path]:
        return set(map(Path, project(tmp_path, data, "managed").splitlines()))

    before = managed()
    assert RECEIPT not in before and HOOK not in before and PACKAGE not in before
    assert (SETTING in before) is eligible
    if profile != "headless-server":
        assert RECEIPT.with_name("discovery_approval.py") in before
        assert CONFIG / "continuous_validation/feedback.py" in before
    select(data, True, False)
    modules = {PACKAGE / p.name for p in SOURCE.glob("*.py")}
    expected = before | {PACKAGE, RECEIPT, *modules} if eligible else before
    assert managed() == expected
    select(data, True, True)
    assert managed() == (expected | {HOOK} if eligible else expected)
    script = project(tmp_path, data, "execute-template", template=(ROOT / INSTALLER).read_text())
    subprocess.run(["bash", "-n"], input=script, text=True, check=True)
    if not eligible:
        subprocess.run(["/bin/bash"], input=script, text=True, check=True, env={"PATH": "/absent"})
    select(data, False, True)
    assert managed() == before


def test_ambiguous_roles_never_select_tracker(tmp_path: Path) -> None:
    data = profile_data("omarchy", "linux", "amd64")
    data["dotfiles_ai"]["remote_user_environment"] = {"enabled": True}
    select(data, True, True)
    assert not {RECEIPT, PACKAGE, SETTING, HOOK} & set(map(Path, project(tmp_path, data, "managed").splitlines()))


@pytest.mark.parametrize("enabled,install", [("true", False), (0, True), (False, "false"), (True, 1), (True, [])])
def test_non_boolean_switches_fail_render(tmp_path: Path, enabled: object, install: object) -> None:
    data = profile_data("omarchy")
    select(data, enabled, install)
    with pytest.raises(subprocess.CalledProcessError) as failure:
        project(tmp_path, data, "managed")
    assert "must be boolean" in failure.value.stderr


def check(home: Path, enabled: bool, acli: str) -> None:
    result = subprocess.run([sys.executable, "-IB", home / PACKAGE / "host.py", "--check"],
                            env=environment(home), cwd=home, text=True, capture_output=True, timeout=10)
    assert result.returncode == int(acli == "unavailable")
    assert not result.stderr
    assert json.loads(result.stdout) == {"enabled": enabled, "acli": acli, "writes_enabled": False}


@pytest.mark.parametrize("profile,arch", [("omarchy-try", "arm64"), ("remote-user", "amd64")])
def test_preview_install_reapply_and_disable(tmp_path: Path, profile: str, arch: str) -> None:
    home = tmp_path / "test home"
    home.mkdir(mode=0o700)
    data = profile_data(profile, "linux", arch)
    del data["dotfiles_ai"]["engineering_ticket_upkeep"]
    setting = home / SETTING
    project(home, data, "apply", "--parent-dirs", str(setting))
    assert stat.S_IMODE(setting.stat().st_mode) == 0o600
    assert json.loads(setting.read_text()) == dict(ACTIVATED, enabled=False, install_acli=False)
    assert not (home / PACKAGE).exists()
    select(data, True, False)
    targets = [str(home / p) for p in (SETTING, PACKAGE, RECEIPT.parent)]
    preview = project(home, data, "apply", "--dry-run", "--verbose", *targets)
    assert "guarded_upkeep.py" in preview and not (home / PACKAGE).exists()
    for _ in range(2):
        project(home, data, "apply", *targets)
        assert not project(home, data, "diff", "--exclude=scripts", *targets)
        check(home, True, "not_selected")
    assert {p.name for p in (home / PACKAGE).iterdir()} == {p.name for p in SOURCE.glob("*.py")}
    subprocess.run([sys.executable, "-IB", "-c", """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / '.config/dotfiles-ai'))
from integration_coordinator import core, discovery_link_receipt
from engineering_ticket_upkeep import event_preview, guarded_upkeep, host
assert host.read_host() == host.Host(True, 'not_selected')
"""], env=environment(home), cwd=home, check=True, timeout=10)
    evidence = home / CONFIG / "pending.sqlite"
    evidence.write_bytes(b"unresolved")
    retained = {p: p.read_bytes() for p in (home / PACKAGE / "guarded_upkeep.py", home / RECEIPT, evidence)}
    select(data, True, True)
    project(home, data, "apply", str(setting))
    check(home, True, "unavailable")
    select(data, True, False)
    project(home, data, "apply", str(setting))
    check(home, True, "not_selected")
    select(data, False, True)
    project(home, data, "apply", str(setting))
    check(home, False, "not_selected")
    assert all(path.read_bytes() == before for path, before in retained.items())


@pytest.mark.parametrize("invalid", [
    b"{", b"\xff", b"[" * 1200, b"[]", b'{"enabled":true}',
    b'{"schema_version":1,"enabled":false,"enabled":true,"install_acli":false}',
    *[json.dumps(dict(ACTIVATED, **change)).encode() for change in (
        {"schema_version": True}, {"schema_version": 2}, {"schema_version": 1.0},
        {"enabled": False}, {"enabled": 1}, {"install_acli": "false"}, {"extra": "private"},
    )],
])
def test_reader_rejects_missing_or_ambiguous_state(tmp_path: Path, invalid: bytes) -> None:
    (tmp_path / PACKAGE).mkdir(parents=True)
    shutil.copyfile(SOURCE / "host.py", tmp_path / PACKAGE / "host.py")
    path = tmp_path / SETTING
    path.write_bytes(invalid)
    path.chmod(0o600)
    check(tmp_path, False, "unavailable")


@pytest.mark.parametrize("fault", ["missing", "link", "hardlink", "mode", "parent", "writable", "fifo"])
def test_unsafe_setting_is_unavailable(tmp_path: Path, fault: str) -> None:
    (tmp_path / PACKAGE).mkdir(parents=True)
    shutil.copyfile(SOURCE / "host.py", tmp_path / PACKAGE / "host.py")
    path = tmp_path / SETTING
    path.write_text(json.dumps(ACTIVATED))
    path.chmod(0o600)
    if fault == "mode":
        path.chmod(0o644)
    elif fault == "parent":
        path.parent.rename(tmp_path / "real")
        path.parent.symlink_to(tmp_path / "real")
    elif fault == "writable":
        path.parent.chmod(0o777)
    elif fault == "hardlink":
        (tmp_path / "other").hardlink_to(path)
    else:
        path.rename(tmp_path / "real")
        if fault == "link":
            path.symlink_to(tmp_path / "real")
        elif fault == "fifo":
            os.mkfifo(path)
    check(tmp_path, False, "unavailable")


# Substitute only fixture pins and the HTTPS peer in a disposable source.
# The hook still reads the real setting, parses the package and publishes on disk.
PINS = {
    "amd64": (
        '6592722, "2cfde821918cf2648abfc1ad086f57662091f5a73958398d3030b792dd49543b"',
        '17469602, "51e554964e5f1272dcdd3587af91434c6a06bb059801fb58941a081a1813bdb8"',
    ),
    "arm64": (
        '5972466, "68013fedc5c5954f29b0bc2dae8d7ab1fcadef39a2901e59e37a9d5ac9a8819c"',
        '16187554, "0c867fdaf96397ccace04ee67e9557f0dd9bdd870626d7916dfda261a0070c1a"',
    ),
}
PEER = """
class Peer:
    def __init__(self, host, timeout):
        assert host == "acli.atlassian.com" and 0 < timeout <= 30

    def request(self, method, path):
        with (Path.home() / "requests").open("a") as log:
            print(method, path, file=log)

    def getresponse(self):
        home = Path.home()
        if (home / "interrupt").exists():
            os.kill(os.getpid(), signal.SIGTERM)
        if (home / "disable").exists():
            (home / _SETTING).unlink()
        if (home / "conflict").exists():
            (home / _generation(_architecture()) / "acli").write_bytes(b"other")
        response = io.BytesIO((home / "download").read_bytes())
        response.status = 302 if (home / "redirect").exists() else 200
        return response

    def close(self):
        pass

http.client.HTTPSConnection = Peer
"""


def package(binary: bytes) -> bytes:
    def member(name: str, data: bytes) -> bytes:
        header = f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n"
        return header.encode() + data + b"\n" * (len(data) % 2)

    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        info = tarfile.TarInfo("./usr/bin/acli")
        info.size = len(binary)
        archive.addfile(info, io.BytesIO(binary))
    return (b"!<arch>\n" + member("debian-binary", b"2.0\n") + member("control.tar.gz/", b"odd")
            + member("data.tar.gz", data.getvalue()))


def fixture_source(home: Path, version: str = VERSION, *, corrupt_binary: bool = False) -> Path:
    assert ARCH is not None
    source = home.parent / version
    for name in (".chezmoidata.toml", ".chezmoiignore", ".chezmoitemplates/vertex-project.tmpl",
                 ".chezmoitemplates/opencode-desktop-service.tmpl",
                 ".chezmoitemplates/engineering-ticket-upkeep.tmpl",
                 "private_dot_config/dotfiles-ai/private_engineering-ticket-upkeep.json.tmpl"):
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, source / name)
    binary = f"#!/bin/sh\n# {version}\ntouch \"$HOME/executed\"\n".encode()
    deb = package(binary.swapcase() if corrupt_binary else binary)
    (home / "download").write_bytes(deb)
    reader = (SOURCE / "host.py").read_text()
    script = (ROOT / INSTALLER).read_text()
    for archive_pin, binary_pin in PINS.values():
        assert archive_pin in script and binary_pin in reader
    assert "import http.client\n" in script and VERSION in reader
    reader = reader.replace(VERSION, version).replace(PINS[ARCH][1], f'{len(binary)}, "{sha256(binary).hexdigest()}"')
    script = script.replace(PINS[ARCH][0], f'{len(deb)}, "{sha256(deb).hexdigest()}"')
    relative = SOURCE.relative_to(ROOT)
    (source / relative).mkdir(parents=True)
    (source / relative / "host.py").write_text(reader)
    (source / INSTALLER).write_text(script.replace("import http.client\n", "import http.client\n" + PEER))
    return source


def selected() -> dict:
    data = profile_data("omarchy", "linux", ARCH)
    select(data, True, True)
    return data


@pytest.fixture
def home(tmp_path: Path) -> Path:
    home = tmp_path / "isolated user"
    (home / "bin").mkdir(parents=True)
    native = home / "bin/acli"
    native.write_text('#!/bin/sh\ntouch "$HOME/probed"\n')
    native.chmod(0o755)
    return home


def hook(home: Path, source: Path) -> str:
    project(home, selected(), "apply", "--parent-dirs", str(home / SETTING), str(home / PACKAGE), source=source)
    script = project(home, selected(), "cat", str(home / HOOK), source=source)
    assert "http.client.HTTPSConnection = Peer" in script
    return script


def run_hook(home: Path, script: str) -> int:
    return subprocess.run(["/bin/bash"], input=script, text=True, cwd=home,
                          env=environment(home), capture_output=True, timeout=10).returncode


def test_verified_generation_reapply_upgrade_and_rollback(home: Path) -> None:
    source = fixture_source(home)
    package_dir = source / SOURCE.relative_to(ROOT)
    (package_dir / "private.sqlite").touch()
    (package_dir / "__pycache__").mkdir()
    (package_dir / "__pycache__/host.pyc").touch()
    native = home / "bin/acli"
    before = native.read_bytes()
    targets = [str(home / p) for p in (SETTING, PACKAGE, HOOK)]

    def apply(revision: Path) -> None:
        project(home, selected(), "apply", "--parent-dirs", *targets, source=revision)
        check(home, True, "verified")

    apply(source)
    assert [p.name for p in (home / PACKAGE).iterdir()] == ["host.py"]
    path = home / GENERATION / "acli"
    inode = path.stat().st_ino
    assert stat.S_IMODE(path.stat().st_mode) == 0o700
    (home / "download").unlink()
    apply(source)
    assert (home / "requests").read_text() == f"GET /linux/deb/pool/stable/a/ac/acli_{VERSION}_linux_{ARCH}.deb\n"
    assert path.stat().st_ino == inode
    newer = fixture_source(home, "next")
    apply(newer)
    upgrade = home / GENERATION.parent / f"next-linux-{ARCH}/acli"
    assert upgrade.read_bytes() != path.read_bytes()
    apply(source)
    assert path.stat().st_ino == inode and upgrade.exists()
    assert native.read_bytes() == before and not (home / "probed").exists() and not (home / "executed").exists()
    subprocess.run([sys.executable, "-IB", "-c", """
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / '.config/dotfiles-ai'))
from engineering_ticket_upkeep.host import read_host
assert read_host().acli_path == Path(sys.argv[1])
setting = Path.home() / '.config/dotfiles-ai/engineering-ticket-upkeep.json'
setting.write_text(json.dumps(dict(schema_version=1, enabled=False, install_acli=False)))
assert not read_host().enabled and read_host().acli_path is None
""", str(path)], env=environment(home), cwd=home, timeout=10, check=True)
    assert run_hook(home, project(home, selected(), "cat", targets[-1], source=source)) != 0
    check(home, False, "not_selected")
    assert path.stat().st_ino == inode


@pytest.mark.parametrize("fault", ["corrupt", "oversized", "binary", "redirect", "outage", "interrupt", "disable"])
def test_failed_fetch_never_exposes_executable(home: Path, fault: str) -> None:
    script = hook(home, fixture_source(home, corrupt_binary=fault == "binary"))
    download = home / "download"
    if fault == "corrupt":
        download.write_bytes(b"X" + download.read_bytes()[1:])
    elif fault == "oversized":
        download.write_bytes(download.read_bytes() + b"x")
    elif fault == "outage":
        download.unlink()
    else:
        (home / fault).touch()
    assert run_hook(home, script) != 0
    assert len((home / "requests").read_text().splitlines()) == 1
    assert not list((home / GENERATION).iterdir())
    check(home, fault != "disable", "unavailable")
    if fault == "interrupt":
        (home / fault).unlink()
        assert run_hook(home, script) == 0
        check(home, True, "verified")


@pytest.mark.parametrize("fault", ["drift", "nonexec", "symlink", "ancestor", "hardlink", "writable", "conflict"])
def test_conflicts_preserved_without_repair(home: Path, fault: str) -> None:
    script = hook(home, fixture_source(home))
    target = home / GENERATION / "acli"
    if fault == "conflict":
        (home / "conflict").touch()
        assert run_hook(home, script) != 0
        assert target.read_bytes() == b"other"
    else:
        assert run_hook(home, script) == 0
        if fault == "drift":
            target.write_bytes(target.read_bytes().swapcase())
        elif fault == "nonexec":
            target.chmod(0o600)
        elif fault == "symlink":
            target.rename(home / "retained")
            target.symlink_to(home / "retained")
        elif fault == "ancestor":
            target.parent.rename(home / "retained")
            target.parent.symlink_to(home / "retained")
        elif fault == "hardlink":
            (home / "retained").hardlink_to(target)
        else:
            target.parent.chmod(0o777)
    before = target.read_bytes()
    assert run_hook(home, script) != 0
    check(home, True, "unavailable")
    assert target.read_bytes() == before and len((home / "requests").read_text().splitlines()) == 1


def test_installers_share_only_a_verified_winner(home: Path) -> None:
    script = hook(home, fixture_source(home))
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(lambda _: run_hook(home, script), range(2))) == [0, 0]
    check(home, True, "verified")
    assert [p.name for p in (home / GENERATION).iterdir()] == ["acli"]


def test_missing_python_and_platform_mismatch_do_not_fetch(home: Path) -> None:
    script = hook(home, fixture_source(home))
    assert subprocess.run(["/bin/bash"], input=script, text=True, capture_output=True,
                          env={"HOME": str(home), "PATH": "/absent"}).returncode != 0
    other = "amd64" if ARCH == "arm64" else "arm64"
    assert run_hook(home, script.replace(f'- "{ARCH}"', f'- "{other}"')) != 0
    assert not (home / "requests").exists() and not (home / GENERATION).exists()
