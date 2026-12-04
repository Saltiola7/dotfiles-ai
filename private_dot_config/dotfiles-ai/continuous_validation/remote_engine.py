"""A parent-owned permission and lifetime guard for native remote Dagger RPC.

The installed consumer helper owns IAP, host quotas, relay and expiry. This
module never stages source or implements a remote job service.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pwd
import selectors
import signal
import stat
import subprocess
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Never
from urllib.parse import urlsplit

from . import runner

LIMIT = 65536
CONFIG_FIELDS = {"schema_version", "endpoint_id", "endpoint_digest", "activation_receipt",
                 "activation_sha256", "control_helper", "control_helper_sha256"}
# The VM-resident owner (INT-096..097) adds the selected owner kind and the run authorization
# the openness check reads; both stay absent for the Mac-bridge carrier, and a carrier that
# declares the kind with a v1/v2 receipt refuses instead of falling back.
CONFIG_FIELDS_VM = CONFIG_FIELDS | {"owner_kind", "run_authorization"}
SUDO = "/usr/bin/sudo"
# The host's own open waits up to 300 s for the engine socket; the local owner bounds itself above that.
VM_OPEN_BOUND_SECONDS = 360
RUNTIME_FIELDS = {"endpoint_digest", "installation_digest", "runtime_digest",
                  "resource_profile_digest", "owner_digest"}
RECEIPT_FIELDS = {"schema_version", "kind", "repository_id", "endpoint_id", *RUNTIME_FIELDS,
                  "budget_id", "budget_permission_digest", "engine_uri", "max_execution_seconds"}
# A stall-bound target (v2) carries no total time limit: the host's stall watchdog bounds execution and
# cleanup stays bounded. v1 and v2 never mix: a receipt is one kind or the other, and the host must answer in kind.
# A VM-local receipt (INT-096) is the stall-bound contract plus the explicit owner kind; selection uses
# only that field and a mismatch refuses, never falling back to the bridge.
RECEIPT_FIELDS_V2 = (RECEIPT_FIELDS - {"max_execution_seconds"}) | {"execution_bound"}
RECEIPT_FIELDS_VM = RECEIPT_FIELDS_V2 | {"owner_kind"}
BOUND_FIELDS = {"kind", "stall_seconds", "cleanup_seconds"}
KIND_V1, KIND_V2 = "cv-native-remote-engine-v1", "cv-native-remote-engine-v2"
KIND_VM = "cv-native-remote-engine-vm-local-v1"
OWNER_KIND_VM_LOCAL = "vm-local-v1"
MAX_STALL_SECONDS = 86400  # a watchdog interval, not an execution limit
MAX_STALL_CLEANUP_SECONDS = 900
EXECUTION_FIELDS = {"execution_id", "repository_id", "request_id", "snapshot_id",
                    "manifest_digest", "selection_digest", "check_digest", "check_id"}
BUDGET_FIELDS = {"boot_id", "clock_id", "original_started_monotonic",
                 "original_work_deadline_monotonic", "original_cleanup_deadline_monotonic",
                 "work_deadline_monotonic", "cleanup_deadline_monotonic", "observed_monotonic"}
ORIGINAL_CLOCK = {"boot_id", "clock_id", "original_started_monotonic",
                  "original_work_deadline_monotonic", "original_cleanup_deadline_monotonic"}
BUDGET_FIELDS_V2 = {"boot_id", "clock_id", "original_started_monotonic", "observed_monotonic"}
ORIGINAL_CLOCK_V2 = {"boot_id", "clock_id", "original_started_monotonic"}
TERMINAL_FIELDS = {"execution_completion", "unit_inactive", "container_absent",
                   "cgroup_empty", "relay_absent", "idle_lease_absent"}
RESPONSE_FIELDS = {"schema_version", "request_sha256", "status", "lease_id", "runtime",
                   "budget", "engine_instance", "terminal", "diagnostic_codes"}


def _fail(code: str) -> Never:
    raise runner.ValidationError("remote_engine_" + code)


def _closed(value, fields, version=1):
    if not isinstance(value, dict) or set(value) != fields:
        _fail("schema_invalid")
    if "schema_version" in value and (type(value["schema_version"]) is not int or value["schema_version"] != version):
        _fail("schema_invalid")
    if len(runner.canonical(value)) > LIMIT:
        _fail("metadata_limit")
    return value


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("duplicate_json_key")
        result[key] = value
    return result


def _json(raw):
    if len(raw) > LIMIT:
        _fail("metadata_limit")
    try:
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=lambda _: _fail("non_finite_json"))
    except (ValueError, UnicodeError, RecursionError):
        _fail("json_invalid")


def _file(path, *, executable=False):
    if not isinstance(path, (str, Path)):
        _fail("file_path_invalid")
    if not Path(path).is_absolute():
        _fail("file_path_invalid")
    path = runner.no_alias(Path(path))
    if executable:
        for parent in path.parents:
            item = parent.lstat()
            if (not stat.S_ISDIR(item.st_mode) or item.st_uid not in {0, os.getuid()}
                    or item.st_mode & 0o022 and not item.st_mode & stat.S_ISVTX):
                _fail("helper_parent_invalid")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        allowed = {0, os.getuid()} if executable else {os.getuid()}
        if (not stat.S_ISREG(before.st_mode) or before.st_uid not in allowed or before.st_nlink != 1
                or before.st_mode & (0o022 if executable else 0o077)
                or executable and not before.st_mode & 0o111):
            _fail("file_ownership_invalid")
        maximum = 4 * 1024 * 1024 if executable else LIMIT
        if before.st_size > maximum:
            _fail("file_limit")
        raw = bytearray()
        while len(raw) <= maximum:
            block = os.read(descriptor, min(65536, maximum + 1 - len(raw)))
            if not block:
                break
            raw.extend(block)
        after = os.fstat(descriptor)
        current = path.lstat()
        keys = ("st_dev", "st_ino", "st_uid", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > maximum or any(getattr(before, key) != getattr(after, key) or getattr(after, key) != getattr(current, key) for key in keys):
            _fail("file_changed")
        return bytes(raw)
    finally:
        os.close(descriptor)


def _digest(value):
    if not isinstance(value, str) or runner.DIGEST.fullmatch(value) is None:
        _fail("digest_invalid")
    return value


def _socket_path(uri):
    if not isinstance(uri, str) or any(char.isspace() for char in uri) or "%" in uri:
        _fail("uri_invalid")
    runner.text(uri)
    parsed = urlsplit(uri)
    if (parsed.scheme != "unix" or parsed.netloc or parsed.query or parsed.fragment
            or not parsed.path.startswith("/") or uri != "unix://" + parsed.path):
        _fail("uri_invalid")
    path = runner.no_alias(Path(parsed.path))
    if len(os.fsencode(path)) >= 104 or path.name in {"", ".", ".."}:
        _fail("socket_path_invalid")
    return str(path)


@dataclass(frozen=True)
class RemoteEngineConfig:
    carrier: dict
    receipt: dict
    receipt_raw: bytes
    socket_path: str
    worktree: Path | None


def validate_config(adapter_config, *, repository_id, worktree=None):
    """Read local authority only; never connect, allocate or invoke a helper."""
    if not isinstance(adapter_config, dict) or len(runner.canonical(adapter_config)) > LIMIT:
        _fail("configuration_invalid")
    if "remote_engine" not in adapter_config:
        return None
    carrier_raw = adapter_config["remote_engine"]
    vm_carrier = isinstance(carrier_raw, dict) and isinstance(carrier_raw.get("owner_kind"), str)
    carrier = dict(_closed(carrier_raw, CONFIG_FIELDS_VM if vm_carrier else CONFIG_FIELDS))
    for key in ("activation_receipt", "control_helper"):
        runner.text(carrier[key])
    if vm_carrier and not Path(carrier["run_authorization"]).is_absolute():
        _fail("file_path_invalid")
    runner.identifier(carrier["endpoint_id"])
    for key in ("endpoint_digest", "activation_sha256", "control_helper_sha256"):
        _digest(carrier[key])
    raw = _file(carrier["activation_receipt"])
    if hashlib.sha256(raw).hexdigest() != carrier["activation_sha256"]:
        _fail("activation_changed")
    parsed = _json(raw)
    kind = parsed.get("kind") if isinstance(parsed, dict) else None
    if kind == KIND_VM:
        receipt = _closed(parsed, RECEIPT_FIELDS_VM, 2)
    elif kind == KIND_V2:
        receipt = _closed(parsed, RECEIPT_FIELDS_V2, 2)
    else:
        receipt = _closed(parsed, RECEIPT_FIELDS)
    if receipt["kind"] not in {KIND_V1, KIND_V2, KIND_VM} or receipt["repository_id"] != repository_id:
        _fail("activation_binding_invalid")
    if receipt["kind"] == KIND_VM or vm_carrier:
        if (receipt["kind"] != KIND_VM or carrier["owner_kind"] != receipt["owner_kind"]
                or receipt["owner_kind"] != OWNER_KIND_VM_LOCAL):
            _fail("owner_kind_mismatch")
    runner.text(receipt["repository_id"])
    for key in ("endpoint_id", "budget_id"):
        runner.identifier(receipt[key])
    for key in (*RUNTIME_FIELDS, "budget_permission_digest"):
        _digest(receipt[key])
    if any(receipt[key] != carrier[key] for key in ("endpoint_id", "endpoint_digest")):
        _fail("endpoint_changed")
    # The repository child never sees the receipt; it learns the mode only from the enrollment, which must
    # declare exactly the receipt's bound kind (v2 and VM-local) or nothing at all (v1). A mismatch never falls back.
    declared = adapter_config.get("execution_bound")
    if declared != ({"kind": "stall"} if receipt["kind"] in {KIND_V2, KIND_VM} else None) or (
        receipt["kind"] == KIND_V1 and "execution_bound" in adapter_config
    ):
        _fail("execution_bound_mismatch")
    if receipt["kind"] in {KIND_V2, KIND_VM}:
        bound = _closed(receipt["execution_bound"], BOUND_FIELDS)
        if (bound["kind"] != "stall" or type(bound["stall_seconds"]) is not int or not 60 <= bound["stall_seconds"] <= MAX_STALL_SECONDS
                or type(bound["cleanup_seconds"]) is not int or not 1 <= bound["cleanup_seconds"] <= MAX_STALL_CLEANUP_SECONDS):
            _fail("execution_limit_invalid")
    else:
        maximum = receipt["max_execution_seconds"]
        if type(maximum) is not int or not 1 <= maximum <= 7500:
            _fail("execution_limit_invalid")
    path = _socket_path(receipt["engine_uri"])
    pins = adapter_config.get("dagger")
    if not isinstance(pins, dict) or pins.get("engine") != receipt["engine_uri"]:
        _fail("uri_changed")
    helper = runner.no_alias(Path(carrier["control_helper"]))
    root = Path(worktree).resolve() if worktree is not None else None
    if root is not None and helper.is_relative_to(root):
        _fail("repository_helper_forbidden")
    runner.outside_git(helper.parent)
    if hashlib.sha256(_file(helper, executable=True)).hexdigest() != carrier["control_helper_sha256"]:
        _fail("helper_changed")
    return RemoteEngineConfig(carrier, dict(receipt), raw, path, root)


def stall_bound(config):
    """The receipt's stall execution bound, or None for a time-bounded (v1) target."""
    return (config.receipt["execution_bound"]
            if config is not None and config.receipt["kind"] in {KIND_V2, KIND_VM} else None)


def owner_kind(config):
    """The selected owner kind: vm-local-v1 for the VM-resident mode, None for the Mac bridge."""
    if config is not None and config.receipt["kind"] == KIND_VM:
        return config.receipt["owner_kind"]
    return None


def runtime_identity(config):
    return {key: config.receipt[key] for key in RUNTIME_FIELDS}


def timeout_limit(config, check):
    if config is None or check.get("backend") != "dagger":
        return 3600
    if check.get("configuration", {}).get("engine") != config.receipt["engine_uri"]:
        _fail("descriptor_uri_changed")
    if stall_bound(config) is not None:
        return math.inf  # no total limit: the host's stall watchdog bounds execution
    return min(7500, config.receipt["max_execution_seconds"])


def _recheck(config):
    if _file(config.carrier["activation_receipt"]) != config.receipt_raw:
        _fail("activation_changed")
    if hashlib.sha256(_file(config.carrier["control_helper"], executable=True)).hexdigest() != config.carrier["control_helper_sha256"]:
        _fail("helper_changed")
    runner.outside_git(Path(config.carrier["control_helper"]).parent)


def _parent(path):
    parent = runner.no_alias(Path(path).parent)
    item = parent.lstat()
    if not stat.S_ISDIR(item.st_mode) or item.st_uid != os.getuid() or item.st_mode & 0o077:
        _fail("socket_parent_invalid")
    return item.st_dev, item.st_ino


def _socket_identity(path):
    item = Path(path).lstat()
    if not stat.S_ISSOCK(item.st_mode) or item.st_uid != os.getuid():
        _fail("socket_identity_invalid")
    return item.st_dev, item.st_ino


# The named non-login CI account owns the host relay socket and its directory; the admitted
# operator receives per-lease ACL access, never ownership or group membership (operator
# decision 2026-11-18, UPDATE-5/6). Resolution is by name only, never "any uid".
CI_ACCOUNT = "seo-ci"


def _ci_account_uid():
    try:
        return pwd.getpwnam(CI_ACCOUNT).pw_uid
    except KeyError:
        return None


def _vm_owner_uids():
    owners = {0, os.getuid()}
    account = _ci_account_uid()
    if account is not None:
        owners.add(account)
    return owners


def _parent_vm(path):
    # The VM's relay directory is root-owned (pre-created by the host setup) or owned by the named
    # CI account once the relay socket unit has started, and is ACL-admitted: identity pinning is
    # retained, while the ownership predicate accepts exactly those owners (UPDATE-5/6).
    parent = runner.no_alias(Path(path).parent)
    try:
        item = parent.lstat()
    except OSError:
        _fail("socket_parent_invalid")
    if (not stat.S_ISDIR(item.st_mode) or item.st_uid not in _vm_owner_uids()
            or item.st_mode & 0o022 and not item.st_mode & stat.S_ISVTX):
        _fail("socket_parent_invalid")
    return item.st_dev, item.st_ino


def _socket_identity_vm(path):
    try:
        item = Path(path).lstat()
    except OSError:
        _fail("socket_identity_invalid")
    if not stat.S_ISSOCK(item.st_mode) or item.st_uid not in _vm_owner_uids():
        _fail("socket_identity_invalid")
    # The host grants the admitted operator access by ACL per lease; a socket the operator
    # cannot read and write is a classified refusal, never a connect error (UPDATE-5).
    if not os.access(path, os.R_OK | os.W_OK):
        _fail("socket_access_denied")
    return item.st_dev, item.st_ino


def _finite(number):
    try:
        return type(number) in {int, float} and math.isfinite(number) and number >= 0
    except OverflowError:
        return False


def _response(value, request, config, *, statuses, previous=None):
    _closed(value, RESPONSE_FIELDS)
    if (value["request_sha256"] != runner.digest(request) or value["lease_id"] != request["lease_id"]
            or not isinstance(value["status"], str) or value["status"] not in statuses
            or value["runtime"] != runtime_identity(config)):
        _fail("control_binding_changed")
    if (not isinstance(value["diagnostic_codes"], list) or len(value["diagnostic_codes"]) > 32
            or any(not isinstance(code, str) or runner.ID.fullmatch(code) is None for code in value["diagnostic_codes"])):
        _fail("diagnostics_invalid")
    engine = value["engine_instance"]
    if engine is not None:
        runner.identifier(engine)
    if value["status"] == "active" and engine is None:
        _fail("engine_identity_missing")
    if request["schema_version"] == 2:
        return _response_v2(value, request, engine, previous)
    budget = _closed(value["budget"], BUDGET_FIELDS)
    runner.identifier(budget["boot_id"])
    if budget["clock_id"] != "linux-monotonic-v1":
        _fail("clock_unqualified")
    for key in BUDGET_FIELDS - {"boot_id", "clock_id"}:
        number = budget[key]
        if not _finite(number):
            _fail("clock_invalid")
    start, observed = budget["original_started_monotonic"], budget["observed_monotonic"]
    work, cleanup = budget["work_deadline_monotonic"], budget["cleanup_deadline_monotonic"]
    if (not start <= observed or not start <= work <= cleanup <= budget["original_cleanup_deadline_monotonic"]
            or work > budget["original_work_deadline_monotonic"]
            or budget["original_work_deadline_monotonic"] > budget["original_cleanup_deadline_monotonic"]
            or cleanup - work > request["cleanup_seconds"] + 0.001):
        _fail("deadline_invalid")
    if previous is not None:
        old = previous["budget"]
        if (any(budget[key] != old[key] for key in ORIGINAL_CLOCK)
                or observed < old["observed_monotonic"]
                or previous["status"] == "active" and (work > old["work_deadline_monotonic"] or cleanup > old["cleanup_deadline_monotonic"])):
            _fail("deadline_changed")
        if previous["status"] == "active" and engine != previous["engine_instance"]:
            _fail("engine_identity_changed")
    if value["status"] in {"ready", "active"}:
        if not observed < work or work - observed > request["work_seconds"] + 0.001:
            _fail("budget_expired")
    if value["status"] == "terminal":
        terminal = _closed(value["terminal"], TERMINAL_FIELDS)
        if terminal["execution_completion"] != "confirmed_terminal" or any(terminal[key] is not True for key in TERMINAL_FIELDS - {"execution_completion"}):
            _fail("cleanup_unconfirmed")
    elif value["terminal"] is not None:
        _fail("terminal_invalid")
    return value


def _response_v2(value, request, engine, previous):
    """A stall-bound budget reports its identity and observation time only: there is no deadline to validate."""
    budget = _closed(value["budget"], BUDGET_FIELDS_V2)
    runner.identifier(budget["boot_id"])
    if budget["clock_id"] != "linux-monotonic-v1":
        _fail("clock_unqualified")
    for key in BUDGET_FIELDS_V2 - {"boot_id", "clock_id"}:
        if not _finite(budget[key]):
            _fail("clock_invalid")
    if not budget["original_started_monotonic"] <= budget["observed_monotonic"]:
        _fail("deadline_invalid")
    if previous is not None:
        old = previous["budget"]
        if any(budget[key] != old[key] for key in ORIGINAL_CLOCK_V2) or budget["observed_monotonic"] < old["observed_monotonic"]:
            _fail("deadline_changed")
        if previous["status"] == "active" and engine != previous["engine_instance"]:
            _fail("engine_identity_changed")
    if value["status"] == "terminal":
        terminal = _closed(value["terminal"], TERMINAL_FIELDS)
        if terminal["execution_completion"] != "confirmed_terminal" or any(terminal[key] is not True for key in TERMINAL_FIELDS - {"execution_completion"}):
            _fail("cleanup_unconfirmed")
    elif value["terminal"] is not None:
        _fail("terminal_invalid")
    return value


class OwnerControl:
    """One pinned installed helper; only metadata crosses its fixed operations."""

    def __init__(self, config, proof_dir):
        self.config = config
        self.proof_dir = runner.private_dir(Path(proof_dir))
        self.process = None
        self.log_bytes = 0
        self.pending_inputs = {}
        self.children = []
        # The bridge's open process stays alive for the whole lease; a one-shot open helper
        # (the VM-local contract) sets this so a cleanly exited child is not a refusal here.
        self.foreground_may_exit = False

    def _argv(self, operation):
        return [self.config.carrier["control_helper"], operation]

    def _spawn(self, operation, request):
        _recheck(self.config)
        if operation not in {"status", "open", "stop"}:
            _fail("operation_invalid")
        raw = runner.canonical(request) + b"\n"
        if len(raw) > LIMIT:
            _fail("metadata_limit")
        environment = {key: value for key, value in os.environ.items()
                       if key in {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "CLOUDSDK_CONFIG"}}
        child = subprocess.Popen(self._argv(operation),
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 env=environment, start_new_session=True)
        self.children.append(child)
        try:
            if child.stdin is None or child.stdout is None or child.stderr is None:
                _fail("control_pipes_unavailable")
            os.set_blocking(child.stdin.fileno(), False)
            os.set_blocking(child.stdout.fileno(), False)
            os.set_blocking(child.stderr.fileno(), False)
            self.pending_inputs[child.pid] = raw
        except BaseException:
            self._close_child(child)
            raise
        return child

    def _read(self, child, *, timeout, cancel, foreground):
        started, output = time.monotonic(), bytearray()
        if child.stdin is None or child.stdout is None or child.stderr is None:
            _fail("control_pipes_unavailable")
        selector = selectors.DefaultSelector()
        selector.register(child.stdout, selectors.EVENT_READ, "stdout")
        selector.register(child.stderr, selectors.EVENT_READ, "stderr")
        selector.register(child.stdin, selectors.EVENT_WRITE, "stdin")
        try:
            while True:
                if cancel():
                    raise runner.Interrupted("remote_engine_canceled")
                if time.monotonic() - started >= timeout:
                    _fail("control_timeout")
                for key, _ in selector.select(0.05):
                    if key.data == "stdin":
                        pending = self.pending_inputs[child.pid]
                        try:
                            written = os.write(key.fd, pending[:8192])
                        except BrokenPipeError:
                            _fail("control_input_closed")
                        self.pending_inputs[child.pid] = pending[written:]
                        if not self.pending_inputs[child.pid]:
                            selector.unregister(key.fileobj)
                            child.stdin.close()
                        continue
                    block = os.read(key.fd, LIMIT + 1)
                    if not block:
                        selector.unregister(key.fileobj)
                    elif key.data == "stderr":
                        self.log_bytes += len(block)
                        if self.log_bytes > LIMIT:
                            _fail("control_log_limit")
                        self._log(block)
                    else:
                        output.extend(block)
                        if len(output) > LIMIT:
                            _fail("metadata_limit")
                if foreground and b"\n" in output:
                    line, rest = output.split(b"\n", 1)
                    if (rest.strip() or self.pending_inputs[child.pid]
                            or child.poll() is not None and not self.foreground_may_exit):
                        _fail("foreground_unavailable")
                    return _json(line)
                if child.poll() is not None and not selector.get_map():
                    if child.returncode:
                        _fail("control_unavailable")
                    return _json(output)
        finally:
            self.pending_inputs.pop(child.pid, None)
            selector.close()

    def _log(self, raw):
        path = self.proof_dir / "control.log"
        descriptor = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        try:
            item = os.fstat(descriptor)
            if not stat.S_ISREG(item.st_mode) or item.st_uid != os.getuid() or item.st_nlink != 1 or item.st_mode & 0o077 or item.st_size + len(raw) > LIMIT:
                _fail("control_log_invalid")
            os.write(descriptor, raw)
        finally:
            os.close(descriptor)

    def _call(self, operation, request, *, cancel=lambda: False, timeout):
        child = self._spawn(operation, request)
        try:
            return self._read(child, timeout=timeout, cancel=cancel, foreground=False)
        finally:
            if not self._close_child(child):
                raise runner.UncertainTermination("remote_engine_control_termination_unknown")

    def status(self, request, *, cancel, timeout):
        return self._call("status", request, cancel=cancel, timeout=timeout)

    def open(self, request, *, cancel, timeout):
        self.process = self._spawn("open", request)
        return self._read(self.process, timeout=timeout, cancel=cancel, foreground=True)

    def stop(self, request, *, timeout):
        return self._call("stop", request, timeout=timeout)

    def alive(self):
        child = self.process
        if child is None or child.poll() is not None:
            return False
        for stream in (child.stdout, child.stderr):
            if stream is None:
                _fail("control_pipes_unavailable")
            try:
                block = os.read(stream.fileno(), LIMIT + 1)
            except BlockingIOError:
                continue
            if block:
                if stream is child.stdout:
                    _fail("unexpected_foreground_output")
                self.log_bytes += len(block)
                if self.log_bytes > LIMIT:
                    _fail("control_log_limit")
                self._log(block)
        return True

    @staticmethod
    def _kill(child):
        certain = True
        for sig, wait in ((signal.SIGTERM, 0.5), (signal.SIGKILL, 2)):
            try:
                os.killpg(child.pid, sig)
            except ProcessLookupError:
                pass
            except OSError:
                certain = False
            try:
                child.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                pass
        try:
            os.killpg(child.pid, 0)
        except ProcessLookupError:
            pass
        except OSError:
            certain = False
        else:
            certain = False
        for stream in (child.stdin, child.stdout, child.stderr):
            if stream and not stream.closed:
                stream.close()
        return certain and child.poll() is not None

    def close(self):
        outcomes = [self._close_child(child) for child in list(self.children)]
        return all(outcomes)

    def _close_child(self, child):
        certain = self._kill(child)
        if certain:
            self.children.remove(child)
            if self.process is child:
                self.process = None
        return certain

    def record(self, request, proof):
        payload = {"schema_version": 1, "request": request, "proof": proof}
        path = self.proof_dir / (request["lease_id"] + ".json")
        runner.write_private(path, payload)
        return {"path": str(path), "sha256": hashlib.sha256(_file(path)).hexdigest()}


class VmLocalOwnerControl(OwnerControl):
    """The VM-resident owner: the installed host helper through non-interactive sudo, never a bridge.

    Local failures stay distinct (INT-097/100): a changed helper hash, a denied sudo and a host
    installation_changed refusal never surface as a generic bridge-unavailable code. The engine
    endpoint is the host's local relay socket, connected to directly with no forwarding.
    """

    def __init__(self, config, proof_dir, *, sudo=None):
        super().__init__(config, proof_dir)
        self.sudo = SUDO if sudo is None else sudo
        self._denied_tail = b""
        # The VM-local helper is one-shot: it prints the ready line and exits within
        # milliseconds, so the foreground read must accept an already-departed child.
        self.foreground_may_exit = True

    def _verify_helper(self):
        if hashlib.sha256(_file(self.config.carrier["control_helper"], executable=True)).hexdigest() \
                != self.config.carrier["control_helper_sha256"]:
            _fail("local_helper_mismatch")

    def _argv(self, operation):
        return [self.sudo, "-n", self.config.carrier["control_helper"], operation]

    def _spawn(self, operation, request):
        self._verify_helper()
        return super()._spawn(operation, request)

    def _log(self, raw):
        self._denied_tail = (self._denied_tail + raw)[-2048:]
        super()._log(raw)

    def _sudo_denied(self):
        return any(marker in self._denied_tail for marker in (
            b"a password is required", b"no password was provided", b"not allowed to execute"))

    def _classify(self, value):
        if isinstance(value, dict) and value.get("status") == "unavailable":
            codes = value.get("diagnostic_codes")
            if isinstance(codes, list) and "installation_changed" in codes:
                _fail("installation_changed")
        return value

    def _call(self, operation, request, *, cancel=lambda: False, timeout):
        try:
            value = super()._call(operation, request, cancel=cancel, timeout=timeout)
        except runner.ValidationError as error:
            if str(error) == "remote_engine_control_unavailable" and self._sudo_denied():
                _fail("sudo_denied")
            raise
        return self._classify(value)

    def _drain(self, child, *, timeout, cancel):
        """Read a one-shot child to its end; stdout beyond the ready line is extra output."""
        started, tail = time.monotonic(), bytearray()
        if child.stdout is None or child.stderr is None:
            _fail("control_pipes_unavailable")
        selector = selectors.DefaultSelector()
        selector.register(child.stdout, selectors.EVENT_READ, "stdout")
        selector.register(child.stderr, selectors.EVENT_READ, "stderr")
        try:
            while selector.get_map():
                if cancel():
                    raise runner.Interrupted("remote_engine_canceled")
                if time.monotonic() - started >= timeout:
                    _fail("control_timeout")
                for key, _ in selector.select(0.05):
                    block = os.read(key.fd, LIMIT + 1)
                    if not block:
                        selector.unregister(key.fileobj)
                    elif key.data == "stderr":
                        self.log_bytes += len(block)
                        if self.log_bytes > LIMIT:
                            _fail("control_log_limit")
                        self._log(block)
                    else:
                        tail.extend(block)
                        if len(tail) > LIMIT:
                            _fail("metadata_limit")
            try:
                child.wait(timeout=max(1.0, started + timeout - time.monotonic()))
            except subprocess.TimeoutExpired:
                _fail("control_timeout")
        finally:
            selector.close()
        return bytes(tail)

    def open(self, request, *, cancel, timeout):
        # The VM-local helper is one-shot by design (UPDATE-8): after the single ready line
        # the child must drain quietly and exit 0 - the lease lives in host state until the
        # exact stop, not in this process. A non-zero exit or extra output is a refusal.
        self.process = self._spawn("open", request)
        value = self._read(self.process, timeout=timeout, cancel=cancel, foreground=True)
        tail = self._drain(self.process, timeout=timeout, cancel=cancel)
        if self.process.returncode != 0 or tail:
            _fail("foreground_unavailable")
        return self._classify(value)

    def alive(self):
        # Liveness is the not-yet-cancelled run, the relay-socket identity the session
        # rechecks, and the host stall watchdog - never the departed one-shot helper.
        return True


@dataclass
class RemoteSession:
    work_timeout: float
    runtime: dict = field(default_factory=dict)
    cancel: object = None


@contextmanager
def remote_engine_session(config, check, *, execution, owner, cancel, remaining_seconds):
    """Keep exact remote cleanup inside the caller's existing admission lease."""
    ceiling = timeout_limit(config, check)
    _closed(execution, EXECUTION_FIELDS)
    if execution["repository_id"] != config.receipt["repository_id"] or execution["check_id"] != check["id"] or execution["check_digest"] != runner.digest(check):
        _fail("execution_binding_invalid")
    for key in ("execution_id", "request_id", "check_id"):
        runner.identifier(execution[key])
    for key in ("snapshot_id", "manifest_digest", "selection_digest", "check_digest"):
        _digest(execution[key])
    if not _finite(remaining_seconds):
        _fail("remaining_time_invalid")
    if type(check.get("timeout_seconds")) is not int or not 1 <= check["timeout_seconds"] <= ceiling:
        _fail("execution_limit_invalid")
    bound = stall_bound(config)
    if bound is not None:  # v2: no total, no work cap; only cleanup stays bounded
        total, work_seconds, cleanup_seconds = math.inf, math.inf, bound["cleanup_seconds"]
        if cancel():
            raise runner.Interrupted("remote_engine_canceled_or_expired")
    else:
        total = math.floor(min(check["timeout_seconds"], ceiling, remaining_seconds))
        cleanup_seconds = min(300, max(1, total // 10))
        work_seconds = min(7200, total - cleanup_seconds)
        if work_seconds < 1 or cancel():
            raise runner.Interrupted("remote_engine_canceled_or_expired")
    _recheck(config)
    local = owner_kind(config) == OWNER_KIND_VM_LOCAL
    parent_of, identity_of = (_parent_vm, _socket_identity_vm) if local else (_parent, _socket_identity)
    parent = parent_of(config.socket_path)
    if os.path.lexists(config.socket_path):
        _fail("socket_already_exists")
    request = {"schema_version": 2 if bound is not None else 1, "activation_receipt": config.receipt,
               "activation_sha256": config.carrier["activation_sha256"], "execution": dict(execution),
               "lease_id": uuid.uuid4().hex, "cleanup_seconds": cleanup_seconds}
    if bound is None:
        request["work_seconds"] = work_seconds
    session = RemoteSession(float(work_seconds))
    started = time.monotonic()
    opened = False
    ready = None
    validated_status = None
    validated_ready = None
    socket_identity = None
    proof = {"cleanup_confirmed": False, "open_attempted": False, "diagnostic_codes": []}
    def effective_cancel():
        try:
            return (cancel() or time.monotonic() - started >= total - cleanup_seconds or not owner.alive()
                    or parent_of(config.socket_path) != parent
                    or socket_identity is not None and identity_of(config.socket_path) != socket_identity)
        except (runner.ValidationError, OSError):
            return True
    session.cancel = effective_cancel
    try:
        # A control call, never the work. The bridge's fixed 30 s deadline does not bind the local
        # owner, which bounds itself (status tighter, open above the host's 300 s socket wait).
        status = owner.status(request, cancel=cancel, timeout=min(60 if local else 30, work_seconds))
        _response(status, request, config, statuses={"ready"})
        validated_status = status
        proof["status"] = status
        if cancel() or parent_of(config.socket_path) != parent or os.path.lexists(config.socket_path):
            _fail("socket_or_authority_changed")
        opened = True
        proof["open_attempted"] = True
        ready = owner.open(request, cancel=cancel,
                           timeout=min(VM_OPEN_BOUND_SECONDS if local else 30,
                                       max(1, work_seconds - (time.monotonic() - started))))
        _response(ready, request, config, statuses={"active"}, previous=status)
        validated_ready = ready
        proof["ready"] = ready
        if parent_of(config.socket_path) != parent:
            _fail("socket_parent_changed")
        socket_identity = identity_of(config.socket_path)
        if effective_cancel():
            raise runner.Interrupted("remote_engine_canceled")
        if bound is not None:
            session.work_timeout = math.inf
        else:
            session.work_timeout = min(work_seconds - (time.monotonic() - started),
                                       ready["budget"]["work_deadline_monotonic"] - ready["budget"]["observed_monotonic"])
        if session.work_timeout <= 0:
            raise runner.Interrupted("remote_engine_budget_expired")
        yield session
        if effective_cancel():
            raise runner.Interrupted("remote_engine_forward_lost_or_expired")
        if parent_of(config.socket_path) != parent or identity_of(config.socket_path) != socket_identity:
            _fail("socket_replaced")
    finally:
        stop = None
        try:
            if opened:
                stop_timeout = cleanup_seconds if bound is not None else max(0.1, min(cleanup_seconds, total - (time.monotonic() - started)))
                stop = owner.stop(request, timeout=stop_timeout)
                _response(stop, request, config, statuses={"terminal"}, previous=validated_ready or validated_status)
                proof["terminal"] = stop
        except BaseException as error:
            proof["diagnostic_codes"].append(str(error) if isinstance(error, runner.ValidationError) else "remote_engine_cleanup_unavailable")
        try:
            local_closed = owner.close()
            if local_closed is not True:
                _fail("local_forward_termination_unknown")
            if parent_of(config.socket_path) != parent:
                _fail("socket_parent_changed")
            if opened and os.path.lexists(config.socket_path):
                _fail("socket_cleanup_unconfirmed")
            proof["local_forward_closed"] = True
            proof["cleanup_confirmed"] = not opened or stop is not None and not proof["diagnostic_codes"]
        except BaseException as error:
            proof["diagnostic_codes"].append(str(error) if isinstance(error, runner.ValidationError) else "remote_engine_local_cleanup_unavailable")
        try:
            reference = owner.record(request, proof)
            session.runtime = {"remote_engine": runtime_identity(config), "remote_execution": {
                "lease_id": request["lease_id"], "engine_instance": stop.get("engine_instance") if stop else None,
                "budget_id": config.receipt["budget_id"], "engine_uri": config.receipt["engine_uri"],
                "cleanup_confirmed": proof["cleanup_confirmed"], "proof": reference,
                "elapsed_seconds": time.monotonic() - started}}
        except BaseException:
            proof["cleanup_confirmed"] = False
        if not proof["cleanup_confirmed"]:
            raise runner.UncertainTermination("remote_engine_cleanup_unknown")
