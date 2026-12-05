# Try Omarchy guest: managed DVC

One Build slice, `guest-runtime`, owned by [dotfiles-ai distribution](../../specs/dotfiles_ai_distribution/PROFILE.md). Elevated risk: a public profile gains an install-time dependency action. The deliverable is a source change and disposable validation. Exact host installation is a separate operator decision.

### Selection (INT-001)

Today `.chezmoiignore` excludes the installer on non-remote Linux and admits the Linux runtime lock only in the remote profile. The two Omarchy examples both select `linux_workstation.enabled`; neither that setting nor ARM architecture identifies the guest.

Add a default-off `dotfiles_ai.try_omarchy.managed_dvc` boolean and enable it in `config.omarchy-try.example.toml` only. An existing private guest config opts in explicitly. Extend projection only for Linux `arm64`, workstation enabled, remote and headless disabled, and the guest flag true. For that branch project `install-managed-dvc.sh`, `.config/dotfiles-ai/runtime/dvc/requirements.txt` and the existing `.local/bin/managed-dvc`. Keep the source input `requirements.in`, sibling runtimes and generated venvs out of the guest projection. Preserve existing macOS, remote Linux (including Prefect on/off), generic workstation, headless and unsupported profile behavior.

### Runtime boundary (INT-002)

The [managed DVC storage contract](../../specs/dotfiles_ai_distribution/features/workflow-storage-policy.md#managed-dvc-runtime-qualification) owns the installer, generation marker, backend checks and failure categories. Use the same lock bytes, hash-enforced sync, existing supported system interpreter and explicit wrapper. No second lock, ambient `dvc`, Python download, remote access check, repository initialization, data hydration, cache redirection or global configuration change. Update the storage contract's workstation exclusion and the guest setup instructions in the implementation change.

### Acceptance and rollback (INT-003)

1. Exercise the real `chezmoi managed` selection using `tests/test_omarchy_try_distribution.py`: compare against the pre-change projection with and without the opt-in, on both Omarchy examples, wrong architecture/OS, headless, and remote profiles. Only the selected guest gains targets. Assert lock bytes match source and no sibling runtime becomes managed.
2. From a disposable guest projection, run only the scoped installer against a private scratch home with a copied dependency cache, offline. Use the installed wrapper outside a repository. Assert `--check-runtime` reports DVC 3.67.1, dvc-data 3.18.3, dvc-gs 3.1.0 and backend `gs`. Repeat: same single digest generation and valid marker. Retain the failure coverage in `tests/test_managed_dvc.py`; missing prerequisites or incomplete generations must not fall back or mark success.
3. In the fixture, disable the opt-in and verify the prior projection returns. Ignoring a target does not uninstall it. Restore saved pre-apply targets and explicitly retire only the fixture-owned new generation after verifying its digest and prior absence. Verify prior state, including preexisting generations, survives. Never recursively clean a shared runtime or data cache.
4. Run affected pytest, template rendering and rendered Bash syntax checks. Keep Build and review together under one writer: the profile gate, positive/negative projection tests and setup docs describe one public behavior. Before any live apply, obtain separate approval for the exact guest, config, target list, prerequisites, prior-state backup and rollback; no whole-home apply is implied.

**Discovery evidence:** On native Linux aarch64, CPython 3.14.10 and uv 0.13.10 synchronized 120 packages offline from a disposable copy of the available uv cache using the checked-in lock (SHA-256 `b0332fd59fca64b0b0d4ba1f9cb892c0b4e3ce736a10710d1689897b12cc791d`). With the current wrapper and lock manually staged into a fresh scratch home, the rendered installer passed `bash -n`, installed, passed `--check-runtime`, and passed a second invocation with a single digest generation. This establishes native dependency availability from that cache. End-to-end profile projection and rollback remain Build acceptance criteria.

## Visual Evidence

Boundary, interaction, state and deployment: not applicable as separate diagrams; selection, installer ownership, repeat apply and rollback are specified above. Data/trust, schema and quantitative: not applicable; no data movement, new persisted runtime model or performance comparison.
