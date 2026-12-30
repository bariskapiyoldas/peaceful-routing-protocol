# Bounded retransmission and conservative recovery

The PRP reference model now distinguishes **delivery safety** from
**eventual progress**. `src/prp_control_retry.py` retries supplied
control messages a bounded number of times over the abstract channel.

## Required invariants

* Every retried message identifies exactly one flow, target, generation
  and coordinator epoch. Mixed identities are rejected before delivery.
* Retransmission MUST NOT synthesize either NEW_FORWARDING or
  OLD_QUIESCENT evidence. The sender must supply each observation.
* Duplicate ACTIVATE and duplicate evidence may be rejected safely.
  A FINISH attempt without both current-generation evidence MUST fail.
* If the coordinator epoch changes, retries for the old epoch stop.
  Recovery proceeds only through reconciliation and fresh evidence.
* After the retry budget is exhausted, the model retains both path
  reservations. It MUST NOT use a timeout as permission to free
  old-path capacity.

## Deterministic regression cases

`tests/test_prp_control_retry.py` covers a dropped quiescence message
followed by successful retransmission, permanently absent evidence,
retry budget exhaustion, stale-epoch rejection, recovery after
reconciliation, and rejection of mixed transition identities.

This is a **simulation of reliable retry behavior over an unreliable
abstract channel**. It is not a timer-driven wire protocol, durable
outbox, forwarding-plane evidence verifier, or proof of liveness under
unbounded packet loss. Safety can be preserved even when progress is
impossible.

Next engineering milestones: an explicit evidence provenance model,
crash-consistent checkpoint format, and a wire-level protocol
specification suitable for review.
