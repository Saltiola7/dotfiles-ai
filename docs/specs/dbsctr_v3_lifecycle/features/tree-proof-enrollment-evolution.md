# Non-sudo tree-proof enrollment and profile evolution

Owner: lifecycle maintainer with the independent verifier and producer owners.
Profile: [lifecycle](../PROFILE.md). Risk: critical. The
[existing trust contract](../../../initiatives/dbsctr-swarm-validation/TREE-PROOF.md)
and root-owned policy remain the default. User installation must not require
local sudo for the new route, and repository content must not select its own
trust anchor, verifier, endpoint, check plan or credentials.

| Trust boundary | Proposed invariant |
|---|---|
| Independent enrollment issuer → trusted installation | An offline operator or trust owner signs a closed bundle using OpenSSH Ed25519 and namespace `dotfiles-ai.tree-proof-enrollment@v1`. Verify with `ssh-keygen -Y verify` and a pinned allowed-signers file and public anchor from a separately verified distribution channel outside the checkout. Trust inputs must be regular, non-symlink files with protected ownership and mode (`0444` or `0400`); writable home storage alone grants no authority. |
| Signed policy and revocation → admission | Bind canonical repository, `authority_id`, profile path, verifier path and `verifier_sha256`, validation policy and check plan, `policy_serial`, validity interval, and `min_valid_serial`/`revoked_serials`. Refuse expiry, revocation, rollback, or unavailable current revocation authority; an older bundle cannot establish its own freshness or reset the accepted floor. Retain the existing root-owned `/etc/dotfiles-ai/tree-proof.json` route. |
| Engineering Profile → each launch | Bind the literal `PROFILE.md` bytes by SHA-256 at launch and proof verification; preserve existing profile-blob identity and readers. Separately sign a canonical `validation_policy` projection of gates, thresholds, authorities, selectors, scope, runtime, environment and toolchain. Prose edits may reuse enrollment only if the projection's digest is unchanged. Material changes require a newly signed `policy_serial`; edits at the same path alone do not confer authority. |
| Installed verifier → producer | Traverse from trusted directory descriptors, rejecting symlinks and group/world-writable parents. Open the outside-checkout executable with `O_RDONLY`, `O_CLOEXEC` and `O_NOFOLLOW`; check `fstat` and hash the open descriptor. Execute via `/proc/self/fd/<fd>` with explicit descriptor inheritance, a clean environment and `cwd=/`. Do not reopen the executable by pathname. An open descriptor prevents pathname swaps but not in-place writes: require protection against untrusted writes through execution, or refuse. No repository imports, shell evaluation or writable producer credential. |
| Drift, rollback or mixed versions | Refuse unsigned, untrusted, stale, revoked, ambiguous or replaced enrollment and equivocal profile changes. Disable new admission first; preserve historic proofs and compatible readers. Never silently downgrade to unenrolled publication. |

**Text Equivalent.** A separate trust owner provisions the enrollment.
The candidate declares requirements but cannot approve them. The lifecycle
records the literal profile the cycle used even when an independently approved
validation policy survives harmless profile edits. Older readers keep existing
authority; a new route requires separately qualified activation.

The signing, policy-projection and descriptor-execution contracts are selected.
The consumer and distribution owners must still qualify the trust-anchor and
revocation channel and the verifier's byte custody before activation. Do not
admit an unsigned home-directory fallback or broaden the current root route. The
[candidate plan](../../../initiatives/dbsctr-cycle-speed/TREE-PROOF-ENROLLMENT.plan.json)
is not enrollment approval.

Validate with disposable policy and verifier fixtures for home and checkout
substitution, symlink/replacement race, path and policy swaps, exact profile
drift, harmless reviewed revision, material strengthening/weakening,
revocation, version fallback, permissions, credential isolation and
retained-proof readback. Independently qualify the real distribution channel
before enabling this route for any consumer.

## Visual Evidence

Boundary, data/trust, schema and dependency: required table and Text Equivalent
(what authority carries over to a new profile revision?). Interaction and state:
the same table specifies refusal and rollback. Quantitative: not applicable;
there is no measured throughput claim. Lifecycle owns updates when admission,
custody, compatibility or retirement changes.
