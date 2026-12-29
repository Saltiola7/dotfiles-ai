"""Session-relay CLI: bounded reads, and one scoped send after native permission."""
from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import asdict, dataclass
import fnmatch
import hashlib
import os
from pathlib import Path
import pwd
import re
import runpy
import sqlite3
import stat
import subprocess
import sys
import time
import tomllib

from . import core, draft_worker_batch, initiative_authority, initiative_opencode as wire, initiative_service as service
from . import lifecycle as l, relay_view as view, session_relay as relay
from .initiative_controller import Activation
from .relay_native import UNAVAILABLE, Native, Route


_OS_RELEASE_PATHS = (Path("/etc/os-release"), Path("/usr/lib/os-release"))
_ROLE_ROOT = Path("/")
_HOST_UNAVAILABLE = "relay_host_unavailable"


def _file_identity(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _read_host_file(fd: int, path: Path | None, *, owner: int | None = None) -> tuple[str, tuple[int, ...]]:
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(fd)
        core._require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= core.RECORD_LIMIT, _HOST_UNAVAILABLE)
        if owner is not None:
            core._require(before.st_uid == owner and before.st_nlink == 1
                          and not before.st_mode & 0o7077, _HOST_UNAVAILABLE)
        raw = stream.read(core.RECORD_LIMIT + 1)
        identity = _file_identity(before)
        core._require(len(raw) == before.st_size and _file_identity(os.fstat(fd)) == identity, _HOST_UNAVAILABLE)
        if path is not None:
            core._require(_file_identity(path.stat()) == identity, _HOST_UNAVAILABLE)
        return raw.decode("utf-8"), identity


def _open_managed_role(home: Path, uid: int) -> tuple[int, tuple[tuple[int, ...], ...]]:
    core._require(home.anchor == "/" and ".." not in home.parts
                  and home != _ROLE_ROOT and home.is_relative_to(_ROLE_ROOT), _HOST_UNAVAILABLE)
    path = (home / ".config/dotfiles-ai/chezmoi.toml").relative_to(_ROLE_ROOT)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

    def directory_identity(fd: int) -> tuple[int, ...]:
        info = os.fstat(fd)
        core._require(info.st_uid in (0, uid) and not info.st_mode & 0o022, _HOST_UNAVAILABLE)
        return info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid

    directory = os.open(_ROLE_ROOT, flags)
    parents = []
    try:
        for name in path.parts[:-1]:
            parents.append(directory_identity(directory))
            next_directory = os.open(name, flags, dir_fd=directory)
            os.close(directory)
            directory = next_directory
        parents.append(directory_identity(directory))
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        return fd, tuple(parents)
    finally:
        os.close(directory)


def _managed_role(raw: str) -> tuple[bool, bool, bool]:
    data = tomllib.loads(raw)["data"]["dotfiles_ai"]
    if not isinstance(data, dict):
        raise core.Invalid(_HOST_UNAVAILABLE)

    def enabled(name: str) -> bool:
        role = data.get(name, {})
        if not isinstance(role, dict):
            raise core.Invalid(_HOST_UNAVAILABLE)
        flag = role.get("enabled", False)
        if not isinstance(flag, bool):
            raise core.Invalid(_HOST_UNAVAILABLE)
        return flag

    return enabled("linux_workstation"), enabled("remote_user_environment"), enabled("headless_server")


def _current_os_release() -> tuple[dict[str, str], Path, tuple[int, ...]]:
    # /etc takes precedence, including the standard symlink to /usr/lib.
    # platform.freedesktop_os_release() caches its first successful read.
    for path in _OS_RELEASE_PATHS:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except FileNotFoundError:
            continue
        raw, identity = _read_host_file(fd, path)
        fields: dict[str, str] = {}
        for line in raw.splitlines():
            key, separator, value = line.strip().partition("=")
            if key not in ("ID", "VERSION_ID"):
                continue
            match = re.fullmatch(r"""(['"]?)([a-zA-Z0-9._-]*)\1""", value)
            if not separator or key in fields or match is None:
                raise core.Invalid(_HOST_UNAVAILABLE)
            fields[key] = match[2]
        return fields, path, identity
    raise core.Invalid(_HOST_UNAVAILABLE)


def _confirm_os_release(selected: Path, identity: tuple[int, ...]) -> None:
    # A higher-priority release may have appeared while we checked the role.
    for path in _OS_RELEASE_PATHS:
        try:
            current = path.stat()
        except FileNotFoundError:
            continue
        core._require(path == selected and _file_identity(current) == identity, _HOST_UNAVAILABLE)
        return
    raise core.Invalid(_HOST_UNAVAILABLE)


@dataclass(frozen=True)
class _LocalHost:
    host: str
    home: Path
    uid: int
    machine: str
    role_identity: tuple[int, ...]
    role_parents: tuple[tuple[int, ...], ...]
    release_path: Path
    release_identity: tuple[int, ...]


def _local_host() -> _LocalHost:
    try:
        uid = os.getuid()
        kernel = os.uname()
        core._require(kernel.sysname == "Linux" and uid == os.geteuid(), _HOST_UNAVAILABLE)
        home = Path(pwd.getpwuid(uid).pw_dir)
        fd, role_parents = _open_managed_role(home, uid)
        raw, role_identity = _read_host_file(fd, None, owner=uid)
        release, release_path, release_identity = _current_os_release()
        # Reopen through the current directory chain. A pathname stat can
        # reach the same leaf through an intermediate symlink after a rename.
        core._require(Path(pwd.getpwuid(uid).pw_dir) == home, _HOST_UNAVAILABLE)
        fd, current_parents = _open_managed_role(home, uid)
        try:
            core._require(current_parents == role_parents and _file_identity(os.fstat(fd)) == role_identity,
                          _HOST_UNAVAILABLE)
        finally:
            os.close(fd)
        roles = _managed_role(raw)
        os_id = release["ID"]
        machine = kernel.machine
        x86_64 = machine in ("x86_64", "amd64")
        arm64 = machine in ("aarch64", "arm64")
        if roles == (True, False, False) and ((os_id == "omarchy" and (x86_64 or arm64))
                                             or (os_id in ("archarm", "arch") and arm64)):
            host = "omarchy"
        elif (roles == (False, True, False) and os_id == "rhel" and x86_64
              and re.fullmatch(r"10(?:\.[0-9]+)*", release.get("VERSION_ID", ""))):
            host = "rhel"
        else:
            raise core.Invalid(_HOST_UNAVAILABLE)
        _confirm_os_release(release_path, release_identity)
        return _LocalHost(host, home, uid, machine, role_identity, role_parents, release_path, release_identity)
    except (*UNAVAILABLE, AttributeError):
        raise core.Invalid(_HOST_UNAVAILABLE) from None


def _open_local_reader(selected: _LocalHost, recipe: service.RuntimeRecipe | None) -> view.Reader:
    """Use the existing service-local credential owner, never an endpoint from the request."""
    package = Path(__file__).absolute().parent
    source = package.parent / "continuous_validation" / "feedback.py"
    try:
        writer = service.installed_writer_digest(package)
        if recipe is not None:
            writer = service.recipe_writer_digest(recipe, writer)
    except UNAVAILABLE:
        raise core.Unavailable("native_service_unavailable") from None
    core._require(_local_host() == selected, _HOST_UNAVAILABLE)
    try:
        connection = runpy.run_path(str(source))["_opencode_service"](selected.home)
    except (*UNAVAILABLE, ImportError, subprocess.SubprocessError):
        raise core.Unavailable("native_service_unavailable") from None
    finally:
        core._require(_local_host() == selected, _HOST_UNAVAILABLE)
    try:
        approved = wire.Qualification(connection["endpoint"], connection["pid"], connection["version"], writer)
        transport = wire.LoopbackTransport(approved, connection["environment"]["OPENCODE_PASSWORD"])
    except (KeyError, TypeError):
        raise core.Unavailable("native_service_unavailable") from None
    try:
        actual = transport.qualification()
    except (*UNAVAILABLE, subprocess.SubprocessError):
        raise core.Unavailable("relay_service_changed") from None
    finally:
        core._require(_local_host() == selected, _HOST_UNAVAILABLE)
    if actual != approved:
        raise core.Unavailable("relay_service_changed")
    return view.Reader(Native(selected.host, approved, transport))


def _local_reader(recipe: service.RuntimeRecipe | None = None) -> view.Reader:
    return _open_local_reader(_local_host(), recipe)


def search(args: argparse.Namespace, readers: dict[str, view.Reader] | None = None, *,
           assignment: view.Assignment | None = None, custody: l.Custody | None = None) -> dict:
    query = view.Query(**{k: getattr(args, k) for k in ("text", "host", "session", "role", "state", "project",
                                                        "owner", "branch", "pr", "archived")})
    cursor = None
    if args.cursor is not None:
        cursor = l.object_value(wire._json(l.text(args.cursor, 2048)))
    selection = None
    if args.grant is not None or args.draft_grant is not None:
        selection = l.digest(["draft" if args.draft_grant is not None else "auto",
                              l.hex_value(args.grant or args.draft_grant),
                              assignment[0].activation_id if assignment else None])
    if readers is None:
        readers = {}
        try:
            selected = _local_host()
            host = selected.host
            if query.host in (None, host):
                recipe = None
                if assignment is not None:
                    try:
                        if custody is None:
                            raise core.Unavailable("relay_custody_unavailable")
                        graph = (draft_worker_batch.read_retained_graph(custody, args.draft_grant)
                                 if args.draft_grant else {})
                        if graph.get("enrollment") != "draft_only":
                            recipe = service.read_recipe(custody)
                    except UNAVAILABLE:
                        assignment = None  # Keep the inventory, report the missing task proof.
                reader = _open_local_reader(selected, recipe)
                if assignment is not None:
                    reader.tasks = {assignment[0].session_id: assignment}
                readers[host] = reader
        except (*UNAVAILABLE, subprocess.SubprocessError):
            pass  # The view reports the missing service explicitly.
    return view.search(readers, query, cursor, selection=selection)


def existing(args: argparse.Namespace, custody: l.Custody) -> dict:
    if args.draft:
        grant, key = args.draft
        store = draft_worker_batch.journal(custody, l.hex_value(grant), l.initiative_slice_id(key))
    else:
        store = service.open_execution(custody)
    return relay.status(store, l.hex_value(args.exchange), args.offset)


def project(checkout: view.Checkout, record: dict | None, custody: l.Custody, grant: str | None, clock, *,
            draft: bool = False) -> tuple[dict, Activation | None]:
    """Keep the private join proof separate from the only report safe to emit."""
    observed = int(time.time())
    if grant is None or not record or not record.get("initiative"):
        return view.task(observed, checkout, record), None
    try:
        key = record["initiative"]["slice_id"]
        grant = l.hex_value(grant)
        if draft:
            graph = draft_worker_batch.read_retained_graph(custody, grant)
            claims, report = graph["workers"][key], None
            store = draft_worker_batch.journal(custody, grant, key)
        else:
            claims, report = None, service.read_status(custody, grant, clock=clock)
            store = service.open_execution(custody)
        execution = store.execution(grant, key)
        if execution is not None and execution.state in ("dispatched", "admitted", "delivered"):
            activation = execution.activation
            approval = record["initiative_approval"]
            core._require(approval["method"] == "initiative_auto", "relay_begin_unavailable")
            proof = custody.read("initiative_begin", approval["authorization_digest"])
            # Begin uses continuation_digest (canonical JSON without a trailing newline).
            session = hashlib.sha256(core._canonical(activation.session_id)).hexdigest()
            if (proof["grant_digest"], proof["activation_digest"], proof["session_digest"],
                    proof["launch_digest"], proof["cycle_id"]) != (
                    grant, activation.activation_id, session, activation.launch.launch_digest, record["cycle_id"]):
                facts = view.task(observed, checkout, record)
                facts["execution"].update(status="conflicting", gap="registration_changed")
                return facts, None
            facts = view.task(observed, checkout, record, activation=activation, grant=report, claims=claims)
            if facts["owner"]:
                facts["execution"]["activation_state"] = execution.state
                if draft:
                    facts["execution"].update(source="draft-worker-batch", revision=checkout.head, status="verified")
                return facts, activation
            return facts, None
    except (*UNAVAILABLE, sqlite3.Error):
        pass
    report = view.task(observed, checkout, record)
    report["execution"]["gap"] = "grant_unavailable"
    return report, None


def preview(offset: int) -> dict:
    raw = sys.stdin.buffer.read(core.RECORD_LIMIT + 1)
    core._require(len(raw) <= core.RECORD_LIMIT, "relay_input_size")
    return relay.parse_plan(wire._json(raw)).preview(offset)


# Commands whose permission prompt is the launch decision, and the one command an ordinary send uses.
DISPATCH_COMMANDS = ("dbsctrctl draft-worker-batch build", "dbsctrctl initiative-auto start",
                     "dbsctrctl initiative-auto resume")
SEND_COMMANDS = ("dbsctrctl session-relay send",)
# The wrappers the runtime resolves to the same command. A saved pattern matches if it covers
# one of the commands, plain or behind one of these. The runtime remembers a prompt as its first
# word and a star, so the first word of each wrapper is what such a pattern holds. A list cannot
# finish this class; the specification records what remains outside it.
WRAPPERS = ("", "env X=1 ", "sudo ", "timeout 60 ", "command ", "exec ", "nohup ", "nice ",
            "setsid ", "time ", "xargs ", "strace ", "stdbuf -oL ", "ionice ", "chrt ",
            "flock /tmp/fixture ", "script -qec ", "unbuffer ", "doas ", "pkexec ", "systemd-run ",
            "dbus-run-session ", "sh -c ", "bash -c ", "zsh -c ", "dash -c ", "ksh -c ", "fish -c ",
            "su -c ", "run0 ", "busybox ", "watch ", "chroot /mnt ", "chronic ",
            "kubectl exec pod -- ", "docker run img ", "podman run img ", "toolbox ",
            "distrobox enter ", "nix-shell --run ", "nix develop -c ", "uv run ", "conda run ",
            "micromamba run ", "pipenv run ", "poetry run ", "direnv exec . ", "just -- ")
# A saved bare assignment prefix, VAR=value *, counts by its shape, and so does a double-quoted command
# word, "VAR=value" *, whose quotes the pattern normalisation turns into spaces. The runtime remembers
# a real assignment as the command's own name, dbsctrctl *, so this guards a runtime that remembers
# the prefix instead.
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
SEND_LIMIT = 6144


class Refused(ValueError):
    """A send that must not proceed. The code and detail are safe to show the operator."""

    def __init__(self, code: str, detail: dict | None = None) -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


def _connected(reader: view.Reader | None) -> Native:
    """The native client of a reader, after one service identity check."""
    client = (reader or _local_reader()).client
    client.transport.qualification()
    return client


def _home_record() -> dict:
    default = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "dbsctr/swarm-home.json"
    path = Path(os.environ.get("SWARM_HOME_STATE") or default)
    try:
        value = l.object_value(wire._json(path.read_bytes()))
    except FileNotFoundError:
        raise core.Invalid("relay_project_unavailable") from None
    except (OSError, ValueError):
        raise core.Invalid("relay_project_invalid") from None
    return value


def _verified_coordinator(client: Native, record: dict) -> tuple[Route, str]:
    project = wire.project_id(record.get("project"))
    session = record.get("session")
    if not isinstance(session, str) or re.fullmatch(wire._SESSION_ID, session) is None:
        raise core.Invalid("relay_project_mismatch")
    try:
        directory = l.text(record.get("directory"), 4096)
    except ValueError:
        raise core.Invalid("relay_project_mismatch") from None
    route, row = client._session(session)
    try:
        observed = l.text(l.object_value(row.get("location")).get("directory"), 4096)
    except ValueError:
        raise core.Invalid("relay_project_mismatch") from None
    if (row.get("agent") != "swarm" or wire.project_id(row.get("projectID")) != project
            or Path(observed).resolve() != Path(directory).resolve()
            or record.get("service") not in (None, route.service)):
        raise core.Invalid("relay_project_mismatch")
    return route, project


def _selected_project(client, project: str | None = None) -> str:
    if project is not None:
        return wire.project_id(project)
    return _verified_coordinator(client, _home_record())[1]


def _bind_project(client, project: str) -> str:
    project = wire.project_id(project)
    bind = getattr(client.transport, "bind_project", None)
    if callable(bind):
        bind(project)
    return project


def _saved_allows(client, project: str, commands: tuple[str, ...]) -> dict:
    """Saved shell allows whose pattern covers one of the commands, plain or wrapped.

    The runtime remembers a prompt as a command prefix, `dbsctrctl *` for any
    dbsctrctl command, and applies a remembered wrapper such as `env *` to a
    wrapped command. A remembered permission of another tool is not a launch
    decision and is left alone. An entry without id, action and resource is
    reported under unrecognized, never ignored.
    """
    project = _bind_project(client, project)
    response = client.transport.request("GET", wire.SAVED_ROUTE + "?projectID=" + project)
    client.transport.qualification()
    data = response.value.get("data") if response.status == 200 and isinstance(response.value, dict) else None
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise core.Invalid("relay_saved_permissions")
    matched, unrecognized = [], []
    for row in data:
        action = row.get("action")
        if isinstance(action, str) and action != "shell":
            continue
        ident, resource = row.get("id"), row.get("resource")
        if not (isinstance(ident, str) and re.fullmatch(wire.SAVED_ID, ident)
                and isinstance(action, str) and isinstance(resource, str)):
            unrecognized.append(row)
            continue
        pattern = " ".join(re.sub(r'[\[\]",]+', " ", resource).split())
        words = pattern.split(" ")
        assignment = len(words) == 2 and words[1] == "*" and ASSIGNMENT.match(words[0]) is not None
        samples = (wrapper + command + " --subject" for command in commands for wrapper in WRAPPERS)
        if assignment or any(fnmatch.fnmatchcase(sample, pattern) for sample in samples):
            matched.append({"id": ident, "action": action, "resource": resource})
    return {"matched": matched, "unrecognized": unrecognized}


def dispatch_allows(reader: view.Reader | None = None, project: str | None = None) -> dict:
    """Saved allows that match a dispatch command in the explicitly bound project."""
    client = _connected(reader)
    return _saved_allows(client, _selected_project(client, project), DISPATCH_COMMANDS)


def forget_dispatch_allows(reader: view.Reader | None = None, project: str | None = None) -> dict:
    """Remove every saved allow that matches a dispatch command. Each outcome is reported."""
    client = _connected(reader)
    return _forget_dispatch_allows(client, _selected_project(client, project))


def _forget_dispatch_allows(client: Native, selected: str, recheck: Callable[[], None] | None = None) -> dict:
    _bind_project(client, selected)
    removed, failed = [], []
    for row in _saved_allows(client, selected, DISPATCH_COMMANDS)["matched"]:
        client.transport.qualification()
        if recheck is not None:
            recheck()
        response = client.transport.request("DELETE", wire.SAVED_ROUTE + "/" + row["id"])
        client.transport.qualification()
        (removed if response.status in (200, 204) else failed).append({**row, "status": response.status})
    left = _saved_allows(client, selected, DISPATCH_COMMANDS)
    return {"removed": removed, "failed": failed, "remaining": left["matched"],
            "unrecognized": left["unrecognized"]}


def wave_witness_subject(witness: dict) -> dict:
    """The stable portion of the capacity witness bound into the grant."""
    return {key: value for key, value in witness.items()
            if key not in {"evidence_digest", "valid_from", "valid_until"}}


def _wave_coordinator(client: Native, project: str) -> Route:
    record = _home_record()
    if record.get("project") != project or record.get("service") != client.service:
        raise core.Invalid("relay_wave_coordinator_mismatch")
    route, _ = _verified_coordinator(client, record)
    if _home_record() != record:
        raise core.Invalid("relay_wave_coordinator_changed")
    return route


def forget_grant_dispatch_allows(custody: l.Custody, grant: str, reader: view.Reader | None = None) -> dict:
    """Only an authenticated non-wave grant may use legacy cleanup."""
    proposal, _ = initiative_authority.read_grant(custody, grant)
    if "wave" not in proposal:
        return forget_dispatch_allows(reader)
    wave = proposal["wave"]
    project = wire.project_id(wave["project"])
    witness = l.object_value(wire._json(custody._read(custody.directory / "initiative-native-qualification.json")))
    if (witness.get("schema_version") != 2 or witness.get("project") != project
            or witness.get("common_digest") != l.digest(str(custody.common))
            or l.digest(wave_witness_subject(witness)) != wave["witness_digest"]):
        raise core.Invalid("relay_wave_witness_mismatch")
    # Expiry and revocation stop launches; neither erases the service identity reviewed by the wave.
    client = _connected(reader)
    qualified = asdict(client.witness)
    if qualified != {key: witness[key] for key in qualified}:
        raise core.Invalid("relay_wave_service_mismatch")
    coordinator = _wave_coordinator(client, project)

    def recheck() -> None:
        if _wave_coordinator(client, project) != coordinator:
            raise core.Invalid("relay_wave_coordinator_changed")

    return _forget_dispatch_allows(client, project, recheck)


def send(args: argparse.Namespace, reader: view.Reader | None = None,
         project: str | None = None) -> dict:
    """One scoped message to one verified top-level session, after native permission. One post only."""
    raw = sys.stdin.buffer.read(SEND_LIMIT + 1)
    core._require(len(raw) <= SEND_LIMIT, "relay_send_size")
    text = raw.decode("utf-8").strip("\n")
    core._require(text != "" and not any(ord(char) < 32 and char not in "\n\t" for char in text),
                  "relay_send_text")
    core._require(re.fullmatch(wire._SESSION_ID, args.to) is not None
                  and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", args.request) is not None
                  and re.fullmatch(r"[a-z][a-z-]{0,39}", args.purpose) is not None
                  and (args.sender is None or re.fullmatch(wire._SESSION_ID, args.sender) is not None),
                  "relay_send_selection")
    client = _connected(reader)
    explicit = project if project is not None else getattr(args, "project", None)
    selected = _selected_project(client, explicit)
    route, row = client._session(args.to)
    if wire.project_id(row.get("projectID")) != selected:
        raise Refused("relay_project_mismatch", {"session": args.to})
    remembered = _saved_allows(client, selected, SEND_COMMANDS)
    if remembered["matched"] or remembered["unrecognized"]:
        raise Refused("relay_send_remembered", remembered)
    meta = {"schema_version": 1, "authority": "none", "purpose": args.purpose, "request": args.request,
            "sender": args.sender, "recipient": args.to, "sequence": 1, "payload_digest": l.digest(text)}
    prompt = {"id": "msg_" + hashlib.sha256(("msg_" + args.request).encode()).hexdigest(),
              "delivery": "queue", "resume": True, "text": text, "metadata": meta}
    if not client.available(route, prompt["id"]):
        raise Refused("relay_send_unavailable", {"session": args.to, "busy": route.session in client.activity()})
    client.post(route, prompt)
    result = client.observe(route, prompt)
    return {"schema_version": 1, "status": "sent", "session": args.to, "agent": route.agent,
            "message": prompt["id"], "delivery": "queued" if result is None else "consumed",
            "request": args.request, "purpose": args.purpose}


def emit(report: dict) -> None:
    raw = view.encode(report)
    core._require(len(raw) <= 4096, "relay_output_size")
    sys.stdout.buffer.write(raw)
