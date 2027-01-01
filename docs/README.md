# PRP documentation guide

**Barış Kapıyoldaş** · Protocol designer and author

Start with the [architectural answers](prp-architecture-response.md) and the [comparison plan](prp-comparison-plan.md). PRP-09 is the published individual Internet-Draft. The laboratory studies do not establish a need to replace deployed routing protocols. The [revision 09 text](../draft/draft-kapiyoldas-prp-09.txt) states the problem, hypotheses and scope following architectural review.

## Current routing work

- [Post-publication evidence and research plan](prp-post09.md)

- [Revision 09 evidence and outstanding questions](prp-rfc-review.md#revision-09) · [Published RFCXML](../draft/draft-kapiyoldas-prp-09.xml)

- [Peaceful Routing Protocol (PRP)](../README.md)
- [Peaceful Routing Protocol history](../CHANGELOG.md)
- [Architectural justification for PRP](prp-architecture-response.md)
- [Ordered forwarding updates compared with the local delay](prp-ordered-fib.md)
- [Failure recovery: PRP and FRR on Linux](prp-exit-lab.md)
- [Does the experiment require a new routing protocol?](prp-architecture.md)
- [PRP experimental publication review](prp-rfc-review.md)
- [PRP reference implementation and laboratory guide](prpd-lab.md)
- [Can an ingress policy reproduce the PRP load decision?](prp-policy-transfer.md)
- [Transient forwarding loops during an exit change](prp-boundary.md)
- [SPF scheduling during an exit change](prp-spf-timing.md)
- [Exit changes across multiple internal paths](prp-spf-stress.md)
- [Existing-protocol comparison plan](prp-comparison-plan.md)
- [Forwarding exposure by class](prp-class-repair.md)
- [Internet-Draft sources](../draft/README.md)
- [PRP experimental evaluation and publication readiness](../draft/protocol-readiness-matrix.md)
- [PRP-08 normative review — packet transport and replay](../draft/prp-08-normative-review.md)

## Earlier design and prototype records

The [historical diagram](prp-architecture.svg) and the design notes below describe earlier research objectives. Milestone dates, implementation status and version numbers refer to their original experiments. The v0.x series is distinct from Internet-Draft revision numbers and packet versions.

- [Exact multi-metric selection with a bounded work budget](prp-exact-selection.md)
- [PRP -02 — External technical review packet](prp-external-review-02.md)
- [Inter-domain routing component and its boundaries](prp-interdomain-architecture.md)
- [Inter-domain routing decisions](prp-interdomain-roadmap.md)
- [PRP metric profiles and path selection (research specification)](prp-metric-profiles.md)
- [PRP profile 1 experiments](prp-profile-1.md)
- [Bounded topology and metric freshness](prp-topology-freshness.md)
- [Historical unified routing proposal](prp-unified-routing-vision.md)
- [PRP v6 experimental wire profile](prp-wire-v6.md)
- [PRP v0.1 — Shared Path Selection Experiment](v01.md)
- [PRP v0.2 — Transition Capacity in Distributed Path Selection](v02.md)
- [PRP v0.3 — Neighbor-to-Neighbor Control Plane](v03.md)
- [PRP v0.4 — Single Transit Router Failure](v04.md)
- [PRP v0.5 — Failure Recovery by Sequential Capacity Release](v05.md)
- [PRP v0.6 — Safe Plan Execution](v06.md)
- [PRP v0.7 — Authenticated UDP Laboratory](v07.md)
- [PRP v0.8 — Packet-Delivery-Based Capacity Check](v08.md)
- [PRP v0.9 — Coordinator handover and restart verification](v09-handover-test-plan.md)

## Capacity, handover and recovery experiments

These studies use separate models of reservations, evidence and coordinator failure. Their guarantees do not automatically apply to PRP forwarding. The TEAS Internet-Draft is a separate work.

- [E01–E09 evidence matrix: implementation coverage audit](evidence-matrix-coverage.md)
- [Authenticated local fast-failure notification](prp-authenticated-failure.md)
- [Bounded retransmission and conservative recovery](prp-bounded-retransmission.md)
- [PRP canonical-state safety exploration](prp-canonical-state-exploration.md)
- [PRP evidence-gated capacity-safe fast recovery](prp-capacity-safe-recovery.md)
- [Crash recovery: versioned coordinator checkpoint](prp-checkpoint-recovery.md)
- [PRP control delivery: reordering, loss and replay](prp-control-delivery-safety.md)
- [PRP coordinator fencing and recovery contract](prp-coordinator-fencing-contract.md)
- [PRP epoch reconciliation and safe fast recovery](prp-epoch-reconciliation.md)
- [PRP Fast Recovery: event-driven design and measurement boundaries](prp-fast-recovery.md)
- [PRP independent-process UDP fast-recovery milestone](prp-process-lab.md)
- [PRP recovery authority and local repair](prp-recovery-authority.md)
- [Bounded recovery-record collection](prp-recovery-delivery.md)
- [Experimental recovery record, version 1](prp-recovery-wire.md)
- [PRP two-flow bounded safety exploration](prp-two-flow-safety-exploration.md)
- [PRP localhost UDP recovery experiment](prp-udp-lab.md)
- [PRP write-ahead recovery: bounded reference model](prp-write-ahead-recovery.md)
- [Capacity reuse after coordinator handover](teas-02-review.md)
- [A packet check on the sliding-window example](window-replay.md)
- [PRP and existing PCEP mechanisms: design gap analysis](../draft/pcep-gap-analysis.md)

## Research archives and methods

These dated materials preserve the original experiments and submission context. The [article repository](https://github.com/bariskapiyoldas/evidence-aware-admission) contains the standalone reproduction procedure. Numerical results from one workload should not be carried over to another.

- [Capacity baseline experiment — analytical prototype](../research/README.md)
- [Evidence-aware network recovery — reproducibility artifacts](../research/evidence-aware-admission-2026-12-30/README.md)
- [When Is Old-Path Capacity Safe to Reuse? Evidence-Aware Admission During Network Recovery](../research/manuscript-review-anonymous.md)
- [When Is Old-Path Capacity Safe to Reuse? Evidence-Aware Admission During Network Recovery](../research/manuscript-v1.md)
- [Research manuscript plan — safe old-path capacity reuse](../research/network-recovery-paper-outline.md)
- [Paired scenario analysis](../research/paired-analysis-methods.md)
- [Methods — initial synthetic timeline comparison](../research/paper-methods.md)
- [Technical appendix: admission invariant and counterexamples](../research/paper-technical-appendix.md)
- [Peer-review submission gate — 30 December 2026](../research/peer-review-submission-checklist.md)
- [Finite-backlog evidence experiment](../research/queue-experiment-methods.md)
- [Time-indexed recovery experiment (v0)](../research/timeline-methodology.md)
