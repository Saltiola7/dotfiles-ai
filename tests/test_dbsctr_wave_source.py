"""Offline wave custody using real Git and fixture-only registration authority."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
from threading import Barrier
from types import SimpleNamespace

import pytest

from test_dbsctr_forgejo_completion import evidence
from test_initiative_local_launch import launch


@pytest.fixture(params=["main", "master"])
def member(launch, request, monkeypatch, capsys):
    core, fixture, args = launch
    authority, root = fixture.repo, fixture.native_task
    target = request.param
    url = "https://github.com/example/test.git"
    base = core.git(root, "rev-parse", "HEAD").stdout.strip()
    core.git(root, "remote", "set-url", "origin", url)
    core.git(root, "update-ref", f"refs/remotes/origin/{target}", base)
    core.git(root, "branch", "--set-upstream-to", f"origin/{target}")
    monkeypatch.setattr(core, "fetch_github_branch", lambda *_: None)
    args.base_branch = target
    manifest_path = authority / args.initiative_manifest
    manifest = json.loads(manifest_path.read_text())
    wave_path = str(Path(args.initiative_manifest).with_name("WAVE.json"))
    plan_path = str(Path(args.initiative_manifest).with_name("MEMBER.json"))
    wave = {
        "schema_version": 1, "wave_id": "wave-1",
        "repository": {"provider": "github", "origin": "https://github.com", "repository": "example/test"},
        "target_ref": f"refs/heads/{target}",
        "members": [{"slice": "slice-a", "context": "test",
                     "paths": ["tracked.txt", "docs/specs/test/CHANGELOG.md"],
                     "resources": [], "prerequisites": []}],
    }
    (authority / wave_path).write_text(json.dumps(wave))
    plan_bytes = Path(args.plan).read_bytes()
    (authority / plan_path).write_bytes(plan_bytes)
    selected = next(item for item in manifest["slices"] if item["id"] == "slice-a")
    selected["artifacts"].extend([wave_path, plan_path, "docs/specs/test/BACKLOG.md"])
    manifest_path.write_text(json.dumps(manifest))
    core.git(authority, "add", args.initiative_manifest, wave_path, plan_path)
    core.git(authority, "commit", "-m", "fixture wave authority")
    receipt = core.initiative_receipt(manifest_path, "slice-a", authority)
    args.initiative_digest = receipt["manifest_digest"]
    args.preflight = True
    core.command_begin(args)
    args.expected_launch_digest = json.loads(capsys.readouterr().out)["launch_digest"]
    args.preflight = False
    core.command_begin(args)
    capsys.readouterr()
    path = core.cycle_dir(root) / "cycles/local-1.json"
    record = json.loads(path.read_bytes())
    (root / "tracked.txt").write_text("reviewed local change\n")
    changelog = "docs/specs/test/CHANGELOG.md"
    (root / changelog).write_text("Reviewed local change.\n")
    fixture_cycle = SimpleNamespace(core=core)
    paths = ["tracked.txt", changelog]
    evidence(fixture_cycle, "domain", paths=paths)
    core.command_gate_commit(core.parser().parse_args([
        "gate-commit", "--message", "fixture source", "--gates", "domain", "--paths", *paths,
    ]))
    for artifact in ("README", "BACKLOG", "CHANGELOG"):
        core.command_review(core.parser().parse_args([
            "review-artifact", artifact, "--reason", "fixture review", "--result",
            *({"CHANGELOG": ["changed", "--path", changelog]}.get(artifact, ["unchanged"])),
        ]))
    for gate in core.GATES:
        if gate != "domain" and record["gates"][gate]["applicability"] == "required":
            evidence(fixture_cycle, gate)
    capsys.readouterr()
    record = json.loads(path.read_bytes())
    record.pop("historical_runtime", None)
    record.update(schema_version=7, delivery_intent="local", wave={
        "path": wave_path, "digest": core.continuation_digest(wave), "position": 0,
        "plan_path": plan_path, "plan_digest": hashlib.sha256(plan_bytes).hexdigest(),
        "policy_generation": "fixture-generation", "prerequisites": [],
    })
    record["delivery"]["mode"] = "wave_source"
    record["delivery"]["lock_id"] = core.delivery_lock_id(
        url, f"origin/{target}")
    core.private_json(path, record)
    head = core.git(root, "rev-parse", "HEAD").stdout.strip()
    pointer = core.resolved_active_path(root, bindings=False)

    def forbid(*_args, **_kwargs):
        pytest.fail("offline source custody called provider or credential boundary")

    for name in ("fetch_github_branch", "github_environment", "github_remote_head",
                 "push_github_branch", "deliver_draft_pr"):
        monkeypatch.setattr(core, name, forbid)
    return SimpleNamespace(core=core, root=root, path=path, record=record, base=base,
                           head=head, target=target, pointer=pointer)


def test_unpublished_source_has_distinct_offline_custody(member):
    core, root, record = member.core, member.root, member.record
    with pytest.raises(RuntimeError, match="not one completed DBSCTR draft-PR"):
        core.completed_source(root, record["worktree"]["branch"], member.head)
    approval = core.wave_source_binding(root, record)
    review = core.wave_source_review(record, member.head)
    result = core.seal_wave_source(root, "local-1", approval, review)
    assert result["head"] == member.head
    assert result["recorded_commits"] == [entry["id"] for entry in record["commits"]]
    assert core.git(root, "rev-parse", result["retention_ref"]).stdout.strip() == member.head
    assert core.git(root, "rev-parse", f"origin/{member.target}").stdout.strip() == member.base
    assert not member.pointer.exists()
    assert json.loads(member.path.read_bytes())["state"] == "source_ready"
    assert core.inspect_wave_source(root, "local-1", approval, review, member.head) == result
    assert core.seal_wave_source(root, "local-1", approval, review) == result
    with pytest.raises(RuntimeError, match="not one completed DBSCTR draft-PR"):
        core.completed_source(root, record["worktree"]["branch"], member.head)
    assert not core.workspace_remove_check(root)["eligible"]


@pytest.mark.parametrize("checkpoint", ["intent", "pin", "record"])
def test_interrupted_seal_resumes_same_intent(member, monkeypatch, checkpoint):
    core, root = member.core, member.root
    approval = core.wave_source_binding(root, member.record)
    review = core.wave_source_review(member.record, member.head)
    before = member.path.read_bytes()
    pointer_before = member.pointer.read_bytes()
    intent = core.cycle_dir(root) / "wave-source-intents" / member.path.name
    original_write, original_git = core.private_json, core.git

    def write(path, value, **kwargs):
        original_write(path, value, **kwargs)
        if (checkpoint == "intent" and path == intent) or (checkpoint == "record" and path == member.path):
            raise InterruptedError("fixture interruption")

    def git(target, *args, **kwargs):
        result = original_git(target, *args, **kwargs)
        if checkpoint == "pin" and "update-ref" in args:
            raise InterruptedError("fixture interruption")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(core, "private_json", write)
        patch.setattr(core, "git", git)
        with pytest.raises(InterruptedError):
            core.seal_wave_source(root, "local-1", approval, review)
    assert (member.path.read_bytes() == before) == (checkpoint != "record")
    assert member.pointer.read_bytes() == pointer_before
    with pytest.raises(RuntimeError, match="no durable result|pointer release is pending"):
        core.inspect_wave_source(root, "local-1", approval, review, member.head)
    pending = intent.read_bytes()
    if checkpoint != "intent":
        core.git(root, "pack-refs", "--all")
        core.git(root, "prune", "--expire=now")
    result = core.seal_wave_source(root, "local-1", approval, review)
    assert result == json.loads(pending)["result"]
    assert intent.read_bytes() == pending
    assert not member.pointer.exists()
    assert core.inspect_wave_source(root, "local-1", approval, review, member.head) == result


@pytest.mark.parametrize("drift", ["evidence", "extra_commit", "duplicate", "unreadable", "pin", "pointer", "foreign", "missing"])
def test_invalid_source_leaves_owned_state_untouched(member, drift):
    core, root, record = member.core, member.root, member.record
    approval = core.wave_source_binding(root, record)
    review = core.wave_source_review(record, member.head)
    ref = "refs/dbsctr/wave-sources/local-1"
    if drift == "evidence":
        item = record["evidence"]["items"][record["gates"]["domain"]["evidence"]]
        item["authority"] = "different authority"
        core.private_json(member.path, record)
    elif drift == "extra_commit":
        core.git(root, "commit", "--allow-empty", "-m", "unrecorded")
        review = core.wave_source_review(record, core.git(root, "rev-parse", "HEAD").stdout.strip())
    elif drift == "duplicate":
        core.private_json(member.path.with_name("local-2.json"), {**record, "cycle_id": "local-2"})
    elif drift == "unreadable":
        member.path.with_name("unreadable.json").symlink_to(member.path)
    elif drift == "pin":
        core.git(root, "update-ref", ref, member.head)
    elif drift == "pointer":
        member.pointer.write_text("different-cycle\n")
    elif drift == "foreign":
        root = member.root.parent / "foreign"
        core.git(member.root, "clone", "--local", str(member.root), str(root))
        path = core.cycle_dir(root) / "cycles" / member.path.name
        core.private_json(path, record)
        pointer = core.active_path(root)
        pointer.parent.mkdir(parents=True)
        pointer.write_text("local-1\n")
    elif drift == "missing":
        member.path.rename(member.path.with_suffix(".held"))
    stored = member.path if drift != "missing" else member.path.with_suffix(".held")
    state = stored.read_bytes(), member.pointer.read_bytes()
    refs = core.git(root, "show-ref").stdout
    with pytest.raises(RuntimeError):
        core.seal_wave_source(root, "local-1", approval, review)
    assert state == (stored.read_bytes(), member.pointer.read_bytes())
    assert core.git(root, "show-ref").stdout == refs
    assert not (core.cycle_dir(root) / "wave-source-intents" / member.path.name).exists()


def test_same_tree_is_not_exact_source(member):
    core, root, record = member.core, member.root, member.record
    approval = core.wave_source_binding(root, record)
    review = core.wave_source_review(record, member.head)
    result = core.seal_wave_source(root, "local-1", approval, review)
    previous = core.git(root, "rev-parse", "HEAD^").stdout.strip()
    substitute = core.git(root, "commit-tree", result["tree"], "-p", previous, "-m", "replacement").stdout.strip()
    core.git(root, "update-ref", "refs/heads/" + record["worktree"]["branch"], substitute, member.head)
    core.git(root, "reflog", "expire", "--expire=now", "--all")
    core.git(root, "prune", "--expire=now")
    assert core.git(root, "cat-file", "-t", member.head).stdout.strip() == "commit"
    with pytest.raises(RuntimeError):
        core.inspect_wave_source(root, "local-1", approval, review, substitute)
    assert core.git(root, "rev-parse", result["retention_ref"]).stdout.strip() == member.head


def test_retained_result_requires_the_original_seal_intent(member):
    core, root, record = member.core, member.root, member.record
    approval = core.wave_source_binding(root, record)
    review = core.wave_source_review(record, member.head)
    result = core.seal_wave_source(root, "local-1", approval, review)
    edited = json.loads(member.path.read_bytes())
    edited["wave_source"]["sealed_at"] = "2026-01-01T00:00:00Z"
    core.private_json(member.path, edited)
    before = member.path.read_bytes()
    with pytest.raises(RuntimeError, match="durable wave source result changed"):
        core.inspect_wave_source(root, "local-1", approval, review, member.head)
    assert member.path.read_bytes() == before
    assert core.git(root, "rev-parse", result["retention_ref"]).stdout.strip() == member.head


def test_concurrent_sealers_pin_only_once(member, monkeypatch):
    core, root, record = member.core, member.root, member.record
    approval = core.wave_source_binding(root, record)
    review = core.wave_source_review(record, member.head)
    start = Barrier(2)
    git, pin_writes = core.git, []

    def count(target, *args, **kwargs):
        if "update-ref" in args:
            pin_writes.append(args)
        return git(target, *args, **kwargs)

    def seal():
        start.wait(timeout=10)
        try:
            return core.seal_wave_source(root, "local-1", approval, review)
        except RuntimeError as error:
            if str(error) != "cycle evidence is busy":
                raise
            return None

    monkeypatch.setattr(core, "git", count)
    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(seal) for _ in range(2)]
        first, second = (attempt.result(timeout=30) for attempt in attempts)
    result = core.seal_wave_source(root, "local-1", approval, review)
    assert result in (first, second)
    assert all(attempt is None or attempt == result for attempt in (first, second))
    assert len(pin_writes) == 1


def test_ordinary_commands_and_older_reader_refuse_wave_mutation(member, monkeypatch, tmp_path, capsys):
    core, root = member.core, member.root
    before = member.path.read_bytes(), member.pointer.read_bytes()
    for args in [("final-push",), ("reconcile-target", "--mode", "preview", "--json"), ("complete-local",),
                 ("set-gate", "domain", "--result", "pending")]:
        monkeypatch.setattr(sys, "argv", ["dbsctrctl", *args])
        assert core.main() != 0
        assert "wave source" in capsys.readouterr().err or args == ("complete-local",)
    assert before == (member.path.read_bytes(), member.pointer.read_bytes())
    old = tmp_path / "older-reader"
    source = Path(core.__file__).read_text()
    prior_guard = "schema_version not in (1, 2, 3, 4, 5, 6)"
    current_guard = prior_guard.replace("5, 6)", "5, 6, 7)")
    assert source.count(current_guard) == 1
    old.write_text(source.replace(current_guard, prior_guard))
    run = subprocess.run([sys.executable, str(old), "status", "--json"], cwd=root, capture_output=True, text=True)
    assert run.returncode != 0
    assert "unsupported Cycle Record schema" in run.stderr


def test_committed_plan_with_forward_prerequisite_is_refused(member):
    core, root, record = member.core, member.root, member.record
    authority = core.primary_worktree(root)
    binding = record["wave"]
    path = authority / binding["path"]
    wave = json.loads(path.read_bytes())
    wave["members"][0]["prerequisites"] = ["slice-a"]
    path.write_text(json.dumps(wave))
    core.git(authority, "add", binding["path"])
    core.git(authority, "commit", "-m", "invalid wave ordering")
    manifest = record["initiative"]["manifest_path"]
    record["initiative"] = {**core.initiative_receipt(authority / manifest, "slice-a", authority),
                            "manifest_path": manifest}
    binding["digest"] = core.continuation_digest(wave)
    with core.local_completion_git_context(), pytest.raises(RuntimeError, match="prerequisites or write sets conflict"):
        core.wave_source_plan(root, record)
