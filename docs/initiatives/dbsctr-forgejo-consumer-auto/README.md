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
- The work-organization repository joins as a slice. The operator authors it and
  decides its enrollment.
- A lifecycle gap is fixed first: a plain draft PR cycle gets a corrective
  follow-up route. Delivered.
- The controller is adapted to a real repository as its own slice. Delivered.
- The owner-side provider is ready: its interfaces are settled in the
  specification, with the findings of the dispatch verification on the fixture.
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
| `forgejo-owner-provider` | DBSCTR Lifecycle | `forgejo-controller-consumer` | Managed provider keeps the fixture operations; a production grant carries the activation identity and a fixture grant is refused; server objects, credential handoff, server trust, merge permission, pull request identity, grant submission and refusal evidence follow the specification |
| `forgejo-consumer-enrollment` | Dotfiles AI Distribution | controller, producer, provider | One consumer enrolled: protection binding administrators, required status, identities, guard digest, policy table |
| `forgejo-consumer-qualification` | DBSCTR Lifecycle | enrollment | One bounded grant delivers one slice with a verified receipt; the tally is readable; the preference is set afterwards |
| `draft-followup-route` | DBSCTR Lifecycle | none | Delivered: a plain draft PR cycle registers a corrective follow-up on its published head; preflight reports without registering; other combinations keep their refusal |
| `work-repository-auto` | DBSCTR Lifecycle | GitHub Auto qualification in the parity Initiative | The work-organization repository enrolled under the work identity with its own protection and CI evidence |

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
| Work repository | In this Initiative as its own slice. The operator authors it and decides. It waits for GitHub Auto qualification. |
| Lifecycle gap | `draft-followup-route`, delivered. |
| Credentials | systemd user credentials, enrolled once from a terminal. The read-only broker gains nothing. |
| Pull-request approval | None on the consumer. The operator's approval of the exact Auto run is the review. |
| Merge whitelist | Off on the consumer, or naming the operator. The provider refuses a merge the rule does not admit. |
| Controller | Own slice, before the provider. |
| Forgejo Actions, Forgejo upgrade, other repositories | Outside this Initiative |

## Delegation handoff

Ready now, each in its own checkout:

- `forgejo-guard`: delivered in public dotfiles: the guard
  source, its harness and the setup entry point. Off-limits: backup and
  topology files.
- `forgejo-controller-consumer`: delivered. It settled the controller package,
  the recipe parser and the service start.
- `forgejo-ci-producer`: a dotfiles-ai checkout, in parallel with the
  provider slice; its files do not overlap.
  Writable paths are disjoint files under the integration coordinator package
  and their tests. The lifecycle changelog and shared entry points are shared
  resources, so Gate Commits that touch them are serialized.
- `forgejo-owner-provider`: a dotfiles-ai checkout, in parallel with the
  producer slice. It implements the settled bridge contract and the provider
  interfaces in the specification.
  Writable paths are disjoint files under the integration coordinator package
  and their tests. The lifecycle changelog and shared entry points are shared
  resources, so Gate Commits that touch them are serialized.
- `github-auto-qualification`: a dotfiles-ai checkout after its receipt.

Wait for evidence:

- `forgejo-consumer-enrollment` starts when the three source slices are merged
  and installed.
- `forgejo-consumer-qualification` starts when enrollment is verified.
- `work-repository-auto` starts when the operator selects it and GitHub Auto
  qualification is delivered.

One file is shared by the producer and provider slices: the committed-document
test, `tests/test_forgejo_consumer_initiative.py`, pins the manifest's slice
states and follows the imported record. Each cycle updates it to the record it
imports, with the same text, so the second delivery merges cleanly; Gate Commits
that touch it are serialized.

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
