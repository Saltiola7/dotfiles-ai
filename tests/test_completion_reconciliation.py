"""Completion reconciliation contracts using disposable repositories only."""

import hashlib
import importlib.machinery
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest
import test_dbsctrctl as harness


@pytest.fixture
def deletion(request):
    fixture = harness.DbsctrctlTest()
    fixture.setUp()
    request.addfinalizer(fixture.tearDown)
    fixture.start()
    return fixture


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, text=True, capture_output=True).stdout.strip()


@pytest.mark.parametrize("staged", [False, True])
@pytest.mark.parametrize("rename", [False, True])
def test_tracked_absence_is_stage_order_independent(deletion, staged, rename):
    root = deletion.repo
    original = git(root, "rev-parse", "HEAD:tracked.txt")
    (root / "tracked.txt").unlink()
    paths = ["tracked.txt"]
    if rename:
        (root / "renamed.txt").write_text("renamed fixture\n")
        paths.append("renamed.txt")
    if staged:
        git(root, "add", "--", *paths)
    deletion.record_gate("domain", paths=paths)
    before = json.loads(deletion.record_path().read_text())
    item = before["evidence"]["items"][before["gates"]["domain"]["evidence"]]
    assert item["paths"]["tracked.txt"] is None
    assert item["absences"] == {"tracked.txt": {"mode": "100644", "blob": original}}
    harness.run(root, "gate-commit", "--message", "record tracked absence", "--gates", "domain",
                "--paths", *paths)
    after = json.loads(deletion.record_path().read_text())
    assert after["commits"][-1]["gates"] == ["domain"]
    assert "tracked.txt" not in git(root, "ls-files").splitlines()
    assert after["evidence"]["items"][item["id"]]["absences"] == item["absences"]
    assert harness.run(root, "check", "gates", ok=False).returncode != 0


@pytest.mark.parametrize("name", ["never-tracked.txt", ".env", "../escape.txt"])
def test_absence_does_not_admit_unknown_or_unsafe_paths(deletion, name):
    before = deletion.record_path().read_bytes()
    result = harness.run(deletion.repo, "record-evidence", "domain", "--authority", "fixture",
                         "--path", name, "--", "python3", "-c", "raise SystemExit(0)", ok=False)
    assert result.returncode != 0
    assert deletion.record_path().read_bytes() == before


@pytest.mark.parametrize("tamper", ["blob", "mode", "unknown-path"])
def test_tracked_absence_predecessor_tamper_cannot_be_committed(deletion, tamper):
    root = deletion.repo
    (root / "tracked.txt").unlink()
    deletion.record_gate("domain", paths=["tracked.txt"])
    path = deletion.record_path()
    record = json.loads(path.read_text())
    item = record["evidence"]["items"][record["gates"]["domain"]["evidence"]]
    if tamper == "unknown-path":
        item["paths"]["never-tracked.txt"] = None
        item["absences"]["never-tracked.txt"] = dict(item["absences"]["tracked.txt"])
    else:
        item["absences"]["tracked.txt"][tamper] = "f" * 40 if tamper == "blob" else "100755"
    path.write_text(json.dumps(record))
    before = path.read_bytes()
    head, index = git(root, "rev-parse", "HEAD"), git(root, "write-tree")
    result = harness.run(root, "gate-commit", "--message", "reject forged predecessor", "--gates", "domain",
                         "--paths", "tracked.txt", ok=False)
    assert result.returncode != 0
    assert "predecessor" in result.stderr
    assert path.read_bytes() == before
    assert git(root, "rev-parse", "HEAD") == head
    assert git(root, "write-tree") == index
    assert not (root / "tracked.txt").exists()


# Private-looking paths: only a tracked removal is admitted; key suffixes are judged by content.

PRIVATE_NAMES = ("keys/answer-0.key", "certs/public.pem", ".env", "credentials.json", "id_rsa")
KEY_TEXT = {
    "plain.key": "keyphrase one\nkeyphrase two\n",
    "notes.pem": "# provisioning notes\n# several words per line\n",
    "answers.key": ("complexified configuration space\nCL\ndistribution\n"
                    "improved understanding, relying on the combination of analytical and numerical insight\n"),
}
# Raw private keys carry no PEM, SSH or PuTTY marker, so a bare-token file is unproven.
# Certificate and public-key bodies are bare tokens as well and are refused for that reason.
KEY_MATERIAL = {
    "rsa.key": b"-----BEGIN RSA PRIVATE KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END RSA PRIVATE KEY-----\n",
    "pkcs8.key": b"-----BEGIN PRIVATE KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END PRIVATE KEY-----\n",
    "openssh.key": b"-----BEGIN OPENSSH PRIVATE KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END OPENSSH PRIVATE KEY-----\n",
    "ec.pem": b"-----BEGIN EC PRIVATE KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END EC PRIVATE KEY-----\n",
    "encrypted.pem": b"-----BEGIN ENCRYPTED PRIVATE KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END ENCRYPTED PRIVATE KEY-----\n",
    "pgp.key": b"-----BEGIN PGP PRIVATE KEY BLOCK-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END PGP PRIVATE KEY BLOCK-----\n",
    "ssh1.key": b"SSH PRIVATE KEY FILE FORMAT 1.1\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n",
    "ppk.key": b"PuTTY-User-Key-File-2: ssh-rsa\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n",
    "age.key": b"AGE-SECRET-KEY-1QQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQSSSSSSS\n",
    "wireguard.key": b"bmXOCk1N9c0YFOq6JqluGPDWtLhQ0BljT7F0YtPQlU=\n",
    "rails.key": b"0f1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f\n",
    "hex.key": b"6b7f9d2e4a1c8f03d5e7b9a2c4d6e8f0\n",
    "minisign.key": (b"untrusted comment: minisign secret key\n"
                     b"RWRTY0Iy72hbgzX4efFGp2FsXMWmSL9Ud4FJCkVhWFlGHQhZr57FrFrFUGb\n"),
    "der.key": b"\x30\x82\x04\xbc\x02\x01\x00\x02\x82\x01\x00",
    "jwk.key": b'{"kty":"EC","crv":"P-256","x":"x","y":"y","d":"s"}\n',
    "nul.key": b"keyphrase\x00one\n",
    "utf16.key": "keyphrase\n".encode("utf-16"),
    "public.pem": b"-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA\n-----END PUBLIC KEY-----\n",
    "cert.pem": b"-----BEGIN CERTIFICATE-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA\n-----END CERTIFICATE-----\n",
}


def helper():
    loader = importlib.machinery.SourceFileLoader("private_path_admission", str(harness.SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def evidence(repo, gate, *paths, program="pass", authority="fixture", ok=True):
    command = ["record-evidence", gate, "--authority", authority]
    for path in paths:
        command += ["--path", path]
    return harness.run(repo, *command, "--", sys.executable, "-c", program, ok=ok)


@pytest.fixture
def private_checkout(request):
    """A started cycle whose HEAD tracks plain-text files with private-looking names."""
    fixture = harness.DbsctrctlTest()
    fixture.setUp()
    for name in PRIVATE_NAMES:
        path = fixture.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("keyphrase answer\n")
    git(fixture.repo, "add", ".")
    subprocess.run(["git", "commit", "-m", "private-looking fixtures"], cwd=fixture.repo,
                   check=True, capture_output=True)
    fixture.start()
    request.addfinalizer(fixture.tearDown)
    return fixture


@pytest.mark.parametrize("staged", [False, True])
def test_private_named_tracked_removal_is_admitted_without_exposing_bytes(private_checkout, staged):
    root = private_checkout.repo
    predecessors = {name: git(root, "rev-parse", f"HEAD:{name}") for name in PRIVATE_NAMES}
    for name in PRIVATE_NAMES:
        (root / name).unlink()
    if staged:
        git(root, "add", "--", *PRIVATE_NAMES)
    absent = "import os, sys; sys.exit(3 if any(os.path.lexists(p) for p in sys.argv[1:]) else 0)"
    evidence(root, "domain", *PRIVATE_NAMES, program=absent, authority="removal")
    before = json.loads(private_checkout.record_path().read_text())
    item = before["evidence"]["items"][before["gates"]["domain"]["evidence"]]
    assert item["result"] == "passed"
    assert item["paths"] == dict.fromkeys(PRIVATE_NAMES)
    assert item["absences"] == {name: {"mode": "100644", "blob": predecessors[name]} for name in PRIVATE_NAMES}
    harness.run(root, "gate-commit", "--message", "remove private-looking paths", "--gates", "domain",
                "--paths", *PRIVATE_NAMES)
    assert not set(PRIVATE_NAMES) & set(git(root, "ls-tree", "-r", "--name-only", "HEAD").splitlines())
    assert json.loads(private_checkout.record_path().read_text())["evidence"]["items"][item["id"]]["absences"] == item["absences"]


@pytest.mark.parametrize("name", ["id_rsa", "keys/never.key", ".env", "nested/.env.template"])
def test_private_named_absence_without_tracked_predecessor_stays_refused(private_checkout, name):
    before = private_checkout.record_path().read_bytes()
    result = evidence(private_checkout.repo, "domain", name, ok=False)
    assert "refusing possible secret path" in result.stderr
    assert private_checkout.record_path().read_bytes() == before


@pytest.mark.parametrize("name", PRIVATE_NAMES)
def test_private_named_present_entry_stays_refused(private_checkout, name):
    root = private_checkout.repo
    for other in PRIVATE_NAMES:
        # A present secret name refuses the whole checkout; remove the unrelated ones.
        if not other.endswith((".key", ".pem")) and other != name:
            (root / other).unlink()
    (root / name).write_text("changed\n")
    if name.endswith((".key", ".pem")):
        # A key suffix is judged by content: a one-word file is key-shaped and refused,
        # while text with several words per line is admitted.
        assert "refusing possible secret path" in evidence(root, "domain", name, authority="key text", ok=False).stderr
        (root / name).write_text("changed keyphrase text\n")
        evidence(root, "domain", name, authority="key text")
        return
    result = evidence(root, "domain", name, ok=False)
    assert f"refusing possible secret path: {name}" in result.stderr
    assert "provenance" not in result.stderr


@pytest.mark.parametrize("name", sorted(KEY_MATERIAL))
def test_private_key_material_is_refused_by_content(name):
    assert helper().private_key_content(KEY_MATERIAL[name])


@pytest.mark.parametrize("name", sorted(KEY_TEXT))
def test_key_suffixed_text_is_not_private_key_material(name):
    assert not helper().private_key_content(KEY_TEXT[name].encode())


def test_bare_token_files_are_unproven_and_multi_word_key_files_are_data():
    module = helper()
    # One or a few bare tokens: the shape of raw keys, with or without a marker.
    for text in ("programming\n", "a" * 24 + "\n", "short1\nshort2\n", "x" * 33 + "\n", "  padded   \n"):
        assert module.private_key_content(text.encode()), text
    # Lines with several words: answer files, notes, configuration comments.
    for text in ("", "\n\n", "one keyphrase\nanother keyphrase here\n", "CL\nLangevin process\ndistribution\n",
                 "# several words per line\n"):
        assert not module.private_key_content(text.encode()), text


def test_key_suffixed_checkout_inputs_follow_content(deletion):
    root = deletion.repo
    for name, text in KEY_TEXT.items():
        (root / name).write_text(text)
    evidence(root, "domain", *KEY_TEXT, authority="key text")
    git(root, "add", "--", *KEY_TEXT)
    harness.run(root, "gate-commit", "--message", "add key-suffixed text", "--gates", "domain", "--paths", *KEY_TEXT)
    for name, data in KEY_MATERIAL.items():
        (root / name).write_bytes(data)
        refused = evidence(root, "behavior", name, ok=False)
        assert f"refusing possible secret path: {name}" in refused.stderr
        # Present anywhere in the checkout, unselected key material still blocks isolation.
        bystander = evidence(root, "behavior", ok=False)
        assert "evidence isolation: checkout_isolation_unavailable" in bystander.stderr
        (root / name).unlink()
    evidence(root, "behavior", authority="clean")


def test_tracked_removal_judged_only_by_working_absence(private_checkout):
    root = private_checkout.repo
    module = helper()
    name = "keys/answer-0.key"
    assert module.tracked_deletion(root, name) is False
    (root / name).unlink()
    assert module.tracked_deletion(root, name) is True
    assert module.tracked_deletion(root, "keys/never.key") is False


def test_removal_that_appears_during_capture_is_refused(private_checkout, monkeypatch):
    root = private_checkout.repo
    late = root / "keys/answer-0.key"
    for name in PRIVATE_NAMES:
        if (root / name) != late:
            (root / name).unlink()
    real = os.path.lexists
    monkeypatch.setattr(os.path, "lexists", lambda path: False if Path(path) == late else real(path))
    with pytest.raises(RuntimeError, match="evidence checkout changed during capture"):
        helper().evidence_checkout_snapshot(root)


@pytest.fixture
def remote_template(request):
    fixture = harness.DbsctrctlTest()
    fixture.setUp()
    other = fixture.start_remote_cycle()
    request.addfinalizer(fixture.tearDown)
    return fixture, other


def template_from_upstream(fixture, other):
    """Bring the upstream's .env.template into the cycle checkout unchanged."""
    root = fixture.repo
    (other / ".env.template").write_text("PLACEHOLDER=\n")
    git(other, "add", ".env.template")
    subprocess.run(["git", "commit", "-m", "template"], cwd=other, check=True, capture_output=True)
    subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
    subprocess.run(["git", "fetch"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "@{upstream}", "--", ".env.template"], cwd=root, check=True, capture_output=True)


def test_template_provenance_names_each_cause(remote_template):
    fixture, other = remote_template
    root = fixture.repo
    template_from_upstream(fixture, other)
    module = helper()
    template = root / ".env.template"
    assert module.verified_upstream_template(root, ".env.template")
    assert module.private_path_refusal(root, ".env.template") is None
    template.write_text("CHANGED=\n")
    assert module.template_provenance(root, ".env.template") == "content_differs"
    assert module.private_path_refusal(root, ".env.template") == (
        "refusing possible secret path: .env.template (template provenance: content_differs)")
    git(root, "add", ".env.template")
    template.write_text("PLACEHOLDER=\n")
    assert module.template_provenance(root, ".env.template") == "index_differs"
    subprocess.run(["git", "checkout", "@{upstream}", "--", ".env.template"], cwd=root, check=True, capture_output=True)
    template.unlink()
    template.symlink_to("tracked.txt")
    assert module.template_provenance(root, ".env.template") == "worktree_entry_not_regular"
    template.unlink()
    subprocess.run(["git", "checkout", "@{upstream}", "--", ".env.template"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=root, check=True, capture_output=True)
    recorded = json.loads(fixture.record_path().read_text())["git"]["upstream"]
    assert git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}") != recorded
    assert module.template_provenance(root, ".env.template") == "branch_upstream_differs"
    assert module.private_path_refusal(root, ".env.template") == (
        "refusing possible secret path: .env.template (template provenance: branch_upstream_differs)")
    with pytest.raises(module.UnverifiedCheckoutTemplate, match="branch_upstream_differs") as refusal:
        module.evidence_checkout_snapshot(root)
    assert refusal.value.reason == "template_branch_upstream_differs"
    git(root, "branch", "--set-upstream-to", recorded)
    assert module.verified_upstream_template(root, ".env.template")


def test_unverified_template_reports_its_provenance(remote_template):
    fixture, other = remote_template
    root = fixture.repo
    (root / "tracked.txt").write_text("cycle\n")
    fixture.record_gate("domain", paths=("tracked.txt",))
    harness.run(root, "gate-commit", "--message", "cycle", "--gates", "domain", "--paths", "tracked.txt")
    template_from_upstream(fixture, other)
    evidence(root, "behavior", ".env.template", authority="template")
    recorded = json.loads(fixture.record_path().read_text())["git"]["upstream"]
    subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=root, check=True, capture_output=True)
    explicit = evidence(root, "spec", ".env.template", authority="template", ok=False)
    assert "refusing possible secret path: .env.template (template provenance: branch_upstream_differs)" in explicit.stderr
    ordinary = evidence(root, "spec", authority="template", ok=False)
    assert "evidence isolation: checkout_isolation_unavailable (template_branch_upstream_differs)" in ordinary.stderr
    record = json.loads(fixture.record_path().read_text())
    assert record["gates"]["spec"]["result"] == "unavailable"
    assert record["evidence"]["items"][record["gates"]["spec"]["evidence"]]["raw"]["byte_count"] == 0
    git(root, "branch", "--set-upstream-to", recorded)
    evidence(root, "spec", ".env.template", authority="template")


@pytest.mark.parametrize("staged", [False, True])
def test_removed_private_paths_leave_no_bytes_in_the_candidate(private_checkout, staged):
    root = private_checkout.repo
    for name in PRIVATE_NAMES:
        (root / name).unlink()
    if staged:
        git(root, "add", "--", *PRIVATE_NAMES)
    (root / "notes.key").write_text("keyphrase one\nkeyphrase two here\n")
    module = helper()
    selected = [*PRIVATE_NAMES, "notes.key", "tracked.txt"]
    assert module.safe_paths(root, selected) == selected
    with tempfile.TemporaryDirectory() as scratch:
        destination = Path(scratch) / "checkout"
        _, _, state, _ = module.evidence_checkout_snapshot(root, destination)
        # An admitted removal is recorded like any tracked deletion: absent once staged,
        # otherwise present in name only.
        assert all(name not in state or state[name] is None for name in PRIVATE_NAMES)
        assert not any((destination / name).exists() for name in PRIVATE_NAMES)
        assert state["notes.key"][1] == hashlib.sha256(b"keyphrase one\nkeyphrase two here\n").hexdigest()
    (root / "notes.key").write_text("-----BEGIN PRIVATE KEY-----\nx\n-----END PRIVATE KEY-----\n")
    assert module.private_path_refusal(root, "notes.key") == "refusing possible secret path: notes.key"
    with pytest.raises(RuntimeError, match="unsupported or private path"):
        module.evidence_checkout_snapshot(root)
