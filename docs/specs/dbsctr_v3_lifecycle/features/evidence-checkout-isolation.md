# Protect the checkout during evidence execution

Discovery contract, INT-124–125. Owner: lifecycle maintainer; critical risk,
Python and Security. `record-evidence` runs validators, including formatters
with repository-wide scope. `--path` selects Gate Commit outputs; it does not
describe all validation inputs and is not a filesystem boundary.

| Step | Required behavior |
|---|---|
| Capture | Freeze the actual candidate: HEAD, index including staged edits, unstaged overlay, modes, tracked absence and relevant nonignored untracked inputs. Reproduce the Git views the command uses; a clean copy of HEAD is insufficient. Respect private/ignored-data and source/toolchain binding rules. |
| Admit | Establish host-enforced write isolation for the command **and its descendants**. They can use private scratch, but cannot modify original working files (including untracked files), the real index, common Git state/refs, or lifecycle custody through any path. A linked worktree or a change of working directory alone is insufficient. If fidelity or isolation is unavailable, refuse before starting the command and explain why. |
| Execute | Use the approved literal command in the isolated candidate; preserve timeout, bounded output, environment identity and existing runtime-evidence output channel. The parent remains the sole canonical evidence writer. A command cannot gain credentials or mutation permissions it did not already have. |
| Accept | Hash the candidate inputs and recheck the original candidate before attaching evidence. Report mutations to candidate source/index even if the child exits zero. A command that passes only after fixing the scratch candidate supplies no passing evidence for the original. Ordinary disposable test output in approved scratch is allowed. Failed/unavailable execution retains its real disposition and downstream invalidation rules. |

Test a real formatter-style fixture with staged and unstaged versions of one
file, an untracked candidate input and unrelated dirty work. Exercise a child
writing by absolute path, a hook subprocess, an unavailable confinement
mechanism, nonzero and zero exits after modifying scratch, timeout and original
input drift. Compare original bytes, modes, index, refs and unrelated work.
Run one read-only passing authority on the same candidate to prove this is not
merely a blanket refusal. Missing host capability is a blocker for that host,
not permission for a live-checkout fallback or automatic restoration.

Use the existing [evidence bindings](workflow-evidence-bindings.md) and gate
transitions. No installation or new runner service follows from this source
contract. Old envelopes retain their historical meaning.

The Linux host prerequisites are a non-setuid, root-owned `/usr/bin/bwrap`
that group and others cannot write, libseccomp, and host policy that permits
the required namespaces. It does not change host policy or fall back to the
live checkout.
The validator runs with a read-only host view, an isolated network and PID
namespace, and writable private scratch. Host Unix sockets are unavailable.
This is write isolation, not a confidentiality boundary for files the caller
can already read. Use scratch for generated output and tools that need a
writable cache. Ignored files are not copied into the candidate. Unsupported
index or file layouts are refused rather than approximated.

## Repository-local symbolic links

`EVIDENCE-SYMLINKS-001` is a critical-risk Python and Security source slice
under the [Engineering Profile](../PROFILE.md). A tracked Linux systemd
enablement link exposed a capture limitation: the host namespace probe passed,
but the regular-file-only inventory refused the checkout before validation.
Keep that link in the consumer repository. Fix capture in the shared helper.

| Given | When | Required outcome |
|---|---|---|
| A tracked relative symlink directly resolves to a captured regular file | A validator reads the checkout | Reproduce the link as a symlink with its literal target; preserve the index entry and capture the working overlay separately. |
| A supported link or its target changes during validation | The helper evaluates a result | Admit no passing evidence for the original candidate if the original inputs drift or the validator leaves changed candidate inputs. |
| A link target is absolute, escapes the checkout, depends on an uncaptured path, resolves through another link, or is not a captured regular file | The helper evaluates capture | Refuse before launch. Never follow the link to copy target data or flatten the link into a regular file. |
| Capture or sandbox setup is unsupported | The helper reports the refusal | Keep the unavailable result and existing error category. Add a bounded reason without paths, link text, or sandbox internals. |

Preserve staged link modes and blob identities in native Git views. For the
working overlay, bind link kind and target bytes independently of regular-file
contents; normalize for containment checks, not for reconstruction. Apply the
same capture and recheck rules to staged additions, unstaged target changes,
and tracked deletions. Only tracked working-tree links are added to the
supported layout; untracked symlinks, link-valued parent directories, split
indexes and submodules remain unsupported. Do not broaden Gate Commit output
path eligibility when admitting links as checkout inputs. Keep the existing
Bubblewrap and seccomp policy, historical evidence and record schema.

One Build owner changes the helper, this contract and focused regression
tests. First reproduce the failure using a synthetic systemd-style relative
link. Then prove native Git and working-overlay fidelity, refusal of unsupported
links before child startup, link mutation/drift rejection, and continued
write isolation in the existing descendant and formatter regressions. Use
local Linux and the existing Ubuntu CI authority; no new CI or host policy.

Kernel, Review/Integrate and Maintain/Retire are required. Release, Deploy and
Operate are not applicable to the source-only draft PR. After protected merge,
separately approve managed installation and first-consumer qualification on
Linux. Then retry the blocked evidence gate in the existing consumer cycle
without dropping its unavailable receipt. No Forgejo dependency, Mac deployment,
or change to the consumer repository's service link belongs to this slice.

## Private-looking paths

`EVIDENCE-PRIVATE-PATH-001` is a critical-risk Python and Security source
slice of the [Linux lifecycle consumer Initiative](../../../initiatives/linux-lifecycle-consumers/README.md)
under the [Engineering Profile](../PROFILE.md). Refusing a path by name also
refused a commit that only removes it. Only the removal is newly admitted.
`EVIDENCE-PRIVATE-PATH-002` tried judging key suffixes by content; review found
real keys that passed in two rounds, so `EVIDENCE-PRIVATE-PATH-003` restored
the suffix-based refusal for anything present. Content-based admission of
key-suffixed files needs its own slice with a positive proof.

| Given | When | Required outcome |
|---|---|---|
| HEAD tracks a regular blob at a private-looking path and the working tree has no entry there, staged or not | The path is selected for evidence or Gate Commit | Admit it with the existing tracked-absence binding. The candidate holds no bytes of the path. |
| The entry appears while the candidate is captured | The helper captures | Refuse; admit no evidence for the candidate. |
| An index entry has an empty, `.`, `..` or `.git` path component, which only a hand-crafted index can hold | The helper captures | Refuse before capturing anything. Path safety is unconditional and never takes part in the tracked-removal exemption. |
| Any private-looking path is present, whatever its content, or is absent without a tracked blob at HEAD | The path is selected, or the file is a checkout input | Keep the existing secret-path or isolation refusal. Nothing present is judged by content. |
| `.env.template` is present and is not an unchanged regular file from the recorded target | The path is selected, or the file is a checkout input | Keep the refusal and name a bounded provenance category, such as a branch upstream that differs from the recorded one. |

Private-looking means a secret name, a name starting with `.env`, or the
suffix `.key` or `.pem`. A tracked removal is admitted only when nothing
remains in the working tree to expose; a present entry keeps its refusal, so a
repository that still tracks a key-suffixed file moves or removes it before
running evidence. Directory paths and evidence-policy path selection are
unchanged. A provenance category never includes file content, remote addresses
or credentials. One Build owner changes the helper, this contract and focused
regression tests, and keeps the helper digest pin exact. No new command, flag,
record field or CI workflow follows.

## Evidence program diagnostics

`EVIDENCE-SANDBOX-DIAGNOSTICS-001` is a critical-risk Python and Security
source slice of the [Linux lifecycle consumer Initiative](../../../initiatives/linux-lifecycle-consumers/README.md)
under the [Engineering Profile](../PROFILE.md). The first Linux consumer could
not tell why an environment manager failed inside the sandbox, and every
withheld output carried the same reason. Only reporting and guidance change;
admission, isolation, the retain list and earlier records keep their meaning.

Choosing an evidence program on Linux:

- The program runs with a read-only host view, an isolated network and
  writable scratch only under `TMPDIR`. It cannot download, and a home cache
  is not writable.
- Ignored files, including a project virtual environment, are not in the
  candidate. An environment or hook manager that installs dependencies, such
  as `uv run` or `pre-commit`, fails there and is not an authority.
- Name an installed program by absolute path. The path probe runs before the
  candidate becomes the working directory, so a path relative to the checkout
  is not found.
- Pass no-cache options, such as `pytest -p no:cacheprovider` and
  `ruff --no-cache`, or write caches under `$TMPDIR`.
- Each retained line is exactly `ok`, `pass`, `passed`, `success`,
  `succeeded`, `N passed` or `N failed`, optionally followed by
  `, N skipped`. Other output is withheld; the exit status is the gate result.

| Given | When | Required outcome |
|---|---|---|
| The sandbox path probe cannot find or execute the evidence program | The helper records the run | Unavailable result and withheld reason `program_unavailable`, then the bounded stderr notice `evidence program unavailable: not_found`. Exit status and gate disposition are the existing ones for an unavailable run. |
| Output matches a rule that withholds it | The helper records the run | Withhold the whole output and name the first matching rule in this order: `secret_pattern`, `high_entropy`, `url`, `absolute_path`, `control_character`, `line_format`. `non_utf8` stays. A reason never carries output content, paths, addresses or sandbox internals. |
| Output passes every rule | The helper records the run | Retain it as before. |

The rules and their order are fixed categories; which output is withheld or
retained does not change. A record written earlier keeps its recorded reason,
including `unclassified` and `start_failed`. Sandbox arguments, the child
environment, record schemas and refusal messages do not change. One Build
owner changes the helper, this contract, the `dbsctr` skill guidance and
focused regression tests, and keeps the helper digest pin exact. Rollout stays
with the foundation pin route; consumers read the guidance from the installed
skill.

## Visual Evidence

Boundary, interaction and data/trust: **required**, the capture table identifies the
parent, child, writable scratch and protected state in execution order.
State: **required**, the symbolic-link and private-looking-path tables show
admission and rejection, and the diagnostics table shows what a record names.
Schema: **not applicable**, the extension does not change record schemas.
Dependency/deployment: **required**, follow the source, managed installation
and consumer retry order above and the existing
[handoff](../../../initiatives/dbsctr-workflow-convergence/BUILD-HANDOFF.md#publication-and-evidence).
Quantitative: **not applicable**, no throughput claim.

**Text Equivalent:** Only the parent can attach evidence. The child runs on a
faithful candidate with enforced write isolation, or is not run at all. A
modified candidate cannot pass for the original. The symbolic-link table is
the canonical capture-state view for this extension: admit a tracked relative
link to a captured regular file without flattening it; refuse unsupported
targets before launch and reject passing evidence on link or target drift.
Of private-looking paths, only a tracked removal enters evidence and it brings
no bytes; anything present keeps its name-based or suffix-based refusal; an
unverified template names its provenance category without changing admission.
An evidence record names the rule that withheld its output and the program the
sandbox cannot find; which output is retained does not change.
Separate source delivery, installation and consumer retry in that order. The
lifecycle maintainer updates these views when execution, capture, write
guarantees or rollout ordering changes.
