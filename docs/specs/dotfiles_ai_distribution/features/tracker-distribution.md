# Install the engineering ticket package on an opted-in Linux host

`tracker-distribution` · `TICKET-DISTRIBUTION-001` · Method Revision 3.30 ·
Elevated risk · Python, Shell, Security and Cloud/Platform

For the [Initiative](../../../initiatives/engineering-ticket-reconciliation/README.md),
finish the installation half of **Keep an enrolled backlog current**. A developer
can preview what will be installed, add Jira tooling independently of the source
forge, check it offline and turn it off without losing pending work. Follow
[Product Intent](../PRODUCT.md) journeys 1, 5, 17 and 20 and the
[Distribution profile](../PROFILE.md). This is a source change, not a rollout.

## Which files does an apply own?

Only Linux workstations (arm64 or amd64) and the RHEL remote-user profile
(amd64) qualify. Require one role, exclude headless, and leave other profiles,
including macOS, out of this projection. In machine-local chezmoi TOML:

```toml
[data.dotfiles_ai.engineering_ticket_upkeep]
enabled = false
install_acli = false
```

Both switches default to false. Reject non-Booleans. On eligible hosts manage
one private `~/.config/dotfiles-ai/engineering-ticket-upkeep.json` with
`schema_version` 1 and the two effective switches. It contains no consumer,
account, credential, destination, executable override or write grant.

| Given | When applied | Then |
|---|---|---|
| An excluded profile | Either switch is set | No tracker targets, probe or download. Existing role validation still applies. |
| An eligible host | `enabled` is omitted or false | Both effective switches false, even with a stale installer preference. Manage only the setting. Retain earlier files. |
| An eligible host | Only `enabled` is true | Install the Python modules of `engineering_ticket_upkeep` and their dependent `integration_coordinator/discovery_link_receipt.py`. No ACLI requirement. |
| Both true | A verified binary is present | Recheck locally; no network, overwrite or execution. |
| Both true | The pinned generation is missing | Install and verify that generation only. Report failure if unavailable. |
| Previously enabled | Disable ACLI alone, then disable upkeep | Stop selecting ACLI, then the package. Refresh the setting each time. Retain binaries, code, receipts, unresolved intents and journals. |

**Text Equivalent:** The machine owns the two choices. Distribution projects
them into a private setting on eligible Linux hosts. The package and optional
link reader move together. Only both choices select the installer. Turning
them off withdraws selection without deleting data. Source: the TOML and
projection rules above. Distribution updates this table on role or key changes.

The existing Linux allowlist omits the package while admitting its optional
receipt consumer. Other systems can pick up the package through broad defaults.
Gate both consistently, preserving the other coordinator modules and the
independent continuous validation selection. Admit only package Python source,
never caches or local data. Import the installed coordinator, preview, guarded
writer and link receipt in an isolated interpreter. Installation runs none
of them. Existing default-disabled lifecycle APIs remain unchanged.

## What proves local availability?

The package's `host.py` reads the current private setting from the user's
fixed configuration location, not the checkout. Provide a typed `read_host()`
for subsequent consumers and `python3 -IB ~/.config/dotfiles-ai/engineering_ticket_upkeep/host.py --check`
for offline inspection after installation. Re-read on each call. Reject missing,
malformed, inconsistent, unsupported, unsafe or ambiguous settings. Distinguish
disabled from unavailable. A selected ACLI must be the owned executable with
the expected hash for this platform; expose its path to the caller only after
verification. ACLI absence cannot disable unrelated providers. Print bounded
JSON with effective `enabled`, ACLI disposition (`not_selected`, `verified` or
`unavailable`) and `writes_enabled: false`. Exit nonzero for invalid settings
or unavailable selected tooling. Do not print paths, input or child diagnostics.

Neither the flag nor a successful check enrolls a consumer. The
[Lifecycle contract](../../dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md)
still requires a committed declaration and root reference, approved mapping,
verified origin, destination, grants and qualified adapter. No new callback,
provider request, login, skill, PM Kernel, board, fallback, CI or scheduler
integration. The Jira pilot must verify CLI execution, workflow, structured
output and lossless readback before activation.

## How does managed ACLI arrive and roll back?

Use the [vendor Linux distribution](https://developer.atlassian.com/cloud/acli/guides/install-linux/).
For `1.3.42-stable`, the 2026-12-02 `linux/deb/dists/stable/InRelease` verified
against Atlassian's published key `A99C71D268433EDC13CC885FFA73568DB7ADDBBB`.
Its SHA-256 entries bind both `Packages.gz` indexes, which identify the
architecture-specific packages. Discovery verified the package hashes and
derived the executable hashes from their `./usr/bin/acli` members without
running the binaries. Commit these pins with the installer. Do not resolve
`latest`, obtain trust from the download, run package scripts or require root.

| Stage | Owner and input | Required result |
|---|---|---|
| Render and apply | chezmoi checks the same role and opt-ins for settings, targets and Linux Bash hook | No apply-time network without both choices. Recheck actual OS, architecture and current settings before installation. |
| Select | User-local installer, Python 3.12+ standard library and Linux tools | Only `~/.local/share/dotfiles-ai/acli/<version>-linux-<arch>/acli`. Never replace, probe or shadow a native `acli` on PATH. |
| Fetch | Fixed HTTPS origin `acli.atlassian.com`, versioned `linux/deb/pool/stable/a/ac/acli_<version>_linux_<arch>.deb` | Bound size and time, refuse redirects, verify package SHA-256 before reading the member and binary SHA-256 before making it executable. |
| Publish | Private staging on the destination filesystem | Refuse unsafe ancestors, links and conflicting targets. Publish atomically without replacement. No partial executable on failure; clean owned staging on ordinary failure. Recheck the winner on races. |
| Upgrade or restore | Maintainer reviews vendor support, signing key, version, architecture, hashes and tests together | Choose one pin per architecture. Reapply the reviewed revision and check offline. Retain the last working generation. Fail closed on drift or outage; no implicit fallback. |

**Text Equivalent:** Only a selected Linux hook can fetch a pinned package.
Verified bytes reach a private generation without executing the download.
The offline reader checks the selected generation independently. An
interruption can leave unreachable staging; reuse only an exact verified
target. The Distribution maintainer owns this sequence and updates it when
the vendor, storage, verification or update path changes.

Before a role change or source rollback, disable both switches, apply on the
old profile and verify the disabled setting. Review any conflicting files
individually. Remove retained generations or code only after a separate owner
review. Keep credentials and pending journals with their owners. Follow
[manual updates](../../../UPDATES.md) for vendor notices, monthly review and
the six-month support window; reassess before June 2027 or earlier on a
security or deprecation notice. A successor CLI needs new qualification.

## Build handoff and acceptance

One Distribution writer owns selection, installer and tests because they share
the same flags, path and hash contract. Start red on the missing enabled
package and wrongly included receipt module. Writable scope:

- `.chezmoidata.toml`, `.chezmoiignore`, the Omarchy, Try Omarchy and remote-user
  example TOMLs, `.chezmoitemplates/engineering-ticket-upkeep.tmpl`,
  `private_dot_config/dotfiles-ai/private_engineering-ticket-upkeep.json.tmpl`;
- `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/host.py`,
  `run_after_install-tracker-acli.sh.tmpl`, `tests/test_tracker_distribution.py`;
- root `README.md`, `docs/UPDATES.md`, Distribution `CHANGELOG.md`.

Exercise actual chezmoi managed sets, scoped preview, isolated apply, import,
reapply, empty file diff and disable. Test malformed flags and settings, stale
retained code, unsupported roles, unavailable tools, corrupt bytes, unsafe
paths, simultaneous installers, interruption, upgrade and rollback with
synthetic downloads and disposable homes. Check that unrelated binaries and
private evidence survive. Fixtures never contact a tracker or install on a host.

Use the frozen root `pyproject.toml` and `uv.lock`, Python 3.14 test group,
changed Python compilation, scoped `ty check`, rendered `bash -n`,
[early publication checks](../../dbsctr_v3_lifecycle/features/early-delivery-checks.md)
and `pytest` for the new suite, affected portable, workstation, remote, RHEL,
maintenance and engineering-ticket contracts. Reconcile native CI. The
[plan](../../../initiatives/engineering-ticket-reconciliation/TRACKER-DISTRIBUTION.plan.json)
requires the six kernel gates, Review/Integrate and Maintain/Retire. Results
start pending, no exceptions. No separate Release, Deploy or Operate.
Prefer qualified ready publication; the operator allows a draft for this
slice if unavailable. Require exact launch approval, ordinary protected
delivery to `main` and verified merge. Ready delivery qualification proceeds
separately. Provider pilots wait on the Initiative dependencies.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary, schema and state | required: host selection table, two Boolean inputs and one versioned local setting |
| Interaction, data/trust and dependency/deployment | required: installer sequence and owner table above |
| Quantitative | not_applicable: no comparative performance or cost claim |
