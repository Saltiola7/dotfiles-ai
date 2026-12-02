# Admit DBSCTR cycles on managed Linux consumers

Lifecycle registration runs evidence in a bounded Linux sandbox and requires a
managed DVC runtime. Three defects block or mislead ordinary consumer
repositories there:

- evidence admission refuses a tracked file by name even when the commit only
  removes it, so a repository cannot commit the removal of a secret-looking
  tracked path;
- the managed DVC installer and lock render on macOS only, while registration
  requires that runtime on Linux;
- nothing tells a Linux consumer which evidence programs can run in the
  sandbox, and an evidence record withholds output under one unexplained
  reason.

The material statements live in [MANIFEST.json](MANIFEST.json). Each carries a
stable `INT-NNN` ID, a kind and a disposition; the manifest is the authority.

## Context map

| Context | Home | Slice | Risk |
|---|---|---|---|
| `dbsctr_v3_lifecycle` | `Saltiola7/dotfiles-ai` | `evidence-private-path-admission` | critical |
| `dotfiles_ai_distribution` | `Saltiola7/dotfiles-ai` | `remote-lifecycle-prerequisites` | elevated |
| `dbsctr_v3_lifecycle` | `Saltiola7/dotfiles-ai` | `evidence-sandbox-diagnostics` | critical |

The contexts share one repository. The first two slices have disjoint write
sets, so neither depends on the other. The third extends the isolation contract
the first one delivered and starts from a base that already contains both.

## Behavior

| Given | Result |
|---|---|
| HEAD tracks a regular blob at a private-looking path and the working tree has no entry there, staged or unstaged | Admit the path for evidence and Gate Commit with the existing tracked-absence binding (INT-001) |
| Any other private-looking path | Existing refusal, unchanged (INT-002) |
| A `.key` or `.pem` file is present, whatever its content | Refuse by suffix, as before (INT-003) |
| A `.key` or `.pem` file is tracked at HEAD and the working tree no longer has it | Admit as a tracked removal (INT-001) |
| An ignored working copy remains on disk, even when it matches its tracked predecessor | Keep the refusal (INT-018) |
| An unverified `.env.template`, selected as a path or merely present in the checkout | Distinct report with a bounded provenance category; admission unchanged (INT-004) |
| Managed remote Linux profile at explicit foundation apply | Deploy lock and installer, install pinned uv, own the runtime generation (INT-006, INT-012) |
| The evidence program cannot be found or executed in the sandbox | Unavailable result, withheld reason `program_unavailable` and a message naming that condition; exit status and gate disposition unchanged (INT-013) |
| Evidence output is withheld | A fixed reason names the rule that withheld it, in the order `secret_pattern`, `high_entropy`, `url`, `absolute_path`, `control_character`, `line_format`, next to the existing `non_utf8`; never any output content. Which output is retained does not change (INT-014) |
| A Linux consumer chooses an evidence program | The isolation contract and the `dbsctr` skill state the rules: read-only host view, no network, writable scratch only under `TMPDIR`, ignored files absent from the candidate, an absolute program path, no-cache options, and no environment or hook manager that downloads or writes a home cache (INT-015) |

**Text equivalent:** only the removal of a tracked private-looking path is newly
admitted, and only when nothing remains in the working tree to expose. A present
file keeps its name-based or suffix-based refusal; two review rounds showed that
judging key files by content is a separate problem, and an ignored copy left by
a data tool stays refused because no further such migration is expected. The
remote profile owns its managed DVC runtime. An evidence record says which rule
withheld its output and names a program the sandbox cannot find, and guidance
tells Linux consumers which programs can run there; admission, isolation, the
retain list and earlier records do not change.
Every other refusal, schema, pin and installer guard is preserved (INT-009,
INT-016).

## Host prerequisites

Evidence checkout isolation on Linux requires bubblewrap at `/usr/bin/bwrap`,
owned by root and not writable by group or others (INT-005). Lifecycle
registration on the remote profile additionally requires a system Python 3.12
to 3.14 interpreter and package index reachability during foundation apply
(INT-007). Inside the sandbox the program has a read-only host view, no network
and writable scratch only under `TMPDIR` (INT-015).

## Validation

The admission slice uses synthetic fixtures for both staging orders, an entry
that appears during capture, every content class and every preserved refusal
(INT-008). The diagnostics slice uses in-process fixtures for every withholding
reason and their order, an end-to-end sandbox fixture for a missing program
where the sandbox backend is available, the repository's publication and
instruction checks for the contract and skill text, and an exact helper digest
pin (INT-017).

## Delegation handoff

One writer delivers the slices in separate Build checkouts. The first two write
sets are disjoint and small; the third changes the same contract and helper as
the first, so splitting offers no gain.

| Task | State | Reason |
|---|---|---|
| `evidence-private-path-admission` | Delivered | Merged to `main` before this amendment |
| `remote-lifecycle-prerequisites` | Delivered | Merged to `main` before this amendment |
| `evidence-sandbox-diagnostics` | Ready | Depends on the delivered isolation contract section; one writer |

Each slice is approved and registered at its exact launch digest, then merged
one at a time with required CI on its exact head. No live installation follows
from any slice: rollout stays with the existing foundation pin route (INT-010,
INT-019).

## Non-goals

INT-011 and INT-018 list what stays out of scope: directory evidence paths,
evidence-policy path selection, relaxed admission of secret names and `.env`
names, content-based admission of present key-suffixed files, an ignored working
copy that matches its tracked predecessor, retirement of dormant cycle records,
the Linux workstation profile, writable cache variables, network access, a
longer output retain list, and environment or hook managers inside the sandbox.
