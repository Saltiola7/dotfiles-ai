"""Disposable ordinary Begin and checkpoint; no real receipt or issuer."""
from hashlib import sha256
import json
import os

from test_discovery_approval_reuse import ordinary_pair, remote_refs  # noqa: F401


def test_ordinary_restart_stops_until_retained_authority_matches(ordinary_pair):
    runtime, local, draft = ordinary_pair
    cli = runtime.helper
    args = cli.parser().parse_args(local.argv())
    owner = cli.discovery_approval_owner()
    reviewed = runtime.preview(local, "--review-discovery")
    scope = reviewed["discovery_scope"]
    refs = remote_refs(local), remote_refs(draft)
    directory = runtime.temp / "checkpoint"
    directory.mkdir(mode=0o700)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    current = dict(operator="synthetic-owner", run="synthetic-run")
    now = 1000

    def resume(pin, clock=lambda: now):
        return cli.ordinary_begin_restart(
            local.checkout, args, checkpoint_fd=fd, checkpoint_pin=pin, clock=clock, **current,
        )

    def checkpoint(selected, **changes):
        value = {
            "uid": os.getuid(), "owner": current["operator"], "run": current["run"],
            "repository": "example/local", "scope": owner.lifecycle.digest(scope),
            "expires_at": 1001, "selected_receipt": selected,
        } | changes
        raw = json.dumps(value).encode()
        selected_path = directory / "selection.json"
        selected_path.write_bytes(raw)
        selected_path.chmod(0o600)
        return sha256(raw).hexdigest()

    def stopped_without_cycle(pin):
        assert resume(pin) == {"status": "retained_authority_unavailable"}
        assert not local.cycle_record.exists() and not draft.cycle_record.exists()

    try:
        stopped_without_cycle(None)
        stopped_without_cycle("a" * 64)
        runtime.opt_in()
        stopped_without_cycle(checkpoint("d" * 64))
        # Synthetic compatibility object in the disposable HOME only. Do not
        # call issue(), synthesize approval UI, or read any retained user data.
        review = {"schema_version": 1, "scope_digest": owner.lifecycle.digest([scope]),
                  "scopes": [scope]}
        selected = owner._write(owner._UserCustody(), "discovery_scope_approval", {
            "schema_version": 1, "method": "interactive_cli", "confirmed_at": cli.now(),
            "uid": os.getuid(), "review": review,
        })
        stopped_without_cycle(checkpoint(selected, owner="different"))
        stopped_without_cycle(checkpoint(selected, expires_at=now))
        stopped_without_cycle(checkpoint(selected, scope="e" * 64))
        pin = checkpoint(selected)
        runtime.opt_in(False)
        stopped_without_cycle(pin)
        runtime.opt_in()
        ticking = iter((now, now + 1))
        assert resume(pin, lambda: next(ticking)) == {"status": "retained_authority_unavailable"}
        assert not local.cycle_record.exists()
        assert resume(pin) == {"status": "registered"}
        saved = local.cycle_record.read_bytes()
        approval = json.loads(saved)["initiative_approval"]
        assert approval["method"] == "discovery_reuse"
        assert not draft.cycle_record.exists()
        assert resume(pin)["status"] != "registered"
        assert local.cycle_record.read_bytes() == saved
        assert (remote_refs(local), remote_refs(draft)) == refs
        output = runtime.capture.readouterr()
        assert not output.out and not output.err
    finally:
        os.close(fd)
