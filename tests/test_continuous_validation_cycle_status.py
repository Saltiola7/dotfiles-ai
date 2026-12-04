"""The enrolled-task check must tolerate a slow `dbsctrctl status` yet stay closed on failure."""
import os
from pathlib import Path
import stat
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from continuous_validation import runner


def fake_status(tmp_path, monkeypatch, *, delay, output="fixture-cycle active elevated", code=0):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "dbsctrctl"
    tool.write_text(f"#!/bin/sh\nsleep {delay}\nprintf '%s\\n' '{output}'\nexit {code}\n")
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return {"worktree": str(tmp_path), "cycle_id": "fixture-cycle"}


def test_default_bound_admits_the_measured_status_latency_of_a_large_cycle():
    # Measured 7.1-7.4 s for the SEO host cycle (one amendment, large document closure): the previous
    # fixed 5 s bound refused every enrollment and would have cancelled every long run at its first poll.
    assert runner.CYCLE_STATUS_TIMEOUT >= 30


def test_a_slow_but_successful_status_is_open(tmp_path, monkeypatch):
    enrollment = fake_status(tmp_path, monkeypatch, delay=1.5)
    monkeypatch.setattr(runner, "CYCLE_STATUS_TIMEOUT", 10)
    assert runner.cycle_open(enrollment) is True


def test_a_status_over_the_bound_stays_closed(tmp_path, monkeypatch):
    enrollment = fake_status(tmp_path, monkeypatch, delay=3)
    monkeypatch.setattr(runner, "CYCLE_STATUS_TIMEOUT", 1)
    assert runner.cycle_open(enrollment) is False


@pytest.mark.parametrize(
    ("output", "code"),
    [("fixture-cycle closed", 0), ("other-cycle active", 0), ("fixture-cycle active", 1), ("", 0)],
)
def test_wrong_cycle_closed_state_or_failure_stays_closed(tmp_path, monkeypatch, output, code):
    enrollment = fake_status(tmp_path, monkeypatch, delay=0, output=output, code=code)
    assert runner.cycle_open(enrollment) is False


# ---------------------------------------------------------------- periodic poll interval (fake clock)
import time

from test_continuous_validation import configured, request, worktree  # noqa: F401


def drive_cancel_with_fake_clock(monkeypatch, configured, *, status_seconds, results, virtual_seconds=60.0):
    """Run a real request whose `select` step is replaced by a loop that polls the parent's own cancel
    callback on a controlled clock. Returns (cycle_open call times, per-poll cancel answers, result)."""
    path, _ = configured
    original = runner.adapter_call
    observed = {"calls": [], "answers": []}
    clock = []

    def fake_cycle_open(_enrollment, binding=None):
        observed["calls"].append(clock[0])
        clock[0] += status_seconds  # a slow `dbsctrctl status`
        return results[min(len(observed["calls"]) - 1, len(results) - 1)]

    def adapter_call(enrollment, action, payload, root, state, cancel=lambda: False, timeout=60):
        if action != "select":
            return original(enrollment, action, payload, root, state, cancel, timeout)
        with monkeypatch.context() as local:
            clock.append(time.monotonic())
            start = clock[0]
            local.setattr(time, "monotonic", lambda: clock[0])
            local.setattr(runner, "cycle_open", fake_cycle_open)
            while clock[0] - start < virtual_seconds:
                observed["answers"].append((clock[0] - start, cancel()))
                clock[0] += 0.6
        return {"schema_version": 1, "checks": [], "reason": "fixture", "complete": True}

    monkeypatch.setattr(runner, "adapter_call", adapter_call)
    try:
        result = runner.run_request(request(path, "manual"))
    except runner.ValidationError as error:
        result = {"error": str(error)}
    return observed, result


def test_a_slow_successful_status_does_not_trigger_back_to_back_polls(monkeypatch, configured):
    observed, _ = drive_cancel_with_fake_clock(monkeypatch, configured, status_seconds=8, results=[True])
    calls = observed["calls"]
    assert len(calls) >= 3 and not any(canceled for _, canceled in observed["answers"])
    # The next poll starts at least the 5 s interval after the previous poll FINISHED (8 s slow check).
    assert all(later - earlier >= 8 + 5 for earlier, later in zip(calls, calls[1:])), calls


def test_a_failed_status_cancels_at_that_poll_and_stays_cancelled(monkeypatch, configured):
    observed, _ = drive_cancel_with_fake_clock(
        monkeypatch, configured, status_seconds=1, results=[True, False]
    )
    answers = [canceled for _, canceled in observed["answers"]]
    assert len(observed["calls"]) == 2  # no further status call after the cycle reported not open
    first_true = answers.index(True)
    assert not any(answers[:first_true]) and all(answers[first_true:])


def test_a_status_poll_never_runs_before_the_interval_when_fast(monkeypatch, configured):
    observed, _ = drive_cancel_with_fake_clock(monkeypatch, configured, status_seconds=0.1, results=[True])
    calls = observed["calls"]
    assert len(calls) >= 8 and all(later - earlier >= 5.1 for earlier, later in zip(calls, calls[1:]))
