# Native chat review proof

Source contract for `review-proof`, owned by OpenCode Control Plane.
Risk: critical. Modules: ML/AI, Security, Python.
Discovery: [native review](../../../initiatives/dbsctr-moving-base/OPENCODE.md).

## Domain and behavior

The original operator reviews a closed proposal in the originating conversation.
Build prepares the proposal. A qualified native owner must independently attest
the decision; Lifecycle is a consumer. A form answer, message, saved permission,
or session correlation cannot establish operator provenance. The current
OpenCode route has no qualified operator-only proof owner. It must hold with
`review_unavailable`; existing exact launch approvals keep their current semantics.

When a qualified owner is present, the consumer supplies its private decision
reference and the expected binding from the reviewed proposal. The owner reads
the original decision and its current disposition together. Only a verified
approval with the exact binding can proceed to the consumer's own authorization
and registration checks. A repeat read of the same current decision may return
the same binding; it does not reserve or spend another registration. Decline,
revocation, supersession, missing evidence, and disagreement all hold the launch.

## Interface and contract

`integration_coordinator.review_proof.resolve_review_proof(request, *, owner=None)`
is an internal, read-only Python interface. Version 1 binds issuer, purpose
(`reviewed_launch`), original service, conversation, operator, challenge and
proposal digest, along with the decision reference being read. A verified
result binds the owner's decision ID to that request. Request fields are
expectations, never proof. The consumer must obtain its expected values from
its prepared review and select the owner in trusted composition; no request
field, persisted agent receipt, CLI argument, or environment setting selects it.

| Owner read at resolution | Resolver result | Binding exposed |
|---|---|---|
| One current, matching, independently attested approval | `verified` | Yes |
| Matching decline, revocation, or supersession | `declined`, `revoked`, or `superseded` | No |
| No qualified owner, no current observation, unknown version, or malformed evidence | `unavailable` (consumer reports `review_unavailable`) | No |
| Contradictory observations, different reference or binding, or incompatible action and disposition | `conflict` | No |

**Text Equivalent.** The consumer passes a private lookup and expected review
binding to the trusted owner through the resolver. Only a current matching
approval returns a decision ID and binding. Any other result holds without
exposing a binding. Repeat reads do not spend authority.

The owner contract requires a single current snapshot from private native
custody. The owner checks that the review was fully presented, that the
operator-only action followed it, and that the challenge and decision are
unique and current. A cancelled challenge yields no proof. The owner reports
conflicting custody as `core.Conflict` rather than choosing among observations.
Missing evidence returns `None` or raises `core.Unavailable`; read and
decoding failures reported as `OSError` or `ValueError` also become
`unavailable` without exposing failure details. An adapter must translate
its other expected read failures to `core.Unavailable`. This source
interface supplies no live owner, store, network route, or registration
authority. A future consumer must resolve again at its effect boundary, use
its existing exclusive registration claim, and recheck native actor, scope,
permissions and ownership. Do not cache a `verified` result across a restart or
an effect boundary.

Keep references and identity fields in private custody. Public diagnostics
contain outcome codes only. Run controlled-owner fixtures for the exact
binding, all refusals and disposition changes across repeated reads. These
fixtures establish resolver behavior; owner custody and unique consumption
across restart or in-flight cancellation and revocation need separate evidence.
If no independently distinguishable native operator action is available,
reopen issuer design before enabling the route.

## Visual Evidence

Review question: what crosses the owner-to-consumer trust boundary on a decision
read? The outcome table and Text Equivalent above are required for boundary,
interaction, state, and data/trust. Schema is not applicable: no store is added.
Dependency/deployment is not applicable: no live owner or route is installed.
Quantitative is not applicable: no measurement claim. OpenCode Control Plane
updates this view from the resolver and native review contract whenever the
binding, outcomes, or trust boundary change.
