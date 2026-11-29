# Optional Forgejo profile per Linux installation

## Outcome and scope

Set up DBSCTR once per Forgejo installation, not once per project. One
Linux operator on one host enrolls one read-only token for one canonical
Forgejo origin and an explicit list of repositories. GitHub-only users keep
their existing `gh auth login` and selected GitHub account. No Forgejo
prompt, Linux broker, central teammate roster, or new GitHub identity is
required for ordinary GitHub usage. GitHub retains its existing user
permissions; this change does not promise same-UID GitHub token isolation.

The [Distribution Engineering Profile](../PROFILE.md) and
[Product Intent](../PRODUCT.md) apply. This is one distribution context,
critical risk, using Python, Security and Cloud. The source base is the
reviewed comparison broker, not the earlier same-user design. Local source
and fixture work only; no origin push, CI trigger, provider account
provisioning, reinstall, live enrollment, or registration in this cycle.

## Setup and ownership

- **Forgejo owner:** creates or reuses one dedicated reader account on the
  forge. Suggest `dbsctr-<forgejo-login>-ro` when valid and available;
  confirm it once and store the selection. Never create a Forgejo account
  implicitly or silently select a different login on collision or invalid
  input. A read-only team may manage the account's grants on organization
  repositories. Do not infer grants for new repos, accept wildcards, or
  enroll a write-capable account. Use native repository restrictions on
  the token when supported; if not, the account itself must be confined to
  the approved read scope. Actual server-side scope and HTTPS Git behavior
  require verification on the installed Forgejo version at rollout.
- **Linux operator:** selects the origin, reader and approved repository
  list in one private local profile. One explicit administrator apply
  previews changes, validates ownership, and sets up the existing dedicated
  non-login controller, then enrolls the token once via a hidden prompt.
  Do not prompt for a token during a config-only apply or normal checkout
  operation. Source templates remain generic; no privileged changes on a
  normal chezmoi apply and no secrets or live mapping in Git.
- **Project checkout:** native `dbsctrctl begin` selects the explicit
  `systemd-broker` route and validates its canonical remote and comparison
  branch as it does today. If the account is omitted on this route, resolve
  the one applied account for the caller UID and origin. Keep explicit
  account selection available for legacy enrollment; ambiguity or mismatch
  must refuse instead of silently picking a credential. The resolved account
  remains in the native plan and record.

## Interface and behavior

| Entity | Contract |
|---|---|
| Profile | Versioned root-owned local declaration. One per caller UID and canonical origin, with controller identity, reader account, and a bounded nonempty set of exact canonical `OWNER/REPOSITORY` entries. Each entry declares one comparison branch (default `main`) and object format (`sha1` or `sha256`, default `sha1`). Reject duplicates and unknown fields. The account lookup used by the client exposes only origin/account selection to the enrolled user through an administrator-owned file, never secrets or other users' profiles. |
| Encrypted credential | One host-bound systemd ciphertext per profile under administrator custody. New broker-only envelope version 2: exact `schema_version`, `origin`, `account`, `role`, `expires_at`, `token` fields. `role` is `read`. The repository authorization list lives in the root-owned declaration, not a second copy in ciphertext. Neither the role field nor a successful read proves the upstream token has no write permissions. |
| Broker instance | Generate the existing exact per-repository socket and service bindings from the profile in one apply. Shadow profile selections and a legacy instance for the same tuple may not coexist. Keep the version-1 socket request, derived endpoint, caller UID, and bounded Git bundle; do not add any caller-supplied URL, ref, checkout path or command. All instances for this profile load the same encrypted source; only the selected repo and ref are fetched. |
| Credential lookup | For a new profile instance, check that the root-owned instance configuration names the applied profile for this caller and origin and that its exact account/repo/ref/format is admitted. Recheck against the root-owned profile at activation; reject mixed or stale mapping. The existing Git credential request must match the already authorized repo/account and canonical HTTPS endpoint before the broker-only reader releases a credential to isolated Git. Legacy envelope v1, direct systemd and Keychain behavior remain unchanged. |

| Given | When | Then |
|---|---|---|
| No opt-in profile | A teammate runs GitHub DBSCTR | Existing `gh` selection works unchanged; no broker state or Forgejo prompt. |
| Two approved repos and one valid enrollment | The operator switches checkouts and runs Forgejo preflight | Each checkout uses its exact binding; no second credential prompt. Each preflight may advance its own tracking ref and produce a digest, not a cycle. |
| Unknown repo, wrong branch, origin, UID, or ambiguous account | A caller requests comparison | No authenticated fetch, bundle, digest, or tracking-ref change. Never fall back to SSH, interactive Git, or another profile. |
| Operator adds or removes repos | They preview and apply a reviewed declaration | Reconcile only this profile. Stop removed bindings before admitting the new configuration, and verify removed access locally and at Forgejo as appropriate. Adding a repo already covered by the upstream grant needs no new token; expanding native token scope may require reissue. No silent widening. |
| Credential expires, rotates, or is revoked | An invocation runs or an operator replaces it | Fail closed on expired or revoked auth. Rotation replaces one ciphertext atomically, quiesces the selected services and verifies fresh reads. Revoke immediately if compromise is suspected. Leave existing checkout state and Cycle Records intact. |

**Text equivalent:** The Forgejo owner grants read access. The Linux admin
applies one exact local allowlist and supplies one encrypted token to the
dedicated controller via systemd. The controller only serves the configured
repo/ref and never opens the caller's checkout. The teammate receives Git data,
not the token; native DBSCTR still owns approval. Rotation affects all repos
in the profile. A stolen token could expose all repos its upstream scope
allows, even if the local allowlist is narrower. Existing per-repo enrollment
remains the option for a repo requiring independent revocation.

## Validation and handoff

1. Source: validate profile and credential parsers, owner and mode rules,
   deterministic declaration preview, no-op reapply, additions/removals,
   compatibility, no secret output, and exact denial before transport.
   Reuse existing Python tests and repository publication authority. Do not
   introduce new dependencies.
2. Native fixture: extend the real systemd fixture to enroll once for two
   repositories. Run full `begin --preflight` against both with one encrypted
   dummy token, then deny a third repo, wrong UID/ref/host/account, stale
   mapping, expiry and revocation. Prove no digest or ref mutation on denial,
   no Cycle Records, no cross-repo object mixup, and no credential access by
   workers. Exercise rotation once, addition without re-enrollment, and removal
   without touching unrelated state. Cover SHA-1 and SHA-256. Test the old
   single-repo route on unchanged inputs.
3. Live rollout is separate: preview exact installed targets and the private
   declaration, verify host isolation and actual read-only forge permissions,
   enroll only after approval, and test two nominated repos with preflight
   only. The precise live repo list and the Forgejo version are rollout
   inputs, not prerequisites to build and test against inert fixtures.

One Build primary owns the coupled profile, reconciliation, broker and
fixture changes; splitting writers would risk mismatched protocol versions.
Independent security review can run read-only once a candidate exists.
Live installation waits for the source candidate, fixture proof and separate
operator approval. Reuse the
[eleven-gate plan](../FORGEJO-INSTALLATION-PROFILE.plan.json). Gate results:
required pending, inapplicable not run; no approved exceptions.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | Required: Setup and ownership plus the text equivalent identify the two permission owners and which data crosses each boundary. |
| Interaction and state | Required: Given/When/Then table distinguishes setup, normal reads, refusal, changes and rotation. |
| Schema | Required: interface table defines one profile with many exact repo bindings and one encrypted credential. |
| Dependency/deployment | Required: ordered handoff separates source, native fixture and approved host rollout. |
| Quantitative | Not applicable: no measured comparison required. |

The distribution maintainer owns these tables and their text equivalent;
update both when any interface, boundary or rollout dependency changes.
