# Prove launch recovery and coordinated delivery

**Captured acceptance contract · `dotfiles_ai_distribution` owns paired
qualification.** Follow the existing [Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md),
[Linux rollout](../native-slice-builders/WORKER-EXECUTION.md#rollout-and-acceptance)
and [integration rollout](../../specs/dotfiles_ai_distribution/features/integration-coordinator-rollout.md).
Use the existing test, policy, installer, credential and deployment owners.
No installation, live worker run, remote enrollment or protected write is
authorized by this plan. L1 can collect Omarchy evidence. L2 requires L1,
A4 and verified `linux-rollout-source` delivery (#533 merged; proof pending).
L3 adds A5. Verify Omarchy before L5. RHEL IAP SSH recovered on 2026-12-26
after exit 255; renew inventory and check CLI and updater drift before use.
A2 `review-proof` is deferred with `review_unavailable`;
A3 `target-turn` merged in #542 and A4 `managed-run`
qualifies sequential supervised and terminal-consented multi-worker
`BEGIN`/`discovery-approval`/`draft-worker-batch` modes before A5
`swarm-view` and this qualification.

## Controlled acceptance before rollout

**Review question: what distinguishes useful concurrency from a retry storm?**
Use isolated services and disposable Git repositories; capture actual old and
new objects, claims, execution IDs, check inputs and native call counts. The
following are acceptance conditions, not measurements.

| Exercise | Observable pass condition |
|---|---|
| Three ordinary launches reviewed at A; target becomes B then C | One verified review. Each clean eligible checkout advances directly to C at most once in its attempt. Exact current proofs, one cycle per member, zero terminal confirmations and zero publication or CI calls at launch. |
| A further move during final check; repeated notifications and two resumptions | One waiting reason per affected group, no busy retry, no extra approval. A later authorized turn uses the newest eligible tip. Lost replies and crashes at every mutation boundary recover the existing effects or hold. |
| A3 ordinary merge and completion proof | Prove merge settings/no-effect, derived required checks, tested-tree proof, completion order, observation window, push-check classification, coordinator digests/proof, managed-route states, completion capacity, turn-record bound and archive bound per [runtime contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts), [runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting), [runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle), [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger) and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior); observation covers only enrolled plan `push` producers (default-setup code scanning results are not observed), failure reason is hashed into `failure_digest` and report carries `native_push_checks_failed`, and held no-row deliveries consume the observation window every tick; assert `completion_capacity`, next-admission `record_size_limit`, turn-record `invalid_population` at 4,128, `native_push_checks_unenrolled`, `native_merge_queue_unsupported`, `integration_publication_enrollment_digest_missing` and `integration_publication_strategy_not_merge`; accept no redundant post-merge full-suite rerun; hold unknown or mismatched tree/base; reject rebase-only or stale-shaped new submissions and prove new enrollment/delivery is merge-only while historical rebase decoding remains readable. |
| A4 launch decisions | For `BEGIN`, `discovery-approval` and `draft-worker-batch`, exercise the real CLI boundaries with controlled transports: supervised sequential, a terminal-consented wave, denial, stale digest, wrong service/project/variant, revoked, saved, non-interactive and caller-reported consent. Assert refusal before mutation and an unclaimed serial option. A missing recorded Swarm coordinator gives `coordinator_missing`, exit 3 and no replacement. |
| A4 contention | Admit two disjoint eligible writers with separate checkouts. Race two controllers for a third at capacity. Test duplicate cycles, aliases, parent paths, shared imports, resources and a second grant. Assert bounded occupancy before any fast-forward. Reject changed capacity or authority between claim and issue. Serialize registration and protected publication. |
| A4 recovery | Interrupt create, park, registration, release, consumption and publication before and after each effect. Reopen the same journal with exact, missing and contradictory observations. Reuse the original identities. On uncertainty observe siblings, hold new wave effects and retain reservations. Revoke before and after claim. Check native call counts, including zero duplicate sends. |
| A4 outcomes | Replay verified draft publication, protected inclusion and final stop/failure, then inject conflicting and cross-worker returns. Count one bound outcome per completed dispatch. A missing inbox item, cancellation, held state or dispatch report cannot prove success. Only verified inclusion releases a merge dependency. Require separate readiness, event retention and real overlap observations for #454. |
| Linux rollout source prerequisite | Resolve `head_changed_beyond_base_refresh` for #533 through supported evidence before L2. Rehearse explicit `--project` selection, scoped RHEL updater and preview-safe state-database guard from one fresh pin. Preserve D8. |
| Fifty named requests, distinct checkouts and simultaneous contenders for the same members | Exercise concurrency with a controlled barrier. Keep all fifty in the denominator. Each member is registered once or has an explicit pending/held reason; duplicates cannot consume it twice. Once stable, all eligible members finish. Include a separate overlapping-write case, a dependency, a full queue and an oversized review. |
| Fifty waiting PRs on one target, repeated advances, another target still active | No branch writes by waiters and no refresh fan-out. One final owner per target. One guarded update at most for a selected revision/base. Coalesce equivalent demand, preserve in-progress runs and let the other target advance independently. |
| One check unaffected, another input changed, one missing receipt | Preserve the first execution under qualified policy, rerun the others and affected dependants. Reject stale current-candidate decisions even with a green status. Verify required native checks and fresh review. |
| Two clones race duplicate freeze/turn claims, or freeze against refresh, publication or repair in both orders | Exercise all four duplicate freeze/turn orderings plus either overlap order for every pair through the remote control-branch exclusion ledger over the existing expected-head CAS append path: exactly one CAS winner or provably disjoint full refs; loser exposes no local marker/checkpoint and makes no native effect; claim/release validate enrollment, policy, native guard, expected head, before-images and owner identity (authority digest for authority-bound claims, stable repair principal for repair claims); same owner/refs is idempotent; release is owner-only with the same owner identity; a definite pre-effect refusal releases only the matching claim while uncertain/ambiguous/unsettled outcomes retain it; no elapsed time releases; unavailable, credential-loss or unknown/empty visibility holds; local markers remain intra-clone only. Cover exact local-fence and transition-kind admission with binding refusals. |
| Target-turn enrolled publication and repair entry points (and a separately implemented freeze caller; no production freeze caller exists in this tree) act on one target while another shared claim or reserved/uncertain effect exists | Enrolled local `final-push`, managed `ready()` and gateway `submit` claim the feature ref through enrolled ledger client before push/create/ready; repair claims repair ref through admitted transition kinds before reservation/effect; the publication claim is acquired before first effect held until release/settlement and not re-read from ledger per effect, with applicable initiative authority fence (managed/draft-batch: retained activation, delivered writer release, current grant operation, worker lineage) and required tree proof rechecked before each effect; shared freeze claim API (API-only here) requires all frozen member refs plus landing ref before local markers/checkpoint and release after closed/settled generation; claim/release retry bounded after control-tip move, failed release surfaced, retained completed publication releases via production settle; managed ready rechecks current grant before marking effect issued; repair claim rules and limit follow [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization) and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion); `command_batch_publish` pushes and creates draft outside shared exclusion after batch claim settles, as pre-existing batch flow outside this slice; clear, definite pre-effect refusal releases claim, uncertain effect retains it; local markers never substitute. |
| Ordinary local `final-push` of an unenrolled cycle ([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)) runs while enrolled coordinator tasks or claims exist | It publishes using local-only custody | It writes no shared ledger claim, uses no new credential and keeps existing local publication behavior; it is explicitly not protected by shared exclusion as a known threat-model gap, so overlap is not refused by the ledger; a claim-only publication credential remains a later GitHub pilot G2 qualification outside A3. |
| Confirmed failure repeats across retry, revision, clone or restart, or a reviewed plan sets default ceiling or explicit zero, or clean refresh/evidence readback occurs | One shared-ledger repair reservation per delivery obligation/authorization with obligation ceiling derived from the reviewed grant `repair_limit`; same authorization idempotent, competing owner refused, no second repair over the ceiling, explicit zero refuses all; clean refresh, evidence readback and observed in-progress runs spend none; local per-fingerprint `ci-repair` consults the bound ceiling for an enrolled obligation and is not cross-clone authority; `ci-repair` fails for the PR whose outbox packet is unreadable and refuses every repair when an unreadable packet's PR cannot be determined (`integration_enrolled_obligation_unavailable`); repair claim rules and limit follow [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization) and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion). |
| Tracked turn crosses base movement, refusal, hold lifetime, one renewal, CI run observation, merge or unsettled effect | Turn principal, first-confirmation reuse without ledger append, `owner_changed` replacement, one-renewal 90-minute hold, reservation and native rechecks, closure, replayable ledger path, first-CI-only `turn_ci`, per-tick turn-directory reads and the 4,128-record `invalid_population` bound follow [runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); base movement or expiry requires fresh confirmation/turn, strict current-base and administrator enforcement hold, and required checks derive from observed protection matched to enrolled `pull_request` producers via [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior). |
| Target-turn source verification contracts D11–D12 | Tests construct the production `GitHub` adapter and production construction sites with controlled transports/Git fixtures, assert the exact guard/refusal reason and zero effects, and cover both overlap orders, claim admission before effect, proof/no-effect paths, owner authority binding, pre-effect release, tracked-turn replay and grant-derived ceiling, hosted-scan classification with once-only reporting, claim release retry/settle, completion capacity and turn-record bounds, malformed enrollment, merge-queue exposure, derived required checks, batch-publish outside claim coverage and unreadable-outbox refusal per [runtime contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts), [runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle), [runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior). Run the same `ty check --output-format concise --extra-search-path private_dot_config/dotfiles-ai --extra-search-path tests --extra-search-path dot_local/share/dotfiles-ai --extra-search-path .` at base and candidate HEAD over changed source/test files: normalized multiset yields zero new diagnostics for changed files with no suppression or weaker configuration. |
| Frozen batch against a refresh, publication or repair with a late or ambiguous outcome | One owner or proven disjoint refs; unknown visibility, credential loss, coordinator loss and ambiguous outcome hold; a late identical-tree receipt for a different landing commit cannot advance the local ref. |
| Shared suite fails, production trigger appears, approval is revoked, or clock jumps | Hold affected work before the next effect. Allow only proven disjoint progress. Exercise recovery under the same intent, material reapproval, expired technical proof, independent live authorization and durable revocation. Time alone never invalidates the new operator decision. |
| A worker, controller or Swarm view disappears | No duplicate dispatch or admission, no prompt-based release and no dependency on the original conversation. Restore a consistent tally. A spoofed or absent hint cannot change state. |

**Text Equivalent.** Count distinct decisions, attempts, check executions and
verified outcomes. Pressure many launches independently, but force competing
ref writers through the same remote-ledger owner. Duplicate freeze/turn and
overlapping publication or repair claims must have one CAS winner or disjoint
full refs; owner identity binds enrollment and policy plus the grant/authority digest for authority-bound claims or the stable repair principal for repair claims, so release requires the same owner identity and does not distinguish one operator's competing
clones; a definite pre-effect refusal releases the claim while uncertainty
retains it and no elapsed time releases; missing, unavailable or
credential-lost visibility holds, and local markers never arbitrate across
clones or hosts. Target-turn enrolled publication and repair entry points, claim scope, claim
hold/fence/release, repair claim rules and limit, tracked turn and completion
behavior follow [runtime reconciliation contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts),
[runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization),
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion),
[coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion)
and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior): a publication claim reuses the frozen-approval owner and an approval change stops the retry before any ledger call at the retained `prepared` step, leaving the old claim to an invocation holding the old record; a single
shared repair reservation per delivery obligation counts across retries and clones
with its ceiling derived from the grant repair limit, refuses explicit zero,
ignores clean refresh/readback, and local `ci-repair` consults that bound ceiling
without cross-clone authority and refuses the PR whose outbox packet is unreadable
or every repair when an unreadable packet's PR cannot be determined
(`integration_enrolled_obligation_unavailable`). Merge preflight, merge-only
enrollment, malformed-enrollment refusals, tested-tree proof, completion order,
observation window, push-check classification and managed-route states follow the
same contracts. Archive bound, completion capacity and turn-record bound follow
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).
Tests construct production adapters and construction sites with exact refusal
assertions; `ty` has zero new diagnostics over changed files. A failure must stay
attributable rather than disappear from the denominator. A simulated population of
fifty is not evidence of fifty live agents.

For source gates use the repository's frozen test group and PR Python target
(`uv run --frozen --python 3.14 --group test pytest -q` with affected nodes).
Use Python compilation for affected helpers, Bun and rendered configuration
where applicable, and existing CI partition and public-tree checks. Add
behavioral cases to the existing owners:

- Launch and native review: suites in [LAUNCH](LAUNCH.md) and [OPENCODE](OPENCODE.md).
- Managed recovery: `tests/test_integration_initiative_authority.py`,
  `tests/test_integration_initiative_controller.py`,
  `tests/test_initiative_managed_cli.py`, `tests/test_worker_continuation.py`,
  `tests/test_initiative_wire_overlap.py`, `tests/test_draft_worker_batch.py`,
  `tests/test_draft_batch_enroll.py`, `tests/test_initiative_managed_registration.py`,
  `tests/test_initiative_service.py`, `tests/test_integration_initiative_opencode.py`
  and `tests/test_swarm_home.py`. Use the [wire fixture](../native-slice-builders/WIRE-OVERLAP-QUALIFICATION.md)
  for protocol evidence only.
- Target ownership and evidence: `tests/test_dbsctrctl.py` batch cases,
  `tests/test_integration_runtime.py`, `tests/test_integration_controller.py`,
  `tests/test_integration_github.py`, `tests/test_integration_revocation.py`
  and `tests/test_evidence_reuse.py`. Keep provider-specific regressions.
- Distribution: `tests/test_worktrunk_native_policy.py`,
  `tests/test_remote_workflow_policy.py` and `tests/test_portable_distribution.py`.
  Report unavailable/skipped capabilities explicitly. A passing source suite
  does not establish an installed result.

### Managed-run evidence handoff

**Discovery proposal for `MANAGED-RUN-001` only · awaiting adoption.**
After adoption, the primary records 525 protected tests for local Test-driven
implementation (TDD). Defer the four integration cases below to required
GitHub CI. They do not block local TDD. Before merge, require independently
verified hosted passes for all 529 IDs on the exact candidate. The local
gate receipt covers only the 525 protected cases.

Four gates through Contract passed under the current authority. TDD is
pending after earlier failures. Keep the hold, failed attempts and withheld
evidence. This draft authorizes no execution. Adopting it requires committed
Discovery and a separately approved amendment. Recheck the effective receipt
and revalidate all eight required gates in order under the [Lifecycle plan](LIFECYCLE.plan.json).

**Why defer these four cases locally?** The earlier protected diagnostic passed
517 of 521 cases. The outer sandbox disables nested user namespaces and
reports unmapped owners for Git and Bubblewrap. Keep the original tests,
executable ownership checks and production sandbox intact:

- `tests/test_draft_batch_enroll.py::test_draft_wave_requires_exact_pull_claim_on_first_observation_and_recheck`
  creates evidence in a disposable cycle before checking the pull claim.
- `tests/test_initiative_forgejo.py::test_managed_forgejo_begin_and_verified_local_completion_use_schema_six`
  checks trusted Git in `[osxkeychain]`, `[systemd]` and `[late-branch-switch]`.
  The first two also capture evidence. The last must refuse registration
  after the branch changes.

**Which cases count?** Collect the retained 16 pytest selectors afresh.
The two selectors above identify the four locally deferred cases. The other 14
must select the original 517 plus eight journal regressions: two variants
of `test_a4_journal_custody_auto_confirmation` and six of
`test_a4_journal_custody_admission_requires_verified_idle`. Reject duplicate
IDs before hashing. Include parameter suffixes and compute SHA-256 over
`json.dumps(sorted(nodeids), ensure_ascii=True).encode("utf-8")` with
default separators and no trailing newline.

| Expected selection | IDs | SHA-256 |
|---|---:|---|
| Original, excluding the eight journal cases | 521 | `fed388360e0481c501066e4b8a3a24965e96f674e9baee69f293caaf6600e5d6` |
| Deferred locally; required in hosted CI | 4 | `1c681b5da53b7615b8358b8ad400cb444f913527fd005eee7ca6de64ff049f86` |
| Protected TDD | 525 | `b8a2749df8510e00c800616ecb863f5f12f99dba10289991f094b31a2dcc50d4` |
| Disjoint union | 529 | `6566f479dc4fad3ed50e6e701dfd79e13580cc3d1f904741b940697221d8c086` |

These are expected populations. Verify actual collection and execution as follows:

1. Preserve the interrupted host attempt and its original observations.
   Test outcomes and descendant termination remain unknown. Give it no
   credit, leave its scratch state untouched and do not retry it.
2. **Collect locally.** Freeze HEAD, refs, index, working changes, modes,
   absences, relevant untracked inputs, toolchain and declared environment.
   Verify these inputs before and after collection and the protected run.
   A Sol implementation worker collects all 16 selectors without executing
   tests. Keep collection and execution isolated offline with disposable
   Git state, private approval storage, no live credentials or external access
   and no writes by tests or descendants to the real checkout or controller
   state. A different Sol reviewer verifies isolation, the frozen candidate,
   disjoint selections and all four counts and digests above.
3. **Record local TDD.** The primary runs `record-evidence` once for the
   14 selectors in one protected pytest invocation within 600 seconds.
   Verify 525 passes, the TDD gate record and output paths. Report the
   other four as deferred locally. Preserve each attempt separately.
4. **Verify hosted CI before merge.** The primary and independent reviewer
   verify the tested tree against the exact candidate and check the original
   [partition evidence](../../../tests/ci_shard.py) from the same repository,
   commit, workflow run and attempt. Reconcile the 529 expected IDs against
   the full suite. Require one passing setup, call and teardown for each,
   including all four deferred cases. A green summary alone is insufficient.
   Reassess changed inputs before relying on earlier evidence.

Hold the relevant step on missing isolation, input drift, missing, extra
or duplicate IDs within the selection, skips, failures, contradictory
results or uncertainty. Missing hosted proof blocks merge.

Keep affected-suite QA separate. Reconcile the 21 corrected variants with
the other 4,522 historical cases, retained skips and individual Node recheck.
Keep tracker turn, publication, merge, managed operation and deployment
approvals separate.

## Paired qualification and rollback

**Review question: which proof permits the next step?**

| Stage → next owner | Evidence required before proceeding |
|---|---|
| Reviewed source → distribution | Reconcile with `linux-worker-rollout`, the current Auto pilot and local Git owners. Require `linux-rollout-source` delivered on Omarchy with explicit project selection, scoped RHEL updater and preview-safe state database, plus accepted interfaces, current rollout pins and #524 tested-tree/race-proof policy. Reuse compatible evidence; do not create another updater or restore retired partition checks. |
| One pinned generation → Omarchy first, then RHEL | Verify the pin includes A4 and A5. With separate rollout approval, preview both managed targets, preserve local edits, preimages and worktrees. Apply and verify Omarchy first (L1–L4); recheck RHEL IAP SSH and the unchanged preview before L5–L8. Verify installed bytes, activated policy, served model routes, permissions and session readback separately on each host. Never force an apply or restart an active service. A pending restart is inactive. |
| Inert native proof → authorized pilot | Prove real operator attribution only if a qualified issuer exists; A2 is deferred with `review_unavailable` and existing exact approval routes continue. Test explicit false settings, missing enrollment and mixed versions. A missing reader is partial coverage. Runtime, credential, provider and target approvals are independent. |
| Qualified pilot → bounded overlap | Use an expressly authorized non-production target. Observe two genuinely working, disjoint native writers, then controller restart with chat closed and a dependent launching exactly once on the verified predecessor. Exercise independent sessions, two hosts, offline recovery and the shared target fence. Keep serial operation until proof exists. |
| Demonstrated capacity → further concurrency | Increase only within a reviewed resource budget. Retain the lower proven limit for each host and target. Claim fifty live workers only after observing fifty useful simultaneous assignments, exclusive ownership, recovery and accounted outcomes under an explicitly approved test. |
| Verified delivery → maintenance | Read back native inclusion and permissions. Retain private counters for decisions, coalesced events, waits, fast-forwards, executed/reused checks, repair spend, wakes and uncertain outcomes by generation. Requalify on authority, service, protocol, policy or producer change. |

**Text Equivalent.** Promote one compatible source through `linux-rollout-source`
and the rollout first on Omarchy (L1–L4), and only after fresh RHEL IAP
authentication on RHEL (L5–L8). Qualify native decisions when an issuer exists
and a real protected pilot separately; A2 is deferred and existing exact
approval routes remain. Prove small overlap and restart before scaling. A
partial installation, failed guard or incompatible reader stops affected
launches and shared writes.

On rollback, stop admission, preserve reservations, settle uncertain effects
and restore only verified preimages through the existing owner. Older readers
must refuse unknown authority and retain active records. Preserve historical
proof and revocation, report unfinished work and require fresh qualification
before re-enabling. Never turn an unknown grant into an ordinary retry.

## Visual Evidence

Boundary, interaction, state, data/trust and dependency/deployment are
**required: stage and acceptance tables** above. Schema is **not_applicable:
no separate rollout record**. Quantitative is **not_applicable: fixture sizes
are test inputs; no observed performance or capacity comparison**. Distribution
maintains these tables and Text Equivalents with Lifecycle and OpenCode when
the target set, acceptance boundary, source prerequisite or recovery
procedure changes.
