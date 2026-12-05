"""The managed Forgejo producer validates only the exact committed definition."""
from hashlib import sha256
from datetime import datetime, timezone
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))

from integration_coordinator import core, forgejo, forgejo_ci, forgejo_ci_producer as producer  # noqa: E402
from integration_coordinator import initiative_forgejo, lifecycle, runtime  # noqa: E402


def git(checkout, *args):
    return subprocess.check_output(["git", "-C", str(checkout), *args], text=True).strip()


@pytest.fixture
def checkout(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Fixture")
    git(tmp_path, "config", "user.email", "fixture@example.invalid")
    (tmp_path / ".forgejo").mkdir()
    definition = json.dumps({"schema_version": 1, "cwd": ".", "argv": ["/usr/bin/true"], "timeout_seconds": 5})
    (tmp_path / producer.DEFINITION_PATH).write_text(definition)
    (tmp_path / "tracked.txt").write_text("committed")
    (tmp_path / ".gitattributes").write_text("tracked.txt export-ignore\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "candidate")
    return tmp_path, git(tmp_path, "rev-parse", "HEAD"), git(tmp_path, "rev-parse", "HEAD^{tree}"), sha256(
        definition.encode()).hexdigest()


def test_materialization_uses_committed_bytes_and_excludes_dirty_files(checkout, tmp_path_factory):
    source, head, tree, digest = checkout
    (source / producer.DEFINITION_PATH).write_text("uncommitted")
    (source / "tracked.txt").write_text("dirty")
    (source / "untracked.txt").write_text("untracked")
    target = tmp_path_factory.mktemp("export")
    definition = producer.materialize(source / ".git", head, tree, digest, target)
    assert definition.argv == ("/usr/bin/true",)
    assert (target / "tracked.txt").read_text() == "committed"
    assert not (target / "untracked.txt").exists()
    assert not (target / ".git").exists()


@pytest.mark.parametrize("wrong", ["tree", "definition"])
def test_a_mismatch_stops_before_export(checkout, tmp_path_factory, wrong):
    source, head, tree, digest = checkout
    target = tmp_path_factory.mktemp("refused")
    with pytest.raises(core.Conflict, match=f"forgejo_ci_{wrong}_changed"):
        producer.materialize(source / ".git", head, "a" * 40 if wrong == "tree" else tree,
                             "b" * 64 if wrong == "definition" else digest, target)
    assert list(target.iterdir()) == []


@pytest.mark.parametrize("exit_code, conclusion", [(0, "success"), (3, "failure")])
def test_worker_sees_checkout_and_no_host_credentials(tmp_path, monkeypatch, exit_code, conclusion):
    if not Path("/usr/bin/bwrap").is_file():
        pytest.skip("Linux bubblewrap is required for the worker")
    credential = tmp_path / "credentials"
    credential.write_text("inert")
    work = tmp_path / "work"
    work.mkdir()
    (work / "tracked.txt").write_text("inert")
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(credential))
    command = ('test -f tracked.txt && test -z "$CREDENTIALS_DIRECTORY" '
               '&& test ! -e "$1" && test ! -e /run/user || exit 8; exit "$2"')
    definition = producer.Definition(".", ("/usr/bin/bash", "-c", command, "worker", str(credential), str(exit_code)), 5)
    assert producer.validate(work, definition, int(datetime.now(timezone.utc).timestamp()) + 10) == conclusion


@pytest.mark.skipif(sys.platform != "linux", reason="Linux affinity and seccomp")
def test_one_core_worker_executes_serial_definition_and_bounds_descendants(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    allowed = os.sched_getaffinity(0)
    probe = f"""
import errno, os
assert os.sched_getaffinity(0) == {{{min(allowed)}}}
try:
    os.sched_setaffinity(0, {allowed!r})
except OSError as exc:
    assert exc.errno == errno.EPERM
else:
    raise AssertionError("affinity change permitted")
"""
    argv = ["/usr/bin/python3", "-B", "-m", "unittest", "discover", "-s", "tests"]
    (tests / "probe.py").write_text(probe)
    (tests / "test_bound.py").write_text(f"""
import pathlib, runpy, subprocess, sys, unittest

class Bound(unittest.TestCase):
    def test_bound(self):
        cmdline = pathlib.Path('/proc/self/cmdline').read_bytes().split(b'\\0')[:-1]
        self.assertEqual(cmdline, {[os.fsencode(arg) for arg in argv]!r})
        runpy.run_path("tests/probe.py")
        subprocess.run([sys.executable, "tests/probe.py"], check=True)
        pathlib.Path('verified').touch()
""")
    worker = ["/usr/bin/python3", "-I", "-S", "-c", producer._ONE_CORE_WORKER]
    result = subprocess.run([*worker, *argv], cwd=tmp_path, env={"PATH": "/usr/bin:/bin"},
                            stdout=subprocess.PIPE, timeout=10, check=True)
    assert result.stdout == b"ready"
    assert (tmp_path / "verified").exists()
    # Inherited seccomp prevents a nested launch from establishing its initial mask.
    refused = subprocess.run([*worker, *worker, "/usr/bin/touch", "unexpected"], cwd=tmp_path,
                             env={"PATH": "/usr/bin:/bin"}, capture_output=True, timeout=10)
    assert refused.returncode != 0
    assert not (tmp_path / "unexpected").exists()
    if Path("/usr/bin/bwrap").is_file():
        (tmp_path / "verified").unlink()
        assert producer.validate(tmp_path, producer.Definition(".", tuple(argv), 5), deadline()) == "success"
        assert (tmp_path / "verified").is_file()


@pytest.mark.skipif(not Path("/usr/bin/bwrap").is_file(), reason="Linux bubblewrap required")
def test_clean_launcher_exit_without_enforcement_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(producer, "_ONE_CORE_WORKER", "raise SystemExit(0)")
    definition = producer.Definition(".", ("/usr/bin/touch", "unexpected"), 5)
    with pytest.raises(core.Unavailable, match="forgejo_ci_worker_unavailable"):
        producer.validate(tmp_path, definition, deadline())
    assert not (tmp_path / "unexpected").exists()


class Publisher:
    def __init__(self, binding):
        self.binding = binding
        self.verified = []
        self.posts = []
        self.lose_response = False

    def verify_creator(self, check):
        self.verified.append(check.creator_id)

    def publish(self, subject, check, conclusion):
        self.posts.append((subject.candidate.tested_oid, check.context, conclusion))
        if self.lose_response:
            raise core.Unavailable("fixture_response_lost")
        return len(self.posts)


def execution_job(checkout):
    path, head, tree, digest = checkout
    base = "a" * 40
    binding = forgejo.Binding("https://forge.example.invalid", "fixture/consumer", 42, "git-actor", "api-actor")
    check = forgejo_ci.RequiredCheck("local/check", 19, producer.producer_digest(), digest)
    target_ref = "refs/heads/main"
    plan = forgejo_ci.CheckPlan(binding, target_ref, "b" * 64, (check,))
    candidate = runtime.Candidate(1, "c" * 64, "d" * 64, head, base, head, (base,), tree,
                                  core.identity(plan), plan.policy_digest)
    subject = forgejo_ci.Subject(binding, target_ref, 7, candidate)
    source = initiative_forgejo.Source("refs/heads/topic", base, head, tree,
                                       (runtime.SourceEntry(head, "phase", ("domain",)),), "e" * 64)
    publisher = Publisher(binding)
    run = producer.Producer(lifecycle.Custody(path / ".git"), publisher)
    return run, producer.Job(subject, check), source, publisher


def deadline():
    return int(datetime.now(timezone.utc).timestamp()) + 30


def test_one_attempt_posts_once_and_retry_preserves_first_receipt(checkout, monkeypatch):
    run, job, source, publisher = execution_job(checkout)
    results = iter(("error", "success"))
    monkeypatch.setattr(producer, "validate", lambda *_: next(results))
    first = run.run(job, checkout[0], source, deadline)
    predecessor = runtime.Invocation(**first["invocation"])

    second = run.run(job, checkout[0], source, deadline, predecessor=predecessor)
    assert run.run(job, checkout[0], source, deadline)["invocation"] == second["invocation"]
    assert len(publisher.posts) == 2 and all(row[0] == checkout[1] for row in publisher.posts)
    assert [row[2] for row in publisher.posts] == ["error", "success"]
    assert publisher.verified == [job.check.creator_id] * 2
    assert run.receipt(job, 1)["invocation"] == first["invocation"]
    assert second["invocation"]["attempt"] == 2 and second["invocation"]["run_id"] == first["invocation"]["run_id"]
    visible = run.directory / (job.key + ".json")
    assert json.loads(visible.read_bytes())["execution"]["invocation"] == second["invocation"]
    assert os.stat(visible).st_mode & 0o777 == 0o600


def test_lost_post_response_never_reposts_or_creates_success_evidence(checkout, monkeypatch):
    run, job, source, publisher = execution_job(checkout)
    monkeypatch.setattr(producer, "validate", lambda *_: "success")
    publisher.lose_response = True
    with pytest.raises(core.Unavailable, match="fixture_response_lost"):
        run.run(job, checkout[0], source, deadline)
    with pytest.raises(core.Ambiguous, match="forgejo_ci_attempt_already_claimed"):
        run.run(job, checkout[0], source, deadline)
    assert len(publisher.posts) == 1
    assert run.receipt(job, 1) is None


def test_publisher_requires_same_status_id_and_independent_creator(checkout, monkeypatch):
    _, job, _, _ = execution_job(checkout)
    subject, check = job.subject, job.check
    publisher = producer.StatusPublisher(subject.binding, None)
    path = f"/api/v1/repos/{subject.binding.repository}/statuses/{subject.candidate.tested_oid}"
    observed = []
    account_id = check.creator_id

    def response(method, endpoint, body=None):
        observed.append((method, endpoint, body))
        if endpoint == "/api/v1/user":
            return forgejo.Response(200, {"id": account_id})
        if method == "POST":
            return forgejo.Response(201, {"id": 11})
        assert endpoint == path + "?page=1&limit=50"
        return forgejo.Response(200, [{"id": 11, "context": check.context, "status": "success",
                                      "creator": {"id": account_id}}], {"X-Total-Count": "1"})

    monkeypatch.setattr(publisher, "request", response)
    publisher.verify_creator(check)
    assert publisher.publish(subject, check, "success") == 11
    assert observed[1] == ("POST", path, {"context": check.context, "state": "success"})
    account_id += 1
    with pytest.raises(core.Conflict, match="forgejo_ci_status_creator_changed"):
        publisher.verify_creator(check)
    with pytest.raises(core.Unavailable, match="forgejo_ci_status_unproved"):
        publisher.publish(subject, check, "success")
