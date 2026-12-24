"""Controlled owner and real linked checkouts. No live decision or provider."""
from contextlib import contextmanager
from dataclasses import make_dataclass, replace
from enum import StrEnum
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_discovery_approval_reuse import MANIFEST, ordinary_pair, remote_refs
from test_worktrunk_registration import git as run_git


def git(root, *args):
    return run_git(root, *args).strip()


def controlled_proof(runtime, api):
    """Use the actual sibling contract whenever present in this source tree."""
    if Path(api.__file__).with_name("review_proof.py").is_file():
        return api.review_proof()
    # Independent slice checkout only. Patch the test seam, never module
    # search paths or the CLI's managed-generation check.
    Outcome = StrEnum("Outcome", ["VERIFIED", "REVOKED", "CONFLICT", "UNAVAILABLE", "DECLINED", "SUPERSEDED"])
    proof = SimpleNamespace(
        Outcome=Outcome,
        ReviewBinding=make_dataclass("ReviewBinding", [
            "issuer", "purpose", "service", "conversation", "operator", "challenge", "proposal_digest"], frozen=True),
        ReviewRequest=make_dataclass("ReviewRequest", ["schema_version", "reference", "binding"], frozen=True),
        OwnerDecision=make_dataclass("OwnerDecision", [
            "schema_version", "reference", "binding", "decision_id", "action", "disposition"], frozen=True),
        VerifiedBinding=make_dataclass("VerifiedBinding", ["request", "decision_id"], frozen=True),
    )

    def resolve(request, *, owner):
        decision = owner(request.reference)
        status = decision.disposition if decision.binding == request.binding else Outcome.CONFLICT
        binding = proof.VerifiedBinding(request, decision.decision_id) if status is Outcome.VERIFIED else None
        return SimpleNamespace(outcome=status, binding=binding)

    proof.resolve_review_proof = resolve
    runtime.patch.setattr(api, "review_proof", lambda: proof)
    return proof


class Owner:
    """Model the read-only resolver and a separately qualified effect fence."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.helper = runtime.helper
        self.api = self.helper.ordinary_launch_owner()
        self.proof = controlled_proof(runtime, self.api)
        self.outcome = "verified"
        self.decisions = {}
        self.fenced = False
        self.operations = []
        self.writer_stopped = False
        self.completed = set()
        self.inclusions = set()
        runtime.opt_in()

    def member(self, route, *, writes=("src",), resources=(), inputs=("tests",)):
        argv = route.argv()
        if "--integration-mode" not in argv:
            argv.extend(("--integration-mode", "off"))
        return self.helper.ordinary_launch_member(
            route.checkout, self.helper.parser().parse_args(argv),
            write_set=list(writes), shared_resources=list(resources), inputs=list(inputs))

    def prepare(self, proposal, reference):
        binding = self.proof.ReviewBinding("native", "reviewed_launch", "local", "origin", "operator",
                                           "challenge-" + reference, self.api.digest(proposal))
        self.decisions[reference] = self.proof.OwnerDecision(
            1, reference, binding, "decision-" + reference, "approve", self.proof.Outcome.VERIFIED)
        return self.proof.ReviewRequest(1, reference, binding)

    def approve(self, *members, reference="original"):
        proposal = self.api.proposal(list(members))
        self.api.retain(self.prepare(proposal, reference), proposal, list(members), owner=self)
        return self.api.Request(1, reference, self.api.member_id(members[0]), 0)

    def decision(self, reference):
        return replace(self.decisions[reference], disposition=self.proof.Outcome(self.outcome))

    def included(self, member, dependency, target):
        assert self.fenced
        return (dependency, target) in self.inclusions

    def terminal(self, member, record):
        assert self.fenced
        return (record["cycle_id"], record["initiative_approval"]["authorization_digest"]) in self.completed

    def no_effect(self, request, event):
        assert self.fenced and event["member"] == request.member
        return self.writer_stopped

    @contextmanager
    def fence(self, request):
        assert not self.fenced
        self.fenced = True
        try:
            yield
        finally:
            self.fenced = False

    def permits(self, member, operation, before, after, changed):
        assert self.fenced
        self.operations.append(operation)
        return all(path in ("tracked.txt", "other.txt") for path in changed)

    def run(self, request):
        return self.helper.ordinary_launch(request, owner=self)


def move(route, name="tracked.txt", content="unrelated\n"):
    other = route.checkout.with_name("publisher-" + route.checkout.name)
    if not other.exists():
        git(route.checkout, "clone", "-b", route.upstream_ref, str(route.upstream), str(other))
        git(other, "config", "user.name", "Fixture")
        git(other, "config", "user.email", "fixture@example.invalid")
    path = other / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    git(other, "add", "--", name)
    git(other, "commit", "-m", "independent advance")
    git(other, "push", "origin", "HEAD:refs/heads/" + route.upstream_ref)
    return git(other, "rev-parse", "HEAD")


def change_source(route, path, text):
    (route.source / path).write_text(text)
    git(route.source, "add", path)
    git(route.source, "commit", "-m", "Discovery revision")


def test_closed_selection_advances_once_registers_both_and_survives_restart(ordinary_pair):
    runtime, local, draft = ordinary_pair
    owner = Owner(runtime)
    a, b = owner.member(local), owner.member(draft)
    for bad in ([], [a, a], [a] * 65, [dict(a, schema_version=True)]):
        with pytest.raises(ValueError):
            owner.api.proposal(bad)
    assert owner.api.proposal([a, b]) == owner.api.proposal([b, a])
    request = owner.approve(a, b)
    assert runtime.helper.ordinary_launch(request) == {"status": "review_unavailable"}
    assert owner.run(replace(request, generation=1))["status"] == "stale_generation"
    old = git(draft.checkout, "rev-parse", "HEAD")
    move(draft)
    tip = move(draft, "other.txt")
    refs = remote_refs(draft)
    assert git(draft.checkout, "rev-parse", "HEAD") == old
    runtime.patch.setattr(runtime.helper, "now", lambda: "2099-04-01T00:00:00Z")
    draft_request = replace(request, member=owner.api.member_id(b))
    result = owner.run(draft_request)
    assert result["status"] == "registered"
    assert result["cycle_id"] == "cycle-draft"
    assert owner.operations.count("advance") == 1
    assert git(draft.checkout, "rev-parse", "HEAD") == tip
    record = runtime.helper.read_cycle_record(draft.checkout, draft.cycle_record)
    proof = record["initiative_approval"]
    assert proof["method"] == "reviewed_launch" and proof["schema_version"] == 5
    assert proof["launch_digest"] != b["preview"]["launch_digest"]
    assert record["git"]["head"] == record["delivery"]["base_head"] == tip
    assert remote_refs(draft) == refs
    assert owner.run(request)["status"] == "registered"
    owner.outcome = "revoked"
    runtime.opt_in(False)
    assert owner.run(draft_request) == result
    assert runtime.helper.read_cycle_record(draft.checkout, draft.cycle_record)["initiative_approval"] == proof
    record["git"]["head"] = old
    with pytest.raises(RuntimeError):
        runtime.helper.validate_initiative_approval(proof, root=draft.checkout, cycle_id="cycle-draft", record=record)


@pytest.mark.parametrize("fetch_number", [1, 2, 3])
def test_movement_at_each_fetch_restarts_the_exact_check(ordinary_pair, fetch_number):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    calls, tips = [], []

    def fetch(*args):
        calls.append(1)
        if len(calls) == fetch_number:
            tips.append(move(draft))
        runtime.github_fetch(*args)

    runtime.patch.setattr(runtime.helper, "fetch_github_branch", fetch)
    assert owner.run(request)["status"] == "registered"
    assert owner.operations.count("advance") == 1
    assert json.loads(draft.cycle_record.read_bytes())["git"]["head"] == tips[0]
    assert len(calls) <= 6


def test_second_move_waits_and_retains_the_claim(ordinary_pair):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    member = owner.member(draft)
    request = owner.approve(member)
    competing = owner.approve(member, reference="competing")
    first = move(draft)
    tips = []
    original = runtime.helper.git

    def racing(root, *args, **kw):
        result = original(root, *args, **kw)
        if "merge" in args and "--ff-only" in args:
            tips.append(move(draft, "other.txt"))
        return result

    with runtime.patch.context() as patch:
        patch.setattr(runtime.helper, "git", racing)
        result = owner.run(request)
    assert result["status"] == "waiting_base" and result["generation"] == 1
    assert result["observed"] == tips[0]
    assert owner.run(request)["status"] == "stale_generation"
    assert owner.run(competing)["status"] == "waiting_claim"
    store = owner.api.l.Custody(runtime.helper.common_git_dir(draft.checkout).resolve())
    with pytest.raises(owner.api.core.Conflict, match="ordinary_launch_pending"):
        with owner.api.batch.claim_lock(store):
            pytest.fail("managed owner entered over a pending ordinary launch")
    with pytest.raises(RuntimeError, match="already owns"):
        with runtime.helper.registration_lock(draft.checkout, runtime.helper.parser().parse_args(draft.argv())):
            pytest.fail("another Begin acquired the reserved checkout")
    assert not draft.cycle_record.exists()
    assert git(draft.checkout, "rev-parse", "HEAD") == first
    assert owner.run(replace(request, generation=1))["status"] == "registered"
    assert git(draft.checkout, "rev-parse", "HEAD") == tips[0]


def waiting_manifest(route):
    manifest = json.loads((route.source / MANIFEST).read_bytes())
    manifest["slices"].append({**manifest["slices"][0], "id": "later", "depends_on": ["slice-a"], "tickets": []})
    manifest["release_groups"][0]["members"].append("later")
    return manifest


def prepare_manifest(runtime, route, manifest):
    change_source(route, MANIFEST, json.dumps(manifest))
    *_, digest = runtime.helper.read_initiative_manifest(route.source / MANIFEST, auto_waiting=True)
    route.plan_args[route.plan_args.index("--initiative-digest") + 1] = digest
    return digest


def test_unrelated_wait_does_not_block_a_reviewed_launch(ordinary_pair):
    runtime, local, draft = ordinary_pair
    owner = Owner(runtime)
    prepare_manifest(runtime, draft, waiting_manifest(draft))
    with pytest.raises(RuntimeError, match="dependency is not delivered"):
        runtime.preview(draft)
    request = owner.approve(owner.member(draft))
    tip = move(draft)
    refs = remote_refs(draft)
    assert owner.run(request)["status"] == "registered"
    assert owner.operations.count("advance") == 1
    assert json.loads(draft.cycle_record.read_bytes())["git"]["head"] == tip
    assert remote_refs(draft) == refs and not local.cycle_record.exists()


@pytest.mark.parametrize("change", ["none", "overlap", "conflict"])
def test_waiting_document_owner_preserves_deferral_checks(ordinary_pair, change):
    runtime, local, _ = ordinary_pair
    owner = Owner(runtime)
    later = "docs/specs/test/later.md"
    change_source(local, later, "deferred\n")
    manifest = waiting_manifest(local)
    first = manifest["slices"][0]
    manifest["slices"][-1]["artifacts"] = [later]
    first["deferred_documents"] = {"schema_version": 1, "documents": [{"path": later, "owner": "later"}]}
    prepare_manifest(runtime, local, manifest)
    request = owner.approve(owner.member(local))
    before = git(local.checkout, "rev-parse", "HEAD")
    if change == "overlap":
        first["artifacts"].append(later)
        change_source(local, MANIFEST, json.dumps(manifest))
    elif change == "conflict":
        move(local, MANIFEST, "independent conflicting change\n")
    result = owner.run(request)
    assert not (local.checkout / later).exists()
    if change == "none":
        assert result["status"] == "registered"
        record = runtime.helper.read_cycle_record(local.checkout, local.cycle_record)
        assert record["initiative"]["deferred_documents"][0]["path"] == later
        runtime.helper.verify_discovery_import(local.checkout, record)
        assert owner.run(request) == result
    else:
        assert result["status"] == "review_required"
        assert not local.cycle_record.exists() and git(local.checkout, "rev-parse", "HEAD") == before


def test_reviewed_section_readback_keeps_waits_separate_from_authority(ordinary_pair):
    runtime, local, _ = ordinary_pair
    owner = Owner(runtime)
    shared = "docs/specs/test/shared.md"
    section = "<!-- dbsctr:begin body -->\nApproved\n<!-- dbsctr:end body -->\n"
    change_source(local, shared, section)
    manifest = waiting_manifest(local)
    manifest["slices"][0]["section_artifacts"] = {
        "schema_version": 1, "documents": [{"path": shared, "sections": ["body"]}]}
    prepare_manifest(runtime, local, manifest)
    request = owner.approve(owner.member(local))
    result = owner.run(request)
    assert result["status"] == "registered" and owner.run(request) == result
    record = runtime.helper.read_cycle_record(local.checkout, local.cycle_record)
    verify = runtime.helper.require_initiative_section_tree
    verify(local.checkout, record, "HEAD")
    with pytest.raises(RuntimeError, match="dependency is not delivered"):
        verify(local.checkout, {"initiative": record["initiative"]}, "HEAD")
    (local.checkout / shared).write_text(section.replace("Approved", "Changed"))
    git(local.checkout, "add", shared)
    with pytest.raises(RuntimeError, match="section authority changed"):
        verify(local.checkout, record, git(local.checkout, "write-tree"))


def test_one_member_cannot_reclassify_a_prerequisite_as_selected(ordinary_pair):
    runtime, local, draft = ordinary_pair
    owner = Owner(runtime)
    manifest = json.loads((local.source / MANIFEST).read_bytes())
    manifest["slices"][1]["depends_on"] = ["slice-a"]
    prepare_manifest(runtime, draft, manifest)
    member = owner.member(draft)
    member["snapshot"]["selected"].append("slice-a")
    with pytest.raises(ValueError, match="ordinary_launch_binding_changed"):
        owner.api.proposal([member])


def test_selected_transitive_prerequisite_must_be_delivered_and_included(ordinary_pair):
    runtime, local, draft = ordinary_pair
    owner = Owner(runtime)
    manifest = json.loads((local.source / MANIFEST).read_bytes())
    manifest["slices"].append({**manifest["slices"][0], "id": "middle", "state": "delivered",
                               "depends_on": ["slice-a"], "tickets": []})
    manifest["release_groups"][0]["members"].append("middle")
    manifest["slices"][1]["depends_on"] = ["middle"]
    prepare_manifest(runtime, draft, manifest)
    request = owner.approve(owner.member(draft))
    before = git(draft.checkout, "rev-parse", "HEAD")
    target = move(draft)
    owner.inclusions.update({("middle", target), ("slice-a", target)})
    assert owner.run(request) == {"status": "waiting_dependency", "generation": 1}
    manifest["slices"][0]["state"] = "delivered"
    change_source(local, MANIFEST, json.dumps(manifest))
    owner.inclusions.remove(("slice-a", target))
    assert owner.run(replace(request, generation=1)) == {"status": "waiting_dependency", "generation": 2}
    assert not draft.cycle_record.exists() and git(draft.checkout, "rev-parse", "HEAD") == before
    owner.inclusions.add(("slice-a", target))
    assert owner.run(replace(request, generation=2))["status"] == "registered"


@pytest.mark.parametrize("changed", [False, True])
def test_new_receipt_after_prerequisite_delivery_preserves_only_same_material(ordinary_pair, changed):
    runtime, local, draft = ordinary_pair
    owner = Owner(runtime)
    manifest = json.loads((local.source / MANIFEST).read_bytes())
    manifest["slices"][1]["depends_on"] = ["slice-a"]
    digest = prepare_manifest(runtime, draft, manifest)
    request = owner.approve(owner.member(draft))
    before = git(draft.checkout, "rev-parse", "HEAD")
    move(draft)
    wait = owner.run(request)
    assert wait["status"] == "waiting_dependency"
    assert git(draft.checkout, "rev-parse", "HEAD") == before
    manifest["slices"][0]["state"] = "delivered"
    if changed:
        manifest["statements"][0]["text"] = "different dependency contract"
    change_source(local, MANIFEST, json.dumps(manifest))
    result = owner.run(replace(request, generation=wait["generation"]))
    if changed:
        assert result["status"] == "review_required"
        assert git(draft.checkout, "rev-parse", "HEAD") == before
    else:
        assert result["status"] == "waiting_dependency"
        assert git(draft.checkout, "rev-parse", "HEAD") == before
        assert not draft.cycle_record.exists()
        owner.inclusions.add(("slice-a", git(draft.checkout, "rev-parse", "origin/main")))
        result = owner.run(replace(request, generation=result["generation"]))
        assert result["status"] == "registered"
        receipt = json.loads(draft.cycle_record.read_bytes())["initiative"]
        assert receipt["manifest_digest"] != digest
        assert receipt["manifest_commit"] == git(local.source, "rev-parse", "HEAD")


def test_lost_fast_forward_response_is_reconciled_before_continuing(ordinary_pair):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    target = move(draft)
    original = runtime.helper.git

    def lost(root, *args, **kwargs):
        result = original(root, *args, **kwargs)
        if "--ff-only" in args:
            raise OSError("response lost")
        return result

    with runtime.patch.context() as patch:
        patch.setattr(runtime.helper, "git", lost)
        assert owner.run(request)["status"] == "uncertain"
    observed = owner.run(request)
    assert observed == {"status": "waiting_base", "generation": 1, "observed": target}
    assert not draft.cycle_record.exists()
    assert owner.run(replace(request, generation=1))["status"] == "registered"
    assert owner.operations.count("advance") == 1


def test_withdrawal_during_admission_does_not_move_or_retry(ordinary_pair):
    runtime, _, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    before = git(draft.checkout, "rev-parse", "HEAD")
    move(draft)

    def cancel(*_args):
        owner.outcome = "revoked"
        return True

    runtime.patch.setattr(owner, "permits", cancel)
    assert owner.run(request)["status"] == "revoked"
    owner.outcome = "verified"
    assert owner.run(replace(request, generation=1))["status"] == "revoked"
    assert git(draft.checkout, "rev-parse", "HEAD") == before
    assert not draft.cycle_record.exists()


def test_controlled_proof_is_not_a_new_public_approval_flag(ordinary_pair):
    runtime, local, _ = ordinary_pair
    owner = Owner(runtime)
    member = owner.member(local)
    for option in (["--approval", "agent-confirmed"], ["--resume-existing"], ["--stacked-on", "other"],
                   ["--follow-up-pr", "4"], ["--discovery-approval", "0" * 64], ["--preflight"]):
        args = runtime.helper.parser().parse_args([*local.argv(), "--integration-mode", "off", *option])
        with pytest.raises(RuntimeError):
            runtime.helper.ordinary_launch_member(local.checkout, args, write_set=["src"], shared_resources=[],
                                                   inputs=["tests"])
    request = owner.approve(member)
    assert owner.run(replace(request, schema_version=True))["status"] == "review_unavailable"
    assert owner.run(replace(request, member="0" * 64))["status"] == "review_unavailable"
    assert owner.run(member)["status"] == "review_unavailable"
    assert not local.cycle_record.exists()


@pytest.mark.parametrize("change", [
    "dirty", "ignored", "local", "published", "upstream", "rewind", "profile", "impact",
    "source", "active", "permission", "policy", "revoked", "rebound", "conflict", "unavailable",
])
def test_ineligible_or_material_change_never_moves_task(ordinary_pair, change):
    runtime, local, draft = ordinary_pair
    owner = Owner(runtime)
    request = owner.approve(owner.member(draft))
    root = draft.checkout
    name = {"profile": "docs/specs/draft/README.md", "ignored": "other.txt",
            "impact": "tests/project.py"}.get(change, "tracked.txt")
    move(draft, name)
    if change == "dirty":
        (root / "tracked.txt").write_text("private edits\n")
    elif change == "ignored":
        (draft.cycle_record.parents[2] / "info/exclude").write_text("other.txt\n")
        (root / "other.txt").write_text("keep me\n")
    elif change == "local":
        git(root, "commit", "--allow-empty", "-m", "local")
    elif change == "published":
        git(root, "push", str(draft.upstream), "HEAD:refs/heads/task-draft")
    elif change == "upstream":
        git(root, "branch", "--unset-upstream")
    elif change == "rewind":
        git(root, "push", "--force", str(draft.upstream), "HEAD~1:refs/heads/main")
    elif change == "source":
        change_source(local, "docs/specs/draft/CHANGELOG.md", "changed requirement\n")
    elif change == "active":
        active = runtime.helper.active_path(root)
        active.parent.mkdir(parents=True, exist_ok=True)
        active.write_text("another-cycle\n")
    elif change == "permission":
        runtime.patch.setattr(owner, "permits", lambda *args: False)
    elif change == "policy":
        runtime.opt_in(False)
    elif change in {"revoked", "conflict", "unavailable"}:
        owner.outcome = change
    elif change == "rebound":
        owner.decisions[request.reference] = replace(owner.decisions[request.reference], decision_id="different")
    before = git(root, "rev-parse", "HEAD"), remote_refs(draft), git(root, "status", "--porcelain")
    assert owner.run(request)["status"] in {"review_required", "review_unavailable", "revoked"}
    assert before == (git(root, "rev-parse", "HEAD"), remote_refs(draft), git(root, "status", "--porcelain"))
    assert not draft.cycle_record.exists()
    if change == "ignored":
        assert (root / name).read_text() == "keep me\n"


@pytest.mark.parametrize("failure", ["lost_reply", "during_import", "landed"])
def test_nonempty_import_has_one_verified_effect_or_holds(ordinary_pair, failure):
    runtime, local, _ = ordinary_pair
    owner = Owner(runtime)
    artifact = "docs/specs/test/BACKLOG.md"
    change_source(local, artifact, "approved backlog\n")
    change_source(local, "docs/specs/test/CHANGELOG.md", "approved changes\n")
    source = git(local.source, "rev-parse", "HEAD")
    request = owner.approve(owner.member(local))
    tip = (move(local, artifact, "approved backlog\n") if failure == "landed" else move(local))
    start = runtime.helper.start_cycle
    original = runtime.helper.git

    def lost(*args, **kwargs):
        start(*args, **kwargs)
        raise OSError("reply lost")

    def race(root, *args, **kw):
        result = original(root, *args, **kw)
        if args[0] == "commit" and failure == "during_import":
            move(local, "other.txt")
        return result

    with runtime.patch.context() as patch:
        patch.setattr(runtime.helper, "git", race)
        if failure == "lost_reply":
            patch.setattr(runtime.helper, "start_cycle", lost)
        result = owner.run(request)
    if failure != "landed":
        assert result["status"] == "uncertain"
    commit = git(local.checkout, "rev-parse", "HEAD")
    assert git(local.checkout, "rev-parse", "HEAD^") == tip
    assert git(local.source, "rev-parse", "HEAD") == source
    recovered = owner.run(request)
    assert git(local.checkout, "rev-parse", "HEAD") == commit
    if failure == "during_import":
        assert recovered["status"] == "uncertain" and not local.cycle_record.exists()
    else:
        assert recovered["status"] == "registered"
        record = runtime.helper.read_cycle_record(local.checkout, local.cycle_record)
        assert record["discovery_import"]["commit"] == commit
        assert record["discovery_import"]["source_commit"] == source
        assert len(record["discovery_import"]["artifacts"]) == (1 if failure == "landed" else 2)
        assert list(local.cycle_record.parent.glob("*.json")) == [local.cycle_record]
