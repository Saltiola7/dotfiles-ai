# Offline wire overlap qualification

This test supports the [draft-worker batch contract](DRAFT-WORKER-BATCH.md)
and [writer behavior qualification](WRITER-QUALIFICATION.md) under the
existing DBSCTR lifecycle context. It adds no production behavior, permission
or gate. It complements, but does not replace, installed native qualification.

`tests/test_initiative_wire_overlap.py` runs the existing draft-worker batch
controller, durable grant and SQLite execution journals, managed OpenCode
writer and LoopbackTransport against a synthetic in-memory HTTP connection.
It sends no network traffic and uses no provider authentication.

Two disjoint routines receive distinct requested checkouts and deterministic
session/message identities. After lane A's park takes effect, its response
is lost. A rebuilt controller with observation withheld remains uncertain
and starts no fixture execution. With observation restored, fresh controller
and store handles reuse the same durable activation. Both releases submit
fixture jobs that meet at a barrier before either writes. Each fixture writes
only its named file. Exactly one registration, create, park and release per
lane is required.

Run with the project's existing test environment:

```sh
PYTHONPATH=private_dot_config/dotfiles-ai python -m pytest -q \
  tests/test_initiative_wire_overlap.py \
  tests/test_draft_worker_batch.py tests/test_draft_batch_enroll.py \
  tests/test_integration_initiative_opencode.py tests/test_initiative_protected_delivery.py
```

The test demonstrates controller re-entry and journal recovery, not a killed
process or restarted OpenCode service. The requested checkout is read back from
the double, and scratch writes are modeled, not sandbox-enforced. The barrier
proves fixture overlap, not real agent or model overlap. No protected refs are
written. Protected integration remains covered separately by its fixture tests.

## Optional physical E2E requirements

Do not run physical E2E by default or point it at an operator service. Require
an explicitly authorized disposable host, verified installed binary/package
and service PID, clean isolated home and state, separate pinned Worktrunk
checkouts, enforced per-worker write confinement with peer/base/Git negative
controls, and private loopback with no provider credentials or egress. Use a
fixture-only provider tripwire and independently attest pre-write cwd, Git
root, branch and initial OID. Park-only tests must keep provider calls at zero,
never release a Build prompt, and reconcile the original IDs after lost replies.
A separate native overlap test would need an authorized fixture-only release
boundary and independent execution observations.

The physical 2.4.5 candidate has not passed native qualification. Its exact
marked configuration parsed, but the model and config plugin checks did not
pass. The tag has an internal plugin activation latch but no verified public
GET-only terminal witness. A provider catalog query or inventory after a delay
cannot establish settlement. Leave native qualification pending until a
supported observation resolves that boundary. Do not broaden permissions,
reuse personal service state, or infer parity from prior 2.4.2 evidence.
