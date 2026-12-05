# DBSCTR Initiative Forgejo consumer Auto

## Discovery status

The operator approved the context ownership below and this plan:

- Four Forgejo pieces in order: guard, local CI producer, enrollment,
  qualification. The owner-side provider is its own slice because it is a
  separate program from the producer.
- The parity Initiative's GitHub qualification slice is no longer deferred and
  runs in parallel.
- Unattended publication and merge use the operator's own account where
  protection binds administrators.
- Local checks supply required CI. No hosted runner and no required Dagger
  check.
- The guard is built as maintained code. The stale-base risk is not accepted.
- Work-organization enrollment is a later decision after the independent
  personal GitHub pilot; neither is needed for Forgejo.
- A lifecycle gap is fixed first: a plain draft PR cycle gets a corrective
  follow-up route. Delivered.
- The controller is adapted to a real repository as its own slice. Delivered.
- The [owner-side provider (#399)](https://github.com/Saltiola7/dotfiles-ai/pull/399)
  and [local CI producer (#400)](https://github.com/Saltiola7/dotfiles-ai/pull/400)
  landed on `main`. Their source delivery is recorded; installation and real
  consumer qualification are still pending.
- Credentials are systemd user credentials, enrolled from a terminal. The
  read-only broker stays read-only.
- The consumer needs no separate pull-request approval; the operator's
  approval of the exact Auto run is the review.

Each Build slice still needs its own digest-bound launch approval. The guard
needs its approved preview before anything touches the Forgejo server.

## What exists

The [parity Initiative](../dbsctr-auto-forge-parity/README.md) recorded all
seven of its slices acceptance-complete in its private tally on 2026-11-27.
That qualification ran on a disposable fixture repository. The pieces below
worked there as private scripts that live in no repository. Reading them settled four
points in the [specification](CONSUMER-AUTO.md): the provider runs beside the
controller, and only the guard runs on the server; grants reach the server
through a fixed writer, not through mailbox files and a driver that is not in
the files; the fixture's run-time credential mechanisms are refused; and the
consumer's own validation replaces the fixture's marker checker. The table
lists the prototypes:

| Piece | Fixture prototype | Becomes |
| --- | --- | --- |
| Exact-base receive guard | Guard predicate with a 31-case harness; an installer hard-wired to the fixture and run by hand | Maintained Git-hosting source with a new preview-first installer, a grant writer, dispatch verification and removal |
| CI producer | One independent attempt with durable result and status custody, built around a fixture marker checker | Managed lifecycle command that runs the consumer's own validation on the operator's workstation |
| Owner-side provider | Bridge composition with injected native authorities, run beside the controller | Managed lifecycle program beside the controller, provisioning grants through the installed server-side writer |

The fixture's install record never computed whether Forgejo loads the guard. A
dispatch verification on the fixture on 2026-12-01 now records both halves in
private evidence: a merge requested without a grant drew the guard's own
denial, and the same merge with one exact grant landed with the expected
parents and tree. Reading the pinned version's source for it settled the
provider's interfaces. No real repository was ever enrolled, and the personal
preference was never set.

On the real consumer, ordinary protected delivery works and the validation
definition is committed. A guard preview installed no hook. A manual one-core
run and independent native `local/ci` do not qualify the managed launcher,
install the producer/provider, or verify dispatch on that target. Retain the
Draft PR default while those steps are outstanding.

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
| `forgejo-guard` | Git Hosting | none | Maintained guard source and installer; 31 cases and the new cases pass; preview writes nothing; approved install writes only the wrapper and private configuration; a merge without a grant draws the guard's denial; removal restores the recorded state |
| `forgejo-controller-consumer` | DBSCTR Lifecycle | none | Grants without the fixture marker, the standard HTTPS port, a managed provider name, a policy-aware review; the controller runs as a transient user service holding two credentials, and nothing reaches a Build process |
| `forgejo-ci-producer` | DBSCTR Lifecycle | none | Managed producer publishes the exact candidate's status with an execution receipt; the worker environment holds no credential |
| `forgejo-ci-one-core` | DBSCTR Lifecycle | `forgejo-ci-producer` | Follow-up to delivered source: the managed launcher enforces one CPU for the credential-free worker and descendants, runs the exact committed argv, and refuses to run if enforcement is unavailable. |
| `forgejo-owner-provider` | DBSCTR Lifecycle | `forgejo-controller-consumer` | Managed provider keeps the fixture operations; a production grant carries the activation identity and a fixture grant is refused; server objects, credential handoff, server trust, merge permission, pull request identity, grant submission and refusal evidence follow the specification |
| `forgejo-consumer-enrollment` | Dotfiles AI Distribution | guard, controller, producer, one-core launcher, provider | Loaded bytes and actual worker verified; scoped credentials and policy, ordinary actor and independent CI verified; real guard denies a natively eligible merge without a grant under unchanged protection. |
| `forgejo-consumer-qualification` | DBSCTR Lifecycle | enrollment | One approved grant admits the exact tested landing with independent green `local/ci`; fresh receipt/tally readback and rollback verified. Standing Auto remains a separate decision. |
| `draft-followup-route` | DBSCTR Lifecycle | none | Delivered: a plain draft PR cycle registers a corrective follow-up on its published head; preflight reports without registering; other combinations keep their refusal |
| `work-repository-auto` | DBSCTR Lifecycle | GitHub Auto qualification in the parity Initiative | The work-organization repository enrolled under the work identity with its own protection and CI evidence |

GitHub qualification stays in the parity Initiative as
`github-auto-qualification`, under the identity reading in the
[specification](CONSUMER-AUTO.md#github-qualification).

One controller keeps one active candidate per target. Enrollment stays
`discovering`: the check definition exists, but installed enforcement, identity
and dispatch on the real target still need evidence.

## Decisions

| Concern | Decision |
| --- | --- |
| Order | Forgejo consumer first. GitHub in parallel. |
| Identity | The operator's own account publishes and merges, through a dedicated narrow credential, only where protection binds administrators. A separate CI account produces the status. |
| Required CI | The committed serial unittest argv, enforced on one workstation core and published as native `local/ci` by the separate CI account. No CI runner on the forge host and no required Dagger job. |
| Stale-base race | Closed by the server guard, as in the fixture. Not accepted as a risk. |
| Work repository | In this Initiative as its own slice. The operator authors it and decides. It waits for GitHub Auto qualification. |
| Lifecycle gap | `draft-followup-route`, delivered. |
| Credentials | systemd user credentials, enrolled once from a terminal. The read-only broker gains nothing. |
| Pull-request approval | None on the consumer. The operator's approval of the exact Auto run is the review. |
| Merge whitelist | Off on the consumer, or naming the operator. The provider refuses a merge the rule does not admit. |
| Controller | Own slice, before the provider. |
| Forgejo Actions, Forgejo upgrade, other repositories | Outside this Initiative |

## Delegation handoff

Source delivered:

- `forgejo-guard`: delivered in public dotfiles: the guard
  source, its harness and the setup entry point. Off-limits: backup and
  topology files.
- `forgejo-controller-consumer`: delivered. It settled the controller package,
  the recipe parser and the service start.
- `forgejo-ci-producer`: runs the committed check definition against the exact
  candidate and publishes status as the independent CI account.
- `forgejo-owner-provider`: implements the owner-side bridge and fixed grant
  writer transport defined in the specification.

Wait for evidence:

- `forgejo-ci-one-core` is ready for managed launcher implementation; a successful
  manual run does not deliver it.
- `forgejo-consumer-enrollment` needs approved installs and readback of
  exact bytes, a check plan pinned to the consumer's committed `.forgejo/ci.json`,
  deliberately enrolled identities (including CI self-identification),
  repository policy and a real-target missing-grant denial without weakening
  protection. See [consumer enrollment](CONSUMER-AUTO.md#consumer-enrollment).
- `forgejo-consumer-qualification` starts when enrollment is verified.
- `github-auto-qualification` needs the local recipe tooling and exact pilot
  enrollment in the parity Initiative.
- `work-repository-auto` starts when the operator selects it and GitHub Auto
  qualification is delivered.

The committed-document test, `tests/test_forgejo_consumer_initiative.py`, pins
the delivered source slices separately from pending consumer enrollment.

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
