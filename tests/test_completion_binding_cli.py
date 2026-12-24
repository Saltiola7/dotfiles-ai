"""Real approved local Initiative registration/capture; no remote runtime claims."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from test_initiative_cli_approval import initiative
from test_worktrunk_registration import fixture
from test_dbsctr_forgejo_completion import cycle, ready as local_ready


def register_policy(initiative, capsys, *, program=None, runtime=False, inputs=("tracked.txt",),
                    evidence_policy=None, authority="fixture", environment=("PROJECT_MODE",)):
    core, target, path, argv, _, plan_path = initiative
    program = program or [sys.executable, "-c", "print('passed')"]
    receipt = core.initiative_receipt(target / "docs/initiatives/test/MANIFEST.json", "slice-a", target)
    plan = json.loads(plan_path.read_text())
    declaration = {"authority": authority, "argv": program, "inputs": list(inputs),
                   "environment": list(environment), "toolchain_paths": [], "scope_complete": True}
    if runtime:
        declaration["runtime"] = {"probe_argv": program, "probe_timeout_seconds": 5, "max_age_seconds": 3600}
    plan["evidence_policy"] = evidence_policy or {"schema_version": 1,
        "requirements": {name: {"revision": "1", "depends_on": [], "gates": ["domain"]}
                         for name in receipt["requirements"]}, "gates": {"domain": declaration}}
    plan_path.write_text(json.dumps(plan))
    argv = argv[:-2]
    argv[argv.index("--expected-plan-digest") + 1] = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    core.command_begin(core.parser().parse_args([*argv, "--preflight"]))
    prepared = json.loads(capsys.readouterr().out)
    core.command_begin(core.parser().parse_args([
        *argv, "--expected-launch-digest", prepared["launch_digest"], "--approval", "agent-confirmed"]))
    capsys.readouterr()
    return core, target, path, program


def capture(core, program, authority="fixture"):
    args = core.parser().parse_args(["record-evidence", "domain", "--authority", authority, "--", *program])
    return core.command_record_evidence(args)


@pytest.mark.parametrize("declared", [False, True])
@pytest.mark.parametrize("inherited", [None, "", "synthetic-setting"])
def test_bytecode_default_preserves_selected_inputs_and_parent(
        initiative, capsys, monkeypatch, declared, inherited):
    key = "PYTHONDONTWRITEBYTECODE"
    if inherited is None:
        monkeypatch.delenv(key, raising=False)
    else:
        monkeypatch.setenv(key, inherited)
    expected = "1" if inherited is None and not declared else inherited
    program = [sys.executable, "-c",
               "import os, sys; assert sys.dont_write_bytecode == bool(os.getenv('PYTHONDONTWRITEBYTECODE'))"]
    core, root, path, _ = register_policy(initiative, capsys, program=program,
                                          environment=(key,) if declared else ("PROJECT_MODE",))
    popen = subprocess.Popen
    observed = []

    def observe(args, *positional, **kwargs):
        if "--seccomp" in args:
            observed.append((args[-len(program):] == program, kwargs["env"].get(key)))
        return popen(args, *positional, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", observe)
    capture(core, program)
    assert observed == [(False, expected), (True, expected)]
    assert os.environ.get(key) == inherited
    record = core.read_cycle_record(root, path)
    payload = core.load_evidence_binding(root, record, record["gates"]["domain"]["evidence"])
    output = capsys.readouterr()
    assert "synthetic-setting" not in json.dumps([record, payload]) + output.out + output.err
    assert core.evidence_binding_applicability(root, record, "domain")["disposition"] == "retained"
    if declared:
        monkeypatch.setenv(key, "" if inherited is None else "different")
        assert core.evidence_binding_applicability(root, record, "domain")["reason_code"] == "validation_inputs_changed"


@pytest.mark.parametrize("label", [
    "a" * 31,
    "legacy validation",
    "Synthetic-project-validation-authority",
    "Synthetic_project_validation_authority",
    "-".join(["a" * 31] * 3 + ["b" * 30, "c"]),
])
def test_authority_label_is_preserved_through_plan_and_capture(initiative, capsys, label):
    core, _, path, program = register_policy(initiative, capsys, authority=label)
    capture(core, program, label)
    record = json.loads(path.read_text())
    gate = record["gates"]["domain"]
    assert gate["result"] == "passed"
    assert record["evidence"]["items"][gate["evidence"]]["authority"] == label


@pytest.mark.parametrize(("label", "rule"), [
    ("a" * 32, "opaque token"),
    ("synthetic--project-validation-authority", "opaque token"),
    ("a" * 32 + "-validator", "opaque token"),
    ("ghp_SyntheticCredentialShapedValue12345", "secret pattern"),
    ("Bearer synthetic", "secret pattern"),
    ("-".join(["a" * 31] * 4 + ["b"]), "128 UTF-8 bytes"),
    ("", "empty"),
    ("validation\nlabel", "control character"),
    ("validation\udcfflabel", "UTF-8"),
])
def test_authority_label_rejected_before_plan_or_capture(initiative, capsys, monkeypatch, label, rule):
    core, _, path, *_ = initiative
    plan_rule = "invalid evidence policy encoding" if rule == "UTF-8" else rf"policy authority.*{rule}"
    with pytest.raises(RuntimeError, match=plan_rule) as plan_error:
        register_policy(initiative, capsys, authority=label)
    assert not path.exists()
    core, _, path, program = register_policy(initiative, capsys)
    before = path.read_bytes()

    def unexpected_sandbox(*_args, **_kwargs):
        pytest.fail("a rejected authority label must not reach the sandbox")

    monkeypatch.setattr(core, "evidence_sandbox_filter", unexpected_sandbox)
    with pytest.raises(RuntimeError, match=rf"^authority.*{rule}") as capture_error:
        capture(core, program, label)
    assert path.read_bytes() == before
    if label:
        assert label not in str(plan_error.value)
        assert label not in str(capture_error.value)


def test_structured_authority_label_requires_exact_approved_spelling(initiative, capsys):
    label = "Synthetic-project-validation-authority"
    core, _, path, program = register_policy(initiative, capsys, authority=label)
    with pytest.raises(RuntimeError, match="invocation_mismatch"):
        capture(core, program, label.lower())
    record = json.loads(path.read_text())
    assert not record["evidence"].get("bindings")


@pytest.mark.parametrize("attached", [False, True])
def test_plan_previews_declared_nested_pytest_invocation(initiative, capsys, monkeypatch, attached):
    core, root, *_ = initiative
    nested = root / "packages/check"
    nested.mkdir(parents=True)
    (root / "conftest.py").write_text("raise RuntimeError('Parent conftest must stay excluded')\n")
    (nested / "pytest.ini").write_text("[pytest]\naddopts = -ra\n")
    (nested / "conftest.py").write_text(
        "import pytest\n\n@pytest.fixture\ndef nested_config():\n    return 'nested'\n")
    (nested / "test_project.py").write_text(
        "import os\n\ndef test_project(nested_config, pytestconfig):\n"
        "    assert nested_config == 'nested'\n"
        "    assert pytestconfig.inipath.name == 'pytest.ini'\n"
        "    assert pytestconfig.inipath.parent.name == 'check'\n"
        "    assert os.environ['PROJECT_MODE'] == 'ci-fixture'\n")
    core.git(root, "add", "packages", "conftest.py")
    core.git(root, "commit", "-m", "Synthetic nested test project")
    core.git(root, "push", "upstream", "HEAD:refs/heads/base")
    monkeypatch.setenv("PROJECT_MODE", "ci-fixture")
    cut = ["--confcutdir=packages/check"] if attached else ["--confcutdir", "packages/check"]
    program = [sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
               "-c", "packages/check/pytest.ini", *cut, "packages/check/test_project.py::test_project"]
    subprocess.run(program, cwd=root, capture_output=True, check=True, timeout=30)
    core, root, path, _ = register_policy(initiative, capsys, program=program,
                                         inputs=("packages/check", "conftest.py"))
    before = path.read_bytes()
    core.command_evidence_plan(core.parser().parse_args(["evidence-plan", "--json"]))
    gates = json.loads(capsys.readouterr().out)["gates"]
    assert gates["domain"]["invocation"] == {"argv": [Path(sys.executable).name, *program[1:]], "redacted": True}
    assert "invocation" not in gates["behavior"]
    assert "ci-fixture" not in json.dumps(gates)
    assert path.read_bytes() == before
    core.command_evidence_plan(core.parser().parse_args(["evidence-plan", "--gate", "domain"]))
    assert "packages/check/test_project.py::test_project" in capsys.readouterr().out
    declaration = {"argv": ["pytest", "packages/check/test_project.py::private_suffix",
                            "--confcutdir=packages/../check"], "inputs": ["packages/check"]}
    assert core.evidence_invocation_preview(root, declaration)["argv"] == [
        "pytest", "[REDACTED]", "--confcutdir=[REDACTED]"]
    capture(core, program)
    record = core.read_cycle_record(root, path)
    evidence = record["gates"]["domain"]["evidence"]
    assert record["gates"]["domain"]["result"] == "passed"
    assert record["evidence"]["items"][evidence]["argv"] == gates["domain"]["invocation"]["argv"]
    assert core.load_evidence_binding(root, record, evidence)["command_digest"] == core.continuation_digest(program)
    original = record["evidence"]["items"][evidence]
    mismatched = [*program, "-x"]
    with pytest.raises(RuntimeError, match="invocation_mismatch"):
        capture(core, mismatched)
    record = core.read_cycle_record(root, path)
    assert record["evidence"]["items"][evidence] == original
    latest = record["gates"]["domain"]["evidence"]
    assert record["evidence"]["items"][latest]["argv"] == core.sanitized_argv(mismatched)


def test_plan_omits_private_and_ambiguous_arguments(initiative, capsys):
    core, root, *_ = initiative
    program = ["/private/path/python3", "-m", "pytest", "--confcutdir=/private/folder",
               "unknown.py", "--synthetic-opaque", "tracked.txt"]
    core, _, _, _ = register_policy(initiative, capsys, program=program)
    core.command_evidence_plan(core.parser().parse_args(["evidence-plan", "--gate", "domain", "--json"]))
    output = capsys.readouterr().out
    invocation = json.loads(output)["gates"]["domain"]["invocation"]
    assert invocation == {"argv": ["python3", "-m", "pytest", "--confcutdir=[REDACTED]",
                                   "[REDACTED]", "[REDACTED]", "[REDACTED]"], "redacted": True}
    assert "/private" not in output


def test_plan_withholds_inline_code(initiative, capsys):
    core, root, path, program = register_policy(initiative, capsys)
    core.command_evidence_plan(core.parser().parse_args(["evidence-plan", "--gate", "domain", "--json"]))
    output = capsys.readouterr().out
    assert json.loads(output)["gates"]["domain"]["invocation"] == {
        "argv": [Path(sys.executable).name, "[REDACTED]", "[REDACTED]"], "redacted": True}
    assert "print(" not in output
    capture(core, program)
    record = core.read_cycle_record(root, path)
    evidence = record["gates"]["domain"]["evidence"]
    assert record["evidence"]["items"][evidence]["argv"] == json.loads(output)["gates"]["domain"]["invocation"]["argv"]


def test_invocation_projection_is_byte_bounded(initiative, capsys):
    core, root, *_ = initiative
    long_path = "/".join(["config"] * 70)
    (root / long_path).mkdir(parents=True)
    (root / long_path / "test_fixture.py").write_text("def test_fixture(): pass\n")
    core.git(root, "add", "--", long_path)
    core.git(root, "commit", "-m", "Synthetic long test path")
    core.git(root, "push", "upstream", "HEAD:refs/heads/base")
    program = [sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
               *[f"{long_path}/test_fixture.py"] * 12]
    declaration = {"argv": program, "inputs": [long_path]}
    assert core.evidence_invocation_preview(root, declaration) == {"argv": [], "redacted": True}
    core, root, path, _ = register_policy(initiative, capsys, program=program, inputs=(long_path,))
    capture(core, program)
    record = core.read_cycle_record(root, path)
    assert record["gates"]["domain"]["result"] == "passed"
    evidence = record["gates"]["domain"]["evidence"]
    assert record["evidence"]["items"][evidence]["argv"] == core.sanitized_argv(program)


def test_reconciliation_preview_keeps_only_unaffected_bound_execution(initiative, capsys):
    core, root, path, program = register_policy(initiative, capsys)
    capture(core, program)
    record = core.read_cycle_record(root, path)
    evidence = record["gates"]["domain"]["evidence"]
    initial = core.git(root, "rev-parse", "HEAD").stdout.strip()
    current = core.git(root, "symbolic-ref", "--short", "HEAD").stdout.strip()
    core.git(root, "switch", "-c", "target-preview")
    (root / "other.txt").write_text("unrelated\n")
    core.git(root, "add", "other.txt")
    core.git(root, "commit", "-m", "Advance unrelated input")
    unaffected = core.git(root, "rev-parse", "HEAD").stdout.strip()
    (root / "tracked.txt").write_text("changed input\n")
    core.git(root, "commit", "-am", "Advance declared input")
    affected = core.git(root, "rev-parse", "HEAD").stdout.strip()
    core.git(root, "switch", current)
    before = path.read_bytes()
    _, _, report = core.reconciliation_gate_evidence(root, record, target=unaffected, predicting=True)
    assert report["domain"]["disposition"] == "retained"
    assert report["domain"]["evidence"] == evidence
    assert report["behavior"]["reason_code"] == "post_merge_evidence_required"
    assert report["review_integrate"]["reason_code"] == "reconciliation_review_required"
    _, _, report = core.reconciliation_gate_evidence(root, record, target=affected, predicting=True)
    assert report["domain"]["reason_code"] == "target_inputs_changed"
    assert path.read_bytes() == before
    assert core.git(root, "rev-parse", "HEAD").stdout.strip() == initial


def test_reconciliation_requires_review_of_the_actual_merge(initiative, capsys, monkeypatch):
    core, root, path, program = register_policy(initiative, capsys)
    capture(core, program)
    record = core.read_cycle_record(root, path)
    base = core.git(root, "rev-parse", "HEAD").stdout.strip()
    feature = core.git(root, "symbolic-ref", "--short", "HEAD").stdout.strip()
    core.git(root, "switch", "-c", "incoming")
    (root / "other.txt").write_text("target\n")
    core.git(root, "add", "other.txt")
    core.git(root, "commit", "-m", "Advance target")
    target = core.git(root, "rev-parse", "HEAD").stdout.strip()
    core.git(root, "switch", feature)
    core.git(root, "commit", "--allow-empty", "-m", "Feature advance")
    parent = core.git(root, "rev-parse", "HEAD").stdout.strip()
    core.git(root, "merge", "--no-ff", target, "-m", "Reconcile")
    merge = core.git(root, "rev-parse", "HEAD").stdout.strip()
    record["gates"] = {name: record["gates"][name] for name in ("domain", "review_integrate")}
    record["commits"] = [{"id": parent, "gates": []}, {"id": merge, "gates": ["review_integrate"]}]
    review = {"id": "review", "gate": "review_integrate", "result": "passed", "head": parent,
              "content": {"status": "no_content"}, "commit": merge, "paths": {}}
    record["gates"]["review_integrate"].update(result="passed", evidence="review")
    record["evidence"]["items"]["review"] = review
    with pytest.raises(RuntimeError, match="fresh Review/Integrate"):
        core.validate_draft_reconciliation(root, base, target, [parent, merge], [], record=record)
    review["paths"] = core.evidence_path_blobs(root, ["other.txt"], commit=merge)
    original = json.dumps(record, sort_keys=True)
    assert core.validate_draft_reconciliation(root, base, target, [parent, merge], [], record=record) == [parent, merge]
    monkeypatch.setattr(core, "validate_follow_up", lambda *_: {"observed_base": base})
    assert core.validate_follow_up_lineage(root, record, target) == [parent, merge]
    assert json.dumps(record, sort_keys=True) == original


def test_reconciliation_propagates_changed_prerequisite_scope(initiative):
    core, *_ = initiative
    policy = {"requirements": {
        "prerequisite": {"gates": ["domain"], "depends_on": []},
        "dependent": {"gates": ["behavior"], "depends_on": ["prerequisite"]},
        "transitive": {"gates": ["spec"], "depends_on": ["dependent"]},
        "unrelated": {"gates": ["contract"], "depends_on": []},
    }}
    decisions = {gate: {"disposition": "retained"} for gate in ("behavior", "spec", "contract")}
    decisions["domain"] = {"disposition": "rerun_required", "reason_code": "target_inputs_changed"}
    core.apply_evidence_dependency_scope(policy, decisions)
    assert decisions["domain"]["reason_code"] == "target_inputs_changed"
    assert decisions["behavior"]["reason_code"] == "requirement_dependency_changed"
    assert decisions["spec"]["reason_code"] == "requirement_dependency_changed"
    assert decisions["contract"]["disposition"] == "retained"


def test_approved_policy_capture_is_immutable_and_private(initiative, capsys, monkeypatch):
    core, target, path, program = register_policy(initiative, capsys)
    monkeypatch.setenv("PROJECT_MODE", "PRIVATE_ENVIRONMENT_SENTINEL")
    capture(core, program)
    record = core.read_cycle_record(target, path)
    identifier = record["gates"]["domain"]["evidence"]
    original = json.loads(path.read_text())["evidence"]["items"][identifier]
    binding = core.load_evidence_binding(target, record, identifier)
    assert binding["command_digest"] == core.continuation_digest(program)
    assert binding["coverage"] == [{"id": name, "revision": "1"} for name in sorted(record["initiative"]["requirements"])]
    assert "PRIVATE_ENVIRONMENT_SENTINEL" not in repr(binding)
    assert json.loads(path.read_text())["evidence"]["items"][identifier] == original
    capsys.readouterr()
    core.command_status(core.parser().parse_args(["status", "--json"]))
    output = capsys.readouterr().out
    assert "PRIVATE_ENVIRONMENT_SENTINEL" not in output
    assert sys.executable not in output


def test_candidate_rewrite_retains_failed_evidence_but_no_binding(initiative, capsys):
    program = [sys.executable, "-c", "from pathlib import Path; Path('tracked.txt').write_text('changed'); print('passed')"]
    core, target, path, program = register_policy(initiative, capsys, program=program)
    original = (target / "tracked.txt").read_bytes()
    with pytest.raises(RuntimeError, match="checkout_candidate_modified"):
        capture(core, program)
    record = core.read_cycle_record(target, path)
    gate = record["gates"]["domain"]
    assert gate["result"] == record["evidence"]["items"][gate["evidence"]]["result"] == "failed"
    assert not record["evidence"].get("bindings")
    assert (target / "tracked.txt").read_bytes() == original


def test_source_drift_after_validator_start_is_unavailable(initiative, capsys, monkeypatch):
    core, target, path, program = register_policy(initiative, capsys)
    original_popen = core.subprocess.Popen

    def change_source_after_start(args, *positional, **kwargs):
        process = original_popen(args, *positional, **kwargs)
        if isinstance(args, list) and args[-len(program):] == program and "--seccomp" in args:
            (target / "tracked.txt").write_text("separate writer\n")
        return process

    monkeypatch.setattr(core.subprocess, "Popen", change_source_after_start)
    with pytest.raises(RuntimeError, match="checkout_input_drift"):
        capture(core, program)
    record = core.read_cycle_record(target, path)
    assert record["gates"]["domain"]["result"] == "unavailable"
    assert not record["evidence"].get("bindings")
    assert (target / "tracked.txt").read_text() == "separate writer\n"


def test_invocation_mismatch_does_not_execute_or_mint_binding(initiative, capsys):
    core, target, path, _ = register_policy(initiative, capsys)
    program = [sys.executable, "-c", "raise AssertionError('must not execute')"]
    with pytest.raises(RuntimeError, match="invocation_mismatch"):
        capture(core, program)
    record = core.read_cycle_record(target, path)
    assert record["gates"]["domain"]["result"] == "unavailable"
    assert not record["evidence"].get("bindings")


def test_binding_write_failure_preserves_successful_original_execution(initiative, capsys, monkeypatch):
    core, target, path, program = register_policy(initiative, capsys)

    def unavailable(*args, **kwargs):
        raise OSError("Synthetic binding storage unavailable")

    monkeypatch.setattr(core, "store_evidence_binding", unavailable)
    with pytest.raises(RuntimeError, match="binding_custody_unavailable"):
        capture(core, program)
    record = core.read_cycle_record(target, path)
    gate = record["gates"]["domain"]
    assert gate["result"] == "passed" and record["evidence"]["items"][gate["evidence"]]["result"] == "passed"
    assert not record["evidence"].get("bindings")
    assert core.evidence_binding_applicability(target, record, "domain")["disposition"] == "unavailable"


def test_runtime_identity_comes_from_fresh_child_output(initiative, capsys, monkeypatch):
    identity = {"schema_version": 1, "artifact_digest": "a" * 64, "configuration_digest": "b" * 64,
                "target_digest": "c" * 64, "environment_digest": "d" * 64}
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    code = ("import os; from pathlib import Path; assert 'PYTHONDONTWRITEBYTECODE' not in os.environ; "
            "Path(os.environ['DBSCTR_EVIDENCE_OUTPUT']).write_text(" + repr(json.dumps(identity)) + "); print('passed')")
    program = [sys.executable, "-c", code]
    core, target, path, program = register_policy(initiative, capsys, program=program, runtime=True)
    monkeypatch.setenv("DBSCTR_EVIDENCE_OUTPUT", "DO_NOT_USE_CALLER_PATH")
    capture(core, program)
    record = core.read_cycle_record(target, path)
    payload = core.load_evidence_binding(target, record, record["gates"]["domain"]["evidence"])
    assert payload["runtime"]["identity"] == identity
    assert not (target / "DO_NOT_USE_CALLER_PATH").exists()


def amend_policy(core, target, plan_path, capsys, *, source=None):
    manifest = "docs/initiatives/test/MANIFEST.json"
    authority = source if source is not None else target
    receipt = core.initiative_receipt(authority / manifest, "slice-a", authority)
    argv = ["initiative-amend", "--cycle-id", "cycle-1", "--initiative-manifest", manifest,
            "--initiative-slice", "slice-a", "--initiative-digest", receipt["manifest_digest"],
            "--plan", str(plan_path), "--expected-plan-digest", hashlib.sha256(plan_path.read_bytes()).hexdigest(),
            "--reason", "Synthetic policy revision", "--json"]
    if source is not None:
        argv.extend(["--initiative-source", str(source)])
    capsys.readouterr()
    core.command_initiative_amend(core.parser().parse_args([*argv, "--preflight"]))
    prepared = json.loads(capsys.readouterr().out)
    assert prepared["status"] == "preflight"
    apply = [*argv, "--expected-launch-digest", prepared["state_digest"], "--approval", "agent-confirmed"]
    core.command_initiative_amend(core.parser().parse_args(apply))
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "applied"
    return apply


@pytest.mark.parametrize("change", ["editorial", "semantic", "declared_document_input"])
def test_committed_authority_amendment_preserves_only_equivalent_evidence(initiative, fixture, capsys, change):
    core, target, path, argv, _, plan_path = initiative
    manifest = "docs/initiatives/test/MANIFEST.json"
    doc = "docs/specs/test/CHANGELOG.md"
    value = json.loads((target / manifest).read_text())
    requirements = {
        "INT-001": {"revision": "1", "depends_on": [], "gates": ["domain"]},
        "INT-002": {"revision": "1", "depends_on": ["INT-001"], "gates": ["behavior"]},
        "INT-003": {"revision": "1", "depends_on": [], "gates": ["contract"]},
    }
    for name in ("INT-002", "INT-003"):
        value["statements"].append({**value["statements"][0], "id": name})
        value["slices"][0]["requirements"].append(name)
    (target / manifest).write_text(json.dumps(value))
    core.git(target, "commit", "-am", "Declare prerequisite and independent requirements")
    core.git(target, "push", "upstream", "HEAD:refs/heads/base")
    digest = core.initiative_receipt(target / manifest, "slice-a", target)["manifest_digest"]
    argv[argv.index("--initiative-digest") + 1] = digest

    def program(gate):
        return [sys.executable, "-B", "-c", f"print('{gate} checked')"]

    declarations = {
        gate: {"authority": "fixture", "argv": program(gate),
               "inputs": [doc if gate == "domain" and change == "declared_document_input" else "tracked.txt"],
               "environment": [], "toolchain_paths": [], "scope_complete": True}
        for gate in ("domain", "behavior", "contract")
    }
    register_policy(initiative, capsys, evidence_policy={
        "schema_version": 1, "requirements": requirements, "gates": declarations})

    def qualify(gate, *paths):
        selectors = [arg for name in paths for arg in ("--path", name)]
        core.command_record_evidence(core.parser().parse_args([
            "record-evidence", gate, "--authority", "fixture", *selectors, "--", *program(gate)]))

    for gate in ("domain", "behavior", "spec", "contract"):
        qualify(gate)
    before = core.read_cycle_record(target, path)
    core.git(fixture.repo, "merge", "--ff-only", "task")
    revised = ("Require independent acceptance review.\n" if change == "semantic"
               else "Editorial: clarify an existing example.\n")
    (fixture.repo / doc).write_text(revised)
    if change == "semantic":
        value["statements"][0]["text"] = revised.strip()
        (fixture.repo / manifest).write_text(json.dumps(value))
        plan = json.loads(plan_path.read_text())
        plan["evidence_policy"]["requirements"]["INT-001"]["revision"] = "2"
        plan_path.write_text(json.dumps(plan))
    core.git(fixture.repo, "commit", "-am", "Amend committed Discovery artifact")
    amend_policy(core, target, plan_path, capsys, source=fixture.repo)
    after = core.read_cycle_record(target, path)
    assert after["engineering_profile"] == before["engineering_profile"]
    assert after["initiative_amendments"][-1]["receipt"]["manifest_commit"] != before["initiative"]["manifest_commit"]
    assert after["evidence"] == before["evidence"]
    assert after["gates"]["contract"] == before["gates"]["contract"]

    if change == "semantic":
        decisions = core.completion_evidence_dispositions(target, after)
        assert decisions["contract"]["evidence"] == before["gates"]["contract"]["evidence"]
        for gate in ("domain", "behavior"):
            assert after["gates"][gate]["result"] == "pending"
            assert decisions[gate]["disposition"] != "retained"
        return

    (target / doc).write_text(revised)
    qualify("spec", doc)
    core.command_gate_commit(core.parser().parse_args([
        "gate-commit", "--message", "Review amended authority", "--gates", "spec", "--paths", doc]))
    current = core.read_cycle_record(target, path)
    core.require_amendment_completion(target, current)
    decisions = core.completion_evidence_dispositions(target, current)
    assert decisions["contract"]["evidence"] == before["gates"]["contract"]["evidence"]
    if change == "declared_document_input":
        assert decisions["domain"]["reason_code"] == "validation_inputs_changed"
        assert decisions["behavior"]["reason_code"] == "requirement_dependency_changed"
    else:
        for gate in ("domain", "behavior"):
            assert decisions[gate]["disposition"] == "retained"
            assert decisions[gate]["evidence"] == before["gates"][gate]["evidence"]


def test_policy_only_revision_retains_unaffected_binding_and_retries_without_fake_git_commit(initiative, capsys):
    core, target, path, program = register_policy(initiative, capsys)
    capture(core, program)
    before = core.read_cycle_record(target, path)
    identifier = before["gates"]["domain"]["evidence"]
    original_head = core.git(target, "rev-parse", "HEAD").stdout
    plan_path = initiative[-1]
    plan = json.loads(plan_path.read_text())
    plan["evidence_policy"]["gates"]["contract"] = dict(plan["evidence_policy"]["gates"]["domain"])
    plan_path.write_text(json.dumps(plan))
    apply = amend_policy(core, target, plan_path, capsys)
    after = core.read_cycle_record(target, path)
    assert after["gates"]["domain"] == before["gates"]["domain"]
    assert after["evidence"]["items"][identifier] == before["evidence"]["items"][identifier]
    assert after["initiative_amendments"][-1]["schema_version"] == 3
    assert after["applicability_plan"] == before["applicability_plan"]
    assert core.git(target, "rev-parse", "HEAD").stdout == original_head
    core.require_amendment_completion(target, after)
    core.verify_envelope(target, after, "domain")
    capsys.readouterr()
    core.command_evidence_plan(core.parser().parse_args(["evidence-plan", "--gate", "contract", "--json"]))
    planned = json.loads(capsys.readouterr().out)["gates"]["contract"]
    assert planned["obligation"] == "declared" and planned["invocation"]["redacted"]
    snapshot = path.read_bytes()
    core.command_initiative_amend(core.parser().parse_args(apply))
    assert json.loads(capsys.readouterr().out)["status"] == "already_applied"
    assert path.read_bytes() == snapshot


def test_policy_revision_reopens_changed_requirement_and_keeps_original_run(initiative, capsys):
    core, target, path, program = register_policy(initiative, capsys)
    capture(core, program)
    before = core.read_cycle_record(target, path)
    identifier = before["gates"]["domain"]["evidence"]
    plan_path = initiative[-1]
    plan = json.loads(plan_path.read_text())
    for requirement in plan["evidence_policy"]["requirements"].values():
        requirement["revision"] = "2"
    plan_path.write_text(json.dumps(plan))
    amend_policy(core, target, plan_path, capsys)
    after = core.read_cycle_record(target, path)
    assert after["gates"]["domain"]["result"] == "pending"
    assert after["evidence"]["items"][identifier] == before["evidence"]["items"][identifier]
    with pytest.raises(RuntimeError, match="predates"):
        core.amendment_fresh_evidence(target, after, identifier)


@pytest.mark.parametrize("tamper", ["none", "plan", "gate", "runtime", "history"])
def test_legacy_policy_enrollment_has_supported_capture_writer(initiative, capsys, tamper):
    core, target, path, argv, _, plan_path = initiative
    plan = json.loads(plan_path.read_text())
    for gate in ("deploy", "operate"):
        plan["gates"][gate] = {"applicability": "not_applicable", "reason": "Synthetic source-only delivery."}
    plan_path.write_text(json.dumps(plan))
    argv = argv[:-2]
    argv[argv.index("--expected-plan-digest") + 1] = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    core.command_begin(core.parser().parse_args([*argv, "--preflight"]))
    prepared = json.loads(capsys.readouterr().out)
    core.command_begin(core.parser().parse_args([
        *argv, "--expected-launch-digest", prepared["launch_digest"], "--approval", "agent-confirmed"]))
    capsys.readouterr()
    before = core.read_cycle_record(target, path)
    original_plan = before["applicability_plan"]
    plan = json.loads(plan_path.read_text())
    program = [sys.executable, "-c", "print('passed')"]
    # Establish actual legacy source work before approving its updated document
    # authority. Enrollment must not silently bless dirty authority artifacts.
    changelog = "docs/specs/test/CHANGELOG.md"
    (target / changelog).write_text("Synthetic source completion.\n")
    (target / "tracked.txt").write_text("Synthetic source candidate.\n")
    core.command_record_evidence(core.parser().parse_args([
        "record-evidence", "domain", "--authority", "fixture", "--path", "tracked.txt", "--path", changelog,
        "--", *program]))
    core.command_gate_commit(core.parser().parse_args([
        "gate-commit", "--message", "fixture: prepare legacy candidate", "--gates", "domain",
        "--paths", "tracked.txt", changelog]))
    if tamper == "runtime":
        program = [sys.executable, "-c",
            "import hashlib,json,os; from pathlib import Path; "
            "h=lambda value: hashlib.sha256(value).hexdigest(); "
            "identity={'schema_version':1,'artifact_digest':h(Path('tracked.txt').read_bytes()),"
            "'configuration_digest':h(Path('docs/specs/test/README.md').read_bytes()),"
            "'target_digest':h(b'synthetic-target'),'environment_digest':h(b'synthetic-runtime')}; "
            "Path(os.environ['DBSCTR_EVIDENCE_OUTPUT']).write_text(json.dumps(identity)); print('passed')"]
    plan["evidence_policy"] = {"schema_version": 1,
        "requirements": {name: {"revision": "1", "depends_on": [], "gates": ["domain"]}
                         for name in before["initiative"]["requirements"]},
        "gates": {"domain": {"authority": "fixture", "argv": program,
            "inputs": ["tracked.txt"], "environment": [], "toolchain_paths": [], "scope_complete": True}}}
    if tamper == "runtime":
        plan["evidence_policy"]["gates"]["domain"]["runtime"] = {
            "probe_argv": program, "probe_timeout_seconds": 5, "max_age_seconds": 3600}
    plan_path.write_text(json.dumps(plan))
    amend_policy(core, target, plan_path, capsys)
    enrolled = core.read_cycle_record(target, path)
    assert enrolled["initiative_amendments"][-1]["evidence_policy_revision"]["kind"] == "enroll"
    assert enrolled["applicability_plan"] == original_plan
    assert core.effective_evidence_policy(enrolled) == plan["evidence_policy"]
    assert not enrolled["evidence"].get("bindings")
    capture(core, program)
    after = core.read_cycle_record(target, path)
    identifier = after["gates"]["domain"]["evidence"]
    assert core.load_evidence_binding(target, after, identifier)["coverage"]
    assert core.evidence_binding_applicability(target, after, "domain")["disposition"] == "retained"
    (target / "tracked.txt").write_text("Validated synthetic source delivery.\n")
    closure_paths = ["tracked.txt"]  # Gate outputs, not unchanged authority/input files.
    captured = ["record-evidence", "domain", "--authority", "fixture"]
    for selected in closure_paths:
        captured.extend(["--path", selected])
    core.command_record_evidence(core.parser().parse_args([*captured, "--", *program]))
    core.command_gate_commit(core.parser().parse_args([
        "gate-commit", "--message", "fixture: validate enrolled legacy source", "--gates", "domain",
        "--paths", *closure_paths]))
    for name in core.GATES:
        if name != "domain" and enrolled["gates"][name]["applicability"] == "required":
            core.command_record_evidence(core.parser().parse_args([
                "record-evidence", name, "--authority", "fixture", "--", sys.executable, "-c", "print('passed')"]))
    for name in ("README", "BACKLOG", "CHANGELOG"):
        review = ["review-artifact", name, "--result", "changed" if name == "CHANGELOG" else "unchanged",
                  "--reason", "Synthetic source completion review."]
        if name == "CHANGELOG":
            review.extend(["--path", changelog])
        core.command_review(core.parser().parse_args(review))
    # Real native Git push to the fixture's disposable local bare upstream only.
    remote = core.git(target, "remote", "get-url", "upstream").stdout.strip()
    assert remote == str(target.parent / "remote.git")
    core.command_final_push(core.parser().parse_args(["final-push"]))
    completed = core.read_cycle_record(target, path, historical=True)
    assert completed["state"] == "completed"
    assert completed["applicability_plan"] == original_plan
    assert completed["initiative_approval"] == before["initiative_approval"]
    assert completed["evidence"]["items"][identifier] == after["evidence"]["items"][identifier]
    assert core.load_evidence_binding(target, completed, identifier)["coverage"]
    assert target.is_dir() and not core.resolved_active_path(target, bindings=False).exists()
    reference = completed["completion_reconciliation"]
    assert reference["schema_version"] == 2
    proof_path = core.reconciliation_location(target, "cycle-1", reference["digest"], "plan.json")
    proof = core.amendment_json(target, proof_path)
    assert proof["route"] == "final_push" and proof["requirements"]["requirements"]
    assert all(item["disposition"] == "retained" for item in proof["evidence_dispositions"].values())
    if tamper == "plan":
        proof_path.write_text("{}\n")
    elif tamper == "gate":
        completed["gates"]["domain"]["evidence"] = identifier
        core.private_json(path, completed, strict=True)
    elif tamper == "history":
        completed["evidence"]["items"][identifier]["summary"] = "failed"
        core.private_json(path, completed, strict=True)
    elif tamper == "runtime":
        assert proof["evidence_dispositions"]["domain"]["runtime_status"] == "passed"
        assert len(proof["runtime_observations"]) == 1
        observation = proof["runtime_observations"][0]["reference"]["sha256"]
        (core.cycle_dir(target) / "evidence" / "cycle-1" / observation).write_text("{}\n")
    if tamper != "none":
        with pytest.raises(RuntimeError):
            core.read_cycle_record(target, path, historical=True)


def test_local_policy_completion_retains_offline_applicability_custody(local_ready, capsys, monkeypatch):
    c = local_ready
    core, root = c.core, c.root
    before = core.read_cycle_record(root, c.path)
    plan_path = c.begin_argv[c.begin_argv.index("--plan") + 1]
    plan = json.loads(Path(plan_path).read_text())
    program = [sys.executable, "-c", "raise SystemExit(0)"]
    plan["evidence_policy"] = {"schema_version": 1,
        "requirements": {name: {"revision": "1", "depends_on": [], "gates": ["domain"]}
                         for name in before["initiative"]["requirements"]},
        "gates": {"domain": {"authority": "fixture", "argv": program, "inputs": ["tracked.txt"],
                             "environment": [], "toolchain_paths": [], "scope_complete": True}}}
    Path(plan_path).write_text(json.dumps(plan))
    argv = ["initiative-amend", "--cycle-id", "cycle-1", "--initiative-manifest",
        "docs/initiatives/forgejo-identity/MANIFEST.json", "--initiative-slice", "local",
        "--initiative-digest", before["initiative"]["manifest_digest"], "--plan", plan_path,
        "--expected-plan-digest", hashlib.sha256(Path(plan_path).read_bytes()).hexdigest(),
        "--reason", "Synthetic offline policy enrollment", "--json"]
    core.command_initiative_amend(core.parser().parse_args([*argv, "--preflight"]))
    prepared = json.loads(capsys.readouterr().out)
    core.command_initiative_amend(core.parser().parse_args([
        *argv, "--expected-launch-digest", prepared["state_digest"], "--approval", "agent-confirmed"]))
    capsys.readouterr()
    (root / "tracked.txt").write_text("Final offline source.\n")
    core.command_record_evidence(core.parser().parse_args([
        "record-evidence", "domain", "--authority", "fixture", "--path", "tracked.txt", "--", *program]))
    core.command_gate_commit(core.parser().parse_args([
        "gate-commit", "--message", "fixture: validate offline source", "--gates", "domain", "--paths", "tracked.txt"]))
    for name in core.GATES:
        if name != "domain" and before["gates"][name]["applicability"] == "required":
            core.command_record_evidence(core.parser().parse_args([
                "record-evidence", name, "--authority", "fixture", "--", *program]))
    for name in ("README", "BACKLOG", "CHANGELOG"):
        args = ["review-artifact", name, "--result", "changed" if name == "CHANGELOG" else "unchanged",
                "--reason", "Offline source review"]
        if name == "CHANGELOG":
            args.extend(["--path", "docs/specs/test/CHANGELOG.md"])
        core.command_review(core.parser().parse_args(args))
    monkeypatch.setattr(core, "evidence_runtime_probe", c.forbidden)
    capsys.readouterr()
    assert c.invoke("complete-local") == 0
    completed = core.read_cycle_record(root, c.path, historical=True)
    assert completed["completion_reconciliation"]["schema_version"] == 2
    reference = completed["completion_reconciliation"]
    proof = core.amendment_json(root, core.reconciliation_location(root, "cycle-1", reference["digest"], "plan.json"))
    assert proof["route"] == "local" and proof["runtime_observations"] == []
    capsys.readouterr()
    stable = c.path.read_bytes()
    assert c.invoke("complete-local", "--cycle-id", "cycle-1") == 0
    assert c.path.read_bytes() == stable


def test_bound_source_reuses_across_unrelated_head_but_not_changed_inputs(initiative, capsys):
    core, target, path, program = register_policy(initiative, capsys)
    capture(core, program)
    before = path.read_bytes()
    (target / "notes.md").write_text("Unrelated source note.\n")
    core.git(target, "add", "notes.md")
    core.git(target, "commit", "-m", "unrelated fixture note")
    record = core.read_cycle_record(target, path)
    assert core.evidence_binding_applicability(target, record, "domain")["disposition"] == "retained"
    (target / "tracked.txt").write_text("Relevant source change.\n")
    decision = core.evidence_binding_applicability(target, record, "domain")
    assert decision == {"disposition": "rerun_required", "reason_code": "validation_inputs_changed"}
    assert path.read_bytes() == before


def test_observed_target_cannot_revert_previously_delivered_paths(initiative, capsys):
    core, target, path, program = register_policy(initiative, capsys)
    record = core.read_cycle_record(target, path)
    base = core.git(target, "rev-parse", "HEAD").stdout.strip()
    old_tree = core.git(target, "rev-parse", "HEAD^{tree}").stdout.strip()
    (target / "tracked.txt").write_text("Delivered behavior\n")
    core.git(target, "add", "tracked.txt")
    core.git(target, "commit", "-m", "Deliver behavior")
    source = core.git(target, "rev-parse", "HEAD").stdout.strip()
    reverted = core.git(target, "commit-tree", old_tree, "-p", source, "-m", "Later revert").stdout.strip()
    record["git"]["head"] = base
    with core.local_completion_git_context(), pytest.raises(RuntimeError, match="changes delivered source paths"):
        core.completion_target_equivalence(target, record, source, reverted)


def test_pure_accepted_target_context_preserves_exact_native_tree(initiative, capsys):
    core, target, path, _ = register_policy(initiative, capsys)
    source = core.git(target, "rev-parse", "HEAD").stdout.strip()
    tree = core.git(target, "rev-parse", "HEAD^{tree}").stdout.strip()
    merge = core.git(target, "commit-tree", tree, "-p", source, "-m", "Accepted source").stdout.strip()
    selected = [(1, source, merge)]
    with core.local_completion_git_context():
        core.completion_acceptance_context(target, selected, merge, merge)
    (target / "tracked.txt").write_text("Unaccepted change\n")
    core.git(target, "add", "tracked.txt")
    changed_tree = core.git(target, "write-tree").stdout.strip()
    bad = core.git(target, "commit-tree", changed_tree, "-p", merge, "-m", "Unaccepted delta").stdout.strip()
    with core.local_completion_git_context(), pytest.raises(RuntimeError, match="differs from observed target"):
        core.completion_acceptance_context(target, selected, bad, merge)


@pytest.fixture
def runtime_bound(initiative, capsys):
    identity = {"schema_version": 1, "artifact_digest": "a" * 64, "configuration_digest": "b" * 64,
                "target_digest": "c" * 64, "environment_digest": "d" * 64}
    code = "import os; from pathlib import Path; Path(os.environ['DBSCTR_EVIDENCE_OUTPUT']).write_text(" + repr(json.dumps(identity)) + "); print('passed')"
    registered = register_policy(initiative, capsys, program=[sys.executable, "-c", code], runtime=True)
    capture(registered[0], registered[3])
    capsys.readouterr()
    return registered


def systemd_policy(initiative, capsys, unit):
    core, target, _, _, _, _ = initiative
    receipt = core.initiative_receipt(target / "docs/initiatives/test/MANIFEST.json", "slice-a", target)
    program = [sys.executable, "-c",
               "import errno, os, socket; assert 'DBSCTR_EVIDENCE_OUTPUT' not in os.environ; "
               "\ntry: socket.socket(socket.AF_UNIX)\n"
               "except OSError as error: assert error.errno == errno.EPERM\n"
               "else: raise AssertionError('Unix socket permitted')"]
    policy = {"schema_version": 1,
              "requirements": {name: {"revision": "1", "depends_on": [], "gates": ["domain"]}
                               for name in receipt["requirements"]},
              "gates": {"domain": {"authority": "fixture", "argv": program, "inputs": ["tracked.txt"],
                                   "environment": [], "toolchain_paths": [], "scope_complete": True,
                                   "runtime": {"systemd_user_service": unit, "probe_timeout_seconds": 3,
                                               "max_age_seconds": 30}}}}
    return register_policy(initiative, capsys, program=program, evidence_policy=policy)


@pytest.mark.parametrize("unit", ["*.service", "dbsctr-fixture.socket", "--host.service"])
def test_systemd_runtime_requires_literal_service_name(initiative, capsys, unit):
    _, _, path, *_ = initiative
    with pytest.raises(RuntimeError, match="invalid evidence systemd user service"):
        systemd_policy(initiative, capsys, unit)
    assert not path.exists()


@pytest.mark.parametrize("case", [
    "verified", "wrong_unit", "inactive", "unavailable", "malformed", "restart", "expired_capture", "stale",
])
def test_systemd_runtime_requires_target_and_fresh_activation(initiative, capsys, monkeypatch, case):
    unit = "dbsctr-fixture.service"
    core, root, path, program = systemd_policy(initiative, capsys, unit)
    calls = []
    monotonic = core.time.monotonic

    def observe(command, *, cwd, env, timeout):
        assert command == ["/usr/bin/systemctl", "--user", "--no-pager", "show",
                           "--property=Id,LoadState,ActiveState,InvocationID", "--", unit]
        assert cwd == "/" and "DBUS_SESSION_BUS_ADDRESS" not in env and 0 < timeout <= 3
        calls.append(command)
        observed_unit = "different.service" if case == "wrong_unit" else unit
        active = "inactive" if case == "inactive" else "active"
        activation = ("b" if len(calls) >= (2 if case == "restart" else 4) else "a") * 32
        if case == "malformed":
            activation = "0" * 32
        if case == "expired_capture" and len(calls) == 2:
            monkeypatch.setattr(core.time, "monotonic", lambda: monotonic() + 31)
        return subprocess.CompletedProcess(command, int(case == "unavailable"),
            f"Id={observed_unit}\nLoadState=loaded\nActiveState={active}\nInvocationID={activation}\n",
            "PRIVATE_OBSERVER_DIAGNOSTIC")

    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/untrusted/bus")
    monkeypatch.setattr(core, "_forgejo_run", observe)
    if case in {"verified", "stale"}:
        capture(core, program)
        assert len(calls) == 2
        record = core.read_cycle_record(root, path)
        assert record["gates"]["domain"]["result"] == "passed"
        if case == "stale":
            from datetime import timedelta

            clock = core.datetime

            class Later(clock):
                @classmethod
                def now(cls, tz=None):
                    return clock.now(tz) + timedelta(seconds=31)

            monkeypatch.setattr(core, "datetime", Later)
            decision = core.evidence_binding_applicability(root, record, "domain", allow_runtime=True)
            assert decision["reason_code"] == "runtime_acceptance_stale" and len(calls) == 2
        else:
            decision = core.evidence_binding_applicability(root, record, "domain", allow_runtime=True)
            assert decision["runtime_status"] == "passed" and len(calls) == 3
            decision = core.evidence_binding_applicability(root, record, "domain", allow_runtime=True)
            assert decision["reason_code"] == "runtime_identity_changed" and len(calls) == 4
    else:
        with pytest.raises(RuntimeError, match="host_observation_unavailable"):
            capture(core, program)
        record = core.read_cycle_record(root, path)
        assert record["gates"]["domain"]["result"] == "unavailable"
        assert not record["evidence"].get("bindings")
        assert len(calls) == (2 if case in {"restart", "expired_capture"} else 1)
    output = capsys.readouterr()
    assert "PRIVATE_OBSERVER_DIAGNOSTIC" not in output.out + output.err


def test_native_systemd_runtime_rechecks_disposable_service(initiative, capsys):
    import os
    import uuid

    if os.environ.get("DBSCTR_TEST_SYSTEMD_USER") != "1":
        pytest.skip("disposable systemd user-service qualification not selected")
    unit = f"dbsctr-observation-fixture-{uuid.uuid4().hex}.service"
    core, root, path, program = systemd_policy(initiative, capsys, unit)
    subprocess.run(["systemd-run", "--user", "--quiet", "--unit", unit, "--property=Type=exec",
                    "--property=RuntimeMaxSec=60", "/usr/bin/sleep", "60"], check=True, timeout=10)
    try:
        capture(core, program)
        record = core.read_cycle_record(root, path)
        decision = core.evidence_binding_applicability(root, record, "domain", allow_runtime=True)
        assert decision["runtime_status"] == "passed"
        subprocess.run(["systemctl", "--user", "restart", unit], check=True, timeout=10)
        decision = core.evidence_binding_applicability(root, record, "domain", allow_runtime=True)
        assert decision["reason_code"] == "runtime_identity_changed"
    finally:
        subprocess.run(["systemctl", "--user", "stop", unit], check=True, timeout=10)


def test_runtime_applicability_deduplicates_probe_without_reexecuting_acceptance(runtime_bound, monkeypatch):
    core, target, path, _ = runtime_bound
    before = path.read_bytes()
    native = core._forgejo_run
    calls = []

    def observed(*args, **kwargs):
        calls.append(args[0])
        return native(*args, **kwargs)

    monkeypatch.setattr(core, "_forgejo_run", observed)
    record = core.read_cycle_record(target, path)
    cache = {}
    for _ in range(2):
        result = core.evidence_binding_applicability(target, record, "domain", allow_runtime=True, probe_cache=cache)
        assert result["disposition"] == "retained" and result["runtime_status"] == "passed"
    assert len(calls) == 1
    assert path.read_bytes() == before


def test_reconciliation_preview_defers_runtime_and_rejects_expiry(runtime_bound, monkeypatch):
    from datetime import timedelta

    core, root, path, _ = runtime_bound
    record = core.read_cycle_record(root, path)
    monkeypatch.setattr(core, "evidence_runtime_probe", lambda *args: pytest.fail("preview ran a probe"))
    target = core.git(root, "rev-parse", "HEAD").stdout.strip()
    _, _, report = core.reconciliation_gate_evidence(root, record, target=target, predicting=True)
    assert report["domain"]["disposition"] == "runtime_probe_required"

    clock = core.datetime

    class Later(clock):
        @classmethod
        def now(cls, tz=None):
            return clock.now(tz) + timedelta(days=1)

    monkeypatch.setattr(core, "datetime", Later)
    _, _, report = core.reconciliation_gate_evidence(root, record, target=target, predicting=True)
    assert report["domain"]["reason_code"] == "runtime_acceptance_stale"


def test_runtime_probe_denial_is_unavailable_and_never_retried(runtime_bound, monkeypatch, capsys):
    import subprocess

    core, target, path, _ = runtime_bound
    calls = []

    def denied(*args, **kwargs):
        calls.append(args[0])
        return subprocess.CompletedProcess(args[0], 1, "", "PRIVATE_CREDENTIAL_SENTINEL")

    monkeypatch.setattr(core, "_forgejo_run", denied)
    record = core.read_cycle_record(target, path)
    cache = {}
    before = path.read_bytes()
    for _ in range(2):
        assert core.evidence_binding_applicability(target, record, "domain", allow_runtime=True,
                                                  probe_cache=cache)["disposition"] == "unavailable"
    assert len(calls) == 1 and path.read_bytes() == before
    output = capsys.readouterr()
    assert "PRIVATE_CREDENTIAL_SENTINEL" not in output.out + output.err


def test_historical_runtime_binding_reader_never_probes_or_recaptures(runtime_bound, monkeypatch):
    core, target, path, _ = runtime_bound

    def forbidden(*args, **kwargs):
        pytest.fail("Historical evidence reading attempted runtime/source execution")

    monkeypatch.setattr(core, "evidence_runtime_probe", forbidden)
    monkeypatch.setattr(core, "evidence_binding_snapshot", forbidden)
    monkeypatch.setattr(core, "_forgejo_run", forbidden)
    record = core.read_cycle_record(target, path, historical=True)
    payload = core.load_evidence_binding(target, record, record["gates"]["domain"]["evidence"])
    assert payload["runtime"]["identity"]["target_digest"] == "c" * 64


@pytest.mark.parametrize("invalid_output", ["missing", "malformed", "oversized", "symlink", "hardlink"])
def test_untrusted_runtime_output_keeps_execution_without_identity_credit(initiative, capsys, invalid_output):
    setup = "import os; from pathlib import Path; p=Path(os.environ['DBSCTR_EVIDENCE_OUTPUT']); "
    snippets = {
        "missing": "pass",
        "malformed": "p.write_text('{invalid')",
        "oversized": "p.write_text('x' * 65537)",
        "symlink": "p.unlink(); p.symlink_to('identity-does-not-exist')",
        "hardlink": "p.unlink(); os.link('tracked.txt', p)",
    }
    program = [sys.executable, "-c", setup + snippets[invalid_output] + "; print('passed')"]
    core, target, path, program = register_policy(initiative, capsys, program=program, runtime=True)
    with pytest.raises(RuntimeError, match="binding unavailable"):
        capture(core, program)
    record = core.read_cycle_record(target, path)
    assert record["gates"]["domain"]["result"] == "passed"
    assert not record["evidence"].get("bindings")
