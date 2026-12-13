"""Read the machine's installation choices offline. Neither choice grants writes."""

from collections.abc import Generator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from typing import Literal


_SETTING = Path(".config/dotfiles-ai/engineering-ticket-upkeep.json")
_VERSION = "1.3.42-stable"
# Size and SHA-256 of ./usr/bin/acli from the signed-index packages.
_BINARIES = {
    "amd64": (17469602, "51e554964e5f1272dcdd3587af91434c6a06bb059801fb58941a081a1813bdb8"),
    "arm64": (16187554, "0c867fdaf96397ccace04ee67e9557f0dd9bdd870626d7916dfda261a0070c1a"),
}


@dataclass(frozen=True)
class Host:
    enabled: bool
    acli: Literal["not_selected", "unavailable", "verified"]
    acli_path: Path | None = None


def _architecture() -> str:
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(os.uname().machine)
    if sys.platform != "linux" or arch is None:
        raise ValueError("unsupported platform")
    return arch


def _generation(arch: str) -> Path:
    return Path(".local/share/dotfiles-ai/acli") / f"{_VERSION}-linux-{arch}"


@contextmanager
def _directory(home: Path, relative: Path, *, create: bool = False) -> Generator[int, None, None]:
    """Walk only owned, non-writable-by-others directories, without following links."""
    if not home.is_absolute() or home == Path("/") or home.resolve(strict=True) != home:
        raise ValueError("unsafe home")
    with ExitStack() as stack:
        parent = None
        for name in (str(home), *relative.parts):
            if create and parent is not None:
                try:
                    os.mkdir(name, 0o700, dir_fd=parent)
                except FileExistsError:
                    pass
            parent = os.open(name, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            stack.callback(os.close, parent)
            info = os.fstat(parent)
            if info.st_uid != os.getuid() or info.st_mode & 0o022:
                raise ValueError("unsafe directory")
        yield parent


def _read(directory: int, name: str, mode: int, limit: int) -> bytes:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != mode or info.st_size > limit):
            raise ValueError("unsafe file")
        content = stream.read(limit + 1)
        current = os.stat(name, dir_fd=directory, follow_symlinks=False)
        if (len(content) != info.st_size or not os.path.samestat(current, info)
                or current.st_ctime_ns != info.st_ctime_ns):
            raise ValueError("file changed")
        return content


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def _settings(home: Path) -> tuple[bool, bool]:
    with _directory(home, _SETTING.parent) as directory:
        raw = _read(directory, _SETTING.name, 0o600, 1024)
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if (not isinstance(data, dict) or data.keys() != {"schema_version", "enabled", "install_acli"}
            or type(data["schema_version"]) is not int or data["schema_version"] != 1
            or type(data["enabled"]) is not bool or type(data["install_acli"]) is not bool
            or (data["install_acli"] and not data["enabled"])):
        raise ValueError("invalid settings")
    return data["enabled"], data["install_acli"]


def _verify(directory: int, arch: str) -> None:
    size, digest = _BINARIES[arch]
    binary = _read(directory, "acli", 0o700, size)
    if (len(binary) != size or sha256(binary).hexdigest() != digest
            or not os.access("acli", os.X_OK, dir_fd=directory)):
        raise ValueError("unverified ACLI")


def read_host() -> Host:
    """Raise ValueError on unavailable settings; ACLI failure affects only Jira."""
    try:
        home = Path.home()
        arch = _architecture()
        enabled, selected = _settings(home)
    except (OSError, ValueError, RuntimeError):
        raise ValueError("host_settings_unavailable") from None
    if not selected:
        return Host(enabled, "not_selected")
    generation = _generation(arch)
    try:
        with _directory(home, generation) as directory:
            _verify(directory, arch)
    except (OSError, ValueError, RuntimeError):
        return Host(enabled, "unavailable")
    return Host(enabled, "verified", home / generation / "acli")


# The installer embeds these definitions from source on stdin, never importing
# the destination package (which may be retained from an earlier installation).
if __name__ == "__main__" and sys.argv[0] != "-":
    if sys.argv[1:] != ["--check"]:
        sys.exit(2)
    try:
        host = read_host()
    except ValueError:
        host = Host(False, "unavailable")
    print(json.dumps({"enabled": host.enabled, "acli": host.acli, "writes_enabled": False}))
    sys.exit(1 if host.acli == "unavailable" else 0)
