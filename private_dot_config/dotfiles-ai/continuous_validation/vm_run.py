"""The VM-resident runner entrypoint (INT-096..099).

A transient user unit starts this module on the VM, for example:

    systemd-run --user --unit seo-ci-run-<request_id> \
        <python> -I -m continuous_validation.vm_run run --run-dir <run-dir>

The ``-I`` is required: the parent must run isolated so parent and adapter child provably
share one generation (``require_shared_generation`` refuses a non-isolated parent).

The run directory holds the operator-issued ``run-authorization.json``, the verified
``source.bundle`` with its ``source.commit`` object-id file, and the ``request.json``
whose enrollment names this run directory's paths. Nothing is fetched from the network,
no credentials are read, nothing is published, pushed or sent anywhere, and evidence
returns only by an explicit pull by the operator. The authorization is never extended:
removal or a digest change cancels the run with an exact stop and no new lane.

One persistent source repository lives at ``<run-root>/source-repo`` (the run root is
the parent of the per-request run directories): every run fetches its verified bundle
into it and adds only its own worktree, so the repository identity — and with it the
activation a host accepts — is stable across runs. ``exit.json`` is the single
terminal marker and is written on every end, including refusals before any worktree
exists; a terminal exit removes the run's worktree and branch and leaves the shared
repository in place.
"""
import hashlib
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from . import run_authorization, runner

AUTHORIZATION = "run-authorization.json"
BUNDLE = "source.bundle"
COMMIT = "source.commit"
REQUEST = "request.json"
REPOSITORY = "source-repo"  # persistent at the run root: one identity for every run
WORKTREE = "worktree"


def _fail(code):
    raise runner.ValidationError("vm_run_" + code)


def progress(run_dir, phase):
    """A durable heartbeat: the starting client reads progress, it never owns the run."""
    path = Path(run_dir) / "progress.jsonl"
    descriptor = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        line = runner.canonical({"at": runner.now(), "phase": phase, "pid": os.getpid()}) + b"\n"
        os.write(descriptor, line)
    finally:
        os.close(descriptor)


def stable_repository_id(run_root):
    """The identity a VM-resident activation binds: one persistent source repository.

    A linked worktree of ``<run-root>/source-repo`` reports exactly this value from
    ``runner.repository_id``, because its resolved git common directory is
    ``<run-root>/source-repo/.git``.
    """
    return hashlib.sha256(os.fsencode(str((Path(run_root) / REPOSITORY / ".git").resolve()))).hexdigest()


def ensure_repository(run_root):
    """Initialize the shared source repository once; the runner never removes it."""
    run_root = Path(run_root)
    repository = run_root / REPOSITORY
    if not repository.is_dir():
        runner.git(run_root, "init", "--quiet", "-b", "main", str(repository))
    return repository


def _bundle_heads(run_dir):
    try:
        lines = runner.git(run_dir, "bundle", "list-heads", str(run_dir / BUNDLE)).decode().splitlines()
    except runner.ValidationError:
        _fail("bundle_unreadable")
    return [line.split(None, 1) for line in lines if line.strip()]


def _bundle_ref(run_dir, snapshot_id):
    for identity, reference in _bundle_heads(run_dir):
        if identity == snapshot_id:
            return reference
    _fail("bundle_mismatch")


def verify_bundle(run_dir, snapshot_id):
    """The bundle's verified object identity must equal the authorized snapshot (INT-099b)."""
    if not any(identity == snapshot_id for identity, _ in _bundle_heads(run_dir)):
        _fail("bundle_mismatch")
    if (Path(run_dir) / COMMIT).read_text().strip() != snapshot_id:
        _fail("bundle_mismatch")
    return snapshot_id


def prepare_run(run_dir):
    """Authorize, verify the bundle, then create the snapshot worktree - in that order."""
    run_dir = Path(run_dir)
    authorization = run_authorization.load(run_dir / AUTHORIZATION)
    snapshot_id = verify_bundle(run_dir, authorization["snapshot_id"])
    request = runner.read_private(run_dir / REQUEST)
    enrollment_path = Path(request["enrollment"])
    enrollment = runner.read_private(enrollment_path)
    carrier = enrollment.get("adapter_config", {}).get("remote_engine", {})
    if carrier.get("owner_kind") != "vm-local-v1":
        _fail("owner_kind_required")
    if Path(carrier["run_authorization"]).resolve() != (run_dir / AUTHORIZATION).resolve():
        _fail("authorization_binding")
    if (authorization["cycle_id"] != enrollment["cycle_id"]
            or authorization["enrollment_digest"] != runner.digest(enrollment)
            or authorization["request_id"] != request.get("request_id")
            or authorization["snapshot_id"] != enrollment["base"]
            or run_authorization.expired(authorization)):
        _fail("authorization_binding")
    worktree = run_dir / WORKTREE
    if worktree.exists():
        _fail("already_prepared")
    repository = ensure_repository(run_dir.parent)
    branch = "cv-run-" + runner.identifier(request["request_id"])
    try:
        # The bundle is fetched by its advertised reference; the exact identity was verified above.
        runner.git(repository, "fetch", "--quiet", str(run_dir / BUNDLE), _bundle_ref(run_dir, snapshot_id))
        if runner.git(repository, "rev-parse", "FETCH_HEAD").decode().strip() != snapshot_id:
            _fail("bundle_mismatch")
        runner.git(repository, "worktree", "add", "--quiet", "-b", branch, str(worktree), snapshot_id)
    except runner.ValidationError:
        _fail("bundle_unusable")
    if runner.git(worktree, "rev-parse", "HEAD").decode().strip() != snapshot_id:
        _fail("bundle_mismatch")
    return {"request": request, "enrollment": enrollment, "worktree": worktree,
            "repository": repository, "branch": branch}


def cleanup_run(prepared):
    """Terminal exit: this run's worktree and branch go; the shared repository stays."""
    outcomes = []
    for operation in (("worktree", "remove", "--force", str(prepared["worktree"])),
                      ("branch", "-D", prepared["branch"])):
        try:
            runner.git(prepared["repository"], *operation)
            outcomes.append(True)
        except runner.ValidationError:
            outcomes.append(False)
    return outcomes


@contextmanager
def target_lock(run_root, target):
    """Exactly one run per target at a time (INT-098); the lock spans runs, like the repository."""
    run_root = Path(run_root)
    run_root.mkdir(parents=True, exist_ok=True)
    path = run_root / ("target-" + hashlib.sha256(target.encode()).hexdigest() + ".lock")
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        _fail("target_busy")
    try:
        os.write(descriptor, runner.canonical({"pid": os.getpid(), "at": runner.now()}))
        yield
    finally:
        os.close(descriptor)
        path.unlink(missing_ok=True)


def execute(run_dir, prepared):
    enrollment = prepared["enrollment"]
    progress(run_dir, "executing")
    with target_lock(run_dir.parent, enrollment["repository_id"] + ":" + enrollment["cycle_id"]):
        return runner.run_request(prepared["request"])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    run_dir = None
    if len(argv) == 3 and argv[0] == "run" and argv[1] == "--run-dir":
        run_dir = Path(argv[2])
    record = {"schema_version": 1, "pid": os.getpid(), "started_unix": time.time()}
    prepared = None
    code = 2
    try:
        if run_dir is None:
            _fail("arguments_invalid")
        run_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(run_dir, 0o700)  # the run's private directory (INT-098), whatever created it
        request = runner.read_private(run_dir / REQUEST)
        record["request_id"] = request.get("request_id")
        progress(run_dir, "preparing")
        prepared = prepare_run(run_dir)
        result = execute(run_dir, prepared)
        record.update(outcome="completed", result=result, finished_unix=time.time())
        progress(run_dir, "finished")
        code = 0 if result.get("status") in {"passed", "not_selected", "disabled"} else (
            1 if result.get("status") == "failed" else 2)
    except (runner.ValidationError, runner.Interrupted, runner.UncertainTermination, OSError, ValueError) as error:
        # exit.json is the single terminal marker: every end is recorded, never only stdout.
        record.update(outcome="failed", finished_unix=time.time(),
                      error_code=str(error) if isinstance(error, (runner.ValidationError, runner.Interrupted,
                                                                  runner.UncertainTermination))
                      else "input_unavailable")
        code = 2
    if prepared is not None:
        record["worktree_removed"], record["branch_removed"] = cleanup_run(prepared)
    if run_dir is not None:
        runner.write_private(run_dir / "exit.json", record)
    print(json.dumps({"schema_version": 1, "request_id": record.get("request_id"),
                      "outcome": record["outcome"], "pid": record["pid"]}, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
