# PRP evidence-gated capacity-safe fast recovery

> The requirements below apply to the candidate capacity model. PRP-08 route selection does not reserve link capacity. See the [scope of the routing study](prp-architecture.md).

## Normative candidate transition machine

This document proposes protocol requirements; the Python implementation is
a deterministic **single-writer research model**, not a distributed protocol.

| State | Allowed action | Next state | Reservation effect |
| --- | --- | --- | --- |
| active | PREPARE(target) with successful admission | prepared | hold union(old,target) |
| prepared | CANCEL | active | release target-only reservation |
| prepared | ACTIVATE | activated | hold union(old,target) |
| activated | NEW_FORWARDING evidence | activated | no release |
| activated | OLD_QUIESCENT evidence | activated | no release |
| activated | both independent evidence types | verified | no release |
| verified | FINISH | active on target | release old-only reservation |
| any transition | coordinator restart | fenced | preserve union reservations |

A transition MUST be bound to flow, generation and coordinator epoch.
A late or duplicate operation MUST NOT authorize release of old capacity.
Cancellation after activation MUST be rejected because forwarding may
already have changed. A restart MUST retain conservative reservations;
recovery requires explicit reconciliation, not a timeout-based release.

### Safety invariants

- **CAPACITY:** exogenous link load plus the sum of reservations for all
  potentially forwarding paths MUST be no greater than link capacity.
- **UNION:** the same flow traversing an edge in both old and new paths
  is charged only once.
- **ARMING:** activation is permitted only with a live prepared grant.
- **RELEASE:** old-only edges are freed only after both evidence classes
  have been verified and the transition is finalized.
- **FENCING:** stale grant generations or coordinator epochs cannot mutate
  the current transition.
- **FAIL-CLOSED:** a restart or missing evidence preserves capacity holds.

### Bounded local repair

Preparation and candidate evaluation occur before failure. The critical
failure-reaction path MUST select an already reserved backup without
performing a topology-wide search or fresh capacity admission. This is
a control-plane algorithmic requirement, not a physical latency claim.

### Executable exploration

`src/prp_safe_transition.py` implements the state machine.
`tests/test_prp_safe_transition.py` covers successful transition,
cancel-before-activation, double admission, epoch fencing and 1,296
deterministic sequences of four actions from six possible events.
The exploration asserts capacity safety after every accepted or rejected
operation, and continued old-path reservation after activation.

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

**Important evidence boundary:** `Evidence` is an in-memory assertion
supplied by the test caller, not an authenticated independent observation.
The implementation cannot yet establish whether forwarding actually
stopped, or survive restart with durable reservations. The exhaustive
search is bounded to a small topology, one transitioning flow and event
sequences of length four; it is not a general proof. Multi-writer
coordination, partial failures, authenticated attestations, persistence,
idempotency and reconciliation remain open protocol design requirements.

No real-network test, FIB integration or physical-router lab is required
as a pre-RFC research milestone. IETF reviewers may nevertheless request
additional evidence before publication.
