#!/bin/bash
# RHEL target smoke (RRW-007L) on UBI 10 without systemd: the real installer, the
# managed tools, stock Herdr, drop-ins only, idempotence, refusal and update paths.
# Usage: tests/rhel_target_smoke.sh PUBLIC_SOURCE_REPOSITORY (a local clone on main).
set -euo pipefail

source_root=$(cd "$(dirname "$0")/.." && pwd)
public_source=${1:?local source repository on main}
export HOME=/home/you
export PATH="/tmp/dotfiles-ai-test-bin:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin"
export DOTFILES_AI_SYSTEMCTL=/tmp/dotfiles-ai-test-bin/systemctl
export DOTFILES_AI_SOURCE="$source_root"
install -d -m 0700 "$HOME"
install -d -m 0755 /tmp/dotfiles-ai-test-bin
cat >"$DOTFILES_AI_SYSTEMCTL" <<'STUB'
#!/bin/bash
# Ordinary userland smoke only: emulate start, not a systemd/boot pass.
state=/tmp/dotfiles-ai-test-bin
case "$*" in
  '--user show-environment') exit 0 ;;
  '--user is-active --quiet opencode-shared.service')
    exec "$HOME/.local/bin/opencode" service status >/dev/null 2>&1
    ;;
  '--user start opencode-shared.service')
    cd "$HOME"
    # No systemd child reaper here: keep a waiting parent so native stop sees the PID go.
    (
      /usr/bin/python3 -I "$HOME/.local/share/dotfiles-ai/opencode-shared-server.py" \
        "$HOME/.local/bin/opencode" &
      service_pid=$!
      wait "$service_pid"
    ) </dev/null >/dev/null 2>&1 &
    ;;
  '--user is-enabled --quiet herdr.service') test -e "$state/herdr.enabled"; exit ;;
  '--user enable --quiet herdr.service') touch "$state/herdr.enabled" ;;
  '--user is-active --quiet herdr.service') pgrep -f "$HOME/.local/bin/herdr server" >/dev/null; exit ;;
  '--user start herdr.service')
    cd "$HOME"
    HERDR_CONFIG_PATH="$HOME/.config/herdr/config.toml" "$HOME/.local/bin/herdr" server </dev/null >/dev/null 2>&1 &
    ;;
  '--user is-enabled --quiet '*|'--user is-active --quiet '*) exit 1 ;;
esac
exit 0
STUB
chmod 0755 "$DOTFILES_AI_SYSTEMCTL"
cat >/tmp/dotfiles-ai-test-bin/loginctl <<'STUB'
#!/bin/sh
# Linger is a host prerequisite; the fixture reports it unless told otherwise.
if [ -n "${FIXTURE_NO_LINGER:-}" ]; then echo no; else echo yes; fi
STUB
chmod 0755 /tmp/dotfiles-ai-test-bin/loginctl
if [ ! -x /usr/bin/bwrap ] || ! /usr/bin/bwrap --unshare-user --disable-userns --unshare-pid --unshare-net --unshare-ipc --die-with-parent --cap-drop ALL --ro-bind / / --proc /proc --dev /dev -- /bin/true >/dev/null 2>&1; then
  # Container-only stand-in with the required root ownership and mode; the real
  # sandbox is a host prerequisite the installer checks, not something it installs.
  cat >/usr/bin/bwrap <<'BWRAP'
#!/bin/sh
while [ "$#" -gt 0 ]; do
  arg="$1"
  shift
  [ "$arg" = "--" ] && exec "$@"
done
exit 0
BWRAP
  chmod 0755 /usr/bin/bwrap
fi
install -d -m 0700 "$HOME/.local/libexec/dotfiles-ai" "$HOME/.local/state/dotfiles-ai/codex-package"
cat >"$HOME/.local/libexec/dotfiles-ai/codex" <<'EOF'
#!/bin/sh
test "${1:-}" != --version || { echo 'codex-cli 0.153.4'; exit; }
exit 0
EOF
chmod 0700 "$HOME/.local/libexec/dotfiles-ai/codex"
python3 - <<'PY'
import hashlib, json, os
from pathlib import Path
home = Path(os.environ["HOME"])
binary = home / ".local/libexec/dotfiles-ai/codex"
version = "0.153.4"
names = {
    "darwin-aarch64": "codex-aarch64-apple-darwin.tar.gz",
    "linux-aarch64": "codex-aarch64-unknown-linux-musl.tar.gz",
    "linux-x86_64": "codex-x86_64-unknown-linux-musl.tar.gz",
}
lock = {
    "schema_version": 1, "channel": "stable", "release": version,
    "tag": f"rust-v{version}", "platform": "linux-x86_64",
    "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
    "target_count": 1,
    "targets_digest": hashlib.sha256(b'["local"]').hexdigest(),
    "assets": {platform: {
        "url": f"https://github.com/openai/codex/releases/download/rust-v{version}/{name}",
        "sha256": "a" * 64, "size": 1,
    } for platform, name in names.items()},
    "validator_revision": "codex-release-validator-1", "previous": None,
}
path = home / ".local/state/dotfiles-ai/codex-package/release-lock.json"
path.write_text(json.dumps(lock, sort_keys=True, separators=(",", ":")) + "\n")
path.chmod(0o600)
PY

install_rhel() {  # install_rhel [--feature NAME ...]: the real installer, from the local public source
  python3 - "$source_root/install/rhel.py" "$public_source" "$@" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("rhel_install", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.PUBLIC_SOURCE = sys.argv[2]
sys.exit(module.main(sys.argv[3:]))
PY
}

# A missing host prerequisite stops before any write.
if FIXTURE_NO_LINGER=1 install_rhel >/tmp/prereq.out 2>&1; then
  echo "install must refuse without linger" >&2; exit 1
fi
grep -q 'linger' /tmp/prereq.out
test ! -e "$HOME/.config/dotfiles-ai" && test ! -e "$HOME/.local/share/chezmoi-dotfiles-ai"

install_rhel --feature personal-ai --feature prefect-mcp | tee /tmp/install.out
grep -q 'source: cloned, tracking main' /tmp/install.out
grep -q 'config: written from the chosen features' /tmp/install.out
grep -q 'shell: no ~/.bashrc' /tmp/install.out
source="$HOME/.local/share/chezmoi-dotfiles-ai"
config="$HOME/.config/dotfiles-ai/chezmoi.toml"
test "$(git -C "$source" symbolic-ref --short HEAD)" = main
test "$(stat -c %a "$config")" = 600

# Shell files belong to personal dotfiles: nothing but drop-ins is written.
for file in .bashrc .bash_profile .common_profile .config/starship.toml .config/atuin/config.toml .local/bin/starship .local/bin/atuin; do
  test ! -e "$HOME/$file" || { echo "unexpected $file" >&2; exit 1; }
done
for file in 00-dotfiles-ai-env.sh 00-dotfiles-ai-mise.sh 10-dotfiles-ai-worktrunk.sh; do
  test -s "$HOME/.bashrc.d/$file"
done
for file in remote-herdr remote-herdr-core remote-user-bootstrap remote-user-foundation remote-agent-readiness herdr-server-owner; do
  test ! -e "$HOME/.local/bin/$file" || { echo "retired $file installed" >&2; exit 1; }
done

"$HOME/.local/bin/mise" --version
"$HOME/.local/bin/gh" --version
"$HOME/.local/bin/uv" --version
[[ $("$HOME/.local/bin/python3.14" --version) == "Python 3.14."* ]]
"$HOME/.local/bin/dbsctrctl" --help >/dev/null
test -x "$HOME/.local/bin/codex"
test "$("$HOME/.local/bin/graphify" --version | grep -Fx 'graphify 0.9.97')" = "graphify 0.9.97"
test -s "$HOME/.config/opencode/skills/graphify/SKILL.md"
test "$("$HOME/.local/bin/herdr" --version)" = "herdr $(python3 -c "import tomllib; print(tomllib.load(open('$source_root/.chezmoidata.toml','rb'))['dotfiles_ai']['herdr']['version'])")"
test -e /tmp/dotfiles-ai-test-bin/herdr.enabled
test -s "$HOME/.agents/skills/herdr/SKILL.md"
herdr integration status | grep -E '^opencode: current'
dvc_qualified='{"backend": "gs", "dvc": "3.67.1", "dvc_data": "3.18.3", "dvc_gs": "3.1.0"}'
test "$("$HOME/.local/bin/managed-dvc" --check-runtime)" = "$dvc_qualified"
python3 - <<'PY'
import hashlib, os, tomllib
from pathlib import Path
home = Path.home()
source = Path(os.environ['DOTFILES_AI_SOURCE'])
data = tomllib.loads((source / '.chezmoidata.toml').read_text())['dotfiles_ai']
pins = data['remote_user_environment']
for name, key in [('mise', 'mise_sha256'), ('gh', 'gh_binary_sha256'), ('uv', 'uv_binary_sha256')]:
    assert hashlib.sha256((home / '.local/bin' / name).read_bytes()).hexdigest() == pins[key]
assert hashlib.sha256((home / '.local/bin/herdr').read_bytes()).hexdigest() == data['herdr']['linux_amd64_asset_sha256']
herdr = tomllib.loads((home / '.config/herdr/config.toml').read_text())
assert herdr['session'] == {'resume_agents_on_restore': True, 'startup_per_agent_delay_ms': 250}
unit = (home / '.config/systemd/user/herdr.service').read_text()
assert 'ExecStart=%h/.local/bin/herdr server' in unit and 'WantedBy=default.target' in unit
worktrunk = tomllib.loads((home / '.config/worktrunk/config.toml').read_text())
assert worktrunk['worktree-path'].startswith(str(home / '.local/state/worktrees') + '/')
PY
# The drop-ins alone give a normal shell the managed tools and the Prefect interpreter.
bash -c 'cd "$HOME"; for f in "$HOME"/.bashrc.d/*.sh; do . "$f"; done; command -v mise >/dev/null; command -v python3.13; [[ $(python3.13 --version) == "Python 3.13.18" ]]'

# The apply itself initialized the default-home Worktrunk activation; no manual write.
activation="$HOME/.config/dotfiles-ai/workflow-policy.activation.json"
assert_activation_retained() {
  test -s "$activation"
  test "$(sha256sum "$activation")" = "$1"
}
test -s "$activation"
activation_before=$(sha256sum "$activation")

# A second install changes nothing and keeps the answers.
config_before=$(sha256sum "$config")
install_rhel | tee /tmp/install2.out
grep -q 'config: existing answers kept' /tmp/install2.out
test "$(sha256sum "$config")" = "$config_before"
assert_activation_retained "$activation_before"
echo 'remote Worktrunk default apply activation qualification passed'

# Update refuses a changed source checkout and changes nothing.
touch "$source/local-change"
if dotfiles-ai-update >/tmp/update.out 2>&1; then echo "update must refuse local changes" >&2; exit 1; fi
grep -q 'local changes' /tmp/update.out
rm "$source/local-change"
# Roll back to a full commit of main, then return to main.
head=$(git -C "$source" rev-parse HEAD)
dotfiles-ai-update --rollback "$head"
test "$(git -C "$source" rev-parse HEAD)" = "$head"
! git -C "$source" symbolic-ref -q HEAD >/dev/null
if dotfiles-ai-update --rollback abc1234 >/dev/null 2>&1; then echo "abbreviated commit accepted" >&2; exit 1; fi
dotfiles-ai-update
test "$(git -C "$source" symbolic-ref --short HEAD)" = main

# Scoped preview/apply/rollback uses isolated state/cache, private preimage,
# captures state precondition, is empty on second apply and refuses drift.
file_digest() {
  if [[ -f "$1" ]]; then sha256sum "$1" | cut -d' ' -f1; else printf 'absent\n'; fi
}
scoped_pin=$(git -C "$source" rev-parse HEAD)
scoped_target_rel=".bashrc.d/00-dotfiles-ai-env.sh"
scoped_target="$HOME/$scoped_target_rel"
installer_state="$HOME/.local/state/dotfiles-ai/chezmoi.boltdb"
scoped_state="$HOME/.local/state/dotfiles-ai/scoped-smoke.boltdb"
scoped_config="$HOME/.config/dotfiles-ai/scoped-smoke.toml"
scoped_orig_backup="$HOME/.local/state/dotfiles-ai/scoped-smoke-target.orig"
scoped_refusal_preimage="$HOME/.local/state/dotfiles-ai/rollout-preimages/scoped-smoke-refusal"
scoped_preimage="$HOME/.local/state/dotfiles-ai/rollout-preimages/scoped-smoke"
scoped_second_preimage="$HOME/.local/state/dotfiles-ai/rollout-preimages/scoped-smoke-second"
test -f "$installer_state"
scoped_orig_backup=$(mktemp "$HOME/.local/state/dotfiles-ai/scoped-smoke-target.XXXXXX") || exit 1
cp -p "$scoped_target" "$scoped_orig_backup"
scoped_clean=$(file_digest "$scoped_target")
installer_state_before=$(file_digest "$installer_state")
test ! -e "$scoped_state"
test ! -e "$scoped_config"
test ! -e "$scoped_refusal_preimage"
test ! -e "$scoped_preimage"
test ! -e "$scoped_second_preimage"
printf '\n# scoped-smoke-preimage\n' >> "$scoped_target"
scoped_tampered=$(file_digest "$scoped_target")
test "$scoped_tampered" != "$scoped_clean"
scoped_preview_args=(--scoped preview --pin "$scoped_pin" --target "$scoped_target_rel")
scoped_original_apply_args=(--scoped apply --pin "$scoped_pin" --target "$scoped_target_rel" --preimage "$scoped_refusal_preimage")
scoped_preview_out=$(dotfiles-ai-update "${scoped_preview_args[@]}")
grep -q "$scoped_target_rel" <<<"$scoped_preview_out"
grep -q 'diff --git' <<<"$scoped_preview_out"
test "$(file_digest "$scoped_target")" = "$scoped_tampered"
test "$(file_digest "$installer_state")" = "$installer_state_before"
if scoped_refusal_out=$(dotfiles-ai-update "${scoped_original_apply_args[@]}" 2>&1); then
  echo "scoped apply overwrote local edit without --force" >&2; exit 1
fi
grep -q 'scoped apply failed; preimage retained without replay' <<<"$scoped_refusal_out"
test -f "$scoped_refusal_preimage/manifest.json"
test "$(stat -c %a "$scoped_refusal_preimage")" = 700
test "$(stat -c %a "$scoped_refusal_preimage/manifest.json")" = 600
test "$(file_digest "$scoped_target")" = "$scoped_tampered"
test "$(file_digest "$installer_state")" = "$installer_state_before"
python3 - "$config" "$scoped_config" "$scoped_state" <<'PY'
from pathlib import Path
import json, os, re, sys
source, destination, state = (Path(value) for value in sys.argv[1:4])
text = source.read_text()
replacement = "persistentState = " + json.dumps(str(state))
updated, count = re.subn(r"(?m)^persistentState\s*=\s*.*$", lambda _: replacement, text, count=1)
assert count == 1, "persistentState missing"
descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
try:
    os.write(descriptor, updated.encode())
    os.fsync(descriptor)
finally:
    os.close(descriptor)
os.chmod(destination, 0o600)
PY
test "$(stat -c %a "$scoped_config")" = 600
test ! -e "$scoped_state"
scoped_preview_out=$(DOTFILES_AI_CONFIG="$scoped_config" dotfiles-ai-update "${scoped_preview_args[@]}")
grep -q "$scoped_target_rel" <<<"$scoped_preview_out"
grep -q 'diff --git' <<<"$scoped_preview_out"
test ! -e "$scoped_state"
test "$(file_digest "$scoped_target")" = "$scoped_tampered"
test "$(file_digest "$installer_state")" = "$installer_state_before"
scoped_apply_args=(--scoped apply --pin "$scoped_pin" --target "$scoped_target_rel" --preimage "$scoped_preimage")
DOTFILES_AI_CONFIG="$scoped_config" dotfiles-ai-update "${scoped_apply_args[@]}"
test "$(file_digest "$scoped_target")" = "$scoped_clean"
test "$(stat -c %a "$scoped_preimage")" = 700
test "$(stat -c %a "$scoped_preimage/manifest.json")" = 600
test "$(stat -c %a "$scoped_state")" = 600
scoped_state_after_apply=$(file_digest "$scoped_state")
test "$scoped_state_after_apply" != absent
test "$(file_digest "$installer_state")" = "$installer_state_before"
python3 - "$scoped_preimage/manifest.json" "$scoped_pin" "$scoped_target_rel" "$scoped_state" <<'PY'
import json, sys
manifest = json.load(open(sys.argv[1]))
assert manifest["schema_version"] == 1
assert manifest["pin"] == sys.argv[2]
assert manifest["targets"] == [sys.argv[3]]
for key in ("before", "after", "state_precondition", "state_after"):
    assert key in manifest, key
assert manifest["before"][sys.argv[3]]["kind"] == "file"
assert manifest["after"][sys.argv[3]]["kind"] == "file"
assert manifest["state_precondition"]["exists"] is False
assert manifest["state_precondition"]["path"] == sys.argv[4]
assert manifest["state_after"]["exists"] is True
PY
scoped_second_apply_args=(--scoped apply --pin "$scoped_pin" --target "$scoped_target_rel" --preimage "$scoped_second_preimage")
DOTFILES_AI_CONFIG="$scoped_config" dotfiles-ai-update "${scoped_second_apply_args[@]}"
test ! -e "$scoped_second_preimage"
test "$(file_digest "$scoped_target")" = "$scoped_clean"
test "$(file_digest "$scoped_state")" = "$scoped_state_after_apply"
test "$(file_digest "$installer_state")" = "$installer_state_before"
scoped_rollback_args=(--scoped rollback --pin "$scoped_pin" --target "$scoped_target_rel" --preimage "$scoped_preimage")
DOTFILES_AI_CONFIG="$scoped_config" dotfiles-ai-update "${scoped_rollback_args[@]}"
test "$(file_digest "$scoped_target")" = "$scoped_tampered"
test ! -e "$scoped_state"
test "$(file_digest "$installer_state")" = "$installer_state_before"
cp -p "$scoped_orig_backup" "$scoped_target"
rm -f "$scoped_orig_backup"
test "$(file_digest "$scoped_target")" = "$scoped_clean"
test "$(file_digest "$installer_state")" = "$installer_state_before"
if dotfiles-ai-update --scoped preview --pin abc1234 --target "$scoped_target_rel" >/dev/null 2>&1; then
  echo "scoped abbreviated pin accepted" >&2; exit 1
fi
if dotfiles-ai-update --scoped preview --pin ffffffffffffffffffffffffffffffffffffffff --target "$scoped_target_rel" >/dev/null 2>&1; then
  echo "scoped unknown pin accepted" >&2; exit 1
fi
if dotfiles-ai-update --scoped preview --pin "$scoped_pin" --target ../escape >/dev/null 2>&1; then
  echo "scoped traversal target accepted" >&2; exit 1
fi
if dotfiles-ai-update --scoped preview --pin "$scoped_pin" --target "$scoped_target_rel" --force >/dev/null 2>&1; then
  echo "scoped --force accepted" >&2; exit 1
fi
test "$(file_digest "$scoped_target")" = "$scoped_clean"
test ! -e "$scoped_state"
test "$(file_digest "$installer_state")" = "$installer_state_before"
echo "rhel target smoke: passed"
