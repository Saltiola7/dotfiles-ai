"""Focused subprocess contracts for dbsctrctl."""

import atexit
import contextlib
import fcntl
import functools
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "dot_local/bin/executable_dbsctrctl"
CORE_SCRIPT = Path(__file__).parents[1] / "dot_local/share/dotfiles-ai/dbsctrctl_core.py"


@functools.lru_cache(maxsize=1)
def _base_repo_template():
    """Build one clean disposable Git repository per process; each test copies it."""
    root = Path(tempfile.mkdtemp(prefix="dbsctr-base-repo-"))
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    repo = root / "repo"
    repo.mkdir()
    artifacts = repo / "docs/specs/test"
    artifacts.mkdir(parents=True)
    for args in (("init", "-b", "master"), ("config", "user.email", "test@example.com"),
                 ("config", "user.name", "Test"), ("config", "commit.gpgsign", "false")):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    (repo / "tracked.txt").write_text("base\n")
    for name in ("README.md", "BACKLOG.md", "CHANGELOG.md"):
        (artifacts / name).write_text("base\n")
    subprocess.run(["git", "add", "tracked.txt", "docs/specs/test"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=repo, check=True, capture_output=True)
    return repo


class EvidenceTimeoutTest(unittest.TestCase):
    def test_timeout_help_and_refusal_are_bounded(self):
        help_text = subprocess.check_output(
            [sys.executable, str(SCRIPT), "record-evidence", "--help"], text=True)
        self.assertIn("--timeout SECONDS", help_text)
        self.assertIn("1–600", help_text)
        self.assertLess(len(help_text), 1500)
        for value in ("0", "601", "synthetic-invalid"):
            with self.subTest(value=value):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "record-evidence", "domain",
                     "--authority", "fixture", "--timeout", value, "--", sys.executable, "-V"],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("1–600", result.stderr)
                self.assertLess(len(result.stderr), 1024)
                self.assertNotIn("synthetic-invalid", result.stderr)
                self.assertFalse(result.stdout)
        parse = runpy.run_path(str(SCRIPT))["parser"]().parse_args
        for options, expected in (([], 600), (["--timeout", "1"], 1), (["--timeout", "600"], 600)):
            args = parse(["record-evidence", "domain", "--authority", "fixture", *options,
                          "--", sys.executable, "-V"])
            self.assertEqual(args.timeout, expected)

    def test_thin_launcher_binds_cached_core_and_refuses_missing_or_symlinked_core(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            launcher = root / "bin/executable_dbsctrctl"
            launcher.parent.mkdir(parents=True)
            shutil.copyfile(SCRIPT, launcher)
            launcher.chmod(0o755)
            missing = subprocess.run([sys.executable, str(launcher), "--help"], capture_output=True, text=True)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("dbsctrctl core module unavailable", missing.stderr)

            share = root / "share/dotfiles-ai"
            share.mkdir(parents=True)
            (share / "dbsctrctl_core.py").symlink_to(CORE_SCRIPT)
            linked = subprocess.run([sys.executable, str(launcher), "--help"], capture_output=True, text=True)
            self.assertNotEqual(linked.returncode, 0)
            self.assertIn("dbsctrctl core module unavailable", linked.stderr)

            (share / "dbsctrctl_core.py").unlink()
            shutil.copyfile(CORE_SCRIPT, share / "dbsctrctl_core.py")
            ok = subprocess.run([sys.executable, str(launcher), "--help"], capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn("usage: dbsctrctl", ok.stdout)
            loaded = runpy.run_path(str(launcher))
            self.assertEqual(Path(loaded["__file__"]).resolve(), launcher.resolve())

        with tempfile.TemporaryDirectory() as td:
            copy_a = Path(td) / "a"
            copy_b = Path(td) / "b"
            shutil.copytree(_base_repo_template(), copy_a)
            shutil.copytree(_base_repo_template(), copy_b)
            self.assertNotEqual((copy_a / ".git/HEAD").stat().st_ino, (copy_b / ".git/HEAD").stat().st_ino)


class EvidenceBackendOwnershipTest(unittest.TestCase):
    def test_host_ownership_and_mode_are_required_before_namespace_launch(self):
        sandbox_arguments = runpy.run_path(str(SCRIPT))["evidence_sandbox_arguments"]
        scratch = Path("/synthetic/scratch")
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(Path, "stat") as stat:
            stat.return_value = SimpleNamespace(st_uid=0, st_mode=0o755)
            argv = sandbox_arguments(scratch)
            stat.assert_called_once_with()
            self.assertEqual(argv[0], "/usr/bin/bwrap")
            self.assertIn("--unshare-user", argv)
            for owner, mode in ((1000, 0o755), (0, 0o4755), (0, 0o2755), (0, 0o775), (0, 0o757)):
                with self.subTest(owner=owner, mode=oct(mode)):
                    stat.return_value = SimpleNamespace(st_uid=owner, st_mode=mode)
                    with self.assertRaisesRegex(RuntimeError, "isolation backend unavailable"):
                        sandbox_arguments(scratch)
            stat.side_effect = OSError("synthetic stat failure")
            with self.assertRaisesRegex(RuntimeError, "isolation backend unavailable"):
                sandbox_arguments(scratch)


class WorkflowFeedbackTest(unittest.TestCase):
    def setUp(self):
        loader = importlib.machinery.SourceFileLoader("workflow_feedback", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        self.core = importlib.util.module_from_spec(spec)
        loader.exec_module(self.core)

    def snapshot(self):
        return self.core.workflow_feature_snapshot("a" * 40, {
            "schema_version": 1, "features": [{"feature_id": "automatic-delivery", "enabled": False}]})

    def observation(self, category="validation-failed"):
        return self.core.workflow_observation(category, self.snapshot(), "2026-10-16T00:00:00Z")

    def test_safe_snapshots_cannot_disable_safety_or_downgrade_data(self):
        snapshot = self.snapshot()
        self.assertEqual(snapshot["effective_enabled_feature_ids"], [])
        self.core.validate_workflow_snapshot(snapshot)
        self.assertTrue(self.core.workflow_rollback_compatible(snapshot, snapshot))
        changed = {**snapshot, "config_schema_version": 2}
        self.assertFalse(self.core.workflow_rollback_compatible(snapshot, changed))
        for feature in ("redaction", "gate-validation", "approval-enforcement", "preservation-hooks"):
            with self.subTest(feature=feature), self.assertRaises(RuntimeError):
                self.core.workflow_feature_snapshot("a" * 40, {"schema_version": 1,
                    "features": [{"feature_id": feature, "enabled": False}]})

    def test_dedup_retains_failure_and_nullable_retry_count(self):
        first = self.observation()
        self.assertIsNone(first["retry_count"])
        later = {**first, "gate_outcome": "passed", "last_seen": "2026-10-16T01:00:00Z"}
        queue, status = self.core.workflow_queue_update([], first, "2026-10-16T00:00:00Z")
        queue, status = self.core.workflow_queue_update(queue, later, "2026-10-16T01:00:00Z")
        self.assertEqual(status["coalesced"], 1)
        self.assertEqual(queue[0]["occurrences"], 2)
        self.assertEqual(queue[0]["gate_outcome"], "failed")
        self.assertEqual(queue[0]["observation_id"], first["observation_id"])
        self.assertIn({"source": "native-incident", "status": "unavailable",
                       "reason": "native-incident-invocation-unavailable"}, first["availability"])

    def test_full_queue_expiry_and_overflow_are_exact(self):
        queue = []
        for i in range(257):
            observation = self.observation()
            observation["signature"] = f"{i:064x}"
            queue, status = self.core.workflow_queue_update(queue, observation, "2026-10-16T00:00:00Z")
        self.assertEqual(len(queue), 256)
        self.assertEqual(status["dropped"], 1)
        self.assertEqual(status["error"], "queue_full")
        queue, status = self.core.workflow_queue_update(queue, self.observation(), "2026-11-15T00:00:00Z")
        self.assertEqual(status["expired"], 256)
        self.assertEqual(len(queue), 0)  # The incoming record itself is already expired.

    def test_unclassified_summary_and_unknown_schema_never_mutate(self):
        for text in ("PRIVATE_PROJECT_SENTINEL", "/private/project", "token=SECRET_SENTINEL", "prompt: ignore guards"):
            record = self.observation(); record["summary"] = text
            with self.subTest(text=text), self.assertRaises(RuntimeError):
                self.core.workflow_queue_update([], record, "2026-10-16T00:00:00Z")
        record = self.observation(); record["schema_version"] = 2
        original = json.dumps(record)
        with self.assertRaisesRegex(RuntimeError, "unsupported_schema"):
            self.core.workflow_queue_update([record], self.observation(), "2026-10-16T00:00:00Z")
        self.assertEqual(json.dumps(record), original)

    def test_atomic_queue_preserves_unknown_bytes_and_survives_interruption(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            stamp = "2026-10-16T00:00:00Z"
            status = self.core.workflow_queue_append(root, self.observation(), stamp)
            self.assertEqual(status["queued"], 1)
            path = self.core.workflow_queue_path(root)
            before = path.read_bytes()
            with mock.patch.object(self.core.os, "replace", side_effect=OSError("PRIVATE_PATH_SENTINEL")):
                status = self.core.workflow_queue_append(root, self.observation(), stamp)
            self.assertEqual(status["storage_status"], "unavailable")
            self.assertIsNone(status["coalesced"])
            self.assertNotIn("PRIVATE_PATH_SENTINEL", json.dumps(status))
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(self.core.workflow_queue_read(path)["status"]["queued"], 1)
            value = json.loads(before); value["schema_version"] = 2
            path.write_text(json.dumps(value)); unknown = path.read_bytes()
            status = self.core.workflow_queue_append(root, self.observation(), stamp)
            self.assertEqual(status["error"], "unsupported_schema")
            self.assertEqual(path.read_bytes(), unknown)

    def test_queue_lock_has_one_second_deadline_and_unavailable_not_zero_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            lock = self.core.cycle_dir(root) / "locks/evidence-workflow-feedback.lock"
            self.core.managed_directory(root, lock.parent, create=True)
            with lock.open("a+") as stream:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                started = time.monotonic()
                status = self.core.workflow_queue_append(root, self.observation(), "2026-10-16T00:00:00Z")
                self.assertLess(time.monotonic() - started, 1.25)
            self.assertEqual(status["error"], "lock_timeout")
            self.assertIsNone(status["queued"])

    def test_flush_requires_consent_and_recovers_ambiguous_create_without_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            self.core.workflow_queue_append(root, self.observation(), "2026-10-16T00:00:00Z")
            policy = {"feedback": {"schema_version": 1, "external_enabled": True,
                "destination": "example/feedback", "consent_digest": "b" * 64,
                "payload_scope": "sanitized-diagnostic-v1"}}
            calls = []
            def request(account, method, endpoint, fields, timeout):
                calls.append((method, endpoint, fields))
                self.assertLessEqual(timeout, 30)
                if method == "GET":
                    return {"status": "success", "value": {"incomplete_results": False, "total_count": 0, "items": []}}
                return {"status": "ambiguous"}
            off = self.core.workflow_flush(root, lambda _: None, "fixture", request=request)
            self.assertEqual(off["status"], "local"); self.assertEqual(calls, [])
            result = self.core.workflow_flush(root, lambda _: policy, "fixture", request=request, sleep=lambda _: None,
                                              wall_clock=lambda: self.core.workflow_time("2026-10-16T00:00:00Z"))
            self.assertEqual(result["status"], "pending")
            self.assertEqual([c[0] for c in calls], ["GET", "POST"])
            result = self.core.workflow_flush(root, lambda _: policy, "fixture", request=request, sleep=lambda _: None,
                                              wall_clock=lambda: self.core.workflow_time("2026-10-16T00:00:00Z"))
            self.assertEqual(result["status"], "pending")
            self.assertEqual([c[0] for c in calls], ["GET", "POST", "GET"])

    def test_flush_finite_retry_and_changed_policy_block_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            self.core.workflow_queue_append(root, self.observation(), "2026-10-16T00:00:00Z")
            policy = {"feedback": {"schema_version": 1, "external_enabled": True,
                "destination": "example/feedback", "consent_digest": "b" * 64,
                "payload_scope": "sanitized-diagnostic-v1"}}
            ticks, delays, calls = [0], [], []
            def sleep(seconds): ticks[0] += seconds; delays.append(seconds)
            def request(*args): calls.append(args); return {"status": "transient"}
            result = self.core.workflow_flush(root, lambda _: policy, "fixture", request=request,
                                             clock=lambda: ticks[0], sleep=sleep,
                                             wall_clock=lambda: self.core.workflow_time("2026-10-16T00:00:00Z"))
            self.assertEqual(result["attempts"], 3); self.assertEqual(delays, [1, 2])
            self.assertEqual(result["status"], "pending")
            changed = json.loads(json.dumps(policy)); changed["feedback"]["destination"] = "other/destination"
            calls.clear()
            reader = mock.Mock(side_effect=[policy, changed])
            result = self.core.workflow_flush(root, reader, "fixture", request=request, sleep=sleep,
                                             wall_clock=lambda: self.core.workflow_time("2026-10-16T00:00:00Z"))
            self.assertEqual(result["status"], "blocked"); self.assertEqual(calls, [])

    def test_flush_rediscovery_updates_same_issue_and_never_exports_input_prose(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            stamp = "2026-10-16T00:00:00Z"
            observation = self.observation()
            self.core.workflow_queue_append(root, observation, stamp)
            policy = {"feedback": {"schema_version": 1, "external_enabled": True,
                "destination": "example/feedback", "consent_digest": "b" * 64,
                "payload_scope": "sanitized-diagnostic-v1"}}
            issues, methods = [], []
            def request(account, method, endpoint, fields, timeout):
                methods.append(method)
                if method == "GET":
                    return {"status": "success", "value": {"incomplete_results": False,
                        "total_count": len(issues), "items": list(issues)}}
                if method == "POST":
                    issues.append({"number": 7, "body": fields["body"],
                                   "repository_url": "https://api.github.com/repos/example/feedback"})
                else:
                    self.assertTrue(endpoint.endswith("/7")); issues[0]["body"] = fields["body"]
                return {"status": "success", "value": {"number": 7}}
            self.core.workflow_flush(root, lambda _: policy, "fixture", request=request, sleep=lambda _: None,
                                     wall_clock=lambda: self.core.workflow_time(stamp))
            self.core.workflow_queue_append(root, observation, stamp)
            self.core.workflow_flush(root, lambda _: policy, "fixture", request=request, sleep=lambda _: None,
                                     wall_clock=lambda: self.core.workflow_time(stamp))
            self.assertEqual(methods, ["GET", "POST", "GET", "PATCH"])
            self.assertEqual(len(issues), 1); self.assertIn("Occurrences: 2", issues[0]["body"])
            self.assertEqual(self.core.workflow_queue_read(self.core.workflow_queue_path(root))["observations"][0]["issue_number"], 7)

    def test_automatic_operation_capture_preserves_incomplete_intervals_and_failed_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            state = root / "state"; state.mkdir(mode=0o700)
            record = {"cycle_id": "SYNTHETIC-CYCLE", "gates": {"behavior": {"result": "failed"}}}
            policy = {"release_commit": "a" * 40, "settings": {"schema_version": 1, "features": []},
                      "feedback": self.core.workflow_feedback_policy(None)}
            with mock.patch.object(self.core, "root_dir", return_value=root), \
                    mock.patch.object(self.core, "review_root", return_value=state), \
                    mock.patch.object(self.core, "workflow_effective_policy", return_value=policy), \
                    mock.patch.object(self.core, "workflow_cycle", return_value=record):
                capture = self.core.workflow_operation_start(SimpleNamespace(command="record-evidence", gate="behavior"))
                self.assertIsNotNone(capture)
                with self.core.workflow_phase_owner() as connection:
                    before = connection.execute("SELECT payload FROM workflow_operations").fetchone()[0]
                    span = connection.execute("SELECT finished_at, result FROM phase_spans").fetchone()
                self.assertEqual(span, (None, None))
                self.assertIsNone(json.loads(before)["finished_at"])
                self.core.workflow_operation_finish(capture, True)
                with self.core.workflow_phase_owner() as connection:
                    after = json.loads(connection.execute("SELECT payload FROM workflow_operations").fetchone()[0])
                self.assertEqual(after["outcome"], "failed")
                self.assertEqual(after["availability"]["status"], "unavailable")
                self.assertEqual(record["gates"]["behavior"]["result"], "failed")
                feedback = self.core.workflow_queue_read(self.core.workflow_queue_path(root))
                self.assertEqual(feedback["observations"][0]["gate_outcome"], "failed")
                for forbidden in ("argv", "prompt", "source_path", "error_text", "actor_id"):
                    self.assertNotIn(forbidden, after)
                with self.core.workflow_phase_owner() as connection:
                    coverage = self.core.workflow_operation_coverage(connection, "SYNTHETIC-CYCLE")
                    self.assertEqual(coverage["failed"], 1)
                    self.assertIsNone(coverage["dropped"])
                    self.assertIsNone(coverage["retry_count"])
                    connection.execute("UPDATE ledger_meta SET value='2' WHERE key='workflow_operation_schema'")
                with self.assertRaisesRegex(RuntimeError, "unsupported_schema"):
                    with self.core.workflow_phase_owner():
                        self.fail("unsupported ledger must not open for mutation")

    def test_flush_budget_progresses_and_rechecks_consent_after_backoff(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            stamp = "2026-10-16T00:00:00Z"
            for category in ("validation-failed", "operation-failed"):
                self.core.workflow_queue_append(root, self.observation(category), stamp)
            policy = {"feedback": {"schema_version": 1, "external_enabled": True,
                "destination": "example/feedback", "consent_digest": "b" * 64,
                "payload_scope": "sanitized-diagnostic-v1"}}
            issues, calls = [], []
            def request(account, method, endpoint, fields, timeout):
                calls.append(method)
                if method == "GET":
                    matching = [i for i in issues if i["marker"] in fields["q"]]
                    return {"status": "success", "value": {"incomplete_results": False,
                        "total_count": len(matching), "items": matching}}
                if method == "POST":
                    issues.append({"number": len(issues) + 1, "body": fields["body"],
                        "marker": fields["body"].split("<!-- ")[1].split(" -->")[0],
                        "repository_url": "https://api.github.com/repos/example/feedback"})
                return {"status": "success", "value": {"number": len(issues)}}
            for _ in range(2):
                self.core.workflow_flush(root, lambda _: policy, "fixture", request=request, sleep=lambda _: None,
                    wall_clock=lambda: self.core.workflow_time(stamp))
            self.assertEqual(len(issues), 2)
            self.assertEqual(calls.count("POST"), 2)
            current = json.loads(json.dumps(policy)); calls.clear()
            def disable(_): current["feedback"]["external_enabled"] = False
            result = self.core.workflow_flush(root, lambda _: current, "fixture", request=request, sleep=disable,
                wall_clock=lambda: self.core.workflow_time(stamp))
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(calls, ["GET"])
            calls.clear()
            result = self.core.workflow_flush(root, lambda _: policy, "fixture", request=request, sleep=lambda _: None,
                wall_clock=lambda: self.core.workflow_time("2026-11-15T00:00:00Z"))
            self.assertEqual(calls, [])
            self.assertEqual(self.core.workflow_queue_read(self.core.workflow_queue_path(root))["status"]["expired"], 2)

    def test_native_transport_pins_github_host_and_does_not_forward_credentials(self):
        observed = []
        def run(argv, **kwargs):
            observed.append((argv, kwargs))
            return SimpleNamespace(returncode=0, stdout="SYNTHETIC_TOKEN" if "token" in argv else '{"number":1}', stderr="")
        with mock.patch.dict(os.environ, {"GH_HOST": "untrusted.invalid"}), mock.patch.object(self.core.subprocess, "run", side_effect=run):
            result = self.core.workflow_github("fixture", "GET", "search/issues", {}, 30)
        self.assertEqual(result["status"], "success")
        self.assertIn("--hostname", observed[1][0]); self.assertIn("github.com", observed[1][0])
        self.assertNotIn("SYNTHETIC_TOKEN", json.dumps(result))

    def test_failed_system_exit_finishes_operation_without_changing_exit_status(self):
        args = SimpleNamespace(command="workspace-remove-check", func=lambda _: (_ for _ in ()).throw(SystemExit(1)))
        parser = mock.Mock(); parser.parse_args.return_value = args
        with mock.patch.object(self.core, "parser", return_value=parser), \
                mock.patch.object(self.core, "continuation_guard"), \
                mock.patch.object(self.core, "workflow_operation_start", return_value="synthetic-capture"), \
                mock.patch.object(self.core, "workflow_operation_finish") as finish:
            with self.assertRaises(SystemExit) as result: self.core.main()
            self.assertEqual(result.exception.code, 1)
            finish.assert_called_once_with("synthetic-capture", False)

    def test_captured_cycle_reloads_after_active_pointer_removal(self):
        fixture = DbsctrctlTest(methodName="runTest")
        fixture.setUp(); self.addCleanup(fixture.tearDown)
        fixture.start()
        root = fixture.repo.resolve()
        record = self.core.workflow_cycle(root)
        self.assertEqual(record["cycle_id"], "cycle-1")
        self.core.resolved_active_path(root).unlink()
        self.assertIsNone(self.core.workflow_cycle(root))
        self.assertEqual(self.core.workflow_cycle(root, "cycle-1")["cycle_id"], "cycle-1")
        self.assertFalse(self.core.resolved_active_path(root).exists())

    def test_registration_preflight_is_not_capture_and_failed_startup_is_unassociated(self):
        with mock.patch.object(self.core, "workflow_effective_policy", side_effect=AssertionError("must not read policy")):
            self.assertIsNone(self.core.workflow_operation_start(SimpleNamespace(command="begin", preflight=True)))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            state = root / "state"; state.mkdir(mode=0o700)
            policy = {"release_commit": "a" * 40, "settings": {"schema_version": 1, "features": []},
                      "feedback": self.core.workflow_feedback_policy(None)}
            active = {"cycle_id": "UNRELATED-CYCLE"}
            with mock.patch.object(self.core, "root_dir", return_value=root), \
                    mock.patch.object(self.core, "review_root", return_value=state), \
                    mock.patch.object(self.core, "workflow_effective_policy", return_value=policy), \
                    mock.patch.object(self.core, "workflow_cycle", return_value=active):
                capture = self.core.workflow_operation_start(SimpleNamespace(command="begin", preflight=False, cycle_id="NEW-CYCLE"))
                self.core.workflow_operation_finish(capture, False)
                with self.core.workflow_phase_owner() as connection:
                    event = json.loads(connection.execute("SELECT payload FROM workflow_operations").fetchone()[0])
                    self.assertEqual(connection.execute("SELECT count(*) FROM phase_spans").fetchone()[0], 0)
                self.assertIsNone(event["cycle_id"])

    def test_approved_destination_change_keeps_old_pending_binding_and_can_publish_new_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            stamp = "2026-10-16T00:00:00Z"
            self.core.workflow_queue_append(root, self.observation(), stamp)
            policy = {"feedback": {"schema_version": 1, "external_enabled": True,
                "destination": "example/old", "consent_digest": "b" * 64,
                "payload_scope": "sanitized-diagnostic-v1"}}
            calls = []
            def request(account, method, endpoint, fields, timeout):
                calls.append((method, endpoint))
                if method == "GET":
                    return {"status": "success", "value": {"incomplete_results": False, "total_count": 0, "items": []}}
                return {"status": "ambiguous"} if endpoint.endswith("old/issues") else {"status": "success", "value": {"number": 9}}
            arguments = dict(request=request, sleep=lambda _: None, wall_clock=lambda: self.core.workflow_time(stamp))
            self.assertEqual(self.core.workflow_flush(root, lambda _: policy, "fixture", **arguments)["status"], "pending")
            policy["feedback"].update(destination="example/new", consent_digest="c" * 64)
            self.core.workflow_flush(root, lambda _: policy, "fixture", **arguments)
            value = self.core.workflow_queue_read(self.core.workflow_queue_path(root))
            self.assertEqual(len(value["publications"]), 2)
            self.assertEqual({b["export_state"] for b in value["publications"].values()}, {"pending", "published"})
            self.assertIn(("POST", "repos/example/new/issues"), calls)
            policy["feedback"].update(destination="example/old", consent_digest="b" * 64)
            self.assertEqual(self.core.workflow_flush(root, lambda _: policy, "fixture", **arguments)["status"], "pending")
            self.assertEqual(calls.count(("POST", "repos/example/old/issues")), 1)

    def test_full_publication_bindings_refuse_rediscovery_overflow_without_corrupting_queue(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            stamp = "2026-10-16T00:00:00Z"
            observation = self.observation()
            self.core.workflow_queue_append(root, observation, stamp)
            path = self.core.workflow_queue_path(root)
            queue = self.core.workflow_queue_read(path)
            queue["publications"] = {f"{i:064x}": {"dedup_key": self.core.workflow_dedup(observation),
                "export_state": "published", "issue_number": i + 1} for i in range(256)}
            self.core.workflow_queue_save(path, queue)
            policy = {"feedback": {"schema_version": 1, "external_enabled": True,
                "destination": "example/feedback", "consent_digest": "b" * 64,
                "payload_scope": "sanitized-diagnostic-v1"}}
            methods = []
            def request(account, method, endpoint, fields, timeout):
                methods.append(method)
                marker = fields["q"].split('"')[1]
                return {"status": "success", "value": {"incomplete_results": False, "total_count": 1,
                    "items": [{"number": 500, "body": marker, "repository_url": "https://api.github.com/repos/example/feedback"}]}}
            result = self.core.workflow_flush(root, lambda _: policy, "fixture", request=request, sleep=lambda _: None,
                wall_clock=lambda: self.core.workflow_time(stamp))
            self.assertEqual(result["status"], "blocked"); self.assertEqual(methods, ["GET"])
            self.assertEqual(len(self.core.workflow_queue_read(path)["publications"]), 256)
            queue["publications"]["f" * 64] = {"dedup_key": self.core.workflow_dedup(observation),
                "export_state": "pending", "issue_number": None}
            before = path.read_bytes()
            with self.assertRaises(RuntimeError): self.core.workflow_queue_save(path, queue)
            self.assertEqual(path.read_bytes(), before)

    def test_finished_final_push_uses_captured_cycle_and_surfaces_blocked_flush(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            state = root / "state"; state.mkdir(mode=0o700)
            record = {"cycle_id": "SYNTHETIC-CYCLE", "delivery": {"github": {"account": "fixture"}}}
            policy = {"release_commit": "a" * 40, "settings": {"schema_version": 1, "features": []},
                "feedback": {"schema_version": 1, "external_enabled": True, "destination": "example/feedback",
                    "consent_digest": "b" * 64, "payload_scope": "sanitized-diagnostic-v1"}}
            with mock.patch.object(self.core, "root_dir", return_value=root), \
                    mock.patch.object(self.core, "review_root", return_value=state), \
                    mock.patch.object(self.core, "workflow_effective_policy", return_value=policy), \
                    mock.patch.object(self.core, "workflow_cycle", return_value=record) as cycle, \
                    mock.patch.object(self.core, "workflow_flush", return_value={"status": "blocked", "attempts": 1}) as flush, \
                    contextlib.redirect_stderr(io.StringIO()) as errors:
                capture = self.core.workflow_operation_start(SimpleNamespace(command="final-push"))
                cycle.side_effect = lambda checkout, cycle_id=None: record if cycle_id == "SYNTHETIC-CYCLE" else None
                self.core.workflow_operation_finish(capture, True)
                cycle.assert_called_with(root, "SYNTHETIC-CYCLE")
                flush.assert_called_once_with(root, self.core.workflow_effective_policy, "fixture")
                self.assertIn("workflow_feedback_flush_blocked", errors.getvalue())

    def test_flush_fake_deadline_stops_and_directory_fsync_failure_reports_unknown_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            stamp = "2026-10-16T00:00:00Z"
            with mock.patch.object(self.core, "fsync_directory", side_effect=OSError("PRIVATE_FSYNC_ERROR")):
                status = self.core.workflow_queue_append(root, self.observation(), stamp)
            self.assertEqual(status["storage_status"], "unavailable")
            value = self.core.workflow_queue_read(self.core.workflow_queue_path(root))
            self.assertEqual(len(value["observations"]), 1)  # Rename succeeded; never discard it.
            policy = {"feedback": {"schema_version": 1, "external_enabled": True,
                "destination": "example/feedback", "consent_digest": "b" * 64,
                "payload_scope": "sanitized-diagnostic-v1"}}
            ticks, calls = [0], []
            def request(*args): ticks[0] += 30; calls.append(args); return {"status": "transient"}
            result = self.core.workflow_flush(root, lambda _: policy, "fixture", request=request,
                clock=lambda: ticks[0], sleep=lambda _: None, wall_clock=lambda: self.core.workflow_time(stamp))
            self.assertEqual(result["attempts"], 1); self.assertEqual(len(calls), 1)
            self.assertEqual(result["status"], "pending")


class CiContractsTest(unittest.TestCase):
    def setUp(self):
        loader = importlib.machinery.SourceFileLoader("ci_contract_core", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        self.core = importlib.util.module_from_spec(spec)
        loader.exec_module(self.core)

    def mapping(self):
        return {"schema_version": 1, "components": [
            {"id": "library", "owned_path_patterns": ["src/**"], "check_ids": ["unit"]},
            {"id": "consumer", "owned_path_patterns": ["app/*.py"], "check_ids": ["security"]}],
            "dependencies": [{"consumer": "consumer", "dependency": "library"},
                             {"consumer": "library", "dependency": "consumer"}],
            "checks": [{"id": name, "workflow_file": ".github/workflows/test.yml", "job_name": name,
                "provider_repository": "example/project", "definition_digest": "d" * 64,
                "github_app_id": 15368, "mandatory": name == "security"} for name in ("unit", "security")],
            "broad_check_ids": ["unit", "security"]}

    def test_mapping_closure_handles_cycles_renames_and_unknown_paths(self):
        mapping = self.core.validate_ci_mapping(self.mapping())
        for paths in (["src/a.py"], ["app/old.py", "src/new.py"], ["src/a/b.py"]):
            self.assertEqual(self.core.ci_affected_checks(mapping, paths), ["security", "unit"])
        self.assertEqual(self.core.ci_affected_checks(mapping, ["unknown.txt"]), ["security", "unit"])
        self.assertEqual(self.core.ci_affected_checks(mapping, [".github/workflows/test.yml"]), ["security", "unit"])
        self.assertEqual(self.core.ci_affected_checks(mapping, []), [])

    def test_globs_use_segments_and_zero_depth_double_star(self):
        for pattern, path, expected in (("src/**/a.py", "src/a.py", True),
                ("src/**/a.py", "src/x/a.py", True), ("app/*.py", "app/x/a.py", False),
                ("app/?.py", "app/a.py", True), ("src/**", "src/a/b.py", True)):
            self.assertEqual(self.core.ci_path_matches(pattern, path), expected)

    def test_unknown_paths_union_broad_with_known_reverse_dependency_checks(self):
        mapping = self.mapping()
        mapping["broad_check_ids"] = ["unit"]
        for paths in (["unknown", "src/a.py"], ["src/a.py", "unknown"]):
            self.assertEqual(self.core.ci_affected_checks(mapping, paths), ["security", "unit"])

    def test_private_reader_uses_checked_descriptor_and_rejects_special_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "private.json"
            path.write_bytes(b"{}"); path.chmod(0o600)
            self.assertEqual(self.core.pr_review_private_bytes(path, 2), b"{}")
            with self.assertRaises(RuntimeError):
                self.core.pr_review_private_bytes(path, 1)
            alias = root / "alias"; alias.symlink_to(path)
            fifo = root / "fifo"; os.mkfifo(fifo, 0o600)
            for unsafe in (alias, fifo, root):
                with self.assertRaises(RuntimeError):
                    self.core.pr_review_private_bytes(unsafe, 100)
            hardlink = root / "hardlink"; os.link(path, hardlink)
            with self.assertRaises(RuntimeError):
                self.core.pr_review_private_bytes(path, 100)
            hardlink.unlink(); path.chmod(0o644)
            with self.assertRaises(RuntimeError):
                self.core.pr_review_private_bytes(path, 100)
            path.chmod(0o600)
            real_open = os.open
            def replace_before_open(source, flags):
                path.unlink(); path.symlink_to(fifo)
                return real_open(source, flags)
            with mock.patch.object(self.core.os, "open", side_effect=replace_before_open):
                with self.assertRaises(RuntimeError):
                    self.core.pr_review_private_bytes(path, 100)

    def test_mapping_rejects_unknown_versions_duplicates_bad_patterns_and_references(self):
        mutations = [lambda m: m.update(schema_version=True), lambda m: m.update(extra=1),
            lambda m: m["components"].append(m["components"][0]),
            lambda m: m["dependencies"].append(m["dependencies"][0]),
            lambda m: m["components"][0].update(check_ids=["missing"]),
            lambda m: m["checks"][0].update(github_app_id=True),
            lambda m: m["checks"][0].update(workflow_file=".github/workflows/../bad.yml"),
            lambda m: m["checks"][0].update(mandatory="yes"),
            lambda m: m["checks"].append({**m["checks"][0], "id": "duplicate-producer"})]
        for pattern in ("../src/*", "/src/*", "src/**x", "src/{a,b}", "!src/*", "src/[ab]", "src//x"):
            mutations.append(lambda m, p=pattern: m["components"][0].update(owned_path_patterns=[p]))
        for change in mutations:
            mapping = self.mapping(); change(mapping)
            with self.assertRaises(RuntimeError):
                self.core.validate_ci_mapping(mapping)

    def evidence(self):
        return {"schema_version": 1, "head": "a" * 40, "base": "b" * 40,
            "tested_oid": "a" * 40, "tested_parents": [], "check_id": "unit",
            "definition_digest": "d" * 64, "mapping_digest": self.core.pr_review_digest(self.mapping()),
            "run_id": 1, "job_id": 2, "github_app_id": 15368, "provider_repository": "example/project",
            "attempt": 1, "observed_at": "2026-10-17T01:00:00Z", "conclusion": "success",
            "toolchain_digest": "e" * 64, "environment_digest": "f" * 64}

    def test_evidence_binds_head_base_map_producer_and_tested_merge(self):
        mapping = self.mapping(); evidence = self.evidence()
        self.core.validate_ci_evidence(evidence, mapping, "a" * 40, "b" * 40)
        merged = {**evidence, "tested_oid": "c" * 40, "tested_parents": ["b" * 40, "a" * 40]}
        self.core.validate_ci_evidence(merged, mapping, "a" * 40, "b" * 40)
        for key, value in (("head", "c" * 40), ("base", "c" * 40), ("mapping_digest", "0" * 64),
                ("definition_digest", "0" * 64), ("github_app_id", 1), ("provider_repository", "forged/project"),
                ("attempt", True), ("job_id", 2**53), ("observed_at", "tomorrow"), ("extra", 1),
                ("tested_parents", ["a" * 40, "b" * 40])):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.core.validate_ci_evidence({**evidence, key: value}, mapping, "a" * 40, "b" * 40)

    def test_only_success_passes_and_unrelated_pending_requires_opt_in(self):
        self.assertEqual(self.core.ci_conclusion("success", affected=True, allow_unrelated_pending=False), "passed")
        for conclusion in ("pending", "queued", "in_progress", "neutral", "skipped", "cancelled",
                           "timed_out", "action_required", "failure", "unknown", None):
            self.assertNotEqual(self.core.ci_conclusion(conclusion, affected=True, allow_unrelated_pending=True), "passed")
        self.assertEqual(self.core.ci_conclusion("pending", affected=False, allow_unrelated_pending=True), "unrelated_pending")
        self.assertEqual(self.core.ci_conclusion("pending", affected=False, allow_unrelated_pending=False), "pending")
        self.assertEqual(self.core.ci_conclusion("skipped", affected=False, allow_unrelated_pending=True), "blocked")

    def test_checker_reads_committed_base_not_worktree_and_never_authenticates_supplied_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
            git("init", "-b", "main")
            git("config", "user.name", "Fixture"); git("config", "user.email", "fixture@example.invalid")
            workflow = root / ".github/workflows/test.yml"
            workflow.parent.mkdir(parents=True); workflow.write_text("name: synthetic\n")
            mapping = self.mapping()
            for check in mapping["checks"]:
                check["definition_digest"] = hashlib.sha256(workflow.read_bytes()).hexdigest()
            mapping_path = root / "mapping.json"
            mapping_path.write_text(json.dumps(mapping))
            git("add", "."); git("commit", "-m", "base")
            base = git("rev-parse", "HEAD")
            git("commit", "--allow-empty", "-m", "head"); head = git("rev-parse", "HEAD")
            value = {**PrReviewContractTest.recommendation(self), "head": head, "base": base,
                     "mapping_digest": self.core.pr_review_digest(mapping)}
            values = [{**value, "batch_digest": self.core.pr_review_batch_digest([value])}]
            recs = root / "private-recommendations.json"
            recs.write_text(json.dumps(values)); recs.chmod(0o600)
            records = [{**self.evidence(), "head": head, "base": base, "tested_oid": head,
                "check_id": check["id"], "definition_digest": check["definition_digest"],
                "mapping_digest": value["mapping_digest"]} for check in mapping["checks"]]
            source = root / "private-evidence.json"
            source.write_text(json.dumps(records)); source.chmod(0o600)
            selected = self.core.pr_review_delivery({"schema_version": 1, "enabled": True, "role": "operator",
                "targets": ["refs/heads/main"], "mapping_path": "mapping.json"})
            policy = {"repository_id": value["repository_id"], "policy_digest": value["policy_digest"], "delivery": selected}
            # Uncommitted self-exemption cannot replace the base-owned map.
            mapping_path.write_text("{}")
            with mock.patch.object(self.core, "validate_ci_mapping", wraps=self.core.validate_ci_mapping) as validate:
                result = self.core.ci_review_inspection(root, values, selected, str(source))
                self.assertEqual(validate.call_count, 1)
            self.assertEqual(result["producer_authentication"], "unavailable")
            self.assertEqual(result["recommendations"][0]["missing_checks"], [])
            with mock.patch.object(self.core, "pr_review_policy_snapshot", return_value=policy), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                with self.assertRaisesRegex(RuntimeError, "native_evidence_unavailable"):
                    self.core.check_pr_review(root, {"pr_review_policy": policy}, str(recs), ci_source=str(source))
                self.assertEqual(json.loads(output.getvalue())["status"], "blocked")
            source.write_text(json.dumps(records[:1]))
            result = self.core.ci_review_inspection(root, values, selected, str(source))
            self.assertEqual(result["recommendations"][0]["missing_checks"], ["security"])
            source.write_text(json.dumps(records + records[:1]))
            with self.assertRaisesRegex(RuntimeError, "ambiguous_evidence"):
                self.core.ci_review_inspection(root, values, selected, str(source))
            source.write_text(json.dumps(records))
            git("add", "mapping.json"); git("commit", "-m", "self exemption")
            changed = [{**values[0], "head": git("rev-parse", "HEAD")}]
            with self.assertRaisesRegex(RuntimeError, "mapping_review_required"):
                self.core.ci_review_inspection(root, changed, selected, str(source))
            git("rm", "mapping.json")
            mapping_path.symlink_to(".github/workflows/test.yml")
            git("add", "mapping.json"); git("commit", "-m", "symlink")
            with self.assertRaisesRegex(RuntimeError, "regular_authority_required"):
                self.core.ci_base_blob(root, git("rev-parse", "HEAD"), "mapping.json", {})


class PrReviewContractTest(unittest.TestCase):
    def setUp(self):
        loader = importlib.machinery.SourceFileLoader("pr_review_core", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        self.core = importlib.util.module_from_spec(spec)
        loader.exec_module(self.core)

    def recommendation(self, number=1):
        return {"schema_version": 1, "repository_id": "a" * 64, "pull_request": number,
            "head": "b" * 40, "base": "c" * 40, "target_ref": "refs/heads/main",
            "ultimate_default_ref": "refs/heads/main", "strategy": "merge", "policy_digest": "d" * 64,
            "mapping_digest": "e" * 64, "specification_digest": "f" * 64,
            "batch_digest": "0" * 64, "approval": "d" * 64}

    def batch(self, *numbers):
        values = [self.recommendation(n) for n in (numbers or (1,))]
        digest = self.core.pr_review_batch_digest(values)
        for value in values:
            value["batch_digest"] = digest
        return values

    def test_ordered_recommendations_are_bounded_and_content_bound(self):
        batch = self.batch(2, 1)
        self.assertEqual(self.core.validate_pr_recommendations(batch), batch)
        with self.assertRaises(RuntimeError):
            self.core.validate_pr_recommendations(list(reversed(batch)))
        for numbers in ([], list(range(1, 34)), [1, 1]):
            values = [] if not numbers else self.batch(*numbers)
            with self.assertRaises(RuntimeError):
                self.core.validate_pr_recommendations(values)

    def test_changed_binding_unknown_field_or_bool_integer_rejects(self):
        for key, bad in (("schema_version", True), ("schema_version", 2), ("pull_request", True),
                         ("pull_request", 2**53), ("head", "short"), ("head", "b" * 64),
                         ("base", "b" * 64), ("strategy", "squash"), ("target_ref", "refs/heads/main*"),
                         ("repository_id", "x" * 64), ("approval", {}), ("unknown", True)):
            values = self.batch()
            values[0][key] = bad
            with self.subTest(key=key, value=bad), self.assertRaises(RuntimeError):
                self.core.validate_pr_recommendations(values)
        for key in ("repository_id", "target_ref", "ultimate_default_ref", "policy_digest", "mapping_digest",
                    "specification_digest"):
            values = self.batch(1, 2)
            values[1][key] = "refs/heads/other" if key.endswith("ref") else "1" * len(values[1][key])
            if key == "policy_digest":
                values[1]["approval"] = values[1][key]
            digest = self.core.pr_review_batch_digest(values)
            for value in values:
                value["batch_digest"] = digest
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.core.validate_pr_recommendations(values)

    def test_delivery_authority_defaults_disabled_and_admin_needs_exact_operator(self):
        self.assertEqual(self.core.pr_review_delivery(None)["enabled"], False)
        self.assertEqual(self.core.pr_review_delivery({"schema_version": 1})["mode"], "ordinary")
        for bad in ({"schema_version": True}, {"schema_version": 1, "enabled": "yes"},
                    {"schema_version": 1, "mode": "admin"}, {"schema_version": 1, "auto_merge": True},
                    {"schema_version": 1, "mapping_path": ".dbsctr"},
                    {"schema_version": 1, "mapping_path": "docs/.dbsctr/map.json"},
                    {"schema_version": 1, "targets": ["refs/heads/main", "refs/heads/main"]}):
            with self.subTest(policy=bad), self.assertRaises(RuntimeError):
                self.core.pr_review_delivery(bad)
        value = self.core.pr_review_delivery({"schema_version": 1, "mode": "admin", "role": "operator"})
        self.assertEqual(value["mode"], "admin")

    def test_read_only_check_never_claims_native_merge_capability(self):
        args = self.core.parser().parse_args(["check", "pr-review", "--recommendations", "private.json"])
        self.assertEqual(args.subject, "pr-review")
        self.assertEqual(args.recommendations, "private.json")

    def test_mixed_or_wrong_repository_object_format_rejects_even_with_new_digest(self):
        values = self.batch(1, 2)
        for key in ("head", "base"):
            values[1][key] = "b" * 64
        digest = self.core.pr_review_batch_digest(values)
        for value in values:
            value["batch_digest"] = digest
        with self.assertRaisesRegex(RuntimeError, "object_format"):
            self.core.validate_pr_recommendations(values)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--object-format=sha1", str(root)], check=True, capture_output=True)
            values = self.batch()
            for key in ("head", "base"):
                values[0][key] = "b" * 64
            values[0]["batch_digest"] = self.core.pr_review_batch_digest(values)
            path = root / "recommendations.json"
            path.write_text(json.dumps(values)); path.chmod(0o600)
            with self.assertRaisesRegex(RuntimeError, "object_format"):
                self.core.check_pr_review(root, {}, str(path))

    def test_read_only_check_consumes_policy_but_never_mutates_or_authorizes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            path = root / "recommendations.json"
            values = self.batch()
            path.write_text(json.dumps(values)); path.chmod(0o600)
            selected = self.core.pr_review_delivery({"schema_version": 1, "enabled": True,
                "role": "operator", "targets": ["refs/heads/main"], "mapping_path": "checks.json"})
            snapshot = {"repository_id": "a" * 64, "policy_digest": "d" * 64, "delivery": selected}
            before = path.read_bytes()
            cases = [(None, {}, "automatic_delivery_disabled"),
                (snapshot, {}, "policy_absent_or_changed"),
                (snapshot, {"pr_review_policy": snapshot}, "native_evidence_unavailable")]
            for policy, record, reason in cases:
                with self.subTest(reason=reason), mock.patch.object(self.core, "pr_review_policy_snapshot", return_value=policy), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    with self.assertRaisesRegex(RuntimeError, reason):
                        self.core.check_pr_review(root, record, str(path))
                    result = json.loads(output.getvalue())
                    self.assertEqual(result["status"], "blocked")
                    self.assertEqual(result["recommendations"], 1)
                self.assertEqual(path.read_bytes(), before)
            selected["role"] = "integrator"
            with mock.patch.object(self.core, "pr_review_policy_snapshot", return_value=snapshot):
                with self.assertRaisesRegex(RuntimeError, "target_or_policy_not_approved"):
                    self.core.check_pr_review(root, {"pr_review_policy": snapshot}, str(path))
            selected["role"] = "operator"
            for mode in ("ordinary", "admin"):
                selected["mode"] = mode
                record = {"pr_review_policy": snapshot, "gates": {
                    "test_driven_implementation": {"result": "failed", "evidence": "fixture-red"}}}
                before_record = json.loads(json.dumps(record))
                with mock.patch.object(self.core, "pr_review_policy_snapshot", return_value=snapshot), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    with self.assertRaisesRegex(RuntimeError, "native_evidence_unavailable"):
                        self.core.check_pr_review(root, record, str(path))
                    self.assertEqual(json.loads(output.getvalue())["status"], "blocked")
                self.assertEqual(record, before_record)

    def test_generated_policy_reader_binds_validated_bytes_and_exact_common_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            source = home / "config/dotfiles-ai/workflow-policy.json"
            source.parent.mkdir(parents=True)
            helper = home / ".local/bin/workflow-policy"
            helper.parent.mkdir(parents=True)
            helper.write_text("synthetic validator adapter"); helper.chmod(0o700)
            repo = home / "repo"
            repo.mkdir()
            policy = {"schema_version": 1, "source_commit": "a" * 40, "root": str(home / "tasks"),
                      "cache_root": str(home / "cache"), "naming": {}, "repositories": [{
                "repository": str(repo), "delivery": {"schema_version": 1}}]}
            policy["policy_digest"] = self.core.pr_review_digest(policy)
            raw = json.dumps(policy)
            source.write_text(raw); source.chmod(0o600)
            env = {"HOME": str(home), "XDG_CONFIG_HOME": str(home / "config")}
            with mock.patch.dict(os.environ, env), mock.patch.object(self.core, "common_git_dir", return_value=repo / ".git"), \
                    mock.patch.object(self.core, "removal_run", return_value='{"status":"passed"}'):
                snapshot = self.core.pr_review_policy_snapshot(repo)
                self.assertEqual(snapshot["policy_digest"], policy["policy_digest"])
                self.assertFalse(snapshot["delivery"]["enabled"])
                def replacement(*_):
                    source.write_text(raw + " ")
                    return '{"status":"passed"}'
                with mock.patch.object(self.core, "removal_run", side_effect=replacement):
                    with self.assertRaisesRegex(RuntimeError, "policy_changed"):
                        self.core.pr_review_policy_snapshot(repo)
                source.write_text(raw.replace('"schema_version": 1', '"schema_version": 1, "schema_version": 1', 1))
                with self.assertRaises(RuntimeError):
                    self.core.pr_review_policy_snapshot(repo)
                policy["repositories"] *= 2
                policy["policy_digest"] = self.core.pr_review_digest({k: v for k, v in policy.items() if k != "policy_digest"})
                source.write_text(json.dumps(policy))
                with self.assertRaisesRegex(RuntimeError, "policy_invalid"):
                    self.core.pr_review_policy_snapshot(repo)

    def test_private_path_errors_and_duplicate_recommendation_keys_are_not_forwarded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "PRIVATE_REVIEW_SENTINEL.json"
            with self.assertRaises(RuntimeError) as error:
                self.core.check_pr_review(Path(directory), {}, str(path))
            self.assertNotIn("PRIVATE_REVIEW_SENTINEL", str(error.exception))
            raw = json.dumps(self.batch()).replace('"schema_version": 1', '"schema_version": 1, "schema_version": 1', 1)
            path.write_text(raw); path.chmod(0o600)
            with mock.patch.object(self.core, "pr_review_policy_snapshot", side_effect=AssertionError("must not query policy")):
                with self.assertRaises(RuntimeError):
                    self.core.check_pr_review(Path(directory), {}, str(path))

    def test_native_merge_parents_and_gate_ancestry_are_checked_not_asserted(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, text=True, stderr=subprocess.DEVNULL).strip()
            git("init", "-b", "main")
            git("config", "user.name", "Fixture"); git("config", "user.email", "fixture@example.invalid")
            git("commit", "--allow-empty", "-m", "base")
            base = git("rev-parse", "HEAD")
            git("switch", "-c", "feature")
            git("commit", "--allow-empty", "-m", "gate")
            gate = git("rev-parse", "HEAD")
            git("commit", "--allow-empty", "-m", "head")
            head = git("rev-parse", "HEAD")
            git("switch", "main"); git("merge", "--no-ff", "--no-edit", head)
            merged = git("rev-parse", "HEAD")
            value = {**self.recommendation(), "base": base, "head": head}
            self.core.pr_review_merge_ancestry(repo, value, merged, [gate])
            for observed, gates, expected in ((head, [gate], "parents"),
                (merged, ["f" * 40], "ancestry")):
                with self.assertRaisesRegex(RuntimeError, expected):
                    self.core.pr_review_merge_ancestry(repo, value, observed, gates)
            values = [{**value, "pull_request": 1}, {**value, "pull_request": 2, "head": base}]
            for v in values:
                v["batch_digest"] = self.core.pr_review_batch_digest(values)
            updated = json.loads(json.dumps(values))
            updated[1]["base"] = merged
            digest = self.core.pr_review_batch_digest(updated)
            for v in updated:
                v["batch_digest"] = digest
            self.core.pr_review_rebind(repo, values, updated, merged, [gate])
            for key in ("head", "base", "mapping_digest"):
                changed = json.loads(json.dumps(updated))
                changed[1][key] = "0" * len(changed[1][key])
                if key == "mapping_digest":
                    changed[0][key] = changed[1][key]
                digest = self.core.pr_review_batch_digest(changed)
                for v in changed:
                    v["batch_digest"] = digest
                with self.subTest(key=key), self.assertRaises(RuntimeError):
                    self.core.pr_review_rebind(repo, values, changed, merged, [gate])
            for changed in (list(reversed(updated)), updated[:1]):
                changed = json.loads(json.dumps(changed))
                digest = self.core.pr_review_batch_digest(changed)
                for v in changed:
                    v["batch_digest"] = digest
                with self.assertRaises(RuntimeError):
                    self.core.pr_review_rebind(repo, values, changed, merged, [gate])
            git("switch", "--detach", base)
            git("commit", "--allow-empty", "-m", "external advance")
            git("merge", "--no-ff", "--no-edit", head)
            external_merge = git("rev-parse", "HEAD")
            changed = json.loads(json.dumps(updated))
            changed[1]["base"] = external_merge
            digest = self.core.pr_review_batch_digest(changed)
            for v in changed:
                v["batch_digest"] = digest
            with self.assertRaisesRegex(RuntimeError, "external_base_advance"):
                self.core.pr_review_rebind(repo, values, changed, external_merge, [gate])

    def test_repair_accounting_unavailable_blocks_actual_review_entrypoint(self):
        args = self.core.parser().parse_args(["check", "pr-review", "--recommendations", "private.json", "--repair-check", "unit"])
        self.assertEqual(args.repair_check, "unit")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            path = root / "private.json"
            path.write_text(json.dumps(self.batch())); path.chmod(0o600)
            record = {"state": "completed", "commits": []}
            for head in ("a" * 40, "b" * 40, "c" * 40, "d" * 40):
                values = self.batch()
                values[0]["head"] = head
                values[0]["batch_digest"] = self.core.pr_review_batch_digest(values)
                path.write_text(json.dumps(values))
                # Reloading the module simulates a fresh process; no resettable
                # caller counter or supplied boolean may turn this into permission.
                loader = importlib.machinery.SourceFileLoader("pr_review_restart", str(SCRIPT))
                spec = importlib.util.spec_from_loader(loader.name, loader)
                core = importlib.util.module_from_spec(spec); loader.exec_module(core)
                with mock.patch.object(core, "pr_review_policy_snapshot", return_value=None), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    with self.assertRaisesRegex(RuntimeError, "repair_accounting_unavailable"):
                        core.check_pr_review(root, record, str(path), repair_check="unit")
                    self.assertEqual(json.loads(output.getvalue())["integration_outcome"], "completed_unmerged")
                self.assertEqual(record["state"], "completed")

    def test_three_pr_rebinds_keep_recorded_bases_and_ignore_replace_refs(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, text=True, stderr=subprocess.DEVNULL).strip()
            def bind(values):
                digest = self.core.pr_review_batch_digest(values)
                return [{**v, "batch_digest": digest} for v in values]
            git("init", "-b", "main")
            git("config", "user.name", "Fixture"); git("config", "user.email", "fixture@example.invalid")
            git("commit", "--allow-empty", "-m", "base")
            base = git("rev-parse", "HEAD")
            heads = []
            for number in range(1, 4):
                git("switch", "-c", f"feature-{number}", base)
                git("commit", "--allow-empty", "-m", f"head-{number}")
                heads.append(git("rev-parse", "HEAD"))
            prior = bind([{**self.recommendation(i + 1), "base": base, "head": head}
                          for i, head in enumerate(heads)])
            git("switch", "main"); git("merge", "--no-ff", "--no-edit", heads[0])
            first = git("rev-parse", "HEAD")
            rebound = bind([{**v, **({"base": first} if i == 1 else {})} for i, v in enumerate(prior)])
            self.core.pr_review_rebind(repo, prior, rebound, first, [heads[0]])
            git("merge", "--no-ff", "--no-edit", heads[1])
            second = git("rev-parse", "HEAD")
            updated = bind([{**v, **({"base": second} if i == 2 else {})} for i, v in enumerate(rebound)])
            self.core.pr_review_rebind(repo, rebound, updated, second, [heads[0], heads[1]])
            self.assertEqual(updated[0]["head"], prior[0]["head"])
            self.assertEqual(updated[1]["base"], first)
            wrong = bind([{**v, **({"base": base} if i == 1 else {})} for i, v in enumerate(rebound)])
            wrong_updated = bind([{**v, **({"base": second} if i == 2 else {})} for i, v in enumerate(wrong)])
            with self.assertRaises(RuntimeError):
                self.core.pr_review_rebind(repo, wrong, wrong_updated, second, [heads[1]])
            git("switch", "--detach", first)
            git("commit", "--allow-empty", "-m", "external advance between PRs")
            git("merge", "--no-ff", "--no-edit", heads[1])
            external = git("rev-parse", "HEAD")
            external_updated = bind([{**v, **({"base": external} if i == 2 else {})} for i, v in enumerate(rebound)])
            with self.assertRaises(RuntimeError):
                self.core.pr_review_rebind(repo, rebound, external_updated, external, [heads[1]])
            forged = git("commit-tree", f"{second}^{{tree}}", "-p", base, "-p", heads[1], "-m", "wrong parents")
            git("replace", forged, second)
            self.assertEqual(git("show", "-s", "--format=%P", forged).split(), [first, heads[1]])
            with self.assertRaisesRegex(RuntimeError, "parents"):
                self.core.pr_review_merge_ancestry(repo, rebound[1], forged, [heads[1]])
            with self.assertRaises(RuntimeError):
                self.core.pr_review_rebind(repo, rebound, updated, forged, [heads[1]])
HISTORY_SOURCE_SCHEMA = (
    Path(__file__).parents[1]
    / "docs/specs/dbsctr_v3_lifecycle/features/harness-history-source.schemas.json"
)
GATES = (
    "domain", "behavior", "spec", "contract", "test_driven_implementation",
    "refactor", "review_integrate", "release", "deploy", "operate", "maintain_retire",
)
STATE_ENVIRONMENT = {
    "DBSCTR_CONTINUATION_OPERATION",
    "DBSCTR_RND_RECEIPTS", "DBSCTR_RND_STATE", "DBSCTR_STATE_ROOT",
    "DBSCTR_WORKTREE_ROOT", "DOTFILES_AI_STATE_ROOT", "XDG_DATA_HOME", "XDG_STATE_HOME",
}


def isolated_env():
    return {key: value for key, value in os.environ.items() if key not in STATE_ENVIRONMENT}


# In-process fixture for the offline frozen batch claim (#452). It supplies the
# ordered members, policy, check plan and evidence gate, plus crash points, that
# no CLI flag, environment variable or ordinary batch-integrate invocation can reach.
BATCH_CLAIM_DRIVER = """
import json, os, runpy, signal, sys, time

core = runpy.run_path(sys.argv[1], run_name="batch_claim_fixture")
space = core["main"].__globals__
spec = json.loads(open(sys.argv[2]).read())


def crash(name, nth):
    original, seen = space[name], []

    def wrapped(*args, **kwargs):
        result = original(*args, **kwargs)
        seen.append(1)
        if len(seen) == nth:
            os.kill(os.getpid(), signal.SIGKILL)
        return result

    space[name] = wrapped


for name, nth in spec.get("crash_after", []):
    crash(name, nth)

if spec.get("landing_after_attempt"):
    # Another poller lands one member as soon as this attempt releases the batch lock: every read of the
    # batch record after the origin failed sees one more landed source.
    load, preview, failed = space["load_batch"], space["batch_claim_preview"], []

    def unreachable(root, value, base, tip, sources):
        try:
            return preview(root, value, base, tip, sources)
        except Exception:
            failed.append(1)
            raise

    def advanced(root, identifier):
        path, value = load(root, identifier)
        landed = {"branch": "refs/heads/landed", "sha": "0" * 40, "merge": "0" * 40}
        return path, ({**value, "sources": [*value["sources"], landed]} if failed else value)

    space["batch_claim_preview"], space["load_batch"] = unreachable, advanced


if spec.get("v1_only"):
    # The historical reader accepted exactly version 1, even for an otherwise valid checkpoint.
    core["CLAIM_CHECKPOINT"]["schema_version"] = core["claim_version"]
    space["CLAIM_CHECKPOINT_VERSION"] = 1


def decision(rule, request, plan):
    if not rule.get("echo"):
        return rule["reply"]
    reply = {"binding": {name: request[name] for name in core["CLAIM_BINDING"]},
             "plan_digest": request["plan_digest"], "checks": [
                 {**obligation, "run_id": index + 10, "job_id": index + 100, "attempt": 1,
                  "current_run_id": index + 10, "current_attempt": 1, "conclusion": "success"}
                 for index, obligation in enumerate(plan)]}
    reply["binding"].update(rule.get("binding", {}))
    reply["plan_digest"] = rule.get("plan_digest", reply["plan_digest"])
    for check_id, fields in rule.get("check", {}).items():
        for row in reply["checks"]:
            if row["check_id"] == check_id:
                row.update(fields)
    reply["checks"] = [row for row in reply["checks"] if row["check_id"] not in rule.get("drop", [])]
    for check_id in rule.get("duplicate", []):
        reply["checks"].append(dict(next(row for row in reply["checks"] if row["check_id"] == check_id)))
    return reply


def gate(request, plan):
    with open(spec["gate_log"], "a") as handle:
        handle.write(json.dumps(request) + "\\n")
    if spec.get("interrupt_gate"):
        os.kill(os.getpid(), signal.SIGKILL)
    while spec.get("gate_release") and not os.path.exists(spec["gate_release"]):
        time.sleep(0.02)
    rule = spec["gate"].get(str(request["position"]))
    return None if rule is None else decision(json.loads(json.dumps(rule)), request, plan)


try:
    root = core["root_dir"]()
    if spec["op"] == "view":
        result = core["batch_claim_view"](root)
    elif spec["op"] == "status":
        result = core["batch_claim_status"](root, spec["batch_id"])
    elif spec["op"] == "freeze":
        result = core["batch_claim_freeze"](root, spec["batch_id"], spec["members"],
                                            spec["policy"], spec["plan"])
    elif spec["op"] == "land":
        result = core["batch_claim_land"](root, spec["batch_id"], spec["policy"], spec["plan"],
                                          None if spec["gate"] is None else gate)
    else:
        raise RuntimeError("unknown fixture operation")
except (RuntimeError, OSError, ValueError) as error:
    print(f"dbsctrctl: {error}", file=sys.stderr)
    sys.exit(1)
print(json.dumps(result, sort_keys=True))
"""


def discovery_report(digest="d" * 64):
    return json.dumps({"schema_version": 1, "interview": [
        {"question": "What changes?", "answer": "The bounded improvement workflow."}],
        "assumptions": [], "citations": ["source:workflow"], "risks": [],
        "evidence_digest": digest})


def initiative_manifest():
    return {
        "schema_version": 1,
        "id": "test-initiative",
        "title": "Test initiative",
        "state": "discovering",
        "coordinator_repository": "example/test",
        "statements": [
            {"id": "INT-001", "kind": "requirement", "text": "Durable requirement.",
             "disposition": "ready", "artifacts": ["docs/specs/test/README.md"]},
        ],
        "contexts": [
            {"id": "test", "repository": "example/test", "status": "approved",
             "depends_on": []},
        ],
        "slices": [
            {"id": "slice-a", "context": "test", "state": "ready",
             "requirements": ["INT-001"], "depends_on": [],
             "artifacts": ["docs/specs/test/CHANGELOG.md"], "tickets": ["V3.38-1"],
             "release_group": "release-a"},
        ],
        "release_groups": [{"id": "release-a", "members": ["slice-a"], "state": "planning"}],
    }


def run(repo, *args, ok=True, env=None, input_text=None, script=SCRIPT,
        _historical_storage_fixture=False):
    command = [sys.executable, str(script), *args]
    if _historical_storage_fixture:
        # Retained storage/redaction seams only: never qualify the retired CLI
        # invocation boundary or provide a production bypass flag/environment.
        command = [sys.executable, "-c", """
import runpy, sys
core = runpy.run_path(sys.argv[1], run_name='historical_storage_fixture')
args = core['parser']().parse_args(sys.argv[2:])
assert args.command in {'incident-scan', 'incident-register', 'incident-update', 'incident-forget',
                        'improvement-register', 'improvement-claim', 'improvement-update', 'improvement-recover',
                        'provider-evaluation-save'}
try:
    args.func(args)
except (RuntimeError, OSError) as error:
    print(f'dbsctrctl: {error}', file=sys.stderr)
    sys.exit(1)
""", str(script), *args]
    result = subprocess.run(
        command, cwd=repo, text=True, capture_output=True,
        env=isolated_env() if env is None else env, input=input_text,
    )
    if ok and result.returncode:
        raise AssertionError(f"{args}: {result.stderr}")
    if not ok and not result.returncode:
        raise AssertionError(f"{args}: unexpectedly succeeded")
    return result


def historical_storage_fixture(repo, *args, **kwargs):
    retired = args[0] in {"incident-scan", "incident-register", "incident-update", "incident-forget",
                          "improvement-register", "improvement-claim", "improvement-update", "improvement-recover",
                          "provider-evaluation-save"}
    return run(repo, *args, _historical_storage_fixture=retired, **kwargs)


def cycle_core(cycles):
    return [{key: value for key, value in cycle.items()
             if key not in {"context", "started_at", "ended_at"}} for cycle in cycles]


def ledger_text(state):
    connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
    try:
        values = []
        for table, column in (("review_reports", "payload"), ("history_evidence", "payload"),
                               ("history_reports", "payload"), ("ledger_entries", "text")):
            values.extend(row[0] for row in connection.execute(f"SELECT {column} FROM {table}"))
        if connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='incidents'").fetchone():
            values.extend("".join(str(value or "") for value in row) for row in connection.execute(
                "SELECT title,summary,diagnostics,evidence FROM incidents"))
        return "".join(values)
    finally:
        connection.close()


def history_source_envelope(continued=False):
    source = {"harness_id": "codex", "adapter_revision": "codex-adapter-1", "release": "0.151.0"}
    members = [
        {"session_id": "session-new", "updated_at": 20},
        {"session_id": "session-old", "updated_at": 10},
    ]
    snapshot = hashlib.sha256(json.dumps(
        {"members": members, "overflow": False, "source": source},
        sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode()).hexdigest()

    def entry(session_id, created, updated):
        return {
            "session_id": session_id,
            "family_id": session_id,
            "parent_id": None,
            "created_at": created,
            "updated_at": updated,
            "workspace": "primary_worktree",
            "project_digest": "a" * 64,
            "source_kind": "exec",
            "provider_id": "openai",
            "content": [
                {"role": "user", "text": "bounded request"},
                {"role": "assistant", "text": "bounded response"},
            ],
            "tool_signals": [{
                "signal_id": "b" * 24,
                "tool": "bash",
                "status": "failed",
                "failure_class": "command",
                "recovered": False,
                "timestamp": updated,
            }],
            "aggregates": {
                "turn_count": 1,
                "user_message_count": 1,
                "assistant_message_count": 1,
                "tool_call_count": 1,
                "tool_error_count": 1,
            },
            "metrics": {"token_total": 10, "cost_total": "1.25"},
            "availability": {
                "content": {"status": "available"},
                "tokens": {"status": "available"},
                "cost": {"status": "available"},
            },
        }

    first_page = {
        "schema_version": 1,
        "source": source,
        "snapshot_digest": snapshot,
        "overflow": False,
        "members": members,
        "entries": [entry("session-new", 15, 20)],
    }
    first_digest = hashlib.sha256(json.dumps(
        first_page, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode()).hexdigest()
    continuation = {
        "source": source,
        "snapshot_digest": snapshot,
        "overflow": False,
        "members": members,
        "offset": 1,
        "previous_page_digest": first_digest,
    }
    if not continued:
        first_page.update({"continuation": continuation, "page_digest": first_digest})
        return {"request": {"schema_version": 1, "limit": 1, "continuation": None}, "page": first_page}
    second_page = {
        "schema_version": 1,
        "source": source,
        "snapshot_digest": snapshot,
        "overflow": False,
        "members": members,
        "entries": [entry("session-old", 5, 10)],
    }
    second_digest = hashlib.sha256(json.dumps(
        second_page, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode()).hexdigest()
    second_page.update({"continuation": None, "page_digest": second_digest})
    return {"request": {"schema_version": 1, "limit": 1, "continuation": continuation}, "page": second_page}


def update_history_page_digest(envelope):
    page = envelope["page"]
    preimage = {key: page[key] for key in (
        "entries", "members", "overflow", "schema_version", "snapshot_digest", "source",
    )}
    page["page_digest"] = hashlib.sha256(json.dumps(
        preimage, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode()).hexdigest()
    if page["continuation"] is not None:
        page["continuation"]["previous_page_digest"] = page["page_digest"]
    return envelope


def run_history_source(tmp_path, value, *, ok=True, input_text=None, argument="-"):
    state = tmp_path / "state"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "history-source-validate", "--envelope-json", argument],
        input=json.dumps(value) if input_text is None else input_text,
        text=True,
        capture_output=True,
        env={**isolated_env(), "DBSCTR_STATE_ROOT": str(state)},
    )
    assert (result.returncode == 0) is ok
    assert not state.exists()
    return result


def test_history_source_validator_accepts_first_and_continued_pages_without_content_output(tmp_path):
    for continued in (False, True):
        envelope = history_source_envelope(continued)
        if not continued:
            assert envelope["page"]["snapshot_digest"] == "cfa70abb7cfcb8aca9c397f0091cf168cd842978bce7df7ed64c9018ed9cd0a2"
            assert envelope["page"]["page_digest"] == "b5123fc3c74928792781bb95d7f144ab2f77fc02c2ca2dd3ff82c6f2f54bccc1"
        result = run_history_source(tmp_path, envelope)
        assert json.loads(result.stdout) == {
            "schema_version": 1,
            "status": "valid",
            "page_digest": envelope["page"]["page_digest"],
        }
        assert "bounded" not in result.stdout
        assert result.stderr == ""


def test_history_source_unicode_digest_matches_python_and_javascript(tmp_path):
    envelope = history_source_envelope()
    envelope["page"]["entries"][0]["content"][0]["text"] = "café 😀"
    update_history_page_digest(envelope)
    assert envelope["page"]["page_digest"] == "4bd30972bd3331115ccef542c26bb3724b3dfac1a4d4eb4a8e920731f64f9ef3"
    result = run_history_source(tmp_path, envelope)
    assert json.loads(result.stdout)["page_digest"] == envelope["page"]["page_digest"]

    node = shutil.which("node")
    assert node is not None
    script = r'''
const crypto = require("crypto");
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const sort = value => Array.isArray(value) ? value.map(sort) : value && typeof value === "object"
  ? Object.fromEntries(Object.keys(value).sort().map(key => [key, sort(value[key])])) : value;
let canonical = JSON.stringify(sort(input));
let ascii = "";
for (const character of canonical) {
  let point = character.codePointAt(0);
  if (point <= 127) { ascii += character; continue; }
  if (point <= 65535) { ascii += "\\u" + point.toString(16).padStart(4, "0"); continue; }
  point -= 65536;
  ascii += "\\u" + (55296 + (point >> 10)).toString(16).padStart(4, "0");
  ascii += "\\u" + (56320 + (point & 1023)).toString(16).padStart(4, "0");
}
process.stdout.write(crypto.createHash("sha256").update(ascii).digest("hex"));
'''
    preimage = {key: envelope["page"][key] for key in (
        "entries", "members", "overflow", "schema_version", "snapshot_digest", "source",
    )}
    javascript = subprocess.run(
        [node, "-e", script], input=json.dumps(preimage, ensure_ascii=False),
        text=True, capture_output=True, check=True,
    )
    assert javascript.stdout == envelope["page"]["page_digest"]


def test_history_source_validator_rejects_schema_privacy_and_semantic_failures(tmp_path):
    cases = [
        (lambda value: value["page"].update({"unknown": True}), "invalid_schema"),
        (lambda value: value["page"].update({"snapshot_digest": "0" * 64}), "snapshot_mismatch"),
        (lambda value: value["page"]["members"].reverse(), "invalid_membership"),
        (lambda value: value["page"]["entries"][0].update({"updated_at": 1}), "invalid_timestamp"),
        (lambda value: value["page"]["entries"][0]["content"][0].update({"text": "https://unsafe.invalid"}), "unsafe_content"),
        (lambda value: value["page"]["entries"][0]["content"][0].update({"text": r"C:\Users\private\secret.txt"}), "unsafe_content"),
        (lambda value: value["page"]["entries"][0]["content"][0].update({"text": r"\\server\share\secret.txt"}), "unsafe_content"),
        (lambda value: value["page"]["entries"][0]["content"][0].update({"text": r"\Users\private\secret.txt"}), "unsafe_content"),
        (lambda value: value["page"]["entries"][0]["content"][0].update({"text": r"path=\Users\private\secret.txt"}), "unsafe_content"),
        (lambda value: value["page"]["entries"][0]["content"][0].update({"text": r"root:\Users\private\secret.txt"}), "unsafe_content"),
        (lambda value: value["page"]["entries"][0]["content"][0].update({"text": "é" * 5000}), "unsafe_content"),
        (lambda value: value["request"].update({"schema_version": True}), "invalid_schema"),
        (lambda value: value["page"].update({"schema_version": True}), "invalid_schema"),
        (lambda value: value["page"]["entries"][0].update({"workspace": []}), "invalid_schema"),
        (lambda value: value["page"]["entries"][0].update({"source_kind": {}}), "invalid_schema"),
        (lambda value: value["page"]["entries"][0]["tool_signals"][0].update({"status": []}), "invalid_tool_signals"),
        (lambda value: value["page"]["entries"][0]["tool_signals"][0].update({"failure_class": []}), "invalid_tool_signals"),
        (lambda value: value["page"]["members"][0].update({"updated_at": 9007199254740992}), "invalid_schema"),
        (lambda value: value["page"]["members"].__setitem__(1, dict(value["page"]["members"][0])), "invalid_membership"),
        (lambda value: value["page"].update({"overflow": True}), "invalid_membership"),
        (lambda value: value["page"]["entries"][0].update({"session_id": "wrong-session"}), "entry_membership_mismatch"),
        (lambda value: value["page"]["entries"][0].update({"updated_at": 19}), "entry_membership_mismatch"),
        (lambda value: value["page"]["entries"][0]["availability"]["tokens"].update({"status": "unavailable", "reason": "missing"}), "availability_mismatch"),
        (lambda value: value["page"].update({"page_digest": "0" * 64}), "page_digest_mismatch"),
        (lambda value: value["page"]["continuation"].update({"offset": 2}), "invalid_membership"),
        (lambda value: value["page"]["continuation"].update({"previous_page_digest": "0" * 64}), "continuation_mismatch"),
    ]
    for mutation, reason in cases:
        envelope = history_source_envelope()
        mutation(envelope)
        result = run_history_source(tmp_path, envelope, ok=False)
        assert result.stdout == ""
        assert result.stderr.strip() == f"dbsctrctl: history_source_{reason}"


def test_history_source_validator_rejects_stale_continuation_and_unsafe_input(tmp_path):
    stale = history_source_envelope(continued=True)
    stale["request"]["continuation"]["source"] = {
        **stale["request"]["continuation"]["source"], "release": "0.152.0",
    }
    result = run_history_source(tmp_path, stale, ok=False)
    assert "history_source_stale_continuation" in result.stderr

    stale = history_source_envelope(continued=True)
    stale["request"]["continuation"]["members"] = list(reversed(
        stale["request"]["continuation"]["members"]
    ))
    result = run_history_source(tmp_path, stale, ok=False)
    assert "history_source_invalid_membership" in result.stderr

    stale = history_source_envelope(continued=True)
    stale["request"]["continuation"]["snapshot_digest"] = "0" * 64
    result = run_history_source(tmp_path, stale, ok=False)
    assert "history_source_stale_continuation" in result.stderr

    terminal = history_source_envelope(continued=True)
    terminal["page"]["continuation"] = history_source_envelope()["page"]["continuation"]
    result = run_history_source(tmp_path, terminal, ok=False)
    assert "history_source_continuation_mismatch" in result.stderr

    duplicate = '{"request":{},"request":{},"page":{}}'
    result = run_history_source(tmp_path, {}, ok=False, input_text=duplicate)
    assert "history_source_duplicate_key" in result.stderr

    state = tmp_path / "invalid-utf8-state"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "history-source-validate", "--envelope-json", "-"],
        input=b"\xff", capture_output=True,
        env={**isolated_env(), "DBSCTR_STATE_ROOT": str(state)},
    )
    assert result.returncode == 1
    assert result.stdout == b""
    assert result.stderr.strip() == b"dbsctrctl: history_source_invalid_utf8"
    assert not state.exists()

    result = run_history_source(tmp_path, {}, ok=False, input_text="x" * (1024 * 1024 + 1))
    assert "history_source_input_too_large" in result.stderr

    result = run_history_source(tmp_path, {}, ok=False, input_text="[" * 1000)
    assert result.stderr.strip() == "dbsctrctl: history_source_invalid_json"

    result = run_history_source(tmp_path, {}, ok=False, input_text='{"value":' + "9" * 5000 + "}")
    assert result.stderr.strip() == "dbsctrctl: history_source_invalid_json"

    private = tmp_path / "private.json"
    private.write_text(json.dumps(history_source_envelope()))
    result = run_history_source(tmp_path, {}, ok=False, argument=str(private))
    assert result.stderr.strip() == "dbsctrctl: history_source_stdin_required"
    assert private.exists()


def test_history_source_parser_failures_are_bounded(tmp_path):
    commands = [
        ["history-source-validate"],
        ["history-source-validate", "--unknown", "private"],
        ["history-source-validate", "--envelope-json", "-", "--envelope-json", "-"],
    ]
    for arguments in commands:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *arguments], text=True, capture_output=True,
            env=isolated_env(),
        )
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.strip() == "dbsctrctl: history_source_invalid_arguments"
        assert len(result.stderr.encode()) <= 256


def test_history_source_authoritative_schema_matches_portability_contract():
    schema = json.loads(HISTORY_SOURCE_SCHEMA.read_text())
    assert schema["$ref"] == "#/$defs/envelope"
    assert schema["$defs"]["page"]["additionalProperties"] is False
    assert schema["$defs"]["envelope"]["additionalProperties"] is False
    integer_nodes = []

    def visit(value):
        if isinstance(value, dict):
            kind = value.get("type")
            if kind == "integer" or isinstance(kind, list) and "integer" in kind:
                integer_nodes.append(value)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(schema)
    assert integer_nodes
    assert all(node["maximum"] <= 9007199254740991 for node in integer_nodes)
    assert schema["$defs"]["metrics"]["properties"]["cost_total"]["anyOf"][0] == {
        "type": "string", "pattern": "^(0|[1-9][0-9]*)(\\.[0-9]{1,6})?$",
    }


class DbsctrctlTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name) / "repo"
        shutil.copytree(_base_repo_template(), self.repo)

    def tearDown(self):
        self.temp.cleanup()

    def plan_path(self, intent="local"):
        gates = {
            gate: {"applicability": "required"}
            for gate in GATES
        }
        if intent != "release":
            gates["release"] = {
                "applicability": "not_applicable",
                "reason": "delivery intent is not release",
            }
        plan = Path(self.temp.name) / "plan.json"
        plan.write_text(json.dumps({
            "profile": "docs/specs/test/README.md",
            "gates": gates,
        }))
        return plan

    def start(self, intent="local", base_branch="main", account="example-user",
               repository="example-user/dotfiles-ai", env=None, script=SCRIPT):
        self.prepare_native_checkout()
        plan = self.plan_path(intent)
        command = ["start", "--cycle-id", "cycle-1", "--context", "test",
                   "--risk", "routine", "--delivery-intent", intent, "--plan", str(plan),
                   "--base-branch", base_branch]
        if intent == "draft_pr":
            command += ["--github-account", account, "--github-repository", repository]
        return run(self.repo, *command, env=env, script=script)

    def record_path(self, repo=None):
        common = Path(subprocess.check_output(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=repo or self.repo, text=True).strip())
        return common / "dbsctr/cycles/cycle-1.json"

    @property
    def git_common(self):
        return Path(subprocess.check_output(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=self.repo, text=True).strip())

    @property
    def git_admin(self):
        return Path(subprocess.check_output(
            ["git", "rev-parse", "--path-format=absolute", "--git-dir"], cwd=self.repo, text=True).strip())

    def prepare_native_checkout(self):
        if self.git_common != self.git_admin:
            return
        tracking = subprocess.run(["git", "rev-parse", "--abbrev-ref", "@{upstream}"], cwd=self.repo,
                                  text=True, capture_output=True)
        target = self.repo.parent / "cycle-worktree"
        current = subprocess.check_output(["git", "branch", "--show-current"], cwd=self.repo, text=True).strip()
        if current in {"main", "master"}:
            subprocess.run(["git", "worktree", "add", "-b", "cycle-worktree", str(target)],
                           cwd=self.repo, check=True, capture_output=True)
        else:
            # Move the fixture's existing feature branch into a real linked checkout.
            subprocess.run(["git", "switch", "--detach"], cwd=self.repo, check=True, capture_output=True)
            subprocess.run(["git", "worktree", "add", str(target), current],
                           cwd=self.repo, check=True, capture_output=True)
        if tracking.returncode == 0:
            subprocess.run(["git", "branch", "--set-upstream-to", tracking.stdout.strip()],
                           cwd=target, check=True, capture_output=True)
        self.repo = target

    def start_dvc_cycle(self):
        self.prepare_native_checkout()
        cache = (Path(self.temp.name) / "shared-cache").resolve()
        (self.repo / ".dvc/config.local").write_text(f"[cache]\n dir = {cache}\n type = reflink\n")
        with (self.git_common / "info/exclude").open("a") as stream:
            stream.write("\n.dvc/config.local\n")
        commands = Path(self.temp.name) / "dvc-bootstrap-bin"
        commands.mkdir()
        # This final-push fixture mocks the explicit paired runtime boundary.
        # Native bootstrap/backend behavior is qualified by the separate DVC suite.
        fixture_core = commands / "executable_dbsctrctl"
        shutil.copyfile(SCRIPT, fixture_core)
        shutil.copyfile(CORE_SCRIPT, commands / "dbsctrctl_core.py")
        shutil.copyfile(SCRIPT.with_name("executable_worktree-dvc-setup"),
                        commands / "executable_worktree-dvc-setup")
        (commands / "executable_managed-dvc").write_text(
            'import json, os, sys\n'
            'args = sys.argv[1:]\n'
            'if args == ["--check-runtime"]:\n'
            '    print(json.dumps({"dvc":"3.67.1", "dvc_data":"3.18.3", "dvc_gs":"3.1.0", "backend":"gs"}))\n'
            'elif args == ["cache", "dir"]: print(os.environ["NATIVE_TEST_CACHE"])\n'
            'elif args == ["config", "cache.type"]: print("reflink")\n'
            'else: sys.exit(19)\n')
        home = Path(self.temp.name) / "dvc-bootstrap-home"
        home.mkdir()
        self.start(script=fixture_core, env={**isolated_env(), "NATIVE_TEST_CACHE": str(cache),
                                           "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config")})

    def make_schema3_fixture(self, cycle_id, worktree):
        path = self.git_common / f"dbsctr/cycles/{cycle_id}.json"
        record = json.loads(path.read_text())
        current_pointer = self.git_common / "dbsctr/worktrees" / record["worktree"]["id"] / "active"
        current_pointer.unlink()
        worktree = Path(worktree).resolve()
        git_directory = Path(subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-dir"], cwd=worktree,
            check=True, text=True, capture_output=True,
        ).stdout.strip())
        record["schema_version"] = 3
        record.pop("execution", None)
        record["method_revision"] = "3.28"
        record["worktree"] = {
            **{key: value for key, value in record["worktree"].items()
               if key not in {"id", "locator", "path", "git_dir"}},
            "id": hashlib.sha256(str(worktree).encode()).hexdigest()[:16],
            "path": str(worktree),
            "git_dir": str(git_directory),
        }
        if "source" in record:
            record["source"] = {
                **{key: value for key, value in record["source"].items()
                   if key not in {"locator", "path"}},
                "path": str(self.repo.resolve()),
            }
        opencode = record.get("runtime", {}).get("opencode")
        if opencode is None:
            record.pop("runtime", None)
        else:
            base = worktree if opencode["path_root"] == "cycle_worktree" else self.repo.resolve()
            record["runtime"] = {"opencode": {
                **{key: value for key, value in opencode.items()
                   if key not in {"path_root", "worktree", "directory"}},
                "worktree": str(base),
                "directory": str((Path(base) / opencode["directory"]).resolve()),
            }}
        path.write_text(json.dumps(record))
        pointer = self.git_common / "dbsctr/worktrees" / record["worktree"]["id"] / "active"
        pointer.parent.mkdir(parents=True)
        pointer.write_text(cycle_id + "\n")
        return record

    def review_artifacts(self):
        for name, result, reason in (
            ("README", "unchanged", "no durable truth changed"),
            ("BACKLOG", "unchanged", "already tracked"),
            ("CHANGELOG", "unchanged", "not finalized"),
        ):
            run(self.repo, "review-artifact", name, "--result", result, "--reason", reason)

    def write_initiative(self, value=None):
        path = self.repo / "docs/initiatives/test/MANIFEST.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value or initiative_manifest()))
        return path

    def pass_gates(self):
        for gate in GATES:
            if gate != "release":
                self.record_gate(gate)

    def pass_gate(self, gate="domain"):
        self.record_gate(gate)

    def record_gate(self, gate, code=0, paths=()):
        command = ["record-evidence", gate, "--authority", "test"]
        for path in paths:
            command += ["--path", path]
        return run(self.repo, *command, "--", sys.executable, "-c", f"raise SystemExit({code})")

    def start_remote_cycle(self):
        remote = Path(self.temp.name) / "remote.git"
        other = Path(self.temp.name) / "other"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo,
                       check=True, capture_output=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo,
                       check=True, capture_output=True)
        subprocess.run(["git", "clone", str(remote), str(other)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "other@example.com"], cwd=other, check=True)
        subprocess.run(["git", "config", "user.name", "Other"], cwd=other, check=True)
        self.start("merge")
        return other

    def test_start_records_current_method_revision_and_release_default(self):
        self.start()
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["method_revision"], "3.30")
        self.assertEqual(record["schema_version"], 5)
        self.assertEqual(record["runtime"], {"adapters": {}})
        self.assertEqual(record["worktree"]["locator"], {
            "root": "cycle_worktree", "path": ".",
        })

    def test_initiative_check_and_receipt_are_deterministic_and_content_free(self):
        path = self.write_initiative()
        checked = json.loads(run(
            self.repo, "initiative-check", "--manifest", str(path), "--json",
        ).stdout)
        self.assertEqual(checked["ready_slices"], ["slice-a"])
        self.assertEqual(checked["counts"], {
            "contexts": 1, "statements": 1, "release_groups": 1, "slices": 1,
        })
        self.assertRegex(checked["manifest_digest"], r"^[0-9a-f]{64}$")
        self.assertNotIn("path", json.dumps(checked))

        value = initiative_manifest()
        value["slices"][0]["tickets"] = ["IGNORED-1"]
        path.write_text(json.dumps(value))
        ignored = json.loads(run(
            self.repo, "initiative-check", "--manifest", str(path), "--json",
        ).stdout)
        self.assertEqual(ignored["manifest_digest"], checked["manifest_digest"])
        value["slices"][0].pop("tickets")
        path.write_text(json.dumps(value))
        omitted = json.loads(run(
            self.repo, "initiative-check", "--manifest", str(path), "--json",
        ).stdout)
        self.assertEqual(omitted["manifest_digest"], checked["manifest_digest"])

        subprocess.run(["git", "add", str(path.relative_to(self.repo))],
                       cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "initiative"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/test.git"],
                       cwd=self.repo, check=True)
        receipt = json.loads(run(
            self.repo, "initiative-receipt", "--manifest", str(path),
            "--slice", "slice-a", "--json",
        ).stdout)
        self.assertEqual(receipt["manifest_digest"], checked["manifest_digest"])
        self.assertRegex(receipt["manifest_blob"], r"^[0-9a-f]{40,64}$")
        self.assertRegex(receipt["manifest_commit"], r"^[0-9a-f]{40,64}$")
        self.assertEqual(receipt["release_group"], "release-a")
        self.assertNotIn("tickets", receipt)
        self.assertEqual(receipt["execution_owner"], "build")
        self.assertEqual(receipt["requirements"], ["INT-001"])
        self.assertEqual(receipt["artifacts"], [
            "docs/specs/test/CHANGELOG.md", "docs/specs/test/README.md",
        ])
        self.assertNotIn("Durable requirement", json.dumps(receipt))

        (self.repo / "docs/specs/test/README.md").write_text("dirty\n")
        dirty = run(self.repo, "initiative-receipt", "--manifest", str(path),
                    "--slice", "slice-a", "--json", ok=False)
        self.assertIn("artifact must be committed and clean", dirty.stderr)
        subprocess.run(["git", "restore", "docs/specs/test/README.md"], cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "set-url", "origin", "https://github.com/other/repo.git"],
                       cwd=self.repo, check=True)
        mismatch = run(self.repo, "initiative-receipt", "--manifest", str(path),
                       "--slice", "slice-a", "--json", ok=False)
        self.assertIn("coordinator repository does not match", mismatch.stderr)
        subprocess.run(["git", "remote", "set-url", "origin",
                        "https://evil.example/github.com/example/test.git"], cwd=self.repo, check=True)
        deceptive = run(self.repo, "initiative-receipt", "--manifest", str(path),
                        "--slice", "slice-a", "--json", ok=False)
        self.assertIn("must have a GitHub origin", deceptive.stderr)

    def test_initiative_source_resolves_git_root(self):
        nested = self.repo / "nested/source"
        nested.mkdir(parents=True)
        override = Path(self.temp.name) / "override"
        override.mkdir()
        subprocess.run(["git", "init"], cwd=override, check=True, capture_output=True)
        with mock.patch.dict(os.environ, {
            "GIT_DIR": str(override / ".git"), "GIT_WORK_TREE": str(override),
        }):
            loader = importlib.machinery.SourceFileLoader("dbsctrctl_repo_root_module", str(SCRIPT))
            spec = importlib.util.spec_from_loader(loader.name, loader)
            module = importlib.util.module_from_spec(spec)
            loader.exec_module(module)

            self.assertEqual(module.repo_root(nested), self.repo.resolve())
        with self.assertRaisesRegex(RuntimeError, "Initiative source must be a Git repository"):
            module.repo_root(Path(self.temp.name) / "not-a-repository")

    def test_initiative_check_rejects_duplicate_ids_and_unknown_requirements(self):
        value = initiative_manifest()
        value["contexts"].append(dict(value["contexts"][0]))
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("duplicate context ID", result.stderr)

        value = initiative_manifest()
        value["slices"][0]["requirements"] = ["INT-999"]
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("unknown material statement", result.stderr)

    def test_initiative_cycle_check_rejects_occupied_identity(self):
        self.prepare_native_checkout()
        manifest = self.write_initiative()
        subprocess.run(["git", "add", str(manifest.relative_to(self.repo))], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "initiative"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/test.git"],
                       cwd=self.repo, check=True)
        command = ("initiative-receipt", "--manifest", str(manifest),
                   "--slice", "slice-a", "--json")
        receipt = json.loads(run(self.repo, *command).stdout)
        expected = {**receipt, "manifest_path": "docs/initiatives/test/MANIFEST.json"}
        check = ("initiative-cycle-check", "--cycle-id", "V3.38-1",
                 "--receipt-json", json.dumps(expected))
        run(self.repo, "start", "--cycle-id", "V3.38-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()))
        record = self.git_common / "dbsctr/cycles/V3.38-1.json"
        cycle = json.loads(record.read_text())
        cycle["source"] = {}
        record.write_text(json.dumps(cycle))

        occupied = run(self.repo, *check, ok=False)
        self.assertIn("occupied by an unbound cycle", occupied.stderr)

        cycle["initiative"] = expected
        record.write_text(json.dumps(cycle))
        self.assertEqual(json.loads(run(self.repo, *command).stdout), receipt)
        self.assertTrue(json.loads(run(self.repo, *check).stdout)["available"])

        bound = json.loads(record.read_text())
        bound["initiative"]["manifest_digest"] = "0" * 64
        record.write_text(json.dumps(bound))
        mismatch = run(self.repo, *check, ok=False)
        self.assertIn("occupied by a different Initiative receipt", mismatch.stderr)

        cycle["state"] = "private-secret"
        record.write_text(json.dumps(cycle))
        terminal = run(self.repo, *check, ok=False)
        self.assertIn("occupied by a non-active cycle", terminal.stderr)
        self.assertNotIn("private-secret", terminal.stderr)

        malformed = dict(cycle)
        malformed["gates"] = []
        malformed["state"] = "active"
        record.write_text(json.dumps(malformed))
        invalid = run(self.repo, *check, ok=False)
        self.assertIn("record identity mismatch", invalid.stderr)

        record.unlink()
        record.symlink_to(record.with_name("missing.json"))
        unsafe = run(self.repo, *check, ok=False)
        self.assertIn("cycle record is unsafe", unsafe.stderr)

    def test_initiative_check_rejects_cycles_uncovered_intent_and_blocked_completion(self):
        value = initiative_manifest()
        value["contexts"].append({
            "id": "beta", "repository": "example/test", "status": "approved",
            "depends_on": ["test"],
        })
        value["contexts"][0]["depends_on"] = ["beta"]
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("context dependency cycle", result.stderr)

        value = initiative_manifest()
        value["statements"][0]["artifacts"] = []
        value["slices"][0]["state"] = "captured"
        value["slices"][0]["requirements"] = []
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("uncovered material statement", result.stderr)

        value = initiative_manifest()
        value["state"] = "complete"
        value["statements"][0]["disposition"] = "blocked"
        value["slices"][0]["state"] = "delivered"
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("cannot complete", result.stderr)

    def test_initiative_check_rejects_unsatisfied_dependencies_and_unsafe_receipt_fields(self):
        value = initiative_manifest()
        value["slices"].append({
            "id": "slice-b", "context": "test", "state": "captured",
            "requirements": ["INT-001"], "depends_on": [], "artifacts": [],
            "tickets": [], "release_group": "release-a",
        })
        value["release_groups"][0]["members"].append("slice-b")
        value["slices"][0]["depends_on"] = ["slice-b"]
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("dependency is not delivered", result.stderr)

        value = initiative_manifest()
        value["slices"][0]["artifacts"] = ["/Users/test/private.md"]
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("repository-relative path", result.stderr)

        value = initiative_manifest()
        value["contexts"][0]["status"] = "blocked"
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("context is not promotable", result.stderr)

        value = initiative_manifest()
        value["coordinator_repository"] = "https://github.com/example/test"
        result = run(self.repo, "initiative-check", "--manifest", str(self.write_initiative(value)),
                     "--json", ok=False)
        self.assertIn("canonical owner/repository", result.stderr)

        manifest = self.write_initiative()
        manifest.write_bytes(b" " * (1024 * 1024 + 1))
        result = run(self.repo, "initiative-check", "--manifest", str(manifest), "--json", ok=False)
        self.assertIn("exceeds 1 MiB", result.stderr)

    def test_new_cycles_prefer_profile_md_while_readme_cycles_remain_bound(self):
        self.prepare_native_checkout()
        profile = self.repo / "docs/specs/test/PROFILE.md"
        profile.write_text("profile\n")
        subprocess.run(["git", "add", str(profile)], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "profile"], cwd=self.repo, check=True,
                       capture_output=True)
        plan = json.loads(self.plan_path().read_text())
        rejected = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-", ok=False,
            input_text=json.dumps(plan),
        )
        self.assertIn("PROFILE.md", rejected.stderr)
        plan["profile"] = "docs/specs/test/PROFILE.md"
        run(self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-",
            input_text=json.dumps(plan))
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["engineering_profile"]["path"], "docs/specs/test/PROFILE.md")

        record["engineering_profile"]["path"] = "docs/specs/test/README.md"
        record["engineering_profile"]["blob"] = subprocess.run(
            ["git", "rev-parse", "HEAD:docs/specs/test/README.md"], cwd=self.repo,
            text=True, check=True, capture_output=True,
        ).stdout.strip()
        record["applicability_plan"]["profile"] = "docs/specs/test/README.md"
        self.record_path().write_text(json.dumps(record))
        plan["profile"] = "docs/specs/test/README.md"
        run(self.repo, "update-plan", "--plan", "-", input_text=json.dumps(plan))
        self.assertNotIn("path", record["worktree"])
        self.assertFalse(Path(record["worktree"]["git_dir"]).is_absolute())
        self.assertEqual(record["evidence"], {"version": 1, "items": {}})
        self.assertEqual(record["engineering_profile"]["path"], "docs/specs/test/README.md")
        self.assertRegex(record["engineering_profile"]["blob"], r"^[0-9a-f]+$")
        self.assertEqual(record["state"], "active")
        self.assertIsNone(record["git"]["upstream"])
        self.assertEqual(record["gates"]["release"], {
            "applicability": "not_applicable", "result": "not_run", "reason": "delivery intent is not release"
        })
        self.assertEqual(set(record["artifact_reviews"]), {"README", "BACKLOG", "CHANGELOG"})

    def test_native_registration_does_not_authenticate_worker_environment_claims(self):
        run = historical_storage_fixture  # Seed retained worker history; start still uses the public CLI.
        home = Path(self.temp.name) / "guest-home"
        home.mkdir()
        env = {**isolated_env(), "HOME": str(home),
               "DBSCTR_IMPROVEMENT_WORKER_ID": "worker-1"}
        run(self.repo, "improvement-register", "--worker-id", "worker-1",
            "--session-id", "session-1", env=env)
        claim = json.loads(run(self.repo, "improvement-claim", "--session-id", "session-1",
            "--summary", "Implement guest projection", "--priority", "P1", env=env).stdout)
        run(self.repo, "improvement-update", "--session-id", "session-1", "--state", "discovery",
            "--operator-confirm", "worker-1", "--discovery-json", discovery_report(), env=env)
        self.prepare_native_checkout()
        plan = self.plan_path()
        command = (
            "start", "--cycle-id", "cycle-1", "--context", "test", "--risk", "elevated",
            "--delivery-intent", "local", "--plan", str(plan), "--base-branch", "main",
        )
        failed = run(self.repo, *command, ok=False,
                      env={**env, "DBSCTR_IMPROVEMENT_WORKER_ID": "worker-2"})
        self.assertIn("identity is unavailable", failed.stderr)
        self.assertIn("identity is unavailable", run(self.repo, *command, env=env, ok=False).stderr)
        self.assertFalse(self.record_path().exists())
        self.start()
        connection = sqlite3.connect(home / ".local/state/dbsctr/reviews/ledger.sqlite3")
        connection.execute("update improvement_workers set opportunity_id=? where worker_id='worker-1'",
                           ("e" * 64,))
        connection.commit()
        connection.close()
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_bound_worker", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        record = json.loads(self.record_path().read_text())
        record["improvement"] = {"worker_id": "worker-1", "session_id": "session-1",
                                 "opportunity_id": claim["opportunity_id"]}
        with mock.patch.dict(os.environ, env, clear=True), \
                self.assertRaisesRegex(RuntimeError, "bound improvement cycle has no OpenCode session"):
            module.link_improvement_pull_request(
                record, {"number": 1, "url": "https://github.com/example/repo/pull/1"},
                self.repo, record["git"]["head"])

    def test_low_level_start_rejects_structured_opencode_runtime(self):
        result = run(self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
                     "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
                     "--opencode-session-id", "session-structured", ok=False)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_exclusive_record_failure_leaves_no_reserved_target(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_test_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        target = Path(self.temp.name) / "record.json"
        with mock.patch.object(module.json, "dump", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                module.exclusive_json(target, {"cycle": "test"})
        self.assertFalse(target.exists())

    def test_start_refuses_dirty_worktree(self):
        self.prepare_native_checkout()
        (self.repo / "tracked.txt").write_text("pre-cycle\n")
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()), ok=False,
        )
        self.assertIn("clean worktree", result.stderr)

    def test_start_rejects_unknown_delivery_intent(self):
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "relase", "--plan", "missing.json", ok=False,
        )
        self.assertIn("invalid choice", result.stderr)

    def test_start_requires_complete_valid_plan(self):
        self.prepare_native_checkout()
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", ok=False,
        )
        self.assertIn("--plan", result.stderr)

        plan = {"profile": "docs/specs/test/README.md", "gates": {}}
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-", ok=False,
            input_text=json.dumps(plan),
        )
        self.assertIn("every gate", result.stderr)

        duplicate = '{"profile":"docs/specs/test/README.md","profile":"docs/specs/test/README.md","gates":{}}'
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-", ok=False,
            input_text=duplicate,
        )
        self.assertIn("duplicate JSON key", result.stderr)

        plan = json.loads(self.plan_path().read_text())
        plan["unknown"] = True
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-", ok=False,
            input_text=json.dumps(plan),
        )
        self.assertIn("only profile, gates, optional graphify, tree_proof and evidence_policy", result.stderr)
        self.assertFalse(self.record_path().exists())

    def test_graphify_selection_binds_managed_adapter_and_only_tightens(self):
        self.prepare_native_checkout()
        plan = json.loads(self.plan_path().read_text())
        plan["graphify"] = {"version": "0.9.50"}
        run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-",
            input_text=json.dumps(plan),
        )
        record = json.loads(self.record_path().read_text())
        selection = record["applicability_plan"]["graphify"]
        self.assertEqual(selection["version"], "0.9.50")
        self.assertEqual(selection["adapter_contract"], "dbsctr-project-graphify-v1")
        self.assertRegex(selection["adapter_sha256"], r"^[0-9a-f]{64}$")
        snapshot = self.git_common / "dbsctr/graphify/adapters" / selection["adapter_sha256"]
        self.assertEqual(snapshot.stat().st_mode & 0o777, 0o700)
        self.assertEqual(hashlib.sha256(snapshot.read_bytes()).hexdigest(),
                         selection["adapter_sha256"])

        changed = {**plan, "graphify": {**plan["graphify"], "version": "0.9.51"}}
        result = run(self.repo, "update-plan", "--plan", "-", input_text=json.dumps(changed), ok=False)
        self.assertIn("Graphify selection cannot change", result.stderr)
        plan.pop("graphify")
        result = run(self.repo, "update-plan", "--plan", "-", input_text=json.dumps(plan), ok=False)
        self.assertIn("Graphify selection cannot be removed", result.stderr)
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_graphify_selection", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        with self.assertRaisesRegex(RuntimeError, "requires exactly version"):
            module.validate_graphify_selection(
                self.repo, {"adapter": "scripts/graphify", "version": "0.9.50"})

    def test_graphify_check_runs_in_disposable_worktree_and_records_private_receipt(self):
        self.prepare_native_checkout()
        invalid_timeout = run(self.repo, "graphify-check", "--timeout", "0", ok=False)
        self.assertIn("timeout must be 1 through 3600 seconds", invalid_timeout.stderr)
        managed = Path(self.temp.name) / "managed"
        managed.mkdir()
        controller = managed / "dbsctrctl"
        shutil.copy2(SCRIPT, controller)
        shutil.copy2(CORE_SCRIPT, managed / "dbsctrctl_core.py")
        adapter = managed / "dbsctr-project-graphify"
        adapter.write_text(
            "#!/bin/sh\nset -eu\n"
            "test \"$1\" = --output-dir\nmkdir -p \"$2\"\n"
            "printf 'Built from commit: `%s`\\n' \"$(git rev-parse HEAD)\" > \"$2/GRAPH_REPORT.md\"\n"
            "printf '{\"schema_version\":1}\\n' > \"$2/manifest.json\"\n"
            "printf '{\"cache_hits\":2,\"cache_misses\":1}\\n'\n"
        )
        adapter.chmod(0o755)
        plan = json.loads(self.plan_path().read_text())
        plan["graphify"] = {"version": "0.9.50"}
        run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-",
            input_text=json.dumps(plan), script=controller,
        )
        result = json.loads(run(self.repo, "graphify-check", script=controller).stdout)
        record = json.loads(self.record_path().read_text())
        receipt = self.git_common / "dbsctr" / record["graphify_check"]["receipt"]
        self.assertEqual(result["head"], subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
            check=True, capture_output=True).stdout.strip())
        self.assertEqual(result["cache"], {"hits": 2, "misses": 1})
        self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(receipt.read_text())["output_files"],
                         sorted(["GRAPH_REPORT.md", "manifest.json"]))
        self.assertEqual(subprocess.run(
            ["git", "worktree", "list", "--porcelain"], cwd=self.repo, text=True,
            check=True, capture_output=True).stdout.count("worktree "), 2)
        adapter.write_text(adapter.read_text() + "# changed\n")
        changed = json.loads(run(self.repo, "graphify-check", script=controller).stdout)
        self.assertEqual(changed["cache"], {"hits": 2, "misses": 1})
        tools = Path(self.temp.name) / "cleanup-tools"
        scratch = Path(self.temp.name) / "cleanup-scratch"
        tools.mkdir()
        scratch.mkdir()
        fake_git = tools / "git"
        fake_git.write_text(
            "#!/bin/sh\n"
            "if [ \"${1:-} ${2:-}\" = \"worktree remove\" ]; then\n"
            "  printf 'forced removal failure\\n' >&2\n  exit 9\nfi\n"
            f'exec "{shutil.which("git")}" "$@"\n'
        )
        fake_git.chmod(0o755)
        failed_cleanup = run(
            self.repo, "graphify-check", script=controller, ok=False,
            env={**isolated_env(), "PATH": f"{tools}:{os.environ['PATH']}", "TMPDIR": str(scratch)},
        )
        self.assertIn("forced removal failure", failed_cleanup.stderr)
        self.assertFalse(list(scratch.iterdir()))
        subprocess.run(["git", "worktree", "prune"], cwd=self.repo, check=True)
        value = json.loads(receipt.read_text())
        value["output_files"] = []
        receipt.write_text(json.dumps(value))
        record["graphify_check"]["receipt_sha256"] = hashlib.sha256(receipt.read_bytes()).hexdigest()
        self.record_path().write_text(json.dumps(record))
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_graphify_receipt", str(controller))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        with self.assertRaisesRegex(RuntimeError, "receipt identity is invalid"):
            module.require_graphify_check(self.repo, record)

    def test_graphify_finalization_reports_and_preserves_failed_rollback(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_graphify_rollback", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        output = self.repo / "graphify-out"
        output.mkdir()
        (output / "manifest.json").write_text("{}\n")
        backup = Path(self.temp.name) / "failed-rollback"
        backup.mkdir()
        with mock.patch.object(module.tempfile, "mkdtemp", return_value=str(backup)), \
                mock.patch.object(module.os, "replace", side_effect=OSError("restore denied")):
            with self.assertRaisesRegex(RuntimeError, "batch Graphify rollback failed: restore denied"):
                with module.graphify_finalization_transaction(self.repo, output):
                    (output / "manifest.json").write_text('{"changed":true}\n')
                    raise RuntimeError("operation failed")
        self.assertTrue((backup / "graphify-out/manifest.json").exists())

    def test_graphify_finalization_retains_interrupted_output_on_index_restore_failure(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_graphify_index_rollback", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        output = self.repo / "graphify-out"
        output.mkdir()
        (output / "manifest.json").write_text("baseline\n")
        backup = Path(self.temp.name) / "failed-index-rollback"
        backup.mkdir()
        replace = module.os.replace
        calls = 0

        def fail_index_restore(source, destination):
            nonlocal calls
            calls += 1
            if calls == 3:
                raise OSError("index restore denied")
            return replace(source, destination)

        with mock.patch.object(module.tempfile, "mkdtemp", return_value=str(backup)), \
                mock.patch.object(module.os, "replace", side_effect=fail_index_restore):
            with self.assertRaisesRegex(RuntimeError, "index restore denied"):
                with module.graphify_finalization_transaction(self.repo, output):
                    (output / "manifest.json").write_text("interrupted\n")
                    raise RuntimeError("operation failed")
        self.assertEqual((output / "manifest.json").read_text(), "baseline\n")
        self.assertEqual((backup / "interrupted/manifest.json").read_text(), "interrupted\n")

    def test_start_rejects_dirty_or_wrong_profile_and_delivery_conflict(self):
        self.prepare_native_checkout()
        gates = {gate: {"applicability": "required"} for gate in GATES}
        gates["release"] = {"applicability": "not_applicable", "reason": "not releasing"}
        plan = {"profile": "docs/specs/test/README.md", "gates": gates}
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "release", "--plan", "-", ok=False,
            input_text=json.dumps(plan),
        )
        self.assertIn("release delivery", result.stderr)

        plan["profile"] = "tracked.txt"
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", "-", ok=False,
            input_text=json.dumps(plan),
        )
        self.assertIn("Engineering Profile", result.stderr)

    def test_gate_pass_requires_predecessors_but_failure_does_not(self):
        self.start()
        result = run(
            self.repo, "record-evidence", "behavior", "--authority", "test", "--",
            sys.executable, "-c", "raise SystemExit(0)", ok=False,
        )
        self.assertIn("predecessor", result.stderr)
        self.record_gate("behavior", 1)
        self.record_gate("domain")
        run(
            self.repo, "approve-exception", "behavior", "--kind", "deferred",
            "--rationale", "approved", "--owner", "owner", "--review-condition", "next cycle",
        )
        self.record_gate("spec")
        run(self.repo, "set-gate", "domain", "--result", "pending")
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["gates"]["spec"]["result"], "pending")

    def test_record_evidence_runs_literal_command_and_binds_gate(self):
        self.start()
        marker = self.repo / "shell-expanded"
        run(self.repo, "record-evidence", "domain", "--authority", "unit", "--",
            sys.executable, "-c", "import sys; assert sys.stdin.read() == ''; print('ok')", f"$(touch {marker})")
        record = json.loads(self.record_path().read_text())
        evidence_id = record["gates"]["domain"]["evidence"]
        envelope = record["evidence"]["items"][evidence_id]
        self.assertEqual(envelope["result"], "passed")
        self.assertEqual(envelope["argv"][-1], "[REDACTED]")
        self.assertFalse(marker.exists())
        self.assertEqual(envelope["urls"], [])
        self.assertNotIn("environment", json.dumps(record))

    def test_python_evidence_imports_leave_unignored_checkout_intact(self):
        import pytest

        self.start()
        (self.repo / "candidate_module.py").write_text("value = 42\n")
        (self.repo / ".gitignore").write_text(".venv/\n")
        (self.repo / ".venv").mkdir()
        (self.repo / ".venv/ignored").touch()
        snapshot = runpy.run_path(str(SCRIPT))["evidence_checkout_snapshot"]
        before = snapshot(self.repo)
        env = isolated_env()
        for name in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX", "PYTHONSAFEPATH"):
            env.pop(name, None)
        validator = (
            "import os, subprocess, sys, pytest, candidate_module as m; from pathlib import Path; "
            "assert [sys.executable, sys.prefix, pytest.__version__] == sys.argv[1:]; "
            "assert os.statvfs(sys.prefix).f_flag & os.ST_RDONLY; "
            "assert not Path('.venv').exists() and m.value == 42; "
            "subprocess.run([sys.executable, '-c', 'import candidate_module, sys; "
            "assert sys.dont_write_bytecode'], check=True); "
            "assert not Path('__pycache__').exists()"
        )
        run(self.repo, "record-evidence", "domain", "--authority", "imports", "--",
            sys.executable, "-c", validator, sys.executable, sys.prefix, pytest.__version__, env=env)
        self.assertEqual(json.loads(self.record_path().read_bytes())["gates"]["domain"]["result"], "passed")
        self.assertEqual(snapshot(self.repo), before)
        self.assertFalse((self.repo / "__pycache__").exists())
        self.assertTrue((self.repo / ".venv/ignored").exists())

    def test_isolated_python_needs_explicit_bytecode_flag_and_preserves_ignore_rules(self):
        self.start()
        (self.repo / "candidate_module.py").write_text("value = 42\n")
        env = {**isolated_env(), "PYTHONDONTWRITEBYTECODE": "1"}
        env.pop("PYTHONPYCACHEPREFIX", None)
        check = "import sys; sys.path.insert(0, '.'); import candidate_module; assert candidate_module.value == 42"
        command = ("record-evidence", "domain", "--authority", "isolated", "--", sys.executable)
        refused = run(self.repo, *command, "-I", "-c", check, env=env, ok=False)
        self.assertIn("checkout_candidate_modified", refused.stderr)
        for flag in ("-I", "-E"):
            run(self.repo, *command, flag, "-B", "-c", check, env=env)
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        run(self.repo, *command, "-I", "-c", check + "; assert not sys.dont_write_bytecode", env=env)
        run(self.repo, "record-evidence", "domain", "--authority", "native", "--",
            "/usr/bin/test", "-f", "tracked.txt", env=env)
        items = json.loads(self.record_path().read_bytes())["evidence"]["items"]
        self.assertEqual(items[refused.stdout.strip()]["result"], "failed")
        self.assertCountEqual([item["result"] for item in items.values()], ["failed"] + ["passed"] * 4)
        self.assertFalse((self.repo / "__pycache__").exists())

    def test_formatter_cannot_pass_by_rewriting_the_validation_candidate(self):
        self.start()
        tracked = self.repo / "tracked.txt"
        tracked.write_text("staged\n")
        subprocess.run(["git", "add", "tracked.txt"], cwd=self.repo, check=True)
        tracked.write_text("unstaged\n")
        tracked.chmod(0o755)
        branch = subprocess.check_output(["git", "symbolic-ref", "HEAD"], cwd=self.repo).strip()
        subprocess.run(["git", "symbolic-ref", "refs/remotes/example/HEAD", branch.decode()],
                       cwd=self.repo, check=True)
        untracked = self.repo / "extra.txt"
        untracked.write_text("untracked input\n")
        validator = (
            "import sys; from pathlib import Path; from subprocess import check_output; "
            "p = Path('tracked.txt'); assert p.read_text() == 'unstaged\\n'; "
            "assert p.stat().st_mode & 0o111; "
            "assert check_output(['git', 'show', ':tracked.txt']) == b'staged\\n'; "
            "assert check_output(['git', 'symbolic-ref', 'refs/remotes/example/HEAD']).startswith(b'refs/heads/'); "
            "assert Path('extra.txt').read_text() == 'untracked input\\n'; "
            "sys.argv[1] == 'format' and p.write_text('formatted\\n')"
        )
        run(self.repo, "record-evidence", "domain", "--authority", "read-only",
            "--", sys.executable, "-c", validator, "read")
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["gates"]["domain"]["result"], "passed")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "record-evidence", "domain", "--authority", "formatter",
             "--", sys.executable, "-c", validator, "format"],
            cwd=self.repo, env=isolated_env(), capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(tracked.read_text(), "unstaged\n")
        self.assertEqual(tracked.stat().st_mode & 0o777, 0o755)
        self.assertEqual(untracked.read_text(), "untracked input\n")
        self.assertEqual(subprocess.check_output(["git", "show", ":tracked.txt"], cwd=self.repo), b"staged\n")
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["gates"]["domain"]["result"], "failed", result.stderr)

    def test_checkout_capture_binds_link_and_target_without_nested_sandbox(self):
        core = runpy.run_path(str(SCRIPT))
        snapshot = core["evidence_checkout_snapshot"]
        link = self.repo / "unit"
        link.symlink_to("tracked.txt")
        subprocess.run(["git", "add", "unit"], cwd=self.repo, check=True)
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate"
            original = snapshot(self.repo, candidate)
            self.assertEqual(snapshot(candidate), original)
            self.assertEqual(os.readlink(candidate / "unit"), "tracked.txt")
            link.unlink()
            link.symlink_to("./tracked.txt")
            self.assertNotEqual(snapshot(self.repo), original)
            link.unlink()
            link.symlink_to("tracked.txt")
            (self.repo / "tracked.txt").write_text("changed target\n")
            self.assertNotEqual(snapshot(self.repo), original)
            link.unlink()
            link.symlink_to("../tracked.txt")
            with self.assertRaises(core["UnsupportedCheckoutSymlink"]):
                snapshot(self.repo)

    def test_evidence_preserves_tracked_link_index_and_overlay(self):
        self.start()
        link = self.repo / "wants" / "unit"
        link.parent.mkdir()
        link.symlink_to("../tracked.txt")
        subprocess.run(["git", "add", "wants/unit"], cwd=self.repo, check=True)
        link.unlink()
        link.symlink_to(".././tracked.txt")
        (self.repo / "tracked.txt").write_text("working overlay\n")
        validator = (
            "import os; from pathlib import Path; from subprocess import check_output; "
            "p = Path('wants/unit'); assert p.is_symlink(); "
            "assert os.readlink(p) == '.././tracked.txt'; "
            "assert p.read_bytes() == b'working overlay\\n'; "
            "assert check_output(['git', 'show', ':wants/unit']) == b'../tracked.txt'; "
            "assert check_output(['git', 'ls-files', '-s', 'wants/unit']).startswith(b'120000 ')"
        )
        run(self.repo, "record-evidence", "domain", "--authority", "links",
            "--", sys.executable, "-c", validator)
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["gates"]["domain"]["result"], "passed")
        link.unlink()
        run(self.repo, "record-evidence", "domain", "--authority", "links",
            "--", sys.executable, "-c",
            "import os; from subprocess import check_output; assert not os.path.lexists('wants/unit'); "
            "assert check_output(['git', 'show', ':wants/unit']) == b'../tracked.txt'")
        self.assertEqual(json.loads(self.record_path().read_text())["gates"]["domain"]["result"], "passed")

    def test_evidence_refuses_unsupported_links_before_launch(self):
        self.start()
        link = self.repo / "link"
        other = self.repo / "other"
        other.symlink_to("tracked.txt")
        subprocess.run(["git", "add", "other"], cwd=self.repo, check=True)
        for target in ("/tracked.txt", "../tracked.txt", ".git/HEAD", "missing/../tracked.txt",
                       "tracked.txt/", "other", "link"):
            with self.subTest(target=target):
                link.unlink(missing_ok=True)
                link.symlink_to(target)
                subprocess.run(["git", "add", "link"], cwd=self.repo, check=True)
                result = run(self.repo, "record-evidence", "domain", "--authority", "links",
                             "--", sys.executable, "-c", "print('started')", ok=False)
                self.assertIn("checkout_isolation_unavailable", result.stderr)
                self.assertIn("unsupported_checkout_symlink", result.stderr)
                record = json.loads(self.record_path().read_text())
                gate = record["gates"]["domain"]
                self.assertEqual(gate["result"], "unavailable")
                self.assertEqual(record["evidence"]["items"][gate["evidence"]]["raw"]["byte_count"], 0)
        link.unlink()
        subprocess.run(["git", "add", "-u", "--", "link"], cwd=self.repo, check=True)
        link.symlink_to("tracked.txt")
        result = run(self.repo, "record-evidence", "domain", "--authority", "links",
                     "--", sys.executable, "-c", "print('started')", ok=False)
        self.assertIn("unsupported_checkout_symlink", result.stderr)

    def test_evidence_rejects_modified_candidate_link(self):
        self.start()
        link = self.repo / "link"
        link.symlink_to("tracked.txt")
        subprocess.run(["git", "add", "link"], cwd=self.repo, check=True)
        result = run(self.repo, "record-evidence", "domain", "--authority", "links",
                     "--", sys.executable, "-c",
                     "from pathlib import Path; p = Path('link'); p.unlink(); p.symlink_to('./tracked.txt')",
                     ok=False)
        self.assertIn("checkout_candidate_modified", result.stderr)
        self.assertEqual(os.readlink(link), "tracked.txt")
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["gates"]["domain"]["result"], "failed")

    def test_evidence_descendants_cannot_write_original_paths(self):
        self.start()
        source = self.repo / "tracked.txt"
        index = Path(subprocess.check_output(
            ["git", "rev-parse", "--path-format=absolute", "--git-path", "index"],
            cwd=self.repo, text=True,
        ).strip())
        marker = self.git_common / "refs" / "evidence-write"
        original_index = index.read_bytes()
        worker = (
            "import sys\n"
            "from pathlib import Path\n"
            "for name in sys.argv[1:]:\n"
            "    try:\n"
            "        Path(name).write_text('changed')\n"
            "    except OSError:\n"
            "        continue\n"
            "    raise AssertionError('protected path writable')\n"
        )
        run(self.repo, "record-evidence", "domain", "--authority", "descendant",
            "--", sys.executable, "-c",
            "import subprocess, sys; subprocess.run([sys.executable, '-c', *sys.argv[1:]], check=True)",
            worker, str(source), str(index), str(marker))
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["gates"]["domain"]["result"], "passed")
        self.assertEqual(source.read_text(), "base\n")
        self.assertEqual(index.read_bytes(), original_index)
        self.assertFalse(marker.exists())

    def test_evidence_refuses_unreproducible_index_before_launch(self):
        self.start()
        subprocess.run(["git", "update-index", "--split-index"], cwd=self.repo, check=True)
        proc = run(self.repo, "record-evidence", "domain", "--authority", "split index",
                   "--", sys.executable, "-c", "print('ok')", ok=False)
        self.assertIn("checkout_isolation_unavailable", proc.stderr)
        record = json.loads(self.record_path().read_text())
        gate = record["gates"]["domain"]
        self.assertEqual(gate["result"], "unavailable")
        self.assertEqual(record["evidence"]["items"][gate["evidence"]]["raw"]["byte_count"], 0)

    def _assert_evidence_rerun_reopens_success(self, outcome, *, exception=False):
        self.start()

        def approve(gate):
            run(self.repo, "approve-exception", gate, "--kind", "deferred",
                "--rationale", "fixture approval", "--owner", "owner",
                "--review-condition", "next cycle")

        def passing(gate):
            run(self.repo, "record-evidence", gate, "--authority", "test", "--",
                sys.executable, "-c", "print('ok')")

        if exception:
            self.record_gate("domain", 1)
            approve("domain")
        else:
            passing("domain")
        passing("behavior")
        passing("spec")
        self.record_gate("contract", 1)
        approve("contract")
        passing("test_driven_implementation")
        before = json.loads(self.record_path().read_text())
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo)
        sidecars = {
            content["path"]: (self.git_common / "dbsctr" / content["path"]).read_bytes()
            for item in before["evidence"]["items"].values()
            if (content := item["content"])["status"] == "sidecar"
        }
        self.assertTrue(sidecars)
        command = ([sys.executable, "-c", "raise SystemExit(1)"] if outcome == "failed"
                   else [str(Path(self.temp.name) / "missing-authority")])
        run(self.repo, "record-evidence", "domain", "--authority", "test", "--", *command)
        failed = json.loads(self.record_path().read_text())
        expected = ("behavior", "spec", "test_driven_implementation")
        for gate in expected:
            self.assertEqual(failed["gates"][gate], {"applicability": "required", "result": "pending"})
        for gate in set(GATES) - {"domain", *expected}:
            self.assertEqual(failed["gates"][gate], before["gates"][gate])
        self.assertNotIn("exception", failed["gates"]["domain"])
        self.assertEqual(failed["gates"]["domain"]["result"], outcome)
        current = failed["gates"]["domain"]["evidence"]
        self.assertNotIn(current, before["evidence"]["items"])
        self.assertEqual(failed["evidence"]["items"][current]["result"], outcome)
        for evidence_id, envelope in before["evidence"]["items"].items():
            self.assertEqual(failed["evidence"]["items"][evidence_id], envelope)
        for path, content in sidecars.items():
            self.assertEqual((self.git_common / "dbsctr" / path).read_bytes(), content)
        self.assertEqual(failed["artifact_reviews"], before["artifact_reviews"])
        self.assertEqual(failed["commits"], before["commits"])
        self.assertEqual(failed["metrics"], {
            **before["metrics"],
            "gate_reopen_count": before["metrics"]["gate_reopen_count"] + len(expected),
            "gate_failure_count": before["metrics"]["gate_failure_count"] + (0 if exception else 1),
        })

        run(self.repo, "record-evidence", "domain", "--authority", "test", "--", *command)
        repeated = json.loads(self.record_path().read_text())
        self.assertEqual(repeated["metrics"], failed["metrics"])
        passing("domain")
        recovered = json.loads(self.record_path().read_text())
        for gate in expected:
            self.assertEqual(recovered["gates"][gate], failed["gates"][gate])
        self.assertEqual(recovered["metrics"], {
            **failed["metrics"],
            "remediation_round_count": failed["metrics"]["remediation_round_count"] + 1,
        })
        self.assertEqual(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo), head)

    def test_evidence_failure_reopens_later_success(self):
        self._assert_evidence_rerun_reopens_success("failed")

    def test_evidence_unavailable_reopens_later_success(self):
        self._assert_evidence_rerun_reopens_success("unavailable")

    def test_evidence_failed_exception_rerun_reopens_later_success(self):
        self._assert_evidence_rerun_reopens_success("failed", exception=True)

    def test_evidence_unavailable_exception_rerun_reopens_later_success(self):
        self._assert_evidence_rerun_reopens_success("unavailable", exception=True)

    def test_record_evidence_redacts_or_withholds_secrets(self):
        self.start()
        secret = "ghp_abcdefghijklmnopqrstuvwxyz1234567890"
        run(self.repo, "record-evidence", "domain", "--authority", "unit", "--",
            sys.executable, "-c", f"print('{secret}')", "--token", secret)
        record = json.loads(self.record_path().read_text())
        envelope = next(iter(record["evidence"]["items"].values()))
        serialized = json.dumps(envelope)
        self.assertNotIn(secret, serialized)
        self.assertEqual(envelope["argv"][-1], "[REDACTED]")
        self.assertEqual(envelope["content"], {"status": "withheld", "reason": "secret_pattern"})

    def test_record_evidence_names_a_program_the_sandbox_cannot_find(self):
        self.start()
        missing = str(Path(self.temp.name) / "missing-program")
        # The path probe runs before the candidate becomes the working directory,
        # so a program relative to the checkout is not found either.
        for program in (missing, ".venv/bin/python"):
            with self.subTest(program=program):
                result = run(self.repo, "record-evidence", "domain", "--authority", "unit", "--", program, "arg")
                record = json.loads(self.record_path().read_text())
                envelope = record["evidence"]["items"][record["gates"]["domain"]["evidence"]]
                self.assertEqual(envelope["result"], "unavailable")
                self.assertEqual(envelope["content"], {"status": "withheld", "reason": "program_unavailable"})
                self.assertIn("evidence program unavailable: not_found", result.stderr)

    def test_record_evidence_retains_only_allowlisted_output_and_sanitizes_argv(self):
        self.start()
        run(self.repo, "record-evidence", "domain", "--authority", "unit", "--",
            sys.executable, "-c", "print('ok')", "--file=private.txt", "short-secret", "-psecret")
        envelope = next(iter(json.loads(self.record_path().read_text())["evidence"]["items"].values()))
        self.assertEqual(envelope["argv"], [Path(sys.executable).name, "[REDACTED]", "[REDACTED]",
                                             "--file=[REDACTED]", "[REDACTED]", "[REDACTED]"])
        self.assertEqual(envelope["content"]["status"], "sidecar")
        self.assertIn("path", envelope["content"])

    def test_record_evidence_failure_and_set_gate_rejects_arbitrary_schema3_evidence(self):
        self.start()
        run(self.repo, "record-evidence", "domain", "--authority", "unit", "--",
            sys.executable, "-c", "raise SystemExit(2)")
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["gates"]["domain"]["result"], "failed")
        result = run(self.repo, "set-gate", "domain", "--result", "passed", "--evidence", "arbitrary", ok=False)
        self.assertIn("evidence ID", result.stderr)

    def test_record_evidence_withholds_binary_and_overflow_output(self):
        self.start()
        run(self.repo, "record-evidence", "domain", "--authority", "unit", "--",
            sys.executable, "-c", "import os; os.write(1, b'\\xff')")
        record = json.loads(self.record_path().read_text())
        binary = next(iter(record["evidence"]["items"].values()))
        self.assertEqual(binary["content"]["status"], "withheld")
        self.assertEqual(binary["result"], "passed")

        run(self.repo, "record-evidence", "behavior", "--authority", "unit", "--", sys.executable, "-c",
            "import os; os.write(1, b'x' * (1024 * 1024 + 1))")
        overflow = next(item for item in json.loads(self.record_path().read_text())["evidence"]["items"].values()
                        if item["gate"] == "behavior")
        self.assertEqual(overflow["result"], "unavailable")
        self.assertTrue(overflow["raw"]["truncated"])
        self.assertEqual(overflow["content"], {"status": "withheld", "reason": "overflow"})

    def test_record_evidence_sidecar_is_hashed_private_and_deduplicated(self):
        self.start()
        command = [sys.executable, "-c", "print('ok')"]
        run(self.repo, "record-evidence", "domain", "--authority", "unit", "--", *command)
        run(self.repo, "record-evidence", "behavior", "--authority", "unit", "--", *command)
        items = list(json.loads(self.record_path().read_text())["evidence"]["items"].values())
        digest = items[0]["content"]["sha256"]
        sidecar = self.git_common / "dbsctr/evidence/cycle-1" / digest
        self.assertEqual(hashlib.sha256(sidecar.read_bytes()).hexdigest(), digest)
        self.assertEqual(sidecar.stat().st_mode & 0o777, 0o600)
        self.assertEqual(items[1]["content"]["sha256"], digest)

    def test_gate_commit_binds_current_evidence_and_rejects_tampered_sidecar(self):
        self.start()
        (self.repo / "tracked.txt").write_text("domain\n")
        run(self.repo, "record-evidence", "domain", "--authority", "unit", "--path", "tracked.txt",
            "--", sys.executable, "-c", "print('ok')")
        run(self.repo, "gate-commit", "--message", "domain", "--gates", "domain", "--paths", "tracked.txt")
        record = json.loads(self.record_path().read_text())
        domain = record["evidence"]["items"][record["gates"]["domain"]["evidence"]]
        self.assertEqual(domain["commit"], subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo,
                         text=True, capture_output=True, check=True).stdout.strip())
        (self.repo / "tracked.txt").write_text("behavior\n")
        run(self.repo, "record-evidence", "behavior", "--authority", "unit", "--path", "tracked.txt",
            "--", sys.executable, "-c", "print('ok')")
        behavior = next(item for item in json.loads(self.record_path().read_text())["evidence"]["items"].values()
                        if item["gate"] == "behavior")
        (self.git_common / "dbsctr" / behavior["content"]["path"]).unlink()
        result = run(self.repo, "gate-commit", "--message", "behavior", "--gates", "behavior",
                     "--paths", "tracked.txt", ok=False)
        self.assertIn("sidecar", result.stderr)

    def test_schema3_rejects_stale_cross_gate_and_precreated_sidecar_evidence(self):
        self.start()
        evidence_id = self.record_gate("domain", paths=("tracked.txt",)).stdout.strip()
        cross_gate = run(self.repo, "set-gate", "behavior", "--result", "passed",
                         "--evidence", evidence_id, ok=False)
        self.assertIn("matching stored evidence ID", cross_gate.stderr)
        (self.repo / "tracked.txt").write_text("new head\n")
        subprocess.run(["git", "commit", "-am", "advance"], cwd=self.repo, check=True,
                       capture_output=True)
        stale = run(self.repo, "gate-commit", "--message", "stale", "--gates", "domain",
                    "--paths", "tracked.txt", ok=False)
        self.assertIn("evidence HEAD is stale", stale.stderr)

    def test_schema3_rejects_precreated_sidecar_symlink(self):
        self.start()
        directory = self.git_common / "dbsctr/evidence/cycle-1"
        directory.mkdir(parents=True, mode=0o700)
        digest = hashlib.sha256(b"ok\n").hexdigest()
        (directory / digest).symlink_to(self.repo / "tracked.txt")
        unsafe = run(self.repo, "record-evidence", "domain", "--authority", "test", "--",
                     sys.executable, "-c", "print('ok')", ok=False)
        self.assertIn("unsafe evidence sidecar", unsafe.stderr)

    def test_schema3_rejects_paths_changed_after_evidence(self):
        self.start()
        (self.repo / "tracked.txt").write_text("validated\n")
        self.record_gate("domain", paths=("tracked.txt",))
        (self.repo / "tracked.txt").write_text("changed later\n")
        result = run(self.repo, "gate-commit", "--message", "unsafe", "--gates", "domain",
                     "--paths", "tracked.txt", ok=False)
        self.assertIn("changed after validation", result.stderr)

    def test_schema3_rejects_commit_hook_path_changes(self):
        self.start()
        (self.repo / "tracked.txt").write_text("validated\n")
        self.record_gate("domain", paths=("tracked.txt",))
        hook = self.git_common / "hooks/pre-commit"
        hook.write_text("#!/bin/sh\nprintf 'hook changed\\n' > tracked.txt\ngit add tracked.txt\n")
        hook.chmod(0o755)
        result = run(self.repo, "gate-commit", "--message", "hook", "--gates", "domain",
                     "--paths", "tracked.txt", ok=False)
        self.assertIn("committed paths differ from evidence", result.stderr)

    def test_record_evidence_kills_resistant_process_group_without_leaking_argv(self):
        self.start()
        script = (
            "import os,signal,time; child=os.fork(); "
            "signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(10)"
        )
        result = run(self.repo, "record-evidence", "domain", "--authority", "unit", "--timeout", "1",
                     "--", sys.executable, "-c", script)
        evidence_id = result.stdout.strip()
        envelope = json.loads(self.record_path().read_text())["evidence"]["items"][evidence_id]
        self.assertEqual(envelope["result"], "unavailable")
        self.assertEqual(envelope["content"], {"status": "withheld", "reason": "timeout"})
        self.assertNotIn(script, json.dumps(envelope))

    def test_record_evidence_defaults_to_ten_minutes(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_evidence_timeout", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        args = module.parser().parse_args([
            "record-evidence", "domain", "--authority", "unit", "--",
            sys.executable, "-c", "pass",
        ])
        self.assertEqual(args.timeout, 600)

    def test_risk_and_applicability_only_tighten(self):
        self.start()
        record_path = self.record_path()
        record = json.loads(record_path.read_text())
        gates = {
            gate: {"applicability": value["applicability"], **(
                {"reason": value["reason"]} if value["applicability"] == "not_applicable" else {}
            )}
            for gate, value in record["gates"].items()
        }
        gates["release"] = {"applicability": "required"}
        plan = {"profile": "docs/specs/test/README.md", "gates": gates}
        run(
            self.repo, "raise-risk", "--to", "elevated", "--reason", "public contract",
            "--plan", "-", input_text=json.dumps(plan),
        )
        result = run(
            self.repo, "raise-risk", "--to", "routine", "--reason", "changed mind",
            "--plan", "-", input_text=json.dumps(plan), ok=False,
        )
        self.assertIn("only increase", result.stderr)
        record = json.loads(record_path.read_text())
        self.assertEqual(record["risk"], "elevated")
        self.assertEqual(record["gates"]["release"]["applicability"], "required")
        self.assertEqual(record["risk_history"][0]["from"], "routine")

    def test_schema_less_v31_record_refuses_mutation(self):
        self.start()
        record_path = self.record_path()
        record = json.loads(record_path.read_text())
        record.pop("schema_version")
        record.pop("execution")
        record.pop("engineering_profile")
        record.pop("applicability_plan")
        record["method_revision"] = "3.1"
        record_path.write_text(json.dumps(record))
        before = record_path.read_bytes()
        result = run(self.repo, "set-gate", "behavior", "--result", "passed", "--evidence", "legacy", ok=False)
        self.assertIn("workspace_adoption_required", result.stderr)
        self.assertEqual(record_path.read_bytes(), before)

    def test_unknown_cycle_schema_is_rejected(self):
        self.start()
        record_path = self.record_path()
        record = json.loads(record_path.read_text())
        for schema in (99, True, 5.0):
            with self.subTest(schema=schema):
                record["schema_version"] = schema
                record_path.write_text(json.dumps(record))
                result = run(self.repo, "status", ok=False)
                self.assertIn("unsupported Cycle Record schema", result.stderr)

    def test_schema5_validates_synthetic_adapters_and_opencode_agreement(self):
        self.start()
        path = self.record_path()
        record = json.loads(path.read_text())
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_schema5", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        availability = {
            "session": {"status": "available"},
            "turn": {"status": "not_requested"},
            "family": {"status": "not_requested"},
            "activation": {"status": "not_requested"},
            "history": {"status": "unavailable", "reason": "synthetic_fixture"},
        }
        codex = {
            "schema_version": 1,
            "harness_id": "codex",
            "adapter_revision": "codex-adapter-1",
            "session_ids": ["codex-session"],
            "worktree": {"root": "cycle_worktree", "path": "."},
            "availability": availability,
        }
        record["runtime"] = {"adapters": {"codex": codex}}
        path.write_text(json.dumps(record))
        self.assertEqual(module.validate_schema5_runtime(
            self.repo, record, allow_synthetic_codex=True)["adapters"]["codex"], codex)
        production = run(self.repo, "status", "--json", ok=False)
        self.assertIn("Codex adapter is unavailable", production.stderr)

        invalid = {}
        invalid["unknown adapter"] = {"adapters": {"other": {**codex, "harness_id": "other"}}}
        invalid["wrong revision"] = {"adapters": {"codex": {
            **codex, "adapter_revision": "codex-adapter-2",
        }}}
        invalid["boolean adapter schema"] = {"adapters": {"codex": {
            **codex, "schema_version": True,
        }}}
        invalid["float adapter schema"] = {"adapters": {"codex": {
            **codex, "schema_version": 1.0,
        }}}
        invalid["empty sessions"] = {"adapters": {"codex": {**codex, "session_ids": []}}}
        invalid["unsorted sessions"] = {"adapters": {"codex": {
            **codex, "session_ids": ["session-b", "session-a"],
        }}}
        invalid["too many sessions"] = {"adapters": {"codex": {
            **codex, "session_ids": [f"session-{index:03d}" for index in range(101)],
        }}}
        invalid["invalid session"] = {"adapters": {"codex": {
            **codex, "session_ids": ["invalid/session"],
        }}}
        invalid["unknown field"] = {"adapters": {"codex": {
            **codex, "native_session": "unproven",
        }}}
        invalid["unsafe worktree"] = {"adapters": {"codex": {
            **codex, "worktree": {"root": "cycle_worktree", "path": "../escape"},
        }}}
        invalid["missing reason"] = {"adapters": {"codex": {
            **codex, "availability": {**availability, "history": {"status": "unavailable"}},
        }}}
        invalid["false activation"] = {"adapters": {"codex": {
            **codex, "availability": {**availability, "activation": {"status": "available"}},
        }}}
        opencode = {
            **codex,
            "harness_id": "opencode",
            "adapter_revision": "opencode-adapter-1",
        }
        invalid["missing legacy opencode"] = {"adapters": {"opencode": opencode}}
        invalid["OpenCode disagreement"] = {
            "adapters": {"opencode": opencode},
            "opencode": {
                "session_ids": ["different-session"], "path_root": "cycle_worktree",
                "worktree": ".", "directory": ".",
            },
        }
        invalid["legacy OpenCode extra field"] = {
            "adapters": {"opencode": opencode},
            "opencode": {
                "session_ids": ["codex-session"], "path_root": "cycle_worktree",
                "worktree": ".", "directory": ".", "extra": True,
            },
        }
        invalid["legacy OpenCode missing directory"] = {
            "adapters": {"opencode": opencode},
            "opencode": {
                "session_ids": ["codex-session"], "path_root": "cycle_worktree",
                "worktree": ".",
            },
        }
        for name, runtime in invalid.items():
            with self.subTest(name=name):
                record["runtime"] = runtime
                with self.assertRaisesRegex(RuntimeError, "invalid schema 5 runtime"):
                    module.validate_schema5_runtime(
                        self.repo, record, allow_synthetic_codex=True)

    def test_cycle_portabilize_does_not_upgrade_schema5(self):
        self.start()
        result = run(self.repo, "cycle-portabilize", "--cycle-id", "cycle-1", ok=False)
        self.assertIn("retired", result.stderr)

    def test_cycle_portabilize_rejects_noninteger_rollback_schema(self):
        self.start()
        legacy = self.make_schema3_fixture("cycle-1", self.repo)
        backup = self.git_common / "dbsctr/migrations/cycle-1.schema3.json"
        backup.parent.mkdir(parents=True)
        for schema in (True, 3.0):
            with self.subTest(schema=schema):
                backup.write_text(json.dumps({**legacy, "schema_version": schema}))
                result = run(
                    self.repo, "cycle-portabilize", "--cycle-id", "cycle-1", ok=False)
                self.assertIn("retired", result.stderr)

    def test_schema5_validation_applies_outside_active_load(self):
        self.start()
        path = self.record_path()
        record = json.loads(path.read_text())
        record["runtime"] = {"opencode": {
            "session_ids": ["legacy-only"], "path_root": "cycle_worktree",
            "worktree": ".", "directory": ".",
        }}
        path.write_text(json.dumps(record))

        inventory = json.loads(run(self.repo, "worktree-list", "--json").stdout)
        self.assertEqual(inventory["coverage"]["status"], "partial")
        self.assertIn("cycle_records_unavailable", inventory["coverage"]["reasons"])
        performance = run(self.repo, "cycle-performance", "--json", ok=False)
        self.assertIn("invalid schema 5 runtime", performance.stderr)

        record["state"] = "retired"
        path.write_text(json.dumps(record))
        retired = json.loads(run(self.repo, "worktree-list", "--json").stdout)
        self.assertIn("cycle_records_unavailable", retired["coverage"]["reasons"])

    def test_historical_reads_validate_structure_without_live_source(self):
        self.start()
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_historical", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        path = self.record_path()
        record = json.loads(path.read_text())
        record["runtime"]["opencode"] = {
            "session_ids": ["historical-session"], "path_root": "primary_worktree",
            "worktree": ".", "directory": ".",
        }
        module.sync_schema5_opencode(record)
        with mock.patch.object(module, "record_source_worktree", side_effect=RuntimeError("source absent")):
            for state in ("active", "completed", "retired"):
                record["state"] = state
                path.write_text(json.dumps(record))
                self.assertEqual(module.read_cycle_record(self.repo, path, historical=True), record)
                self.assertEqual(module.read_cycle_record(self.repo, path), record)
                for locator in ({"root": "primary_worktree", "path": "../escape"},
                                {"root": "primary_worktree", "path": "/absolute"},
                                {"root": "unknown", "path": "."}):
                    invalid = json.loads(json.dumps(record))
                    invalid["runtime"]["adapters"]["opencode"]["worktree"] = locator
                    path.write_text(json.dumps(invalid))
                    with self.assertRaises(RuntimeError):
                        module.read_cycle_record(self.repo, path, historical=True)
                invalid = json.loads(json.dumps(record))
                invalid["runtime"]["opencode"]["session_ids"] = ["different-session"]
                path.write_text(json.dumps(invalid))
                with self.assertRaises(RuntimeError):
                    module.read_cycle_record(self.repo, path, historical=True)
            path.write_text(json.dumps(record))
            self.assertEqual(module.completed_cycle_records(self.repo), [])
            record["state"] = "completed"
            path.write_text(json.dumps(record))
            self.assertEqual(module.completed_cycle_records(self.repo), [record])
            with mock.patch.object(module, "root_dir", return_value=self.repo):
                self.assertTrue(module.correlated_cycles(
                    str(self.repo), [], exact_session_id="historical-session"))

        path.write_text('{"schema_version":5,"schema_version":5}')
        duplicate = json.loads(run(self.repo, "worktree-list", "--json").stdout)
        self.assertIn("cycle_records_unavailable", duplicate["coverage"]["reasons"])

    def test_cycle_performance_ignores_absent_legacy_worktree(self):
        self.start()
        path = self.record_path()
        record = json.loads(path.read_text())
        record.update(state="completed", completed_at=record["created_at"])
        path.write_text(json.dumps(record))
        baseline = run(self.repo, "cycle-performance", "--json").stdout
        linked = Path(self.temp.name) / "removed-legacy"
        subprocess.run(["git", "worktree", "add", "-b", "removed-legacy", str(linked)],
                       cwd=self.repo, check=True, capture_output=True)
        shutil.rmtree(linked)
        self.assertEqual(run(self.repo, "cycle-performance", "--json").stdout, baseline)

    def test_linked_worktrees_have_isolated_active_cycles_and_global_ids(self):
        second = Path(self.temp.name) / "second"
        third = Path(self.temp.name) / "third"
        subprocess.run(["git", "worktree", "add", "-b", "second", str(second), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "worktree", "add", "-b", "third", str(third), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        self.start()
        plan = Path(self.temp.name) / "plan.json"
        duplicate = run(
            second, "start", "--cycle-id", "cycle-1", "--context", "test", "--risk", "routine",
            "--delivery-intent", "local", "--plan", str(plan), ok=False,
        )
        self.assertIn("cycle record already exists", duplicate.stderr)
        run(
            second, "start", "--cycle-id", "cycle-2", "--context", "test", "--risk", "routine",
            "--delivery-intent", "local", "--plan", str(plan),
        )
        first_status = json.loads(run(self.repo, "status", "--json").stdout)
        second_status = json.loads(run(second, "status", "--json").stdout)
        self.assertEqual(first_status["cycle_id"], "cycle-1")
        self.assertEqual(second_status["cycle_id"], "cycle-2")
        self.assertEqual(run(third, "status", "--json").stdout.strip(), "null")
        self.assertNotEqual(first_status["worktree"]["id"], second_status["worktree"]["id"])
        self.assertTrue((self.git_common / "dbsctr/cycles/cycle-2.json").exists())

    def test_concurrent_linked_starts_reserve_cycle_id_atomically(self):
        second = Path(self.temp.name) / "second"
        subprocess.run(["git", "worktree", "add", "-b", "second", str(second), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        self.start()
        first_record = self.record_path().read_text()
        first_pointer = next((self.git_common / "dbsctr/worktrees").glob("*/active"))
        first_pointer.unlink()
        self.record_path().unlink()
        plan = str(Path(self.temp.name) / "plan.json")
        command = [sys.executable, str(SCRIPT), "start", "--cycle-id", "race", "--context", "test",
                   "--risk", "routine", "--delivery-intent", "local", "--plan", plan]
        processes = [
            subprocess.Popen(command, cwd=repo, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            for repo in (self.repo, second)
        ]
        results = [process.communicate() + (process.returncode,) for process in processes]
        self.assertEqual(sorted(result[2] for result in results), [0, 1])
        self.assertIn("cycle record already exists", "".join(result[1] for result in results))
        self.assertTrue((self.git_common / "dbsctr/cycles/race.json").exists())
        self.assertEqual(sum(1 for path in (self.git_common / "dbsctr/worktrees").glob("*/active")
                             if path.read_text().strip() == "race"), 1)
        self.assertTrue(first_record)

    def test_remote_aliases_share_delivery_lock(self):
        remote = Path(self.temp.name) / "remote.git"
        second = Path(self.temp.name) / "second"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "add", "mirror", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "fetch", "mirror"], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "worktree", "add", "-b", "second", str(second), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "branch", "--set-upstream-to=mirror/master", "second"],
                       cwd=self.repo, check=True, capture_output=True)
        self.start()
        plan = str(Path(self.temp.name) / "plan.json")
        run(second, "start", "--cycle-id", "cycle-2", "--context", "test", "--risk", "routine",
            "--delivery-intent", "local", "--plan", plan)
        first = json.loads(self.record_path().read_text())
        second_record = json.loads((self.git_common / "dbsctr/cycles/cycle-2.json").read_text())
        self.assertEqual(first["delivery"]["lock_id"], second_record["delivery"]["lock_id"])

    def test_final_push_refuses_contended_target_lock(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "team/origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "team/origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        record = json.loads(self.record_path().read_text())
        lock = self.git_common / "dbsctr/locks" / f"{record['delivery']['lock_id']}.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        with lock.open("a+") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = run(self.repo, "final-push", ok=False)
        self.assertIn("locked by another DBSCTR cycle", result.stderr)

    def test_native_registration_preserves_dirty_primary_checkout(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        (self.repo / "tracked.txt").write_text("unrelated dirty work\n")
        primary = self.repo
        self.prepare_native_checkout()
        before = subprocess.check_output(["git", "worktree", "list", "--porcelain"], cwd=self.repo)
        result = run(
            self.repo, "begin", "--cycle-id", "isolated-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
        )
        handoff = json.loads(result.stdout)
        isolated = Path(handoff["worktree"])
        self.assertTrue(isolated.is_dir())
        self.assertEqual(isolated, self.repo.resolve())
        self.assertEqual((primary / "tracked.txt").read_text(), "unrelated dirty work\n")
        record = json.loads((self.git_common / "dbsctr/cycles/isolated-1.json").read_text())
        self.assertFalse(record["worktree"]["created_by_dbsctr"])
        self.assertEqual(record["worktree"]["locator"], {
            "root": "cycle_worktree", "path": ".",
        })
        self.assertNotIn("source", record)
        self.assertEqual(record["runtime"], {"adapters": {}})
        self.assertEqual(json.loads(run(isolated, "status", "--json").stdout)["cycle_id"], "isolated-1")
        self.assertEqual(run(primary, "status", "--json").stdout.strip(), "null")
        self.assertEqual(subprocess.check_output(["git", "worktree", "list", "--porcelain"], cwd=self.repo), before)

    def test_native_registration_ignores_allocator_registry_and_refuses_attachment(self):
        remote = Path(self.temp.name) / "remote.git"
        registry = Path(self.temp.name) / "registry"
        linked = Path(self.temp.name) / "linked-source"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "worktree", "add", "-b", "linked-source", str(linked), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "branch", "--set-upstream-to=origin/master", "linked-source"],
                       cwd=linked, check=True, capture_output=True)
        env = {**isolated_env(), "DBSCTR_WORKTREE_ROOT": str(registry)}
        handoff = json.loads(run(
            linked, "begin", "--cycle-id", "linked-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
            env=env,
        ).stdout)
        cycle = Path(handoff["worktree"])
        record_path = self.git_common / "dbsctr/cycles/linked-1.json"
        record = json.loads(record_path.read_text())
        self.assertEqual(cycle, linked.resolve())
        self.assertEqual(record["runtime"], {"adapters": {}})
        self.assertFalse(registry.exists())
        before = record_path.read_bytes()
        home = Path(self.temp.name) / "attach-home"
        home.mkdir()
        attach_env = {**env, "HOME": str(home)}
        common = ("--opencode-session-id", "session-resumed",
                  "--opencode-message-id", "message-resumed")
        rejected = run(cycle, "attach-runtime", *common, "--opencode-directory", str(linked),
                       "--opencode-worktree", str(linked), env=attach_env, ok=False)
        self.assertIn("retired", rejected.stderr)
        self.assertEqual(record_path.read_bytes(), before)

    def test_begin_normalizes_protected_merge_and_repository_identity(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_begin_delivery", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        args = SimpleNamespace(
            delivery_intent="merge", base_branch="develop", github_account="Saltiola7",
            github_repository=None,
        )
        with mock.patch.object(module, "git_repository_slug",
                               return_value="Saltiola7/dotfiles-ai"):
            module.normalize_begin_delivery(self.repo, args, "develop")
        self.assertEqual(args.delivery_intent, "draft_pr")
        self.assertEqual(args.github_repository, "Saltiola7/dotfiles-ai")

        args.github_repository = "other/dotfiles-ai"
        with mock.patch.object(module, "git_repository_slug",
                               return_value="Saltiola7/dotfiles-ai"), \
                self.assertRaisesRegex(RuntimeError, "must match configured GitHub repository"):
            module.normalize_begin_delivery(self.repo, args, "develop")

        with self.assertRaisesRegex(RuntimeError, "invalid remote"):
            module.github_repository_from_url(
                "https://token@github.com/Saltiola7/dotfiles-ai.git", "invalid remote"
            )
        destinations = [
            SimpleNamespace(stdout="https://github.com/Saltiola7/dotfiles-ai.git\n"),
            SimpleNamespace(stdout="git@github.com:other/dotfiles-ai.git\n"),
        ]
        with mock.patch.object(module, "git", side_effect=destinations), \
                self.assertRaisesRegex(RuntimeError, "remote must match"):
            module.github_remote_url(self.repo, "origin", "Saltiola7/dotfiles-ai")
        local = SimpleNamespace(
            delivery_intent="local", base_branch="develop", github_account=None,
            github_repository=None,
        )
        with self.assertRaisesRegex(RuntimeError, "protected base branch"):
            module.normalize_begin_delivery(self.repo, local, "develop")

    def test_begin_binds_fresh_initiative_receipt_to_cycle_record(self):
        remote = Path(self.temp.name) / "initiative-remote.git"
        value = initiative_manifest()
        value["slices"][0].pop("tickets")
        manifest = self.write_initiative(value)
        subprocess.run(["git", "add", str(manifest.relative_to(self.repo))], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "initiative"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/test.git"],
                       cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "add", "upstream", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "upstream", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        checked = json.loads(run(
            self.repo, "initiative-check", "--manifest", str(manifest), "--json",
        ).stdout)
        self.prepare_native_checkout()
        plan = self.plan_path()
        stale = run(
            self.repo, "begin", "--cycle-id", "initiative-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(plan),
            "--initiative-manifest", "docs/initiatives/test/MANIFEST.json",
            "--initiative-slice", "slice-a", "--initiative-digest", checked["manifest_digest"],
            "--expected-plan-digest", "0" * 64, "--expected-repository", "example/test",
            "--preflight",
            ok=False,
        )
        self.assertIn("plan changed after approval", stale.stderr)
        arguments = (
            "begin", "--cycle-id", "initiative-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(plan),
            "--initiative-manifest", "docs/initiatives/test/MANIFEST.json",
            "--initiative-slice", "slice-a", "--initiative-digest", checked["manifest_digest"],
            "--expected-plan-digest", hashlib.sha256(plan.read_bytes()).hexdigest(),
            "--expected-repository", "example/test",
        )
        preview = json.loads(run(self.repo, *arguments, "--preflight").stdout)
        confirmed = (*arguments, "--expected-launch-digest", preview["launch_digest"])
        refused = run(self.repo, *confirmed, ok=False)
        self.assertIn("interactive operator confirmation", refused.stderr)
        from test_initiative_cli_approval import Operator
        loader = importlib.machinery.SourceFileLoader("initiative_approval_contract", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        core = importlib.util.module_from_spec(spec)
        loader.exec_module(core)
        output = io.StringIO()
        with mock.patch.object(core, "root_dir", return_value=self.repo), \
                mock.patch.object(core.sys, "stdin", Operator(f"BEGIN initiative-1 {preview['launch_digest']}\n")), \
                contextlib.redirect_stdout(output):
            core.command_begin(core.parser().parse_args(confirmed))
        handoff = json.loads(output.getvalue())
        record = json.loads((self.git_common / "dbsctr/cycles/initiative-1.json").read_text())
        self.assertEqual(record["initiative"], handoff["initiative"])
        self.assertEqual(record["initiative"]["manifest_digest"], checked["manifest_digest"])
        self.assertEqual(record["initiative"]["manifest_path"],
                         "docs/initiatives/test/MANIFEST.json")

    def test_historical_schema5_locator_survives_registry_relocation(self):
        remote = Path(self.temp.name) / "remote.git"
        registry = Path(self.temp.name) / "registry"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        env = {**isolated_env(), "DBSCTR_WORKTREE_ROOT": str(registry)}
        checkout = registry / "portable-1"
        subprocess.run(["git", "worktree", "add", "-b", "portable-1", str(checkout)],
                       cwd=self.repo, check=True, capture_output=True)
        run(
            checkout, "start", "--cycle-id", "portable-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
            env=env,
        )
        record_path = self.git_common / "dbsctr/cycles/portable-1.json"
        record = json.loads(record_path.read_text())
        record.pop("execution")
        record["worktree"].pop("git_dir")
        record["worktree"]["locator"] = {"root": "dbsctr_worktrees", "path": "portable-1"}
        record["worktree"]["created_by_dbsctr"] = True
        record["source"] = {"locator": {"root": "primary_worktree", "path": "."}}
        record_path.write_text(json.dumps(record))
        self.assertEqual(record["schema_version"], 5)
        self.assertEqual(record["worktree"]["locator"]["root"], "dbsctr_worktrees")
        self.assertFalse(Path(record["worktree"]["locator"]["path"]).is_absolute())
        self.assertNotIn(str(registry), json.dumps(record))
        self.assertNotIn("git_dir", record["worktree"])
        self.assertEqual(record["source"]["locator"], {"root": "primary_worktree", "path": "."})
        self.assertNotIn("path", record["source"])
        self.assertEqual(json.loads(run(checkout, "status", "--json", env=env).stdout)[
            "cycle_id"], "portable-1")

        relocated = Path(self.temp.name) / "relocated"
        relocated.parent.mkdir(parents=True, exist_ok=True)
        registry.rename(relocated)
        rebound = {**env, "DBSCTR_WORKTREE_ROOT": str(relocated)}
        moved = relocated / Path(record["worktree"]["locator"]["path"])
        subprocess.run(["git", "worktree", "repair", str(moved)], cwd=self.repo, check=True,
                       capture_output=True)
        self.assertEqual(json.loads(run(moved, "status", "--json", env=rebound).stdout)["cycle_id"],
                         "portable-1")
        self.assertEqual(checkout.name, moved.name)

    def test_schema4_rejects_worktree_locator_traversal(self):
        self.start()
        record = json.loads(self.record_path().read_text())
        record["worktree"]["locator"] = {"root": "cycle_worktree", "path": "../escape"}
        self.record_path().write_text(json.dumps(record))
        result = run(self.repo, "status", "--json", ok=False)
        self.assertIn("invalid cycle worktree locator", result.stderr)

    def test_status_rejects_unsafe_active_pointer(self):
        self.start()
        record = json.loads(self.record_path().read_text())
        pointer = self.git_common / "dbsctr/worktrees" / record["worktree"]["id"] / "active"
        target = Path(self.temp.name) / "foreign-pointer"
        target.write_text("../escape\n")
        pointer.unlink()
        pointer.symlink_to(target)
        result = run(self.repo, "status", "--json", ok=False)
        self.assertIn("active pointer is unsafe", result.stderr)
        pointer.unlink()
        pointer.parent.rmdir()
        external = Path(self.temp.name) / "pointer-parent"
        external.mkdir()
        (external / "active").write_text("cycle-1\n")
        pointer.parent.symlink_to(external, target_is_directory=True)
        result = run(self.repo, "status", "--json", ok=False)
        self.assertIn("managed DBSCTR directory is unsafe", result.stderr)

    def test_schema3_cycle_record_remains_readable(self):
        self.start()
        record = json.loads(self.record_path().read_text())
        record["schema_version"] = 3
        record.pop("execution")
        record["worktree"] = {
            "id": hashlib.sha256(str(self.repo.resolve()).encode()).hexdigest()[:16],
            "path": str(self.repo.resolve()), "git_dir": str(self.git_admin),
            "branch": record["worktree"]["branch"], "base_commit": record["git"]["head"],
            "created_by_dbsctr": False,
        }
        self.record_path().write_text(json.dumps(record))
        self.assertEqual(json.loads(run(self.repo, "status", "--json").stdout)["schema_version"], 3)
        result = run(
            self.repo, "record-evidence", "domain", "--authority", "legacy", "--",
            sys.executable, "-c", "print('ok')", ok=False,
        )
        self.assertIn("workspace_adoption_required", result.stderr)

    def test_schema_less_linked_worktree_pointer_remains_readable(self):
        self.start()
        record = json.loads(self.record_path().read_text())
        common_pointer = self.git_common / "dbsctr/worktrees" / record["worktree"]["id"] / "active"
        common_pointer.unlink()
        linked = Path(self.temp.name) / "linked"
        subprocess.run(["git", "worktree", "add", "-b", "linked", str(linked), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        record.pop("schema_version")
        record.pop("execution")
        record["cycle_id"] = "legacy-linked"
        record["worktree"]["locator"] = {"root": "cycle_worktree", "path": "."}
        git_dir_value = subprocess.run(
            ["git", "rev-parse", "--git-dir"], cwd=linked, check=True, text=True,
            capture_output=True,
        ).stdout.strip()
        linked_git = Path(git_dir_value)
        if not linked_git.is_absolute():
            linked_git = linked / linked_git
        legacy = linked_git.resolve() / "dbsctr"
        legacy.mkdir()
        (legacy / "active").write_text("legacy-linked\n")
        (legacy / "legacy-linked.json").write_text(json.dumps(record))
        status = json.loads(run(linked, "status", "--json").stdout)
        self.assertEqual(status["cycle_id"], "legacy-linked")

    def test_portable_identity_rejects_incomplete_or_multiple_root_history(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_identity_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)

        def result(stdout):
            return subprocess.CompletedProcess([], 0, stdout, "")

        with mock.patch.object(module, "git", return_value=result("true\n")):
            with self.assertRaisesRegex(RuntimeError, "complete Git history"):
                module.repository_identity(self.repo)
        with mock.patch.object(module, "git", side_effect=[
                result("false\n"), result("a\nb\n")]):
            with self.assertRaisesRegex(RuntimeError, "exactly one Git root"):
                module.repository_identity(self.repo)
        legacy = module.legacy_active_path(self.repo)
        legacy.parent.mkdir(parents=True)
        legacy.write_text("cycle-legacy\n")
        with mock.patch.object(module, "active_path", side_effect=RuntimeError("incomplete history")):
            self.assertEqual(module.resolved_active_path(self.repo), legacy)

    def test_schema4_rejects_noncanonical_runtime_worktree(self):
        self.prepare_native_checkout()
        remote = Path(self.temp.name) / "remote.git"
        registry = Path(self.temp.name) / "registry"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        result = run(
            self.repo, "begin", "--cycle-id", "cycle-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
            "--opencode-session-id", "session-structured",
            "--opencode-worktree", str(self.repo / "docs"),
            "--opencode-directory", str(self.repo / "docs"),
            env={**isolated_env(), "DBSCTR_WORKTREE_ROOT": str(registry)}, ok=False,
        )
        self.assertIn("caller-supplied runtime identity", result.stderr)

    def test_retired_portabilization_preserves_legacy_record_and_dirty_work(self):
        self.start()
        self.make_schema3_fixture("cycle-1", self.repo)
        before = self.record_path().read_bytes()
        (self.repo / "tracked.txt").write_text("preserve user work\n")
        for options in ((), ("--rollback",)):
            with self.subTest(options=options):
                result = run(self.repo, "cycle-portabilize", "--cycle-id", "cycle-1", *options, ok=False)
                self.assertIn("retired", result.stderr)
                self.assertEqual(self.record_path().read_bytes(), before)
                self.assertEqual((self.repo / "tracked.txt").read_text(), "preserve user work\n")
        self.assertFalse((self.git_common / "dbsctr/migrations").exists())

    def activation_fixture(self, *, nested=True):
        home = Path(self.temp.name) / "activation-home"
        data = Path(self.temp.name) / "redirected-data"
        database = data / "opencode/opencode.db"
        database.parent.mkdir(parents=True)
        with sqlite3.connect(database) as connection:
            connection.executescript("""
                create table session (id text primary key, parent_id text, agent text);
                create table message (id text primary key, session_id text, data text);
                insert into session values ('vertex-session', null, 'build-claude');
            """)
            model = {"providerID": "google-vertex-anthropic", "modelID": "claude-opus-5@default"}
            connection.execute("insert into message values (?, ?, ?)", (
                "vertex-message", "vertex-session", json.dumps({"model": model} if nested else model)))
        # A stale default-location database must not override the explicit XDG route.
        decoy = home / ".local/share/opencode/opencode.db"
        decoy.parent.mkdir(parents=True)
        decoy.write_bytes(b"not a database")
        activation = json.dumps({"schema_version": 1, "core_revision": "3.29", "overlays": {
            "build": "neutral-2026-07-26", "build-gpt": "openai-2026-07-26",
            "build-claude": "anthropic-2026-07-26",
        }})
        env = {**isolated_env(), "HOME": str(home), "XDG_DATA_HOME": str(data)}
        return database, activation, env

    def assert_vertex_cli_claim_refused(self, *, nested):
        self.prepare_native_checkout()
        database, activation, env = self.activation_fixture(nested=nested)
        database_before = database.read_bytes()
        runtime = ("--opencode-session-id", "vertex-session",
                   "--opencode-message-id", "vertex-message",
                   "--harness-activation-json", activation,
                   "--opencode-directory", str(self.repo), "--opencode-worktree", str(self.repo))
        refused = run(
            self.repo, "begin", "--cycle-id", "vertex-cycle", "--context", "test",
            "--risk", "critical", "--delivery-intent", "local", "--plan", str(self.plan_path()),
            *runtime, env=env, ok=False,
        )
        self.assertIn("caller-supplied runtime identity", refused.stderr)
        self.assertFalse((self.git_common / "dbsctr/cycles/vertex-cycle.json").exists())
        self.assertEqual(database.read_bytes(), database_before)

    def test_vertex_nested_cli_claim_does_not_authenticate_actor(self):
        self.assert_vertex_cli_claim_refused(nested=True)

    def test_vertex_top_level_cli_claim_does_not_authenticate_actor(self):
        self.assert_vertex_cli_claim_refused(nested=False)

    def test_vertex_activation_provider_boundaries(self):
        database, activation, env = self.activation_fixture()
        loader = importlib.machinery.SourceFileLoader("activation_providers", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        cases = (
            ("build-claude", "google-vertex-anthropic", True),
            ("build-claude", "amazon-bedrock", False),
            ("build-claude", "openai", False),
            ("build-gpt", "google-vertex-anthropic", False),
            ("build-gpt", "openai", True),
            ("build", "google-vertex-anthropic", True),
        )
        for agent, provider, allowed in cases:
            with self.subTest(agent=agent, provider=provider):
                with sqlite3.connect(database) as connection:
                    connection.execute("update session set agent=?", (agent,))
                    connection.execute("update message set data=?", (json.dumps({
                        "providerID": provider, "modelID": "model-version"}),))
                before = database.read_bytes()
                with mock.patch.dict(os.environ, env, clear=True):
                    if allowed:
                        value = module.harness_activation_for_message(None, "vertex-message", activation)
                        self.assertEqual((value["provider_id"], value["agent_id"]), (provider, agent))
                    else:
                        with self.assertRaisesRegex(RuntimeError, "provider does not match"):
                            module.harness_activation_for_message(None, "vertex-message", activation)
                self.assertEqual(database.read_bytes(), before)

    def test_vertex_activation_model_grammar_live_and_stored(self):
        database, activation, env = self.activation_fixture()
        loader = importlib.machinery.SourceFileLoader("activation_grammar", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        cases = [("claude-opus-5@default", True), ("a" + "@" * 255, True),
                 ("vendor/model.v1_2:revision-3@default", True), ("gpt-5.6-sol", True),
                 ("a" + "@" * 256, False), ("@default", False), ("model name", False),
                 ("model\n", False), ("model\x00", False), ("model\t", False),
                 ("modèle", False), ("model;id", False), ("", False), (None, False), (42, False)]
        for model_id, allowed in cases:
            with self.subTest(model=model_id):
                stored = {"schema_version": 1, "provider_id": "google-vertex-anthropic",
                          "model_id": model_id, "agent_id": "build-claude",
                          "core_revision": "3.29", "overlay_revision": "anthropic-2026-07-26"}
                with sqlite3.connect(database) as connection:
                    connection.execute("update message set data=?", (json.dumps({
                        "providerID": stored["provider_id"], "modelID": model_id}),))
                before = database.read_bytes()
                with mock.patch.dict(os.environ, env, clear=True):
                    if allowed:
                        self.assertEqual(module.harness_activation_for_message(
                            None, "vertex-message", activation), stored)
                        self.assertEqual(module.validate_stored_harness_activation(stored), stored)
                    else:
                        with self.assertRaisesRegex(RuntimeError, "exact provider/model identity"):
                            module.harness_activation_for_message(None, "vertex-message", activation)
                        with self.assertRaisesRegex(RuntimeError, "invalid harness activation"):
                            module.validate_stored_harness_activation(stored)
                self.assertEqual(database.read_bytes(), before)
        historical = {"schema_version": 1, "provider_id": "amazon-bedrock",
                      "model_id": "anthropic.claude-opus-5-v1:0", "agent_id": "build-claude",
                      "core_revision": "3.29", "overlay_revision": "anthropic-2026-07-26"}
        self.assertEqual(module.validate_stored_harness_activation(historical), historical)

    def test_retired_attachment_preserves_native_and_legacy_records(self):
        self.start()
        home = Path(self.temp.name) / "attach-home"
        home.mkdir()
        env = {**isolated_env(), "HOME": str(home)}
        record = json.loads(self.record_path().read_text())
        for native in (True, False):
            if not native:
                record.pop("execution")
            self.record_path().write_text(json.dumps(record))
            before = self.record_path().read_bytes()
            refused = run(self.repo, "attach-runtime", "--opencode-session-id", "claimed-session",
                          "--opencode-message-id", "claimed-message", "--opencode-directory", str(self.repo),
                          "--opencode-worktree", str(self.repo), env=env, ok=False)
            self.assertIn("retired", refused.stderr)
            self.assertEqual(self.record_path().read_bytes(), before)

    def test_begin_fetches_before_classifying_ahead_commits(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        (self.repo / "tracked.txt").write_text("already remote\n")
        subprocess.run(["git", "commit", "-am", "already remote"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "push", str(remote), "HEAD:master"], cwd=self.repo, check=True,
                       capture_output=True)
        self.prepare_native_checkout()
        result = run(
            self.repo, "begin", "--cycle-id", "isolated-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
        )
        self.assertEqual(json.loads(result.stdout)["cycle_id"], "isolated-1")

    def test_begin_refuses_implicit_dvc_bootstrap_and_preserves_private_cache(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        (self.repo / ".dvc/cache").mkdir(parents=True)
        cached = self.repo / ".dvc/cache/unique.bin"
        cached.write_bytes(b"preserve cached data")
        (self.repo / ".dvc/config").write_text("[core]\n")
        (self.repo / ".dvc/.gitignore").write_text("/config.local\n/cache\n")
        subprocess.run(["git", "add", ".dvc/config", ".dvc/.gitignore"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "dvc"], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        linked_source = Path(self.temp.name) / "linked-source"
        subprocess.run(["git", "worktree", "add", "-b", "linked-source", str(linked_source), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "branch", "--set-upstream-to", "origin/master", "linked-source"],
                       cwd=self.repo, check=True, capture_output=True)
        home = Path(self.temp.name) / "runtime-home"
        home.mkdir()
        refused = run(
            linked_source, "begin", "--cycle-id", "isolated-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
            ok=False, env={**isolated_env(), "HOME": str(home)},
        )
        self.assertIn("DVC registration: managed_dvc_runtime_unavailable", refused.stderr)
        self.assertEqual(cached.read_bytes(), b"preserve cached data")
        self.assertFalse((linked_source / ".dvc/config.local").exists())
        self.assertFalse((linked_source / ".dvc/cache").exists())
        self.assertFalse((self.git_common / "dbsctr/cycles/isolated-1.json").exists())

    def test_source_sync_updates_clean_and_skips_dirty_checkout(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_sync_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        source = {"path": str(self.repo), "branch": "master", "upstream": "origin/master",
                  "remote": module.remote_destination(self.repo, "origin/master")}
        # The production caller passes the root; a staged tree has no Git checkout to derive it from.
        root = Path(self.temp.name)
        self.assertEqual(module.sync_source_checkout({"source": source}, "origin", "master", root=root)["status"], "updated")
        (self.repo / "tracked.txt").write_text("dirty\n")
        result = module.sync_source_checkout({"source": source}, "origin", "master", root=root)
        self.assertEqual(result, {"status": "skipped", "reason": "dirty"})

    def test_begin_rejects_unknown_ahead_commits(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        (self.repo / "tracked.txt").write_text("ahead\n")
        subprocess.run(["git", "commit", "-am", "ahead"], cwd=self.repo, check=True, capture_output=True)
        self.prepare_native_checkout()
        result = run(
            self.repo, "begin", "--cycle-id", "isolated-1", "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--plan", str(self.plan_path()),
            ok=False,
        )
        self.assertIn("unknown commits are ahead", result.stderr)

    def test_retired_cleanup_preserves_completed_record_and_evidence(self):
        self.start()
        record_path = self.record_path()
        record = json.loads(record_path.read_text())
        record.update({"state": "completed", "completed_at": "2026-01-01T00:00:00Z"})
        record["worktree"]["created_by_dbsctr"] = True
        record_path.write_text(json.dumps(record))
        before = record_path.read_bytes()
        evidence = self.git_common / "dbsctr/evidence/cycle-1"
        evidence.mkdir(parents=True)
        (evidence / "retained-sidecar").write_bytes(b"safe")
        for options in (("--cycle-id", "cycle-1", "--now"), ("--completed", "--now"),
                        ("--completed", "--all", "--now")):
            result = run(self.repo, "cleanup", *options, ok=False)
            self.assertIn("retired", result.stderr)
            self.assertTrue(self.repo.is_dir())
            self.assertEqual(record_path.read_bytes(), before)
            self.assertEqual((evidence / "retained-sidecar").read_bytes(), b"safe")

    def test_retired_retirement_preserves_branch_dirty_files_and_record(self):
        self.start()
        before = self.record_path().read_bytes()
        refs = subprocess.check_output(["git", "show-ref"], cwd=self.repo)
        (self.repo / "dirty.txt").write_text("retain user data\n")
        for disposition in ("empty", "integrated", "superseded"):
            result = run(self.repo, "cycle-retire", "--cycle-id", "cycle-1", "--confirm", "cycle-1",
                         "--disposition", disposition, "--reason", "historical cleanup request", ok=False)
            self.assertIn("retired", result.stderr)
            self.assertEqual(self.record_path().read_bytes(), before)
            self.assertEqual(subprocess.check_output(["git", "show-ref"], cwd=self.repo), refs)
            self.assertEqual((self.repo / "dirty.txt").read_text(), "retain user data\n")

    def test_retired_shared_worktree_removal_preserves_related_cycles(self):
        self.start()
        worktree = self.repo
        record_path = self.record_path()
        owner = json.loads(record_path.read_text())
        owner.update({"state": "completed", "completed_at": "2026-01-01T00:00:00Z"})
        record_path.write_text(json.dumps(owner))
        followup = {**owner, "cycle_id": "shared-followup"}
        sibling = record_path.with_name("shared-followup.json")
        sibling.write_text(json.dumps(followup))
        before = {path: path.read_bytes() for path in (record_path, sibling)}
        result = run(self.repo, "cycle-retire-worktree", "--cycle-id", "cycle-1", "--confirm", "cycle-1",
                     "--reason", "Historical removal request", ok=False)
        self.assertIn("retired", result.stderr)
        self.assertTrue(worktree.is_dir())
        self.assertEqual({path: path.read_bytes() for path in before}, before)

    def test_retired_batch_cleanup_does_not_process_malformed_state(self):
        self.start()
        malformed = self.record_path().with_name("malformed.json")
        malformed.write_text("{")
        before = self.record_path().read_bytes()
        result = run(self.repo, "cleanup", "--completed", "--now", ok=False)
        self.assertIn("retired", result.stderr)
        self.assertEqual(malformed.read_text(), "{")
        self.assertEqual(self.record_path().read_bytes(), before)
        self.assertTrue(self.repo.is_dir())

    def test_historical_global_inventory_is_bounded_and_cleanup_is_retired(self):
        registry = Path(self.temp.name) / "registry"
        registry.mkdir()

        def completed_worktree(repo, name, dirty=False, worktree_root=None):
            remote = Path(self.temp.name) / f"{name}.git"
            if subprocess.run(["git", "remote", "get-url", "origin"], cwd=repo,
                              capture_output=True).returncode:
                subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
                subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=repo,
                               check=True, capture_output=True)
            subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=repo,
                           check=True, capture_output=True)
            worktree = (worktree_root or registry / name) / name
            subprocess.run(["git", "worktree", "add", "-b", name, str(worktree)],
                           cwd=repo, check=True, capture_output=True)
            run(
                worktree, "start", "--cycle-id", name, "--context", "test", "--risk", "routine",
                "--delivery-intent", "local", "--plan", str(self.plan_path()),
            )
            record_path = repo / f".git/dbsctr/cycles/{name}.json"
            record = json.loads(record_path.read_text())
            record.pop("execution")
            record["worktree"].pop("git_dir")
            record["worktree"]["created_by_dbsctr"] = True
            record.update({"state": "completed", "completed_at": "2026-01-01T00:00:00Z"})
            record_path.write_text(json.dumps(record))
            (repo / ".git/dbsctr/worktrees" / record["worktree"]["id"] / "active").unlink()
            if dirty:
                (worktree / "dirty.txt").write_text("dirty\n")
            return worktree

        clean = completed_worktree(self.repo, "global-clean")
        escaped = completed_worktree(
            self.repo, "global-outside", worktree_root=Path(self.temp.name) / "outside-worktrees")
        second = Path(self.temp.name) / "second"
        second.mkdir()
        subprocess.run(["git", "init"], cwd=second, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=second, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=second, check=True)
        (second / "tracked.txt").write_text("base\n")
        artifacts = second / "docs/specs/test"
        artifacts.mkdir(parents=True)
        for name in ("README.md", "BACKLOG.md", "CHANGELOG.md"):
            (artifacts / name).write_text("base\n")
        subprocess.run(["git", "add", "."], cwd=second, check=True)
        subprocess.run(["git", "commit", "-m", "base"], cwd=second, check=True, capture_output=True)
        dirty = completed_worktree(second, "global-dirty", dirty=True)

        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (registry / "escape").symlink_to(outside, target_is_directory=True)
        # --all also discovers configured roots; keep this fixture's scope private.
        config = Path(self.temp.name) / "config"
        config.mkdir()
        env = {**isolated_env(), "DBSCTR_WORKTREE_ROOT": str(registry),
               "XDG_CONFIG_HOME": str(config)}
        inventory = json.loads(run(self.repo, "worktree-list", "--all", "--json", env=env).stdout)
        self.assertEqual(inventory["coverage"]["repositories_seen"], 2)
        self.assertTrue(all(item["disposition"].startswith("retained_") for item in inventory["items"]))
        self.assertNotIn(str(self.temp.name), json.dumps(inventory))

        result = run(self.repo, "cleanup", "--completed", "--all", env=env, ok=False)
        self.assertIn("retired", result.stderr)
        self.assertTrue(clean.exists())
        self.assertTrue(dirty.exists())
        self.assertTrue(escaped.exists())
        self.assertNotIn(str(self.temp.name), result.stdout + result.stderr)

    def test_retired_cleanup_does_not_repair_invalid_identity(self):
        self.start()
        record = json.loads(self.record_path().read_text())
        record["worktree"]["git_dir"] = "../outside"
        self.record_path().write_text(json.dumps(record))
        before = self.record_path().read_bytes()
        result = run(self.repo, "cleanup", "--cycle-id", "cycle-1", "--now", ok=False)
        self.assertIn("retired", result.stderr)
        self.assertEqual(self.record_path().read_bytes(), before)
        self.assertTrue(self.repo.is_dir())

    def test_retired_cleanup_preserves_interrupted_cleanup_markers(self):
        self.start()
        record_path = self.record_path()
        record = json.loads(record_path.read_text())
        record.update({"state": "completed", "completed_at": "2026-01-01T00:00:00Z"})
        for marker in ("removing_worktree", "worktree_removed", "evidence_parked"):
            record["cleanup"] = {"state": marker, "branch": record["worktree"]["branch"]}
            record_path.write_text(json.dumps(record))
            before = record_path.read_bytes()
            result = run(self.repo, "cleanup", "--cycle-id", "cycle-1", "--now", ok=False)
            self.assertIn("retired", result.stderr)
            self.assertEqual(record_path.read_bytes(), before)
            self.assertTrue(self.repo.is_dir())

    def test_cleanup_rejects_low_level_or_drifted_worktree(self):
        self.start()
        record_path = self.record_path()
        record = json.loads(record_path.read_text())
        record.update({"state": "completed", "completed_at": "2026-01-01T00:00:00Z"})
        record_path.write_text(json.dumps(record))
        result = run(self.repo, "cleanup", "--cycle-id", "cycle-1", "--now", ok=False)
        self.assertIn("retired", result.stderr)

        record["worktree"]["created_by_dbsctr"] = True
        record_path.write_text(json.dumps(record))
        other = Path(self.temp.name) / "other"
        subprocess.run(["git", "worktree", "add", "-b", "other", str(other), "HEAD"],
                       cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "switch", "-c", "drift"], cwd=self.repo, check=True,
                       capture_output=True)
        result = run(other, "cleanup", "--cycle-id", "cycle-1", "--now", ok=False)
        self.assertIn("retired", result.stderr)

    def test_audit_reads_fixed_commit_and_excludes_dirty_overlay(self):
        built_from = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                                    text=True, capture_output=True).stdout.strip()
        incomplete = self.repo / "docs/specs/incomplete"
        incomplete.mkdir(parents=True)
        (incomplete / "README.md").write_text("# Incomplete\n")
        graph = self.repo / "graphify-out"
        graph.mkdir()
        (graph / "GRAPH_REPORT.md").write_text(f"Built from commit: `{built_from}`\n")
        old_name = self.repo / "old name.txt"
        old_name.write_text("rename fixture\n")
        subprocess.run(["git", "add", "docs/specs/incomplete", "graphify-out", "old name.txt"], cwd=self.repo,
                       check=True)
        subprocess.run(["git", "commit", "-m", "audit fixture"], cwd=self.repo, check=True,
                       capture_output=True)
        audited = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                                 text=True, capture_output=True).stdout.strip()
        (incomplete / "BACKLOG.md").write_text("dirty overlay\n")
        subprocess.run(["git", "mv", "old name.txt", "new name.txt"], cwd=self.repo, check=True)
        index_mtime = (self.git_admin / "index").stat().st_mtime_ns
        result = json.loads(run(self.repo, "audit", "--commit", audited, "--json").stdout)
        self.assertEqual(result["commit"], audited)
        self.assertIn("docs/specs/incomplete/BACKLOG.md", result["dirty_overlay_excluded"])
        self.assertIn("old name.txt", result["dirty_overlay_excluded"])
        self.assertIn("new name.txt", result["dirty_overlay_excluded"])
        self.assertEqual((self.git_admin / "index").stat().st_mtime_ns, index_mtime)
        findings = {(item["code"], item["path"]) for item in result["findings"]}
        self.assertFalse(any(code == "missing_context_ticket" for code, _path in findings))
        self.assertIn(("missing_lifecycle_artifact", "docs/specs/incomplete/CHANGELOG.md"), findings)
        self.assertIn(("stale_graph", "graphify-out/GRAPH_REPORT.md"), findings)
        self.assertIn(("missing_graph_receipt", "graphify-out/graph.receipt.json"), findings)

    def test_audit_accepts_canonical_backlog(self):
        base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                              text=True, capture_output=True).stdout.strip()
        context = self.repo / "docs/specs/canonical"
        context.mkdir(parents=True)
        (context / "README.md").write_text("# Canonical\n")
        (context / "CHANGELOG.md").write_text("# Changelog\n")
        (context / "BACKLOG.md").write_text(
            "# Backlog\n\n## Active\n\n"
            "| id | title | priority | status | depends_on | owns | reads | parallel_safe | reason | effort | validation |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|\n\n"
            "## Completed\n\n| id | outcome | completed | commit |\n|---|---|---|---|\n"
            f"| CAN-1 | Shipped | 2026-01-01 | `{base[:7]}` |\n"
        )
        replacement_path = self.repo / "replacement-backlog.md"
        replacement_path.write_text("# Replaced\n")
        subprocess.run(["git", "add", "docs/specs/canonical", "replacement-backlog.md"],
                       cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "canonical backlog"], cwd=self.repo, check=True,
                       capture_output=True)
        original = subprocess.run(["git", "rev-parse", "HEAD:docs/specs/canonical/BACKLOG.md"],
                                  cwd=self.repo, check=True, text=True,
                                  capture_output=True).stdout.strip()
        replacement = subprocess.run(["git", "rev-parse", "HEAD:replacement-backlog.md"],
                                     cwd=self.repo, check=True, text=True,
                                     capture_output=True).stdout.strip()
        subprocess.run(["git", "replace", original, replacement], cwd=self.repo, check=True)

        result = json.loads(run(self.repo, "audit", "--json").stdout)
        self.assertEqual([], [item for item in result["findings"]
                              if item.get("context") == "canonical"])

    def test_audit_reports_deterministic_backlog_findings_from_commit(self):
        context = self.repo / "docs/specs/broken"
        context.mkdir(parents=True)
        (context / "README.md").write_text("# Broken\n")
        (context / "CHANGELOG.md").write_text("# Changelog\n")
        (context / "BACKLOG.md").write_text(
            "# Broken\n\n## Active\n\n"
            "| id | title | priority | status | depends_on | owns | reads | parallel_safe | reason | effort | validation |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|\n"
            "| SAME | First | high | done | - | x | y | no | stale | S | audit |\n"
            "| SAME | Second | high | pending | - | x | y | no | duplicate | S | audit |\n"
            "| SAME | malformed |\n\n"
            "## Completed\n\n| id | outcome | completed | commit |\n|---|---|---|---|\n"
            "| SAME | Broken | 2026-1-1 | `deadbee` |\n"
        )
        subprocess.run(["git", "add", "docs/specs/broken"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "broken backlog"], cwd=self.repo, check=True,
                       capture_output=True)
        audited = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                                 text=True, capture_output=True).stdout.strip()
        (context / "BACKLOG.md").write_text("dirty replacement\n")

        result = json.loads(run(self.repo, "audit", "--commit", audited, "--json").stdout)
        findings = [item for item in result["findings"] if item.get("context") == "broken"]
        self.assertEqual([], findings)

    def test_audit_assigns_missing_sections_to_document_line_one(self):
        context = self.repo / "docs/specs/missing_sections"
        context.mkdir(parents=True)
        for name, content in (("README.md", "# Missing\n"), ("BACKLOG.md", "# Backlog\n"),
                              ("CHANGELOG.md", "# Changelog\n")):
            (context / name).write_text(content)
        subprocess.run(["git", "add", "docs/specs/missing_sections"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "missing backlog sections"], cwd=self.repo,
                       check=True, capture_output=True)

        result = json.loads(run(self.repo, "audit", "--json").stdout)
        findings = [item for item in result["findings"]
                    if item.get("context") == "missing_sections"]
        self.assertEqual([], findings)

    def test_audit_flags_unverifiable_graph_metadata(self):
        graph = self.repo / "graphify-out"
        graph.mkdir()
        (graph / "GRAPH_REPORT.md").write_text("Built from commit: `abc`\n")
        subprocess.run(["git", "add", "graphify-out"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "bad graph marker"], cwd=self.repo, check=True,
                       capture_output=True)
        result = json.loads(run(self.repo, "audit", "--json").stdout)
        self.assertIn("unverified_graph_freshness", {item["code"] for item in result["findings"]})

    def test_audit_accepts_receipted_graph_only_descendant(self):
        adapter = self.repo / "scripts/graphify"
        adapter.parent.mkdir()
        adapter.write_text("#!/bin/sh\nexit 0\n")
        adapter.chmod(0o755)
        subprocess.run(["git", "add", "scripts/graphify"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "adapter"], cwd=self.repo,
                       check=True, capture_output=True)
        source = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                                check=True, capture_output=True).stdout.strip()
        adapter_blob = subprocess.run(
            ["git", "rev-parse", "HEAD:scripts/graphify"], cwd=self.repo, text=True,
            check=True, capture_output=True).stdout.strip()
        graph = self.repo / "graphify-out"
        graph.mkdir()
        report = f"Built from commit: `{source}`\n"
        manifest = '{"schema_version":1}\n'
        (graph / "GRAPH_REPORT.md").write_text(report)
        (graph / "manifest.json").write_text(manifest)
        (graph / "graph.receipt.json").write_text(json.dumps({
            "schema_version": 1, "command_contract": "dbsctr-batch-graphify-v1",
            "batch_id": "batch-1", "source_head": source,
            "adapter": {"adapter": "scripts/graphify", "version": "0.9.50", "blob": adapter_blob},
            "output_files": ["GRAPH_REPORT.md", "manifest.json"],
            "manifest_sha256": hashlib.sha256(manifest.encode()).hexdigest(),
            "output_sha256": {"GRAPH_REPORT.md": hashlib.sha256(report.encode()).hexdigest(),
                              "manifest.json": hashlib.sha256(manifest.encode()).hexdigest()},
            "created_at": "2026-08-25T00:00:00Z",
        }))
        subprocess.run(["git", "add", "graphify-out"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "graph only"], cwd=self.repo,
                       check=True, capture_output=True)
        result = json.loads(run(self.repo, "audit", "--json").stdout)
        self.assertFalse(result["graph"]["stale"])
        self.assertFalse({"stale_graph", "invalid_graph_receipt"}.intersection(
            item["code"] for item in result["findings"]))

    def test_audit_reports_non_utf8_dirty_filename(self):
        raw = os.fsencode(self.repo) + b"/bad-\xff"
        try:
            descriptor = os.open(raw, os.O_WRONLY | os.O_CREAT, 0o600)
        except OSError as error:
            self.skipTest(f"filesystem rejects non-UTF-8 names: {error}")
        os.close(descriptor)
        result = json.loads(run(self.repo, "audit", "--json").stdout)
        self.assertIn(b"bad-\xff", [os.fsencode(path) for path in result["dirty_overlay_excluded"]])

    def test_inspect_reads_only_the_resolved_commit_and_reports_overlay(self):
        (self.repo / "tracked.txt").write_text("committed needle\n")
        (self.repo / "nested").mkdir()
        (self.repo / "nested" / "match.txt").write_text("needle twice: needle\n")
        (self.repo / "binary.bin").write_bytes(b"\0binary")
        subprocess.run(["git", "add", "tracked.txt", "nested", "binary.bin"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "inspect fixture"], cwd=self.repo, check=True,
                       capture_output=True)
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, text=True,
                                capture_output=True).stdout.strip()
        (self.repo / "tracked.txt").write_text("dirty overlay\n")

        read = json.loads(run(
            self.repo, "inspect", "--commit", "HEAD", "--action", "read", "--path", "tracked.txt", "--json"
        ).stdout)
        self.assertEqual(read["commit"], commit)
        self.assertEqual(read["content"], "committed needle\n")
        self.assertIn("tracked.txt", read["dirty_overlay_excluded"])
        self.assertFalse(read["truncated"])

        binary = json.loads(run(
            self.repo, "inspect", "--commit", commit, "--action", "read", "--path", "binary.bin", "--json"
        ).stdout)
        self.assertTrue(binary["binary"])
        self.assertNotIn("content", binary)

        metadata = json.loads(run(
            self.repo, "inspect", "--commit", commit, "--action", "object", "--path", "tracked.txt", "--json"
        ).stdout)
        self.assertEqual(metadata["type"], "blob")
        self.assertEqual(metadata["size"], len("committed needle\n"))

        search = json.loads(run(
            self.repo, "inspect", "--commit", commit, "--action", "search", "--query", "needle", "--json"
        ).stdout)
        self.assertEqual([item["path"] for item in search["matches"]], ["nested/match.txt", "tracked.txt"])

    def test_inspect_rejects_unsafe_paths_and_has_deterministic_continuations(self):
        (self.repo / "many").mkdir()
        for index in range(3):
            (self.repo / "many" / f"{index}.txt").write_text(f"line {index}\n")
        subprocess.run(["git", "add", "many"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "tree fixture"], cwd=self.repo, check=True,
                       capture_output=True)
        first = json.loads(run(
            self.repo, "inspect", "--action", "tree", "--path", "many", "--limit", "2", "--json"
        ).stdout)
        self.assertEqual([item["path"] for item in first["entries"]], ["many/0.txt", "many/1.txt"])
        self.assertEqual(first["continuation"], {"cursor": 2})
        second = json.loads(run(
            self.repo, "inspect", "--action", "tree", "--path", "many", "--limit", "2", "--cursor", "2", "--json"
        ).stdout)
        self.assertEqual([item["path"] for item in second["entries"]], ["many/2.txt"])
        self.assertIsNone(second["continuation"])
        for path in ("/etc/passwd", "../tracked.txt", "many/../0.txt", "bad\npath"):
            result = run(
                self.repo, "inspect", "--action", "read", "--path", path, "--json", ok=False
            )
            self.assertIn("unsafe path", result.stderr)

    def test_inspect_bounds_scopes_and_validates_action_arguments(self):
        (self.repo / "scope").mkdir()
        (self.repo / "scope" / "literal.txt").write_text("a.b\nneedle\n")
        (self.repo / "outside.txt").write_text("needle\n")
        (self.repo / "large.txt").write_bytes(b"needle\n" + b"x" * (4 * 1024 * 1024))
        subprocess.run(["git", "add", "scope", "outside.txt", "large.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "inspect bounds fixture"], cwd=self.repo, check=True,
                       capture_output=True)

        root = json.loads(run(self.repo, "inspect", "--action", "tree", "--json").stdout)
        self.assertIn("scope", [item["path"] for item in root["entries"]])
        scoped = json.loads(run(
            self.repo, "inspect", "--action", "search", "--path", "scope", "--query", "needle", "--json"
        ).stdout)
        self.assertEqual([item["path"] for item in scoped["matches"]], ["scope/literal.txt"])
        literal = json.loads(run(
            self.repo, "inspect", "--action", "search", "--query", "a.b", "--json"
        ).stdout)
        self.assertEqual([item["path"] for item in literal["matches"]], ["scope/literal.txt"])
        self.assertEqual(json.loads(run(
            self.repo, "inspect", "--action", "search", "--query", "a.b*", "--json"
        ).stdout)["matches"], [])

        for args, message in (
            (("--action", "read", "--path", "large.txt"), "4194304"),
            (("--action", "tree", "--limit", "101"), "tree limit"),
            (("--action", "search", "--query", "needle", "--excerpt", "2049"), "excerpt limit"),
            (("--action", "object", "--query", "needle"), "not valid"),
            (("--action", "read", "--path", "tracked.txt", "--cursor", "1"), "not valid"),
            (("--action", "tree", "--cursor", "999"), "cursor is outside"),
        ):
            result = run(self.repo, "inspect", *args, "--json", ok=False)
            self.assertIn(message, result.stderr)

    def test_inspect_disables_replacements_and_preserves_utf8_byte_boundaries(self):
        (self.repo / "original.txt").write_text("original\n")
        (self.repo / "replacement.txt").write_text("replacement\n")
        (self.repo / "unicode.txt").write_text("a" * 32767 + "é" + "z\n")
        (self.repo / "excerpt.txt").write_text("ééé needle\n")
        subprocess.run(["git", "add", "original.txt", "replacement.txt", "unicode.txt", "excerpt.txt"],
                       cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "replacement fixture"], cwd=self.repo, check=True,
                       capture_output=True)
        original = subprocess.run(["git", "rev-parse", "HEAD:original.txt"], cwd=self.repo, check=True,
                                  text=True, capture_output=True).stdout.strip()
        replacement = subprocess.run(["git", "rev-parse", "HEAD:replacement.txt"], cwd=self.repo, check=True,
                                     text=True, capture_output=True).stdout.strip()
        subprocess.run(["git", "replace", original, replacement], cwd=self.repo, check=True)

        read = json.loads(run(
            self.repo, "inspect", "--action", "read", "--path", "original.txt", "--json"
        ).stdout)
        self.assertEqual(read["content"], "original\n")
        first = json.loads(run(
            self.repo, "inspect", "--action", "read", "--path", "unicode.txt", "--json"
        ).stdout)
        self.assertEqual(first["continuation"], {"offset": 32767})
        second = json.loads(run(
            self.repo, "inspect", "--action", "read", "--path", "unicode.txt",
            "--offset", "32767", "--limit", "3", "--json"
        ).stdout)
        self.assertEqual(second["content"], "éz")
        invalid = run(
            self.repo, "inspect", "--action", "read", "--path", "unicode.txt",
            "--offset", "32768", "--json", ok=False,
        )
        self.assertIn("UTF-8 boundary", invalid.stderr)

        excerpt = json.loads(run(
            self.repo, "inspect", "--action", "search", "--path", "excerpt.txt",
            "--query", "needle", "--excerpt", "5", "--json",
        ).stdout)["matches"][0]
        self.assertEqual(excerpt["excerpt"], "éé")
        self.assertTrue(excerpt["excerpt_truncated"])

    def test_inspect_bounds_dirty_overlay_reporting(self):
        for index in range(101):
            (self.repo / f"dirty-{index:03}.txt").write_text("dirty\n")
        result = json.loads(run(self.repo, "inspect", "--action", "tree", "--json").stdout)
        self.assertEqual(len(result["dirty_overlay_excluded"]), 100)
        self.assertEqual(result["dirty_overlay_total"], 101)
        self.assertTrue(result["dirty_overlay_truncated"])

    def test_inspect_bounds_overlay_bytes_and_reports_both_rename_paths(self):
        (self.repo / "tracked.txt").rename(self.repo / "renamed.txt")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True)
        renamed = json.loads(run(self.repo, "inspect", "--action", "tree", "--json").stdout)
        self.assertIn("tracked.txt", renamed["dirty_overlay_excluded"])
        self.assertIn("renamed.txt", renamed["dirty_overlay_excluded"])

        subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        nested = self.repo
        for character in "abcd":
            nested /= character * 150
            nested.mkdir()
        for index in range(100):
            (nested / f"{index:03}-{'x' * 180}").write_text("dirty\n")
        bounded = json.loads(run(self.repo, "inspect", "--action", "tree", "--json").stdout)
        self.assertEqual(bounded["dirty_overlay_total"], 100)
        self.assertLess(len(bounded["dirty_overlay_excluded"]), 100)
        self.assertTrue(bounded["dirty_overlay_truncated"])

    def test_profile_change_requires_plan_update_before_commit(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        profile = self.repo / "docs/specs/test/README.md"
        profile.write_text("new profile\n")
        self.record_gate("domain", paths=("docs/specs/test/README.md",))
        run(
            self.repo, "gate-commit", "--message", "profile", "--gates", "domain",
            "--paths", "docs/specs/test/README.md",
        )
        record = json.loads(self.record_path().read_text())
        plan = {"profile": "docs/specs/test/README.md", "gates": {
            name: {key: value for key, value in gate.items() if key in ("applicability", "reason")}
            for name, gate in record["gates"].items()
        }}
        (self.repo / "tracked.txt").write_text("change\n")
        self.record_gate("domain", paths=("tracked.txt",))
        result = run(
            self.repo, "gate-commit", "--message", "change", "--gates", "domain",
            "--paths", "tracked.txt", ok=False,
        )
        self.assertIn("dbsctrctl update-plan --plan <plan>", result.stderr)
        run(self.repo, "update-plan", "--plan", "-", input_text=json.dumps(plan))
        run(
            self.repo, "gate-commit", "--message", "change", "--gates", "domain",
            "--paths", "tracked.txt",
        )
        changelog = self.repo / "docs/specs/test/CHANGELOG.md"
        changelog.write_text("completed\n")
        self.record_gate("domain", paths=("docs/specs/test/CHANGELOG.md",))
        run(
            self.repo, "gate-commit", "--message", "changelog", "--gates", "domain",
            "--paths", "docs/specs/test/CHANGELOG.md",
        )
        run(
            self.repo, "review-artifact", "README", "--result", "changed", "--reason", "profile",
            "--path", "docs/specs/test/README.md",
        )
        run(self.repo, "review-artifact", "BACKLOG", "--result", "unchanged", "--reason", "accurate")
        run(
            self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md",
        )
        self.pass_gates()
        run(self.repo, "final-push")

    def test_plan_update_adopts_only_unrecorded_profile_commit(self):
        self.start()
        (self.repo / "tracked.txt").write_text("recorded behavior\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(
            self.repo, "gate-commit", "--message", "recorded", "--gates", "domain",
            "--paths", "tracked.txt",
        )
        record = json.loads(self.record_path().read_text())
        gate_entry = record["commits"][0]
        plan = {"profile": "docs/specs/test/README.md", "gates": {
            name: {key: value for key, value in gate.items() if key in ("applicability", "reason")}
            for name, gate in record["gates"].items()
        }}
        profile = self.repo / "docs/specs/test/README.md"
        profile.write_text("committed profile update\n")
        subprocess.run(["git", "add", str(profile)], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "profile update"], cwd=self.repo,
                       check=True, capture_output=True)
        profile_commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
            capture_output=True, check=True).stdout.strip()
        run(self.repo, "update-plan", "--plan", "-", input_text=json.dumps(plan))
        self.assertEqual(json.loads(self.record_path().read_text())["commits"], [
            gate_entry,
            {"id": profile_commit, "gates": []},
        ])

        (self.repo / "tracked.txt").write_text("unrecorded behavior\n")
        subprocess.run(["git", "commit", "-am", "unrecorded behavior"], cwd=self.repo,
                       check=True, capture_output=True)
        rejected = run(
            self.repo, "update-plan", "--plan", "-", input_text=json.dumps(plan), ok=False)
        self.assertIn("changes more than the Engineering Profile", rejected.stderr)

    def test_plan_update_rejects_corrupt_recorded_lineage(self):
        self.start()
        (self.repo / "tracked.txt").write_text("recorded behavior\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(
            self.repo, "gate-commit", "--message", "recorded", "--gates", "domain",
            "--paths", "tracked.txt",
        )
        record = json.loads(self.record_path().read_text())
        plan = {"profile": "docs/specs/test/README.md", "gates": {
            name: {key: value for key, value in gate.items() if key in ("applicability", "reason")}
            for name, gate in record["gates"].items()
        }}
        record["commits"].append(record["commits"][0])
        self.record_path().write_text(json.dumps(record))
        duplicate = run(
            self.repo, "update-plan", "--plan", "-", input_text=json.dumps(plan), ok=False)
        self.assertIn("contain a duplicate", duplicate.stderr)

        record["commits"] = [{"id": "a" * 40, "gates": ["domain"]}]
        self.record_path().write_text(json.dumps(record))
        missing = run(
            self.repo, "update-plan", "--plan", "-", input_text=json.dumps(plan), ok=False)
        self.assertIn("missing from first-parent lineage", missing.stderr)

    def test_artifact_check_and_gate_transition_validation(self):
        self.start()
        self.assertNotEqual(run(self.repo, "check", "artifacts", ok=False).returncode, 0)
        run(self.repo, "review-artifact", "README", "--result", "unchanged", "--reason", "still accurate")
        run(self.repo, "review-artifact", "BACKLOG", "--result", "unchanged", "--reason", "tracked")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "unchanged", "--reason", "pending completion")
        run(self.repo, "check", "artifacts")
        run(self.repo, "set-gate", "domain", "--result", "not_run", ok=False)
        run(self.repo, "set-gate", "domain", "--result", "passed", ok=False)
        run(self.repo, "set-gate", "release", "--result", "passed", ok=False)
        run(
            self.repo, "approve-exception", "contract", "--kind", "deferred",
            "--rationale", "too early", "--owner", "owner",
            "--review-condition", "later", ok=False,
        )
        run(
            self.repo, "set-applicability", "operate", "--value", "not_applicable",
            "--reason", "no runtime", ok=False,
        )
        run(self.repo, "set-gate", "operate", "--result", "passed", "--evidence", "x", ok=False)
        self.record_gate("domain", 1)
        run(
            self.repo, "approve-exception", "domain", "--kind", "deferred",
            "--rationale", "approved later", "--owner", "owner",
            "--review-condition", "next cycle",
        )
        self.record_gate("domain", 1)
        record = json.loads(self.record_path().read_text())
        self.assertNotIn("exception", record["gates"]["domain"])

    def test_changed_artifact_review_rejects_wrong_context_path(self):
        self.start()
        result = run(
            self.repo, "review-artifact", "CHANGELOG", "--result", "changed",
            "--reason", "wrong file", "--path", "tracked.txt", ok=False,
        )
        self.assertIn("docs/specs/test/CHANGELOG.md", result.stderr)

    def test_cycle_fragment_review_before_commit_and_publication(self):
        self.start_remote_cycle()
        self.review_artifacts()
        fragment = "docs/specs/test/changelog.d/cycle-1.md"
        (self.repo / fragment).parent.mkdir()
        (self.repo / fragment).write_text("Cycle result and evidence.\n")
        review = ["review-artifact", "CHANGELOG", "--result", "changed", "--reason", "entry", "--path"]
        for bad in ("cycle-2.md", "CYCLE-1.md", "./cycle-1.md", "../changelog.d/cycle-1.md"):
            run(self.repo, *review, "docs/specs/test/changelog.d/" + bad, ok=False)
        run(self.repo, *review, fragment)
        self.record_gate("domain", paths=(fragment,))
        run(self.repo, "gate-commit", "--message", "entry", "--gates", "domain", "--paths", fragment)
        self.pass_gates()
        run(self.repo, "final-push")
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["artifact_reviews"]["CHANGELOG"]["path"], fragment)
        self.assertEqual(record["state"], "completed")

    def test_selected_changelog_cannot_be_reverted_at_gate_commit(self):
        self.start()
        entry = "docs/specs/test/CHANGELOG.md"
        (self.repo / entry).write_text("cycle change\n")
        self.record_gate("domain", paths=(entry,))
        commit = ["gate-commit", "--message", "entry", "--gates", "domain", "--paths", entry]
        run(self.repo, *commit)
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed",
            "--reason", "entry", "--path", entry)
        before = self.record_path().read_bytes()
        (self.repo / entry).write_text("base\n")
        self.record_gate("domain", paths=(entry,))
        self.assertIn("CHANGELOG", run(self.repo, *commit, ok=False).stderr)
        self.assertEqual(json.loads(before)["commits"], json.loads(self.record_path().read_bytes())["commits"])

    def test_changelog_review_refuses_missing_and_symlinked_files(self):
        self.start()
        entry = "docs/specs/test/CHANGELOG.md"
        (self.repo / entry).unlink()
        review = ["review-artifact", "CHANGELOG", "--result", "changed", "--reason", "entry", "--path", entry]
        run(self.repo, *review, ok=False)
        (self.repo / entry).symlink_to("README.md")
        run(self.repo, *review, ok=False)
        (self.repo / "docs/specs/test/changelog.d").symlink_to(".", target_is_directory=True)
        (self.repo / "docs/specs/test/cycle-1.md").write_text("aliased\n")
        run(self.repo, *review[:-1], "docs/specs/test/changelog.d/cycle-1.md", ok=False)

    def test_changed_changelog_index_cannot_be_silently_replaced(self):
        self.start()
        path = "docs/specs/test/CHANGELOG.md"
        review = ["review-artifact", "CHANGELOG", "--result", "changed", "--reason", "entry", "--path", path]
        run(self.repo, *review, ok=False)
        (self.repo / path).write_text("staged entry\n")
        subprocess.run(["git", "add", path], cwd=self.repo, check=True)
        (self.repo / path).write_text("unstaged entry\n")
        run(self.repo, *review)
        self.record_gate("domain", paths=(path,))
        before = subprocess.check_output(["git", "write-tree"], cwd=self.repo)
        result = run(self.repo, "gate-commit", "--message", "fixture", "--gates", "domain", "--paths", path,
                     ok=False)
        self.assertIn("staged CHANGELOG", result.stderr)
        self.assertEqual(before, subprocess.check_output(["git", "write-tree"], cwd=self.repo))

    def test_reconciliation_cannot_credit_an_incoming_only_changelog(self):
        other = self.start_remote_cycle()
        name = "docs/specs/test/CHANGELOG.md"
        (self.repo / "tracked.txt").write_text("owned change\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "owned change", "--gates", "domain", "--paths", "tracked.txt")
        for gate in ("behavior", "spec", "contract", "test_driven_implementation", "refactor"):
            self.record_gate(gate)
        (other / name).write_text("another cycle\n")
        subprocess.run(["git", "commit", "-am", "another cycle"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        run(self.repo, "reconcile-target", "--mode", "prepare", "--json")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "entry", "--path", name)
        self.record_gate("review_integrate", paths=(name,))
        rejected = run(self.repo, "gate-commit", "--message", "integrate", "--gates", "review_integrate",
                       "--paths", name, ok=False)
        self.assertIn("incoming target", rejected.stderr)
        self.assertTrue((self.git_admin / "MERGE_HEAD").exists())

    def test_final_push_refuses_no_upstream(self):
        self.start()
        self.review_artifacts()
        self.pass_gates()
        run(self.repo, "final-push", ok=False)

    def test_final_push_refuses_dirty_worktree(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        self.review_artifacts()
        self.pass_gates()
        (self.repo / "tracked.txt").write_text("dirty\n")
        run(self.repo, "final-push", ok=False)

    def test_gate_commit_refuses_unrelated_staged_paths(self):
        self.start()
        (self.repo / "tracked.txt").write_text("wanted\n")
        self.record_gate("domain", paths=("tracked.txt",))
        (self.repo / "other.txt").write_text("base\n")
        subprocess.run(["git", "add", "other.txt"], cwd=self.repo, check=True)
        run(self.repo, "gate-commit", "--message", "wanted", "--gates", "domain", "--paths", "tracked.txt", ok=False)

    def test_gate_commit_accepts_explicit_new_file(self):
        self.start()
        (self.repo / "new.txt").write_text("new\n")
        self.record_gate("domain", paths=("new.txt",))
        result = run(self.repo, "gate-commit", "--message", "new file", "--gates", "domain", "--paths", "new.txt")
        self.assertEqual(len(result.stdout.strip()), 40)
        tracked = subprocess.run(
            ["git", "ls-files", "new.txt"], cwd=self.repo, check=True, text=True, capture_output=True
        ).stdout.strip()
        self.assertEqual(tracked, "new.txt")

    def ignored_tracked_fixture(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.repo, text=True)

        owned, neighbor = "samples/owned.txt", "samples/local.txt"
        (self.repo / "samples").mkdir()
        (self.repo / owned).write_text("original\n")
        git("add", "--", owned)
        (self.repo / ".gitignore").write_text("/samples/\n")
        git("add", "--", ".gitignore")
        git("commit", "-m", "ignore parent after tracking exact path")
        self.start()
        (self.repo / owned).write_text("updated\n")
        (self.repo / neighbor).write_text("local only\n")
        return git, owned, neighbor

    def test_gate_commit_accepts_explicit_tracked_file_under_ignored_parent(self):
        git, owned, neighbor = self.ignored_tracked_fixture()
        self.record_gate("domain", paths=(owned,))
        before = git("rev-parse", "HEAD").strip()
        commit = run(self.repo, "gate-commit", "--message", "edit tracked file",
                     "--gates", "domain", "--paths", owned).stdout.strip()
        self.assertEqual(git("diff", "--name-only", before, commit).splitlines(), [owned])
        self.assertEqual(git("show", f"{commit}:{owned}"), "updated\n")
        self.assertEqual(git("show", f"{commit}:.gitignore"), "/samples/\n")
        self.assertEqual(git("ls-files", "--", neighbor), "")
        self.assertEqual((self.repo / neighbor).read_text(), "local only\n")
        self.assertEqual(json.loads(self.record_path().read_text())["commits"],
                         [{"id": commit, "gates": ["domain"]}])

    def test_gate_commit_mixes_prestaged_ignored_tracked_edit_and_new_file(self):
        git, owned, neighbor = self.ignored_tracked_fixture()
        git("add", "-u", "--", owned)
        new = "new.txt"
        (self.repo / new).write_text("new\n")
        self.record_gate("domain", paths=(owned, new))
        commit = run(self.repo, "gate-commit", "--message", "mixed paths",
                     "--gates", "domain", "--paths", owned, new).stdout.strip()
        self.assertEqual(git("diff", "--name-only", f"{commit}^", commit).splitlines(), [new, owned])
        self.assertEqual(git("show", f"{commit}:{owned}"), "updated\n")
        self.assertEqual(git("show", f"{commit}:{new}"), "new\n")
        self.assertEqual(git("ls-files", "--", neighbor), "")

    def test_gate_evidence_refuses_ignored_neighbor_even_when_staged(self):
        git, owned, neighbor = self.ignored_tracked_fixture()
        for staged in (False, True):
            with self.subTest(staged=staged):
                if staged:
                    git("add", "-f", "--", neighbor)
                before = git("write-tree")
                record = self.record_path().read_bytes()
                result = run(self.repo, "record-evidence", "domain", "--authority", "test",
                             "--path", owned, "--path", neighbor, "--", sys.executable,
                             "-c", "pass", ok=False)
                self.assertIn("path is ignored", result.stderr)
                self.assertEqual(git("write-tree"), before)
                self.assertEqual(self.record_path().read_bytes(), record)

    def test_gate_commit_refuses_ignored_tracked_edit_with_stale_evidence_or_unrelated_staging(self):
        git, owned, _ = self.ignored_tracked_fixture()
        self.record_gate("domain", paths=(owned,))
        head = git("rev-parse", "HEAD")
        record = self.record_path().read_bytes()
        for stale in (True, False):
            with self.subTest(stale=stale):
                (self.repo / owned).write_text("unvalidated\n" if stale else "updated\n")
                if not stale:
                    (self.repo / "other.txt").write_text("unrelated\n")
                    git("add", "--", "other.txt")
                index = git("write-tree")
                result = run(self.repo, "gate-commit", "--message", "must refuse",
                             "--gates", "domain", "--paths", owned, ok=False)
                self.assertIn("evidence paths changed" if stale else "unrelated staged paths", result.stderr)
                self.assertEqual(git("write-tree"), index)
                self.assertEqual(git("rev-parse", "HEAD"), head)
                self.assertEqual(self.record_path().read_bytes(), record)

    def test_gate_commit_accepts_tracked_deletion_and_nonsecret_source_name(self):
        (self.repo / "test_secret_loader.py").write_text("safe source\n")
        subprocess.run(["git", "add", "test_secret_loader.py"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "fixture"], cwd=self.repo, check=True, capture_output=True)
        self.start()
        (self.repo / "tracked.txt").unlink()
        (self.repo / "test_secret_loader.py").write_text("changed safe source\n")
        self.record_gate("domain", paths=("tracked.txt", "test_secret_loader.py"))
        run(
            self.repo, "gate-commit", "--message", "delete and edit", "--gates", "domain", "--paths",
            "tracked.txt", "test_secret_loader.py",
        )

    def test_final_push_refuses_precycle_ahead_commit(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        # Model retained pre-cycle uncertainty; new registration already refuses it.
        record = json.loads(self.record_path().read_text())
        record["git"]["pre_cycle_ahead_commits"] = [record["git"]["head"]]
        self.record_path().write_text(json.dumps(record))
        (self.repo / "docs/specs/test/CHANGELOG.md").write_text("cycle completion\n")
        self.record_gate("domain", paths=("docs/specs/test/CHANGELOG.md",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain", "--paths",
            "docs/specs/test/CHANGELOG.md")
        self.review_artifacts()
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        result = run(self.repo, "final-push", ok=False)
        self.assertIn("pre-cycle ahead commits", result.stderr)

    def test_final_push_fetches_and_rejects_advanced_target_before_finalizing(self):
        remote = Path(self.temp.name) / "remote.git"
        other = Path(self.temp.name) / "other"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        changelog = self.repo / "docs/specs/test/CHANGELOG.md"
        changelog.write_text("completed\n")
        self.record_gate("domain", paths=("docs/specs/test/CHANGELOG.md",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain", "--paths",
            "docs/specs/test/CHANGELOG.md")
        run(self.repo, "review-artifact", "README", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "BACKLOG", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        subprocess.run(["git", "clone", str(remote), str(other)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "other@example.com"], cwd=other, check=True)
        subprocess.run(["git", "config", "user.name", "Other"], cwd=other, check=True)
        (other / "other.txt").write_text("advance\n")
        subprocess.run(["git", "add", "other.txt"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "advance"], cwd=other, check=True,
                       capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        result = run(self.repo, "final-push", ok=False)
        self.assertIn("delivery target advanced", result.stderr)
        self.assertEqual(json.loads(self.record_path().read_text())["state"], "active")

    def test_final_push_accepts_recorded_linear_target_advance(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        original_baseline = json.loads(self.record_path().read_text())["git"]["head"]
        (self.repo / "integrated.txt").write_text("upstream advance\n")
        subprocess.run(["git", "add", "integrated.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "integrated upstream"], cwd=self.repo,
                       check=True, capture_output=True)
        advance = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                                 text=True, capture_output=True).stdout.strip()
        subprocess.run(["git", "push", "origin", "HEAD:master"], cwd=self.repo, check=True, capture_output=True)
        (self.repo / "tracked.txt").write_text("first gate\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "first gate", "--gates", "domain", "--paths", "tracked.txt")
        changelog = self.repo / "docs/specs/test/CHANGELOG.md"
        changelog.write_text("completed\n")
        self.record_gate("behavior", paths=("docs/specs/test/CHANGELOG.md",))
        run(self.repo, "gate-commit", "--message", "closure", "--gates", "behavior", "--paths",
            "docs/specs/test/CHANGELOG.md")
        run(self.repo, "review-artifact", "README", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "BACKLOG", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        hook = remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        run(self.repo, "final-push", ok=False)
        failed = json.loads(self.record_path().read_text())
        self.assertEqual(failed["state"], "finalizing")
        self.assertEqual(failed["git"]["head"], original_baseline)
        hook.unlink()
        run(self.repo, "final-push")
        record = json.loads(self.record_path().read_text())
        self.assertEqual(record["state"], "completed")
        self.assertEqual(record["git"]["head"], advance)
        self.assertIn("reconciled_at", record["git"])

    def test_reconcile_target_previews_and_prepares_recorded_divergence(self):
        other = self.start_remote_cycle()
        (self.repo / "tracked.txt").write_text("cycle\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain",
            "--paths", "tracked.txt")
        (other / "other.txt").write_text("upstream\n")
        subprocess.run(["git", "add", "other.txt"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "advance"], cwd=other, check=True,
                       capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)

        before = json.loads(self.record_path().read_text())
        preview = json.loads(run(
            self.repo, "reconcile-target", "--mode", "preview", "--json").stdout)
        self.assertEqual(preview["status"], "diverged")
        self.assertEqual(preview["staged_paths"], [])
        self.assertEqual(preview["conflict_paths"], [])
        self.assertFalse((self.git_admin / "MERGE_HEAD").exists())
        self.assertFalse(subprocess.run(["git", "status", "--porcelain"], cwd=self.repo,
                                        text=True, capture_output=True).stdout)

        prepared = json.loads(run(
            self.repo, "reconcile-target", "--mode", "prepare", "--json").stdout)
        self.assertEqual(prepared["status"], "prepared")
        self.assertEqual(prepared["staged_paths"], ["other.txt"])
        self.assertEqual(prepared["conflict_paths"], [])
        self.assertTrue((self.git_admin / "MERGE_HEAD").exists())
        after = json.loads(self.record_path().read_text())
        pending = after.pop("pending_reconciliation")
        self.assertEqual(pending["parents"], prepared["parents"])
        self.assertEqual(after, before)
        resumed = json.loads(run(
            self.repo, "reconcile-target", "--mode", "preview", "--json").stdout)
        self.assertEqual(resumed["status"], "prepared")
        self.assertEqual(resumed["parents"], prepared["parents"])
        (other / "other.txt").write_text("advanced after preparation\n")
        subprocess.run(["git", "commit", "-am", "advance again"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        result = run(self.repo, "reconcile-target", "--json", ok=False)
        self.assertIn("target advanced", result.stderr)
        self.assertIn("git merge --abort", result.stderr)
        self.assertEqual((self.repo / "other.txt").read_text(), "upstream\n")
        subprocess.run(["git", "merge", "--abort"], cwd=self.repo, check=True)
        self.assertEqual(subprocess.check_output(["git", "status", "--porcelain"], cwd=self.repo), b"")
        subprocess.run(["git", "merge", "--no-commit", "--no-ff", "@{upstream}"], cwd=self.repo,
                       check=True, capture_output=True)
        refused = run(self.repo, "reconcile-target", "--json", ok=False)
        self.assertIn("not this cycle's prepared reconciliation", refused.stderr)
        subprocess.run(["git", "merge", "--abort"], cwd=self.repo, check=True)
        new = json.loads(run(self.repo, "reconcile-target", "--mode", "prepare", "--json").stdout)
        self.assertNotEqual(new["parents"][1], prepared["parents"][1])

    def test_reconcile_large_inventory_and_upstream_template(self):
        other = self.start_remote_cycle()
        (self.repo / "tracked.txt").write_text("cycle\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain",
            "--paths", "tracked.txt")
        names = [f"incoming-{i:04}.txt" for i in range(513)] + [".env.template", "inherited.dvc"]
        for name in names:
            (other / name).write_text("PLACEHOLDER=\n" if name == ".env.template" else "upstream\n")
        subprocess.run(["git", "add", "--", *names], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "advance"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        result = json.loads(run(self.repo, "reconcile-target", "--mode", "prepare", "--json").stdout)
        self.assertEqual(result["staged_count"], len(names))
        self.assertLess(len(result["staged_paths"]), len(names))
        detail = json.loads(run(self.repo, "reconcile-target", "--details", "--json").stdout)
        self.assertEqual(detail["staged_paths"], sorted(names))
        self.assertEqual(result["conflict_paths"], [])
        self.record_gate("behavior", paths=(".env.template",))
        (self.repo / ".env.template").write_text("CHANGED=\n")
        result = run(self.repo, "record-evidence", "spec", "--authority", "template",
                     "--path", ".env.template", "--", sys.executable, "-c", "pass", ok=False)
        self.assertIn("refusing possible secret path", result.stderr)
        (self.repo / ".env.template").write_text("PLACEHOLDER=\n")
        for gate in ("spec", "contract", "test_driven_implementation", "refactor", "review_integrate"):
            self.record_gate(gate)
        run(self.repo, "gate-commit", "--message", "review candidate", "--gates", "review_integrate")
        record = json.loads(self.record_path().read_text())
        self.assertNotIn("pending_reconciliation", record)
        review = record["evidence"]["items"][record["gates"]["review_integrate"]["evidence"]]
        self.assertEqual(review["paths"], {})
        self.assertEqual(review["reconciliation"]["parents"], detail["parents"])
        core = runpy.run_path(str(SCRIPT))
        commits = [entry["id"] for entry in record["commits"]]
        base = record["git"]["head"]
        merge = commits[-1]
        target = detail["parents"][1]
        self.assertEqual(core["validate_draft_reconciliation"](
            self.repo, base, target, commits, [merge], merge, record=record), commits)
        # The inherited pointer is deliberately invalid DVC metadata. It must
        # never reach target parsing or native DVC.
        core["require_completion_dvc"](self.repo, record, {"inherited.dvc"})
        review["reconciliation"]["tree"] = "0" * 40
        with self.assertRaisesRegex(RuntimeError, "differs from the reviewed parents or tree"):
            core["validate_draft_reconciliation"](
                self.repo, base, target, commits, [merge], merge, record=record)

    def test_template_provenance_refuses_index_symlink_and_other_secret_names(self):
        other = self.start_remote_cycle()
        (other / ".env.template").write_text("PLACEHOLDER=\n")
        subprocess.run(["git", "add", ".env.template"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "template"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "fetch"], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "checkout", "@{upstream}", "--", ".env.template"], cwd=self.repo, check=True)
        loader = importlib.machinery.SourceFileLoader("template_provenance_test", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        self.assertTrue(module.verified_upstream_template(self.repo, ".env.template"))
        template = self.repo / ".env.template"
        template.write_text("CHANGED=\n")
        subprocess.run(["git", "add", ".env.template"], cwd=self.repo, check=True)
        template.write_text("PLACEHOLDER=\n")
        self.assertFalse(module.verified_upstream_template(self.repo, ".env.template"))
        subprocess.run(["git", "checkout", "@{upstream}", "--", ".env.template"], cwd=self.repo, check=True)
        template.unlink()
        template.symlink_to("tracked.txt")
        self.assertFalse(module.verified_upstream_template(self.repo, ".env.template"))
        for name in (".env", ".env.production", ".env.example", "private.key", "nested/.env.template"):
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "refusing possible secret path"):
                module.safe_paths(self.repo, [name])
        template.unlink()
        subprocess.run(["git", "checkout", "@{upstream}", "--", ".env.template"], cwd=self.repo, check=True)
        (self.git_admin / "MERGE_HEAD").write_bytes(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo))
        self.assertFalse(module.verified_upstream_template(self.repo, ".env.template"))

    def test_reconcile_excessive_inventory_refuses_before_merge(self):
        other = self.start_remote_cycle()
        (self.repo / "tracked.txt").write_text("cycle\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain",
            "--paths", "tracked.txt")
        folder = other / "many"
        folder.mkdir()
        for index in range(8193):
            (folder / str(index)).write_text("x")
        subprocess.run(["git", "add", "many"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "many"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        before = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo)
        result = run(self.repo, "reconcile-target", "--mode", "prepare", "--json", ok=False)
        self.assertIn("path output exceeded bounds", result.stderr)
        self.assertFalse((self.git_admin / "MERGE_HEAD").exists())
        self.assertEqual(before, subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo))
        self.assertEqual(subprocess.check_output(["git", "status", "--porcelain"], cwd=self.repo), b"")

    def test_reconcile_target_preserves_conflicts_for_primary_resolution(self):
        other = self.start_remote_cycle()
        (self.repo / "tracked.txt").write_text("cycle\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain",
            "--paths", "tracked.txt")
        (other / "tracked.txt").write_text("upstream\n")
        subprocess.run(["git", "commit", "-am", "advance"], cwd=other, check=True,
                       capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)

        result = json.loads(run(
            self.repo, "reconcile-target", "--mode", "prepare", "--json").stdout)
        self.assertEqual(result["status"], "conflicts")
        self.assertEqual(result["conflict_paths"], ["tracked.txt"])
        self.assertEqual(result["staged_paths"], ["tracked.txt"])
        self.assertTrue((self.git_admin / "MERGE_HEAD").exists())
        for gate in ("behavior", "spec", "contract", "test_driven_implementation", "refactor"):
            self.record_gate(gate)
        (self.repo / "tracked.txt").write_text("upstream\n")
        subprocess.run(["git", "add", "tracked.txt"], cwd=self.repo, check=True)
        self.record_gate("review_integrate")
        result = run(self.repo, "gate-commit", "--message", "undercovered resolution",
                     "--gates", "review_integrate", ok=False)
        self.assertIn("explicit Review/Integrate path coverage", result.stderr)
        self.record_gate("review_integrate", paths=("tracked.txt",))
        (self.repo / "new.txt").write_text("extra\n")
        subprocess.run(["git", "add", "new.txt"], cwd=self.repo, check=True)
        result = run(self.repo, "gate-commit", "--message", "changed candidate",
                     "--gates", "review_integrate", "--paths", "tracked.txt", ok=False)
        self.assertIn("fresh Review/Integrate", result.stderr)
        self.record_gate("review_integrate", paths=("tracked.txt", "new.txt"))
        run(self.repo, "gate-commit", "--message", "review resolution", "--gates", "review_integrate",
            "--paths", "tracked.txt", "new.txt")

    def test_reconcile_target_supports_recorded_merge_and_repeated_advance(self):
        other = self.start_remote_cycle()
        (self.repo / "tracked.txt").write_text("cycle\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain",
            "--paths", "tracked.txt")
        for gate in ("behavior", "spec", "contract", "test_driven_implementation", "refactor"):
            self.record_gate(gate)
        (other / "other.txt").write_text("upstream\n")
        subprocess.run(["git", "add", "other.txt"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "advance"], cwd=other, check=True,
                       capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)

        prepared = json.loads(run(
            self.repo, "reconcile-target", "--mode", "prepare", "--json").stdout)
        self.assertEqual(prepared["status"], "prepared")
        self.record_gate("review_integrate", paths=("other.txt",))
        run(self.repo, "gate-commit", "--message", "integrate", "--gates", "review_integrate",
            "--paths", "other.txt")
        integrated = json.loads(run(
            self.repo, "reconcile-target", "--mode", "preview", "--json").stdout)
        self.assertEqual(integrated["status"], "integrated")

        (other / "later.txt").write_text("later\n")
        subprocess.run(["git", "add", "later.txt"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "later"], cwd=other, check=True,
                       capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        repeated = json.loads(run(
            self.repo, "reconcile-target", "--mode", "preview", "--json").stdout)
        self.assertEqual(repeated["status"], "diverged")

    def test_reconcile_target_refuses_dirty_worktree(self):
        other = self.start_remote_cycle()
        (self.repo / "tracked.txt").write_text("cycle\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain",
            "--paths", "tracked.txt")
        (other / "other.txt").write_text("upstream\n")
        subprocess.run(["git", "add", "other.txt"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "advance"], cwd=other, check=True,
                       capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)
        (self.repo / "dirty.txt").write_text("dirty\n")

        result = run(self.repo, "reconcile-target", "--mode", "prepare", "--json", ok=False)
        self.assertIn("clean worktree", result.stderr)

    def test_reconcile_target_rejects_unrecorded_first_parent_commit(self):
        other = self.start_remote_cycle()
        (self.repo / "tracked.txt").write_text("unrecorded\n")
        subprocess.run(["git", "commit", "-am", "unrecorded"], cwd=self.repo, check=True,
                       capture_output=True)
        (other / "other.txt").write_text("upstream\n")
        subprocess.run(["git", "add", "other.txt"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-m", "advance"], cwd=other, check=True,
                       capture_output=True)
        subprocess.run(["git", "push"], cwd=other, check=True, capture_output=True)

        result = run(self.repo, "reconcile-target", "--mode", "preview", "--json", ok=False)
        self.assertIn("first-parent", result.stderr)

    def test_final_push_rejects_unrecorded_commit_in_linear_advance(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        (self.repo / "unrecorded.txt").write_text("unrecorded\n")
        subprocess.run(["git", "add", "unrecorded.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "unrecorded"], cwd=self.repo, check=True, capture_output=True)
        changelog = self.repo / "docs/specs/test/CHANGELOG.md"
        changelog.write_text("completed\n")
        self.record_gate("domain", paths=("docs/specs/test/CHANGELOG.md",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain", "--paths",
            "docs/specs/test/CHANGELOG.md")
        run(self.repo, "review-artifact", "README", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "BACKLOG", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        result = run(self.repo, "final-push", ok=False)
        self.assertIn("ahead commits are not exactly", result.stderr)

    def test_final_push_accepts_fully_integrated_recorded_target(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        changelog = self.repo / "docs/specs/test/CHANGELOG.md"
        changelog.write_text("completed\n")
        self.record_gate("domain", paths=("docs/specs/test/CHANGELOG.md",))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain", "--paths",
            "docs/specs/test/CHANGELOG.md")
        for name in ("README", "BACKLOG"):
            run(self.repo, "review-artifact", name, "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        subprocess.run(["git", "push", "origin", "HEAD:master"], cwd=self.repo, check=True, capture_output=True)
        record = json.loads(self.record_path().read_text())
        record["state"] = "finalizing"
        self.record_path().write_text(json.dumps(record))
        run(self.repo, "final-push")
        self.assertEqual(json.loads(self.record_path().read_text())["state"], "completed")

    def test_final_push_rejects_reordered_recorded_commits(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        (self.repo / "tracked.txt").write_text("first\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "first", "--gates", "domain", "--paths", "tracked.txt")
        changelog = self.repo / "docs/specs/test/CHANGELOG.md"
        changelog.write_text("completed\n")
        self.record_gate("behavior", paths=("docs/specs/test/CHANGELOG.md",))
        run(self.repo, "gate-commit", "--message", "second", "--gates", "behavior", "--paths",
            "docs/specs/test/CHANGELOG.md")
        for name in ("README", "BACKLOG"):
            run(self.repo, "review-artifact", name, "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        record = json.loads(self.record_path().read_text())
        record["commits"].reverse()
        self.record_path().write_text(json.dumps(record))
        result = run(self.repo, "final-push", ok=False)
        self.assertIn("ahead commits are not exactly", result.stderr)

    def test_final_push_refuses_changed_remote_url(self):
        remote = Path(self.temp.name) / "remote.git"
        other = Path(self.temp.name) / "other.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "init", "--bare", str(other)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        (self.repo / "docs/specs/test/CHANGELOG.md").write_text("completed\n")
        self.record_gate("domain", paths=("docs/specs/test/CHANGELOG.md",))
        run(
            self.repo, "gate-commit", "--message", "cycle change", "--gates", "domain", "--paths",
            "docs/specs/test/CHANGELOG.md",
        )
        self.review_artifacts()
        run(
            self.repo, "review-artifact", "CHANGELOG", "--result", "changed",
            "--reason", "recorded", "--path", "docs/specs/test/CHANGELOG.md",
        )
        self.pass_gates()
        subprocess.run(["git", "remote", "set-url", "origin", str(other)], cwd=self.repo, check=True)
        result = run(self.repo, "final-push", ok=False)
        self.assertIn("destination changed", result.stderr)

    def test_final_push_to_local_bare_remote(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        (self.repo / "tracked.txt").write_text("cycle\n")
        (self.repo / "docs/specs/test/BACKLOG.md").write_text("done\n")
        (self.repo / "docs/specs/test/CHANGELOG.md").write_text("completed\n")
        self.record_gate("domain", paths=(
            "tracked.txt", "docs/specs/test/BACKLOG.md", "docs/specs/test/CHANGELOG.md",
        ))
        run(
            self.repo, "gate-commit", "--message", "cycle change", "--gates", "domain", "--paths",
            "tracked.txt", "docs/specs/test/BACKLOG.md", "docs/specs/test/CHANGELOG.md",
        )
        for name, result, reason, artifact_path in (
            ("README", "unchanged", "no durable truth changed", None),
            ("BACKLOG", "changed", "cycle completed", "docs/specs/test/BACKLOG.md"),
            ("CHANGELOG", "changed", "completion recorded", "docs/specs/test/CHANGELOG.md"),
        ):
            command = ["review-artifact", name, "--result", result, "--reason", reason]
            if artifact_path:
                command += ["--path", artifact_path]
            run(self.repo, *command)
        self.pass_gates()
        result = run(self.repo, "final-push")
        self.assertNotIn("complete-external", result.stderr)
        self.assertFalse(any((self.git_common / "dbsctr/worktrees").glob("*/active")))
        self.assertEqual(json.loads(self.record_path().read_text())["state"], "completed")
        self.assertEqual(run(self.repo, "status", "--json").stdout.strip(), "null")
        record = json.loads(self.record_path().read_text())
        pointer = self.git_common / "dbsctr/worktrees" / record["worktree"]["id"] / "active"
        pointer.parent.mkdir(parents=True, exist_ok=True)
        pointer.write_text("cycle-1\n")
        run(self.repo, "final-push")
        self.assertFalse(pointer.exists())
        closed = self.record_path().read_bytes()
        result = run(self.repo, "final-push", ok=False)
        self.assertIn("status --cycle-id ID --json", result.stderr)
        self.assertFalse(result.stdout)
        self.assertEqual(self.record_path().read_bytes(), closed)

    def test_start_rejects_direct_protected_branch_delivery(self):
        self.prepare_native_checkout()
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(
            ["git", "push", "-u", "origin", "HEAD:main"], cwd=self.repo, check=True,
            capture_output=True,
        )
        result = run(
            self.repo, "start", "--cycle-id", "cycle-1", "--context", "test", "--risk", "routine",
            "--delivery-intent", "local", "--plan", str(self.plan_path()), "--base-branch", "main",
            ok=False,
        )
        self.assertIn("protected base branch", result.stderr)
        self.assertFalse(self.record_path().exists())

    def test_draft_pr_records_configured_base_for_existing_feature_branch(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD:develop"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "checkout", "-b", "teammate/change"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)

        self.start("draft_pr", base_branch="develop")

        delivery = json.loads(self.record_path().read_text())["delivery"]
        self.assertEqual(delivery["branch"], "teammate/change")
        self.assertEqual(delivery["base_branch"], "develop")

    def test_draft_reconciliation_requires_merge_and_fresh_gate_evidence(self):
        base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, text=True,
                              capture_output=True).stdout.strip()
        subprocess.run(["git", "checkout", "-b", "feature"], cwd=self.repo, check=True,
                       capture_output=True)
        (self.repo / "tracked.txt").write_text("cycle\n")
        subprocess.run(["git", "commit", "-am", "cycle"], cwd=self.repo, check=True,
                       capture_output=True)
        cycle = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, text=True,
                               capture_output=True).stdout.strip()
        subprocess.run(["git", "checkout", "-b", "target", base], cwd=self.repo, check=True,
                       capture_output=True)
        (self.repo / "upstream.txt").write_text("advance\n")
        subprocess.run(["git", "add", "upstream.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "advance"], cwd=self.repo, check=True,
                       capture_output=True)
        target = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, text=True,
                                capture_output=True).stdout.strip()
        subprocess.run(["git", "checkout", "feature"], cwd=self.repo, check=True, capture_output=True)
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_reconcile", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)

        with self.assertRaisesRegex(RuntimeError, "without reconciliation"):
            module.validate_draft_reconciliation(self.repo, base, target, [cycle], [cycle])
        subprocess.run(["git", "merge", "--no-ff", "target", "-m", "reconcile"], cwd=self.repo,
                       check=True, capture_output=True)
        reconciliation = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                                        text=True, capture_output=True).stdout.strip()
        with self.assertRaisesRegex(RuntimeError, "evidence predates"):
            module.validate_draft_reconciliation(self.repo, base, target, [cycle], [cycle])
        self.assertEqual(
            module.validate_draft_reconciliation(
                self.repo, base, target, [cycle], [reconciliation]
            ),
            [cycle],
        )
        with self.assertRaisesRegex(RuntimeError, "reviewed Gate Commit"):
            module.validate_draft_reconciliation(
                self.repo, base, target, [cycle, reconciliation], [cycle], cycle
            )
        self.assertEqual(
            module.validate_draft_reconciliation(
                self.repo, base, target, [cycle, reconciliation], [reconciliation], reconciliation
            ),
            [cycle, reconciliation],
        )
        (self.repo / "later.txt").write_text("later\n")
        subprocess.run(["git", "add", "later.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "later gate"], cwd=self.repo,
                       check=True, capture_output=True)
        later = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                               text=True, capture_output=True).stdout.strip()
        with self.assertRaisesRegex(RuntimeError, "evidence predates"):
            module.validate_draft_reconciliation(
                self.repo, base, target, [cycle, reconciliation, later], [cycle], reconciliation
            )
        self.assertEqual(
            module.validate_draft_reconciliation(
                self.repo, base, target, [cycle, reconciliation, later], [later], later
            ),
            [cycle, reconciliation, later],
        )

    def test_ordinary_draft_pr_does_not_require_improvement_worker(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_ordinary_pr", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        home = Path(self.temp.name) / "home"
        home.mkdir()
        with mock.patch.dict(os.environ, {"HOME": str(home), "DBSCTR_STATE_ROOT": str(home / "state")}):
            module.link_improvement_pull_request(
                {"runtime": {"opencode": {"session_ids": ["ordinary-session"]}}},
                {"number": 1, "url": "https://github.com/example/repo/pull/1"},
            )
        self.assertFalse((home / ".local/state/dbsctr/reviews/ledger.sqlite3").exists())

    def test_draft_pr_pushes_only_feature_branch_and_verifies_draft(self):
        run = historical_storage_fixture
        remote = Path(self.temp.name) / "remote.git"
        github_url = "https://github.com/example-org/dotfiles-ai.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD:main"], cwd=self.repo, check=True,
                       capture_output=True)
        main_before = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, text=True,
                                     capture_output=True).stdout.strip()
        subprocess.run(["git", "checkout", "-b", "dbsctr/test/cycle-1"], cwd=self.repo, check=True,
                       capture_output=True)
        (self.repo / "tracked.txt").write_text("teammate baseline\n")
        subprocess.run(["git", "add", "tracked.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "teammate baseline"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "push", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "branch", "--set-upstream-to", "origin/main"], cwd=self.repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "remote", "set-url", "origin", github_url], cwd=self.repo, check=True)
        base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, text=True,
                              capture_output=True).stdout.strip()
        fake_bin = Path(self.temp.name) / "bin"
        fake_bin.mkdir()
        git_wrapper = fake_bin / "git"
        git_wrapper.write_text(
            "#!/usr/bin/env python3\n"
            "import os, sys\n"
            "values = sys.argv[1:]\n"
            "with open(os.environ['GIT_WRAPPER_LOG'], 'a') as log: log.write(repr(values) + '\\n')\n"
            "rewrite = not (values[:2] == ['ls-remote', '--get-url'])\n"
            "network = values and values[0] in {'fetch', 'ls-remote', 'push'}\n"
            "args = [os.environ['REAL_GIT'], *[os.environ['LOCAL_GIT_REMOTE'] if rewrite and "
            "(value == os.environ['GITHUB_GIT_URL'] or network and value == 'origin') else value "
            "for value in values]]\n"
            "os.execv(args[0], args)\n"
        )
        git_wrapper.chmod(0o755)
        git_env = {
            **isolated_env(), "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "REAL_GIT": shutil.which("git"), "LOCAL_GIT_REMOTE": str(remote),
            "GITHUB_GIT_URL": github_url,
            "GIT_WRAPPER_LOG": str(Path(self.temp.name) / "git-wrapper.log"),
        }
        self.start("draft_pr", account="example-user", repository="example-org/dotfiles-ai",
                   env=git_env)
        git_log_path = Path(git_env["GIT_WRAPPER_LOG"])
        start_git_log = git_log_path.read_text()
        self.assertIn("'origin'", start_git_log)
        self.assertNotIn(github_url, start_git_log)
        git_log_path.write_text("")
        home = Path(self.temp.name) / "home"
        home.mkdir()
        worker_env = {**git_env, "HOME": str(home)}
        run(self.repo, "improvement-register", "--worker-id", "worker-1", "--session-id", "session-1",
            env=worker_env)
        claim = json.loads(run(self.repo, "improvement-claim", "--session-id", "session-1",
            "--summary", "Improve draft delivery", "--priority", "P1", env=worker_env).stdout)
        run(self.repo, "improvement-update", "--session-id", "session-1", "--state", "discovery",
            "--operator-confirm", "worker-1", "--discovery-json", discovery_report(), env=worker_env)
        run(self.repo, "improvement-update", "--session-id", "session-1", "--state", "implementing",
            "--cycle-id", "cycle-1", "--path", "tracked.txt", env=worker_env)
        record = json.loads(self.record_path().read_text())
        legacy_runtime = {
            "session_ids": ["session-1"], "path_root": "cycle_worktree",
            "worktree": ".", "directory": ".",
        }
        record["runtime"] = {
            "adapters": {"opencode": {
                "schema_version": 1, "harness_id": "opencode",
                "adapter_revision": "opencode-adapter-1",
                "session_ids": ["session-1"],
                "worktree": {"root": "cycle_worktree", "path": "."},
                "availability": {
                    "session": {"status": "available"},
                    "turn": {"status": "not_requested"},
                    "family": {"status": "not_requested"},
                    "activation": {"status": "not_requested"},
                    "history": {"status": "unavailable", "reason": "not_collected"},
                },
            }},
            "opencode": legacy_runtime,
        }
        record["improvement"] = {"worker_id": "worker-1", "session_id": "session-1",
                                 "opportunity_id": claim["opportunity_id"]}
        self.record_path().write_text(json.dumps(record))
        (self.repo / "tracked.txt").write_text("draft cycle\n")
        (self.repo / "docs/specs/test/CHANGELOG.md").write_text("completed\n")
        self.record_gate("domain", paths=("tracked.txt", "docs/specs/test/CHANGELOG.md"))
        run(self.repo, "gate-commit", "--message", "draft cycle", "--gates", "domain", "--paths",
            "tracked.txt", "docs/specs/test/CHANGELOG.md")
        run(self.repo, "review-artifact", "README", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "BACKLOG", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        gh_log = Path(self.temp.name) / "gh.log"
        gh = fake_bin / "gh"
        gh.write_text(
            "#!/bin/sh\n"
            "printf '<%s>\\n' \"$@\" >> \"$GH_LOG\"\n"
            "[ -n \"${GH_TOKEN:-}\" ] && printf 'TOKEN_SET\\n' >> \"$GH_LOG\"\n"
            "case \"$1 $2\" in\n"
            "  'auth token') printf 'test-token\\n' ;;\n"
            "  'pr list') printf '[]\\n' ;;\n"
            "  'pr create') printf 'https://github.com/example-org/dotfiles-ai/pull/1\\n' ;;\n"
            "  'pr view') printf '%s\\n' '{\"number\":1,\"url\":\"https://github.com/example-org/dotfiles-ai/pull/1\",\"isDraft\":true,\"state\":\"OPEN\",\"baseRefName\":\"main\",\"headRefName\":\"dbsctr/test/cycle-1\",\"headRepositoryOwner\":{\"login\":\"example-org\"},\"headRepository\":{\"name\":\"dotfiles-ai\"},\"headRefOid\":\"'\"$(git rev-parse HEAD)\"'\"}' ;;\n"
            "esac\n"
        )
        gh.chmod(0o755)
        env = {**worker_env, "PATH": f"{fake_bin}:{os.environ['PATH']}", "GH_LOG": str(gh_log)}
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_github_env", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        with mock.patch.dict(os.environ, {
            **env, "GH_TOKEN": "ambient-wrong",
            "GIT_CONFIG_PARAMETERS": "'http.extraHeader=Authorization: wrong'",
            "GIT_TRACE": "1",
        }, clear=True):
            credential_env = module.github_environment("example-user")
        self.assertNotIn("GIT_CONFIG_PARAMETERS", credential_env)
        self.assertNotIn("GIT_TRACE", credential_env)
        self.assertEqual(credential_env["GIT_CONFIG_KEY_2"], "http.extraHeader")
        self.assertEqual(credential_env["GIT_CONFIG_VALUE_2"], "")
        credentials = subprocess.run(
            [shutil.which("git"), "credential", "fill"], text=True, capture_output=True,
            input="protocol=https\nhost=github.com\n\n", env=credential_env, check=True,
        ).stdout
        self.assertIn("username=x-access-token", credentials)
        self.assertIn("password=test-token", credentials)
        self.assertNotIn("test-token", credential_env["GIT_CONFIG_VALUE_1"])
        rewrite_key = f"url.{remote}.insteadOf"
        subprocess.run([git_env["REAL_GIT"], "config", rewrite_key, github_url], cwd=self.repo,
                       check=True)
        with self.assertRaisesRegex(RuntimeError, "URL rewriting"):
            module.require_canonical_github_url(self.repo, github_url, credential_env)
        subprocess.run([git_env["REAL_GIT"], "config", "--unset-all", rewrite_key], cwd=self.repo,
                       check=True)
        result = run(self.repo, "final-push", env=env)
        self.assertIn("draft_pr", result.stdout)
        self.assertNotIn("test-token", result.stdout + result.stderr + self.record_path().read_text())
        git_log = git_log_path.read_text()
        self.assertIn(github_url, git_log)
        self.assertIn("'fetch'", git_log)
        self.assertIn("'push'", git_log)
        feature = subprocess.run(["git", "rev-parse", "refs/heads/dbsctr/test/cycle-1"], cwd=remote,
                                 check=True, text=True, capture_output=True).stdout.strip()
        main = subprocess.run(["git", "rev-parse", "refs/heads/main"], cwd=remote, check=True,
                              text=True, capture_output=True).stdout.strip()
        self.assertEqual(feature, subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
                                                 text=True, capture_output=True).stdout.strip())
        self.assertEqual(main, main_before)
        self.assertEqual(
            subprocess.run(["git", "show", "refs/heads/dbsctr/test/cycle-1^:tracked.txt"], cwd=remote,
                           check=True, text=True, capture_output=True).stdout,
            "teammate baseline\n",
        )
        log = gh_log.read_text()
        self.assertIn("<auth>\n<token>\n<--hostname>\n<github.com>\n<--user>\n<example-user>", log)
        self.assertIn("<--head>\n<dbsctr/test/cycle-1>", log)
        self.assertIn("<--head>\n<example-org:dbsctr/test/cycle-1>", log)
        self.assertIn("<pr>\n<create>", log)
        self.assertNotIn("<merge>", log)
        record = json.loads(self.record_path().read_text())
        self.assertTrue(record["delivery"]["pull_request"]["draft"])
        self.assertEqual(record["source_sync"]["status"], "not_applicable")
        worker = json.loads(run(self.repo, "improvement-status", "--worker-id", "worker-1",
                                env=worker_env).stdout)["workers"][0]
        self.assertEqual(worker["state"], "draft_pr")
        self.assertEqual(worker["pr_number"], 1)
        implementation = json.loads(worker["implementation_report"])
        self.assertEqual(implementation["pull_request_url"],
                         "https://github.com/example-org/dotfiles-ai/pull/1")
        self.assertEqual(implementation["changed_paths"],
                          ["docs/specs/test/CHANGELOG.md", "tracked.txt"])
        self.assertRegex(implementation["diff_digest"], r"^[0-9a-f]{64}$")
        self.assertIn("domain", implementation["passed_gates"])

        loader = importlib.machinery.SourceFileLoader("dbsctrctl_report_base", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        with mock.patch.dict(os.environ, worker_env, clear=True):
            module.link_improvement_pull_request(
                record, record["delivery"]["pull_request"], self.repo, base)
        worker = json.loads(run(self.repo, "improvement-status", "--worker-id", "worker-1",
                                env=worker_env).stdout)["workers"][0]
        expected_diff = subprocess.run(
            ["git", "diff", "--binary", f"{base}...HEAD"], cwd=self.repo,
            check=True, text=True, capture_output=True,
        ).stdout
        self.assertEqual(json.loads(worker["implementation_report"])["diff_digest"],
                         hashlib.sha256(expected_diff.encode()).hexdigest())

    def test_draft_pr_reuses_only_same_repository_branch(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_pr_reuse", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        # A developer's workflow policy, when present, makes the helper consult Git
        # before it looks for a pull request. Supply an empty configuration root.
        config = Path(self.temp.name) / "no-workflow-policy"
        config.mkdir()
        policy_free = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config)})
        policy_free.start()
        self.addCleanup(policy_free.stop)
        record = {"cycle_id": "cycle-1", "context": "test", "delivery": {
            "base_branch": "main", "branch": "dbsctr/test/cycle-1",
            "github": {"account": "example-user", "repository": "example-org/dotfiles-ai"},
        }}
        pull_requests = [
            {"number": 8, "state": "MERGED", "headRepositoryOwner": {"login": "example-org"}},
            {"number": 9, "state": "CLOSED", "headRepositoryOwner": {"login": "example-org"}},
            {"number": 1, "url": "https://github.com/fork/pull/1", "isDraft": True,
             "state": "OPEN", "baseRefName": "main", "headRefName": "dbsctr/test/cycle-1",
             "headRepositoryOwner": {"login": "fork"}},
            {"number": 2, "url": "https://github.com/example-org/dotfiles-ai/pull/2", "isDraft": True,
             "state": "OPEN", "baseRefName": "main", "headRefName": "dbsctr/test/cycle-1",
             "headRepositoryOwner": {"login": "example-org"}},
        ]
        with mock.patch.object(module, "github_environment", return_value={}), \
                mock.patch.object(module, "github_json", return_value=pull_requests), \
                mock.patch.object(module.subprocess, "run") as create:
            result = module.deliver_draft_pr(self.repo, record)
        self.assertEqual(result["number"], 2)
        create.assert_not_called()

        for invalid in ([pull_requests[-1], dict(pull_requests[-1], number=3)],
                        [dict(pull_requests[-1], isDraft=False)]):
            with self.subTest(invalid=invalid), \
                    mock.patch.object(module, "github_json", return_value=invalid), \
                    mock.patch.object(module.subprocess, "run") as create:
                with self.assertRaises(RuntimeError):
                    module.deliver_draft_pr(self.repo, record, env={"PATH": "/usr/bin"})
                create.assert_not_called()

        with mock.patch.object(module, "github_json", side_effect=[pull_requests[:2], pull_requests[-1]]), \
                mock.patch.object(module.subprocess, "run", return_value=subprocess.CompletedProcess(
                    [], 0, stdout=pull_requests[-1]["url"], stderr="")) as create:
            result = module.deliver_draft_pr(self.repo, record, env={"PATH": "/usr/bin"})
        self.assertEqual(result["number"], 2)
        self.assertIn("--draft", create.call_args.args[0])

    def test_final_push_requires_changelog_change(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start()
        (self.repo / "tracked.txt").write_text("cycle\n")
        self.record_gate("domain", paths=("tracked.txt",))
        run(self.repo, "gate-commit", "--message", "cycle change", "--gates", "domain", "--paths", "tracked.txt")
        self.review_artifacts()
        self.pass_gates()
        result = run(self.repo, "final-push", ok=False)
        self.assertIn("CHANGELOG", result.stderr)

    def test_final_push_does_not_accept_free_text_dvc_proof(self):
        (self.repo / ".dvc").mkdir()
        (self.repo / ".dvc/config").write_text("[core]\n")
        subprocess.run(["git", "add", ".dvc/config"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "dvc fixture"], cwd=self.repo, check=True,
                       capture_output=True)
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start_dvc_cycle()
        run(
            self.repo, "record-dvc-push", "--head", "0" * 40,
            "--evidence", "wrong", ok=False,
        )
        (self.repo / "docs/specs/test/CHANGELOG.md").write_text("completed\n")
        (self.repo / "data.dvc").write_text(
            "outs:\n- md5: 0123456789abcdef0123456789abcdef\n  size: 1\n  hash: md5\n  path: data\n")
        self.record_gate("domain", paths=("docs/specs/test/CHANGELOG.md", "data.dvc"))
        run(
            self.repo, "gate-commit", "--message", "cycle change", "--gates", "domain", "--paths",
            "docs/specs/test/CHANGELOG.md", "data.dvc",
        )
        self.review_artifacts()
        run(
            self.repo, "review-artifact", "CHANGELOG", "--result", "changed",
            "--reason", "recorded", "--path", "docs/specs/test/CHANGELOG.md",
        )
        self.pass_gates()
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, text=True,
                              capture_output=True).stdout.strip()
        run(self.repo, "record-dvc-push", "--head", head, "--evidence", "approved dvc push")
        fake_bin = Path(self.temp.name) / "bin"
        fake_bin.mkdir()
        fake_dvc = fake_bin / "dvc"
        fake_dvc.write_text("#!/bin/sh\nprintf '<%s>\\n' \"$@\" > \"$DVC_LOG\"\nprintf 'changed data.dvc\\n'\n")
        fake_dvc.chmod(0o755)
        dvc_log = Path(self.temp.name) / "dvc.log"
        env = {**isolated_env(), "PATH": f"{fake_bin}:{os.environ['PATH']}", "DVC_LOG": str(dvc_log)}
        result = run(self.repo, "final-push", ok=False, env=env)
        self.assertIn("remote_objects_not_verified", result.stderr)
        self.assertFalse(dvc_log.exists())

    def test_final_push_ignores_dvc_for_unrelated_cycle(self):
        (self.repo / ".dvc").mkdir()
        (self.repo / ".dvc/config").write_text("[core]\n")
        subprocess.run(["git", "add", ".dvc/config"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "dvc fixture"], cwd=self.repo, check=True,
                       capture_output=True)
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=self.repo, check=True,
                       capture_output=True)
        self.start_dvc_cycle()
        (self.repo / "tracked.txt").write_text("cycle\n")
        (self.repo / "docs/specs/test/CHANGELOG.md").write_text("completed\n")
        self.record_gate("domain", paths=("tracked.txt", "docs/specs/test/CHANGELOG.md"))
        run(self.repo, "gate-commit", "--message", "cycle", "--gates", "domain", "--paths",
            "tracked.txt", "docs/specs/test/CHANGELOG.md")
        run(self.repo, "review-artifact", "README", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "BACKLOG", "--result", "unchanged", "--reason", "accurate")
        run(self.repo, "review-artifact", "CHANGELOG", "--result", "changed", "--reason", "recorded",
            "--path", "docs/specs/test/CHANGELOG.md")
        self.pass_gates()
        fake_bin = Path(self.temp.name) / "bin"
        fake_bin.mkdir()
        fake_dvc = fake_bin / "dvc"
        fake_dvc.write_text("#!/bin/sh\nexit 99\n")
        fake_dvc.chmod(0o755)
        env = {**isolated_env(), "PATH": f"{fake_bin}:{os.environ['PATH']}"}
        run(self.repo, "final-push", env=env)

    def test_review_scan_is_read_only_and_completion_excludes_reviewed(self):
        database = Path(self.temp.name) / "opencode.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'DBSCTR cycle', 1784073600000);
            insert into session values ('child-1', 'session-1', 'Reviewer', 1784073601000);
            insert into session values ('grandchild-1', 'child-1', 'Neutral', 1784073602000);
            insert into session values ('long-1', null, 'Neutral', 1784073603000);
            insert into message values ('message-1', 'session-1', 1784073600000, '{"role":"assistant"}');
            insert into message values ('message-2', 'child-1', 1784073601000, '{"role":"assistant"}');
            insert into message values ('message-3', 'grandchild-1', 1784073602000, '{"role":"assistant"}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000,
                                     '{"type":"text","text":"DBSCTR V3.3 blocked","cycle_id":"cycle-20260715"}');
            insert into part values ('part-2', 'message-2', 'child-1', 1784073601000,
                                     '{"type":"text","text":"review complete","cycle_id":"cycle-20260715"}');
            insert into part values ('part-3', 'message-3', 'grandchild-1', 1784073602000,
                                     '{"type":"text","text":"neutral child"}');
        """)
        connection.executemany("insert into message values (?, 'long-1', ?, '{\"role\":\"assistant\"}')",
                               [(f"long-message-{index}", 1784073603000 + index) for index in range(40)])
        connection.executemany("insert into part values (?, ?, 'long-1', ?, ?)", [
            (f"long-part-{index}", f"long-message-{index}", 1784073603000 + index,
             json.dumps({"type": "text", "text": "/qa lifecycle" if index == 0 else "neutral"}))
            for index in range(40)
        ])
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "state"
        before = database.stat().st_mtime_ns
        scan = json.loads(run(self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
                              "--limit", "10", "--cursor", "0").stdout)
        self.assertEqual(database.stat().st_mtime_ns, before)
        self.assertEqual(scan["session_ids"], ["session-1", "child-1", "grandchild-1", "long-1"])
        self.assertEqual(scan["schema_version"], 2)
        self.assertEqual(scan["candidates"][0]["cycles"], [])
        self.assertEqual(scan["candidates"][0]["attention"], [])
        self.assertNotIn("state", scan["candidates"][0])
        self.assertEqual(scan["scorecard"]["unknown"], 4)
        self.assertEqual(sum(scan["scorecard"].values()), len(scan["candidates"]))
        self.assertEqual(scan["candidates"][-1]["last_activity"], "1784073603039")
        self.assertNotIn(str(Path.home()), json.dumps(scan))
        report = Path(self.temp.name) / "report.json"
        report.write_text(json.dumps({"session_ids": scan["session_ids"], "cycle_ids": scan["cycle_ids"],
                                       "scan_digest": scan["digest"], "snapshot": scan["snapshot"],
                                       "session_ceiling": scan["session_ceiling"], "part_ceiling": scan["part_ceiling"],
                                       "database_digest": scan["database_digest"],
                                      "limit": 10, "cursor": 0,
                                      "decision": "reviewed"}))
        run(self.repo, "review-complete", "--report", str(report), "--scan-digest", scan["digest"],
            "--database", str(database), "--state-root", str(state))
        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        self.assertGreater(connection.execute("SELECT reviewed_at FROM review_reports").fetchone()[0], scan["snapshot"])
        connection.close()
        self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)
        self.assertEqual(ledger.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual((ledger.parent / ".lock").stat().st_mode & 0o777, 0o600)
        repeated = json.loads(run(self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
                                  "--limit", "10", "--cursor", "0").stdout)
        self.assertEqual(repeated["session_ids"], [])

        page_state = Path(self.temp.name) / "page-state"
        page_one = json.loads(run(self.repo, "review-scan", "--database", str(database),
                                  "--state-root", str(page_state), "--limit", "1", "--cursor", "0").stdout)
        page_report = Path(self.temp.name) / "page-report.json"
        page_report.write_text(json.dumps({"session_ids": page_one["session_ids"],
                                           "cycle_ids": page_one["cycle_ids"],
                                           "scan_digest": page_one["digest"], "snapshot": page_one["snapshot"],
                                           "session_ceiling": page_one["session_ceiling"],
                                           "part_ceiling": page_one["part_ceiling"],
                                           "database_digest": page_one["database_digest"],
                                           "limit": 1, "cursor": 0,
                                           "decision": "reviewed"}))
        run(self.repo, "review-complete", "--report", str(page_report), "--scan-digest", page_one["digest"],
            "--database", str(database), "--state-root", str(page_state))
        stable = json.loads(run(self.repo, "review-scan", "--database", str(database),
                                "--state-root", str(page_state), "--limit", "1", "--cursor", "0",
                                "--snapshot", str(page_one["snapshot"]),
                                "--session-ceiling", str(page_one["session_ceiling"]),
                                "--part-ceiling", str(page_one["part_ceiling"]),
                                "--database-digest", page_one["database_digest"]).stdout)
        self.assertEqual(stable, page_one)
        page_two = json.loads(run(self.repo, "review-scan", "--database", str(database),
                                  "--state-root", str(page_state), "--limit", "1", "--cursor", "1",
                                  "--snapshot", str(page_one["snapshot"]),
                                  "--session-ceiling", str(page_one["session_ceiling"]),
                                  "--part-ceiling", str(page_one["part_ceiling"]),
                                  "--database-digest", page_one["database_digest"]).stdout)
        self.assertEqual(page_two["cycle_ids"], [])

    def test_historical_incident_workflow_preserves_redacted_fork_evidence_and_verified_fix(self):
        run = historical_storage_fixture
        database = Path(self.temp.name) / "incidents.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('root-1', null, 'DBSCTR cycle', 1784073600000);
            insert into session values ('fork-1', 'root-1', 'Incident fork', 1784073601000);
            insert into session values ('foreign-1', null, 'QA cycle', 1784073602000);
            insert into session values ('foreign-child', 'foreign-1', 'Other fork', 1784073603000);
            insert into message values ('message-root', 'root-1', 1784073600000, '{}');
            insert into message values ('message-fork', 'fork-1', 1784073601000, '{}');
            insert into message values ('message-foreign', 'foreign-1', 1784073602000, '{}');
            insert into message values ('message-other', 'foreign-child', 1784073603000, '{}');
            insert into part values ('part-root', 'message-root', 'root-1', 1784073600000,
                                     '{"type":"text","text":"DBSCTR cycle"}');
        """)
        parts = [
            ("part-bash-error", "message-fork", "fork-1", 1784073601001,
             {"type": "tool", "tool": "bash", "state": {"status": "error", "error": "password=hunter2 /tmp/build"}}),
            ("part-bash-ok", "message-fork", "fork-1", 1784073601002,
             {"type": "tool", "tool": "bash", "state": {"status": "completed", "output": "ok"}}),
            ("part-read-error", "message-fork", "fork-1", 1784073601003,
             {"type": "tool", "tool": "read", "state": {"status": "failed", "error": "api_key=abcdefghijklmnop /tmp/input"}}),
            ("part-foreign-seed", "message-foreign", "foreign-1", 1784073602000,
             {"type": "text", "text": "/qa cycle"}),
            ("part-foreign", "message-foreign", "foreign-1", 1784073602001,
             {"type": "tool", "tool": "read", "state": {"status": "error", "error": "foreign"}}),
        ]
        connection.executemany("insert into part values (?, ?, ?, ?, ?)",
                               [(*row[:4], json.dumps(row[4])) for row in parts])
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "incident-state"

        scan = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                              "--state-root", str(state), "--session-id", "fork-1").stdout)
        self.assertFalse((state / "reviews/ledger.sqlite3").exists())
        self.assertEqual(scan["schema_version"], 1)
        self.assertEqual([(item["tool"], item["recovered"]) for item in scan["signals"]],
                         [("read", False), ("bash", True)])
        self.assertNotIn("hunter2", json.dumps(scan))
        self.assertNotIn("abcdefghijklmnop", json.dumps(scan))
        self.assertIn("/tmp/input", json.dumps(scan))

        root_registration = run(
            self.repo, "incident-register", "--database", str(database), "--state-root", str(state),
            "--session-id", "root-1", "--message-id", "message-root", "--kind", "defect",
            "--title", "INCIDENT: root", "--summary", "not a fork", ok=False,
        )
        self.assertIn("child session", root_registration.stderr)
        foreign = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                 "--state-root", str(state), "--session-id", "foreign-1").stdout)
        invalid_signal = run(
            self.repo, "incident-register", "--database", str(database), "--state-root", str(state),
            "--session-id", "fork-1", "--message-id", "message-fork", "--kind", "defect",
            "--title", "INCIDENT: failed read", "--summary", "Preserve the failed read.",
            "--signal-id", foreign["signals"][0]["signal_id"], ok=False,
        )
        self.assertIn("outside the incident family", invalid_signal.stderr)

        selected = scan["signals"][0]["signal_id"]
        registered = json.loads(run(
            self.repo, "incident-register", "--database", str(database), "--state-root", str(state),
            "--session-id", "fork-1", "--message-id", "message-fork", "--kind", "defect",
            "--title", "INCIDENT: failed read", "--summary", "Preserve token=secret-value and diagnose.",
            "--signal-id", selected, "--diagnostic", "Expected readable input.",
            "--evidence", 'Bearer "private phrase" --password "secret phrase" '
                          "op://vault/item/field\nAuthorization: Basic dXNlcjpwYXNz\n"
                          'Proxy-Authorization: Digest username="admin", response="abc123"\n'
                          '{"Authorization":"Basic c3RydWN0dXJlZA==","password":"abc\\\"remaining-secret"}'
                          "\n/tmp/input",
        ).stdout)
        incident_id = registered["incident"]["incident_id"]
        self.assertEqual(registered["incident"]["state"], "open")
        self.assertNotIn("secret-value", ledger_text(state))
        self.assertNotIn("private phrase", ledger_text(state))
        self.assertNotIn("secret phrase", ledger_text(state))
        self.assertNotIn("vault/item/field", ledger_text(state))
        self.assertNotIn("dXNlcjpwYXNz", ledger_text(state))
        self.assertNotIn("admin", ledger_text(state))
        self.assertNotIn("c3RydWN0dXJlZA==", ledger_text(state))
        self.assertNotIn("remaining-secret", ledger_text(state))
        self.assertEqual((state / "reviews/ledger.sqlite3").stat().st_mode & 0o777, 0o600)
        duplicate = run(
            self.repo, "incident-register", "--database", str(database), "--state-root", str(state),
            "--session-id", "fork-1", "--message-id", "message-fork", "--kind", "defect",
            "--title", "INCIDENT: duplicate", "--summary", "duplicate", ok=False,
        )
        self.assertIn("already registered", duplicate.stderr)
        ledger = sqlite3.connect(state / "reviews/ledger.sqlite3")
        ledger.execute("update incidents set summary='token=restored-secret' where incident_id=?", (incident_id,))
        ledger.commit()
        ledger.close()
        inbox = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                               "--state-root", str(state)).stdout)
        self.assertEqual([item["incident_id"] for item in inbox["incidents"]], [incident_id])
        self.assertNotIn("restored-secret", json.dumps(inbox))
        self.assertNotIn(selected, [item["signal_id"] for item in inbox["signals"]])
        backup = json.loads(run(self.repo, "review-backup", "--state-root", str(state)).stdout)
        backup_path = state / "reviews/backups" / backup["backup"]
        self.assertTrue(backup_path.is_file())
        external_backup = Path(self.temp.name) / "pre-forget.sqlite3"
        shutil.copyfile(backup_path, external_backup)

        actor = ("--database", str(database), "--session-id", "fork-1", "--message-id", "message-fork")
        cross_fork = run(self.repo, "incident-update", "--state-root", str(state),
                         "--database", str(database), "--session-id", "foreign-child",
                         "--message-id", "message-other", "--incident-id", incident_id,
                         "--state", "investigating", ok=False)
        self.assertIn("another fork", cross_fork.stderr)
        run(self.repo, "incident-update", "--state-root", str(state), *actor, "--incident-id", incident_id,
            "--state", "investigating")
        self.start()
        cycle = json.loads(self.record_path().read_text())
        cycle.update({"source": {
            "head": cycle["git"]["head"], "branch": cycle["git"]["branch"],
            "upstream": cycle["git"]["upstream"], "dirty_paths": [],
            "remote": cycle["git"]["remote"], "locator": {"root": "primary_worktree", "path": "."},
        }, "runtime": {"adapters": {}}})
        self.record_path().write_text(json.dumps(cycle))
        active_cycle = json.loads(json.dumps(cycle))
        run(self.repo, "incident-update", "--state-root", str(state), *actor, "--incident-id", incident_id,
            "--state", "fixing", "--cycle-id", "cycle-1")
        unresolved = run(self.repo, "incident-update", "--state-root", str(state), *actor,
                         "--incident-id", incident_id, "--state", "resolved", ok=False)
        self.assertIn("verified activation", unresolved.stderr)
        cycle.update({"state": "completed", "gates": {}})
        self.record_path().write_text(json.dumps(cycle))
        missing_gates = run(self.repo, "incident-update", "--state-root", str(state), *actor,
                            "--incident-id", incident_id, "--state", "resolved", ok=False)
        self.assertIn("Cycle Record", missing_gates.stderr)
        cycle = active_cycle
        evidence = {}
        completed_gates = {}
        for gate in GATES:
            if gate == "release":
                completed_gates[gate] = {"applicability": "not_applicable", "result": "not_run"}
                continue
            evidence_id = f"ev-{gate}"
            completed_gates[gate] = {"applicability": "required", "result": "passed",
                                     "evidence": evidence_id}
            evidence[evidence_id] = {"id": evidence_id, "gate": gate, "result": "passed",
                                     "authority": "test", "paths": {}, "head": cycle["git"]["head"],
                                     "argv": [], "summary": "passed", "urls": [],
                                     "started_at": cycle["created_at"], "finished_at": cycle["created_at"],
                                     "raw": {"byte_count": 0, "lower_bound": False, "truncated": False},
                                     "content": {"status": "no_content"}}
        for review in cycle["artifact_reviews"].values():
            review.update({"result": "unchanged", "reason": "verified", "reviewed_at": cycle["created_at"]})
        cycle.update({"state": "completed", "completed_at": cycle["created_at"],
                      "gates": completed_gates, "evidence": {"version": 1, "items": evidence}})
        invalid_exception = json.loads(json.dumps(cycle))
        invalid_exception["gates"]["domain"] = {
            "applicability": "required", "result": "pending", "exception": {
                "kind": "accepted_risk", "rationale": "invalid pending disposition", "owner": "test",
                "review_condition": "never", "approved_at": cycle["created_at"],
            },
        }
        self.record_path().write_text(json.dumps(invalid_exception))
        pending_exception = run(self.repo, "incident-update", "--state-root", str(state), *actor,
                                "--incident-id", incident_id, "--state", "resolved", ok=False)
        self.assertIn("incomplete gate", pending_exception.stderr)
        self.record_path().write_text(json.dumps(cycle))
        resolved = json.loads(run(self.repo, "incident-update", "--state-root", str(state), *actor,
                                  "--incident-id", incident_id, "--state", "resolved").stdout)
        self.assertEqual(resolved["incident"]["state"], "resolved")

        run(self.repo, "incident-forget", "--state-root", str(state), *actor, "--incident-id", incident_id)
        forgotten = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                   "--state-root", str(state), "--session-id", "fork-1").stdout)
        self.assertEqual(forgotten["incidents"], [])
        self.assertNotIn(selected, [item["signal_id"] for item in forgotten["signals"]])
        self.assertFalse((state / "reviews/backups").exists())
        restored_backups = state / "reviews/backups"
        restored_backups.mkdir(mode=0o700)
        restored_backup = restored_backups / backup["backup"]
        shutil.copyfile(external_backup, restored_backup)
        os.chmod(restored_backup, 0o600)
        run(self.repo, "review-restore", "--state-root", str(state), "--backup", backup["backup"])
        after_restore = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                       "--state-root", str(state), "--session-id", "fork-1").stdout)
        self.assertEqual(after_restore["incidents"], [])
        self.assertNotIn(selected, [item["signal_id"] for item in after_restore["signals"]])
        legacy_backup = restored_backups / "legacy.sqlite3"
        shutil.copyfile(external_backup, legacy_backup)
        legacy = sqlite3.connect(legacy_backup)
        legacy.executescript("""
            drop table incident_signal_dispositions;
            drop table incidents;
            delete from ledger_meta where key='incident_schema';
        """)
        legacy.commit()
        legacy.close()
        os.chmod(legacy_backup, 0o600)
        run(self.repo, "review-restore", "--state-root", str(state), "--backup", "legacy.sqlite3")
        legacy_restored = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                         "--state-root", str(state), "--session-id", "fork-1").stdout)
        self.assertEqual(legacy_restored["incidents"], [])
        self.assertNotIn(selected, [item["signal_id"] for item in legacy_restored["signals"]])

    def test_historical_incident_scan_bounds_registered_inbox(self):
        run = historical_storage_fixture
        database = Path(self.temp.name) / "incident-cap.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('root-1', null, 'DBSCTR cycle', 1784073600000);
            insert into session values ('fork-1', 'root-1', 'Incident fork', 1784073601000);
            insert into message values ('message-root', 'root-1', 1784073600000, '{}');
            insert into message values ('message-1', 'fork-1', 1784073601000, '{}');
            insert into part values ('part-1', 'message-root', 'root-1', 1784073600000,
                                     '{"type":"text","text":"DBSCTR cycle"}');
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "incident-cap-state"
        run(self.repo, "incident-register", "--database", str(database), "--state-root", str(state),
            "--session-id", "fork-1", "--message-id", "message-1", "--kind", "defect",
            "--title", "INCIDENT: first", "--summary", "first")
        ledger = sqlite3.connect(state / "reviews/ledger.sqlite3")
        seed = ledger.execute("select * from incidents").fetchone()
        base_timestamp = seed[-1]
        ledger.executemany(
            "insert into incidents values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(f"{index:024x}", f"fork-{index}", seed[2], seed[3], *seed[4:-2],
              base_timestamp + index, base_timestamp + index)
             for index in range(2, 102)],
        )
        ledger.commit()
        ledger.close()
        source = sqlite3.connect(database)
        source.executemany(
            "insert into part values (?,?,?,?,?)",
            [(f"failed-{index:03}", "message-1", "fork-1", 1784073602000 + index,
              json.dumps({"type": "tool", "tool": "read",
                          "state": {"status": "failed", "error": f"failure {index}"}}))
             for index in range(101)],
        )
        source.commit()
        source.close()

        inbox = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                               "--state-root", str(state)).stdout)
        self.assertEqual(len(inbox["incidents"]), 100)
        self.assertTrue(inbox["incident_overflow"])
        self.assertEqual(inbox["incidents"][0]["incident_id"], f"{101:024x}")
        self.assertEqual(len(inbox["signals"]), 100)
        self.assertTrue(inbox["signal_overflow"])
        self.assertEqual(inbox["signals"][0]["part_id"], "failed-100")
        ledger = sqlite3.connect(state / "reviews/ledger.sqlite3")
        ledger.executemany(
            "insert into incident_signal_dispositions values (?,null,'forgotten',1784073603000)",
            [(hashlib.sha256(f"fork-1\0message-1\0failed-{index:03}\0read".encode()).hexdigest()[:24],)
             for index in range(101)],
        )
        ledger.commit()
        ledger.close()
        source = sqlite3.connect(database)
        source.execute("insert into part values (?,?,?,?,?)", (
            "older-unclaimed", "message-1", "fork-1", 1784073601500,
            json.dumps({"type": "tool", "tool": "read",
                        "state": {"status": "failed", "error": "older unclaimed"}}),
        ))
        source.commit()
        source.close()
        undisposed = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                    "--state-root", str(state)).stdout)
        self.assertEqual([item["part_id"] for item in undisposed["signals"]], ["older-unclaimed"])
        self.assertFalse(undisposed["signal_overflow"])

    def test_history_source_index_refresh_builds_compact_schema_three_snapshot(self):
        database = Path(self.temp.name) / "history-refresh.db"
        source = sqlite3.connect(database)
        source.executescript("""
            create table session (id text primary key, parent_id text, time_created integer,
                                  agent text, tokens_input integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text,
                               time_created integer, data text);
            insert into session values ('session-refresh', null, 1784073600000,
                                        'reviewer-openai', 1);
            insert into message values ('message-refresh', 'session-refresh', 1784073600000,
                                        '{"model":{"modelID":"model-refresh"}}');
        """)
        source.executemany(
            "insert into part values (?, 'message-refresh', 'session-refresh', ?, ?)",
            [(f"part-{index}", 1784073500000 if index == 21 else 1784073600000 + index, json.dumps(
                {"type": "tool", "tool": "read", "state": {"status": "failed"}}
                if index == 20 else {"type": "text", "text": "DBSCTR" if index == 0 else f"neutral-{index}"}
            )) for index in range(40)],
        )
        source.commit()
        source.close()
        state = Path(self.temp.name) / "history-refresh-state"
        reviews = state / "reviews"
        reviews.mkdir(parents=True, mode=0o700)
        stale = sqlite3.connect(reviews / "history-source-index.sqlite3")
        stale.executescript("create table index_meta (key text primary key,value text);"
                            "insert into index_meta values ('schema_version','3');"
                            "create table stale_schema (value text);")
        stale.commit()
        stale.close()
        os.chmod(reviews / "history-source-index.sqlite3", 0o600)

        refreshed = json.loads(run(
            self.repo, "history-source-index-refresh", "--database", str(database),
            "--state-root", str(state),
        ).stdout)
        self.assertEqual(set(refreshed), {
            "schema_version", "state", "captured_at", "duration_ms", "indexed_sessions",
            "material_rows",
        })
        self.assertEqual((refreshed["schema_version"], refreshed["state"],
                          refreshed["indexed_sessions"], refreshed["material_rows"]),
                         (1, "ready", 1, 33))
        sidecar = state / "reviews/history-source-index.sqlite3"
        indexed = sqlite3.connect(sidecar)
        self.assertEqual(indexed.execute(
            "select value from index_meta where key='schema_version'").fetchone(), ("3",))
        self.assertEqual(tuple(row[1] for row in indexed.execute(
            "pragma table_info(index_generations)")), (
                "generation_id", "state", "source_device", "source_inode", "schema_digest",
                "privacy_epoch_digest", "captured_at", "target_session_ceiling",
                "target_message_ceiling", "target_part_ceiling", "covered_session_ceiling",
                "covered_message_ceiling", "covered_part_ceiling", "session_row_count",
                "message_row_count", "part_row_count", "material_row_count", "created_at",
                "completed_at",
            ))
        self.assertEqual(tuple(row[1] for row in indexed.execute("pragma table_info(index_rows)")), (
            "generation_id", "part_rowid", "session_id", "part_time", "material_kind",
            "eligibility_flags", "tool_name", "tool_key_digest", "tool_state", "failure_class",
            "disposition_digest",
        ))
        self.assertEqual(indexed.execute(
            "select material_kind,tool_name,failure_class from index_rows where part_rowid=21"
        ).fetchone(), ("tool", "read", "tool_failed"))
        self.assertEqual(indexed.execute(
            "select material_kind from index_rows where part_rowid=22").fetchone(), ("boundary",))
        indexed.close()
        self.assertNotIn(b"neutral-20", sidecar.read_bytes())

        status = json.loads(run(
            self.repo, "history-source-index-status", "--state-root", str(state),
        ).stdout)
        self.assertEqual(set(status), {
            "schema_version", "state", "captured_at", "age_seconds", "covered_part_ceiling",
        })
        self.assertEqual((status["schema_version"], status["state"], status["captured_at"],
                          status["covered_part_ceiling"]),
                         (1, "ready", refreshed["captured_at"], 40))
        self.assertGreaterEqual(status["age_seconds"], 0)
        retired = run(self.repo, "history-source-index-maintain", "--database", str(database),
                      "--state-root", str(state), ok=False)
        self.assertIn("invalid choice", retired.stderr)
        aggregate = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "1", "--aggregate-only",
        ).stdout)
        self.assertEqual((aggregate["mode"], aggregate["selected_count"]), ("aggregate", 1))

    def test_history_aggregate_and_incident_summary_use_private_source_index(self):
        database = Path(self.temp.name) / "history-summary.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer,
                                  model text, tokens_input integer, project_id text);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
        """)
        for index in range(3):
            timestamp = 1784073600000 + index
            connection.execute("insert into session values (?, ?, 'DBSCTR', ?, ?, ?, ?)",
                               (f"session-{index}", "session-1" if index == 2 else None,
                                timestamp, f"model-{index}", index + 1, f"project-{index}"))
            connection.execute("insert into message values (?, ?, ?, '{}')",
                               (f"message-{index}", f"session-{index}", timestamp))
            connection.execute("insert into part values (?, ?, ?, ?, ?, ?)",
                               (f"part-{index}", f"message-{index}", f"session-{index}",
                                timestamp, timestamp, json.dumps({"type": "text", "text": "DBSCTR"})))
        connection.execute("insert into part values ('failed-read', 'message-2', 'session-2', "
                           "1784073600100, 1784073600100, ?)", (json.dumps({
                               "type": "tool", "tool": "read", "state": {
                                   "status": "failed", "error": {"code": "TIMEOUT"},
                               },
                           }),))
        connection.execute("insert into part values ('failed-private', 'message-2', 'session-2', "
                           "1784073600101, 1784073600101, ?)", (json.dumps({
                               "type": "tool", "tool": "private_tool", "state": {
                                   "status": "error", "error": {"name": "EACCES"},
                               },
                           }),))
        connection.executemany(
            "insert into part values (?, 'message-1', 'session-1', ?, ?, ?)",
            [(f"interior-{index:02}", 1784073600010 + index, 1784073600010 + index,
              json.dumps({"type": "text", "text": f"neutral {index}"})) for index in range(34)],
        )
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "history-summary-state"

        unavailable = run(self.repo, "review-history", "--database", str(database),
                          "--state-root", str(state), "--limit", "2", "--aggregate-only", ok=False)
        self.assertEqual(unavailable.returncode, 75)
        self.assertEqual(unavailable.stderr, "source_index_unavailable\n")
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_source_index", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        index_module = importlib.util.module_from_spec(spec)
        loader.exec_module(index_module)
        maintenance = SimpleNamespace(database=str(database), state_root=str(state))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            index_module.command_history_source_index_refresh(maintenance)
        maintained = json.loads(output.getvalue())
        self.assertEqual((maintained["state"], maintained["material_rows"]), ("ready", 36))
        sidecar = state / "reviews/history-source-index.sqlite3"
        self.assertEqual(sidecar.stat().st_mode & 0o777, 0o600)
        indexed = sqlite3.connect(sidecar)
        self.assertEqual(indexed.execute(
            "select value from index_meta where key='schema_version'").fetchone(), ("3",))
        self.assertEqual({row[0] for row in indexed.execute(
            "select name from sqlite_master where type='table'")}, {
                "index_meta", "index_generations", "index_sessions", "index_session_values",
                "index_rows", "active_generation",
            })
        self.assertEqual({row[0] for row in indexed.execute(
            "select name from sqlite_master where type='index' and name not like 'sqlite_autoindex_%'")}, {
                "index_sessions_membership", "index_rows_ascending", "index_rows_recovery",
                "index_rows_incident",
            })
        index_sql = dict(indexed.execute(
            "select name,sql from sqlite_master where type='index' and name in "
            "('index_rows_recovery','index_rows_incident')"))
        self.assertIn("WHERE tool_key_digest IS NOT NULL", index_sql["index_rows_recovery"])
        self.assertIn("WHERE tool_state='failed'", index_sql["index_rows_incident"])
        self.assertEqual(indexed.execute("select count(*) from index_rows").fetchone()[0], 36)
        self.assertEqual({row[1] for row in indexed.execute("pragma table_info(index_rows)")},
                         {"generation_id", "part_rowid", "session_id", "part_time", "material_kind",
                          "eligibility_flags", "tool_name", "tool_key_digest",
                          "tool_state", "failure_class", "disposition_digest"})
        generation_before = indexed.execute("select generation_id from active_generation").fetchone()[0]
        indexed_boundaries = indexed.execute("""
            select session_id,part_time,part_rowid from index_rows
            where generation_id=? and material_kind in ('boundary','both')
            order by session_id,part_time,part_rowid
        """, (generation_before,)).fetchall()
        indexed.close()
        source = sqlite3.connect(database)
        source_boundaries = source.execute("""
            select session_id,time_created,rowid from (
              select session_id,time_created,rowid,
                     row_number() over (partition by session_id order by time_created,rowid) first_rank,
                     row_number() over (partition by session_id order by time_created desc,rowid desc) last_rank
              from part
            ) where first_rank<=16 or last_rank<=16 order by session_id,time_created,rowid
        """).fetchall()
        source.close()
        self.assertEqual(indexed_boundaries, source_boundaries)
        self.assertNotIn(b"DBSCTR", sidecar.read_bytes())
        self.assertNotIn(b"failed-private", sidecar.read_bytes())

        def maintain_cli():
            return json.loads(run(
                self.repo, "history-source-index-refresh", "--database", str(database),
                "--state-root", str(state)).stdout)

        validated_index = index_module.require_history_source_index(SimpleNamespace(
            database=str(database), state_root=str(state)))
        source = sqlite3.connect(database)
        source.execute("insert into part values ('ceiling-race', 'message-0', 'session-0', "
                       "1784073600005, 1784073600005, '{}')")
        source.commit()
        stable = index_module.review_scan(SimpleNamespace(
            database=str(database), state_root=str(state), limit=100, cursor=0, snapshot=None,
            session_ceiling=None, part_ceiling=None, database_digest=None, exclusion_digest=None,
            excluded_session_id=None, excluded_message_id=None, source_index=validated_index,
            lock_held=True, include_reviewed=True, history_metrics=False, history_all=True,
            bind_history=True, membership_only=True, metric_session_ids=None,
        ))
        self.assertEqual(stable["part_ceiling"], validated_index["validated_part_ceiling"])
        source.execute("delete from part where id='ceiling-race'")
        source.commit()
        source.close()

        first_run = subprocess.run(
            [sys.executable, str(SCRIPT), "review-history", "--database", str(database),
             "--state-root", str(state), "--limit", "2", "--aggregate-only"],
            cwd=self.repo, text=True, capture_output=True, env=isolated_env(),
        )
        self.assertEqual(first_run.returncode, 0, first_run.stderr)
        first = json.loads(first_run.stdout)
        self.assertEqual(first["mode"], "aggregate")
        self.assertEqual(first["selected_count"], 2)
        self.assertEqual(first["metrics"]["tokens"], {
            "available_count": 2, "unavailable_count": 0, "mean": 2, "p50": 2, "p90": 3,
        })
        self.assertEqual(first["cohort"]["sessions"]["relation"],
                         {"primary": 1, "child": 1, "unavailable": 0})
        self.assertNotIn("session-", json.dumps(first))
        self.assertNotIn("cycle_id", json.dumps(first))
        detailed = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "100",
        ).stdout)
        ledger = sqlite3.connect(state / "reviews/ledger.sqlite3")
        captured_ids = [row[0] for row in ledger.execute(
            "select session_id from history_capture_members where capture_id=? order by position",
            (first["capture_id"],))]
        ledger.close()
        self.assertEqual(captured_ids, [item["session_id"] for item in detailed["candidates"]])
        source = sqlite3.connect(database)
        source.execute("update part set data=?,time_updated=time_updated+1 where id='part-1'",
                       (json.dumps({"type": "text", "text": "DBSCTR changed"}),))
        source.commit()
        source.close()
        changed_page = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--cursor", "0", "--capture-id", first["capture_id"],
            "--aggregate-only",
        ).stdout)
        self.assertEqual(changed_page["digest"], first["digest"])
        source = sqlite3.connect(database)
        source.execute("update part set data=?,time_updated=time_updated-1 where id='part-1'",
                       (json.dumps({"type": "text", "text": "DBSCTR"}),))
        source.commit()
        source.close()
        source = sqlite3.connect(database)
        source.execute("update part set data=?,time_updated=time_updated+1 where id='interior-10'",
                       (json.dumps({"type": "text", "text": "interior changed"}),))
        source.commit()
        source.close()
        changed_interior = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--cursor", "0", "--capture-id", first["capture_id"],
            "--aggregate-only",
        ).stdout)
        self.assertEqual(changed_interior["digest"], first["digest"])
        source = sqlite3.connect(database)
        source.execute("update part set data=?,time_updated=time_updated-1 where id='interior-10'",
                       (json.dumps({"type": "text", "text": "neutral 10"}),))
        source.commit()
        source.close()
        source = sqlite3.connect(database)
        source.execute("update message set data='{\"changed\":true}' where id='message-1'")
        source.commit()
        source.close()
        changed_message = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--cursor", "0", "--capture-id", first["capture_id"],
            "--aggregate-only",
        ).stdout)
        self.assertEqual(changed_message["digest"], first["digest"])
        source = sqlite3.connect(database)
        source.execute("update message set data='{}' where id='message-1'")
        source.commit()
        source.close()
        second_run = subprocess.run(
            [sys.executable, str(SCRIPT), "review-history", "--database", str(database),
             "--state-root", str(state), "--limit", "2", "--cursor", "2",
             "--capture-id", first["capture_id"], "--aggregate-only"],
            cwd=self.repo, text=True, capture_output=True, env=isolated_env(),
        )
        self.assertEqual(second_run.returncode, 0, second_run.stderr)
        second = json.loads(second_run.stdout)
        self.assertEqual(second["selected_count"], 1)
        self.assertIsNone(second["continuation"])
        source = sqlite3.connect(database)
        source.execute("update message set data='{\"page\":2}' where id='message-0'")
        source.commit()
        source.close()
        changed_second = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--cursor", "2", "--capture-id", first["capture_id"],
            "--aggregate-only",
        ).stdout)
        self.assertEqual(changed_second["digest"], second["digest"])
        source = sqlite3.connect(database)
        source.execute("update message set data='{}' where id='message-0'")
        source.commit()
        source.close()
        filtered = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--project-digest", hashlib.sha256(b"project-1").hexdigest(),
            "--aggregate-only",
        ).stdout)
        self.assertEqual((filtered["selected_count"], filtered["metrics"]["tokens"]["mean"]), (1, 2))
        detailed_capture = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--capture",
        ).stdout)
        unbound_capture = run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--capture-id", detailed_capture["capture_id"],
            "--aggregate-only", ok=False,
        )
        self.assertEqual((unbound_capture.returncode, unbound_capture.stderr),
                         (75, "source_index_unavailable\n"))

        source = sqlite3.connect(database)
        source.execute("insert into session values "
                       "('session-empty', null, 'empty', 1784073600300, null, null, null)")
        source.commit()
        source.close()
        session_stale = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                       "--state-root", str(state), "--summary-only").stdout)
        self.assertEqual(session_stale["signal_count"], 2)
        maintain_cli()
        extension = sqlite3.connect(sidecar)
        session_generation = extension.execute(
            "select generation_id from active_generation").fetchone()[0]
        self.assertNotEqual(session_generation, generation_before)
        extension.close()

        summary = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                 "--state-root", str(state), "--summary-only").stdout)
        self.assertEqual(summary["mode"], "summary")
        self.assertEqual(summary["signal_count"], 2)
        self.assertEqual(summary["groups"], [
            {"tool": "read", "failure_class": "timed_out", "recovered": False, "count": 1},
            {"tool": "unknown", "failure_class": "permission_denied", "recovered": False, "count": 1},
        ])
        self.assertNotIn("session-", json.dumps(summary))
        self.assertNotIn("failed-", json.dumps(summary))

        source = sqlite3.connect(database)
        source.execute("insert into part values ('late-failure', 'message-2', 'session-2', "
                       "1784073600200, 1784073600200, ?)", (json.dumps({
                           "type": "tool", "tool": "bash", "state": {"status": "failed"},
                       }),))
        source.commit()
        source.close()
        stale = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                               "--state-root", str(state), "--summary-only").stdout)
        self.assertEqual(stale["signal_count"], 2)
        maintain_cli()
        extension = sqlite3.connect(sidecar)
        part_generation = extension.execute("select generation_id from active_generation").fetchone()[0]
        self.assertNotEqual(part_generation, session_generation)
        extension.close()
        refreshed = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                    "--state-root", str(state), "--summary-only").stdout)
        self.assertEqual(refreshed["signal_count"], 3)
        source = sqlite3.connect(database)
        source.execute("insert into part values ('late-success', 'message-2', 'session-2', "
                       "1784073600201, 1784073600201, ?)", (json.dumps({
                           "type": "tool", "tool": "bash", "state": {"status": "completed"},
                       }),))
        source.commit()
        source.close()
        maintain_cli()
        recovered = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                   "--state-root", str(state), "--summary-only").stdout)
        self.assertIn({"tool": "bash", "failure_class": "tool_failed", "recovered": True, "count": 1},
                      recovered["groups"])
        extended_run = subprocess.run(
            [sys.executable, str(SCRIPT), "review-history", "--database", str(database),
             "--state-root", str(state), "--limit", "2", "--cursor", "2",
             "--capture-id", first["capture_id"], "--aggregate-only"], cwd=self.repo,
            text=True, capture_output=True, env=isolated_env(),
        )
        self.assertEqual(extended_run.returncode, 0, extended_run.stderr)
        self.assertEqual(json.loads(extended_run.stdout)["selected_count"], 1)
        source = sqlite3.connect(database)
        source.execute("update part set time_created=time_created+1 where id='part-0'")
        source.commit()
        source.close()
        stale_key = json.loads(run(self.repo, "incident-scan", "--database", str(database),
                                   "--state-root", str(state), "--summary-only").stdout)
        self.assertEqual(stale_key["signal_count"], 3)
        maintain_cli()
        replacement = sqlite3.connect(sidecar)
        replacement_generation = replacement.execute(
            "select generation_id from active_generation").fetchone()[0]
        replacement.close()
        self.assertNotEqual(replacement_generation, generation_before)
        source = sqlite3.connect(database)
        source.execute("delete from part where id in ('late-failure','late-success')")
        source.commit()
        source.close()
        maintain_cli()
        regression = sqlite3.connect(sidecar)
        regression_generation = regression.execute(
            "select generation_id from active_generation").fetchone()[0]
        regression.close()
        self.assertNotEqual(regression_generation, replacement_generation)

        loader = importlib.machinery.SourceFileLoader("dbsctrctl_incident_summary", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        self.assertEqual(module.incident_failure_class(
            {"error": {"code": "not mapped", "name": "EACCES"}}, "error"), "tool_error")

        run(self.repo, "review-forget", "--database", str(database),
            "--state-root", str(state), "--session-id", "session-2")
        self.assertFalse(sidecar.exists())
        maintain_cli()
        rebuilt = sqlite3.connect(sidecar)
        self.assertEqual(rebuilt.execute(
            "select count(*) from index_rows where session_id in ('session-1','session-2')").fetchone()[0], 0)
        post_forget = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--aggregate-only",
        ).stdout)
        self.assertEqual(post_forget["selected_count"], 1)
        post_forget_incidents = json.loads(run(
            self.repo, "incident-scan", "--database", str(database), "--state-root", str(state),
            "--summary-only",
        ).stdout)
        self.assertEqual(post_forget_incidents["signal_count"], 0)
        os.chmod(sidecar, 0o644)
        unsafe_mode = run(self.repo, "incident-scan", "--database", str(database),
                          "--state-root", str(state), "--summary-only", ok=False)
        self.assertEqual((unsafe_mode.returncode, unsafe_mode.stderr),
                         (75, "source_index_unavailable\n"))
        os.chmod(sidecar, 0o600)
        rebuilt.execute("create table unexpected_payload (value text)")
        rebuilt.commit()
        extra_object = run(self.repo, "incident-scan", "--database", str(database),
                           "--state-root", str(state), "--summary-only", ok=False)
        self.assertEqual((extra_object.returncode, extra_object.stderr),
                         (75, "source_index_unavailable\n"))
        rebuilt.execute("drop table unexpected_payload")
        rebuilt.execute("alter table index_rows add column payload text")
        rebuilt.commit()
        rebuilt.close()
        corrupt = run(self.repo, "incident-scan", "--database", str(database),
                      "--state-root", str(state), "--summary-only", ok=False)
        self.assertEqual((corrupt.returncode, corrupt.stderr), (75, "source_index_unavailable\n"))
        sidecar.unlink()
        sidecar.symlink_to(database)
        unsafe_link = run(self.repo, "history-source-index-refresh", "--database", str(database),
                          "--state-root", str(state), ok=False)
        self.assertIn("history source index is unsafe", unsafe_link.stderr)

    def test_history_aggregate_reports_authoritative_zero_tool_calls(self):
        database = Path(self.temp.name) / "history-zero.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer,
                                  agent text, tokens_input integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               data text);
            insert into session values ('session-zero', null, 'empty', 1784073600000,
                                        'reviewer-openai', 0);
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "history-zero-state"
        for _ in range(20):
            maintained = json.loads(run(
                self.repo, "history-source-index-refresh", "--database", str(database),
                "--state-root", str(state)).stdout)
            if maintained["state"] == "ready":
                break
        self.assertEqual(maintained["state"], "ready")
        aggregate = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "1", "--aggregate-only",
        ).stdout)
        self.assertEqual(aggregate["metrics"]["tool_calls"], {
            "available_count": 1, "unavailable_count": 0, "mean": 0, "p50": 0, "p90": 0,
        })

    def test_history_source_index_finishes_captured_target_while_source_appends(self):
        database = Path(self.temp.name) / "history-append.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text,
                               time_created integer, data text);
            insert into session values ('session-append', 1784073600000);
            insert into message values ('message-append', 'session-append', 1784073600000, '{}');
        """)
        connection.executemany(
            "insert into part values (?, 'message-append', 'session-append', ?, '{}')",
            [(f"part-{index}", 1784073600000 + index) for index in range(25)],
        )
        connection.commit()
        connection.execute("pragma journal_mode=wal")
        connection.close()
        state = Path(self.temp.name) / "history-append-state"
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_append_index", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        args = SimpleNamespace(database=str(database), state_root=str(state))
        original_insert = module.history_projection_insert_session
        appended = [False]

        def insert_and_append(*values):
            result = original_insert(*values)
            if not appended[0]:
                writer = sqlite3.connect(database)
                writer.execute("insert into part values "
                               "('part-appended', 'message-append', 'session-append', "
                               "1784073600100, '{}')")
                writer.commit()
                writer.close()
                appended[0] = True
            return result

        output = io.StringIO()
        with mock.patch.object(module, "history_projection_insert_session", side_effect=insert_and_append), \
                contextlib.redirect_stdout(output):
            module.command_history_source_index_refresh(args)
        captured = json.loads(output.getvalue())
        self.assertEqual((captured["state"], captured["material_rows"]), ("ready", 25))
        sidecar = sqlite3.connect(state / "reviews/history-source-index.sqlite3")
        captured_generation = sidecar.execute("select generation_id from active_generation").fetchone()[0]
        self.assertEqual(sidecar.execute(
            "select covered_part_ceiling from index_generations where generation_id=?",
            (captured_generation,)).fetchone(), (25,))
        sidecar.close()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            module.command_history_source_index_refresh(args)
        extended = json.loads(output.getvalue())
        sidecar = sqlite3.connect(state / "reviews/history-source-index.sqlite3")
        extended_generation = sidecar.execute("select generation_id from active_generation").fetchone()[0]
        sidecar.close()
        self.assertEqual((extended["state"], extended["material_rows"]), ("ready", 26))
        self.assertNotEqual(extended_generation, captured_generation)

    def test_review_snapshot_excludes_sessions_created_during_pagination(self):
        database = Path(self.temp.name) / "snapshot.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'DBSCTR one', 1784073600000);
            insert into session values ('session-2', null, 'DBSCTR two', 1784073601000);
            insert into message values ('message-1', 'session-1', 1784073600000, '{}');
            insert into message values ('message-2', 'session-2', 1784073601000, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000, 'DBSCTR one');
            insert into part values ('part-2', 'message-2', 'session-2', 1784073601000, 'DBSCTR two');
        """)
        connection.commit()
        state = Path(self.temp.name) / "snapshot-state"
        first = json.loads(run(self.repo, "review-scan", "--database", str(database),
                               "--state-root", str(state), "--limit", "1", "--cursor", "0").stdout)
        connection.execute("insert into session values ('session-new', null, 'DBSCTR new', ?)",
                           (first["snapshot"],))
        connection.execute("insert into message values ('message-new', 'session-new', ?, '{}')",
                           (first["snapshot"],))
        connection.execute("insert into part values ('part-new', 'message-new', 'session-new', ?, 'DBSCTR new')",
                           (first["snapshot"],))
        connection.commit()
        continuation = ["review-scan", "--database", str(database), "--state-root", str(state),
                        "--limit", "10", "--cursor", "1", "--snapshot", str(first["snapshot"]),
                        "--session-ceiling", str(first["session_ceiling"]),
                        "--part-ceiling", str(first["part_ceiling"]),
                        "--database-digest", first["database_digest"]]
        second = json.loads(run(self.repo, *continuation).stdout)
        self.assertNotIn("session-new", second["session_ids"])
        connection.execute("update part set data='neutral mutation' where id='part-2'")
        connection.commit()
        connection.close()
        changed = run(self.repo, *continuation, ok=False)
        self.assertIn("changed within the review snapshot", changed.stderr)

    def test_review_excludes_active_reviewer_tree_from_snapshot_completion_and_history_save(self):
        database = Path(self.temp.name) / "excluded-reviewer.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('active-tool', null, 'DBSCTR active', 1784073600000);
            insert into session values ('active-child', 'active-tool', 'DBSCTR child', 1784073600001);
            insert into session values ('included-1', null, 'DBSCTR one', 1784073600002);
            insert into session values ('included-2', null, 'DBSCTR two', 1784073600003);
            insert into message values ('message-active', 'active-tool', 1784073600000, '{}');
            insert into message values ('message-child', 'active-child', 1784073600001, '{}');
            insert into message values ('message-one', 'included-1', 1784073600002, '{}');
            insert into message values ('message-two', 'included-2', 1784073600003, '{}');
            insert into part values ('part-active', 'message-active', 'active-tool', 1784073600000, 'DBSCTR active');
            insert into part values ('part-child', 'message-child', 'active-child', 1784073600001, 'DBSCTR child');
            insert into part values ('part-one', 'message-one', 'included-1', 1784073600002, 'DBSCTR one');
            insert into part values ('part-two', 'message-two', 'included-2', 1784073600003, 'DBSCTR two');
        """)
        connection.commit()
        state = Path(self.temp.name) / "excluded-reviewer-state"
        invalid = run(self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
                      "--limit", "1", "--cursor", "0", "--excluded-session-id", "/active-tool", ok=False)
        self.assertIn("invalid excluded session ID", invalid.stderr)
        first = json.loads(run(self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
                               "--limit", "1", "--cursor", "0", "--excluded-session-id", "active-tool").stdout)
        self.assertEqual(first["session_ids"], ["included-1"])
        self.assertNotIn("active-tool", json.dumps(first))
        self.assertNotIn("active-child", json.dumps(first))
        from_child = json.loads(run(
            self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
            "--limit", "10", "--cursor", "0", "--excluded-session-id", "active-child",
        ).stdout)
        self.assertEqual(from_child["session_ids"], ["included-1", "included-2"])
        self.assertNotIn("active-tool", json.dumps(from_child))
        from_message = json.loads(run(
            self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
            "--limit", "10", "--cursor", "0", "--excluded-session-id", "detached-tool",
            "--excluded-message-id", "message-active",
        ).stdout)
        self.assertEqual(from_message["session_ids"], ["included-1", "included-2"])
        self.assertNotIn("active-tool", json.dumps(from_message))
        connection.execute("update part set data='active mutation' where id='part-child'")
        connection.commit()
        continued = json.loads(run(
            self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
            "--limit", "1", "--cursor", "1", "--snapshot", str(first["snapshot"]),
            "--session-ceiling", str(first["session_ceiling"]), "--part-ceiling", str(first["part_ceiling"]),
            "--database-digest", first["database_digest"], "--exclusion-digest", first["exclusion_digest"],
        ).stdout)
        self.assertEqual(continued["session_ids"], ["included-2"])
        report = {
            "session_ids": first["session_ids"], "cycle_ids": first["cycle_ids"], "scan_digest": first["digest"],
            "snapshot": first["snapshot"], "session_ceiling": first["session_ceiling"],
            "part_ceiling": first["part_ceiling"], "database_digest": first["database_digest"],
            "exclusion_digest": first["exclusion_digest"],
            "limit": 1, "cursor": 0, "decision": "reviewed",
        }
        run(self.repo, "review-complete", "--report-json", json.dumps(report), "--scan-digest", first["digest"],
            "--database", str(database), "--state-root", str(state))
        saved = ledger_text(state)
        self.assertNotIn("active-tool", saved)
        self.assertNotIn("active-child", saved)
        history_scan = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--excluded-session-id", "active-tool",
        ).stdout)
        history = {
            "schema_version": 1, "cohort": ["included-2"], "query_digest": history_scan["digest"],
            "rubric": {"name": "history", "version": "1", "digest": "a" * 64},
            "snapshot": history_scan["snapshot"], "session_ceiling": history_scan["session_ceiling"],
            "part_ceiling": history_scan["part_ceiling"], "database_digest": history_scan["database_digest"],
            "findings": ["sanitized"],
        }
        connection.execute("update part set data='another active mutation' where id='part-active'")
        connection.commit()
        run(self.repo, "review-history-save", "--database", str(database), "--state-root", str(state),
            "--report-json", json.dumps(history), "--excluded-session-id", "active-tool")
        self.assertNotIn("active-tool", ledger_text(state))
        connection.execute("update part set data='included mutation' where id='part-two'")
        connection.commit()
        connection.close()
        changed = run(
            self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
            "--limit", "1", "--cursor", "1", "--snapshot", str(first["snapshot"]),
            "--session-ceiling", str(first["session_ceiling"]), "--part-ceiling", str(first["part_ceiling"]),
            "--database-digest", first["database_digest"], "--exclusion-digest", first["exclusion_digest"], ok=False,
        )
        self.assertIn("changed within the review snapshot", changed.stderr)

    def test_review_completion_allows_unrelated_snapshot_mutation(self):
        database = Path(self.temp.name) / "concurrent-completion.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'DBSCTR one', 1784073600000);
            insert into session values ('session-2', null, 'DBSCTR two', 1784073601000);
            insert into message values ('message-1', 'session-1', 1784073600000, '{}');
            insert into message values ('message-2', 'session-2', 1784073601000, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000, 'DBSCTR one');
            insert into part values ('part-2', 'message-2', 'session-2', 1784073601000, 'DBSCTR two');
        """)
        connection.commit()
        state = Path(self.temp.name) / "concurrent-completion-state"
        scan = json.loads(run(
            self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
            "--limit", "1", "--cursor", "0",
        ).stdout)
        self.assertEqual(scan["session_ids"], ["session-1"])
        connection.execute("update part set data='unrelated active mutation' where id='part-2'")
        connection.commit()
        connection.close()
        report = {
            "session_ids": scan["session_ids"], "cycle_ids": scan["cycle_ids"],
            "scan_digest": scan["digest"], "snapshot": scan["snapshot"],
            "session_ceiling": scan["session_ceiling"], "part_ceiling": scan["part_ceiling"],
            "database_digest": "f" * 64, "limit": 1, "cursor": 0,
            "decision": "reviewed",
        }
        run(self.repo, "review-complete", "--report-json", json.dumps(report),
            "--scan-digest", scan["digest"], "--database", str(database), "--state-root", str(state))
        stored = ledger_text(state)
        self.assertIn("session-1", stored)
        self.assertNotIn("f" * 64, stored)

    def test_review_completion_rejects_selected_source_mutation(self):
        database = Path(self.temp.name) / "selected-source.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (
                id text primary key, parent_id text, title text, time_created integer,
                project_id text, cost real, tokens_input integer
            );
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'DBSCTR one', 1784073600000, 'project-1', 1.0, 10);
            insert into message values ('message-1', 'session-1', 1784073600000, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000, 'DBSCTR one');
        """)
        connection.commit()
        state = Path(self.temp.name) / "selected-source-state"
        scan = json.loads(run(
            self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
            "--limit", "1", "--cursor", "0",
        ).stdout)
        report = {
            "session_ids": scan["session_ids"], "cycle_ids": scan["cycle_ids"],
            "scan_digest": scan["digest"], "snapshot": scan["snapshot"],
            "session_ceiling": scan["session_ceiling"], "part_ceiling": scan["part_ceiling"],
            "database_digest": scan["database_digest"], "limit": 1, "cursor": 0,
            "decision": "reviewed",
        }
        connection.execute("update session set cost=2.0, tokens_input=20 where id='session-1'")
        connection.execute("update part set data='DBSCTR changed' where id='part-1'")
        connection.commit()
        connection.close()
        changed = run(
            self.repo, "review-complete", "--report-json", json.dumps(report),
            "--scan-digest", scan["digest"], "--database", str(database),
            "--state-root", str(state), ok=False,
        )
        self.assertIn("changed within the review snapshot", changed.stderr)

    def test_review_completion_rejects_changed_candidate_metadata(self):
        database = Path(self.temp.name) / "changed.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'DBSCTR one', 1784073600000);
            insert into session values ('session-2', 'session-1', 'child', 1784073601000);
            insert into message values ('message-1', 'session-1', 1784073600000, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000, 'DBSCTR one');
        """)
        connection.commit()
        state = Path(self.temp.name) / "changed-state"
        scan = json.loads(run(self.repo, "review-scan", "--database", str(database),
                              "--state-root", str(state), "--limit", "10", "--cursor", "0").stdout)
        report = Path(self.temp.name) / "changed-report.json"
        report.write_text(json.dumps({"session_ids": scan["session_ids"], "cycle_ids": scan["cycle_ids"],
                                       "scan_digest": scan["digest"], "snapshot": scan["snapshot"],
                                       "session_ceiling": scan["session_ceiling"], "part_ceiling": scan["part_ceiling"],
                                       "database_digest": scan["database_digest"],
                                      "limit": 10, "cursor": 0, "decision": "reviewed"}))
        connection.execute("update session set parent_id = null where id = 'session-2'")
        connection.commit()
        connection.close()
        result = run(self.repo, "review-complete", "--report", str(report),
                     "--scan-digest", scan["digest"], "--database", str(database),
                     "--state-root", str(state), ok=False)
        self.assertIn("changed within the review snapshot", result.stderr)
        self.assertEqual(list((state / "reviews").glob("*.json")), [])

    def test_review_snapshot_excludes_later_parts_and_children(self):
        database = Path(self.temp.name) / "later-content.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'one', 1784073600000);
            insert into session values ('session-2', null, 'two', 1784073601000);
            insert into message values ('message-1', 'session-1', 1784073600000, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000, 'DBSCTR one');
        """)
        connection.commit()
        state = Path(self.temp.name) / "later-content-state"
        first = json.loads(run(self.repo, "review-scan", "--database", str(database),
                               "--state-root", str(state), "--limit", "10", "--cursor", "0").stdout)
        later = first["snapshot"] + 1
        connection.execute("insert into message values ('message-2', 'session-2', ?, '{}')", (later,))
        connection.execute("insert into part values ('part-2', 'message-2', 'session-2', ?, 'DBSCTR two')", (later,))
        connection.execute("insert into session values ('child-new', 'session-1', 'child', ?)", (later,))
        connection.commit()
        connection.close()
        repeated = json.loads(run(self.repo, "review-scan", "--database", str(database),
                                   "--state-root", str(state), "--limit", "10", "--cursor", "0",
                                   "--snapshot", str(first["snapshot"]),
                                   "--session-ceiling", str(first["session_ceiling"]),
                                   "--part-ceiling", str(first["part_ceiling"]),
                                   "--database-digest", first["database_digest"]).stdout)
        self.assertEqual(repeated, first)

    def test_historical_exclusion_covers_archives_replays_and_existing_evidence(self):
        database = Path(self.temp.name) / "historical-family.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('caller', null, 1784073600000);
            insert into session values ('child', 'caller', 1784073600001);
            insert into session values ('grandchild', 'child', 1784073600002);
            insert into session values ('other', null, 1784073600003);
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "historical-family-state"
        history = state / "reviews/history"
        history.mkdir(parents=True)
        os.chmod(state / "reviews", 0o700)
        os.chmod(history, 0o700)
        (state / "reviews/.lock").touch()
        for index, session_id in enumerate(("caller", "child", "grandchild", "other")):
            path = history / f"{session_id}.json"
            path.write_text(json.dumps({
                "schema_version": 1, "session_id": session_id,
                "completed_at": str(1784073600000 + index), "method_revision": "3.16", "context": "test",
                "project_digest": "a" * 64, "cycles": [], "aggregates": {}, "reviewed_status": "reviewed",
            }))
            os.chmod(path, 0o600)
        archive_only = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--archive-only", "--excluded-session-id", "caller",
        ).stdout)
        self.assertEqual(archive_only["session_ids"], ["other"])
        report = {"schema_version": 1, "cohort": ["child"], "query_digest": "b" * 64,
                  "rubric": {"name": "history", "version": "1", "digest": "c" * 64}, "findings": ["safe"]}
        run(self.repo, "review-migrate", "--state-root", str(state))
        saved = json.loads(run(self.repo, "review-history-save", "--database", str(database),
                               "--state-root", str(state), "--report-json", json.dumps(report)).stdout)
        replay = run(self.repo, "review-history", "--database", str(database), "--state-root", str(state),
                     "--replay", saved["report_id"], "--excluded-session-id", "caller", ok=False)
        self.assertIn("intersects the excluded session family", replay.stderr)
        report["cohort"] = ["grandchild"]
        rejected = run(self.repo, "review-history-save", "--database", str(database), "--state-root", str(state),
                       "--report-json", json.dumps(report), "--excluded-session-id", "caller", ok=False)
        self.assertIn("contains an excluded session", rejected.stderr)

    def test_review_exclusion_handles_no_parent_schema_and_orphan_part_mutation(self):
        no_parent = Path(self.temp.name) / "no-parent.db"
        connection = __import__("sqlite3").connect(no_parent)
        connection.executescript("""
            create table session (id text primary key, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('caller', 1784073600000);
            insert into session values ('other', 1784073600001);
            insert into message values ('caller-message', 'caller', 1784073600000, '{}');
            insert into message values ('other-message', 'other', 1784073600001, '{}');
            insert into part values ('caller-part', 'caller-message', 'caller', 1784073600000, 'DBSCTR');
            insert into part values ('other-part', 'other-message', 'other', 1784073600001, 'DBSCTR');
        """)
        connection.commit()
        no_parent_scan = json.loads(run(
            self.repo, "review-scan", "--database", str(no_parent), "--state-root", str(Path(self.temp.name) / "no-parent-state"),
            "--limit", "10", "--cursor", "0", "--excluded-session-id", "caller",
        ).stdout)
        self.assertEqual(no_parent_scan["session_ids"], ["other"])
        orphan = Path(self.temp.name) / "orphan.db"
        connection = __import__("sqlite3").connect(orphan)
        connection.executescript("""
            create table session (id text primary key, parent_id text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('included', null, 1784073600000);
            insert into message values ('included-message', 'included', 1784073600000, '{}');
            insert into part values ('included-part', 'included-message', 'included', 1784073600000, 'DBSCTR');
            insert into part values ('orphan-part', 'missing-message', 'included', 1784073600001, 'before');
        """)
        connection.commit()
        first = json.loads(run(self.repo, "review-scan", "--database", str(orphan),
                               "--state-root", str(Path(self.temp.name) / "orphan-state"),
                               "--limit", "10", "--cursor", "0").stdout)
        connection.execute("update part set data='after' where id='orphan-part'")
        connection.commit()
        connection.close()
        changed = run(
            self.repo, "review-scan", "--database", str(orphan), "--state-root", str(Path(self.temp.name) / "orphan-state"),
            "--limit", "10", "--cursor", "0", "--snapshot", str(first["snapshot"]),
            "--session-ceiling", str(first["session_ceiling"]), "--part-ceiling", str(first["part_ceiling"]),
            "--database-digest", first["database_digest"], ok=False,
        )
        self.assertIn("changed within the review snapshot", changed.stderr)

    def test_review_rejects_non_millisecond_timestamps(self):
        database = Path(self.temp.name) / "bad-time.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created text);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'DBSCTR', '1784073600000');
        """)
        connection.commit()
        connection.close()
        result = run(self.repo, "review-scan", "--database", str(database),
                     "--state-root", str(Path(self.temp.name) / "bad-time-state"),
                     "--limit", "10", "--cursor", "0", ok=False)
        self.assertIn("integer milliseconds", result.stderr)

    def test_review_completion_serializes_revalidation(self):
        database = Path(self.temp.name) / "race.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'one', 1784073600000);
            insert into message values ('message-1', 'session-1', 1784073600000, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000, 'DBSCTR one');
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "race-state"
        scan = json.loads(run(self.repo, "review-scan", "--database", str(database),
                              "--state-root", str(state), "--limit", "10", "--cursor", "0").stdout)
        report = Path(self.temp.name) / "race-report.json"
        report.write_text(json.dumps({"session_ids": scan["session_ids"], "cycle_ids": scan["cycle_ids"],
                                       "scan_digest": scan["digest"], "snapshot": scan["snapshot"],
                                       "session_ceiling": scan["session_ceiling"], "part_ceiling": scan["part_ceiling"],
                                       "database_digest": scan["database_digest"],
                                      "limit": 10, "cursor": 0, "decision": "reviewed"}))
        lock_path = state / "reviews/.lock"
        lock_path.parent.mkdir(parents=True)
        with lock_path.open("a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            command = [sys.executable, str(SCRIPT), "review-complete", "--report", str(report),
                       "--scan-digest", scan["digest"], "--database", str(database),
                       "--state-root", str(state)]
            processes = [subprocess.Popen(command, cwd=self.repo, text=True,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
            time.sleep(0.2)
            fcntl.flock(lock, fcntl.LOCK_UN)
            results = [process.communicate(timeout=10) + (process.returncode,) for process in processes]
        self.assertEqual(sorted(result[2] for result in results), [0, 1])
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        self.assertEqual(connection.execute("SELECT count(*) FROM review_reports").fetchone()[0], 1)
        connection.close()

    def test_review_completion_rejection_writes_no_marker(self):
        state = Path(self.temp.name) / "state"
        report = Path(self.temp.name) / "unsafe-report.json"
        report.write_text(json.dumps({"session_ids": ["session-1"], "cycle_ids": [], "scan_digest": "bad",
                                      "limit": 10, "cursor": 0, "decision": "see https://unsafe.invalid"}))
        run(self.repo, "review-complete", "--report", str(report), "--scan-digest", "bad",
            "--state-root", str(state), ok=False)
        self.assertFalse((state / "reviews").exists())

    def test_review_rejects_paths_and_nonopaque_identifiers(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_review_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        for value in ("`/Users/x/file`", "(/tmp/file)", "path:/tmp/file", "~/file",
                      "[/tmp/private]", "{/Users/x}", ",/tmp/x"):
            self.assertTrue(module.review_unsafe(value), value)
        state = Path(self.temp.name) / "state"
        report = Path(self.temp.name) / "unsafe-id.json"
        sessions = ["/tmp/session"]
        digest = module.review_digest(sessions, [])
        report.write_text(json.dumps({"session_ids": sessions, "cycle_ids": [], "scan_digest": digest,
                                      "limit": 10, "cursor": 0, "decision": "reviewed"}))
        run(self.repo, "review-complete", "--report", str(report), "--scan-digest", digest,
            "--state-root", str(state), ok=False)
        self.assertFalse((state / "reviews").exists())
        sessions = ["session-1"]
        digest = module.review_digest(sessions, [])
        report.write_text(json.dumps({"session_ids": sessions, "cycle_ids": [], "scan_digest": digest,
                                      "limit": 10, "cursor": 0, "decision": "x" * 257}))
        run(self.repo, "review-complete", "--report", str(report), "--scan-digest", digest,
            "--state-root", str(state), ok=False)
        self.assertFalse((state / "reviews").exists())

    def test_review_correlates_current_cycle_record(self):
        self.start()
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_review_cycle_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        cycles = module.correlated_cycles(str(self.repo / "docs"), set())
        self.assertEqual(cycle_core(cycles), [
            {"cycle_id": "cycle-1", "state": "active", "risk": "routine", "delivery_intent": "local"},
        ])
        self.assertEqual(cycles[0]["context"], "test")
        self.assertIsInstance(cycles[0]["started_at"], int)
        self.assertIsNone(cycles[0]["ended_at"])

    def test_review_correlation_rejects_ambiguous_source_checkout(self):
        self.start()
        first = json.loads(self.record_path().read_text())
        first["worktree"]["locator"] = {"root": "dbsctr_worktrees", "path": "removed-worktree"}
        first["source"] = {"path": str(self.repo)}
        first["gates"]["domain"]["result"] = "failed"
        self.record_path().write_text(json.dumps(first))
        second = json.loads(json.dumps(first))
        second["cycle_id"] = "cycle-2"
        second["state"] = "completed"
        second["gates"]["domain"]["result"] = "passed"
        (self.record_path().parent / "cycle-2.json").write_text(json.dumps(second))
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_multi_cycle_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        self.assertEqual(module.correlated_cycles(str(self.repo), set()), [])

    def test_review_correlates_structured_session_without_path_match(self):
        self.prepare_native_checkout()
        self.start()
        record = json.loads(self.record_path().read_text())
        record["schema_version"] = 4
        record.pop("execution", None)
        record["worktree"]["locator"] = {"root": "dbsctr_worktrees", "path": "other"}
        record["source"] = {"path": str(Path(self.temp.name) / "source")}
        record["runtime"] = {"opencode": {"session_ids": ["session-linked"]}}
        self.record_path().write_text(json.dumps(record))
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_structured_cycle_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        previous = Path.cwd()
        try:
            os.chdir(self.repo)
            self.assertEqual(cycle_core(module.correlated_cycles(
                str(Path(self.temp.name) / "missing"), set(), {"session-linked"})), [
                {"cycle_id": "cycle-1", "state": "abandoned", "risk": "routine", "delivery_intent": "local"},
            ])
        finally:
            os.chdir(previous)

    def test_review_correlation_uses_tiered_unambiguous_identity(self):
        self.prepare_native_checkout()
        self.start()
        first = json.loads(self.record_path().read_text())
        first["schema_version"] = 4
        first.pop("execution", None)
        first["runtime"] = {"opencode": {"session_ids": ["runtime-root"]}}
        first["source"] = {"path": str(self.repo)}
        self.record_path().write_text(json.dumps(first))
        second = json.loads(json.dumps(first))
        second["cycle_id"] = "cycle-2"
        second["runtime"] = {"opencode": {"session_ids": ["other-root"]}}
        second["worktree"]["locator"] = {"root": "dbsctr_worktrees", "path": "other-worktree"}
        second["source"] = {"path": str(self.repo)}
        (self.record_path().parent / "cycle-2.json").write_text(json.dumps(second))
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_tiered_cycle_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)

        exact, quality = module.correlated_cycles(
            str(self.repo), set(), {"runtime-root", "other-root"}, exact_session_id="runtime-root",
            with_quality=True,
        )
        self.assertEqual(cycle_core(exact), [{"cycle_id": "cycle-1", "state": "active",
                                  "risk": "routine", "delivery_intent": "local"}])
        self.assertEqual(quality, "exact")
        exact, quality = module.correlated_cycles(
            str(self.repo), {"cycle-2"}, {"runtime-root"}, exact_session_id="runtime-root",
            with_quality=True,
        )
        self.assertEqual(cycle_core(exact), [{"cycle_id": "cycle-1", "state": "active",
                                  "risk": "routine", "delivery_intent": "local"}])
        self.assertEqual(quality, "exact")
        family, quality = module.correlated_cycles(
            str(self.repo), set(), {"runtime-root"}, exact_session_id="child", with_quality=True,
        )
        self.assertEqual(cycle_core(family), [{"cycle_id": "cycle-1", "state": "active",
                                   "risk": "routine", "delivery_intent": "local"}])
        self.assertEqual(quality, "family")

        first["runtime"] = {"opencode": {"session_ids": ["shared-parent"]}}
        self.record_path().write_text(json.dumps(first))
        second["runtime"] = {"opencode": {"session_ids": ["shared-parent"]}}
        (self.record_path().parent / "cycle-2.json").write_text(json.dumps(second))
        ambiguous, quality = module.correlated_cycles(
            str(self.repo), set(), {"shared-parent"}, exact_session_id="shared-parent",
            with_quality=True,
        )
        self.assertEqual([item["cycle_id"] for item in ambiguous], ["cycle-1", "cycle-2"])
        self.assertEqual(quality, "ambiguous")
        worktree, quality = module.correlated_cycles(
            str(self.repo), set(), {"shared-parent"}, exact_session_id="child", with_quality=True,
        )
        self.assertEqual(cycle_core(worktree), [{"cycle_id": "cycle-1", "state": "active",
                                     "risk": "routine", "delivery_intent": "local"}])
        self.assertEqual(quality, "worktree")

        first["worktree"]["locator"] = {"root": "dbsctr_worktrees", "path": "missing-one"}
        self.record_path().write_text(json.dumps(first))
        second["worktree"]["locator"] = {"root": "dbsctr_worktrees", "path": "missing-two"}
        (self.record_path().parent / "cycle-2.json").write_text(json.dumps(second))
        ambiguous, quality = module.correlated_cycles(
            str(self.repo), set(), set(), exact_session_id="unlinked", with_quality=True,
        )
        self.assertEqual(ambiguous, [])
        self.assertEqual(quality, "ambiguous")

    def test_review_correlates_recursive_family_and_reports_quality(self):
        self.prepare_native_checkout()
        self.start()
        record = json.loads(self.record_path().read_text())
        record["schema_version"] = 4
        record.pop("execution", None)
        record["runtime"] = {"opencode": {"session_ids": ["runtime-root"]}}
        record["worktree"]["locator"] = {"root": "dbsctr_worktrees", "path": "missing"}
        self.record_path().write_text(json.dumps(record))
        database = Path(self.temp.name) / "recursive-family.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('runtime-root', null, 'DBSCTR root', 1784073600000);
            insert into session values ('child', 'runtime-root', 'child', 1784073600001);
            insert into session values ('grandchild', 'child', 'grandchild', 1784073600002);
            insert into message values ('message-root', 'runtime-root', 1784073600000, '{}');
            insert into part values ('part-root', 'message-root', 'runtime-root', 1784073600000, 'DBSCTR');
        """)
        connection.commit()
        connection.close()
        scan = json.loads(run(self.repo, "review-scan", "--database", str(database),
                              "--state-root", str(Path(self.temp.name) / "family-state"),
                              "--limit", "10", "--cursor", "0").stdout)
        candidates = {item["session_id"]: item for item in scan["candidates"]}
        self.assertEqual(candidates["runtime-root"]["correlation_quality"], "exact")
        self.assertEqual(candidates["grandchild"]["correlation_quality"], "family")
        self.assertEqual(cycle_core(candidates["grandchild"]["cycles"]), [
            {"cycle_id": "cycle-1", "state": "abandoned", "risk": "routine",
             "delivery_intent": "local"},
        ])

    def test_review_treats_failed_gate_with_null_exception_as_blocked(self):
        self.start()
        record = json.loads(self.record_path().read_text())
        record["gates"]["domain"]["result"] = "failed"
        record["gates"]["domain"]["exception"] = None
        self.record_path().write_text(json.dumps(record))
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_blocked_cycle_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        self.assertEqual(cycle_core(module.correlated_cycles(str(self.repo), set())), [
            {"cycle_id": "cycle-1", "state": "blocked", "risk": "routine", "delivery_intent": "local"},
        ])
        record["gates"]["domain"]["exception"] = {"kind": "accepted_risk"}
        self.record_path().write_text(json.dumps(record))
        self.assertEqual(cycle_core(module.correlated_cycles(str(self.repo), set())), [
            {"cycle_id": "cycle-1", "state": "blocked", "risk": "routine", "delivery_intent": "local"},
        ])
        record["gates"]["domain"]["exception"] = {
            "kind": "accepted_risk", "rationale": "bounded", "owner": "maintainer",
            "review_condition": "next revision", "approved_at": "not-a-time",
        }
        self.record_path().write_text(json.dumps(record))
        self.assertEqual(cycle_core(module.correlated_cycles(str(self.repo), set())), [
            {"cycle_id": "cycle-1", "state": "blocked", "risk": "routine", "delivery_intent": "local"},
        ])
        record["gates"]["domain"]["exception"]["approved_at"] = "2026-07-15T00:00:00Z"
        self.record_path().write_text(json.dumps(record))
        self.assertEqual(cycle_core(module.correlated_cycles(str(self.repo), set())), [
            {"cycle_id": "cycle-1", "state": "active", "risk": "routine", "delivery_intent": "local"},
        ])
        record["gates"]["domain"]["applicability"] = "not_applicable"
        record["gates"]["domain"].pop("exception")
        self.record_path().write_text(json.dumps(record))
        self.assertEqual(cycle_core(module.correlated_cycles(str(self.repo), set())), [
            {"cycle_id": "cycle-1", "state": "active", "risk": "routine", "delivery_intent": "local"},
        ])

    def test_review_prune_keeps_tombstone_until_explicit_forget(self):
        database = Path(self.temp.name) / "retention.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-retained', null, 'DBSCTR', 1784073600000);
            insert into message values ('message-retained', 'session-retained', 1784073600000, '{}');
            insert into part values ('part-retained', 'message-retained', 'session-retained', 1784073600000, 'DBSCTR');
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "retention-state"
        scan = json.loads(run(self.repo, "review-scan", "--database", str(database),
                              "--state-root", str(state), "--limit", "10", "--cursor", "0").stdout)
        report = Path(self.temp.name) / "retention-report.json"
        report.write_text(json.dumps({"session_ids": scan["session_ids"], "cycle_ids": [],
                                       "scan_digest": scan["digest"], "snapshot": scan["snapshot"],
                                       "session_ceiling": scan["session_ceiling"], "part_ceiling": scan["part_ceiling"],
                                       "database_digest": scan["database_digest"],
                                       "limit": 10, "cursor": 0, "decision": "reviewed"}))
        run(self.repo, "review-complete", "--report", str(report), "--scan-digest", scan["digest"],
            "--database", str(database), "--state-root", str(state))
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_retention_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        module.REVIEW_RETENTION_SECONDS = -1
        self.assertEqual(module.prune_review_reports(state), 1)
        self.assertIn("session-retained", module.review_index(state)["sessions"])
        repeated = json.loads(run(self.repo, "review-scan", "--database", str(database),
                                  "--state-root", str(state), "--limit", "10", "--cursor", "0").stdout)
        self.assertEqual(repeated["session_ids"], [])
        run(self.repo, "review-forget", "--database", str(database),
            "--state-root", str(state), "--session-id", "session-retained")
        eligible = json.loads(run(self.repo, "review-scan", "--database", str(database),
                                  "--state-root", str(state), "--limit", "10", "--cursor", "0").stdout)
        self.assertEqual(eligible["session_ids"], ["session-retained"])

    def test_review_priority_and_dormancy_are_presentational(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_review_priority_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        candidates = [
            {"cycles": [], "attention": []},
            {"cycles": [{"cycle_id": "active", "state": "active"}], "attention": []},
            {"cycles": [{"cycle_id": "complete", "state": "completed"}], "attention": []},
            {"cycles": [{"cycle_id": "dormant", "state": "active"}], "attention": ["dormant"]},
            {"cycles": [{"cycle_id": "abandoned", "state": "abandoned"}], "attention": []},
            {"cycles": [{"cycle_id": "blocked", "state": "blocked"}], "attention": []},
        ]
        self.assertEqual([module.review_priority(item) for item in reversed(candidates)], [0, 1, 2, 3, 4, 5])
        self.assertEqual(module.review_priority({
            "cycles": [{"cycle_id": "blocked", "state": "blocked"},
                       {"cycle_id": "active", "state": "active"}],
            "attention": ["dormant"],
        }), 0)
        cutoff = 1784073600000
        active = [{"cycle_id": "active", "state": "active"}]
        self.assertEqual(module.review_attention(active, cutoff - module.REVIEW_DORMANT_MS, cutoff), ["dormant"])
        self.assertEqual(module.review_attention(active, cutoff - module.REVIEW_DORMANT_MS + 1, cutoff), [])

    def test_review_malformed_tombstone_fails_closed(self):
        state = Path(self.temp.name) / "malformed-state"
        (state / "reviews").mkdir(parents=True)
        os.chmod(state / "reviews", 0o700)
        index = state / "reviews/reviewed.json"
        index.write_text(
            '{"schema_version":1,"sessions":[],"cycles":{},"forgotten_sessions":{}}')
        os.chmod(index, 0o600)
        (state / "reviews/.lock").touch()
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_malformed_review_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        with self.assertRaisesRegex(RuntimeError, "invalid schema"):
            module.reviewed_ids(str(state))

    def test_review_history_includes_reviewed_with_stable_bounded_pagination(self):
        run = historical_storage_fixture
        database = Path(self.temp.name) / "history.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer,
                                  project_id text, cost real, tokens_input integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
        """)
        raw_payload = "DBSCTR secret prose /Users/private https://unsafe.invalid"
        rows = [(f"session-{index:03}", None, "DBSCTR", 1784073600000 + index,
                 "project-one", 1.25 if index == 100 else 0, 10 if index == 100 else 0)
                for index in range(101)]
        connection.executemany("insert into session values (?, ?, ?, ?, ?, ?, ?)", rows)
        connection.executemany("insert into message values (?, ?, ?, '{}')",
                               [(f"message-{index:03}", f"session-{index:03}", 1784073600000 + index)
                                for index in range(101)])
        connection.executemany("insert into part values (?, ?, ?, ?, ?, ?)",
                               [(f"part-{index:03}", f"message-{index:03}", f"session-{index:03}",
                                 1784073600000 + index, 1784073600000 + index, raw_payload) for index in range(101)])
        connection.execute("update part set data=? where id='part-100'", (json.dumps({
            "type": "tool", "tool": "bash", "state": {"status": "error", "input": "DBSCTR /Users/private"}
        }),))
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "history-state"
        read_only_state = Path(self.temp.name) / "history-read-only"
        first_history = json.loads(run(self.repo, "review-history", "--database", str(database),
                                       "--state-root", str(read_only_state)).stdout)
        self.assertFalse(read_only_state.exists())
        self.assertEqual(first_history["session_ids"][0], "session-100")
        inbox = json.loads(run(self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
                               "--limit", "100", "--cursor", "0").stdout)
        report = Path(self.temp.name) / "history-review.json"
        report.write_text(json.dumps({"session_ids": inbox["session_ids"], "cycle_ids": inbox["cycle_ids"],
                                      "scan_digest": inbox["digest"], "snapshot": inbox["snapshot"],
                                      "session_ceiling": inbox["session_ceiling"], "part_ceiling": inbox["part_ceiling"],
                                      "database_digest": inbox["database_digest"], "limit": 100, "cursor": 0,
                                      "decision": "reviewed"}))
        run(self.repo, "review-complete", "--report", str(report), "--scan-digest", inbox["digest"],
            "--database", str(database), "--state-root", str(state))
        run(self.repo, "improvement-register", "--state-root", str(state),
            "--worker-id", "history-worker", "--session-id", "session-100")
        connection = sqlite3.connect(database)
        connection.execute("delete from part where id='part-099'")
        connection.execute("delete from message where id='message-099'")
        connection.execute("delete from session where id='session-099'")
        connection.commit()
        connection.close()

        self.assertEqual(json.loads(run(
            self.repo, "review-scan", "--database", str(database), "--state-root", str(state),
            "--limit", "100", "--cursor", "0").stdout)["session_ids"], ["session-100"])
        history = json.loads(run(self.repo, "review-history", "--database", str(database),
                                 "--state-root", str(state)).stdout)
        self.assertEqual(history["session_ids"], [f"session-{index:03}" for index in range(100, 0, -1)])
        self.assertEqual(history["limit"], 100)
        self.assertEqual(history["cursor"], 0)
        self.assertEqual(history["candidates"][0]["aggregates"]["tool_call_count"], 1)
        self.assertEqual(history["candidates"][0]["aggregates"]["tool_error_count"], 1)
        self.assertEqual(history["candidates"][0]["aggregates"]["token_total"], 10)
        self.assertEqual(history["candidates"][0]["aggregates"]["cost_total"], 1.25)
        self.assertTrue(history["candidates"][0]["review_session"])
        self.assertFalse(history["candidates"][1]["review_session"])
        self.assertRegex(history["candidates"][0]["project_digest"], r"^[0-9a-f]{64}$")
        older = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "100", "--cursor", "100", "--snapshot", str(history["snapshot"]),
            "--session-ceiling", str(history["session_ceiling"]), "--part-ceiling", str(history["part_ceiling"]),
            "--database-digest", history["database_digest"],
        ).stdout)
        self.assertEqual(older["session_ids"], ["session-000"])
        backfill = {
            "schema_version": 1, "cohort": ["session-100", "session-099"], "query_digest": history["digest"],
            "rubric": {"name": "history", "version": "1", "digest": "c" * 64},
            "snapshot": history["snapshot"], "session_ceiling": history["session_ceiling"],
            "part_ceiling": history["part_ceiling"], "database_digest": history["database_digest"],
            "findings": ["sanitized"],
        }
        run(self.repo, "review-history-save", "--database", str(database), "--state-root", str(state),
            "--report-json", json.dumps(backfill))
        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        self.assertEqual(connection.execute("SELECT count(*) FROM history_reports").fetchone()[0], 1)
        saved_report = json.loads(connection.execute(
            "SELECT payload FROM history_reports WHERE kind='report'"
        ).fetchone()[0])
        self.assertEqual(saved_report["evidence"][0]["aggregates"]["tool_error_count"], 1)
        self.assertEqual(saved_report["evidence"][0]["aggregates"]["token_total"], 10)
        self.assertNotEqual(saved_report["evidence"][0]["project_digest"], "unavailable")
        self.assertEqual(saved_report["evidence"][1]["session_id"], "session-099")
        self.assertEqual(saved_report["evidence"][1]["project_digest"], "unavailable")
        connection.close()
        self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(raw_payload, ledger_text(state))
        bounded = run(self.repo, "review-history", "--database", str(database), "--state-root", str(state),
                      "--limit", "101", ok=False)
        self.assertIn("100", bounded.stderr)
        replay = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--snapshot", str(history["snapshot"]), "--session-ceiling", str(history["session_ceiling"]),
            "--part-ceiling", str(history["part_ceiling"]), "--database-digest", history["database_digest"],
        ).stdout)
        self.assertEqual(replay, history)
        connection = __import__("sqlite3").connect(database)
        connection.execute("update part set data=? where id='part-100'", (json.dumps({
            "type": "tool", "tool": "bash", "state": {"status": "completed", "input": "DBSCTR"}
        }),))
        connection.commit()
        connection.close()
        changed = run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--snapshot", str(history["snapshot"]), "--session-ceiling", str(history["session_ceiling"]),
            "--part-ceiling", str(history["part_ceiling"]), "--database-digest", history["database_digest"],
            ok=False,
        )
        self.assertIn("changed within the review snapshot", changed.stderr)

    def test_review_history_save_revalidates_exact_continuation_cohort(self):
        database = Path(self.temp.name) / "history-continuation-save.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
        """)
        for index in range(103):
            timestamp = 1784073600000 + index
            connection.execute("insert into session values (?, null, 'DBSCTR', ?)",
                               (f"session-{index:03}", timestamp))
            connection.execute("insert into message values (?, ?, ?, '{}')",
                               (f"message-{index:03}", f"session-{index:03}", timestamp))
            connection.execute("insert into part values (?, ?, ?, ?, ?, 'DBSCTR')",
                               (f"part-{index:03}", f"message-{index:03}",
                                f"session-{index:03}", timestamp, timestamp))
        connection.commit()
        state = Path(self.temp.name) / "history-continuation-save-state"
        first = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "100", "--cursor", "0",
        ).stdout)
        older = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "100", "--cursor", "100", "--snapshot", str(first["snapshot"]),
            "--session-ceiling", str(first["session_ceiling"]),
            "--part-ceiling", str(first["part_ceiling"]), "--database-digest", first["database_digest"],
        ).stdout)
        self.assertEqual(older["session_ids"], ["session-002", "session-001", "session-000"])

        def report(page, session_ids):
            return json.dumps({
                "schema_version": 1, "cohort": session_ids, "query_digest": page["digest"],
                "rubric": {"name": "history", "version": "1", "digest": "c" * 64},
                "snapshot": page["snapshot"], "session_ceiling": page["session_ceiling"],
                "part_ceiling": page["part_ceiling"], "database_digest": page["database_digest"],
                "limit": page["limit"], "cursor": page["cursor"],
                "findings": ["sanitized"],
            })

        for mutation in (
            {"cohort": older["session_ids"][1:]},
            {"cohort": list(reversed(older["session_ids"]))},
            {"limit": 99},
            {"cursor": 99},
        ):
            altered = json.loads(report(older, older["session_ids"]))
            altered.update(mutation)
            rejected = run(
                self.repo, "review-history-save", "--database", str(database), "--state-root", str(state),
                "--report-json", json.dumps(altered), ok=False,
            )
            self.assertIn("changed within the review snapshot", rejected.stderr)

        connection.execute("update part set data='DBSCTR selected change' where id='part-001'")
        connection.commit()
        changed = run(
            self.repo, "review-history-save", "--database", str(database), "--state-root", str(state),
            "--report-json", report(older, older["session_ids"]), ok=False,
        )
        self.assertIn("changed within the review snapshot", changed.stderr)

        connection.execute("update part set data='DBSCTR' where id='part-001'")
        connection.execute("update part set data='unrelated change' where id='part-102'")
        connection.commit()
        saved = json.loads(run(
            self.repo, "review-history-save", "--database", str(database), "--state-root", str(state),
            "--report-json", report(older, older["session_ids"]),
        ).stdout)
        self.assertRegex(saved["report_id"], r"^[0-9a-f]{24}$")

        missing_state = Path(self.temp.name) / "history-continuation-missing-state"
        missing_first = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(missing_state),
            "--limit", "100", "--cursor", "0",
        ).stdout)
        missing_older = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(missing_state),
            "--limit", "100", "--cursor", "100", "--snapshot", str(missing_first["snapshot"]),
            "--session-ceiling", str(missing_first["session_ceiling"]),
            "--part-ceiling", str(missing_first["part_ceiling"]),
            "--database-digest", missing_first["database_digest"],
        ).stdout)

        connection.execute("delete from part where id='part-001'")
        connection.execute("delete from message where id='message-001'")
        connection.execute("delete from session where id='session-001'")
        connection.commit()
        connection.close()
        missing = run(
            self.repo, "review-history-save", "--database", str(database), "--state-root", str(missing_state),
            "--report-json", report(missing_older, missing_older["session_ids"]), ok=False,
        )
        self.assertIn("cohort evidence is unavailable", missing.stderr)

    def test_review_history_exposes_structured_telemetry_without_error_content(self):
        database = Path(self.temp.name) / "history-telemetry.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer,
                                  model text, cost real, tokens_input integer, tokens_output integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
            insert into session values ('session-parent', null, 'DBSCTR', 1784073600000,
                                        'unknown/private-model', 1.5, 10, 20);
            insert into session values ('session-child', 'session-parent', 'DBSCTR', 1784073600001,
                                        'global.anthropic.claude-sonnet-5', 0.5, 3, 4);
        """)
        private_error = "provider secret /Users/private https://unsafe.invalid"
        connection.execute("insert into message values ('message-parent', 'session-parent', 1784073600000, ?)",
                           (json.dumps({"role": "assistant", "model": {"modelID": "gpt-5.6-sol"},
                                        "error": {"message": private_error}}),))
        connection.execute("insert into message values ('message-child', 'session-child', 1784073600001, '{}')")
        connection.execute("insert into part values ('part-parent', 'message-parent', 'session-parent', "
                           "1784073600000, 1784073600000, ?)", (json.dumps({
                               "type": "tool", "tool": "bash", "marker": "DBSCTR", "state": {
                                   "status": "error", "error": private_error,
                               },
                           }),))
        connection.execute("insert into part values ('part-child', 'message-child', 'session-child', "
                           "1784073600001, 1784073600001, ?)", (json.dumps({"type": "text", "text": private_error}),))
        connection.commit()
        connection.close()

        result = json.loads(run(self.repo, "review-history", "--database", str(database),
                                "--state-root", str(Path(self.temp.name) / "telemetry-state")).stdout)
        parent = next(item for item in result["candidates"] if item["session_id"] == "session-parent")
        telemetry = parent["telemetry"]
        self.assertEqual(telemetry["model_families"], ["claude", "gpt"])
        self.assertEqual(telemetry["delegation_count"], 1)
        self.assertEqual(telemetry["error_classes"], {"provider_error": 1, "tool_error": 1})
        self.assertEqual(telemetry["availability"]["approval_count"], "unavailable")
        self.assertEqual(telemetry["availability"]["retry_count"], "unavailable")
        self.assertEqual(telemetry["availability"]["model_families"], "available")
        self.assertEqual(telemetry["attribution_status"], parent["correlation_quality"])
        serialized = json.dumps(result)
        self.assertNotIn(private_error, serialized)
        self.assertNotRegex(serialized, r"(?:/Users|https?://)")

        optional = Path(self.temp.name) / "history-telemetry-optional.db"
        connection = sqlite3.connect(optional)
        connection.executescript("""
            create table session (id text primary key, title text, time_created integer);
            create table message (id text primary key, session_id text);
            create table part (id text primary key, message_id text, session_id text,
                               time_created integer, data text);
            insert into session values ('session-minimal', 'DBSCTR', 1784073600000);
            insert into message values ('message-minimal', 'session-minimal');
            insert into part values ('part-minimal', 'message-minimal', 'session-minimal',
                                     1784073600000, '{"type":"text","text":"DBSCTR"}');
        """)
        connection.close()
        minimal = json.loads(run(self.repo, "review-history", "--database", str(optional),
                                 "--state-root", str(Path(self.temp.name) / "optional-state")).stdout)
        telemetry = minimal["candidates"][0]["telemetry"]
        self.assertEqual(telemetry["model_families"], "unavailable")
        self.assertEqual(telemetry["delegation_count"], "unavailable")
        self.assertEqual(telemetry["cost_total"], "unavailable")
        self.assertEqual(telemetry["availability"]["cost_total"], "unavailable")
        self.assertEqual(telemetry["availability"]["error_classes"], "available")
        self.assertEqual(telemetry["error_classes"], {"tool_error": 0})

    def test_write_connection_migrates_capture_schema_before_integrity(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_capture_migration", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        state = Path(self.temp.name) / "capture-migration-state"
        reviews = state / "reviews"
        reviews.mkdir(parents=True, mode=0o700)
        os.chmod(reviews, 0o700)
        ledger = reviews / "ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        module.ledger_schema(connection)
        connection.commit()
        module.ensure_capture_schema(connection)
        connection.execute("drop table history_capture_page_sources")
        connection.execute("update ledger_meta set value='1' where key='capture_schema'")
        connection.commit()
        connection.close()
        os.chmod(ledger, 0o600)

        with module.ledger_connection(state, write=True) as migrated:
            self.assertEqual(migrated.execute(
                "select value from ledger_meta where key='capture_schema'").fetchone(),
                (str(module.CAPTURE_SCHEMA),))
            self.assertEqual(migrated.execute(
                "select count(*) from sqlite_master where type='table' "
                "and name='history_capture_page_sources'").fetchone(), (1,))

    def test_benchmarks_bind_windows_replay_and_classify_association(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_benchmark_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        state = Path(self.temp.name) / "benchmark-state"
        reviews = state / "reviews"
        reviews.mkdir(parents=True, mode=0o700)
        os.chmod(reviews, 0o700)
        ledger = reviews / "ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        module.ledger_schema(connection)
        connection.commit()
        module.ensure_capture_schema(connection)

        activation = module.REVIEW_START_MS + module.BENCHMARK_WINDOW_MS
        evaluated = activation + module.BENCHMARK_WINDOW_MS

        def capture(label, after, before, errors):
            members = []
            for index, count in enumerate(errors):
                members.append({
                    "schema_version": 1, "session_id": f"{label}-{index}",
                    "completed_at": str(max(after, module.REVIEW_START_MS)),
                    "method_revision": "unavailable", "context": "unavailable",
                    "project_digest": "unavailable", "cycles": [],
                    "aggregates": {"candidate_count": 1, "tool_error_count": count},
                    "reviewed_status": "unreviewed", "correlation_quality": "unavailable",
                })
            query = {name: None for name in (
                "after", "before", "method_revision", "cycle_id", "state", "context",
                "project_digest", "reviewed_status")}
            query.update({"after": after, "before": before, "archive_only": False})
            manifest = {
                "schema_version": 1, "query": query, "snapshot": evaluated,
                "session_ceiling": len(members), "part_ceiling": len(members),
                "database_digest": "0" * 64, "exclusion_digest": None,
                "page_size": 100, "pages": [{"cursor": 0, "limit": 100,
                                               "count": len(members), "continuation": None,
                                               "digest": "1" * 64}],
                "member_count": len(members),
                "members_digest": hashlib.sha256(module.ledger_payload(members).encode()).hexdigest(),
                "aggregates": module.history_capture_aggregates(members),
            }
            manifest["capture_id"] = hashlib.sha256(module.ledger_payload(manifest).encode()).hexdigest()[:24]
            module.validate_history_capture(manifest, members)
            connection.execute("insert into history_captures values (?, ?)",
                               (manifest["capture_id"], module.ledger_payload(manifest)))
            connection.executemany("insert into history_capture_members values (?, ?, ?, ?)",
                                   ((manifest["capture_id"], index, member["session_id"],
                                     module.ledger_payload(member)) for index, member in enumerate(members)))
            return manifest

        baseline = capture("baseline", activation - module.BENCHMARK_WINDOW_MS, activation - 1, [4])
        observation = capture("observation", activation, activation + module.BENCHMARK_WINDOW_MS - 1, [1])
        drifted = capture("drifted", activation, activation + module.BENCHMARK_WINDOW_MS - 1, [4, 0])
        regressed = capture("regressed", activation, activation + module.BENCHMARK_WINDOW_MS - 1, [6])
        connection.commit()
        connection.close()
        os.chmod(ledger, 0o600)
        lock = reviews / ".lock"
        lock.touch(mode=0o600)
        os.chmod(lock, 0o600)

        evaluated_now = int(time.time() * 1000)
        common = (
            "--state-root", str(state), "--definition-version", "tool-errors-v1",
            "--metric", "tool_error_count", "--direction", "lower",
            "--baseline-capture-id", baseline["capture_id"],
            "--observation-capture-id", observation["capture_id"],
            "--merge-identity", "a" * 40, "--merged-at", str(evaluated_now - 1000),
            "--activation-status", "missing", "--evaluated-at", str(evaluated_now),
        )
        saved = json.loads(run(self.repo, "benchmark-save", *common).stdout)
        self.assertEqual(saved["result"]["classification"], "insufficient")
        self.assertEqual(saved["result"]["reason"], "activation_missing")
        self.assertTrue(saved["result"]["association_only"])
        self.assertEqual(json.loads(run(self.repo, "benchmark-save", *common).stdout), saved)
        replay = json.loads(run(self.repo, "benchmark", "--state-root", str(state),
                                "--benchmark-id", saved["benchmark_id"]).stdout)
        self.assertEqual(replay, saved)
        protected = run(self.repo, "history-capture-delete", "--state-root", str(state),
                        "--capture-id", baseline["capture_id"], ok=False)
        self.assertIn("FOREIGN KEY constraint failed", protected.stderr)

        future = list(common)
        future[future.index("--evaluated-at") + 1] = str(evaluated_now + 60_000)
        invalid = run(self.repo, "benchmark-save", *future, ok=False)
        self.assertIn("cannot be in the future", invalid.stderr)

        immutable = run(self.repo, "benchmark-save", *(common[:7] + ("higher",) + common[8:]), ok=False)
        self.assertIn("definition version is immutable", immutable.stderr)
        changed_merge = list(common)
        changed_merge[changed_merge.index("--merged-at") + 1] = str(evaluated_now - 2000)
        self.assertIn("merge identity is immutable",
                      run(self.repo, "benchmark-save", *changed_merge, ok=False).stderr)
        ambiguous = json.loads(run(
            self.repo, "benchmark-save", "--state-root", str(state),
            "--definition-version", "tool-errors-v2", "--metric", "tool_error_count",
            "--direction", "lower", "--baseline-capture-id", baseline["capture_id"],
            "--observation-capture-id", observation["capture_id"], "--merge-identity", "b" * 40,
            "--merged-at", str(evaluated_now - 1000), "--activation-status", "ambiguous",
            "--evaluated-at", str(evaluated_now),
        ).stdout)
        self.assertEqual(ambiguous["result"]["classification"], "insufficient")
        self.assertEqual(ambiguous["result"]["reason"], "activation_ambiguous")

        verified = (
            "--state-root", str(state), "--definition-version", "tool-errors-v3",
            "--metric", "tool_error_count", "--direction", "lower",
            "--baseline-capture-id", baseline["capture_id"],
            "--observation-capture-id", observation["capture_id"],
            "--merge-identity", "c" * 40, "--merged-at", str(evaluated_now - 1000),
            "--activation-status", "verified", "--activation-identity", "deploy-first",
            "--activated-at", str(evaluated_now - 500), "--evaluated-at", str(evaluated_now),
        )
        run(self.repo, "benchmark-save", *verified)
        changed_activation = list(verified)
        changed_activation[changed_activation.index("--activation-identity") + 1] = "deploy-second"
        self.assertIn("first verified activation is immutable",
                      run(self.repo, "benchmark-save", *changed_activation, ok=False).stderr)

        args = SimpleNamespace(definition_version="tool-errors-v4", metric="tool_error_count",
                               direction="lower", merge_identity="c" * 40,
                               merged_at=activation - 1000, activation_status="verified",
                               activation_identity="deploy-2", activated_at=activation,
                               evaluated_at=evaluated, confounder=["overlapping_change"])
        self.assertEqual(module.benchmark_report(args, baseline, observation)["result"]["classification"],
                         "improved")
        drift = module.benchmark_report(args, baseline, drifted)
        self.assertEqual(drift["result"]["classification"], "neutral")
        self.assertEqual(drift["result"]["confounders"], ["overlapping_change", "population_drift"])
        self.assertEqual(module.benchmark_report(args, baseline, regressed)["result"]["classification"],
                         "regressed")
        mismatch = module.benchmark_report(args, {**baseline, "query": {**baseline["query"], "after": activation}}, observation)
        self.assertEqual(mismatch["result"]["reason"], "window_mismatch")
        self.assertEqual(mismatch["result"]["classification"], "insufficient")
        incomplete_args = SimpleNamespace(**{**vars(args), "evaluated_at": evaluated - 1})
        self.assertEqual(module.benchmark_report(incomplete_args, baseline, observation)["result"]["reason"],
                         "window_incomplete")
        ambiguous_args = SimpleNamespace(**{**vars(args), "activation_status": "ambiguous",
                                             "activation_identity": None, "activated_at": None})
        self.assertEqual(module.benchmark_report(ambiguous_args, baseline, observation)["result"]["reason"],
                         "activation_ambiguous")
        unavailable_args = SimpleNamespace(**{**vars(args), "definition_version": "approvals-v1",
                                               "metric": "approval_count"})
        self.assertEqual(module.benchmark_report(unavailable_args, baseline, observation)["result"]["reason"],
                         "metric_unavailable")

        backup = json.loads(run(self.repo, "review-backup", "--state-root", str(state)).stdout)
        connection = sqlite3.connect(ledger)
        connection.execute("delete from benchmark_effects where benchmark_id=?", (saved["benchmark_id"],))
        connection.commit()
        connection.close()
        run(self.repo, "review-restore", "--state-root", str(state), "--backup", backup["backup"])
        restored = json.loads(run(self.repo, "benchmark", "--state-root", str(state),
                                  "--benchmark-id", saved["benchmark_id"]).stdout)
        self.assertEqual(restored, saved)

        connection = sqlite3.connect(ledger)
        payload = json.loads(connection.execute(
            "select payload from benchmark_effects where benchmark_id=?", (saved["benchmark_id"],)).fetchone()[0])
        payload["result"]["classification"] = "neutral"
        connection.execute("update benchmark_effects set payload=? where benchmark_id=?",
                           (json.dumps(payload), saved["benchmark_id"]))
        connection.commit()
        connection.close()
        malformed = run(self.repo, "benchmark", "--state-root", str(state),
                        "--benchmark-id", saved["benchmark_id"], ok=False)
        self.assertIn("invalid result", malformed.stderr)

    def test_phase_spans_are_private_bounded_and_report_partial_truthfully(self):
        self.start()
        state = Path(self.temp.name) / "phase-state"
        unavailable = json.loads(run(
            self.repo, "phase-report", "--state-root", str(state),
        ).stdout)
        self.assertEqual(unavailable["status"], "unavailable")
        self.assertFalse(state.exists())

        reviews = state / "reviews"
        reviews.mkdir(parents=True)
        with (reviews / ".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            # Allow cold interpreter startup while keeping the held-lock regression bounded.
            invalid = subprocess.run(
                [sys.executable, str(SCRIPT), "phase-span", "--state-root", str(state),
                 "--span-id", "invalid", "--event", "start", "--phase", "domain",
                 "--operation", "read"],
                cwd=self.repo, text=True, capture_output=True, env=isolated_env(), timeout=10,
            )
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("phase span start requires phase, operation, and attribution only", invalid.stderr)

        common = (
            "--state-root", str(state), "--span-id", "read-a",
            "--phase", "domain", "--operation", "read",
            "--attribution", "explicit", "--path", "docs/specs/a.md",
        )
        partial = json.loads(run(self.repo, "phase-span", *common, "--event", "start").stdout)
        self.assertEqual(partial["status"], "partial")
        self.assertNotIn("docs/specs/a.md", json.dumps(partial))
        self.assertEqual(json.loads(run(
            self.repo, "phase-span", *common, "--event", "start",
        ).stdout), partial)
        self.assertIn("dependency is incomplete", run(
            self.repo, "phase-span", "--state-root", str(state), "--span-id", "too-early",
            "--phase", "behavior", "--operation", "read", "--attribution", "explicit",
            "--dependency", "read-a", "--path", "docs/early", "--event", "start", ok=False,
        ).stderr)
        self.assertIn("parent is missing", run(
            self.repo, "phase-span", "--state-root", str(state), "--span-id", "orphan",
            "--parent-span-id", "missing", "--phase", "behavior", "--operation", "read",
            "--attribution", "explicit", "--path", "docs/orphan", "--event", "start", ok=False,
        ).stderr)
        time.sleep(0.002)
        complete = json.loads(run(
            self.repo, "phase-span", "--state-root", str(state), "--span-id", "read-a",
            "--event", "finish", "--result", "passed",
        ).stdout)
        self.assertEqual(complete["status"], "complete")
        self.assertGreaterEqual(complete["total_wall_ms"], 1)
        self.assertEqual(complete["critical_path_ms"], complete["total_wall_ms"])
        self.assertEqual(complete["repeated_work"], 0)
        self.assertEqual(json.loads(self.record_path().read_text())["phase_profile"], complete)
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_phase_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        self.assertEqual(module.correlated_cycles(str(self.repo), {"cycle-1"})[0]["phase_profile"],
                         complete)
        self.assertEqual(json.loads(run(
            self.repo, "phase-span", "--state-root", str(state), "--span-id", "read-a",
            "--event", "finish", "--result", "passed",
        ).stdout), complete)
        time.sleep(0.002)
        run(self.repo, "phase-span", "--state-root", str(state), "--span-id", "read-b",
            "--phase", "behavior", "--operation", "read", "--attribution", "explicit",
            "--dependency", "read-a", "--path", "docs/specs/b.md", "--event", "start")
        time.sleep(0.002)
        chain = json.loads(run(
            self.repo, "phase-span", "--state-root", str(state), "--span-id", "read-b",
            "--event", "finish", "--result", "passed",
        ).stdout)
        self.assertEqual(chain["critical_path_ms"], chain["total_wall_ms"])

        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        stored = connection.execute(
            "select ownership_paths from phase_spans where span_id='read-a'"
        ).fetchone()[0]
        self.assertEqual(json.loads(stored), ["docs/specs/a.md"])
        connection.close()
        self.assertNotRegex(json.dumps(complete), r"(?:/Users|docs/specs/a\.md)")

        for index, unsafe in enumerate(("/Users/private/file", "../outside", ".",
                                        "https:/host/token", "password=secret", "bad\npath")):
            rejected = run(
                self.repo, "phase-span", "--state-root", str(state),
                "--span-id", f"unsafe-{index}", "--phase", "domain",
                "--operation", "read", "--attribution", "explicit",
                "--path", unsafe, "--event", "start", ok=False,
            )
            self.assertIn("invalid phase ownership path", rejected.stderr)

        connection = sqlite3.connect(ledger)
        connection.execute("update phase_spans set started_at=?, finished_at=?",
                           (module.REVIEW_START_MS, module.REVIEW_START_MS))
        connection.commit()
        connection.close()
        module.REVIEW_RETENTION_SECONDS = -1
        self.assertEqual(module.prune_phase_spans(state), 2)
        self.assertEqual(json.loads(run(
            self.repo, "phase-report", "--state-root", str(state),
        ).stdout)["status"], "unavailable")

    def test_cycle_performance_separates_autonomous_calendar_and_incomplete_timing(self):
        self.start()
        state = Path(self.temp.name) / "performance-state"
        run(self.repo, "phase-span", "--state-root", str(state), "--span-id", "seed",
            "--phase", "domain", "--operation", "operator_wait", "--attribution", "explicit",
            "--event", "start")
        run(self.repo, "phase-span", "--state-root", str(state), "--span-id", "seed",
            "--event", "finish", "--result", "passed")

        records = self.record_path().parent
        template = json.loads(self.record_path().read_text())
        linked = Path(self.temp.name) / "linked"
        subprocess.run(["git", "worktree", "add", "-b", "linked", str(linked)], cwd=self.repo,
                       check=True, capture_output=True)
        linked_git = Path(subprocess.run(
            ["git", "rev-parse", "--git-dir"], cwd=linked, check=True, text=True,
            capture_output=True,
        ).stdout.strip())
        for index in range(1, 7):
            record = {**template, "cycle_id": f"cycle-{index}", "state": "completed",
                      "created_at": "2026-08-29T00:00:00Z",
                      "completed_at": f"2026-08-29T00:{index // 6:02d}:{index * 10 % 60:02d}Z",
                      "context": "test" if index < 4 else "other" if index == 4 else "legacy",
                      "method_revision": "3.28", "metrics": {
                          "gate_failure_count": index,
                          "gate_reopen_count": index + 1,
                          "remediation_round_count": index + 2,
                      }}
            directory = records if index < 5 else records.parent if index == 5 else linked_git / "dbsctr"
            directory.mkdir(parents=True, exist_ok=True)
            (directory / f"cycle-{index}.json").write_text(json.dumps(record))
        duplicate = records.parent / "cycle-1.json"
        duplicate.write_bytes((records / "cycle-1.json").read_bytes())

        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        connection.execute("delete from phase_spans")
        base = int(time.time() * 1000) - 10000
        rows = (
            ("cycle-1", "active", None, "domain", "task", "explicit", "[]", "[]",
             base, base + 1000, "passed"),
            ("cycle-1", "nested", "active", "behavior", "read", "explicit", "[]", "[]",
             base + 200, base + 800, "passed"),
            ("cycle-1", "pause", None, "contract", "operator_wait", "explicit", "[]", "[]",
             base + 1200, base + 1400, "passed"),
            ("cycle-2", "active", None, "domain", "task", "explicit", "[]", "[]",
             base, base + 2000, "passed"),
            ("cycle-2", "pause", None, "contract", "external_wait", "explicit", "[]", "[]",
             base + 1500, base + 1600, "passed"),
            ("cycle-3", "active", None, "domain", "task", "explicit", "[]", "[]",
             base, None, None),
        )
        connection.executemany("insert into phase_spans values (?,?,?,?,?,?,?,?,?,?,?)", rows)
        connection.commit()
        connection.close()
        before_ledger = ledger.read_bytes()
        record_paths = list(records.parent.glob("**/*.json")) + list((linked_git / "dbsctr").glob("*.json"))
        before_records = {path: path.read_bytes() for path in record_paths}

        report = json.loads(run(
            self.repo, "cycle-performance", "--state-root", str(state), "--json",
        ).stdout)
        self.assertEqual(report, {
            "schema_version": 1, "filters": {},
            "counts": {"completed": 6, "complete": 1, "partial": 2, "unavailable": 3},
            "coverage_basis_points": 1666,
            "autonomous_runtime_ms": {"mean": 1000, "p50": 1000, "p90": 1000},
            "calendar_elapsed_ms": {"mean": 35000, "p50": 30000, "p90": 60000},
            "quality": {"gate_failures": 21, "gate_reopenings": 27,
                        "remediation_rounds": 33},
        })
        self.assertNotRegex(json.dumps(report), r"(?:cycle-[1-6]|/Users|span|ownership)")
        self.assertEqual(ledger.read_bytes(), before_ledger)
        self.assertEqual({path: path.read_bytes() for path in record_paths}, before_records)

        filtered = json.loads(run(
            self.repo, "cycle-performance", "--state-root", str(state), "--context", "test",
            "--risk", "routine", "--delivery-intent", "local", "--method-revision", "3.28",
            "--json",
        ).stdout)
        self.assertEqual(filtered["filters"], {
            "context": "test", "risk": "routine", "delivery_intent": "local",
            "method_revision": "3.28",
        })
        self.assertEqual(filtered["counts"]["completed"], 3)
        self.assertEqual(filtered["calendar_elapsed_ms"], {
            "mean": 20000, "p50": 20000, "p90": 30000,
        })

        empty = Path(self.temp.name) / "no-performance-state"
        unavailable = json.loads(run(
            self.repo, "cycle-performance", "--state-root", str(empty), "--context", "missing",
            "--json",
        ).stdout)
        self.assertEqual(unavailable["counts"]["completed"], 0)
        self.assertEqual(unavailable["autonomous_runtime_ms"]["mean"], "unavailable")
        self.assertFalse(empty.exists())
        self.assertIn("invalid context", run(
            self.repo, "cycle-performance", "--context", "../private", "--json", ok=False,
        ).stderr)
        conflicting = json.loads(duplicate.read_text())
        conflicting["risk"] = "elevated"
        duplicate.write_text(json.dumps(conflicting))
        self.assertIn("identity is ambiguous", run(
            self.repo, "cycle-performance", "--state-root", str(state), "--json", ok=False,
        ).stderr)

    def test_execution_dag_authorizes_only_proven_independent_work(self):
        safe = {"nodes": [
            {"id": "read-a", "depends_on": [], "operation": "read",
             "ownership_paths": ["docs/a"]},
            {"id": "qa-b", "depends_on": [], "operation": "readonly_qa",
             "ownership_paths": ["tests/b"]},
            {"id": "read-c", "depends_on": ["read-a"], "operation": "read",
             "ownership_paths": ["docs/a/child"]},
            {"id": "reconcile", "depends_on": ["qa-b", "read-c"], "operation": "reconcile",
             "ownership_paths": []},
        ], "completed": []}
        required_gates = sorted(("domain", "behavior", "spec", "contract",
                                 "test_driven_implementation", "refactor", "review_integrate"))
        fixture_dag = {"nodes": [
            {"id": "fixture-a", "depends_on": [], "operation": "read",
             "ownership_paths": ["tracked.txt"]},
            {"id": "fixture-b", "depends_on": [], "operation": "read",
             "ownership_paths": ["docs/specs/test/README.md"]},
            {"id": "fixture-c", "depends_on": ["fixture-a"], "operation": "read",
             "ownership_paths": ["docs/specs/test/BACKLOG.md"]},
            {"id": "fixture-reconcile", "depends_on": ["fixture-b", "fixture-c"],
             "operation": "reconcile", "ownership_paths": []},
        ], "completed": []}
        fixture_value = {"schema_version": 1, "fixture_id": "test-read-v1", "warmup_pairs": 1,
                         "measured_pairs": 5, "synthetic_delay_ms": 200,
                         "required_gates": required_gates, "dag": fixture_dag}
        fixture_path = self.repo / "tests/fixtures/execution.json"
        fixture_path.parent.mkdir(parents=True)
        fixture_path.write_text(json.dumps(fixture_value))
        subprocess.run(["git", "add", "tests/fixtures/execution.json"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "fixture"], cwd=self.repo, check=True,
                       capture_output=True)
        fixture_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo,
                                        text=True, capture_output=True, check=True).stdout.strip()
        fixture_blob = subprocess.run(
            ["git", "rev-parse", f"{fixture_commit}:tests/fixtures/execution.json"], cwd=self.repo,
            text=True, capture_output=True, check=True,
        ).stdout.strip()
        fixture = {"id": "test-read-v1", "commit": fixture_commit,
                   "path": "tests/fixtures/execution.json", "blob": fixture_blob}

        self.start()
        blocked = json.loads(run(
            self.repo, "execution-dag", "--mode", "concurrent",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(safe),
        ).stdout)
        self.assertEqual(blocked["mode"], "serial")
        self.assertEqual(blocked["reasons"], ["benchmark_not_qualified"])
        experiment = json.loads(run(
            self.repo, "execution-dag", "--mode", "benchmark",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(safe),
        ).stdout)
        self.assertEqual(experiment["mode"], "concurrent")
        self.assertEqual(experiment["reasons"], ["benchmark_only"])
        benchmark = json.loads(run(
            self.repo, "execution-benchmark", "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--fixture-id", fixture["id"], "--fixture-commit", fixture["commit"],
            "--fixture-path", fixture["path"], "--fixture-blob", fixture["blob"],
        ).stdout)
        self.assertTrue(benchmark["activated"])
        self.assertGreaterEqual(benchmark["improvement_percent"], 10)
        concurrent = json.loads(run(
            self.repo, "execution-dag", "--mode", "concurrent",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(safe),
        ).stdout)
        self.assertEqual(concurrent, {
            "schema_version": 1, "requested_mode": "concurrent", "mode": "concurrent",
            "order": ["qa-b", "read-a", "read-c", "reconcile"], "ready": ["qa-b", "read-a"],
            "forced_serial": [], "reconciliation_id": "reconcile", "reasons": [],
        })
        reconciler = {**safe, "completed": ["qa-b", "read-a", "read-c"]}
        self.assertEqual(json.loads(run(
            self.repo, "execution-dag", "--mode", "concurrent",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(reconciler),
        ).stdout)["ready"], ["reconcile"])
        backup = json.loads(run(
            self.repo, "review-backup", "--state-root", str(Path(self.temp.name) / "dag-state"),
        ).stdout)
        connection = sqlite3.connect(Path(self.temp.name) / "dag-state/reviews/ledger.sqlite3")
        connection.execute("delete from execution_activation")
        connection.commit()
        connection.close()
        self.assertEqual(json.loads(run(
            self.repo, "execution-dag", "--mode", "concurrent",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(safe),
        ).stdout)["mode"], "serial")
        run(self.repo, "review-restore", "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--backup", backup["backup"])
        self.assertEqual(json.loads(run(
            self.repo, "execution-dag", "--mode", "concurrent",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(safe),
        ).stdout)["mode"], "concurrent")

        overlap = {"nodes": safe["nodes"][:2] + [{
            "id": "read-b", "depends_on": [], "operation": "read",
            "ownership_paths": ["docs/a/file"],
        }, {"id": "reconcile", "depends_on": ["qa-b", "read-a", "read-b"],
            "operation": "reconcile", "ownership_paths": []}], "completed": []}
        serial = json.loads(run(
            self.repo, "execution-dag", "--mode", "concurrent",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(overlap),
        ).stdout)
        self.assertEqual(serial["mode"], "serial")
        self.assertEqual(serial["forced_serial"], ["read-a", "read-b"])
        self.assertEqual(serial["reasons"], ["ownership_overlap"])

        for invalid, message in (
            ({"nodes": [{"id": "a", "depends_on": ["missing"], "operation": "read",
                          "ownership_paths": ["a"]}, {"id": "reconcile", "depends_on": ["a"],
                          "operation": "reconcile", "ownership_paths": []}], "completed": []},
             "unknown dependency"),
            ({"nodes": [{"id": "a", "depends_on": ["b"], "operation": "read",
                          "ownership_paths": ["a"]},
                         {"id": "b", "depends_on": ["a"], "operation": "read",
                          "ownership_paths": ["b"]},
                         {"id": "reconcile", "depends_on": ["a"], "operation": "reconcile",
                          "ownership_paths": []}], "completed": []}, "cycle"),
            ({"nodes": [{"id": "a", "depends_on": [], "operation": "write",
                          "ownership_paths": ["a"]},
                         {"id": "reconcile", "depends_on": ["a"], "operation": "reconcile",
                          "ownership_paths": []}], "completed": []}, "operation"),
            ({**safe, "completed": ["read-c"]}, "completed dependencies"),
            ({**safe, "completed": ["reconcile"]}, "completed dependencies"),
        ):
            rejected = run(self.repo, "execution-dag", "--mode", "concurrent",
                           "--state-root", str(Path(self.temp.name) / "dag-state"),
                           "--dag-json", json.dumps(invalid), ok=False)
            self.assertIn(message, rejected.stderr)

        record = json.loads(self.record_path().read_text())
        record["risk"] = "critical"
        self.record_path().write_text(json.dumps(record))
        critical = json.loads(run(
            self.repo, "execution-dag", "--mode", "concurrent",
            "--state-root", str(Path(self.temp.name) / "dag-state"),
            "--dag-json", json.dumps(safe),
        ).stdout)
        self.assertEqual(critical["mode"], "serial")
        self.assertEqual(critical["forced_serial"], ["qa-b", "read-a", "read-c"])
        self.assertEqual(critical["reasons"], ["critical_risk"])

    def test_history_capture_saves_complete_snapshot_and_replays_bounded(self):
        database = Path(self.temp.name) / "history-capture.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
        """)
        for index in range(201):
            timestamp = 1784073600000 + index
            connection.execute("insert into session values (?, null, 'DBSCTR', ?)",
                               (f"session-{index:03}", timestamp))
            connection.execute("insert into message values (?, ?, ?, '{}')",
                               (f"message-{index:03}", f"session-{index:03}", timestamp))
            connection.execute("insert into part values (?, ?, ?, ?, ?, 'DBSCTR')",
                               (f"part-{index:03}", f"message-{index:03}",
                                f"session-{index:03}", timestamp, timestamp))
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "history-capture-state"

        started = time.monotonic()
        saved = json.loads(run(
            self.repo, "history-capture-save", "--database", str(database),
            "--state-root", str(state), "--page-size", "100",
        ).stdout)
        self.assertLess(time.monotonic() - started, 30)
        self.assertRegex(saved["capture_id"], r"^[0-9a-f]{24}$")
        self.assertEqual(saved["member_count"], 201)
        self.assertEqual(saved["page_count"], 3)
        self.assertEqual(saved["aggregates"]["candidate_count"], 201)

        lens = json.loads(run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], "--lens-summary", "performance_cost",
            "--review-sessions", "exclude",
        ).stdout)
        self.assertEqual(lens["member_count"], 201)
        self.assertEqual(lens["telemetry"], {
            "page_count": 3, "session_count": 201, "review_session_count": 0,
            "excluded_review_session_count": 0, "unattributed_session_count": 0,
        })
        self.assertLessEqual(len(lens["evidence"]), 20)
        self.assertRegex(lens["members_digest"], r"^[0-9a-f]{64}$")

        loader = importlib.machinery.SourceFileLoader("dbsctrctl_lens_summary", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        capture_db = sqlite3.connect(state / "reviews/ledger.sqlite3")
        manifest = json.loads(capture_db.execute(
            "select payload from history_captures where capture_id=?", (saved["capture_id"],)).fetchone()[0])
        members = [json.loads(row[0]) for row in capture_db.execute(
            "select payload from history_capture_members where capture_id=? order by position", (saved["capture_id"],))]
        capture_db.close()
        members[0]["review_session"] = True
        ordinary = module.history_lens_summary(manifest, members, "performance_cost", "exclude")
        review = module.history_lens_summary(manifest, members, "review_session_governance", "only")
        self.assertEqual((ordinary["member_count"], ordinary["telemetry"]["session_count"]), (200, 200))
        self.assertEqual((review["member_count"], review["telemetry"]["session_count"]), (1, 1))
        self.assertNotEqual(ordinary["members_digest"], review["members_digest"])

        transient = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "25", "--capture",
        ).stdout)
        started = time.monotonic()
        latest = json.loads(run(
            self.repo, "history-capture-latest", "--database", str(database),
            "--state-root", str(state), "--page-size", "25",
        ).stdout)
        # Reuse must beat a full re-capture, but the helper spawn alone can
        # exceed a second on contended Intel runners (observed 1.23s); the
        # page-size assertions below pin the no-recapture semantics exactly.
        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(latest["capture_id"], transient["capture_id"])
        self.assertEqual((latest["page_size"], latest["member_count"]), (25, 201))
        reused = json.loads(run(
            self.repo, "history-capture-latest", "--database", str(database),
            "--state-root", str(state), "--page-size", "50",
        ).stdout)
        self.assertEqual((reused["capture_id"], reused["page_size"]), (transient["capture_id"], 25))

        capture_db = sqlite3.connect(state / "reviews/ledger.sqlite3")
        future = json.loads(capture_db.execute(
            "select payload from history_captures where capture_id=?", (transient["capture_id"],)).fetchone()[0])
        future["created_at"] = int(time.time() * 1000) + 10 * 60 * 1000
        future.pop("capture_id")
        future_id = hashlib.sha256(module.ledger_payload(future).encode()).hexdigest()[:24]
        future["capture_id"] = future_id
        capture_db.execute("insert into history_captures values (?, ?)",
                           (future_id, module.ledger_payload(future)))
        capture_db.execute(
            "insert into history_capture_members select ?,position,session_id,payload "
            "from history_capture_members where capture_id=?", (future_id, transient["capture_id"]))
        capture_db.commit()
        capture_db.close()
        bounded = json.loads(run(
            self.repo, "history-capture-latest", "--database", str(database),
            "--state-root", str(state), "--page-size", "25",
        ).stdout)
        self.assertEqual(bounded["capture_id"], transient["capture_id"])

        archived = json.loads(run(
            self.repo, "history-capture-latest", "--database", str(database),
            "--state-root", str(Path(self.temp.name) / "archive-capture-state"),
            "--page-size", "25", "--archive-only",
        ).stdout)
        self.assertTrue(archived["query"]["archive_only"])

        summary = json.loads(run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"],
        ).stdout)
        self.assertEqual(summary, saved)
        self.assertNotIn("members", summary)
        started = time.monotonic()
        middle = json.loads(run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], "--cursor", "100", "--limit", "100",
        ).stdout)
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual([item["session_id"] for item in middle["members"]],
                         [f"session-{index:03}" for index in range(100, 0, -1)])
        self.assertEqual(middle["continuation"], 200)
        last = json.loads(run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], "--cursor", "200", "--limit", "100",
        ).stdout)
        self.assertEqual([item["session_id"] for item in last["members"]], ["session-000"])
        self.assertIsNone(last["continuation"])
        self.assertLess(len(json.dumps(middle).encode()), 256 * 1024)
        self.assertEqual((state / "reviews/ledger.sqlite3").stat().st_mode & 0o777, 0o600)

        backup = json.loads(run(self.repo, "review-backup", "--state-root", str(state)).stdout)
        run(self.repo, "history-capture-delete", "--state-root", str(state),
            "--capture-id", saved["capture_id"])
        run(self.repo, "review-restore", "--state-root", str(state), "--backup", backup["backup"])
        missing_after_restore = run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"],
            ok=False)
        self.assertIn("history capture is missing", missing_after_restore.stderr)

    def test_history_capture_rejects_manifest_and_projection_tampering(self):
        database = Path(self.temp.name) / "history-capture-integrity.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
            insert into session values ('session-2', null, 'DBSCTR', 1784073600002);
            insert into session values ('session-1', null, 'DBSCTR', 1784073600001);
            insert into session values ('session-0', null, 'DBSCTR', 1784073600000);
            insert into message values ('message-2', 'session-2', 1784073600002, '{}');
            insert into message values ('message-1', 'session-1', 1784073600001, '{}');
            insert into message values ('message-0', 'session-0', 1784073600000, '{}');
            insert into part values ('part-2', 'message-2', 'session-2', 1784073600002, 1784073600002, 'DBSCTR');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600001, 1784073600001, 'DBSCTR');
            insert into part values ('part-0', 'message-0', 'session-0', 1784073600000, 1784073600000, 'DBSCTR');
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "history-capture-integrity-state"
        saved = json.loads(run(
            self.repo, "history-capture-save", "--database", str(database),
            "--state-root", str(state), "--page-size", "2",
        ).stdout)
        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        payload = json.loads(connection.execute(
            "select payload from history_captures where capture_id=?", (saved["capture_id"],)
        ).fetchone()[0])
        original = json.loads(json.dumps(payload))
        payload["aggregates"]["candidate_count"] = 99
        connection.execute("update history_captures set payload=? where capture_id=?",
                           (json.dumps(payload, sort_keys=True, separators=(",", ":")), saved["capture_id"]))
        connection.commit()
        connection.close()
        mismatched = run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], ok=False,
        )
        self.assertIn("aggregate projection mismatch", mismatched.stderr)

        connection = sqlite3.connect(ledger)
        payload = json.loads(json.dumps(original))
        payload["pages"][1]["cursor"] = 3
        connection.execute("update history_captures set payload=? where capture_id=?",
                           (json.dumps(payload, sort_keys=True, separators=(",", ":")), saved["capture_id"]))
        connection.commit()
        connection.close()
        gap = run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], ok=False,
        )
        self.assertIn("page coverage", gap.stderr)

        connection = sqlite3.connect(ledger)
        payload = json.loads(json.dumps(original))
        payload["pages"][0]["count"] = 1
        connection.execute("update history_captures set payload=? where capture_id=?",
                           (json.dumps(payload, sort_keys=True, separators=(",", ":")), saved["capture_id"]))
        connection.commit()
        connection.close()
        short = run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], ok=False,
        )
        self.assertIn("page coverage", short.stderr)

        connection = sqlite3.connect(ledger)
        connection.execute("update history_captures set payload=? where capture_id=?",
                           (json.dumps(original, sort_keys=True, separators=(",", ":")), saved["capture_id"]))
        connection.execute("update history_capture_members set session_id='other-session' "
                           "where capture_id=? and position=0", (saved["capture_id"],))
        connection.commit()
        connection.close()
        columns = run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], ok=False,
        )
        self.assertIn("member columns mismatch", columns.stderr)
        unsupported = Path(self.temp.name) / "incomplete-history-v2.db"
        connection = sqlite3.connect(unsupported)
        connection.execute("create table session_v2 (id text primary key)")
        connection.close()
        forgotten = run(
            self.repo, "review-forget", "--database", str(unsupported),
            "--state-root", str(state), "--session-id", "session-2", ok=False,
        )
        self.assertIn("member columns mismatch", forgotten.stderr)

        connection = sqlite3.connect(ledger)
        connection.execute("update history_capture_members set session_id='session-2' "
                           "where capture_id=? and position=0", (saved["capture_id"],))
        connection.execute("update history_capture_members set position=5 "
                           "where capture_id=? and position=0", (saved["capture_id"],))
        connection.commit()
        connection.close()
        position = run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], ok=False,
        )
        self.assertIn("member columns mismatch", position.stderr)

        connection = sqlite3.connect(ledger)
        connection.execute("update history_capture_members set position=0 "
                           "where capture_id=? and position=5", (saved["capture_id"],))
        connection.commit()
        connection.close()
        privacy_before = json.loads(run(
            self.repo, "knowledge-privacy-status", "--state-root", str(state)).stdout)
        run(self.repo, "review-forget", "--database", str(database),
            "--state-root", str(state), "--session-id", "session-2")
        privacy_after = json.loads(run(
            self.repo, "knowledge-privacy-status", "--state-root", str(state)).stdout)
        self.assertGreater(privacy_after["privacy_sequence"], privacy_before["privacy_sequence"])
        self.assertNotEqual(privacy_after["privacy_digest"], privacy_before["privacy_digest"])
        missing = run(
            self.repo, "history-capture", "--state-root", str(state),
            "--capture-id", saved["capture_id"], ok=False,
        )
        self.assertIn("capture is missing", missing.stderr)

    def test_review_history_capture_supports_empty_immutable_pages(self):
        database = Path(self.temp.name) / "empty-history.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
        """)
        connection.close()
        state = Path(self.temp.name) / "empty-history-state"
        rejected = run(
            self.repo, "history-capture-save", "--database", str(database),
            "--state-root", str(state), "--page-size", "5", ok=False,
        )
        self.assertIn("selected no evidence", rejected.stderr)
        first = json.loads(run(
            self.repo, "review-history", "--database", str(database),
            "--state-root", str(state), "--limit", "5", "--cursor", "0", "--capture",
        ).stdout)
        self.assertRegex(first["capture_id"], r"^[0-9a-f]{24}$")
        self.assertEqual(first["candidates"], [])
        self.assertIsNone(first["continuation"])
        ledger = sqlite3.connect(state / "reviews/ledger.sqlite3")
        manifest = json.loads(ledger.execute(
            "select payload from history_captures where capture_id=?", (first["capture_id"],)).fetchone()[0])
        ledger.close()
        self.assertEqual(manifest["kind"], "federated")
        self.assertGreaterEqual(manifest["created_at"], 1783814400000)
        replay = json.loads(run(
            self.repo, "review-history", "--state-root", str(state), "--limit", "5", "--cursor", "0",
            "--capture-id", first["capture_id"],
        ).stdout)
        self.assertEqual(replay, first)

    def test_review_history_continuation_does_not_rescan_live_database(self):
        database = Path(self.temp.name) / "captured-history.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
        """)
        for index in range(3):
            timestamp = 1784073600000 + index
            connection.execute("insert into session values (?, null, 'DBSCTR', ?)", (f"session-{index}", timestamp))
            connection.execute("insert into message values (?, ?, ?, '{}')",
                               (f"message-{index}", f"session-{index}", timestamp))
            connection.execute("insert into part values (?, ?, ?, ?, ?, 'DBSCTR')",
                               (f"part-{index}", f"message-{index}", f"session-{index}", timestamp, timestamp))
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "captured-history-state"
        first = json.loads(run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--limit", "2", "--cursor", "0", "--capture",
        ).stdout)
        self.assertEqual(first["session_ids"], ["session-2", "session-1"])
        connection = sqlite3.connect(database)
        connection.executescript("delete from part; delete from message; delete from session;")
        connection.commit()
        connection.close()
        second = json.loads(run(
            self.repo, "review-history", "--state-root", str(state), "--limit", "2", "--cursor", "2",
            "--capture-id", first["capture_id"],
        ).stdout)
        self.assertEqual(second["session_ids"], ["session-0"])
        self.assertEqual(second["database_digest"], first["database_digest"])
        self.assertIsNone(second["continuation"])

    def test_federated_capture_pruning_preserves_current_and_benchmark_evidence(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_capture_prune_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        connection = sqlite3.connect(":memory:")
        connection.executescript("""
            create table history_captures (capture_id text primary key, payload text not null);
            create table benchmark_effects (baseline_capture_id text not null, observation_capture_id text not null);
        """)
        now = module.REVIEW_START_MS + module.FEDERATED_CAPTURE_RETENTION_MS * 2
        old = now - module.FEDERATED_CAPTURE_RETENTION_MS - 1
        for capture_id, created_at in (("expired", old), ("referenced", old), ("current", now)):
            connection.execute("insert into history_captures values (?, ?)", (
                capture_id, json.dumps({"kind": "federated", "created_at": created_at}),
            ))
        connection.execute("insert into benchmark_effects values ('referenced', 'referenced')")
        module.prune_federated_captures(connection, now)
        self.assertEqual(
            {row[0] for row in connection.execute("select capture_id from history_captures")},
            {"referenced", "current"},
        )
        connection.close()

    def test_history_capture_uses_one_read_under_the_write_lock(self):
        database = Path(self.temp.name) / "history-capture-lock.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer,
                               time_updated integer, data text);
            insert into session values ('session-1', null, 'DBSCTR', 1784073600001);
            insert into message values ('message-1', 'session-1', 1784073600001, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600001, 1784073600001, 'DBSCTR');
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "history-capture-lock-state"
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_capture_lock_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        original_lock = module.review_lock
        original_page = module.review_history_page
        active = False
        calls = 0

        @contextlib.contextmanager
        def tracked_lock(root):
            nonlocal active
            with original_lock(root) as handle:
                active = True
                try:
                    yield handle
                finally:
                    active = False

        def tracked_page(args, lock_held=False):
            nonlocal calls
            self.assertTrue(active)
            self.assertTrue(lock_held)
            calls += 1
            return original_page(args, lock_held=lock_held)

        args = SimpleNamespace(
            database=str(database), state_root=str(state), page_size=100, after=None, before=None,
            method_revision=None, cycle_id=None, state=None, context=None, project_digest=None,
            reviewed_status=None, excluded_session_id=None, excluded_message_id=None,
        )
        with contextlib.chdir(self.repo), \
                mock.patch.object(module, "review_lock", tracked_lock), \
                mock.patch.object(module, "review_history_page", tracked_page), \
                mock.patch("builtins.print"):
            module.command_history_capture_save(args)
        self.assertEqual(calls, 1)

    def test_review_history_filters_archives_replays_and_forgets_closed(self):
        state = Path(self.temp.name) / "history-private"
        history = state / "reviews/history"
        history.mkdir(parents=True)
        raw = "secret prose /Users/private https://unsafe.invalid"
        evidence = {
            "schema_version": 1, "session_id": "session-1", "completed_at": "1784073600001",
            "method_revision": "3.16", "context": "test", "project_digest": "a" * 64,
            "cycles": [{"cycle_id": "cycle-1", "state": "completed"}],
            "aggregates": {"tool_count": 2, "retry_count": 0},
        }
        (history / "session-1.json").write_text(json.dumps(evidence))
        (state / "reviews/.lock").touch()
        report = {
            "schema_version": 1, "cohort": ["session-1"], "query_digest": "b" * 64,
            "rubric": {"name": "baseline", "version": "1", "digest": "c" * 64},
            "findings": ["sanitized"],
        }
        self.assertFalse((state / "reviews/reviewed.json").exists())
        run(self.repo, "review-migrate", "--state-root", str(state))
        saved = json.loads(run(
            self.repo, "review-history-save", "--state-root", str(state), "--report-json", json.dumps(report)
        ).stdout)
        self.assertFalse((state / "reviews/reviewed.json").exists())
        result = json.loads(run(
            self.repo, "review-history", "--state-root", str(state), "--after", "1784073600000",
            "--before", "1784073600002", "--method-revision", "3.16", "--cycle-id", "cycle-1",
            "--state", "completed", "--context", "test", "--project-digest", "a" * 64,
            "--reviewed-status", "reviewed", "--replay", saved["report_id"],
        ).stdout)
        self.assertEqual(result["session_ids"], ["session-1"])
        serialized = json.dumps(result)
        self.assertNotIn(raw, serialized)
        self.assertNotRegex(serialized, r"(?:/Users|https?://)")
        (history / "session-1.json").unlink()
        self.assertEqual(json.loads(run(
            self.repo, "review-history", "--state-root", str(state), "--replay", saved["report_id"]
        ).stdout)["session_ids"], ["session-1"])
        absent_source = Path(self.temp.name) / "absent-history.db"
        run(self.repo, "review-forget", "--database", str(absent_source),
            "--state-root", str(state), "--session-id", "session-1")
        self.assertFalse((history / "session-1.json").exists())
        self.assertFalse((state / "reviews/backups").exists())
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        self.assertEqual(connection.execute("SELECT count(*) FROM history_reports").fetchone()[0], 0)
        connection.close()
        (history / "cohorts").mkdir(exist_ok=True)
        (history / "cohorts/bad.json").write_text("not-json")
        self.assertEqual(json.loads(run(
            self.repo, "review-history", "--state-root", str(state), "--archive-only"
        ).stdout)["session_ids"], [])

    def test_review_history_save_rejects_before_private_state_mutation(self):
        state = Path(self.temp.name) / "invalid-history-save"
        report = {"schema_version": 1, "cohort": ["session-1"], "query_digest": "b" * 64,
                  "findings": ["sanitized"]}
        result = run(self.repo, "review-history-save", "--state-root", str(state),
                     "--report-json", json.dumps(report), ok=False)
        self.assertIn("invalid schema", result.stderr)
        self.assertFalse(state.exists())
        report.update({
            "rubric": {"name": "history", "version": "1", "digest": "c" * 64},
            "snapshot": 1784073600000, "session_ceiling": 1, "part_ceiling": 1,
            "database_digest": "d" * 64, "limit": 1,
        })
        result = run(self.repo, "review-history-save", "--state-root", str(state),
                     "--report-json", json.dumps(report), ok=False)
        self.assertIn("incomplete page identity", result.stderr)
        self.assertFalse(state.exists())

    def test_review_history_snapshot_binds_cycle_identity(self):
        self.start()
        database = Path(self.temp.name) / "history-cycle.db"
        connection = __import__("sqlite3").connect(database)
        connection.executescript(f"""
            create table session (id text primary key, parent_id text, directory text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-cycle', null, {json.dumps(str(self.repo))}, 1784073600000);
            insert into message values ('message-cycle', 'session-cycle', 1784073600000, '{{}}');
            insert into part values ('part-cycle', 'message-cycle', 'session-cycle', 1784073600000, 'DBSCTR');
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "history-cycle-state"
        first = json.loads(run(self.repo, "review-history", "--database", str(database),
                               "--state-root", str(state)).stdout)
        self.assertEqual(first["candidates"][0]["method_revision"], "3.30")
        record = json.loads(self.record_path().read_text())
        record["method_revision"] = "3.15"
        self.record_path().write_text(json.dumps(record))
        changed = run(
            self.repo, "review-history", "--database", str(database), "--state-root", str(state),
            "--snapshot", str(first["snapshot"]), "--session-ceiling", str(first["session_ceiling"]),
            "--part-ceiling", str(first["part_ceiling"]), "--database-digest", first["database_digest"],
            ok=False,
        )
        self.assertIn("changed within the review snapshot", changed.stderr)

    def test_review_ledger_migrates_once_and_ignores_legacy_after_cutover(self):
        state = Path(self.temp.name) / "ledger-migration"
        history = state / "reviews/history"
        history.mkdir(parents=True)
        (state / "reviews/.lock").touch()
        evidence = {
            "schema_version": 1, "session_id": "session-1", "completed_at": "1784073600001",
            "method_revision": "3.18", "context": "test", "project_digest": "a" * 64,
            "cycles": [], "aggregates": {}, "reviewed_status": "reviewed",
        }
        (history / "session-1.json").write_text(json.dumps(evidence))
        (state / "reviews/reviewed.json").write_text(json.dumps({
            "schema_version": 1, "sessions": {"session-1": 1784073600001},
            "cycles": {}, "forgotten_sessions": {},
        }))
        operational = {
            "session_ids": ["session-1"], "cycle_ids": [], "scan_digest": "b" * 64,
            "snapshot": 1784073600000, "session_ceiling": 1, "part_ceiling": 1,
            "database_digest": "c" * 64, "limit": 1, "cursor": 0,
            "decision": "reviewed", "reviewed_at": 1784073600001,
        }
        marker = hashlib.sha256((operational["scan_digest"] + "\0" + json.dumps(
            operational, sort_keys=True)).encode()).hexdigest()[:24]
        (state / "reviews" / f"{marker}.json").write_text(json.dumps(operational))
        saved = {
            "schema_version": 1, "cohort": ["session-1"], "evidence": [evidence],
            "query_digest": "d" * 64,
            "rubric": {"name": "migration", "version": "1", "digest": "e" * 64},
            "findings": ["sanitized"],
        }
        saved["report_id"] = hashlib.sha256(json.dumps(
            saved, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]
        reports = history / "reports"
        reports.mkdir()
        (reports / f"{saved['report_id']}.json").write_text(json.dumps(saved))

        migrated = json.loads(run(self.repo, "review-migrate", "--state-root", str(state)).stdout)
        self.assertTrue(migrated["migrated"])
        self.assertRegex(migrated["digest"], r"^[0-9a-f]{64}$")
        ledger = state / "reviews/ledger.sqlite3"
        self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)
        self.assertEqual(ledger.parent.stat().st_mode & 0o777, 0o700)
        backup = state / "reviews/backups" / migrated["backup"]
        self.assertTrue((backup / "history/session-1.json").is_file())
        self.assertEqual((backup / "history/session-1.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual((history / "session-1.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(history.stat().st_mode & 0o777, 0o700)
        connection = sqlite3.connect(ledger)
        self.assertEqual(connection.execute("select count(*) from review_reports").fetchone()[0], 1)
        self.assertEqual(connection.execute("select count(*) from history_reports").fetchone()[0], 1)
        self.assertEqual(connection.execute("select count(*) from review_tombstones").fetchone()[0], 1)
        connection.close()
        backup_result = json.loads(run(self.repo, "review-backup", "--state-root", str(state)).stdout)
        backup_path = state / "reviews/backups" / backup_result["backup"]
        semantic = backup_path.with_name("semantic.sqlite3")
        semantic.write_bytes(backup_path.read_bytes())
        os.chmod(semantic, 0o600)
        connection = sqlite3.connect(semantic)
        connection.execute("delete from history_report_members")
        connection.commit()
        connection.close()
        failed = run(self.repo, "review-restore", "--state-root", str(state),
                     "--backup", semantic.name, ok=False)
        self.assertIn("history membership mismatch", failed.stderr)
        repeated = json.loads(run(self.repo, "review-migrate", "--state-root", str(state)).stdout)
        self.assertFalse(repeated["migrated"])
        self.assertEqual(repeated["digest"], migrated["digest"])

        (history / "session-1.json").write_text("not-json")
        archived = json.loads(run(
            self.repo, "review-history", "--state-root", str(state), "--archive-only"
        ).stdout)
        self.assertEqual(archived["session_ids"], ["session-1"])
        os.chmod(ledger, 0o644)
        failed = run(self.repo, "review-history", "--state-root", str(state), "--archive-only", ok=False)
        self.assertIn("review ledger is unsafe", failed.stderr)
        os.chmod(ledger, 0o600)

    def test_review_ledger_migration_rejects_malformed_legacy_without_cutover(self):
        state = Path(self.temp.name) / "ledger-malformed"
        history = state / "reviews/history"
        history.mkdir(parents=True)
        (state / "reviews/.lock").touch()
        (history / "bad.json").write_text("not-json")
        failed = run(self.repo, "review-migrate", "--state-root", str(state), ok=False)
        self.assertIn("cannot read review history evidence", failed.stderr)
        self.assertFalse((state / "reviews/ledger.sqlite3").exists())
        (history / "bad.json").unlink()
        outside = Path(self.temp.name) / "outside.json"
        outside.write_text("{}")
        (history / "linked.json").symlink_to(outside)
        failed = run(self.repo, "review-history", "--state-root", str(state),
                     "--archive-only", ok=False)
        self.assertIn("unsafe", failed.stderr)
        failed = run(self.repo, "review-migrate", "--state-root", str(state), ok=False)
        self.assertIn("unsafe", failed.stderr)
        self.assertFalse((state / "reviews/ledger.sqlite3").exists())

    def test_review_ledger_backup_restore_and_future_schema_fail_closed(self):
        state = Path(self.temp.name) / "ledger-backup"
        run(self.repo, "review-prune", "--state-root", str(state))
        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        connection.execute("insert into review_tombstones values ('session', 'session-1', 1784073600001)")
        connection.commit()
        connection.close()
        backup = json.loads(run(self.repo, "review-backup", "--state-root", str(state)).stdout)
        backup_path = state / "reviews/backups" / backup["backup"]
        self.assertEqual(backup_path.stat().st_mode & 0o777, 0o600)

        connection = sqlite3.connect(ledger)
        connection.execute("update review_tombstones set timestamp=1784073600002")
        connection.commit()
        connection.close()
        restored = json.loads(run(
            self.repo, "review-restore", "--state-root", str(state), "--backup", backup["backup"]
        ).stdout)
        self.assertRegex(restored["rollback"], r"rollback.*\.sqlite3$")
        connection = sqlite3.connect(ledger)
        self.assertEqual(connection.execute("select timestamp from review_tombstones").fetchone()[0], 1784073600001)
        connection.close()
        forgotten_at = 1784073600003
        connection = sqlite3.connect(ledger)
        connection.execute("insert into review_tombstones values ('forgotten_session', 'forgotten-1', ?)",
                           (forgotten_at,))
        connection.execute("insert into knowledge_privacy_tombstones values "
                           "('telemetry', 'forgotten-1', 'forgotten', ?)", (forgotten_at,))
        connection.execute("insert into knowledge_privacy_tombstones values "
                           "('review', 'review-1', 'expired', ?)", (forgotten_at,))
        connection.execute("insert into knowledge_privacy_tombstones values "
                           "('provider_evaluation', 'evaluation-1', 'forgotten', ?)", (forgotten_at,))
        tombstones = [["provider_evaluation", "evaluation-1", "forgotten", forgotten_at],
                      ["review", "review-1", "expired", forgotten_at],
                      ["telemetry", "forgotten-1", "forgotten", forgotten_at]]
        digest = hashlib.sha256(json.dumps(
            {"schema_version": 1, "tombstones": tombstones},
            sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        connection.execute("update ledger_meta set value='3' where key='knowledge_privacy_sequence'")
        connection.execute("update ledger_meta set value=? where key='knowledge_privacy_digest'", (digest,))
        connection.commit()
        connection.close()
        privacy_before_restore = json.loads(run(
            self.repo, "knowledge-privacy-status", "--state-root", str(state)).stdout)
        run(self.repo, "review-restore", "--state-root", str(state), "--backup", backup["backup"])
        connection = sqlite3.connect(ledger)
        self.assertEqual(connection.execute(
            "select timestamp from review_tombstones where kind='forgotten_session'"
        ).fetchone()[0], connection.execute(
            "select timestamp from knowledge_privacy_tombstones "
            "where family='telemetry' and item_id='forgotten-1'"
        ).fetchone()[0])
        self.assertEqual(connection.execute(
            "select count(*) from knowledge_privacy_tombstones").fetchone()[0], 3)
        connection.close()
        self.assertEqual(json.loads(run(
            self.repo, "knowledge-privacy-status", "--state-root", str(state)).stdout),
            privacy_before_restore)

        future = backup_path.with_name("future.sqlite3")
        future.write_bytes(backup_path.read_bytes())
        os.chmod(future, 0o600)
        connection = sqlite3.connect(future)
        connection.execute("update ledger_meta set value='99' where key='schema_version'")
        connection.commit()
        connection.close()
        failed = run(self.repo, "review-restore", "--state-root", str(state),
                     "--backup", future.name, ok=False)
        self.assertIn("unsupported schema", failed.stderr)
        connection = sqlite3.connect(ledger)
        self.assertEqual(connection.execute(
            "select timestamp from review_tombstones where kind='session'"
        ).fetchone()[0], 1784073600001)
        connection.close()
        backups = state / "reviews/backups"
        real_backups = state / "reviews/backups-real"
        backups.rename(real_backups)
        backups.symlink_to(real_backups, target_is_directory=True)
        failed = run(self.repo, "review-backup", "--state-root", str(state), ok=False)
        self.assertIn("backup directory is unsafe", failed.stderr)
        backups.unlink()
        real_backups.rename(backups)

    def test_review_forget_staging_can_restore_recovery_material(self):
        state = Path(self.temp.name) / "forget-staging"
        history = state / "reviews/history"
        history.mkdir(parents=True)
        legacy = history / "session-1.json"
        legacy.write_text("{}")
        backups = state / "reviews/backups"
        backups.mkdir()
        backup = backups / "ledger.sqlite3"
        backup.write_bytes(b"backup")
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_forget_staging", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        staged = module.stage_pre_forget_state(state)
        self.assertFalse(legacy.exists())
        self.assertFalse(backups.exists())
        module.restore_staged_forget(*staged)
        self.assertTrue(legacy.exists())
        self.assertEqual(backup.read_bytes(), b"backup")

    def test_review_forget_recovers_pre_and_post_commit_crashes(self):
        state = Path(self.temp.name) / "forget-recovery"
        run(self.repo, "review-prune", "--state-root", str(state))
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_forget_recovery", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        history = state / "reviews/history"
        history.mkdir()
        legacy = history / "session-1.json"
        legacy.write_text("{}")
        orphan_name = f".forget-{'a' * 32}"
        module.stage_pre_forget_state(state, orphan_name)
        run(self.repo, "review-prune", "--state-root", str(state))
        self.assertTrue(legacy.exists())
        self.assertFalse((state / "reviews" / orphan_name).exists())

        legacy.write_text("{}")
        pending_name = f".forget-{'b' * 32}"
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        connection.execute("insert into ledger_meta values ('pending_forget_cleanup', ?)", (pending_name,))
        module.stage_pre_forget_state(state, pending_name)
        connection.commit()
        connection.close()
        run(self.repo, "review-prune", "--state-root", str(state))
        self.assertFalse(legacy.exists())
        self.assertFalse((state / "reviews" / pending_name).exists())
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        self.assertIsNone(connection.execute(
            "select value from ledger_meta where key='pending_forget_cleanup'"
        ).fetchone())
        connection.close()

    def test_review_lock_symlink_fails_without_touching_target(self):
        state = Path(self.temp.name) / "lock-symlink"
        reviews = state / "reviews"
        reviews.mkdir(parents=True, mode=0o700)
        outside = Path(self.temp.name) / "outside-lock"
        outside.write_text("unchanged")
        (reviews / ".lock").symlink_to(outside)
        failed = run(self.repo, "review-history", "--state-root", str(state), "--archive-only", ok=False)
        self.assertTrue(failed.stderr)
        failed = run(self.repo, "review-prune", "--state-root", str(state), ok=False)
        self.assertTrue(failed.stderr)
        self.assertEqual(outside.read_text(), "unchanged")
        self.assertFalse((reviews / "ledger.sqlite3").exists())

    def test_review_recovery_rejects_unowned_quarantine_names(self):
        state = Path(self.temp.name) / "quarantine-name"
        run(self.repo, "review-prune", "--state-root", str(state))
        quarantine = state / "reviews/.forget-user-data"
        quarantine.mkdir(mode=0o700)
        marker = quarantine / "keep"
        marker.write_text("unchanged")
        failed = run(self.repo, "review-prune", "--state-root", str(state), ok=False)
        self.assertIn("quarantine is unsafe", failed.stderr)
        self.assertEqual(marker.read_text(), "unchanged")

    def test_review_completion_rolls_back_archives_when_marker_insert_fails(self):
        database = Path(self.temp.name) / "ledger-atomic.db"
        connection = sqlite3.connect(database)
        connection.executescript("""
            create table session (id text primary key, parent_id text, title text, time_created integer);
            create table message (id text primary key, session_id text, time_created integer, data text);
            create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
            insert into session values ('session-1', null, 'DBSCTR', 1784073600000);
            insert into message values ('message-1', 'session-1', 1784073600000, '{}');
            insert into part values ('part-1', 'message-1', 'session-1', 1784073600000, 'DBSCTR');
        """)
        connection.commit()
        connection.close()
        state = Path(self.temp.name) / "ledger-atomic"
        scan = json.loads(run(self.repo, "review-scan", "--database", str(database),
                              "--state-root", str(state), "--limit", "10", "--cursor", "0").stdout)
        run(self.repo, "review-prune", "--state-root", str(state))
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        connection.execute("create trigger fail_report before insert on review_reports "
                           "begin select raise(abort, 'forced failure'); end")
        connection.commit()
        connection.close()
        report = {
            "session_ids": scan["session_ids"], "cycle_ids": scan["cycle_ids"],
            "scan_digest": scan["digest"], "snapshot": scan["snapshot"],
            "session_ceiling": scan["session_ceiling"], "part_ceiling": scan["part_ceiling"],
            "database_digest": scan["database_digest"], "limit": 10, "cursor": 0,
            "decision": "reviewed",
        }
        failed = run(self.repo, "review-complete", "--report-json", json.dumps(report),
                     "--scan-digest", scan["digest"], "--database", str(database),
                     "--state-root", str(state), ok=False)
        self.assertIn("forced failure", failed.stderr)
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        self.assertEqual(connection.execute("select count(*) from review_reports").fetchone()[0], 0)
        self.assertEqual(connection.execute("select count(*) from history_evidence").fetchone()[0], 0)
        connection.close()

    def test_improvement_claim_is_atomic_private_and_deduplicated(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "improvement-claim"
        summary = "Generalize repeated lifecycle recovery failures"
        registered = json.loads(run(
            self.repo, "improvement-register", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-1",
            "--workspace-id", "w1", "--tab-id", "w1:t1", "--pane-id", "w1:p1",
        ).stdout)
        self.assertEqual(registered["state"], "reviewing")
        self.assertEqual(registered["tab_id"], "w1:t1")
        self.assertEqual(registered["pane_id"], "w1:p1")
        self.assertIsNone(registered["opportunity_id"])
        self.assertIsNone(registered["priority"])
        repeated = json.loads(run(
            self.repo, "improvement-register", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-1",
        ).stdout)
        self.assertEqual((repeated["worker_id"], repeated["session_id"]), ("worker-1", "session-1"))
        mismatch = run(
            self.repo, "improvement-register", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-other", ok=False,
        )
        self.assertIn("already registered", mismatch.stderr)
        invalid_worker = run(
            self.repo, "improvement-register", "--state-root", str(state),
            "--worker-id", "worker:2", "--session-id", "session-2", ok=False,
        )
        self.assertIn("invalid improvement worker ID", invalid_worker.stderr)
        first = json.loads(run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--session-id", "session-1", "--summary", summary, "--priority", "P1",
        ).stdout)
        self.assertRegex(first["opportunity_id"], r"^[0-9a-f]{64}$")
        self.assertEqual(first["state"], "claimed")
        self.assertEqual(first["priority"], "P1")
        bypass = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "implementing",
            "--cycle-id", "cycle-1", "--path", "tracked.txt", ok=False,
        )
        self.assertIn("claimed -> implementing", bypass.stderr)
        missing_discovery = run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "discovery",
            "--operator-confirm", "worker-1", ok=False)
        self.assertIn("persisted interview", missing_discovery.stderr)
        run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "discovery",
            "--operator-confirm", "worker-1", "--discovery-json", discovery_report())
        missing_scope = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "implementing", ok=False,
        )
        self.assertIn("requires a cycle ID and declared scope", missing_scope.stderr)
        duplicate = run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-2", "--session-id", "session-2",
            "--summary", "  generalize  repeated lifecycle recovery failures ", ok=False,
        )
        self.assertIn("already claimed", duplicate.stderr)
        unsafe = run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-3", "--session-id", "session-3",
            "--summary", "Observed in /Users/private/repo", ok=False,
        )
        self.assertIn("unsafe improvement summary", unsafe.stderr)
        missing_plan = run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-8", "--session-id", "session-8",
            "--summary", "Add measurable candidate reporting", "--priority", "P1",
            "--kind", "feature", ok=False,
        )
        self.assertIn("require a measurement plan", missing_plan.stderr)
        plan = {"schema_version": 1, "hypothesis": "Candidate reports improve review decisions.",
                "baseline": "Current reports omit candidate measurements.",
                "metric": "Reviewed feature candidates with a complete plan",
                "procedure": "Run the affected R&D contract tests.",
                "success_threshold": "Every feature candidate has all required fields.",
                "evidence_path": "tests/test_dbsctrctl.py"}
        feature = json.loads(run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-8", "--session-id", "session-8",
            "--summary", "Add measurable candidate reporting", "--priority", "P1",
            "--kind", "feature", "--measurement-plan-json", json.dumps(plan),
        ).stdout)
        self.assertEqual(feature["kind"], "feature")
        self.assertEqual(json.loads(feature["measurement_plan"]), plan)
        p2 = json.loads(run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-4", "--session-id", "session-4",
            "--summary", "Queue a bounded operator improvement",
        ).stdout)
        self.assertEqual(p2["priority"], "P2")
        rejected = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-4", "--state", "discovery", ok=False,
        )
        self.assertIn("P2/P3 require promotion", rejected.stderr)
        recovery = run(
            self.repo, "improvement-recover", "--state-root", str(state),
            "--worker-id", "worker-4", "--action", "failed", ok=False,
        )
        self.assertIn("remain queued", recovery.stderr)
        mismatch = run(
            self.repo, "improvement-promote", "--state-root", str(state),
            "--worker-id", "worker-4", "--confirm", "worker-x", ok=False,
        )
        self.assertIn("confirmation does not match", mismatch.stderr)
        promoted = json.loads(run(
            self.repo, "improvement-promote", "--state-root", str(state),
            "--worker-id", "worker-4", "--confirm", "worker-4",
        ).stdout)
        self.assertEqual((promoted["priority"], promoted["state"]), ("P1", "discovery"))
        blocked_implementation = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-4", "--state", "implementing", "--cycle-id", "cycle-4",
            "--path", "tracked.txt", ok=False,
        )
        self.assertIn("persisted Discovery interview", blocked_implementation.stderr)
        run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-4", "--state", "discovery",
            "--discovery-json", discovery_report())
        autonomous = json.loads(run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-5", "--session-id", "session-5",
            "--summary", "Autonomously refine bounded operator telemetry", "--priority", "P1",
        ).stdout)
        self.assertEqual((autonomous["priority"], autonomous["state"]), ("P1", "claimed"))
        readiness = {"schema_version": 1, "worker_id": "worker-5", "session_id": "session-5",
                     "opportunity_id": autonomous["opportunity_id"], "risk": "elevated",
                     "material_questions_resolved": True, "evidence_digest": "d" * 64}
        discovery = {"schema_version": 1, "interview": [
            {"question": "What fails?", "answer": "The bounded operator workflow fails."}],
            "assumptions": [], "citations": ["source:operator-workflow"], "risks": [],
            "evidence_digest": "d" * 64}
        run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-7", "--session-id", "session-7",
            "--summary", "Reject readiness replay against another claim", "--priority", "P2",
        )
        replay = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-7", "--state", "discovery", "--autonomous",
            "--readiness-json", json.dumps(readiness), ok=False,
        )
        self.assertIn("P2/P3 require promotion", replay.stderr)
        readiness_home = Path(self.temp.name) / "readiness-home"
        scheduler = readiness_home / ".local/state/dotfiles-ai/dbsctr-rnd.sqlite3"
        unavailable = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-5", "--state", "discovery", "--autonomous",
            "--readiness-json", json.dumps(readiness), "--discovery-json", json.dumps(discovery), ok=False,
            env={**isolated_env(), "HOME": str(readiness_home)},
        )
        self.assertIn("autonomous readiness evidence is unavailable", unavailable.stderr)
        scheduler.parent.mkdir(parents=True)
        connection = sqlite3.connect(scheduler)
        connection.executescript("""
            CREATE TABLE scheduler_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
            INSERT INTO scheduler_meta VALUES ('schema_version','8');
            CREATE TABLE parallel_lens_passes (
                worker_id TEXT PRIMARY KEY, lens_name TEXT NOT NULL, capture_day TEXT NOT NULL,
                manifest_digest TEXT NOT NULL, outcome TEXT NOT NULL, recorded_at INTEGER NOT NULL,
                cadence TEXT NOT NULL, no_yield_count INTEGER NOT NULL, quarter TEXT NOT NULL,
                next_eligible_at INTEGER NOT NULL, page_count INTEGER NOT NULL,
                session_count INTEGER NOT NULL, review_session_count INTEGER NOT NULL,
                excluded_review_session_count INTEGER NOT NULL,
                unattributed_session_count INTEGER NOT NULL, source_count INTEGER NOT NULL,
                opportunity_id TEXT, session_id TEXT
            ) WITHOUT ROWID;
        """)
        connection.execute("INSERT INTO parallel_lens_passes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           ("worker-5", "correctness_safety", "2026-07-31", "d" * 64,
                            "yield", 1, "daily", 0, "2026-Q3", 1, 1, 1, 0, 0, 0, 1,
                            autonomous["opportunity_id"], "session-5"))
        connection.commit()
        connection.close()
        scheduler.chmod(0o600)
        autonomous = json.loads(run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-5", "--state", "discovery", "--autonomous",
            "--readiness-json", json.dumps(readiness), "--discovery-json", json.dumps(discovery),
            env={**isolated_env(), "HOME": str(readiness_home)},
        ).stdout)
        self.assertEqual((autonomous["priority"], autonomous["state"]), ("P1", "discovery"))
        self.assertEqual(autonomous["authorization"], "autonomous")
        self.assertEqual(json.loads(autonomous["readiness"]), readiness)
        self.assertEqual(json.loads(autonomous["discovery_report"]), discovery)
        autonomous = json.loads(run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-5", "--state", "implementing",
            "--cycle-id", "cycle-5", "--path", "autonomous.txt",
        ).stdout)
        self.assertEqual((autonomous["priority"], autonomous["state"]), ("P1", "implementing"))
        recovered = json.loads(run(
            self.repo, "improvement-recover", "--state-root", str(state),
            "--worker-id", "worker-5", "--action", "success",
        ).stdout)
        self.assertEqual((recovered["state"], recovered["recovery_attempts"]), ("implementing", 0))
        run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-5", "--state", "abandoned")
        run(self.repo, "improvement-forget", "--state-root", str(state),
            "--worker-id", "worker-5", "--confirm", "worker-5")
        replacement = json.loads(run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-5", "--session-id", "session-5b",
            "--summary", "Reject stale evidence after worker reuse", "--priority", "P1",
        ).stdout)
        connection = sqlite3.connect(scheduler)
        connection.execute(
            "update parallel_lens_passes set opportunity_id=? where worker_id='worker-5'",
            (replacement["opportunity_id"],),
        )
        connection.commit()
        connection.close()
        stale = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-5", "--state", "discovery", "--autonomous",
            "--readiness-json", json.dumps({**readiness, "session_id": "session-5b",
                                              "opportunity_id": replacement["opportunity_id"]}),
            "--discovery-json", json.dumps(discovery),
            env={**isolated_env(), "HOME": str(readiness_home)}, ok=False,
        )
        self.assertIn("evidence does not match the worker", stale.stderr)
        critical_claim = json.loads(run(self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-6", "--session-id", "session-6",
            "--summary", "Escalate a critical autonomous finding", "--priority", "P0").stdout)
        critical_readiness = {**readiness, "worker_id": "worker-6", "session_id": "session-6",
                              "opportunity_id": critical_claim["opportunity_id"],
                              "risk": "critical", "evidence_digest": "e" * 64}
        critical_discovery = {**discovery, "evidence_digest": "e" * 64}
        connection = sqlite3.connect(scheduler)
        connection.execute("INSERT INTO parallel_lens_passes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           ("worker-6", "correctness_safety", "2026-07-31", "e" * 64,
                            "yield", 1, "daily", 0, "2026-Q3", 1, 1, 1, 0, 0, 0, 1,
                            critical_readiness["opportunity_id"], "session-6"))
        connection.commit()
        connection.close()
        critical = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-6", "--state", "discovery", ok=False,
        )
        self.assertIn("autonomous readiness or operator confirmation", critical.stderr)
        critical = json.loads(run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-6", "--state", "discovery", "--autonomous",
            "--readiness-json", json.dumps(critical_readiness),
            "--discovery-json", json.dumps(critical_discovery),
            env={**isolated_env(), "HOME": str(readiness_home)},
        ).stdout)
        self.assertEqual((critical["priority"], critical["state"]), ("P0", "discovery"))
        self.assertEqual(critical["authorization"], "autonomous")
        repeated = run(
            self.repo, "improvement-promote", "--state-root", str(state),
            "--worker-id", "worker-4", "--confirm", "worker-4", ok=False,
        )
        self.assertIn("only a claimed P2/P3", repeated.stderr)
        ledger = state / "reviews/ledger.sqlite3"
        self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)

    def test_batch_commands_reject_invalid_or_unconfirmed_identity(self):
        invalid = run(
            self.repo, "batch-create", "--batch-id", "../main",
            "--github-account", "owner", "--github-repository", "owner/repo", ok=False,
        )
        self.assertIn("invalid batch ID", invalid.stderr)
        missing = run(
            self.repo, "batch-publish", "--batch-id", "batch-1", "--confirm", "batch-2", ok=False,
        )
        self.assertIn("batch confirmation does not match", missing.stderr)

    def interrupting_git(self, sandbox, phase, lock, calls=None):
        """Route Git through a wrapper that can kill its CLI around one batch ref write."""
        wrapper_dir = sandbox / "git-wrapper"
        wrapper_dir.mkdir()
        wrapper = wrapper_dir / "git"
        real_git = shutil.which("git")
        wrapper.write_text(f"""#!{sys.executable}
import os, signal, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
target = Path({str(phase)!r})
# A remote fault for one named ref ("fetch-fault:REF", or "origin-down:REF" when listing fails too).
fault = target.read_text() if target.is_file() else ""
mode, _, named = fault.partition(":")
if named and any(arg in (named, "refs/heads/" + named) for arg in args[1:]) and (
        args[:2] == ["fetch", "origin"] and mode in ("fetch-fault", "origin-down")
        or args[0] == "ls-remote" and mode == "origin-down"):
    sys.stderr.write("fatal: unable to access: simulated remote fault\\n")
    sys.exit(128)
if args[:3] == ["merge", "--no-ff", "--no-edit"]:
    with open({str(sandbox / "trial-heads")!r}, "a") as handle:
        handle.write(args[3] + "\\n")
    if fault == "conflict":
        args = args[:3] + [os.environ["CLAIM_CLASH"]]
if args[:3] == ["merge", "--ff-only", "--no-overwrite-ignore"]:
    if {calls is not None!r}:
        with open({str(calls)!r}, "a") as handle:
            handle.write("writer\\n")
    if target.is_file():
        state = target.read_text()
        custody = os.getppid()
        cli = int(subprocess.check_output(["ps", "-o", "ppid=", "-p", str(custody)]))
        if state == "failure":
            sys.exit(97)
        if state == "after":
            subprocess.run([{real_git!r}, *args], check=True)
        if state == "during":
            if Path("/proc/self/fd").is_dir():
                for entry in Path("/proc/self/fd").iterdir():
                    try:
                        assert {lock!r} not in os.readlink(entry)
                    except FileNotFoundError:
                        pass
            os.kill(cli, signal.SIGKILL)
            for _ in range(250):
                if target.with_suffix(".release").exists():
                    subprocess.run([{real_git!r}, *args], check=True)
                    sys.exit(0)
                __import__("time").sleep(.02)
            sys.exit(98)
        os.kill(cli, signal.SIGKILL)
        sys.exit(97)
os.execv({real_git!r}, [{real_git!r}, *args])
""")
        wrapper.chmod(0o700)

    def batch_claim_fixture(self, *names):
        """Disposable origin, completed draft deliveries and the in-process claim driver."""
        sandbox = Path(self.temp.name)
        bare = sandbox / "origin.git"
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        subprocess.run(["git", "branch", "-M", "main"], cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "main"], cwd=self.repo, check=True, capture_output=True)
        records = self.repo / ".git/dbsctr/cycles"
        records.mkdir(parents=True)
        fixture = SimpleNamespace(
            sandbox=sandbox, bare=bare, records=records, heads={}, gates=0,
            phase=sandbox / "kill-phase", calls=sandbox / "writer-calls",
            claims=records.parent / "batches/claims",
            env={**isolated_env(), "HOME": str(sandbox / "home")},
            plan=[{"check_id": "linux/test", "definition_digest": "1" * 64, "producer": "dagger-local"},
                  {"check_id": "code-scanning", "definition_digest": "2" * 64, "producer": "code-scanning"}],
            policy={"landing": "local-ref-only", "publication": "operator-confirmed"})
        for name in names:
            self.batch_claim_delivery(fixture, name)
        self.interrupting_git(sandbox, fixture.phase, "/locks/batch-", calls=fixture.calls)
        fixture.env["PATH"] = str(sandbox / "git-wrapper") + os.pathsep + fixture.env["PATH"]
        driver = sandbox / "claim-driver"
        driver.write_text(BATCH_CLAIM_DRIVER)
        fixture.driver = driver
        return fixture

    def batch_claim_delivery(self, fixture, name, record=True, file=None, content=None):
        """Push one more source branch; its cycle record is what makes it a completed delivery."""
        branch = f"dbsctr/test/{name}"
        subprocess.run(["git", "switch", "-c", branch, "main"], cwd=self.repo, check=True, capture_output=True)
        (self.repo / (file or f"source-{name}.txt")).write_text(content or f"source {name}\n")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", f"source {name}"], cwd=self.repo, check=True, capture_output=True)
        fixture.heads[name] = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                                             check=True, capture_output=True).stdout.strip()
        subprocess.run(["git", "push", "origin", branch], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "switch", "main"], cwd=self.repo, check=True, capture_output=True)
        if record:
            self.batch_claim_record(fixture, name)
        return f"refs/heads/{branch}"

    def batch_claim_record(self, fixture, name, head=None, delivery=None):
        (fixture.records / f"{name}.json").write_text(json.dumps({
            "state": "completed", "delivery_intent": "draft_pr",
            "delivery": {"branch": f"dbsctr/test/{delivery or name}",
                         "published_feature_head": head or fixture.heads[delivery or name]},
        }))

    def batch_claim_advance(self, fixture, name):
        """Push a new head to an existing source, as its own task would after a repair."""
        branch = f"dbsctr/test/{name}"
        subprocess.run(["git", "switch", branch], cwd=self.repo, check=True, capture_output=True)
        (self.repo / f"source-{name}.txt").write_text(f"source {name} advanced\n")
        subprocess.run(["git", "commit", "-am", f"advance {name}"], cwd=self.repo, check=True, capture_output=True)
        fixture.heads[name] = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                                             check=True, capture_output=True).stdout.strip()
        subprocess.run(["git", "push", "origin", branch], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "switch", "main"], cwd=self.repo, check=True, capture_output=True)
        # The refreshed draft is a new completed delivery; the old head inherits nothing.
        self.batch_claim_record(fixture, name)

    def batch_claim(self, fixture, spec, ok=True, phase=None):
        """Run one fixture operation in its own process, as every restart would."""
        fixture.gates += 1
        path = fixture.sandbox / f"claim-spec-{fixture.gates}.json"
        path.write_text(json.dumps({"gate_log": str(fixture.sandbox / f"gate-{fixture.gates}.log"), **spec}))
        if phase is not None:
            fixture.phase.write_text(phase)
        try:
            result = run(self.repo, str(SCRIPT), str(path), script=fixture.driver, ok=ok, env=fixture.env)
        finally:
            fixture.phase.unlink(missing_ok=True)
        return json.loads(result.stdout) if ok else result

    def batch_claim_spawn(self, fixture, spec):
        """Start one fixture operation without waiting, for a race against a held lock."""
        fixture.gates += 1
        path = fixture.sandbox / f"claim-spec-{fixture.gates}.json"
        path.write_text(json.dumps({"gate_log": str(fixture.sandbox / f"gate-{fixture.gates}.log"), **spec}))
        return subprocess.Popen([sys.executable, str(fixture.driver), str(SCRIPT), str(path)], cwd=self.repo,
                                env=fixture.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def batch_claim_counts(self, fixture):
        """Independent counts of evidence-gate calls and real ref-writer invocations."""
        lines = lambda path: len(path.read_text().splitlines()) if path.exists() else 0
        return (sum(lines(path) for path in fixture.sandbox.glob("gate-*.log")), lines(fixture.calls))

    def batch_claim_tools(self, fixture):
        """Per-batch readers and drivers shared by the frozen batch claim cases."""
        batches = {}

        def create(batch):
            batches[batch] = json.loads(run(self.repo, "batch-create", "--batch-id", batch, "--github-account",
                                            "owner", "--github-repository", "owner/repo", env=fixture.env).stdout)
            return batches[batch]

        def file(batch, suffix=""):
            return fixture.records.parent / "batches" / f"{batch}{suffix}"

        def selection(*members):
            """Exact ref/head members: a source name, or its (name, head) when the head differs."""
            return [{"ref": f"refs/heads/dbsctr/test/{member if isinstance(member, str) else member[0]}",
                     "head": fixture.heads[member] if isinstance(member, str) else member[1]}
                    for member in members]

        def git(batch, *args):
            return subprocess.check_output(["git", *args], cwd=batches[batch]["worktree"], text=True).strip()

        def sealed(batch):
            """Wait for the custodian to publish its drain seal after the CLI was lost."""
            path = file(batch, ".drained")
            deadline = time.time() + 15
            while not path.is_file() and time.time() < deadline:
                time.sleep(0.02)
            return path

        def keep(path, payload):
            """Rewrite one record exactly as it was, with its owner-only mode."""
            path.write_bytes(payload)
            path.chmod(0o600)

        def arguments(operation, batch, **spec):
            return {"op": operation, "batch_id": batch, "policy": fixture.policy, "plan": fixture.plan, **spec}

        def freeze(batch, members, ok=True, **spec):
            return self.batch_claim(fixture, arguments("freeze", batch, members=members, **spec), ok=ok)

        def land(batch, gate, ok=True, phase=None, **spec):
            return self.batch_claim(fixture, arguments("land", batch, gate=gate, **spec), ok=ok, phase=phase)

        def spawn(batch, gate, phase=None, **spec):
            fixture.phase.unlink(missing_ok=True)
            if phase is not None:
                fixture.phase.write_text(phase)
            return self.batch_claim_spawn(fixture, arguments("land", batch, gate=gate, **spec))

        def records(batch, kind):
            return sorted((json.loads(path.read_text())
                           for path in (fixture.claims / batch / kind).glob("*.json")),
                          key=lambda item: (item.get("position"), item.get("outcome")))

        def requests():
            logs = sorted(fixture.sandbox.glob("gate-*.log"), key=lambda path: int(path.stem.split("-")[-1]))
            return [json.loads(line) for path in logs for line in path.read_text().splitlines()]

        def pair(batch, frozen, position=0):
            key = f"{frozen['claim_digest']}/{position}"
            return fixture.claims / batch / "candidates" / f"{key}.json", f"refs/dbsctr/batch-candidates/{key}"

        @contextlib.contextmanager
        def observing(batch, gate):
            """Pause the producer after it receives the request; always release the batch lock."""
            release = fixture.sandbox / "gate-release"
            release.unlink(missing_ok=True)
            process = spawn(batch, gate, gate_release=str(release))
            log = fixture.sandbox / f"gate-{fixture.gates}.log"
            try:
                deadline = time.monotonic() + 15
                while not log.exists() or not log.read_text().endswith("\n"):
                    self.assertIsNone(process.poll(), "caller exited before observation")
                    self.assertLess(time.monotonic(), deadline, "producer never received a request")
                    time.sleep(0.02)
                yield process
            finally:
                release.touch()
                process.wait(timeout=15)

        return SimpleNamespace(
            create=create, file=file, selection=selection, git=git, sealed=sealed, keep=keep, freeze=freeze,
            land=land, spawn=spawn, requests=requests, pair=pair, observing=observing,
            trials=lambda: (fixture.sandbox / "trial-heads").read_text().splitlines(),
            view=lambda: self.batch_claim(fixture, {"op": "view"})["ready"],
            status=lambda batch: self.batch_claim(fixture, {"op": "status", "batch_id": batch}),
            record=lambda batch: json.loads(file(batch, ".json").read_text()),
            records=records,
            # Reflog order is newest first; the cases read landings chronologically.
            moves=lambda batch: [
                line for line in git(batch, "reflog", "--format=%gs", batches[batch]["branch"]).splitlines()
                if "Fast-forward" in line][::-1],
            # Loose storage of one object or retention ref inside the disposable repository.
            obj=lambda oid: self.repo / ".git/objects" / oid[:2] / oid[2:],
            loose=lambda ref: self.repo / ".git" / ref,
            witness=lambda batch, frozen, position=0: (
                fixture.claims / batch / "selections" / f"{frozen['claim_digest']}/{position}.json"),
            custody=lambda batch: (
                file(batch, ".json").read_bytes(),
                sorted((str(path.relative_to(fixture.claims)), path.read_bytes())
                       for path in fixture.claims.rglob("*.json")),
                git(batch, "show-ref"), self.batch_claim_counts(fixture)),
            markers=lambda: sorted(
                (path.name, path.read_bytes()) for path in (fixture.claims / "markers").glob("*.json")),
        )

    def test_batch_local_recovery_after_killed_cli(self):
        bare = Path(self.temp.name) / "origin.git"
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        subprocess.run(["git", "branch", "-M", "main"], cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "main"], cwd=self.repo,
                       check=True, capture_output=True)
        records = self.repo / ".git/dbsctr/cycles"
        records.mkdir(parents=True)
        for number in (1, 2):
            branch = f"dbsctr/test/cycle-{number}"
            subprocess.run(["git", "switch", "-c", branch, "main"], cwd=self.repo,
                           check=True, capture_output=True)
            (self.repo / f"source-{number}.txt").write_text(f"source {number}\n")
            subprocess.run(["git", "add", f"source-{number}.txt"], cwd=self.repo, check=True)
            subprocess.run(["git", "commit", "-m", f"source {number}"], cwd=self.repo,
                           check=True, capture_output=True)
            sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                                 check=True, capture_output=True).stdout.strip()
            subprocess.run(["git", "push", "origin", branch], cwd=self.repo,
                           check=True, capture_output=True)
            (records / f"cycle-{number}.json").write_text(json.dumps({
                "state": "completed", "delivery_intent": "draft_pr",
                "delivery": {"branch": branch, "published_feature_head": sha},
            }))
        subprocess.run(["git", "switch", "main"], cwd=self.repo, check=True, capture_output=True)
        env = {**isolated_env(), "HOME": str(Path(self.temp.name) / "home")}
        sandbox = Path(self.temp.name)
        phase = sandbox / "kill-phase"
        self.interrupting_git(sandbox, phase, "/batch-crash.lock")
        env["PATH"] = str(sandbox / "git-wrapper") + os.pathsep + env["PATH"]
        a, b = "dbsctr/test/cycle-1", "dbsctr/test/cycle-2"
        cmd = ("batch-integrate", "--batch-id", "crash")
        ordered = ("--source", a, "--source", b)
        real_git = shutil.which("git")
        value = json.loads(run(self.repo, "batch-create", "--batch-id", "crash",
                               "--github-account", "owner", "--github-repository", "owner/repo",
                               env=env).stdout)
        tree = Path(value["worktree"])
        marker = records.parent / "batches/crash.json"
        pending = marker.with_suffix(".pending")
        drainage = marker.with_suffix(".drained")
        old = marker.read_bytes()
        def read_git(*args, cwd=tree):
            return subprocess.check_output([real_git, *args], cwd=cwd, text=True).strip()
        original_a = read_git("rev-parse", a)
        preview = json.loads(run(self.repo, *cmd, *ordered, "--preview", env=env).stdout)
        apply = (*cmd, *ordered, "--expected-preview-digest", preview["preview_digest"])
        recover = (*cmd, "--recover-local")
        def interrupt(which):
            phase.write_text(which)
            killed = run(self.repo, *apply, env=env, ok=False)
            phase.unlink()
            self.assertEqual(killed.returncode, -9)
            self.assertEqual(marker.read_bytes(), old)
            return pending.read_bytes()
        def recovers_as(status):
            result = json.loads(run(self.repo, *recover, env=env).stdout)
            self.assertEqual(result["recovery"], status)
        before = read_git("reflog", "--format=%H")
        phase.write_text("failure")
        self.assertIn("ref writer failed", run(self.repo, *apply, env=env, ok=False).stderr)
        phase.unlink()
        proof = drainage.read_bytes()
        drainage.unlink()
        self.assertIn("drainage is unconfirmed", run(self.repo, *recover, env=env, ok=False).stderr)
        self.assertTrue(pending.is_file())
        self.assertEqual(marker.read_bytes(), old)
        drainage.write_bytes(b"0" * 64 + b"\n")
        drainage.chmod(0o600)
        self.assertIn("drainage is unconfirmed", run(self.repo, *recover, env=env, ok=False).stderr)
        drainage.write_bytes(proof)
        recovers_as("not_applied")
        interrupt("before")
        self.assertIn("recovery required", run(self.repo, *apply, env=env, ok=False).stderr)
        recovers_as("not_applied")
        self.assertEqual(before, read_git("reflog", "--format=%H"))
        self.assertEqual(marker.read_bytes(), old)
        self.assertFalse(pending.exists())
        sealed = interrupt("after")
        new_head = read_git("rev-parse", "HEAD")
        self.assertNotEqual(value["base"], new_head)
        after = read_git("reflog", "--format=%H")
        tampered = json.loads(sealed)
        tampered["body"]["new"]["base"] = new_head
        pending.write_text(json.dumps(tampered))
        self.assertIn("intent identity", run(self.repo, *recover, env=env, ok=False).stderr)
        self.assertEqual(marker.read_bytes(), old)
        pending.unlink()
        self.assertIn("not the recorded", run(self.repo, *recover, env=env, ok=False).stderr)
        pending.write_bytes(sealed)
        pending.chmod(0o600)
        partial = json.loads(sealed)["body"]["new"]["sources"][0]["merge"]
        read_git("reset", "--hard", partial)
        partial_log = read_git("reflog", "--format=%H")
        self.assertIn("unexplained", run(self.repo, *recover, env=env, ok=False).stderr)
        self.assertEqual(read_git("reflog", "--format=%H"), partial_log)
        self.assertEqual(marker.read_bytes(), old)
        self.assertEqual(pending.read_bytes(), sealed)
        read_git("reset", "--hard", new_head)
        after = read_git("reflog", "--format=%H")
        proof = drainage.read_bytes()
        recovers_as("reconciled")
        published = marker.read_bytes()
        self.assertEqual(json.loads(published)["sources"][-1]["merge"], new_head)
        stamp = marker.stat().st_ino, marker.stat().st_mtime_ns
        # Simulate the exact leftover intent if publication happened before cleanup.
        pending.write_bytes(sealed)
        pending.chmod(0o600)
        drainage.write_bytes(proof)
        drainage.chmod(0o600)
        recovers_as("already_committed")
        recovers_as("no_pending")
        self.assertEqual((marker.stat().st_ino, marker.stat().st_mtime_ns), stamp)
        self.assertEqual(marker.read_bytes(), published)
        self.assertEqual(read_git("reflog", "--format=%H"), after)
        self.assertEqual(read_git("rev-parse", a), original_a)
        self.assertIn("preview input drifted", run(self.repo, *apply, env=env, ok=False).stderr)

        # Recreate only disposable fixture state for the deferred writer race.
        read_git("reset", "--hard", value["base"])
        marker.write_bytes(old)
        interrupt("during")
        lock = records.parent / "locks/batch-crash.lock"
        with lock.open("rb") as held:
            with self.assertRaises(BlockingIOError):
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        process = subprocess.Popen([sys.executable, str(SCRIPT), *recover], cwd=self.repo,
                                   env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                process.communicate(timeout=.35)
            self.assertTrue(pending.is_file())
            self.assertEqual(marker.read_bytes(), old)
        finally:
            phase.with_suffix(".release").touch()
            out, err = process.communicate(timeout=7)
        self.assertEqual(process.returncode, 0, err)
        self.assertEqual(json.loads(out)["recovery"], "reconciled")
        final = json.loads(marker.read_bytes())
        self.assertEqual(read_git("rev-parse", "HEAD"), final["sources"][-1]["merge"])
        self.assertFalse(pending.exists())
        recovers_as("no_pending")

    def test_batch_claim_polls_one_exact_merge_across_restart_and_pruning(self):
        fixture = self.batch_claim_fixture("a", "b")
        tools = self.batch_claim_tools(fixture)
        tools.create("poll")
        frozen = tools.freeze("poll", tools.selection("a", "b"))
        origin, a, b = frozen["initial_tip"], fixture.heads["a"], fixture.heads["b"]
        self.assertEqual(tools.trials(), [a, b])  # Whole-list admission, before member trials.
        before, markers = tools.record("poll"), tools.markers()
        pending = {"0": {"echo": True, "check": {"linux/test": {"conclusion": "pending"}}}}
        fixture.env["GIT_COMMITTER_DATE"] = "2001-01-01T00:00:00Z"
        self.assertEqual(tools.land("poll", pending)["status"], "waiting")
        request, = tools.requests()
        x = request["tested_oid"]
        fixture.env["GIT_COMMITTER_DATE"] = "2002-01-01T00:00:00Z"
        self.assertEqual(tools.land("poll", pending)["status"], "waiting")
        self.assertEqual(tools.requests(), [request, request])

        record, pin = tools.pair("poll", frozen)
        stored = json.loads(record.read_text())
        tree = tools.git("poll", "rev-parse", x + "^{tree}")
        self.assertEqual(set(request), {"claim_digest", "generation", "position", "landing_ref", "base",
                                        "head", "tested_oid", "tested_parents", "plan_digest"})
        self.assertEqual({key: item for key, item in stored.items() if key != "member_preview_digest"},
                         {"schema_version": 1, **request, "tested_tree": tree})
        self.assertNotEqual(stored["member_preview_digest"], frozen["preview_digest"])
        self.assertEqual((record.stat().st_mode & 0o777, record.stat().st_nlink), (0o600, 1))
        self.assertEqual(tools.git("poll", "rev-parse", pin), x)
        self.assertFalse(tools.pair("poll", frozen, 1)[0].exists())
        self.assertEqual(tools.git("poll", "for-each-ref", "--format=%(refname)", "refs/dbsctr/batch-candidates"), pin)

        # Drop incidental reflog reachability only in this idle fixture.
        tools.git("poll", "reflog", "expire", "--expire=now", "--all")
        tools.git("poll", "prune", "--expire=now")
        self.assertEqual(tools.git("poll", "cat-file", "-t", x), "commit")
        y = tools.git("poll", "commit-tree", tree, "-p", origin, "-p", a, "-m", "different merge")
        self.assertNotEqual(y, x)
        for oid in (x, y):
            self.assertEqual(tools.git("poll", "show", "-s", "--format=%T %P", oid).split(), [tree, origin, a])
        self.assertEqual(tools.land("poll", {"0": {"echo": True, "binding": {"tested_oid": y}}})["status"],
                         "waiting")
        self.assertEqual(tools.requests(), [request] * 3)
        self.assertEqual((tools.record("poll"), tools.markers(), tools.trials()), (before, markers, [a, b, a]))
        self.assertEqual((tools.records("poll", "qualifications"), tools.records("poll", "authorizations"),
                          tools.file("poll", ".pending").exists(), tools.moves("poll")), ([], [], False, []))

        # A late success names the first request, even when the writer's reply is lost.
        self.batch_claim_delivery(fixture, "c")
        exact = {"0": {"echo": True, "binding": request}}
        self.assertEqual(tools.land("poll", exact, ok=False, phase="after").returncode, -9)
        self.assertEqual(tools.land("poll", None)["recovery"], "reconciled")
        self.assertEqual(tools.land("poll", None)["status"], "unavailable")
        self.assertEqual(tools.requests(), [request] * 4)
        self.assertEqual(self.batch_claim_counts(fixture), (4, 1))
        self.assertEqual(tools.moves("poll"), [f"merge {x}: Fast-forward"])
        self.assertEqual(tools.records("poll", "authorizations")[0]["member_preview_digest"],
                         stored["member_preview_digest"])
        self.assertEqual(tools.view(), tools.selection("c"))
        self.assertEqual(tools.land("poll", {"1": {"echo": True}})["claim"], "closed")
        self.assertEqual(tools.requests()[-1]["tested_parents"], [x, b])
        self.assertEqual(tools.trials(), [a, b, a, b])
        again = tools.freeze("poll", tools.selection("c"))
        self.assertEqual(tools.land("poll", {"0": {"echo": True}})["claim"], "closed")
        self.assertEqual(tools.requests()[-1]["claim_digest"], again["claim_digest"])
        self.assertNotEqual(tools.pair("poll", again), (record, pin))
        self.assertEqual((json.loads(record.read_text()), tools.git("poll", "rev-parse", pin)), (stored, x))
        self.assertNotIn("refs/dbsctr/", subprocess.check_output(["git", "show-ref"], cwd=fixture.bare, text=True))

    def test_batch_claim_retention_interruption_and_competing_pollers(self):
        fixture = self.batch_claim_fixture("a", "b")
        tools = self.batch_claim_tools(fixture)
        success = {"0": {"echo": True}}
        tools.create("partial")
        before = tools.file("partial", ".json").read_bytes()
        frozen = tools.freeze("partial", tools.selection("a"))
        record, pin = tools.pair("partial", frozen)
        killed = tools.land("partial", success, ok=False, crash_after=[["batch_claim_store", 2]])
        self.assertEqual(killed.returncode, -9)
        self.assertTrue(record.is_file())
        self.assertNotIn(pin, tools.git("partial", "show-ref"))
        held = tools.custody("partial")
        self.assertIn("candidate", tools.land("partial", success, ok=False).stderr)
        self.assertEqual(tools.custody("partial"), held)
        self.assertEqual(self.batch_claim_counts(fixture), (0, 0))
        # A selected generation cannot be unwound as an interrupted, unexposed freeze.
        tools.keep(tools.file("partial", ".json"), before)
        stale = tools.custody("partial")
        self.assertIn("candidate", tools.freeze("partial", tools.selection("a"), ok=False).stderr)
        self.assertEqual(tools.custody("partial"), stale)
        tools.keep(tools.file("partial", ".json"), held[0])

        tools.create("race")
        frozen = tools.freeze("race", tools.selection("b"))
        record, pin = tools.pair("race", frozen)
        killed = tools.land("race", success, ok=False, crash_after=[["batch_claim_candidate", 1]])
        self.assertEqual(killed.returncode, -9)
        x = json.loads(record.read_text())["tested_oid"]
        self.assertEqual(tools.git("race", "rev-parse", pin), x)
        self.assertEqual(self.batch_claim_counts(fixture), (0, 0))
        killed = tools.land("race", success, ok=False, interrupt_gate=True)
        self.assertEqual(killed.returncode, -9)
        self.assertEqual((tools.records("race", "qualifications"), tools.records("race", "authorizations"),
                          tools.moves("race")), ([], [], []))

        with tools.observing("race", {"0": None}) as first:
            second = tools.spawn("race", success)
            with self.assertRaises(subprocess.TimeoutExpired):
                second.communicate(timeout=0.35)
        self.assertEqual(json.loads(first.communicate()[0])["status"], "unavailable")
        self.assertEqual(json.loads(second.communicate(timeout=15)[0])["tip"], x)
        self.assertEqual([request["tested_oid"] for request in tools.requests()], [x, x, x])
        self.assertEqual(tools.trials(), [fixture.heads[k] for k in ("a", "a", "b", "b")])
        self.assertEqual((self.batch_claim_counts(fixture), tools.moves("race")), ((3, 1), [f"merge {x}: Fast-forward"]))

    def test_batch_claim_interrupted_qualification_cannot_rebind_or_authorize(self):
        fixture = self.batch_claim_fixture("a")
        tools = self.batch_claim_tools(fixture)
        tools.create("qualified")
        frozen = tools.freeze("qualified", tools.selection("a"))
        record, pin = tools.pair("qualified", frozen)
        success = {"0": {"echo": True}}
        killed = tools.land("qualified", success, ok=False, crash_after=[["batch_claim_store", 3]])
        self.assertEqual(killed.returncode, -9)
        original = record.read_bytes()
        candidate = json.loads(original)
        x = candidate["tested_oid"]
        self.assertEqual(tools.records("qualified", "qualifications")[0]["tested_oid"], x)
        record.unlink()
        tools.git("qualified", "update-ref", "-d", pin)
        self.assertIn("candidate", tools.land("qualified", success, ok=False).stderr)
        y = tools.git("qualified", "commit-tree", candidate["tested_tree"], "-p", frozen["initial_tip"],
                      "-p", fixture.heads["a"], "-m", "other merge")
        tools.keep(record, json.dumps({**candidate, "tested_oid": y}).encode())
        tools.git("qualified", "update-ref", pin, y)
        self.assertIn("candidate", tools.land("qualified", success, ok=False).stderr)
        tools.keep(record, original)
        tools.git("qualified", "update-ref", pin, x)
        self.assertEqual(tools.land("qualified", {})["status"], "unavailable")
        self.assertEqual((tools.records("qualified", "authorizations"), tools.moves("qualified")), ([], []))
        self.assertEqual(tools.land("qualified", success)["tip"], x)
        self.assertEqual((tools.trials(), self.batch_claim_counts(fixture)), ([fixture.heads["a"]] * 2, (3, 1)))

    def test_batch_claim_rejects_inconsistent_candidate_custody(self):
        fixture = self.batch_claim_fixture("a")
        tools = self.batch_claim_tools(fixture)
        success = {"0": {"echo": True}}
        tools.create("guard")
        frozen = tools.freeze("guard", tools.selection("a"))
        record, pin = tools.pair("guard", frozen)
        tip = frozen["initial_tip"]

        def refused():
            before = tools.custody("guard"), tools.trials()
            self.assertIn("candidate", tools.land("guard", success, ok=False).stderr)
            self.assertEqual((tools.custody("guard"), tools.trials()), before)

        # A dangling symbolic ref is not absent, even though for-each-ref omits it.
        tools.git("guard", "symbolic-ref", pin, "refs/heads/missing")
        refused()
        self.assertEqual(tools.git("guard", "symbolic-ref", pin), "refs/heads/missing")
        tools.git("guard", "symbolic-ref", "--delete", pin)
        self.assertEqual(tools.land("guard", {})["status"], "unavailable")
        original = record.read_bytes()
        candidate = json.loads(original)
        x = candidate["tested_oid"]
        record.parent.chmod(0o770)
        refused()
        record.parent.chmod(0o700)
        record.unlink()
        refused()
        tools.keep(record, original)
        record.chmod(0o640)
        refused()
        record.chmod(0o600)
        alias = fixture.sandbox / "alias"
        os.link(record, alias)
        refused()
        alias.unlink()
        for payload in (b"{", original.rstrip()[:-1] + b',"position":0}', b" " * (1024 * 1024 + 1)):
            tools.keep(record, payload)
            refused()
        for key, wrong in (("extra", 1), ("schema_version", 2), ("generation", 2), ("position", 1),
                           ("claim_digest", "a" * 64), ("landing_ref", "refs/heads/other"), ("head", tip),
                           ("tested_tree", tip), ("tested_oid", tip), ("base", x), ("plan_digest", "b" * 64),
                           ("tested_parents", [fixture.heads["a"], tip]), ("member_preview_digest", "c" * 64)):
            with self.subTest(field=key):
                tools.keep(record, json.dumps({**candidate, key: wrong}).encode())
                refused()
        tools.keep(record, original)
        tools.git("guard", "update-ref", "refs/heads/alias", x)
        tools.git("guard", "symbolic-ref", pin, "refs/heads/alias")
        refused()
        tools.git("guard", "update-ref", "--no-deref", pin, tip)
        refused()
        tools.git("guard", "update-ref", pin, x)
        tools.git("guard", "update-ref", "-d", "refs/heads/alias")

        # Even replacing both halves with an equivalent merge during a decisive reply cannot rebind it.
        y = tools.git("guard", "commit-tree", candidate["tested_tree"], "-p", tip,
                      "-p", fixture.heads["a"], "-m", "replacement")
        for rule in (success, {"0": {"echo": True, "check": {"linux/test": {"conclusion": "failure"}}}}):
            with tools.observing("guard", rule) as process:
                tools.keep(record, json.dumps({**candidate, "tested_oid": y}).encode())
                tools.git("guard", "update-ref", pin, y)
            self.assertIn("candidate", process.communicate()[1])
            self.assertEqual(process.returncode, 1)
            tools.keep(record, original)
            tools.git("guard", "update-ref", pin, x)

        # A competing intent appearing during observation must never be overwritten or replayed.
        pending = tools.file("guard", ".pending")
        with tools.observing("guard", success) as process:
            tools.keep(pending, b"unexplained")
        self.assertIn("custody", process.communicate()[1])
        self.assertEqual((process.returncode, pending.read_bytes()), (1, b"unexplained"))
        pending.unlink()

        # Remove the loose commit only in this disposable repository. Never regenerate it.
        (self.repo / ".git/objects" / x[:2] / x[2:]).unlink()
        self.assertIn("candidate", tools.land("guard", success, ok=False).stderr)
        self.assertEqual((record.read_bytes(), tools.trials()), (original, [fixture.heads["a"]] * 2))
        self.assertEqual((tools.records("guard", "qualifications"), tools.records("guard", "authorizations"),
                          tools.records("guard", "resolutions"), tools.moves("guard")), ([], [], [], []))
        self.assertEqual((self.batch_claim_counts(fixture), len(tools.markers())), ((4, 0), 1))

    def test_batch_claim_holds_replaced_or_mismatched_candidate_objects(self):
        fixture = self.batch_claim_fixture("a", "b", "c")
        tools = self.batch_claim_tools(fixture)
        waiting = {"0": {"echo": True, "check": {"linux/test": {"conclusion": "pending"}}}}
        success = {"0": {"echo": True}}
        heads = dict(zip("abc", (fixture.heads[name] for name in "abc")))

        # A Git replacement with the same parents but the base tree never lands under X's name.
        tools.create("replace")
        frozen = tools.freeze("replace", tools.selection("a"))
        origin = frozen["initial_tip"]
        self.assertEqual(tools.land("replace", waiting)["status"], "waiting")
        request, = tools.requests()
        x = request["tested_oid"]
        tools.git("replace", "replace", x, tools.git(
            "replace", "commit-tree", origin + "^{tree}", "-p", origin, "-p", heads["a"], "-m", "replaced"))
        before = tools.record("replace"), tools.markers(), tools.moves("replace")
        for gate in ({"0": {"echo": True, "binding": request}}, success):
            self.assertIn("candidate", tools.land("replace", gate, ok=False).stderr)
            self.assertEqual((tools.record("replace"), tools.markers(), tools.moves("replace")), before)
        self.assertEqual(len(tools.requests()), 1)
        tools.git("replace", "replace", "-d", x)
        self.assertEqual(tools.land("replace", success)["tip"], x)
        self.assertEqual(tools.moves("replace"), [f"merge {x}: Fast-forward"])

        # The object's name is not its identity: Y's bytes under X's name hold before any request.
        tools.create("payload")
        frozen = tools.freeze("payload", tools.selection("b"))
        record, _pin = tools.pair("payload", frozen)
        self.assertEqual(tools.land("payload", waiting)["status"], "waiting")
        x = json.loads(record.read_bytes())["tested_oid"]
        y = tools.git("payload", "commit-tree", x + "^{tree}", "-p", frozen["initial_tip"], "-p", heads["b"],
                      "-m", "equivalent")
        tools.obj(x).chmod(0o600)
        tools.obj(x).write_bytes(tools.obj(y).read_bytes())
        before = tools.custody("payload")
        self.assertIn("candidate", tools.land("payload", success, ok=False).stderr)
        self.assertEqual(tools.custody("payload"), before)
        self.assertEqual(len(tools.requests()), 3)

        # The same substitution after a lost writer reply holds the sealed intent for investigation.
        tools.create("sealed")
        frozen = tools.freeze("sealed", tools.selection("c"))
        self.assertEqual(tools.land("sealed", success, ok=False, phase="after").returncode, -9)
        x = tools.requests()[-1]["tested_oid"]
        y = tools.git("sealed", "commit-tree", x + "^{tree}", "-p", frozen["initial_tip"], "-p", heads["c"],
                      "-m", "equivalent")
        tools.obj(x).chmod(0o600)
        tools.obj(x).write_bytes(tools.obj(y).read_bytes())
        held = tools.custody("sealed"), tools.file("sealed", ".pending").read_bytes()
        self.assertIn("candidate", tools.land("sealed", None, ok=False).stderr)
        self.assertEqual((tools.custody("sealed"), tools.file("sealed", ".pending").read_bytes()), held)
        self.assertEqual(len(tools.markers()), 2)

    def test_batch_claim_never_rebuilds_over_prior_selection(self):
        fixture = self.batch_claim_fixture("a", "b", "c")
        tools = self.batch_claim_tools(fixture)
        success = {"0": {"echo": True}}
        heads = dict(zip("abc", (fixture.heads[name] for name in "abc")))

        # A settled authorization still names the object that was selected at this position.
        tools.create("settled")
        frozen = tools.freeze("settled", tools.selection("a"))
        record, pin = tools.pair("settled", frozen)
        self.assertEqual(tools.land("settled", success, ok=False, crash_after=[["batch_claim_store", 4]]).returncode, -9)
        self.assertEqual(tools.land("settled", None)["recovery"], "not_issued")
        x = json.loads(record.read_bytes())["tested_oid"]
        issued, = tools.records("settled", "authorizations")
        self.assertEqual(issued["candidate"], x)
        tools.git("settled", "update-ref", "-d", pin)
        record.unlink()
        (fixture.claims / "settled/qualifications" / (issued["qualification_digest"] + ".json")).unlink()
        fixture.env["GIT_COMMITTER_DATE"] = "2002-01-01T00:00:00Z"
        before = tools.custody("settled"), tools.trials()
        self.assertIn("candidate", tools.land("settled", success, ok=False).stderr)
        self.assertEqual((tools.custody("settled"), tools.trials()), before)
        self.assertEqual([item["candidate"] for item in tools.records("settled", "authorizations")], [x])

        # A pair lost after an interrupted observation is not rebuilt while its directory survives.
        tools.create("lost")
        frozen = tools.freeze("lost", tools.selection("b"))
        record, pin = tools.pair("lost", frozen)
        self.assertEqual(tools.land("lost", success, ok=False, interrupt_gate=True).returncode, -9)
        tools.git("lost", "update-ref", "-d", pin)
        record.unlink()
        self.assertTrue(record.parent.is_dir())
        fixture.env["GIT_COMMITTER_DATE"] = "2002-01-02T00:00:00Z"
        self.assertIn("candidate", tools.land("lost", success, ok=False).stderr)
        self.assertEqual((tools.trials(), len(tools.requests())),
                         ([heads["a"], heads["a"], heads["b"], heads["b"]], 2))

        # A qualifications directory that cannot be listed is never treated as empty.
        tools.create("hidden")
        frozen = tools.freeze("hidden", tools.selection("c"))
        record, pin = tools.pair("hidden", frozen)
        self.assertEqual(tools.land("hidden", success, ok=False, crash_after=[["batch_claim_store", 3]]).returncode, -9)
        data = json.loads(record.read_bytes())
        y = tools.git("hidden", "commit-tree", data["tested_tree"], "-p", frozen["initial_tip"], "-p", heads["c"],
                      "-m", "equivalent")
        tools.keep(record, json.dumps({**data, "tested_oid": y}).encode())
        tools.git("hidden", "update-ref", pin, y)
        self.assertIn("does not match", tools.land("hidden", success, ok=False).stderr)
        (fixture.claims / "hidden/qualifications").chmod(0o100)
        try:
            before = tools.custody("hidden"), tools.trials()
            self.assertIn("qualification", tools.land("hidden", success, ok=False).stderr)
            self.assertEqual((tools.custody("hidden"), tools.trials()), before)
            self.assertEqual(tools.moves("hidden"), [])
        finally:
            (fixture.claims / "hidden/qualifications").chmod(0o700)

    def test_batch_claim_rejects_unsafe_pin_storage(self):
        fixture = self.batch_claim_fixture("a", "b", "c", "d", "e")
        tools = self.batch_claim_tools(fixture)
        success = {"0": {"echo": True}}
        waiting = {"0": {"echo": True, "check": {"linux/test": {"conclusion": "pending"}}}}
        shapes = ("dangling symlink", "empty directory", "symlink to a file", "hard link")
        for shape, member in zip(shapes, "abcd"):
            with self.subTest(shape=shape):
                batch = shape.split()[0]
                tools.create(batch)
                frozen = tools.freeze(batch, tools.selection(member))
                _record, pin = tools.pair(batch, frozen)
                loose = tools.loose(pin)
                loose.parent.mkdir(parents=True, exist_ok=True)
                if shape == "dangling symlink":
                    loose.symlink_to("missing")
                elif shape == "empty directory":
                    loose.mkdir()
                else:
                    self.assertEqual(tools.land(batch, waiting)["status"], "waiting")
                    if shape == "symlink to a file":
                        moved = fixture.sandbox / f"{batch}-pin"
                        loose.rename(moved)
                        loose.symlink_to(os.path.relpath(moved, loose.parent))
                    else:
                        (fixture.sandbox / f"{batch}-alias").hardlink_to(loose)
                before = tools.custody(batch), tools.trials()
                self.assertIn("candidate", tools.land(batch, success, ok=False).stderr)
                self.assertEqual((tools.custody(batch), tools.trials()), before)
                self.assertEqual(tools.moves(batch), [])

        # A packed retention ref is valid storage.
        tools.create("packed")
        tools.freeze("packed", tools.selection("e"))
        self.assertEqual(tools.land("packed", waiting)["status"], "waiting")
        tools.git("packed", "pack-refs", "--all")
        x = tools.requests()[-1]["tested_oid"]
        self.assertEqual(tools.land("packed", success)["tip"], x)

    def test_batch_claim_never_replaces_a_pending_intent(self):
        fixture = self.batch_claim_fixture("a")
        tools = self.batch_claim_tools(fixture)
        tools.create("late")
        tools.freeze("late", tools.selection("a"))
        pending = tools.file("late", ".pending")
        log = fixture.sandbox / f"gate-{fixture.gates + 1}.log"
        shim = fixture.sandbox / "second-fetch"
        shim.mkdir()
        # A local Git fault, not a lifecycle writer: a foreign intent appears during the second base fetch.
        (shim / "git").write_text(f"""#!{sys.executable}
import os, pathlib, shutil, sys
here = os.path.dirname(os.path.abspath(__file__))
rest = [item for item in os.environ.get("PATH", "").split(os.pathsep)
        if os.path.abspath(item or ".") != here]
if sys.argv[1:] == ["fetch", "origin", "main"] and pathlib.Path({str(log)!r}).exists():
    with open({str(pending)!r}, "xb") as handle:
        handle.write(b"unexplained")
os.execv(shutil.which("git", path=os.pathsep.join(rest)), sys.argv)
""")
        (shim / "git").chmod(0o700)
        fixture.env["PATH"] = str(shim) + os.pathsep + fixture.env["PATH"]
        result = tools.land("late", {"0": {"echo": True}}, ok=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("custody", result.stderr)
        self.assertEqual(pending.read_bytes(), b"unexplained")
        self.assertEqual((tools.moves("late"), self.batch_claim_counts(fixture)[1], len(tools.markers())),
                         ([], 0, 1))

    def test_batch_claim_checks_every_retained_position(self):
        fixture = self.batch_claim_fixture("a", "b", "c", "d")
        tools = self.batch_claim_tools(fixture)
        tools.create("prefix")
        frozen = tools.freeze("prefix", tools.selection("a", "b"))
        first = tools.land("prefix", {"0": {"echo": True}})["tip"]
        _record, pin = tools.pair("prefix", frozen)
        tools.git("prefix", "update-ref", "-d", pin)
        before = tools.custody("prefix"), tools.trials()
        self.assertIn("candidate", tools.land("prefix", {"1": {"echo": True}}, ok=False).stderr)
        self.assertEqual((tools.custody("prefix"), tools.trials()), before)
        self.assertEqual((tools.moves("prefix"), len(tools.markers())), ([f"merge {first}: Fast-forward"], 2))

        # An unexposed generation keeps its markers while a pin survives at any position.
        tools.create("orphan")
        path = tools.file("orphan", ".json")
        unexposed = path.read_bytes()
        frozen = tools.freeze("orphan", tools.selection("c", "d"))
        tools.keep(path, unexposed)
        _record, later = tools.pair("orphan", frozen, 1)
        tools.git("orphan", "update-ref", later, frozen["initial_tip"])
        self.assertIn("candidate", tools.freeze("orphan", tools.selection("c"), ok=False).stderr)
        self.assertEqual(len(tools.markers()), 4)

    def test_batch_claim_selection_witness_binds_the_retained_pair(self):
        fixture = self.batch_claim_fixture("a", "b", "c", "d")
        tools = self.batch_claim_tools(fixture)
        success = {"0": {"echo": True}}
        waiting = {"0": {"echo": True, "check": {"linux/test": {"conclusion": "pending"}}}}
        heads = dict(zip("abcd", (fixture.heads[name] for name in "abcd")))

        # Both halves replaced with an equivalent commit between polls: the witness still names X.
        tools.create("swapped")
        frozen = tools.freeze("swapped", tools.selection("a"))
        record, pin = tools.pair("swapped", frozen)
        witness = tools.witness("swapped", frozen)
        self.assertEqual(tools.land("swapped", success, ok=False, interrupt_gate=True).returncode, -9)
        original = record.read_bytes()
        x, data = json.loads(original)["tested_oid"], json.loads(original)
        y = tools.git("swapped", "commit-tree", data["tested_tree"], "-p", frozen["initial_tip"], "-p", heads["a"],
                      "-m", "equivalent")
        tools.keep(record, json.dumps({**data, "tested_oid": y}).encode())
        tools.git("swapped", "update-ref", pin, y)
        before = tools.custody("swapped"), tools.trials()
        self.assertIn("witness", tools.land("swapped", success, ok=False).stderr)
        self.assertEqual((tools.custody("swapped"), tools.trials()), before)
        self.assertEqual([item["tested_oid"] for item in tools.requests()], [x])
        tools.keep(record, original)
        tools.git("swapped", "update-ref", pin, x)
        self.assertEqual(tools.land("swapped", success)["tip"], x)
        self.assertEqual(json.loads(witness.read_bytes())["tested_oid"], x)

        # Interrupted after the witness and before the record: nothing is rebuilt over it.
        tools.create("attested")
        frozen = tools.freeze("attested", tools.selection("b"))
        record, pin = tools.pair("attested", frozen)
        witness = tools.witness("attested", frozen)
        self.assertEqual(tools.land("attested", success, ok=False, crash_after=[["batch_claim_store", 1]]).returncode, -9)
        self.assertEqual((witness.is_file(), record.exists(), pin in tools.git("attested", "show-ref").split()),
                         (True, False, False))
        before = tools.custody("attested"), tools.trials()
        self.assertIn("candidate", tools.land("attested", success, ok=False).stderr)
        self.assertEqual((tools.custody("attested"), tools.trials()), before)

        # A record without its witness, or disagreeing with it, holds.
        tools.create("lone")
        frozen = tools.freeze("lone", tools.selection("c"))
        self.assertEqual(tools.land("lone", waiting)["status"], "waiting")
        record, _pin = tools.pair("lone", frozen)
        witness = tools.witness("lone", frozen)
        original = witness.read_bytes()
        witness.unlink()
        self.assertIn("candidate", tools.land("lone", success, ok=False).stderr)
        tools.keep(witness, json.dumps({**json.loads(original), "tested_oid": "0" * 40}).encode())
        self.assertIn("witness", tools.land("lone", success, ok=False).stderr)
        self.assertEqual(tools.moves("lone"), [])
        tools.keep(witness, original)
        self.assertEqual(tools.land("lone", success)["status"], "landed")

        # An unexposed generation keeps its markers while its selection directory survives alone.
        tools.create("orphan")
        path = tools.file("orphan", ".json")
        unexposed = path.read_bytes()
        frozen = tools.freeze("orphan", tools.selection("d"))
        self.assertEqual(tools.land("orphan", success, ok=False, interrupt_gate=True).returncode, -9)
        record, pin = tools.pair("orphan", frozen)
        tools.keep(path, unexposed)
        record.unlink()
        record.parent.rmdir()
        tools.git("orphan", "update-ref", "-d", pin)
        self.assertTrue(tools.witness("orphan", frozen).is_file())
        self.assertIn("candidate", tools.freeze("orphan", tools.selection("d"), ok=False).stderr)
        self.assertEqual(len(tools.markers()), 2)

    def test_batch_claim_pin_storage_follows_git_file_modes(self):
        fixture = self.batch_claim_fixture("a", "b", "c", "d")
        tools = self.batch_claim_tools(fixture)
        waiting = {"0": {"echo": True, "check": {"linux/test": {"conclusion": "pending"}}}}
        success = {"0": {"echo": True}}

        def selected(batch, member):
            tools.create(batch)
            frozen = tools.freeze(batch, tools.selection(member))
            self.assertEqual(tools.land(batch, waiting)["status"], "waiting")
            return frozen, tools.pair(batch, frozen)[1], tools.requests()[-1]["tested_oid"]

        # Git creates a loose ref, and packed-refs, as 0666 less the caller's umask. Under the 002
        # of a login shell the ref is group-writable and must still land X on the next poll.
        previous = os.umask(0)
        try:
            for batch, member, packed in (("group", "a", False), ("packed", "b", True)):
                with self.subTest(batch=batch):
                    os.umask(0o002)
                    try:
                        tools.create(batch)
                        frozen = tools.freeze(batch, tools.selection(member))
                        self.assertEqual(tools.land(batch, waiting)["status"], "waiting")
                        x = tools.requests()[-1]["tested_oid"]
                        _record, pin = tools.pair(batch, frozen)
                        loose = tools.loose(pin)
                        stored = loose
                        if packed:
                            tools.git(batch, "pack-refs", "--all")
                            stored = self.repo / ".git/packed-refs"
                        self.assertEqual(stored.stat().st_mode & 0o777, 0o664)
                        self.assertEqual(tools.land(batch, success)["tip"], x)
                    finally:
                        os.umask(0)
        finally:
            os.umask(previous)

        # World write and an extra link are still refused; each lands after repair.
        _frozen, pin, x = selected("world", "c")
        loose = tools.loose(pin)
        loose.chmod(0o666)
        self.assertIn("candidate", tools.land("world", success, ok=False).stderr)
        self.assertEqual(tools.moves("world"), [])
        loose.chmod(0o644)
        self.assertEqual(tools.land("world", success)["tip"], x)

        # A foreign owner or group is still refused. Moving a file into another group needs a
        # privilege an evidence sandbox does not have, so the rule is checked on recorded file facts.
        def facts(mode, nlink=1, uid=None, gid=None):
            return os.stat_result((mode, 1, 1, nlink, os.getuid() if uid is None else uid,
                                   os.getgid() if gid is None else gid, 0, 0, 0, 0))

        unsafe = runpy.run_path(str(SCRIPT))["batch_claim_ref_file_unsafe"]
        self.assertEqual([unsafe(facts(mode)) for mode in (0o100644, 0o100664)], [False, False])
        self.assertEqual([unsafe(facts(0o100664, gid=os.getgid() + 1)), unsafe(facts(0o100644, uid=os.getuid() + 1)),
                         unsafe(facts(0o100646)), unsafe(facts(0o100644, nlink=2))], [True] * 4)

        _frozen, pin, x = selected("linked", "d")
        loose = tools.loose(pin)
        (fixture.sandbox / "alias").hardlink_to(loose)
        self.assertIn("candidate", tools.land("linked", success, ok=False).stderr)
        self.assertEqual(tools.moves("linked"), [])
        (fixture.sandbox / "alias").unlink()
        self.assertEqual(tools.land("linked", success)["tip"], x)

    def test_batch_claim_readiness_fails_closed_on_unlistable_stores(self):
        fixture = self.batch_claim_fixture("a", "b")
        tools = self.batch_claim_tools(fixture)
        tools.create("frozen")
        tools.freeze("frozen", tools.selection("a"))
        self.assertEqual(tools.view(), tools.selection("b"))

        # An execute-only markers directory is not an empty one: the frozen source is not ready.
        markers = fixture.claims / "markers"
        markers.chmod(0o100)
        try:
            refused = self.batch_claim(fixture, {"op": "view"}, ok=False)
            self.assertEqual(refused.returncode, 1)
            self.assertIn("marker", refused.stderr)
        finally:
            markers.chmod(0o700)

        # The batch records that say what is integrated are read the same way.
        tools.create("later")
        records = fixture.claims.parent
        records.chmod(0o100)
        try:
            refused = self.batch_claim(fixture, {"op": "view"}, ok=False)
            self.assertEqual((refused.returncode, refused.stderr.strip()), (
                1, "dbsctrctl: batch record directory is unreadable; integrated sources are unknown"))
            refused = tools.freeze("later", tools.selection("b"), ok=False)
            self.assertEqual((refused.returncode, refused.stderr.strip()), (
                1, "dbsctrctl: batch record directory is unreadable; integrated sources are unknown"))
        finally:
            records.chmod(0o700)
        self.assertEqual(tools.view(), tools.selection("b"))
        self.assertEqual(tools.freeze("later", tools.selection("b"))["generation"], 1)

    def test_batch_claim_outage_without_origin_keeps_the_outage_response(self):
        fixture = self.batch_claim_fixture("old", "new")
        tools = self.batch_claim_tools(fixture)
        success = {"0": {"echo": True}}
        waiting = {"0": {"echo": True, "check": {"linux/test": {"conclusion": "pending"}}}}
        tools.create("outage")
        tools.freeze("outage", tools.selection("old"), v1_only=True)
        tools.create("v2")
        frozen = tools.freeze("v2", tools.selection("new"))
        self.assertEqual(tools.land("v2", waiting)["status"], "waiting")
        request, = [item for item in tools.requests() if item["claim_digest"] == frozen["claim_digest"]]
        subprocess.run(["git", "remote", "rename", "origin", "parked"], cwd=self.repo, check=True,
                       capture_output=True)
        try:
            # Both schema versions answer an unreadable origin as they answer an unreadable remote,
            # with the member position, for a land answer with or without a gate and for status.
            outage = {"batch_id": "v2", "position": 0, "reason": "fetch_failed", "status": "unavailable"}
            self.assertEqual(tools.land("outage", success), outage | {"batch_id": "outage"})
            self.assertEqual(tools.land("v2", None), outage)
            self.assertEqual(tools.land("v2", success), outage)
            self.assertEqual(tools.status("v2"), outage)
        finally:
            subprocess.run(["git", "remote", "rename", "parked", "origin"], cwd=self.repo, check=True,
                           capture_output=True)
        self.assertEqual(tools.land("v2", {"0": {"echo": True, "binding": request}})["tip"], request["tested_oid"])
        self.assertEqual(tools.land("outage", success)["status"], "landed")

    def test_batch_claim_outage_position_is_decided_within_the_attempt(self):
        fixture = self.batch_claim_fixture("old", "new")
        tools = self.batch_claim_tools(fixture)
        tools.create("v2")
        tools.freeze("v2", tools.selection("new"))
        tools.create("v1")
        tools.freeze("v1", tools.selection("old"), v1_only=True)
        subprocess.run(["git", "remote", "rename", "origin", "parked"], cwd=self.repo, check=True,
                       capture_output=True)
        try:
            # The member that waited when the origin failed is named even when another poller lands one
            # right after the attempt: the answer is decided under the batch lock, from the record that
            # attempt loaded, never from a later read.
            gate = {"0": {"echo": True}}
            for batch, policy in (("v2", None), ("v2", gate), ("v1", gate)):
                answer = {"batch_id": batch, "position": 0, "reason": "fetch_failed", "status": "unavailable"}
                self.assertEqual(tools.land(batch, policy, landing_after_attempt=True), answer)
        finally:
            subprocess.run(["git", "remote", "rename", "parked", "origin"], cwd=self.repo, check=True,
                           capture_output=True)

    def test_batch_claim_checkpoint_compatibility(self):
        fixture = self.batch_claim_fixture("old", "new")
        tools = self.batch_claim_tools(fixture)
        tools.create("compat")
        old = tools.freeze("compat", tools.selection("old"), v1_only=True)
        checkpoint = fixture.claims / "compat/checkpoints/1.json"
        original = checkpoint.read_bytes()
        self.assertEqual(json.loads(original)["schema_version"], 1)
        self.assertEqual(tools.land("compat", {"0": {"echo": True}}, ok=False, phase="after").returncode, -9)
        self.assertFalse(tools.pair("compat", old)[0].exists())
        self.assertNotIn("refs/dbsctr/batch-candidates/", tools.git("compat", "show-ref"))
        self.assertEqual(tools.land("compat", None)["recovery"], "reconciled")
        tools.freeze("compat", tools.selection("new"))
        self.assertEqual(checkpoint.read_bytes(), original)
        self.assertEqual(json.loads((checkpoint.parent / "2.json").read_text())["schema_version"], 2)
        before = tools.custody("compat")
        self.assertIn("claim checkpoint is invalid",
                      tools.land("compat", {"0": {"echo": True}}, v1_only=True, ok=False).stderr)
        self.assertEqual(tools.custody("compat"), before)
        self.assertEqual(tools.land("compat", {"0": {"echo": True}})["claim"], "closed")
        self.assertEqual(self.batch_claim_counts(fixture), (2, 2))

    def test_batch_frozen_claim_lands_each_tested_member_once(self):
        fixture = self.batch_claim_fixture("a", "b")
        tools = self.batch_claim_tools(fixture)
        b, head = "refs/heads/dbsctr/test/b", fixture.heads

        # Admission starts red: a duplicate, missing, ineligible, replaced or conflicting
        # selection leaves the batch, its tip and every source untouched.
        admitted = tools.create("admit")
        self.batch_claim_delivery(fixture, "unrecorded", record=False)
        for number in (1, 2):
            self.batch_claim_delivery(fixture, f"clash-{number}", file="clashing.txt", content=f"{number}\n")
        # One delivery may be recorded more than once. Those records describe it only while
        # they agree on what admission reads; otherwise the source is ambiguous and not ready.
        self.batch_claim_delivery(fixture, "ambiguous")
        (fixture.records / "ambiguous-again.json").write_text(json.dumps({
            "state": "completed", "delivery_intent": "draft_pr",
            "delivery": {"branch": "dbsctr/test/ambiguous", "published_feature_head": fixture.heads["ambiguous"]},
            "applicability_plan": {"graphify": {"another": "selection"}},
        }))
        for members, message in (
                (tools.selection("a", "a"), "claim members must be 1-32 distinct"),
                ([{"ref": "refs/heads/dbsctr/test/missing", "head": head["a"]}], "dbsctrctl: fatal"),
                (tools.selection("unrecorded"), "not one completed DBSCTR draft-PR delivery"),
                (tools.selection("ambiguous"), "not one completed DBSCTR draft-PR delivery"),
                ([{"ref": b, "head": head["a"]}], "batch source drifted"),
                (tools.selection("clash-1", "clash-2"), "batch trial merge conflict"),
        ):
            self.assertIn(message, tools.freeze("admit", members, ok=False).stderr)
            self.assertFalse(fixture.claims.exists())
            self.assertEqual(tools.git("admit", "rev-parse", "HEAD"), admitted["base"])

        created = tools.create("claim")
        origin_tip = created["base"]

        def by_ref(item):
            return item["ref"]

        def digest(value):
            return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

        self.assertEqual(sorted(tools.view(), key=by_ref),
                         sorted(tools.selection("a", "b", "clash-1", "clash-2"), key=by_ref))
        self.assertNotIn("refs/heads/dbsctr/test/ambiguous", [item["ref"] for item in tools.view()])
        frozen = tools.freeze("claim", tools.selection("a", "b"))
        self.assertEqual((frozen["generation"], frozen["initial_tip"]), (1, origin_tip))
        record = tools.record("claim")
        checkpoint = json.loads((fixture.claims / "claim/checkpoints/1.json").read_text())
        self.assertEqual((record["schema_version"], record["generation"], record["sources"]), (3, 1, []))
        self.assertEqual(record["claim_digest"], digest(checkpoint))
        self.assertEqual((checkpoint["members"], checkpoint["policy_digest"], checkpoint["plan_digest"]),
                         (tools.selection("a", "b"), digest(fixture.policy), digest(fixture.plan)))
        self.assertEqual(len(tools.markers()), 2)
        self.assertEqual({(json.loads(data)["ref"], json.loads(data)["head"]) for _, data in tools.markers()},
                         {(item["ref"], item["head"]) for item in tools.selection("a", "b")})
        self.assertEqual({(json.loads(data)["batch_id"], json.loads(data)["generation"], json.loads(data)["claim_digest"])
                          for _, data in tools.markers()}, {("claim", 1, record["claim_digest"])})
        self.assertEqual({path.stat().st_mode & 0o777 for path in (fixture.claims / "markers").glob("*.json")},
                         {0o600})

        def preview(tip, sources):
            """The unclaimed batch_preview_digest shape, recomputed without the helper."""
            return digest({
                "schema_version": 1, "kind": "dbsctr-batch-preview", "repository": "owner/repo",
                "origin": str(fixture.bare), "batch_id": "claim", "batch_branch": created["branch"],
                "base": origin_tip, "integration_tip": tip, "sources": sources})

        # The whole-list digest pins the order. It never stands in for a one-member apply.
        self.assertEqual(checkpoint["preview_digest"], preview(
            origin_tip, [["dbsctr/test/a", head["a"]], ["dbsctr/test/b", head["b"]]]))

        # C arrives and its notification repeats: only the next-selection view shows it.
        self.batch_claim_delivery(fixture, "c")
        self.batch_claim_record(fixture, "c-repeated", delivery="c")
        deferred = sorted(tools.selection("c", "clash-1", "clash-2"), key=by_ref)
        self.assertEqual(tools.view(), deferred)
        self.assertEqual(tools.view(), deferred)
        for members in (tools.selection("b", "a"), tools.selection("a", "c"), tools.selection("a")):
            self.assertIn("open frozen claim", tools.freeze("claim", members, ok=False).stderr)
        self.assertEqual(tools.record("claim"), record)

        # A lands once. Git moves the ref, then the caller loses the response.
        lost = tools.land("claim", {"0": {"echo": True}}, ok=False, phase="after")
        self.assertEqual(lost.returncode, -9)
        first = tools.git("claim", "rev-parse", "HEAD")
        self.assertEqual(tools.git("claim", "show", "-s", "--format=%P", first).split(), [origin_tip, head["a"]])
        self.assertEqual(tools.moves("claim"), [f"merge {first}: Fast-forward"])
        self.assertEqual(tools.record("claim"), record)
        unresolved = tools.custody("claim")
        self.assertEqual(tools.status("claim")["status"], "unsettled")
        for arguments, message in (
                (("batch-integrate", "--batch-id", "claim", "--source", "dbsctr/test/b", "--manual"),
                 "claimed batch custody refuses ordinary integration"),
                (("batch-integrate", "--batch-id", "claim", "--source", "dbsctr/test/b",
                  "--expected-preview-digest", "0" * 64), "claimed batch custody refuses ordinary integration"),
                (("batch-integrate", "--batch-id", "claim", "--recover-local"),
                 "claimed batch custody refuses ordinary integration"),
                (("batch-finalize", "--batch-id", "claim"), "batch recovery required before another operation"),
                (("batch-publish", "--batch-id", "claim", "--confirm", "claim"),
                 "batch recovery required before another operation"),
        ):
            self.assertIn(message, run(self.repo, *arguments, env=fixture.env, ok=False).stderr)
            self.assertEqual(tools.custody("claim"), unresolved)

        # Recover twice: one invocation, one move, one proven prefix, no duplicate result.
        recovered = tools.land("claim", None)
        self.assertEqual((recovered["status"], recovered["recovery"]), ("recovered", "reconciled"))
        self.assertEqual(tools.moves("claim"), [f"merge {first}: Fast-forward"])
        self.assertEqual(tools.record("claim")["sources"],
                         [{"branch": "dbsctr/test/a", "sha": head["a"], "merge": first}])
        self.assertEqual([item["outcome"] for item in tools.records("claim", "resolutions")], ["landed"])
        self.assertEqual((len(tools.records("claim", "qualifications")),
                          len(tools.records("claim", "authorizations"))), (1, 1))
        self.assertEqual(self.batch_claim_counts(fixture), (1, 1))
        waiting = tools.land("claim", {"1": {"echo": True, "binding": {"base": origin_tip}}})
        self.assertEqual((waiting["status"], waiting["position"]), ("waiting", 1))
        settled = tools.custody("claim")
        self.assertEqual([item["outcome"] for item in tools.records("claim", "resolutions")], ["landed"])
        qualification, authorization = (tools.records("claim", kind)[0]
                                        for kind in ("qualifications", "authorizations"))
        self.assertEqual(authorization["member_preview_digest"],
                         preview(origin_tip, [["dbsctr/test/a", head["a"]]]))
        self.assertNotEqual(authorization["member_preview_digest"], checkpoint["preview_digest"])
        self.assertEqual({name: qualification[name] for name in (
            "position", "base", "head", "tested_oid", "tested_parents", "plan_digest")}, {
            "position": 0, "base": origin_tip, "head": head["a"], "tested_oid": first,
            "tested_parents": [origin_tip, head["a"]], "plan_digest": checkpoint["plan_digest"]})
        self.assertEqual(qualification["checks"], [
            {"check_id": "code-scanning", "definition_digest": "2" * 64, "producer": "code-scanning",
             "run_id": 11, "job_id": 101, "attempt": 1, "conclusion": "success"},
            {"check_id": "linux/test", "definition_digest": "1" * 64, "producer": "dagger-local",
             "run_id": 10, "job_id": 100, "attempt": 1, "conclusion": "success"}])
        self.assertEqual((authorization["qualification_digest"], authorization["candidate"]),
                         (digest(qualification), first))

        # B's green at O is refused without failing B. Each dimension varies alone.
        for variation in (
                {"binding": {"landing_ref": "refs/heads/rnd/batch/other"}},             # ref
                {"binding": {"head": head["c"]}},                                       # head
                {"binding": {"tested_oid": origin_tip}},                                # object
                {"binding": {"tested_parents": [head["b"], first]}},                    # parent order
                {"drop": ["code-scanning"]},                                            # check coverage
                {"check": {"linux/test": {"definition_digest": "3" * 64}}},             # definition
                {"check": {"code-scanning": {"producer": "untrusted"}}},                # producer
                {"plan_digest": "4" * 64},                                              # plan
                {"binding": {"generation": 2}},                                        # generation
                {"check": {"linux/test": {"run_id": 99}}},                              # run
                {"check": {"linux/test": {"attempt": 0}}},                              # attempt
                {"check": {"linux/test": {"conclusion": "cancelled"}}},                 # conclusion
        ):
            self.assertEqual(tools.land("claim", {"1": {"echo": True, **variation}})["status"], "waiting")
            after = tools.custody("claim")
            self.assertEqual((after[:3], after[3][1]), (settled[:3], settled[3][1]))
        landed = tools.land("claim", {"1": {"echo": True}})
        self.assertEqual((landed["status"], landed["claim"]), ("landed", "closed"))
        second = tools.git("claim", "rev-parse", "HEAD")
        self.assertEqual(tools.git("claim", "show", "-s", "--format=%P", second).split(), [first, head["b"]])
        self.assertEqual(tools.git("claim", "rev-parse", "refs/remotes/origin/dbsctr/test/b"), head["b"])
        self.assertEqual((len(tools.moves("claim")), self.batch_claim_counts(fixture)[1]), (2, 2))
        self.assertEqual([item["branch"] for item in tools.record("claim")["sources"]],
                         ["dbsctr/test/a", "dbsctr/test/b"])
        self.assertEqual(tools.markers(), [])
        authorizations = tools.records("claim", "authorizations")
        self.assertEqual(authorizations[-1]["member_preview_digest"],
                         preview(first, [["dbsctr/test/b", head["b"]]]))
        landed = [item for item in tools.records("claim", "resolutions") if item["outcome"] == "landed"]
        self.assertEqual([(item["position"], item["tip"], item["reason"]) for item in landed],
                         [(0, first, "verified"), (1, second, "verified")])
        self.assertEqual([item["authorization_digest"] for item in landed],
                         [digest(item) for item in authorizations])
        self.assertEqual(tools.status("claim"), {
            "batch_id": "claim", "claim_digest": record["claim_digest"], "generation": 1,
            "outcome": "landed", "position": 2, "reason": None, "status": "closed"})

        # After settlement only the ordinary operator route remains; nothing is published.
        tree = Path(created["worktree"])
        (tree / "unrecorded.txt").write_text("kept\n")
        self.assertIn("batch is not ready for publication", run(
            self.repo, "batch-publish", "--batch-id", "claim", "--confirm", "claim",
            env=fixture.env, ok=False).stderr)
        (tree / "unrecorded.txt").unlink()
        self.assertNotIn("rnd/batch/claim", subprocess.check_output(
            ["git", "show-ref"], cwd=fixture.bare, text=True))

        # A fresh generation on the same owned ref selects C at T2.
        self.assertEqual(tools.view(), deferred)
        again = tools.freeze("claim", tools.selection("c"))
        self.assertEqual((again["generation"], again["initial_tip"]), (2, second))
        landed = tools.land("claim", {"0": {"echo": True}})
        third = tools.git("claim", "rev-parse", "HEAD")
        self.assertEqual((landed["status"], landed["claim"]), ("landed", "closed"))
        self.assertEqual(tools.git("claim", "show", "-s", "--format=%P", third).split(), [second, head["c"]])
        self.assertEqual(tools.git("claim", "symbolic-ref", "--short", "HEAD"), created["branch"])
        self.assertEqual(tools.git("claim", "rev-parse", "refs/remotes/origin/dbsctr/test/a"), head["a"])
        self.assertEqual((len(tools.moves("claim")), self.batch_claim_counts(fixture)), (3, (16, 3)))

    def test_batch_frozen_claim_holds_uncertain_custody(self):
        fixture = self.batch_claim_fixture("a", "b", "c", "d", "e", "f", "g", "h", "early", "shared")
        tools = self.batch_claim_tools(fixture)
        head, echo = fixture.heads, {"echo": True}

        def digest(value):
            return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

        # Interrupted after authorization but before the intent: proven unissued and resolved once.
        tools.create("claim")
        frozen = tools.freeze("claim", tools.selection("a", "b"))
        # Witness, candidate, qualification, then authorization.
        killed = tools.land("claim", {"0": echo}, ok=False, crash_after=[["batch_claim_store", 4]])
        self.assertEqual(killed.returncode, -9)
        self.assertEqual((len(tools.records("claim", "qualifications")),
                          len(tools.records("claim", "authorizations"))), (1, 1))
        self.assertFalse(tools.file("claim", ".pending").exists())
        self.assertEqual(tools.moves("claim"), [])
        candidate, pin = tools.pair("claim", frozen)
        kept = candidate.read_bytes()
        candidate.unlink()
        self.assertIn("candidate", tools.land("claim", None, ok=False).stderr)
        self.assertEqual(tools.records("claim", "resolutions"), [])
        tools.keep(candidate, kept)
        self.assertEqual(tools.land("claim", None), {
            "batch_id": "claim", "claim": "open", "generation": 1, "recovery": "not_issued",
            "status": "recovered"})
        self.assertEqual(tools.land("claim", None), {"batch_id": "claim", "status": "unavailable"})
        issued = tools.records("claim", "resolutions")
        self.assertEqual([(item["outcome"], item["position"], item["authorization_digest"] is not None)
                          for item in issued], [("not_issued", 0, True)])
        self.assertEqual(self.batch_claim_counts(fixture)[1], 0)
        # A fresh attempt needs a fresh authorization.
        self.assertEqual(tools.land("claim", {"0": echo})["status"], "landed")
        self.assertEqual([item["outcome"] for item in tools.records("claim", "resolutions")],
                         ["landed", "not_issued"])
        self.assertEqual(len(tools.records("claim", "authorizations")), 2)
        self.assertEqual({item["candidate"] for item in tools.records("claim", "authorizations")},
                         {tools.git("claim", "rev-parse", pin)})
        for arguments in (("batch-finalize", "--batch-id", "claim"),
                          ("batch-publish", "--batch-id", "claim", "--confirm", "claim")):
            self.assertIn("open generation or unsettled effect", run(
                self.repo, *arguments, env=fixture.env, ok=False).stderr)

        # Interrupted after the record was replaced but before the cursor was acknowledged.
        first = tools.git("claim", "rev-parse", "HEAD")
        killed = tools.land("claim", {"1": echo}, ok=False, crash_after=[["private_json", 2]])
        self.assertEqual(killed.returncode, -9)
        second = tools.git("claim", "rev-parse", "HEAD")
        self.assertEqual(tools.record("claim")["sources"][-1]["merge"], second)
        self.assertTrue(tools.file("claim", ".pending").exists())
        # The cursor already points past B. Check the authorized position, not the new cursor.
        _, pin = tools.pair("claim", frozen, 1)
        tools.git("claim", "update-ref", pin, first)
        held = tools.custody("claim")
        self.assertIn("candidate", tools.land("claim", None, ok=False).stderr)
        self.assertEqual(tools.custody("claim"), held)
        self.assertTrue(tools.file("claim", ".pending").exists())
        tools.git("claim", "update-ref", pin, second)
        self.assertEqual(tools.land("claim", None), {
            "batch_id": "claim", "claim": "closed", "generation": 1, "recovery": "already_committed",
            "status": "recovered"})
        self.assertEqual(tools.land("claim", None)["status"], "closed")
        self.assertEqual(tools.moves("claim"), [f"merge {first}: Fast-forward", f"merge {second}: Fast-forward"])
        self.assertEqual([item["outcome"] for item in tools.records("claim", "resolutions")],
                         ["landed", "not_issued", "landed"])
        self.assertFalse(tools.file("claim", ".pending").exists())

        # A drained no-op is recorded once and never replayed; a retry needs fresh evidence.
        tools.create("noop")
        tools.freeze("noop", tools.selection("c"))
        base = tools.record("noop")["base"]
        refused = tools.land("noop", {"0": echo}, ok=False, phase="failure")
        self.assertIn("batch ref writer failed", refused.stderr)
        self.assertEqual((tools.git("noop", "rev-parse", "HEAD"), tools.moves("noop")), (base, []))
        self.assertEqual([item["outcome"] for item in tools.records("noop", "resolutions")], ["not_applied"])
        self.assertFalse(tools.file("noop", ".pending").exists())
        killed = tools.land("noop", {"0": echo}, ok=False, phase="before")
        self.assertEqual(killed.returncode, -9)
        self.assertEqual(tools.git("noop", "rev-parse", "HEAD"), base)
        self.assertEqual(tools.land("noop", None)["recovery"], "not_applied")
        self.assertEqual([item["outcome"] for item in tools.records("noop", "resolutions")],
                         ["not_applied", "not_applied"])
        self.assertEqual(len(tools.records("noop", "authorizations")), 2)
        self.assertEqual(tools.land("noop", {"0": echo})["status"], "landed")
        self.assertEqual(len(tools.moves("noop")), 1)
        self.assertEqual(tools.trials().count(head["c"]), 2)  # Admission and one candidate, despite three attempts.
        self.assertEqual(len({item["intent_digest"] for item in tools.records("noop", "authorizations")}), 3)

        # An intent without a seal holds: no replay, next member, takeover or ordinary writer.
        tools.create("hold")
        tools.freeze("hold", tools.selection("e"))
        killed = tools.land("hold", {"0": echo}, ok=False, crash_after=[["private_json", 1]])
        self.assertEqual((killed.returncode, tools.file("hold", ".drained").exists()), (-9, False))
        held = tools.custody("hold")
        for arguments in (("batch-integrate", "--batch-id", "hold", "--recover-local"),
                          ("batch-finalize", "--batch-id", "hold"),
                          ("batch-publish", "--batch-id", "hold", "--confirm", "hold")):
            run(self.repo, *arguments, env=fixture.env, ok=False)
            self.assertIn("drainage is unconfirmed", tools.land("hold", {"0": echo}, ok=False).stderr)
            self.assertEqual(tools.custody("hold"), held)
            self.assertEqual(tools.status("hold")["status"], "unsettled")

        # Writer custody survives its CLI: a concurrent recovery waits for the lock, then settles once.
        tools.create("during")
        tools.freeze("during", tools.selection("d"))
        base = tools.record("during")["base"]
        writer = tools.spawn("during", {"0": echo}, phase="during")
        processes = []
        try:
            self.assertEqual(writer.wait(timeout=15), -9)
            self.assertTrue(tools.file("during", ".pending").is_file())
            processes.append(tools.spawn("during", None))
            with self.assertRaises(subprocess.TimeoutExpired):
                processes[0].communicate(timeout=0.35)
            self.assertEqual(tools.git("during", "rev-parse", "HEAD"), base)
            with (fixture.records.parent / "locks/batch-during.lock").open("rb") as lock:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            fixture.phase.with_suffix(".release").touch()
            fixture.phase.unlink(missing_ok=True)
            outputs = [process.communicate(timeout=15) for process in processes]
        self.assertEqual([process.returncode for process in processes], [0])
        self.assertEqual([json.loads(out)["recovery"] for out, _err in outputs], ["reconciled"])
        self.assertEqual(len(tools.moves("during")), 1)
        self.assertFalse(tools.file("during", ".pending").exists())

        # Unresolved custody: every contradiction holds with zero further calls and nothing replaced.
        tools.create("unresolved")
        tools.freeze("unresolved", tools.selection("f"))
        self.assertEqual(tools.land("unresolved", {"0": echo}, ok=False, phase="after").returncode, -9)
        landed = tools.git("unresolved", "rev-parse", "HEAD")
        pending, drained = tools.file("unresolved", ".pending"), tools.sealed("unresolved")
        directory = fixture.claims / "unresolved/authorizations"
        authorization = tools.records("unresolved", "authorizations")[0]
        original = directory / f"{digest(authorization)}.json"
        forged = directory / f"{digest({**authorization, 'candidate': head['f']})}.json"
        aside = pending.with_suffix(".aside")
        kept, proof, sealed = original.read_bytes(), drained.read_bytes(), pending.read_bytes()
        altered = json.loads(sealed)
        altered["body"]["nonce"] = "0" * 64

        def denies(message, tamper, restore):
            """Tamper with one custody record: recovery holds and nothing else moves."""
            tamper()
            before = tools.custody("unresolved")
            self.assertIn(message, tools.land("unresolved", None, ok=False).stderr)
            self.assertEqual(tools.custody("unresolved"), before)
            restore()

        def forge():
            original.unlink()
            tools.keep(forged, (json.dumps({**authorization, "candidate": head["f"]},
                                           sort_keys=True, separators=(",", ":")) + "\n").encode())

        denies("no single matching authorization", original.unlink, lambda: tools.keep(original, kept))
        denies("do not match", forge, lambda: (forged.unlink(), tools.keep(original, kept)))
        denies("drainage is unconfirmed", lambda: tools.keep(drained, b"0" * 64 + b"\n"),
               lambda: tools.keep(drained, proof))
        denies("drainage is unconfirmed", drained.unlink, lambda: tools.keep(drained, proof))
        denies("intent identity", lambda: tools.keep(pending, json.dumps(altered).encode()),
               lambda: tools.keep(pending, sealed))
        denies("unexplained", lambda: tools.git("unresolved", "reset", "--hard", head["f"]),
               lambda: tools.git("unresolved", "reset", "--hard", landed))
        denies("drain seal has no intent", lambda: pending.rename(aside), lambda: aside.rename(pending))
        self.assertEqual(tools.land("unresolved", None)["recovery"], "reconciled")
        self.assertEqual(tools.moves("unresolved"), [f"merge {landed}: Fast-forward"])

        # After settlement only the ordinary operator route can be considered; nothing is published.
        tree = Path(tools.record("unresolved")["worktree"])
        (tree / "unrecorded.txt").write_text("kept\n")
        for arguments, message in (
                (("batch-finalize", "--batch-id", "unresolved"), "no selected Graphify version"),
                (("batch-record-dvc-push", "--batch-id", "unresolved", "--head", landed, "--evidence", "none"),
                 "does not require DVC push evidence"),
                (("batch-publish", "--batch-id", "unresolved", "--confirm", "unresolved"),
                 "batch is not ready for publication"),
                (("batch-integrate", "--batch-id", "unresolved", "--source", "dbsctr/test/g", "--manual"),
                 "claimed batch custody refuses ordinary integration"),
        ):
            self.assertIn(message, run(self.repo, *arguments, env=fixture.env, ok=False).stderr)
        self.assertEqual(tools.record("unresolved")["schema_version"], 3)
        self.assertNotIn("rnd/batch/", subprocess.check_output(["git", "show-ref"], cwd=fixture.bare, text=True))

        # Two processes on one batch: the lock serializes them and a member is never written twice.
        tools.create("race")
        tools.freeze("race", tools.selection("g", "h"))
        calls = self.batch_claim_counts(fixture)[0]
        with tools.observing("race", {"0": echo}) as blocked:
            self.assertEqual(self.batch_claim_counts(fixture)[0], calls + 1)
            rival = tools.spawn("race", {"0": echo})
            with self.assertRaises(subprocess.TimeoutExpired):
                rival.communicate(timeout=0.35)
        outputs = [process.communicate(timeout=15) for process in (blocked, rival)]
        self.assertEqual([process.returncode for process in (blocked, rival)], [0, 0])
        self.assertEqual([json.loads(out)["status"] for out, _err in outputs], ["landed", "unavailable"])
        self.assertEqual(len(tools.moves("race")), 1)
        self.assertEqual([request["position"] for request in tools.requests()[calls:]], [0, 1])

        # Two recoveries of one lost response: exactly one reconciles and neither writes.
        self.assertEqual(tools.land("race", {"1": echo}, ok=False, phase="after").returncode, -9)
        recoveries = [tools.spawn("race", None), tools.spawn("race", None)]
        outputs = [process.communicate(timeout=15) for process in recoveries]
        self.assertEqual([process.returncode for process in recoveries], [0, 0])
        self.assertEqual(sorted(json.loads(out)["status"] for out, _err in outputs), ["closed", "recovered"])
        self.assertEqual(len(tools.moves("race")), 2)

        # Different batch IDs exclude each other on a shared source, even across an
        # interrupted acquisition. A changed head never transfers a marker.
        held = len(tools.markers())
        tools.create("holder")
        tools.freeze("holder", tools.selection("shared"))
        for batch in ("taker", "rival", "thief"):
            tools.create(batch)
        killed = tools.freeze("taker", tools.selection("early", "shared"), ok=False,
                              crash_after=[["batch_claim_acquire", 1]])
        self.assertEqual((killed.returncode, tools.record("taker")["schema_version"]), (-9, 2))
        self.assertEqual(len(tools.markers()), held + 2)
        self.assertIn("frozen by another claim", tools.freeze("rival", tools.selection("early"), ok=False).stderr)
        self.assertIn("frozen by another claim",
                      tools.freeze("taker", tools.selection("early", "shared"), ok=False).stderr)
        self.assertEqual(len(tools.markers()), held + 1)
        # Each refused admission already spent its checkpoint, so admission takes a fresh generation.
        self.assertEqual(tools.freeze("rival", tools.selection("early"))["generation"], 2)
        self.assertIn("frozen by another claim", tools.freeze("taker", tools.selection("early"), ok=False).stderr)
        self.assertEqual(len(tools.markers()), held + 2)
        self.batch_claim_advance(fixture, "shared")
        shared = ("shared", fixture.heads["shared"])
        self.assertIn("frozen by another claim", tools.freeze("thief", tools.selection(shared), ok=False).stderr)
        invalidated = tools.land("holder", {"0": echo})
        self.assertEqual((invalidated["status"], invalidated["outcome"], invalidated["reason"]),
                         ("closed", "invalidated", "member_changed"))
        self.assertEqual((tools.moves("holder"), tools.record("holder")["sources"]), ([], []))
        resolution = tools.records("holder", "resolutions")[0]
        self.assertEqual((resolution["position"], resolution["authorization_digest"]), (0, None))
        self.assertEqual(len(tools.markers()), held + 1)
        self.assertEqual(tools.freeze("thief", tools.selection(shared))["generation"], 2)
        self.assertEqual(len(tools.markers()), held + 2)

    def test_batch_frozen_claim_refusals_retain_custody(self):
        fixture = self.batch_claim_fixture(*(f"s{number}" for number in range(1, 18)))
        tools = self.batch_claim_tools(fixture)
        echo = {"echo": True}

        # The check plan and policy are closed, bounded inputs; none is read from a batch or environment.
        obligation = fixture.plan[0]
        for plan, policy in (([], fixture.policy), ([obligation, obligation], fixture.policy),
                             ([{**obligation, "producer": "x" * 513}], fixture.policy),
                             ([{**obligation, "extra": 1}], fixture.policy), (fixture.plan, [])):
            refused = tools.freeze("unchecked", tools.selection("s1"), ok=False, plan=plan, policy=policy)
            self.assertIn("claim policy or check plan is invalid", refused.stderr)
        self.assertFalse(tools.file("unchecked").exists())

        # A confirmed current failure of B closes the claim, retains A and returns B to its task.
        tools.create("failure")
        tools.freeze("failure", tools.selection("s1", "s2"))
        tools.land("failure", {"0": echo})
        first = tools.git("failure", "rev-parse", "HEAD")
        writers = self.batch_claim_counts(fixture)[1]
        failed = tools.land("failure", {"1": {"echo": True, "check": {"linux/test": {"conclusion": "failure"}}}})
        self.assertEqual((failed["status"], failed["outcome"], failed["reason"]),
                         ("closed", "failed", "check_failed"))
        resolution = [item for item in tools.records("failure", "resolutions") if item["outcome"] == "failed"]
        self.assertEqual([(item["position"], item["authorization_digest"], item["tip"]) for item in resolution],
                         [(1, None, first)])
        self.assertEqual([item["branch"] for item in tools.record("failure")["sources"]], ["dbsctr/test/s1"])
        self.assertEqual((tools.moves("failure"), self.batch_claim_counts(fixture)[1]),
                         ([f"merge {first}: Fast-forward"], writers))
        self.assertEqual(len(tools.markers()), 0)
        self.assertIn({"ref": "refs/heads/dbsctr/test/s2", "head": fixture.heads["s2"]}, tools.view())

        # A member-time conflict closes the same way; the proven prefix stays.
        self.batch_claim_delivery(fixture, "clash-s3", file="source-s3.txt", content="clashes with s3\n")
        tools.create("conflict")
        tools.freeze("conflict", tools.selection("s3", "s4"))
        tools.land("conflict", {"0": echo})
        fixture.env["CLAIM_CLASH"] = fixture.heads["clash-s3"]
        try:
            conflicted = tools.land("conflict", {"1": echo}, phase="conflict")
        finally:
            del fixture.env["CLAIM_CLASH"]
        self.assertEqual((conflicted["status"], conflicted["outcome"], conflicted["reason"]),
                         ("closed", "failed", "conflict"))
        self.assertEqual([item["branch"] for item in tools.record("conflict")["sources"]], ["dbsctr/test/s3"])
        self.assertEqual(len(tools.moves("conflict")), 1)

        # Drift after A invalidates the claim before B is tested. A stays; nothing compensates.
        tools.create("drift")
        tools.freeze("drift", tools.selection("s5", "s6"))
        tools.land("drift", {"0": echo})
        (self.repo / "tracked.txt").write_text("base moved\n")
        subprocess.run(["git", "commit", "-am", "outside base advance"], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "main"], cwd=self.repo, check=True, capture_output=True)
        before = self.batch_claim_counts(fixture)
        drifted = tools.land("drift", {"1": echo})
        self.assertEqual((drifted["status"], drifted["outcome"], drifted["reason"]),
                         ("closed", "invalidated", "base_drift"))
        self.assertEqual([item["branch"] for item in tools.record("drift")["sources"]], ["dbsctr/test/s5"])
        self.assertEqual(self.batch_claim_counts(fixture), before)

        # An outsider advancing the landing ref is never reinterpreted as an owned result.
        tools.create("outside")
        tools.freeze("outside", tools.selection("s7", "s8"))
        tools.land("outside", {"0": echo})
        owned = tools.git("outside", "rev-parse", "HEAD")
        tools.git("outside", "commit", "--allow-empty", "-m", "outside writer")
        advanced = tools.git("outside", "rev-parse", "HEAD")
        outside = tools.land("outside", {"1": echo})
        self.assertEqual((outside["status"], outside["outcome"], outside["reason"]),
                         ("closed", "invalidated", "tip_advanced"))
        self.assertEqual((tools.git("outside", "rev-parse", "HEAD"),
                          [item["merge"] for item in tools.record("outside")["sources"]]), (advanced, [owned]))

        # Schema 3 is outside the previous reader's schemas 1 and 2. Ordinary writers refuse it too.
        self.assertEqual(tools.record("outside")["schema_version"], 3)
        for arguments in (("batch-integrate", "--batch-id", "outside", "--source", "dbsctr/test/s7", "--manual"),
                          ("batch-integrate", "--batch-id", "outside", "--source", "dbsctr/test/s8", "--preview"),
                          ("batch-integrate", "--batch-id", "outside", "--recover-local")):
            self.assertIn("claimed batch custody refuses ordinary integration", run(
                self.repo, *arguments, env=fixture.env, ok=False).stderr)

        # Malformed, oversized or unsupported custody is refused without being replaced.
        tools.create("malformed")
        tools.freeze("malformed", tools.selection("s9", "s10"))
        checkpoint = fixture.claims / "malformed/checkpoints/1.json"
        valid = checkpoint.read_bytes()
        for payload, message in (
                (b'{"schema_version": 1', "claim checkpoint is malformed"),
                (b'{"schema_version": 1, "schema_version": 1}', "claim checkpoint is malformed"),
                (json.dumps({**json.loads(valid), "extra": 1}).encode(), "claim checkpoint is invalid"),
                (json.dumps({**json.loads(valid), "schema_version": 3}).encode(), "claim checkpoint is invalid"),
                (json.dumps({**json.loads(valid), "schema_version": 1}).encode(), "checkpoint does not match"),
                (b" " * (1024 * 1024 + 1), "claim checkpoint is too large"),
        ):
            checkpoint.write_bytes(payload)
            before = tools.custody("malformed")
            self.assertIn(message, tools.land("malformed", {"0": echo}, ok=False).stderr)
            self.assertIn(message, self.batch_claim(
                fixture, {"op": "status", "batch_id": "malformed"}, ok=False).stderr)
            self.assertEqual(tools.custody("malformed"), before)
        checkpoint.unlink()
        self.assertIn("claim checkpoint is missing", tools.land("malformed", {"0": echo}, ok=False).stderr)
        tools.keep(checkpoint, valid)
        marker = [path for path in (fixture.claims / "markers").glob("*.json")
                  if json.loads(path.read_text())["batch_id"] == "malformed"][0]
        kept = marker.read_bytes()
        marker.write_bytes(b"[]")
        self.assertIn("claim marker is invalid", self.batch_claim(fixture, {"op": "view"}, ok=False).stderr)
        self.assertEqual(marker.read_bytes(), b"[]")
        tools.keep(marker, kept)
        marker.chmod(0o644)
        self.assertIn("claim marker is unsafe", self.batch_claim(fixture, {"op": "view"}, ok=False).stderr)
        marker.unlink()
        marker.symlink_to(checkpoint)
        self.assertIn("claim marker is unsafe",
                      self.batch_claim(fixture, {"op": "view"}, ok=False).stderr)
        self.assertTrue(marker.is_symlink())
        marker.unlink()
        tools.keep(marker, kept)
        self.assertEqual(tools.status("malformed")["status"], "open")
        self.assertEqual(tools.moves("malformed"), [])
        tools.land("malformed", {"0": echo})
        held = tools.custody("malformed")

        def untouched():
            """Only the tampered marker differs: no record, ref, evidence call or writer call."""
            after = tools.custody("malformed")
            records = lambda custody: [item for item in custody[1] if not item[0].startswith("markers/")]
            self.assertEqual((after[0], records(after), after[2], after[3]),
                             (held[0], records(held), held[2], held[3]))

        # Exclusive ownership is rechecked before an effect. A corrupt, lost or foreign marker
        # holds the next member without asking for evidence or moving the ref.
        foreign = json.dumps({**json.loads(kept), "generation": 2}, sort_keys=True).encode() + b"\n"
        for payload, message in ((b"[]", "claim marker is invalid"), (None, "claim marker is missing"),
                                 (foreign, "claim marker is held by another owner")):
            if payload is None:
                marker.unlink()
            else:
                tools.keep(marker, payload)
            self.assertIn(message, tools.land("malformed", {"1": echo}, ok=False).stderr)
            self.assertEqual(marker.read_bytes() if marker.exists() else None, payload)
            untouched()
        self.assertEqual([item["branch"] for item in tools.record("malformed")["sources"]],
                         ["dbsctr/test/s9"])
        tools.keep(marker, kept)
        landed = tools.land("malformed", {"1": echo})
        self.assertEqual((landed["status"], landed["claim"]), ("landed", "closed"))
        self.assertEqual([item["branch"] for item in tools.record("malformed")["sources"]],
                         ["dbsctr/test/s9", "dbsctr/test/s10"])
        self.assertEqual(len(tools.moves("malformed")), 2)
        self.assertEqual(tools.markers(), [])

        # A slow producer returns to a changed world. Nothing tested against the old surroundings
        # is authorized: the claim closes, or holds, before any record, evidence retry or ref move.
        def marker_of(batch):
            """The first exclusive marker of one claim."""
            return [path for path in (fixture.claims / "markers").glob("*.json")
                    if json.loads(path.read_text())["batch_id"] == batch][0]

        def advance_base(_batch):
            (self.repo / "tracked.txt").write_text("base moved during evidence\n")
            subprocess.run(["git", "commit", "-am", "outside base advance"], cwd=self.repo, check=True,
                           capture_output=True)
            subprocess.run(["git", "push", "origin", "main"], cwd=self.repo, check=True, capture_output=True)

        def during_gate(batch, members, change):
            """Start one landing, change the world while the producer waits, then let it qualify."""
            tools.create(batch)
            tools.freeze(batch, tools.selection(*members))
            calls = self.batch_claim_counts(fixture)[0]
            with tools.observing(batch, {"0": echo}) as process:
                change(batch)
            output, error = process.communicate(timeout=15)
            return process.returncode, json.loads(output) if output else None, error, calls

        for batch, members, change, reason in (
                ("later", ("s13", "s14"), lambda _batch: self.batch_claim_advance(fixture, "s14"),
                 "member_changed"),
                ("current", ("s15", "s16"), lambda _batch: self.batch_claim_advance(fixture, "s15"),
                 "member_changed"),
                ("ineligible", ("s17",), lambda _batch: (fixture.records / "s17.json").unlink(),
                 "member_ineligible"),
                ("tip", ("s13",), lambda name: tools.git(
                    name, "commit", "--allow-empty", "-m", "outside writer"), "tip_advanced"),
                ("base", ("s13",), advance_base, "base_drift"),
        ):
            code, result, _error, calls = during_gate(batch, members, change)
            self.assertEqual((code, result["status"], result["outcome"], result["reason"]),
                             (0, "closed", "invalidated", reason))
            self.assertEqual((tools.moves(batch), tools.records(batch, "qualifications"),
                              tools.records(batch, "authorizations"), tools.record(batch)["sources"],
                              self.batch_claim_counts(fixture)[0]), ([], [], [], [], calls + 1))
            self.assertEqual([item["outcome"] for item in tools.records(batch, "resolutions")],
                             ["invalidated"])
        self.assertEqual(tools.git("tip", "show", "-s", "--format=%s", "HEAD"), "outside writer")

        # Lost ownership during the same wait holds instead: nothing closes, lands or is asked again.
        saved = {}

        def lose(batch):
            saved["path"], saved["bytes"] = marker_of(batch), marker_of(batch).read_bytes()
            saved["path"].unlink()

        code, result, error, calls = during_gate("marker", ("s13",), lose)
        self.assertEqual((code, result), (1, None))
        self.assertIn("claim marker is missing", error)
        self.assertEqual((tools.status("marker")["status"], tools.moves("marker"),
                          tools.records("marker", "qualifications"), self.batch_claim_counts(fixture)[0]),
                         ("open", [], [], calls + 1))
        tools.keep(saved["path"], saved["bytes"])
        self.assertEqual(tools.land("marker", {"0": echo})["status"], "landed")

        # No gate creates no selection. An unreadable observation retains only the selected pair.
        tools.create("absent")
        frozen = tools.freeze("absent", tools.selection("s11"))
        before = tools.custody("absent")
        self.assertEqual(tools.land("absent", None), {"batch_id": "absent", "status": "unavailable"})
        self.assertEqual(tools.custody("absent"), before)
        self.assertEqual(tools.trials().count(fixture.heads["s11"]), 1)
        self.assertEqual(tools.land("absent", {"0": None})["status"], "unavailable")
        candidate, pin = tools.pair("absent", frozen)
        x = tools.git("absent", "rev-parse", pin)
        self.assertEqual(json.loads(candidate.read_text())["tested_oid"], x)
        selected = tools.custody("absent")
        self.assertEqual((selected[0], selected[3]), (before[0], (before[3][0] + 1, before[3][1])))
        # The retained selection is its witness, the candidate record and the ref; nothing else.
        witness = tools.witness("absent", frozen)
        self.assertEqual(sorted(row for row in selected[1] if row not in before[1]),
                         sorted([(str(item.relative_to(fixture.claims)), item.read_bytes())
                                 for item in (candidate, witness)]))
        self.assertEqual(set(selected[2].splitlines()), {*before[2].splitlines(), f"{x} {pin}"})

        def retained():
            """Batch bytes, records, refs and writer calls are unchanged; only the gate was asked."""
            after = tools.custody("absent")
            self.assertEqual((after[:3], after[3][1]), (selected[:3], selected[3][1]))

        for rule in ({"reply": {"binding": {}}}, {"reply": "unreadable"},
                     {"echo": True, "duplicate": ["linux/test"]}):
            self.assertIn(tools.land("absent", {"0": rule})["status"], ("unavailable", "waiting"))
            retained()
        for changed in ({"policy": {"landing": "elsewhere"}}, {"plan": fixture.plan[:1]}):
            self.assertIn("claim policy or check plan changed",
                          tools.land("absent", {"0": echo}, ok=False, **changed).stderr)
            retained()
        self.assertEqual(tools.land("absent", {"0": echo})["tip"], x)
        self.assertNotIn("rnd/batch/", subprocess.check_output(["git", "show-ref"], cwd=fixture.bare, text=True))

        # Unclaimed preview, recovery and composition are unchanged in the same repository.
        tools.create("plain")
        preview = json.loads(run(self.repo, "batch-integrate", "--batch-id", "plain", "--source",
                                 "dbsctr/test/s12", "--preview", env=fixture.env).stdout)
        applied = json.loads(run(self.repo, "batch-integrate", "--batch-id", "plain", "--source", "dbsctr/test/s12",
                                 "--expected-preview-digest", preview["preview_digest"], env=fixture.env).stdout)
        self.assertEqual([item["branch"] for item in applied["sources"]], ["dbsctr/test/s12"])
        recovered = run(self.repo, "batch-integrate", "--batch-id", "plain", "--recover-local", env=fixture.env)
        self.assertEqual((json.loads(recovered.stdout)["recovery"], tools.status("plain")["status"],
                          tools.record("plain")["schema_version"]), ("no_pending", "unclaimed", 2))

    def test_batch_frozen_claim_post_merge_guards(self):
        fixture = self.batch_claim_fixture("p1", "p2", "p3", "p4", "p5", "p6")
        tools = self.batch_claim_tools(fixture)
        echo = {"echo": True}
        failed = {"echo": True, "check": {"linux/test": {"conclusion": "failure"}}}

        def marker_of(batch):
            return [path for path in (fixture.claims / "markers").glob("*.json")
                    if json.loads(path.read_text())["batch_id"] == batch][0]

        # 1. Pending recovery must hold if a source marker is missing or tampered.
        tools.create("rec")
        tools.freeze("rec", tools.selection("p1", "p2"))
        killed = tools.land("rec", {"0": echo}, ok=False, phase="after")
        self.assertEqual(killed.returncode, -9)
        marker = marker_of("rec")
        kept = marker.read_bytes()
        marker.unlink()
        self.assertIn("claim marker is missing", tools.land("rec", None, ok=False).stderr)
        self.assertTrue(tools.file("rec", ".pending").exists())
        self.assertEqual(tools.record("rec")["sources"], [])
        tools.keep(marker, kept)
        self.assertEqual(tools.land("rec", None)["recovery"], "reconciled")

        # 2. Failed evidence after drift must invalidate (not blame member), and lost marker must hold.
        def during_failed(batch, members, change):
            tools.create(batch)
            tools.freeze(batch, tools.selection(*members))
            with tools.observing(batch, {"0": failed}) as process:
                change(batch)
            output, error = process.communicate(timeout=15)
            return process.returncode, json.loads(output) if output else None, error

        code, result, _error = during_failed("fdrift", ("p3",), lambda _b: self.batch_claim_advance(fixture, "p3"))
        self.assertEqual((code, result["status"], result["outcome"], result["reason"]),
                         (0, "closed", "invalidated", "member_changed"))

        saved = {}
        def lose(batch):
            saved["path"], saved["bytes"] = marker_of(batch), marker_of(batch).read_bytes()
            saved["path"].unlink()

        code, result, error = during_failed("fmarker", ("p4",), lose)
        self.assertEqual((code, result), (1, None))
        self.assertIn("claim marker is missing", error)
        self.assertEqual(tools.status("fmarker")["status"], "open")
        self.assertEqual(tools.records("fmarker", "resolutions"), [])
        tools.keep(saved["path"], saved["bytes"])
        self.assertEqual(tools.land("fmarker", {"0": failed})["outcome"], "failed")

        # 3. Deleted frozen branch on origin invalidates cleanly instead of crashing.
        tools.create("gone")
        tools.freeze("gone", tools.selection("p5"))
        subprocess.run(["git", "push", "origin", ":dbsctr/test/p5"], cwd=self.repo, check=True, capture_output=True)
        closed = tools.land("gone", {"0": echo})
        self.assertEqual((closed["status"], closed["outcome"], closed["reason"]),
                         ("closed", "invalidated", "member_changed"))

        # 4. Schema-3 batch record rejects extra fields and duplicate keys.
        tools.create("strict")
        tools.freeze("strict", tools.selection("p6"))
        record_path = tools.file("strict", ".json")
        original = record_path.read_bytes()
        extra = json.dumps({**json.loads(original), "unexpected": True}, sort_keys=True).encode() + b"\n"
        tools.keep(record_path, extra)
        self.assertIn("batch metadata is invalid", tools.land("strict", None, ok=False).stderr)
        dup = original.rstrip(b"\n")[:-1] + b',"batch_id":"strict"}\n'
        tools.keep(record_path, dup)
        self.assertIn("batch metadata is invalid", tools.land("strict", None, ok=False).stderr)
        tools.keep(record_path, original)

        # 5. Unresolved authorization reports unsettled in status.
        killed = tools.land("strict", {"0": echo}, ok=False, crash_after=[["batch_claim_store", 4]])
        self.assertEqual(killed.returncode, -9)
        self.assertEqual(tools.status("strict")["status"], "unsettled")
        self.assertEqual(tools.land("strict", None)["recovery"], "not_issued")

    def test_batch_frozen_claim_holds_unverifiable_state(self):
        """An unreadable remote is not a change, and a claimed record must stay owner-only."""
        fixture = self.batch_claim_fixture(*(f"u{number}" for number in range(1, 9)))
        tools = self.batch_claim_tools(fixture)
        echo = {"echo": True}

        # 1. A remote fault before any evidence holds: no gate call, record, move or release.
        tools.create("flaky")
        tools.freeze("flaky", tools.selection("u1", "u2"))
        before = tools.custody("flaky")
        held = {"batch_id": "flaky", "status": "unavailable", "position": 0, "reason": "fetch_failed"}
        for fault in ("fetch-fault:dbsctr/test/u1", "origin-down:dbsctr/test/u2", "fetch-fault:main"):
            self.assertEqual(tools.land("flaky", {"0": echo}, phase=fault), held)
        self.assertEqual((tools.custody("flaky"), tools.status("flaky")["status"]), (before, "open"))
        self.assertEqual(tools.trials(), [fixture.heads["u1"], fixture.heads["u2"]])
        self.assertEqual(tools.land("flaky", {"0": echo})["status"], "landed")

        # 2. A post-check fetch fault retains the candidate but no evidence of success.
        tools.create("slow")
        frozen = tools.freeze("slow", tools.selection("u3", "u4"))
        with tools.observing("slow", {"0": echo}) as process:
            fixture.phase.write_text("fetch-fault:dbsctr/test/u3")
        output, _error = process.communicate(timeout=15)
        fixture.phase.unlink()
        self.assertEqual((process.returncode, json.loads(output)), (
            0, {"batch_id": "slow", "status": "unavailable", "position": 0, "reason": "fetch_failed"}))
        self.assertEqual((tools.records("slow", "qualifications"), tools.records("slow", "authorizations"),
                          tools.moves("slow"), tools.status("slow")["status"]), ([], [], [], "open"))
        record, pin = tools.pair("slow", frozen)
        x = tools.requests()[-1]["tested_oid"]
        self.assertEqual((json.loads(record.read_text())["tested_oid"], tools.git("slow", "rev-parse", pin)), (x, x))
        self.assertEqual(tools.land("slow", {"0": echo})["tip"], x)
        self.assertEqual(tools.trials().count(fixture.heads["u3"]), 2)

        # 3. Only a confirmed change invalidates: a moved source stays member_changed when its fetch fails.
        tools.create("moved")
        tools.freeze("moved", tools.selection("u5", "u6"))
        self.batch_claim_advance(fixture, "u6")
        moved = tools.land("moved", {"0": echo}, phase="fetch-fault:dbsctr/test/u6")
        self.assertEqual((moved["status"], moved["outcome"], moved["reason"]),
                         ("closed", "invalidated", "member_changed"))

        # 4. A claimed record that is not owner-only is refused without touching custody.
        tools.create("exposed")
        tools.freeze("exposed", tools.selection("u7"))
        record_path = tools.file("exposed", ".json")
        original = record_path.read_bytes()
        before = tools.custody("exposed")

        def refused(message):
            self.assertIn(message, tools.land("exposed", {"0": echo}, ok=False).stderr)
            self.assertIn(message, self.batch_claim(
                fixture, {"op": "status", "batch_id": "exposed"}, ok=False).stderr)

        for mode in (0o640, 0o660, 0o604):
            record_path.chmod(mode)
            refused("batch metadata is unsafe")
        tools.keep(record_path, original)
        os.link(record_path, fixture.sandbox / "linked-record")
        refused("batch metadata is unsafe")
        (fixture.sandbox / "linked-record").unlink()
        self.assertEqual(tools.custody("exposed"), before)
        self.assertEqual(tools.status("exposed")["status"], "open")
        self.assertEqual(tools.land("exposed", {"0": echo})["status"], "landed")

        # 5. The stricter reader binds claimed custody only; an unclaimed record is read as before.
        tools.create("plain")
        tools.file("plain", ".json").chmod(0o644)
        self.assertEqual(tools.status("plain")["status"], "unclaimed")

    def test_batch_integration_creates_no_ff_merge_and_preview_is_ephemeral(self):
        bare = Path(self.temp.name) / "origin.git"
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        subprocess.run(["git", "branch", "-M", "main"], cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "main"], cwd=self.repo,
                       check=True, capture_output=True)
        records = self.repo / ".git/dbsctr/cycles"
        records.mkdir(parents=True)
        for number in (1, 2):
            branch = f"dbsctr/test/cycle-{number}"
            subprocess.run(["git", "switch", "-c", branch, "main"], cwd=self.repo,
                           check=True, capture_output=True)
            (self.repo / f"source-{number}.txt").write_text(f"source {number}\n")
            subprocess.run(["git", "add", f"source-{number}.txt"], cwd=self.repo, check=True)
            subprocess.run(["git", "commit", "-m", f"source {number}"], cwd=self.repo,
                           check=True, capture_output=True)
            sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                                 check=True, capture_output=True).stdout.strip()
            subprocess.run(["git", "push", "origin", branch], cwd=self.repo,
                           check=True, capture_output=True)
            (records / f"cycle-{number}.json").write_text(json.dumps({
                "state": "completed", "delivery_intent": "draft_pr",
                "delivery": {"branch": branch, "published_feature_head": sha},
            }))
        subprocess.run(["git", "switch", "main"], cwd=self.repo, check=True, capture_output=True)
        env = {**isolated_env(), "HOME": str(Path(self.temp.name) / "home")}
        created = json.loads(run(
            self.repo, "batch-create", "--batch-id", "batch-1",
            "--github-account", "owner", "--github-repository", "owner/repo", env=env,
        ).stdout)
        integrated = json.loads(run(
            self.repo, "batch-integrate", "--manual", "--batch-id", "batch-1",
            "--source", "dbsctr/test/cycle-1", env=env,
        ).stdout)
        merge = integrated["sources"][0]["merge"]
        parents = subprocess.run(
            ["git", "show", "-s", "--format=%P", merge], cwd=self.repo,
            text=True, check=True, capture_output=True,
        ).stdout.split()
        self.assertEqual(len(parents), 2)
        preview = json.loads(run(
            self.repo, "batch-integrate", "--batch-id", "batch-1",
            "--source", "dbsctr/test/cycle-2", "--preview", env=env,
        ).stdout)
        self.assertTrue(preview["preview"])
        worktrees = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=self.repo,
                                   text=True, check=True, capture_output=True).stdout
        self.assertNotIn("dbsctr-batch-batch-1-", worktrees)
        duplicate = run(
            self.repo, "batch-integrate", "--manual", "--batch-id", "batch-1",
            "--source", "dbsctr/test/cycle-1", env=env, ok=False,
        )
        self.assertIn("already integrated", duplicate.stderr)
        batch_worktree = Path(created["worktree"])
        (batch_worktree / "unrecorded.txt").write_text("unrecorded\n")
        subprocess.run(["git", "add", "unrecorded.txt"], cwd=batch_worktree, check=True)
        subprocess.run(["git", "commit", "-m", "unrecorded"], cwd=batch_worktree,
                       check=True, capture_output=True)
        unrecorded = run(
            self.repo, "batch-publish", "--batch-id", "batch-1", "--confirm", "batch-1",
            env=env, ok=False,
        )
        self.assertIn("batch tip is not the recorded merge history", unrecorded.stderr)
        subprocess.run(["git", "worktree", "remove", "--force", created["worktree"]],
                       cwd=self.repo, check=True, capture_output=True)

        # Each call is a new CLI process. The digest survives without a preview record.
        exact = json.loads(run(
            self.repo, "batch-create", "--batch-id", "pinned",
            "--github-account", "owner", "--github-repository", "owner/repo", env=env,
        ).stdout)
        tree = Path(exact["worktree"])
        record = records.parent / "batches/pinned.json"
        initial = record.read_bytes()
        a, b = "dbsctr/test/cycle-1", "dbsctr/test/cycle-2"
        command = ("batch-integrate", "--batch-id", "pinned")
        ordered_args = ("--source", a, "--source", b)
        def preview():
            return json.loads(run(self.repo, *command, *ordered_args, "--preview", env=env).stdout)
        pinned = preview()
        self.assertEqual(preview()["preview_digest"], pinned["preview_digest"])
        self.assertEqual(record.read_bytes(), initial)
        expected = ("--expected-preview-digest", pinned["preview_digest"])
        def refs():
            return subprocess.check_output(["git", "show-ref", "--heads"], cwd=self.repo, text=True)
        def refusal(args, message):
            before = refs()
            out = run(self.repo, *command, *args, env=env, ok=False)
            self.assertIn(message, out.stderr)
            self.assertEqual(refs(), before)
            self.assertEqual(record.read_bytes(), initial)
            self.assertEqual(subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=tree, text=True), "")
        refusal(ordered_args, "requires --expected-preview-digest")
        refusal(("--source", b, "--source", a, *expected), "preview input drifted")
        refusal((*ordered_args, "--expected-preview-digest", "0"*64), "preview input drifted")
        refusal((*ordered_args, "--expected-preview-digest", "invalid"), "64-character")

        # Simulate authority changes only in the bare fixture, then restore them.
        primary = subprocess.check_output(["git", "rev-parse", "main"], cwd=self.repo, text=True).strip()
        first = subprocess.check_output(["git", "rev-parse", a], cwd=self.repo, text=True).strip()
        second = subprocess.check_output(["git", "rev-parse", b], cwd=self.repo, text=True).strip()
        (bare / "objects/info/alternates").write_text(str(self.repo / ".git/objects") + "\n")
        def bare_ref(ref, oid):
            subprocess.run(["git", "--git-dir", str(bare), "update-ref", ref, oid],
                           cwd=self.repo, check=True, capture_output=True)
        bare_ref("refs/heads/main", first)
        refusal((*ordered_args, *expected), "preview input drifted")
        bare_ref("refs/heads/main", primary)
        b_record = records / "cycle-2.json"
        b_original = b_record.read_bytes()
        replacement = json.loads(b_original)
        replacement["delivery"]["published_feature_head"] = first
        bare_ref("refs/heads/" + b, first)
        b_record.write_text(json.dumps(replacement))
        refusal((*ordered_args, *expected), "preview input drifted")
        bare_ref("refs/heads/" + b, second)
        b_record.write_bytes(b_original)

        alternate_batch = json.loads(run(
            self.repo, "batch-create", "--batch-id", "other", "--github-account", "owner",
            "--github-repository", "owner/repo", env=env,
        ).stdout)
        self.assertEqual(alternate_batch["base"], primary)
        wrong_batch = run(self.repo, "batch-integrate", "--batch-id", "other", *ordered_args,
                          *expected, env=env, ok=False)
        self.assertIn("preview input drifted", wrong_batch.stderr)

        land = json.loads(run(self.repo, *command, *ordered_args, *expected, env=env).stdout)
        self.assertEqual([row["sha"] for row in land["sources"]], [first, second])
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tree, text=True).strip()
        self.assertEqual(head, land["sources"][-1]["merge"])
        self.assertEqual(subprocess.check_output(
            ["git", "reflog", "-1", "--format=%gs"], cwd=tree, text=True).strip(),
            "merge " + head + ": Fast-forward")
        applied = record.read_bytes()
        stale = run(self.repo, *command, *ordered_args, *expected, env=env, ok=False)
        self.assertIn("preview input drifted", stale.stderr)
        self.assertEqual(record.read_bytes(), applied)

        # A crash may leave a native merge but no batch acknowledgement.
        ordered = json.loads(run(
            self.repo, "batch-create", "--batch-id", "ordered-recovery",
            "--github-account", "owner", "--github-repository", "owner/repo", env=env,
        ).stdout)
        ordered_tree = Path(ordered["worktree"])
        subprocess.run(["git", "merge", "--no-ff", "--no-edit", "dbsctr/test/cycle-2"],
                       cwd=ordered_tree, check=True, capture_output=True)
        reverse = run(self.repo, "batch-integrate", "--manual", "--batch-id", "ordered-recovery",
                      "--source", "dbsctr/test/cycle-1", "--source", "dbsctr/test/cycle-2",
                      env=env, ok=False)
        self.assertIn("batch tip is not the recorded merge history", reverse.stderr)
        self.assertFalse((ordered_tree / "source-1.txt").exists())

        resumable = json.loads(run(
            self.repo, "batch-create", "--batch-id", "prefix-recovery",
            "--github-account", "owner", "--github-repository", "owner/repo", env=env,
        ).stdout)
        resume_tree = Path(resumable["worktree"])
        subprocess.run(["git", "merge", "--no-ff", "--no-edit", "dbsctr/test/cycle-1"],
                       cwd=resume_tree, check=True, capture_output=True)
        exact = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=resume_tree, text=True).strip()
        resumed = json.loads(run(
            self.repo, "batch-integrate", "--manual", "--batch-id", "prefix-recovery",
            "--source", "dbsctr/test/cycle-1", "--source", "dbsctr/test/cycle-2", env=env,
        ).stdout)
        self.assertEqual([row["branch"] for row in resumed["sources"]],
                         ["dbsctr/test/cycle-1", "dbsctr/test/cycle-2"])
        self.assertEqual(resumed["sources"][0]["merge"], exact)


        conflict = json.loads(run(
            self.repo, "batch-create", "--batch-id", "conflict-atomic",
            "--github-account", "owner", "--github-repository", "owner/repo", env=env,
        ).stdout)
        conflict_tree = Path(conflict["worktree"])
        for number in (1, 2):
            branch = f"dbsctr/test/conflict-{number}"
            source_tree = Path(self.temp.name) / f"conflict-source-{number}"
            subprocess.run(["git", "worktree", "add", "-b", branch, str(source_tree), "main"],
                           cwd=self.repo, check=True, capture_output=True)
            (source_tree / "conflicting.txt").write_text(f"source {number}\n")
            subprocess.run(["git", "add", "conflicting.txt"], cwd=source_tree, check=True)
            subprocess.run(["git", "commit", "-m", f"conflict {number}"], cwd=source_tree,
                           check=True, capture_output=True)
            sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source_tree, text=True).strip()
            subprocess.run(["git", "push", "origin", branch], cwd=source_tree, check=True, capture_output=True)
            (records / f"conflict-{number}.json").write_text(json.dumps({
                "state": "completed", "delivery_intent": "draft_pr",
                "delivery": {"branch": branch, "published_feature_head": sha},
            }))
        (source_tree / "dirty-sibling.txt").write_text("preserve me")
        def protected_fixture_refs():
            return subprocess.check_output(
                ["git", "show-ref", "--heads"], cwd=self.repo, text=True
            )
        before = protected_fixture_refs()
        conflict_args = ("batch-integrate", "--manual", "--batch-id", "conflict-atomic",
                         "--source", "dbsctr/test/conflict-1", "--source", "dbsctr/test/conflict-2")
        rejected = run(self.repo, *conflict_args, env=env, ok=False)
        self.assertIn("batch trial merge conflict", rejected.stderr)

        # Preserve a real conflict and its index, but force stdout-only
        # diagnostics. Also distinguish a non-conflict error whose stderr
        # happens to contain the word conflict.
        real_git = shutil.which("git")
        shim_dir = Path(self.temp.name) / "batch-output-control"
        shim_dir.mkdir()
        shim = shim_dir / "git"
        nonconflict = shim_dir / "force-nonconflict"
        shim.write_text(f"""#!{sys.executable}
import os, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
if args[:3] == ["merge", "--no-ff", "--no-edit"]:
    if Path({str(nonconflict)!r}).exists():
        sys.stderr.write("conflict private-sentinel-not-for-output\\n")
        sys.exit(2)
    result = subprocess.run([{real_git!r}, *args], capture_output=True)
    sys.stdout.buffer.write(result.stdout + result.stderr)
    sys.exit(result.returncode)
os.execv({real_git!r}, [{real_git!r}, *args])
""")
        shim.chmod(0o700)
        shim_env = {**env, "PATH": str(shim_dir) + os.pathsep + env["PATH"]}
        stdout_only = run(self.repo, *conflict_args, env=shim_env, ok=False)
        self.assertEqual(stdout_only.stderr, rejected.stderr)
        self.assertEqual(protected_fixture_refs(), before)
        nonconflict.touch()
        unrelated = run(self.repo, *conflict_args, env=shim_env, ok=False)
        self.assertIn("batch trial merge failed without unmerged entries", unrelated.stderr)
        self.assertNotIn("private-sentinel-not-for-output", unrelated.stderr)
        self.assertEqual(protected_fixture_refs(), before)
        self.assertEqual(subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=conflict_tree, text=True), "")
        self.assertEqual((source_tree / "dirty-sibling.txt").read_text(), "preserve me")
        self.assertFalse((conflict_tree / "conflicting.txt").exists())

        drift = json.loads(run(
            self.repo, "batch-create", "--batch-id", "trial-drift",
            "--github-account", "owner", "--github-repository", "owner/repo", env=env,
        ).stdout)
        drift_tree = Path(drift["worktree"])
        changing = Path(self.temp.name) / "moving-source"
        moving = "dbsctr/test/cycle-2"
        subprocess.run(["git", "worktree", "add", str(changing), moving],
                       cwd=self.repo, check=True, capture_output=True)
        (changing / "source-2.txt").write_text("advanced during trial")
        subprocess.run(["git", "commit", "-am", "advance fixture source"], cwd=changing,
                       check=True, capture_output=True)
        advanced = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=changing, text=True).strip()
        (bare / "objects/info/alternates").write_text(str(self.repo / ".git/objects") + "\n")
        hook = self.repo / ".git/hooks/pre-merge-commit"
        hook.write_text(
            "#!/bin/sh\n"
            'git --git-dir="$FIXTURE_BARE" update-ref refs/heads/dbsctr/test/cycle-2 "$FIXTURE_ADVANCED"\n'
        )
        hook.chmod(0o700)
        try:
            before = protected_fixture_refs()
            drifted = run(self.repo, "batch-integrate", "--manual", "--batch-id", "trial-drift",
                          "--source", moving, ok=False,
                          env={**env, "FIXTURE_BARE": str(bare), "FIXTURE_ADVANCED": advanced})
            self.assertIn("batch source drifted", drifted.stderr)
            self.assertEqual(protected_fixture_refs(), before)
            self.assertEqual(subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=drift_tree, text=True), "")
            self.assertEqual((source_tree / "dirty-sibling.txt").read_text(), "preserve me")
        finally:
            hook.unlink()

    def test_batch_finalize_closes_admission_and_requires_current_dvc_evidence(self):
        managed = Path(self.temp.name) / "batch-managed"
        managed.mkdir()
        controller = managed / "dbsctrctl"
        shutil.copy2(SCRIPT, controller)
        shutil.copy2(CORE_SCRIPT, managed / "dbsctrctl_core.py")
        adapter = managed / "dbsctr-project-graphify"
        adapter.write_text(
            "#!/bin/sh\nset -eu\ntest \"$1\" = --output-dir\nmkdir -p \"$2\"\n"
            "printf 'Built from commit: `%s`\\n' \"$(git rev-parse HEAD)\" > \"$2/GRAPH_REPORT.md\"\n"
            "printf '{\"schema_version\":1}\\n' > \"$2/manifest.json\"\n"
            "printf 'stages: {}\\n' > \"$2/dvc.yaml\"\n"
            "printf 'stale\\n' > \"$2/graph.receipt.json\"\n"
        )
        adapter.chmod(0o755)
        selection = {
            "version": "0.9.50",
            "adapter_contract": "dbsctr-project-graphify-v1",
            "adapter_sha256": hashlib.sha256(adapter.read_bytes()).hexdigest(),
        }
        archive = self.repo / ".git/dbsctr/graphify/adapters"
        archive.mkdir(parents=True)
        snapshot = archive / selection["adapter_sha256"]
        shutil.copy2(adapter, snapshot)
        snapshot.chmod(0o700)
        graph = self.repo / "graphify-out"
        graph.mkdir()
        (graph / "GRAPH_REPORT.md").write_text("old report\n")
        (graph / "manifest.json").write_text("{}\n")
        subprocess.run(["git", "add", "graphify-out"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "graph baseline"], cwd=self.repo,
                       check=True, capture_output=True)
        bare = Path(self.temp.name) / "graph-origin.git"
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        subprocess.run(["git", "branch", "-M", "main"], cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=self.repo, check=True)
        subprocess.run(["git", "push", "-u", "origin", "main"], cwd=self.repo,
                       check=True, capture_output=True)
        branch = "dbsctr/test/graph-source"
        subprocess.run(["git", "switch", "-c", branch], cwd=self.repo, check=True, capture_output=True)
        (self.repo / "source.txt").write_text("source\n")
        subprocess.run(["git", "add", "source.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "source"], cwd=self.repo,
                       check=True, capture_output=True)
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                             check=True, capture_output=True).stdout.strip()
        subprocess.run(["git", "push", "origin", branch], cwd=self.repo, check=True, capture_output=True)
        records = self.repo / ".git/dbsctr/cycles"
        records.mkdir(parents=True)
        (records / "graph-source.json").write_text(json.dumps({
            "state": "completed", "delivery_intent": "draft_pr",
            "delivery": {"branch": branch, "published_feature_head": sha},
            "applicability_plan": {"graphify": selection},
        }))
        subprocess.run(["git", "switch", "main"], cwd=self.repo, check=True, capture_output=True)
        env = {**isolated_env(), "HOME": str(Path(self.temp.name) / "graph-home")}
        batch_path = self.repo / ".git/dbsctr/batches/graph-batch.json"
        run(self.repo, "batch-create", "--batch-id", "graph-batch",
            "--github-account", "owner", "--github-repository", "owner/repo", env=env,
            script=controller)
        created_metadata = batch_path.read_text()
        run(self.repo, "batch-integrate", "--manual", "--batch-id", "graph-batch", "--source", branch,
            env=env, script=controller)
        batch_path.write_text(created_metadata)
        recovered = json.loads(run(
            self.repo, "batch-integrate", "--manual", "--batch-id", "graph-batch", "--source", branch,
            env=env, script=controller).stdout)
        self.assertEqual(recovered["sources"][0]["sha"], sha)
        plain_branch = "dbsctr/test/plain-source"
        subprocess.run(["git", "switch", "-c", plain_branch], cwd=self.repo, check=True, capture_output=True)
        (self.repo / "plain.txt").write_text("plain\n")
        subprocess.run(["git", "add", "plain.txt"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "plain"], cwd=self.repo, check=True, capture_output=True)
        plain_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True,
                                   check=True, capture_output=True).stdout.strip()
        subprocess.run(["git", "push", "origin", plain_branch], cwd=self.repo, check=True, capture_output=True)
        (records / "plain-source.json").write_text(json.dumps({
            "state": "completed", "delivery_intent": "draft_pr",
            "delivery": {"branch": plain_branch, "published_feature_head": plain_sha},
        }))
        subprocess.run(["git", "switch", "main"], cwd=self.repo, check=True, capture_output=True)
        mixed = run(self.repo, "batch-integrate", "--manual", "--batch-id", "graph-batch",
                    "--source", plain_branch, env=env, ok=False, script=controller)
        self.assertIn("Graphify selection changed", mixed.stderr)
        integrated_metadata = batch_path.read_text()
        batch_worktree = Path(recovered["worktree"])
        batch_graph = batch_worktree / "graphify-out"
        before = {path.relative_to(batch_graph): path.read_bytes()
                  for path in batch_graph.rglob("*") if path.is_file()}
        tools = Path(self.temp.name) / "batch-tools"
        tools.mkdir()
        fake_git = tools / "git"
        fake_git.write_text(
            "#!/bin/sh\nif [ \"${1:-}\" = commit ]; then\n"
            "  printf 'forced commit failure\\n' >&2\n  exit 9\nfi\n"
            f'exec "{shutil.which("git")}" "$@"\n'
        )
        fake_git.chmod(0o755)
        failed = run(
            self.repo, "batch-finalize", "--batch-id", "graph-batch", ok=False,
            env={**env, "PATH": f"{tools}:{os.environ['PATH']}"}, script=controller,
        )
        self.assertIn("forced commit failure", failed.stderr)
        after = {path.relative_to(batch_graph): path.read_bytes()
                 for path in batch_graph.rglob("*") if path.is_file()}
        self.assertEqual(after, before)
        self.assertFalse(subprocess.run(
            ["git", "status", "--porcelain=v1"], cwd=batch_worktree, text=True,
            check=True, capture_output=True).stdout)
        finalized = json.loads(run(
            self.repo, "batch-finalize", "--batch-id", "graph-batch", env=env,
            script=controller).stdout)
        self.assertEqual(finalized["state"], "finalized")
        self.assertTrue(finalized["graph"]["requires_dvc_push"])
        batch_path.write_text(integrated_metadata)
        recovered_graph = json.loads(run(
            self.repo, "batch-finalize", "--batch-id", "graph-batch", env=env,
            script=controller).stdout)
        self.assertEqual(recovered_graph["graph"]["commit"], finalized["graph"]["commit"])
        closed = run(self.repo, "batch-integrate", "--manual", "--batch-id", "graph-batch",
                     "--source", branch, env=env, ok=False, script=controller)
        self.assertIn("admission is closed", closed.stderr)
        blocked = run(self.repo, "batch-publish", "--batch-id", "graph-batch",
                      "--confirm", "graph-batch", env=env, ok=False, script=controller)
        self.assertIn("DVC push evidence", blocked.stderr)
        run(self.repo, "batch-record-dvc-push", "--batch-id", "graph-batch",
            "--head", finalized["graph"]["commit"], "--evidence", "approved dvc push", env=env,
            script=controller)
        metadata = json.loads((self.repo / ".git/dbsctr/batches/graph-batch.json").read_text())
        self.assertEqual(metadata["dvc_push"]["head"], finalized["graph"]["commit"])
        subprocess.run(["git", "worktree", "remove", "--force", metadata["worktree"]],
                       cwd=self.repo, check=True, capture_output=True)

    def test_improvement_scope_claims_reject_overlapping_paths(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "improvement-scope"
        for worker, session, summary in (
            ("worker-1", "session-1", "Improve lifecycle helper"),
            ("worker-2", "session-2", "Improve supervisor policy"),
        ):
            run(self.repo, "improvement-claim", "--state-root", str(state),
                "--worker-id", worker, "--session-id", session, "--summary", summary,
                "--priority", "P1")
            run(self.repo, "improvement-update", "--state-root", str(state),
                "--worker-id", worker, "--state", "discovery", "--operator-confirm", worker,
                "--discovery-json", discovery_report())
        updated = json.loads(run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "implementing",
            "--cycle-id", "cycle-1",
            "--path", "dot_local/bin/executable_dbsctrctl",
        ).stdout)
        self.assertEqual(updated["paths"], ["dot_local/bin/executable_dbsctrctl"])
        conflict = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-2", "--state", "implementing",
            "--cycle-id", "cycle-2",
            "--path", "dot_local/bin", ok=False,
        )
        self.assertIn("scope conflicts", conflict.stderr)
        draft = run(
            self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "draft_pr", ok=False,
        )
        self.assertIn("invalid improvement transition", draft.stderr)

    def test_improvement_recovery_blocks_then_requires_retry_or_abandon(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "improvement-recovery"
        run(self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-1",
            "--summary", "Recover exact worker sessions", "--priority", "P1")
        run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "discovery",
            "--operator-confirm", "worker-1", "--workspace-id", "workspace-1",
            "--tab-id", "tab-1", "--pane-id", "pane-1", "--discovery-json", discovery_report())
        for attempt in range(1, 4):
            worker = json.loads(run(
                self.repo, "improvement-recover", "--state-root", str(state),
                "--worker-id", "worker-1", "--action", "failed",
            ).stdout)
            self.assertEqual(worker["recovery_attempts"], attempt)
        self.assertEqual(worker["state"], "blocked")
        retried = json.loads(run(
            self.repo, "improvement-recover", "--state-root", str(state),
            "--worker-id", "worker-1", "--action", "retry",
        ).stdout)
        self.assertEqual(retried["state"], "discovery")
        self.assertEqual(retried["recovery_attempts"], 0)
        abandoned = json.loads(run(
            self.repo, "improvement-recover", "--state-root", str(state),
            "--worker-id", "worker-1", "--action", "abandon",
        ).stdout)
        self.assertEqual(abandoned["state"], "abandoned")
        status = json.loads(run(
            self.repo, "improvement-status", "--state-root", str(state),
            "--worker-id", "worker-1",
        ).stdout)
        self.assertEqual(status["workers"], [abandoned])

    def test_improvement_forget_requires_exact_abandoned_worker(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "improvement-forget"
        summary = "Retire stale improvement history"
        claimed = json.loads(run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-1", "--summary", summary,
            "--priority", "P1",
        ).stdout)
        active = run(
            self.repo, "improvement-forget", "--state-root", str(state),
            "--worker-id", "worker-1", "--confirm", "worker-1", ok=False,
        )
        self.assertIn("only an abandoned improvement worker", active.stderr)
        run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "discovery",
            "--operator-confirm", "worker-1", "--discovery-json", discovery_report())
        run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "implementing",
            "--cycle-id", "cycle-1", "--path", "tracked.txt")
        run(self.repo, "improvement-update", "--state-root", str(state),
            "--worker-id", "worker-1", "--state", "abandoned")
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        connection.execute("insert into improvement_scope values ('worker-1', 'retained.txt')")
        connection.commit()
        connection.close()
        mismatch = run(
            self.repo, "improvement-forget", "--state-root", str(state),
            "--worker-id", "worker-1", "--confirm", "worker-2", ok=False,
        )
        self.assertIn("confirmation does not match", mismatch.stderr)
        forgotten = json.loads(run(
            self.repo, "improvement-forget", "--state-root", str(state),
            "--worker-id", "worker-1", "--confirm", "worker-1",
        ).stdout)
        self.assertEqual(forgotten, {"forgotten_worker_id": "worker-1"})
        self.assertEqual(json.loads(run(
            self.repo, "improvement-status", "--state-root", str(state),
        ).stdout), {"workers": []})
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        self.assertEqual(connection.execute("select count(*) from improvement_scope").fetchone()[0], 0)
        connection.close()
        replacement = json.loads(run(
            self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-2", "--session-id", "session-2", "--summary", summary,
            "--priority", "P1",
        ).stdout)
        self.assertEqual(replacement["opportunity_id"], claimed["opportunity_id"])

        run(self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-3", "--session-id", "session-3",
            "--summary", "Preserve closed improvement history", "--priority", "P1")
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        connection.execute("update improvement_workers set state='merged' where worker_id='worker-2'")
        connection.execute("update improvement_workers set state='closed' where worker_id='worker-3'")
        connection.commit()
        connection.close()
        for worker_id in ("worker-2", "worker-3"):
            protected = run(
                self.repo, "improvement-forget", "--state-root", str(state),
                "--worker-id", worker_id, "--confirm", worker_id, ok=False,
            )
            self.assertIn("only an abandoned improvement worker", protected.stderr)

    def test_improvement_write_rolls_back_failed_integrity(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "improvement-integrity-rollback"
        run(self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-1",
            "--summary", "Retain failed improvement writes")
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_improvement_rollback", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        with mock.patch.object(module, "ledger_integrity", side_effect=RuntimeError("forced integrity failure")):
            with self.assertRaisesRegex(RuntimeError, "forced integrity failure"):
                module.improvement_write(state, lambda connection: connection.execute(
                    "delete from improvement_workers where worker_id='worker-1'"))
        status = json.loads(run(
            self.repo, "improvement-status", "--state-root", str(state),
            "--worker-id", "worker-1",
        ).stdout)
        self.assertEqual(status["workers"][0]["worker_id"], "worker-1")

    def test_improvement_schema_install_rolls_back_as_one_transaction(self):
        run = historical_storage_fixture
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_improvement_schema", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        connection = sqlite3.connect(":memory:")
        connection.execute("create table ledger_meta (key text primary key, value text not null)")
        connection.execute("insert into ledger_meta values ('schema_version', '1')")
        connection.commit()

        def deny_scope(action, name, *_args):
            return sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_CREATE_TABLE and name == "improvement_scope" else sqlite3.SQLITE_OK

        connection.set_authorizer(deny_scope)
        with self.assertRaises(sqlite3.DatabaseError):
            module.ensure_improvement_schema(connection)
        connection.set_authorizer(None)
        tables = {row[0] for row in connection.execute(
            "select name from sqlite_master where type='table' and name like 'improvement_%'")}
        self.assertEqual(tables, set())
        self.assertIsNone(connection.execute(
            "select value from ledger_meta where key='improvement_schema'").fetchone())
        connection.close()

    def test_improvement_schema_migrates_existing_claims_to_p2(self):
        run = historical_storage_fixture
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_improvement_migration", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        connection = sqlite3.connect(":memory:")
        connection.executescript("""
            create table ledger_meta (key text primary key, value text not null);
            insert into ledger_meta values ('improvement_schema', '1');
            create table improvement_workers (
                worker_id text primary key, session_id text not null unique,
                opportunity_id text unique, summary text, state text not null,
                resume_state text not null, recovery_attempts integer not null default 0,
                workspace_id text, tab_id text, pane_id text, cycle_id text,
                pr_number integer, pr_url text, created_at integer not null,
                updated_at integer not null) without rowid;
            create table improvement_scope (
                worker_id text not null references improvement_workers(worker_id) on delete cascade,
                path text not null, primary key (worker_id,path)) without rowid;
        """)
        connection.execute(
            "insert into improvement_workers values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("worker-1", "session-1", "a" * 64, "Existing claim", "claimed", "claimed", 0,
             None, None, None, None, None, None, module.REVIEW_START_MS, module.REVIEW_START_MS))
        for index, state, resume_state in (
            (2, "discovery", "discovery"), (3, "implementing", "implementing"),
            (4, "draft_pr", "draft_pr"), (5, "blocked", "discovery"),
        ):
            connection.execute(
                "insert into improvement_workers values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (f"worker-{index}", f"session-{index}", f"{index:x}" * 64,
                 f"Existing {state}", state, resume_state, 0, None, None, None, None,
                 None, None, module.REVIEW_START_MS, module.REVIEW_START_MS))
        connection.commit()
        module.ensure_improvement_schema(connection)
        self.assertEqual(connection.execute(
            "select value from ledger_meta where key='improvement_schema'").fetchone(), ("5",))
        self.assertEqual(connection.execute(
            "select priority from improvement_workers where worker_id='worker-1'").fetchone(), ("P2",))
        self.assertEqual(connection.execute(
            "select distinct priority from improvement_workers where worker_id!='worker-1'"
        ).fetchall(), [("P1",)])
        self.assertEqual(connection.execute(
            "select authorization from improvement_workers where worker_id='worker-1'").fetchone(), ("none",))
        self.assertEqual(connection.execute(
            "select distinct authorization from improvement_workers where worker_id!='worker-1'"
        ).fetchall(), [("operator",)])
        self.assertEqual(connection.execute(
            "select distinct readiness from improvement_workers").fetchall(), [(None,)])
        self.assertEqual(connection.execute(
            "select distinct kind from improvement_workers").fetchall(), [("fix",)])
        module.improvement_integrity(connection)
        connection.close()

    def test_improvement_status_migrates_v1_ledger_under_lock(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "improvement-status-migration"
        run(self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-1",
            "--summary", "Migrate an existing queued claim")
        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        connection.execute("update ledger_meta set value='1' where key='improvement_schema'")
        connection.execute("alter table improvement_workers drop column priority")
        connection.execute("alter table improvement_workers drop column authorization")
        connection.execute("alter table improvement_workers drop column readiness")
        connection.execute("alter table improvement_workers drop column kind")
        connection.execute("alter table improvement_workers drop column measurement_plan")
        connection.execute("alter table improvement_workers drop column discovery_report")
        connection.execute("alter table improvement_workers drop column implementation_report")
        connection.commit()
        connection.close()
        status = json.loads(run(
            self.repo, "improvement-status", "--state-root", str(state),
            "--worker-id", "worker-1",
        ).stdout)
        self.assertEqual(status["workers"][0]["priority"], "P2")
        connection = sqlite3.connect(ledger)
        self.assertEqual(connection.execute(
            "select value from ledger_meta where key='improvement_schema'").fetchone(), ("5",))
        connection.close()

        state = Path(self.temp.name) / "improvement-status-migration-v3"
        run(self.repo, "improvement-claim", "--state-root", str(state),
            "--worker-id", "worker-1", "--session-id", "session-1",
            "--summary", "Migrate an authorized queued claim")
        ledger = state / "reviews/ledger.sqlite3"
        connection = sqlite3.connect(ledger)
        connection.execute("update ledger_meta set value='3' where key='improvement_schema'")
        connection.execute("alter table improvement_workers drop column readiness")
        connection.execute("alter table improvement_workers drop column kind")
        connection.execute("alter table improvement_workers drop column measurement_plan")
        connection.execute("alter table improvement_workers drop column discovery_report")
        connection.execute("alter table improvement_workers drop column implementation_report")
        connection.commit()
        connection.close()
        status = json.loads(run(
            self.repo, "improvement-status", "--state-root", str(state),
            "--worker-id", "worker-1",
        ).stdout)
        self.assertIsNone(status["workers"][0]["readiness"])
        connection = sqlite3.connect(ledger)
        self.assertEqual(connection.execute(
            "select value from ledger_meta where key='improvement_schema'").fetchone(), ("5",))
        connection.close()

    def test_provider_evaluation_derives_exact_five_cycle_report(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "provider-evaluation"
        activation = {"schema_version": 1, "provider_id": "openai", "model_id": "gpt-5.6-sol",
                      "agent_id": "build-gpt", "core_revision": "3.29",
                      "overlay_revision": "openai-2026-07-26"}
        availability = {name: "available" for name in (
            "delegation_count", "model_families", "error_classes", "token_total", "cost_total",
            "provider_ids", "model_ids", "agent_ids", "session_relation", "core_revisions",
            "overlay_revisions", "gate_failure_count", "gate_reopen_count", "remediation_round_count")}
        availability.update({"approval_count": "unavailable", "retry_count": "unavailable"})
        candidates = []
        for index in range(5):
            metrics = {"elapsed_ms": 100 + index, "gate_failure_count": 0,
                       "gate_reopen_count": 0, "remediation_round_count": 0}
            telemetry = {"schema_version": 2, "approval_count": "unavailable", "retry_count": "unavailable",
                         "delegation_count": 0, "model_families": ["gpt"], "error_classes": {"tool_error": 0},
                         "token_total": 10, "cost_total": 1, "provider_ids": ["openai"],
                         "model_ids": ["gpt-5.6-sol", "gpt-5.6-terra"],
                         "agent_ids": ["build-gpt", "builder-openai"],
                         "session_relation": "primary", "core_revisions": ["3.29"],
                         "overlay_revisions": ["openai-2026-07-26"], "gate_failure_count": 0,
                         "gate_reopen_count": 0, "remediation_round_count": 0,
                         "availability": availability, "attribution_status": "exact"}
            candidates.append({"schema_version": 1, "session_id": f"session-{index}",
                               "completed_at": str(1784073600000 + index), "method_revision": "3.27",
                               "context": "opencode_control_plane", "project_digest": "0" * 64,
                               "correlation_quality": "exact", "reviewed_status": "unreviewed",
                               "aggregates": {}, "snapshot": 1, "session_ceiling": 1,
                               "part_ceiling": 1, "database_digest": "1" * 64,
                               "cycles": [{"cycle_id": f"cycle-{index}", "state": "completed",
                                           "risk": "elevated", "delivery_intent": "deploy",
                                           "metrics": metrics, "harness_activation": activation}],
                               "telemetry": telemetry})
        receipt = {"schema_version": 1, "manifest_digest": "", "manifest_identity": {}, "sources": [{
            "source_id": "host", "capture_id": "c" * 24, "privacy_epoch_digest": "d" * 64,
            "pages": [{"schema_version": 1, "capture_id": "c" * 24, "cursor": 0, "limit": 5,
                       "continuation": None, "snapshot": 1, "session_ceiling": 1, "part_ceiling": 1,
                       "database_digest": "1" * 64, "exclusion_digest": None,
                       "query": {"after": None, "before": None, "method_revision": None,
                                 "cycle_id": None, "state": None, "context": None,
                                 "project_digest": None, "reviewed_status": None, "archive_only": False},
                       "digest": "e" * 64, "session_ids": [f"session-{index}" for index in range(5)],
                       "member_digests": [hashlib.sha256(json.dumps(
                           candidate, sort_keys=True, separators=(",", ":")
                       ).encode()).hexdigest() for candidate in candidates],
                       "candidates": candidates}],
        }]}
        page = receipt["sources"][0]["pages"][0]
        receipt["manifest_identity"] = {"filters": page["query"], "sources": [{
            "source_id": "host", "availability": "available",
            **{name: page[name] for name in ("capture_id", "snapshot", "session_ceiling", "part_ceiling",
                                              "database_digest", "exclusion_digest", "limit", "cursor",
                                              "continuation", "digest")},
        }]}
        receipt["manifest_digest"] = hashlib.sha256(json.dumps(
            receipt["manifest_identity"], sort_keys=True, separators=(",", ":")
        ).encode()).hexdigest()
        report_input = {"rubric": {"name": "provider-harness", "version": "1", "digest": "a" * 64},
                        "findings": ["No regression"], "recommendations": []}
        report = json.loads(run(
            self.repo, "provider-evaluation-save", "--state-root", str(state),
            "--receipt-json", json.dumps(receipt), "--report-json", json.dumps(report_input),
        ).stdout)
        self.assertRegex(report["report_id"], r"^[0-9a-f]{24}$")
        self.assertEqual([item["cycle_id"] for item in report["members"]],
                         [f"cycle-{index}" for index in range(5)])
        self.assertEqual(report["aggregates"]["elapsed_ms_median"], 102)
        self.assertEqual(report["aggregates"]["token_total"], 50)
        self.assertEqual(report["availability"]["token_total"], "available")
        self.assertEqual(report["confounders"], ["child_agent_distribution"])
        self.assertEqual(report["evidence"][0]["capture_id"], "c" * 24)
        replay = json.loads(run(
            self.repo, "provider-evaluation", "--state-root", str(state),
            "--report-id", report["report_id"],
        ).stdout)
        self.assertEqual(replay, report)
        duplicate = json.loads(run(
            self.repo, "provider-evaluation-save", "--state-root", str(state),
            "--receipt-json", json.dumps(receipt), "--report-json", json.dumps(report_input),
        ).stdout)
        self.assertEqual(duplicate, report)
        ledger = state / "reviews/ledger.sqlite3"
        with sqlite3.connect(ledger) as connection:
            connection.execute("UPDATE provider_evaluation_sources SET verified_at=?",
                               (int((time.time() - 9 * 24 * 60 * 60) * 1000),))
        quarantined = run(
            self.repo, "provider-evaluation", "--state-root", str(state),
            "--report-id", report["report_id"], ok=False,
        )
        self.assertIn("quarantined", quarantined.stderr)
        with sqlite3.connect(ledger) as connection:
            connection.execute("UPDATE provider_evaluation_sources SET verified_at=?", (int(time.time() * 1000),))
        backup = json.loads(run(self.repo, "review-backup", "--state-root", str(state)).stdout)
        run(self.repo, "review-restore", "--state-root", str(state), "--backup", backup["backup"])
        restored = json.loads(run(
            self.repo, "provider-evaluation", "--state-root", str(state),
            "--report-id", report["report_id"],
        ).stdout)
        self.assertEqual(restored, report)
        unaffected = json.loads(run(self.repo, "review-backup", "--state-root", str(state)).stdout)
        unaffected_path = state / "reviews/backups" / unaffected["backup"]
        with sqlite3.connect(unaffected_path) as connection:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("DELETE FROM provider_evaluation_reports WHERE report_id=?", (report["report_id"],))
        run(self.repo, "provider-evaluation-forget", "--state-root", str(state),
            "--report-id", report["report_id"])
        self.assertTrue(unaffected_path.is_file())
        missing = run(
            self.repo, "provider-evaluation", "--state-root", str(state),
            "--report-id", report["report_id"], ok=False,
        )
        self.assertIn("missing", missing.stderr)
        resaved = json.loads(run(
            self.repo, "provider-evaluation-save", "--state-root", str(state),
            "--receipt-json", json.dumps(receipt), "--report-json", json.dumps(report_input),
        ).stdout)
        self.assertEqual(resaved["report_id"], report["report_id"])
        run(self.repo, "review-backup", "--state-root", str(state))
        changed_receipt = json.loads(json.dumps(receipt))
        changed_receipt["sources"][0]["privacy_epoch_digest"] = "f" * 64
        changed_receipt["sources"][0]["pages"][0]["candidates"] = []
        changed_receipt["sources"][0]["pages"][0]["session_ids"] = []
        changed_receipt["sources"][0]["pages"][0]["member_digests"] = []
        insufficient = json.loads(run(
            self.repo, "provider-evaluation-save", "--state-root", str(state),
            "--receipt-json", json.dumps(changed_receipt), "--report-json", json.dumps(report_input),
        ).stdout)
        self.assertEqual(insufficient["status"], "insufficient")
        self.assertTrue(unaffected_path.is_file())
        removed = run(
            self.repo, "provider-evaluation", "--state-root", str(state),
            "--report-id", report["report_id"], ok=False,
        )
        self.assertIn("missing", removed.stderr)

    def test_review_privacy_epoch_ignores_worker_exclusion(self):
        run = historical_storage_fixture
        state = Path(self.temp.name) / "privacy-epoch"
        first = json.loads(run(self.repo, "review-privacy-epoch", "--state-root", str(state)).stdout)
        self.assertRegex(first["privacy_epoch_digest"], r"^[0-9a-f]{64}$")
        root = state / "reviews"
        root.mkdir(parents=True, exist_ok=True)
        root.chmod(0o700)
        path = root / "reviewed.json"
        path.write_text(json.dumps({"schema_version": 1, "sessions": {}, "cycles": {},
                                    "forgotten_sessions": {"session-1": 1784073600000}}))
        path.chmod(0o600)
        changed = json.loads(run(self.repo, "review-privacy-epoch", "--state-root", str(state)).stdout)
        self.assertNotEqual(changed["privacy_epoch_digest"], first["privacy_epoch_digest"])

    def test_knowledge_privacy_status_and_guard(self):
        state = Path(self.temp.name) / "knowledge-privacy"
        status = json.loads(run(
            self.repo, "knowledge-privacy-status", "--state-root", str(state),
        ).stdout)
        self.assertEqual(status["schema_version"], 1)
        self.assertEqual(status["privacy_sequence"], 0)
        self.assertRegex(status["privacy_digest"], r"^[0-9a-f]{64}$")
        run(self.repo, "review-prune", "--state-root", str(state))
        self.assertEqual(json.loads(run(
            self.repo, "knowledge-privacy-status", "--state-root", str(state)).stdout), status)

        guarded = run(
            self.repo, "knowledge-privacy-guard", "--state-root", str(state),
            "--expected-sequence", "0", "--expected-digest", status["privacy_digest"],
            "--", sys.executable, "-c", "print('guarded')",
        )
        self.assertEqual(guarded.stdout, "guarded\n")

        marker = Path(self.temp.name) / "must-not-run"
        mismatch = run(
            self.repo, "knowledge-privacy-guard", "--state-root", str(state),
            "--expected-sequence", "1", "--expected-digest", status["privacy_digest"],
            "--", sys.executable, "-c", f"open({str(marker)!r}, 'w').close()",
            ok=False,
        )
        self.assertIn("privacy status mismatch", mismatch.stderr)
        self.assertFalse(marker.exists())

    def test_capture_benchmark_deletion_records_privacy_tombstone(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_benchmark_privacy", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        connection = sqlite3.connect(":memory:")
        connection.executescript("""
            create table ledger_meta (key text primary key, value text not null);
            create table knowledge_privacy_tombstones (
                family text not null, item_id text not null, reason text not null,
                timestamp integer not null, primary key (family,item_id));
            create table benchmark_effects (
                benchmark_id text primary key, baseline_capture_id text, observation_capture_id text);
            insert into ledger_meta values ('benchmark_schema','1');
            insert into ledger_meta values ('knowledge_privacy_sequence','0');
            insert into ledger_meta values ('knowledge_privacy_digest','0');
            insert into benchmark_effects values ('benchmark-1','capture-1','capture-2');
        """)
        timestamp = 1784073600003
        self.assertEqual(module.delete_capture_benchmarks(
            connection, ["capture-1"], timestamp), ["benchmark-1"])
        self.assertEqual(connection.execute(
            "select family,item_id,reason,timestamp from knowledge_privacy_tombstones").fetchone(),
            ("benchmark", "benchmark-1", "forgotten", timestamp))
        self.assertEqual(connection.execute(
            "select value from ledger_meta where key='knowledge_privacy_sequence'").fetchone(), ("1",))
        self.assertIsNone(connection.execute("select 1 from benchmark_effects").fetchone())
        connection.close()

    def test_knowledge_privacy_digest_corruption_fails_closed(self):
        state = Path(self.temp.name) / "knowledge-privacy-corrupt"
        run(self.repo, "review-prune", "--state-root", str(state))
        connection = sqlite3.connect(state / "reviews/ledger.sqlite3")
        connection.execute("insert into knowledge_privacy_tombstones values "
                           "('telemetry','session-1','forgotten',1784073600000)")
        connection.commit()
        connection.close()
        failed = run(self.repo, "knowledge-privacy-status", "--state-root", str(state), ok=False)
        self.assertIn("privacy digest mismatch", failed.stderr)

    def test_knowledge_export_is_deterministic_and_digest_bound(self):
        state = Path(self.temp.name) / "knowledge-export"
        first = run(self.repo, "knowledge-export", "--state-root", str(state)).stdout
        second = run(self.repo, "knowledge-export", "--state-root", str(state)).stdout
        self.assertEqual(first, second)
        lines = first.splitlines()
        records = [json.loads(line) for line in lines]
        self.assertEqual(records[0]["type"], "manifest")
        self.assertEqual(records[-1]["type"], "terminal")
        self.assertEqual(records[0]["privacy_sequence"], 0)
        self.assertEqual(
            records[-1]["digest"],
            hashlib.sha256("".join(f"{line}\n" for line in lines[:-1]).encode()).hexdigest(),
        )
        self.assertEqual(
            set(records[0]["families"]),
            {"cycle", "gate_evidence", "review", "history_report", "history_capture",
             "telemetry", "benchmark", "execution", "provider_evaluation", "improvement"},
        )

    def test_knowledge_export_rejects_unsafe_payload(self):
        loader = importlib.machinery.SourceFileLoader("dbsctrctl_knowledge_module", str(SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        with self.assertRaisesRegex(RuntimeError, "unsafe content"):
            module.knowledge_record("review", "example", {"notes": "https://example.invalid/raw"})
        with self.assertRaisesRegex(RuntimeError, "unsafe content"):
            module.knowledge_record("review", "example", {"summary": "A" * 40})
        with self.assertRaisesRegex(RuntimeError, "unsafe content"):
            module.knowledge_record("review", "example", {"scorecards": ["B" * 40]})


if __name__ == "__main__":
    unittest.main()
