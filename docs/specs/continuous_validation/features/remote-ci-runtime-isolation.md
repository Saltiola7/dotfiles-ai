# Target-scoped admission and isolated shared generation

Status: elevated-risk Discovery contract for source delivery and local isolated
installation. It extends the [existing profile](../PROFILE.md) and the
[native remote bridge](remote-ci-bridge.md). It enables no remote work, no
consumer host change, no global rollout and no real provider call. Amended 2026-11-15 (INT-092..095); see [Stall-bound execution amendment](#stall-bound-execution-amendment-int-092095).

## Problem and boundary

Two facts block any further remote qualification from this Mac.

1. **One admission pool.** The host/user admission authority has a single
   inventory. One `unknown` entry, a lease whose subprocess or engine completion
   was never proved, makes every later read refuse with
   `admission_completion_unknown`. That is correct for the resource the entry
   describes and wrong for an unrelated resource. An earlier,
   postponed remote-engine workload left exactly one such entry on the operator's
   machine. Its cleanup is unproved, and it must neither be cleared nor inferred
   terminal from elapsed time.
2. **No qualified shared generation.** The installed shared package is an earlier
   build that matches neither the protected base nor the remote bridge, and it
   lacks the bridge's remote engine module. The shared parent and the consumer
   adapter child must import one exact, hash-attested copy of the package without
   `PYTHONPATH`, an editable checkout or a fallback path.

The slice makes the smallest change that removes both blockers: target scope on
the existing admission index, and a private, digest-named installation generation
beside the unchanged global install. Existing state root, lease files, kernel
locks, cheap/expensive classes, limits and scheduling stay the single owners.

| Owner | Responsibility |
|---|---|
| Continuous validation | Admission inventory, target scope, annotation, generation build/verify/retire, parent/child identity proof, unchanged runner, snapshot and observation behavior |
| Consumer adapter | Choose its admission target in private enrollment; stay unchanged otherwise; run under the generation interpreter it was enrolled with |
| Consumer platform | Remote host controls, budgets and cleanup remain its own; nothing here starts, stops or probes a host |
| Managed distribution | The global installed package and default-off configuration remain untouched and authoritative for ordinary use |
| Lifecycle | Gate Commits and exact approvals; this contract grants none |

Non-goals (INT-088): no second queue, scheduler, service or admission directory;
no change to `max_running`, `max_expensive`, queueing order or the lease
protocol; no multi-user sharing; no new target discovery; no clearing,
reconstruction or timeout-based release of any unknown entry; no chezmoi apply or
global-install change; no remote host, cloud, Vertex or hosted CI action, and no workload on the postponed engine.

## Starting point and bridge adoption

The implementation starts from the verified protected base of this repository,
not from the unmerged draft that carries the bridge. Merging that draft or
resuming hosted CI is not a prerequisite (INT-087). After registration, the
bridge's reviewed source and tests (`remote_engine.py`, the guarded runner change
and their test files) are adopted into this line through ordinary Gate Commits
with their original authorship preserved, using the remote-bridge contract as
their specification. The adoption is verified against that contract's behaviors,
not copied on trust. The draft stays separately owned; reconciling the two
deliveries when it later merges is open work, not a claim of delivery here.

## Target-scoped admission

Every admission entry carries a `target`, a closed identifier naming the resource
it may be occupying, validated by the existing identifier rules. `local` is the
reserved default for ordinary work. A new optional private enrollment field,
`admission_target`, selects another identifier for remote execution; absent means
`local`. The enrollment field set stays closed and validated. The target is never
read from an adapter, repository or request.

Index `schema_version` becomes `2`. Entry fields are `token`, `class`, `state`,
`created` and `target`. The inventory remains bounded and every field remains
closed and validated; `target` is optional only for a legacy-unscoped `unknown`
entry. A fresh empty index is written as schema 2. The reader accepts schema `1`, treating its `queued` and
`running` entries (which have a live kernel lock or are proved stale by the
existing rule) as target `local`. A schema-1 `unknown` entry has no knowable
target and is **legacy-unscoped**. Legacy-unscoped is the only state permitted
without a `target`; schema 2 rejects every other target-less entry.

| Situation | Given | Then |
|---|---|---|
| Same-target uncertainty | An `unknown` entry has target T and a request targets T | Refuse with `admission_completion_unknown`; no slot is taken |
| Other-target uncertainty | An `unknown` entry has target T and a request targets U ≠ T | Admit if capacity allows; the unknown entry still occupies one running slot (and one expensive slot if its class is expensive) |
| Legacy-unscoped uncertainty | A legacy-unscoped `unknown` entry exists | Refuse every target exactly as today; fail closed |
| Charged capacity | Unknown entries exist | They count toward `max_running` and `max_expensive` until proved terminal; unknown never reduces local capacity accounting |
| Live lease missing | A non-unknown entry's lease file is absent | Refuse as today |
| Released running lease | A `running` entry's lock is free | Refuse with `admission_completion_unknown`, as today. Only an uncertain termination inside an admitted slot persists `unknown`, with that request's target |
| Unknown entry's lease | An `unknown` entry's lease file exists, is free or is missing | Never a reason to drop the entry; the entry is retained and charged regardless |
| Unrecognised schema | Any other schema or field | Refuse; never repair |

Implementation constraints that follow from the current `Budget`: the inventory
read takes the requesting target and must *retain* unknown entries in the
inventory it returns (today it either refuses or rewrites only live entries, so a
naive relaxation would silently delete the charge on the next write); running and
expensive counts must include unknown entries; and the slot cleanup path must
remove only its own queued or running entry without refusing or probing other
entries' leases, so a same-target
refusal discovered mid-wait cannot strand a queued entry whose lease was removed.
Capacity charging is deliberate: the Mac slot a remote suite occupies, and the
resource a prior uncertain suite may still hold, are real. The target changes
which uncertainty blocks which request, not how much concurrent work the local
controller admits. A remote pilot needs one running slot at a time; the
requirement is that admission at the unchanged limits is demonstrated with an
unknown entry present (INT-084).

**Annotation.** A legacy-unscoped entry gains a target only through one explicit,
operator-run `admission annotate` operation. It leaves the index schema version unchanged and validates the resulting inventory
as the reader would before writing. It reads the raw index under the index lock
(the ordinary inventory read refuses unknown entries) and requires the entry's exact token, the chosen target, an
exact approval phrase containing both, and the reviewed SHA-256 of the raw index bytes. That digest is compared
inside the same lock, before any receipt or index write and before the idempotent shortcut: a concurrent
change refuses with `annotation_preimage_changed` and writes nothing. It refuses any
entry that is not legacy-unscoped `unknown`, is idempotent and never changes
`token`, `class`, `state` or `created`. Before writing it stores a private receipt
with the prior index bytes' SHA-256, the exact bytes and the resulting bytes' SHA-256,
under `default_state_root()/admission-annotations/`, so the prior state can be compared and a restore is
possible only through a separate exact approval. It writes under the existing
index lock, preserves the lease file and mode, and confirms by readback. It never
deletes an entry, changes state, touches a lease or is run implicitly by
reads, builds or installs (INT-085).

**Restore.** `admission restore` is a separate, operator-run, separately approved operation. It
reads one annotation receipt, requires an approval phrase naming its token and target, and under
the existing index lock requires the current raw index bytes to equal both the reviewed digest and
the receipt's resulting digest (`restore_state_changed` otherwise, with nothing written). It reads only a
non-symlink receipt inside this state root's annotation directory, restores only exactly
reproducible recorded prior bytes that themselves form a valid inventory with the entry
still unscoped, requires the live entry to still be that token and target as `unknown`, writes
its own receipt, keeps every annotation and restore receipt (a receipt path is never silently
replaced by different content) and confirms by readback. An annotation receipt is written before
the index and records the intended post-image; an unapplied one is harmless because restore needs
the current bytes to equal it. A newer claim or any other drift is never overwritten.

The annotation of the real operator index is a live-state change. The source
delivery proves it only against private synthetic copies. The live operation
belongs to the Deploy gate with its own exact approval after source qualification.
The target label is an operator-supplied identification of what the entry
describes; the system does not verify it.

Writers upgrade a schema-1 index to schema 2 only when a new-runtime admission
writes, preserving every entry. Readers older than this contract refuse a schema-2
index. For the single live index that is not a regression: the legacy-unscoped
entry already made those readers refuse. Document and test this compatibility
boundary instead of dual-writing (INT-090).

Residual risks: a wrongly chosen target label would let the remote suite run while
the unknown entry's real resource is shared; annotation therefore requires the
operator's approval and the receipt. Failure of a remote suite after admission
still follows the bridge contract: unknown completion keeps its entry charged.

## Isolated shared generation

A generation is a private installation of the complete shared package, plus its
interpreter environment, that can be named and verified by one digest.

**Layout** (beneath `default_state_root()/generations/`, owned by the user, mode
`0700`, no symlinks inside the package copy): `<generation-id>/` contains the
package copy, an isolated Python 3.14 environment, absolute-path entrypoints and
`receipt.json`. The id is the SHA-256 of the canonical *input* manifest only: the
source tree digest, package file hashes, dependency lock digest, additional
requirement pins and the base-interpreter SHA-256. Absolute paths, creation time
and other outputs are recorded in the receipt but excluded from the id, so the id
is computable before the build and reproducible. Bytecode is excluded and never
counted.

**Contents.** The complete tracked `continuous_validation` package (including the
adopted remote engine module and its dependency declarations) at one recorded
Git commit and tree of a clean, protected-base-derived checkout; the pinned
`dagger-io` 0.21.10 dependency set from the existing locked runtime; and only the
additional exact, hash-pinned requirements the generation request names (the
consumer's YAML parser for the first user). The interpreter is a copied environment (not a symlink to an external build) or
records the base interpreter's SHA-256 and standard-library path, and the identity
probe covers both. Resolution is offline from retained
artifacts or hash-verified from the configured registry; there is no unpinned
resolution, no `--system-site-packages`, no copy of unrelated packages and no
inheritance of the user site.

**Receipt.** A closed JSON object: schema version, kind, the input manifest, source
commit and package tree, package file list with SHA-256 and mode and its combined
digest, environment digest of every other installed file, the SHA-256 of
`pyvenv.cfg`, additional requirement pins, interpreter absolute path, version,
SHA-256 and standard-library path, absolute entrypoint paths and SHA-256, and
creation time. The id is derived from its input portion only; changed
source, dependency or interpreter bytes produce a different id. No credential, URL or host identity is stored.

**Temporary-write envelope.** `generation install|verify|retire` accept `--scratch DIR`, an absolute,
non-symlink directory owned by the user with no group or other access. Every child the command
starts (Git, interpreter probe, environment build, installer, identity probe and its working
directory) receives it as both `TMPDIR` and `HOME`; the one declared exception is the installer's
cache, which must be named explicitly with `UV_CACHE_DIR`. The command does not enforce that the
directory ends empty; the operator's packet asserts it. An empty value is refused. Without the
option the process default applies, and the operator then qualifies that default instead.

**Installation is isolated.** Build writes only inside its own new directory using
create-exclusive semantics under a per-id build lock, refuses an existing complete
id and a concurrent build of the same id, rebuilds only a stale partial of that id,
and removes only its own partial directory on failure. A source checkout is refused
when the package path is dirty, untracked, or hides edits with skip-worktree or
assume-unchanged flags. It never writes the global package, command shims, shell or
chezmoi configuration, a `PYTHONPATH`, a `.pth` outside the generation's own
environment, launch agents or the admission index. The global install keeps
serving ordinary use unchanged and is hashed before and after as evidence.

**Commands.** Operator-run `generation install`, `generation verify` and
`generation retire`, in the existing command line. `verify` rehashes every receipt
file, the environment, `pyvenv.cfg` and the interpreter, runs the identity probe
below and compares its package digest, interpreter and standard-library path with
the receipt.
`retire` removes one named generation only if its receipt is valid for that id, an exclusive
non-blocking lock on that generation's in-use lock succeeds (the parent holds a
shared lock for the life of any run) and the operator confirms by id that no
enrollment still names its interpreter; it never removes the global install or any
other generation.

**Identity proof.** The runner started from a generation's absolute entrypoint and
the repository adapter child started from the enrollment's `adapter_python` must
both import `continuous_validation` from that one generation. Before the first
remote execution the parent requires itself to be isolated, then starts a fixed
probe with the enrolled interpreter, in isolated mode with a scrubbed environment,
and compares the resolved module path, the loaded module file hashes and the
interpreter identity with its own and with the receipt. Mismatch refuses with a
bounded reason and starts no owner, engine session or adapter work. An enrollment
whose `adapter_python` is not the receipt's interpreter file (same path and bytes) refuses, as does a
parent environment containing any `PYTHON*` variable other than a short allowlist
of inert ones. A remote enrollment's adapter child is itself started in isolated
mode, so no import-path variable or user site can reach it; code the consumer
adapter adds to its own path remains consumer-owned. There is no fallback to a
different install, the parent holds a shared in-use lock on the generation for the
run, and the verified generation id and package digest are retained with the
execution evidence.

Integrity scope: the receipt and digests detect drift, mix-ups and accidental or
hidden edits (including symlinks, extra files and `pyvenv.cfg` changes). They are
not a boundary against an adversary with the operator's own write access, who could
equally rewrite the receipt; bytecode caches are excluded from digests for that
reason and the interpreter is the only executable the proof binds by bytes.

The source tree's own bin wrapper keeps its dev-checkout precedence for checkout
use. Consumer enrollments for remote work set `adapter_python` to the generation
interpreter explicitly, and the operator starts the parent from the generation's
absolute entrypoint; nothing is discovered.

## Behavior

- **Given** an admission index whose only entry is a legacy-unscoped unknown
  charge and no annotation, **when** any target requests admission, **then** it
  refuses exactly as before.
- **Given** that entry annotated with target `T`, **when** a request targets a
  different target and capacity remains at unchanged limits, **then** the request
  is admitted and the unknown entry remains charged and unchanged.
- **Given** the same annotated index, **when** a request targets `T`, **then** it
  refuses with the uncertainty reason.
- **Given** an annotation attempt on a non-legacy, queued, running or already
  scoped entry, a wrong token or a non-matching approval, **then** nothing changes.
- **Given** a built generation, **when** the parent starts an adapter child with the
  enrolled interpreter, **then** both prove the same generation id.
- **Given** a modified generation file, a different interpreter, an injected
  `PYTHONPATH` or an editable checkout earlier on the path, **then** verification
  and execution refuse before adapter work.
- **Given** the global install, **when** a generation is built, verified or retired,
  **then** the global install's hashes are unchanged.

## Failure and recovery

| Condition | Result |
|---|---|
| Concurrent writers | Existing index lock and atomic write; no lost entry |
| Annotation crash after receipt, before write | Index unchanged; a receipt without a matching post-write hash is incomplete; retry is idempotent |
| Annotation crash during write | Atomic replace; either old or new bytes |
| Generation build fails | Remove the own partial directory only; report |
| Interpreter or dependency fetch unavailable | Refuse; no fallback interpreter or unpinned resolution |
| Disk full or permission anomaly | Refuse before partial publication |
| Unknown schema, extra field or symlink | Refuse; never repair or adopt |

## Validation

- Real regression tests: synthetic indexes (schema 1 with legacy-unscoped unknown,
  schema 2 annotated, mixed targets, expensive class, capacity edge, concurrent
  writers); a byte-for-byte fixture check that annotation changes only the target
  and the receipt; refusal matrix; kernel-lock behavior with real subprocess
  holders. Tests never read the operator's real index.
- Generation tests: build from a clean checkout in a temporary state root with the
  real locked dependency set where it can be installed, an offline-fixture mode for
  the rest, receipt parity, tamper detection, identical-import proof from a parent
  and a separate child process, hostile `PYTHONPATH`/editable cases, global-hash
  unchanged check.
- Adopted bridge code runs its existing tests unchanged on this line, plus the
  complete existing continuous-validation suite, typing for touched modules with
  exact baseline comparison, pinned linting, and publication/privacy checks on the
  complete changed-document closure.
- Live evidence (Deploy and Operate): one generation installed in the real state
  root with global-hash readback and an identity proof from the real enrolled
  interpreter; the single exact-approved annotation against the real index with
  receipt readback; a capacity-aware refusal/admission check against that index
  that starts no remote work. Rollback is `generation retire` of that generation
  (its persistent build-lock file intentionally remains) and, only with a separate exact approval,
  `admission restore` from the annotation receipt.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary | required: flowchart separates global install, isolated generation, admission index and consumer adapter |
| Interaction | not_applicable: prose and the behavior list answer the ordering; no multi-party retry protocol is added |
| State | required: admission decision table above is the canonical transition contract |
| Data/trust | required: same flowchart marks what crosses from consumer enrollment into admission and import paths |
| Schema | not_applicable: the closed entry fields are listed once above |
| Dependency/deployment | required: same flowchart shows what the generation includes and excludes |
| Quantitative | not_applicable: no measured comparison drives these rules |

```mermaid
flowchart LR
    accTitle: Isolated generation and target-scoped admission
    accDescr: The unchanged global install and admission index remain on the Mac. A private digest-named generation holds the complete shared package and its isolated interpreter. The parent and the enrolled adapter child are proven to import that one generation before any execution. Admission reads the existing index, where an unknown entry blocks only its own target but still occupies capacity.
    G[Global install: never written, hashed before and after]
    SRC[Clean protected-base checkout plus adopted bridge] --> GEN[Private generation with receipt]
    GEN --> P[Shared parent entrypoint]
    ENR[Private enrollment: target, adapter interpreter] --> P
    P --> PROBE{Parent and child import same generation?}
    PROBE -->|No| STOP[Refuse before adapter work]
    PROBE -->|Yes| ADM{Admission for target}
    IDX[(Existing admission index, schema 2)] --> ADM
    ADM -->|Same-target or unscoped unknown| REF[Refuse]
    ADM -->|Capacity available| RUN[Run via existing runner and bridge]
    ADM -->|At limits| DEF[Defer as today]
```

Text Equivalent: the global install is never modified. The generation is built from
a clean checkout that includes the adopted bridge. The shared parent starts from
its entrypoint and reads the private enrollment's target and adapter interpreter.
Before execution it proves the parent and child import one generation, otherwise it
refuses. Admission reads the existing index: an unknown entry for the same target,
or one with no target, refuses; otherwise the request runs if capacity remains
(counting unknown entries) and defers at limits.

Owner and canonical source: continuous validation, this file and the admission and
generation code it specifies. The flowchart answers who may block whom and which
code each process imports. Update with any schema, target, receipt or import-path
change; verify exact-PR rendering and Text Equivalent parity.


## Enrolled-task status bound

The open-task check shells out to `dbsctrctl status`, whose latency scales with the cycle's retained document
closure and is not owned by this slice. The check keeps its fail-closed meaning (any failure, wrong cycle,
non-active state or time-out is *not open*) but uses a named 60 s bound instead of a fixed 5 s, and the periodic
poll interval starts when the previous check ends. Measured 7.1–7.4 s on the SEO host cycle versus 0.7 s here.

## Stall-bound execution amendment (INT-092..095)

This slice, owned by cycle CVS-RUNTIME-009, already carries adoption and qualification of the reviewed bridge source (INT-091). It also carries:
- **INT-092/093:** the stall-bound bridge contract in [the bridge's stall-bound section](remote-ci-bridge.md#stall-bound-targets-int-092093).
- **INT-094:** rebuild the isolated private generation from the amended source and qualify it before the SEO pilot uses it. The previous generation, with its receipts and pins, is retained as history. The global installation stays separate and unchanged.

INT-092 supersedes INT-088's exclusion of limit and lease-protocol changes **for the execution time bound only**. Admission, queue order, target scoping, the unknown-entry rules and the running and expensive limits are unchanged. INT-095: the completed bridge cycle's draft PR keeps the earlier contract and must be reconciled before any publication.

| Given / event | Required outcome |
|---|---|
| Amended source, isolated generation not yet rebuilt | The SEO pilot refuses to use the old generation for a stall-bound target (version mismatch) |
| Generation rebuilt and qualified | New receipt and pins recorded; the previous generation's receipt, pins and files are retained unchanged |
| HP's retained unknown entry | Still charged and fail-closed for its own target, unchanged by this amendment |

## VM-resident runner amendment (INT-096..100)

This slice, owned by cycle CVS-RUNTIME-009, adds a VM-resident execution mode for the SEO remote target. It supersedes nothing in INT-092..095: the stall-bound contract and the host stall watchdog remain the sole execution bound, and the Mac-bridge mode is unchanged. The amendment carries:
- **INT-096:** selection of the mode by an explicit, versioned owner kind, with refusal on mismatch.
- **INT-097:** a VM-local owner that implements the existing owner contract through the installed host control helper.
- **INT-098:** detached, survivable execution under a supervised unit, one run per target.
- **INT-099:** a bounded run authorization, verified-bundle source delivery and evidence returned by explicit pull.
- **INT-100:** the helper installation-changed risk and the non-goals.

| Given / event | Required outcome |
|---|---|
| Receipt and enrollment carry the VM-resident owner kind at the supported version | The VM-local owner and VM runner are used; no bridge process is started |
| Receipt, enrollment, host or runner carries a mismatched owner kind or version | The run refuses before any lease is opened and never falls back to the bridge |
| Bridge-mode receipt (default, or any other consumer) | Bridge behavior and existing receipts are unchanged |
| Local status, open or exact stop is called | The owner verifies the helper's recorded SHA-256, then runs the helper with non-interactive sudo as the operator; output is bounded and codes are the bridge's classified codes; none of these calls counts as work |
| Helper hash differs from the recorded SHA-256 | The call is refused before exec with a distinct helper-hash-mismatch code |
| Sudo is denied | The call fails with a distinct sudo-denied code, not a generic bridge-unavailable code |
| Helper refuses as installation-changed (idle-stop agent file overwritten by convergence) | The owner surfaces the installation-changed code distinctly; the run is not reported as an unavailable bridge |
| The starting client (Mac process, SSH session or driver) exits or restarts after start | The supervised unit and run continue; nothing is orphaned; the client can later read progress and pull evidence |
| The supervising unit disappears while a lease is held | The lease is stopped by the exact stop of the retained request or by the host stall watchdog, never left charged silently; the unit's start, stop and exit reason are recorded |
| A second run is requested for the same target | Admission refuses; exactly one run per target at a time |
| The run authorization expires, is removed or its digest changes | The runner cancels: exact stop, no new lane; the authorization is never extended |
| The bundle's object identity differs from the authorization's snapshot identity | The runner refuses before creating any snapshot worktree |
| Evidence is requested | The operator pulls it explicitly; the runner publishes, pushes and sends nothing |

### Interfaces

- **Owner kind and version:** the field `owner_kind` in the activation receipt and the enrollment. The VM-resident mode's kind string is `vm-local-v1`; the trailing `v1` is the contract version. Selection uses only this field; absence selects bridge mode; an unknown kind or a mismatched version refuses.
- **Run authorization:** a file named `run-authorization.json`, permissions 0600, issued by the operator from the cycle's checkout, with the fields `schema_version` (1), `cycle_id`, `enrollment_digest`, `snapshot_id` (the exact commit or tree id), `request_id` and `expires_at` (absolute UTC). The VM runner reads it; it holds no other authority and carries no credentials.
- **Source bundle:** a `git bundle` containing the exact commit, delivered together with a plain object-id file naming it; the snapshot worktree is created only after the bundle's verified object id equals `snapshot_id`. The runner makes no network fetch, and the VM holds no GitHub or other credentials.
- **Private run directory:** `/home/<operator>/.local/state/seo-ci-run/<request_id>/` on the VM, owned by the operator; holds state, logs, per-lane evidence and the admission index.
- **Persistent source repository:** `<run-root>/source-repo` (the run root is the parent of the per-request run directories), initialized once and never removed by the runner. Every run fetches its verified bundle into it and adds only its own worktree (removed with its branch at terminal exit), so the repository identity — the value `runner.repository_id` reports for any linked worktree of that repository, `sha256(fsencode(resolve(<run-root>/source-repo/.git)))` — is stable across runs and is what a VM-resident activation binds.
- **Detached start:** `systemd-run --user --unit seo-ci-run-<request_id> <gen>/venv/bin/python -I -m continuous_validation.vm_run run --run-dir <dir>` (or an equivalent supervised detached process owned by the operator account). The `-I` is part of the contract: the parent must run isolated, because the shared-generation check refuses a non-isolated parent. The starting client only starts the run, reads progress and pulls evidence, with `HOME` as the only environment it needs.
- **Terminal marker:** `exit.json` in the run directory is written on every end — completion, refusal before any worktree exists, and cancellation — carrying the outcome, the exact error code and `finished_unix`; the supervising unit waits on it.
- **Generation recipe:** each host builds its own private generation from the same source commit with an absolute interpreter and an absolute uv; requirements come from `dagger_runtime/uv.lock` via `uv export --frozen`. The PyYAML extra requirement is pinned per platform — the recipe carries one `--hash` per target wheel (uv accepts several and matches the local platform): macOS arm64 cp314 `34d5fcd24b8445fadc33f9cf348c1047101756fd760b4dacb5c3e99755703310`, Linux x86_64 cp314 `c458b6d084f9b935061bc36216e8a69a7e293a2f1e68bf956dcd9e6cbcd143f5`, Linux aarch64 cp314 `501a031947e3a9025ed4405a168e6ef5ae3126c59f90ce0cd6f2bfc477be31b7`; a new target platform appends its wheel hash to the same requirement.
- **Local owner calls:** status, open and exact stop through the installed host control helper, with output bounded by the owner and the engine endpoint being the host's local admitted relay socket, connected to directly. The VM-local helper's `open` is one-shot by design: it prints the single ready line and exits cleanly — the lease lives in host state until the exact `stop`, so a non-zero exit or extra output is a classified refusal, and client-side liveness is the pinned relay-socket identity plus the host stall watchdog, never the helper process.
- **Relay socket ownership and access:** the relay socket and its parent directory may be owned by root, the operator, or the named non-login CI account (resolved by name, never "any uid"); the client pins the socket's device/inode identity as before and requires the operator's read+write access on the socket before connecting (the host grants it by ACL per lease). A missing parent, a foreign owner, or a socket without operator access is a classified refusal, never a raw connect error.
- **Evidence pull:** an explicit operator action that copies evidence from the private run directory to the cycle's checkout side. The runner never initiates it.

### Failure and recovery

- **Mismatch of kind or version:** refuse; report the mismatch; no fallback to the bridge.
- **Helper hash mismatch, sudo denied, installation-changed:** distinct codes; no retry that would widen scope. Installation-changed is resolved by the operator-applied infrastructure change outside this slice.
- **Dead supervisor or lost client:** the retained request is stopped by exact stop, or the host stall watchdog stops the lease; uncertainty is retained rather than cleared when terminal proof is absent.
- **Authorization expiry or removal:** cancellation by exact stop; a new run needs a newly issued authorization.
- **Bundle identity mismatch:** refuse before any snapshot; nothing is created on the VM.
- **Bridge mode:** unchanged failure and recovery behavior.

### Validation

- Fake-process tests for the local owner: status, open and exact stop, bounded output, classified codes, and distinct codes for helper hash mismatch, sudo denied and installation-changed.
- A detached-start test that kills the starter and verifies the run continues and progress is readable.
- Authorization expiry, removal and digest-change tests, each asserting exact stop and no new lane.
- Bundle-mismatch tests asserting refusal before any snapshot worktree exists.
- Owner-kind and version selection and refusal tests, including no fallback to the bridge.
- A one-run-per-target admission test.
- The existing bridge-mode tests, unchanged and still passing.
- One qualification run on the real host (`seo-remote-dev`) is separate Deploy/Operate evidence with its own approval; this amendment does not claim it.
