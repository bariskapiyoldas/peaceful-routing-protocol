# Peaceful Routing Protocol history

See [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) for the publication history. Repository checks and experimental results are documented in the [RFC review notes](docs/prp-rfc-review.md).

The original laboratory working name was UTSR. The repository uses Peaceful Routing Protocol (PRP) throughout. Earlier results refer to the same experiments. The topology has 21 directed links, correcting the count of 18 in early notes.

## Post-publication experiments

- Measured route withdrawal alone and combined with an internal failure ([results](docs/prp-exit-lab.md#route-withdrawal)); fixed the harness wait before the combined cases.
- Added a JavaScript border peer, separate local send-error counts, an audit of 200 exit trials and [historical topology checks](docs/prp-post09.md).

## Revision 09 · 1 January 2027

- Added a problem statement, four hypotheses, deployment scope and a [comparison with ordered updates](docs/prp-ordered-fib.md). The draft retains the revision 08 packet formats and examples.
- Extended automated rendering, submission checks and [evidence tests](tests/test_prp09_evidence.py) to the [revision 09 XML](draft/draft-kapiyoldas-prp-09.xml). The published version includes the FRRouting timer comparison.

## Policy transfer experiment · 1 January 2027

- Recorded the workloads and comparator before measurement, then tested a [standalone ingress rule](docs/prp-policy-transfer.md) in replay and closed loop. No packet or daemon changes.

## Architectural review and laboratory diagnostics · 1 January 2027

- Recorded the [architectural response](docs/prp-architecture-response.md) and [two-path controls](docs/prp-architecture.md). The case for a new routing architecture remains open.
- Added a read-only forwarding diagnostic and [paired repair tests](docs/prp-class-repair.md) for all three traffic classes.
- Separated earlier proposals and capacity experiments in the [documentation index](docs/README.md). PRP-08 remains unchanged.

## draft-08 (published individual Internet-Draft), 2026-12-31

- Licensed the code under Apache License 2.0.
- Added peer-restart and late-segment tests and recorded the remaining transport limitations.
- Fixed: on a link that reorders packets, segmented messages of a few hundred prefixes or more might never arrive. SEGMENT packets now have a bounded receive window; the wire format is unchanged.
- Boot-state rules, and answers to the [transport and replay review](draft/prp-08-normative-review.md).
- Fixed: an external route with a 255-domain path, signed by a faulty or compromised border router, stopped other border routers; prefixes with host bits set reached the forwarding table.
- Fixed: the HELLO counter overflowed after 2^32 HELLOs; out-of-range interface settings could stop the daemon.
- Stricter checks: exact HELLO length, zero Router ID or domain, ROUTES_ACK for a version never sent. The draft states these and the handling of unusual values.
- Added a test that feeds the router mutated and nonsensical authenticated messages.

- Segment pacing and an optional local convergence delay (RFC 8333), with a microloop experiment.

- Identify Barış Kapıyoldaş as protocol designer, project owner, and specification author.
- Clarify the abstract, routing architecture, implementation results, and evaluation criteria.
- Bound initial database synchronization with a per-interface acknowledgment window. Live updates and packet formats remain unchanged.

## draft-07 (published individual Internet-Draft), 2026-12-31

- Packet version 3: segmented LSP and ROUTES transfer; reassembly survives LSP lifetime changes.
- Load metric is off by default and damped. Without damping the route flipped at every sample in the two-path experiment.
- Retransmission backoff, timer jitter, origination rate limit.
- Experiments with 50 real and 100 simulated routers.

## draft-06 (published individual Internet-Draft), 2026-12-31

- Split into the routing protocol draft (-06) and the capacity draft (capacity-00).
- Version 2 packets: signed LSPs, prefix authorization, session echo, durable boot number, link key change.
- Multicast group is now 239.21.3.89.
- Fixed: a neighbor domain sending a very large table stopped the daemon.
- Route origin validation, per-neighbor prefix limit, path length and host-bit checks.
- CI now checks -06 and capacity -00 instead of -03.
- Added the experimental routing core `prpd/`, its specification, tests and benchmarks.
- Added per-interface `max_prefixes` configuration and validation for all rollover keys.
- Signature verification is rate limited per interface.
- -06 text: related work, LSP contents, next-hop and message-handling rules, fragmentation and congestion notes, and intended Independent Stream submission.
- The capacity companion covers transition and recovery within one domain.
- Added state tables, drain methods, failure behavior, transport, key management, parameters, threat table and experiment criteria.
- Added `src/prp_statemachine.py`, an exhaustive model of the state table with negative controls.
- Fixed `prp_wire_v6`: two speakers could not start an adjacency; a rejected frame could reset a FULL adjacency.

## PRP -02 repository candidate (30 December 2026)

Added [draft-kapiyoldas-prp-02.xml](draft/draft-kapiyoldas-prp-02.xml), defining candidate bounded capacity-safe transition phases, evidence-gated release, prearmed local repair, retry, epoch fencing, and conservative restart/recovery semantics. Updated the [active validation workflow](.github/workflows/ci.yml) to render and lint -02. [CI #193](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52835754216) passed. The revision is a **repository candidate**, a published individual Internet-Draft revision, not an adopted working-group document or RFC.

Reference modules added: [unreliable control channel](src/prp_control_channel.py), [bounded retransmission](src/prp_control_retry.py), [checkpoint recovery](src/prp_checkpoint.py), and [abstract write-ahead journal](src/prp_wal.py), with regression tests and limitations documented under [docs/](docs/). These models do not provide durable disk logging, authenticated independent forwarding evidence, leader fencing or a deployable interoperable wire protocol.

Updated the landing README, [draft index](draft/README.md), readiness gates (removed; see git history), and [unified routing vision](docs/prp-unified-routing-vision.md) to distinguish current candidate work from historical lab versions.

## Individual Internet-Draft publication

Revision 00 of [draft-kapiyoldas-teas-recovery-capacity](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) was posted on 29 December 2026 as an individual Internet-Draft.

## Technical review of the individual draft

Added a capacity boundary example, clarified prior work and linked the packet evidence to the [review record](draft/README.md). The model rejects inconsistent promise sets and no longer attributes a predecessor drain to a successor step.

## 0.9 (partial verification; full acceptance pending)

The [H01–H10 verification plan](docs/v09-handover-test-plan.md) has progressed beyond design. The repository now contains model-level handover tests, file-backed ingress restart checks, abrupt subprocess exit tests, a durable coordinator intent journal with pre/post-replacement crash injection, evidence/admission reference models, and independent concurrent command processes using an advisory ingress lock. These are **precursor tests**; the complete multi-device split-brain and hardware-queue-drain campaign remains unexecuted.

The H07 reconciliation tests now distinguish idempotent retransmission of an identical ingress report from a conflicting report. The working Informational Internet-Draft source includes applicability and evidence requirements; RFC positioning notes (removed; see git history) identify overlap with existing PCEP/recovery-admission work and outstanding review questions.

GitHub Actions [validation #46](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52771717663) and [Python regression #8](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52771717527) both passed on commit `612d819` (30 December 2026). CI success does not establish a full H01–H10 acceptance result or IETF review.

## 0.8

Added optional loopback packet forwarding, sequence tracking and an RX_DRAIN control signal. A missing old-path datagram blocks the next step even when the new path works. The original lab mode still uses LAB_DRAIN. [Measurement definitions and limitations](docs/v08.md).

## 0.7

The loopback lab adds authenticated UDP control and execution messages, per-ingress state files, a synthetic drain signal and a two-plan counterexample. Wire version 6 is incompatible with the previous lab. See [implementation limits](docs/v07.md).

## 0.6

Added a model of plan execution: unique epochs, promises from every ingress, one step at a time and no capacity release before drain confirmation. An exhaustive message-interleaving check covers small recovery cases. Not wired into the UDP daemon; wire version remains 5.

## 0.5

[Source snapshot](https://github.com/bariskapiyoldas/peaceful-routing-protocol/tree/3818856fd2c3fbdba21036d785834840940f5306)

Wire version 5 includes ordered moves, restorations and outstanding flows in the proposal digest. PARTIAL_MATCH distinguishes agreement on incomplete recovery. The offline verifier independently checks optimal recovered demand and minimum move count within the lab model. No forwarding operations are issued.

## 0.4

[Source snapshot](https://github.com/bariskapiyoldas/peaceful-routing-protocol/tree/a7c58837d5443fea4d88aadf75a366cac39d8f7a)

Added per-transit contingency plans, constrained backtracking, reduced-membership comparison and an exhaustive reference check. Wire version 4 adds generation identifiers to STATE. All lab processes must use the same version.

## 0.3

[Source snapshot](https://github.com/bariskapiyoldas/peaceful-routing-protocol/tree/0fb33ac1b95ea7e92069b71bef1bffccb517bc71)

Added separate router processes, neighbor liveness, flooded state and plan comparison. Recorded a delay change, loss of R6 and recovery. MATCH records observed agreement only.

## 0.2

Added a conservative transition capacity check. Tested all 16 subsets of four ingress routers per feasible scenario and exercised READY over local UDP sockets.

## 0.1

Compared six routing policies using synthetic load, latency, jitter, loss and MTU constraints. Timing and traffic inputs are laboratory models.
