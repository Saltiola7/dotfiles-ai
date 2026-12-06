# Reuse approved Discovery across slice launches

## Purpose and ownership

A user can opt in to reusing their exact Discovery approval when they launch a
covered slice through an existing ordinary DBSCTR path. The lifecycle owner
maintains the approval and launch contracts. The distribution owner renders
the user's preference. The repository continues to own its validation,
credentials, publication, review and protected-merge rules.

The proposed private setting is
`data.dotfiles_ai.workspaces.reuse_discovery_approval`, a boolean whose default
is false. It is independent of `delivery_preference` and managed Auto. The
default and explicit `draft_pr` retain the existing Draft PR lifecycle.

## Scope and launch contract

- Capture one explicit operator approval of the selected committed Discovery
  scope using the existing exact-preview pattern. The resulting record lives
  in private user custody. A new or merely ready manifest and a copied digest
  provide no proof of approval. Historical chat consent without durable exact
  scope evidence stays on the current explicit launch path.
- Reuse the existing committed material projection where it covers the
  selected authority. Bind the Discovery source and selected slice IDs,
  requirements, artifact contents, dependencies, canonical target repository
  and ref, risk and reviewed applicability plan. Evaluate dependency
  satisfaction through current ordinary launch checks. A preference can apply
  to multiple repositories. Each approved slice identity stays bound to its
  own target.
- For a fresh eligible Begin, require the caller to identify the retained
  scope approval by its exact digest. Check active user policy and resolve the
  record through trusted private custody. Validate the current scope and the
  new exact launch preflight before mutation. Recheck them at the existing
  registration boundary and retain distinct reuse provenance in the cycle.
- A change to the protected tip can use a fresh launch digest without asking
  for the same scope again when the selected authority and approved plan still
  match. The existing checkout, import, collision, dependency and validation
  checks apply to that new base. A material change requires renewed review.
- Ordinary local and Draft PR delivery remain separate from approval reuse.
  The portable preference applies to supported ordinary provider routes
  without managed enrollment. Draft creation, publication, protected merge,
  deployment and remote permissions remain governed by their existing
  authorities. Scope reuse authorizes registration only.

## Acceptance

| Given | When | Then |
|---|---|---|
| A user enabled reuse and approved exact scope covering two disposable repositories | A covered local or Draft PR slice is started using the retained digest | Ordinary Begin registers under retained approval, runs the existing checks and leaves remote writes to the existing delivery path. |
| A covered ordinary launch has the same approved scope and an advanced base | The operator prepares a new exact current-base preflight | The same approval can register the launch after native checks pass. A stale launch digest is refused. |
| A normative artifact, plan, dependency binding, risk or selected target has materially changed | A caller presents the original approval | Registration refuses reuse and reports the need for current approval. |
| The preference is absent or false, a different user's config is active, or the digest is missing or wrong | An ordinary slice begins | No authority is inherited. Any existing exact manual approval route remains available, and explicit Draft PR remains ordinary. |
| The scope is outside the covered slice or a provider route is unsupported | An opted-in user asks to start it | Ordinary authority, capability and delivery checks still apply. The portable switch confers no enrollment or hosted mutation. |

## Validation and delivery

Run targeted workflow-policy and native Begin tests on Linux with two isolated
Git fixtures. Exercise the real local and Draft PR registration entrypoints,
base advancement with fresh proof, missing and mismatched authority, material
drift, explicit Draft, configuration isolation and the retained proof
record. Keep provider calls read-only in the fixture or use disposable
transports, and observe zero publication, review or merge effects from reuse.
Preserve existing managed Auto, draft worker batch and same-PR follow-up
regressions. Changes to the approval boundary are critical-risk Python and
Security work. The source review is local. Host rollout requires its own
scoped activation.

## Visual Evidence

The tables above and below are the text equivalents. This document is the
canonical source. The lifecycle owner updates them when scope, approval or
registration semantics change.

| Concern | Evidence |
|---|---|
| Boundary | required: authority flow table |
| Interaction | required: ordered workflow in the authority flow table |
| State | required: acceptance transition table |
| Data/trust | required: authority flow table with private and repository custody |
| Schema | required: ownership and relationship rows in the authority flow table |
| Dependency/deployment | required: authority flow table with provider and rollout dependency |
| Quantitative | not_applicable: no performance threshold or comparison gates this change |

| From | To | Relationship or transition |
|---|---|---|
| Operator and committed Discovery | Private approval record | One explicit approval covers a finite set of selected slices. Each slice binds one canonical target and reviewed plan. |
| Private user policy and supplied digest | Begin preflight | The policy enables lookup. The digest identifies the retained approval, which must match current scope. |
| Current native comparison base and ordinary preflight | Cycle Record | Begin rechecks the current launch and records approval reuse only if both the scope and exact launch remain valid. |
| Cycle Record and validation | Ordinary delivery path | Gates and provider permissions govern delivery. Managed enrollment controls its own runtime path. |
| Reviewed source and approved host rollout | User policy | Installed consumers opt in separately. Unset or false keeps existing launch behavior. |
