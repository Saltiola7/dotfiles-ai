# DBSCTR Initiative Auto and forge parity

## Discovery status

The operator approved the context ownership below, one bounded approval for
selected Initiative slices, unattended continuation after a Build session closes,
and Forgejo merge qualification in an isolated protected homelab repository.
Implementation, deployment, and remote actions remain separate delivery steps
under the applicable lifecycle approvals.

DBSCTR has per-PR coordinated delivery on GitHub and a Forgejo local completion
route. The Forgejo adapters support pull requests, exact required CI evidence, and
protected merge. The deployed Forgejo merge API verifies the expected source head.
The qualified repository-scoped guard binds the merge to the tested base.

The first outcome is one approved Initiative delivered across its selected
slices with the same user-facing Draft PR and Auto choices on either qualified
forge. The operator can see progress, CI failures, and the next required action
per slice. Tempo remains a downstream consumer.

## Context ownership

| Bounded context | Home | Owns | Reads |
| --- | --- | --- | --- |
| DBSCTR Lifecycle | dotfiles-ai | Provider delivery, exact Initiative approval, continuation and delivery state, CI reconciliation, live tally | Activated preference and repository policy, approved specifications, native CI and forge evidence |
| Dotfiles AI Distribution | dotfiles-ai | Private TOML preference, configuration validation, rendering and activation | Existing coordinator mode and repository enrollment contract |

The forge and selected native Build runtime supply capabilities. Runtime changes
requiring a new owning context reopen Discovery. Native review, trusted checks,
branch protection, and operation authorization remain the acceptance authorities.

## Specifications

- [Delivery preference](DELIVERY-PREFERENCE.md)
- [Initiative Auto and CI recovery](INITIATIVE-AUTO.md)
- [Forgejo parity](FORGEJO-PARITY.md)
- [Installed personal GitHub qualification](GITHUB-AUTO-QUALIFICATION.md)

Use the existing [DBSCTR Lifecycle profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md)
and [Distribution profile](../../specs/dotfiles_ai_distribution/PROFILE.md) for
stable runtime and policy defaults. Reuse [coordinated delivery](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md),
[Forgejo local registration](../../specs/dbsctr_v3_lifecycle/features/forgejo-local-registration.md),
and [workflow integration CI](../../specs/dbsctr_v3_lifecycle/features/workflow-integration-ci.md)
as existing contracts. This Initiative has its own manifest so existing
Initiative digests and approvals retain their original scope.

## Slice and dependency plan

The [Initiative manifest](MANIFEST.json) records requirements, ownership and
dependencies. The delivery preference, Forgejo PR parity and Forgejo CI source
slices have landed on `main`. [Delivery preference PR](https://github.com/Saltiola7/dotfiles-ai/pull/347) ·
[Forgejo PR parity PR](https://github.com/Saltiola7/dotfiles-ai/pull/350) ·
[Forgejo CI parity PR](https://github.com/Saltiola7/dotfiles-ai/pull/351)

An earlier isolated v15 repository verified green and red statuses from a
separate CI identity. A restarted receipt reader accepted both exact results and
rejected missing, stale, and misattributed evidence. The guarded merge source
has landed with all required GitHub checks passing. The approved guard is
installed on the private test repository and passed the 31-case harness on
its native Git runtime. The live fixture passed eight cases, including a stale
competing merge and lost-response reconciliation.
[Forgejo merge source PR](https://github.com/Saltiola7/dotfiles-ai/pull/352)

All seven Forgejo-first delivery slices have met their acceptance criteria. The private
acceptance tally recorded the installed qualification, `auto-qualification`, as
acceptance-complete on 2026-11-27.
In the protected Forgejo continuation test on native Linux, slice A landed through independent
required CI and the ordinary guarded merge. The originating OpenCode session
closed before the controller restarted. The same grant and journal authorized
one first launch of dependent slice B from A's protected landing. Independent
readback verified both deliveries. This establishes installed Forgejo
continuation in the enrolled fixture.
[Initiative continuation source PR](https://github.com/Saltiola7/dotfiles-ai/pull/357) ·
[GitHub managed composition PR](https://github.com/Saltiola7/dotfiles-ai/pull/362)

CI recovery and tally has landed. Its approved contract covers one shared
repair for an in-scope source fix or a verified infrastructure retry on a
qualified target. It also covers a private read-only tally for progress,
evidence age, next action and budget. Installed Forgejo qualification comes
first. The operator has since approved GitHub qualification to run in parallel
with the Forgejo consumer work, under the operator-identity reading in the
[consumer Initiative](../dbsctr-forgejo-consumer-auto/CONSUMER-AUTO.md#operator-identity).
[CI recovery and tally PR](https://github.com/Saltiola7/dotfiles-ai/pull/386)

| Slice | Depends on | Acceptance evidence |
| --- | --- | --- |
| `delivery-preference` | Existing workflow policy | Default Draft PR. Personal Auto and exact-task override resolve predictably. Existing enrollments and records still load. |
| `forgejo-pr` | Existing local Forgejo identity | Provider adapter and fixture coverage for draft and ready PRs, idempotent lookup, and exact head and repository identity. |
| `forgejo-ci` | `forgejo-pr` | Normalized candidate-bound CI evidence and diagnostic status, including incomplete and paginated results. |
| `forgejo-merge` | `forgejo-ci` | Protected isolated fixture proves ordinary-actor merge, stale-base rejection, and lost-response reconciliation. |
| `initiative-continuation` | `delivery-preference`, `forgejo-merge` | One exact grant and two dependent slices delivered through protected private Forgejo. Close the originating session and restart the controller before the second launch. Verify durable dispatch and material drift handling. |
| `ci-recovery-and-tally` | `initiative-continuation`, `forgejo-ci` | One shared repair for qualified source or infrastructure failures, fenced rechecks and actionable stall evidence, and one read-only text and JSON tally. |
| `auto-qualification` | `forgejo-merge`, `ci-recovery-and-tally` | Qualify the current installed release on private Forgejo and native Linux. Verify protected continuation, one shared attempt for a qualified repair class, fresh CI, and private status readback. |
| `github-recipe-tooling` | `auto-qualification` | Delivered in [#421](https://github.com/Saltiola7/dotfiles-ai/pull/421) at `88ef42a2`: offline recipe authoring, validation and digest preview. |
| `github-protection-reader` | `github-recipe-tooling` | Delivered in [#488](https://github.com/Saltiola7/dotfiles-ai/pull/488) at `7bda804f`: schema 7 credential-role binding and GET-only verifier source, with source tests only. |
| `github-qualification-source` | `github-recipe-tooling`, `github-protection-reader` | Ready for [Build planning](#github-qualification-source-handoff): installed qualification witness recording and explicit Auto waiting-dependency validation. Source only; no host, credential or grant qualification. |
| `github-auto-qualification` | `github-recipe-tooling`, `github-protection-reader` | Personal `dotfiles-ai` pilot. Require installed qualification and a separate grant for the [two-slice restart proof](#personal-github-pilot). See [installed qualification handoff](GITHUB-AUTO-QUALIFICATION.md). |

Work on the preference and Forgejo adapter is independent at the contract level.
Build must serialize edits to shared lifecycle entry points and tests. A
repository still needs exact enrollment and a qualified capability record for
live delivery.

Tempo changes, a mandatory Forgejo upgrade and promotion of Dagger to a required
check are outside this Initiative. Provider qualification verifies whatever
required CI the target has already approved.

## GitHub protection reader handoff

**Source delivered.** PR [#488](https://github.com/Saltiola7/dotfiles-ai/pull/488)
merged at `7bda804f`; the source acceptance is complete and the slice is
delivered. This records no installed target, host or provider qualification.
The original source contract and build handoff below remain the reference for
requalification and the installed work tracked by `github-auto-qualification`.

The operator approved the personal pilot design and risk boundary (INT-033–035).
Before requesting Build authority, recheck the protected base and committed
artifacts, generate the critical-risk Python/Security applicability plan
and present the exact launch preview. Readiness authorizes no live effect.

Use [the source gate plan](GITHUB-PROTECTION-READER.plan.json) for
`GITHUB-PROTECTION-READER-001`. Discovery imports documentation only. At
Build, first reproduce the stale readiness assertion in
`tests/test_forgejo_consumer_initiative.py`. Update it to require delivered
recipe tooling, a delivered reader and both dependencies for GitHub
qualification.

| Owner | Future work and acceptance |
|---|---|
| Lifecycle, one source writer | Implement the [adapter contract](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#personal-github-protection-reader) in `private_dot_config/dotfiles-ai/integration_coordinator/{client,github}.py` and its local controller wiring. Serialize shared CLI, fingerprint and lifecycle docs with other cycles. Preserve disabled, hosted and Forgejo behavior. |
| Distribution | Own the [custody contract](../../specs/dotfiles_ai_distribution/features/integration-coordinator-rollout.md#personal-github-pilot-custody), disabled rendering, unit wiring and runbook. Agree role references before implementation. One writer per shared file; separate host authorization after source delivery. |
| Independent reviewer | Verify exact source, role separation and fault cases. Require supervised draft delivery, current native checks, protected merge and verified readback. Deployment and operation evidence belong to paired qualification. |

Use controlled transports in the integration and Initiative suites. Assert
the exact method/path and credential role for every read and mutation,
including restart. Exercise missing, swapped, overprivileged and expired
identities, ambiguous denial, changed branch rules or policy, wrong actor,
missing partition, wrong producer, stale base, lost response and disabled
rollback. Require zero unauthorized writes and one reconciled result.
Before live enrollment, establish actual provider denial semantics, complete
visibility of effective rules and control writers, and paired inert host
evidence. Unavailable evidence holds the pilot.

Separate later decisions cover Build, publication and merge, paired install,
operator credential setup and control protection, enrollment PR, native
witness, reversible Auto preference, launch permission and the exact
two-slice Start. No work-organization enrollment inherits this pilot.

## GitHub qualification source handoff

`github-qualification-source` is ready for Build planning under the
[installed qualification handoff](GITHUB-AUTO-QUALIFICATION.md). The source work
is critical-risk Python and Security because it touches private installed
identity evidence and readiness authority. Use
[the source plan](GITHUB-QUALIFICATION-SOURCE.plan.json) for
`GITHUB-QUALIFICATION-SOURCE-001`.

| Owner | Acceptance |
|---|---|
| Lifecycle | Add an explicit local operator command that qualifies the installed controller and native writer against the live owned loopback service and atomically records or replaces only a valid owner-only schema 1 witness. Refuse missing, malformed, unavailable or mismatched identity without writing a witness, grant, credential or remote effect. |
| Lifecycle | Add explicit `initiative-check --auto-waiting` validation for a reviewed Auto manifest with a ready slice waiting on an undelivered ready prerequisite. Keep ordinary `initiative-check`, manual receipt issuance and stricter delivery checks unchanged outside that explicit mode. |

No host installation, credential provisioning, enrollment, recipe publication,
live pilot grant or tracker activation belongs to this source slice. Preserve the
installed source qualification requirement: any changed controller or writer
source still requires a fresh operator qualification witness.

## Personal GitHub pilot

`github-auto-qualification` remains in Discovery. The installed restart proof
above is for the Forgejo fixture. The GitHub managed composition is source
evidence: it reads an owner-only recipe, previews Start, resumes the private
journal and guards ordinary protected rebase delivery. The [checked-in coordinator
configuration](../../../.github/dbsctr-integration.json) is disabled, not evidence
of live enrollment. Neither source tests nor reconciliation of an already admitted
PR proves a first launch after restart.

**Missing before a live grant:**

- Use the installed, qualified recipe tooling to validate the private GitHub
  recipe and preview the canonical digest that Start will bind. The preview must
  show which repository, target, actor, policy, writer, controller and CI plan
  it selects, without recording a token or creating a grant.
- Fresh readback of the installed writer and local controller fingerprints and
  their exact enrollment: personal `dotfiles-ai`, protected `main`, requester
  and merge actor, control root and active repository policy. Verify hosted
  authentication independently of the invoking worktree: the local authenticated
  owner supplies the personal operator's repository-limited, fine-grained credential
  (contents and PR write, necessary reads, no administration). Build gets only
  its activation reference; no operator token reaches Build or GitHub Actions,
  including through a repository secret.
- Read GitHub's effective rules and required checks. Preserve the [existing
  Actions workflow](../../../.github/workflows/test.yml) (`test (3.14)` on PRs)
  and the full native required check plan. Changed candidates must trigger fresh
  checks from the expected producers. Strict current-base, check and applicable
  review rules must bind administrators too; no bypass. Forgejo's `local/ci`
  cannot substitute for GitHub Actions.

**Installed acceptance still to demonstrate:**

1. Preview one expiring grant for exactly two reviewed slices, A and B, with B
   depending on A. Show their actual IDs, committed scope and plan digests,
   feature refs, recipe and enrollment bindings, expiry, allowed operations
   (launch, admit, ordinary merge) and repair budget. Preserve explicit
   zero-repair grants; offer a shared repair only for a class already qualified
   on this target. Preview is read-only; approval of the exact preview
   authorizes the run. Extending its scope requires new approval.
2. Land A through a ready PR. Verify native green checks for its exact head,
   tested candidate and current base, the protected rebase merge and A's source
   inclusion on `main`. B must still be unstarted.
3. Close the originating conversation **and restart the local controller before
   B starts**. With the conversation still closed, recover the same grant and
   journal, recheck authority and A's protected landing, and launch B exactly
   once in its own checkout on a base containing that landing. A repeated wakeup
   must resolve to the same activation and first Build request.
4. Require B's own fresh native green checks and ordinary protected landing.
   From a fresh independent session, read both GitHub PR head and merge IDs,
   current check attempts and expected post-merge runs. Verify source
   correspondence on the protected ref for both and compare with the two
   deliveries in the journal tally. This readback appends nothing; appending
   a landing receipt requires a separate exact preview and approval.

Recheck the grant, enrollment, protections and candidate before each effect.
Reject evidence for a stale candidate or the wrong PR head; a landing-receipt
refusal on an unrelated cycle does not demonstrate this pilot. Red, ambiguous
or missing results stop advancement. For an unknown dispatch, publication or merge, retain
the reservation and reconcile from authoritative readback without a second
launch, PR or merge.

Draft PR remains the shared default. Any pilot-only Auto activation must be
separately approved, target-scoped and reversible. Discovery authorizes no
installation, enrollment, preference change, grant, publication, merge or receipt
append. Work-organization enrollment is a later independent decision under
its own identity and policy, not an effect of personal qualification.

## Build handoff

- **Risk.** Preference behavior is elevated. Any live unattended publication
  or protected-base merge is critical.
- **Delivery intent.** Review and test managed source in a linked checkout.
  Qualify remote actions separately on the protected Forgejo fixture and the
  personal GitHub pilot, each under its own approval.
- **Validation.** Reuse the workflow policy, Initiative registration, provider
  adapter, coordinator, and CI repair test suites. Native fixture evidence is
  required for production claims about forge behavior, CI, restart recovery,
  and protected merges. Run the repository publication checks for the exact
  source set before receipt or promotion.
- **Gates.** The development kernel and Review/Integrate apply to every Build
  slice. Release, Deploy, Operate, and Maintain/Retire apply where a slice
  qualifies or activates installed or remote behavior. Record applicability
  and actual gate evidence in each scope-specific plan.
- **Readiness.** The manifest records Discovery decisions and dependencies.
  Promotion requires stable committed specification authority, evidence for
  required prerequisites, fresh receipt and preflight, and the current
  applicable approval. An isolated fixture can establish a capability. Any
  production enrollment requires its own verified authority.
