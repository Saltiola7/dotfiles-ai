"""Opt-in qualification of the managed writer against the installed OpenCode service.

Select with OPENCODE_HELPER_LIVE=1 on a candidate host whose OpenCode state
directory is a real private directory (the credential owner refuses aliases).
The check creates one session in a disposable directory, parks and releases
the real activation prompt, and waits for its delivery. DBSCTR_LIVE_AGENT and
DBSCTR_LIVE_MODEL select the worker route (default: native build on GPT-6.2
Sol, medium). Admit a new release in QUALIFIED_VERSIONS only after this passes.
"""
import hashlib
import os
import runpy
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


@pytest.mark.skipif(os.environ.get("OPENCODE_HELPER_LIVE") != "1", reason="host service qualification not selected")
def test_managed_writer_qualifies_on_installed_service(tmp_path):
    package = ROOT / "private_dot_config/dotfiles-ai"
    sys.path.insert(0, str(package))
    from integration_coordinator import draft_worker_batch, initiative_controller as ic, initiative_opencode as native

    discover = runpy.run_path(str(package / "continuous_validation/feedback.py"))["_opencode_connection"]
    work = tmp_path / "worker"
    work.mkdir()
    connection = None
    for version in native.QUALIFIED_VERSIONS:
        try:
            connection = discover(work, version)
            break
        except ValueError:
            continue
    assert connection is not None, f"installed OpenCode is not a qualified writer version {native.QUALIFIED_VERSIONS}"
    writer_digest = hashlib.sha256((package / "integration_coordinator/initiative_opencode.py").read_bytes()).hexdigest()
    qualified = native.Qualification(connection["endpoint"], connection["pid"], version, writer_digest)
    agent, model = os.environ.get("DBSCTR_LIVE_AGENT", "build"), os.environ.get("DBSCTR_LIVE_MODEL", "openai/gpt-6.2-sol")
    transport = draft_worker_batch.RoutedTransport(
        native.LoopbackTransport(qualified, connection["environment"]["OPENCODE_PASSWORD"]), agent, model, "medium")
    assert transport.qualification() == qualified
    approval = ic.Approval("a" * 64, ic.Target("https://github.com", "example/qualification", "refs/heads/main"),
                           "b" * 64, writer_digest, (ic.Slice("smoke"),))
    activation = ic.Activation.from_launch(
        approval, "smoke", ic.Launch("c" * 64, "d" * 40, str(work), "smoke", agent), managed=True)
    writer = native.OpenCodeWriter(qualified, transport, managed=True)

    assert writer.create_session(activation).session_id == activation.session_id
    parked = writer.dispatch(activation)
    assert (parked.session_id, parked.message_id) == (activation.session_id, activation.message_id)
    with pytest.raises(native.core.Ambiguous):
        writer.dispatch(activation)
    assert writer.release(activation).session_id == activation.session_id
    deadline = time.monotonic() + 180
    while True:
        observed = writer.observe_release(activation)
        if observed is not None and observed.delivered or time.monotonic() >= deadline:
            break
        time.sleep(2)
    assert observed is not None and observed.delivered, "released activation prompt was not delivered"
