# Which Linux service can the local relay read?

`managed-relay-host` · INT-082 · OpenCode Control Plane · critical risk.
An incorrect host label can attach a worker to the wrong service. The
[relay contract](../../specs/dbsctr_v3_lifecycle/features/session-relay.md)
still owns service identity, explicit project selection, consent and gaps.
This specification covers only the local choice of `omarchy` or `rhel`.

## Role and platform

Read the invoking user's current managed `~/.config/dotfiles-ai/chezmoi.toml`
locally. Use `data.dotfiles_ai` and the existing boolean `enabled` fields
for `linux_workstation`, `remote_user_environment` and `headless_server`.
An omitted flag defaults to false. Require exactly one positive workstation
or remote role and a disabled headless role. Reject malformed tables,
duplicate keys, wrong types, unsafe ownership, links, non-regular or
non-private files and changes during the read. Do not follow a request,
environment override or repository to a different role file.

| Verified Linux configuration | OS release `ID` | Machine family | Relay host |
| --- | --- | --- | --- |
| Workstation only | `omarchy` | x86-64 or ARM64 | `omarchy` |
| Workstation only | `archarm` or `arch` | ARM64 | `omarchy` |
| Remote user only | `rhel`, major version 10 | x86-64 | `rhel` |
| Any other combination or unavailable input | Any | Any | Unavailable |

**Text Equivalent.** The workstation rows follow the
[desktop selector](../../specs/dotfiles_ai_distribution/features/opencode-managed-upgrades.md).
Recognize native `aarch64` and `x86_64` and their `arm64` and `amd64`
spellings. Never promote `ID_LIKE`, an OS name alone, a service name,
an old successful lookup or an installed policy to a managed role.

## Reader and search contract

| Given | When | Required observation |
| --- | --- | --- |
| A matching current role | A local reader opens | Resolve through one shared decision before credential lookup. Pass the canonical host to `Native`. Preserve the writer and optional recipe binding, loopback qualification and existing service owner. |
| A local or unrestricted query | Search builds its reader map | Use that same decision. The key and reader host must agree. Discard a stale or conflicting selection. Report the other requested host as a gap. |
| A query narrowed to the other host | Local search runs | Skip local connection and credential lookup. Report the missing requested reader. |
| Missing, unsupported, contradictory or changed evidence | A direct read or search runs | Fail the direct selection with `relay_host_unavailable`. Search retains its explicit unavailable coverage. No fallback to a default project or a second host. |
| Explicit readers supplied by a caller | Search runs | Preserve the existing read-only interface, query, cursor, limits and assignment checks. No local discovery. |

**Text Equivalent.** Resolve the current role for each operation. Never cache
a previous approval. Only the existing service reader can read its own
credential. Only the canonical label crosses this boundary. Keep private
values, raw errors and role contents out of output. Do not create sessions,
send messages, write journals, change permissions or enroll a service.

## Implementation and verification

The [OpenCode profile](../../specs/opencode_control_plane/PROFILE.md)
applies with the Linux platforms above, Python 3.14 and the existing security
controls. No model, prompt, provider or inference behavior changes. One
supervised implementation writer owns `relay_cli.py` and, only if needed,
`relay_native.py` under `private_dot_config/dotfiles-ai/integration_coordinator/`,
`tests/test_relay_view.py` and `tests/test_session_relay.py`. The primary
owns the shared Discovery import and
`docs/specs/opencode_control_plane/changelog.d/MANAGED-RELAY-HOST-001.md`.

Start with failing isolated reader and search cases for managed `archarm`
on `aarch64` and unconfigured hosts. Cover each row, RHEL release checks,
invalid inputs, role changes between reads, changed identity, mismatched
queries, injected readers and missing service. Assert the host on the actual
reader and the coverage reported to the user. Count service and credential
lookups, retained assignment checks and zero writes. Supply fixture roles
explicitly. Never consult a developer's home or running service in tests.

Use the root `pyproject.toml`, `uv.lock` and frozen test group. Run the two
test modules plus `tests/test_launch_decision.py`, `tests/test_swarm_home.py`,
`tests/test_handoff_relay.py` and affected desktop selector cases from
`tests/test_remote_opencode_service.py`. Compile and run the pinned `ty`
checker on changed Python. Record omissions and the exact affected set.
Apply the [plan](MANAGED-RELAY-HOST.plan.json) and
[shared handoff](README.md#d8-source-handoff-and-paired-review). Retain
independent review, draft PR, protected checks, tested tree and verified
merge evidence. Revert the affected reader and tests together through
reviewed source if necessary. An unsupported installed reader remains a gap.

## Visual Evidence

| Concern | Decision |
| --- | --- |
| Boundary | required: role and platform table |
| Interaction | required: reader and search table |
| State | required: changed and missing evidence rows |
| Data/trust | required: local input, canonical label and service handoff above |
| Schema | not_applicable: existing TOML and relay formats stay unchanged |
| Dependency/deployment | required: [Linux delivery order](README.md#linux-delivery-order) |
| Quantitative | not_applicable: no performance or capacity claim |
