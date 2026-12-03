# dotfiles-ai RHEL target (RRW-007L): tool paths and environment only; your own
# dotfiles own the rest of the shell (INT-105).
for dotfiles_ai_dir in "$HOME/.local/bin" "$HOME/.local/share/mise/shims"; do
    case ":$PATH:" in *":$dotfiles_ai_dir:"*) ;; *) PATH="$dotfiles_ai_dir:$PATH" ;; esac
done
unset dotfiles_ai_dir
export PATH
export UV_PYTHON_DOWNLOADS=never
