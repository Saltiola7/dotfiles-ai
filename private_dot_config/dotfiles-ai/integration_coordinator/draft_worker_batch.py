"""One reviewed launch-only grant, one durable dispatch cursor per worker."""
from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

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


def directory_claims(source: Path, directory: Path) -> tuple[str, dict]:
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
        if item["agent"] not in ("build", "build-gpt", "build-claude") or item["variant"] != "medium":
            raise ValueError("expected an exact approved Build agent and medium variant")
        if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9.@_-]+", l.text(item["model"])):
            raise ValueError("expected provider/model route")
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


def prepare(runtime, selection, approved_at, expires_at):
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
        runtime.adopt(graph)
    runtime.require_routes(graph["workers"])
    proposal = authority.grant_proposal(scope, binding=binding(runtime, recipe, graph),
                                        operator_id=runtime.operator_identity(), approved_at=approved_at,
                                        expires_at=expires_at, allowed_operations=("launch",), repair_limit=0)
    return {"graph": graph, "scope": scope, "proposal": proposal, "approval_digest": l.digest(proposal)}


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


@contextmanager
def claim_lock(custody, *, ordinary=False):
    """Auto and draft writers cannot refresh across a pending ordinary effect."""
    with authority.initiative_effect_lock(custody, l.digest("draft-batch-acceptance")):
        if not ordinary and os.path.lexists(custody.directory / "ordinary-launch"):
            from .ordinary_launch import pending
            if any(event["status"] != "registered" for _, _, event in pending(custody)):
                raise core.Conflict("ordinary_launch_pending")
        yield


def retained_workers(custody, skip=None):
    for prior in custody.directory.glob("draft-batch-*"):
        old = prior.name.removeprefix("draft-batch-")
        if old == skip:
            continue
        graph = json.loads(custody._read(prior / "graph.json"), object_pairs_hook=l.no_duplicates)
        proposal, scope = authority.read_grant(custody, old)
        native = l.hex_value(json.loads(custody._read(prior / "native.json")))
        if (proposal["binding"]["qualification_digest"] != l.digest({"draft_worker_batch": graph, "native": native})
                or set(graph["workers"]) != set(scope["selected"]) or proposal["allowed_operations"] != ["launch"]):
            raise ValueError("retained draft claims changed")
        for key, worker in graph["workers"].items():
            yield old, key, worker


def accept(runtime, selection, approved_at, expires_at, expected, now, *, approval="interactive",
           verify_selection=None):
    custody = runtime.custody
    if approval not in {"interactive", "agent-confirmed"}:
        raise ValueError("unknown draft approval method")
    with claim_lock(custody):
        if verify_selection:
            verify_selection()
        review = prepare(runtime, selection, approved_at, expires_at)
        if (l.hex_value(expected) != review["approval_digest"]
                or not l.initiative_time(approved_at) <= l.initiative_time(now()) < l.initiative_time(expires_at)):
            raise ValueError("draft batch approval changed or expired")
        # Do not strand a sequential fallback behind an unlaunchable graph.
        runtime.require_worker_selection(review["scope"]["selected"])
        grant = l.digest({"schema_version": 1, "kind": "initiative_grant", "value": review["proposal"]})
        if any((custody.directory / name).exists() for name in ("initiative-execution.json", "initiative-execution.sqlite")):
            if open_execution(custody).worker_busy():
                raise ValueError("draft batch conflicts with retained Auto claims")
        cycles = {item["plan"]["cycle_id"] for item in review["graph"]["workers"].values()}
        for old, key, other in retained_workers(custody, skip=grant):
            if other["plan"]["cycle_id"] in cycles:
                raise ValueError("draft batch cycle identity already retained")
            # Separate grants never constitute one permission-bearing wave,
            # even when each requests just one disjoint checkout.
            state = journal(custody, old, key).execution(old, key)
            if (state is None or state.state != "dispatched"
                    or runtime.terminal_delivery(state.activation, other) is not True):
                raise ValueError("draft batch conflicts with retained worker claims")
        native = runtime.binding(runtime.recipe())["qualification_digest"]
        if verify_selection:
            verify_selection(review)
        if (review["proposal"]["binding"]["qualification_digest"] != l.digest({"draft_worker_batch": review["graph"],
                "native": native}) or l.initiative_time(now()) >= l.initiative_time(expires_at)):
            raise ValueError("draft approval changed before acceptance")
        path = _directory(custody, grant, True)
        custody._write(path / "graph.json", l.canonical(review["graph"]))
        custody._write(path / "native.json", l.canonical(native))
        custody._write(path / "confirmation.json", l.canonical({"method": approval, "approval_digest": expected}))
        # The append-only graph is the claim inventory. Never replace an old
        # cycle identity or infer that expiration/revocation ended a worker.
        for key in review["graph"]["workers"]:
            journal(custody, grant, key, True)
        return authority.store_grant(custody, review["scope"], review["proposal"], expected_approval_digest=expected)


def read_retained_graph(custody, grant):
    """Authenticate the immutable graph independently of today's launch capability."""
    proposal, scope = authority.read_grant(custody, grant)
    directory = _directory(custody, grant)
    graph = json.loads(custody._read(directory / "graph.json"), object_pairs_hook=l.no_duplicates)
    native = l.hex_value(json.loads(custody._read(directory / "native.json")))
    draft_only = graph.get("enrollment") == "draft_only"
    if (graph["schema_version"] != (3 if draft_only else 2) or proposal["allowed_operations"] != ["launch"]
            or proposal["binding"]["qualification_digest"] != l.digest({"draft_worker_batch": graph, "native": native})
            or graph["intent"] != "draft_pr" or set(scope["selected"]) != set(graph["workers"])):
        raise ValueError("draft batch binding changed")
    return graph


def retained_graph(runtime, grant):
    graph = read_retained_graph(runtime.custody, grant)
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

    def _dependency_delivered(self, approval, selected, dependency):
        # A dispatched draft never unlocks its consumers. Re-read a
        # separately protected delivery receipt even for an in-batch producer.
        return self.verified_dependency(approval, dependency)


def _step(runtime, grant, graph, key, now, store, execution):
    """Observe issued work before asking for authority to do anything new."""
    recipe = runtime.recipe()
    item = graph["workers"][key]
    port = authority.CustodyAuthority(runtime.custody,
        current_binding=lambda: binding(runtime, runtime.recipe(), graph),
        current_scope=lambda k: runtime.committed_scope(recipe, (k,)),
        plan=lambda k: runtime.launch(grant, graph, k),
        prior_delivery=lambda ap, k, scope: runtime.prior_delivery(recipe, ap, k, scope), clock=now)
    approval = port.approval(grant)
    stop = approval.mutation_stop
    if execution is None or execution.state in {"reserved", "session_ready", "held", "registered"}:
        if stop:
            return {"state": "blocked", "reason": stop}
        authorize(runtime, grant, graph, key, now)
        runtime.require_routes({key: item})

    def verified_dependency(approval, dep):
        _, scope = authority.read_grant(runtime.custody, grant)
        try:
            return runtime.prior_delivery(recipe, approval, dep, scope["slices"][dep]) is True
        except FileNotFoundError:
            return False

    if execution is None:
        if not all(verified_dependency(approval, dep) for dep in item["depends_on"]):
            return {"state": "waiting", "depends_on": item["depends_on"]}
        with authority.initiative_effect_lock(runtime.custody, grant):
            launch = port.preflight(approval, key)
            if launch is None:
                raise ValueError("draft batch launch scope changed")
            activation = controller.Activation.from_launch(approval, key, launch, managed=True)
            if not store._reserve(activation):
                return {"state": "uncertain", "reason": "execution_changed"}
            execution = store.execution(grant, key)
    activation = execution.activation
    reconcile = getattr(runtime, "reconcile_publication", None)
    if execution.state == "dispatched" and reconcile is not None:
        reconcile(activation)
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


def build(runtime, grant, now, *, handoffs=None):
    """Round-robin dispatch. Native workers run concurrently after release.

    Begin owns process-wide cwd; never register checkouts on Python threads.
    Re-entering after any claimed effect only observes the same native ID.
    """
    graph = retained_graph(runtime, grant)
    workers = graph["workers"]
    reports = {}
    stores = {key: journal(runtime.custody, grant, key) for key in workers}
    visited = set()
    for key, store in stores.items():
        collect_handoffs(handoffs, store, grant, (key,), visited)
    if all(store.execution(grant, key) is None for key, store in stores.items()):
        read_graph(runtime, grant)
    settled = set()
    observing = False
    for _ in range(8):
        changed = False
        for key, store in stores.items():
            if key in settled:
                continue
            execution = store.execution(grant, key)
            if observing and (execution is None or execution.state in {"reserved", "session_ready", "held", "registered"}):
                continue
            try:
                row = _step(runtime, grant, graph, key, now, store, execution)
            except (OSError, ValueError, RuntimeError):
                row = {"state": "blocked", "reason": "draft_worker_unverified"}
            reports[key] = row
            if row["state"] == "uncertain" and row.get("reason") not in {
                    "initiative_grant_inactive", "initiative_grant_revoked", "initiative_qualification_changed",
                    "initiative_authority_unavailable"}:
                # Hold new effects after an ambiguous reply, but do not strand
                # already-issued siblings behind the first missing observation.
                observing = True
            if (row.get("reason") or row["state"] in {"waiting", "blocked", "reprepare", "discovery_reopened"}
                    or execution is not None and row["state"] == execution.state):
                settled.add(key)
            else:
                changed = True
        if not changed:
            break
    for key, store in stores.items():
        collect_handoffs(handoffs, store, grant, (key,), visited)
    return reports
