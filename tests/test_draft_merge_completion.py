"""Completion at verified merge for cycles whose approved plan binds that contract.

Real Git and the real helper; only the GitHub transport is synthetic, as in the
external completion tests. Identities are public examples. Nothing here
establishes production authentication, consent, CI or deployment acceptance.
"""

import contextlib
import dataclasses
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from integration_coordinator import core as coordinator  # noqa: E402
from integration_coordinator import lifecycle, runtime, tree_proof  # noqa: E402
from integration_coordinator.client import Status, VerifiedOutcome  # noqa: E402
from integration_coordinator.gitproof import GitObjects, ProofPort  # noqa: E402

import test_dbsctrctl as harness
import test_dbsctr_external_completion as external
import test_post_delivery_receipts as post
from test_dbsctr_external_completion import NUMBER, cycle, ready, snapshot  # noqa: F401 - shared fixtures
from test_post_delivery_receipts import URL, delivered, real  # noqa: F401 - shared legacy fixture


CONTRACT = {"schema_version": 1, "contract": "verified_merge"}
MANIFEST = "docs/initiatives/test/MANIFEST.json"
FROZEN = ("commits", "gates", "evidence", "artifact_reviews", "git", "worktree", "initiative",
          "initiative_approval", "initiative_amendments", "initiative_authority_checkpoints",
          "engineering_profile", "applicability_plan", "completion_contract", "publication")


def amend(ws, capsys):
    """Amend the approved Initiative authority; Build imports its closure in the Gate Commit."""
    core, source = ws.core, ws.primary
    manifest = source / MANIFEST
    value = json.loads(manifest.read_text())
    value["title"] += " amended authority"
    # A same-repository amendment freezes every slice artifact at its authority blob.
    value["slices"][0]["artifacts"] = ["docs/specs/test/BACKLOG.md"]
    manifest.write_text(json.dumps(value))
    real("add", MANIFEST, cwd=source)
    real("commit", "-m", "Amended Discovery authority", cwd=source)
    receipt = core.initiative_receipt(manifest, "slice-a", source)
    argv = ["initiative-amend", "--cycle-id", "cycle-1", "--initiative-manifest", MANIFEST,
            "--initiative-slice", "slice-a", "--initiative-source", str(source),
            "--initiative-digest", receipt["manifest_digest"], "--plan", str(ws.plan),
            "--expected-plan-digest", hashlib.sha256(ws.plan.read_bytes()).hexdigest(),
            "--reason", "fixture amendment", "--json"]
    core.command_initiative_amend(core.parser().parse_args([*argv, "--preflight"]))
    digest = json.loads(capsys.readouterr().out)["state_digest"]
    core.command_initiative_amend(core.parser().parse_args(
        [*argv, "--expected-launch-digest", digest, "--approval", "agent-confirmed"]))
    assert json.loads(capsys.readouterr().out)["status"] == "applied"
    (ws.root / MANIFEST).write_bytes(manifest.read_bytes())


bound = pytest.mark.parametrize("cycle", ["merge"], indirect=True)


def configure_tree_proof(core, root, plan_path, monkeypatch, *, repository=external.REPOSITORY, request=None):
    """Independent installer and native result stand-in. No credential or production enrollment."""
    verifier = plan_path.parent / "verifier"
    verifier.write_text(f"""#!{sys.executable} -I
import hashlib, json, os, sys
from pathlib import Path
assert sys.argv[1:] == ["verify"]
assert not set(os.environ).intersection({{"GH_TOKEN", "HOME", "PYTHONPATH", "GITHUB_TOKEN"}})
assert Path.cwd() == Path("/")
request = sys.stdin.buffer.read()
assert set(json.loads(request)) == {{"schema_version", "repository", "profile_blob", "tree_sha",
                                    "authority_id", "check_plan_digest"}}
result = json.loads(Path(__file__).resolve().with_name("result").read_bytes())
result.setdefault("request_digest", hashlib.sha256(request).hexdigest())
print(json.dumps(result))
""")
    verifier.chmod(0o700)
    policy = plan_path.parent / "tree-proof.json"
    plan = json.loads(plan_path.read_text())
    plan["tree_proof"] = {"schema_version": 1, "authority_id": "dagger", "check_plan_digest": "1" * 64}
    plan_path.write_text(json.dumps(plan))
    profile = plan["profile"]
    policy.write_text(json.dumps({"schema_version": 1, "profiles": [{
        "repository": repository, "profile": profile,
        "profile_blob": real("rev-parse", "HEAD:" + profile, cwd=root),
        "authority_id": "dagger", "check_plan_digest": "1" * 64, "verifier": str(verifier),
        "verifier_sha256": hashlib.sha256(verifier.read_bytes()).hexdigest(), "verifier_version": "1.2",
        "producer": "fixture", "environment_digest": "2" * 64, "toolchain_digest": "3" * 64,
        "checks": ["tests", "coverage", "typing", "partition-2"]}]}))
    monkeypatch.setattr(core, "TREE_PROOF_POLICY", policy, raising=False)
    monkeypatch.setattr(core, "TREE_PROOF_UID", os.getuid(), raising=False)


proof_cycle = pytest.mark.parametrize("cycle", [configure_tree_proof], indirect=True)


@contextlib.contextmanager
def configure_signed_tree_proof(core, root, plan_path, monkeypatch):
    if sys.platform != "linux" or not Path("/usr/bin/ssh-keygen").is_file():
        pytest.skip("signed enrollment requires Linux and OpenSSH")
    from integration_coordinator import tree_proof_enrollment as signed

    # Evidence uses a user namespace and a scratch directory under /tmp.
    # Qualify the two mount ancestors by inode in this fixture.
    scratch_ancestors = (Path("/").stat(), Path("/tmp").stat())
    safe_directory = signed.safe_directory
    monkeypatch.setattr(signed, "safe_directory",
                        lambda info, uid: any(os.path.samestat(info, parent) for parent in scratch_ancestors)
                        or safe_directory(info, uid))
    with tempfile.TemporaryDirectory(prefix="tree-proof-fixture-") as directory:
        location = Path(directory)
        trust = location / "trust"
        bundles = location / "bundles"
        trust.mkdir()
        bundles.mkdir()
        verifier = location / "verifier"
        verifier.write_text(f"""#!{sys.executable} -I
import hashlib, json, os, sys
from pathlib import Path
assert sys.argv[1:] == ["verify"]
assert set(os.environ) <= {{"LC_ALL", "PATH"}}
assert Path.cwd() == Path("/")
assert __file__.startswith("/proc/self/fd/")
request = sys.stdin.buffer.read()
value = json.loads(request)
assert value["schema_version"] == 2 and value["policy_serial"] == 7
assert len(value["profile_sha256"]) == 64
result = json.loads(Path({str(location / "result")!r}).read_bytes())
result["request_digest"] = hashlib.sha256(request).hexdigest()
print(json.dumps(result))
""")
        verifier.chmod(0o700)
        plan = json.loads(plan_path.read_bytes())
        plan["profile"] = "docs/specs/test/PROFILE.md"
        projection = {
            "schema_version": 1, "checks": ["coverage", "partition-2", "tests", "typing"],
            "producer": "fixture", "verifier_version": "1.2", "check_plan_digest": "1" * 64,
            "environment_digest": "2" * 64, "toolchain_digest": "3" * 64,
            "gates": {gate: item["applicability"] for gate, item in plan["gates"].items()},
            "evidence_policy": plan.get("evidence_policy"), "graphify": plan.get("graphify"),
        }
        plan["tree_proof"] = {"schema_version": 2, "authority_id": "dagger", "check_plan_digest": "1" * 64,
                              "validation_policy_digest": hashlib.sha256(signed.canonical(projection)).hexdigest()}
        plan_path.write_bytes(signed.canonical(plan))
        profile = root / plan["profile"]
        profile.write_bytes(b"Profile prose.\n\n```dbsctr-validation-policy\n" + signed.canonical(projection) + b"\n```\n")
        real("add", plan["profile"], cwd=root)
        real("commit", "-m", "Synthetic validation profile", cwd=root)
        key = location / "fixture-key"
        ssh = "/usr/bin/ssh-keygen"
        subprocess.run([ssh, "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
        anchor = b" ".join(key.with_suffix(".pub").read_bytes().split()[:2])
        (trust / "issuer.pub").write_bytes(anchor + b"\n")
        (trust / "allowed_signers").write_bytes(
            f'{signed.ISSUER} namespaces="{signed.NAMESPACE}" '.encode() + anchor + b"\n")
        entry = {
            "repository": external.REPOSITORY, "profile": plan["profile"], "authority_id": "dagger",
            "policy_serial": 7, "min_valid_serial": 6, "revoked_serials": [5],
            "valid_from": "2020-01-01T00:00:00Z", "valid_until": "2099-01-01T00:00:00Z",
        }
        bundle = signed.canonical({"schema_version": 1, **entry, "validation_policy": projection,
                                   "verifier": str(verifier),
                                   "verifier_sha256": hashlib.sha256(verifier.read_bytes()).hexdigest()})
        digest = hashlib.sha256(bundle).hexdigest()
        (bundles / f"{digest}.json").write_bytes(bundle)
        with (bundles / f"{digest}.sig").open("wb") as output:
            subprocess.run([ssh, "-Y", "sign", "-f", str(key), "-n", signed.NAMESPACE],
                           input=bundle, stdout=output, stderr=subprocess.PIPE, check=True)
        for path in bundles.iterdir():
            path.chmod(0o600)
        key.unlink()
        (trust / "current.json").write_bytes(
            signed.canonical({"schema_version": 1, "enrollments": [{**entry, "policy_sha256": digest}]}))
        for path in trust.iterdir():
            path.chmod(0o444)
        monkeypatch.setattr(core, "TREE_PROOF_TRUST", trust)
        monkeypatch.setattr(core, "TREE_PROOF_BUNDLES", bundles)
        monkeypatch.setattr(core, "TREE_PROOF_UID", os.getuid())
        monkeypatch.setattr(core, "TREE_PROOF_POLICY", location / "unused-tree-proof.json")
        yield


def signed_cycle_setup(core, root, plan_path, monkeypatch, *, request):
    with contextlib.ExitStack() as stack:
        stack.enter_context(configure_signed_tree_proof(core, root, plan_path, monkeypatch))
        request.addfinalizer(stack.pop_all().close)


signed_cycle = pytest.mark.parametrize("cycle", [signed_cycle_setup], indirect=True)


def test_tree_proof_host_policy_rejects_untrusted_installations(launch, monkeypatch):
    core, fixture, args = launch
    path = Path(args.plan)
    configure_tree_proof(core, fixture.repo, path, monkeypatch, repository="example/test")
    plan = json.loads(path.read_bytes())
    policy = core.TREE_PROOF_POLICY
    raw = policy.read_bytes()
    trusted = json.loads(raw)["profiles"][0]
    verifier = Path(trusted["verifier"])
    profile = {"path": trusted["profile"], "blob": trusted["profile_blob"]}

    def select():
        return core.tree_proof_policy(fixture.native_task, "example/test", profile, plan)

    assert select() == trusted
    for overrides in ({"checks": ["tests", "coverage"]}, {"checks": trusted["checks"] + ["tests"]},
                      {"profile_blob": "0" * 40}, {"verifier_sha256": "2" * 64},
                      {"verifier": str(fixture.native_task / "tracked.txt")}):
        policy.write_text(json.dumps({"schema_version": 1, "profiles": [{**trusted, **overrides}]}))
        with pytest.raises(RuntimeError, match="tree proof"):
            select()
    for data in (b'{"schema_version":1,"schema_version":1,"profiles":[]}', b"{}", b" " * 262145,
                 json.dumps({"schema_version": 1, "profiles": [trusted, trusted]}).encode()):
        policy.write_bytes(data)
        with pytest.raises(RuntimeError, match="tree proof"):
            select()
    policy.write_bytes(raw)
    for target in (policy, verifier):
        original = target.stat().st_mode
        target.chmod(0o777)
        with pytest.raises(RuntimeError, match="tree proof"):
            select()
        target.chmod(original)
        moved = target.rename(target.with_suffix(".saved"))
        target.symlink_to(moved)
        with pytest.raises(RuntimeError, match="tree proof"):
            select()
        moved.replace(target)
    assert select() == trusted
    policy.unlink()
    with pytest.raises(RuntimeError, match="tree proof"):
        select()


def produce(ws, *, repository=external.REPOSITORY):
    ws.executions += 1
    value = {"schema_version": 1, "repository": repository, "tested_tree_sha": ws.tree,
             "check_plan_digest": "1" * 64, "producer": "fixture", "verifier_version": "1.2",
             "environment_digest": "2" * 64, "toolchain_digest": "3" * 64,
             "run_id": f"run-{ws.executions}", "attempt": 1, "object_generation": str(ws.executions),
             "object_digest": "4" * 64, "valid_from": "2020-01-01T00:00:00Z",
             "valid_until": "2099-01-01T00:00:00Z", "tree_reuse": True, "overall_ok": True,
             "checks": {key: "passed" for key in ("tests", "coverage", "typing", "partition-2")}}
    ws.result.write_text(json.dumps(value))
    return value


def test_tree_proof_protocol_requires_a_single_unambiguous_reply(tmp_path):
    ws = SimpleNamespace(result=tmp_path / "result", tree="a" * 40, executions=0)
    reply = produce(ws)
    request = {"schema_version": 1, "tree_sha": ws.tree, "profile_blob": "b" * 40,
               "authority_id": "dagger", "repository": external.REPOSITORY, "check_plan_digest": "1" * 64}
    payload = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    reply["request_digest"] = hashlib.sha256(payload).hexdigest()
    policy = {key: reply[key] for key in tree_proof.EXPECTATIONS}
    policy["checks"] = ["tests", "coverage", "typing", "partition-2"]
    raw = json.dumps(reply).encode()
    now = "2026-06-01T00:00:00Z"
    tree_proof.validate(tree_proof._json(raw), request, policy, now)
    for bad in (raw + raw, raw + b"\xff", raw.replace(b'"tests":', b'"tests": "failed", "tests":'),
                raw.replace(b'"overall_ok":', b'"overall_ok": false, "overall_ok":')):
        with pytest.raises(ValueError):
            tree_proof._json(bad)
    for bad in ({"valid_from": now[:-1]}, {"tree_reuse": 1}, {"object_generation": "../path"},
                {"object_digest": "short"}, {"checks": {**reply["checks"], "extra": "passed"}}):
        with pytest.raises(ValueError):
            tree_proof.validate({**reply, **bad}, request, policy, now)
    with pytest.raises(TimeoutError):
        tree_proof.validate(reply, request, policy, reply["valid_until"])


@pytest.fixture
def candidate(cycle, monkeypatch, capsys):
    ws = post.transport(cycle, monkeypatch, capsys)
    ws.executions, ws.writes = 0, []
    ws.result = ws.core.TREE_PROOF_POLICY.with_name("result")
    ws.fragment = "docs/specs/test/changelog.d/cycle-1.md"
    (ws.root / ws.fragment).parent.mkdir()
    (ws.root / ws.fragment).write_text("Synthetic outcome and evidence.\n")
    post.prepare(ws, deferred=(), extra=(ws.fragment,))
    assert ws.invoke("review-artifact", "CHANGELOG", "--result", "changed", "--reason", "fragment",
                     "--path", ws.fragment) == 0
    ws.capsys.readouterr()
    monkeypatch.setenv("GH_TOKEN", "synthetic-token-never-print")

    def push(_root, _url, _branch, _env, head, before_issue):
        before_issue()
        ws.writes.append(head)

    def remote_head(root, url, ref, env):
        if ref == "refs/heads/main":
            return [ws.base, ref]
        return [ws.writes[-1], ref] if ws.writes else []

    monkeypatch.setattr(ws.core, "push_github_branch", push)
    monkeypatch.setattr(ws.core, "github_remote_head", remote_head)
    return ws


def record_proof(ws):
    assert ws.invoke("record-tree-proof", "--json") == 0, ws.capsys.readouterr().err
    return json.loads(ws.capsys.readouterr().out)


@signed_cycle
def test_signed_tree_proof_binds_literal_profile(cycle):
    ws = cycle
    core = ws.core
    record = json.loads(ws.path.read_bytes())
    profile = record["engineering_profile"]
    launch = record["tree_proof"]["launch"]
    literal = (ws.root / profile["path"]).read_bytes()
    assert launch["profile_sha256"] == hashlib.sha256(literal).hexdigest()
    plan = record["applicability_plan"]
    repository = external.REPOSITORY
    policy = core.tree_proof_policy(ws.root, repository, profile, plan)

    def write_blob(content):
        return subprocess.check_output(["git", "hash-object", "-w", "--stdin"],
                                       cwd=ws.root, input=content).decode().strip()

    revised = write_blob(b"More prose.\n" + literal)
    updated = core.tree_proof_policy(ws.root, repository, {**profile, "blob": revised}, plan)
    assert updated["signed_enrollment"] == policy["signed_enrollment"]
    assert updated["profile_sha256"] != launch["profile_sha256"]
    assert updated["profile_blob"] != policy["profile_blob"]
    for change in (literal.replace(b'"typing"', b'"other"'), literal + b"\n```dbsctr-validation-policy\n"):
        blob = write_blob(change)
        with pytest.raises(RuntimeError, match="tree proof"):
            core.tree_proof_policy(ws.root, repository, {**profile, "blob": blob}, plan)
    for declaration in (None, {k: v for k, v in plan["tree_proof"].items() if k != "validation_policy_digest"}
                        | {"schema_version": 1}):
        candidate_plan = {k: v for k, v in plan.items() if k != "tree_proof"}
        if declaration is not None:
            candidate_plan["tree_proof"] = declaration
        with pytest.raises(RuntimeError, match="tree proof"):
            core.tree_proof_policy(ws.root, repository, profile, candidate_plan)


@signed_cycle
def test_signed_tree_proof_survives_offline_readback(candidate, monkeypatch):
    ws = candidate
    core = ws.core
    produce(ws)
    assert record_proof(ws)["status"] == "verified"
    assert ws.invoke("final-push") == 0, ws.capsys.readouterr().err
    ws.capsys.readouterr()
    assert ws.writes == [ws.head]
    (core.TREE_PROOF_TRUST / "current.json").unlink()
    ws.result.unlink()
    post.land(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    assert append(ws, other, report["receipt_digest"])["cycle_state"] == "completed"


@signed_cycle
def test_signed_tree_proof_rejects_stale_authority_and_untrusted_paths(cycle):
    from integration_coordinator import tree_proof_enrollment as signed

    core = cycle.core
    record = json.loads(cycle.path.read_bytes())

    def select():
        return core.tree_proof_policy(cycle.root, external.REPOSITORY,
                                      record["engineering_profile"], record["applicability_plan"])

    policy = select()
    trust = core.TREE_PROOF_TRUST
    catalog = trust / "current.json"
    retained = catalog.read_bytes()
    entry = json.loads(retained)["enrollments"][0]
    signature = core.TREE_PROOF_BUNDLES / (policy["signed_enrollment"] + ".sig")
    verifier = Path(policy["verifier"])
    for update in ({"policy_serial": 8, "min_valid_serial": 8}, {"min_valid_serial": 8},
                   {"revoked_serials": [7]}, {"valid_until": "2021-01-01T00:00:00Z"},
                   {"policy_sha256": "0" * 64}):
        catalog.chmod(0o600)
        catalog.write_bytes(signed.canonical({"schema_version": 1, "enrollments": [{**entry, **update}]}))
        catalog.chmod(0o444)
        with pytest.raises(RuntimeError, match="tree proof"):
            select()
    catalog.chmod(0o600)
    catalog.write_bytes(retained)
    catalog.chmod(0o444)
    for path in (catalog, trust / "issuer.pub", trust / "allowed_signers", signature, verifier):
        moved = path.rename(path.with_suffix(".original"))
        path.symlink_to(moved)
        with pytest.raises(RuntimeError, match="tree proof"):
            select()
        moved.replace(path)
    for path in (trust, core.TREE_PROOF_BUNDLES, verifier.parent):
        mode = stat.S_IMODE(path.stat().st_mode)
        path.chmod(mode | 0o022)
        with pytest.raises(RuntimeError, match="tree proof"):
            select()
        path.chmod(mode)
    original = signature.read_bytes()
    signature.write_bytes(b"wrong signature\n")
    with pytest.raises(RuntimeError, match="tree proof"):
        select()
    signature.write_bytes(original)
    assert select() == policy


@signed_cycle
@pytest.mark.parametrize("replacement", ["in-place", "rename"])
def test_signed_tree_proof_executes_sealed_bytes(cycle, monkeypatch, replacement):
    ws = cycle
    record = json.loads(ws.path.read_bytes())
    policy = ws.core.tree_proof_policy(ws.root, external.REPOSITORY, record["engineering_profile"],
                                       record["applicability_plan"])
    verifier = Path(policy["verifier"])
    ws.result = verifier.with_name("result")
    ws.tree = "a" * 40
    ws.executions = 0
    produce(ws)
    request = {"schema_version": 2, "tree_sha": ws.tree, **{key: policy[key] for key in (
        "repository", "authority_id", "profile_blob", "check_plan_digest", "profile_sha256", "policy_serial")}}
    popen = subprocess.Popen

    def replace_at_spawn(argv, *args, **kwargs):
        if argv[0].startswith("/proc/self/fd/") and argv[-1] == "verify":
            if replacement == "rename":
                verifier.rename(verifier.with_suffix(".original"))
            verifier.write_bytes(b"#!/bin/sh\nexit 99\n")
            verifier.chmod(0o700)
        return popen(argv, *args, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", replace_at_spawn)
    result = tree_proof.verify(policy, os.getuid(), ws.root, request, ws.core.preservation_output)
    tree_proof.validate(result, request, policy, ws.core.now())
    assert verifier.read_bytes() == b"#!/bin/sh\nexit 99\n"


@proof_cycle
def test_tree_proof_once_stays_separate_from_gates_and_survives_accounting(candidate, monkeypatch):
    ws = candidate
    before = json.loads(ws.path.read_text())
    assert before["execution"]["schema_version"] == 2
    for change in ({"schema_version": 1}, {"schema_version": True}):
        with pytest.raises(RuntimeError, match="execution metadata"):
            ws.core.native_workspace_execution({**before, "execution": {**before["execution"], **change}})
    assert ws.invoke("final-push") == 1 and not ws.writes
    assert "tree proof" in ws.capsys.readouterr().err
    assert json.loads(ws.path.read_text())["state"] == "active"
    produce(ws)
    accepted = record_proof(ws)
    saved = ws.path.read_bytes()
    assert accepted["status"] == "verified" and accepted["tree_sha"] == ws.tree
    assert record_proof(ws) == accepted and ws.path.read_bytes() == saved
    for key in ("gates", "evidence", "commits", "artifact_reviews"):
        assert json.loads(saved)[key] == before[key]
    assert ws.invoke("final-push") == 0, ws.capsys.readouterr().err
    ws.capsys.readouterr()
    assert ws.writes == [ws.head] and ws.executions == 1
    record = json.loads(ws.path.read_text())
    assert record["state"] == "awaiting_merge" and "tree_proof" in record["publication"]["frozen"]
    ws.result.unlink()
    ws.core.TREE_PROOF_POLICY.unlink()
    post.land(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    assert append(ws, other, report["receipt_digest"])["cycle_state"] == "completed"
    assert status(ws)["tree_proof"]["id"] == accepted["id"]


@proof_cycle
def test_tree_proof_refusals_and_supersession_precede_effects(candidate):
    ws = candidate
    good = produce(ws)
    accepted = record_proof(ws)
    for patch in ({"overall_ok": 1}, {"schema_version": True}, {"producer": "another"},
                  {"attempt": True}, {"repository": "wrong/repo"}, {"request_digest": "0" * 64},
                  {"valid_until": "2022-01-01T00:00:00Z"}, {"tested_tree_sha": ws.head},
                  {"checks": {k: v for k, v in good["checks"].items() if k != "coverage"}},
                  {"checks": {**good["checks"], "typing": "skipped"}},
                  {"checks": {**good["checks"], "partition-2": "failed"}},
                  {"toolchain_digest": "0" * 64}, {"error": "synthetic-token-never-print"}):
        ws.result.write_text(json.dumps({**good, **patch}))
        assert ws.invoke("record-tree-proof", "--json") == 1
        output = ws.capsys.readouterr()
        assert "synthetic-token" not in output.err + output.out
    ws.result.write_text(json.dumps(good))
    assert ws.invoke("final-push") == 1 and not ws.writes
    ws.capsys.readouterr()
    assert accepted["id"] in ws.path.read_text()
    record_proof(ws)
    ws.result.unlink()
    assert ws.invoke("final-push") == 1 and not ws.writes
    ws.capsys.readouterr()
    assert ws.invoke("status", "--json") == 0
    status_value = json.loads(ws.capsys.readouterr().out)
    assert status_value["state"] == "active" and status_value["tree_proof"]["status"] == "unavailable"
    assert str(ws.result.parent) not in json.dumps(status_value["tree_proof"])


@proof_cycle
def test_tree_proof_rechecks_effect_and_observes_a_lost_push_without_replay(candidate, monkeypatch):
    ws = candidate
    good = produce(ws)
    accepted = record_proof(ws)
    push = ws.core.push_github_branch

    def revoke_then_issue(*args):
        ws.result.write_text(json.dumps({**good, "overall_ok": False}))
        push(*args)

    monkeypatch.setattr(ws.core, "push_github_branch", revoke_then_issue)
    assert ws.invoke("final-push") == 1
    assert "tree proof" in ws.capsys.readouterr().err and not ws.writes
    record = json.loads(ws.path.read_text())
    assert record["state"] == "finalizing" and record["tree_proof"]["frozen"]["id"] == accepted["id"]
    ws.result.write_text(json.dumps(good))
    record_proof(ws)

    def lose_reply(*args):
        push(*args)
        raise RuntimeError("fixture lost response")

    monkeypatch.setattr(ws.core, "push_github_branch", lose_reply)
    assert ws.invoke("final-push") == 1
    assert "lost response" in ws.capsys.readouterr().err and ws.writes == [ws.head]
    ws.result.unlink()
    # A PR that already exists can be observed even after verifier access ends.
    assert ws.invoke("final-push") == 0, ws.capsys.readouterr().err
    assert ws.writes == [ws.head] and ws.executions == 1


@proof_cycle
def test_tree_proof_must_still_be_valid_before_creating_a_pr(candidate, monkeypatch):
    ws = candidate
    good = produce(ws)
    record_proof(ws)
    monkeypatch.setattr(ws.core, "deliver_draft_pr", ws.deliver)

    def listing(root, env, *args):
        assert args[:2] == ("pr", "list")
        ws.result.write_text(json.dumps({**good, "checks": {}}))
        return []

    monkeypatch.setattr(ws.core, "github_json", listing)
    run = ws.core.subprocess.run

    def guarded(argv, *args, **kwargs):
        assert argv[:3] != ["gh", "pr", "create"]
        return run(argv, *args, **kwargs)

    monkeypatch.setattr(ws.core.subprocess, "run", guarded)
    assert ws.invoke("final-push") == 1
    assert "tree proof" in ws.capsys.readouterr().err and ws.writes == [ws.head]
    assert json.loads(ws.path.read_text())["state"] == "finalizing"


@proof_cycle
@pytest.mark.parametrize("reuse", [False, True])
def test_tree_proof_history_only_change_obeys_producer_reuse(candidate, reuse):
    ws = candidate
    result = produce(ws)
    ws.result.write_text(json.dumps({**result, "tree_reuse": reuse}))
    accepted = record_proof(ws)
    original = (ws.root / ws.fragment).read_text()
    for entry in ("Provisional entry\n", original):
        (ws.root / ws.fragment).write_text(entry)
        post.evidence(ws, "maintain_retire", paths=[ws.fragment])
        assert ws.invoke("gate-commit", "--message", "revise entry", "--gates", "maintain_retire",
                         "--paths", ws.fragment) == 0
    ws.capsys.readouterr()
    head = real("rev-parse", "HEAD", cwd=ws.root)
    assert head != ws.head and real("rev-parse", "HEAD^{tree}", cwd=ws.root) == accepted["tree_sha"]
    if not reuse:
        assert ws.invoke("final-push") == 1 and not ws.writes
        assert "tree proof" in ws.capsys.readouterr().err
        assert ws.invoke("record-tree-proof", "--json") == 1
        assert "inputs_changed" in ws.capsys.readouterr().err
        produce(ws)
        record_proof(ws)
    assert ws.invoke("final-push") == 0, ws.capsys.readouterr().err
    assert ws.writes == [head] and ws.executions == (1 if reuse else 2)


@proof_cycle
def test_tree_proof_custody_pins_policy_and_recovers_an_interrupted_append(candidate, monkeypatch):
    ws = candidate
    produce(ws)
    core = ws.core
    original = json.loads(ws.path.read_text())
    plan = dict(original["applicability_plan"])
    plan.pop("tree_proof")
    with pytest.raises(RuntimeError, match="tree proof"):
        core.apply_stricter_plan(ws.root, original, plan)
    with pytest.raises(RuntimeError, match="tree proof"):
        core.external_source(ws.root, original, ws.head)
    with monkeypatch.context() as patch:
        patch.setattr(core, "save", lambda *_: (_ for _ in ()).throw(RuntimeError("fixture crash")))
        assert ws.invoke("record-tree-proof", "--json") == 1
        assert "fixture crash" in ws.capsys.readouterr().err
    assert json.loads(ws.path.read_text()) == original
    assert ws.invoke("final-push") == 1 and not ws.writes
    assert "interrupted" in ws.capsys.readouterr().err
    accepted = record_proof(ws)
    store = json.loads(ws.path.read_text())["tree_proof"]
    assert store["attempts"] == [accepted["id"]]
    policy = core.TREE_PROOF_POLICY
    raw = policy.read_bytes()
    policy.write_bytes(raw.replace(b'"fixture"', b'"changed"'))
    assert ws.invoke("final-push") == 1 and not ws.writes
    assert "tree proof" in ws.capsys.readouterr().err
    policy.write_bytes(raw)
    accepted = record_proof(ws)
    store = json.loads(ws.path.read_text())["tree_proof"]
    receipt = core.tree_proof_path(ws.root, original, len(store["attempts"]))
    receipt.write_bytes(receipt.read_bytes().replace(ws.tree.encode(), ws.head.encode()))
    assert ws.invoke("final-push") == 1 and not ws.writes
    assert "tree proof custody" in ws.capsys.readouterr().err


@proof_cycle
def test_tree_proof_refuses_concurrent_writer_and_checkout_race(candidate, monkeypatch):
    ws = candidate
    produce(ws)
    observed = ws.core.tree_proof_owner()
    verify = observed.verify
    before = ws.path.read_bytes()

    def changed(*args):
        result = verify(*args)
        (ws.root / ws.fragment).write_text("Changed during verification\n")
        return result

    with ws.core.evidence_lock(ws.root, "local-mutation-cycle-1"):
        assert ws.invoke("record-tree-proof", "--json") == 1
        assert "busy" in ws.capsys.readouterr().err
    monkeypatch.setattr(observed, "verify", changed)
    assert ws.invoke("record-tree-proof", "--json") == 1
    assert "clean owned" in ws.capsys.readouterr().err
    assert ws.path.read_bytes() == before and not ws.writes


@proof_cycle
def test_tree_proof_rechecks_target_after_verification(candidate, monkeypatch):
    ws = candidate
    produce(ws)
    record_proof(ws)
    owner = ws.core.tree_proof_owner()
    verify = owner.verify

    def advance(*args):
        result = verify(*args)
        ws.base = "a" * 40
        return result

    monkeypatch.setattr(owner, "verify", advance)
    assert ws.invoke("final-push") == 1
    assert "publication target changed" in ws.capsys.readouterr().err
    assert json.loads(ws.path.read_text())["state"] == "active" and not ws.writes


@proof_cycle
def test_fragment_edit_invalidates_proof_until_new_admission(candidate):
    ws = candidate
    produce(ws)
    old = record_proof(ws)
    (ws.root / ws.fragment).write_text("Corrected evidence.\n")
    post.evidence(ws, "maintain_retire", paths=[ws.fragment])
    assert ws.invoke("gate-commit", "--message", "correct entry", "--gates", "maintain_retire",
                     "--paths", ws.fragment) == 0
    ws.capsys.readouterr()
    assert ws.invoke("final-push") == 1 and not ws.writes
    assert "tree proof" in ws.capsys.readouterr().err
    ws.tree = real("rev-parse", "HEAD^{tree}", cwd=ws.root)
    assert ws.tree != old["tree_sha"]
    produce(ws)
    assert record_proof(ws)["id"] != old["id"]
    assert ws.invoke("final-push") == 0, ws.capsys.readouterr().err
    assert ws.executions == 2 and ws.writes == [real("rev-parse", "HEAD", cwd=ws.root)]


@pytest.fixture
def published(cycle, monkeypatch, capsys):
    """An amended Initiative cycle published under the contract; its checkout slot is free."""
    ws = post.transport(cycle, monkeypatch, capsys)
    ws.plan = Path(ws.fixture.temp.name) / "plan.json"
    amend(ws, capsys)
    post.prepare(ws, deferred=(), extra=(MANIFEST,))
    assert ws.invoke("final-push") == 0
    output = ws.capsys.readouterr()
    ws.report = output.out
    ws.guidance = output.err
    record = json.loads(ws.path.read_text())
    assert record["state"] == "awaiting_merge" and "completed_at" not in record
    assert record["completion_contract"] == CONTRACT
    assert not ws.core.resolved_active_path(ws.root, bindings=False).exists()
    ws.publication = record["publication"]
    return ws


@pytest.fixture
def waiting(published):
    """The published cycle waits while a second cycle owns its checkout."""
    ws = published
    real("switch", "-c", "cycle-2-branch", "refs/remotes/origin/main", cwd=ws.root)
    plan = ws.plan.with_name("plan-2.json")
    plan.write_text(json.dumps({key: value for key, value in json.loads(ws.plan.read_text()).items()
                                if key != "completion"}))
    ws.core.command_start(ws.core.parser().parse_args([
        "start", "--cycle-id", "cycle-2", "--context", "test", "--risk", "routine",
        "--delivery-intent", "draft_pr", "--plan", str(plan), "--base-branch", "main",
        "--github-account", external.ACCOUNT, "--github-repository", external.REPOSITORY]))
    ws.capsys.readouterr()
    ws.second = ws.core.cycle_dir(ws.root) / "cycles" / "cycle-2.json"
    ws.pointer = ws.core.resolved_active_path(ws.root, bindings=False)
    assert ws.pointer.read_bytes().strip() == b"cycle-2"
    return ws


def elsewhere(ws, monkeypatch, name="observer"):
    """Another checkout of the same repository, with no cycle of its own."""
    other = Path(ws.fixture.temp.name) / name
    real("worktree", "add", "-b", name, str(other), "refs/remotes/origin/main", cwd=ws.root)
    real("branch", "--set-upstream-to=origin/main", cwd=other)
    monkeypatch.chdir(other)
    monkeypatch.setattr(ws.core, "root_dir", lambda: other)
    # The synthetic provider reads the same shared refs and objects through this checkout.
    ws.native.root = other
    return other


def state(ws, other):
    """Bytes that no preview, observation or status read may change."""
    return {"original": snapshot(ws), "other": snapshot(
        type("View", (), {"core": ws.core, "root": other, "path": ws.path})())}


def observe(ws, *extra, cycle_id="cycle-1"):
    return ["complete-external", "--cycle-id", cycle_id, "--pr-number", str(NUMBER),
            "--expected-head", ws.pr_head, "--expected-merge", ws.merge, *extra]


def preview(ws, other, *extra, cycle_id="cycle-1"):
    before = state(ws, other)
    assert ws.invoke(*observe(ws, *extra, cycle_id=cycle_id), "--preview") == 0, ws.capsys.readouterr().err
    report = json.loads(ws.capsys.readouterr().out)
    assert state(ws, other) == before
    return report


def append(ws, other, digest, *extra, cycle_id="cycle-1"):
    argv = observe(ws, "--expected-receipt-digest", digest, "--approval", "agent-confirmed", *extra,
                   cycle_id=cycle_id)
    assert ws.invoke(*argv) == 0, ws.capsys.readouterr().err
    return json.loads(ws.capsys.readouterr().out)


def refused(ws, other, *extra):
    """A read-only preview that refuses: no record, receipt, ref, index or pointer changes."""
    before = state(ws, other)
    names = receipt_names(ws)
    assert ws.invoke(*observe(ws, *extra), "--preview") == 1
    output = ws.capsys.readouterr()
    assert "dbsctrctl:" in output.err and "Traceback" not in output.err
    assert "synthetic-token-never-print" not in output.out + output.err
    assert state(ws, other) == before and receipt_names(ws) == names
    return output.err


def receipt_names(ws):
    directory = ws.core.cycle_dir(ws.root) / "evidence" / "cycle-1" / "post-delivery"
    if not directory.is_dir():
        return []
    return sorted(path.name for path in directory.iterdir() if not path.name.startswith("tmp"))


def status(ws):
    """An offline read: any provider call fails the test."""
    original = ws.core.github_environment
    ws.core.github_environment = lambda _account: pytest.fail("status reached a provider")
    try:
        argv = ["status", "--cycle-id", "cycle-1", "--json"]
        assert ws.invoke(*argv) == 0, ws.capsys.readouterr().err
        report = json.loads(ws.capsys.readouterr().out)
    finally:
        ws.core.github_environment = original
    assert receipt_names(ws) == [f"{item['sequence']:04d}-{item['digest']}.json"
                                 for item in report["observations"]]
    return report


@bound
def test_published_amended_cycle_frees_its_slot_and_completes_by_id_from_another_checkout(
        waiting, monkeypatch):
    ws = waiting
    frozen = json.loads(ws.path.read_text())
    second, pointer = ws.second.read_bytes(), ws.pointer.read_bytes()
    assert "awaiting_merge" in ws.report and ws.publication["head"] == frozen["commits"][-1]["id"]
    post.land(ws)
    other = elsewhere(ws, monkeypatch)

    report = preview(ws, other)
    assert report["schema_version"] == 2 and report["mode"] == "preview"
    assert report["binding"]["kind"] == "publication" and report["binding"]["digest"] == ws.publication["digest"]
    assert report["binding"]["recorded_commits"] == [entry["id"] for entry in frozen["commits"]]
    assert report["native"]["status"] == "merged" and report["native"]["merge"] == ws.merge
    assert report["delivery"]["status"] == "verified" and report["completion"] == {"status": "ready"}
    assert len(report["receipt_digest"]) == 64
    stored = status(ws)
    assert stored["state"] == "awaiting_merge" and stored["latest_observation"] is None
    assert stored["published_at"] == ws.publication["published_at"] and stored["completed_at"] is None

    receipt = append(ws, other, report["receipt_digest"])
    assert receipt["mode"] == "recorded" and receipt["cycle_state"] == "completed"
    record = json.loads(ws.path.read_text())
    for name in FROZEN:
        assert record[name] == frozen[name], name
    assert record["state"] == "completed" and record["completed_at"] == receipt["observed_at"]
    assert record["publication"]["published_at"] < record["completed_at"]
    assert record["merge_completion"]["publication_digest"] == ws.publication["digest"]
    assert record["merge_completion"]["observation_digest"] == receipt["digest"]
    assert "external_completion" not in record
    assert ws.second.read_bytes() == second and ws.pointer.read_bytes() == pointer

    again = append(ws, other, report["receipt_digest"])
    assert again["mode"] == "already_recorded" and again["cycle_state"] == "completed"
    assert {key: again[key] for key in receipt if key != "mode"} == {
        key: value for key, value in receipt.items() if key != "mode"}
    assert ws.path.read_bytes() == json.dumps(record).encode() or json.loads(ws.path.read_text()) == record
    stored = status(ws)
    assert stored["state"] == "completed" and stored["merged_at"] == external.MERGED_AT
    assert stored["latest_observation"]["digest"] == receipt["digest"]
    assert stored["completed_at"] == record["completed_at"] != stored["merged_at"]


def queue_squash_fixture(ws, monkeypatch, defect, start, end):
    post.advance_base(ws)
    tree = real("merge-tree", "--write-tree", ws.new_base, ws.head, cwd=ws.root).splitlines()[0]
    if defect == "wrong_tree":
        tree = post.tree_with(ws, tree, additions=[("foreign.txt", "Other PR\n")])
    post.land(ws, tree=tree, parents=(ws.new_base,))
    ws.native.pull["merged_at"] = end
    introduction = {**ws.native.pull}
    queue_ref = f"gh-readonly-queue/main/pr-{NUMBER}-{ws.new_base}"
    run = {"id": 123, "event": "merge_group", "head_branch": queue_ref,
           "head_sha": ws.merge, "head_commit": {"id": ws.merge, "tree_id": tree},
           "status": "completed", "conclusion": "success", "created_at": start,
           "updated_at": start, "repository": {"full_name": external.REPOSITORY},
           "head_repository": {"full_name": external.REPOSITORY}}
    if defect == "wrong_ref":
        run["head_branch"] = queue_ref.replace(f"pr-{NUMBER}-", "pr-999-")
    if defect == "late_run":
        run["updated_at"] = "2099-01-01T00:00:00Z"
    original = ws.core.external_github

    def provider(root, env, endpoint):
        if endpoint == f"repos/{external.REPOSITORY}":
            return {"full_name": external.REPOSITORY, "default_branch": "main"}
        if "/actions/runs?" in endpoint:
            return {"total_count": 0, "workflow_runs": []} if defect == "no_run" else {
                "total_count": 1, "workflow_runs": [run]}
        if endpoint.endswith("/pulls?per_page=2"):
            return [introduction, introduction] if defect == "grouped" else [introduction]
        if "/timeline?" in endpoint:
            return [{"event": "added_to_merge_queue", "created_at": start},
                    {"event": "removed_from_merge_queue", "created_at": end},
                    {"event": "merged", "created_at": end, "commit_id": ws.merge}]
        return original(root, env, endpoint)

    monkeypatch.setattr(ws.core, "external_github", provider)


@pytest.mark.parametrize("defect", [None, "grouped", "wrong_ref", "no_run", "wrong_tree", "late_run"])
def test_queue_squash_correspondence(cycle, monkeypatch, defect):
    ws = cycle
    ws.tree = post.tree_with(ws, f"{ws.base}^{{tree}}", additions=[("source.txt", "PR change\n")])
    ws.head = post.commit_tree(ws, ws.tree, ws.base)
    ws.native = external.NativeGitHub(ws.core, ws.root, ws.base, ws.head, None)
    start, end = "2026-07-12T12:00:00Z", "2026-07-12T12:00:05Z"
    queue_squash_fixture(ws, monkeypatch, defect, start, end)
    target = post.commit_tree(ws, f"{ws.merge}^{{tree}}", ws.merge)
    real("update-ref", "refs/remotes/origin/main", target, cwd=ws.root)
    record = {"publication": {"head": ws.head}, "delivery": {"github": {"repository": external.REPOSITORY}}}
    binding = {"kind": "publication", "cycle_base": ws.base, "recorded_commits": [ws.head]}
    native = {"head": ws.head, "merge": ws.merge, "merge_parent": ws.new_base, "target_branch": "main",
              "target_head": target, "merged_at": end, "pull_request": {"number": NUMBER, "url": post.URL}}
    before = snapshot(ws)
    with ws.core.local_completion_git_context():
        report = ws.core.queue_squash_correspondence(ws.root, ws.root, record, {}, binding, native)
    assert snapshot(ws) == before
    if defect:
        assert report["status"] == "unavailable" and report["proof"] is None
    else:
        assert report["proof"] == "merge_queue_squash" and report["queue"]["candidate"] == ws.merge
        assert ws.core.valid_queue_squash_observation({"binding": binding, "native": native, "delivery": report})
        report["queue"]["candidate"] = ws.head
        assert not ws.core.valid_queue_squash_observation({"binding": binding, "native": native, "delivery": report})


@bound
def test_queue_squash_observation(published, monkeypatch):
    ws = published
    start = ws.publication["published_at"]
    end = (ws.core.datetime.fromisoformat(start.replace("Z", "+00:00"))
           + ws.core.timedelta(seconds=5)).isoformat()
    queue_squash_fixture(ws, monkeypatch, None, start, end)
    other = elsewhere(ws, monkeypatch)
    flag = ("--proof", "merge_queue_squash")
    report = preview(ws, other, *flag)
    assert report["delivery"]["proof"] == "merge_queue_squash"
    assert report["delivery"]["queue"]["candidate"] == ws.merge
    assert report["completion"] == {"status": "ready"}
    receipt = append(ws, other, report["receipt_digest"], *flag)
    assert receipt["cycle_state"] == "completed"
    assert status(ws)["merge_completion"]["proof"] == "merge_queue_squash"
    assert append(ws, other, report["receipt_digest"], *flag)["mode"] == "already_recorded"
    record = json.loads(ws.path.read_text())
    assert ws.core.telemetry_merge_latency(record) == ("available", 5000)
    with pytest.raises(RuntimeError, match="retirement"):
        ws.core.cleanup_cycle(other, "cycle-1", False)


@bound
def test_accepted_base_refresh_completes_and_an_absent_pointer_stays_absent(published, monkeypatch):
    ws = published
    other = elsewhere(ws, monkeypatch)
    post.advance_base(ws)
    post.refresh(ws)
    report = preview(ws, other)
    assert report["delivery"]["status"] == "verified" and report["delivery"]["proof"] == "base_refresh"
    assert report["delivery"]["recorded_commits"][-1] == ws.pr_head
    receipt = append(ws, other, report["receipt_digest"])
    assert receipt["cycle_state"] == "completed"
    record = json.loads(ws.path.read_text())
    assert record["merge_completion"]["proof"] == "base_refresh" and record["merge_completion"]["head"] == ws.pr_head
    assert not ws.core.resolved_active_path(ws.root, bindings=False).exists()
    assert not ws.core.resolved_active_path(other, bindings=False).exists()


@bound
def test_refresh_chain_completes_once_from_another_checkout(waiting, monkeypatch):
    ws = waiting
    original = json.loads(ws.path.read_bytes())
    foreign = ws.pointer.read_bytes(), ws.second.read_bytes()
    heads = post.refresh_chain(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    source = [entry["id"] for entry in original["commits"]]
    assert report["delivery"] == {"status": "verified", "proof": "base_refresh_chain", "reason": None,
                                  "head": ws.pr_head, "recorded_commits": source + heads}
    assert report["binding"]["recorded_commits"] == source
    assert report["completion"] == {"status": "ready"} and not receipt_names(ws)

    # Target advancement changes approval, but does not change the historical landing.
    later = post.commit_tree(ws, f"{ws.merge}^{{tree}}", ws.merge)
    real("update-ref", "refs/remotes/origin/main", later, cwd=ws.root)

    def approved(digest):
        return observe(ws, "--expected-receipt-digest", digest, "--approval", "agent-confirmed")

    assert "plan changed" in post.rejected_argv(ws, approved(report["receipt_digest"]))
    current = preview(ws, other)
    digest = current["receipt_digest"]
    assert current["native"]["target_head"] == later and digest != report["receipt_digest"]
    with ws.core.evidence_lock(ws.root, "cycle-1"):
        post.rejected_argv(ws, approved(digest))
    assert not receipt_names(ws)
    awaiting = ws.path.read_bytes()
    receipt = append(ws, other, digest)
    assert receipt["mode"] == "recorded" and receipt["cycle_state"] == "completed"
    completed = ws.path.read_bytes()
    ws.path.write_bytes(awaiting)  # crash between durable receipt and Cycle Record save
    assert "original receipt digest" in post.rejected_argv(ws, approved(report["receipt_digest"]))
    assert "pins" in post.rejected_argv(ws, [*approved(digest), "--expected-head", heads[0]])
    assert "pins" in post.rejected_argv(ws, [*approved(digest), "--expected-merge", later])
    assert ws.path.read_bytes() == awaiting
    for _ in range(2):
        assert append(ws, other, digest)["mode"] == "already_recorded"
        assert ws.path.read_bytes() == completed and len(receipt_names(ws)) == 1
    stored = status(ws)
    completion = stored["merge_completion"]
    assert completion["proof"] == "base_refresh_chain" and completion["observation_digest"] == digest
    assert completion["recorded_commits"] == source + heads
    assert stored["completed_at"] == receipt["observed_at"]
    assert all(json.loads(completed)[key] == original[key] for key in FROZEN)
    assert (ws.pointer.read_bytes(), ws.second.read_bytes()) == foreign


@bound
def test_refresh_chain_requires_every_link_and_the_direct_projection(published, monkeypatch):
    ws = published
    other = elsewhere(ws, monkeypatch)
    first, second = post.refresh_chain(ws)
    b1, b2 = [real("rev-parse", f"{head}^2", cwd=ws.root) for head in (first, second)]
    tree = real("rev-parse", f"{second}^{{tree}}", cwd=ws.root)
    assert tree == post.clean_merge_tree(ws, b2)

    def pending(head, base=b2, landed_tree=tree, *, parents=None):
        post.land(ws, pr_head=head, tree=landed_tree, parents=parents or (base, head))
        report = preview(ws, other)
        assert report["native"]["status"] == "merged"
        assert report["delivery"]["proof"] is None and report["completion"]["status"] == "pending"

    def commit(tree, *parents):
        return post.commit_tree(ws, tree, *parents)

    # Even a perfect final union cannot excuse a changed intermediate or an extra commit.
    altered = post.tree_with(ws, first, additions=[("unrecorded", "temporary\n")])
    pending(commit(tree, commit(altered, ws.head, b1), b2))
    pending(commit(tree, commit(f"{first}^{{tree}}", first), b2))
    pending(commit(tree, b2, first))
    pending(commit(tree, first, ws.base, b2))
    pending(commit(tree, first, b1), b1)
    pending(commit(tree, second, b1), b1)
    pending(second, parents=(b2,))
    pending(second, parents=(second, b2))
    pending(second, parents=(b1, second))
    pending("f" * 40, parents=(b2,))
    # The landing must be the final refresh itself: another tree is a merged fact that stays pending.
    pending(second, landed_tree=post.tree_with(ws, tree, additions=[("landing-edit", "x\n")]))
    # So is a landing with more than two parents.
    pending(second, parents=(b2, second, b1))
    # The observed merge must itself be on the protected line, not imported by a different PR.
    post.land(ws, pr_head=second, tree=tree, parents=(b2, second))
    indirect = commit(tree, b2, ws.merge)
    real("update-ref", "refs/remotes/origin/main", indirect, cwd=ws.root)
    assert preview(ws, other)["delivery"]["status"] == "unverified"
    # B1 can be a real ancestor of the landing and still not on the protected first-parent line.
    side = commit(f"{b2}^{{tree}}", ws.base, b1)
    pending(commit(tree, first, side), side)
    # No intermediate base may import the source it is supposed to verify.
    absorbed = commit(tree, b2, ws.head)
    pending(commit(tree, first, absorbed), absorbed)

    # A conflicting update resolved by hand, followed by restoration of the original base.
    conflict = post.advance_base(ws, conflict=True)
    restored = commit(f"{ws.base}^{{tree}}", conflict)
    pending(commit(ws.tree, commit(ws.tree, ws.head, conflict), restored), restored, ws.tree)
    # Two individually clean merges can lose a source change: main independently
    # duplicates the feature edit, then reverts it. The direct union retains the edit.
    duplicate = post.tree_with(ws, ws.base, replacements=[("tracked.txt", "Delivered fixture change\n")])
    copied = commit(duplicate, ws.base)
    reverted = commit(f"{ws.base}^{{tree}}", copied)
    shared = commit(post.clean_merge_tree(ws, copied), ws.head, copied)
    lost = real("merge-tree", "--write-tree", shared, reverted, cwd=ws.root)
    assert lost != post.clean_merge_tree(ws, reverted)
    pending(commit(lost, shared, reverted), reverted, lost)
    assert not receipt_names(ws)


@bound
def test_refresh_chain_blocks_changed_native_observations(published, monkeypatch):
    ws = published
    post.refresh_chain(ws)
    other = elsewhere(ws, monkeypatch)
    native = ws.native.json
    reads = 0

    def changed_time(*args):
        nonlocal reads
        result = native(*args)
        if "merged_at" in result:
            reads += 1
            if reads > 1:
                result["merged_at"] = "2026-11-14T01:23:45Z"
        return result

    monkeypatch.setattr(ws.core, "github_json", changed_time)
    assert "merge time changed" in refused(ws, other)


@pytest.mark.parametrize("count", [2, 32, 33])
def test_refresh_chain_projection_in_disposable_store(cycle, monkeypatch, capsys, count):
    """Exercise Git and authenticated readback without nesting a publication sandbox."""
    ws = post.transport(cycle, monkeypatch, capsys)
    ws.tree = post.tree_with(ws, ws.base, replacements=[("tracked.txt", "Feature\n")])
    ws.head = post.commit_tree(ws, ws.tree, ws.base)
    heads = post.refresh_chain(ws, count)
    record = {**json.loads(ws.path.read_bytes()), "commits": [{"id": ws.head}], "completion_contract": CONTRACT,
              "publication": {"head": ws.head, "digest": "a" * 64,
                              "pull_request": {"number": NUMBER, "url": post.URL, "draft": True}}}
    binding = ws.core.merge_observation_binding(record, None)
    args = ws.core.parser().parse_args(observe(ws, "--preview"))
    native, delivery, _ = ws.core.merge_observation_landing(ws.root, record, args, binding)
    assert native["merge"] == ws.merge and native["head"] == heads[-1]
    if count == 33:
        assert delivery["status"] == "unverified" and delivery["proof"] is None
    else:
        assert delivery["proof"] == "base_refresh_chain" and delivery["recorded_commits"] == [ws.head, *heads]
        # Substituting a sibling for the exact baseline can leave the same rev-list range.
        sibling = post.commit_tree(ws, f"{ws.base}^{{tree}}", ws.base)
        changed = {**binding, "cycle_base": sibling}
        assert ws.core.merge_observation_landing(ws.root, record, args, changed)[1]["status"] == "unverified"
        if count == 2:
            # A landing that is not the final refresh is reported pending; it never aborts the observation.
            final = real("rev-parse", f"{heads[-1]}^{{tree}}", cwd=ws.root)
            post.land(ws, pr_head=heads[-1], tree=post.tree_with(ws, final, additions=[("landing-edit", "x\n")]),
                      parents=(real("rev-parse", f"{heads[-1]}^2", cwd=ws.root), heads[-1]))
            args = ws.core.parser().parse_args(observe(ws, "--preview"))
            assert ws.core.merge_observation_landing(ws.root, record, args, binding)[1]["status"] == "unverified"
            # A landing with three parents is likewise a merged fact, never an error.
            post.land(ws, pr_head=heads[-1], tree=final, parents=(
                real("rev-parse", f"{heads[-1]}^2", cwd=ws.root), heads[-1], ws.base))
            args = ws.core.parser().parse_args(observe(ws, "--preview"))
            assert ws.core.merge_observation_landing(ws.root, record, args, binding)[1]["status"] == "unverified"


@bound
def test_refresh_chain_receipt_is_bound_to_frozen_source_and_exact_observation(published, monkeypatch):
    ws = published
    heads = post.refresh_chain(ws)
    other = elsewhere(ws, monkeypatch)
    # A previous inconclusive observation remains in custody when proof becomes available.
    with monkeypatch.context() as patch:
        patch.setattr(ws.core, "post_delivery_source", lambda *a, **kw: False)
        earlier = append(ws, other, preview(ws, other)["receipt_digest"])
    assert earlier["cycle_state"] == "awaiting_merge"
    receipt = append(ws, other, preview(ws, other)["receipt_digest"])
    assert receipt["previous"] == earlier["digest"] and receipt["cycle_state"] == "completed"
    original = ws.path.read_bytes()
    prefix = receipt["binding"]["recorded_commits"]
    for changes in ({"observation_digest": earlier["digest"]}, {"merge_parent": ws.base},
                    {"proof": "base_refresh"}, {"recorded_commits": heads + prefix},
                    {"recorded_commits": prefix + heads[1:]}, {"recorded_commits": prefix + heads[::-1]},
                    {"recorded_commits": prefix + [heads[0], *heads]},
                    {"recorded_commits": prefix + ["a" * 40, heads[1]]},
                    {"route": "coordinator", "proof": "coordinated_outcome", "outcome_digest": "a" * 64,
                     "observation_digest": None}):
        record = json.loads(original)
        record["merge_completion"].update(changes)
        ws.path.write_text(json.dumps(record))
        assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 1, changes
        assert "dbsctrctl:" in ws.capsys.readouterr().err
    ws.path.write_bytes(original)
    assert [item["digest"] for item in status(ws)["observations"]] == [earlier["digest"], receipt["digest"]]
    directory = ws.core.cycle_dir(ws.root) / "evidence" / "cycle-1" / "post-delivery"
    # Removing the ready observation does not let a relabelled completion cite an earlier or a missing one.
    ready_path = directory / receipt_names(ws)[-1]
    kept = ready_path.read_bytes()
    ready_path.unlink()
    for changes in ({"proof": "base_refresh", "observation_digest": earlier["digest"]}, {"proof": "base_refresh"},
                    {"proof": "follow_up_extension"},
                    {"proof": "base_refresh", "recorded_commits": prefix + heads[-1:]},
                    {"route": "coordinator", "proof": "coordinated_outcome", "outcome_digest": "a" * 64,
                     "observation_digest": None, "recorded_commits": prefix}):
        record = json.loads(original)
        record["merge_completion"].update(changes)
        ws.path.write_text(json.dumps(record))
        assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 1, changes
        ws.capsys.readouterr()
    ready_path.write_bytes(kept)
    ready_path.chmod(0o600)
    ws.path.write_bytes(original)
    assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 0
    ws.capsys.readouterr()
    # Losing the evidence must not leave an apparently verified completion.
    (directory / receipt_names(ws)[-1]).unlink()
    assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 1
    assert "observation binding" in ws.capsys.readouterr().err


@bound
def test_an_append_interrupted_before_publication_leaves_no_receipt_and_retries_once(waiting, monkeypatch):
    ws = waiting
    post.refresh_chain(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    awaiting = ws.path.read_bytes()
    foreign = ws.pointer.read_bytes(), ws.second.read_bytes()
    custody = ws.core.cycle_dir(ws.root) / "evidence" / "cycle-1" / "post-delivery"

    def killed(*_args):
        raise KeyboardInterrupt  # staged outside custody: the writer dies before publication

    with monkeypatch.context() as patch:
        patch.setattr(ws.core, "rename_noreplace", killed)
        with pytest.raises(KeyboardInterrupt):
            append(ws, other, report["receipt_digest"])
    ws.capsys.readouterr()
    assert ws.path.read_bytes() == awaiting and not receipt_names(ws)
    assert not custody.exists() or not list(custody.iterdir())  # no receipt and no linked temporary name
    assert preview(ws, other)["receipt_digest"] == report["receipt_digest"]
    receipt = append(ws, other, report["receipt_digest"])
    assert receipt["mode"] == "recorded" and len(receipt_names(ws)) == 1
    published = custody / receipt_names(ws)[0]
    assert published.stat().st_nlink == 1 and stat.S_IMODE(published.stat().st_mode) == 0o600
    assert append(ws, other, report["receipt_digest"])["mode"] == "already_recorded"
    assert len(receipt_names(ws)) == 1
    assert (ws.pointer.read_bytes(), ws.second.read_bytes()) == foreign


@bound
def test_the_legacy_retry_never_answers_with_a_chain_observation(waiting, monkeypatch):
    ws = waiting
    post.refresh_chain(ws)
    other = elsewhere(ws, monkeypatch)
    receipt = append(ws, other, preview(ws, other)["receipt_digest"])
    assert receipt["mode"] == "recorded" and receipt["cycle_state"] == "completed"
    legacy = ["complete-external", "--post-delivery", "--cycle-id", "cycle-1", "--pr-number", str(external.NUMBER),
              "--expected-head", "f" * 40, "--expected-merge", "e" * 40,
              "--expected-receipt-digest", receipt["digest"], "--approval", "agent-confirmed"]
    before = state(ws, other)
    assert ws.invoke(*legacy) == 1
    output = ws.capsys.readouterr()
    assert "dbsctrctl:" in output.err and not output.out
    assert state(ws, other) == before


@bound
@pytest.mark.parametrize("refresh", [False, True])
def test_ready_external_observation_excludes_coordinator(published, monkeypatch, refresh):
    ws = published
    if refresh:
        post.advance_base(ws)
        post.refresh(ws)
    else:
        post.land(ws)
    other = elsewhere(ws, monkeypatch)
    append(ws, other, preview(ws, other)["receipt_digest"])
    record = json.loads(ws.path.read_bytes())
    record["merge_completion"].update(route="coordinator", proof="coordinated_outcome",
                                      outcome_digest="a" * 64, observation_digest=None)
    ws.path.write_text(json.dumps(record))
    for flags in ([], ["--post-delivery"]):
        post.rejected_argv(ws, ["status", *flags, "--cycle-id", "cycle-1", "--json"])


@bound
def test_legacy_digest_cannot_identify_a_ready_observation(published, monkeypatch):
    ws = published
    post.land(ws)
    other = elsewhere(ws, monkeypatch)
    append(ws, other, preview(ws, other)["receipt_digest"])
    legacy = post.append(ws, post.preview(ws)["receipt_digest"])
    assert legacy["schema_version"] == 1
    assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 0
    assert json.loads(ws.capsys.readouterr().out)["state"] == "completed"
    record = json.loads(ws.path.read_bytes())
    record["merge_completion"]["observation_digest"] = legacy["digest"]
    ws.path.write_text(json.dumps(record))
    for flags in ([], ["--post-delivery"]):
        post.rejected_argv(ws, ["status", *flags, "--cycle-id", "cycle-1", "--json"])


@bound
@pytest.mark.parametrize("updates", [0, 1, 2])
def test_an_edited_chain_observation_time_cannot_complete(waiting, monkeypatch, updates):
    ws = waiting
    if updates == 0:
        post.land(ws)
    elif updates == 1:
        post.advance_base(ws)
        post.refresh(ws)
    else:
        post.refresh_chain(ws)
    other = elsewhere(ws, monkeypatch)
    digest = preview(ws, other)["receipt_digest"]
    awaiting = ws.path.read_bytes()
    receipt = append(ws, other, digest)
    path = ws.core.cycle_dir(ws.root) / "evidence" / "cycle-1" / "post-delivery" / receipt_names(ws)[0]
    stored = path.read_bytes()
    assert ws.invoke("status", "--post-delivery", "--cycle-id", "cycle-1", "--json") == 0
    assert json.loads(ws.capsys.readouterr().out)["observations"][-1]["record_matches"] is True
    approved = observe(ws, "--expected-receipt-digest", digest, "--approval", "agent-confirmed")
    # Clocks sit outside the digest; only their order can vouch for a stored observation time.
    for observed in ("2001-01-01T00:00:00Z", "2999-01-01T00:00:00Z"):
        path.write_bytes(ws.core.amendment_bytes({**json.loads(stored), "observed_at": observed}))
        ws.path.write_bytes(awaiting)  # the state save after the durable receipt was interrupted
        for argv in (approved, ["status", "--cycle-id", "cycle-1", "--json"],
                     ["status", "--post-delivery", "--cycle-id", "cycle-1", "--json"]):
            assert ws.invoke(*argv) == 1
            output = ws.capsys.readouterr()
            assert "dbsctrctl:" in output.err and "Traceback" not in output.err
        assert ws.path.read_bytes() == awaiting
    path.write_bytes(stored)
    assert append(ws, other, digest)["mode"] == "already_recorded"
    completed = status(ws)
    assert completed["state"] == "completed" and completed["completed_at"] == receipt["observed_at"]


@bound
def test_an_observation_whose_directory_sync_failed_is_resynced_by_the_exact_retry(waiting, monkeypatch):
    ws = waiting
    post.refresh_chain(ws)
    other = elsewhere(ws, monkeypatch)
    digest = preview(ws, other)["receipt_digest"]
    awaiting = ws.path.read_bytes()
    custody = ws.core.cycle_dir(ws.root) / "evidence" / "cycle-1" / "post-delivery"
    synced = []

    def failing(directory):
        if Path(directory) == custody:
            raise OSError(5, "input/output error")  # readable already, but its directory entry is not durable
        synced.append(Path(directory))

    approved = observe(ws, "--expected-receipt-digest", digest, "--approval", "agent-confirmed")
    with monkeypatch.context() as patch:
        patch.setattr(ws.core, "fsync_directory", failing)
        assert ws.invoke(*approved) == 1
    output = ws.capsys.readouterr()
    assert "dbsctrctl:" in output.err and custody.name not in output.err
    assert ws.path.read_bytes() == awaiting and len(receipt_names(ws)) == 1
    monkeypatch.setattr(ws.core, "fsync_directory", lambda directory: synced.append(Path(directory)))
    retry = append(ws, other, digest)
    assert retry["mode"] == "already_recorded" and retry["cycle_state"] == "completed"
    assert custody in synced and len(receipt_names(ws)) == 1


@bound
def test_substantive_head_records_the_merge_without_completing(published, monkeypatch):
    ws = published
    other = elsewhere(ws, monkeypatch)
    post.land(ws, pr_head=post.edit(ws, "Later unqualified edit\n"))
    report = preview(ws, other)
    assert report["native"]["status"] == "merged" and report["native"]["merge"] == ws.merge
    assert report["delivery"] == {"status": "unverified", "proof": None, "reason": "head_changed_beyond_base_refresh",
                                  "head": None, "recorded_commits": None}
    assert report["completion"] == {"status": "pending", "reason": "head_changed_beyond_base_refresh"}
    receipt = append(ws, other, report["receipt_digest"])
    assert receipt["mode"] == "recorded" and receipt["cycle_state"] == "awaiting_merge"
    record = json.loads(ws.path.read_text())
    assert record["state"] == "awaiting_merge" and "completed_at" not in record and "merge_completion" not in record
    stored = status(ws)
    assert stored["state"] == "awaiting_merge" and stored["merged_at"] == external.MERGED_AT
    assert stored["latest_observation"]["delivery"]["status"] == "unverified" and stored["completed_at"] is None


@bound
def test_unmerged_mismatched_and_unavailable_observations_leave_no_record(published, monkeypatch):
    ws = published
    other = elsewhere(ws, monkeypatch)
    post.land(ws)
    native = ws.native
    native.pull["merged"] = False
    assert "closed without merging" in refused(ws, other)
    native.pull.update(merged=True, state="open")
    assert "pull request is not closed" in refused(ws, other)
    native.pull["state"] = "closed"
    for pin in ("--expected-merge", "--expected-head"):
        assert "pins are not the pull request head and merge" in refused(ws, other, pin, "0" * 40)
    native.pull["base"]["repo"]["full_name"] = "example-org/another"
    assert "pull request repository, branch or identity does not match" in refused(ws, other)
    native.pull["base"]["repo"]["full_name"] = external.REPOSITORY
    native.auth_error = True
    assert "not authenticated" in refused(ws, other)
    native.auth_error = False
    # The merge object must be in the independently fetched protected target, not merely retained.
    real("update-ref", "refs/remotes/origin/main", ws.base, cwd=ws.root)
    assert "not included in the independently fetched protected target" in refused(ws, other)


@bound
def test_frozen_publication_refuses_writers_and_an_interrupted_release_retries_exactly(published, monkeypatch):
    ws = published
    calls = []
    monkeypatch.setattr(ws.core, "deliver_draft_pr", lambda *a, **k: calls.append("deliver"))
    monkeypatch.setattr(ws.core, "push_github_branch", lambda *a, **k: calls.append("push"))
    pointer = ws.core.active_path(ws.root)
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text("cycle-1\n")  # a publication interrupted before it released its own pointer
    frozen = ws.path.read_bytes()
    for command in (["record-evidence", "domain", "--authority", "fixture", "--", "true"],
                    ["gate-commit", "--message", "late", "--gates", "domain", "--paths", "tracked.txt"],
                    ["set-gate", "domain", "--result", "passed"], ["reconcile-target", "--mode", "preview", "--json"]):
        assert ws.invoke(*command) == 1
        assert "dbsctrctl:" in ws.capsys.readouterr().err, command
    assert pointer.read_bytes() == b"cycle-1\n" and ws.path.read_bytes() == frozen
    assert ws.invoke("final-push") == 0
    output = ws.capsys.readouterr()
    assert "awaiting_merge" in output.out and calls == []
    assert "complete-external --cycle-id cycle-1" in output.err
    assert "--post-delivery" not in output.err
    assert not pointer.exists() and ws.path.read_bytes() == frozen
    assert ws.invoke("status", "--json") == 0 and ws.capsys.readouterr().out == "null\n"


@bound
def test_verified_merge_guidance_previews_exact_publication(published):
    ws = published
    assert "complete-external" not in ws.report
    number = ws.publication["pull_request"]["number"]
    line = next(line.strip() for line in ws.guidance.splitlines()
                if line.strip().startswith("dbsctrctl complete-external "))
    args = ws.core.parser().parse_args(
        line.replace("MERGED_PR_HEAD", "a" * 40).replace("MERGE_COMMIT", "b" * 40).split()[1:])
    assert args.cycle_id == "cycle-1" and args.pr_number == number
    assert args.expected_head == "a" * 40 and args.expected_merge == "b" * 40
    assert args.preview and not args.post_delivery


@bound
def test_changed_frozen_sections_are_refused_by_every_reader(published):
    ws = published
    frozen = ws.path.read_bytes()
    for name, change in (("gates", lambda record: record["gates"]["operate"].update(evidence=None)),
                         ("commits", lambda record: record["commits"].pop()),
                         ("evidence", lambda record: record["evidence"]["items"].clear()),
                         ("delivery", lambda record: record["delivery"].update(base_branch="release")),
                         ("same-head PR", lambda record: record["delivery"]["pull_request"].update(
                             number=NUMBER + 1, url=URL.rsplit("/", 1)[0] + "/" + str(NUMBER + 1))),
                         ("PR URL", lambda record: record["delivery"]["pull_request"].update(url=URL + "1")),
                         ("draft", lambda record: record["delivery"]["pull_request"].update(draft=False)),
                         ("missing PR", lambda record: record["delivery"].pop("pull_request")),
                         ("missing snapshot", lambda record: record.pop("publication")),
                         ("initiative_amendments", lambda record: record["initiative_amendments"].clear()),
                         ("artifact_reviews", lambda record: record["artifact_reviews"]["README"].update(result="changed"))):
        tampered = json.loads(frozen)
        change(tampered)
        ws.path.write_text(json.dumps(tampered))
        assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 1, name
        # A section validator may refuse first; either way the changed record never reads as current.
        assert "dbsctrctl:" in ws.capsys.readouterr().err, name
        ws.path.write_bytes(frozen)
    assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 0


@bound
def test_interrupted_completion_is_finished_only_by_the_identical_retry(waiting, monkeypatch):
    ws = waiting
    post.land(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    awaiting = ws.path.read_bytes()
    receipt = append(ws, other, report["receipt_digest"])
    completed = ws.path.read_bytes()
    for missing in ("publication", "merge_completion"):
        partial = json.loads(completed)
        del partial[missing]
        ws.path.write_text(json.dumps(partial))
        assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 1, missing
        assert "dbsctrctl:" in ws.capsys.readouterr().err
    ws.path.write_bytes(awaiting)  # the receipt was durable; the state save was interrupted
    again = append(ws, other, report["receipt_digest"])
    assert again["mode"] == "already_recorded" and again["cycle_state"] == "completed"
    assert {key: again[key] for key in receipt if key != "mode"} == {
        key: value for key, value in receipt.items() if key != "mode"}
    assert ws.path.read_bytes() == completed and len(receipt_names(ws)) == 1


legacy = pytest.mark.parametrize("cycle", [None], indirect=True)


@legacy
def test_historical_final_push_record_gains_an_observation_and_never_changes(delivered, monkeypatch):
    ws = delivered
    record = post.deliver(ws)
    historical = ws.path.read_bytes()
    post.land(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    assert report["binding"]["kind"] == "historical_record"
    assert report["binding"]["record_sha256"] == hashlib.sha256(historical).hexdigest()
    assert report["completion"] == {"status": "already_completed", "route": "final_push"}
    assert [item["gate"] for item in report["conditions"]] == list(post.DEFERRED)
    receipt = append(ws, other, report["receipt_digest"])
    assert receipt["mode"] == "recorded" and receipt["cycle_state"] == "completed"
    assert ws.path.read_bytes() == historical
    stored = status(ws)
    assert stored["state"] == "completed" and stored["publication"] is None
    assert stored["completion_contract"] is None and stored["merge_completion"] is None
    assert stored["published_at"] == record["completed_at"] and stored["merged_at"] == external.MERGED_AT
    assert ws.invoke("status", "--post-delivery", "--cycle-id", "cycle-1", "--json") == 0
    version_one = json.loads(ws.capsys.readouterr().out)
    assert version_one["receipts"] == [] and version_one["latest"] is None
    assert [item["digest"] for item in version_one["observations"]] == [receipt["digest"]]


def test_plan_completion_is_refused_outside_github_draft_pr():
    fixture = harness.DbsctrctlTest()
    fixture.setUp()
    try:
        fixture.prepare_native_checkout()
        plan = fixture.plan_path("local")
        for completion, message in ((CONTRACT, "plan completion must be verified_merge on a GitHub draft_pr plan"),
                                    ({"schema_version": 1, "contract": "publication"}, "plan completion must be verified_merge on a GitHub draft_pr plan"),
                                    (True, "plan completion must be verified_merge on a GitHub draft_pr plan")):
            plan.write_text(json.dumps({**json.loads(plan.read_text()), "completion": completion}))
            result = harness.run(fixture.repo, "start", "--cycle-id", "cycle-1", "--context", "test", "--risk",
                                 "routine", "--delivery-intent", "local", "--plan", str(plan),
                                 "--base-branch", "main", ok=False)
            assert result.returncode == 1 and message in result.stderr, completion
        assert not (fixture.git_common / "dbsctr/cycles/cycle-1.json").exists()
    finally:
        fixture.tearDown()


def verified_delivery(root, ticket, obligation):
    """Controlled native readback for an unchanged, locally provable source series."""
    base, head = ticket.source.base, ticket.source.head
    projection = ProofPort(lambda _ids: GitObjects(root)).prove_refresh(ticket.source, head, base)
    candidate = runtime.Candidate(1, coordinator.identity(ticket.source), coordinator.identity(projection),
        head, base, head, (base, head), GitObjects(root).tree(head), "b" * 64, "f" * 64)
    qualification = coordinator.Qualification(coordinator.identity(candidate), "b" * 64, "f" * 64, "a" * 64,
        (coordinator.Evidence("check", 1, 1, 1, head, "a" * 64),))
    delivery = runtime.Delivery("9" * 32, runtime.Invocation(1, 1, "8" * 32, "a" * 64), coordinator.identity(candidate),
        coordinator.identity(projection), ticket.source.pr_number, head,
        tuple(coordinator.CommitPair(pair.landed, pair.landed) for pair in projection.mapping), "d" * 64)
    delivered = dataclasses.replace(ticket, state=runtime.State.DELIVERED, sequence=1, generation=1,
        base=base, plan_digest="b" * 64, projection=projection, admission_digest="e" * 64,
        candidate=candidate, qualification=qualification, delivery=delivery, failure_digest=None)
    assert isinstance(delivered, runtime.Ticket)
    return VerifiedOutcome(base, delivered, obligation, runtime.original_to_landed(delivered), head,
                           base, head, "2026-11-13T00:00:00Z", "b" * 64)


@bound
@pytest.mark.usefixtures("cycle")
def test_coordinator_binds_the_frozen_publication_and_completes_once_on_its_verified_outcome(
        ready, monkeypatch, capsys, tmp_path):
    core, root, native = ready.core, ready.root, ready.native
    ready.capsys = capsys
    real_json = native.json

    def identified(*args):
        value = real_json(*args)
        return {**value, "id": 123} if isinstance(value, dict) and value.get("login") else value

    monkeypatch.setattr(core, "github_json", identified)
    monkeypatch.setattr(core, "integration_policy_snapshot", lambda _root: {
        "policy_digest": "b" * 64, "enrollment_digest": "c" * 64, "delivery": {"mode": "ordinary", "role": "operator"},
        "coordinator": {"remote_repository": external.REPOSITORY, "target_ref": "refs/heads/main",
                        "control_ref": "refs/heads/control", "guarded_refresh": False, "policy_digest": "f" * 64}})
    monkeypatch.setattr(core, "push_github_branch", lambda *_args: None)
    monkeypatch.setattr(core, "github_remote_head", lambda root, url, ref, env: (ready.head, ref))
    monkeypatch.setattr(core, "deliver_draft_pr", lambda *_args, **_kwargs: {
        "number": NUMBER, "url": URL, "draft": True, "state": "OPEN", "verified_at": core.now()})
    core.git(root, "update-ref", "refs/remotes/origin/main", ready.base)  # the default has not advanced
    core.command_final_push(core.parser().parse_args(["final-push"]))
    capsys.readouterr()
    published = ready.path.read_bytes()
    publication = json.loads(published)["publication"]
    assert json.loads(published)["state"] == "awaiting_merge"

    # The coordinator accepts the frozen publication before any completion exists.
    native.pull.update(state="open", merged=False, merged_at=None, draft=True, node_id="PR_" + "b" * 20)
    native.pull["head"]["sha"] = ready.head
    produced = core.integration_source_snapshot(root, "cycle-1", NUMBER, ready.head, adopt=True, mode="admin")
    assert produced["status"] == "unadmitted" and ready.path.read_bytes() == published
    store = lifecycle.Custody(core.common_git_dir(root).resolve())
    assert store.linked("grant", "cycle-1")["record_digest"] == publication["digest"]
    packet = store.linked("outbox", "cycle-1")
    request = packet["request"]
    assert isinstance(request, dict)
    ticket = runtime.decode("ticket", lifecycle.canonical(request["ticket"]))
    obligation = runtime.decode("obligation", lifecycle.canonical(request["obligation"]))
    assert isinstance(ticket, runtime.Ticket) and isinstance(obligation, runtime.Obligation)

    # A ticket alone proves nothing; only the coordinator's verified native outcome completes.
    assert json.loads(ready.path.read_text())["state"] == "awaiting_merge"
    from integration_coordinator import client as integration_client
    from integration_coordinator import controller as coordinator_controller, github as coordinator_github
    from test_integration_initiative_github import GitLedger, ManagedLedgerTransport, managed_ledger_policy

    # The coordinator's ledger is a real Git control branch, starting at its genesis target.
    ledger = GitLedger(root, tmp_path)
    empty = ledger.text("hash-object", "-w", "-t", "tree", "--stdin", data=b"")
    ledger_root = ledger.commit_tree(empty, (), "control ledger root")
    config, policy = managed_ledger_policy(external.REPOSITORY, "control", ledger_root, 7, local=False)
    assert config.enrollment is not None and config.check_plan is not None
    ledger_policy_digest = config.enrollment.policy_digest
    proof = ProofPort(lambda _ids: GitObjects(root))
    base, branch = ticket.source.base, json.loads(published)["delivery"]["branch"]
    transport = ManagedLedgerTransport(
        ledger, runtime.Target(external.REPOSITORY, "main", ledger_root, config.enrollment.policy_digest),
        root=ledger_root, repository=external.REPOSITORY, actor=7, number=NUMBER, head_ref=branch,
        base=base, head=ready.head, tested=ready.head, merge=ready.head, control="control", policy=policy,
        merged_at=external.MERGED_AT)
    effects: list[str] = []

    class Dispatching:
        """The production client; only the wakeup dispatch, which is no publication effect, is recorded."""

        def __init__(self, local):
            self.local = local

        def __getattr__(self, name):
            return getattr(self.local, name)

        def submit(self, request):
            effects.append("dispatch")
            return {"status": "unadmitted"}

    def native_client(root, selected, record, *, initiative_guard=None):
        # The production construction site: only the credential and mirror are the fixture's.
        table = {"schema_version": 1, "enabled": True, "protocol_version": 2, "strategy": "merge",
                 "remote_repository": external.REPOSITORY, "target_ref": "refs/heads/main",
                 "control_ref": "refs/heads/control", "policy_path": ".github/integration.json",
                 "policy_digest": ledger_policy_digest}
        local = integration_client.LocalClient(transport, table, proof, initiative_guard=initiative_guard)
        return contextlib.nullcontext(Dispatching(local))

    monkeypatch.setattr(core, "integration_native_client", native_client)

    class Port:
        def claim(self, *, owner, repository, refs):
            port_events.append(("claim", owner, repository, tuple(refs)))

        def release(self, *, owner, repository, refs):
            port_events.append(("release", owner, repository, tuple(refs)))

    def flipping(*args):
        if "graphql" in args:
            effects.append("ready")
            native.pull["draft"] = False
            return {"data": {}}
        return identified(*args)

    # The gateway's ready transition is this publication's effect: its exact feature ref is
    # claimed through the enrolled publication port before the mutation and released after it.
    port_events: list[tuple[object, ...]] = []
    monkeypatch.setattr(core, "integration_publication_port", lambda *args, **kwargs: Port())
    monkeypatch.setattr(core, "integration_publication_mode", lambda *args, **kwargs: "ordinary")
    monkeypatch.setattr(core, "github_json", flipping)
    core.command_integration_gateway(core.parser().parse_args(["integration-submit", "--cycle-id", "cycle-1"]))
    capsys.readouterr()
    subject = core.FeaturePublication(root, json.loads(ready.path.read_text()), "ordinary").identity
    feature = (f"refs/heads/{branch}",)
    assert port_events == [("claim", subject, external.REPOSITORY, feature),
                           ("release", subject, external.REPOSITORY, feature)]
    assert effects == ["ready", "dispatch"] and ready.path.read_bytes() == published
    monkeypatch.setattr(core, "github_json", identified)

    # The hosted coordinator's history holds the contract's own precondition, a verified merge
    # whose delivery is recorded, reached only through its state machine; no completion row exists.
    tree = ledger.text("rev-parse", ready.head + "^{tree}")
    tested = ledger.commit_tree(tree, (base, ready.head), "tested merge")
    merge = ledger.commit_tree(tree, (base, ready.head), "actual merge")
    invocation = runtime.Invocation(1001, 1, "3" * 32, "a" * 64)
    state = runtime.RuntimeSnapshot(
        runtime.Target(external.REPOSITORY, "main", ledger_root, config.enrollment.policy_digest), (), ())
    state = runtime.admit_authenticated(state, ticket, obligation, coordinator.Admission(
        coordinator.identity(ticket.source), ticket.requester_digest, config.enrollment.policy_digest, "5" * 64))
    state = runtime.claim(state, ticket.handle, base, config.check_plan.digest)
    projection = proof.prove_refresh(ticket.source, ready.head, base)
    state = runtime.bind_projection(state, ticket.handle, 1, projection)
    candidate = runtime.Candidate(1, coordinator.identity(ticket.source), coordinator.identity(projection),
                                  ready.head, base, tested, (base, ready.head), tree, config.check_plan.digest,
                                  config.enrollment.policy_digest)
    state = runtime.bind_candidate(state, ticket.handle, 1, candidate)
    state = runtime.confirm_tracked_turn(state, ticket.handle, branch, "main", ready.head, base, "6" * 64,
                                         now=int(time.time()))
    qualification = coordinator.Qualification(coordinator.identity(candidate), candidate.plan_digest,
        candidate.policy_digest, "9" * 64, (coordinator.Evidence("check", 15368, 70, 1, tested, "f" * 64),))
    state = runtime.reserve_native(state, ticket.handle, 1, "merge", "a" * 32, invocation,
                                   qualification=qualification)
    state = runtime.record_delivery(state, ticket.handle, 1, runtime.Delivery(
        "a" * 32, invocation, coordinator.identity(candidate), coordinator.identity(projection), NUMBER, merge,
        proof.prove_delivery(ticket.source, projection, merge), "b" * 64))
    transport.record_history(state)
    # The hosted coordinator merged this pull request before this checkout observed it.
    transport.tested, transport.merge = tested, merge
    transport.pull.update(merged=True, state="closed", merged_at=external.MERGED_AT, merge_commit_sha=merge)
    transport.main = merge
    # This fixture's remote is its ref namespace: main has advanced to the merge commit.
    core.git(root, "update-ref", "refs/remotes/origin/main", merge)
    reconcile = ["integration-reconcile", "--cycle-id", "cycle-1"]
    hosted = coordinator_controller.VerifiedHost(runtime.Invocation(1000, 1, "a" * 32, "b" * 64), 7,
                                                 "schedule", "c" * 64)

    class Quiescent:
        """No earlier worker holds this delivery's reservation, so nothing is awaited."""

        def quiescent(self, invocation: runtime.InvocationIdentity) -> bool:
            return True

    quiescent = Quiescent()
    hosted_adapter = coordinator_github.GitHub(transport, config.enrollment, proof, config.check_plan,
                                               policy_path=".github/integration.json")
    handles = (ticket.handle, obligation.handle)
    # The configured main push check is still running: nothing is completed or written.
    waiting = coordinator_controller.advance(config, hosted, quiescent, hosted_adapter, handles)
    assert (waiting.status, waiting.handle, waiting.detail) == (
        "delivered", ticket.handle, "native_push_checks_pending"), waiting
    assert transport.target().completions == ()
    core.command_integration_gateway(core.parser().parse_args(reconcile))
    result = json.loads(capsys.readouterr().out)
    assert (result["status"], result["detail"]) == ("pending", "native_push_checks_pending"), result
    assert result["completed_cycles"] == [] and result["records_unchanged"] is True
    assert ready.path.read_bytes() == published
    # The push check succeeds on the exact merge commit: the coordinator itself appends the rows.
    transport.push_status, transport.push_conclusion = "completed", "success"
    settled = coordinator_controller.advance(config, hosted, quiescent, hosted_adapter, handles)
    assert (settled.status, settled.handle, settled.detail) == ("delivered", ticket.handle, None), settled
    rows = transport.target().completions
    assert len(rows) == 1 and rows[0].ticket_handle == ticket.handle
    delivered_ticket = state.ticket(ticket.handle)
    assert delivered_ticket.delivery is not None
    assert rows[0].delivery_digest == coordinator.identity(delivered_ticket.delivery)
    assert rows[0].receipt_digest is not None and rows[0].failure_digest is None
    assert transport.record("ticket", "integration/v2/tickets/" + ticket.handle + ".json") is None
    assert ready.path.read_bytes() == published
    core.command_integration_gateway(core.parser().parse_args(reconcile))
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "delivered" and result["records_unchanged"] is False
    assert result["completed_cycles"] == ["cycle-1"]
    record = json.loads(ready.path.read_text())
    assert record["state"] == "completed" and record["merge_completion"]["route"] == "coordinator"
    assert record["merge_completion"]["observation_digest"] == rows[0].push_checks_digest
    assert record["merge_completion"]["outcome_digest"] == result["outcome_digest"]
    assert record["merge_completion"]["publication_digest"] == publication["digest"]
    for name in FROZEN:
        if name in json.loads(published):
            assert record[name] == json.loads(published)[name], name
    completed = ready.path.read_bytes()
    core.command_integration_gateway(core.parser().parse_args(reconcile))  # the duplicate callback
    again = json.loads(capsys.readouterr().out)
    assert again["outcome_digest"] == result["outcome_digest"] and again["records_unchanged"] is True
    assert again["completed_cycles"] == [] and ready.path.read_bytes() == completed
    core.integration_record_entries(root, "cycle-1", publication["digest"])  # the ticket still binds
    stored = status(ready)
    assert stored["state"] == "completed" and stored["observations"] == []
    # The provider's observed merge time, not a value carried by any fabricated outcome.
    assert stored["merged_at"] == external.MERGED_AT and stored["published_at"] == publication["published_at"]
    for field, replacement in (("outcome_digest", "a" * 64), ("merge", "b" * 40)):
        changed = json.loads(completed)
        changed["merge_completion"][field] = replacement
        ready.path.write_text(json.dumps(changed))
        assert ready.invoke("status", "--cycle-id", "cycle-1", "--json") == 1
        assert "dbsctrctl:" in capsys.readouterr().err
    ready.path.write_bytes(completed)


@bound
@pytest.mark.parametrize("canonical", [False, True])
def test_linked_follow_up_publication_accounts_for_the_original_cycle(published, monkeypatch, capsys, canonical):
    ws = published
    core, root = ws.core, ws.root
    tip = ws.publication["head"]
    original = json.loads(ws.path.read_text())
    # A review correction is a separately admitted follow-up on the same open pull request.
    real("update-ref", "refs/remotes/origin/cycle-worktree", tip, cwd=root)
    real("branch", "--set-upstream-to=origin/cycle-worktree", cwd=root)
    ws.native.pull.update(state="open", merged=False, merged_at=None, merge_commit_sha=None, draft=True)
    if canonical:
        ws.native.pull["html_url"] = f"https://github.com/Example-Org/Dotfiles-AI/pull/{NUMBER}"
        monkeypatch.setattr(post, "URL", ws.native.pull["html_url"])
    ws.native.pull["head"]["sha"] = tip
    receipt = core.initiative_receipt(ws.primary / MANIFEST, "slice-a", ws.primary)
    argv = ["begin", "--cycle-id", "cycle-3", "--context", "test", "--risk", "routine",
            "--delivery-intent", "draft_pr", "--plan", str(ws.plan), "--base-branch", "main",
            "--github-account", external.ACCOUNT, "--github-repository", external.REPOSITORY,
            "--follow-up-pr", str(NUMBER), "--initiative-manifest", MANIFEST, "--initiative-slice", "slice-a",
            "--initiative-digest", receipt["manifest_digest"], "--expected-repository", external.REPOSITORY,
            "--expected-plan-digest", hashlib.sha256(ws.plan.read_bytes()).hexdigest()]
    core.command_begin(core.parser().parse_args([*argv, "--preflight"]))
    launch = json.loads(capsys.readouterr().out)["launch_digest"]
    core.command_begin(core.parser().parse_args(
        [*argv, "--expected-launch-digest", launch, "--approval", "agent-confirmed"]))
    capsys.readouterr()
    follow = core.cycle_dir(root) / "cycles" / "cycle-3.json"
    (root / "tracked.txt").write_text("Follow-up correction\n")
    (root / "docs/specs/test/CHANGELOG.md").write_text("Follow-up correction.\n")
    paths = ["tracked.txt", "docs/specs/test/CHANGELOG.md"]
    for gate in post.required_gates(ws):
        post.evidence(ws, gate, paths=paths)
    core.command_gate_commit(core.parser().parse_args(
        ["gate-commit", "--message", "follow-up", "--gates", *post.required_gates(ws), "--paths", *paths]))
    post.reviews(ws)
    ws.native.pull["head"]["sha"] = real("rev-parse", "HEAD", cwd=root)
    assert ws.invoke("final-push") == 0
    capsys.readouterr()
    follower = json.loads(follow.read_text())
    assert follower["state"] == "awaiting_merge"
    assert follower["delivery"]["follow_up"]["published_head"] == tip
    ws.pr_head = follower["publication"]["head"]
    post.land(ws, pr_head=ws.pr_head, tree=real("rev-parse", f"{ws.pr_head}^{{tree}}", cwd=root))
    ws.native.pull.update(state="closed", merged=True, merged_at=external.MERGED_AT)
    other = elsewhere(ws, monkeypatch)

    # The original cycle is delivered only because every later commit is that linked follow-up's recorded source.
    report = preview(ws, other)
    assert report["delivery"]["status"] == "verified" and report["delivery"]["proof"] == "follow_up_extension"
    assert report["delivery"]["recorded_commits"] == [entry["id"] for entry in original["commits"]] + [
        entry["id"] for entry in follower["commits"]]
    receipt = append(ws, other, report["receipt_digest"])
    assert receipt["cycle_state"] == "completed"
    assert json.loads(ws.path.read_text())["merge_completion"]["proof"] == "follow_up_extension"
    own = preview(ws, other, cycle_id="cycle-3")
    assert own["delivery"]["proof"] == "unchanged_head"
    assert own["native"]["pull_request"]["url"] == follower["publication"]["pull_request"]["url"]
    awaiting = follow.read_bytes()
    assert append(ws, other, own["receipt_digest"], cycle_id="cycle-3")["cycle_state"] == "completed"
    assert status(ws)["state"] == "completed"
    directory = core.cycle_dir(root) / "evidence" / "cycle-3" / "post-delivery"
    source, = directory.glob("*.json")
    original_bytes = source.read_bytes()
    follow.write_bytes(awaiting)
    changed = json.loads(original_bytes)
    changed["delivery"]["recorded_commits"].append("a" * 40)
    digest = core.continuation_digest({key: changed[key] for key in core.OBSERVATION_CORE})
    changed["digest"] = digest
    rival = source.with_name(f"0001-{digest}.json")
    source.rename(rival)
    rival.write_bytes(core.amendment_bytes(changed))
    post.rejected_argv(ws, observe(ws, "--expected-receipt-digest", digest, "--approval", "agent-confirmed",
                                   cycle_id="cycle-3"))
    assert follow.read_bytes() == awaiting
    rival.rename(source)
    source.write_bytes(original_bytes)
    assert append(ws, other, own["receipt_digest"], cycle_id="cycle-3")["cycle_state"] == "completed"


def follow_up_on(ws, capsys, head):
    """A review correction recorded and published as a linked follow-up on the pull request's head."""
    core, root = ws.core, ws.root
    real("update-ref", "refs/remotes/origin/cycle-worktree", head, cwd=root)
    real("branch", "--set-upstream-to=origin/cycle-worktree", cwd=root)
    if real("rev-parse", "HEAD", cwd=root) != head:
        real("reset", "--hard", "--quiet", head, cwd=root)
    ws.native.pull.update(state="open", merged=False, merged_at=None, merge_commit_sha=None, draft=True)
    ws.native.pull["head"]["sha"] = head
    receipt = core.initiative_receipt(ws.primary / MANIFEST, "slice-a", ws.primary)
    argv = ["begin", "--cycle-id", "cycle-3", "--context", "test", "--risk", "routine",
            "--delivery-intent", "draft_pr", "--plan", str(ws.plan), "--base-branch", "main",
            "--github-account", external.ACCOUNT, "--github-repository", external.REPOSITORY,
            "--follow-up-pr", str(NUMBER), "--initiative-manifest", MANIFEST, "--initiative-slice", "slice-a",
            "--initiative-digest", receipt["manifest_digest"], "--expected-repository", external.REPOSITORY,
            "--expected-plan-digest", hashlib.sha256(ws.plan.read_bytes()).hexdigest()]
    core.command_begin(core.parser().parse_args([*argv, "--preflight"]))
    launch = json.loads(capsys.readouterr().out)["launch_digest"]
    core.command_begin(core.parser().parse_args(
        [*argv, "--expected-launch-digest", launch, "--approval", "agent-confirmed"]))
    capsys.readouterr()
    (root / "tracked.txt").write_text("Follow-up correction\n")
    (root / "docs/specs/test/CHANGELOG.md").write_text("Follow-up correction.\n")
    paths = ["tracked.txt", "docs/specs/test/CHANGELOG.md"]
    for gate in post.required_gates(ws):
        post.evidence(ws, gate, paths=paths)
    core.command_gate_commit(core.parser().parse_args(
        ["gate-commit", "--message", "follow-up", "--gates", *post.required_gates(ws), "--paths", *paths]))
    post.reviews(ws)
    ws.native.pull["head"]["sha"] = real("rev-parse", "HEAD", cwd=root)
    assert ws.invoke("final-push") == 0
    capsys.readouterr()
    follower = json.loads((core.cycle_dir(root) / "cycles" / "cycle-3.json").read_text())
    assert follower["delivery"]["follow_up"]["published_head"] == head
    return follower


def later_base(ws, parent, name):
    """One later commit on the protected line after `parent`, touching a file the feature leaves alone."""
    return post.commit_tree(ws, post.tree_with(ws, f"{parent}^{{tree}}", additions=[(name, f"{name} change\n")]), parent)


def closed(ws):
    ws.native.pull.update(state="closed", merged=True, merged_at=external.MERGED_AT)


@bound
def test_refresh_follow_up_refresh_segments_verify_the_original_cycle(published, monkeypatch, capsys):
    """A clean refresh, a linked follow-up recorded on that head, then another clean refresh."""
    ws = published
    original = json.loads(ws.path.read_bytes())
    source = [entry["id"] for entry in original["commits"]]
    tip = ws.publication["head"]
    first_base = later_base(ws, ws.base, "later.txt")
    first = post.take_in(ws, first_base)
    real("update-ref", "refs/remotes/origin/main", first_base, cwd=ws.root)
    follower = follow_up_on(ws, capsys, first)
    ws.head = follower["publication"]["head"]
    last_base = later_base(ws, first_base, "later-2.txt")
    last = post.take_in(ws, last_base)
    post.land(ws, pr_head=last, tree=ws.refresh_tree, parents=(last_base, last))
    closed(ws)
    other = elsewhere(ws, monkeypatch)

    # The original cycle is delivered only because every later commit is a proven refresh or that follow-up's source.
    report = preview(ws, other)
    delivery = report["delivery"]
    assert delivery["status"] == "verified" and delivery["proof"] == "base_refresh_segments"
    assert delivery["head"] == last and delivery["recorded_commits"] == source + [first, ws.head, last]
    assert report["binding"]["recorded_commits"] == source and report["completion"] == {"status": "ready"}
    opening, linked, closing = delivery["segments"]
    assert [segment["kind"] for segment in delivery["segments"]] == ["refresh", "follow_up", "refresh"]
    assert [(entry["id"], entry["parents"]) for entry in opening["commits"]] == [(first, [tip, first_base])]
    assert opening["bases"] == [first_base]
    assert [(entry["id"], entry["parents"]) for entry in closing["commits"]] == [(last, [ws.head, last_base])]
    assert closing["bases"] == [last_base]
    assert [entry["id"] for entry in linked["commits"]] == [ws.head]
    assert linked["followers"] == [{"cycle": "cycle-3", "publication": follower["publication"]["digest"],
                                    "commits": [ws.head]}]
    assert all(entry["tree"] == real("rev-parse", f"{entry['id']}^{{tree}}", cwd=ws.root)
               for segment in delivery["segments"] for entry in segment["commits"])
    assert not receipt_names(ws)
    receipt = append(ws, other, report["receipt_digest"])
    assert receipt["mode"] == "recorded" and receipt["cycle_state"] == "completed"
    stored = status(ws)
    completion = stored["merge_completion"]
    assert completion["proof"] == "base_refresh_segments" and completion["observation_digest"] == report["receipt_digest"]
    assert completion["recorded_commits"] == source + [first, ws.head, last] and stored["state"] == "completed"
    assert all(json.loads(ws.path.read_bytes())[key] == original[key] for key in FROZEN)
    # The follow-up's own record sees one clean refresh on top of its tip, as the published follow-up did.
    assert preview(ws, other, cycle_id="cycle-3")["delivery"]["proof"] == "base_refresh"

    # A stored segment list that contradicts itself is refused offline, even with a recomputed digest.
    directory = ws.core.cycle_dir(ws.root) / "evidence" / "cycle-1" / "post-delivery"
    kept_path, = directory.glob("*.json")
    kept = kept_path.read_bytes()

    def wrong_base(value):
        value["delivery"]["segments"][0]["bases"] = [last_base]

    def wrong_publication(value):
        value["delivery"]["segments"][1]["followers"][0]["publication"] = "a" * 64

    def wrong_order(value):
        value["delivery"]["segments"].reverse()

    def wrong_parents(value):
        value["delivery"]["segments"][2]["commits"][0]["parents"] = [first]

    for change in (wrong_base, wrong_order, wrong_parents):
        changed = json.loads(kept)
        change(changed)
        digest = ws.core.continuation_digest({key: changed[key] for key in ws.core.OBSERVATION_CORE})
        changed["digest"] = digest
        rival = directory / f"0001-{digest}.json"
        kept_path.rename(rival)
        rival.write_bytes(ws.core.amendment_bytes(changed))
        assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 1
        assert "custody is invalid" in ws.capsys.readouterr().err
        rival.rename(kept_path)
    kept_path.write_bytes(kept)
    # A well-formed but false follow-up digest has no shape contradiction: the completion's binding to the
    # exact observation refuses it instead.
    changed = json.loads(kept)
    wrong_publication(changed)
    digest = ws.core.continuation_digest({key: changed[key] for key in ws.core.OBSERVATION_CORE})
    changed["digest"] = digest
    rival = directory / f"0001-{digest}.json"
    kept_path.rename(rival)
    rival.write_bytes(ws.core.amendment_bytes(changed))
    assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 1
    assert "observation binding" in ws.capsys.readouterr().err
    rival.rename(kept_path)
    kept_path.write_bytes(kept)
    assert ws.invoke("status", "--cycle-id", "cycle-1", "--json") == 0
    ws.capsys.readouterr()


@bound
def test_a_linked_follow_up_followed_by_a_clean_refresh_is_verified(published, monkeypatch, capsys):
    ws = published
    source = [entry["id"] for entry in json.loads(ws.path.read_text())["commits"]]
    tip = ws.publication["head"]
    follower = follow_up_on(ws, capsys, tip)
    ws.head = follower["publication"]["head"]
    base = later_base(ws, ws.base, "later.txt")
    real("update-ref", "refs/remotes/origin/main", base, cwd=ws.root)
    closing = post.take_in(ws, base)
    post.land(ws, pr_head=closing, tree=ws.refresh_tree, parents=(base, closing))
    closed(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    assert report["delivery"]["status"] == "verified" and report["delivery"]["proof"] == "base_refresh_segments"
    assert [segment["kind"] for segment in report["delivery"]["segments"]] == ["follow_up", "refresh"]
    assert report["delivery"]["recorded_commits"] == source + [ws.head, closing]
    assert report["completion"] == {"status": "ready"}
    assert append(ws, other, report["receipt_digest"])["cycle_state"] == "completed"
    assert json.loads(ws.path.read_text())["merge_completion"]["proof"] == "base_refresh_segments"


@bound
@pytest.mark.parametrize("variant", ["edit-before-refresh", "edit-after-refresh", "resolved-refresh", "side-base"])
def test_refresh_follow_up_refresh_refuses_unrecorded_or_unclean_history(published, monkeypatch, capsys, variant):
    """Only proven refreshes and recorded follow-up source may sit between the published tip and the merged head."""
    ws = published
    first_base = later_base(ws, ws.base, "later.txt")
    first = post.take_in(ws, first_base)
    real("update-ref", "refs/remotes/origin/main", first_base, cwd=ws.root)
    follower = follow_up_on(ws, capsys, first)
    ws.head = follower["publication"]["head"]
    if variant == "edit-before-refresh":
        # An unrecorded single-parent commit between the follow-up and the last refresh.
        ws.head = post.commit_tree(ws, post.tree_with(ws, f"{ws.head}^{{tree}}", replacements=[
            ("tracked.txt", "Unrecorded edit\n")]), ws.head)
    if variant == "resolved-refresh":
        # The base rewrites the file the follow-up changed, and the conflict is resolved by hand.
        base = post.commit_tree(ws, post.tree_with(ws, f"{first_base}^{{tree}}", replacements=[
            ("tracked.txt", "Base change\n")]), first_base)
        last = post.take_in(ws, base, tree=post.tree_with(ws, f"{ws.head}^{{tree}}", additions=[("hand", "x\n")]))
    elif variant == "side-base":
        # A real ancestor of the landing that is not on the protected first-parent line.
        base = post.commit_tree(ws, f"{first_base}^{{tree}}", ws.base, first_base)
        last = post.take_in(ws, base)
    else:
        base = later_base(ws, first_base, "later-2.txt")
        last = post.take_in(ws, base)
    if variant == "edit-after-refresh":
        last = post.commit_tree(ws, ws.refresh_tree, last)
    post.land(ws, pr_head=last, tree=ws.refresh_tree, parents=(base, last))
    closed(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    assert report["native"]["status"] == "merged"
    assert report["delivery"]["proof"] is None and "segments" not in report["delivery"]
    assert report["completion"]["status"] == "pending" and not receipt_names(ws)


@bound
@pytest.mark.parametrize("closing", [31, 32])
def test_refresh_follow_up_refresh_is_bounded_by_thirty_two_refreshes(published, monkeypatch, capsys, closing):
    """One leading refresh plus the closing ones: 32 links in all verify, and the 33rd stays pending."""
    ws = published
    source = [entry["id"] for entry in json.loads(ws.path.read_text())["commits"]]
    first_base = later_base(ws, ws.base, "later.txt")
    first = post.take_in(ws, first_base)
    real("update-ref", "refs/remotes/origin/main", first_base, cwd=ws.root)
    follower = follow_up_on(ws, capsys, first)
    ws.head = follower["publication"]["head"]
    base, heads = first_base, []
    for index in range(closing):
        base = later_base(ws, base, f"later-{index}.txt")
        heads.append(post.take_in(ws, base))
        ws.head = ws.pr_head
    post.land(ws, pr_head=heads[-1], tree=ws.refresh_tree, parents=(base, heads[-1]))
    closed(ws)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    if closing == 32:
        assert report["delivery"]["status"] == "unverified" and report["completion"]["status"] == "pending"
    else:
        assert report["delivery"]["proof"] == "base_refresh_segments"
        assert report["delivery"]["recorded_commits"] == source + [first, follower["publication"]["head"], *heads]
        assert [segment["kind"] for segment in report["delivery"]["segments"]] == ["refresh", "follow_up", "refresh"]
        assert len(report["delivery"]["segments"][2]["commits"]) == 31


@pytest.mark.parametrize("case", ["verified", "unrecorded-edit", "ambiguous-claim", "unpublished-follow-up",
                                  "foreign-source", "thirty-three-refreshes"])
def test_refresh_follow_up_refresh_segments_in_disposable_store(cycle, monkeypatch, capsys, case):
    """Exercise Git and the segment walker without nesting a publication sandbox."""
    ws = post.transport(cycle, monkeypatch, capsys)
    ws.tree = post.tree_with(ws, ws.base, replacements=[("tracked.txt", "Feature\n")])
    ws.head = post.commit_tree(ws, ws.tree, ws.base)
    tip = ws.head
    first_base = later_base(ws, ws.base, "later.txt")
    first = post.commit_tree(ws, post.clean_merge_tree(ws, first_base), ws.head, first_base)
    ws.head = post.commit_tree(ws, post.tree_with(ws, f"{first}^{{tree}}", additions=[("follow.txt", "Correction\n")]),
                               first)
    followed = ws.head
    base, heads = first_base, []
    for index in range(32 if case == "thirty-three-refreshes" else 1):
        base = later_base(ws, base, f"later-{index}.txt")
        tree = post.clean_merge_tree(ws, base)
        ws.head = post.commit_tree(ws, tree, ws.head, base)
        heads.append(ws.head)
    if case == "unrecorded-edit":
        ws.head = post.commit_tree(ws, post.tree_with(ws, tree, additions=[("extra.txt", "Unrecorded\n")]), ws.head)
    stored = json.loads(ws.path.read_bytes())
    record = {**stored, "commits": [{"id": tip}], "completion_contract": CONTRACT,
              "publication": {"head": tip, "digest": "a" * 64,
                              "pull_request": {"number": NUMBER, "url": post.URL, "draft": True}}}
    # The stored-record readers are covered above; here one validated follower is supplied directly.
    follower = {"cycle_id": "cycle-3", "commits": [{"id": tip if case == "foreign-source" else followed}],
                "git": {"head": first},
                "delivery": {"branch": stored["delivery"]["branch"], "github": stored["delivery"]["github"],
                             "follow_up": {"number": NUMBER, "published_head": first},
                             "pull_request": {"number": NUMBER}},
                "publication": {} if case == "unpublished-follow-up" else {"digest": "b" * 64}}
    followers = [follower, {**follower, "cycle_id": "cycle-4"}] if case == "ambiguous-claim" else [follower]
    monkeypatch.setattr(ws.core, "linked_followers", lambda root, selected, args: followers)
    head = ws.head
    post.land(ws, pr_head=head, tree=real("rev-parse", f"{head}^{{tree}}", cwd=ws.root), parents=(base, head))
    closed(ws)
    binding = ws.core.merge_observation_binding(record, None)
    args = ws.core.parser().parse_args(observe(ws, "--preview"))
    native, delivery, _ = ws.core.merge_observation_landing(ws.root, record, args, binding)
    assert native["merge"] == ws.merge and native["head"] == head
    if case == "verified":
        assert delivery["status"] == "verified" and delivery["proof"] == "base_refresh_segments"
        assert delivery["recorded_commits"] == [tip, first, followed, *heads]
        assert [segment["kind"] for segment in delivery["segments"]] == ["refresh", "follow_up", "refresh"]
    else:
        assert delivery["status"] == "unverified" and delivery["proof"] is None and "segments" not in delivery


def published_tip(ws, *, replacements=(("tracked.txt", "Feature\n"),), additions=()):
    """A one-commit publication observed directly, without a publication sandbox."""
    ws.tree = post.tree_with(ws, ws.base, replacements=list(replacements), additions=list(additions))
    ws.head = post.commit_tree(ws, ws.tree, ws.base)
    return {**json.loads(ws.path.read_bytes()), "commits": [{"id": ws.head}], "completion_contract": CONTRACT,
            "publication": {"head": ws.head, "digest": "a" * 64,
                            "pull_request": {"number": NUMBER, "url": post.URL, "draft": True}}}


def recorded_follow_up(record, head, commits, cycle_id="cycle-3", digest="b" * 64):
    """One linked follow-up supplied directly to the proof, as a validated stored record would be read."""
    return {"cycle_id": cycle_id, "commits": [{"id": oid} for oid in commits], "git": {"head": head},
            "delivery": {"branch": record["delivery"]["branch"], "github": record["delivery"]["github"],
                         "follow_up": {"number": NUMBER, "published_head": head},
                         "pull_request": {"number": NUMBER}},
            "publication": {"digest": digest}}


def landed(ws, head, base, tree=None):
    """Place the landing on `base` and describe it natively."""
    post.land(ws, pr_head=head, tree=tree or real("rev-parse", f"{head}^{{tree}}", cwd=ws.root), parents=(base, head))
    closed(ws)


def observed(ws, record):
    """One direct observation from the disposable store."""
    args = ws.core.parser().parse_args(observe(ws, "--preview"))
    return ws.core.merge_observation_landing(ws.root, record, args, ws.core.merge_observation_binding(record, None))[:2]


def linear(ws, tip, count):
    """`count` single-parent commits on `tip`, written in one fast-import stream."""
    chunks = []
    for index in range(count):
        parent = tip if not index else f":{index}"
        chunks.append(f"commit refs/heads/probe-chain\nmark :{index + 1}\n"
                      f"committer Synthetic <x@example.invalid> {1750000000 + index} +0000\ndata 1\nx\n"
                      f"from {parent}\n\n")
    post.git_input("fast-import", "--quiet", cwd=ws.root, text="".join(chunks) + "done\n")
    listed = real("rev-list", "--first-parent", "--reverse", f"{tip}..refs/heads/probe-chain", cwd=ws.root).split()
    assert len(listed) == count
    return listed


def test_segments_refuse_bases_off_the_protected_line_and_unsupported_landings(cycle, monkeypatch, capsys):
    """Only protected history explains a refresh, and a landing the proof cannot classify stays pending."""
    ws = post.transport(cycle, monkeypatch, capsys)
    record = published_tip(ws)
    tip = ws.head
    followed = post.commit_tree(ws, post.tree_with(ws, tip, additions=[("follow.txt", "Correction\n")]), tip)
    protected = later_base(ws, ws.base, "protected.txt")
    ws.head = followed
    clean = post.take_in(ws, protected)
    outside = later_base(ws, ws.base, "outside-protected-line.txt")
    # A sibling of the clean refresh: it imports a child of the cycle base that never reached the target.
    wrong = post.take_in(ws, outside)
    assert real("merge-base", outside, protected, cwd=ws.root) == ws.base
    monkeypatch.setattr(ws.core, "linked_followers",
                        lambda root, selected, args: [recorded_follow_up(record, tip, [followed])])

    landed(ws, clean, protected)
    assert observed(ws, record)[1]["proof"] == "base_refresh_segments"
    # The landing's first parent is the cycle base, which never contained the imported commit.
    landed(ws, wrong, ws.base)
    assert observed(ws, record)[1]["status"] == "unverified"
    # A landing with another tree, or with a first parent the head does not contain, is only a merged fact.
    landed(ws, clean, protected, tree=post.tree_with(ws, clean, additions=[("landing.txt", "extra\n")]))
    assert observed(ws, record)[1]["status"] == "unverified"
    advanced = post.commit_tree(ws, f"{protected}^{{tree}}", protected)
    landed(ws, clean, advanced)
    assert observed(ws, record)[1]["status"] == "unverified"
    landed(ws, wrong, protected)
    assert observed(ws, record)[1]["status"] == "unverified"


def test_segments_keep_a_change_the_target_duplicated_and_reverted(cycle, monkeypatch, capsys):
    """Two clean refreshes can drop a published change; each refresh run must equal its direct merge."""
    ws = post.transport(cycle, monkeypatch, capsys)
    file, text = "only-in-the-original.txt", "Original publication feature\n"
    record = published_tip(ws, additions=((file, text),))
    tip = ws.head
    followed = post.commit_tree(ws, post.tree_with(ws, tip, additions=[("follow.txt", "Correction\n")]), tip)
    monkeypatch.setattr(ws.core, "linked_followers",
                        lambda root, selected, args: [recorded_follow_up(record, tip, [followed])])

    # Control: two later protected commits import cleanly in one run and keep the file.
    first_base = later_base(ws, ws.base, "later-1.txt")
    second_base = later_base(ws, first_base, "later-2.txt")
    ws.head = followed
    post.take_in(ws, first_base)
    ws.head = ws.pr_head
    kept = post.take_in(ws, second_base)
    landed(ws, kept, second_base)
    assert observed(ws, record)[1]["proof"] == "base_refresh_segments"
    assert real("show", f"{kept}:{file}", cwd=ws.root) == text.strip()

    # The target adds the same file, then reverts it. Each merge is clean, yet the file is gone,
    # while the direct merge of the follow-up and the last base keeps it.
    copied = post.commit_tree(ws, post.tree_with(ws, ws.base, additions=[(file, text)]), ws.base)
    reverted = post.commit_tree(ws, f"{ws.base}^{{tree}}", copied)
    ws.head = followed
    post.take_in(ws, copied)
    ws.head = ws.pr_head
    dropped = post.take_in(ws, reverted)
    direct = real("merge-tree", "--write-tree", followed, reverted, cwd=ws.root)
    assert direct != ws.refresh_tree
    assert file in real("ls-tree", "--name-only", direct, cwd=ws.root).splitlines()
    assert file not in real("ls-tree", "--name-only", ws.refresh_tree, cwd=ws.root).splitlines()
    landed(ws, dropped, reverted)
    assert observed(ws, record)[1]["status"] == "unverified"


def test_the_follow_up_walk_ends_at_the_pinned_head_within_its_budget(cycle, monkeypatch, capsys):
    """A walk cut by its budget is no extension, an unretained commit stays pending, and the head ends the line."""
    ws = post.transport(cycle, monkeypatch, capsys)
    record = published_tip(ws)
    tip = ws.head
    recorded = linear(ws, tip, 1025)
    base = later_base(ws, ws.base, "protected.txt")
    for count in (1023, 1024, 1025):
        ws.head = recorded[count - 1]
        head = post.take_in(ws, base)
        landed(ws, head, base)
        followers = [recorded_follow_up(record, tip, recorded[:count])]
        monkeypatch.setattr(ws.core, "linked_followers", lambda root, selected, args: followers)
        native, delivery = observed(ws, record)
        args = ws.core.parser().parse_args(observe(ws, "--preview"))
        with ws.core.local_completion_git_context():
            extension = ws.core.follow_up_extension(ws.root, ws.root, record, args, followers)
        assert native["head"] == head and extension is None
        if count <= 1024:
            assert delivery["status"] == "verified" and delivery["proof"] == "base_refresh_segments"
            assert delivery["recorded_commits"] == [tip, *recorded[:count], head]
        else:
            assert delivery["status"] == "unverified" and delivery["proof"] is None
            assert "segments" not in delivery

    # An unretained linked commit leaves its interval unprovable: pending, never an error. The line is no
    # single refresh, so the earlier proofs cannot verify it.
    ws.head = tip
    followed = post.commit_tree(ws, post.tree_with(ws, tip, additions=[("follow.txt", "Correction\n")]), tip)
    ws.head = followed
    landed(ws, post.take_in(ws, base), base)
    for claims in ([recorded_follow_up(record, tip, ["f" * 40])],
                   [recorded_follow_up(record, tip, [followed]), recorded_follow_up(record, followed, ["f" * 40])]):
        monkeypatch.setattr(ws.core, "linked_followers", lambda root, selected, args: claims)
        assert observed(ws, record)[1]["status"] == "unverified"

    # The pinned head ends the line: later records cannot speak for it.
    ws.head = tip
    first = post.take_in(ws, base)
    final = post.commit_tree(ws, post.tree_with(ws, first, additions=[("follow.txt", "recorded\n")]), first)
    landed(ws, final, base)
    claims = [recorded_follow_up(record, first, [final])]
    monkeypatch.setattr(ws.core, "linked_followers", lambda root, selected, args: claims)
    assert observed(ws, record)[1]["proof"] == "base_refresh_segments"
    after = post.commit_tree(ws, post.tree_with(ws, final, additions=[("after.txt", "not landed\n")]), final)
    claims.append(recorded_follow_up(record, final, [after], cycle_id="later-1", digest="1" * 64))
    assert observed(ws, record)[1]["proof"] == "base_refresh_segments"
    claims.append(recorded_follow_up(record, final, [after], cycle_id="later-2", digest="2" * 64))
    assert observed(ws, record)[1]["proof"] == "base_refresh_segments"


def test_stored_segments_are_bounded_by_follow_up_commits(cycle, monkeypatch, capsys):
    """Offline readers count follow-up commits, not the records that own them."""
    ws = post.transport(cycle, monkeypatch, capsys)
    record = published_tip(ws)
    tip = ws.head
    followed = post.commit_tree(ws, post.tree_with(ws, tip, additions=[("follow.txt", "Correction\n")]), tip)
    base = later_base(ws, ws.base, "protected.txt")
    ws.head = followed
    landed(ws, post.take_in(ws, base), base)
    monkeypatch.setattr(ws.core, "linked_followers",
                        lambda root, selected, args: [recorded_follow_up(record, tip, [followed])])
    native, delivery = observed(ws, record)
    assert delivery["proof"] == "base_refresh_segments"
    binding = ws.core.merge_observation_binding(record, None)
    item = {"binding": binding, "native": native, "delivery": delivery,
            "gates": ws.core.merge_observation_gates(record), "conditions": [],
            "completion": {"status": "pending", "reason": "required_gates_pending"}}
    assert ws.core.valid_segments_observation(item)
    linked, closing = delivery["segments"]
    entry = linked["commits"][0]
    for total in (1024, 1025):
        changed = json.loads(json.dumps(item))
        segment = changed["delivery"]["segments"][0]
        previous, extra = entry["parents"][0], []
        for index in range(total - 1):
            oid = hashlib.sha1(f"follow-up-{index}".encode()).hexdigest()
            extra.append({"id": oid, "parents": [previous], "tree": entry["tree"]})
            previous = oid
        segment["commits"] = [*extra, {**entry, "parents": [previous]}]
        owned = [piece["id"] for piece in segment["commits"]]
        segment["followers"][0]["commits"] = owned
        changed["delivery"]["recorded_commits"] = [*binding["recorded_commits"], *owned, closing["commits"][0]["id"]]
        assert ws.core.valid_segments_observation(changed) is (total == 1024)


def test_a_follow_up_record_is_taken_whole_or_not_at_all(cycle, monkeypatch, capsys):
    """A last record that would cross the commit bound ends the walk without the proof, even at a pure pin."""
    ws = post.transport(cycle, monkeypatch, capsys)
    record = published_tip(ws)
    tip = ws.head
    recorded = linear(ws, tip, ws.core.MAX_FOLLOW_UP_COMMITS + 1)
    # Two linked records reach the same pinned head: the bound is crossed by the last record or not at all.
    for first, second in ((1, 1024), (1024, 1), (512, 512)):
        head = recorded[first + second - 1]
        landed(ws, head, ws.base)
        claims = [recorded_follow_up(record, tip, recorded[:first]),
                  recorded_follow_up(record, recorded[first - 1], recorded[first:first + second],
                                      cycle_id="cycle-4", digest="c" * 64)]
        monkeypatch.setattr(ws.core, "linked_followers", lambda root, selected, args: claims)
        native, delivery = observed(ws, record)
        assert native["head"] == head
        within = first + second <= ws.core.MAX_FOLLOW_UP_COMMITS
        args = ws.core.parser().parse_args(observe(ws, "--preview"))
        with ws.core.local_completion_git_context():
            extension = ws.core.follow_up_extension(ws.root, ws.root, record, args, claims)
        assert (extension is not None) is within
        if within:
            assert delivery["status"] == "verified" and delivery["proof"] == "follow_up_extension"
            assert delivery["recorded_commits"] == [tip, *recorded[:first + second]]
        else:
            assert delivery["status"] == "unverified" and delivery["proof"] is None
            assert "segments" not in delivery


@legacy
def test_a_historical_record_never_gains_an_over_budget_observation(delivered, monkeypatch):
    """The follow-up bound holds on the historical route, where a completion cannot recheck it."""
    ws = delivered
    post.deliver(ws)
    historical = ws.path.read_bytes()
    record = json.loads(historical)
    tip = record["commits"][-1]["id"]
    recorded = linear(ws, tip, ws.core.MAX_FOLLOW_UP_COMMITS + 1)
    other = elsewhere(ws, monkeypatch)
    for first, second in ((1, 1024), (512, 512)):
        head = recorded[first + second - 1]
        landed(ws, head, ws.base)
        claims = [recorded_follow_up(record, tip, recorded[:first]),
                  recorded_follow_up(record, recorded[first - 1], recorded[first:first + second],
                                      cycle_id="cycle-4", digest="c" * 64)]
        monkeypatch.setattr(ws.core, "linked_followers", lambda root, selected, args: claims)
        report = preview(ws, other)
        assert report["binding"]["kind"] == "historical_record"
        assert report["completion"] == {"status": "already_completed", "route": "final_push"}
        within = first + second <= ws.core.MAX_FOLLOW_UP_COMMITS
        assert (report["delivery"]["status"] == "verified") is within
        if within:
            assert report["delivery"]["proof"] == "follow_up_extension"
            receipt = append(ws, other, report["receipt_digest"])
            assert receipt["mode"] == "recorded" and receipt["cycle_state"] == "completed"
    assert ws.path.read_bytes() == historical
    assert [item["delivery"]["status"] for item in status(ws)["observations"]] == ["verified"]


@legacy
def test_every_append_checks_a_verified_observation_against_its_proof(delivered, monkeypatch):
    """Whatever route it takes, an observation that claims more commits than its proof allows is not stored."""
    ws = delivered
    post.deliver(ws)
    historical = ws.path.read_bytes()
    other = elsewhere(ws, monkeypatch)
    extra = post.commit_tree(ws, post.tree_with(ws, ws.head, additions=[("extra.txt", "Later\n")]), ws.head)
    landed(ws, extra, ws.base)
    # Only the walk is replaced: the rest of the proof runs for real, and the append is what refuses.
    monkeypatch.setattr(ws.core, "follow_up_extension",
                        lambda *args, **kwargs: [extra] * (ws.core.MAX_FOLLOW_UP_COMMITS + 1))
    report = preview(ws, other)
    assert report["delivery"]["status"] == "verified" and report["delivery"]["proof"] == "follow_up_extension"
    assert "do not match its proof" in post.rejected_argv(ws, observe(
        ws, "--expected-receipt-digest", report["receipt_digest"], "--approval", "agent-confirmed"))
    assert not receipt_names(ws) and ws.path.read_bytes() == historical


@bound
def test_deleted_feature_ref_leaves_the_retained_source_verifiable(waiting, monkeypatch):
    ws = waiting
    retained = real("for-each-ref", "--format=%(refname) %(objectname)", "refs/dbsctr/evidence/cycle-1",
                    cwd=ws.root).split()
    assert retained == ["refs/dbsctr/evidence/cycle-1", ws.publication["head"]]
    post.land(ws)
    real("update-ref", "-d", "refs/heads/cycle-worktree", cwd=ws.root)
    other = elsewhere(ws, monkeypatch)
    report = preview(ws, other)
    assert report["delivery"]["proof"] == "unchanged_head" and report["completion"] == {"status": "ready"}
    assert append(ws, other, report["receipt_digest"])["cycle_state"] == "completed"


@bound
def test_awaiting_publication_retains_its_checkout_until_the_merge_is_verified(waiting, monkeypatch):
    ws = waiting
    monkeypatch.setattr(ws.core, "workspace_processes", lambda root: set())
    code, out = post.removal_check(ws)
    reasons = json.loads(out)["reasons"]
    assert code == 1 and json.loads(out)["eligible"] is False and "cycle_awaiting_merge" in reasons
    assert ws.invoke("worktree-list", "--json") == 0
    # The waiting cycle is still a readable record: inventory coverage stays complete.
    assert json.loads(ws.capsys.readouterr().out)["coverage"]["reasons"] == []
    post.land(ws)
    other = elsewhere(ws, monkeypatch)
    assert append(ws, other, preview(ws, other)["receipt_digest"])["cycle_state"] == "completed"
    code, out = post.removal_check(ws)
    assert code == 1 and "cycle_awaiting_merge" not in json.loads(out)["reasons"]


@bound
def test_a_held_writer_lock_refuses_the_observation_and_changes_nothing(published, monkeypatch):
    ws = published
    post.land(ws)
    other = elsewhere(ws, monkeypatch)
    with contextlib.ExitStack() as stack:
        stack.enter_context(ws.core.evidence_lock(ws.root, "cycle-1"))
        before = state(ws, other)
        assert ws.invoke(*observe(ws), "--preview") == 1
        assert "dbsctrctl:" in ws.capsys.readouterr().err and state(ws, other) == before
        assert receipt_names(ws) == []
    assert preview(ws, other)["completion"] == {"status": "ready"}


@legacy
def test_historical_record_with_an_undisposed_gate_is_refused(delivered, monkeypatch):
    ws = delivered
    post.deliver(ws)
    post.land(ws)
    post.write_record(ws, lambda record: ws.core.apply_gate_result(record, "operate", "pending"))
    other = elsewhere(ws, monkeypatch)
    before = ws.path.read_bytes()
    assert ws.invoke(*observe(ws), "--preview") == 1
    assert "unpassed gate without a valid approved exception" in ws.capsys.readouterr().err
    assert ws.path.read_bytes() == before and receipt_names(ws) == []


from test_initiative_local_launch import launch  # noqa: E402, F401 - shared GitHub Initiative fixture


@pytest.fixture
def enrolled(launch, capsys):
    """A contract cycle whose approved plan also enrolls an evidence policy."""
    helper, fixture, _ = launch
    plan = fixture.plan_path("draft_pr")
    value = json.loads(plan.read_text())
    manifest = fixture.repo / "docs/initiatives/test/MANIFEST.json"
    receipt = helper.initiative_receipt(manifest, "slice-a", fixture.repo)
    value["completion"] = CONTRACT
    value["evidence_policy"] = {"schema_version": 1,
        "requirements": {name: {"revision": "1", "depends_on": [], "gates": ["domain"]}
                         for name in receipt["requirements"]},
        "gates": {"domain": {"authority": "fixture", "argv": [sys.executable, "-c", "print('passed')"],
                             "inputs": ["tracked.txt"], "environment": [], "toolchain_paths": [],
                             "scope_complete": True}}}
    plan.write_text(json.dumps(value))
    argv = fixture.launch_argv
    argv[argv.index("--expected-plan-digest") + 1] = hashlib.sha256(plan.read_bytes()).hexdigest()
    helper.command_begin(helper.parser().parse_args([*argv, "--preflight"]))
    digest = json.loads(capsys.readouterr().out)["launch_digest"]
    helper.command_begin(helper.parser().parse_args(
        [*argv, "--expected-launch-digest", digest, "--approval", "agent-confirmed"]))
    capsys.readouterr()
    return helper, fixture


def test_enrolled_evidence_policy_freezes_its_applicability_with_the_publication(enrolled, capsys, monkeypatch):
    helper, fixture = enrolled
    root = fixture.native_task
    path, _ = helper.load(root)
    program = [sys.executable, "-c", "print('passed')"]
    changelog = "docs/specs/test/CHANGELOG.md"
    (root / changelog).write_text("Synthetic source completion.\n")
    (root / "tracked.txt").write_text("Synthetic source candidate.\n")
    helper.command_record_evidence(helper.parser().parse_args([
        "record-evidence", "domain", "--authority", "fixture", "--path", "tracked.txt",
        "--path", changelog, "--", *program]))
    helper.command_gate_commit(helper.parser().parse_args([
        "gate-commit", "--message", "fixture candidate", "--gates", "domain",
        "--paths", "tracked.txt", changelog]))
    _, record = helper.load(root)
    for name in helper.GATES:  # gate order is a predecessor chain
        if name != "domain" and record["gates"][name]["applicability"] == "required":
            helper.command_record_evidence(helper.parser().parse_args(
                ["record-evidence", name, "--authority", "fixture", "--", *program]))
    for name in ("README", "BACKLOG", "CHANGELOG"):
        review = ["review-artifact", name, "--result", "changed" if name == "CHANGELOG" else "unchanged",
                  "--reason", "Fixture review."]
        helper.command_review(helper.parser().parse_args([*review, *(["--path", changelog] if name == "CHANGELOG" else [])]))
    monkeypatch.setattr(helper, "github_remote_head", lambda root, url, ref, env: (
        helper.git(root, "rev-parse", "HEAD").stdout.strip(), ref))
    monkeypatch.setattr(helper, "deliver_draft_pr", lambda *_args, **_kwargs: {
        "number": 1, "url": "https://github.com/example/test/pull/1", "draft": True, "state": "OPEN",
        "verified_at": helper.now()})
    path, record = helper.load(root)
    helper.finish_push(root, path, record)
    capsys.readouterr()

    # Publication froze the source applicability with the source it validated; nothing is completed yet.
    published = helper.read_cycle_record(root, path, historical=True)
    publication = published["publication"]
    assert published["state"] == "awaiting_merge" and "completed_at" not in published
    frozen = helper.amendment_json(root, helper.reconciliation_location(
        root, "local-1", published["completion_reconciliation"]["digest"], "plan.json"))
    assert frozen["route"] == "final_push" and frozen["verified_at"] == publication["published_at"]
    assert all(item["disposition"] == "retained" for item in frozen["evidence_dispositions"].values())
    assert helper.effective_evidence_policy(published)["gates"]["domain"]["authority"] == "fixture"

    # Completing later keeps that custody valid: it binds the frozen sections, not the completion fields.
    head, base = published["commits"][-1]["id"], published["git"]["head"]
    native = {"status": "merged", "merged": True, "state": "closed",
              "pull_request": {key: publication["pull_request"][key] for key in ("number", "url")},
              "head": head, "merge": "a" * 40, "merge_parent": base, "target_branch": "main",
              "target_head": "b" * 40, "merged_at": external.MERGED_AT}
    delivery = {"status": "verified", "proof": "unchanged_head", "head": head, "reason": None,
                "recorded_commits": [entry["id"] for entry in published["commits"]]}
    monkeypatch.setattr(helper, "merge_observation_landing", lambda *_: (native, delivery, helper.now()))
    argv = ["complete-external", "--cycle-id", published["cycle_id"], "--pr-number", "1",
            "--expected-head", head, "--expected-merge", native["merge"]]
    helper.merge_observation(helper.parser().parse_args([*argv, "--preview"]))
    digest = json.loads(capsys.readouterr().out)["receipt_digest"]
    helper.merge_observation(helper.parser().parse_args(
        [*argv, "--expected-receipt-digest", digest, "--approval", "agent-confirmed"]))
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["cycle_state"] == "completed" and receipt["digest"] == digest
    completed = helper.read_cycle_record(root, path, historical=True)
    assert completed["state"] == "completed" and completed["completed_at"] == receipt["observed_at"]
    assert completed["merge_completion"]["publication_digest"] == publication["digest"]
    assert completed["completion_reconciliation"] == published["completion_reconciliation"]
    # A frozen section still cannot change after completion.
    tampered = {**completed, "gates": {**completed["gates"],
                                       "domain": {**completed["gates"]["domain"], "evidence": None}}}
    path.write_text(json.dumps(tampered))
    with pytest.raises(RuntimeError, match="publication snapshot changed"):
        helper.read_cycle_record(root, path, historical=True)
    path.write_text(json.dumps(completed))
    assert helper.read_cycle_record(root, path, historical=True) == completed
