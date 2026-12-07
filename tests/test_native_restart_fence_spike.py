"""Scratch spike only. Fake host ordering, real disposable Begin effects."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os

import pytest

from test_discovery_approval_reuse import ordinary_pair, remote_refs  # noqa: F401
from test_worktrunk_registration import git


@pytest.mark.parametrize("case", ("withdrawn", "interrupt", "success", "stale_operator", "wrong_scope", "malformed_gate"))
def test_native_restart_fence(ordinary_pair, monkeypatch, case):
    runtime, local, draft = ordinary_pair
    cli = runtime.helper
    args = cli.parser().parse_args(local.argv())
    owner = cli.discovery_approval_owner()
    from integration_coordinator.ordinary_restart import FenceRefused

    runtime.opt_in()
    scope = runtime.preview(local, "--review-discovery")["discovery_scope"]
    selected = owner._write(owner._UserCustody(), "discovery_scope_approval", {
        "schema_version": 1, "method": "interactive_cli", "confirmed_at": cli.now(),
        "uid": os.getuid(), "review": {"schema_version": 1, "scopes": [scope],
                                     "scope_digest": owner.lifecycle.digest([scope])},
    })
    scope_digest = owner.lifecycle.digest(scope)
    checkpoint = runtime.temp / "checkpoint"
    checkpoint.mkdir(mode=0o700)
    path = checkpoint / "selection.json"
    raw = json.dumps(dict(uid=os.getuid(), owner="operator", run="one", repository="example/local",
                          scope=scope_digest, expires_at=1001, selected_receipt=selected)).encode()
    path.write_bytes(raw)
    path.chmod(0o600)
    pin = sha256(raw).hexdigest()

    initial_refs = remote_refs(local), remote_refs(draft)
    initial_head = git(local.checkout, "rev-parse", "HEAD")
    proof_dir = local.cycle_record.parent.parent / "integration/objects"
    original_lock = cli.registration_lock
    original_registration = owner.registration
    original_start = cli.start_cycle
    events = []
    locked = fenced = acknowledged = False
    phase = "selected"

    @contextmanager
    def lock(root, request):
        nonlocal locked
        with original_lock(root, request):
            locked = True
            try:
                yield
            finally:
                locked = False

    @contextmanager
    def fence(binding):
        nonlocal fenced, acknowledged, phase
        assert locked and not fenced
        assert binding["receipt"] == selected
        assert binding["checkpoint_pin"] == pin
        assert binding["cycle_id"] == args.cycle_id
        assert binding["repository"] == "example/local"
        assert binding["run"] == "one"
        events.append("entry")
        if (case == "withdrawn" or phase != "selected"
                or binding["operator"] != ("new-operator" if case == "stale_operator" else "operator")
                or binding["scope_digest"] != ("e" * 64 if case == "wrong_scope" else scope_digest)):
            raise FenceRefused("synthetic owner denies")
        fenced = True
        phase = "committing"

        def ack(cycle, launch, proof):
            nonlocal acknowledged
            assert locked and fenced
            assert cycle == args.cycle_id and launch == binding["launch_digest"]
            assert local.cycle_record.is_file() and (proof_dir / f"{proof}.json").is_file()
            assert cli.resolved_active_path(local.checkout).read_text().strip() == cycle
            events.append("readback")
            acknowledged = True

        try:
            yield None if case == "malformed_gate" else ack
        finally:
            assert locked
            fenced = False
            phase = "done" if acknowledged else "uncertain"

    def proof(*a):
        assert locked and fenced
        events.append("proof")
        return original_registration(*a)

    def start(*a, **kw):
        assert locked and fenced and events[-1] == "proof"
        if case == "interrupt":
            raise OSError("synthetic interruption after proof")
        return original_start(*a, **kw)

    monkeypatch.setattr(cli, "registration_lock", lock)
    monkeypatch.setattr(owner, "registration", proof)
    monkeypatch.setattr(cli, "start_cycle", start)
    fd = os.open(checkpoint, os.O_RDONLY | os.O_DIRECTORY)
    try:
        def restart():
            return cli.ordinary_begin_restart(
                local.checkout, args, checkpoint_fd=fd, checkpoint_pin=pin, operator="operator",
                run="one", clock=lambda: 1000, host_fence=fence,
            )

        if case in {"withdrawn", "stale_operator", "wrong_scope"}:
            assert restart() == {"status": "host_authority_unavailable"}
            assert events == ["entry"] and not local.cycle_record.exists()
            assert not list(proof_dir.glob("*.json"))
            assert git(local.checkout, "rev-parse", "HEAD") == initial_head
        elif case == "malformed_gate":
            assert restart() == {"status": "registration_unconfirmed"}
            assert events == ["entry"] and not local.cycle_record.exists()
            assert not list(proof_dir.glob("*.json"))
        elif case == "interrupt":
            assert restart() == {"status": "registration_unconfirmed"}
            assert phase == "uncertain" and events == ["entry", "proof"]
            proofs = {p: p.read_bytes() for p in proof_dir.glob("*.json")}
            assert len(proofs) == 1 and not local.cycle_record.exists()
            assert restart()["status"] != "registered"
            assert events == ["entry", "proof", "entry"]
            assert {p: p.read_bytes() for p in proof_dir.glob("*.json")} == proofs
        else:
            assert restart() == {"status": "registered"}
            assert events == ["entry", "proof", "readback"] and phase == "done"
            record = local.cycle_record.read_bytes()
            assert restart()["status"] != "registered"
            assert events.count("proof") == 1 and local.cycle_record.read_bytes() == record
        assert initial_refs == (remote_refs(local), remote_refs(draft))
        assert not draft.cycle_record.exists()
        assert not runtime.capture.readouterr().err
    finally:
        os.close(fd)
