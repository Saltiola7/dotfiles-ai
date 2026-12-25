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
| A3 ordinary merge and #524 completion proof | Prove `merge_method: "merge"` with ordered `[base, head]` parents, provider base-race refusal, `tree(merge_commit) == tree(tested_pr)`, single required `test (3.14)` app `15368` and configured main push checks. Accept no redundant post-merge full-suite rerun; hold unknown or mismatched tree/base. Reject a rebase-only or stale-shaped submission. |
| A4 sequential and terminal-consented batch modes | Qualify supervised sequential execution and terminal-consented multi-worker `BEGIN`, `discovery-approval` and `draft-worker-batch` with disjoint claims, recovery and one terminal result per dispatch. Exercise missing coordinator `exit 3`; do not require deferred A2 review proof. |
| Linux rollout source prerequisite | Deliver `linux-rollout-source` on Omarchy before L2–L8: explicit `--project` selection, scoped RHEL updater and preview-safe state-database guard. Rehearse from one fresh pin; preserve D8 and leave `executable_dbsctrctl` outside this slice. |
| Fifty named requests, distinct checkouts and simultaneous contenders for the same members | Exercise concurrency with a controlled barrier. Keep all fifty in the denominator. Each member is registered once or has an explicit pending/held reason; duplicates cannot consume it twice. Once stable, all eligible members finish. Include a separate overlapping-write case, a dependency, a full queue and an oversized review. |
| Fifty waiting PRs on one target, repeated advances, another target still active | No branch writes by waiters and no refresh fan-out. One final owner per target. One guarded update at most for a selected revision/base. Coalesce equivalent demand, preserve in-progress runs and let the other target advance independently. |
| One check unaffected, another input changed, one missing receipt | Preserve the first execution under qualified policy, rerun the others and affected dependants. Reject stale current-candidate decisions even with a green status. Verify required native checks and fresh review. |
| Two clones race duplicate freeze/turn claims, or freeze against refresh, publication or repair in both orders | Exercise all four duplicate freeze/turn orderings plus either overlap order for every pair through the remote control-branch exclusion ledger over the existing expected-head CAS append path: exactly one CAS winner or provably disjoint full refs; loser exposes no local marker/checkpoint and makes no native effect; claim/release validate enrollment, policy, native guard, expected head and before-images; same owner/refs is idempotent; release is owner-only; unavailable, ambiguous, credential-loss or unknown/empty visibility holds; local markers remain intra-clone only. |
| Production freeze, publication and repair callers act on one target while another shared claim or reserved/uncertain effect exists | Freeze claims all frozen member refs plus landing ref before exposing local markers/checkpoint and releases only after the generation is closed and settled; publication claims the feature ref before push/create/ready; repair claims the repair ref before reservation/effect; an uncertain effect retains its claim. |
| Confirmed failure repeats across retry, revision, clone or restart, or a reviewed plan sets default ceiling or explicit zero, or clean refresh/evidence readback occurs | One shared-ledger repair reservation per delivery obligation/authorization; same authorization idempotent, competing owner refused, no second repair over the single ceiling, explicit zero refuses all; clean refresh, evidence readback and observed in-progress runs spend none; local per-fingerprint `ci-repair` ledger is not cross-clone authority. |
| Tracked turn crosses base movement, hold lifetime, one renewal, CI run observation, merge or unsettled effect | 90-minute hold with at most one renewal; fresh turn on base movement; `refreshing` before CI-triggering push, `CI running` with exact head and run ID, then `landed` with verified merge commit or `hold released` only after effects settle; expiry never releases unresolved effects; strict current-base and administrator enforcement preserved; #524 single `test (3.14)` app 15368 replaces five checks, with no restored partitions, main push test workflow or redundant full-suite rerun. |
| Frozen batch against a refresh, publication or repair with a late or ambiguous outcome | One owner or proven disjoint refs; unknown visibility, credential loss, coordinator loss and ambiguous outcome hold; a late identical-tree receipt for a different landing commit cannot advance the local ref. |
| Shared suite fails, production trigger appears, approval is revoked, or clock jumps | Hold affected work before the next effect. Allow only proven disjoint progress. Exercise recovery under the same intent, material reapproval, expired technical proof, independent live authorization and durable revocation. Time alone never invalidates the new operator decision. |
| A worker, controller or Swarm view disappears | No duplicate dispatch or admission, no prompt-based release and no dependency on the original conversation. Restore a consistent tally. A spoofed or absent hint cannot change state. |

**Text Equivalent.** Count distinct decisions, attempts, check executions and
verified outcomes. Pressure many launches independently, but force competing
ref writers through the same remote-ledger owner. Duplicate freeze/turn and
overlapping publication or repair claims must have one CAS winner or disjoint
full refs; missing, unavailable or credential-lost visibility holds, and local
markers never arbitrate across clones or hosts. A single shared repair
reservation per delivery obligation counts across retries and clones, honors
explicit zero, and ignores clean refresh/readback; the local per-fingerprint
repair ledger is not cross-clone authority. A tracked turn has a 90-minute
hold with one renewal at most, transitions `refreshing` -> `CI running` with
head and run ID -> `landed` or `hold released`, refreshes on base movement,
and preserves strict current base, administrator enforcement and the #524
single `test (3.14)` app 15368 check. A failure must stay attributable rather
than disappear from the denominator. A simulated population of fifty is not
evidence of fifty live agents.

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
