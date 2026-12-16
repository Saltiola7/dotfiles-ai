"""Managed delivery to one separately qualified, private Forgejo fixture.

Recipe schema 5 enrolls one real repository with the same controller. Its
consumer block adapts the provider program, the child environment, the pull
request title, the merge grant, the review rule and the server trust; everything
else stays.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import re
import stat
from typing import Protocol

from . import core, forgejo, forgejo_ci as ci, forgejo_merge as merge
from . import initiative_ci, initiative_controller as controller, lifecycle as l, runtime as r
from .initiative_authority import initiative_effect_lock


_FIXTURE_PROGRAM = "forgejo-fixture-provider.py"
_CONSUMER_KIND = "consumer"
_CONSUMER_FIELDS = frozenset({"kind", "provider_program", "pull_request_title", "credentials", "server"})
_PROVIDER_PROGRAM = re.compile(r"[a-z][a-z0-9_]*\.py")
_STANDARD_PORT_ORIGIN = re.compile(r"(https://[a-z0-9.-]+):443")
_CREDENTIAL_BYTES = 64 * 1024
# The exact child environment of the provider program: no home, no credentials, nothing inherited.
# A consumer's bridge adds one variable, CREDENTIAL_VARIABLE: its service credential directory path.
_FIXTURE_ENVIRONMENT = {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C",
                        "PYTHONIOENCODING": "utf-8"}
_CONSUMER_ENVIRONMENT = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "PYTHONIOENCODING": "utf-8"}


def package_directory() -> Path:
    """The coordinator package directory, where managed provider programs are maintained."""
    return Path(__file__).resolve().parent


def package_program(name: str) -> bytes:
    """Read one managed package program as a bounded regular file; a link is not a program."""
    try:
        descriptor = os.open(package_directory() / name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        try:
            info = os.fstat(descriptor)
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                program = stream.read(l.MAX_PRIVATE_BYTES + 1)
        finally:
            os.close(descriptor)
    except OSError:
        raise ValueError("initiative_forgejo_provider_unavailable") from None
    if not stat.S_ISREG(info.st_mode) or len(program) > l.MAX_PRIVATE_BYTES:
        raise ValueError("initiative_forgejo_provider_unavailable")
    return program


@dataclass(frozen=True, slots=True)
class Fixture:
    """One enrolled Forgejo target as the fixture recipes record it."""

    target: merge.MergeTarget
    operator_id: int
    root_oid: str
    plan: ci.CheckPlan
    bridge_digest: str
    draft_prefixes: tuple[str, ...]

    @property
    def binding(self) -> forgejo.Binding:
        return self.target.binding

    @property
    def target_ref(self) -> str:
        return self.target.target_ref

    @property
    def repository(self) -> dict[str, object]:
        return {"provider": "forgejo", "origin": self.binding.origin, "repository": self.binding.repository}

    @property
    def digest(self) -> str:
        return core.identity(self)

    @property
    def consumer(self) -> Consumer | None:
        """The real-repository adaptation; a fixture recipe has none."""
        return None

    @property
    def environment(self) -> dict[str, str]:
        """The exact child environment of the provider program."""
        return dict(_FIXTURE_ENVIRONMENT)

    def title(self, source: Source) -> str:
        return publication_title(source)

    def program(self, custody: l.Custody) -> bytes:
        """The byte-pinned provider program: the fixture owner's script in private custody."""
        return custody._read(custody.directory / _FIXTURE_PROGRAM)


@dataclass(frozen=True, slots=True)
class Credentials:
    """Paths of the two operator-created credential files. A recipe never reads their bytes."""

    operator: str
    ci: str


@dataclass(frozen=True, slots=True)
class Server:
    """The existing SSH trust to the Forgejo owner: account, port, and the paths of one identity file
    and one pinned host-key file. The managed provider reaches the grant writer through it."""

    account: str
    port: int
    identity: str
    known_hosts: str


# The two credential IDs of a consumer's transient user service, and the one variable its
# provider program receives about them: the directory path, never a token value.
OPERATOR_CREDENTIAL = "forgejo-operator"
CI_CREDENTIAL = "forgejo-ci"
CREDENTIAL_NAMES = frozenset({OPERATOR_CREDENTIAL, CI_CREDENTIAL})
CREDENTIAL_VARIABLE = "DBSCTR_CREDENTIALS_DIRECTORY"
_TOKEN_BYTES = 4096
_DIRECTORY_INVALID = "initiative_forgejo_credential_directory_invalid"
_TOKEN_UNAVAILABLE = "initiative_forgejo_credential_unavailable"


def credential_root() -> Path:
    """The service manager's per-user credential root; one user unit's directory lies directly below it."""
    return Path("/run/user") / str(os.getuid()) / "credentials"


def credential_directory(variable: str = CREDENTIAL_VARIABLE) -> "CredentialDirectory":
    """Bind the service credential directory a process was given by path through `variable`."""
    try:
        return CredentialDirectory(os.environ[variable])
    except KeyError:
        raise ValueError(_DIRECTORY_INVALID) from None


class CredentialDirectory:
    """The in-memory directory a service manager fills from the two encrypted credentials.

    Binding checks the directory and lists its names; it reads no token. Each of the two
    names is opened once, when a caller first needs it, and the token then stays in this
    process's memory. Nothing here decrypts: the service manager already did, and only this
    user can read the result. No error or representation carries a path or a token.
    """

    __slots__ = ("path", "names", "_tokens")

    def __init__(self, location: str, names: "frozenset[str] | tuple[str, ...]" = CREDENTIAL_NAMES) -> None:
        self._tokens: dict[str, str] = {}
        self.path, self.names = self._bind(location, frozenset(names))

    @staticmethod
    def _bind(location: object, expected: frozenset[str]) -> tuple[Path, tuple[str, ...]]:
        try:
            if not isinstance(location, str) or not 0 < len(location) <= 4096:
                raise ValueError()
            path, root = Path(location), credential_root()
            # Absolute, canonical, no parent reference or link, and exactly one unit below the root.
            if (not path.is_absolute() or path.as_posix() != location or ".." in path.parts
                    or path.parent != root or not path.name.endswith(".service")
                    or any(ord(character) < 33 for character in path.name)
                    or path.resolve(strict=True) != path):
                raise ValueError()
            for ancestor in (root.parent, root, path):
                info = ancestor.lstat()
                if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
                    raise ValueError()
            if stat.S_IMODE(path.lstat().st_mode) != 0o500:
                raise ValueError()
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | os.O_CLOEXEC)
            try:
                names = tuple(sorted(os.listdir(descriptor)))
            finally:
                os.close(descriptor)
        except (OSError, RuntimeError, ValueError, TypeError):
            raise ValueError(_DIRECTORY_INVALID) from None
        if not expected or set(names) != expected:
            raise ValueError(_DIRECTORY_INVALID)
        return path, names

    def token(self, name: str) -> str:
        """One token of this directory: read when first needed and then kept for this process."""
        if name not in self.names:
            raise ValueError("initiative_forgejo_credential_name_invalid")
        if name not in self._tokens:
            self._tokens[name] = self._read(name)
        return self._tokens[name]

    def _read(self, name: str) -> str:
        try:
            parent = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | os.O_CLOEXEC)
            try:
                descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
            finally:
                os.close(parent)
            with os.fdopen(descriptor, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid()
                        or stat.S_IMODE(info.st_mode) != 0o400 or not 0 < info.st_size <= _TOKEN_BYTES + 2):
                    raise ValueError()
                raw = stream.read(_TOKEN_BYTES + 3)
                if len(raw) != info.st_size:
                    raise ValueError()
            # One terminal line end from enrollment is not part of the token.
            token = raw.removesuffix(b"\r\n").removesuffix(b"\n").decode("utf-8")
        except (OSError, UnicodeDecodeError, ValueError):
            raise ValueError(_TOKEN_UNAVAILABLE) from None
        if not 0 < len(token) <= _TOKEN_BYTES or not all(33 <= ord(character) < 127 for character in token):
            raise ValueError(_TOKEN_UNAVAILABLE)
        return token


@dataclass(frozen=True, slots=True)
class Consumer(Fixture):
    """The schema 5 block of one real repository: the same enrollment, adapted."""

    provider_program: str
    credentials: Credentials
    pull_request_title: str | None = None

    @property
    def consumer(self) -> Consumer:
        return self

    @property
    def environment(self) -> dict[str, str]:
        return dict(_CONSUMER_ENVIRONMENT)

    def title(self, source: Source) -> str:
        return self.pull_request_title or publication_title(source)

    def program(self, custody: l.Custody) -> bytes:
        return package_program(self.provider_program)


@dataclass(frozen=True, slots=True, kw_only=True)
class ServerConsumer(Consumer):
    """A consumer with explicit SSH trust for the managed owner-side provider."""

    server: Server


def parse_fixture(raw: object, *, consumer: bool = False) -> Fixture:
    """Validate one enrolled Forgejo block; only a schema 5 recipe admits the consumer fields."""
    value = l.object_value(raw)
    fields = {"binding", "target_ref", "root_oid", "actor_id", "operator_id", "guard_digest",
              "dispatcher_digest", "policy_digest", "checks", "bridge_digest", "draft_prefixes"}
    if consumer:
        required, admitted = fields | _CONSUMER_FIELDS - {"pull_request_title", "server"}, fields | _CONSUMER_FIELDS
    else:
        required = admitted = fields
    if not required <= set(value) <= admitted:
        raise ValueError("initiative_forgejo_fixture_invalid")
        raise ValueError("initiative_forgejo_fixture_invalid")
    binding_doc = l.object_value(value["binding"])
    if set(binding_doc) != {"origin", "repository", "repository_id", "git_account", "api_account", "version"}:
        raise ValueError("initiative_forgejo_binding_invalid")
    if consumer:
        binding_doc = {**binding_doc, "origin": _standard_origin(binding_doc["origin"])}
    binding = forgejo.Binding(**binding_doc)
    # The same native adapter validates the approved origin, repository, IDs and version.
    forgejo._validate_binding(binding)
    core._oid(value["root_oid"])
    for key in ("actor_id", "operator_id"):
        core._integer(value[key])
    for key in ("guard_digest", "dispatcher_digest", "policy_digest", "bridge_digest"):
        core._digest(value[key])
    target = merge.MergeTarget(binding, value["target_ref"], value["actor_id"],
                               value["guard_digest"], value["dispatcher_digest"])
    raw_checks = value["checks"]
    if not isinstance(raw_checks, list) or not 1 <= len(raw_checks) <= 512:
        raise ValueError("initiative_forgejo_checks_invalid")
    checks = tuple(ci.RequiredCheck(**l.object_value(check)) for check in raw_checks)
    plan = ci.CheckPlan(binding, target.target_ref, value["policy_digest"], checks)
    if {target.actor_id, value["operator_id"]} & {check.creator_id for check in checks}:
        raise ValueError("initiative_forgejo_producer_not_independent")
    prefixes = tuple(l.string_list(value["draft_prefixes"]))
    core._tuple(prefixes, str, 16, 1)
    if len({item.casefold() for item in prefixes}) != len(prefixes):
        raise ValueError("initiative_forgejo_draft_prefixes_invalid")
    for prefix in prefixes:
        forgejo._title(prefix, 64)
    enrolled = (target, value["operator_id"], value["root_oid"], plan, value["bridge_digest"], prefixes)
    if not consumer:
        return Fixture(*enrolled)
    if value["kind"] != _CONSUMER_KIND:
        raise ValueError("initiative_forgejo_consumer_invalid")
    program = _provider_program(value["provider_program"])
    credentials = _credentials(value["credentials"])
    title = _pull_request_title(value["pull_request_title"], prefixes) if "pull_request_title" in value else None
    if "server" in value:
        return ServerConsumer(*enrolled, program, credentials, title, server=_server(value["server"]))
    if program == "forgejo_provider.py":
        raise ValueError("initiative_forgejo_server_invalid")
    return Consumer(*enrolled, program, credentials, title)


def _standard_origin(origin: object) -> object:
    """A consumer may spell the standard HTTPS port; its canonical spelling is bound, as typed identities are."""
    match = _STANDARD_PORT_ORIGIN.fullmatch(origin) if isinstance(origin, str) else None
    return match[1] if match is not None else origin


def _provider_program(value: object) -> str:
    """A managed module that exists as a regular file in the coordinator package."""
    try:
        name = l.text(value, 256)
    except ValueError:
        raise ValueError("initiative_forgejo_provider_invalid") from None
    if _PROVIDER_PROGRAM.fullmatch(name) is None:
        raise ValueError("initiative_forgejo_provider_invalid")
    package_program(name)
    return name


def _server(value: object) -> Server:
    """The SSH trust to the Forgejo owner. Its two files are owner-only like credentials; their bytes are never read."""
    try:
        fields = l.object_value(value)
        if set(fields) != {"account", "port", "identity", "known_hosts"}:
            raise ValueError("initiative_forgejo_server_invalid")
        account = l.text(fields["account"], 127)
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,126}", account) is None:
            raise ValueError("initiative_forgejo_server_invalid")
        port = fields["port"]
        if type(port) is not int or not 0 < port <= 65535:
            raise ValueError("initiative_forgejo_server_invalid")
        return Server(account, port, _credential(fields["identity"]), _credential(fields["known_hosts"]))
    except (TypeError, ValueError, OSError):
        raise ValueError("initiative_forgejo_server_invalid") from None


def _pull_request_title(value: object, prefixes: tuple[str, ...]) -> str:
    """A printable native title of 1 to 120 characters that no draft prefix would mark."""
    try:
        title = forgejo._title(value, 120)
    except ValueError:
        raise ValueError("initiative_forgejo_title_invalid") from None
    if not title.isprintable() or forgejo._draft_prefix(title, prefixes):
        raise ValueError("initiative_forgejo_title_invalid")
    return title


def _credentials(value: object) -> Credentials:
    try:
        fields = l.object_value(value)
        if set(fields) != {"operator", "ci"}:
            raise ValueError("initiative_forgejo_credential_invalid")
        return Credentials(_credential(fields["operator"]), _credential(fields["ci"]))
    except (TypeError, ValueError, OSError):
        raise ValueError("initiative_forgejo_credential_invalid") from None


def _credential(value: object) -> str:
    """The path of one operator-created credential: owner-only, regular, at most 64 KiB, no link in the path."""
    name = l.text(value, 4096)
    path = Path(name)
    if not path.is_absolute() or path.as_posix() != name or ".." in path.parts:
        raise ValueError("initiative_forgejo_credential_invalid")
    for component in (*reversed(path.parents), path):
        info = component.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise ValueError("initiative_forgejo_credential_invalid")
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > _CREDENTIAL_BYTES):
        raise ValueError("initiative_forgejo_credential_invalid")
    return name


@dataclass(frozen=True, slots=True)
class Source:
    ref: str
    base: str
    head: str
    tree: str
    entries: tuple[r.SourceEntry, ...]
    record_digest: str

    def __post_init__(self) -> None:
        forgejo._branch(self.ref)
        core._oid(self.tree)
        core._digest(self.record_digest)
        core._tuple(self.entries, r.SourceEntry, 1024, 1)
        core._oids((self.base, *(entry.oid for entry in self.entries)), 1025, 2)
        core._require(self.head == self.entries[-1].oid and any(entry.gates for entry in self.entries),
                      "initiative_forgejo_source_interval_invalid")
        core._require(all(len(oid) == len(self.head) for oid in (self.tree, self.base, *(e.oid for e in self.entries))),
                      "mixed_oid_formats")

    @classmethod
    def load(cls, raw: dict) -> Source:
        return cls(raw["ref"], raw["base"], raw["head"], raw["tree"],
                   tuple(r.SourceEntry(row["oid"], row["kind"], tuple(row["gates"])) for row in raw["entries"]),
                   raw["record_digest"])


def publication_title(source: Source) -> str:
    return f"DBSCTR candidate {source.head[:12]}"


class Ports(forgejo.Transport, merge.Objects, ci.ReceiptReader, Protocol):
    def request(self, method: str, path: str, body: dict[str, object] | None = None, *,
                expires_at: int | None = None, expected_base: str | None = None,
                expected_head: str | None = None) -> forgejo.Response: ...

    def push(self, checkout: str, ref: str, oid: str, expires_at: int) -> None: ...

    def preconditions(self, intent: merge.MergeIntent, reservation: r.NativeReservation,
                      activation: controller.Activation, expires_at: int) -> merge.MergePreconditions | None: ...


class _FencedTransport:
    def __init__(self, ports: Ports, source: Source, deadline: Callable[[], int | None]) -> None:
        self.ports, self.source, self.deadline = ports, source, deadline
        self.binding = ports.binding

    def request(self, method: str, path: str, body: dict[str, object] | None = None) -> forgejo.Response:
        if method == "GET":
            return self.ports.request(method, path, body)
        until = self.deadline()
        if until is None or int(datetime.now(UTC).timestamp()) >= until:
            raise core.Unavailable("initiative_forgejo_write_expired")
        return self.ports.request(method, path, body, expires_at=until,
                                  expected_base=self.source.base, expected_head=self.source.head)


class FixtureDelivery:
    """Use private per-activation claims with the existing provider adapters."""

    def __init__(self, custody: l.Custody, fixture: Fixture, ports: Ports,
                 source: Callable[[controller.Activation], Source | None],
                 authorize: Callable[[controller.Activation, str], int]) -> None:
        self.custody, self.fixture, self.ports = custody, fixture, ports
        self.source, self.authorize = source, authorize

    def _path(self, activation: controller.Activation, kind: str):
        expected = controller.Target(self.fixture.binding.origin, self.fixture.binding.repository,
                                     self.fixture.target_ref)
        if not activation.managed or activation.target != expected:
            raise core.Conflict("initiative_forgejo_target_changed")
        return self.custody.directory / "forgejo-initiative" / activation.activation_id / f"{kind}.json"

    def _read(self, activation: controller.Activation, kind: str) -> dict | None:
        path = self._path(activation, kind)
        try:
            raw = self.custody._read(path)
        except FileNotFoundError:
            if path.is_symlink():
                raise core.Invalid("initiative_forgejo_custody_invalid") from None
            return None
        except (ValueError, OSError):
            raise core.Invalid("initiative_forgejo_custody_invalid") from None
        try:
            value = l.object_value(json.loads(raw, object_pairs_hook=l.no_duplicates))
            if set(value) != {"activation", "fixture", "value"} or (
                    value["activation"], value["fixture"]) != (activation.activation_id, self.fixture.digest):
                raise ValueError("initiative_forgejo_custody_changed")
            return l.object_value(value["value"])
        except (ValueError, KeyError):
            raise core.Invalid("initiative_forgejo_custody_invalid") from None

    def _write(self, activation: controller.Activation, kind: str, value: dict) -> None:
        try:
            self.custody._write(self._path(activation, kind), l.canonical({
                "activation": activation.activation_id, "fixture": self.fixture.digest, "value": value,
            }))
        except (ValueError, OSError):
            raise core.Unavailable("initiative_forgejo_custody_write_unavailable") from None

    def _read_source(self, activation: controller.Activation) -> Source | None:
        data = self._read(activation, "source")
        if data is None:
            return None
        try:
            source = Source.load(data)
        except (KeyError, TypeError, ValueError):
            raise core.Invalid("initiative_forgejo_source_invalid") from None
        if l.canonical(asdict(source)) != l.canonical(data):
            raise core.Invalid("initiative_forgejo_source_changed")
        return source

    def _admission_data(self, activation: controller.Activation) -> tuple[Source, int, int] | None:
        data = self._read(activation, "admission")
        if data is None:
            return None
        source = self._read_source(activation)
        if source is None or set(data) != {"source", "number", "pull_id"} or data["source"] != core.identity(source):
            raise core.Invalid("initiative_forgejo_admission_unbound")
        core._integer(data["number"])
        core._integer(data["pull_id"])
        return source, data["number"], data["pull_id"]

    def observe_admission(self, activation: controller.Activation) -> controller.Admission | None:
        data = self._admission_data(activation)
        if data is None:
            return None
        source, number, pull_id = data
        digest = l.digest({"activation": activation.activation_id, "fixture": self.fixture.digest,
                                "source": core.identity(source), "number": number, "pull_id": pull_id})
        return controller.Admission(activation.activation_id, activation.target, digest[:32],
                                    l.digest({"admission": digest})[:32], digest)

    def _expected_candidate(self, source: Source, number: int, pull_id: int) -> merge.MergeIntent:
        binding = self.fixture.binding
        series = r.SourceSeries(binding.repository, number, source.base, source.head, source.entries,
                                source.record_digest)
        projection = r.Projection(core.identity(series), source.base, source.head,
            tuple(core.CommitPair(item.oid, item.oid) for item in source.entries), source.record_digest)
        parent = source.entries[-2].oid if len(source.entries) > 1 else source.base
        candidate = r.Candidate(1, projection.source_digest, core.identity(projection), source.head,
                                source.base, source.head, (parent,), source.tree,
                                core.identity(self.fixture.plan), self.fixture.plan.policy_digest)
        return merge.MergeIntent(self.fixture.target, ci.Subject(binding, self.fixture.target_ref, number, candidate),
                                 source.ref, projection, pull_id)

    def _verify_source(self, source: Source) -> None:
        previous = source.base
        for entry in source.entries:
            commit = self.ports.commit(self.fixture.binding, entry.oid)
            if commit.oid != entry.oid or commit.parents != (previous,):
                raise core.Conflict("initiative_forgejo_source_not_linear")
            previous = entry.oid
        if commit.tree != source.tree:
            raise core.Conflict("initiative_forgejo_source_tree_changed")

    def _candidate(self, source: Source, number: int, pull_id: int) -> merge.MergeIntent:
        self._verify_source(source)
        return self._expected_candidate(source, number, pull_id)

    def _confirmed_admission(self, activation: controller.Activation,
                             admission: controller.Admission) -> tuple[Source, int, int] | None:
        data = self._admission_data(activation)
        if data is not None and self.observe_admission(activation) != admission:
            raise core.Conflict("initiative_forgejo_admission_changed")
        return data

    def _open_pull(self, source: Source, number: int, pull_id: int) -> forgejo.PullRequest:
        binding = self.fixture.binding
        if (self.ports.ref(binding, self.fixture.target_ref), self.ports.ref(binding, source.ref)) != (
                source.base, source.head):
            raise core.Conflict("initiative_forgejo_candidate_refs_changed")
        publication = self._publication(source)
        native = forgejo._object(forgejo._get(self.ports, f"{forgejo._endpoint(publication)}/{number}").value)
        pull = forgejo._readback_row(publication, native, number)
        author = forgejo._object(native.get("user")).get("id")
        if (type(native.get("id")) is not int or native["id"] != pull_id
                or type(author) is not int or author != self.fixture.target.actor_id):
            raise core.Conflict("initiative_forgejo_admitted_pull_changed")
        return pull

    def _assess_open_pull(self, intent: merge.MergeIntent, source: Source, *,
                          observed_at: datetime) -> tuple[ci.Assessment, forgejo.PullRequest]:
        pull = self._open_pull(source, intent.subject.pull_number, intent.pull_request_id)
        self._verify_source(source)
        assessment = ci.assess_ci(intent.subject, self.fixture.plan, self.ports, self.ports,
                                  observed_at=observed_at)
        return assessment, pull

    def observe_ci(self, activation: controller.Activation, admission: controller.Admission,
                   read_at: int) -> initiative_ci.Observation | None:
        """Read CI for the admitted exact native candidate. No protected effect is authorized here."""
        data = self._confirmed_admission(activation, admission)
        if data is None:
            return None
        intent = self._expected_candidate(*data)
        candidate = initiative_ci.Candidate.exact(intent.subject.candidate)
        try:
            assessment, pull = self._assess_open_pull(intent, data[0], observed_at=datetime.fromtimestamp(read_at, UTC))
        except core.Conflict:
            return initiative_ci.Observation(candidate, "stale", "native_candidate_changed", read_at, "stale")
        except (OSError, core.Unavailable, core.Ambiguous):
            return initiative_ci.Observation(candidate, "unavailable", "native_ci_read_unavailable",
                                             read_at, "unavailable")
        except core.Invalid:
            return initiative_ci.Observation(candidate, "unavailable", "native_ci_read_untrusted",
                                             read_at, "untrusted")
        observation = ci.initiative_observation(assessment, read_at=read_at)
        if observation.diagnostic_url is None and len(pull.url) <= 512:
            observation = replace(observation, diagnostic_url=pull.url)
        return observation

    def retry_assessment(self, activation: controller.Activation, admission: controller.Admission, *,
                         observed_at: datetime) -> ci.Assessment | None:
        """Read current retry evidence while a claimed merge still blocks any retry."""
        data = self._confirmed_admission(activation, admission)
        if data is None or self._read(activation, "merge-claim") is not None:
            return None
        source, number, pull_id = data
        if source.base != activation.launch.base_head or source.ref == self.fixture.target_ref:
            raise core.Conflict("initiative_forgejo_source_unbound")
        intent = self._expected_candidate(*data)
        assessment, _ = self._assess_open_pull(intent, source, observed_at=observed_at)
        if self._read(activation, "merge-claim") is not None:
            return None
        self._open_pull(source, number, pull_id)
        return assessment if self._read(activation, "merge-claim") is None else None

    def _reservation(self, admission: controller.Admission, intent: merge.MergeIntent) -> r.NativeReservation:
        candidate = intent.subject.candidate
        scope = l.digest({"admission": admission.receipt_digest, "intent": asdict(intent)})
        invocation = r.OperatorInvocation(self.fixture.operator_id, scope[:32], admission.receipt_digest, scope)
        return r.NativeReservation("merge", l.digest({"invocation": scope})[:32], invocation,
                                   candidate.generation, core.identity(candidate), candidate.head, candidate.base)

    def _publication(self, source: Source) -> forgejo.Publication:
        return forgejo.Publication(self.fixture.binding, source.ref, self.fixture.target_ref, source.head,
                                   source.base, self.fixture.title(source), False, self.fixture.draft_prefixes)

    def _publish(self, activation: controller.Activation, source: Source) -> None:
        binding = self.fixture.binding
        if (source.base != activation.launch.base_head or source.ref == self.fixture.target_ref
                or self.ports.ref(binding, self.fixture.target_ref) != source.base):
            raise core.Conflict("initiative_forgejo_base_changed")
        remote = self.ports.ref(binding, source.ref)
        if remote is not None and remote != source.head:
            raise core.Conflict("initiative_forgejo_feature_ref_changed")
        if remote is None:
            if self._read(activation, "push-claim") is not None:
                raise core.Ambiguous("initiative_forgejo_push_unresolved")
            until = self._authorize_source(activation, source, "admit")
            self._write(activation, "push-claim", {"source": core.identity(source)})
            self.ports.push(activation.launch.checkout, source.ref, source.head, until)
        if self.ports.ref(binding, source.ref) != source.head:
            raise core.Ambiguous("initiative_forgejo_push_unresolved")
        if self.ports.ref(binding, self.fixture.target_ref) != source.base:
            raise core.Conflict("initiative_forgejo_base_changed")
        publication = self._publication(source)
        deadline = None

        def before_create() -> None:
            nonlocal deadline
            if self.ports.ref(binding, self.fixture.target_ref) != source.base:
                raise core.Conflict("initiative_forgejo_base_changed")
            if self.ports.ref(binding, source.ref) != source.head:
                raise core.Conflict("initiative_forgejo_feature_ref_changed")
            deadline = self._authorize_source(activation, source, "admit")
            self._write(activation, "publication-claim", {"source": core.identity(source)})

        if self._read(activation, "publication-claim") is None:
            transport = _FencedTransport(self.ports, source, lambda: deadline)
            pull = forgejo.publish_pull_request(publication, transport, before_create=before_create)
        else:
            pull = forgejo.recover_pull_request(publication, self.ports)
        row = forgejo._object(forgejo._get(self.ports, f"{forgejo._endpoint(publication)}/{pull.number}").value)
        if (forgejo._readback_row(publication, row, pull.number) != pull
                or forgejo._object(row.get("user")).get("id") != self.fixture.target.actor_id):
            raise core.Conflict("initiative_forgejo_admission_changed")
        pull_id = row.get("id")
        core._integer(pull_id)
        self._write(activation, "admission", {"source": core.identity(source), "number": pull.number,
                                              "pull_id": pull_id})

    def _authorize_source(self, activation: controller.Activation, source: Source, operation: str) -> int:
        until = self.authorize(activation, operation)
        if self.source(activation) != source:
            raise core.Conflict("initiative_forgejo_source_changed")
        if int(datetime.now(UTC).timestamp()) >= until:
            raise core.Unavailable("initiative_forgejo_approval_expired")
        return until

    def advance(self, activation: controller.Activation) -> None:
        with initiative_effect_lock(self.custody, activation.grant_id):
            admission = self.observe_admission(activation)
            if admission is None:
                source = self._read_source(activation)
                if source is None:
                    source = self.source(activation)
                    if source is None:
                        return
                    if source.base != activation.launch.base_head or source.ref == self.fixture.target_ref:
                        raise core.Conflict("initiative_forgejo_source_unbound")
                    self.authorize(activation, "admit")
                    self._write(activation, "source", asdict(source))
                self._publish(activation, source)
                return
            if self._read(activation, "merge-claim") is not None:
                return
            source, number, pull_id = self._admission_data(activation)
            if self.ports.ref(self.fixture.binding, self.fixture.target_ref) != source.base:
                raise core.Conflict("initiative_forgejo_base_changed")
            intent = self._candidate(source, number, pull_id)
            assessment = ci.assess_ci(intent.subject, self.fixture.plan, self.ports, self.ports,
                                      observed_at=datetime.now(UTC))
            if assessment.state != "passed":
                return
            self._authorize_source(activation, source, "merge")
            reservation = self._reservation(admission, intent)
            self._write(activation, "reservation", asdict(reservation))
            authority = _MergeAuthority(self, activation, intent, reservation, source)
            transport = _FencedTransport(self.ports, source, lambda: authority.submission_deadline)
            # A consumer grant carries this controller's activation identity; the fixture grant keeps its marker.
            merge.merge(intent, reservation, self.fixture.plan, transport, self.ports, authority, self.ports,
                        activation_id=activation.activation_id if self.fixture.consumer else None)

    def observe_delivery(self, activation: controller.Activation,
                         admission: controller.Admission) -> controller.Delivery | None:
        if self.observe_admission(activation) != admission:
            raise core.Conflict("initiative_forgejo_admission_changed")
        claim = self._read(activation, "merge-claim")
        if claim is None:
            return None
        source, number, pull_id = self._admission_data(activation)
        intent = self._candidate(source, number, pull_id)
        reservation = self._reservation(admission, intent)
        if claim != {"operation_id": reservation.operation_id, "intent": core.identity(intent)}:
            raise core.Conflict("initiative_forgejo_submission_unbound")
        authority = _MergeAuthority(self, activation, intent, reservation, source)
        verified = merge.reconcile(intent, reservation, self.ports, self.ports, authority)
        proof = asdict(verified)
        del proof["target_oid"]  # Current target inclusion is rechecked on every read.
        return controller.Delivery(activation.activation_id, activation.target, admission.ticket_handle,
                                   admission.obligation_handle, verified.merge_oid, l.digest(proof))


class _MergeAuthority:
    def __init__(self, delivery: FixtureDelivery, activation: controller.Activation,
                 intent: merge.MergeIntent, reservation: r.NativeReservation, source: Source) -> None:
        self.delivery, self.activation = delivery, activation
        self.intent, self.reservation, self.source = intent, reservation, source
        self.guard_expires = 0
        self.submission_deadline = None

    def verify_reservation(self, intent: merge.MergeIntent, reservation: r.NativeReservation) -> None:
        retained = self.delivery._read(self.activation, "reservation")
        if (intent, reservation) != (self.intent, self.reservation) or retained != asdict(reservation):
            raise core.Conflict("initiative_forgejo_reservation_changed")

    def observe_preconditions(self, intent: merge.MergeIntent,
                              reservation: r.NativeReservation) -> merge.MergePreconditions | None:
        self.verify_reservation(intent, reservation)
        until = self.delivery._authorize_source(self.activation, self.source, "merge")
        observed = self.delivery.ports.preconditions(intent, reservation, self.activation, until)
        if observed is not None:
            if type(observed) is not merge.MergePreconditions or type(observed.grant) is not merge.GuardGrant:
                raise core.Invalid("initiative_forgejo_guard_unproved")
            self.guard_expires = observed.grant.expires_at
            core._integer(self.guard_expires)
            if self.guard_expires > until:
                raise core.Conflict("initiative_forgejo_guard_outlives_approval")
        return observed

    def claim_submission(self, intent: merge.MergeIntent, reservation: r.NativeReservation) -> None:
        self.verify_reservation(intent, reservation)
        until = self.delivery._authorize_source(self.activation, self.source, "merge")
        if not int(datetime.now(UTC).timestamp()) < self.guard_expires <= until:
            raise core.Unavailable("initiative_forgejo_guard_inactive")
        if self.delivery._read(self.activation, "merge-claim") is not None:
            raise core.Conflict("initiative_forgejo_submission_already_claimed")
        self.delivery._write(self.activation, "merge-claim", {"operation_id": reservation.operation_id,
                                                               "intent": core.identity(intent)})
        self.submission_deadline = self.guard_expires
