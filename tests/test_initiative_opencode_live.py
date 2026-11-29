"""Opt-in check of the managed writer against the installed OpenCode service.

Select with OPENCODE_HELPER_LIVE=1 on a candidate host. The check creates one
session in a disposable directory, parks and releases the real activation
prompt, and waits for its delivery. It qualifies whatever release is
installed, because the writer proves each step from native resources.
DBSCTR_LIVE_AGENT and DBSCTR_LIVE_MODEL select the worker route (default:
native build on GPT-6.2 Sol, medium).
"""
import hashlib
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


@pytest.mark.skipif(os.environ.get("OPENCODE_HELPER_LIVE") != "1", reason="host service check not selected")
def test_managed_writer_parks_and_releases_on_the_installed_service(tmp_path):
    package = ROOT / "private_dot_config/dotfiles-ai"
    sys.path.insert(0, str(package))
    from integration_coordinator import draft_worker_batch, initiative_controller as ic, initiative_opencode as native

    work = tmp_path / "worker"
    work.mkdir()
    connection = runpy.run_path(str(package / "continuous_validation/feedback.py"))["_opencode_service"](work)
    writer_digest = hashlib.sha256((package / "integration_coordinator/initiative_opencode.py").read_bytes()).hexdigest()
    qualified = native.Qualification(connection["endpoint"], connection["pid"], connection["version"], writer_digest)
    agent, model = os.environ.get("DBSCTR_LIVE_AGENT", "build"), os.environ.get("DBSCTR_LIVE_MODEL", "openai/gpt-6.2-sol")
    transport = draft_worker_batch.RoutedTransport(
        native.LoopbackTransport(qualified, connection["environment"]["OPENCODE_PASSWORD"]), agent, model, "medium")
    assert transport.qualification() == qualified
    approval = ic.Approval("a" * 64, ic.Target("https://github.com", "example/qualification", "refs/heads/main"),
                           "b" * 64, writer_digest, (ic.Slice("smoke"),))
    activation = ic.Activation.from_launch(
        approval, "smoke", ic.Launch("c" * 64, "d" * 40, str(work), "smoke", agent), managed=True)
    writer = native.OpenCodeWriter(qualified, transport, managed=True)
    try:
        assert writer.create_session(activation).session_id == activation.session_id
        parked = writer.dispatch(activation)
        assert (parked.session_id, parked.message_id) == (activation.session_id, activation.message_id)
        # A repeated identical dispatch is idempotent: the same single item stays parked.
        assert writer.dispatch(activation) == parked
        assert writer.observe_dispatch(activation) == parked
        released = writer.release(activation)
        assert released.delivered, f"{connection['version']}: released activation prompt was not delivered"
    finally:
        # The check leaves no worker session behind on the operator's service.
        subprocess.run(["opencode", "api", "--server", connection["endpoint"], "delete",
                        f"/api/session/{activation.session_id}"], cwd=work, env=connection["environment"],
                       capture_output=True, timeout=30)
