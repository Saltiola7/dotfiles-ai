"""Private digest-named installation generations of the shared package.

A generation is the complete package copied into its own copied Python 3.14
environment beneath the private state root. It never touches the global install,
command shims, shell or service configuration, or the admission index. Parent and
adapter child prove they import the same generation before remote execution.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import sysconfig
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone

from . import runner

ValidationError = runner.ValidationError
PACKAGE = "private_dot_config/dotfiles-ai/continuous_validation"
KIND = "cv-generation-v1"
ID = re.compile(r"[a-f0-9]{64}\Z")
MAX_FILE = 4 * 1024 * 1024
MAX_FILES = 512
# Any other PYTHON* variable can change imports or startup; only these inert ones are tolerated.
HARMLESS_ENVIRONMENT = {"PYTHONDONTWRITEBYTECODE", "PYTHONUNBUFFERED", "PYTHONUTF8", "PYTHONIOENCODING",
                        "PYTHONHASHSEED"}
REQUIREMENT = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]*==[A-Za-z0-9.!+_-]+(?: *; *[A-Za-z0-9._<>=!~'\x22 ()-]+?)?(?: +--hash=sha256:[a-f0-9]{64})+\Z")
PROBE = r"""
import hashlib, json, pathlib, sys, sysconfig
import continuous_validation as package
root = pathlib.Path(package.__file__).resolve().parent
digest = hashlib.sha256()
for name, path in sorted((item.relative_to(root).as_posix(), item) for item in root.rglob("*")
                         if item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc"):
    digest.update(name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).hexdigest().encode() + b"\n")
print(json.dumps({"package_dir": str(root), "interpreter": sys.executable,
                  "stdlib": str(pathlib.Path(sysconfig.get_path("stdlib")).resolve()),
                  "files_sha256": digest.hexdigest()}, sort_keys=True))
"""


def generations_root(state_root=None):
    return Path(state_root if state_root is not None else runner.default_state_root()) / "generations"


def _sha256(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        details = os.fstat(stream.fileno())
        if not stat.S_ISREG(details.st_mode) or details.st_size > MAX_FILE * 8:
            raise ValidationError("generation_file_changed")
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


_SCRATCH = runner.GENERATION_SCRATCH


def _scratch_dir():
    """Controlled scratch root when one is selected, else the process default."""
    return _SCRATCH.get() or tempfile.gettempdir()


@contextmanager
def scratch(path):
    """Scope every build, probe and uv child to one private directory the caller owns."""
    path = Path(path)
    try:
        details = path.lstat()
    except OSError:
        raise ValidationError("generation_scratch_unsafe") from None
    if (not path.is_absolute() or not stat.S_ISDIR(details.st_mode) or details.st_uid != os.getuid()
            or details.st_mode & 0o077):
        raise ValidationError("generation_scratch_unsafe")
    token = _SCRATCH.set(str(path))
    try:
        yield path
    finally:
        _SCRATCH.reset(token)


def _minimal_environment():
    location = _scratch_dir()
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": location, "TMPDIR": location}


def _uv_environment():
    # HOME stays in the scratch root; the cache location must be named explicitly by UV_CACHE_DIR.
    keep = ("UV_CACHE_DIR", "SSL_CERT_FILE", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY",
            "UV_DEFAULT_INDEX", "UV_INDEX_URL")
    return {**_minimal_environment(), **{name: os.environ[name] for name in keep if name in os.environ}}


def _run(argv, *, timeout=600, cwd=None, uv=False):
    try:
        done = subprocess.run(argv, capture_output=True, timeout=timeout, cwd=cwd,
                              env=_uv_environment() if uv else _minimal_environment())
    except (OSError, subprocess.SubprocessError):
        raise ValidationError("generation_command_failed") from None
    if done.returncode:
        raise ValidationError("generation_command_failed")
    return done.stdout


def _git(root, *args):
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=30,
                              env=runner.git_environment(_minimal_environment()))
    except (OSError, subprocess.SubprocessError):
        raise ValidationError("generation_source_unavailable") from None
    if done.returncode:
        raise ValidationError("generation_source_unavailable")
    return done.stdout


def _bytecode(path):
    return "__pycache__" in path.parts or path.suffix == ".pyc"


def _files(root):
    """Sorted (posix path, file) pairs below root, bytecode excluded; any symlink is a refusal."""
    found = []
    for folder, directories, names in os.walk(root, followlinks=False):
        for name in (*directories, *names):
            if os.path.islink(os.path.join(folder, name)):
                raise ValidationError("generation_file_changed")
        for name in names:
            path = Path(folder) / name
            if not _bytecode(path):
                found.append((path.relative_to(root).as_posix(), path))
    return sorted(found)


def _source(source_root):
    root = Path(source_root).resolve()
    package = root / PACKAGE
    if not package.is_dir():
        raise ValidationError("generation_source_unavailable")
    if _git(root, "status", "--porcelain", "--untracked-files=all", "--", PACKAGE).strip():
        raise ValidationError("generation_source_dirty")
    if any(not line.startswith("H ") for line in _git(root, "ls-files", "-v", "--", PACKAGE).decode().splitlines()):
        raise ValidationError("generation_source_dirty")  # skip-worktree / assume-unchanged hide edits
    names = [name for name in _git(root, "ls-files", "-z", "--", PACKAGE).decode().split("\0") if name]
    names = [name for name in names if not _bytecode(Path(name))]
    if not names or len(names) > MAX_FILES:
        raise ValidationError("generation_source_unavailable")
    files = []
    for name in sorted(names):
        path = root / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE:
            raise ValidationError("generation_source_unavailable")
        files.append({"path": Path(name).relative_to(PACKAGE).as_posix(), "sha256": _sha256(path),
                      "mode": "0755" if path.stat().st_mode & 0o111 else "0644"})
    return {"commit": _git(root, "rev-parse", "HEAD").decode().strip(),
            "tree": _git(root, "rev-parse", f"HEAD:{PACKAGE}").decode().strip()}, files, package


def _interpreter(python):
    python = Path(python)
    if not python.is_absolute() or not python.is_file() or not os.access(python, os.X_OK):
        raise ValidationError("generation_interpreter_unavailable")
    out = _run([str(python), "-I", "-c", "import json,sys;print(json.dumps([list(sys.version_info[:3]), sys.base_prefix]))"],
               timeout=30)
    try:
        version, prefix = json.loads(out)
    except ValueError:
        raise ValidationError("generation_interpreter_unavailable") from None
    if version[:2] != [3, 14]:
        raise ValidationError("generation_interpreter_version")
    return {"version": ".".join(map(str, version)), "base_prefix": prefix,
            "base_sha256": _sha256(python.resolve())}


def _requirements(lines):
    """Hash-pinned logical requirement lines only; returns the sorted normalized set."""
    logical, current = [], ""
    for raw in lines:
        raw = raw.rstrip("\n")
        if not raw.isascii() or any(ord(char) < 32 and char != "\t" for char in raw):
            raise ValidationError("generation_requirement_unpinned")  # no hidden control or Unicode separators
        stripped = raw.strip()
        if not current and (not stripped or stripped.startswith("#")):
            continue
        continued = stripped.endswith("\\")
        current = (current + " " + stripped.rstrip("\\").strip()).strip()
        if not continued:
            logical.append(" ".join(current.split()))
            current = ""
    if current:
        logical.append(" ".join(current.split()))
    if any(not REQUIREMENT.fullmatch(line) or not line.isascii() or not line.isprintable() for line in logical):
        raise ValidationError("generation_requirement_unpinned")
    return sorted(set(logical))


def _uv(explicit=None):
    """Absolute uv binary: explicit, then the one `uv run` exported, then PATH (never a shim by assumption)."""
    candidate = explicit or os.environ.get("UV") or shutil.which("uv")
    if not candidate or not Path(candidate).is_absolute() or not os.access(candidate, os.X_OK):
        raise ValidationError("generation_uv_unavailable")
    return str(candidate)


def _default_requirements(package, uv=None):
    lock = package / "dagger_runtime"
    if not (lock / "uv.lock").is_file() or not (lock / "pyproject.toml").is_file():
        return []
    uv = _uv(uv)
    out = _run([uv, "export", "--frozen", "--no-emit-project", "--no-header", "--no-annotate",
                "--format", "requirements-txt", "--project", str(lock)], timeout=120, uv=True)
    return out.decode().splitlines()


def _package_digest(files):
    digest = hashlib.sha256()
    for item in sorted(files, key=lambda entry: entry["path"]):
        digest.update(item["path"].encode() + b"\0" + item["sha256"].encode() + b"\n")
    return digest.hexdigest()


def _manifest(source, files, requirements, interpreter):
    return {"tree": source["tree"], "files": [[item["path"], item["sha256"]] for item in files],
            "requirements_sha256": hashlib.sha256("\n".join(requirements).encode()).hexdigest(),
            "base_interpreter": {"sha256": interpreter["base_sha256"], "version": interpreter["version"]}}


def _id(manifest):
    return hashlib.sha256(runner.canonical(manifest)).hexdigest()


def _purelib(venv_python):
    return Path(_run([str(venv_python), "-I", "-c", "import sysconfig;print(sysconfig.get_path('purelib'))"],
                     timeout=30).decode().strip())


def _environment_digest(purelib):
    digest = hashlib.sha256()
    for name, path in _files(purelib):
        if name.split("/")[0] == "continuous_validation":
            continue
        digest.update(name.encode() + b"\0" + _sha256(path).encode() + b"\n")
    return digest.hexdigest()


def install(source_root, *, python, extra_requirements=None, requirements_file=None, state_root=None, uv=None):
    base = generations_root(state_root)
    if re.search(r"\s", str(base)):
        raise ValidationError("generation_path_unsupported")
    source, files, package = _source(source_root)
    interpreter = _interpreter(python)
    lines = (Path(requirements_file).read_text().splitlines() if requirements_file is not None
             else _default_requirements(package, uv))
    requirements = _requirements([*lines, *(extra_requirements or [])])
    manifest = _manifest(source, files, requirements, interpreter)
    identifier = _id(manifest)
    runner.private_dir(base)
    with _build_lock(base, identifier):
        return _build(base, identifier, source, files, package, python, interpreter, requirements, manifest,
                      extra_requirements, state_root, uv)


@contextmanager
def _build_lock(base, identifier):
    # The lock file is never unlinked: removing it would let two builders hold different inodes.
    descriptor = os.open(base / f".{identifier}.build.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValidationError("generation_build_in_progress") from None
        yield
    finally:
        os.close(descriptor)


def _build(base, identifier, source, files, package, python, interpreter, requirements, manifest,
           extra_requirements, state_root, uv):
    target = base / identifier
    marker = target / ".partial"
    if os.path.lexists(target):
        if target.is_symlink() or (not marker.exists() and (target / "receipt.json").exists()):
            raise ValidationError("generation_exists")
        shutil.rmtree(target)  # this exact id's earlier crashed build; the build lock proves nobody else is building
    os.mkdir(target, 0o700)
    marker.write_bytes(b"")
    try:
        venv = target / "venv"
        _run([str(python), "-I", "-m", "venv", "--copies", str(venv)], timeout=120)
        venv_python = venv / "bin/python"
        purelib = _purelib(venv_python)
        if requirements:
            uv = _uv(uv)
            requirement_file = target / "requirements.lock"
            requirement_file.write_text("\n".join(requirements) + "\n")
            _run([uv, "pip", "install", "--python", str(venv_python), "--require-hashes", "--no-deps",
                  "-r", str(requirement_file)], timeout=900, uv=True)
        destination = purelib / "continuous_validation"
        for item in files:
            output = destination / item["path"]
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes((package / item["path"]).read_bytes())
            output.chmod(int(item["mode"], 8))
        launcher = target / "bin/continuous-validation"
        launcher.parent.mkdir(mode=0o700)
        launcher.write_text(f"#!{venv_python} -I\nfrom continuous_validation.runner import main\n"
                            "raise SystemExit(main())\n")
        launcher.chmod(0o700)
        lock = target / "in-use.lock"
        lock.write_bytes(b"")
        lock.chmod(0o600)
        identity = json.loads(_run([str(venv_python), "-I", "-c", "import sys,sysconfig;import json;"
                                    "print(json.dumps([sys.version.split()[0], sysconfig.get_path('stdlib')]))"],
                                   timeout=30))
        receipt = {
            "schema_version": 1, "kind": KIND, "id": identifier, "inputs": manifest, "source": source,
            "files": files, "package_sha256": _package_digest(files), "purelib": str(purelib),
            "environment_sha256": _environment_digest(purelib),
            "pyvenv_sha256": _sha256(venv / "pyvenv.cfg"),
            "extra_requirements": sorted(extra_requirements or []),
            "interpreter": {"path": str(venv_python), "version": identity[0], "sha256": _sha256(venv_python),
                            "base_sha256": interpreter["base_sha256"], "base_prefix": interpreter["base_prefix"],
                            "stdlib": str(Path(identity[1]).resolve())},
            "entrypoints": [{"path": str(launcher), "sha256": _sha256(launcher)}],
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        runner.write_private(target / "receipt.json", receipt, directory_checked=True)
        shared = probe_identity(venv_python, state_root=state_root)
        if shared["id"] != identifier or shared["files_sha256"] != _package_digest(files):
            raise ValidationError("generation_identity_mismatch")
        marker.unlink()
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)  # only this build's own directory
        raise
    return {"id": identifier, "path": str(target), "status": "installed"}


def _load(generation_id, state_root):
    if not isinstance(generation_id, str) or not ID.fullmatch(generation_id):
        raise ValidationError("generation_unavailable")
    target = generations_root(state_root) / generation_id
    if target.is_symlink() or not target.is_dir() or (target / ".partial").exists():
        raise ValidationError("generation_unavailable")
    try:
        receipt = runner.read_private(target / "receipt.json")
    except (ValidationError, OSError):
        raise ValidationError("generation_receipt_invalid") from None
    fields = {"schema_version", "kind", "id", "inputs", "source", "files", "package_sha256", "purelib",
              "environment_sha256", "pyvenv_sha256", "extra_requirements", "interpreter", "entrypoints",
              "created"}
    if (not isinstance(receipt, dict) or set(receipt) != fields or receipt["kind"] != KIND
            or receipt["schema_version"] != 1 or receipt["id"] != generation_id
            or _id(receipt["inputs"]) != generation_id):
        raise ValidationError("generation_receipt_invalid")
    return target, receipt


def verify(generation_id, *, state_root=None):
    target, receipt = _load(generation_id, state_root)
    purelib = Path(receipt["purelib"])
    package = purelib / "continuous_validation"
    venv = target / "venv"
    if (not purelib.resolve().is_relative_to(venv.resolve()) or purelib.is_symlink() or not package.is_dir()
            or receipt["interpreter"]["path"] != str(venv / "bin/python")
            or [entry["path"] for entry in receipt["entrypoints"]] != [str(target / "bin/continuous-validation")]):
        raise ValidationError("generation_receipt_invalid")
    expected = {item["path"]: item for item in receipt["files"]}
    present = dict(_files(package))
    if set(present) != set(expected):
        raise ValidationError("generation_file_changed")
    for name, path in present.items():
        mode = "0755" if path.stat().st_mode & 0o111 else "0644"
        if path.is_symlink() or _sha256(path) != expected[name]["sha256"] or mode != expected[name]["mode"]:
            raise ValidationError("generation_file_changed")
    interpreter = receipt["interpreter"]
    if _sha256(Path(interpreter["path"])) != interpreter["sha256"]:
        raise ValidationError("generation_interpreter_changed")
    for entry in receipt["entrypoints"]:
        if _sha256(Path(entry["path"])) != entry["sha256"]:
            raise ValidationError("generation_file_changed")
    if (_environment_digest(purelib) != receipt["environment_sha256"]
            or _sha256(target / "venv/pyvenv.cfg") != receipt["pyvenv_sha256"]
            or _package_digest(receipt["files"]) != receipt["package_sha256"]):
        raise ValidationError("generation_file_changed")
    shared = probe_identity(Path(interpreter["path"]), state_root=state_root)
    _require_receipt(receipt, shared)
    return {"id": generation_id, "status": "verified", "files": len(expected)}


def _require_receipt(receipt, shared):
    interpreter = receipt["interpreter"]
    if (shared["id"] != receipt["id"] or shared["files_sha256"] != receipt["package_sha256"]
            or shared["interpreter"] != interpreter["path"] or shared["stdlib"] != interpreter["stdlib"]):
        raise ValidationError("generation_identity_mismatch")


def retire(generation_id, *, confirm_id, state_root=None):
    if confirm_id != generation_id:
        raise ValidationError("generation_retire_unconfirmed")
    target, _ = _load(generation_id, state_root)
    with _build_lock(generations_root(state_root), generation_id):
        descriptor = _open_in_use(target)
        try:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValidationError("generation_in_use") from None
            shutil.rmtree(target)
        finally:
            os.close(descriptor)
    return {"id": generation_id, "status": "retired"}


def _open_in_use(target):
    try:
        return os.open(target / "in-use.lock", os.O_RDWR | os.O_NOFOLLOW)
    except OSError:
        raise ValidationError("generation_unavailable") from None


@contextmanager
def hold_in_use(generation_id, *, state_root=None):
    target, _ = _load(generation_id, state_root)
    descriptor = _open_in_use(target)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_SH)
        if not (target / "receipt.json").exists():
            raise ValidationError("generation_unavailable")  # retired while we waited
        yield
    finally:
        os.close(descriptor)


def _identity(package_dir, interpreter, stdlib, files_sha256, state_root):
    try:
        relative = Path(package_dir).resolve().relative_to(generations_root(state_root).resolve())
    except ValueError:
        return None
    identifier = relative.parts[0] if relative.parts else ""
    if not ID.fullmatch(identifier):
        return None
    return {"id": identifier, "package_dir": str(package_dir), "interpreter": str(interpreter),
            "stdlib": str(stdlib), "files_sha256": files_sha256}


def _files_digest(root):
    digest = hashlib.sha256()
    for name, path in _files(root):
        digest.update(name.encode() + b"\0" + _sha256(path).encode() + b"\n")
    return digest.hexdigest()


def local_identity(*, state_root=None):
    """Generation this process imported the package from, or None."""
    module = sys.modules.get("continuous_validation")
    location = getattr(module, "__file__", None)
    if not isinstance(location, str):
        return None
    package_dir = Path(location).resolve().parent
    return _identity(package_dir, sys.executable, Path(sysconfig.get_path("stdlib")).resolve(),
                     _files_digest(package_dir), state_root)


def probe_identity(interpreter, *, timeout=30, state_root=None):
    """Run a fixed isolated probe with the given interpreter and return its identity."""
    interpreter = Path(interpreter)
    if not interpreter.is_absolute() or not interpreter.is_file():
        raise ValidationError("generation_probe_failed")
    try:
        done = subprocess.run([str(interpreter), "-I", "-c", PROBE], capture_output=True, timeout=timeout,
                              env=_minimal_environment(), cwd=_scratch_dir())
    except (OSError, subprocess.SubprocessError):
        raise ValidationError("generation_probe_failed") from None
    if done.returncode or len(done.stdout) > 64 * 1024:
        raise ValidationError("generation_probe_failed")
    try:
        data = json.loads(done.stdout)
        identity = _identity(data["package_dir"], data["interpreter"], data["stdlib"],
                             data["files_sha256"], state_root)
    except (ValueError, KeyError, TypeError):
        raise ValidationError("generation_probe_failed") from None
    if identity is None:
        raise ValidationError("generation_identity_mismatch")
    return identity


def require_same_generation(parent, child):
    if parent is None or parent != child:
        raise ValidationError("generation_identity_mismatch")
    return dict(parent)


def forbid_import_path_environment(environ):
    if any(name.upper().startswith("PYTHON") and name.upper() not in HARMLESS_ENVIRONMENT for name in environ):
        raise ValidationError("import_path_environment_forbidden")


def require_shared_generation(adapter_python, environ=None, *, state_root=None):
    """Proof before remote execution: parent and enrolled child import one generation."""
    forbid_import_path_environment(os.environ if environ is None else environ)
    parent = local_identity(state_root=state_root)
    if parent is None:
        raise ValidationError("generation_identity_mismatch")
    if not sys.flags.isolated:
        raise ValidationError("generation_parent_not_isolated")
    receipt = _load(parent["id"], state_root)[1]
    child = Path(adapter_python)
    # A probe is only self-report: the enrolled interpreter must itself be the receipt's file.
    if str(child) != receipt["interpreter"]["path"] or _sha256(child) != receipt["interpreter"]["sha256"]:
        raise ValidationError("generation_identity_mismatch")
    shared = require_same_generation(parent, probe_identity(child, state_root=state_root))
    _require_receipt(receipt, shared)  # live files must still equal the receipt
    return shared
