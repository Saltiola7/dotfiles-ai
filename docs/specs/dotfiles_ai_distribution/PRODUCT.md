# dotfiles-ai Product Intent

## Users And Outcomes

Developers should be able to install one public configuration repository and
receive a working DBSCTR, OpenCode, Codex CLI, Herdr, and opt-in Hermes R&D orchestration
environment without adopting the maintainer's personal paths, account
identifiers, or secrets.

Ordinary tasks use native model judgment. The operator controls activation of
specialist skills and DBSCTR; an accepted skill remains available for the
conversation. Activated DBSCTR owns its specialist router, while Caveman Commit
standardizes commit messages in every workflow. The
[shared activation contract](features/global-agent-instructions.md) owns these
cross-client defaults and their private-evidence boundaries.

The maintainer must be able to migrate an existing installation without losing
working configuration or allowing two chezmoi repositories to own the same
target files.

## Core Journeys

1. A developer copies the documented local TOML example, supplies machine-local
   values, initializes the independent chezmoi source, previews, and applies it.
2. A developer bootstraps OpenCode through one supported native installer, then
   updates only the invoked platform through native notification/manual update.
   Chezmoi preserves state routing and configuration without downgrading a newer
   installation. Explicit service restart activates an installed update.
3. A developer installs and updates Codex through one supported platform-local
   native owner while chezmoi preserves the dedicated CLI home, configuration and
   launch guard; desktop state remains untouched.
4. Herdr runs on macOS with optional 1Password integration; absence of
   1Password never blocks Herdr or shell startup.
5. An existing user verifies parity, transfers ownership, and can roll back
   without deleting live configuration.
6. A developer opts into Hermes orchestration and receives continuous independent
   full-history lenses, including one dedicated review-session governance lens.
7. Evidence-ready noncritical workers may reach draft pull requests unattended;
   the operator uses Herdr for critical or uncertain sessions and manually reviews
   every resulting pull request.
8. An opted-in operator receives bounded CLI/JSON evidence about merged
   improvement effects while private runtime state conservatively adjusts worker
   cadence without changing source configuration or granting workers delivery
   authority.
9. An operator enters a client-specific Fedora VM, reattaches to persistent VM
   Herdr panes, and runs auto-approved OpenCode against only declared host paths.
10. Host R&D reviews sanitized evidence from all host and VM histories and hands
   ready implementation to a visible configured-workspace Build session without
   moving databases or credentials across trust boundaries.
11. An opted-in developer reaches each managed VM from authorized tailnet hosts
    with native Herdr remote attach while public configuration remains free of
    peer identity, policy, and enrollment secrets.
12. A developer or teammate keeps coherent automatic Gate Commits on an isolated
    feature branch and submits a draft pull request into the configured `main`
    branch; automation never commits or pushes cycle work directly to `main`.
13. P0/P1 claims enter autonomous Discovery when every material question is
    resolved and produce only an isolated implementation draft for review; P2/P3
    wait for promotion, and uncertain claims wait for the operator.
14. An operator combines completed feature branches on an ephemeral batch branch,
    reviews the exact merge commits, and explicitly publishes the batch for normal
    pull-request review without granting Hermes authority over `main`.
15. An operator can inspect bounded local Herdr pane history for the prior 30 days
    without publishing terminal content or weakening filesystem ownership checks.
16. An operator may select one personal Fedora workspace to remain available for
    rootless services while client-specific containers stay inside their client
    workspaces; project files never need to enter the service container.
17. An authorized remote-workspace user receives the public foundation on
     RHEL 10 x86_64 without adopting maintainer identity, host paths,
     credentials, personal services, or another user's authentication state.
18. A repository owner may explicitly enable guarded PR merging for exact targets.
    On Omarchy and RHEL an operator can choose supervised or automatic
    continuation independently of draft or protected delivery. New managed
    Initiative selections prefer automatic continuation and protected delivery.
    Multiple sessions require explicit initial permission. Missing enrollment
    blocks protected delivery. Teammate integration can stop at a
    temporary feature branch while ultimate-default promotion stays with its
    authorized owner. This grants no new Hermes/worker delivery authority.
19. A developer chooses portable worktree/cache roots once, materializes only
    needed data and retires completed inactive checkouts after verified default
    merge and applicable preservation. Unknown, active or unmerged work remains
    visible and retained; no arbitrary age delay replaces preservation evidence.
20. A developer can disable compatible optional behavior and inspect sanitized
     feature/version-linked regression evidence. External incident reporting is
     opt-in; incompatible data/schema downgrades remain blocked.
21. A developer can explicitly supersede, cancel or retire proven empty work
    through supported tooling without fictitious successful gates or ad hoc
    record edits. Separate exact consent permits verified local preservation,
    narrowly scoped checkout preparation and native hooked removal while retaining
    recoverable Git/private evidence. Local retention does not protect against
    disk loss. This approved exception to journey 19's unmerged retention requires
    the [retirement recovery rollout](features/cycle-retirement-rollout.md), never
    automatic abandonment or implicit deletion.

21. A developer independently enables Cline Desktop or CLI and optionally uses
    Vertex Claude through a dedicated native profile and Hub, reusing the ADC
    renewed by `vertex-reauth` without changing default Cline state or global
    credentials. Disabled installation switches do not uninstall native tools.

22. An operator receives the merged Linux worker generation on Omarchy and
    RHEL as one paired rollout. Both hosts receive the same reviewed revision
    through their managed update owners, local edits, sessions, worktrees and
    evidence are preserved, and installed and active behavior are verified
    separately. The rollout does not restart the system or the running OpenCode
    service; configuration that loads at service start is reported installed
    but inactive until the next legitimate start, and rollback retains the
    previous coherent generation.

## Visual Evidence

### Successful-completion extension

A developer completes Discovery-defined work across multiple PRs and approved
amendments through automatic evidence-backed reconciliation. Successful completion
is independent of optional checkout cleanup; administrative retirement cannot
substitute for success. Source, installed capability and the nominated recovery
are qualified separately by the
[completion rollout](features/workflow-completion-rollout.md).

| Boundary | Outcome |
|---|---|
| Discovery → lifecycle | Effective ready/done requirements and acceptance authority |
| Verified PRs and evidence → lifecycle | Automatic consistency recovery without new external-action consent |
| Completed cycle → cleanup owner | Checkout retained until independent preservation/removal authority permits cleanup |

**Text Equivalent:** The developer's approved requirements determine completion.
Verified evidence reconciles routine bookkeeping; independent cleanup authority
controls deletion. Owner: product maintainer; update this extension when successful
completion or cleanup boundaries change. This table supplements the existing
journey diagram without introducing another state machine.

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: product journey boundary flowchart | Where does the operator cross from portable setup into isolated automation and governed delivery? | Core Journeys and context README architecture | Product owner; journey or trust-boundary changes |
| Interaction | not_applicable: detailed approval ordering is canonical in the context README sequence | - | Context README Visual Evidence | Distribution owner |
| State | not_applicable: product outcomes do not define a separate state machine | - | Core Journeys | Product owner |
| Data/trust | required: product journey boundary flowchart | Which outcomes must preserve local identity and secrets? | Constraints And Trust | Product owner; privacy outcome changes |
| Schema | not_applicable: Product Intent owns outcomes rather than configuration schema | - | Context README contracts | Distribution owner |
| Dependency/deployment | not_applicable: deployment topology is canonical in the context README | - | Context README Visual Evidence | Distribution owner |
| Quantitative | not_applicable: success is verified by invariants and runtime checks, not a comparative dataset | - | Success Evidence | Product owner |

V3.35 corrects the orchestration name without changing a product journey or trust
boundary. The expanded peer-runtime journey below preserves that rationale.

```mermaid
flowchart LR
    accTitle: dotfiles-ai product journey boundaries
    accDescr: A developer configures portable public defaults with private local values, applies independent OpenCode and Codex CLI runtimes, keeps Codex desktop state separate, and opts into isolated automation. Managed Linux Initiative preferences select continuation and delivery separately. Guarded merge needs exact target enrollment. Secrets remain local.
    P[Public repository] -->|Add private local values| C[Machine-local configuration]
    C -->|Preview and apply| W[Managed host and workspaces]
    W -->|Explicit invocation| O[OpenCode]
    W -->|Managed wrapper| X[Codex CLI dedicated home]
    D[Codex desktop default state] -. separate and unmanaged .-> X
    W -->|Optional Vertex launchers| T[Cline dedicated profile and Hub]
    W -->|Optional opt-in| A[Isolated automation profiles]
    W -->|Optional personal service role| S[Rootless personal services]
    C -->|Standalone RHEL 10 x86_64 role| V[Remote user-owned workspace]
    A -->|Ready P0 or P1 work| I[Isolated implementation cycle]
    A -->|Uncertain work| U[Operator approval]
    U -->|Explicit proceed| I
    U -->|Exact non-success closure approval| T[Administrative retirement; checkout retained]
    T -->|Separate preservation and removal approval| L[Verified local archive and native hooked removal]
    I -->|Draft pull request| R[PR review and merge]
    O -->|Approved Initiative and native launch permission| I
    C -->|Exact repository opt-in| G[Guarded PR merge policy]
    I -->|Qualified PR evidence only| G
    G -->|Configured target and permissions| R
    C -.->|Never publish| N[Secrets and machine identity]
```

**Text Equivalent:** Public defaults become usable only after private local
values are supplied. Applying them creates managed host and workspace
environments with explicitly invoked OpenCode and a managed Codex CLI wrapper;
Codex desktop state remains separate. The standalone RHEL 10 remote-user
successor is a separate opt-in role, with implementation/qualification pending.
Optional Cline launchers use a dedicated
native profile and Hub with process-local Vertex ADC; default Cline state stays
separate. Automation remains optional and isolated. Evidence-ready
P0/P1 Discovery may proceed automatically when evidence resolves every material
question, while uncertain work waits for the operator. Managed Omarchy and RHEL
Initiatives prefer automatic continuation and guarded merge. Operators can
choose supervision or stop at a draft independently. Multiple sessions need
initial native permission. Only exact-repository local policy can enable
guarded merging against configured targets without extending worker authority.
One personal workspace may separately host rootless services without
mounting project files into those containers. Secrets and machine identity never
enter the public repository.
Explicit non-success retirement retains the checkout; separately approved local
archival and native hooked removal preserve recovery evidence without claiming
successful delivery. The product owner updates this view when a core journey, privacy boundary, or
approval outcome changes.

## Constraints And Trust

- Journeys 18–20 use the workflow-convergence contracts and apply only after their
  source/activation gates. They do not authorize direct protected-branch pushes,
  silent CI waivers, deleting unpreserved data, moving active checkouts or external
  reporting without configured consent. Private adopter policy never enters Git.

- Journey 22 installs and verifies one merged Linux worker generation. It does
  not restart the system or the running OpenCode service, enable Auto or
  protected delivery, create a credential or merge right, or replace local
  edits, sessions, worktrees and evidence. Configuration that loads at service
  start is reported installed but inactive until the next legitimate start.
  L1–L4 run on Omarchy first; L5–L8 wait for restored RHEL IAP SSH
  authentication. The prerequisite `linux-rollout-source` slice delivers
  explicit project selection, scoped RHEL updater support and the preview-safe
  Omarchy state-database guard before rollout L2–L8; D8 keeps those source
  changes outside the rollout cycle.

- Journeys 2/3 describe the approved successor policy in
  [native platform updates](features/native-platform-updates.md). Live ownership
  remains with the deployed updater until transition qualification passes;
  historical fleet evidence and registered-cycle authority remain preserved.

- Public Git history contains no credentials or machine-local identifiers.
- Tailnet policy, tags, peer names, and enrollment credentials remain external
  private state; shared Tailscale defaults are disabled.
- The real local TOML remains outside the Git checkout.
- macOS is the initial supported platform.
- Fedora Linux is supported only inside managed Lima client VMs; it is not a
  general standalone-host commitment.
- RHEL 10 x86_64 is the approved successor standalone remote-workspace Linux
  profile. It does not inherit Lima, VZ, Apple Silicon, launchd, or host-mount
  assumptions. RRW-002 implementation and qualification remain pending; prior
  CentOS evidence does not prove RHEL readiness. This remote profile uses IAP-only
  access and local-only Atuin history; optional host/Lima tailnet and sync
  journeys retain their existing owners and behavior.
- Existing personal configuration remains authoritative until live cutover
  validation passes.
- The writable source path is machine-local and never a public default or
  general navigation allowlist.
- Hermes owns scheduling, Kanban, and delegation; Herdr owns optional terminal
  presentation; explicitly selected OpenCode or Codex owns implementation; the
  DBSCTR ledger owns lifecycle coordination and approval state.
- Each lens has independent monthly-to-immediate cadence and one active review
  attempt; repeated systemic failures halt dispatch and require manual reset.
- Private session, project, and repository provenance never appears in public
  findings, branches, documentation, or pull requests.

## Success Evidence

- Cline installation flags are independent and default off; scoped reapply
  preserves native installations. Optional Vertex launchers select the configured
  Claude model and isolated ADC without credential copies, default-profile
  mutation, automatic login, or paid readiness probes.

- Isolated rendering passes with and without optional 1Password values.
- OpenCode resolves the expected agents, commands, skills, and DBSCTR tools.
- Codex resolves the dedicated CLI home, managed wrapper, shared skills, and
  captured adapter contracts without changing desktop state.
- Native updates preserve local state and report installed/running versions and
  failures honestly. An unavailable unrelated platform does not block local update;
  bootstrap without a healthy executable remains fail-closed. Reapply neither
  downgrades a newer native release nor creates competing executable ownership.
- Herdr configuration and LaunchAgent plists parse and run without embedded
  credentials.
- Personal and `dotfiles-ai` chezmoi managed-target sets do not overlap after
  cutover.
- Enabled and disabled Hermes profiles, backlog mirrors, Herdr attachment, and
  review jobs are repeatable; materially uncertain Discovery pauses for input.
- Concurrent workers claim distinct opportunities durably, recover exact
  sessions without duplicate work, and cannot merge their draft pull requests.
- Every claim carries P0-P3 priority and candidate kind; feature claims carry a
  measurement plan. Worker/opportunity-bound readiness backed by that worker's
  successful lens manifest may advance P0/P1 to a review-only draft, while P2/P3,
  unsupported evidence, and materially uncertain work remain visible.
- Confirmed P2/P3 promotion atomically enters Discovery; batch previews and
  integration retain exact source SHAs while batch publication remains an
  explicit operator action and `main` remains pull-request protected.
- Herdr scrollback is bounded to 10 MB and private daily snapshots older than 30
  days are pruned without following symlinks or changing source history.
- A cycle started from `main` creates an isolated feature branch, while a cycle
  started in a dedicated clean teammate worktree may retain that feature branch;
  both publish only a draft pull request into configured `main`.
- Monthly cadence decisions are reproducible from sanitized evidence, preserve
  the human Discovery and delivery boundaries, and fail closed on malformed
  authoritative state.
- Client mounts, protected submodules, VM identity, restored auto-approved
  sessions, bounded federated evidence, and guest configuration revisions are
  verified on the real Lima runtime before sandbox deployment passes.
- Disabled Tailscale rendering, secret-safe one-off enrollment, direct SSH, and
  cross-host Herdr reattachment are verified before tailnet deployment passes.
- Disposable UBI 10 x86_64 installation, empty second apply, checksum validation,
  secret-free rendering, local-only history and rollback must pass before the
  RHEL successor rollout. UBI userland proof does not replace live RHEL, OS Login,
  SELinux, rootless Podman, IAP or independently owned authentication evidence.
- The paired Linux worker rollout verifies installed bytes and active behavior
  separately on Omarchy and RHEL without restarting the system or the running
  OpenCode service. It preserves local edits, sessions, worktrees and evidence,
  keeps Auto and protected delivery disabled, uses draft delivery and real
  operator work for acceptance, and retains preimages for managed rollback.
  The ready `linux-rollout-source` slice supplies explicit project selection,
  scoped RHEL updater support and the preview-safe Omarchy state-database guard
  before rollout L2–L8; L1–L4 run on Omarchy and L5–L8 are gated on restored
  RHEL IAP SSH authentication.

## Optional coordinated delivery journey

An opted-in developer keeps concurrent coding sessions and separate PRs, while a
[shared integration coordinator](features/integration-coordinator-rollout.md)
qualifies one final candidate per repository and preserves individual phase
commits through ordinary merge-commit delivery. New cycles inherit exact repository/task policy;
existing PRs require explicit adoption. Qualified hosted delivery remains available
when the computer is asleep; repairs and local evidence reconciliation wait for
the original task. Shared users retain disabled defaults and their selected
delivery modes. After PR #524 (`1ffc0a81`) the protected target keeps the
single required `test (3.14)` app `15368` check, ordinary `[base, head]` merge
and tested-tree/race-proof accounting; current security, audit and dependency
checks remain unchanged.
