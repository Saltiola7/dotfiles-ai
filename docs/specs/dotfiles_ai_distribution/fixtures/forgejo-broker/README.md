# Forgejo comparison broker: administrator handoff

## Optional multi-repository profile

GitHub users need none of these steps. For Forgejo, use the existing dedicated
controller and [installation profile contract](../../features/forgejo-installation-profile.md).
Start from a reviewed commit. Install the pinned client and root-owned broker
and unit templates as described below; verify the host's runtime credential
isolation with an inert credential before enrolling a real one. Do not use a
normal chezmoi apply to perform privileged enrollment.

Prepare a private JSON declaration with `schema_version: 1`, numeric `uid`
and `controller_uid`, canonical `origin`, `account`, and a `repositories`
object keyed by exact `OWNER/REPOSITORY`. Each entry defaults to `main` and
`sha1`; explicitly set `branch` or `object_format` for exceptions.

Use the installed, reviewed `dbsctrctl forgejo-profile-preview --profile PATH`
to obtain the normalized declaration, instance bindings, `key` and `digest`.
This prints private metadata, not credential data. Before the first apply,
enroll one host-bound encrypted credential at `/etc/dbsctr-forgejo/KEY.cred`,
owned by root with mode `0600`. Use the same private native encryption method
as below with the version-2 envelope (`origin`, `account`, `role`, `expires_at`,
`token`, `schema_version: 2`, and no `repository` field).

Use one separately revocable repository-read token per host under a dedicated
non-admin reader account. Verify its server-side grants match the intended
repositories and that the existing token can read the Git HTTPS endpoint.
Keep the operator token separate. The operator can enter the reader token
through a non-echoing local prompt or approve a reviewed encrypted delivery
to the target. Do not put it in Git, shell history, command arguments, logs,
chat, or an agent-wide environment; do not copy another host's ciphertext.

For a persistent enrollment, confirm the lifetime with the operator. The
version-2 envelope requires an integer UTC epoch `expires_at`; the
set-and-forget rollout uses `253402300799` (9999-12-31 23:59:59 UTC) if
Forgejo and local policy permit it. This avoids a recurring broker-imposed
renewal but does not extend a Forgejo expiry or override upstream revocation.
To migrate an existing version-2 enrollment, change only this field in a
root-only in-memory decrypt/re-encrypt operation using the rotation sequence
below; do not issue a new token just to change the local cutoff.

After reviewing the outputs, invoke the installed trusted copy as administrator
with `forgejo-profile-apply --profile PATH --expected-digest DIGEST`. It owns
only that profile's bindings. Existing single-repo instances for a matching
tuple must be retired separately before apply; do not overwrite them.
Apply does not rotate the ciphertext or change permissions at Forgejo. If
apply fails after stopping units or writing files, inspect the affected
profile and units before retrying; do not remove unrelated bindings.

To persist each approved binding across reboots, use the exact instance ID
from the reviewed preview:

```sh
sudo systemctl add-wants sockets.target 'dbsctr-forgejo@INSTANCE.socket'
systemctl is-active 'dbsctr-forgejo@INSTANCE.socket'
systemctl show sockets.target -p Wants --value
```

Substitute the real instance ID for `INSTANCE`. Check that the exact socket
appears in `Wants`; apply starts the socket but does not add this dependency.
Reconcile this boot dependency when changing the allowlist: remove a retired
binding's exact boot link as well as stopping its socket and service. Repeat
the live check after the next operator-approved reboot; a checked dependency
is not evidence that a reboot was tested.

Run the repository's normal preflight as the enrolled login, using
`--forge-credential-source systemd-broker` and the pinned
`/usr/local/libexec/dbsctrctl` if the normal client is older. Keep
`CREDENTIALS_DIRECTORY` unset in the interactive shell. Verify that an
approved checkout returns a launch digest without registering a cycle.
If a Git HTTPS probe redirects an authenticated reader to a password-change
page, inspect that account's first-login flag on Forgejo. With approval,
clear it only for the dedicated service reader using the supported
`forgejo admin user must-change-password --unset READER` command against the
live instance config, then retry with the existing token. Do not weaken
redirect checking or change any human account.

Rotate by stopping the profile's sockets and services, atomically replacing
its one ciphertext, then reapplying the same declaration and checking the
enrolled repos. Revoke at Forgejo to withdraw upstream token access.

### Copy-paste agent prompt

> Walk me through this runbook for a new Forgejo broker host. Ask for the
> target, trusted SSH identity, pinned DBSCTR revision, Forgejo origin and
> reader, exact repositories and refs, and lifetime policy. Check for an
> existing enrollment first and reuse it if healthy. Show the exact proposed
> privilege and provider changes before applying; pause for my sudo approval
> or other interactive step only when needed. Prove inert credential
> isolation before issuing a token. Use a separate read-only token for this
> host and never print it or ask me to paste it into chat. Configure boot
> startup and verify live preflight with `systemd-broker`, without registering
> a cycle. Report separately whether boot was actually tested. Leave GitHub,
> other hosts, and unrelated credentials alone.

## Legacy single-repository enrollment

These source templates are not installed by chezmoi. Do not enroll a real
token until the candidate has passed the disposable systemd fixture and
review required by the [controller isolation contract](../../features/forgejo-controller-isolation.md).

For each authorized teammate, use one distinct non-login controller UID,
with no administrative access. Both account creation and filesystem
installation are host-administrator operations. Install the reviewed
`dbsctrctl` as a root-owned executable at `/usr/local/libexec/dbsctrctl`; keep
its parent directories and the systemd units administrator-writable only.
Install the matching client under the normal managed DBSCTR owner.

For each repository, configure one instance:

1. Compute the instance name from the caller UID, canonical origin,
   repository, read account and full comparison ref using the canonical
   tuple in the contract. The ref for branch `main` is `refs/heads/main`.
2. In `/etc/dbsctr-forgejo`, create root-owned `<instance>.json`, readable
   only by root and the dedicated controller group. Required keys are `uid`,
   `controller_uid`, `origin`, `repository`, `account`, `branch`, and
   `object_format` (`sha1` or `sha256`). `branch` contains the branch name,
   not the full ref. Both UIDs are integers. The directory itself must be
   root-owned, not group/world-writable, and traversable by service users.
3. In the service instance drop-in set `User=` and `Group=` to the dedicated
   controller. In the socket instance drop-in set `SocketGroup=` to a group
   granting the enrolled teammate socket access. The controller still checks
   the connecting UID even when socket file permissions permit connection.
4. Use `systemd-creds encrypt --name=dbsctr-forgejo --with-key=host - OUTPUT`
   with the existing Forgejo envelope provided privately on stdin. `OUTPUT`
   is a temporary file in a root-only staging directory. Keep input out of
   scripts, shell history, logs, environment variables and Git. Install the
   ciphertext atomically as root-owned mode `0600` at
   `/etc/dbsctr-forgejo/<instance>.cred`. The selected Forgejo account and
   token must be read-only and limited to the enrolled repository.
5. Verify the exact systemd instance and groups, reload the system manager,
   and start only the reviewed socket. Run the existing checkout preflight
   with `--forge-credential-source systemd-broker`. A digest is evidence of a
   successful check, not approval to register. No worker may act as root or
   as the controller account.

Rotate by stopping the socket and settling or stopping the service, replacing
the encrypted credential atomically, then starting the socket and verifying a
fresh preflight before retiring the old token. If a token is suspected exposed,
revoke it immediately instead. To withdraw enrollment, stop the socket and
service, revoke the token, and remove only that instance's configuration and
credential. Do not remove the teammate's checkout or DBSCTR records.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary | Required: the trust table in the [controller isolation contract](../../features/forgejo-controller-isolation.md). This runbook installs that boundary and adds none. |
| Interaction | Not applicable: the numbered administrator steps above are the authoritative order, and the agent prompt restates it. |
| State | Not applicable: enrollment state lives in the root-owned declaration and ciphertext and is verified by each preflight. |
| Data/trust | Required: the same trust table. The controller returns Git data to the teammate and never the token. |
| Schema | Required: the profile, account and enrollment JSON shapes listed under the multi-repository profile steps. |
| Dependency/deployment | Required: the ordered steps name every privileged dependency, and the rotation and withdrawal paragraphs close the lifecycle. |
| Quantitative | Not applicable: no measured comparison supports this runbook. |

The distribution maintainer owns this table and its source links; update it
when the isolation contract, the installed file shapes or the step order
change.
