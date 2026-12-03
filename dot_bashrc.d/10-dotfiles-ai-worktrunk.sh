# dotfiles-ai RHEL target (RRW-007L): Worktrunk shell integration for `wt switch`.
if [[ $- == *i* ]] && command -v wt >/dev/null 2>&1; then
    eval "$(wt config shell init bash)"
fi
