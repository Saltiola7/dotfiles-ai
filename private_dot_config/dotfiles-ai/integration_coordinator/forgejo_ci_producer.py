"""Validate a completed Forgejo candidate and publish its independent status."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile
from typing import Callable
from urllib import error, request
from uuid import uuid4

from . import core, forgejo, forgejo_ci as ci, forgejo_status, initiative_authority as authority
from . import initiative_ci, initiative_controller, initiative_repair, lifecycle, runtime
from .initiative_forgejo import CI_CREDENTIAL, CredentialDirectory, FixtureDelivery, Source

DEFINITION_PATH = ".forgejo/ci.json"
_PATH = "/usr/bin:/bin"
_GIT_ENV = {"PATH": _PATH, "LC_ALL": "C", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ATTR_NOSYSTEM": "1", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_ALLOW_PROTOCOL": "",
            "GIT_TERMINAL_PROMPT": "0"}
_DEFINITION_LIMIT = 16 * 1024


@dataclass(frozen=True, slots=True)
class Definition:
    cwd: str
    argv: tuple[str, ...]
    timeout_seconds: int

    @classmethod
    def parse(cls, raw: bytes, digest: str) -> Definition:
        if len(raw) > _DEFINITION_LIMIT or sha256(raw).hexdigest() != digest:
            raise core.Conflict("forgejo_ci_definition_changed")
        try:
            doc = lifecycle.object_value(json.loads(raw, object_pairs_hook=lifecycle.no_duplicates))
            if (doc.keys() != {"schema_version", "cwd", "argv", "timeout_seconds"}
                    or type(doc["schema_version"]) is not int or doc["schema_version"] != 1):
                raise ValueError
            cwd = lifecycle.text(doc["cwd"], 1024)
            path = PurePosixPath(cwd)
            if path.is_absolute() or ".." in path.parts or path.as_posix() != cwd:
                raise ValueError
            args = lifecycle.string_list(doc["argv"])
            if not 1 <= len(args) <= 128 or any(not arg or len(arg) > 4096 or "\0" in arg for arg in args):
                raise ValueError
            seconds = doc["timeout_seconds"]
            if type(seconds) is not int or not 1 <= seconds <= 3600:
                raise ValueError
            return cls(cwd, tuple(args), seconds)
        except (KeyError, ValueError, RecursionError):
            raise core.Invalid("forgejo_ci_definition_invalid") from None


def _git(*argv: str, output=None, extra: dict[str, str] | None = None) -> bytes:
    try:
        result = subprocess.run(["/usr/bin/git", *argv], stdout=output or subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, env={**_GIT_ENV, **(extra or {})},
                                timeout=60, check=True, umask=0o077)
    except (OSError, subprocess.SubprocessError):
        raise core.Unavailable("forgejo_ci_git_unavailable") from None
    return result.stdout or b""


def materialize(common: Path, head: str, tree: str, definition_digest: str, target: Path) -> Definition:
    """Export exactly the committed blobs, independent of worktree state and Git attributes."""
    core._oids((head, tree), 2, 2)
    core._digest(definition_digest)
    if len(tree) != len(head):
        raise core.Invalid("forgejo_ci_object_format_invalid")
    with tempfile.TemporaryDirectory(prefix="forgejo-ci-objects-") as tmp:
        git_dir = Path(tmp) / "store"
        algorithm = "sha1" if len(head) == 40 else "sha256"
        _git("init", "--quiet", "--bare", f"--object-format={algorithm}", str(git_dir))
        # The only borrowed input is the controller's verified local object store.
        env = {"GIT_ALTERNATE_OBJECT_DIRECTORIES": json.dumps(str(common / "objects"), ensure_ascii=False)}
        git = ("--git-dir", str(git_dir))
        if _git(*git, "rev-parse", "--verify", f"{head}^{{tree}}", extra=env).strip().decode("ascii") != tree:
            raise core.Conflict("forgejo_ci_tree_changed")
        entries = _git(*git, "ls-tree", "-rz", tree, extra=env).split(b"\0")
        if any(row.startswith(b"160000 ") for row in entries):
            raise core.Invalid("forgejo_ci_gitlink_unsupported")
        suffix = b"\t" + DEFINITION_PATH.encode("ascii")
        entry = next((row for row in entries if row.endswith(suffix)), b"")
        if not entry.startswith((b"100644 blob ", b"100755 blob ")):
            raise core.Conflict("forgejo_ci_definition_changed")
        spec = f"{tree}:{DEFINITION_PATH}"
        size = int(_git(*git, "cat-file", "-s", spec, extra=env))
        if size > _DEFINITION_LIMIT:
            raise core.Conflict("forgejo_ci_definition_changed")
        definition = Definition.parse(_git(*git, "cat-file", "blob", spec, extra=env), definition_digest)
        # The private store's highest-precedence attributes disable archive omissions and conversions.
        (git_dir / "info/attributes").write_text(
            "* -export-ignore -export-subst -text -filter -ident -working-tree-encoding\n", encoding="ascii")
        with tempfile.TemporaryFile() as archive:
            _git(*git, "archive", "--format=tar", head, extra=env, output=archive)
            archive.seek(0)
            try:
                with tarfile.open(fileobj=archive, mode="r|") as content:
                    content.extractall(target, filter="data")
            except (OSError, tarfile.TarError):
                raise core.Invalid("forgejo_ci_checkout_unavailable") from None
    cwd = (target / definition.cwd).resolve()
    if not cwd.is_relative_to(target.resolve()) or not cwd.is_dir():
        raise core.Invalid("forgejo_ci_working_directory_invalid")
    return definition


# Run with isolated system Python inside bubblewrap, before importing any checkout code.
# libseccomp resolves the native ABI and rejects other syscall architectures by default.
_ONE_CORE_WORKER = """\
import ctypes
import errno
import os
import sys

cpu = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})
seccomp = ctypes.CDLL("libseccomp.so.2")
seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
seccomp.seccomp_init.restype = ctypes.c_void_p
seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
seccomp.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
allow = 0x7fff0000
deny = 0x00050000 | errno.EPERM
ctx = seccomp.seccomp_init(allow)
if not ctx:
    sys.exit(1)
try:
    call = seccomp.seccomp_syscall_resolve_name(b"sched_setaffinity")
    if call < 0 or seccomp.seccomp_rule_add(ctx, deny, call, 0) or seccomp.seccomp_load(ctx):
        sys.exit(1)
finally:
    seccomp.seccomp_release(ctx)
if os.sched_getaffinity(0) != {cpu}:
    sys.exit(1)
try:
    os.sched_setaffinity(0, {cpu})
except PermissionError as exc:
    if exc.errno != errno.EPERM:
        raise
else:
    sys.exit(1)
os.write(1, b"ready")
os.dup2(2, 1)
os.execvp(sys.argv[1], sys.argv[1:])
"""


def validate(target: Path, definition: Definition, expires_at: int) -> str:
    """Run the validation in a Linux namespace without custody, credentials, home, or network."""
    backend = Path("/usr/bin/bwrap")
    try:
        info = backend.stat()
        if info.st_uid != 0 or info.st_mode & 0o6022:
            raise ValueError
    except (OSError, ValueError):
        raise core.Unavailable("forgejo_ci_worker_unavailable") from None
    timeout = min(definition.timeout_seconds, expires_at - datetime.now(timezone.utc).timestamp())
    if timeout <= 0:
        raise core.Unavailable("forgejo_ci_expired")
    with tempfile.TemporaryFile() as state, tempfile.TemporaryFile() as ready:
        try:
            run = subprocess.run(
                [str(backend), "--unshare-user", "--disable-userns", "--unshare-pid", "--unshare-ipc",
                 "--unshare-net", "--die-with-parent", "--new-session", "--cap-drop", "ALL",
                 "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
                 "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                 "--bind", str(target), "/checkout", "--chdir", str(Path("/checkout") / definition.cwd),
                 "--json-status-fd", str(state.fileno()), "--", "/usr/bin/python3", "-I", "-S",
                 "-c", _ONE_CORE_WORKER, *definition.argv],
                env={"HOME": "/tmp", "TMPDIR": "/tmp", "PATH": _PATH, "LC_ALL": "C.UTF-8"},
                stdin=subprocess.DEVNULL, stdout=ready, stderr=subprocess.DEVNULL,
                timeout=timeout, pass_fds=(state.fileno(),), check=False,
            )
        except subprocess.TimeoutExpired:
            if os.pread(ready.fileno(), 5, 0) != b"ready":
                raise core.Unavailable("forgejo_ci_worker_unavailable") from None
            return "error"
        except OSError:
            raise core.Unavailable("forgejo_ci_worker_unavailable") from None
        if os.pread(ready.fileno(), 5, 0) != b"ready":
            raise core.Unavailable("forgejo_ci_worker_unavailable")
        state.seek(0)
        try:
            status = [json.loads(line) for line in state.read(8192).splitlines()]
        except ValueError:
            raise core.Unavailable("forgejo_ci_worker_unavailable") from None
    if (not status or not isinstance(status[-1], dict) or status[-1].get("exit-code") != run.returncode):
        raise core.Unavailable("forgejo_ci_worker_unavailable")
    return "success" if run.returncode == 0 else "failure"


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class StatusPublisher:
    """Use only the independent CI credential for the enrolled repository."""

    def __init__(self, binding: forgejo.Binding, credentials: CredentialDirectory) -> None:
        self.binding, self.credentials = binding, credentials

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> forgejo.Response:
        headers = {"Accept": "application/json", "Authorization": "token " + self.credentials.token(CI_CREDENTIAL)}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = lifecycle.canonical(body)
        opener = request.build_opener(request.ProxyHandler({}), _NoRedirect())
        try:
            with opener.open(request.Request(self.binding.origin + path, data=data, headers=headers, method=method),
                             timeout=10) as response:
                raw = response.read(lifecycle.MAX_PRIVATE_BYTES + 1)
                if len(raw) > lifecycle.MAX_PRIVATE_BYTES:
                    raise ValueError
                return forgejo.Response(response.status, json.loads(raw, object_pairs_hook=lifecycle.no_duplicates),
                                        {key: value for key, value in response.headers.items()
                                         if key.casefold() in {"link", "x-total-count"}})
        except (error.URLError, TimeoutError, ValueError):
            raise core.Unavailable("forgejo_ci_status_unavailable") from None

    def verify_creator(self, check: ci.RequiredCheck) -> None:
        account = self.request("GET", "/api/v1/user")
        if (account.status != 200 or not isinstance(account.value, dict)
                or type(account.value.get("id")) is not int or account.value["id"] != check.creator_id):
            raise core.Conflict("forgejo_ci_status_creator_changed")

    def publish(self, subject: ci.Subject, check: ci.RequiredCheck, conclusion: str) -> int:
        path = f"/api/v1/repos/{self.binding.repository}/statuses/{subject.candidate.tested_oid}"
        response = self.request("POST", path, {"context": check.context, "state": conclusion})
        if response.status != 201 or not isinstance(response.value, dict):
            raise core.Unavailable("forgejo_ci_status_unproved")
        identifier = response.value.get("id")
        core._integer(identifier)
        for status in forgejo_status.read_statuses(self.binding, subject.candidate.tested_oid, self):
            if (status.id, status.context, status.creator_id, status.state) == (
                    identifier, check.context, check.creator_id, conclusion):
                return status.id
        raise core.Unavailable("forgejo_ci_status_unproved")


@dataclass(frozen=True, slots=True)
class Job:
    subject: ci.Subject
    check: ci.RequiredCheck

    @property
    def key(self) -> str:
        # This is also the standalone owner provider's execution lookup key.
        return sha256(core._canonical({"schema_version": 1, **asdict(self)})).hexdigest()


def producer_digest() -> str:
    return sha256(Path(__file__).read_bytes()).hexdigest()


def _timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Producer:
    """Persist immutable attempt claims/receipts and expose only the latest completed attempt."""

    def __init__(self, custody: lifecycle.Custody, publisher: StatusPublisher) -> None:
        self.custody, self.publisher = custody, publisher
        self.directory = custody.directory / "forgejo-ci"

    def receipt(self, job: Job, attempt: int) -> dict | None:
        return self._read(self.directory / job.key / f"attempt-{attempt}.json")

    def _read(self, path: Path) -> dict | None:
        try:
            return lifecycle.object_value(json.loads(self.custody._read(path),
                                                     object_pairs_hook=lifecycle.no_duplicates))
        except FileNotFoundError:
            return None

    def _expose(self, job: Job, execution: dict) -> None:
        """Atomically replace the private current view; history remains immutable."""
        raw = lifecycle.canonical({"schema_version": 1, "execution": execution})
        target = self.directory / (job.key + ".json")
        try:
            if self.custody._read(target) == raw:
                return
        except FileNotFoundError:
            pass
        fd, name = tempfile.mkstemp(dir=self.directory)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, target)
        finally:
            Path(name).unlink(missing_ok=True)

    def run(self, job: Job, checkout: Path, source: Source, authorize: Callable[[], int], *,
            predecessor: runtime.Invocation | None = None) -> dict:
        subject, check = job.subject, job.check
        candidate = subject.candidate
        if (subject.binding != self.publisher.binding or check.producer_digest != producer_digest()
                or (candidate.base, candidate.head, candidate.tested_oid, candidate.tree)
                != (source.base, source.head, source.head, source.tree)):
            raise core.Conflict("forgejo_ci_candidate_changed")
        attempt = 1 if predecessor is None else predecessor.attempt + 1
        if attempt not in (1, 2):
            raise core.Conflict("forgejo_ci_attempt_unavailable")
        with authority.initiative_effect_lock(self.custody, job.key):
            if predecessor is None:
                # A later retry remains the active attempt after controller restarts.
                newer = self.receipt(job, 2)
                if newer is not None:
                    self._expose(job, newer)
                    return newer
            else:
                earlier = self.receipt(job, 1)
                if (earlier is None or earlier["invocation"] != asdict(predecessor)
                        or earlier["receipts"][0]["conclusion"] != "error"):
                    raise core.Conflict("forgejo_ci_predecessor_changed")
            existing = self.receipt(job, attempt)
            if existing is not None:
                self._expose(job, existing)
                return existing
            directory = self.directory / job.key
            claim = directory / f"claim-{attempt}.json"
            if self._read(claim) is not None:
                raise core.Ambiguous("forgejo_ci_attempt_already_claimed")
            expires_at = authorize()
            with tempfile.TemporaryDirectory(prefix="forgejo-ci-checkout-") as path:
                target = Path(path)
                if checkout.resolve(strict=True) != checkout:
                    raise core.Conflict("forgejo_ci_checkout_changed")
                common = Path(_git("-C", str(checkout), "rev-parse", "--path-format=absolute",
                                   "--git-common-dir").decode("utf-8").strip())
                if common != self.custody.common:
                    raise core.Conflict("forgejo_ci_checkout_changed")
                definition = materialize(common, candidate.head, candidate.tree, check.definition_digest, target)
                started = _timestamp()
                conclusion = validate(target, definition, expires_at)
            invocation = runtime.Invocation(int(job.key[:12], 16) or 1, attempt, uuid4().hex, check.definition_digest)
            self.publisher.verify_creator(check)
            if datetime.now(timezone.utc).timestamp() >= min(expires_at, authorize()):
                raise core.Unavailable("forgejo_ci_expired")
            self.custody._write(claim, lifecycle.canonical({"invocation": asdict(invocation), "conclusion": conclusion}))
            status_id = self.publisher.publish(subject, check, conclusion)
            completed = _timestamp()
            execution = {"subject": asdict(subject), "context": check.context, "producer_digest": check.producer_digest,
                         "invocation": asdict(invocation), "phase": "completed", "started_at": started,
                         "receipts": [{"subject": asdict(subject), "context": check.context,
                                       "producer_digest": check.producer_digest, "invocation": asdict(invocation),
                                       "status_id": status_id, "executed": True, "conclusion": conclusion,
                                       "completed_at": completed, "provider": "forgejo"}]}
            self.custody._write(directory / f"attempt-{attempt}.json", lifecycle.canonical(execution))
            self._expose(job, execution)
            return execution


class ConsumerCI:
    """Bind initial validation and the existing one-retry grant route to local Build custody."""

    def __init__(self, delivery: FixtureDelivery, producer: Producer) -> None:
        self.delivery, self.producer = delivery, producer

    def _native_source(self, activation: initiative_controller.Activation) -> tuple[Source, ci.Subject, int] | None:
        data = self.delivery._admission_data(activation)
        if data is None or self.delivery._read(activation, "merge-claim") is not None:
            return None
        source, number, pull_id = data
        self.delivery._open_pull(source, number, pull_id)
        intent = self.delivery._expected_candidate(source, number, pull_id)
        return source, intent.subject, pull_id

    def initial(self, activation: initiative_controller.Activation) -> None:
        native = self._native_source(activation)
        if native is None:
            return
        source, subject, pull_id = native

        def authorize() -> int:
            self.delivery._open_pull(source, subject.pull_number, pull_id)
            return self.delivery._authorize_source(activation, source, "admit")

        for check in self.delivery.fixture.plan.checks:
            self.producer.run(Job(subject, check), Path(activation.launch.checkout), source, authorize)

    def retry_qualification(self) -> str:
        if any(check.producer_digest != producer_digest() for check in self.delivery.fixture.plan.checks):
            raise core.Conflict("forgejo_ci_producer_changed")
        return lifecycle.digest({"kind": "forgejo-local-ci-retry", "producer_digest": producer_digest(),
                                 "plan_digest": core.identity(self.delivery.fixture.plan)})

    def _predecessor(self, activation: initiative_controller.Activation,
                     failure: initiative_repair.Failure) -> tuple[Source, Job, dict] | None:
        native = self._native_source(activation)
        if native is None:
            return None
        source, subject, _ = native
        if failure.attempt != 1 or failure.candidate != initiative_ci.Candidate.exact(subject.candidate):
            return None
        for check in self.delivery.fixture.plan.checks:
            if (failure.producer_digest, failure.definition_digest) != (check.producer_digest, check.definition_digest):
                continue
            job = Job(subject, check)
            execution = self.producer.receipt(job, 1)
            if execution is None or core.identity(runtime.Invocation(**execution["invocation"])) != failure.invocation_digest:
                continue
            receipt = execution["receipts"][0]
            if receipt["conclusion"] != "error":  # Only an infrastructure failure qualifies for this route.
                return None
            identity = sha256(core._canonical({
                "kind": "forgejo_initiative_failure", "subject": core.identity(subject), "context": check.context,
                "status_id": receipt["status_id"], "producer": check.producer_digest,
                "invocation": failure.invocation_digest, "conclusion": receipt["conclusion"],
                "completed_at": receipt["completed_at"],
            })).hexdigest()
            if identity == failure.receipt_digest:
                return source, job, execution
        return None

    def retry_correction(self, activation: initiative_controller.Activation,
                         failure: initiative_repair.Failure) -> str | None:
        if self._predecessor(activation, failure) is None:
            return None
        return lifecycle.digest({"failure": asdict(failure), "activation": activation.activation_id,
                                 "qualification": self.retry_qualification()})

    def retry_verify(self, activation: initiative_controller.Activation, retry: initiative_repair.Request) -> bool:
        return (retry.qualification_digest == self.retry_qualification()
                and retry.correction.kind == initiative_repair.INFRASTRUCTURE
                and (retry.activation_id, retry.grant_id, retry.slice_id)
                == (activation.activation_id, activation.grant_id, activation.slice_id)
                and self.retry_correction(activation, retry.failure) == retry.correction.proof_digest)

    def retry_submit(self, activation: initiative_controller.Activation, retry: initiative_repair.Request,
                     expires_at: str) -> dict | None:
        found = self._predecessor(activation, retry.failure)
        if found is None or not self.retry_verify(activation, retry):
            return None
        source, job, old = found
        until = int(lifecycle.initiative_time(expires_at).timestamp())

        def authorize() -> int:
            if (self.delivery.custody.optional_link("initiative_revocation", activation.grant_id) is not None
                    or datetime.now(timezone.utc).timestamp() >= until
                    or self.delivery.source(activation) != source or not self.retry_verify(activation, retry)):
                raise core.Unavailable("forgejo_ci_retry_authority_changed")
            return until

        new = self.producer.run(job, Path(activation.launch.checkout), source, authorize,
                                predecessor=runtime.Invocation(**old["invocation"]))
        return self._outcome(job, old, new, retry)

    def retry_readback(self, activation: initiative_controller.Activation, retry: initiative_repair.Request) -> dict | None:
        found = self._predecessor(activation, retry.failure)
        if found is None or not self.retry_verify(activation, retry):
            return None
        _, job, old = found
        new = self.producer.receipt(job, 2)
        return None if new is None else self._outcome(job, old, new, retry)

    @staticmethod
    def _outcome(job: Job, old: dict, new: dict, retry: initiative_repair.Request) -> dict:
        receipt = old["receipts"][0]
        return {"schema_version": 1, "request_digest": core.identity(retry), "candidate": asdict(retry.failure.candidate),
                "subject_digest": core.identity(job.subject), "context": job.check.context,
                "producer_digest": job.check.producer_digest, "status_id": receipt["status_id"],
                "conclusion": receipt["conclusion"], "completed_at": receipt["completed_at"],
                "predecessor": old["invocation"], "successor": new["invocation"]}
