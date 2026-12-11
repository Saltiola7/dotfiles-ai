# Proposed disposable GCP checkout-observer trial

**Deferred after feasibility review.** This records the proposed disposable
Compute Engine trial for the [checkout observer](CHECKOUT-OBSERVER.md).
No VM or boot disk was created. No guest payload, confinement policy or live
hook change was tested.

## Feasibility review: no-go for the current candidate

A local synthetic test kept two processes alive and at least one descriptor
open on the same file throughout. Each process was sampled while the other
held the file. Two consecutive scans saw no holder in either process. Stable
task identities and mount topology cannot establish that separately read
descriptor tables describe the same instant. This was a local sampling test;
the selected RHEL image and confinement policy were not exercised.

| Candidate | Finding |
|---|---|
| Privileged `/proc` scan with a second pass | Broader access helps find positive holders. Neither pass establishes a complete holder-free observation. |
| Filesystem events as a change detector | [Fanotify](https://man7.org/linux/man-pages/man7/fanotify.7.html#BUGS) does not report mapping activity and directory marks are not recursive. Broader marks do not supply a complete record of reference changes or establish who already held references when monitoring began. |
| Freeze tasks during the scan | The [cgroup freezer](https://docs.kernel.org/admin-guide/cgroup-v2.html#core-interface-files) stops processes in the selected cgroup. That requires process control and a separately proven boundary containing all relevant tasks and references. |
| Existing cooperative reservation | Serializes participating operations through removal. It cannot fence ordinary tools or other processes that never take the reservation. |

**Closeout decision:** Defer INT-134 and stop before preparing a payload or
provisioning a guest. A future candidate needs a supported way to prove stable
coverage across the observation or detect relevant changes and answer `unknown`.
Use the continuous-hold handoff as an admission case: `busy` or `unknown` is
acceptable during the handoff; after the final release, the reader must still
demonstrate a complete, confined `idle` on the selected guest. An access boundary
that controls which processes can use a checkout from creation would be a
separate design with different enrollment and compatibility requirements.

## Target and lifecycle

The owner selected an existing GCP project, zone and subnet; bind their exact
identities in the private operation preview rather than publishing machine
inventory here. Pin the verified x86-64 RHEL 10 image by immutable image
identity at deployment, not only by an image family. Use one
small, explicitly selected machine and a 20 GiB auto-delete boot disk. Before
creating anything, verify the previewed instance and disk names are absent, quota and access remain
available, and the project and subnet are the intended ones.

No external IP, service account, SSH access, new firewall rule, production
data, user credentials, or changes to the existing VM. A bounded, reviewed
startup payload drives the experiment; output goes to the serial console.
Verify the image actually runs startup metadata and serial output is readable.
Fail closed if either is unavailable. Metadata and serial logs are not secret
stores. Output only test names, pass/fail/unknown, and non-sensitive version and
digest information; never log process details, tokens, file contents, or
private enrollment.

Set a two-hour maximum runtime with termination action DELETE as a backstop,
and set the boot disk to auto-delete. Deletion is also an explicit cleanup
step on success, failure, cancellation, or timeout. Check the VM, disk, and
operation results directly in the expected project and zone; distinguish a
failed API call from a verified absence. A timeout is not proof of deletion.
The owner pays the actual VM, storage, and RHEL license costs; determine a
reviewable cost estimate before deployment. Automatic termination is not a
replacement for monitoring and verifying deletion.

## Candidate permission boundary

Guest root bootstrap may create only the synthetic users, temporary linked
checkout, candidate service and policy, and test data needed on this
disposable guest. It must not alter the host VM or a production resource.
Keep SELinux enforcing; if the required enforcement or negative tests cannot
be established, the trial is inconclusive or no-go, not a pass.

The proposed reader is a dedicated non-login identity, not the requesting
user, with no network access, no child command execution, and read-only
access restricted to the synthetic enrollment and required process metadata.
`CAP_SYS_PTRACE`, if selected for the candidate, is a broad capability:
it is not itself a read-only or per-user grant. Restrict its bounding and
ambient sets to the reader only and combine it with an explicit SELinux
domain and syscall restrictions. Do not grant it to the user, general
interpreter, shell, `lsof`, or host. No `CAP_SYS_ADMIN`, DAC override,
network capabilities, setuid helper, or system-wide relaxation is assumed.

This is a ceiling for a candidate, **not an exact approved policy**. The
service binary, unit, SELinux policy and syscall filter do not yet exist.
Before guest execution freeze their bytes and digests; review the exact
allowed proc paths, capability and access-vector rules, bootstrap commands,
negative tests and rollback. A policy that cannot independently deny
process control, process memory and environment access, arbitrary filesystem
access, executing children, and network access while retaining required
metadata visibility is a no-go. Do not claim seccomp or SELinux confinement
merely because a unit contains hardening options.

## Acceptance and refusal

1. Start an ordinary-user fixture process outside a disposable linked
   checkout, holding a tracked file. It must be demonstrably unreadable to
   the ordinary client. The reader reports `busy`.
2. Close the file while the same protected process stays alive and the
   target identity remains unchanged. A complete census reports `idle`.
3. Deny reader visibility, change the target or lose the reader. Each reports
   `unknown`; a missing result or test skip is not idle.
4. Cover cwd, deleted-but-open and mapped files, mount and namespace ambiguity,
   and task churn. Separately attempt forbidden process-control, memory,
   environment, arbitrary-file, child-execution and network operations under
   the actual reader identity and policy. Observe the intended denial, not
   simply a missing test tool.
5. Record kernel, image, enforcement, selected identity, capabilities,
   policy and payload digests, and the bounded test outcomes privately.
   A failed or unsupported control blocks hook integration. No cleanup of a
   real checkout is authorized.

## Approval and prerequisites

DBSCTR has verified and recorded delivery of fixture PR #462. That receipt
covers source delivery only. The manifest records the trial and INT-134 as
deferred. The feasibility finding blocked readiness before review of an exact
test payload, permission envelope, startup delivery, cost, cleanup and failure
path.

After those are resolved, use the Initiative's native receipt and Begin
preflight. Approval of its exact launch digest authorizes only the specified
cycle. Before provisioning, separately preview the actual guest payload and
cloud operation with its own exact approval, including the payload digest and
rollback. PAM must remain valid through explicit cleanup; if not, stop before
provisioning. Never infer a live-host activation from this trial.

## Visual Evidence

| Concern | Evidence |
|---|---|
| Boundary and data/trust | Required: target and candidate-permission sections distinguish GCP operator, guest bootstrap, reader, client, and serial output. |
| Interaction and state | Required: numbered acceptance controls distinguish busy, idle, unknown, and failed confinement. |
| Schema | Not applicable: this proposal introduces no persisted protocol or data schema. |
| Dependency and deployment | Required: approval and prerequisites specify fixture, readiness, digest approvals, disposable deployment, and verified deletion. |
| Quantitative | Not applicable: runtime and disk limits are operational bounds, not measured results. |

**Text equivalent:** A separately approved guest runs only synthetic tests;
the reader must prove both visibility and confinement. Uncertainty blocks
integration. Delete and verify the guest and disk regardless of outcome.
