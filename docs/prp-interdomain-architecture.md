# PRP inter-domain routing component (working design)

**Parent vision:** [Unified PRP routing](prp-unified-routing-vision.md). This document specifies one inter-domain component, not the full protocol. PRP also targets OSPF/IS-IS-like intra-domain topology dissemination and a [multi-metric path engine](prp-metric-profiles.md).

Status: **research design, not implemented Internet-scale routing, not an IETF standard**. This document proposes a direction for PRP after the published `draft-kapiyoldas-prp-00`. That published revision remains immutable.

## Objective and boundaries

PRP aims to become a stand-alone inter-domain routing control plane capable of exchanging IP-prefix reachability across autonomous systems without requiring BGP for the PRP-to-PRP portion. The first milestone is a small, explicitly configured, multi-AS lab; Internet-scale deployment and BGP replacement are not claimed.

The initial PRP-00 snapshot-wide capacity coordinator is **not** the global routing mechanism. Global consensus over all prefixes, demand measurements, and ASes would not scale or survive normal partitions. PRP inter-domain reachability uses **local, asynchronous path-vector updates**. Optional capacity-aware coordination remains scoped to a single administrative domain or small consented group, and cannot veto basic reachability or withdrawals.

## Design principles

1. **Policy before optimization.** Local import/export policy controls which routes can be learned, selected and advertised. Capacity metrics never override explicit policy.
2. **Per-prefix path vector.** Advertise destination prefix, origin AS, AS path and next-hop neighbor. Reject paths containing the receiving router's own AS; do not treat this as protection from every route leak.
3. **Withdrawals and failure handling.** Neighbor failure withdraws routes learned from that neighbor; select a feasible alternate and propagate changes. Avoid global coordination in this process.
4. **Stable and bounded state.** Finite message lengths, explicit limits on prefixes, attributes and neighbors; monotonic session epochs and sequence checks for replay resistance in a future transport profile.
5. **Security is a protocol requirement.** Authenticated peer identities, integrity, replay protection, origin validation, route-leak prevention, and DoS limits need explicit designs. HMAC lab exchange in PRP-00 is not a secure inter-AS transport.
6. **Deployability.** Define an eventual Linux RIB/FIB adapter, policy configuration, observability, and controlled redistribution with BGP. None is currently delivered by the reference model.
7. **No unverified performance claims.** Compare convergence, churn, control traffic and policy behavior with BGP only after reproducible measurements.

## Proposed control-plane components

- **Neighbor session:** configured peer identities, AS numbers, HELLO/KEEPALIVE, hold timer, restart handling, capability negotiation and secure transport (wire profile TBD).
- **Reachability exchange:** ANNOUNCE and WITHDRAW per prefix; route attributes and deterministic canonical encoding (wire format TBD).
- **Routing databases:** Adj-RIB-In, Loc-RIB and Adj-RIB-Out, separate from installed forwarding state.
- **Selection:** validate policy and loop freedom, prefer locally configured preference, then shorter AS path, then stable deterministic tie-break. This is an *initial lab policy*, not a globally optimal or fully specified production algorithm.
- **Optional Peaceful Path Engine:** local capacity-aware ranking within equal policy tiers, plus bounded safe transitions when measured inputs are sufficiently fresh. Failure must degrade to safe reachability, not indefinite outage.
- **Forwarding adapter:** route programming and reconciliation; in the first milestone this is a simulated RIB, **not** kernel forwarding.

## State machine (proposed, not yet wire-implemented)

`Idle -> Connect -> OpenSent -> OpenConfirm -> Established`. Session reset withdraws learned routes; restart behavior, timer constants and capability negotiation remain open. Do not assume these names establish BGP compatibility.

## Lab topology and acceptance gates

```text
    AS 65001             AS 65002             AS 65003
  R1 ----- R2 -------- R3 ----- R4 -------- R5 ----- R6
   \___________ optional alternate peering __________/
  10.1.0.0/24                              10.3.0.0/24
```

Milestone M1 (in-process model): at least six routers, three ASes, two originated prefixes, ANNOUNCE/WITHDRAW, loop rejection, policy filtering, and deterministic reconvergence after a link/session failure. **Implemented in `src/prp_interdomain.py` as a bounded model with unit tests**, not as a socket protocol.

Milestone M2: authenticated neighbor sessions, explicit message grammar, bounded input parsing, sequencing, route refresh and transport fault injection.

Milestone M3: independent processes, FIB installation, multi-AS topology with packet forwarding and measurable failover.

Milestone M4: BGP interoperability via explicit redistribution gateway, route leak/origin checks, large-scale churn and adversarial tests.

## Open questions for IETF review

- Which properties distinguish PRP from BGP's existing policy-driven path-vector routing beyond the optional capacity module?
- Can capacity-sensitive attributes be trusted across AS boundaries without leaking private traffic or incentivizing false advertisements?
- How are route origins and AS paths validated? What is the security and trust model?
- How does PRP avoid oscillation and policy disputes? Which guarantees are achievable without globally consistent state?
- Should the architecture be split into an inter-domain reachability draft and a scoped capacity-coordination extension?

## Publication and compatibility

`draft-kapiyoldas-prp-00` describes a single-domain coordination experiment and is already public. It is not retroactively reinterpreted as a complete BGP alternative. A future `-01` should explicitly declare the architectural scope change, preserve historical references, and only claim mechanisms supported by specification and tests. Do not submit a new revision until the new protocol's threat model and interoperability assumptions are reviewed.
