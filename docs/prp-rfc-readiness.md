# PRP research scope and RFC-readiness gates

**Publication update (30 December 2026):** [PRP -02](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) was posted as an individual Internet-Draft. Submission validation passed (one idnits warning and two informational idnits3 comments). This is not an RFC or IETF working-group adoption.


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

## PRP -02 candidate status (30 December 2026)

The current repository candidate is [PRP -02 RFCXML](../draft/draft-kapiyoldas-prp-02.xml). The [active CI #193](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52835754216) completed successfully, including Python regression and PRP -02 RFCXML rendering and linting. Revision -02 was posted to Datatracker on 30 December 2026; working-group adoption has not been established.

| Readiness gate | Evidence | Outstanding issue |
| --- | --- | --- |
| Admission and transition invariants | [Safe coordinator](../src/prp_safe_transition.py) and deterministic tests | Independent physical forwarding evidence and distributed concurrency |
| Unreliable control delivery | [Channel](../src/prp_control_channel.py), [retry](../src/prp_control_retry.py) | Reliable authenticated transport and complete message set |
| Restart and epoch fencing | [Checkpoint model](../src/prp_checkpoint.py) | Trusted epoch authority and complete durable snapshot |
| Recovery journal | [Intent/commit model](../src/prp_wal.py) | fsync, atomic storage, high-water mark, external side-effect atomicity |
| Routing protocol architecture | [Unified vision](prp-unified-routing-vision.md), [PRP -02](../draft/draft-kapiyoldas-prp-02.xml) | Neighbor FSM, transport, inter-AS policy interoperability and scaling |
| External review | Repository draft available | Independent IETF technical feedback and incorporation |

The reference model's VERIFIED phase records two abstract evidence classes; it does not prove their independent provenance. PREPARED recovery conservatively treats target forwarding as possible. The abstract journal refuses ambiguous trailing intents, but it cannot detect loss of a complete trailing record pair. A deployable design MUST NOT authorize new capacity admission on an untrusted or incomplete history.

**Unsubmitted -03 candidate.** The [recovery experiment](prp-recovery-authority.md) models a separately retained witness and one-shot protection with an ingress retirement barrier. The journal alone still cannot detect loss of complete pairs. Storage durability, issuer authentication and independent evidence remain assumptions.

**Next review gate.** Seek independent analysis of the recovery assumptions in [issue 5](https://github.com/bariskapiyoldas/peaceful-routing-protocol/issues/5). The [ingress model](../tests/test_prp_ingress_recovery.py) isolates a lost floor. Establish how observation validity and the protected floor can be provided independently across partitions. The [recovery record experiment](prp-recovery-wire.md) defines seven message types and checks two codecs against shared vectors. The broader routing exchange and reliability are still open. A successful CI check is not an external protocol review.

**Delivery and local-repair evidence.** The [bounded collector and operation-count experiment](prp-recovery-delivery.md) checks 192 transient-loss/order cases as well as permanent loss, invalidated cuts and stale references. The seven record types now have retry and duplicate handling for retirement collection. This does not provide a complete transport or independent observation mechanism. The barrier allocator, trusted stable interval and deployment-scale validation remain open.

**Topology freshness evidence.** The [bounded freshness profile](prp-topology-freshness.md) defines local round-trip challenges and conservative origin/measurement age checks. Its 875-case clock-error grid rejects every truly expired record under the clock assumptions while refusing 118 truly fresh records. Link expiry and clock-assurance failure do not release capacity. Origin authentication, durable version floors and complete routing exchange remain gates.

**Exact selection evidence.** The [multi-metric reduction](prp-exact-selection.md) gives an exact optimum within a configured hop and work bound for the prototype score. The evaluation compares with independent exhaustive enumeration and includes homogeneous complete graphs up to 24 routers. Work units are modeled operations, not measured convergence time. Full forwarding-loop prevention, metric stability and asynchronous failures remain separate research gates.
