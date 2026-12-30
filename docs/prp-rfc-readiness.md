# PRP research scope and RFC-readiness gates

## Primary design objective

Peaceful Routing Protocol (PRP) is an experimental proposal to combine
**fast local failure recovery** with **capacity-safe transitions**. A backup
path MUST NOT be considered eligible for local protection unless its
additional capacity has been reserved under the defined admission model.
A previously active path's reserved capacity MUST NOT be reused until
the protocol has sufficient release evidence.

This is a research objective, not a demonstrated performance or safety claim.

## Scope before RFC consideration

Real-network testing is **not a milestone or exit criterion** before RFC
consideration. Do not block IETF technical review on physical routers,
Linux kernel FIB programming, network namespaces, BFD deployments, or
hardware packet captures. Existing localhost UDP experiments are optional
exploratory artifacts, not protocol acceptance criteria.

Prioritize:
1. Normative state machines for path reservation, arming, triggering,
   verification, release, abort and recovery after restart.
2. Explicit invariants for link capacity, shared-edge accounting,
   non-overlapping grants, and old-path release evidence.
3. Bounded local-repair work and precomputed backup eligibility; distinguish
   modeled control-plane complexity from physical convergence latency.
4. Deterministic model checking / exhaustive small-state exploration and
   adversarial simulations: simultaneous failures, lost or reordered
   messages, stale epochs, partitions and coordinator crashes.
5. Reproducible reference implementation, regression tests, counterexamples,
   threat model, interoperability semantics and Internet-Draft text.

## Safety invariants (candidate requirements)

**INV-CAP:** For every directed link, exogenous load plus reservations for
all potentially forwarding paths MUST NOT exceed configured capacity.
Shared edges of one transitioning flow count once, not twice.

**INV-ARM:** A backup MUST NOT be armed without a valid capacity grant
covering every additional edge required by the backup.

**INV-OLD:** Old-path capacity MUST remain reserved while old-path
forwarding can still occur; timeout alone is not release evidence.

**INV-EPOCH:** Stale or replayed transition grants and failure signals
MUST NOT modify current forwarding or reservation state.

**INV-FAIL:** Loss of coordinator reachability or ambiguous transition
evidence MUST NOT silently free reservations or authorize unsafe reuse.

**INV-REPAIR:** Local failure reaction MUST select only a previously
eligible backup; new admission or full topology search is not required
on the critical failover path.

These are *proposed properties to prove*, not claims that the current
implementation already enforces them in all failure modes.

## RFC-readiness gates

- Every MUST-level safety property has a formalized state transition,
  executable invariant checker and documented counterexample coverage.
- Protocol messages, epochs, idempotency, failure evidence and
  coordinator recovery are unambiguous and internally consistent.
- Comparative deterministic experiments distinguish safety and control
  operations from real-world wall-clock performance.
- Security Considerations, Manageability Considerations, limitations and
  deployment assumptions are explicit.
- External IETF review and feedback are incorporated.

**RFC publication is decided by the IETF process, not by a local test
checklist.** An Internet-Draft can be discussed and revised without
real-network tests, but reviewers may still request implementation or
operational evidence.
