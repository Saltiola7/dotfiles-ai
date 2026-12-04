"""Isolated shared-package generations: real builds, tamper detection and import identity."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "private_dot_config/dotfiles-ai/continuous_validation"
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from continuous_validation import generation, runner

REAL_HOME = Path.home()
GLOBAL_INSTALL = REAL_HOME / ".config/dotfiles-ai/continuous_validation"


def interpreter(minor):
    """Real interpreter file (never a version-manager shim) for the requested minor version."""
    for candidate in (shutil.which(f"python3.{minor}"), getattr(sys, "_base_executable", None), sys.executable):
        if not candidate:
            continue
        try:
            done = subprocess.run([candidate, "-c", "import sys;print(sys.version_info[1], sys._base_executable)"],
                                  capture_output=True, text=True, timeout=10)
        except OSError:
            continue
        version, _, real = done.stdout.strip().partition(" ")
        if version == str(minor) and Path(real).is_absolute():
            return Path(real)
    return None


PYTHON = interpreter(14)
pytestmark = pytest.mark.skipif(PYTHON is None, reason="Python 3.14 is required to build a generation")
EMPTY = "empty-requirements.txt"


def tree_hash(path):
    if not path.exists():
        return None
    digest = hashlib.sha256()
    for item in sorted(path.rglob("*")):
        if item.is_file() and "__pycache__" not in item.parts:
            digest.update(item.relative_to(path).as_posix().encode() + hashlib.sha256(item.read_bytes()).digest())
    return digest.hexdigest()


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    return tmp_path / "home"


def make_source(tmp_path, name="source"):
    """A clean git checkout carrying the real package, so generations run the real runner."""
    root = tmp_path / name
    package = root / PACKAGE
    shutil.copytree(ROOT / PACKAGE, package, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Fixture")
    git(root, "config", "user.email", "fixture@invalid")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")
    return root


@pytest.fixture
def no_requirements(tmp_path):
    path = tmp_path / EMPTY
    path.write_text("# no dependencies\n")
    return path


@pytest.fixture
def built(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    result = generation.install(source, python=PYTHON, requirements_file=no_requirements)
    return source, result["id"], Path(result["path"])


def test_install_builds_a_verified_generation_with_a_closed_receipt(built, home):
    _, identifier, path = built
    assert path == home / ".local/state/dotfiles-ai/continuous-validation/generations" / identifier
    assert oct(path.stat().st_mode & 0o777) == "0o700"
    receipt = json.loads((path / "receipt.json").read_text())
    assert set(receipt) == {"schema_version", "kind", "id", "inputs", "source", "files", "package_sha256",
                            "purelib", "environment_sha256", "pyvenv_sha256", "extra_requirements",
                            "interpreter", "entrypoints", "created"}
    assert receipt["id"] == identifier and receipt["kind"] == "cv-generation-v1"
    assert {item["path"] for item in receipt["files"]} >= {"runner.py", "generation.py", "remote_engine.py"}
    assert receipt["interpreter"]["version"].startswith("3.14.")
    assert generation.verify(identifier)["status"] == "verified"
    assert not (path / ".partial").exists()
    launcher = Path(receipt["entrypoints"][0]["path"])
    assert launcher.read_text().startswith(f"#!{receipt['interpreter']['path']} -I\n")
    assert oct(launcher.stat().st_mode & 0o777) == "0o700"


def test_generation_id_is_reproducible_and_tracks_inputs_only(tmp_path, home, no_requirements):
    first = generation.install(make_source(tmp_path, "one"), python=PYTHON, requirements_file=no_requirements)
    elsewhere = tmp_path / "other-home"
    elsewhere.mkdir()
    second = generation.install(make_source(tmp_path, "two"), python=PYTHON, requirements_file=no_requirements,
                                state_root=elsewhere / "state")
    assert first["id"] == second["id"]  # different path, time and checkout; same inputs
    changed = make_source(tmp_path, "three")
    (changed / PACKAGE / "__init__.py").write_text((changed / PACKAGE / "__init__.py").read_text() + "\n# changed\n")
    git(changed, "commit", "-qam", "change")
    third = generation.install(changed, python=PYTHON, requirements_file=no_requirements,
                               state_root=elsewhere / "state")
    assert third["id"] != first["id"]


def test_install_refusals_leave_nothing_behind(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    root = home / ".local/state/dotfiles-ai/continuous-validation/generations"
    (source / PACKAGE / "runner.py").write_text("dirty = True\n")
    with pytest.raises(runner.ValidationError, match="generation_source_dirty"):
        generation.install(source, python=PYTHON, requirements_file=no_requirements)
    git(source, "checkout", "--", PACKAGE)
    (source / PACKAGE / "untracked.py").write_text("x = 1\n")
    with pytest.raises(runner.ValidationError, match="generation_source_dirty"):
        generation.install(source, python=PYTHON, requirements_file=no_requirements)
    (source / PACKAGE / "untracked.py").unlink()
    with pytest.raises(runner.ValidationError, match="generation_interpreter_unavailable"):
        generation.install(source, python=Path("python3.14"), requirements_file=no_requirements)
    other = interpreter(15)
    if other is not None:
        with pytest.raises(runner.ValidationError, match="generation_interpreter_version"):
            generation.install(source, python=other, requirements_file=no_requirements)
    for bad in ("requests>=2", "requests==2.0", "requests==2.0 --hash=sha256:abc"):
        with pytest.raises(runner.ValidationError, match="generation_requirement_unpinned"):
            generation.install(source, python=PYTHON, requirements_file=no_requirements, extra_requirements=[bad])
    assert not root.exists() or list(root.iterdir()) == []


def test_install_refuses_an_existing_generation_and_rebuilds_a_crashed_partial(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    first = generation.install(source, python=PYTHON, requirements_file=no_requirements)
    with pytest.raises(runner.ValidationError, match="generation_exists"):
        generation.install(source, python=PYTHON, requirements_file=no_requirements)
    path = Path(first["path"])
    shutil.rmtree(path / "venv")
    (path / ".partial").write_bytes(b"")
    (path / "receipt.json").unlink()
    with pytest.raises(runner.ValidationError, match="generation_unavailable"):
        generation.verify(first["id"])
    again = generation.install(source, python=PYTHON, requirements_file=no_requirements)
    assert again["id"] == first["id"] and generation.verify(first["id"])["status"] == "verified"


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is required for dependency installation")
def test_failed_dependency_install_removes_only_its_own_directory(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    sibling = generation.install(source, python=PYTHON, requirements_file=no_requirements)
    bogus = "dotfiles-ai-absent-package==0.0.1 --hash=sha256:" + "0" * 64
    other = make_source(tmp_path, "other")
    (other / PACKAGE / "__init__.py").write_text("# differs\n")
    git(other, "commit", "-qam", "differs")
    with pytest.raises(runner.ValidationError, match="generation_command_failed"):
        generation.install(other, python=PYTHON, requirements_file=no_requirements, extra_requirements=[bogus])
    names = sorted(item.name for item in generation.generations_root().iterdir() if not item.name.startswith("."))
    assert names == [sibling["id"]]


@pytest.mark.parametrize("tamper", ["package_file", "stray_module", "interpreter", "receipt", "environment",
                                    "entrypoint", "pyvenv"])
def test_verify_refuses_every_tamper(built, tamper):
    _, identifier, path = built
    receipt = json.loads((path / "receipt.json").read_text())
    purelib = Path(receipt["purelib"])
    expected = "generation_file_changed"
    if tamper == "package_file":
        (purelib / "continuous_validation/runner.py").write_text("# tampered\n")
    elif tamper == "stray_module":
        (purelib / "continuous_validation/stray.py").write_text("x = 1\n")
    elif tamper == "environment":
        (purelib / "injected.py").write_text("x = 1\n")
    elif tamper == "pyvenv":
        config = path / "venv/pyvenv.cfg"
        config.write_text(config.read_text().replace("include-system-site-packages = false",
                                                     "include-system-site-packages = true"))
    elif tamper == "entrypoint":
        Path(receipt["entrypoints"][0]["path"]).write_text("#!/bin/sh\n")
    elif tamper == "interpreter":
        interpreter_path = Path(receipt["interpreter"]["path"])
        interpreter_path.chmod(0o755)
        interpreter_path.write_bytes(interpreter_path.read_bytes() + b"\0")
        expected = "generation_interpreter_changed"
    else:
        value = json.loads((path / "receipt.json").read_text())
        value["inputs"]["tree"] = "0" * 40
        runner.write_private(path / "receipt.json", value)
        expected = "generation_receipt_invalid"
    with pytest.raises(runner.ValidationError, match=expected):
        generation.verify(identifier)


def test_bytecode_caches_are_ignored_by_verification(built):
    _, identifier, path = built
    purelib = Path(json.loads((path / "receipt.json").read_text())["purelib"])
    cache = purelib / "continuous_validation/__pycache__"
    cache.mkdir(exist_ok=True)
    (cache / "stray.cpython-314.pyc").write_bytes(b"\0")
    assert generation.verify(identifier)["status"] == "verified"


def test_parent_and_child_prove_one_generation_despite_hostile_paths(built, tmp_path):
    _, identifier, path = built
    receipt = json.loads((path / "receipt.json").read_text())
    child_python = Path(receipt["interpreter"]["path"])
    decoy = tmp_path / "decoy/continuous_validation"
    decoy.mkdir(parents=True)
    (decoy / "__init__.py").write_text("")
    probe = generation.probe_identity(child_python)
    assert probe["id"] == identifier and Path(probe["package_dir"]).is_relative_to(path)
    parent_script = (
        "import json,sys;from continuous_validation import generation as g\n"
        f"shared=g.require_shared_generation({str(child_python)!r}, {{}})\n"
        "print(json.dumps(shared, sort_keys=True))\n")
    done = subprocess.run([str(child_python), "-I", "-c", parent_script], capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"], "PYTHONPATH": str(decoy.parent)})
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["id"] == identifier
    assert json.loads(done.stdout)["package_dir"] == probe["package_dir"]
    with pytest.raises(runner.ValidationError, match="import_path_environment_forbidden"):
        generation.forbid_import_path_environment({"PYTHONPATH": str(decoy.parent)})
    with pytest.raises(runner.ValidationError, match="import_path_environment_forbidden"):
        generation.forbid_import_path_environment({"PYTHONHOME": ""})


def test_checkout_parent_cannot_claim_a_generation_child(built):
    _, _, path = built
    child_python = Path(json.loads((path / "receipt.json").read_text())["interpreter"]["path"])
    assert generation.local_identity() is None  # this test process imports the checkout
    with pytest.raises(runner.ValidationError, match="generation_identity_mismatch"):
        generation.require_shared_generation(child_python, {})
    with pytest.raises(runner.ValidationError, match="generation_identity_mismatch"):
        runner.require_shared_generation(child_python)
    with pytest.raises(runner.ValidationError, match="import_path_environment_forbidden"):
        generation.require_shared_generation(child_python, {"PYTHONPATH": "/x"})


def test_a_child_that_is_not_the_generation_interpreter_is_refused(built):
    _, identifier, path = built
    child_python = Path(json.loads((path / "receipt.json").read_text())["interpreter"]["path"])
    parent = ("from continuous_validation import generation as g\n"
              "import sys\n"
              "try:\n"
              "    g.require_shared_generation(sys.argv[1], {})\n"
              "except Exception as error:\n"
              "    print(error)\n")
    done = subprocess.run([str(child_python), "-I", "-c", parent, str(PYTHON)], capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"]})
    assert done.stdout.strip() == "generation_identity_mismatch"


def test_generation_entrypoint_runs_its_own_package(built):
    _, identifier, path = built
    launcher = path / "bin/continuous-validation"
    done = subprocess.run([str(launcher), "status", "--json"], capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"]})
    assert json.loads(done.stdout)["status"] == "disabled"
    verified = subprocess.run([str(launcher), "generation-verify", "--id", identifier], capture_output=True,
                              text=True, env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"]})
    assert verified.returncode == 0 and json.loads(verified.stdout)["status"] == "verified"


def test_in_use_holder_blocks_retire_and_retire_removes_only_the_named_generation(built, tmp_path, no_requirements):
    source, identifier, path = built
    other = make_source(tmp_path, "other")
    (other / PACKAGE / "__init__.py").write_text("# other\n")
    git(other, "commit", "-qam", "other")
    sibling = generation.install(other, python=PYTHON, requirements_file=no_requirements)
    sentinel = generation.generations_root() / "sentinel"
    sentinel.write_text("keep")
    with generation.hold_in_use(identifier):
        attempt = subprocess.run(
            [sys.executable, "-c",
             "import sys;sys.path.insert(0,sys.argv[1]);from continuous_validation import generation as g, runner\n"
             "try:\n    g.retire(sys.argv[2], confirm_id=sys.argv[2])\nexcept runner.ValidationError as e:\n    print(e)\n",
             str(ROOT / "private_dot_config/dotfiles-ai"), identifier],
            capture_output=True, text=True, env={**os.environ})
        assert attempt.stdout.strip() == "generation_in_use"
    with pytest.raises(runner.ValidationError, match="generation_retire_unconfirmed"):
        generation.retire(identifier, confirm_id="not-it")
    assert generation.retire(identifier, confirm_id=identifier)["status"] == "retired"
    assert not path.exists()
    assert sentinel.read_text() == "keep" and Path(sibling["path"]).is_dir()
    assert generation.verify(sibling["id"])["status"] == "verified"


def test_building_verifying_and_retiring_never_touch_the_global_install(tmp_path, no_requirements):
    """Real HOME stays in place: only an explicit private state root receives the generation."""
    policy = REAL_HOME / ".config/dotfiles-ai"
    watched = [GLOBAL_INSTALL, policy / "continuous_validation", REAL_HOME / ".local/state/dotfiles-ai/continuous-validation/generations"]
    before = [tree_hash(path) for path in watched]
    config_before = sorted(path.name for path in policy.iterdir()) if policy.is_dir() else None
    state = tmp_path / "state"
    result = generation.install(make_source(tmp_path), python=PYTHON, requirements_file=no_requirements,
                                state_root=state)
    assert Path(result["path"]).is_relative_to(state)
    generation.verify(result["id"], state_root=state)
    generation.retire(result["id"], confirm_id=result["id"], state_root=state)
    assert [tree_hash(path) for path in watched] == before
    assert (sorted(path.name for path in policy.iterdir()) if policy.is_dir() else None) == config_before


def test_probe_is_isolated_from_a_decoy_package_in_its_working_directory(built, tmp_path, monkeypatch):
    _, identifier, path = built
    child_python = Path(json.loads((path / "receipt.json").read_text())["interpreter"]["path"])
    decoy = tmp_path / "decoy-cwd"
    (decoy / "continuous_validation").mkdir(parents=True)
    (decoy / "continuous_validation/__init__.py").write_text("")
    monkeypatch.setattr(generation.tempfile, "gettempdir", lambda: str(decoy))
    assert generation.probe_identity(child_python)["id"] == identifier


def test_a_receipt_that_no_longer_matches_live_files_fails_the_runtime_proof(built):
    _, identifier, path = built
    receipt = json.loads((path / "receipt.json").read_text())
    child_python = Path(receipt["interpreter"]["path"])
    purelib = Path(receipt["purelib"])
    (purelib / "continuous_validation/__init__.py").write_text("# edited after install\n")
    parent = ("from continuous_validation import generation as g\n"
              "import sys\n"
              "try:\n    g.require_shared_generation(sys.argv[1], {})\nexcept Exception as error:\n    print(error)\n")
    done = subprocess.run([str(child_python), "-I", "-c", parent, str(child_python)], capture_output=True,
                          text=True, env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"]})
    assert done.stdout.strip() == "generation_identity_mismatch"


def test_a_non_isolated_parent_is_refused(built):
    _, _, path = built
    child_python = Path(json.loads((path / "receipt.json").read_text())["interpreter"]["path"])
    parent = ("from continuous_validation import generation as g\n"
              "import sys\n"
              "try:\n    g.require_shared_generation(sys.argv[1], {})\nexcept Exception as error:\n    print(error)\n")
    done = subprocess.run([str(child_python), "-c", parent, str(child_python)], capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"]}, cwd="/")
    assert done.stdout.strip() == "generation_parent_not_isolated"


@pytest.mark.parametrize("name", ["PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONSAFEPATH",
                                  "PYTHONNOUSERSITE", "PYTHONPYCACHEPREFIX", "PYTHONUSERBASE", "pythonpath"])
def test_every_python_import_variable_is_refused_except_inert_ones(name):
    with pytest.raises(runner.ValidationError, match="import_path_environment_forbidden"):
        generation.forbid_import_path_environment({name: ""})
    generation.forbid_import_path_environment({"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin", "HOME": "/x"})


def test_concurrent_install_of_one_id_is_refused_not_clobbered(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    first = generation.install(source, python=PYTHON, requirements_file=no_requirements)
    identifier = first["id"]
    generation.retire(identifier, confirm_id=identifier)
    base = generation.generations_root()
    with generation._build_lock(base, identifier):  # the lock another installer of this id would hold
        with pytest.raises(runner.ValidationError, match="generation_build_in_progress"):
            generation.install(source, python=PYTHON, requirements_file=no_requirements)
    assert not (base / identifier).exists()
    assert generation.install(source, python=PYTHON, requirements_file=no_requirements)["id"] == identifier


def test_a_multiline_or_non_ascii_requirement_is_refused(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    good = "a==1.0 --hash=sha256:" + "a" * 64
    for bad in (good + "\nb @ http://example.invalid --hash=sha256:" + "b" * 64,
                "a==1.0 ; python_version < '3.14\u2028x' --hash=sha256:" + "a" * 64):
        with pytest.raises(runner.ValidationError, match="generation_requirement_unpinned"):
            generation.install(source, python=PYTHON, requirements_file=no_requirements, extra_requirements=[bad])


def test_source_with_hidden_local_edits_is_refused(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    git(source, "update-index", "--skip-worktree", f"{PACKAGE}/runner.py")
    (source / PACKAGE / "runner.py").write_text("hidden = True\n")
    with pytest.raises(runner.ValidationError, match="generation_source_dirty"):
        generation.install(source, python=PYTHON, requirements_file=no_requirements)


def test_a_forged_probe_cannot_stand_in_for_the_generation_interpreter(built, tmp_path):
    _, identifier, path = built
    receipt = json.loads((path / "receipt.json").read_text())
    child_python = Path(receipt["interpreter"]["path"])
    probe = generation.probe_identity(child_python)
    forger = tmp_path / "forged-python"
    forger.write_text("#!/bin/sh\necho '" + json.dumps(probe) + "'\n")
    forger.chmod(0o700)
    parent = ("from continuous_validation import generation as g\n"
              "import sys\n"
              "try:\n    g.require_shared_generation(sys.argv[1], {})\nexcept Exception as error:\n    print(error)\n")
    done = subprocess.run([str(child_python), "-I", "-c", parent, str(forger)], capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"]})
    assert done.stdout.strip() == "generation_identity_mismatch"


def test_real_environment_import_variables_refuse_the_runtime_proof(built, tmp_path):
    _, _, path = built
    child_python = Path(json.loads((path / "receipt.json").read_text())["interpreter"]["path"])
    parent = ("from continuous_validation import generation as g\n"
              "import sys\n"
              "try:\n    g.require_shared_generation(sys.argv[1])\nexcept Exception as error:\n    print(error)\n")
    done = subprocess.run([str(child_python), "-I", "-c", parent, str(child_python)], capture_output=True,
                          text=True, env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"],
                                          "PYTHONPATH": str(tmp_path)})
    assert done.stdout.strip() == "import_path_environment_forbidden"


def test_symlinks_and_receipt_paths_outside_the_generation_are_refused(built, tmp_path):
    _, identifier, path = built
    receipt = json.loads((path / "receipt.json").read_text())
    package = Path(receipt["purelib"]) / "continuous_validation"
    link = package / "linked"
    link.symlink_to(tmp_path)
    with pytest.raises(runner.ValidationError, match="generation_file_changed"):
        generation.verify(identifier)
    link.unlink()
    assert generation.verify(identifier)["status"] == "verified"
    receipt["interpreter"]["path"] = str(PYTHON)
    runner.write_private(path / "receipt.json", receipt)
    with pytest.raises(runner.ValidationError, match="generation_receipt_invalid"):
        generation.verify(identifier)


def test_a_half_removed_generation_is_unavailable_not_a_crash(built):
    _, identifier, path = built
    (path / "in-use.lock").unlink()
    with pytest.raises(runner.ValidationError, match="generation_unavailable"):
        generation.retire(identifier, confirm_id=identifier)
    with pytest.raises(runner.ValidationError, match="generation_unavailable"):
        with generation.hold_in_use(identifier):
            pass


def test_requirement_markers_cannot_smuggle_installer_options(tmp_path, home, no_requirements):
    source = make_source(tmp_path)
    for bad in ("a==1.0 ; --index-url http://x --hash=sha256:" + "a" * 64,
                "a==1.0 ; python_version @ x --hash=sha256:" + "a" * 64):
        with pytest.raises(runner.ValidationError, match="generation_requirement_unpinned"):
            generation.install(source, python=PYTHON, requirements_file=no_requirements, extra_requirements=[bad])


def test_probe_of_an_interpreter_without_the_package_fails_closed():
    with pytest.raises(runner.ValidationError, match="generation_probe_failed"):
        generation.probe_identity(PYTHON)


def private_scratch(tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    return scratch


def test_every_build_and_probe_subprocess_gets_the_controlled_scratch_root(tmp_path, home, no_requirements, monkeypatch):
    scratch = private_scratch(tmp_path)
    source = make_source(tmp_path)  # fixture git calls are not part of the measured envelope
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")  # set by affected validation
    seen = []
    real = subprocess.run

    def spy(argv, *args, **kwargs):
        seen.append((list(argv), dict(kwargs.get("env") or {}), kwargs.get("cwd")))
        return real(argv, *args, **kwargs)

    monkeypatch.setattr(generation.subprocess, "run", spy)
    with generation.scratch(scratch):
        result = generation.install(source, python=PYTHON, requirements_file=no_requirements)
        generation.verify(result["id"])
    assert any(item[0][0] == "git" for item in seen)
    assert len([item for item in seen if item[0][0] != "git"]) >= 5  # interpreter probe, venv, purelib, identity, probes
    for argv, env, cwd in seen:  # git, interpreter, venv, installer and probe children alike
        assert env.get("TMPDIR") == str(scratch) and env.get("HOME") == str(scratch), argv
        assert not any(name.startswith("PYTHON") for name in env), argv
        assert cwd is None or Path(cwd) == scratch
    assert list(scratch.iterdir()) == []


def test_scratch_root_must_be_a_private_directory_we_own(tmp_path):
    for bad in (Path("relative"), tmp_path / "missing"):
        with pytest.raises(runner.ValidationError, match="generation_scratch_unsafe"):
            with generation.scratch(bad):
                pass
    shared = tmp_path / "shared"
    shared.mkdir(mode=0o755)
    shared.chmod(0o755)
    with pytest.raises(runner.ValidationError, match="generation_scratch_unsafe"):
        with generation.scratch(shared):
            pass
    link = tmp_path / "link"
    link.symlink_to(private_scratch(tmp_path))
    with pytest.raises(runner.ValidationError, match="generation_scratch_unsafe"):
        with generation.scratch(link):
            pass


def test_default_scratch_is_unchanged_without_an_explicit_root():
    assert generation._minimal_environment()["TMPDIR"] == generation.tempfile.gettempdir()


def test_cli_scratch_option_scopes_generation_commands(built, tmp_path, monkeypatch, capsys):
    _, identifier, _ = built
    scratch = private_scratch(tmp_path)
    assert runner.main(["generation-verify", "--id", identifier, "--scratch", str(scratch)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "verified"
    assert runner.main(["generation-verify", "--id", identifier, "--scratch", str(tmp_path / "missing")]) == 2


def test_uv_children_keep_home_in_scratch_and_name_their_cache(tmp_path, monkeypatch):
    scratch = private_scratch(tmp_path)
    monkeypatch.setenv("HOME", "/should/not/leak")
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("PYTHONPATH", "/should/not/leak")
    with generation.scratch(scratch):
        env = generation._uv_environment()
    assert env["HOME"] == env["TMPDIR"] == str(scratch)
    assert env["UV_CACHE_DIR"] == str(tmp_path / "cache") and "PYTHONPATH" not in env


def test_an_empty_scratch_argument_is_refused_not_ignored(built, capsys):
    _, identifier, _ = built
    assert runner.main(["generation-verify", "--id", identifier, "--scratch", ""]) == 2
    assert json.loads(capsys.readouterr().out)["error_code"] == "generation_scratch_unsafe"
