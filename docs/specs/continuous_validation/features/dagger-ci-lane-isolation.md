# Dagger CI Lane Isolation Proof and Privilege Hardening

Status: Ready for Build on 2026-12-25 (`INT-001`..`INT-005`) for initiative
[`ci-lane-isolation`](../../../initiatives/ci-lane-isolation/README.md), slice
`ci-lane-isolation` (context `continuous_validation`, risk `elevated`, delivery
`draft_pr`). It closes launch prerequisite **H** of the
[Dagger CI cutover](dagger-ci-cutover.md): the privilege-hardening plan must exist,
and its controls be verified, before the cutover slice launches.

## Problem, Goals, and Non-Goals

Every Dagger partition and the `contracts` check run with root capabilities on
the exec, because the evidence sandbox needs a user namespace that the engine's
filter otherwise refuses. The lane then becomes an ordinary user, `runner`,
before its first test. Two facts were never established on a real executor:

1. `runner` held passwordless sudo so that it looked like the hosted runner.
   Test code could therefore become root inside the container.
2. No record showed what that root, or the container's own root identity, can
   reach outside the container.

- **Goals:**
  1. Remove the lane user's path to root inside the container (INT-002).
  2. Add the `lane-isolation` check, which records a closed
     `LaneIsolationProof` (INT-001), runs on the managed executor and inside
     `full` (INT-003), and fails closed.
  3. Write the privilege-hardening plan with the cutover's explicit exception
     list (INT-004).
- **Non-Goals:**
  - The hosted runners' steps, branch protection, `.github/workflows/test.yml`
    and which partitions run in capability mode.
  - Binding the proof into published `#453` decisions (INT-005), the status
    publisher and the three verifiers.
  - Moving the executor into a virtual machine. That is a later hardening
    decision; the mandate allows either topology.

## Lane privilege model

| Identity | Capabilities | Path to root | Reaches |
|---|---|---|---|
| Container root: exec start, preparation, sweeps | The full set, inside the container's user namespace only | It is root | The container, the staged tree, the snapshot and the cache volumes; one host identity, the executor's |
| `runner`, the lane user | None in the inheritable, permitted, effective, ambient and bounding sets | None: locked account, no sudoers rule, empty bounding set | Its home, its copy of the staged tree, the scratch volume |
| Developer, publisher and coordinator accounts | Not present in the container | Not present | Never mounted and never reachable |

**Text Equivalent:** Root inside the container is root of one unprivileged host
account and of nothing else. The lane user is an ordinary user with no way to
become root. No developer, publisher or coordinator identity or credential
exists inside the container.

The lane no longer mirrors the hosted runner's passwordless sudo. The owner
decided this on 2026-12-25: no test invokes sudo, and a test that needs root
now fails where it runs instead of silently running as root.

## Isolation proof

`DotfilesCi.lane_isolation()` runs in the same capability mode and through the
same lane entry as the partitions. It runs the root facts as the exec's root
before the entry drops to the lane user, and the lane facts as `runner` after
the existing gates. It writes one canonical JSON record and exits non-zero,
naming the first failed fact, when any required fact is false or cannot be
established. A probe that cannot run counts as a false fact.

| Fact | Established as | Holds when |
|---|---|---|
| `root_maps_to_one_host_identity` | root | `uid_map` maps container uid 0 to exactly one host uid, and no map line covers a developer account |
| `no_host_homes` | root | No home directory other than the lane user's exists |
| `no_engine_or_virtualization_sockets` | root | No container-engine, orchestration or virtualization socket is present |
| `no_host_devices` | root | `/dev` holds no block device and no memory or virtualization device |
| `mounts_are_the_staged_set` | root | Every mount outside the container's own root filesystem is the snapshot, the staged tree, the dependency cache or the scratch volume |
| `no_credentials` | root and `runner` | No credential-bearing environment variable and no forge, SSH, netrc or Git credential file is present |
| `lane_user_holds_no_capability` | `runner` | The existing gate, extended to the bounding set |
| `evidence_sandbox_opens` | `runner` | The existing sandbox gate passes |
| `lane_user_cannot_become_root` | `runner` | `sudo -n` fails or sudo is absent, the account is locked, and every setuid-root program belongs to the image's package database and verifies unmodified |
| `staged_tree_has_no_git` | `runner` | No `.git` exists in the staged tree or the snapshot |
| `no_other_human_identities` | `runner` | Only `root` and `runner` can log in |
| `lane_user_cannot_read_root_secrets` | `runner` | The shadow file and root's home are unreadable |
| `capability_gate_refuses_a_retained_capability` | `runner` | Negative control: the gate exits 3 for a status file that holds one capability |

The record is `{schema_version: 1, check, profile, platform, identity, facts,
ok, digest}`. `identity` carries `run_id`, `attempt` and `snapshot_sha256`. Each
fact holds `ok` and a short `detail`. A detail holds names and counts, never
file contents, tokens, environment values or host paths.

`profile` is a closed argument with two values. `workstation` is the default
and requires every fact; it is the only profile that may support a
`local-owner-podman` execution. `hosted` is what the advisory x86 nightly
passes; it requires the lane facts, `no_credentials`, `staged_tree_has_no_git`
and `no_host_homes`, and records the rest for adjudication. A hosted run is
advisory and is never ignored: a failed hosted fact is adjudicated before the
next nightly.

## Behavior

1. **Given** the qualified image, **when** the lane entry runs, **then** `runner`
   holds no capability in any set, including the bounding set, and the
   evidence sandbox still opens for it.
2. **Given** `lane-isolation` on the managed executor with every required fact
   true, **when** it finishes, **then** it exits 0 and its evidence directory
   holds the record with a valid digest.
3. **Given** any required fact false or not establishable, **when** the check
   finishes, **then** it exits non-zero and names the fact.
4. **Given** `full`, **when** it runs, **then** `lane-isolation` runs with the
   partitions and `full` fails when it fails.
5. **Given** a test that needs root in the lane, **when** it runs, **then** it
   fails visibly. No exception is added without an escalation record in the
   Parity contract.

## Privilege-hardening plan

`docs/initiatives/ci-lane-isolation/PRIVILEGE-HARDENING.md` is the plan the
cutover requires. Each section points at its evidence.

1. **Privileges per step.** Each Dagger check step and the host privilege it
   needs, from the capability census and the escalation records.
2. **Who may run each.** Owner commits and owner pull requests on the
   workstation; forks and other actors on hosted execution only.
3. **Isolation from the publisher and coordinator.** Separate operating-system
   identities, none present in the container, and the `workstation` record from
   the managed executor.
4. **Resource limits.** The CI user's slice weights and memory bounds, the
   storage budget and floors, and one expensive execution at a time, with the
   values observed on the executor on 2026-12-25: `CPUWeight=50`,
   `IOWeight=50`, `MemoryHigh` 7 GiB and `MemoryMax` 9 GiB.
5. **Recovery.** Start after reboot, verified stop under pressure, and
   single-writer relocation and recovery.
6. **Residual risks and owners.** The shared host kernel; outbound network
   from the lane; publisher and coordinator identities and the publisher's
   credential not yet provisioned; the proof still a supplied value until
   INT-005's follow-on slice; the staged lane's named history-dependent skip.
7. **Explicit exceptions.** Each with its reason and owner, for confirmation
   at the owner protection review:

| Exception | Why it remains | Owner |
|---|---|---|
| Partitions 0 to 7, `contracts` and `lane-isolation` run with root capabilities on the exec, and the engine's syscall filter is lifted for them | The evidence sandbox needs a user namespace; the capabilities hold inside the container's user namespace only | Validation owner |
| The systemd boot and `systemd-creds` suites stay on hosted x86 Actions | Dagger has no PID-1 systemd | Distribution owner |
| The staged lane skips the one history-dependent test | A staged tree has no Git metadata; the hosted lane still runs it. Owner decision pending at the cutover review | Validation owner |

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | The lane privilege model table states which identity reaches what. |
| Interaction | `not_applicable` | One check writes one record; no sequence changes. |
| State | `not_applicable` | The record is immutable and carries a digest. |
| Data/trust | `required: table` | Each proof fact names the identity that establishes it. |
| Schema | `not_applicable` | One closed record; no wire format is shared until INT-005. |
| Dependency/deployment | `required: Initiative DAG` | H precedes the owner protection review and the cutover in the [delivery DAG](../../../initiatives/dagger-ci-cutover/README.md#delivery-dag). |
| Quantitative | `not_applicable` | The proof holds boolean facts; no measured comparison is claimed. |

**Text Equivalent:** The coordinator reads a `workstation` record from the
managed executor before the cutover review. Root inside the container maps to
the executor's host identity alone, the lane user cannot become root, and no
credential, socket, device or foreign home is present.

## Risks and Validation

- **Risk (`elevated`):** Removing sudo and emptying the bounding set may break
  a test that relied on either without saying so. Such a test fails where it
  runs and is adjudicated; it is not exempted silently. An empty bounding set
  must not stop the evidence sandbox from opening. If it does, stop and report.
- **Risk:** A probe that errors could pass as "not found". Every probe that
  cannot run is a false fact.
- **Validation:** the module and executor-command tests written first, the
  contract tests that pin the Parity text, and `ty check`. Then the operator
  runs `lane-isolation` and `full` on the managed executor, and the
  coordinator records `deploy`, `operate` and `maintain_retire` from the
  evidence.
