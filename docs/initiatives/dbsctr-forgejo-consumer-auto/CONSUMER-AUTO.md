# Forgejo consumer Auto and operator identity

## Outcome and ownership

The [parity Initiative](../dbsctr-auto-forge-parity/README.md) proved Auto on a
disposable Forgejo fixture. Its server guard, CI producer and owner-side
provider ran as private fixture scripts that live in no repository. This
Initiative makes them maintained programs and qualifies one real consumer.
Manual protected delivery and the consumer's committed `.forgejo/ci.json`
are established. Guard, producer, provider and controller **source** have
landed. The real-target guard and the managed workstation route have not
passed enrollment or qualification. Draft PR remains the default. The
[personal GitHub pilot](../dbsctr-auto-forge-parity/README.md) is independent.

| Bounded context | Home | Owns | Reads |
| --- | --- | --- | --- |
| Git Hosting | public dotfiles | The exact-base receive guard, its harness, preview and owner-only installation | The [guard contract](../../specs/dbsctr_v3_lifecycle/features/forgejo-support.md#fixture-only-pre-receive-guard-contract) and the installed Forgejo layout |
| DBSCTR Lifecycle | dotfiles-ai | The managed CI producer, the owner-side provider, qualification and tally | Guard identity, native status and merge evidence |
| Dotfiles AI Distribution | dotfiles-ai | Private credentials, the repository policy delivery table and activation | Enrolled identities and the check plan |

The normative documents for all three contexts live in this coordinator
repository. A Build slice in another repository reads them without importing
them, following the
[cross-repository amendment](../../specs/dbsctr_v3_lifecycle/features/cross-repository-initiative-amendment.md).

## Operator identity

Unattended publication and merge act as the operator's own account. This
replaces the earlier assumption of a separate merge principal. It changes no
safety requirement.

| Forge | Credential | Condition that makes the path ordinary |
| --- | --- | --- |
| GitHub | Fine-grained credential in the operator's name, limited to the selected repositories, with contents and pull-request write and no administration | Branch protection enforces required checks on administrators |
| Forgejo | Repository-scoped write credential of the repository owner | Default-branch protection applies to administrators, and its merge whitelist is off or names the operator |

- The operator creates each credential deliberately and stores it in its
  authenticated owner. Nothing is copied from local configuration. Rotation or
  replacement requires fresh verification before the next mutation.
- The fixture's credential mechanisms are not carried over: no administrator
  password sign-in, no token minted at run time, no token in an environment
  variable, a sealed memory file or a child's standard input. Only the
  operator-created credentials above are used, each held by its existing
  authenticated owner.
- The controller never requests an administrative path. Preflight reads the
  effective protection and refuses when the merge identity can bypass required
  checks. A later protection change that stops binding administrators blocks
  the next mutation.
- The CI producer stays a separate account. The controller refuses a required
  check whose creator is the merge actor or the operator.
- Review on the consumer: its branch protection requires no separate
  pull-request approval. The operator's explicit approval of the exact Auto run
  is the review, and the controller's merge precondition follows the observed
  protection.
- Credential custody on Linux: systemd user credentials. The operator enrolls
  each token once from a terminal, encrypted for the user scope into an
  owner-only file. The controller receives them only in its private in-memory
  credential directory; Build processes never do.
- Accepted risk: the controller holds an administrator's credential, so
  containment against a compromised controller rests on that credential's
  scope and on protection that binds administrators, not on a separate
  principal. Owner: operator. Review it on any protection or credential change.

This reading also governs the parity Initiative's GitHub qualification slice.

## Managed guard

The guard is maintained source in the Git-hosting context. It keeps the fixture
contract unchanged: one executable in the repository's `pre-receive.d` chain;
native environment binding to repository, actor and pull request with the
merge-to-base trigger; validation of the whole incoming batch; exact old base,
two ordered parents and the tested tree read from raw objects with replacement
and grafts disabled; expiry; rejection on every missing, malformed or
mismatched input.

Production deltas:

1. **Grant identity.** Schema version 1 keeps repository, ref, base, head,
   tested tree, actor, pull request and expiry. The fixture marker is replaced
   by the activation identity, a 64-character lowercase hexadecimal digest
   issued by the controller. The guard rejects the fixture form.
2. **Grant custody and transport.** Grants live in an owner-only directory
   outside the repository and outside API credentials, one immutable file per
   merge submission. The installation provides a fixed server-side writer.
   The owner-side provider submits a grant to that writer's standard input
   over the existing SSH trust as the Forgejo owner; the writer validates it
   and creates the file once. No program is transferred at grant time and no
   mailbox file is used. Neither the API actor nor repository content can
   alter or replace a grant.
3. **Scope.** Trusted configuration binds the repository ID to the typed forge
   identity and repository path, the permitted actor and the protected target
   of one exact repository. The repository path is read from the Forgejo
   configuration, never from a fixed root.
4. **Managed delivery.** The guard's source reaches the server only through
   the dotfiles manager. Installation writes a short wrapper and the private
   configuration; it never writes a generated or transferred program.
5. **No test barrier.** The deterministic overlap barrier exists only in the
   harness build.
6. **Git children.** Each git child receives an explicit allowlisted
   environment that preserves quarantine access, instead of the whole hook
   environment. The guard's event log is bounded.
7. **Dispatch verification.** A separate step proves that Forgejo dispatches
   the guard on the native merge path: for one candidate that satisfies native
   protection, it requests the merge without a grant and requires the guard's
   own denial. The install record states dispatch as unverified until that
   step's record exists. Enrollment refuses without it. On the real target,
   use a current candidate with independent green `local/ci` that the
   operator has explicitly approved for this test, including the possibility
   of an unexpected ordinary landing. Keep **all** native protection in force.
   A denial by native protection before the hook runs is inconclusive. Require
   the guard's own missing-grant denial and an unchanged protected tip.
   An uncertain response or changed tip stops the test for native readback;
   never retry blindly or rewrite the target to reset a test.
8. **Removal.** A removal command restores the recorded original state: it
   removes the wrapper and the private state and leaves generated hooks
   unchanged, verified against the recorded digests.

Installation is preview-first. The preview reports the hook path, byte digest,
mode, owner and target repository, and writes nothing. The operator approves
that exact preview. Installation then runs over the existing SSH trust as the
Forgejo owner, writes only the wrapper and the private configuration, and
records the original chain and the digests of the generated hooks. It refuses
a repository whose hook path is overridden. It never edits generated hooks,
global configuration, the service or another repository. No administrator
privilege is expected; an installation that would need one stops and reports
that. A failure before activation writes nothing; a failure after it reports
the exact state for read-only reconciliation and is never retried blindly.

## Local CI producer

The producer is a managed lifecycle command. For one exact candidate it:

1. checks out the candidate head in an isolated checkout on the operator's
   workstation;
2. runs the consumer's committed project-selected validation authority, with
   no credential in the worker environment;
3. stores an execution receipt binding repository, target ref, head, base,
   tested tree, check definition and attempt in private custody;
4. publishes the result as the native required status through the independent
   CI account.

Missing, stale, red or unattributed evidence holds delivery. Only the status
for the exact tested candidate counts toward a merge. A later Dagger pipeline
may supply the same status through the same path; it is not a required check
in this Initiative.

The producer runs on the controller's host as a process the controller starts
with an expiry. It replaces the fixture's marker and changelog checker, its
fixed size and time limits, and its single-attempt assumption with the
consumer's own validation and limits from the check plan.

The validation process receives neither the credential directory nor any token;
only the trusted producer uses the CI credential for identity and status. For
this consumer the exact definition is serial
`/usr/bin/python3 -B -m unittest discover -s tests`, from the repository root.
Pin the committed definition's digest, including its timeout. The managed
launcher must run the unmodified argv on **one workstation CPU**. The worker
and its descendants must be unable to widen affinity. A native check
demonstrated `CPUAffinity=` with `SystemCallFilter=~sched_setaffinity`;
`AllowedCPUs=` alone did not establish that bound. Verify effective affinity
from inside the installed credential-free worker. If the bound cannot be
enforced, do not start validation or post a passing status. There is no
server-side runner or required Dagger job.

Four details settle its interfaces:

- **Candidate source.** The producer materializes the exact completed head
  from the controller's local Build checkout, whose Build record already names
  that head, its tree and its owned commits. It fetches nothing and needs no
  repository credential. The tree it materialized must equal the recorded
  tree, or it stops.
- **Validation definition.** The consumer repository commits one file that
  names its validation: the working directory, the argument vector and a time
  limit. The check plan carries that file's digest as `definition_digest`; a
  candidate whose file does not match is not run.
- **Receipt.** The producer writes the execution record the controller already
  reads through the provider's `ci_execution` operation: subject, context,
  producer digest, invocation, phase and per-attempt receipts. A retry under
  the grant's repair allowance appends one attempt and never rewrites the
  first.
- **Status.** The producer posts the status for the tested object with the CI
  credential from the controller's credential directory, once per attempt,
  and reads it back before reporting success.

## Owner-side provider

The provider is a managed lifecycle program with the fixture operations:
attest, ref, commit, ancestor, push feature, bounded HTTP, CI execution and
merge preconditions. It runs on the controller's host in the operator's
account, as a plain process the controller starts with an expiry. Nothing of
it runs on the Forgejo server host; only the guard and its grant writer do.
No new daemon, policy file, credential owner or result ledger is added.

It keeps its bounded JSON envelope, its byte-pinned program digest, and
credential custody in the provider. The writer and the Build process receive
only their activation reference. Repository, origin, actor, operator and CI
identities come from the private recipe; none is written into the source. It
provisions one production grant per merge submission through the server-side
grant writer, bound to the activation, the original grant and the expiry
ceiling.

Seven details settle its interfaces. The merge permission, the pull request
identity and the refusal evidence are findings of the dispatch verification,
read from the pinned Forgejo version's source and observed on the fixture.

- **Server objects.** On the fixture the provider ran on the Forgejo host.
  The managed provider runs on the controller's host, so it fetches
  into a private object store in private custody: the target ref, the pull
  request's head and the candidate head, each as one explicit refspec with no
  tag following. It answers `ref`, `commit` and `ancestor` from that store,
  with replacement objects and grafts disabled, and never from a Build
  checkout. The fetch authenticates through the credential handoff below.
- **Credential handoff.** The provider reads each token from the service
  credential directory at the moment of use and nowhere else. Git receives the
  write token through a credential helper given as a configuration value that
  carries the credential file's path, never its content: no helper file is
  written, and no token value appears in an argument, an environment variable
  or a file the provider creates. HTTP requests carry the token in the
  provider's own process. No other child receives either.
- **Server trust.** The provider reaches the Forgejo owner over the existing
  SSH trust with fixed options: batch mode, strict host-key checking against
  the pinned host-key file, one named identity file, no agent or X11
  forwarding, no connection sharing, no proxy command and a bounded connect
  time. Both files are paths in the private recipe. `attest` runs the
  installed harness's health check over that path and reports the recipe's
  guard digest only when it returns `ok`, which re-digests the guard, its
  wrapper, the configuration and the generated hooks against the installation
  receipt. A path that needs an agent or interactive input is refused there,
  before any grant or merge.
- **Merge permission.** A protected branch's merge whitelist applies to the
  repository owner and to administrators in the pinned Forgejo version. The
  consumer's rule therefore leaves the whitelist off or names the operator,
  and the provider reads the target's rule before requesting a merge. When
  the merge identity cannot merge, it refuses and names the rule; it never
  requests the merge to find out.
- **Pull request identity.** The grant's pull request field, and the merge
  verification, name the internal identifier that Forgejo puts into its merge
  push environment. It is the `id` of the pull request resource, never its
  visible number.
- **Grant submission.** One merge submission provisions one grant through the
  installed harness, `pi-forgejo-guard --repository OWNER/REPO grant`, with
  the ten-field document on standard input and nothing else. Base is the
  target's tip read from the server store at that moment, head is the
  candidate head, tested tree is the Build record's tree, and expiry is the
  earliest of the operation's expiry and the grant's ceiling. The writer's
  refusals end the submission. A grant already present for the same base and
  head is neither replaced nor removed, and the submission continues only
  while that grant is unexpired and carries the same activation identity. The
  provider never removes a grant; a stale one is removed by the operator on
  the server.
- **Refusal evidence.** A merge the guard refuses returns HTTP 409 whose
  message carries the guard's own line, `PushRejected with remote message:
  exact-base guard denied: CATEGORY`. The provider keeps the status and that
  line unchanged in its failure record, so dispatch is provable from the
  receipt and a denial is never retried as if it were transient.

## Controller for a real repository

The delivered controller in the integration coordinator package accepts a
consumer recipe. The original fixture recipes remain available for tests and
retained evidence.

| Concern | Fixture today | Consumer |
| --- | --- | --- |
| Merge grant | A fixture marker is mandatory | The grant carries the activation identity and no marker; the marker is refused |
| Forge origin | The standard HTTPS port is refused | The standard port is allowed; the version pin stays |
| Provider program | A fixture-named script in private custody with a pinned digest | A managed program in the coordinator package, named in the recipe, with a pinned digest |
| Child environment | A macOS search path | A Linux search path, still without home or credentials |
| Pull request title | Fixed | A recipe field with the former title as default |
| Review before merge | A reviewer who is neither author, actor nor producer is always required | Follows the observed protection: when no approval is required, the operator's recorded approval of the exact Auto run is the review |
| Credentials | Comparison reads through the read-only broker | Comparison reads as before; the write and status tokens arrive as systemd user credentials in the controller's private credential directory |

The controller starts as a transient user service that receives the two
encrypted credential files by path from the recipe. It never decrypts them
itself; the service manager places them in an in-memory directory that only
the service sees. The recipe carries paths, never token values. The
read-only broker keeps its contract and gains no write role, operation or
second principal.

One ordering constraint belongs to qualification: the Auto controller
requires the activated preference to be Auto, and that preference refuses
launches in repositories that are not enrolled.

## Consumer enrollment

Enrollment covers exactly one consumer repository and creates no global
consent.

| Item | Required state |
| --- | --- |
| Protection | Current base and independent green `local/ci` required; protection applies to administrators; merge whitelist off, or naming the operator; no direct push, force push or deletion; no second human review required on this consumer |
| Installed bytes | Verify the loaded controller, producer with the one-core launcher, and owner-side provider against reviewed artifacts; include the guard/writer in target attestation. A package on disk or a preview is insufficient. |
| Identities | Verify the ordinary operator actor, independent status creator and read-only comparison broker separately. A successful manual PR does not enroll its interactive credential for Auto. |
| Credentials | Two systemd user credentials enrolled by the operator: the operator's repository-scoped write token and the CI account's status token. The recipe carries their paths only. |
| Guard | Installed, dispatch health verified, digest recorded in the recipe |
| Policy | A repository delivery table in the private policy: exact repository, target, requester and merge identities, check plan, source pin and finite bounds |
| Preference | Shared Draft PR default. A scoped qualification run needs exact authority; enrollment and source installation do not select Auto for other work. |

The managed producer calls `GET /api/v1/user` before posting and verifies
the returned CI account ID; that read needs `read:user` in addition to
authority to publish and read back the selected repository's native status.
The owner-side provider uses the same endpoint to verify its own actor. On
the pinned Forgejo version a repository-restricted PAT cannot add `read:user`
([native scope limits](../../specs/dbsctr_v3_lifecycle/features/forgejo-support.md#authentication-and-transport)).
Verify a supported identity proof **and** the effective repository boundary
for each role before enrolling. If the chosen credential form cannot satisfy
both, report the incompatibility; do not silently broaden it, skip identity
checks, share the actor token with CI or promote the read-only broker.

The operator separately confirms retirement of the earlier fixture credentials
through their native owner. Revocation is unconfirmed; that is a custody
follow-up, not evidence of disclosure or permission to reuse them.

## GitHub qualification

GitHub uses the local managed controller and its existing ordinary protected
rebase delivery and receipt format. The first pilot is `dotfiles-ai` under
the personal operator account. The operator enrolls the dedicated fine-grained
credential in the local authenticated owner; GitHub Actions runs native CI
and does not receive the controller credential as a repository secret. Build
workers do not receive it. Before offering a live grant, provide a supported
local recipe writer and digest preview that bind the selected repository,
target, actor, policy, controller, writer, and CI authority without recording
credential values. Use the existing private recipe and receipt contracts.

Qualification proves, on each enrolled repository, that changed candidates
trigger all required checks, that protection holds a red or stale candidate,
and that ordinary protected delivery triggers the expected post-merge
workflows. Close the originating conversation, restart the local controller
on the same grant and journal, and verify that the previously unstarted
dependent slice starts once. Read both verified landings from a fresh session.
Keep the shared Draft PR default. Any qualification-only Auto activation
must be confined to the exact enrolled target and be reversible.

Work-organization enrollment is a later decision after personal pilot evidence.
It needs its own identity, repository policy, protections, CI and approval.

## Qualification and preference

1. Deliver and install the one-core launcher and verify the managed programs.
   Prepare operator-enrolled roles, protection, the committed CI definition
   and the exact repository policy. Approve the preview before installing the
   real guard. Prove dispatch under the unchanged rule as described above.
2. Only after those enrollment checks, preview one target-scoped qualification
   with one bounded zero-repair grant. If the controller needs an activated
   Auto preference to run, confine it to this exact target and approval. If
   this cannot be done while other work stays Draft PR, stop before activation.
3. For the approved landing, require the same ordinary actor, current base,
   head, tested tree, unexpired exact grant and independently produced green
   `local/ci`. Verify the native merge, ordered parents, tested tree and
   protected inclusion; read the receipt and tally from a fresh session.
4. End the qualification-only activation and verify the prior policy. A
   standing personal preference needs a separate operator decision after
   acceptance. On failure, reconcile any unknown effect, stop further
   mutations and use the approved owned removal/rollback if needed; leave
   protections and manual protected delivery intact.

## Acceptance

| Given | When | Then |
| --- | --- | --- |
| The managed guard source | Its harness runs | All 31 contract cases pass on a bare repository |
| A preview request for the consumer | The operator has not approved it | The preview reports hook, digest, mode, owner and target, and writes nothing |
| An approved preview | Installation runs as the Forgejo owner | Only the wrapper and the private configuration are written, the original chain and generated-hook digests are recorded, and dispatch is recorded as unverified |
| A candidate that satisfies native protection | Its merge is requested without a grant | The guard's own denial is observed and recorded; enrollment later requires that record |
| A repository whose hook path is overridden, or one that would need administrator privilege | Preview runs | The preview refuses, names the reason and writes nothing |
| An installed guard | The removal command runs as the Forgejo owner | The wrapper and the private state are removed; generated hooks are unchanged and match the recorded digests |
| A fixture-form grant, or one carrying another activation | A protected update arrives | The guard rejects it and the protected ref is unchanged |
| A grant at merge time | The provider provisions it | The fixed server-side writer creates one file; no program or mailbox file crosses to the server |
| The fixture's run-time credential mechanisms | The managed producer and provider start | They are refused; only operator-created scoped credentials are resolved |
| A prototype identifier such as an account, repository or path | The managed source is read | None is present; each identity comes from the private recipe |
| A required check whose creator is the operator | Preflight evaluates the plan | The plan is refused as not independent |
| Protection that does not bind administrators | Preflight evaluates the merge path | The launch is blocked with that reason |
| The producer runs for one candidate | Validation passes | The native status and the execution receipt both name that exact head, base and tree |
| The work-organization repository | The operator selects it | GitHub qualification applies under the work identity, with that repository's own protection and CI evidence |
| One bounded grant on the enrolled consumer | Auto delivers one slice | The receipt shows verified inclusion, and the tally is readable with no writes |
| Qualification has not passed | The standing preference is read outside an exact, approved qualification run | The consumer remains on Draft PR |
| A grant carrying the fixture marker, under a consumer recipe | Merge preconditions are evaluated | It is refused; a grant with the activation identity is accepted |
| A consumer binding on the standard HTTPS port | The recipe is parsed | It is accepted; any version other than the pinned one is refused |
| Protection that requires no approval | Merge preconditions are evaluated | The recorded operator approval of the run is the review and the merge may proceed |
| Protection that requires approval | Merge preconditions are evaluated | A reviewer who is neither author, actor nor producer is still required |
| A candidate whose materialized tree differs from the Build record | The producer is asked to run | It runs nothing and reports the mismatch |
| A candidate whose committed validation file does not match the plan digest | The producer is asked to run | It is refused and no status is posted |
| One passing and one failing validation run | The producer publishes | Each posts one status for the exact tested object with the CI account and keeps one receipt; a retry appends one attempt |
| The validation process | It runs | Its environment holds neither the credential directory nor any token |
| The provider is asked for a server ref, commit or ancestry | It answers | The answer comes from its private fetched store, with replacement objects and grafts disabled, and equals the server's value |
| A fetch or push started by the provider | Git needs the credential | The helper carries the credential file's path only; no token value is in an argument, an environment variable or a written file |
| Attestation for a consumer | The health check over SSH does not return ok, or the path needs an agent or interactive input | Attest refuses and names the reason; nothing is granted or merged |
| A merge submission | The provider provisions its grant | The installed harness receives one ten-field document on standard input over SSH; no program crosses to the server |
| A grant for the same base and head is already present | The provider provisions | It is neither replaced nor removed; the submission continues only while that grant is unexpired and carries the same activation identity |
| Protection whose merge whitelist excludes the merge identity | Merge preconditions are evaluated | The merge is not requested and the refusal names the rule |
| A grant or a merge verification | It names the pull request | It carries the internal identifier, never the visible number |
| A merge refused by the guard | The provider reports the failure | HTTP 409, with the guard's own line kept unchanged in the failure record |
| A consumer recipe | The controller starts | It runs as a transient user service whose credential directory holds exactly the two named credentials; a Build process it starts receives none |

## Visual Evidence

| Concern | Applicability |
| --- | --- |
| Boundary | required: ownership table above |
| Interaction | required: sequence diagram below, with its text equivalent |
| State | required: acceptance table above |
| Data/trust | required: identity and custody rules above, and the diagram |
| Schema | required: grant fields under "Managed guard" |
| Dependency/deployment | required: ordered qualification steps above |
| Controller for a real repository | required: the adaptation table and acceptance rows under that heading |
| Owner-side provider | required: the sequence diagram below, with its text equivalent |
| Quantitative | not_applicable: no numeric comparison drives a decision |

**Review question** Who may write a grant, who may publish a green status,
and who may merge?

```mermaid
sequenceDiagram
    accTitle: Guarded Auto merge on the consumer
    accDescr: The controller hands one exact candidate to the local producer. The separate CI account publishes the required status. The owner-side provider submits one grant to the fixed server-side writer and submits the merge. Forgejo asks the receive guard to admit the protected update, and the guard admits only the granted base, head and tree.
    participant C as Controller
    participant P as Local producer
    participant I as CI account
    participant O as Owner-side provider
    participant W as Grant writer on the server
    participant F as Forgejo
    participant G as Receive guard
    C->>P: exact candidate
    P->>I: result and receipt
    I->>F: required status
    O->>F: read target, pull request and candidate into a private store
    C->>O: merge preconditions
    O->>W: one grant over SSH
    W->>W: validate, create once
    O->>F: merge request with expected head
    F->>G: protected update: base, head, tree
    G-->>F: admit or reject
    F-->>O: merge result
    O-->>C: receipt
```

**Text Equivalent.** The controller hands one exact candidate to the local
producer. The producer runs validation and, through the separate CI account,
publishes the native required status and keeps the execution receipt. The
provider reads the target, the pull request and the candidate from Forgejo
into a private object store. The controller asks the owner-side provider for
merge preconditions. The provider
submits one immutable grant to the fixed server-side writer over SSH, then
submits the merge with the expected head.
Forgejo asks the receive guard to admit the protected update, and the guard
admits only the granted base, head and tree. The provider returns the receipt.
The controller never writes a grant, never publishes a status and never
bypasses protection.

**Canonical sources and owners.** This document owns the production deltas.
[Forgejo support](../../specs/dbsctr_v3_lifecycle/features/forgejo-support.md)
owns the guard predicate, and
[Initiative Auto](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md) owns the
controller and repair contracts. Owners: lifecycle maintainer with the
Git-hosting maintainer. Update them together when identity, custody, grant
fields, installation or qualification rules change.
