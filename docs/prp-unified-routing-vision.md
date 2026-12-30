# PRP unified routing vision

**Publication update (30 December 2026):** [PRP -02](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) was posted as an individual Internet-Draft. Submission validation passed (one idnits warning and two informational idnits3 comments). This is not an RFC or IETF working-group adoption.


Status: architectural direction and research requirements; not a claim of a working production routing protocol.

## Mission

Peaceful Routing Protocol (PRP) is intended to combine useful properties of OSPF, IS-IS and BGP while computing policy-compliant, capacity-feasible, stable best paths using multiple network metrics. PRP is **not merely a BGP replacement** or a two-router coordination mechanism. It targets intra-domain underlay, overlay/tenant traffic and inter-domain reachability, with appropriate separation of trust and scalability domains.

## Sources of design inspiration (not protocol compatibility claims)

- OSPF / IS-IS: topology awareness, link-state flooding within bounded areas, deterministic shortest-path computation, fast reconvergence and hierarchy.
- BGP: policy control, autonomous-system boundaries, route aggregation, incremental advertisements and Internet-scale reachability distribution.
- PRP: coordinated multi-metric path computation, consistent resource accounting across underlay/overlay, bounded admission checks and stable transitions.

## Candidate path metrics

| Metric | Role | Caveat |
| --- | --- | --- |
| Available bandwidth and link capacity | Hard feasibility and congestion-sensitive ranking | Must account for concurrent moves and measurement freshness |
| Latency / one-way delay | Additive path cost | Avoid unstable selection on noisy samples |
| Packet loss | Reliability/ranking input | Use defined aggregation, measurement confidence and bounded penalty |
| MTU and encapsulation overhead | Hard path feasibility | Evaluate effective packet size on each physical link |
| Link utilization / projected load | Congestion avoidance | Account for old-path reservations during transition |
| Jitter | Optional real-time traffic policy | Needs measurement definition and smoothing |
| Reliability / availability | Optional long-horizon policy | Historical evidence must not be confused with guaranteed availability |
| Administrative policy / trust | Hard eligibility and preference tiers | Never override policy for a lower numeric score |
| Hop count / AS path | Loop avoidance, tie-break and inter-domain constraint | Not an interchangeable numeric proxy for delay |
| Stability / change cost | Hysteresis and dampening | Prevent route flapping without blocking urgent failure repair |

No single arbitrary weighted sum is universally best. PRP should define **policy and feasibility gates first**, then traffic-class-specific metric profiles with normalized units, deterministic tie-breaks and explicit anti-oscillation behavior. A single route cannot be optimal for all applications.

## Functional architecture

1. **Reachability and adjacency:** authenticated peers, neighbor lifecycle, prefix advertisements/withdrawals and failure detection.
2. **Topology and path information:** link-state-like dissemination within bounded areas; path-vector-like policy exchange between ASes; hierarchy and summarization.
3. **Unified path computation:** select authorized candidates using link and path constraints, traffic class, current measurements, available capacity and deterministic ordering.
4. **Peaceful coordination:** avoid concurrent ingress moves that oversubscribe shared physical resources; reserve old capacity until independent release evidence.
5. **Routing and forwarding state:** Adj-RIB, Loc-RIB and FIB adaptation, transaction/recovery semantics, observability and rollback.
6. **Security and scaling:** origin validation, loop prevention, trust boundaries, bounded state, route leak prevention and resilience to malicious or missing metrics.

## Scope boundaries

- No Internet-wide synchronous snapshot or unanimous vote is required for basic reachability. Coordination remains local to a bounded domain/group.
- Cross-AS bandwidth and loss measurements cannot be assumed trustworthy. Policy, privacy and measurement provenance need explicit models.
- Underlay and overlay traffic must not be double-counted. Physical link constraints apply after encapsulation expansion.
- PRP-00 remains a historical single-domain experiment. The [PRP -02 repository candidate](../draft/draft-kapiyoldas-prp-02.xml) describes the broader architecture and candidate capacity-safe transition rules; revision -02 was posted on Datatracker on 30 December 2026.
- Current `src/prp_interdomain.py` is **only one reachability research component**; it does not implement this full vision.

## Performance-first architecture and measurement contract

Fast recovery is a first-class requirement, but no measured millisecond convergence claim is made yet.

1. **Protection preparation (slow path):** precompute an edge-disjoint alternate path, check MTU and reserve additional capacity. The bounded research implementation is in src/prp_fast_protection.py.
2. **Local failure reaction (fast path):** a local link-failure signal selects an already armed backup using constant-time dictionary lookup, without waiting for HELLO timeout, LSDB flooding or fresh path enumeration. Hardware FIB switching is not implemented.
3. **Network-wide repair (slow path):** update the LSDB, recompute routes, and coordinate release of old-path reservations after independently verified evidence.
4. **Fallback:** if no protected backup was armed, fail closed instead of exceeding capacity.

**Performance metrics:** separately report detection latency, protection lookup latency, forwarding switchover latency, packet-loss window, global reconvergence, message/byte overhead, memory per router, backup reservation overhead, and path stretch. Report median/p95/p99 under defined fault injection and compare against appropriate OSPF/IS-IS/BGP and fast-reroute baselines. Simulated logical rounds are not hardware timing evidence.

**Safety limits:** edge-disjoint backups protect a single primary-edge failure, not shared-risk groups or arbitrary concurrent faults. Pre-reservation consumes capacity. Authenticated triggers, backup invalidation on topology changes, coordinator restart, and actual FIB installation remain open.

## Engineering gates

**G1:** Define metric semantics, units, feasibility rules, traffic classes, freshness and confidence. Initial [metric-profile research specification](prp-metric-profiles.md) and [Python selector](../src/prp_multimetric.py) added; an optional fail-closed round-based freshness gate is implemented; authenticated measurement provenance and confidence remain open.

**G2:** Specify intra-domain topology distribution, inter-domain policy/reachability and their boundaries. An initial bounded, deterministic simple-path enumerator (`src/prp_topology.py`) now consumes an explicit directed topology snapshot and feeds the multi-metric selector. It is **not** link-state flooding, a neighbor protocol, or distributed convergence.

**G3:** Demonstrate six-router / three-AS prefix convergence and failures, then multi-metric path selection on a topology with competing traffic demands. The separate in-process inter-domain model and intra-domain topology selector are prototypes; integrating them into a common RIB and multi-ingress admission remains open.

**G4:** Demonstrate coordinated admission and safe transition across multiple ingresses without double-counting overlay/underlay demand. Initial implementation: `src/prp_transition.py` provides a serial, single-coordinator make-before-break reservation model with per-flow generation fencing and explicit evidence-gated release. `src/prp_experiment.py` composes HELLO/LSDB failure reconvergence with this transition model. The experiments do **not** implement authenticated evidence, durable reservations, concurrent coordinator replicas, underlay/overlay accounting or real FIB operations.

**G5:** Implement authenticated transport, real forwarding, restart recovery, adversarial tests and performance comparisons against OSPF/IS-IS/BGP baselines.

**G6:** PRP -02 RFCXML is prepared and [CI #193](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52835754216) passed. External technical review, message-level interoperability semantics, and author-led Datatracker submission is complete; independent technical review remains a separate gate.
