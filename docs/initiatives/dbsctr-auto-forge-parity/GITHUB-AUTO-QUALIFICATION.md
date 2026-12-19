# Installed personal GitHub qualification

## Status and outcome

Discovery handoff for `github-auto-qualification`. State: **discovering**. The
source prerequisites are delivered, but no installed target qualification,
enrollment, recipe, credential provisioning, grant or two-slice restart proof
is claimed. This document grants no publication, merge, installation,
credential, enrollment, preference, host or administrator authority.

The outcome is one accepted, target-scoped installed proof on the personal
`Saltiola7/dotfiles-ai` pilot under the existing [rollout custody contract](../../specs/dotfiles_ai_distribution/features/integration-coordinator-rollout.md#personal-github-pilot-custody)
and [GitHub protection reader contract](../../specs/dbsctr_v3_lifecycle/features/github-protection-reader.md).
It clears the tracker delivery blocker only when the delivery owner records
where the tracker consumes the verified delivery fact. It does not authorize
live Jira, work-organization enrollment or an administrator exception.

## Delivered source prerequisites

| Requirement | Evidence | Limit of claim |
|---|---|---|
| Offline GitHub recipe authoring, validation and digest preview | PR [#421](https://github.com/Saltiola7/dotfiles-ai/pull/421), merge `88ef42a2` | Source tooling only; no private recipe is installed. |
| Schema 7 credential roles and GET-only verifier | PR [#488](https://github.com/Saltiola7/dotfiles-ai/pull/488), merge `7bda804f` on verified `main` | Controlled source tests with inert values only; no live service or credential qualification. |
| Disabled default configuration | [`.github/dbsctr-integration.json`](../../../.github/dbsctr-integration.json) still declares schema 2 with `enabled: false` | Not enrollment and not evidence of live activation. |
| Managed source composition | Existing coordinator and lifecycle source can compose the pilot transient user unit from an owner-only schema 7 recipe | Installed controller and writer identity must still be qualified on the selected hosts. |

`initiative-auto recipe-preview` currently refuses with its generic offline
recipe or local enrollment error. The private recipe file is absent; that
diagnostic alone does not identify the remaining enrollment steps. The source
review reads local enrollment from declared generated policy rather than from
this worktree, so a newly written recipe would still require the separately
approved enrollment declaration before preview can succeed.

## Qualification sequence

1. **Paired inert host qualification — separate installation approval.**
   Distribution prepares one compatible disabled generation for Omarchy and
   RHEL. The operator or approved installer uses two distinct inert sentinel
   values with `systemd-creds encrypt --user` under the `github-writer` and
   `github-verifier` names, outside the checkout and managed templates. Use a
   disposable schema 7 recipe and disposable enrollment. Confirm the Start
   review reports only `credential_roles`, never a credential path. Per host,
   prove correct `0400` role delivery, refusal of swapped or missing roles, no
   sentinel value or locator in children outside the two documented writer
   channels, expiry stopping admission, and explicit replacement with the
   prior valid recipe restoring prior behavior. A failed host holds paired
   activation.
2. **Operator credential provisioning — separate approval only after step 1.**
   The operator creates two expiring fine-grained credentials for this
   repository alone: a writer with the required contents and pull-request
   writes and reads and no Administration, and a verifier with Administration
   read and mandatory metadata only. Both belong to the enrolled operator
   account. Keep encrypted material outside the checkout and managed
   templates. Verify grants, denial semantics and rotation independently. Do
   not place either value in arguments, logs, receipts, journals, Build,
   Actions or repository secrets.
3. **Declared enrollment and recipe — separate configuration approval.**
   Update the declared repository policy through its existing owner, including
   the exact repository, protected target, control ref, policy digest, check
   plan and allowed actor identities. Never adopt a private local policy as
   evidence of remote enrollment. Author the schema 7 recipe through the
   installed `dbsctrctl initiative-auto recipe-author --from SOURCE` path
   binding the authority checkout, committed manifest, account, writer agent,
   credential role references and exact selected slices with plan digests.
   Run `dbsctrctl initiative-auto recipe-preview` and inspect its canonical
   bindings and digest. Preview writes no token and creates no grant. For a
   reviewed Auto manifest containing B waiting on A, validate with
   `dbsctrctl initiative-check --auto-waiting --manifest PATH --json` before
   preview; manual checks and receipts stay strict.
4. **Two-slice Start preview and grant — separate exact approval.**
   Select exactly two operator-reviewed unreleased slices A and B from one
   approved Initiative scope, with B depending on A and unstarted. Present the
   exact preview with both committed scope snapshots, plan digests, feature
   refs, repository, target, actor, policy, writer, controller, CI plan,
   expiry, allowed operations and explicit zero-or-qualified repair limit.
   Approve only that exact preview. No grant inherits this preparation.
5. **Installed delivery and restart proof — separate execution approval.**
   Deliver A through a ready PR with fresh exact-head native green checks, the
   ordinary actor, protected rebase merge and verified source inclusion. Close
   the originating conversation and restart the local controller before B
   starts. Recover the same grant and journal, recheck authority and A's
   landing, then launch B exactly once in its own checkout from a base
   containing A. Verify B's independent exact checks and protected landing.
   Read both PR head and merge identities, current attempts, expected
   post-merge runs and journal tally from a fresh session. Reconcile any
   uncertain effect before retry; appending a landing receipt needs a separate
   approval.
6. **Tracker handoff — separate Discovery update after accepted evidence.**
   Once the delivery owner records accepted installed ready-publication,
   exact-candidate, ordinary protected merge, outcome-correlation, recovery
   and rollback evidence, update tracker INT-019 and the
   `ready-merge-delivery` slice with only safe references and outcomes. Then
   reconnect `jira-pilot` for its own separate live authorization. No Jira
   access or tracker write occurs during qualification.

## Source fixes owned by the ready slice

The ready `github-qualification-source` slice closes two source gaps found
during this handoff. It authorizes local source implementation and tests only;
no host, credential, enrollment, recipe installation or grant is part of it.

- **Installed qualification recording (INT-036).** Add the explicit local
  operator command `dbsctrctl initiative-auto qualify`. Without requiring a
  recipe or grant, it discovers the owned live loopback OpenCode service,
  proves its live identity through the existing transport, computes the
  loaded controller and native writer fingerprints, and atomically records or
  replaces only a valid owner-only schema 1 qualification witness in repository
  custody. Missing, malformed, unavailable or mismatched identity refuses
  without writing a witness, credential, grant or remote effect. A later
  source change invalidates the recorded witness until the operator qualifies
  again.
- **Auto waiting-dependency validation (INT-037).** Add explicit
  `dbsctrctl initiative-check --auto-waiting` validation for a reviewed Auto
  manifest whose ready slice waits on a ready but undelivered prerequisite.
  Default `initiative-check`, manual `initiative-receipt` and every delivery
  guard retain strict dependency refusal; the explicit mode does not create a
  manual launch or grant authority.

## Open readiness questions before live work

- **Pilot slice pair.** No currently ready, unstarted, dependent A/B pair is
  committed in this Initiative or in the tracker Initiative. The operator must
  approve the exact two slice definitions, artifacts, plans and dependency
  before adding them to a manifest or recipe. Do not reuse a delivered slice,
  invent a dependency or silently start unrelated work under qualification.
- **Installed source freshness.** The installed helper must match the reviewed
  source generation and the controller and writer must be requalified after
  source changes using the supported qualification command from the delivered
  source slice. Verify the exact installed paths, checksums and user-manager
  state before the inert test and again before any live grant. Never
  hand-author or synthesize the qualification witness.
- **Credential role and target policy readback.** Confirm hosted denial
  semantics, effective branch rules, required check producers, current base
  and control writers without assuming Forgejo `local/ci`, a UI merge or a
  previous test proves GitHub protection or credential separation.

## Acceptance and handoff

The slice stays in Discovery until the open questions have approved answers
and the two reviewed slices can be represented without weakening the manifest
or protection checks. Build work for an installed capability gap requires a
fresh slice receipt and exact scope approval; this handoff does not issue one.
The already-implemented source contracts remain the implementation authority.
Qualification evidence stays private and target-scoped; this public document
records only safe status, decisions and links.
