# OpenCode Vertex credential isolation

The Linux workstation distribution already has a dedicated Vertex login.
OpenCode V2 must use the resulting credential for Gemini, including after a
replacement, while tools launched from that same session keep the developer's
ordinary Google Cloud environment.

## Build handoff

One source slice, `workstation-vertex`, in `Saltiola7/dotfiles-ai`. The
[distribution profile](../../specs/dotfiles_ai_distribution/PROFILE.md) owns
the rendered route and its package. [Product intent](../../specs/dotfiles_ai_distribution/PRODUCT.md)
journeys 1, 2 and 5 require portable setup, preserved local state and recovery.
Use the [control plane's](../../specs/opencode_control_plane/PROFILE.md) native
V2 capability checks for the adapter. [The contract](../../specs/dotfiles_ai_distribution/features/opencode-vertex-isolation.md)
covers INT-001 through INT-006. This handoff and [plan](SOURCE.plan.json)
cover INT-007. DBSCTR 3.30, critical risk, draft PR to `main`. No delivery yet.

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

## Gate ledger

Apply Python, Security, Cloud and ML/AI. Domain, Behavior, Spec, Contract,
Test-driven implementation, Refactor, Review/Integrate and Maintain/Retire
are required and pending. Release, Deploy and Operate are not applicable,
not run: source only, no separate release artifact, installed changes or
running system qualification. No exceptions.
