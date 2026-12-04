#!/usr/bin/env bash
# Run in a disposable Linux ARM64 environment with chezmoi, Python 3.11+, and
# access to public Codex releases. Only the Codex part of the profile is applied.
set -euo pipefail
umask 077
[[ $(uname -sm) == 'Linux aarch64' ]]
source_dir=$(cd "$(dirname "$0")/.." && pwd -P)
scratch=$(mktemp -d "$HOME/omarchy-codex.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
export HOME="$scratch/home"
mkdir -p "$HOME" "$scratch/state/codex"
chmod 700 "$scratch/state/codex"
touch "$scratch/state/.dotfiles-ai-state"
sed -e "s|/var/lib/dotfiles-ai/you|$scratch/state|g" \
    -e "s|/home/you/Projects/dotfiles-ai|$source_dir|g" \
    -e "s|/home/you|$HOME|g" "$source_dir/config.omarchy-try.example.toml" > "$scratch/profile.toml"
mkdir -p "$HOME/.local/state/worktrees" "$HOME/.cache/dotfiles-ai/dvc"
cm=(chezmoi -S "$source_dir" -c "$scratch/profile.toml" --persistent-state "$scratch/state.db")
bin="$HOME/.local/bin"
mkdir -p "$bin" "$HOME/.config/dotfiles-ai"
apply_codex() {
    "${cm[@]}" apply --exclude scripts "$bin/codex" "$bin/codex-project" "$bin/codex-update-all" \
        "$HOME/.config/dotfiles-ai/codex-managed"
    "$bin/codex-project" "$HOME/.config/dotfiles-ai/codex-managed" "$scratch/state/codex"
    "${cm[@]}" execute-template < "$source_dir/run_after_update-codex.sh.tmpl" | bash
}

apply_codex
lock="$HOME/.local/state/dotfiles-ai/codex-package/release-lock.json"
cp "$lock" "$scratch/first-lock"
"$bin/codex" --version
runtime=$(python3 -c 'import json,sys; print("codex-runtime-" + json.load(open(sys.argv[1]))["binary_sha256"])' "$lock")
helper="$HOME/.local/libexec/dotfiles-ai/$runtime/codex-code-mode-host"
[[ $(stat -c %a "$helper") == 700 ]]
"$helper" --help | grep -- --listen
inode=$(stat -c %i "$helper")
apply_codex
cmp "$lock" "$scratch/first-lock"
[[ $(stat -c %i "$helper") == "$inode" ]]
"$bin/codex" --version
