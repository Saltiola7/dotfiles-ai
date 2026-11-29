# Forgejo consumer Auto and operator identity

## Outcome and ownership

The [parity Initiative](../dbsctr-auto-forge-parity/README.md) proved Auto on a
disposable Forgejo fixture. Its server guard, CI producer and owner-side
provider ran as private fixture scripts that live in no repository. This
Initiative makes them maintained programs and enrolls one real consumer
repository, so the personal `Auto` preference can select it. GitHub
qualification runs under the same identity reading.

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
| Forgejo | Repository-scoped write credential of the repository owner | Default-branch protection applies to administrators |

- The operator creates each credential deliberately and stores it in its
  authenticated owner. Nothing is copied from local configuration. Rotation or
  replacement requires fresh verification before the next mutation.
- The controller never requests an administrative path. Preflight reads the
  effective protection and refuses when the merge identity can bypass required
  checks. A later protection change that stops binding administrators blocks
  the next mutation.
- The CI producer stays a separate account. The controller refuses a required
  check whose creator is the merge actor or the operator.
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
2. **Grant custody.** Grants live in an owner-only directory outside the
   repository and outside API credentials, one immutable file per pull request.
   Only the owner-side provider writes them. Neither the API actor nor
   repository content can alter or replace one.
3. **Scope.** Trusted configuration binds the repository ID to the typed forge
   identity and repository path, the permitted actor and the protected target
   of one exact repository.
4. **No test barrier.** The deterministic overlap barrier exists only in the
   harness build.
5. **Health.** Installation proves that Forgejo dispatches the guard on the
   native merge path, and the install record carries the result. An unverified
   dispatch is a failed installation.

Installation is preview-first. The preview reports the hook path, byte digest,
mode, owner and target repository, and writes nothing. The operator approves
that exact preview. Installation then runs over the existing SSH trust as the
Forgejo owner, writes only the guard file, and records the original chain. It
never edits generated hooks, global configuration, the service or another
repository. No administrator privilege is expected; an installation that would
need one stops and reports that.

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

## Owner-side provider

The provider is a managed lifecycle program that keeps the fixture operations:
attest, ref, commit, ancestor, push feature, bounded HTTP, CI execution and
merge preconditions. It keeps its bounded JSON envelope, its byte-pinned
program digest, and credential custody in the provider. The writer and the
Build process receive only their activation reference. It provisions one
production grant per merge submission, bound to the activation, the original
grant and the expiry ceiling.

## Consumer enrollment

Enrollment covers exactly one consumer repository and creates no global
consent.

| Item | Required state |
| --- | --- |
| Protection | Default branch protected; the required status from the check plan; protection applies to administrators; no direct push, force push or deletion |
| Identities | Operator publishes and merges. The CI account produces the status only. |
| Guard | Installed, dispatch health verified, digest recorded in the recipe |
| Policy | A repository delivery table in the private policy: exact repository, target, requester and merge identities, check plan, source pin and finite bounds |
| Preference | Unchanged until qualification passes |

## GitHub qualification

GitHub uses its existing managed launch, ordinary protected rebase delivery
and delivery receipt format. The hosted coordinator runs with the operator's
fine-grained credential stored as a repository secret by the operator.
Qualification proves, on each enrolled repository, that the credential causes
required checks on changed candidates and post-merge workflows, that required
checks still gate its merges, and that a two-slice grant delivers with the
originating conversation closed and the coordinator restarted.

## Qualification and preference

1. Run installed Auto on the consumer with one bounded grant and the
   zero-repair default.
2. Verify the delivery receipt: native protection, expected inclusion, ordered
   parents and the tested tree. Read the tally from a fresh session.
3. Only then set `delivery_preference = "auto"` in the private configuration
   and activate the policy.

## Acceptance

| Given | When | Then |
| --- | --- | --- |
| The managed guard source | Its harness runs | All 31 contract cases pass on a bare repository |
| A preview request for the consumer | The operator has not approved it | The preview reports hook, digest, mode, owner and target, and writes nothing |
| An approved preview | Installation runs as the Forgejo owner | Only the guard file is written, the original chain is recorded, and the record states whether Forgejo dispatched the guard |
| A fixture-form grant, or one carrying another activation | A protected update arrives | The guard rejects it and the protected ref is unchanged |
| A required check whose creator is the operator | Preflight evaluates the plan | The plan is refused as not independent |
| Protection that does not bind administrators | Preflight evaluates the merge path | The launch is blocked with that reason |
| The producer runs for one candidate | Validation passes | The native status and the execution receipt both name that exact head, base and tree |
| One bounded grant on the enrolled consumer | Auto delivers one slice | The receipt shows verified inclusion, and the tally is readable with no writes |
| Qualification has not passed | The preference is read | Auto is not selected for that repository |

## Visual Evidence

| Concern | Applicability |
| --- | --- |
| Boundary | required: ownership table above |
| Interaction | required: sequence diagram below, with its text equivalent |
| State | required: acceptance table above |
| Data/trust | required: identity and custody rules above, and the diagram |
| Schema | required: grant fields under "Managed guard" |
| Dependency/deployment | required: ordered qualification steps above |
| Quantitative | not_applicable: no numeric comparison drives a decision |

**Review question** Who may write a grant, who may publish a green status,
and who may merge?

```mermaid
sequenceDiagram
    accTitle: Guarded Auto merge on the consumer
    accDescr: The controller hands one exact candidate to the local producer. The separate CI account publishes the required status. The owner-side provider writes one grant and submits the merge. Forgejo asks the receive guard to admit the protected update, and the guard admits only the granted base, head and tree.
    participant C as Controller
    participant P as Local producer
    participant I as CI account
    participant O as Owner-side provider
    participant F as Forgejo
    participant G as Receive guard
    C->>P: exact candidate
    P->>I: result and receipt
    I->>F: required status
    C->>O: merge preconditions
    O->>O: write one immutable grant
    O->>F: merge request with expected head
    F->>G: protected update: base, head, tree
    G-->>F: admit or reject
    F-->>O: merge result
    O-->>C: receipt
```

**Text Equivalent.** The controller hands one exact candidate to the local
producer. The producer runs validation and, through the separate CI account,
publishes the native required status and keeps the execution receipt. The
controller asks the owner-side provider for merge preconditions. The provider
writes one immutable grant and submits the merge with the expected head.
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
