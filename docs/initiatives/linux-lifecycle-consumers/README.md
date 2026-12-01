# Admit DBSCTR cycles on managed Linux consumers

Lifecycle registration runs evidence in a bounded Linux sandbox and requires a
managed DVC runtime. Two defects block ordinary consumer repositories there:

- evidence admission refuses a tracked file by name even when the commit only
  removes it, so a repository cannot commit the removal of a secret-looking
  tracked path;
- the managed DVC installer and lock render on macOS only, while registration
  requires that runtime on Linux.

The material statements live in [MANIFEST.json](MANIFEST.json). Each carries a
stable `INT-NNN` ID, a kind and a disposition; the manifest is the authority.

## Context map

| Context | Home | Slice | Risk |
|---|---|---|---|
| `dbsctr_v3_lifecycle` | `Saltiola7/dotfiles-ai` | `evidence-private-path-admission` | critical |
| `dotfiles_ai_distribution` | `Saltiola7/dotfiles-ai` | `remote-lifecycle-prerequisites` | elevated |

The contexts share one repository and have disjoint write sets, so neither
slice depends on the other.

## Behavior

| Given | Result |
|---|---|
| HEAD tracks a regular blob at a private-looking path and the working tree has no entry there, staged or unstaged | Admit the path for evidence and Gate Commit with the existing tracked-absence binding (INT-001) |
| Any other private-looking path | Existing refusal, unchanged (INT-002) |
| A `.key` or `.pem` file is present, whatever its content | Refuse by suffix, as before (INT-003) |
| A `.key` or `.pem` file is tracked at HEAD and the working tree no longer has it | Admit as a tracked removal (INT-001) |
| An unverified `.env.template`, selected as a path or merely present in the checkout | Distinct report with a bounded provenance category; admission unchanged (INT-004) |
| Managed remote Linux profile at explicit foundation apply | Deploy lock and installer, install pinned uv, own the runtime generation (INT-006, INT-012) |

**Text equivalent:** only the removal of a tracked private-looking path is newly
admitted, and only when nothing remains in the working tree to expose. A present
file keeps its name-based or suffix-based refusal; two review rounds showed that
judging key files by content is a separate problem. The remote profile owns its
managed DVC runtime.
Every other refusal, schema, pin and installer guard is preserved (INT-009).

## Host prerequisites

Evidence checkout isolation on Linux requires bubblewrap at `/usr/bin/bwrap`,
owned by root and not writable by group or others (INT-005). Lifecycle
registration on the remote profile additionally requires a system Python 3.12
to 3.14 interpreter and package index reachability during foundation apply
(INT-007).

## Delegation handoff

One writer delivers both slices in separate Build checkouts because the write
sets are disjoint and small; splitting across sessions offers no gain.

| Task | State | Reason |
|---|---|---|
| `evidence-private-path-admission` | Ready | Depends only on delivered lifecycle slices |
| `remote-lifecycle-prerequisites` | Ready | Independent write set; qualifies in the hosted RHEL smoke |

Both slices are approved and registered at their exact launch digests, then
merged one at a time. Whichever merges second reconciles against the advanced
base and reruns required CI. No live installation follows from either slice:
rollout stays with the existing foundation pin route (INT-010).

## Non-goals

INT-011 lists what stays out of scope: directory evidence paths,
evidence-policy path selection, relaxed admission of secret names and `.env`
names, key material outside `.key` and `.pem` names, retirement of dormant
cycle records, and the Linux workstation profile.
