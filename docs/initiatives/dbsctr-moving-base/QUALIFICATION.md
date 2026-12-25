# Prove launch recovery and coordinated delivery

**Captured acceptance contract · `dotfiles_ai_distribution` owns paired
qualification.** Follow the existing [Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md),
[Linux rollout](../native-slice-builders/WORKER-EXECUTION.md#rollout-and-acceptance)
and [integration rollout](../../specs/dotfiles_ai_distribution/features/integration-coordinator-rollout.md).
Use the existing test, policy, installer, credential and deployment owners.
No installation, live worker run, remote enrollment or protected write is
authorized by this plan. Status: `linux-rollout-source` must deliver first;
L1–L4 run on Omarchy only; L5–L8 are gated on restored RHEL IAP SSH
authentication (currently offline, exit 255). A2 `review-proof` is deferred
with `review_unavailable`; A3 `target-turn` is ready and A4 `managed-run`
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
| A3 ordinary merge and #524 completion proof | Prove `merge_method: "merge"` with ordered `[base, head]` parents, provider base-race refusal, durable pre-merge candidate tested OID/tree/parents followed by landed merge-commit proof without depending on the post-merge test-merge ref, `tree(merge_commit) == tree(tested_pr)`, single required `test (3.14)` app `15368` and configured main push checks observed through the real adapter. Prove repository merge-settings preflight, HTTP 405 and disabled-method definite no-effect refusal and reconcile `NoEffect`; prove pending completion revisit and failed push-check behavior (no successful receipt, no automatic success retry). Accept no redundant post-merge full-suite rerun; hold unknown or mismatched tree/base. Reject rebase-only or stale-shaped new submissions and prove new enrollment/delivery is merge-only while historical rebase decoding remains readable. |
| A4 sequential and terminal-consented batch modes | Qualify supervised sequential execution and terminal-consented multi-worker `BEGIN`, `discovery-approval` and `draft-worker-batch` with disjoint claims, recovery and one terminal result per dispatch. Exercise missing coordinator `exit 3`; do not require deferred A2 review proof. |
| Linux rollout source prerequisite | Deliver `linux-rollout-source` on Omarchy before L2–L8: explicit `--project` selection, scoped RHEL updater and preview-safe state-database guard. Rehearse from one fresh pin; preserve D8 and leave `executable_dbsctrctl` outside this slice. |
| Fifty named requests, distinct checkouts and simultaneous contenders for the same members | Exercise concurrency with a controlled barrier. Keep all fifty in the denominator. Each member is registered once or has an explicit pending/held reason; duplicates cannot consume it twice. Once stable, all eligible members finish. Include a separate overlapping-write case, a dependency, a full queue and an oversized review. |
| Fifty waiting PRs on one target, repeated advances, another target still active | No branch writes by waiters and no refresh fan-out. One final owner per target. One guarded update at most for a selected revision/base. Coalesce equivalent demand, preserve in-progress runs and let the other target advance independently. |
| One check unaffected, another input changed, one missing receipt | Preserve the first execution under qualified policy, rerun the others and affected dependants. Reject stale current-candidate decisions even with a green status. Verify required native checks and fresh review. |
| Two clones race duplicate freeze/turn claims, or freeze against refresh, publication or repair in both orders | Exercise all four duplicate freeze/turn orderings plus either overlap order for every pair through the remote control-branch exclusion ledger over the existing expected-head CAS append path: exactly one CAS winner or provably disjoint full refs; loser exposes no local marker/checkpoint and makes no native effect; claim/release validate enrollment, policy, native guard, expected head, before-images and an owner digest bound to enrollment/grant authority; same owner/refs is idempotent; release is owner-only with the same authority binding; a definite pre-effect refusal releases only the matching claim while uncertain/ambiguous/unsettled outcomes retain it; no elapsed time releases; unavailable, credential-loss or unknown/empty visibility holds; local markers remain intra-clone only. Cover exact local-fence and transition-kind admission with binding refusals. |
| Target-turn enrolled publication and repair entry points (and a separately implemented freeze caller; no production freeze caller exists in this tree) act on one target while another shared claim or reserved/uncertain effect exists | Enrolled local `final-push` publication claims the feature ref through the enrolled ledger client before push/create/ready; repair claims the repair ref through admitted transition kinds before reservation/effect; the shared freeze claim API (API-only here) requires all frozen member refs plus landing ref before local markers/checkpoint and release after closed/settled generation. A definite pre-effect refusal releases the claim and an uncertain effect retains it; local markers never substitute. |
| Ordinary local `final-push` of an unenrolled cycle runs while enrolled coordinator tasks or claims exist | It publishes using local-only custody | It writes no shared ledger claim, uses no new credential and keeps existing local publication behavior; it is explicitly not protected by shared exclusion as a known threat-model gap, so overlap is not refused by the ledger; a claim-only publication credential remains a later GitHub pilot G2 qualification outside A3. |
| Confirmed failure repeats across retry, revision, clone or restart, or a reviewed plan sets default ceiling or explicit zero, or clean refresh/evidence readback occurs | One shared-ledger repair reservation per delivery obligation/authorization with obligation ceiling derived from the reviewed grant `repair_limit`; same authorization idempotent, competing owner refused, no second repair over the ceiling, explicit zero refuses all; clean refresh, evidence readback and observed in-progress runs spend none; local per-fingerprint `ci-repair` consults the bound ceiling for an enrolled obligation and is not cross-clone authority. |
| Tracked turn crosses base movement, hold lifetime, one renewal, CI run observation, merge or unsettled effect | Every refresh/merge reservation requires an open confirmed turn bound to the exact refs, head, current base, ticket and generation; 90-minute hold with at most one renewal; base movement requires a fresh confirmation and fresh turn rather than resetting expiry; expired hold is not revived; replayable closed ledger path and transitions reload without extending expiry; `refreshing` before CI-triggering push, `CI running` with exact head and run ID, then `landed` with verified merge commit or `hold released` only after effects settle; expiry never releases unresolved effects; strict current-base and administrator enforcement preserved; #524 single `test (3.14)` app 15368 replaces five checks, with no restored partitions, main push test workflow or redundant full-suite rerun. |
| Target-turn source verification contracts D11–D12 | Tests construct the production `GitHub` adapter and production construction sites with controlled transports/Git fixtures, assert the exact guard/refusal reason and zero effects, and cover both overlap orders, port claim raising before effect, missing test-merge object, HTTP 405/disabled settings, rebase refusal, owner authority binding, pre-effect release, tracked-turn replay and grant-derived ceiling. Run the same `ty check --output-format concise --extra-search-path private_dot_config/dotfiles-ai --extra-search-path tests --extra-search-path dot_local/share/dotfiles-ai --extra-search-path .` at base and candidate HEAD over changed source/test files: normalized multiset yields zero new diagnostics for changed files with no suppression or weaker configuration. |
| Frozen batch against a refresh, publication or repair with a late or ambiguous outcome | One owner or proven disjoint refs; unknown visibility, credential loss, coordinator loss and ambiguous outcome hold; a late identical-tree receipt for a different landing commit cannot advance the local ref. |
| Shared suite fails, production trigger appears, approval is revoked, or clock jumps | Hold affected work before the next effect. Allow only proven disjoint progress. Exercise recovery under the same intent, material reapproval, expired technical proof, independent live authorization and durable revocation. Time alone never invalidates the new operator decision. |
| A worker, controller or Swarm view disappears | No duplicate dispatch or admission, no prompt-based release and no dependency on the original conversation. Restore a consistent tally. A spoofed or absent hint cannot change state. |

**Text Equivalent.** Count distinct decisions, attempts, check executions and
verified outcomes. Pressure many launches independently, but force competing
ref writers through the same remote-ledger owner. Duplicate freeze/turn and
overlapping publication or repair claims must have one CAS winner or disjoint
full refs; the owner digest binds enrollment and grant authority so release
requires the same binding and does not distinguish one operator's competing
clones; a definite pre-effect refusal releases the claim while uncertainty
retains it and no elapsed time releases; missing, unavailable or
credential-lost visibility holds, and local markers never arbitrate across
clones or hosts. Target-turn enrolled publication and repair entry points use
the enrolled ledger client and admitted guard transition kinds; the freeze claim
API is API-only in this tree with no production caller. Ordinary local
`final-push` of an unenrolled cycle is exempt from shared exclusion with
local-only custody, needs no new credential and is a known threat-model gap;
claim-only publication credentials remain later GitHub pilot G2 qualification
outside A3. A single shared repair
reservation per delivery obligation counts across retries and clones with its
ceiling derived from the grant repair limit, refuses explicit zero, and ignores
clean refresh/readback; local `ci-repair` consults that bound ceiling and is
not cross-clone authority. A tracked turn is enforced at refresh/merge
reservations against the current base and head, has a 90-minute hold with one
renewal at most, transitions `refreshing` -> `CI running` with head and run ID
-> `landed` or `hold released`, requires a fresh confirmation on base movement,
never revives expiry, replays through the closed ledger path, and preserves
strict current base, administrator enforcement and the #524 single
`test (3.14)` app 15368 check. Merge preflight reads settings and treats HTTP
405 or disabled merge as definite no-effect; reconcile has a `NoEffect` path
only for definite proof; new enrollment/delivery is merge-only while historical
rebase decoding stays readable; tested-tree proof uses recorded candidate facts
and the landed merge commit, observed main push checks write completion receipts,
pending completion is revisited and failed checks never write a success receipt.
Tests construct production adapters and construction sites with exact refusal
assertions; `ty` has zero new diagnostics over changed files. A failure must
stay attributable rather than disappear from the denominator. A simulated
population of fifty is not evidence of fifty live agents.

For source gates use the repository's frozen test group and PR Python target
(`uv run --frozen --python 3.14 --group test pytest -q` with affected nodes).
Use Python compilation for affected helpers, Bun and rendered configuration
where applicable, and existing CI partition and public-tree checks. Add
behavioral cases to the existing owners:

- Launch and native review: suites in [LAUNCH](LAUNCH.md) and [OPENCODE](OPENCODE.md).
- Managed recovery: `tests/test_integration_initiative_authority.py`,
  `tests/test_integration_initiative_controller.py`,
  `tests/test_initiative_managed_cli.py`, `tests/test_worker_continuation.py`,
  `tests/test_initiative_wire_overlap.py` and `tests/test_draft_worker_batch.py`.
- Target ownership and evidence: `tests/test_dbsctrctl.py` batch cases,
  `tests/test_integration_runtime.py`, `tests/test_integration_controller.py`,
  `tests/test_integration_github.py`, `tests/test_integration_revocation.py`
  and `tests/test_evidence_reuse.py`. Keep provider-specific regressions.
- Distribution: `tests/test_worktrunk_native_policy.py`,
  `tests/test_remote_workflow_policy.py` and `tests/test_portable_distribution.py`.
  Report unavailable/skipped capabilities explicitly. A passing source suite
  does not establish an installed result.

## Paired qualification and rollback

**Review question: which proof permits the next step?**

| Stage → next owner | Evidence required before proceeding |
|---|---|
| Reviewed source → distribution | Reconcile with `linux-worker-rollout`, the current Auto pilot and local Git owners. Require `linux-rollout-source` delivered on Omarchy with explicit project selection, scoped RHEL updater and preview-safe state database, plus accepted interfaces, current rollout pins and #524 tested-tree/race-proof policy. Reuse compatible evidence; do not create another updater or restore retired partition checks. |
| One pinned generation → Omarchy first, then RHEL | With separate rollout approval, preview both managed targets, preserve local edits, preimages and worktrees. Apply and verify Omarchy first (L1–L4); hold L5–L8 until RHEL IAP SSH authentication is restored. Verify installed bytes, activated policy, served model routes, permissions and session readback separately on each host. Never force an apply or restart an active service. A pending restart is inactive. |
| Inert native proof → authorized pilot | Prove real operator attribution only if a qualified issuer exists; A2 is deferred with `review_unavailable` and existing exact approval routes continue. Test explicit false settings, missing enrollment and mixed versions. A missing reader is partial coverage. Runtime, credential, provider and target approvals are independent. |
| Qualified pilot → bounded overlap | Use an expressly authorized non-production target. Observe two genuinely working, disjoint native writers, then controller restart with chat closed and a dependent launching exactly once on the verified predecessor. Exercise independent sessions, two hosts, offline recovery and the shared target fence. Keep serial operation until proof exists. |
| Demonstrated capacity → further concurrency | Increase only within a reviewed resource budget. Retain the lower proven limit for each host and target. Claim fifty live workers only after observing fifty useful simultaneous assignments, exclusive ownership, recovery and accounted outcomes under an explicitly approved test. |
| Verified delivery → maintenance | Read back native inclusion and permissions. Retain private counters for decisions, coalesced events, waits, fast-forwards, executed/reused checks, repair spend, wakes and uncertain outcomes by generation. Requalify on authority, service, protocol, policy or producer change. |

**Text Equivalent.** Promote one compatible source through `linux-rollout-source`
and the rollout first on Omarchy (L1–L4), and only after restored RHEL IAP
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
