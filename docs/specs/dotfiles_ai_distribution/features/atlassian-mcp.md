# Opt-in Atlassian MCP v2 for OpenCode

[Distribution profile](../PROFILE.md) · [Product Intent](../PRODUCT.md) ·
[OpenCode profile](../../opencode_control_plane/PROFILE.md) ·
[Initiative and gate ledger](../../../initiatives/atlassian-mcp-v2/README.md)

## Registration contract

Developers who use Atlassian across projects should select one endpoint per
user. A project override can outlive that selection. Publishing a new default,
authenticating a user and proving what a particular project resolves are three
different outcomes.

The existing private configuration accepts one boolean `enabled` under
`[data.dotfiles_ai.atlassian_mcp]`. Missing means false. The RHEL install
choice is `--feature atlassian-mcp`, available in the existing feature
interview. Fresh installs default off. Existing answers remain authoritative;
document how an existing user changes the boolean. No dependency on personal
AI, PM Kernel, tracker enrollment or a local adapter.

Use OpenCode's native `mcp.servers.atlassian` with exactly `type: remote`,
`disabled: false` and `url` formed from HTTPS, host `mcp.atlassian.com` and
path `/v2/mcp`, without query, fragment or trailing slash. Use native OAuth
and the standard tool catalog. No flat-catalog switch, custom gateway,
headers, token settings or client identity in the managed entry. The vendor's
*How to upgrade from Atlassian MCP v1 to Atlassian MCP v2*, Other clients,
is the migration reference. Recheck endpoint and OAuth support at upgrades.

## Behavior and ownership

| Given | When | Then |
|---|---|---|
| Absent or false opt-in | Render or apply | Add nothing for Atlassian. Preserve private entries, including an existing matching registration. See withdrawal below. |
| Non-boolean flag or malformed section | Render | Reject before replacing the target. A string spelling of false must never opt in. |
| Enabled, name free | Apply | Add exactly the managed entry. A second apply produces no change. |
| Enabled, exact plain OAuth entry | Apply | Adopt v2 or replace only the recognized v1 endpoint and normalize to the native shape. |
| Enabled, conflicting or ambiguous declaration | Apply | Explain the collision without echoing values. Refuse the write and retain the original bytes. |
| A project supplies an older override | Inspect a fresh client in that directory | Treat the effective endpoint as unverified until observed. Distribution never edits a project or walks worktrees. |

Plain means the exact remote type and URL, optionally enabled by the native
`disabled: false` or the single legacy `enabled: true` spelling. Accept only
the canonical v2 URL or the same origin with `/v1/mcp` or `/v1/mcp/authv2`
(one optional trailing slash on v1). Compare the entire original declaration
before any lossy normalization. Disabled entries, both flags, aliases pointing
at the same recognized endpoint, headers (even empty), OAuth overrides,
timeouts, other options, alternate hosts, extra URL components and local
transports are not eligible. Hold an ambiguous opt-in; never repurpose a
different name. Preserve existing rejection of mixed server maps. Keep the
normal legacy-to-native conversion for valid inputs.

Compare opt-in with the same render without the feature. Preserve server
timeouts, private entries and their options, permission order, browser
defaults, providers, plugins, references and other client configuration.
Registration confers no new tool permission or approval for Jira or Confluence
operations. Neither installer nor apply starts login, calls Atlassian, writes
OAuth state or restarts a service.

## Rollout and recovery

1. Verify the exact reviewed draft head. Use the existing user's private
   answers, installed source identity and current target as the baseline.
   Keep private preimages with their original modes, outside Git. Preview
   enabled and disabled projections from that head in isolated destinations
   without scripts. Check the true/false difference and the live target
   separately. Never print the full user config or diff.
2. Enable only this user's private boolean and project only the validated
   `atlassian` addition or eligible replacement. If the normal render includes
   unrelated changes, transfer just the attested entry into the existing
   native server map. Verify unchanged inputs immediately before writing,
   preserve permissions and other fields, and verify the two resulting
   settings. Keep the installed source on its normal update track. Stop on
   conflicts, an unsafe partial apply, unisolatable drift or a required
   service restart. Restore only this attempt's edits on failure if the
   preconditions still match; otherwise hold for the owner.
3. In a fresh directory without project configuration, verify the actual
   client/service selection. The operator uses `opencode mcp auth atlassian`
   on a supporting client, followed by `opencode mcp list` and read-only
   catalog inspection. Verify the intended service and directory, not just
   another standalone process. Treat v2 as a new OAuth resource. If rejected,
   let the operator review the named registration and reauthenticate; never
   clear shared caches or copy credentials. Pending or failed sign-in blocks
   consumer publication. Do not invoke business tools to test connectivity.
4. Validate again from a clean consumer candidate with its override removed.
   Require exactly one effective v2 server, authenticated connection and
   nonempty tool discovery attributable to that server. A public catalog,
   rendered file, successful login elsewhere or an old session alone is
   insufficient. Record only revision, client version and bounded outcomes
   privately. No account, site, OAuth flow, tool payload or ticket data goes
   in evidence. Verify convergence on the next normal update after integration.

**Withdrawal:** False stops managing the entry; it cannot distinguish a
previous render from a user's identical entry. For removal, first switch off,
then explicitly compare the current entry with the verified installed
generation and remove just that entry if it was added. For an adopted entry,
restore the recorded prior setting only by owner choice; an old endpoint is
not a working fallback. Preserve concurrent changes, hold on mismatches,
verify a fresh resolution and repeat the disabled apply. OAuth logout is
separate and user-owned. Never restore the whole file over newer changes.

## Qualification

Use `uv run --frozen --python 3.14 --group test pytest` with focused new
cases beside `tests/test_prefect_mcp_clients.py`, plus
`tests/test_rhel_target.py`, `tests/test_opencode_control_plane.py` and
`tests/test_opencode_v2_control_plane.py`. Exercise fresh installer choices,
existing answers, Linux and macOS renders, both server map shapes, each
accepted endpoint, rejected private canaries, repeat apply, withdrawal,
concurrent edits and isolated projection amid unrelated provider drift.
Check affected Python with the frozen root `ty` (0.0.95), preserving existing
scope and diagnostics policy. Keep the existing hosted CI and public-tree
checks. No changes to runtime pins or suppression policy.

Use a disposable native V2 fixture with invented inputs, network isolation
and the existing MCP test harness. Prove actual resolution in neutral,
overridden and cleaned project directories, no duplicate selection and
unaffected disabled browser tools. Record unsupported native checks as
gaps, not passes. Live proof belongs to the operator handoff.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | required: ownership flow below |
| Interaction, state and dependency/deployment | required: behavior table and ordered rollout above |
| Schema | not_applicable: the existing settings map gains one boolean |
| Quantitative | not_applicable: acceptance uses observable states, not measured trends |

| Source | Direction and destination | Limit |
|---|---|---|
| Private user opt-in and distribution defaults | Render into user OpenCode settings | Only the fixed remote declaration |
| User and native OpenCode | Authenticate with Atlassian | Client-managed OAuth state stays private |
| Consumer checkout and user settings | Resolve in a fresh OpenCode context | Observe selected server and catalog; no tracker operations |

**Text Equivalent:** The distribution writes configuration only for an
opted-in user. OpenCode handles OAuth directly. A repository can override
selection, so authenticated discovery must succeed in the actual cleaned
checkout before its draft. Conflict, drift or missing evidence stops that
transition. The distribution owner updates these tables and rollout steps
here whenever configuration, ownership, authentication or ordering changes.
