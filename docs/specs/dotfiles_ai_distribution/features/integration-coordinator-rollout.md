# Optional integration coordinator distribution and rollout

## Intent and ownership

The [delivery amendment](../../../initiatives/dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md)
and [lifecycle contract](../../dbsctr_v3_lifecycle/features/integration-coordinator.md)
own one portable integration protocol. Distribution owns compatible installation,
personal policy and hosted enrollment. This Discovery does not install modules,
export credentials, initialize remote state, change protections or activate jobs.
The existing Engineering Profile and Product Intent apply with critical risk.

Users retain concurrent coding and separate phase-preserving PRs. An explicitly
enrolled repository uses one active final candidate independently of the user's
computer. Shared defaults stay disabled; personal and repository/task overrides
preserve draft, ready, normal merge and exact-repository review-exception modes.
The first rollout covers new cycles plus explicitly selected existing PRs.

The operator now authorizes finishing and activating the two selected repository
targets. The [runtime amendment](../../dbsctr_v3_lifecycle/features/integration-runtime-adapters.md)
consolidates shared lifecycle/native/policy source. Its schema-2 delivery table
extends the existing policy owner; no global enablement or silent migration is
introduced. Installation and exact hosted qualification still follow merged source.
Explicit credential delegation remains required; this authorization does not copy
local credentials or confer a human review exception on another identity.

## One compatible owner

Use the existing repository-policy and managed-generation owners, with an explicit
new capability/version. Do not silently widen delivery schema 1 or add another
policy file, daemon, credential owner or result ledger. One installed generation
binds the shared Python package, thin entrypoint and lifecycle hook together.
Hosted jobs consume the same reviewed source pin and per-repository configuration;
consumer copies of the state machine are forbidden. A stale canonical checkout
must not downgrade the accepted helper, package or unrelated validation guidance.

The proposed shared package is
`private_dot_config/dotfiles-ai/integration_coordinator/`, with
`dot_local/bin/executable_dbsctr-integration` as its thin source entrypoint.
Source delivery precedes installed availability. The source-only core slice
cannot submit live requests, read local credentials or use enabled enrollment.
Existing lifecycle state and narrow rebased-completion APIs stay authoritative
until their separately qualified hook/receipt amendment is delivered.

## Staged activation contract

| Stage | Required evidence and mutation boundary |
|---|---|
| Source draft | New package/entrypoint, deterministic fixtures and proposed interfaces; existing hooks, policy, CI and runtime unchanged |
| Lifecycle/policy source | Qualified SourceSeries/adoption/receipt hooks and compatible versioned existing policy; serialize with concurrent helper work |
| Managed installation | Exact merged source, scoped rendered diff, generation verification and rollback retaining compatible readers; preserve unrelated files and Dagger guidance |
| Repository enrollment | Approved exact native repository/default target, allowed requester and merge identities, state branch, check plan, workflow source pin and finite bounds |
| Hosted credential qualification | Independently enrolled least-privilege identity; prove source-refresh PR CI and post-merge triggers plus native review-exception/freshness semantics |
| Operate | Durable admission, scheduled recovery, uncertain native mutation reconciliation, original-task feedback, disable and same-slot operator recovery |

Activation is target-bound and now in the operator-authorized scope. Source tests do not prove a
hosted identity, repository exception or unattended delivery. An Actions token
never inherits a person's review exception. Never copy a credential automatically
from local configuration. Missing enrollment or state is unavailable/disabled,
not an instruction to initialize or repair remote state.

Existing CI triggers, checks and native platform obligations remain intact.
Dagger stays a separately enrolled default-off shadow pilot. This feature does
not start its engine, alter admission budgets, accept cached/signed passes or
change native check authority. Other throughput and typing work keep their owners.

## Disable, recovery and retirement

Disabling admits no new requests, preserves accepted tickets and source evidence,
and reconciles any owned uncertain mutation before surrendering custody. Do not
kill an unknown merge actor and immediately authorize another. Revoked credentials
leave an explicit blocker; the same active slot can be resumed by a qualified
operator with fresh guards. Degraded recovery requiring that operator cannot
claim offline unattended delivery.

Remote delivery and local lifecycle completion are separate. A hosted receipt
never authorizes deletion. The original retained checkout consumes qualified
rebase correspondence and preservation evidence before existing retirement rules
can apply. Rollback retains compatible readers, ledger history, local mappings,
original phase commits and unresolved delivery/repair obligations. No automatic
branch/worktree deletion or remote history rewriting is added.

## Personal GitHub pilot custody

Option A, INT-034–035. The operator explicitly accepted **protocol-level
isolation only** for `Saltiola7/dotfiles-ai`. The operator's systemd user
manager supplies two distinct encrypted credentials to the local controller
unit alone. Processes under the same UID can still access user-scoped
credentials. This exception expires at pilot end or scope change, whichever
comes first. Before any work-organization enrollment, require a new review
and Option B: a separate non-login controller UID, system-scope credentials
and a fixed-purpose broker. This exception does not amend
[Forgejo controller isolation](forgejo-controller-isolation.md).

| Host | Partial evidence | Still required |
|---|---|---|
| Omarchy | systemd 262; inert user-scoped encryption round trip passed without a TPM. | Delivery to the intended controller, child isolation, lifecycle and rollback. |
| RHEL | Operator probe, Python 3.14.10: systemd 257 (`257-23.el10_2.2-g009f2a8`), +TPM2 +OPENSSL +PAM +SELINUX +SECCOMP, -GCRYPT. `systemd-creds` advertises `--user`; user manager reported `running`. | CLI and manager support only. Neither TPM availability nor runtime credential delivery is established. |

1. Distribution prepares one compatible disabled generation for Omarchy
   and RHEL. Under separate installation authority, qualify both with
   distinct inert values via `LoadCredentialEncrypted=` in the user unit.
   Check correct role delivery, swapped/missing values, service recovery,
   expiry and clean rollback. A failed host holds paired activation.
2. After approval of the exact enrollment, the operator personally provisions
   two independent fine-grained credentials for this repository alone.
   For the permanent personal service select a non-expiring writer with
   Contents and Pull requests read/write, Metadata read and no Administration.
   The expiring verifier retains Administration read and mandatory metadata
   only. Verify effective grants and lifetime independently before activation.
   If the provider cannot meet the policy, hold enrollment. Neither a
   temporary sign-in nor its timeout establishes token lifetime. Exercise
   revocation and replacement of each role independently. Keep encrypted
   material outside the checkout and managed templates; policy contains role
   references only. The writer's lifetime does not extend a grant, turn,
   pilot isolation exception or runtime permission.
3. Controller → [Lifecycle adapter](../../dbsctr_v3_lifecycle/features/github-protection-reader.md)
   → GitHub. Build receives only an activation reference. Strip credential
   locators and close inherited descriptors before child launch. Neither
   value enters arguments, the controller's own environment, traces,
   journals, receipts, Build or Actions; the writer value reaches only the
   lifecycle owner's existing Git and `gh` child authentication. Disable
   ambient login fallback. Verify these boundaries with inert sentinels,
   including failure paths.
4. On drift, expiry or withdrawal, stop admissions, reconcile outstanding
   effects and retain the journal. Disable the pilot, remove its bindings
   and have the operator revoke the pair. Restore the last compatible
   disabled generation by authoring its recipe again as an explicit
   replacement: the custody writer never replaces a differing private file,
   and a recipe that only drops `credentials` is refused as invalid.
   Requalification precedes reactivation. No host or OpenCode restart is
   part of this procedure.

Source-delivered wiring, inactive until selected. No unit file is rendered
and no template changes. The pilot is selected only by a runtime recipe of
[schema 7](../../dbsctr_v3_lifecycle/features/github-protection-reader.md)
whose `credentials` block names the two encrypted files by role. `initiative-auto
start` or `resume` then composes one transient user unit with
`LoadCredentialEncrypted=github-writer:` and `LoadCredentialEncrypted=github-verifier:`
plus the grant-bounded runtime; outside that unit nothing is composed and the
controller refuses the ambient account login.

For the inert qualification of step 1, encrypt two distinct sentinel values
with `systemd-creds encrypt --user --name=github-writer` and
`--name=github-verifier`, author a disposable schema 7 recipe against a
disposable enrollment, and confirm from the Start review that only
`credential_roles` is reported. Then verify, per host: both names arrive
with mode `0400`, a swapped or missing file is refused, a child of the
transient unit's controller sees neither value nor locator (the lifecycle
owner's own Git mirror and `gh` children receive the writer value through
the two documented channels and never the verifier value), expiry stops
admission, and an explicit replacement with the prior valid recipe restores
the previous behavior. Removing the `credentials` block alone leaves an
invalid recipe that every reader refuses.

## Qualification

After PR #524 (`1ffc0a81`) on dotfiles-ai the single required PR check is
`test (3.14)` from GitHub Actions app `15368`; the legacy partition contexts
and `push: [main]` test workflow are retired. `target-turn` uses ordinary
merge commits (`merge_method: "merge"`) with ordered `[base, head]` parents,
provider base-race refusal and tested-tree/race-proof accounting
(`tree(merge_commit) == tree(tested_pr)` plus configured main push checks)
with no redundant post-merge full-suite rerun. A2 `review-proof` stays
deferred with `review_unavailable`; `managed-run` qualifies sequential
supervised and terminal-consented multi-worker `BEGIN`/`discovery-approval`/
`draft-worker-batch` modes, and `swarm-view` remains before L3 and
`linux-qualification`. L1–L4 run on Omarchy only; L5–L8 wait for restored
RHEL IAP SSH authentication.

| Case | Required result |
|---|---|
| Fresh/shared defaults | No credential access, state branch creation, submission or worker activation |
| Selected repository/task | Only exact enrolled identity/target and authorized delivery mode apply |
| Existing PR without adoption | Ignored; neither label nor prior green CI creates lifecycle authority |
| Stale source/installed generation | Refuse downgrade/conflict and preserve current guidance and unrelated files |
| Absent/revoked hosted identity | Preserve ticket and report non-unattended same-slot recovery |
| Candidate/policy drift or missing native evidence | Invalidate current qualification; no bypass or fabricated pass |
| Disable during uncertainty | Keep custody and reconcile native outcome before another mutator |
| Local agent asleep | Green qualified work can merge only through proven hosted authority; repairs and local receipt consumption wait |

## Visual Evidence

Boundary and dependency/deployment are required and expressed
by the staged activation table. State and data/trust are required and expressed
by the disable/recovery rules and qualification table. Schema is required and
owned by the linked lifecycle contract; do not duplicate it here. Interaction is
required and expressed by stage ordering and original-checkout reconciliation.
Quantitative is not_applicable: this document reports no measured speedup.

**Text Equivalent:** Deliver the common source first, then qualify hooks, one
policy owner and a compatible installed generation. Separately enroll the exact
repository, durable state and credential. Preserve native CI while one candidate
owns integration: after #524 keep the single `test (3.14)` app `15368` check,
ordinary `[base, head]` merge and tested-tree/race proof, without a redundant
full-suite rerun. L1–L4 run on Omarchy first and L5–L8 wait for restored RHEL
IAP auth. Disable preserves custody; original tasks retain repairs and
local cleanup authority. Owner: distribution maintainer with lifecycle and native
CI owners. Update both tables and this text when installation, authority, versions,
runtime, recovery or rollout dependencies change.
