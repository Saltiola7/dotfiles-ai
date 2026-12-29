# SWARM-VIEW-001 — Read a consistent Swarm snapshot

`relay_view.read_initiative` groups decisions for a selected grant and
reports the evidence each owner needs. It checks the journal generation,
service identity and optional control tip before returning a page. A read
cannot launch work, change permissions, acknowledge a decision or release
a claim. See the [snapshot contract](../../../initiatives/dbsctr-moving-base/OPENCODE.md#read-a-consistent-snapshot-without-waking-workers).

## Visual Evidence

| Observation | What the reader returns |
| --- | --- |
| The journal or control tip changes during a read | Withhold the mixed page. Start a fresh read. |
| The queue is verified but a turn is missing | Keep the queue and mark the turn unobserved. |
| Archived revisions exceed the remaining record budget | Keep the verified queue and exclusions. Flag the omitted history. |
| A decision spans notice windows | Show the count for this window. Leave the full count unknown. |

**Text Equivalent.** A page describes one generation. Missing observations
stay unknown. They cannot establish a free target, successful delivery or
permission to act.

**Quantitative evidence:** The counts below describe test coverage.
This change makes no performance comparison.

Gate Commit `2d6ffd20` includes 34 new reader cases. On Python 3.14,
453 distinct protected cases passed. The installed V2 CLI also passed
the isolated Worktrunk permission test. The two historical policy cases
need a separate 2.0.21 core selection and have no qualification result.

Delivery targets a draft PR to `main`. The enrolled caller supplies the
read interfaces. Production wiring and paired Linux activation remain
separate. Recovery uses the previous reader and its Initiative interfaces
together. No journal migration, service restart or live configuration
change is required.
