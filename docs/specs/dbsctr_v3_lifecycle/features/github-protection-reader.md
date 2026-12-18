# Personal GitHub protection reader

The [reader contract](integration-runtime-adapters.md#personal-github-protection-reader)
binds one non-administrative PR/merge credential and one GET-only verifier to the
local coordinator of the personal `Saltiola7/dotfiles-ai` pilot. This feature
records its Build-level domain, behavior, interfaces and contracts. It is
critical-risk Python and Security source in the lifecycle owner, with credential
custody owned by [Distribution](../../dotfiles_ai_distribution/features/integration-coordinator-rollout.md#personal-github-pilot-custody).

Nothing here is enabled by default. Without a verifier the adapter makes exactly
the requests it made before, through one credential. Hosted Actions and Forgejo
paths are unchanged.

## Domain

| Term | Meaning | Owner |
|---|---|---|
| Controller | The local managed controller of `initiative-auto start` or `resume`, running only inside its transient user service when a credential recipe is selected | Lifecycle |
| Writer | Credential `github-writer`: PR and merge mutations, the control ledger, the Git object mirror and the lifecycle owner's `gh` and Git children. It holds no Administration permission | Lifecycle |
| Verifier | Credential `github-verifier`: repository Administration read on the enrolled repository, reachable only through `ReaderTransport` | Lifecycle |
| Policy read set | Repository identity, effective rules (`rules/branches/{branch}`, `rulesets`, `rulesets/{id}`), classic protection of the two enrolled branches, collaborator permissions, CodeQL default setup and `user` | Lifecycle |
| Guard digest | The existing `native_guard_digest`; its preimage is unchanged | Lifecycle |
| Refusal proof | A writer status 403 or 404 on a route the verifier has just read successfully | Lifecycle |
| Credential recipe | Runtime recipe schema 7: two role references to operator-created encrypted files | Lifecycle, custody by Distribution |
| Trust boundaries | Credential values exist only in controller memory, apart from the writer's two documented channels to the lifecycle owner's Git and `gh` children. The service locator never reaches a child. A Build session receives only an activation reference | Distribution |

Adjacent context: Distribution delivers the encrypted files, the transient unit
properties and the runbook. Applicable modules: Python and Security.

## Behavior

Scenarios are implementation-free and use the terms above.

| # | Given | When | Then |
|---|---|---|---|
| B1 | Both credentials resolve to the enrolled human actor and the verifier reads the policy | The controller observes policy | Every policy read uses the verifier; the writer authenticates itself and is refused once; the guard digest equals the enrolled value |
| B2 | A verifier credential | Any non-GET method, request body, other route, other host or redirect is attempted | It is refused before the credential is used |
| B3 | The two identities differ, one is not the enrolled actor, one is not a user, or one is unavailable | Policy is observed | The operation holds with an identity reason |
| B4 | The writer answers the refusal route | Its status is 200, 401, 429 or another status | The operation holds for an over-privileged, expired, rate-limited or unknown scope; only 403 and 404 proceed |
| B5 | The target has no classic protection | The verifier cannot read the ruleset listing | The operation holds; a verifier 404 is believed as absence only after that listing succeeds |
| B6 | Guards or CodeQL setup differ from enrollment | Policy is observed | `native_guard_drift` holds, as before |
| B7 | A writer mutation is rejected | The controller handles the rejection | The verifier is never used to retry it |
| B8 | No verifier is configured | Any coordinator operation | Behavior, requests and digests are unchanged |
| B9 | Admission, refresh or merge is about to act | The existing policy observation runs | Identity binding and the refusal proof repeat with it |
| B10 | A credential recipe is selected | Start or Resume runs outside its unit | The transient unit is started with both roles and nothing is composed locally |
| B11 | A credential recipe is selected | A coordinator client is needed without bound credentials | It is refused; the ambient account login is never used |
| B12 | The controller is bound | The lifecycle owner authenticates Git or `gh`, or starts any child | The writer credential is used, locators are stripped and the verifier value stays in the controller |
| B13 | The two credentials are swapped | Policy is observed | The operation holds: a verifier token used as writer is not refused, and a writer token used as verifier cannot read administration routes |

## Spec

### Interfaces

| Interface | Shape | Behavior |
|---|---|---|
| `github.ReaderTransport(inner, repository, branches)` | GET-only wrapper over one fixed-origin transport; allowlist built from the enrolled repository and two encoded branch names; `repr` hides the credential | B2 |
| `github.GitHub(…, verifier=None)` | Policy reads use `verifier` when supplied; `observe_policy()` binds identities and proves refusal before returning the digest | B1, B3, B4, B5, B6, B9 |
| `client.LocalClient(…, verifier=None)` | Hands the verifier to the native adapter only | B1 |
| `initiative_service.GITHUB_CREDENTIAL_ROLES` | `("github-writer", "github-verifier")` | B10 |
| `initiative_service.GitHubCredentials(writer, verifier)` | Absolute owner-only regular paths of two distinct encrypted files | B10 |
| Runtime recipe schema 7 | Schema 1 plus a `credentials` block; `digest` covers the block | B10 |
| `dbsctrctl integration_pilot_credentials` | Bound directory of a credential recipe, `None` otherwise, refusal without binding | B11 |
| `dbsctrctl integration_native_client` | Two transports when bound; existing single credential otherwise | B1, B8, B11 |
| `dbsctrctl github_environment` | Writer credential and stripped locators when bound | B12 |
| `dbsctrctl service_credentials` | Credential ID and encrypted file path for each role; never a token | B10 |
| `initiative_forgejo.CredentialDirectory(location, names=…)` | Default remains the Forgejo pair | B10 |

### Runtime recipe schema 7

| Field | Binding |
|---|---|
| `schema_version` | integer 7 |
| `authority_checkout`, `manifest_path`, `github_account`, `writer_agent`, `slices` | Same as schema 1 |
| `credentials.schema_version` | integer 1 |
| `credentials.writer`, `credentials.verifier` | Distinct absolute owner-only (`0600`) regular files with no link in the path |

The recipe never reads those files. The offline recipe review and the Start
review report `credential_roles`, never a path.

### Failure reasons

| Reason | Meaning |
|---|---|
| `native_reader_route` | A request outside the verifier's method or route allowlist |
| `native_reader_identity_mismatch` | Identities differ or are not the enrolled human actor |
| `native_identity_unavailable` | An identity is missing, expired, not a user or unreadable |
| `native_writer_overprivileged` | The writer succeeded on an administration route |
| `native_rate_limited` | The writer was rate-limited on the refusal route |
| `native_writer_scope_unavailable` | The writer's scope could not be established |
| `native_verifier_scope_unavailable` | The verifier cannot read administration routes |
| `integration_native_credential_source_unavailable` | A credential recipe was used without bound service credentials |

Existing reasons are unchanged, including `native_guard_drift`,
`native_policy_unavailable`, `codeql_configuration_unavailable` and the
population reasons that cover incomplete pagination.

## Contract

- **Invariants.** The verifier credential never signs a non-GET request. The
  writer never performs a policy read. The guard digest preimage is unchanged.
  A credential recipe never falls back to the ambient account login.
- **Preconditions.** The recipe, policy and enrollment are already approved. The
  operator created both encrypted files outside the checkout and managed
  templates. Both tokens belong to the enrolled human actor.
- **Postconditions.** A successful observation returns the same `TargetGuards`
  as before. It grants nothing reusable and writes nothing new.
- **Secrets.** The verifier value is read only by the controller process for its
  own requests and never reaches a child. The writer value reaches children
  through exactly two channels: the Git object mirror passes it as a Git
  `http.extraHeader` setting in a closed environment of `PATH`, `TMPDIR` and
  `LANG`, and the lifecycle owner's `gh` and Git children read `GH_TOKEN` from
  their environment, where a credential-helper function turns it into the Git
  password. No argument or standard input carries it. The controller logs no
  child output: the mirror discards its streams after a size check, and a
  failing `gh` child surfaces only its own standard error, the one place a
  child's own output can reach an operator message. A bound controller
  therefore removes `GH_DEBUG`, `GITHUB_TOKEN` and the service locators, so no
  request trace, ambient credential or locator can reach a child. Service
  directory handles are closed on exec.
- **Compatibility.** Recipe schemas 1 to 6 keep their digests. The hosted action
  and every Forgejo path are unchanged. `CredentialDirectory` defaults to the
  Forgejo pair.
- **Migration and rollback.** Selecting the pilot means authoring a schema 7
  recipe, and the custody writer never replaces a differing private file.
  Leaving it is an explicit replacement: remove the retained recipe, author
  the prior valid schema again through the custody writer (schema 1 for this
  shape), and confirm from the Start review that no `credential_roles` is
  reported. A recipe that merely drops `credentials` is an invalid schema 7
  document that every reader refuses, and removing the credential files alone
  leaves that recipe in place. Drift, expiry, a withdrawn file or a recipe
  that cannot be read holds the operation and never selects the ambient
  account login; the operator revokes the pair.
- **Validation.** `tests/test_integration_github.py`,
  `tests/test_integration_client.py`, `tests/test_initiative_github_credentials.py`
  and `tests/test_forgejo_consumer_service.py` use inert sentinels and controlled
  transports only.

## Acceptance

| Case | Required result |
|---|---|
| Enrolled pilot, healthy policy | Policy reads on the verifier only; writer refused once; enrolled digest |
| Reader route outside the allowlist | Refused before the credential is used |
| Identities differ, foreign, non-user or unavailable | Hold with an identity reason |
| Writer 200, 401, 429 or unknown on the refusal route | Hold; only 403 and 404 proceed |
| Target without classic protection | Ruleset listing proves verifier scope before absence is believed |
| Swapped credentials | Hold on both sides |
| Changed guard or CodeQL setup | `native_guard_drift` |
| Rejected writer mutation | No verifier retry |
| No verifier configured | Requests and digests unchanged |
| Credential recipe outside its unit | Transient unit started with both roles; nothing composed |
| Credential recipe without binding | Refused; no ambient login |
| Bound controller | Writer sentinel only for Git and `gh`; locators stripped |
| Recipe with a shared, open, linked or extra credential entry | Refused |

## Maintenance and retirement

- **Expiry and rotation.** An expired or rotated credential never passes silently:
  the identity read fails and the operation holds. Rotate one role at a time by
  replacing its encrypted file and re-authoring the recipe. The new path changes
  the recipe digest, so Start needs a fresh preview and approval.
- **Change intake.** A widened verifier allowlist, a new policy route or a changed
  guard digest preimage is a normative change to this feature and the reader
  contract, not a routine edit. Provider denial semantics are re-established at
  each paired host qualification.
- **Deprecation.** The pilot exception ends with the pilot or any scope change.
  Option B (a separate controller UID, system-scope credentials and a
  fixed-purpose broker) replaces the same-UID binding; schemas 1 to 6 and the
  hosted and Forgejo paths are unaffected.
- **Access removal.** Disabled means no recipe carries `credentials`. The transient
  unit is collected when its bounded runtime ends, and the operator revokes both
  tokens. No receipt, journal or record retains a value or a path.

## Visual Evidence

| Concern | Decision and review question |
|---|---|
| Boundary | required: Domain ownership table and interface table; which credential may perform which request? |
| Interaction | required: Behavior table; do identity binding and the refusal proof precede every effect? |
| State | required: failure-reason table; which observation holds the operation and which proceeds? |
| Data/trust | required: trust-boundary row and secrets contract; where may each value exist? |
| Schema | required: schema 7 table; how does a credential recipe relate to schemas 1 to 6? |
| Dependency/deployment | required: Distribution custody sequence; when is a paired host qualified? |
| Quantitative | not_applicable: no measured comparison or threshold claim |

**Text Equivalent:** The controller in its transient user service holds a
non-administrative writer and a GET-only verifier for one enrolled repository.
Each policy observation reads identity through both credentials, requires the
same enrolled human, reads the whole policy through the verifier, proves the
writer refused on a route the verifier just read, and compares the unchanged
guard digest with enrollment before any admission, refresh or merge. Any other
outcome holds. A recipe without the credential block keeps the previous
single-credential behavior. Canonical source: this feature, the linked reader
contract and the Distribution custody contract. Owners: lifecycle and
distribution maintainers. Update the tables together when routes, roles, recipe
versions or custody change.
