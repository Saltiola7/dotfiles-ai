# Is one checkout in use?

**Outcome:** The inert source fixture merged in PR #462 and its DBSCTR
post-delivery receipt is verified. The proposed host observer would answer
**busy, idle or unknown** for one registered linked checkout. The current
reader design could miss a continuously held file in a sequential scan, so the
[RHEL trial](CHECKOUT-OBSERVER-GCP-TRIAL.md#feasibility-review-no-go-for-the-current-candidate),
hook integration and live activation are deferred. No host installation or
permission change occurred.

This extends [INT-109](../../specs/dbsctr_v3_lifecycle/features/operator-cli-fixes.md#mount-stat-warning-compatibility-int-109)
and [INT-110](../../specs/dotfiles_ai_distribution/features/operator-cli-rollout.md#normal-user-cleanup-control-int-110)
in the existing lifecycle and distribution contexts. The original unprivileged
route retains its contract. A second process-listing tool, a recognized mount
warning, or an empty cooperative launch registry cannot account for a same-user
task whose references are unreadable. Detection of a visible holder is useful
even when absence cannot be proved.

## One question across the host boundary

| Actor | Trusted input and responsibility | What leaves that actor |
|---|---|---|
| VM owner | Enroll one login UID, one Git common directory and one dedicated linked-worktree parent on one RHEL host. Pin the directories by identity in an administrator-owned declaration. | Fixed local endpoint and scope; no per-cleanup administrator prompt. |
| Ordinary `dbsctrctl` hook | Resolve native membership and the exact directory identity while still in the checkout. Make the request from outside it; do not keep a reference to the target during the scan. | One fresh request; no PID exclusion list, supplied file descriptor, absolute path, command or environment. |
| Host observer | Verify the kernel peer UID. Resolve **one immediate child** under the enrolled parent and independently verify reciprocal native Git worktree/admin identity under the enrolled common directory. Treat Git metadata as bounded, untrusted data; never run checkout code, Git or hooks as the observer. | Only a bound three-state answer; no process identities, paths, counts, file contents or raw diagnostics. |
| Hook and Worktrunk | Recheck that this is still the same target and use the answer for **only the process predicate**. | Existing CLI result and exit codes. Worktrunk still owns removal, with every other preservation check in force. |

**Text equivalent:** The owner fixes who may ask and about which worktrees.
Any process running as that enrolled login, including an agent, may ask the same
limited question; the socket does not authenticate a human. The observer can
report a state but cannot delete anything. The user-side hook cannot select
another observer, tell it which processes to ignore, or reuse an old answer.

Proposed v1 is a local, system-manager-activated Unix stream socket with
kernel peer credentials. Reuse the [local peer-authentication pattern](../../specs/dotfiles_ai_distribution/features/forgejo-controller-isolation.md#git-handoff),
not its service, credential, identity, code execution path or data protocol.
The client verifies the owner-controlled endpoint and listener. One bounded
JSON line in each direction, at most 4 KiB per line; one request per connection:

- Request: protocol `version=1`, fresh 128-bit nonce, native checkout leaf and
  admin entry (each a single bounded component), and expected directory device,
  inode and mount ID. Enrollment comes from the trusted endpoint, not the request.
- Reply: `version`, echoed nonce and verified target identity, and `state` in
  `busy|idle|unknown`. An unauthorized or unbound request gets no target data.
  Reject duplicate/extra fields, mismatches, stale replies or truncated frames.
- Resolve beneath pinned directory handles without symlink traversal, mount
  escape, primary checkout selection or path substitution. Pin the target
  through the scan and recheck its binding afterwards. A short-lived result
  is consumed on that connection, never stored as authority for a later removal.
- One scan at a time per enrollment. Keep the existing five-second census
  budget and inventory bounds; a ten-second end-to-end limit includes connection
  and reply. On overload, timeout or restart return unknown; no retry in the hook.
  Required enrollment is independent of socket availability and is not
  selected by worker-writable config. A missing socket cannot disable that requirement.

## What counts as proof?

| Observation at the hook boundary | Decision |
|---|---|
| A verified holder of this target is seen locally or by the observer | **Busy** → `running_processes`. A subsequent failure or idle answer cannot overturn that observation. |
| A valid holder-free local listing (including either recognized mount-stat spelling), and a complete fresh independent census of the same target with no holders | **Idle** → clear only this predicate. For an enrolled checkout the observer is required even when the local listing is quiet. |
| Unknown local diagnostic, incomplete/denied scan, unsupported view, missing required observer, conflicting identity or changed target | **Unknown** → `process_inventory_unavailable`. Never equate a missing reply or empty list with idle. |

**Text equivalent:** Positive evidence of use blocks. In the absence of a
holder, the enrolled route needs positive evidence of complete coverage to
clear. Unknown retains. Preserve the existing `workspace-remove-check --json`
schema; represent these states internally without inventing a PID. An idle
observation is not a lock on future readers or permission to remove.

The observer accounts for the same-user scope of INT-109, including individual
threads, cwd/root, executable, open descriptors, deleted-but-open files and
file mappings that outlive a descriptor. Bind task identity and ownership,
mount view, target and membership across the observation. Different namespaces
require positive target equivalence; ambiguous aliases, hidden references
(including unsupported registered files), unreadable tasks, churn or exceeded
bounds yield unknown. No exemption for the requester or its ancestors. A
fixture must show that the normal hook can run without itself pinning the target.

Establish separately whether the native proc mount gives a complete task view.
A proven, unrelated `binfmt_misc`/automount at precisely the kernel's binfmt
location need not shadow task entries. A mount over a task, `self`, a hidden
proc view, an alias into the checkout, or unrecognized topology stays unknown.
Do not broadly allow proc submounts or assume that more privilege fixes the
mount check. Keep the existing handoff, cooperative reservation and final
[retirement predicates](../../specs/dbsctr_v3_lifecycle/features/workflow-preservation-retirement.md#retirement-predicates-and-interfaces).

## Host change the owner would review

The candidate installation is one pinned, administrator-owned observer and its
trusted dependencies; one non-login service identity; one system socket/service
pair; and one private enrollment. The enrolled login gets access to the socket.
The observer runs on demand, outside any worker-writable checkout. No network
listener, polling daemon, general process-inspection API, or change to the
default user-only chezmoi install. No admin rights go to DBSCTR, the agent,
`lsof`, a general interpreter, or the operator's ordinary shell.

**Unverified feasibility for any future candidate:** can an enforcing RHEL policy let that reader
inspect the necessary process *metadata* and still deny process control, memory
and environment access, arbitrary file reads/writes, child command execution
and network access? A broad capability such as `CAP_SYS_PTRACE` is not a
read-only, per-UID permission. Neither a dedicated UID nor a three-state API
alone provides that confinement. Verify the effective identity, capabilities,
SELinux and syscall/filesystem restrictions **together**, in a disposable system.
Also verify that sandboxing does not hide the mount/PID view used for the proof.
If the reader cannot be confined or still cannot prove idle, stop with a
no-go. Do not weaken system-wide protection or silently expand the trust boundary.

The live decision comes **after** that experiment: show exact files and modes,
binary and unit digests, effective permission/policy diff, one private enrollment,
how it is revoked, and a scoped rollback preview. Installation belongs to the
VM owner, not to a source PR or a user-level installer. Loss or revocation of a
required reader gives unknown. To retire it, disable the endpoint, stop the
reader, revoke its access and verify refusal before restoring any previously
qualified client/policy. Requalify after material kernel, security policy,
reader, hook, or topology changes.

## Build handoff and acceptance

Critical risk: a false idle can lose active work; a misconfigured reader can
expose process data. Python and Security apply to the source, with native Linux
and systemd qualification for distribution. Both contexts remain in dotfiles-ai;
the VM owner makes host decisions. Reuse the distribution
[Profile](../../specs/dotfiles_ai_distribution/PROFILE.md) and existing
[Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md), and the
[lifecycle Profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md).

| Slice / writer | Dependency, owned work and acceptance |
|---|---|
| **1. `checkout-observer-fixture`** / distribution | **Delivered in PR #462.** The inert request handler and test reader in `docs/specs/dotfiles_ai_distribution/fixtures/checkout-observer/`, with tests in `tests/checkout_observer/`, exercised real local transport, target binding and all three answers using synthetic observations. This qualified the fixture and protocol. |
| **2. `checkout-observer-rhel-trial`** / distribution | **Deferred.** A new candidate must address the continuous-hold handoff before a trial can be proposed again. The [trial acceptance criteria](CHECKOUT-OBSERVER-GCP-TRIAL.md#acceptance-and-refusal) still require real busy, real idle, and unknown on lost visibility under confinement. |
| **3. `checkout-observer-hook`** / lifecycle | **Deferred** until native evidence establishes sufficient and confined visibility. Preserve positive holders, existing blockers and unenrolled compatibility. |
| **4. `checkout-observer-activation`** / distribution + VM owner | **Deferred** until verified hook delivery and exact owner approval of the host change and rollback. Any future rollout must pass the [normal-user controls](../../specs/dotfiles_ai_distribution/features/operator-cli-rollout.md#normal-user-cleanup-control-int-110) in both caller contexts. |

The writers are serial: the protocol is shared, hook integration depends on
native evidence, and activation depends on the exact delivered bytes. One
fixture writer is sufficient now. Ordinary local fixture runs, the tracked-tree
publication test, instruction contracts and current-head CI qualify source.
Retain per-host evidence privately; publish no machine inventory.

**Gate ledger:** Use [distribution source](DISTRIBUTION-SOURCE.plan.json)
for 1, [lifecycle source](CORE-SOURCE.plan.json) for 3 and
[distribution rollout](COMPLETION-ROLLOUT.plan.json) for 2 and 4. Domain,
Behavior, Spec, Contract, Test-driven Implementation, Refactor, Review/Integrate
and Maintain/Retire are required throughout. Release is N/A (no independent
package). Deploy and Operate are N/A for source-only PRs, required on the
selected disposable and live targets respectively. Required fixture gates
passed; the deferred slices were not run. No exceptions. Approval of slice 1
cannot authorize slices 2–4.

## Cleanup closeout

The existing managed removal check evaluated 22 linked worktrees. None passed
all checks and none were removed. Existing preservation rules remain in use:
Worktrunk removes only an eligible checkout, retains the local branch, and
leaves the checkout in place if a check cannot verify safety. Revisit a retained
checkout only when removal is needed.

## Visual Evidence

| Concern | Evidence / review question |
|---|---|
| Boundary, data/trust | Required: actor table and adjacent text equivalent. Who can ask, what is disclosed, and who can remove? |
| Interaction, state | Required: decision table and text equivalent. Which positive or missing observation changes the answer? |
| Schema | Required: v1 request/reply fields above. Which values bind a reply to this target and this request? No durable schema changes. |
| Dependency/deployment | Required: ordered slice table. A synthetic pass precedes the disposable trial; only a confined native pass can admit the hook and later owner-approved activation. |
| Quantitative | Not applicable: limits are budgets, not performance measurements or safety evidence. |

Canonical source: this proposal and the linked preservation contract. The
lifecycle and distribution maintainers update the tables with any change to
the authority, observations, or deployment order.
