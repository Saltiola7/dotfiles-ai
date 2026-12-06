# Bootstrap a cold checkout with an undiscovered tracked pointer

Owner: distribution maintainer. [Storage contract](workflow-storage-policy.md).
Initiative: [lifecycle tooling reconciliation](../../../initiatives/lifecycle-tooling-reconciliation/README.md),
INT-012. Critical risk: Python and Security, because false admission can
redirect the cache for unique local data. The affected operation is
`worktree-dvc-setup --cache PATH` on
a fresh linked checkout. `--check` remains a check of the effective cache
configuration.

## Why the guard fires

On the pinned DVC 3.67.1 runtime, `dvc data status` compares the data index
at Git `HEAD` with the stages it discovers in the workspace. An ignore rule
can exclude a directory's contents but re-include a tracked `.dvc` pointer.
The pointer itself is visible to Git. DVC's workspace walk asks its SCM
backend whether the **parent directory with a trailing slash** is ignored
and can skip the entire subtree. The Git revision still contributes the
output. DVC then reports `committed.deleted` even though the pointer
bytes have not changed and the output has never been checked out.

### Synthetic reproducer

Use a disposable managed DVC home on a reflink-capable filesystem. Set
`scratch` to an empty, owned directory **outside** all existing checkouts.
The example uses only synthetic bytes and no remote. Run it in Bash with
`set -eu`.

```bash
git init -q -b main "$scratch/primary"
cd "$scratch/primary"
managed-dvc init -q
mkdir -p fixtures/bundle visible metrics
printf 'one\n' > fixtures/bundle/sample.txt
printf 'two\n' > visible/sample.txt
printf '7\n' > metrics/score.txt
managed-dvc add fixtures/bundle visible metrics/score.txt
git add .
git -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm fixture
git worktree add -q --detach "$scratch/control"

printf '\n/fixtures/*\n!/fixtures/*.dvc\n!/fixtures/.gitignore\n' >> .gitignore
git add .gitignore
git -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm ignore
git worktree add -q --detach "$scratch/ignored-contents"

for checkout in control ignored-contents; do
    (cd "$scratch/$checkout" && git status --porcelain=v1 --untracked-files=all &&
        managed-dvc data status --json)
done
```

Both linked checkouts have a clean Git index and working tree and zero
materialized outputs. With dvc-data 3.18.3 and dvc-gs 3.1.0, the control
reports three `not_in_cache` and three `uncommitted.deleted` outputs;
bootstrap and `--check` pass. In `ignored-contents`, the installed helper
refuses before creating `.dvc/config.local`. The status has two
`not_in_cache`, two `uncommitted.deleted`, and one `committed.deleted`
directory (`fixtures/bundle/`). The latter is distinct from the other two.
No output was hydrated in either run.

## Scope of the distribution fix

| Situation | Expected behavior |
|---|---|
| Ordinary clean code-only checkout with no `committed` changes | Preserve the existing bootstrap behavior. |
| The reproduced directory deletion is the only `committed` change | Admit only after independent proof: a clean linked checkout, the same unambiguous tracked pointer and output declaration in `HEAD`, the index and the worktree, the demonstrated ancestor-discovery mismatch, and an absent output on a path confined to the checkout. Verify the other reported missing outputs as before. |
| Real pointer or pipeline deletion/addition/modification, staged or unstaged change, untracked metadata, present output, broken symlink, symlink ancestor, unsafe path, or incomplete proof | Refuse before changing local configuration. A clean staged diff, an empty cache or an absent output alone does not establish eligibility. |
| Nonempty previous cache, conflicting cache configuration, shared mutable state, or unqualified reflink | Keep the existing refusal. Never delete, migrate or hydrate data to make bootstrap succeed. |

Qualify a second fresh checkout with the installed helper on the selected
RHEL target after the source PR merges. Check that bootstrap selects the
intended reflink-only cache, `--check` succeeds, all three outputs remain
absent, and a real pointer deletion still refuses without a configuration
write. Retain the helper preimage and use the distribution's scoped managed
apply. No change to a consumer repo, Git ignore rule or dependency pin is
required. This source cycle uses the
[distribution source plan](../../../initiatives/dbsctr-workflow-convergence/DISTRIBUTION-SOURCE.plan.json);
host application and verification require their own approval.

Build owns the bootstrap helper, the managed DVC boundary if it is
needed to inspect pointer semantics, focused regression tests and the
distribution changelog. Use the existing locked DVC runtime. Do not
introduce a generic exception for `committed.deleted`, change DVC's
directory walker or stage changes in a consumer checkout.

## Visual Evidence

The table is the text equivalent of the decision: Git owns pointer identity,
DVC owns the status and directory-discovery facts, and the filesystem owns
output absence. The helper changes cache configuration only when those
observations agree with the synthetic cold-checkout case. Quantitative
evidence is limited to the status counts in the paired fixture. No
service or schema changes.
