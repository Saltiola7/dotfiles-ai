"""The VM-resident mode selects itself explicitly and fails closed locally (INT-096..100)."""

import hashlib
import json
import math
import os
import pwd
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from continuous_validation import remote_engine, runner

SHORT_TMP = "/private/tmp" if os.path.isdir("/private/tmp") else "/tmp"  # AF_UNIX-safe
OWNER_KIND = "vm-local-v1"
RECEIPT_KIND = "cv-native-remote-engine-vm-local-v1"

HELPER = '''#!/usr/bin/env python3
import hashlib, json, os, socket, sys, time
operation = sys.argv[1]
request = json.loads(sys.stdin.read())
receipt = request["activation_receipt"]
runtime = {key: receipt[key] for key in ("endpoint_digest", "installation_digest",
                                          "runtime_digest", "resource_profile_digest", "owner_digest")}
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
def response(status):
    value = {"schema_version": 1,
             "request_sha256": hashlib.sha256(canonical(request).encode()).hexdigest(),
             "status": status, "lease_id": request["lease_id"], "runtime": runtime,
             "budget": {"boot_id": "fixture-boot", "clock_id": "linux-monotonic-v1",
                        "original_started_monotonic": 1.0, "observed_monotonic": time.monotonic()},
             "engine_instance": "fixture-engine", "diagnostic_codes": [], "terminal": None}
    if status == "terminal":
        value["terminal"] = {"execution_completion": "confirmed_terminal", "unit_inactive": True,
                             "container_absent": True, "cgroup_empty": True, "relay_absent": True,
                             "idle_lease_absent": True}
        try:
            os.unlink(receipt["engine_uri"][len("unix://"):])
        except FileNotFoundError:
            pass
    return value
if operation == "status":
    print(json.dumps(response("ready")), flush=True)
elif operation == "open":
    # One-shot like the real host helper: bind the relay socket, print the single
    # ready line and exit immediately - the child is gone before the parent reads.
    listener = socket.socket(socket.AF_UNIX)
    listener.bind(receipt["engine_uri"][len("unix://"):])
    print(json.dumps(response("active")), flush=True)
    os._exit(0)
else:
    print(json.dumps(response("terminal")), flush=True)
'''

# The Mac bridge's open process stays alive for the whole lease; the VM-local host helper is
# one-shot after its single ready line. Both behaviours are modelled, so each owner path is
# tested against its own contract, and a failing variant proves the one-shot refusal.
HELPER_BRIDGE = HELPER.replace("    os._exit(0)\n", "    time.sleep(120)\n")
HELPER_OPEN_FAILS = HELPER.replace("    os._exit(0)\n", "    os._exit(3)\n")

ADAPTER = r'''import json,platform,sys,time
from pathlib import Path
request=json.load(sys.stdin)
config=request.get('config',{})
action=sys.argv[1]
def check(name,kind):
    return {'id':name,'class':kind,'backend':'native','lane':{'os':sys.platform,'architecture':platform.machine(),'python':platform.python_version(),'tools':{},'dependencies':{}},'timeout_seconds':30,'cacheable':False,'configuration':{}}
if action=='describe':
    value={'schema_version':1,'adapter_id':'vm-fixture','input_patterns':['**'],'checks':[check('quick','cheap'),check('slow','expensive')]}
elif action=='select':
    value={'schema_version':1,'checks':['quick','slow'],'reason':'fixture scope','complete':True}
else:
    Path(request['log_path']).write_text('started\n')
    time.sleep(config.get('delay',0))
    failed='fail' in (Path(request['snapshot'])/'source.py').read_text()
    Path(request['log_path']).write_text('private fixture log\n')
    value={'schema_version':1,'check_id':request['check']['id'],'status':'failed' if failed else 'passed','exit_code':1 if failed else 0,'runtime':{'python':platform.python_version()},'test_ids':['fixture::case'],'diagnostic_codes':['assertion_failed'] if failed else []}
print(json.dumps(value))
'''

STARTER = '''#!/usr/bin/env python3
import os, subprocess, sys
run_dir = sys.argv[1]
log = open(os.path.join(run_dir, "runner.out"), "wb")
child = subprocess.Popen([sys.executable, "-m", "continuous_validation.vm_run", "run", "--run-dir", run_dir],
                         stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                         start_new_session=True)
with open(os.path.join(run_dir, "starter.exit"), "w") as record:
    record.write(str(child.pid))
'''


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, text=True,
                          capture_output=True).stdout.strip()


def private_bytes(path, payload):
    path.write_bytes(payload)
    path.chmod(0o600)
    return path


def private_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(value))
    path.chmod(0o600)
    return path


def executable(path, content):
    path.write_text(content)
    path.chmod(0o700)
    return path


def authorization_value(*, cycle_id="fixture-cycle", enrollment_digest=None, snapshot_id=None,
                        request_id="request-fixture", expires_at=None):
    return {"schema_version": 1, "cycle_id": cycle_id,
            "enrollment_digest": enrollment_digest or "0" * 64,
            "snapshot_id": snapshot_id or "1" * 64, "request_id": request_id,
            "expires_at": expires_at or "2999-01-01T00:00:00+00:00"}


def write_auth(path, value):
    return private_json(path, value)


def rewrite_receipt(prepared, receipt):
    carrier = prepared["config"]["remote_engine"]
    raw = json.dumps(receipt, indent=2).encode() + b"\n"
    private_bytes(Path(carrier["activation_receipt"]), raw)
    carrier["activation_sha256"] = hashlib.sha256(raw).hexdigest()


@pytest.fixture
def vm_prepared(tmp_path):
    """A VM-local activation: stall-bound receipt plus owner kind, carrier and authorization."""
    root = tmp_path / "repo"
    root.mkdir()
    helper = executable(tmp_path / "control", HELPER)
    authorization = write_auth(tmp_path / "run-authorization.json", authorization_value())
    # Native Unix socket limits are smaller than pytest's normal macOS paths.
    short = tempfile.TemporaryDirectory(prefix="cv-vm-", dir=SHORT_TMP)
    receipt = {"schema_version": 2, "kind": RECEIPT_KIND, "repository_id": "fixture/repository",
               "endpoint_id": "fixture", "owner_kind": OWNER_KIND,
               **{key: str(index) * 64 for index, key in enumerate((
                   "endpoint_digest", "owner_digest", "installation_digest",
                   "runtime_digest", "resource_profile_digest", "budget_permission_digest"), 1)},
               "budget_id": "pilot-fixture",
               "engine_uri": "unix://" + short.name + "/engine.sock",
               "execution_bound": {"kind": "stall", "stall_seconds": 1200, "cleanup_seconds": 240}}
    raw = json.dumps(receipt, indent=2).encode() + b"\n"
    path = private_bytes(tmp_path / "activation.json", raw)
    carrier = {"schema_version": 1, "endpoint_id": "fixture",
               "endpoint_digest": receipt["endpoint_digest"],
               "activation_receipt": str(path), "activation_sha256": hashlib.sha256(raw).hexdigest(),
               "control_helper": str(helper),
               "control_helper_sha256": hashlib.sha256(helper.read_bytes()).hexdigest(),
               "owner_kind": OWNER_KIND, "run_authorization": str(authorization)}
    config = {"dagger": {"engine": receipt["engine_uri"]}, "execution_bound": {"kind": "stall"},
              "remote_engine": carrier}
    check = {"id": "fixture.full", "backend": "dagger", "timeout_seconds": 3600,
             "configuration": {"engine": receipt["engine_uri"]}}
    try:
        yield {"config": config, "receipt": receipt, "check": check, "root": root,
               "helper": helper, "authorization": authorization, "tmp": tmp_path,
               "engine": short.name + "/engine.sock"}
    finally:
        short.cleanup()


def validated(prepared):
    return remote_engine.validate_config(prepared["config"], repository_id="fixture/repository",
                                         worktree=prepared["root"])


def control_request():
    return {"schema_version": 2, "activation_receipt": {}, "activation_sha256": "0" * 64,
            "execution": {}, "lease_id": "a" * 32, "cleanup_seconds": 30}


# --------------------------------------------------------------------------- INT-096 selection


def test_vm_local_receipt_and_carrier_select_the_local_owner_kind(vm_prepared):
    remote = validated(vm_prepared)
    assert remote_engine.owner_kind(remote) == OWNER_KIND
    bound = remote_engine.stall_bound(remote)
    assert bound is not None and bound["stall_seconds"] == 1200
    assert remote_engine.timeout_limit(remote, vm_prepared["check"]) == math.inf


@pytest.mark.parametrize("problem", ["carrier_missing", "carrier_differs", "unknown_kind",
                                     "bridge_receipt_with_carrier_kind"])
def test_owner_kind_mismatch_refuses_without_bridge_fallback(vm_prepared, problem):
    config, receipt = vm_prepared["config"], vm_prepared["receipt"]
    carrier = config["remote_engine"]
    if problem == "carrier_missing":
        del carrier["owner_kind"]
    elif problem == "carrier_differs":
        carrier["owner_kind"] = "mac-bridge-v1"
    elif problem == "unknown_kind":
        receipt["owner_kind"] = carrier["owner_kind"] = "vm-local-v9"
        rewrite_receipt(vm_prepared, receipt)
    else:
        receipt.pop("owner_kind")
        receipt["kind"] = "cv-native-remote-engine-v2"
        rewrite_receipt(vm_prepared, receipt)
    with pytest.raises(runner.ValidationError):
        validated(vm_prepared)


def test_bridge_enrollment_still_uses_the_lifecycle_cli(tmp_path, monkeypatch):
    calls = []

    class Result:
        returncode = 0
        stdout = "fixture-cycle active elevated"

    def run(command, **kwargs):
        calls.append(command)
        return Result()

    monkeypatch.setattr(runner.subprocess, "run", run)
    enrollment = {"cycle_id": "fixture-cycle", "worktree": str(tmp_path),
                  "adapter_config": {"dagger": {}}}
    assert runner.cycle_open(enrollment) is True
    assert calls == [["dbsctrctl", "status"]]


# --------------------------------------------------------------- INT-099a run authorization


def vm_enrollment(carrier, cycle_id="fixture-cycle"):
    return {"schema_version": 1, "enabled": True, "mode": "shadow", "cycle_id": cycle_id,
            "adapter_config": {"remote_engine": carrier}}


def test_cycle_open_uses_the_run_authorization_for_vm_local(vm_prepared):
    write_auth(vm_prepared["authorization"], authorization_value())
    assert runner.cycle_open(vm_enrollment(vm_prepared["config"]["remote_engine"])) is True


@pytest.mark.parametrize("problem", ["expired", "removed", "cycle_mismatch", "digest_mismatch",
                                     "request_mismatch", "schema_drift"])
def test_authorization_failures_close_the_run(vm_prepared, problem):
    carrier = vm_prepared["config"]["remote_engine"]
    enrollment = vm_enrollment(carrier)
    value = authorization_value()
    if problem == "expired":
        value["expires_at"] = "2000-01-01T00:00:00+00:00"
    if problem == "schema_drift":
        value["extra"] = True
    write_auth(vm_prepared["authorization"], value)
    if problem == "removed":
        vm_prepared["authorization"].unlink()
    if problem == "cycle_mismatch":
        enrollment["cycle_id"] = "other-cycle"
    binding = {"enrollment_digest": value["enrollment_digest"], "request_id": "request-fixture"}
    if problem == "digest_mismatch":
        binding["enrollment_digest"] = "2" * 64
    if problem == "request_mismatch":
        binding["request_id"] = "request-other"
    assert runner.cycle_open(enrollment, binding=binding) is False


# ------------------------------------------------------------- INT-097 distinct local codes


def test_local_owner_reports_helper_hash_mismatch_distinctly(vm_prepared):
    remote = validated(vm_prepared)
    vm_prepared["helper"].write_text("#!/bin/sh\nexit 0\n")
    vm_prepared["helper"].chmod(0o700)
    owner = remote_engine.VmLocalOwnerControl(remote, vm_prepared["tmp"] / "proofs")
    with pytest.raises(runner.ValidationError) as error:
        owner.status(control_request(), cancel=lambda: False, timeout=5)
    assert str(error.value) == "remote_engine_local_helper_mismatch"


def test_local_owner_reports_sudo_denied_distinctly(vm_prepared, tmp_path):
    remote = validated(vm_prepared)
    sudo = executable(tmp_path / "sudo-deny", '#!/bin/sh\necho "sudo: a password is required" >&2\nexit 1\n')
    owner = remote_engine.VmLocalOwnerControl(remote, tmp_path / "proofs", sudo=str(sudo))
    with pytest.raises(runner.ValidationError) as error:
        owner.status(control_request(), cancel=lambda: False, timeout=5)
    assert str(error.value) == "remote_engine_sudo_denied"


def test_local_owner_surfaces_installation_changed(vm_prepared, tmp_path):
    refusing = executable(tmp_path / "control-refused",
                          '#!/usr/bin/env python3\nimport json\nprint(json.dumps({'
                          '"schema_version": 2, "request_sha256": "' + "0" * 64 + '", '
                          '"status": "unavailable", "lease_id": "' + "a" * 32 + '", "runtime": {}, '
                          '"budget": {}, "engine_instance": None, '
                          '"diagnostic_codes": ["installation_changed"], "terminal": None}))\n')
    carrier = vm_prepared["config"]["remote_engine"]
    carrier["control_helper"] = str(refusing)
    carrier["control_helper_sha256"] = hashlib.sha256(refusing.read_bytes()).hexdigest()
    remote = validated(vm_prepared)
    sudo = executable(tmp_path / "sudo-pass", '#!/usr/bin/env python3\nimport os, sys\nos.execvp(sys.argv[2], sys.argv[2:])\n')
    owner = remote_engine.VmLocalOwnerControl(remote, tmp_path / "proofs", sudo=str(sudo))
    with pytest.raises(runner.ValidationError) as error:
        owner.status(control_request(), cancel=lambda: False, timeout=5)
    assert str(error.value) == "remote_engine_installation_changed"


# ------------------------------------------------------------------ INT-097 local owner session


def test_vm_local_session_opens_stops_and_pins_the_socket(vm_prepared, tmp_path):
    remote = validated(vm_prepared)
    sudo = executable(tmp_path / "sudo-pass", '#!/usr/bin/env python3\nimport os, sys\nos.execvp(sys.argv[2], sys.argv[2:])\n')
    owner = remote_engine.VmLocalOwnerControl(remote, tmp_path / "proofs", sudo=str(sudo))
    check = vm_prepared["check"]
    execution = {"execution_id": "execution-fixture", "repository_id": "fixture/repository",
                 "request_id": "request-fixture", "snapshot_id": "a" * 64,
                 "manifest_digest": "b" * 64, "selection_digest": "c" * 64,
                 "check_digest": runner.digest(check), "check_id": check["id"]}
    with remote_engine.remote_engine_session(
            remote, check, execution=execution, owner=owner,
            cancel=lambda: False, remaining_seconds=check["timeout_seconds"]) as session:
        assert Path(remote.socket_path).exists()
        assert session.work_timeout == math.inf
    assert not Path(remote.socket_path).exists()
    proof = json.loads(next((tmp_path / "proofs").glob("*.json")).read_text())
    assert proof["proof"]["cleanup_confirmed"] is True


# ----------------------------------------------------------------- INT-099b bundle verification


def bundled_repository(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-b", "main")
    git(source, "config", "user.name", "Fixture")
    git(source, "config", "user.email", "fixture@invalid")
    git(source, "config", "commit.gpgsign", "false")
    adapter_dir = source / ".ci"
    adapter_dir.mkdir()
    executable(adapter_dir / "adapter.py", ADAPTER)
    (source / "source.py").write_text("value = 1\n")
    git(source, "add", ".")
    git(source, "commit", "-m", "base")
    commit = git(source, "rev-parse", "HEAD")
    bundle = tmp_path / "source.bundle"
    git(source, "bundle", "create", str(bundle), "main")
    return source, bundle, commit


def test_bundle_identity_mismatch_refuses_before_any_worktree(tmp_path):
    from continuous_validation import vm_run
    _, bundle, commit = bundled_repository(tmp_path)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    private_bytes(run_dir / "source.bundle", bundle.read_bytes())
    (run_dir / "source.commit").write_text(commit + "\n")
    write_auth(run_dir / "run-authorization.json", authorization_value(snapshot_id="e" * 64))
    with pytest.raises(runner.ValidationError) as error:
        vm_run.prepare_run(run_dir)
    assert str(error.value) == "vm_run_bundle_mismatch"
    assert not (run_dir / "worktree").exists()


def test_bundle_verification_returns_the_matched_identity(tmp_path):
    from continuous_validation import vm_run
    _, bundle, commit = bundled_repository(tmp_path)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    private_bytes(run_dir / "source.bundle", bundle.read_bytes())
    (run_dir / "source.commit").write_text(commit + "\n")
    assert vm_run.verify_bundle(run_dir, commit) == commit


# ---------------------------------------------------------------------------- INT-098 one run


def test_one_run_per_target_at_a_time(tmp_path):
    from continuous_validation import vm_run
    with vm_run.target_lock(tmp_path, "fixture-target"):
        with pytest.raises(runner.ValidationError) as error:
            with vm_run.target_lock(tmp_path, "fixture-target"):
                pass
        assert str(error.value) == "vm_run_target_busy"
    with vm_run.target_lock(tmp_path, "fixture-target"):
        pass


# ------------------------------------------------------- INT-098 detached, survivable execution


def staged_run(tmp_path, run_root, *, request_id, delay=3, commit=None, bundle=None, source=None):
    """Stage one complete VM-resident run directory under a short run root."""
    if commit is None:
        source, bundle, commit = bundled_repository(tmp_path)
    run_dir = Path(run_root) / "seo-ci-run" / request_id
    run_dir.mkdir(parents=True)
    private_bytes(run_dir / "source.bundle", bundle.read_bytes())
    (run_dir / "source.commit").write_text(commit + "\n")
    helper = executable(tmp_path / ("control-" + request_id), HELPER)
    authorization = run_dir / "run-authorization.json"
    # The repository identity is the persistent run-root repository (UPDATE-4 A1): every run
    # of this activation reports the same id from its linked worktree.
    repository = hashlib.sha256(os.fsencode(str((Path(run_root) / "seo-ci-run" / "source-repo" / ".git").resolve()))).hexdigest()
    receipt = {"schema_version": 2, "kind": RECEIPT_KIND, "repository_id": repository,
               "endpoint_id": "fixture", "owner_kind": OWNER_KIND,
               **{key: str(index) * 64 for index, key in enumerate((
                   "endpoint_digest", "owner_digest", "installation_digest",
                   "runtime_digest", "resource_profile_digest", "budget_permission_digest"), 1)},
               "budget_id": "pilot-fixture",
               "engine_uri": "unix://" + str(run_dir / "engine.sock"),
               "execution_bound": {"kind": "stall", "stall_seconds": 1200, "cleanup_seconds": 240}}
    raw = json.dumps(receipt, indent=2).encode() + b"\n"
    receipt_path = private_bytes(run_dir / "activation.json", raw)
    carrier = {"schema_version": 1, "endpoint_id": "fixture",
               "endpoint_digest": receipt["endpoint_digest"],
               "activation_receipt": str(receipt_path),
               "activation_sha256": hashlib.sha256(raw).hexdigest(),
               "control_helper": str(helper),
               "control_helper_sha256": hashlib.sha256(helper.read_bytes()).hexdigest(),
               "owner_kind": OWNER_KIND, "run_authorization": str(authorization)}
    enrollment = {"schema_version": 1, "enabled": True, "mode": "shadow",
                  "worktree": str(run_dir / "worktree"), "adapter": ".ci/adapter.py",
                  "adapter_digest": hashlib.sha256((source / ".ci/adapter.py").read_bytes()).hexdigest(),
                  "adapter_python": sys.executable,
                  "adapter_config": {"dagger": {"engine": receipt["engine_uri"]},
                                     "execution_bound": {"kind": "stall"},
                                     "remote_engine": carrier, "delay": delay},
                  "repository_id": repository,
                  "client": "opencode", "session_id": "ses_fixturevmlocal",
                  "cycle_id": "fixture-cycle", "base": commit, "state_dir": str(run_dir / "state")}
    enrollment_path = private_json(run_dir / "enrollment.json", enrollment)
    request = {"schema_version": 1, "enrollment": str(enrollment_path),
               "trigger": "checkpoint", "request_id": request_id}
    private_json(run_dir / "request.json", request)
    write_auth(authorization, authorization_value(
        enrollment_digest=runner.digest(json.loads(enrollment_path.read_text())),
        snapshot_id=commit, request_id=request_id))
    return run_dir


def test_run_survives_its_starter_and_records_its_exit(tmp_path):
    source, bundle, commit = bundled_repository(tmp_path)
    # The activation's engine URI and the enrollment's repository id are layout-bound, so the
    # whole run directory lives under a short native-socket-safe temporary root.
    short = tempfile.TemporaryDirectory(prefix="cv-vmrun-", dir=SHORT_TMP)
    try:
        run_dir = staged_run(tmp_path, short.name, request_id="vm-detach-fixture", delay=3,
                             commit=commit, bundle=bundle, source=source)
        starter = executable(tmp_path / "starter.py", STARTER)
        environment = {**os.environ, "HOME": str(tmp_path / "home"),
                       "PYTHONPATH": str(ROOT / "private_dot_config/dotfiles-ai")}
        (tmp_path / "home").mkdir()
        completed = subprocess.run([sys.executable, str(starter), str(run_dir)],
                                   env=environment, capture_output=True, text=True, timeout=20)
        assert completed.returncode == 0, completed.stderr
        deadline = time.monotonic() + 90
        while not (run_dir / "exit.json").exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        record = json.loads((run_dir / "exit.json").read_text())
        assert record["request_id"] == "vm-detach-fixture"
        assert record["outcome"] == "completed", record
        # The expensive lane yields to machine load, so a detached run may honestly stay pending.
        assert record["result"]["status"] in {"passed", "pending"}, record
        assert record["pid"] == int((run_dir / "starter.exit").read_text())
        # Terminal exit removed the run's worktree and branch; the shared repository stays.
        assert record["worktree_removed"] is True and record["branch_removed"] is True
        assert not (run_dir / "worktree").exists()
        assert (Path(short.name) / "seo-ci-run" / "source-repo" / ".git").is_dir()
    finally:
        short.cleanup()


def test_two_successive_runs_share_one_stable_repository_identity(tmp_path):
    from continuous_validation import vm_run
    source, bundle, commit = bundled_repository(tmp_path)
    short = tempfile.TemporaryDirectory(prefix="cv-vm2-", dir=SHORT_TMP)
    try:
        run_root = Path(short.name) / "seo-ci-run"
        expected = vm_run.stable_repository_id(run_root)
        identities = []
        for request_id in ("vm-run-first", "vm-run-second"):
            run_dir = staged_run(tmp_path, short.name, request_id=request_id, delay=0,
                                 commit=commit, bundle=bundle, source=source)
            prepared = vm_run.prepare_run(run_dir)
            identities.append(runner.repository_id(prepared["worktree"]))
            assert runner.git(prepared["worktree"], "rev-parse", "HEAD").decode().strip() == commit
            assert vm_run.cleanup_run(prepared) == [True, True]
            assert not (run_dir / "worktree").exists()
        assert identities == [expected, expected]
        assert (run_root / "source-repo" / ".git").is_dir()  # never removed by the runner
    finally:
        short.cleanup()


def test_exit_json_is_written_on_refusal_before_the_worktree(tmp_path):
    from continuous_validation import vm_run
    source, bundle, commit = bundled_repository(tmp_path)
    short = tempfile.TemporaryDirectory(prefix="cv-vmx-", dir=SHORT_TMP)
    try:
        run_dir = Path(short.name) / "seo-ci-run" / "vm-refused"
        run_dir.mkdir(parents=True)
        private_bytes(run_dir / "source.bundle", bundle.read_bytes())
        (run_dir / "source.commit").write_text(commit + "\n")
        write_auth(run_dir / "run-authorization.json", authorization_value(snapshot_id="e" * 64))
        private_json(run_dir / "request.json",
                     {"schema_version": 1, "enrollment": str(run_dir / "enrollment.json"),
                      "trigger": "manual", "request_id": "vm-refused"})
        assert vm_run.main(["run", "--run-dir", str(run_dir)]) == 2
        record = json.loads((run_dir / "exit.json").read_text())
        assert record["outcome"] == "failed"
        assert record["error_code"] == "vm_run_bundle_mismatch"
        assert record["finished_unix"] >= record["started_unix"]
        assert not (run_dir / "worktree").exists()
    finally:
        short.cleanup()


def test_cancellation_writes_exit_json_with_the_exact_code(tmp_path, monkeypatch):
    from continuous_validation import vm_run
    source, bundle, commit = bundled_repository(tmp_path)
    short = tempfile.TemporaryDirectory(prefix="cv-vmc-", dir=SHORT_TMP)
    try:
        run_dir = staged_run(tmp_path, short.name, request_id="vm-cancelled", delay=0,
                             commit=commit, bundle=bundle, source=source)

        def cancelled(request):
            raise runner.Interrupted("remote_engine_canceled_or_expired")

        monkeypatch.setattr(runner, "run_request", cancelled)
        assert vm_run.main(["run", "--run-dir", str(run_dir)]) == 2
        record = json.loads((run_dir / "exit.json").read_text())
        assert record["outcome"] == "failed"
        assert record["error_code"] == "remote_engine_canceled_or_expired"
        assert record["finished_unix"] >= record["started_unix"]
        assert record["worktree_removed"] is True
        assert (Path(short.name) / "seo-ci-run" / "source-repo" / ".git").is_dir()
    finally:
        short.cleanup()


# ------------------------------------------- UPDATE-5/6: CI-owned relay socket and parent


def bound_socket(folder):
    listener = socket.socket(socket.AF_UNIX)
    path = Path(folder) / "relay.sock"
    listener.bind(str(path))
    return path, listener


def test_named_ci_account_ownership_is_accepted_by_name(monkeypatch):
    short = tempfile.TemporaryDirectory(prefix="cv-sock-", dir=SHORT_TMP)
    try:
        path, listener = bound_socket(short.name)
        try:
            operator_uid = os.getuid()
            # The socket's real owner is neither root nor the (fake) operator: it is accepted
            # only because it equals the named CI account's resolved uid.
            monkeypatch.setattr(remote_engine.os, "getuid", lambda: operator_uid + 1000)
            monkeypatch.setattr(remote_engine, "_ci_account_uid", lambda: operator_uid)
            remote_engine._parent_vm(path)
            expected = (path.lstat().st_dev, path.lstat().st_ino)
            assert remote_engine._socket_identity_vm(path) == expected
        finally:
            listener.close()
    finally:
        short.cleanup()


def test_any_other_foreign_owner_still_refuses(monkeypatch):
    short = tempfile.TemporaryDirectory(prefix="cv-sock-", dir=SHORT_TMP)
    try:
        path, listener = bound_socket(short.name)
        try:
            operator_uid = os.getuid()
            monkeypatch.setattr(remote_engine.os, "getuid", lambda: operator_uid + 1000)
            monkeypatch.setattr(remote_engine, "_ci_account_uid", lambda: None)
            with pytest.raises(runner.ValidationError) as error:
                remote_engine._socket_identity_vm(path)
            assert str(error.value) == "remote_engine_socket_identity_invalid"
            with pytest.raises(runner.ValidationError) as error:
                remote_engine._parent_vm(path)
            assert str(error.value) == "remote_engine_socket_parent_invalid"
        finally:
            listener.close()
    finally:
        short.cleanup()


def test_socket_without_operator_access_refuses():
    short = tempfile.TemporaryDirectory(prefix="cv-sock-", dir=SHORT_TMP)
    try:
        path, listener = bound_socket(short.name)
        try:
            path.chmod(0o000)
            with pytest.raises(runner.ValidationError) as error:
                remote_engine._socket_identity_vm(path)
            assert str(error.value) == "remote_engine_socket_access_denied"
        finally:
            path.chmod(0o600)
            listener.close()
    finally:
        short.cleanup()


def test_missing_parent_is_a_classified_refusal(tmp_path):
    missing = tmp_path / "absent" / "relay.sock"
    with pytest.raises(runner.ValidationError) as error:
        remote_engine._parent_vm(missing)
    assert str(error.value) == "remote_engine_socket_parent_invalid"


def test_ci_account_resolution_is_by_name_and_missing_accounts_are_absent():
    assert remote_engine.CI_ACCOUNT == "seo-ci"
    assert remote_engine._vm_owner_uids() >= {0, os.getuid()}
    # A host without the account simply reports no CI uid; it never widens the accepted set.
    resolved = remote_engine._ci_account_uid()
    assert resolved is None or resolved == pwd.getpwnam(remote_engine.CI_ACCOUNT).pw_uid


# ------------------- UPDATE-7: execute_adapter selects the owner by kind (sudo -n or bridge)


SUDO_PASSTHROUGH = ('#!/usr/bin/env python3\nimport os, sys\n'
                    'with open({log!r}, "a") as stream:\n'
                    '    stream.write(" ".join(sys.argv[1:]) + "\\n")\n'
                    'os.execvp(sys.argv[2], sys.argv[2:])\n')


def adapter_environment(tmp_path, *, vm_local, helper_text=HELPER):
    """One enrollment, adapter, check and staged socket for an execute_adapter run."""
    from contextlib import nullcontext
    short = tempfile.TemporaryDirectory(prefix="cv-adapt-", dir=SHORT_TMP)
    root = tmp_path / "repo"
    root.mkdir()
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    (snapshot / "source.py").write_text("value = 1\n")
    executable(root / "adapter.py", ADAPTER)
    helper = executable(tmp_path / "control", helper_text)
    log = tmp_path / "sudo.log"
    state = tmp_path / "state"
    (state / "logs").mkdir(parents=True, mode=0o700)
    authorization = write_auth(tmp_path / "run-authorization.json", authorization_value())
    engine_uri = "unix://" + short.name + "/engine.sock"
    receipt = {"schema_version": 2,
               "kind": ("cv-native-remote-engine-vm-local-v1" if vm_local
                        else "cv-native-remote-engine-v2"),
               "repository_id": "fixture/repository", "endpoint_id": "fixture",
               **{key: str(index) * 64 for index, key in enumerate((
                   "endpoint_digest", "owner_digest", "installation_digest",
                   "runtime_digest", "resource_profile_digest", "budget_permission_digest"), 1)},
               "budget_id": "pilot-fixture", "engine_uri": engine_uri,
               "execution_bound": {"kind": "stall", "stall_seconds": 1200, "cleanup_seconds": 240}}
    carrier = {"schema_version": 1, "endpoint_id": "fixture",
               "endpoint_digest": receipt["endpoint_digest"]}
    if vm_local:
        receipt["owner_kind"] = OWNER_KIND
    raw = json.dumps(receipt, indent=2).encode() + b"\n"
    path = private_bytes(tmp_path / "activation.json", raw)
    carrier.update({"activation_receipt": str(path), "activation_sha256": hashlib.sha256(raw).hexdigest(),
                    "control_helper": str(helper),
                    "control_helper_sha256": hashlib.sha256(helper.read_bytes()).hexdigest()})
    if vm_local:
        carrier.update({"owner_kind": OWNER_KIND, "run_authorization": str(authorization)})
    enrollment = {"adapter": "adapter.py", "adapter_python": sys.executable, "worktree": str(root),
                  "adapter_config": {"dagger": {"engine": engine_uri},
                                     "execution_bound": {"kind": "stall"},
                                     "remote_engine": carrier, "delay": 0},
                  "repository_id": "fixture/repository"}
    check = {"id": "fixture.full", "class": "expensive", "backend": "dagger", "timeout_seconds": 3600,
             "cacheable": False, "configuration": {"engine": engine_uri}}
    execution = {"execution_id": "execution-fixture", "repository_id": "fixture/repository",
                 "request_id": "request-fixture", "snapshot_id": "a" * 64,
                 "manifest_digest": "b" * 64, "selection_digest": "c" * 64,
                 "check_digest": runner.digest(check), "check_id": check["id"]}
    payload = {"schema_version": 1, "check": check, "snapshot": str(snapshot),
               "log_path": str(state / "logs" / "lane.log")}
    return short, {"enrollment": enrollment, "check": check, "execution": execution,
                   "payload": payload, "root": root, "state": state, "log": log, "helper": helper}


def run_execute_adapter(tmp_path, monkeypatch, *, vm_local, helper_text=HELPER):
    from contextlib import nullcontext

    from continuous_validation import generation as generation_module
    short, staged = adapter_environment(tmp_path, vm_local=vm_local, helper_text=helper_text)
    try:
        sudo = executable(tmp_path / "sudo-log", SUDO_PASSTHROUGH.format(log=str(staged["log"])))
        monkeypatch.setattr(remote_engine, "SUDO", str(sudo))
        monkeypatch.setattr(runner, "require_shared_generation",
                            lambda python: {"id": "fixture-generation", "files_sha256": "0" * 64})
        monkeypatch.setattr(generation_module, "hold_in_use", lambda identity: nullcontext())
        result = runner.execute_adapter(staged["enrollment"], staged["check"], staged["payload"],
                                        staged["root"], staged["state"], lambda: False,
                                        staged["execution"])
        return result, staged
    finally:
        short.cleanup()


def test_execute_adapter_selects_the_vm_local_owner_and_invokes_sudo(tmp_path, monkeypatch):
    result, staged = run_execute_adapter(tmp_path, monkeypatch, vm_local=True)
    assert result["status"] == "passed"
    assert result["runtime"]["remote_execution"]["cleanup_confirmed"] is True
    calls = staged["log"].read_text().splitlines()
    assert calls == ["-n %s %s" % (staged["helper"], operation)
                     for operation in ("status", "open", "stop")]


def test_execute_adapter_keeps_the_bridge_owner_without_sudo(tmp_path, monkeypatch):
    result, staged = run_execute_adapter(tmp_path, monkeypatch, vm_local=False, helper_text=HELPER_BRIDGE)
    assert result["status"] == "passed"
    assert result["runtime"]["remote_execution"]["cleanup_confirmed"] is True
    assert not staged["log"].exists()  # the bridge owner never invokes sudo


def test_execute_adapter_accepts_the_one_shot_open_helper(tmp_path, monkeypatch):
    # The fake helper's open prints one ready line and exits 0, like the host helper; the
    # session must stay usable after the helper departed and stop exactly once.
    result, staged = run_execute_adapter(tmp_path, monkeypatch, vm_local=True)
    assert result["status"] == "passed"
    assert result["runtime"]["remote_execution"]["cleanup_confirmed"] is True
    calls = staged["log"].read_text().splitlines()
    assert calls.count("-n %s stop" % staged["helper"]) == 1
    assert calls == ["-n %s %s" % (staged["helper"], operation)
                     for operation in ("status", "open", "stop")]


def test_execute_adapter_refuses_a_one_shot_open_that_exits_nonzero(tmp_path, monkeypatch):
    from contextlib import nullcontext

    from continuous_validation import generation as generation_module
    short, staged = adapter_environment(tmp_path, vm_local=True, helper_text=HELPER_OPEN_FAILS)
    try:
        sudo = executable(tmp_path / "sudo-log", SUDO_PASSTHROUGH.format(log=str(staged["log"])))
        monkeypatch.setattr(remote_engine, "SUDO", str(sudo))
        monkeypatch.setattr(runner, "require_shared_generation",
                            lambda python: {"id": "fixture-generation", "files_sha256": "0" * 64})
        monkeypatch.setattr(generation_module, "hold_in_use", lambda identity: nullcontext())
        with pytest.raises(runner.ValidationError) as error:
            runner.execute_adapter(staged["enrollment"], staged["check"], staged["payload"],
                                   staged["root"], staged["state"], lambda: False,
                                   staged["execution"])
        assert str(error.value) == "remote_engine_foreground_unavailable"
    finally:
        short.cleanup()


def test_foreground_read_accepts_an_already_departed_one_shot_child(vm_prepared, tmp_path):
    # The real host helper exits within milliseconds of printing the ready line, and the
    # runner reads the line only afterwards (UPDATE-9: smoke-4). A child stub with real pipe
    # descriptors models that departed state exactly: poll() is already 0 while the ready
    # line is still buffered - no process race.
    from types import SimpleNamespace
    remote = validated(vm_prepared)
    owner = remote_engine.VmLocalOwnerControl(remote, tmp_path / "proofs")
    line = b'{"schema_version":1,"status":"active","lease_id":"departed"}'
    out_r, out_w = os.pipe()
    os.write(out_w, line + b"\n")
    os.close(out_w)
    err_r, err_w = os.pipe()
    os.close(err_w)
    in_r, in_w = os.pipe()
    os.close(in_r)
    child = SimpleNamespace(pid=424242, returncode=0, poll=lambda: 0,
                            stdin=os.fdopen(in_w, "wb", buffering=0),
                            stdout=os.fdopen(out_r, "rb", buffering=0),
                            stderr=os.fdopen(err_r, "rb", buffering=0))
    owner.pending_inputs[424242] = b""
    value = owner._read(child, timeout=5, cancel=lambda: False, foreground=True)
    assert value["status"] == "active" and value["lease_id"] == "departed"
    for stream in (child.stdin, child.stdout, child.stderr):
        stream.close()
