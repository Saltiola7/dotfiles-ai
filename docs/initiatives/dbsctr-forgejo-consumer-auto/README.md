# DBSCTR Initiative Forgejo consumer Auto

## Discovery status

The operator approved the context ownership below and this plan:

- Four Forgejo pieces in order: guard, local CI producer, enrollment,
  qualification. The owner-side provider is its own slice because it lives in
  a different repository than the producer.
- The parity Initiative's GitHub qualification slice is no longer deferred and
  runs in parallel.
- Unattended publication and merge use the operator's own account where
  protection binds administrators.
- Local checks supply required CI. No hosted runner and no required Dagger
  check.
- The guard is built as maintained code. The stale-base risk is not accepted.

Each Build slice still needs its own digest-bound launch approval. The guard
needs its approved preview before anything touches the Forgejo server.

## What exists

The [parity Initiative](../dbsctr-auto-forge-parity/README.md) recorded all
seven of its slices acceptance-complete in its private tally on 2026-11-27.
That qualification ran on a disposable fixture repository. The pieces below
worked there as private scripts that live in no repository:

| Piece | Fixture prototype | Becomes |
| --- | --- | --- |
| Exact-base receive guard | Guard predicate, 31-case harness, installer preview, SSH transport | Maintained Git-hosting source with preview and owner-only installation |
| CI producer | One independent attempt with durable result and status custody | Managed lifecycle command run on the operator's workstation |
| Owner-side provider | Bridge composition with injected native authorities | Managed lifecycle program provisioning production grants |

The fixture's install record left dispatch-loaded verification false. No real
repository was ever enrolled, and the personal preference was never set.

## Context ownership

| Bounded context | Home | Owns | Reads |
| --- | --- | --- | --- |
| Git Hosting | public dotfiles | The exact-base receive guard, its harness, preview and owner-only installation | Guard contract, installed Forgejo layout |
| DBSCTR Lifecycle | dotfiles-ai | Managed CI producer, owner-side provider, qualification, tally | Guard identity, native status and merge evidence |
| Dotfiles AI Distribution | dotfiles-ai | Private credentials, repository policy delivery table, activation | Enrolled identities, check plan |

The forge and the selected native Build runtime supply capabilities. A runtime
change needing a new owning context reopens Discovery. Native review, trusted
checks, branch protection and operation authorization remain the acceptance
authorities.

## Specifications

- [Consumer Auto and operator identity](CONSUMER-AUTO.md)

Reuse the [DBSCTR Lifecycle profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md),
the [Distribution profile](../../specs/dotfiles_ai_distribution/PROFILE.md),
[Forgejo support](../../specs/dbsctr_v3_lifecycle/features/forgejo-support.md),
[Initiative Auto](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md),
[Forgejo parity](../dbsctr-auto-forge-parity/FORGEJO-PARITY.md), the
[delivery preference](../dbsctr-auto-forge-parity/DELIVERY-PREFERENCE.md), the
[coordinator rollout](../../specs/dotfiles_ai_distribution/features/integration-coordinator-rollout.md)
and the
[cross-repository amendment](../../specs/dbsctr_v3_lifecycle/features/cross-repository-initiative-amendment.md)
as existing contracts. The Git-hosting context keeps its stable truth in the
public dotfiles README; the normative documents for this Initiative live here.

## Slice and dependency plan

The [manifest](MANIFEST.json) records requirements, ownership and dependencies.

| Slice | Context | Depends on | Acceptance evidence |
| --- | --- | --- | --- |
| `forgejo-guard` | Git Hosting | none | Maintained guard source; 31 cases pass; preview writes nothing; approved install writes only the guard file and records dispatch health |
| `forgejo-ci-producer` | DBSCTR Lifecycle | none | Managed producer publishes the exact candidate's status with an execution receipt; the worker environment holds no credential |
| `forgejo-owner-provider` | DBSCTR Lifecycle | none | Managed provider keeps the fixture operations; a production grant carries the activation identity and a fixture grant is refused |
| `forgejo-consumer-enrollment` | Dotfiles AI Distribution | the three slices above | One consumer enrolled: protection binding administrators, required status, identities, guard digest, policy table |
| `forgejo-consumer-qualification` | DBSCTR Lifecycle | enrollment | One bounded grant delivers one slice with a verified receipt; the tally is readable; the preference is set afterwards |

GitHub qualification stays in the parity Initiative as
`github-auto-qualification`, under the identity reading in the
[specification](CONSUMER-AUTO.md#github-qualification).

The first three slices touch disjoint files in two repositories and may proceed
in any order. One controller keeps one active candidate per target. Enrollment
is marked `discovering` until its dependencies are delivered; it is then
promoted in the manifest.

## Decisions

| Concern | Decision |
| --- | --- |
| Order | Forgejo consumer first. GitHub in parallel. |
| Identity | The operator's own account publishes and merges, through a dedicated narrow credential, only where protection binds administrators. A separate CI account produces the status. |
| Required CI | The consumer's project-selected validation, run locally and published as the native status |
| Stale-base race | Closed by the server guard, as in the fixture. Not accepted as a risk. |
| Forgejo Actions, Forgejo upgrade, other repositories | Outside this Initiative |

## Delegation handoff

Ready now, each in its own checkout:

- `forgejo-guard`: a public dotfiles checkout. Writable paths are the guard
  source, its harness and the setup entry point. Off-limits: backup and
  topology files.
- `forgejo-ci-producer` and `forgejo-owner-provider`: dotfiles-ai checkouts.
  Writable paths are disjoint files under the integration coordinator package
  and their tests. The lifecycle changelog and shared entry points are shared
  resources, so Gate Commits that touch them are serialized.
- `github-auto-qualification`: a dotfiles-ai checkout after its receipt.

Wait for evidence:

- `forgejo-consumer-enrollment` starts when the three source slices are merged
  and installed.
- `forgejo-consumer-qualification` starts when enrollment is verified.

One primary owns every slice, because the slices share one grant, one journal
and one target. Helpers may research read-only.

## Build handoff

- **Risk.** Source slices are elevated. Guard installation and any live merge
  are critical.
- **Delivery intent.** Draft PR for source. Installation, enrollment and remote
  actions are separate approved steps.
- **Validation.** Scoped pytest for the harness and the producer and provider
  tests. Native evidence for dispatch, protection, status and merge. Publication
  checks for the exact source set before receipt, preflight or push.
- **Gates.** The development kernel and Review/Integrate apply to every slice.
  Deploy, Operate and Maintain/Retire apply where a slice installs or
  activates behavior.
- **Readiness.** Promotion needs stable committed specification authority,
  evidence for required prerequisites, a fresh receipt and preflight, and the
  current applicable approval.
