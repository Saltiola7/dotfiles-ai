# One Atlassian MCP registration per OpenCode user

Atlassian's v1 transition is scheduled for 1 March 2027. A repository can
still select the old endpoint even after a user upgrades their client. Move
endpoint selection to the user's dotfiles and verify the replacement before
retiring a project override.

[Decision inventory](MANIFEST.json) · [Registration and recovery contract](../../specs/dotfiles_ai_distribution/features/atlassian-mcp.md) · [Source plan](SOURCE.plan.json)

## Approved ownership

| Home | Decision |
|---|---|
| `opencode_control_plane` in `Saltiola7/dotfiles-ai` | Supplies the existing native V2 configuration, preservation and runtime verification contract. No separate template writer. |
| `dotfiles_ai_distribution` in the same repository | Owns the optional registration, installer, update instructions and targeted local rollout. Reuse the [profile](../../specs/dotfiles_ai_distribution/PROFILE.md), [Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md) and [client profile](../../specs/opencode_control_plane/PROFILE.md). |
| Remote Development in the consuming repository | Owns the project override, teammate guidance, clean checkout proof and second draft. Its repository identity, bindings, plan and publication evidence belong exclusively in its private Discovery record. |

The [ticket reconciliation initiative](../engineering-ticket-reconciliation/README.md)
owns unattended tracker work. Interactive MCP availability neither selects its
adapter nor enrolls a project. Keep ACLI, ticket approvals and project/board
bindings independent. No changes to Codex, other clients, provider routing,
agent permissions or the shared service.

## Build and operator handoff

Zero of two draft deliveries at Discovery. Publish each as a draft for review;
do not merge, enable auto-merge or mark a draft as landed. The local action
between the drafts requires the verified source candidate, not its merge.

| Order and owner | Start when | Output and acceptance |
|---|---|---|
| 1. Distribution Build primary, `managed-registration` / `ATLMCP-001` | Committed Discovery, passing publication checks, fresh receipt, successful preflight and exact launch approval | Reproduce missing registration, qualify the [acceptance matrix](../../specs/dotfiles_ai_distribution/features/atlassian-mcp.md#qualification), review the exact change and publish one `draft_pr` to `main`. Record the actual head, checks and any CI still pending. |
| 2. This user's setup, distribution owner with the operator | Reviewed draft head and passing affected checks; one writer holds the private answers and OpenCode target | Follow the [scoped rollout](../../specs/dotfiles_ai_distribution/features/atlassian-mcp.md#rollout-and-recovery). Verify a fresh neutral directory resolves one v2 registration. The operator completes native OAuth. Record only sanitized success/failure and revision evidence privately. |
| 3. Consumer Build primary in its own checkout | Verified public candidate, scoped setup and operator sign-in; fresh private Discovery promotion and launch approval | Drop only the project override. Prove effective authenticated v2 tool discovery in the clean removal candidate before publishing its draft. Existing branches converge on normal refresh. |

**Text Equivalent:** The source draft establishes a candidate, the user's
installation establishes availability, and only the consumer can prove its
effective configuration. A failed handoff holds the next step. The distribution
owner maintains this table with the contract when ordering or ownership changes.

One writer owns `.chezmoidata.toml`, `config.example.toml`,
`config.remote-user.example.toml`, `install/rhel.py`, the OpenCode template
and modifier, related `tests/`, `README.md`, `docs/RHEL_INSTALL.md`,
`docs/UPDATES.md` and distribution documentation. The installer, merge and
tests share one toggle and output. An independent reviewer can inspect the
frozen diff and proof while the primary checks publication. The consumer can
review its existing override and tests now; no concurrent writes to live
settings. Each primary owns its QA, changelog at completion, publication and
CI follow-up. Return the tested revision, inputs, tool versions, results and
omissions. A change to the approved behavior or need for broader activation
returns to Discovery.

## Gate ledger and validation

Elevated risk: optional external integration and migration of user settings.
Use Python, Security and Cloud from Distribution plus the ML/AI client checks.
For the source draft, Domain, Behavior, Spec, Contract, Test-driven
Implementation, Refactor, Review/Integrate and Maintain/Retire are required,
pending. Release, Deploy and Operate are not applicable to **source publication**
for the reasons in the plan. No exceptions. Local deployment, live operation
and reversal checks remain mandatory for the operator handoff; publication
cannot satisfy them. No package release or additional deployment PR.

Stage only the intended Discovery documents, including new files. Run
`git diff --cached --check`, the [early publication checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md)
with the additional selected checks from `.github/workflows/test.yml`, and
`dbsctrctl initiative-check --manifest docs/initiatives/atlassian-mcp-v2/MANIFEST.json --json`.
Use the committed clean closure for `initiative-receipt` and preflight. Carry
the documents into the implementation PR, not a preliminary docs PR.
Use frozen Python 3.14, the project's `test` group, installed chezmoi and
the native V2 harness. No new suppression, baseline or dependency.

## Visual Evidence

Boundary, interaction, state, data/trust and dependency/deployment: required,
the handoff table and the [contract transitions](../../specs/dotfiles_ai_distribution/features/atlassian-mcp.md#visual-evidence)
are canonical. Schema: not applicable, a single optional boolean uses the
existing configuration. Quantitative: not applicable, no comparison or trend.
