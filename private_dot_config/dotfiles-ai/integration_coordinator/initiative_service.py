"""Compose managed Initiative Start and Resume inside the private lifecycle owner."""

from __future__ import annotations

from collections.abc import Callable, Collection, Generator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import datetime
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
from typing import Literal, overload

from . import core, initiative_authority as authority, initiative_controller as controller, initiative_forgejo as forgejo_fixture
from . import initiative_ci as ci, initiative_repair as repair, initiative_status as status
from . import lifecycle as l
from .initiative_evidence import Evidence, ReadBudget, View


@dataclass(frozen=True, slots=True)
class SliceRecipe:
    slice_id: str
    branch: str
    cycle_id: str
    context: str
    risk: str
    plan_path: str
    plan_digest: str


# The two credential IDs of the personal GitHub pilot's transient user service: the
# non-administrative PR/merge writer and the GET-only protection verifier.
GITHUB_CREDENTIAL_ROLES = ("github-writer", "github-verifier")


@dataclass(frozen=True, slots=True)
class GitHubCredentials:
    """Paths of the pilot's two operator-created encrypted files. A recipe never reads their bytes."""

    writer: str
    verifier: str


@dataclass(frozen=True, slots=True)
class RuntimeRecipe:
    authority_checkout: Path
    manifest_path: str
    github_account: str | None
    writer_agent: str
    slices: tuple[SliceRecipe, ...]
    forgejo: forgejo_fixture.Fixture | None = None
    credential_source: Literal["osxkeychain", "systemd"] = "osxkeychain"
    ci_policy: ci.Policy | None = None
    repair_policy: l.InitiativeRepairPolicy | None = None
    workers: dict[str, dict] | None = None
    credentials: GitHubCredentials | None = None

    def slice(self, identifier: str) -> SliceRecipe:
        for item in self.slices:
            if item.slice_id == identifier:
                return item
        raise ValueError("initiative_recipe_slice_unavailable")

    @property
    def consumer(self) -> forgejo_fixture.Consumer | None:
        """The schema 5 adaptation for one real repository; fixture and GitHub recipes have none."""
        return self.forgejo.consumer if self.forgejo is not None else None

    @property
    def digest(self) -> str:
        if self.forgejo is None:
            provider = {"schema_version": 1, "github_account": self.github_account}
        elif self.credential_source == "systemd":
            provider = {"schema_version": 3, "forgejo": self.forgejo.digest, "credential_source": self.credential_source}
        else:
            provider = {"schema_version": 2, "forgejo": self.forgejo.digest}
        if self.ci_policy is not None:
            provider = {**provider, "schema_version": 4, "ci_policy": asdict(self.ci_policy),
                        "repair_policy": self.repair_policy}
        if self.consumer is not None:
            provider = {**provider, "schema_version": 5}
        if self.workers is not None:
            provider = {**provider, "schema_version": 6, "workers": self.workers}
        if self.credentials is not None:
            provider = {**provider, "schema_version": 7, "credentials": asdict(self.credentials)}
        return l.digest({**provider, "authority_checkout": str(self.authority_checkout),
                         "manifest_path": self.manifest_path, "writer_agent": self.writer_agent,
                         "slices": [asdict(item) for item in self.slices]})


def _portable_path(value: object) -> str:
    text = l.text(value, 1024)
    path = PurePosixPath(text)
    if (path.as_posix() != text or not path.parts or path.parts[0] != "docs" or path.suffix != ".json"
            or ".." in path.parts or "\\" in text):
        raise ValueError("initiative_recipe_document_invalid")
    return text


def _identifier(value: object) -> str:
    text = l.text(value, 128)
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", text) is None:
        raise ValueError("initiative_recipe_identifier_invalid")
    return text


def read_recipe(custody: l.Custody) -> RuntimeRecipe:
    """Read only the repository's fixed owner-only runtime recipe."""
    raw = custody._read(custody.directory / "initiative-runtime.json")
    return parse_recipe(json.loads(raw, object_pairs_hook=l.no_duplicates))


def selects_credentials(custody: l.Custody) -> bool:
    """Whether the repository's recipe carries a service-credential selection, read without validating it.

    Any schema 7 document is one, with or without its credentials key, because every reader refuses
    that schema once the key is gone. A recipe that cannot be read as an object may select the
    pilot, so it counts as one.
    """
    try:
        document = json.loads(custody._read(custody.directory / "initiative-runtime.json"),
                              object_pairs_hook=l.no_duplicates)
    except (OSError, ValueError):
        return True
    if not isinstance(document, dict):
        return True
    version = document.get("schema_version")
    return "credentials" in document or (type(version) is int and version == 7)


def parse_recipe(document: object) -> RuntimeRecipe:
    """Validate one decoded owner recipe or a draft-only recipe derived by the helper."""
    value = l.object_value(document)
    version = value.get("schema_version")
    common = {"schema_version", "authority_checkout", "manifest_path", "writer_agent", "slices"}
    provider_fields = {1: {"github_account"}, 2: {"forgejo"}, 3: {"forgejo", "credential_source"}}
    telemetry = None
    repair_policy = None
    consumer = False
    workers = None
    credentials = None
    if type(version) is int and version == 6:
        from .draft_worker_batch import claims

        if set(value) != common | {"github_account", "workers"}:
            raise ValueError("initiative_recipe_invalid")
        workers = claims(value["workers"])
        if any("cycle_id" in item or item["agent"] != value["writer_agent"] for item in workers.values()):
            raise ValueError("initiative_recipe_worker_invalid")
        version = 1
    elif type(version) is int and version == 7:
        if set(value) != common | {"github_account", "credentials"}:
            raise ValueError("initiative_recipe_invalid")
        credentials = _github_credentials(value["credentials"])
        version = 1
    elif type(version) is int and version in (4, 5):
        recovery_fields = {"ci_policy", "repair_policy"}
        legacy_version = 1 if "github_account" in value else (3 if "credential_source" in value else 2)
        if set(value) != common | provider_fields[legacy_version] | recovery_fields:
            raise ValueError("initiative_recipe_invalid")
        # Schema 5 is schema 4 for a real Forgejo repository; it has no GitHub form.
        if version == 5 and legacy_version == 1:
            raise ValueError("initiative_recipe_invalid")
        consumer = version == 5
        telemetry = l.initiative_ci_policy(value["ci_policy"])
        if value["repair_policy"] is not None:
            repair_policy = l.initiative_repair_policy(value["repair_policy"])
        version = legacy_version
    elif type(version) is not int or version not in provider_fields or set(value) != common | provider_fields[version]:
        raise ValueError("initiative_recipe_invalid")
    credential_source: Literal["osxkeychain", "systemd"] = "osxkeychain"
    if version == 3:
        if value["credential_source"] != "systemd":
            raise ValueError("initiative_recipe_credential_source_invalid")
        credential_source = "systemd"
    checkout = Path(l.text(value["authority_checkout"], 4096))
    if (not checkout.is_absolute() or checkout != checkout.resolve() or checkout.as_posix() != value["authority_checkout"]):
        raise ValueError("initiative_recipe_checkout_invalid")
    manifest = _portable_path(value["manifest_path"])
    if re.fullmatch(r"docs/initiatives/[a-z0-9][a-z0-9-]{0,127}/MANIFEST\.json", manifest) is None:
        raise ValueError("initiative_recipe_manifest_invalid")
    account = None
    fixture = None
    if version == 1:
        account = l.text(value["github_account"], 39)
        if re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", account) is None:
            raise ValueError("initiative_recipe_account_invalid")
    else:
        try:
            fixture = forgejo_fixture.parse_fixture(value["forgejo"], consumer=consumer)
        except (TypeError, ValueError, core.Invalid, core.Conflict):
            raise ValueError("initiative_recipe_forgejo_invalid") from None
    agent = l.text(value["writer_agent"], 64)
    if agent not in {"build", "build-gpt", "build-claude"}:
        raise ValueError("initiative_recipe_writer_invalid")
    raw_slices = l.object_value(value["slices"])
    if workers is not None and workers.keys() != raw_slices.keys():
        raise ValueError("initiative_recipe_workers_unbound")
    if not 1 <= len(raw_slices) <= 256:
        raise ValueError("initiative_recipe_population_invalid")
    slices: list[SliceRecipe] = []
    for key, raw_slice in sorted(raw_slices.items()):
        item = l.object_value(raw_slice)
        if set(item) != {"branch", "cycle_id", "context", "risk", "plan_path", "plan_digest"}:
            raise ValueError("initiative_recipe_slice_invalid")
        branch = l.text(item["branch"])
        core._branch(branch)
        context = _identifier(item["context"])
        risk = l.text(item["risk"])
        if "." in context or branch in {"main", "master"} or risk not in {"routine", "elevated", "critical"}:
            raise ValueError("initiative_recipe_slice_invalid")
        slices.append(SliceRecipe(l.initiative_slice_id(key), branch, _identifier(item["cycle_id"]), context, risk,
                                  _portable_path(item["plan_path"]), l.hex_value(item["plan_digest"])))
    if len({item.branch for item in slices}) != len(slices) or len({item.cycle_id for item in slices}) != len(slices):
        raise ValueError("initiative_recipe_slice_duplicate")
    return RuntimeRecipe(checkout, manifest, account, agent, tuple(slices), fixture, credential_source,
                         telemetry, repair_policy, workers, credentials)


def _github_credentials(value: object) -> GitHubCredentials:
    """The schema 7 block: two role references to distinct operator-created encrypted files."""
    try:
        fields = l.object_value(value)
        if set(fields) != {"schema_version", "writer", "verifier"} or type(fields["schema_version"]) is not int \
                or fields["schema_version"] != 1:
            raise ValueError("initiative_recipe_credentials_invalid")
        credentials = GitHubCredentials(forgejo_fixture._credential(fields["writer"]),
                                        forgejo_fixture._credential(fields["verifier"]))
    except (TypeError, ValueError, OSError):
        raise ValueError("initiative_recipe_credentials_invalid") from None
    if credentials.writer == credentials.verifier:
        raise ValueError("initiative_recipe_credentials_invalid")
    return credentials


def installed_writer_digest(package: Path) -> str:
    """One installed identity for both managed launch and read-only attribution."""
    def digest_file(path: Path) -> str:
        if path.resolve(strict=True) != path or not stat.S_ISREG(path.lstat().st_mode):
            raise core.Unavailable("initiative_writer_source_unavailable")
        return hashlib.sha256(path.read_bytes()).hexdigest()

    return l.digest({"writer": digest_file(package / "initiative_opencode.py"),
                     "credential_reader": digest_file(package.parent / "continuous_validation" / "feedback.py")})


def recipe_writer_digest(recipe: RuntimeRecipe, writer: str) -> str:
    if recipe.workers is None:
        return writer
    return l.digest({"writer": writer, "worker_recipe": recipe.digest})


def bind_recipe(recipe: RuntimeRecipe, native_binding: dict) -> dict:
    """Bind the approved launch recipe without copying private paths into the grant."""
    binding = l.initiative_binding(native_binding)
    original = binding["qualification_digest"]
    binding["qualification_digest"] = l.digest({"schema_version": 1, "qualification_digest": original,
                                                "recipe_digest": recipe.digest})
    return binding


@dataclass(frozen=True, slots=True)
class StartPreview:
    recipe: RuntimeRecipe
    snapshot: dict
    proposal: dict
    approval_digest: str
    grant_digest: str

    @property
    def confirmation(self) -> str:
        return f"START {self.snapshot['initiative_id']} {self.approval_digest}"

    @property
    def review(self) -> dict:
        return {"schema_version": 1, "approval_digest": self.approval_digest, "grant_digest": self.grant_digest,
                "confirmation": self.confirmation, "scope": self.snapshot, "proposal": self.proposal,
                "recipe_digest": self.recipe.digest, "authority_checkout": str(self.recipe.authority_checkout),
                **({"github_account": self.recipe.github_account} if self.recipe.forgejo is None else
                   {"forgejo_fixture_digest": self.recipe.forgejo.digest}),
                **({"credential_source": self.recipe.credential_source} if self.recipe.credential_source == "systemd" else {}),
                **({"credential_roles": list(GITHUB_CREDENTIAL_ROLES)} if self.recipe.credentials is not None else {}),
                "writer_agent": self.recipe.writer_agent,
                **({"workers": {key: self.recipe.workers[key] for key in self.snapshot["selected"]}}
                   if self.recipe.workers is not None else {}),
                "slice_plans": [asdict(self.recipe.slice(identifier)) for identifier in self.snapshot["selected"]]}


def open_execution(custody: l.Custody, *, create: bool = False) -> controller.ExecutionStore:
    from . import draft_worker_batch as batch

    path = custody.directory / "initiative-execution.sqlite"
    anchor = custody.directory / "initiative-execution.json"
    # Draft and ordinary child journals have their own owners. Auto's common
    # journal must use the shared claim even when reopened by a dependency read.
    result_guard = None
    if custody.directory == custody.common / "dbsctr/integration":
        result_guard = lambda: batch.result_guard(custody)
    try:
        recorded = custody._read(anchor)
    except FileNotFoundError:
        if not create:
            raise
        try:
            path.lstat()
        except FileNotFoundError:
            pass
        else:
            raise core.Unavailable("initiative_execution_journal_changed") from None
        database = controller.ExecutionStore(path, result_guard=result_guard)
        info = path.lstat()
        custody._write(anchor, l.canonical({"schema_version": 1, "device": info.st_dev, "inode": info.st_ino}))
        return database
    database = controller.ExecutionStore(path, initialize=False, result_guard=result_guard)
    info = path.lstat()
    if recorded != l.canonical({"schema_version": 1, "device": info.st_dev, "inode": info.st_ino}):
        raise core.Unavailable("initiative_execution_journal_changed")
    return database


CIReader = Callable[[controller.Activation, controller.Admission, int], ci.Observation | None]
Handoffs = Callable[[controller.ExecutionStore, controller.Activation], None]


def collect_handoffs(handoffs: Handoffs | None, store: controller.ExecutionStore,
                     grant: str, selected: tuple[str, ...], visited: set[str]) -> None:
    if handoffs is None:
        return
    for key in selected:
        execution = store.execution(grant, key)
        if (execution is not None and execution.activation.managed and key not in visited
                and execution.state in {"dispatched", "admitted", "delivered"}):
            visited.add(key)
            handoffs(store, execution.activation)


@dataclass(frozen=True, slots=True)
class StatusRead:
    """Private reader inputs for composing and rechecking an Initiative view."""

    report: dict
    binding: dict
    evidence: View
    authority_stop: str | None
    now: datetime
    proposal: dict
    snapshot: dict
    revoked: bool

    def without_prior_ci(self, members: Collection[str]) -> dict:
        if not members:
            return self.report
        return _project_status(self.proposal, self.snapshot, self.evidence, self.now, self.revoked, members)


def _project_status(proposal: dict, snapshot: dict, view: View, now: datetime, revoked: bool,
                    prior_ci: Collection[str] = ()) -> dict:
    # Repair assessments can depend on the old failure. Keep durable effect
    # reservations and their reconciliation holds, independently of the check.
    reports = {key: row for key, row in view.reports.items() if key not in prior_ci
               or not (row.reason or "").startswith("initiative_repair_")
               or row.reason == "initiative_repair_effect_unresolved"}
    return status.project(proposal, snapshot, view.executions, now=now, repair_used=view.repair_used,
                          verified_dependencies=view.verified_dependencies, revoked=revoked,
                          ci={key: row for key, row in view.telemetry.items() if key not in prior_ci}, reports=reports)


@overload
def read_status(custody: l.Custody, grant_digest: str, *, clock: Callable[[], str],
                include_assignments: Literal[False] = False) -> dict: ...


@overload
def read_status(custody: l.Custody, grant_digest: str, *, clock: Callable[[], str],
                include_assignments: Literal[True], notice_after: int = 0, budget: ReadBudget | None = None) -> StatusRead: ...


def read_status(custody: l.Custody, grant_digest: str, *, clock: Callable[[], str],
                include_assignments: bool = False, notice_after: int = 0,
                budget: ReadBudget | None = None) -> dict | StatusRead:
    if budget is not None:
        budget.remaining()
    proposal, snapshot = authority.read_grant(custody, grant_digest)
    if budget is not None:
        budget.remaining()
    view = Evidence(open_execution(custody)).snapshot(grant_digest, include_assignments=include_assignments,
                                                      notice_after=notice_after, budget=budget)
    if budget is not None:
        budget.remaining()
    now = l.initiative_time(clock())
    revoked = custody.optional_link("initiative_revocation", grant_digest) is not None
    if budget is not None:
        budget.remaining()
    report = _project_status(proposal, snapshot, view, now, revoked)
    if budget is not None:
        budget.remaining()
    if include_assignments:
        return StatusRead(report, l.initiative_binding(proposal["binding"]), view,
                          status._authority_stop(proposal, now, revoked), now, proposal, snapshot, revoked)
    return report


class InitiativeService:
    """One Start owner and one bounded Resume tick over the existing controller."""

    def __init__(self, custody: l.Custody, *, committed_scope: Callable[[RuntimeRecipe, tuple[str, ...]], dict],
                 live_binding: Callable[[RuntimeRecipe], dict], preflight: Callable[[RuntimeRecipe, str, str], controller.Launch],
                 prior_delivery: Callable[[RuntimeRecipe, controller.Approval, str, dict], bool],
                 writer: Callable[[controller.ExecutionStore], controller.Writer], provider: controller.Provider,
                 registration: controller.Registration | None, clock: Callable[[], str],
                 protected_tick: Callable[[RuntimeRecipe, controller.Activation], None] | None = None,
                 ci_reader: CIReader | None = None, repair_route: repair.Route | None = None,
                 review_selection: Callable[[RuntimeRecipe, tuple[str, ...]], None] | None = None,
                 reconcile_publication: Callable[[controller.Activation], None] | None = None,
                 terminal_draft: Callable[[controller.Activation, dict], bool] | None = None,
                 handoffs: Handoffs | None = None,
                 wave_qualification: Callable[[], dict] | None = None,
                 wave_launch: Callable[[RuntimeRecipe, str, str | None], tuple[str, str]] | None = None,
                 wave_locations: Callable[[tuple[str, ...], str], None] | None = None,
                 wave_local_qualification: Callable[[], dict] | None = None) -> None:
        if protected_tick is not None and registration is None:
            raise core.Invalid("initiative_protected_registration_required")
        self.custody = custody
        self.committed_scope, self.live_binding, self.preflight, self.prior_delivery = (
            committed_scope, live_binding, preflight, prior_delivery
        )
        self.writer, self.provider, self.registration, self.clock = writer, provider, registration, clock
        self.protected_tick, self.ci_reader, self.repair_route = protected_tick, ci_reader, repair_route
        self.review_selection = review_selection
        self.reconcile_publication = reconcile_publication
        self.terminal_draft = terminal_draft
        self.handoffs = handoffs
        self.wave_qualification, self.wave_launch = wave_qualification, wave_launch
        self.wave_locations, self.wave_local_qualification = wave_locations, wave_local_qualification

    def _reviewed_repair(self, recipe: RuntimeRecipe, snapshot: dict, requested: tuple[str, ...]) -> l.InitiativeRepairPolicy | None:
        if requested == ("none",) or not requested and recipe.ci_policy is None:
            return None
        selected = requested or repair.CLASSES
        if len(selected) != len(set(selected)) or any(kind not in repair.CLASSES for kind in selected):
            raise ValueError("initiative_repair_selection_invalid")
        enrolled = recipe.repair_policy
        qualified = {} if self.repair_route is None else self.repair_route.qualifications(recipe, snapshot)
        enrolled_classes = {} if enrolled is None else enrolled["class_qualifications"]
        for kind in selected:
            if kind not in enrolled_classes or enrolled_classes[kind] != qualified.get(kind):
                raise ValueError(f"initiative_repair_capability_unavailable:{kind}")
        assert enrolled is not None
        return {"class_qualifications": {kind: enrolled_classes[kind] for kind in sorted(selected)},
                "writable_paths": {key: paths for key, paths in enrolled["writable_paths"].items()
                                   if repair.SOURCE in selected and key in snapshot["selected"]}}

    def _prepare(self, selected: tuple[str, ...], operator_id: str, approved_at: str, expires_at: str,
                 requested: tuple[str, ...] = (), *, wave_limit: int | None = None,
                 discovery_approval: str | None = None, confirming: bool = False) -> StartPreview:
        recipe = read_recipe(self.custody)
        chosen = [recipe.slice(identifier) for identifier in selected]
        if recipe.workers is not None and self.registration is None:
            raise ValueError("initiative_managed_registration_required")
        if self.review_selection is not None:
            self.review_selection(recipe, selected)
        snapshot = self.committed_scope(recipe, selected)
        if snapshot["manifest_path"] != recipe.manifest_path or snapshot["selected"] != list(selected):
            raise ValueError("initiative_recipe_scope_changed")
        binding = bind_recipe(recipe, self.live_binding(recipe))
        fixture = recipe.forgejo
        repository = binding["repository"]
        target_matches = (repository["provider"] == "github" if fixture is None else
                          (repository, binding["target_ref"], binding["root_oid"], binding["policy_digest"],
                           binding["enrollment_digest"]) ==
                          (fixture.repository, fixture.target_ref, fixture.root_oid, fixture.plan.policy_digest,
                           fixture.digest))
        if not target_matches or any("refs/heads/" + item.branch == binding["target_ref"] for item in chosen):
            raise ValueError("initiative_recipe_target_invalid")
        if recipe.ci_policy is not None and self.ci_reader is None:
            raise ValueError("initiative_ci_capability_unavailable")
        repair_policy = self._reviewed_repair(recipe, snapshot, requested)
        operations = ("launch", "admit", "merge") + (("repair",) if repair_policy is not None else ())
        wave = None
        checkouts: tuple[str, ...] = ()
        if wave_limit is not None:
            if (recipe.workers is None or self.wave_qualification is None or self.wave_launch is None
                    or self.wave_locations is None or self.wave_local_qualification is None
                    or recipe.forgejo is not None or recipe.ci_policy is not None):
                raise ValueError("initiative_wave_qualification_unavailable")
            launches = {key: self.wave_launch(recipe, key, discovery_approval) for key in selected}
            checkouts = tuple(checkout for _, checkout in launches.values())
            wave = {**self.wave_qualification(), "schema_version": 1, "reviewed_limit": wave_limit,
                     "origin": "discovery-approval" if discovery_approval is not None else "BEGIN",
                     "discovery_approval": discovery_approval,
                     "launches": {key: digest for key, (digest, _) in launches.items()}}
        elif discovery_approval is not None:
            raise ValueError("initiative_wave_limit_required")
        elif recipe.workers is not None and len(selected) > 1:
            raise ValueError("initiative_wave_review_required: select a single worker")
        proposal = authority.grant_proposal(snapshot, binding=binding, operator_id=operator_id,
                                            approved_at=approved_at, expires_at=expires_at,
                                            allowed_operations=operations, repair_limit=int(repair_policy is not None),
                                            ci_policy=recipe.ci_policy, repair_policy=repair_policy, wave=wave)
        grant_digest = l.digest({"schema_version": 1, "kind": "initiative_grant", "value": proposal})
        if wave is not None:
            assert self.wave_locations is not None
            project = wave["project"]
            assert isinstance(project, str)
            self.wave_locations(checkouts, project)
            if not confirming:
                authority.require_wave(proposal, self.wave_local_qualification, self.clock, initial=True)
        return StartPreview(recipe, snapshot, proposal, l.digest(proposal), grant_digest)

    def preview(self, selected: tuple[str, ...], *, operator_id: str, expires_at: str,
                repair_classes: tuple[str, ...] = (), wave_limit: int | None = None,
                discovery_approval: str | None = None) -> StartPreview:
        return self._prepare(selected, operator_id, self.clock(), expires_at, repair_classes,
                             wave_limit=wave_limit, discovery_approval=discovery_approval)

    def confirm(self, preview: StartPreview, input_line: str | None = None) -> str:
        """Accept the exact operator line, then revalidate before recording the grant."""
        proposal = preview.proposal
        wave = proposal.get("wave", {})
        if wave:
            if input_line is not None:
                raise ValueError("initiative_wave_interactive_review_required")
            lines = []
            if wave["origin"] == "BEGIN":
                lines = [f"BEGIN {preview.recipe.slice(key).cycle_id} {wave['launches'][key]}"
                         for key in preview.snapshot["selected"]]
            authority.confirm_wave(preview.review, [*lines, preview.confirmation])
        elif input_line != preview.confirmation:
            raise ValueError("initiative_confirmation_refused")
        lock = l.digest({"kind": "initiative-journal-initialization"})
        with authority.initiative_effect_lock(self.custody, lock):
            now = l.initiative_time(self.clock())
            if not l.initiative_time(proposal["approved_at"]) <= now < l.initiative_time(proposal["expires_at"]):
                raise ValueError("initiative_confirmation_inactive")
            repair_policy = proposal.get("repair_policy")
            requested = ("none",) if repair_policy is None else tuple(repair_policy["class_qualifications"])
            fresh = self._prepare(tuple(preview.snapshot["selected"]), proposal["operator_id"],
                                  proposal["approved_at"], proposal["expires_at"], requested,
                                  wave_limit=wave.get("reviewed_limit"), discovery_approval=wave.get("discovery_approval"),
                                  confirming=True)
            if fresh != preview:
                raise ValueError("initiative_confirmation_changed")
            if wave:
                authority.require_wave(proposal, self.wave_local_qualification, self.clock, initial=True)
            elif l.initiative_time(self.clock()) >= l.initiative_time(proposal["expires_at"]):
                raise ValueError("initiative_confirmation_inactive")
            open_execution(self.custody, create=True)
            identity = authority.store_grant(self.custody, fresh.snapshot, fresh.proposal,
                                             expected_approval_digest=fresh.approval_digest)
            if identity != fresh.grant_digest:
                raise core.Conflict("initiative_grant_identity_changed")
            return identity

    @contextmanager
    def _reserve_guard(self, _grant_id: str, slice_id: str) -> Generator[None]:
        from . import draft_worker_batch as batch

        with batch.claim_lock(self.custody):
            try:
                cycle_id = read_recipe(self.custody).slice(slice_id).cycle_id
                for grant, key, worker in batch.retained_workers(self.custody):
                    if worker["plan"]["cycle_id"] == cycle_id:
                        raise core.Conflict("initiative_cycle_already_retained")
                    if not batch.settled_claim(self.custody, grant, key, worker, self.terminal_draft):
                        raise core.Conflict("initiative_draft_claim_pending")
            except (OSError, RuntimeError, ValueError, KeyError) as error:
                if isinstance(error, core.Conflict) and str(error) == "worker_result_conflict":
                    raise
                raise core.Unavailable("initiative_draft_claim_unverified") from None
            yield

    def resume(self, grant_digest: str, *, wakeup: bool = False, observe_only: bool = False) -> controller.Report:
        """Reconcile retained claims; issue new effects only with a fresh launch decision."""
        proposal, snapshot = authority.read_grant(self.custody, grant_digest)
        if "wave" in proposal and proposal["wave"]["origin"] == "draft-worker-batch":
            raise ValueError("initiative_wave_operation_invalid")
        # Keep readback, follow-up decisions and report writes in one tick per grant.
        with authority.initiative_effect_lock(self.custody, l.digest(["wave-tick", grant_digest])):
            return self._resume(grant_digest, proposal, snapshot, wakeup, observe_only=observe_only)

    def _resume(self, grant_digest: str, proposal: dict, snapshot: dict, wakeup: bool, *,
                observe_only: bool) -> controller.Report:
        store = open_execution(self.custody)
        visited: set[str] = set()
        selected = tuple(snapshot["selected"])
        handoffs = None if observe_only else self.handoffs
        collect_handoffs(handoffs, store, grant_digest, selected, visited)
        evidence = Evidence(store)
        evidence.initialize()
        recipe = read_recipe(self.custody)

        def dependency(approval: controller.Approval, slice_id: str, scope: dict) -> bool:
            try:
                checked = self.prior_delivery(recipe, approval, slice_id, scope) is True
            except controller._OBSERVATION_ERRORS:
                evidence.dependency(grant_digest, slice_id, False)
                raise
            return evidence.dependency(grant_digest, slice_id, checked)

        port = authority.CustodyAuthority(
            self.custody, current_binding=lambda: bind_recipe(read_recipe(self.custody), self.live_binding(recipe)),
            current_scope=lambda slice_id: self.committed_scope(recipe, (slice_id,)),
            plan=lambda slice_id: self.preflight(recipe, grant_digest, slice_id),
            prior_delivery=dependency, clock=self.clock,
        )
        runtime = controller.InitiativeController(store, port, self.writer(store), self.provider,
            registration=self.registration, reserve_guard=self._reserve_guard,
            launch_guard=lambda identity: authority.initiative_effect_lock(self.custody, identity))
        wave = proposal.get("wave")

        def capacity() -> int:
            if wave is None:
                raise core.Unavailable("initiative_wave_qualification_missing")
            try:
                return authority.require_wave(proposal, self.wave_qualification, self.clock)
            except (ValueError, RuntimeError, OSError):
                raise core.Unavailable("initiative_wave_qualification_changed") from None

        disjoint = frozenset(selected) if wave else frozenset()
        if not observe_only:
            disjoint = disjoint.intersection(recipe.workers or ())
        reports = runtime.advance_wave(grant_digest, disjoint, capacity=capacity if wave and not observe_only else None,
                                        reconcile_publication=self.reconcile_publication,
                                        reverified_delivery=evidence.reverified_delivery if wave else None,
                                        observe_only=observe_only)
        uncertain = any(report.state == "uncertain" for report in reports)
        settled = []
        for report in reports:
            if (not observe_only and not (wave and uncertain) and report.activation_id is not None
                    and report.reason != "worker_result_conflict"
                    and report.state in {"dispatched", "admitted", "uncertain"}):
                active = store.activation(report.activation_id)
                if (active is not None and active.activation.grant_id == grant_digest
                        and (active.state == report.state or active.state == "admitted" and "ci_policy" in proposal)):
                    report = self._advance_protected(recipe, proposal, evidence, active, report, wakeup)
                    uncertain |= report.state == "uncertain"
            evidence.report(grant_digest, report)
            settled.append(report)
        collect_handoffs(handoffs, store, grant_digest, selected, visited)
        if (wave or observe_only) and uncertain:
            return next(row for row in settled if row.state == "uncertain")
        if observe_only:
            # A sibling's permission hold must not hide recovered evidence from the caller.
            return next((row for row in settled if row.reason != "initiative_launch_decision_unavailable"), settled[0])
        # Keep the single-report CLI compatible. A held sibling cannot end
        # --watch while another assignment can still make progress.
        runnable = [row for row in settled if row.state not in {"blocked", "discovery_reopened", "delivered"}]
        if not runnable:
            return next((row for row in settled if row.state != "delivered"), settled[0])
        return min(runnable, key=lambda row: row.next_recheck_at or 0)

    def _authorize_tick(self, activation: controller.Activation, operation: str) -> None:
        proposal, _ = authority.read_grant(self.custody, activation.grant_id)
        stopped = authority._grant_stop(self.custody, activation.grant_id, proposal, self.clock())
        if stopped:
            raise ValueError(stopped)
        if "wave" in proposal:
            try:
                authority.require_wave(proposal, self.wave_qualification, self.clock)
            except (OSError, RuntimeError, ValueError):
                raise core.Unavailable("initiative_qualification_changed") from None
        recipe = read_recipe(self.custody)
        try:
            binding = bind_recipe(recipe, self.live_binding(recipe))
        except (OSError, RuntimeError, ValueError):
            if activation.managed:
                raise core.Unavailable("initiative_authority_unavailable") from None
            raise
        authority.require_grant(
            self.custody, activation.grant_id, binding=binding,
            current=self.committed_scope(recipe, (activation.slice_id,)), slice_id=activation.slice_id,
            operation=operation, now=self.clock(),
        )

    def _authorize_repair(self, activation: controller.Activation, request: repair.Request) -> None:
        recipe = read_recipe(self.custody)
        current = self.committed_scope(recipe, (activation.slice_id,))
        if self.repair_route is None or self.repair_route.qualifications(recipe, current).get(
                request.correction.kind) != request.qualification_digest:
            raise core.Unavailable("initiative_repair_capability_unavailable")
        if self.registration is None or self.registration.observed(activation) is None:
            raise core.Unavailable("initiative_repair_registration_unproved")
        authority.require_grant(
            self.custody, activation.grant_id, binding=bind_recipe(recipe, self.live_binding(recipe)),
            current=current, slice_id=activation.slice_id, operation="repair", now=self.clock(), repair_attempt=1,
            repair_class=request.correction.kind, repair_qualification_digest=request.qualification_digest,
            repair_paths=request.correction.writable_paths,
        )

    def _advance_protected(self, recipe: RuntimeRecipe, proposal: dict, evidence: Evidence,
                           active: controller.Execution, report: controller.Report, wakeup: bool) -> controller.Report:
        activation = active.activation
        telemetry = None
        try:
            if self.protected_tick is None and "ci_policy" not in proposal:
                return report
            recovery = repair.Recovery(self.custody, evidence, self.repair_route, self._authorize_repair)
            retained = evidence.reservation(activation.grant_id)
            if (retained is not None and retained.request.activation_id == activation.activation_id
                    and retained.state == "claimed"):
                # Reconcile a submitted attempt even after revocation, without
                # invoking a CI reader that may also issue work.
                return recovery.advance(active, None, proposal) or report
            operation = "admit" if active.admission is None else "merge"
            if active.admission is not None and "ci_policy" in proposal:
                self._authorize_tick(activation, operation)
                policy = ci.Policy(**proposal["ci_policy"])
                now = int(l.initiative_time(self.clock()).timestamp())
                previous = evidence.telemetry(activation.activation_id)
                if previous is not None and not ci.due(previous, now, wakeup=wakeup):
                    previous_report = evidence.snapshot(activation.grant_id).reports.get(activation.slice_id)
                    return replace(previous_report or report, next_recheck_at=previous.next_recheck_at)
                observation = self._observe_ci(active, previous, now)
                if observation is not None:
                    telemetry = evidence.observe(activation, previous, ci.advance(previous, observation, policy))
                    observation = telemetry.observation
                repaired = recovery.advance(active, observation, proposal)
                if repaired is not None:
                    return replace(repaired, next_recheck_at=telemetry.next_recheck_at if telemetry else None)
                if telemetry is not None and telemetry.observation.state not in {"passed", "stale"}:
                    return replace(report, next_recheck_at=telemetry.next_recheck_at)
            if self.protected_tick is not None and report.state != "uncertain":
                self._authorize_tick(activation, operation)
                ticked = self.protected_tick(recipe, activation)
                waiting = getattr(ticked, "status", None) == "waiting" and getattr(ticked, "detail", None)
                if (report.reason == "native_push_checks_pending" and waiting
                        and waiting != "native_push_checks_pending"):
                    # The evidence reader sees only that the completion row is missing. The
                    # coordinator's own tick knows whether that row is still expected, or is held
                    # for a reason waiting can never clear.
                    report = replace(report, reason=waiting)
        except (core.Unavailable, core.Conflict, core.Ambiguous, core.Invalid, OSError, ValueError) as error:
            reason = "initiative_protected_step_unverified"
            reason_code = str(error)
            if reason_code in {"initiative_material_changed", "initiative_repair_paths_unapproved",
                               "initiative_repair_correction_ambiguous"}:
                return replace(report, state="discovery_reopened", reason="initiative_execution_material_drift")
            if activation.managed and reason_code in controller.TEMPORARY_AUTHORITY_HOLDS:
                return replace(report, state="reconciling", reason=reason_code)
            if reason_code in {"initiative_grant_inactive", "initiative_grant_revoked", "initiative_qualification_changed",
                              "initiative_repair_capability_unavailable", "initiative_repair_qualification_changed"}:
                return replace(report, state="blocked", reason=reason_code)
            return replace(report, state="uncertain", reason=reason,
                           next_recheck_at=telemetry.next_recheck_at if telemetry else None)
        return replace(report, next_recheck_at=telemetry.next_recheck_at if telemetry else None)

    def _observe_ci(self, active: controller.Execution, previous: ci.Telemetry | None,
                    now: int) -> ci.Observation | None:
        assert active.admission is not None
        try:
            if self.ci_reader is not None:
                observation = self.ci_reader(active.activation, active.admission, now)
                if observation is not None:
                    return observation
        except (core.Unavailable, core.Conflict, core.Ambiguous, core.Invalid, OSError):
            return ci.unavailable(previous, now, "provider_read_unavailable")
        return None
