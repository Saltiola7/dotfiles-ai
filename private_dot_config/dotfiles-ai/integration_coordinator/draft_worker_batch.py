"""One reviewed launch-only grant, one durable dispatch cursor per worker."""
from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import asdict
import hashlib
from itertools import combinations
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import stat
import tempfile
from threading import local

from . import core, initiative_authority as authority, initiative_controller as controller, lifecycle as l
from .gitproof import GitObjects
from .initiative_service import collect_handoffs, open_execution


class RoutedTransport:
    """Apply the approved route to creation and require explicit session readback."""
    def __init__(self, transport, agent, model, variant):
        provider, identifier = model.split("/", 1)
        self.transport = transport
        self.agent = agent
        self.model = {"providerID": provider, "id": identifier, "variant": variant}

    def qualification(self):
        return self.transport.qualification()

    def request(self, method, path, payload=None):
        create = (method, path) == ("POST", "/api/session")
        if create:
            if not isinstance(payload, dict) or payload.get("agent") != self.agent:
                raise core.Conflict("draft_worker_native_agent_changed")
            payload = {**payload, "model": self.model}
        response = self.transport.request(method, path, payload)
        if response.status == 200 and (create or method == "GET" and re.fullmatch(r"/api/session/ses_[^/]+", path)):
            data = response.value.get("data") if isinstance(response.value, dict) else None
            if not isinstance(data, dict) or data.get("agent") != self.agent or data.get("model") != self.model:
                raise core.Ambiguous("draft_worker_native_model_unproved")
        return response


CLAIMS_LIMIT = 256 * 1024


def _inventory(fd: int) -> dict[str, os.stat_result]:
    files = {}
    with os.scandir(fd) as entries:
        for entry in entries:
            name = entry.name
            if len(files) == 64 or not name.endswith(".json"):
                raise ValueError("invalid claim inventory")
            key = l.initiative_slice_id(name[:-5])
            info = entry.stat(follow_symlinks=False)
            if key in files or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("invalid claim entry")
            files[key] = info
    return files


def _identity(info: os.stat_result) -> tuple[int, ...]:
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def directory_claims(source: Path, directory: Path, *, validate_claims: bool = True) -> tuple[str, dict]:
    """Read exactly one bounded, tracked directory; compare bytes without Git filters."""
    try:
        relative = directory.relative_to(source).as_posix()
        if (not re.fullmatch(r"docs/initiatives/[a-z0-9][a-z0-9-]{0,127}/claims", relative)
                or directory.resolve(strict=True) != directory):
            raise ValueError("invalid claim directory")
        git = GitObjects(source)
        commit = git.read("rev-parse", "--verify", "HEAD^{commit}")
        tree = f"{commit}:{relative}"
        # At most 64 Git tree entries with a 128-character stem and a full object ID.
        if int(git.read("cat-file", "-s", tree)) > 64 * 180:
            raise ValueError("claim inventory too large")
        entries = git.read("ls-tree", "-z", tree).split("\0")
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            parent = _identity(os.fstat(fd))
            files = _inventory(fd)
            if not files or len(entries) != len(files) + 1 or entries[-1]:
                raise ValueError("incomplete claim inventory")
            result, remaining = {}, CLAIMS_LIMIT
            # Git orders complete names. A hyphen sorts before the suffix dot.
            by_name = {entry.partition("\t")[2]: entry for entry in entries[:-1]}
            for key in sorted(files):
                info = files[key]
                if info.st_size > remaining:
                    raise ValueError("claims too large")
                name = key + ".json"
                with os.fdopen(os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd), "rb") as stream:
                    if _identity(os.fstat(stream.fileno())) != _identity(info):
                        raise ValueError("claim changed")
                    raw = stream.read(info.st_size + 1)
                remaining -= len(raw)
                oid = hashlib.new("sha1" if len(commit) == 40 else "sha256",
                                  f"blob {len(raw)}\0".encode() + raw).hexdigest()
                mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
                if len(raw) != info.st_size or by_name.get(name) != f"{mode} blob {oid}\t{name}":
                    raise ValueError("claim differs from committed blob")
                result[key] = json.loads(raw.decode("utf-8"), object_pairs_hook=l.no_duplicates)
            if len(l.canonical(result)) > CLAIMS_LIMIT:
                raise ValueError("claim map too large")
            if validate_claims:
                claims(result)
            if (git.read("--literal-pathspecs", "diff-index", "--cached", "--quiet", commit, "--", relative)
                    or git.read("rev-parse", "HEAD") != commit or directory.resolve(strict=True) != directory
                    or _identity(directory.lstat()) != parent
                    or {k: _identity(v) for k, v in _inventory(fd).items()} !=
                       {k: _identity(v) for k, v in files.items()}):
                raise ValueError("claim capture changed")
            return commit, result
        finally:
            os.close(fd)
    except (OSError, ValueError, TypeError, RecursionError, core.Unavailable):
        raise ValueError("draft claims directory is invalid, uncommitted or changed") from None


def claims(value):
    if not isinstance(value, dict) or not 1 <= len(value) <= 64:
        raise ValueError("draft batch requires 1-64 selected slices")
    paths = []
    resources = set()
    for identifier, item in value.items():
        l.initiative_slice_id(identifier)
        reviewed = {"write_set", "shared_resources", "agent", "model", "variant"}
        if not isinstance(item, dict) or set(item) not in (reviewed, reviewed | {"cycle_id", "risk"}):
            raise ValueError("invalid draft slice claims")
        if set(item) != reviewed and (
                re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", l.text(item["cycle_id"], 64)) is None
                or item["risk"] not in ("routine", "elevated", "critical")):
            raise ValueError("a prepared cycle and risk are claimed together for every slice")
        if item["agent"] not in ("build", "build-gpt", "build-claude"):
            raise ValueError("expected an exact approved Build agent")
        if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9.@_-]+", l.text(item["model"])):
            raise ValueError("expected provider/model route")
        # The qualified service determines which variants this exact route serves.
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", l.text(item["variant"])):
            raise ValueError("expected an explicit worker variant identifier")
        writes, shared = item["write_set"], item["shared_resources"]
        if not isinstance(writes, list) or not 1 <= len(writes) <= 256 or not isinstance(shared, list):
            raise ValueError("invalid draft write set")
        for raw in writes:
            path = PurePosixPath(l.text(raw, 1024))
            if (not re.fullmatch(r"[A-Za-z0-9_.+-]+(?:/[A-Za-z0-9_.+-]+)*", raw)
                    or path.as_posix() != raw or not path.parts or ".." in path.parts
                    or ".git" in (p.casefold() for p in path.parts)):
                raise ValueError("invalid draft claim path")
            path = PurePosixPath(raw.casefold())
            if any(p == path or p in path.parents or path in p.parents for p in paths):
                raise ValueError("overlapping draft write sets")
            paths.append(path)
        for resource in shared:
            if not re.fullmatch(r"[a-z0-9][a-z0-9._:-]{0,127}", l.text(resource)) or resource in resources:
                raise ValueError("invalid or overlapping shared resource")
            resources.add(resource)
    return value


def owned_paths(worker):
    """Imported files participate in exclusion, without expanding edit permission."""
    return {PurePosixPath(name.casefold()) for name in worker["write_set"]} | {
        PurePosixPath(item["path"].casefold()) for item in worker["plan"].get("artifacts", ())}


def conflict(left, right):
    if (left["checkout"] == right["checkout"]
            or left["plan"]["checkout"]["branch"] == right["plan"]["checkout"]["branch"]
            or set(left["shared_resources"]) & set(right["shared_resources"])):
        return True
    paths, other = owned_paths(left), owned_paths(right)
    return bool(paths & other or any(paths.intersection(p.parents) for p in other)
                or any(other.intersection(p.parents) for p in paths))


def plan_waves(selection: object, slices: dict, statements: dict) -> dict:
    """Plan declared ownership offline; live preview still checks exact imports."""
    report = {"valid": False, "waves": [], "external_blockers": [], "conflicts": [],
              "cross_wave_conflicts": []}
    if not isinstance(selection, dict) or not 1 <= len(selection) <= 64:
        report["conflicts"].append({"kind": "invalid_claims", "slices": []})
        return report

    for key, item in sorted(selection.items()):
        try:
            l.initiative_slice_id(key)
        except ValueError:
            report["conflicts"].append({"kind": "invalid_slice_id", "slices": []})
            continue
        try:
            claims({key: item})
        except ValueError:
            report["conflicts"].append({"kind": "invalid_claim", "slices": [key]})
            continue
        if key not in slices:
            report["conflicts"].append({"kind": "unknown_slice", "slices": [key]})
        elif (slices[key].get("execution_owner", "build") != "build"
              or slices[key]["state"] in {"deferred", "rejected"}):
            report["conflicts"].append({"kind": "slice_unavailable", "slices": [key]})
    if report["conflicts"]:
        return report
    if len({"cycle_id" in item for item in selection.values()}) != 1:
        report["conflicts"].append({"kind": "mixed_claim_kinds", "slices": sorted(selection)})
        return report

    delivered = {key for key, item in slices.items() if item["state"] == "delivered"}
    pending = {key: set(slices[key]["depends_on"]) - delivered for key in selection.keys() - delivered}
    report["external_blockers"] = sorted(set().union(*pending.values()) - pending.keys())
    wave_by_slice = {}
    while pending:
        ready = sorted(key for key, dependencies in pending.items() if dependencies <= wave_by_slice.keys())
        if not ready:
            # Manifest parsing rejects cycles; remaining slices wait on external dependencies.
            break
        wave = len(report["waves"])
        report["waves"].append({"wave": wave, "slices": ready,
                                "waiting_on": {key: sorted(pending.pop(key)) for key in ready}})
        wave_by_slice.update(dict.fromkeys(ready, wave))

    paths = {}
    parents = {}
    for key in wave_by_slice:
        item = slices[key]
        declared = set(item["artifacts"])
        declared.update(path for requirement in item["requirements"]
                        for path in statements[requirement]["artifacts"])
        declared.update(entry["path"] for entry in item.get("section_artifacts", {}).get("documents", ()))
        declared.update(selection[key]["write_set"])
        paths[key] = {PurePosixPath(path.casefold()) for path in declared}
        parents[key] = {parent for path in paths[key] for parent in path.parents}

    for left, right in combinations(sorted(wave_by_slice), 2):
        conflicts = (report["conflicts"] if wave_by_slice[left] == wave_by_slice[right]
                     else report["cross_wave_conflicts"])
        pair = [left, right]
        if (paths[left] & paths[right] or paths[left] & parents[right] or paths[right] & parents[left]):
            conflicts.append({"slices": pair, "kind": "path_overlap"})
        if set(selection[left]["shared_resources"]).intersection(selection[right]["shared_resources"]):
            conflicts.append({"slices": pair, "kind": "shared_resource"})
        cycle = selection[left].get("cycle_id")
        if cycle is not None and cycle == selection[right].get("cycle_id"):
            # Repeated cycle IDs cannot be admitted even in separate grants.
            report["conflicts"].append({"slices": pair, "kind": "duplicate_cycle_id"})
    report["valid"] = not report["conflicts"]
    return report


def binding(runtime, recipe, graph):
    result = dict(runtime.binding(recipe))
    result["qualification_digest"] = l.digest({"draft_worker_batch": graph, "native": result["qualification_digest"]})
    return result


def recipe_document(recipe):
    """Portable draft-only recipe retained inside the approved batch graph."""
    return {"schema_version": 1, "authority_checkout": str(recipe.authority_checkout),
            "manifest_path": recipe.manifest_path, "github_account": recipe.github_account,
            "writer_agent": recipe.writer_agent,
            "slices": {item.slice_id: {key: value for key, value in asdict(item).items() if key != "slice_id"}
                       for item in recipe.slices}}


def _prepare(runtime, selection, approved_at, expires_at, *, wave_limit):
    chosen = tuple(sorted(claims(selection)))
    recipe = runtime.recipe()
    if recipe.forgejo is not None:
        raise ValueError("draft batch requires GitHub draft delivery")
    draft_only = runtime.draft_only()
    if any(draft_only != ({"cycle_id", "risk"} <= set(item)) for item in selection.values()):
        raise ValueError("a draft-only batch claims a cycle and risk for every slice; an enrolled one claims neither")
    if draft_only:
        runtime.qualify()
    scope = runtime.committed_scope(recipe, chosen)
    graph = {"schema_version": 3 if draft_only else 2, "intent": "draft_pr", "integration_mode": "draft_pr",
             "source": str(recipe.authority_checkout), "workers": {}}
    if draft_only:
        graph.update(enrollment="draft_only", base_branch=runtime.base_branch, recipe=recipe_document(recipe))
    for key in chosen:
        checkout, plan = runtime.preview_slice(recipe, key)
        if selection[key]["agent"] != recipe.writer_agent:
            raise ValueError("draft worker agent differs from enrolled recipe")
        worker = {**selection[key], "checkout": str(checkout), "plan": plan,
                  "depends_on": scope["slices"][key]["depends_on"]}
        if any(plan["cycle_id"] == other["plan"]["cycle_id"] or conflict(worker, other)
               for other in graph["workers"].values()):
            raise ValueError("overlapping draft worker ownership")
        graph["workers"][key] = worker
    if draft_only:
        heads = {item["plan"]["base_head"] for item in graph["workers"].values()}
        if len(heads) != 1:
            raise ValueError("draft batch workers must share one approved base")
        graph["root_oid"] = heads.pop()
        if wave_limit is None:
            runtime.adopt(graph)
        else:
            runtime.adopt(graph, wave=True)
    runtime.require_routes(graph["workers"])
    wave = None
    if wave_limit is not None:
        wave = {**runtime.wave_qualification(), "schema_version": 1, "origin": "draft-worker-batch",
                "reviewed_limit": wave_limit, "discovery_approval": None,
                "launches": {key: l.digest(worker["plan"]) for key, worker in graph["workers"].items()}}
    proposal = authority.grant_proposal(scope, binding=binding(runtime, recipe, graph),
                                        operator_id=runtime.operator_identity(), approved_at=approved_at,
                                        expires_at=expires_at, allowed_operations=("launch",), repair_limit=0, wave=wave)
    return {"graph": graph, "scope": scope, "proposal": proposal, "approval_digest": l.digest(proposal)}


def _require_wave_locations(runtime, review):
    checkouts = tuple(worker["checkout"] for worker in review["graph"]["workers"].values())
    runtime.require_wave_locations(checkouts, review["proposal"]["wave"]["project"])


def prepare(runtime, selection, approved_at, expires_at, *, wave_limit=None):
    review = _prepare(runtime, selection, approved_at, expires_at, wave_limit=wave_limit)
    if wave_limit is not None:
        _require_wave_locations(runtime, review)
    return review


def _directory(custody, identity, create=False):
    path = custody.directory / ("draft-batch-" + l.hex_value(identity))
    custody._directory(path, create)
    return path


class _Journal(l.Custody):
    """Namespace the existing inode-anchored ExecutionStore by grant and slice."""
    def __init__(self, custody, grant, key, create):
        super().__init__(custody.common)
        self.directory = _directory(custody, grant, create) / l.digest({"slice": key})
        custody._directory(self.directory, create)


def journal(custody, grant, key, create=False):
    return open_execution(_Journal(custody, grant, key, create), create=create)


def _commit_batch(custody, grant, review, native, approval):
    """Expose the claim inventory only when every private receipt and anchor exists."""
    path = custody.directory / ("draft-batch-" + l.hex_value(grant))
    expected = review["approval_digest"]
    confirmation = l.canonical({"method": approval, "approval_digest": expected})
    if os.path.lexists(path):
        if (read_retained_graph(custody, grant) != review["graph"]
                or custody._read(path / "confirmation.json") != confirmation):
            raise ValueError("draft batch receipt changed")
        for key in review["graph"]["workers"]:
            journal(custody, grant, key)
        return grant
    with tempfile.TemporaryDirectory(dir=custody.directory, prefix=".draft-batch-") as staging:
        directory = Path(staging)
        custody._write(directory / "graph.json", l.canonical(review["graph"]))
        custody._write(directory / "native.json", l.canonical(native))
        custody._write(directory / "confirmation.json", confirmation)
        for key in review["graph"]["workers"]:
            child = l.Custody(custody.common)
            child.directory = directory / l.digest({"slice": key})
            custody._directory(child.directory, True)
            open_execution(child, create=True)
        identity = authority.store_grant(custody, review["scope"], review["proposal"],
                                         expected_approval_digest=expected)
        if identity != grant:
            raise core.Conflict("initiative_grant_identity_changed")
        directory.rename(path)
        parent = os.open(custody.directory, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    return grant


_claim_owner = local()


@contextmanager
def claim_lock(custody: l.Custody, *, ordinary: bool = False, timeout: float = 2.0,
               before_create: Callable[[], None] | None = None) -> Generator[None]:
    """Serialize shared ownership; checks for ordinary work apply to new effects."""
    with ExitStack() as claim, ExitStack() as creation:
        created, timeout = creation.enter_context(
            authority.prepare_claim_custody(custody, timeout, before_create=before_create))
        # Once custody already exists, wait only on the historical lock.
        if not created:
            creation.close()
        claim.enter_context(authority.initiative_effect_lock(
            custody, l.digest("draft-batch-acceptance"), timeout=timeout))
        creation.close()
        if not ordinary and os.path.lexists(custody.directory / "ordinary-launch"):
            from .ordinary_launch import pending
            # A registered ordinary member still owns its work. Only its
            # qualified owner can attest settlement; registration alone cannot.
            if any(pending(custody)):
                raise core.Conflict("ordinary_launch_pending")
        owned = getattr(_claim_owner, "directories", ())
        _claim_owner.directories = (*owned, custody.directory)
        try:
            yield
        finally:
            _claim_owner.directories = owned


@contextmanager
def result_guard(custody: l.Custody) -> Generator[None]:
    """Record evidence even when new work is blocked, reusing a claim on this thread."""
    if custody.directory in getattr(_claim_owner, "directories", ()):
        yield
    else:
        with claim_lock(custody, ordinary=True):
            yield


def retained_workers(custody, skip=None):
    for prior in custody.directory.glob("draft-batch-*"):
        old = prior.name.removeprefix("draft-batch-")
        if old == skip:
            continue
        graph = read_retained_graph(custody, old)
        for key, worker in graph["workers"].items():
            yield old, key, worker


def _revoked_unused(custody, grant, key, worker, store):
    if custody.optional_link("initiative_revocation", grant) is None:
        return False
    graph, proposal = _retained_graph_and_grant(custody, grant)
    if "wave" not in proposal or graph["workers"].get(key) != worker:
        return False
    confirmation = _directory(custody, grant) / "confirmation.json"
    if custody._read(confirmation) != l.canonical({"method": "interactive", "approval_digest": l.digest(proposal)}):
        return False

    # Admission already holds shared ownership. Take the grant lock in the
    # same order as reservation, so revocation has finished publishing its link.
    with authority.initiative_effect_lock(custody, grant):
        revocation = custody.linked("initiative_revocation", grant)
        if (revocation["grant_digest"] != grant
                or l.initiative_time(revocation["revoked_at"]) < l.initiative_time(proposal["approved_at"])):
            return False
        for suffix in ("-journal", "-wal", "-shm"):
            try:
                store.path.with_name(store.path.name + suffix).lstat()
            except FileNotFoundError:
                continue
            return False
        # This anchored per-member database is staged with the accepted wave.
        # The dispatch owner only appends history. Require its initial schema
        # and no evidence anywhere, including superseded rows and orphan events.
        with store._connect() as db:
            db.execute("BEGIN")
            schema = dict(db.execute("SELECT name, type FROM sqlite_schema"))
            if (schema != {"activation": "table", "sqlite_autoindex_activation_1": "index",
                           "retained_slice": "index", "event": "table"}
                    or db.execute("PRAGMA schema_version").fetchone()[0] != 3
                    or db.execute("PRAGMA integrity_check(1)").fetchone()[0] != "ok"):
                return False
            return db.execute("SELECT 1 FROM activation UNION ALL SELECT 1 FROM event LIMIT 1").fetchone() is None


def settled_claim(custody, grant, key, worker, terminal):
    store = journal(custody, grant, key)
    try:
        state = store.execution(grant, key)
        if state is None:
            return _revoked_unused(custody, grant, key, worker, store)
        retained = store.result(state.activation)
    except sqlite3.Error:
        raise core.Unavailable("initiative_execution_journal_unavailable") from None
    if terminal is None or state.state not in {"stopped", "dispatched"}:
        return False
    store.require_uncontested()
    if state.state == "stopped":
        return retained is not None and retained[0] == "stopped"
    return terminal(state.activation, worker) is True


def _auto_busy(custody):
    retained = any(os.path.lexists(custody.directory / name)
                   for name in ("initiative-execution.json", "initiative-execution.sqlite"))
    if not retained:
        return False
    store = open_execution(custody)
    try:
        store.require_uncontested(check_structure=True)
    except core.Conflict:
        return True
    return store.worker_busy()


def _require_foreign_claims(runtime, grant, cycles):
    """Called under the admission lock for acceptance and every issuing step."""
    custody = runtime.custody
    if _auto_busy(custody):
        raise ValueError("draft batch conflicts with retained Auto claims")
    terminal = getattr(runtime, "terminal_delivery", None)
    for old, key, worker in retained_workers(custody, skip=grant):
        if worker["plan"]["cycle_id"] in cycles:
            raise ValueError("draft batch cycle identity already retained")
        # Separate grants never constitute one permission-bearing wave,
        # even when each requests just one disjoint checkout.
        if not settled_claim(custody, old, key, worker, terminal):
            raise ValueError("draft batch conflicts with retained worker claims")


def require_idle(custody, terminal, *, cycle_id):
    """Called under the admission lock before registering a separate writer."""
    if _auto_busy(custody):
        raise core.Conflict("registration conflicts with retained worker claims")
    for grant, key, worker in retained_workers(custody):
        if worker["plan"]["cycle_id"] == cycle_id or not settled_claim(custody, grant, key, worker, terminal):
            raise core.Conflict("registration conflicts with retained worker claims")


def accept(runtime, selection, approved_at, expires_at, expected, now, *, approval="interactive",
           verify_selection=None, wave_limit=None):
    custody = runtime.custody
    if approval not in {"interactive", "agent-confirmed"}:
        raise ValueError("unknown draft approval method")
    if wave_limit is not None:
        if approval != "interactive":
            raise ValueError("initiative_wave_interactive_review_required")
        preview = prepare(runtime, selection, approved_at, expires_at, wave_limit=wave_limit)
        if preview["approval_digest"] != l.hex_value(expected):
            raise ValueError("draft batch approval changed")
        if verify_selection:
            verify_selection(preview)
        authority.confirm_wave(preview, ["ACCEPT " + expected])
    # A first acceptance must prove the ordinary slot is free before creating
    # integration custody. The full review still runs under the claim lock.
    with claim_lock(custody, before_create=getattr(runtime, "require_no_ordinary_initiative", None)):
        if verify_selection:
            verify_selection()
        if wave_limit is None:
            review = prepare(runtime, selection, approved_at, expires_at)
        else:
            # Verify locations once, after the remaining live acceptance checks below.
            review = _prepare(runtime, selection, approved_at, expires_at, wave_limit=wave_limit)
        if (l.hex_value(expected) != review["approval_digest"]
                or not l.initiative_time(approved_at) <= l.initiative_time(now()) < l.initiative_time(expires_at)):
            raise ValueError("draft batch approval changed or expired")
        # Do not strand a sequential fallback behind an unlaunchable graph.
        if wave_limit is None:
            runtime.require_worker_selection(review["scope"]["selected"])
        grant = l.digest({"schema_version": 1, "kind": "initiative_grant", "value": review["proposal"]})
        cycles = {item["plan"]["cycle_id"] for item in review["graph"]["workers"].values()}
        _require_foreign_claims(runtime, grant, cycles)
        if verify_selection:
            verify_selection(review)
        native = runtime.binding(runtime.recipe())["qualification_digest"]
        if (review["proposal"]["binding"]["qualification_digest"] != l.digest({"draft_worker_batch": review["graph"],
                "native": native}) or l.initiative_time(now()) >= l.initiative_time(expires_at)):
            raise ValueError("draft approval changed before acceptance")
        if wave_limit is not None:
            qualified = runtime.wave_qualification()
            _require_wave_locations(runtime, review)
            authority.require_wave(review["proposal"], runtime.wave_local_qualification, now, initial=True,
                                   observed=qualified)
        return _commit_batch(custody, grant, review, native, approval)


def _retained_graph_and_grant(custody, grant):
    """Authenticate the immutable graph independently of today's launch capability."""
    proposal, scope = authority.read_grant(custody, grant)
    directory = _directory(custody, grant)
    graph = json.loads(custody._read(directory / "graph.json"), object_pairs_hook=l.no_duplicates)
    native = l.hex_value(json.loads(custody._read(directory / "native.json")))
    draft_only = graph.get("enrollment") == "draft_only"
    wave = proposal.get("wave")
    if wave and (wave["origin"] != "draft-worker-batch" or wave["launches"] != {
            key: l.digest(worker["plan"]) for key, worker in graph["workers"].items()}):
        raise ValueError("draft batch wave changed")
    if (graph["schema_version"] != (3 if draft_only else 2) or proposal["allowed_operations"] != ["launch"]
            or proposal["binding"]["qualification_digest"] != l.digest({"draft_worker_batch": graph, "native": native})
            or graph["intent"] != "draft_pr" or set(scope["selected"]) != set(graph["workers"])):
        raise ValueError("draft batch binding changed")
    return graph, proposal


def read_retained_graph(custody, grant):
    return _retained_graph_and_grant(custody, grant)[0]


def retained_graph(runtime, grant):
    graph, proposal = _retained_graph_and_grant(runtime.custody, grant)
    if graph.get("enrollment") == "draft_only" and "wave" in proposal:
        runtime.adopt(graph, wave=True)
    else:
        runtime.adopt(graph)
    return graph


def read_graph(runtime, grant):
    graph = retained_graph(runtime, grant)
    proposal, _ = authority.read_grant(runtime.custody, grant)
    if proposal["binding"] != binding(runtime, runtime.recipe(), graph):
        raise ValueError("draft batch binding changed")
    return graph


def authorize(runtime, grant, graph, key, now):
    recipe = runtime.recipe()
    current = runtime.committed_scope(recipe, (key,))
    if current["source_commit"] != graph["workers"][key]["plan"]["source_commit"]:
        raise ValueError("draft batch source changed")
    return authority.require_grant(runtime.custody, grant, binding=binding(runtime, recipe, graph),
                                   current=current, slice_id=key, operation="launch", now=now())


class DraftController(controller.InitiativeController):
    verified_dependency: Callable[[controller.Approval, str], bool]

    def _dependency_delivered(self, approval: controller.Approval, selected: set[str], dependency: str,
                              verified: set[str] | None = None) -> bool:
        # Re-read the protected delivery receipt even for an in-batch
        # producer; neither draft dispatch nor Auto's tick cache is proof.
        return self.verified_dependency(approval, dependency)


def _step(runtime, grant, graph, key, now, store, execution, *, wave, stores, observe_only=False):
    """Observe issued work before asking for authority to do anything new."""
    recipe = runtime.recipe()
    item = graph["workers"][key]
    port = authority.CustodyAuthority(runtime.custody,
        current_binding=lambda: binding(runtime, runtime.recipe(), graph),
        current_scope=lambda k: runtime.committed_scope(recipe, (k,)),
        plan=lambda k: runtime.launch(grant, graph, k),
        prior_delivery=lambda ap, k, scope: runtime.prior_delivery(recipe, ap, k, scope), clock=now)
    approval = None
    stop = None
    issue = execution is None or execution.state in controller.ISSUE_STATES
    if issue:
        if observe_only:
            return {"state": "blocked", "reason": "observe_only"}
        approval = port.approval(grant)
        if approval.mutation_stop:
            return {"state": "blocked", "reason": approval.mutation_stop}
        proposal = authorize(runtime, grant, graph, key, now)
        runtime.require_routes({key: item})
        if wave:
            authority.require_wave(proposal, runtime.wave_qualification, now)
    elif not observe_only:
        # Readback needs only the retained grant's stop status. Live binding
        # (including the GitHub actor) is checked when the next effect is due.
        retained, _ = authority.read_grant(runtime.custody, grant)
        stop = authority._grant_stop(runtime.custody, grant, retained, now())

    def verified_dependency(approval, dep):
        _, scope = authority.read_grant(runtime.custody, grant)
        try:
            return runtime.prior_delivery(recipe, approval, dep, scope["slices"][dep]) is True
        except FileNotFoundError:
            return False

    if execution is None and not all(verified_dependency(approval, dep) for dep in item["depends_on"]):
        return {"state": "waiting", "depends_on": item["depends_on"]}
    # Keep shared ownership across preflight, reservation and issue. The
    # controller and runtime take the per-grant lock for their own effects.
    with claim_lock(runtime.custody) if issue else nullcontext():
        if issue:
            cycles = {worker["plan"]["cycle_id"] for worker in graph["workers"].values()}
            _require_foreign_claims(runtime, grant, cycles)
        if execution is None:
            assert approval is not None
            with authority.initiative_effect_lock(runtime.custody, grant):
                if wave:
                    limit = authority.require_wave(proposal, runtime.wave_qualification, now)
                    occupied = sum(1 for sibling in stores.values() for row in sibling.active(grant)
                                   if sibling.result(row.activation) is None)
                    if occupied >= limit:
                        return {"state": "waiting", "reason": "worker_capacity"}
                if store.execution(grant, key) is not None:
                    return {"state": "uncertain", "reason": "execution_changed"}
                launch = port.preflight(approval, key)
                if launch is None:
                    raise ValueError("draft batch launch scope changed")
                activation = controller.Activation.from_launch(approval, key, launch, managed=True)
                # Launch reads remote refs; recheck authority before recording a claim.
                proposal = authorize(runtime, grant, graph, key, now)
                runtime.require_routes({key: item})
                if wave:
                    qualified = runtime.wave_qualification()
                    runtime.require_wave_checkout(launch.checkout, wave["project"])
                    current, _ = authority.read_grant(runtime.custody, grant)
                    if current != proposal:
                        raise core.Conflict("initiative_grant_identity_changed")
                stop = authority._grant_stop(runtime.custody, grant, proposal, now())
                if stop:
                    return {"state": "blocked", "reason": stop}
                if _auto_busy(runtime.custody):
                    raise ValueError("draft batch conflicts with retained Auto claims")
                if wave:
                    authority.require_wave(proposal, runtime.wave_local_qualification, now, observed=qualified)
                if not store._reserve(activation):
                    return {"state": "uncertain", "reason": "execution_changed"}
                execution = store.execution(grant, key)
        activation = execution.activation
        if execution.state == "dispatched":
            terminal = _observe_publication(runtime, store, activation, item, wave=wave)
            if terminal is not None:
                return {"state": terminal, "session_id": activation.session_id}
        ctl = DraftController(store, port, runtime.worker_writer(item), runtime.provider, registration=runtime,
                              launch_guard=lambda grant_id: authority.initiative_effect_lock(runtime.custody, grant_id))
        ctl.verified_dependency = verified_dependency
        if execution.state == "dispatched":
            assert ctl.managed_writer is not None
            released = ctl.managed_writer.observe_release(activation)
            if (released is None or not controller._release_matches(activation, released) or not released.delivered
                    or not controller._registration_matches(activation, runtime.observed(activation))):
                raise ValueError("draft batch reattachment unverified")
            row = {"state": "dispatched", "session_id": activation.session_id}
        else:
            report = ctl._advance_active(execution)
            row = {**asdict(report), "session_id": activation.session_id}
    if stop:
        row["reason"] = stop
    return row


def _observe_publication(runtime, store, activation, worker, *, wave):
    previous = store.result(activation) if wave else None
    if wave:
        published = runtime.terminal_evidence(activation, worker)
        terminal_stop = getattr(runtime, "terminal_stop", None)
        stopped = terminal_stop(activation, worker) if terminal_stop is not None else None
        if published is not None or stopped is not None:
            # The exact empty-stop proof requires absent publication custody and
            # an absent checkout. Reconciliation of a live checkout is inapplicable.
            # Commit both observations under the same lock used by other writers.
            with claim_lock(runtime.custody, ordinary=True):
                if published is not None:
                    store.record_result(activation, "published", published)
                if stopped is not None:
                    store.record_result(activation, "stopped", stopped)
            return "published" if published is not None else "stopped"
    reconcile = getattr(runtime, "reconcile_publication", None)
    if reconcile is not None:
        reconcile(activation)
    if previous is not None:
        raise core.Conflict("worker_publication_unverified")
    return None


def build(runtime, grant, now, *, handoffs=None, observe_only=False):
    """Round-robin dispatch. Native workers run concurrently after release.

    Begin owns process-wide cwd; never register checkouts on Python threads.
    Re-entering after any claimed effect only observes the same native ID.
    An observation-only tick reads issued effects without admitting work or collecting handoffs.
    """
    proposal, _ = authority.read_grant(runtime.custody, grant)
    wave = proposal.get("wave")
    if wave:
        with authority.initiative_effect_lock(runtime.custody, l.digest(["wave-tick", grant])):
            return _build(runtime, grant, now, handoffs, wave, observe_only=observe_only)
    return _build(runtime, grant, now, handoffs, None, observe_only=observe_only)


def _build(runtime, grant, now, handoffs, wave, *, observe_only=False):
    graph = retained_graph(runtime, grant)
    workers = graph["workers"]
    reports = {}
    stores = {key: journal(runtime.custody, grant, key) for key in workers}
    if observe_only:
        handoffs = None
    visited = set()
    for key, store in stores.items():
        collect_handoffs(handoffs, store, grant, (key,), visited)
    if not observe_only and all(store.execution(grant, key) is None for key, store in stores.items()):
        read_graph(runtime, grant)
    settled = set()
    observing = False
    for _ in range(8):
        changed = False
        def needs_issue(key):
            row = stores[key].execution(grant, key)
            return row is None or row.state in controller.ISSUE_STATES

        for key in sorted(stores, key=needs_issue):
            if key in settled:
                continue
            store = stores[key]
            execution = store.execution(grant, key)
            if (observe_only or observing) and (execution is None or execution.state in controller.ISSUE_STATES):
                reports.setdefault(key, {"state": "blocked", "reason": "observe_only" if observe_only else "wave_uncertain"})
                continue
            try:
                row = _step(runtime, grant, graph, key, now, store, execution,
                            wave=wave, stores=stores, observe_only=observe_only)
                # A release can already be consumed, and its worker may have
                # started Final Push. Read through those claims before yielding
                # to a sibling that could issue another effect.
                while ((wave or observe_only) and row["state"] in {"release_accepted", "dispatched"}
                       and (execution is None or row["state"] != execution.state)):
                    retained = store.execution(grant, key)
                    if retained is None or retained.state != row["state"]:
                        raise core.Conflict("execution_changed")
                    execution = retained
                    row = _step(runtime, grant, graph, key, now, store, execution,
                                wave=wave, stores=stores, observe_only=observe_only)
            except (OSError, ValueError, RuntimeError) as error:
                reason = "worker_result_conflict" if str(error) == "worker_result_conflict" else "draft_worker_unverified"
                row = {"state": "blocked", "reason": reason}
                if execution is not None or (wave and store.execution(grant, key) is not None):
                    observing = True
            reports[key] = row
            if row["state"] == "uncertain" and row.get("reason") not in {
                    "initiative_grant_inactive", "initiative_grant_revoked", "initiative_qualification_changed",
                    "initiative_authority_unavailable"}:
                # Hold new effects after an ambiguous reply, but do not strand
                # already-issued siblings behind the first missing observation.
                observing = True
            if (row.get("reason") or row["state"] in {"waiting", "blocked", "published", "stopped", "reprepare", "discovery_reopened"}
                    or execution is not None and row["state"] == execution.state):
                settled.add(key)
            else:
                changed = True
        if not changed:
            break
    for key, store in stores.items():
        collect_handoffs(handoffs, store, grant, (key,), visited)
    return reports
