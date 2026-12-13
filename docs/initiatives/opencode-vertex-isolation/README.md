# OpenCode Vertex credential isolation

The Linux workstation distribution already has a dedicated Vertex login.
OpenCode V2 must use the resulting credential for Gemini, including after a
replacement, while tools launched from that same session keep the developer's
ordinary Google Cloud environment.

## Workstation delivery

One source slice, `workstation-vertex`, in `Saltiola7/dotfiles-ai`. The
[distribution profile](../../specs/dotfiles_ai_distribution/PROFILE.md) owns
the rendered route and its package. [Product intent](../../specs/dotfiles_ai_distribution/PRODUCT.md)
journeys 1, 2 and 5 require portable setup, preserved local state and recovery.
Use the [control plane's](../../specs/opencode_control_plane/PROFILE.md) native
V2 capability checks for the adapter. [The contract](../../specs/dotfiles_ai_distribution/features/opencode-vertex-isolation.md)
covers INT-001 through INT-006. This handoff and [plan](SOURCE.plan.json)
cover INT-007. DBSCTR 3.30, critical risk. Source delivered in PR #468 at
`b79bfc01`. This establishes a reusable request boundary, not remote activation.

1. Discovery supplies the committed documents. Check the full staged public
   tree, including new files, with
   `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`,
   then run `dbsctrctl initiative-check`. Build verifies a fresh receipt,
   exact preflight and operator approval before registration.
2. One Build writer owns the OpenCode config template and modifier, scoped
   package under `private_dot_config/dotfiles-ai/`, associated `.chezmoiignore`
   rules, distribution docs and affected tests. The migration, route and
   native fixture consume the same rendered generation. Reproduce incorrect
   selection before fixing it. Prove replacement, refusal and rollback with
   the [qualification cases](../../specs/dotfiles_ai_distribution/features/opencode-vertex-isolation.md#qualification).
3. Independent read-only review can start on the frozen source, tests and
   evidence. Check credential handling, updates, compatibility and public
   content. The primary owns scoped QA, integration, publication checks,
   draft delivery and CI follow-up. Material trust or routing changes reopen
   Discovery. Live activation requires its own plan and approval after merge.

## Workstation gate ledger

Apply Python, Security, Cloud and ML/AI. Domain, Behavior, Spec, Contract,
Test-driven implementation, Refactor, Review/Integrate and Maintain/Retire
were required and passed for source delivery. Release, Deploy and Operate were not applicable,
not run: source only, no separate release artifact, installed changes or
running system qualification. No exceptions.

## RHEL source handoff

One of two source slices delivered. Next: `rhel-vertex` in
`dotfiles_ai_distribution`, proposed cycle `RHEL-OPENCODE-VERTEX-001`.
**Critical**, DBSCTR 3.30, draft PR to `main`. No registration or installed
change follows from Discovery. Reuse [Product Intent journey 17](../../specs/dotfiles_ai_distribution/PRODUCT.md#core-journeys),
the [Engineering Profile](../../specs/dotfiles_ai_distribution/PROFILE.md),
the [RHEL contract](../../specs/dotfiles_ai_distribution/features/rhel-target.md#opencode-int-086-int-094-int-107)
and [request and recovery rules](../../specs/dotfiles_ai_distribution/features/opencode-vertex-isolation.md).
The shared server must use the user's renewed login on its **next** request.
This concerns which credential OpenCode uses; the owner still signs in.

### Scope and ownership

| Task | Prerequisite and writer | Output and evidence |
|---|---|---|
| Source and tests | Workstation route merged; one distribution Build writer after exact registration | Coordinate `.chezmoiignore`, `.chezmoitemplates/`, the OpenCode modifier, existing Vertex package/binding and affected tests/docs. All consume the same generation, so serialize edits. Preserve the existing login helper, user units, idle policy and other platform outputs. |
| Review | Frozen change, tests, rendered inputs, inverse and evidence | Independent read-only reviewer checks selection, migration ownership, redaction, compatibility and refusal cases. Report gaps to the primary. |
| Integration | Reviewed exact candidate | Primary owns whole-slice QA, publication checks, draft PR and CI follow-up; report tested revision/tree, commands, runtime versions and omissions. Review [README](../../specs/dotfiles_ai_distribution/README.md) and [CHANGELOG](../../specs/dotfiles_ai_distribution/CHANGELOG.md); append completion only on delivery. |
| Downstream | Verified merged source and separate operator decision | Host owner verifies actual version, plugin chain, resolved user-manager inputs, preimages and reversal before activation. No rollout, login, inference, session control or service reload in source delivery. |

### Required evidence

1. First capture the legacy remote render and show the effective V2 selection
   with two invented usable stores. A filename in JSON, model error or token
   check is insufficient. Reopen Discovery if the baseline contradicts the
   stated gap or the fix needs broader trust, platform or service changes.
2. Run the existing frozen `uv` test group (`pytest`) in disposable homes.
   Update the legacy expectations in `tests/test_rhel_target.py`,
   `tests/test_remote_user_environment.py` and `tests/test_opencode_vertex.py`.
   Cover machine-only, local-only, partial, conflicting, missing, changed
   and malformed inputs; explicit and default isolated paths; personal AI and
   idle hold on/off. Apply twice, reverse, disable, refuse collisions and
   compare unrelated configuration, permissions and non-target profiles.
3. Use the Bun fixture and `tests/test_opencode_vertex_native.py` with an
   explicitly identified V2 binary, network isolated except loopback, fake
   replies and intercepted transport. A skip is an evidence gap. Exercise
   global/regional Gemini and Vertex Claude, auxiliary calls, retained and
   fresh sessions, replacement between and during requests, missing adapter,
   wrong quota, rejected refresh, provider rejection and unchanged tool,
   shell and MCP routing. Verify no fallback, replay or sensitive output.
4. Run the staged public-tree assertion above and the RHEL no-company-values
   test, plus affected control-plane, remote service and idle compatibility
   checks. Retain `test.yml`, `rhel-remote-user.yml` and applicable service
   workflow authority. The UBI smoke cannot qualify a live RHEL user manager.
   No new suppression, checker, runtime pin or live test dependency.

### RHEL gate ledger

Apply Python, Security, Cloud and ML/AI, plus the existing OpenCode/Bun
runtime authority. [Applicability plan](RHEL.plan.json); no Gate Exceptions.

| Gate | Applicability and result | Evidence required |
|---|---|---|
| Domain | Required, pending | Per-user login, machine routing, server vs child ownership |
| Behavior | Required, pending | Next-request uptake and independent failure in retained and fresh sessions |
| Spec | Required, pending | RHEL precedence, profile, product, migration and changelog review |
| Contract | Required, pending | Resolved V2 settings, one scoped hook, exact binding, no ambient fallback |
| Test-driven implementation | Required, pending | Legacy failure before repair; synthetic red/green and negative cases |
| Refactor | Required, pending | Shared adapter, no second credential or login owner |
| Review/Integrate | Required, pending | Independent review, publication checks and draft delivery |
| Release | Not applicable, not run | No separately released package or image |
| Deploy | Not applicable, not run | Disposable renders only; no host update |
| Operate | Not applicable, not run | No production service or live-access qualification |
| Maintain/Retire | Required, pending | Idempotence, inverse, de-registration and preserved user state |
