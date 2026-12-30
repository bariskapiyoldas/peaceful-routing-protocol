# PRP unified routing development roadmap

**Scope correction:** PRP aims at unified intra-domain, overlay and inter-domain multi-metric routing, drawing from OSPF, IS-IS and BGP. The inter-domain model below is one early component, not the full protocol. See [unified vision](prp-unified-routing-vision.md).

Additional acceptance gates: topology discovery, metric semantics (bandwidth, delay, loss, MTU, utilization, stability), per-traffic-class policy, coordinated safe transitions, overlay/underlay capacity accounting, and comparative evaluation.

This roadmap supersedes the **product direction**, not the historical content, of PRP-00. The published Internet-Draft remains an accurate record of the earlier single-domain experiment.

| Gate | Deliverable | Acceptance | Status |
| --- | --- | --- | --- |
| M1 | Multi-AS reachability model | 3 AS, 6 routers, prefixes, loop rejection, withdrawals, deterministic convergence | Initial model and regression tests added; CI verification pending |
| M1b | Multi-metric path selector | Policy tiers, capacity/MTU constraints, delay/loss/utilization/jitter tests | Prototype and unit tests added; execution verification pending |
| M2 | Protocol framing and sessions | bounded parser, authenticated peers, keepalive/hold timers, replay tests | Not started |
| M3 | Independent processes and forwarding | 6 processes, Linux network namespaces, route install and packets | Not started |
| M4 | Interoperability and resilience | redistribution with BGP, route leaks, origin validation, failover, scale tests | Not started |
| M5 | IETF -01 review | coherent architecture, threat model, deployment and test evidence | Not ready |

## Explicit non-goals of M1

M1 does not implement a network wire protocol, transport authentication, RFC-compatible BGP messages, policy languages, route reflectors, multipath forwarding, persistent RIBs, RPKI, or production routing. The reference model is for falsifiable behavior and design review.

## PRP-00 to PRP-01 migration checklist

- [x] Record new inter-domain routing objective without rewriting published PRP-00.
- [x] Separate inter-domain reachability from optional intra-domain capacity coordination.
- [x] Create an initial six-router, three-AS path-vector model and tests.
- [ ] Validate tests in CI and record exact run link.
- [x] Add initial policy-first multi-metric selector and unit tests (not integrated with reachability yet).
- [ ] Specify per-prefix route grammar, session FSM, transport and timers.
- [ ] Define AS_PATH and origin validation threat model; policy and route-leak protections.
- [ ] Prove or test loop freedom and withdrawal propagation under asynchronous reorder, loss and partitions.
- [ ] Define policy stability and capacity-metric trust boundaries.
- [ ] Build multi-process forwarding lab and measure convergence.
- [ ] Prepare RFCXML -01 **only after** architecture review; user submits to Datatracker.
