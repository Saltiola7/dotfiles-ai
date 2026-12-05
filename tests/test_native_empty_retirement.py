"""Record-only retirement through the public CLI in disposable linked checkouts."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from test_dbsctrctl import SCRIPT, isolated_env, run
from test_managed_dvc import WRAPPER, provision_native_runtime
from test_native_workspace_records import core
from test_worktrunk_registration import fixture, git, task

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux native retirement")
SELECTION = ("cycle-retire", "--cycle-id", "cycle-1", "--disposition", "empty",
             "--reason", "Unused registration", "--json")


@pytest.fixture
def empty(fixture, request):
    primary = fixture.repo
    (primary / ".gitignore").write_text(".dbsctr/\nignored/\n")
    git(primary, "add", ".gitignore")
    git(primary, "commit", "-m", "Ignore registration bootstrap material")
    git(primary, "init", "--bare", str(primary.parent / "remote.git"))
    git(primary, "remote", "add", "origin", str(primary.parent / "remote.git"))
    git(primary, "push", "origin", "HEAD:refs/heads/base")
    root = task(fixture)
    git(root, "branch", "--set-upstream-to", "origin/base")
    plan = root / ".dbsctr/plans/registration.json"
    plan.parent.mkdir(parents=True)
    raw = fixture.plan_path().read_bytes()
    draft = getattr(request, "param", None) == "draft"
    if draft:
        raw = json.dumps({**json.loads(raw), "completion": {"schema_version": 1, "contract": "verified_merge"}}).encode()
    plan.write_bytes(raw)
    plan.chmod(0o600)
    args = ("--context", "test", "--risk", "routine", "--delivery-intent", "draft_pr" if draft else "local",
            "--base-branch", "base" if draft else "protected", "--plan", str(plan))
    if draft:
        args += ("--github-account", "example", "--github-repository", "example/test")
    # The draft fixture uses the public prepared-checkout writer with a local bare transport.
    run(root, "start" if draft else "begin", "--cycle-id", "cycle-1", *args)
    path = fixture.record_path()
    original = path.read_bytes()
    pointer = fixture.git_common / "dbsctr/worktrees" / json.loads(original)["worktree"]["id"] / "active"
    return SimpleNamespace(root=root, primary=primary, path=path, original=original, pointer=pointer,
                           common=fixture.git_common, plan=plan, args=args,
                           index=Path(git(root, "rev-parse", "--absolute-git-dir").strip()) / "index")


def preview(case, **options):
    return json.loads(run(case.root, *SELECTION, "--preview", **options).stdout)


def apply(case, digest, **options):
    return json.loads(run(case.root, *SELECTION, "--expected-state", digest, "--approval",
                          "agent-confirmed", **options).stdout)


def test_public_retirement_preserves_checkout_and_releases_only_its_pointer(empty):
    before = (git(empty.root, "worktree", "list", "--porcelain"), empty.index.read_bytes(),
              empty.plan.read_bytes(), empty.pointer.read_bytes())
    report = preview(empty)
    assert set(report) == {"schema_version", "cycle_id", "status", "state_digest", "reasons", "next_action"}
    assert report["status"] == "preview" and len(report["state_digest"]) == 64
    assert preview(empty) == report
    assert empty.path.read_bytes() == empty.original and empty.pointer.read_bytes() == before[3]
    assert apply(empty, report["state_digest"])["status"] == "retired"
    retired = json.loads(empty.path.read_bytes())
    meta = retired.pop("retirement")
    assert meta["worktree_removed"] is False and meta["pointer_status"] == "cleared"
    assert meta["writers_quiescent_asserted"] is True and meta["approval_method"] == "agent_confirmed"
    assert (empty.common / meta["record_backup"]).read_bytes() == empty.original
    assert retired.pop("retired_at") == meta["confirmed_at"] and retired.pop("state") == "retired"
    original = json.loads(empty.original)
    original.pop("state")
    assert retired == original and not empty.pointer.exists()
    assert (git(empty.root, "worktree", "list", "--porcelain"), empty.index.read_bytes(),
            empty.plan.read_bytes()) == before[:3]
    status = json.loads(run(empty.primary, "status", "--cycle-id", "cycle-1", "--json").stdout)
    assert status["retirement"]["status"] == "retired" and status["completed_at"] is None
    inventory = json.loads(run(empty.primary, "worktree-list", "--metadata-only", "--json").stdout)
    stored = json.loads((empty.common / "dbsctr/inventory" / (inventory["report_id"] + ".json")).read_bytes())
    member = next(row for row in stored["items"] if row["path"] == str(empty.root))
    assert member["membership"] == "registered" and member["disposition"].startswith("retained_")
    assert member["cycles"]["records"] == [{"id": "cycle-1", "state": "retired"}]
    final = empty.path.read_bytes()
    assert apply(empty, report["state_digest"])["status"] == "already_retired"
    assert empty.path.read_bytes() == final
    denied = json.loads(run(empty.root, "workspace-remove-check", "--json", ok=False).stdout)
    assert not denied["eligible"] and "retained_empty_registration" in denied["reasons"]
    run(empty.root, "begin", "--cycle-id", "cycle-2", *empty.args)
    successor = empty.pointer.read_bytes()
    assert successor.strip() == b"cycle-2"
    assert apply(empty, report["state_digest"], ok=False)["status"] == "recovery_required"
    assert empty.pointer.read_bytes() == successor and empty.path.read_bytes() == final


@pytest.mark.parametrize("change", ["tracked", "untracked", "ignored", "skip", "plan", "alias",
                                     "index", "evidence", "pointer", "baseline", "lock", "target_lock",
                                     "private_evidence", "operation", "plan_extra", "hardlink", "returned_to_base"])
def test_drift_after_preview_blocks_without_changing_work(empty, change):
    digest = preview(empty)["state_digest"]
    if change == "tracked":
        (empty.root / "tracked.txt").write_text("user work\n")
    elif change == "untracked":
        (empty.root / "untracked").touch()
    elif change == "ignored":
        (empty.root / "ignored").mkdir()
        (empty.root / "ignored/private").touch()
    elif change == "skip":
        git(empty.root, "update-index", "--skip-worktree", "tracked.txt")
    elif change == "plan":
        empty.plan.write_bytes(empty.plan.read_bytes() + b"\n")
    elif change == "alias":
        copy = empty.root.parent / "plan-copy"
        empty.plan.rename(copy)
        empty.plan.symlink_to(copy)
    elif change == "hardlink":
        os.link(empty.plan, empty.root.parent / "another-owned-name")
    elif change == "plan_extra":
        empty.plan.write_text(json.dumps({**json.loads(empty.plan.read_bytes()), "unexpected": 0}))
    elif change == "operation":
        (empty.index.parent / "MERGE_HEAD").write_text(git(empty.root, "rev-parse", "HEAD"))
    elif change == "private_evidence":
        (empty.common / "dbsctr/evidence/cycle-1/other-evidence").write_bytes(b"retain")
    elif change == "index":
        (empty.root / "tracked.txt").write_text("index only\n")
        git(empty.root, "add", "tracked.txt")
        (empty.root / "tracked.txt").write_text("base\n")
    elif change == "evidence":
        run(empty.root, "review-artifact", "README", "--result", "unchanged", "--reason", "Reviewed")
    elif change == "pointer":
        empty.pointer.write_text("different\n")
    elif change == "baseline":
        git(empty.root, "commit", "--allow-empty", "-m", "New task commit")
    elif change == "returned_to_base":
        old = git(empty.root, "rev-parse", "HEAD").strip()
        git(empty.root, "commit", "--allow-empty", "-m", "Earlier cycle work")
        git(empty.root, "reset", "--keep", old)
    elif change in {"lock", "target_lock"}:
        name = (json.loads(empty.original)["delivery"]["lock_id"] if change == "target_lock"
                else "evidence-local-mutation-cycle-1")
        lock = empty.common / "dbsctr/locks" / (name + ".lock")
        with lock.open("a+") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            assert apply(empty, digest, ok=False)["status"] == "blocked"
        assert empty.path.read_bytes() == empty.original
        return
    record, pointer, index = empty.path.read_bytes(), empty.pointer.read_bytes(), empty.index.read_bytes()
    assert apply(empty, digest, ok=False)["status"] == "blocked"
    assert (empty.path.read_bytes(), empty.pointer.read_bytes(), empty.index.read_bytes()) == (record, pointer, index)


def test_wrong_checkout_confirm_and_noninteractive_input_grant_no_retirement(empty):
    digest = preview(empty)["state_digest"]
    for root, extra in ((empty.primary, ("--preview",)), (empty.root, ("--confirm", "cycle-1")),
                        (empty.root, ("--expected-state", digest))):
        run(root, *SELECTION, *extra, ok=False)
        assert empty.path.read_bytes() == empty.original and empty.pointer.is_file()


def test_unbound_writer_cannot_adopt_a_registration_created_after_dispatch(empty, core):
    args = core.parser().parse_args(["final-push"])
    with core.local_cli_mutation_guard(args, None):
        with pytest.raises(RuntimeError, match="after mutation selection"):
            core.load(empty.root)
    assert empty.path.read_bytes() == empty.original


def test_plain_writer_waits_for_prepared_lineage_recovery(empty, core):
    plan = core.lineage_location(empty.root, "cycle-1", "a" * 64, "plan.json")
    core.lineage_write_once(empty.root, plan, b"{}\n")
    review = ("review-artifact", "README", "--result", "unchanged", "--reason", "Reviewed")
    run(empty.root, *review)  # A preview alone has not started recovery.
    before = empty.path.read_bytes()
    core.lineage_write_once(empty.root, plan.with_name("before.json"), before)
    blocked = run(empty.root, *review, ok=False)
    assert "prepared lineage recovery requires reconciliation" in blocked.stderr
    assert empty.path.read_bytes() == before and empty.pointer.read_bytes() == b"cycle-1\n"


@pytest.mark.parametrize("empty", ["draft"], indirect=True)
def test_verified_merge_birth_contract_is_not_delivery(empty):
    commit_selection = json.loads(empty.original)["completion_contract"]
    assert commit_selection == {"schema_version": 1, "contract": "verified_merge"}
    assert apply(empty, preview(empty)["state_digest"])["status"] == "retired"
    final = json.loads(empty.path.read_bytes())
    assert final["completion_contract"] == commit_selection
    assert not {"merge_completion", "publication", "completed_at"}.intersection(final)


def test_live_old_writer_blocks_preflight_without_touching_it(empty, tmp_path):
    old = tmp_path / "dbsctrctl"
    old.write_text("import sys,time\nprint('ready', flush=True)\ntime.sleep(30)\n")
    with subprocess.Popen([sys.executable, str(old), "gate-commit"], cwd=empty.root,
                          stdout=subprocess.PIPE, text=True) as process:
        try:
            assert process.stdout.readline().strip() == "ready"
            assert preview(empty, ok=False)["reasons"] == ["cycle_writer_active"]
            assert process.poll() is None and empty.path.read_bytes() == empty.original
        finally:
            process.terminate()  # Only the fixture owns this process.


@pytest.mark.parametrize("before", ["gate", "published", "state", "adopted", "legacy", "enrollment", "shared"])
def test_only_one_plain_pristine_registration_is_admitted(empty, before):
    record = json.loads(empty.original)
    if before == "gate":
        record["gates"]["domain"]["result"] = "failed"
    elif before == "published":
        record["delivery"]["published_feature_head"] = record["git"]["head"]
    elif before == "state":
        record["state"] = "finalizing"
    elif before == "adopted":
        record["execution"]["origin"] = "adopted"
    elif before == "legacy":
        record.pop("execution")
    elif before == "enrollment":
        birth = empty.common / "dbsctr/integration/links/birth/cycle-1.json"
        birth.parent.mkdir(parents=True)
        birth.write_text("{}")
    else:
        empty.path.with_name("other.json").write_text(json.dumps({**record, "cycle_id": "other"}))
    empty.path.write_text(json.dumps(record))
    saved = empty.path.read_bytes()
    assert preview(empty, ok=False)["status"] == "blocked"
    assert empty.path.read_bytes() == saved and empty.pointer.read_text().strip() == "cycle-1"


@pytest.mark.parametrize("boundary", ["preimage", "replace", "unlink", "release_receipt"])
def test_interruption_replays_original_consent_only(empty, core, monkeypatch, boundary):
    digest = preview(empty)["state_digest"]
    args = core.parser().parse_args([*SELECTION, "--expected-state", digest, "--approval", "agent-confirmed"])
    monkeypatch.chdir(empty.root)
    # Stop after a real durable effect; the next invocation uses public dispatch.
    with monkeypatch.context() as fault:
        write_once, replace, sync = core.amendment_write_once, core.private_json, core.fsync_directory

        def store(path_root, path, raw):
            write_once(path_root, path, raw)
            if (boundary, path.name) in {("preimage", "before.json"), ("release_receipt", "pointer.json")}:
                raise KeyboardInterrupt

        def save(path, value, **kw):
            replace(path, value, **kw)
            if boundary == "replace" and path == empty.path:
                raise KeyboardInterrupt

        def fsync(path):
            sync(path)
            if boundary == "unlink" and path == empty.pointer.parent:
                raise KeyboardInterrupt

        fault.setattr(core, "amendment_write_once", store)
        fault.setattr(core, "private_json", save)
        fault.setattr(core, "fsync_directory", fsync)
        with pytest.raises(KeyboardInterrupt):
            core.command_cycle_retire(args)
    assert empty.pointer.exists() == (boundary in {"preimage", "replace"})
    record = json.loads(empty.path.read_bytes())
    if boundary == "preimage":
        assert empty.path.read_bytes() == empty.original
    else:
        assert record["state"] == "retired" and record["retirement"]["pointer_status"] == "pending"
        failed = run(empty.root, "begin", "--cycle-id", "cycle-2", *empty.args, ok=False)
        assert failed.stderr and not empty.path.with_name("cycle-2.json").exists()
    assert apply(empty, digest)["status"] in {"retired", "already_retired"}
    assert not empty.pointer.exists()
    terminal = json.loads(empty.path.read_bytes())
    assert terminal["retirement"]["pointer_status"] == ("absent" if boundary == "unlink" else "cleared")
    assert (empty.common / terminal["retirement"]["record_backup"]).read_bytes() == empty.original


@pytest.mark.parametrize("change", ["backup", "reason", "timestamp", "outcome", "proof", "release"])
def test_terminal_drift_does_not_issue_a_second_retirement(empty, change):
    digest = preview(empty)["state_digest"]
    apply(empty, digest)
    record = json.loads(empty.path.read_bytes())
    meta = record["retirement"]
    preimage = empty.common / meta["record_backup"]
    if change == "backup":
        preimage.write_bytes(preimage.read_bytes() + b"\n")
    elif change == "proof":
        preimage.with_name("approval.json").unlink()
    elif change == "release":
        preimage.with_name("pointer.json").unlink()
    else:
        if change == "outcome":
            record["gates"]["domain"]["result"] = "failed"
        else:
            meta["reason" if change == "reason" else "confirmed_at"] = "modified"
        empty.path.write_text(json.dumps(record))
    before = empty.path.read_bytes()
    assert apply(empty, digest, ok=False)["status"] == "blocked"
    assert empty.path.read_bytes() == before and not empty.pointer.exists()


def test_status_and_completed_population_are_independent_of_live_checkout(empty, core):
    digest = preview(empty)["state_digest"]
    apply(empty, digest)
    original = empty.path.read_bytes()
    # Park only a disposable fixture to simulate an independently unavailable checkout.
    empty.root.rename(empty.root.with_name("parked-fixture"))
    status = json.loads(run(empty.primary, "status", "--cycle-id", "cycle-1", "--json").stdout)
    assert status["retirement"]["status"] == "retired" and status["completed_at"] is None
    assert core.completed_cycle_records(empty.primary) == [] and empty.path.read_bytes() == original


def test_gate_writer_and_reassignment_cannot_cross_retirement(empty, core, monkeypatch):
    digest = preview(empty)["state_digest"]
    monkeypatch.chdir(empty.root)
    native = core.private_json

    def between_record_and_pointer(path, value, **opts):
        native(path, value, **opts)
        if path == empty.path and value["retirement"]["pointer_status"] == "pending":
            # A cooperating gate writer cannot touch the retiring record under this lock.
            result = run(empty.root, "review-artifact", "README", "--result", "unchanged",
                         "--reason", "concurrent writer", ok=False)
            assert "busy" in result.stderr
            # An out-of-band replacement must never be unlinked, even with identical contents.
            replacement = empty.pointer.with_suffix(".new")
            replacement.write_bytes(empty.pointer.read_bytes())
            replacement.chmod(0o600)
            os.replace(replacement, empty.pointer)

    monkeypatch.setattr(core, "private_json", between_record_and_pointer)
    args = core.parser().parse_args([*SELECTION, "--expected-state", digest, "--approval", "agent-confirmed"])
    with pytest.raises(SystemExit) as refused:
        core.command_cycle_retire(args)
    assert refused.value.code == 75
    assert empty.pointer.is_file() and json.loads(empty.path.read_bytes())["retirement"]["pointer_status"] == "conflict"
    # Historical status preserves conflict. Neither replay nor finalization steals this pointer.
    assert apply(empty, digest, ok=False)["status"] == "recovery_required"
    run(empty.root, "final-push", ok=False)
    assert empty.pointer.is_file()


def test_native_code_only_dvc_retains_bootstrap_and_rejects_unique_bytes(fixture, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    provision_native_runtime(home)
    primary = fixture.repo
    env = {**isolated_env(), "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_CACHE_HOME": str(home / "cache"), "XDG_STATE_HOME": str(home / "state"),
           "XDG_DATA_HOME": str(home / "data"), "DVC_NO_ANALYTICS": "1"}
    def native(root, *argv):
        return subprocess.run([sys.executable, "-I", *map(str, argv)], cwd=root, env=env,
                              text=True, capture_output=True, check=True, timeout=60)

    native(primary, WRAPPER, "init")
    (primary / "payload").write_text("synthetic data\n")
    native(primary, WRAPPER, "add", "payload")
    git(primary, "add", ".")
    git(primary, "commit", "-m", "Declare a synthetic data file")
    git(primary, "init", "--bare", str(primary.parent / "remote.git"))
    git(primary, "remote", "add", "origin", str(primary.parent / "remote.git"))
    git(primary, "push", "origin", "HEAD:refs/heads/base")
    root = task(fixture)
    git(root, "branch", "--set-upstream-to", "origin/base")
    cache_root = tmp_path / "shared"
    cache_root.mkdir(mode=0o700)
    cache = cache_root / hashlib.sha256(os.fsencode(fixture.git_common.resolve())).hexdigest()
    # The installed policy validator is the synthetic boundary. The cache/config producer
    # and the three qualified DVC packages are real, and touch only the disposable repo.
    policy = home / "config/dotfiles-ai/workflow-policy.json"
    policy.parent.mkdir(parents=True)
    policy.write_text(json.dumps({"cache_root": str(cache_root), "repositories": []}))
    policy.chmod(0o600)
    validator = home / ".local/bin/workflow-policy"
    validator.parent.mkdir(parents=True)
    validator.write_text("#!/bin/sh\nprintf '%s\\n' '{\"status\":\"passed\"}'\n")
    validator.chmod(0o700)
    native(root, SCRIPT.with_name("executable_worktree-dvc-setup"), "--cache", cache)
    run(root, "begin", "--cycle-id", "cycle-1", "--context", "test", "--risk", "routine",
        "--delivery-intent", "local", "--base-branch", "protected", "--plan", str(fixture.plan_path()), env=env)
    case = SimpleNamespace(root=root)
    config = root / ".dvc/config.local"
    marker = root / ".dvc/tmp/btime"
    original = config.read_bytes()
    assert not (root / "payload").exists() and marker.read_bytes() == b""
    digest = preview(case, env=env)["state_digest"]
    config.write_bytes(original + b"# private operator note\n")
    assert apply(case, digest, env=env, ok=False)["status"] == "blocked"
    config.write_bytes(original)
    marker.write_bytes(b"unique")
    assert preview(case, env=env, ok=False)["status"] == "blocked"
    marker.write_bytes(b"")
    (root / "payload").touch()
    assert preview(case, env=env, ok=False)["status"] == "blocked"
    (root / "payload").unlink()
    digest = preview(case, env=env)["state_digest"]
    assert apply(case, digest, env=env)["status"] == "retired"
    assert config.read_bytes() == original and marker.read_bytes() == b"" and not (root / "payload").exists()
