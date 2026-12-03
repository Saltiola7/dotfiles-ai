"""Completion reconciliation contracts using disposable repositories only."""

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


# Private-looking paths: only a tracked removal is admitted; anything present keeps its refusal.
PRIVATE_NAMES = ("keys/answer-0.key", "certs/public.pem", ".env", "credentials.json", "id_rsa")
# A present .key or .pem file is refused by suffix whatever its content.
KEY_FILE_SHAPES = {
    "plain.key": "keyphrase one\nkeyphrase two\n",
    "answers.key": "complexified configuration space\nCL\ndistribution\n",
    "wireguard.key": "[Interface]\nPrivateKey = yAnz5TF+lXXJte14tji3zlMNq+hd2rYUIgJBgB3fBmk=\n",
    "rails.key": "0f1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f\n",
    "rsa.pem": "-----BEGIN RSA PRIVATE KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END RSA PRIVATE KEY-----\n",
    "cert.pem": "-----BEGIN CERTIFICATE-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOC\n-----END CERTIFICATE-----\n",
    "binary.key": b"\x30\x82\x04\xbc\x02\x01\x00",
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
        # Key-suffixed fixtures hold key material in config form: a removal is admitted
        # whatever the removed content was.
        path.write_text("[Interface]\nPrivateKey = yAnz5TF+lXXJte14tji3zlMNq+hd2rYUIgJBgB3fBmk=\n"
                        if name.endswith((".key", ".pem")) else "keyphrase answer\n")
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
        if other != name:
            (root / other).unlink()
    result = evidence(root, "domain", name, ok=False)
    assert f"refusing possible secret path: {name}" in result.stderr
    assert "provenance" not in result.stderr


def test_present_key_suffixed_files_stay_refused_by_name(deletion):
    root = deletion.repo
    for name, content in KEY_FILE_SHAPES.items():
        (root / name).write_bytes(content.encode() if isinstance(content, str) else content)
        refused = evidence(root, "domain", name, ok=False)
        assert f"refusing possible secret path: {name}" in refused.stderr
    # Present anywhere in the checkout, unselected key-suffixed files block isolation.
    bystander = evidence(root, "domain", ok=False)
    assert "evidence isolation: checkout_isolation_unavailable" in bystander.stderr
    for name in KEY_FILE_SHAPES:
        (root / name).unlink()
    evidence(root, "domain")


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


def test_non_follow_up_merge_of_another_commit_still_refuses_template(remote_template):
    fixture, other = remote_template
    root = fixture.repo
    template_from_upstream(fixture, other)
    module = helper()
    git(root, "switch", "-c", "side", "HEAD")
    (root / "side.txt").write_text("side\n")
    git(root, "add", "side.txt")
    subprocess.run(["git", "commit", "-m", "side"], cwd=root, check=True, capture_output=True)
    git(root, "switch", "-")
    subprocess.run(["git", "merge", "--no-commit", "--no-ff", "side"], cwd=root, check=True, capture_output=True)
    assert module.template_provenance(root, ".env.template") == "merge_in_progress"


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
    module = helper()
    assert module.safe_paths(root, [*PRIVATE_NAMES, "tracked.txt"]) == [*PRIVATE_NAMES, "tracked.txt"]
    (root / "notes.key").write_text("keyphrase one\nkeyphrase two here\n")
    with pytest.raises(RuntimeError, match="unsupported or private path"):
        module.evidence_checkout_snapshot(root)
    (root / "notes.key").unlink()
    with tempfile.TemporaryDirectory() as scratch:
        destination = Path(scratch) / "checkout"
        _, _, state, _ = module.evidence_checkout_snapshot(root, destination)
        # An admitted removal is recorded like any tracked deletion: absent once staged,
        # otherwise present in name only.
        assert all(name not in state or state[name] is None for name in PRIVATE_NAMES)
        assert not any((destination / name).exists() for name in PRIVATE_NAMES)


# Path safety is unconditional: Git refuses to store such entries, so they are fed to the
# snapshot directly, the way a hand-crafted index would present them.
UNSAFE_INDEX_ENTRIES = ("../escape.txt", ".git/hooks/pre-commit", "a//b", "./g", "x/../y", "x/.GiT/config")


def crafted_index(module, monkeypatch, entry):
    real = module.inspect_git_bytes

    def read(root, *arguments):
        output = real(root, *arguments)
        if arguments[-3:-1] == ("ls-files", "--stage"):
            blob = real(root, "rev-parse", "HEAD:tracked.txt").strip()
            output += b"100644 " + blob + b" 0\t" + entry.encode() + b"\0"
        return output

    monkeypatch.setattr(module, "inspect_git_bytes", read)


@pytest.mark.parametrize("entry", UNSAFE_INDEX_ENTRIES)
def test_unsafe_index_entries_are_refused_by_every_component(deletion, monkeypatch, entry):
    module = helper()
    crafted_index(module, monkeypatch, entry)
    with pytest.raises(RuntimeError, match=r"^evidence checkout contains an unsupported or private path$"):
        module.evidence_checkout_snapshot(deletion.repo)


def test_unsafe_index_entry_is_refused_before_the_candidate_is_written(deletion, monkeypatch, tmp_path):
    module = helper()
    crafted_index(module, monkeypatch, "../escape.txt")
    destination = tmp_path / "checkout"
    with pytest.raises(RuntimeError, match=r"^evidence checkout contains an unsupported or private path$"):
        module.evidence_checkout_snapshot(deletion.repo, destination)
    assert [path.name for path in destination.iterdir() if path.name != ".git"] == []
    assert not (tmp_path / "escape.txt").exists()


def test_tracked_removal_exemption_never_covers_unsafe_components(deletion, monkeypatch):
    # A removed private-looking path is admitted; an unsafe component still is not.
    module = helper()
    (deletion.repo / "id_rsa").write_text("ssh-ed25519 public\n")
    git(deletion.repo, "add", "id_rsa")
    git(deletion.repo, "commit", "-m", "secret-named fixture")
    (deletion.repo / "id_rsa").unlink()
    assert module.safe_paths(deletion.repo, ["id_rsa"]) == ["id_rsa"]
    # A neutral tracked name, so only the unsafe components can cause the refusal.
    crafted_index(module, monkeypatch, "nested/../../tracked.txt")
    with pytest.raises(RuntimeError, match=r"^evidence checkout contains an unsupported or private path$"):
        module.evidence_checkout_snapshot(deletion.repo)


# Withheld output names the first matching rule, most sensitive first. A reason is a
# fixed category, so later samples also carry a weaker rule's hit to prove the order.
WITHHELD_SAMPLES = {
    "secret_pattern": [b"token=abc123\n", b"ghp_abcdefghijklmnopqrstuvwxyz1234567890\n",
                       b"Authorization: Bearer a /etc/x\n"],
    "high_entropy": [b"run 0123456789abcdef0123456789abcdef done\n",
                     b"see https://example.invalid/a 0123456789abcdef0123456789abcdef\n"],
    "url": [b"fetching https://example.invalid/a\n"],
    "absolute_path": [b"/home/fixture/repo/tests/test_a.py:12: in test_x\n", b"ok /tmp/x\n\x07\n"],
    "control_character": [b"ok\x07\n"],
    "line_format": [b"2 passed, 1 failed in 0.12s\n", b"FAILED tests/test_a.py::test_x\n", b"hello world\n", b"\n\n"],
    "non_utf8": [b"ok\xff"],
}


@pytest.mark.parametrize("reason", WITHHELD_SAMPLES)
def test_withheld_output_names_the_first_matching_rule(reason):
    module = helper()
    for raw in WITHHELD_SAMPLES[reason]:
        assert module.safe_output(raw) == ({"status": "withheld", "reason": reason}, None), raw


def test_retained_and_empty_output_are_unchanged():
    module = helper()
    assert module.safe_output(b"") == ({"status": "no_content"}, None)
    assert module.safe_output(b"ok\n2 passed, 1 skipped\n") == (None, b"ok\n2 passed, 1 skipped\n")
