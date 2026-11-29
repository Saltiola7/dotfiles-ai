#!/usr/bin/env bash
# Disposable container only. Creates two test users and a controller.
set -euo pipefail
trap 'printf "Fixture failed at line %s\n" "$LINENO" >&2' ERR
[[ $(cat /run/systemd/container) == podman && -f /opt/inputs/dbsctrctl ]]
format=${1:-sha1}
[[ $format == sha1 || $format == sha256 ]]
umask 022
systemctl start dbus.socket
systemd-creds setup
install -d /usr/local/bin /usr/local/libexec /etc/dbsctr-forgejo /opt/git-fixture/example /etc/ssl/certs
install -m 0755 /usr/bin/git /usr/local/bin/git
install -m 0755 /usr/bin/python3 /usr/local/bin/python3
install -m 0755 /opt/inputs/dbsctrctl /usr/local/libexec/dbsctrctl
install -m 0644 /opt/inputs/*.socket /opt/inputs/*.service /etc/systemd/system/
for pair in teammate:2101 controller:3101 other:2102; do
    user=${pair%:*}
    uid=${pair#*:}
    printf '%s:x:%s:%s:Fixture:/nonexistent:/usr/bin/nologin\n' "$user" "$uid" "$uid" >> /etc/passwd
    printf '%s:x:%s:\n' "$user" "$uid" >> /etc/group
done
git init -qb main --object-format="$format" /opt/git-fixture/seed
/usr/local/bin/python3 -IB - <<'PY'
import json
from pathlib import Path

seed = Path("/opt/git-fixture/seed")
context = seed / "docs/specs/test"
context.mkdir(parents=True)
(context / "PROFILE.md").write_text("# Fixture engineering profile\n")
(context / "README.md").write_text("# Fixture behavior\n")
artifact = "docs/specs/test/README.md"
for repo in ("repo", "second", "unlisted"):
    name = f"forgejo-{repo}"
    identity = {"provider": "forgejo", "origin": "https://127.0.0.1:18443",
                "repository": f"example/{repo}"}
    path = seed / "docs/initiatives" / name / "MANIFEST.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({
        "schema_version": 2, "id": name, "title": "Offline Forgejo preflight",
        "state": "ready", "coordinator_repository": identity,
        "statements": [{"id": "INT-001", "kind": "requirement", "text": "Verify comparison.",
                        "disposition": "ready", "artifacts": [artifact]}],
        "contexts": [{"id": "test", "repository": identity, "status": "ready", "depends_on": []}],
        "slices": [{"id": "local", "context": "test", "state": "ready", "execution_owner": "build",
                    "requirements": ["INT-001"], "depends_on": [], "artifacts": [artifact],
                    "release_group": "local"}],
        "release_groups": [{"id": "local", "members": ["local"], "state": "ready"}],
    }))
PY
git -C /opt/git-fixture/seed add docs
git -C /opt/git-fixture/seed -c user.name=Fixture -c user.email=fixture@example.invalid \
    commit -qm baseline --allow-empty
git clone -q --bare /opt/git-fixture/seed /opt/git-fixture/example/repo.git
git -C /opt/git-fixture/seed -c user.name=Fixture -c user.email=fixture@example.invalid \
    commit -qm next --allow-empty
git -C /opt/git-fixture/seed push -q /opt/git-fixture/example/repo.git main
openssl req -config /dev/null -x509 -nodes -days 1 -newkey rsa:2048 \
    -subj /CN=127.0.0.1 -addext subjectAltName=IP:127.0.0.1 \
    -keyout /opt/git-fixture/key.pem -out /opt/git-fixture/cert.pem >/dev/null 2>&1
install -m 0644 /opt/git-fixture/cert.pem /etc/ssl/certs/ca-certificates.crt
install -m 0644 /opt/git-fixture/cert.pem /etc/ssl/cert.pem
systemd-run --unit=forgejo-https-fixture --quiet /usr/local/bin/python3 /opt/inputs/https.py
for attempt in 1 2 3 4 5; do
    if test -f /opt/git-fixture/ready; then break; fi
    sleep 1
done
test -f /opt/git-fixture/ready
instance=$(printf '%s' '[2101,"https://127.0.0.1:18443","example/repo","reader","refs/heads/main"]' | sha256sum | cut -d ' ' -f1)
prefix="dbsctr-forgejo@$instance"
install -d "/etc/systemd/system/$prefix.service.d" "/etc/systemd/system/$prefix.socket.d"
# /usr/local is a throwaway tmpfs in the runner. Use its root-owned native
# interpreter copy rather than the unprivileged read-only host bind.
printf '[Service]\nUser=controller\nGroup=controller\nStandardError=journal\nExecStart=\nExecStart=/usr/local/bin/python3 -I -B /usr/local/libexec/dbsctrctl _forgejo-broker-serve %%i\n' > "/etc/systemd/system/$prefix.service.d/fixture.conf"
printf '[Socket]\nSocketGroup=teammate\n' > "/etc/systemd/system/$prefix.socket.d/fixture.conf"
printf '{"uid":2101,"controller_uid":3101,"origin":"https://127.0.0.1:18443","repository":"example/repo","account":"reader","branch":"main","object_format":"%s"}\n' "$format" > "/etc/dbsctr-forgejo/$instance.json"
chown root:controller "/etc/dbsctr-forgejo/$instance.json"
chmod 0640 "/etc/dbsctr-forgejo/$instance.json"
printf '{"schema_version":1,"origin":"https://127.0.0.1:18443","repository":"example/repo","account":"reader","role":"read","expires_at":%s,"token":"dummy-native-fixture"}\n' "$(($(date +%s) + 300))" |
    systemd-creds --with-key=host --name=dbsctr-forgejo encrypt - "/etc/dbsctr-forgejo/$instance.cred"
chmod 0600 "/etc/dbsctr-forgejo/$instance.cred"
systemctl daemon-reload
systemctl start "$prefix.socket"
install -d -o teammate -g teammate -m 0700 /opt/teammate
runuser -u teammate -- git -C /opt/teammate init -qb main --object-format="$format"
runuser -u teammate -- git -C /opt/teammate remote add origin https://127.0.0.1:18443/example/repo.git
if runuser -u controller -- test -x /opt/teammate; then exit 2; fi
if runuser -u other -- test -r "/etc/dbsctr-forgejo/$instance.cred"; then exit 2; fi
compare() {
    runuser -u teammate -- /usr/local/bin/python3 -IB -c '
import pathlib, runpy
helper = runpy.run_path("/usr/local/libexec/dbsctrctl")
try:
    helper["fetch_forgejo_branch"](
        pathlib.Path("/opt/teammate"), "origin",
        {"provider": "forgejo", "origin": "https://127.0.0.1:18443", "repository": "example/repo"},
        "main", "reader", "systemd-broker")
except RuntimeError as error:
    raise SystemExit(str(error))
'
}
compare
expected=$(git -C /opt/git-fixture/seed rev-parse HEAD)
test "$(runuser -u teammate -- git -C /opt/teammate rev-parse refs/remotes/origin/main)" = "$expected"
endpoint="/run/dbsctr-forgejo/$instance.sock"
if runuser -u other -- test -w "$endpoint"; then exit 2; fi
# Give the second fixture user only socket access, then test the broker's
# independent peer-UID check. No live credentials or accounts are involved.
chmod 0666 "$endpoint"
runuser -u other -- /usr/local/bin/python3 -IB -c '
import socket, sys
with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
    peer.settimeout(5)
    peer.connect(sys.argv[1])
    try:
        peer.sendall(b"DBSCTR FORGEJO 1\n")
        peer.shutdown(socket.SHUT_WR)
        assert peer.recv(1) == b""
    except ConnectionResetError:
        pass
' "$endpoint"
chmod 0660 "$endpoint"
test "$(runuser -u teammate -- git -C /opt/teammate rev-parse refs/remotes/origin/main)" = "$expected"
systemctl stop "$prefix.socket" "$prefix.service"
printf '%s\n' '{"schema_version":1,"origin":"https://127.0.0.1:18443","repository":"example/repo","account":"reader","role":"read","expires_at":1,"token":"dummy-native-fixture"}' |
    systemd-creds --with-key=host --name=dbsctr-forgejo encrypt - "/etc/dbsctr-forgejo/$instance.expired"
chmod 0600 "/etc/dbsctr-forgejo/$instance.expired"
cp -p "/etc/dbsctr-forgejo/$instance.cred" "/etc/dbsctr-forgejo/$instance.valid"
mv "/etc/dbsctr-forgejo/$instance.expired" "/etc/dbsctr-forgejo/$instance.cred"
systemctl start "$prefix.socket"
if compare >/run/fixture-expired.log 2>&1; then exit 2; fi
grep -Fxq 'Forgejo broker response unavailable' /run/fixture-expired.log
test "$(runuser -u teammate -- git -C /opt/teammate rev-parse refs/remotes/origin/main)" = "$expected"
systemctl stop "$prefix.socket" "$prefix.service"
mv "/etc/dbsctr-forgejo/$instance.valid" "/etc/dbsctr-forgejo/$instance.cred"
systemctl start "$prefix.socket"
compare
printf '%s\n' 'Native system manager, socket activation, encrypted dummy credential, authenticated HTTPS and ref import: passed.'
printf '%s\n' 'Socket access and broker independently refused the other fixture UID.'
printf '%s\n' 'Expired credential refused without ref mutation; valid replacement restored comparison.'

# Switch to one profile and one encrypted source for two exact socket bindings.
systemctl stop "$prefix.socket" "$prefix.service"
git clone -q --bare /opt/git-fixture/seed /opt/git-fixture/example/second.git
git clone -q --bare /opt/git-fixture/seed /opt/git-fixture/example/unlisted.git
mapfile -t bindings < <(/usr/local/bin/python3 -IB - "$format" <<'PY'
import grp
import json
from pathlib import Path
import runpy
import sys

core = runpy.run_path("/usr/local/libexec/dbsctrctl")
profile = core["_forgejo_profile_preview"]({
    "schema_version": 1, "uid": 2101, "controller_uid": 3101,
    "origin": "https://127.0.0.1:18443", "account": "reader",
    "repositories": {f"example/{repo}": {"object_format": sys.argv[1]}
                     for repo in ("repo", "second")},
})
directory = Path("/etc/dbsctr-forgejo")
key = profile["key"]
for name, data in [(key + ".profile", profile["profile"]),
                   (key + ".account", profile["selection"]), *profile["instances"].items()]:
    path = directory / (name + ".json")
    path.write_text(json.dumps(data))
    import os
    os.chown(path, 0, grp.getgrnam("teammate" if name.endswith(".account") else "controller").gr_gid)
    path.chmod(0o640)
print(key)
print(*profile["instances"], sep="\n")
PY
)
[[ ${#bindings[@]} == 3 ]]
key=${bindings[0]}
printf '{"schema_version":2,"origin":"https://127.0.0.1:18443","account":"reader","role":"read","expires_at":%s,"token":"dummy-native-fixture"}\n' "$(($(date +%s) + 300))" |
    systemd-creds --with-key=host --name=dbsctr-forgejo encrypt - "/etc/dbsctr-forgejo/$key.cred"
chmod 0600 "/etc/dbsctr-forgejo/$key.cred"
for instance in "${bindings[@]:1}"; do
    prefix="dbsctr-forgejo@$instance"
    install -d "/etc/systemd/system/$prefix.service.d" "/etc/systemd/system/$prefix.socket.d"
    printf '[Service]\nUser=controller\nGroup=controller\nExecStart=\nExecStart=/usr/local/bin/python3 -I -B /usr/local/libexec/dbsctrctl _forgejo-broker-serve %%i\nLoadCredentialEncrypted=\nLoadCredentialEncrypted=dbsctr-forgejo:/etc/dbsctr-forgejo/%s.cred\n' "$key" > "/etc/systemd/system/$prefix.service.d/fixture.conf"
    printf '[Socket]\nSocketGroup=teammate\n' > "/etc/systemd/system/$prefix.socket.d/fixture.conf"
done
systemctl daemon-reload
for instance in "${bindings[@]:1}"; do systemctl start "dbsctr-forgejo@$instance.socket"; done
runuser -u teammate -- /usr/local/bin/python3 -IB - "$expected" "$format" <<'PY'
from pathlib import Path
import runpy
import subprocess
import sys

core = runpy.run_path("/usr/local/libexec/dbsctrctl")
for name in ("repo", "second", "unlisted"):
    root = Path("/opt/teammate") / name
    root.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    git("init", "-qb", "main", "--object-format=" + sys.argv[2])
    origin = "https://127.0.0.1:18443"
    git("remote", "add", "origin", f"{origin}/example/{name}.git")
    args = core["parser"]().parse_args([
        "begin", "--cycle-id", "fixture", "--context", "test", "--risk", "critical",
        "--delivery-intent", "local", "--plan", "inert.json", "--forge-provider", "forgejo",
        "--forge-origin", origin, "--forge-repository", f"example/{name}",
        "--forge-credential-source", "systemd-broker",
    ])
    forge = core["forgejo_selection"](args)
    assert forge["account"] == "reader"
    identity = {k: forge[k] for k in ("provider", "origin", "repository")}
    try:
        head = core["fetch_forgejo_branch"](root, "origin", identity, "main", forge["account"],
                                            "systemd-broker")
    except RuntimeError as error:
        assert name == "unlisted" and str(error) == "Forgejo broker unavailable", error
        assert not git("for-each-ref", "refs/remotes/")
    else:
        assert name != "unlisted" and head == sys.argv[1]
        assert git("rev-parse", "refs/remotes/origin/main") == head
print("One profile credential served two approved repositories; unlisted repository refused.")
PY

install -d -o teammate -g teammate -m 0700 /opt/native-preflight
runuser -u teammate -- /usr/local/bin/python3 -IB - <<'PY'
import hashlib
import json
from pathlib import Path
import re
import subprocess

root = Path("/opt/native-preflight")
origin = "https://127.0.0.1:18443"
cli = ["/usr/local/bin/python3", "-IB", "/usr/local/libexec/dbsctrctl"]
gates = ("domain behavior spec contract test_driven_implementation refactor "
         "review_integrate release deploy operate maintain_retire").split()
plan = root / "plan.json"
plan.write_text(json.dumps({"profile": "docs/specs/test/PROFILE.md", "gates": {
    gate: ({"applicability": "not_applicable", "reason": "Disposable preflight only"}
           if gate in ("release", "deploy", "operate") else {"applicability": "required"})
    for gate in gates}}))

def git(cwd, *args):
    return subprocess.check_output(["git", "-C", str(cwd), *args], text=True).strip()

def invoke(cwd, *args):
    return subprocess.run([*cli, *args], cwd=cwd, text=True, capture_output=True, timeout=65)

for repo in ("repo", "second", "unlisted"):
    primary, task = root / f"{repo}-primary", root / f"{repo}-task"
    identity = {"provider": "forgejo", "origin": origin, "repository": f"example/{repo}"}
    git(root, "clone", "--no-local", f"/opt/git-fixture/example/{repo}.git", str(primary))
    tip, prior = git(primary, "rev-parse", "HEAD"), git(primary, "rev-parse", "HEAD^")
    git(primary, "remote", "set-url", "origin", f"{origin}/example/{repo}.git")
    git(primary, "update-ref", "refs/remotes/origin/main", prior, tip)
    git(primary, "worktree", "add", "-b", "fixture/preflight", str(task), tip)
    git(task, "branch", "--set-upstream-to", "origin/main")
    manifest = f"docs/initiatives/forgejo-{repo}/MANIFEST.json"
    receipt = invoke(task, "initiative-receipt", "--manifest", manifest, "--slice", "local", "--json")
    assert receipt.returncode == 0, receipt.stderr
    result = invoke(
        task, "begin", "--cycle-id", "fixture-local", "--context", "test", "--risk", "elevated",
        "--delivery-intent", "local", "--base-branch", "main", "--plan", str(plan),
        "--expected-plan-digest", hashlib.sha256(plan.read_bytes()).hexdigest(),
        "--initiative-manifest", manifest, "--initiative-slice", "local",
        "--initiative-digest", json.loads(receipt.stdout)["manifest_digest"],
        "--expected-repository-json", json.dumps(identity), "--forge-provider", "forgejo",
        "--forge-origin", origin, "--forge-repository", identity["repository"],
        "--forge-credential-source", "systemd-broker", "--preflight",
    )
    if repo == "unlisted":
        assert result.returncode and not result.stdout, result
        assert "Forgejo broker unavailable" in result.stderr, result.stderr
        assert git(task, "rev-parse", "refs/remotes/origin/main") == prior
    else:
        assert result.returncode == 0, result.stderr
        preview = json.loads(result.stdout)
        assert re.fullmatch("[0-9a-f]{64}", preview["launch_digest"])
        assert preview["plan"]["base_head"] == tip
        assert git(task, "rev-parse", "refs/remotes/origin/main") == tip
    assert git(task, "rev-parse", "HEAD") == tip
    assert not git(task, "status", "--porcelain")
    status = invoke(task, "status", "--json")
    assert status.returncode == 0 and json.loads(status.stdout) is None
    assert not list((primary / ".git" / "dbsctr" / "cycles").glob("*.json"))

print("Full native preflight issued digests for both approved repositories; unlisted repo denied; no cycles registered.")
PY

# Exercise the administrator reconciler against throwaway files. The transport
# above uses a fixture interpreter override, so do not change its live units.
/usr/local/bin/python3 -IB - <<'PY'
from pathlib import Path
import runpy

core = runpy.run_path("/usr/local/libexec/dbsctrctl")
root = Path("/opt/fixture-reconcile")
base = root / "forgejo"
units = root / "systemd" / "system"
base.mkdir(parents=True)
units.mkdir(parents=True)
initial = {"schema_version": 1, "uid": 2101, "controller_uid": 3101,
           "origin": "https://127.0.0.1:18443", "account": "reader",
           "repositories": {"example/repo": {}, "example/second": {}}}
preview = core["_forgejo_profile_preview"]
first = preview(initial)
credential = base / (first["key"] + ".cred")
credential.write_bytes(b"inert ciphertext placeholder; not used by a unit")
credential.chmod(0o600)
log = []

def apply(value):
    core["_forgejo_profile_apply"](value, base, units, 2101, 3101, "controller",
                                   lambda *command: log.append(command))

apply(first)
files = core["_forgejo_profile_artifacts"](first, base, units, 2101, 3101, "controller")
before = {path: path.stat().st_ino for path in files}
log.clear()
apply(first)
assert [command[0] for command in log] == ["start"]
assert {path: path.stat().st_ino for path in files} == before
changed = preview({**initial, "repositories": {"example/second": {}, "example/third": {}}})
log.clear()
apply(changed)
assert [command[0] for command in log] == ["stop", "stop", "daemon-reload", "start"]
removed, = set(first["instances"]) - set(changed["instances"])
assert not (base / (removed + ".json")).exists()
assert not (units / f"dbsctr-forgejo@{removed}.socket.d" / "90-dbsctr-profile.conf").exists()
assert credential.read_bytes().startswith(b"inert ciphertext")
print("Profile reconciler reapply retained files; removal quiesced old sockets and reused credential.")
PY
