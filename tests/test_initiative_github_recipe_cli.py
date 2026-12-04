"""Offline GitHub recipe commands use Start's fixed private recipe and digest."""
import hashlib
import importlib.machinery
import importlib.util
import json
import subprocess
import sys

import pytest

from test_dbsctrctl import SCRIPT
from test_initiative_linux_credential_recipe import recipe_input
from test_initiative_protected_delivery import local_config
from test_integration_initiative_authority import manifest
from integration_coordinator import controller, initiative_service, lifecycle


@pytest.fixture
def offline(tmp_path, monkeypatch, capsys, recipe_input):
    loader = importlib.machinery.SourceFileLoader("recipe_cli", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    monkeypatch.setattr(module, "root_dir", lambda: tmp_path)
    monkeypatch.setattr(module, "integration_lifecycle_owner", lambda: lifecycle)
    config = local_config()
    policy = {"remote_repository": config.enrollment.repository, "target_ref": "refs/heads/main",
              "control_ref": "refs/heads/control", "policy_digest": config.enrollment.policy_digest,
              "policy_path": ".github/dbsctr-integration.json"}
    selected = {"coordinator": policy, "policy_digest": "1" * 64, "enrollment_digest": "2" * 64}
    monkeypatch.setattr(module.ManagedInitiativeRuntime, "_selected", lambda self: selected)
    monkeypatch.setattr(module.ManagedInitiativeRuntime, "running_identities", lambda self: ("3" * 64, "4" * 64))

    def git(*args):
        subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                        "-c", "commit.gpgSign=false", "-c", "core.hooksPath=/dev/null", *args],
                       cwd=tmp_path, check=True, capture_output=True)

    git("init", "-b", "main")
    git("remote", "add", "origin", "https://github.com/example/repo.git")
    policy_file = tmp_path / policy["policy_path"]
    policy_file.parent.mkdir()
    policy_file.write_text(json.dumps(controller._config_data(config)))
    git("add", ".github")
    git("commit", "-m", "Offline target policy")
    git("switch", "-c", "authority")
    # Only the target ref contains the enrollment; only authority HEAD contains the recipe material.
    git("rm", policy["policy_path"])

    def forbidden(*args, **kwargs):
        pytest.fail("offline recipe entered runtime, credential or grant path")

    for name in ("initiative_managed_service", "_forgejo_systemd_scope", "github_environment", "integration_native_client"):
        monkeypatch.setattr(module, name, forbidden)
    document = {**recipe_input[0], "schema_version": 1, "github_account": "pilot"}
    item = document["slices"].pop("slice-a")
    document["slices"]["first"] = item
    material = manifest()
    for repository in (material["coordinator_repository"], material["contexts"][0]["repository"]):
        repository["repository"] = config.enrollment.repository
    manifest_file = tmp_path / document["manifest_path"]
    manifest_file.parent.mkdir(parents=True)
    manifest_file.write_text(json.dumps(material))
    plan_file = tmp_path / item["plan_path"]
    plan_file.write_text(json.dumps({"profile": "docs/profile.md"}))
    item["plan_digest"] = hashlib.sha256(plan_file.read_bytes()).hexdigest()
    git("add", "docs")
    git("commit", "-m", "Committed initiative and plan")
    source = tmp_path / "draft.json"
    source.write_text(json.dumps(document))
    source.chmod(0o600)

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["dbsctrctl", "initiative-auto", *argv])
        status = module.main()
        streams = capsys.readouterr()
        return status, streams.out, streams.err

    return run, source, lifecycle.Custody(tmp_path / ".git"), config, policy


def test_author_and_preview_select_same_start_digest_and_identities(offline):
    run, source, custody, config, _ = offline
    status, output, _ = run("recipe-author", "--from", str(source))
    assert status == 0
    report = json.loads(output)
    assert run("recipe-preview") == (0, output, "")
    recipe = initiative_service.read_recipe(custody)
    assert report["recipe_digest"] == recipe.digest
    assert report["authority_commit"] == subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=source.parent, text=True).strip()
    assert report["policy_blob"] == subprocess.check_output(
        ["git", "rev-parse", "main:.github/dbsctr-integration.json"], cwd=source.parent, text=True).strip()
    assert (report["repository"], report["target_ref"], report["github_account"]) == ("example/repo", "refs/heads/main", "pilot")
    assert report["requester_ids"] == report["mutator_user_ids"] == [5]
    assert report["root_oid"] == config.enrollment.root_oid
    assert report["repository_policy_digest"] == config.enrollment.policy_digest
    assert report["ci_plan_digest"] == config.check_plan.digest
    assert report["producers"][0]["context"] == config.check_plan.producers[0].binding.context
    assert (report["writer_agent"], report["writer_digest"], report["controller_digest"]) == ("build", "4" * 64, "3" * 64)
    assert list(custody.directory.iterdir()) == [custody.directory / "initiative-runtime.json"]
    source.write_text(source.read_text().replace("pilot", "other"))
    assert run("recipe-author", "--from", str(source))[0] == 1
    assert initiative_service.read_recipe(custody).digest == recipe.digest
    (custody.directory / "initiative-runtime.json").chmod(0o644)
    assert run("recipe-preview")[0] == 1


@pytest.mark.parametrize("failure", ["public", "duplicate", "credential", "policy", "fetch", "push",
                                     "missing-manifest", "dirty-manifest", "dirty-plan", "plan-digest", "slice-context"])
def test_invalid_author_creates_no_runtime_and_discloses_no_input(offline, failure):
    run, source, custody, _, policy = offline
    if failure == "public":
        source.chmod(0o644)
    elif failure == "duplicate":
        source.write_text('{"github_account":"secret-canary",' + source.read_text()[1:])
    elif failure == "credential":
        source.write_text(json.dumps({**json.loads(source.read_text()), "token": "secret-canary"}))
    elif failure == "policy":
        policy["policy_digest"] = "0" * 64
    elif failure in {"fetch", "push"}:
        key = "remote.origin.url" if failure == "fetch" else "remote.origin.pushurl"
        subprocess.run(["git", "config", key, "https://github.com/example/other.git"],
                       cwd=source.parent, check=True)
    else:
        draft = json.loads(source.read_text())
        item = draft["slices"]["first"]
        if failure == "missing-manifest":
            draft["manifest_path"] = "docs/initiatives/missing/MANIFEST.json"
        elif failure == "dirty-manifest":
            (source.parent / draft["manifest_path"]).write_text("{}")
        elif failure == "dirty-plan":
            (source.parent / item["plan_path"]).write_text("{}")
        elif failure == "plan-digest":
            item["plan_digest"] = "0" * 64
        else:
            item["context"] = "other"
        source.write_text(json.dumps(draft))
    status, out, err = run("recipe-author", "--from", str(source))
    assert status == 1 and not out and "offline GitHub recipe" in err and "secret-canary" not in err
    assert not custody.directory.exists()
