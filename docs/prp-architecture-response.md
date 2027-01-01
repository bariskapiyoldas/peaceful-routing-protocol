# Architectural justification for PRP

**Response to review section 2.1** · [Reviewed: PRP-08](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/08/) · [Current: PRP-09](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/09/) · [Experiments and decision criteria](prp-architecture.md)

**Protocol designer and draft author** — Barış Kapıyoldaş

**Decision.** Retain PRP as a laboratory vehicle. The evidence does not justify replacing any part of Internet routing or adopting a new wire protocol. The preferred engineering approach is to test existing routing and traffic engineering mechanisms first.

This note addresses the architectural questions raised about Sections 1, 2 and 18 of revision 08. The [revision cross-reference](prp-rfc-review.md#revision-09) maps these questions to revision 09. It supplements the archived text without changing the protocol. An answer that identifies a missing comparison leaves the corresponding research question open.

## 1. What application motivates the work?

An operator has two paths to the same destination inside one domain. A large flow must remain on one path to avoid packet reordering. Background traffic can change faster than the operator can adjust configured costs. Moving the flow can relieve one path while making the other appear congested at the next observation.

The operator must decide whether to move the flow, leave it in place or defer the decision. The initial measures are excess offered volume and the number of path changes. Delivered delay, interruption and actual loss require separate measurements. This is a traffic engineering problem in a controlled network. No Internet-wide architectural deficiency has been established.

## 2. Which of the three propositions describes PRP?

| Proposition | Assessment |
| --- | --- |
| A new algorithm or convergence mechanism | No claim of novelty. The present study evaluates a particular cost profile and timing rules. |
| An experimental protocol for investigating a mechanism | Current scope. PRP provides working code, repeatable inputs and observable forwarding decisions. |
| A replacement architecture for wider deployment | Unsupported. No migration, interoperability or operational advantage has been demonstrated. |

A separate implementation was convenient for varying metric feedback while keeping message handling and route computation fixed. The single-flow question can also be studied without PRP. Reusing the implementation avoids rebuilding the experiment and does not establish a need to deploy it.

## 3. What cannot reasonably be achieved by extending or composing existing protocols?

No such requirement has been identified. An operator could use a conventional IGP for reachability, measure links separately and steer selected traffic at ingress. A controller could evaluate candidate paths without putting rapidly changing utilisation into the distributed routing metric. The following alternatives address different parts of that design.

| Function | Existing approach | Consequence for the comparison |
| --- | --- | --- |
| Topology and link measurements | [OSPF](https://www.rfc-editor.org/rfc/rfc2328.html), [IS-IS](https://www.rfc-editor.org/rfc/rfc1195.html), [RFC 7471](https://www.rfc-editor.org/rfc/rfc7471.html) and [RFC 8570](https://www.rfc-editor.org/rfc/rfc8570.html) | Advertising measurements and deciding when to act on them are separate choices. Keep the observation stream identical. |
| Multiple computations | [IGP Flexible Algorithm](https://www.rfc-editor.org/rfc/rfc9350.html) | Compare supported metric types and constraints. Record any classifier or cost mapping that requires an external controller. |
| Detection and repair | [BFD](https://www.rfc-editor.org/rfc/rfc5880.html) and [loop-free alternates](https://www.rfc-editor.org/rfc/rfc5286.html) | Measure detection, repair and subsequent convergence separately. Match detection timers and alternate coverage. |
| Transient loops | [RFC 5715](https://www.rfc-editor.org/rfc/rfc5715.html) and [RFC 8333](https://www.rfc-editor.org/rfc/rfc8333.html) | Compare local delay with and without repair. Report unreachable traffic alongside loops. |
| Origin authentication | [Experimental OSPF digital signatures](https://www.rfc-editor.org/rfc/rfc2154.html) | Signed advertisements have precedent. Measure verification cost separately from route quality. |
| External policy | [BGP](https://www.rfc-editor.org/rfc/rfc4271.html) and [BGP Roles](https://www.rfc-editor.org/rfc/rfc9234.html) | Keep external policies identical. Relationship labels alone do not demonstrate equivalent route-leak protection. |
| Capacity-aware selection | [Path Computation Element architecture](https://www.rfc-editor.org/rfc/rfc4655.html) | Include a controller with the same observation delay and demand knowledge. A lower path cost alone does not reserve capacity. |

These are candidate comparisons. The pilot ran no deployed IGP, BGP or PCE implementation.

## 4. What is the primary experiment?

The primary subject is adaptive routing for indivisible traffic. The central question is whether explicit load feedback reduces excess offered traffic without requiring more path changes than a simpler policy using comparable information.

Class-specific forwarding and repair form a second experiment. Security processing is a cost to account for. Protocol simplification would require independent evidence on configuration, fault isolation and operational effort. None of those properties follows from the number of protocols or packet formats.

## 5. Does PRP overcome the historical feedback problem?

No. [Khanna and Zinky](https://pdos.csail.mit.edu/archive/decouto/papers/khanna89.pdf) describe the historical problem. [TeXCP](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/sigcomm05_kandula.pdf) illustrates a different design space with traffic splitting. The PRP pilot keeps a single flow intact.

Section 9 of revision 08 reports 120 changes in 600 seconds without damping and ten with damping. Those ten changes still represent oscillation. The default disables the explicit utilisation term. Measured delay and loss can themselves respond to traffic, so disabling that term does not prove general stability. The pilot fixed delay and loss to isolate one feedback channel.

The [matched traces](../results/prp-architecture.csv) show why the choice of control matters. At 800 Mbit/s with 500 Mbit/s background traffic on the preferred path, the load option reduces overload from 600 seconds to 25 seconds. A rule that switches away from a saturated path needs only five seconds and one change, compared with nine changes for the load option. With background traffic confined to the other path, the default avoids overload entirely while the load option creates 20 seconds of overload.

## 6. What new insight is proposed about convergence and microloops?

The existing results establish no new convergence mechanism. In the [recorded simulation](../results/prpd-microloops.txt), a 300 ms local delay reduced looping pair-samples from 2,003 to 994. Unreachable pair-samples remained at 2,120. The [harness](../benchmarks/prpd_microloops.py) follows one usable next hop in the balanced class. These counts cannot establish loop freedom for every class or equal-cost path.

The [all-branch experiment](prp-class-repair.md) tests whether a balanced-class check can miss a problem in another class. For seed 1, failure of 2–3, alternates enabled and 300 ms of local delay, the latency class produced 22 looping pair-samples while balanced and bulk produced none. Across the eight failures with alternates enabled, adding delay reduced latency-class loop observations from 149 to 61 but left its longest sampled streak at 55 ms. These findings support monitoring every class and reporting the worst case alongside totals.

An [ordered update comparison](prp-ordered-fib.md) then applied the ordering rule of [RFC 6976](https://www.rfc-editor.org/rfc/rfc6976.html) to the same topologies. It left no sampled loops, and in planned maintenance no unreachable samples. Under sudden failure it lengthened unreachability where alternates gave no protection. PRP offers nothing better, and PRP-09 says so.

All three forwarding tables were active. The remaining comparison needs a separate single-table control and actual packet measurements. This experiment cannot attribute any benefit to a new packet format.

## 7. Why combine routing within and between domains?

The shared implementation makes it possible to trace an external withdrawal, exit selection and an internal forwarding change in one experiment. Neither the single-flow pilot nor the loop experiment needs the external component. No reduction in operational complexity or convergence time has been measured.

Each domain still controls its own topology, trust anchors, policy and disclosure. A common header does not align those authorities. Shared processing may also allow external update bursts to delay internal repair.

The [PRP boundary experiment](prp-boundary.md) found a transient loop when an internal link failed 75 ms before a peering link during unrelated route updates. Keeping the peering session up and withdrawing only the prefix produced one loop sample without unrelated changes and 80 with them. The export checks passed even while two internal routers disagreed on the next hop. This separates policy compliance from forwarding continuity. An [SPF scheduling experiment](prp-spf-timing.md) isolated the effect of delaying computation at the alternate exit. Advancing computation there shortened the loop. Advancing it at the old exit alone increased looping in several cases. In [three additional topologies](prp-spf-stress.md), the local standby rule left loop counts unchanged across all 216 pairs and sometimes added an SPF calculation. A direct-neighbor trigger cannot cover the relay case. The same intervention merits testing in a separate stack before drawing architectural conclusions.

A [dual-exit laboratory](prp-exit-lab.md) has since measured exit loss with and without carrier. PRP was faster than FRR as distributed (12 against about 126 ms after carrier loss). With two internal FRR waits removed, OSPF or IS-IS with BGP recovered in 6 to 7 ms, and after silent loss came within 10 ms of PRP. The difference belonged to the implementations. Integration showed no benefit. [First withdrawal measurements](prp-exit-lab.md#route-withdrawal) show a larger gap that remains without the two waits, but the two sides were triggered differently and it cannot yet be attributed.

The remaining experiments should compare the same dual-exit topology and import/export rules under two arrangements, a separate IGP with BGP and the combined PRP implementation. Replay the same external withdrawals during an internal failure. Measure time to a usable permitted exit, forbidden exports, internal update latency, CPU and memory. Any policy violation rules out a deployment claim. If separate protocols provide equivalent service, retain the separation.

## 8. Which benefits are specific to PRP?

No PRP-specific benefit has been isolated. A [standalone selector](prp-policy-transfer.md) reproduced the PRP load decisions at all 1,440 sampled points in twelve runs. It matched under both replay and feedback from its own choices. The comparison used predefined workloads and a common observation clock. It shows that selection can be separated from routing messages when the paths and measurements are already available.

A more limited benefit appeared in three of twelve comparisons with a saturation rule, where the load policy reduced both excess volume and switching. The standalone selector reproduced those gains too. The next comparison must measure how an existing routing stack supplies the paths, transports observations and applies decisions. The results do not establish a deployment advantage or equivalence under failures.

## 9. How would incremental deployment and coexistence work?

Wider deployment is outside the present scope. PRP cannot establish native adjacencies with OSPF, IS-IS or BGP. There is no validated migration procedure.

If a future study establishes a need, begin with offline replay and then shadow computations without forwarding changes. Restrict any forwarding trial to an isolated routing instance and explicit test prefixes. Keep the incumbent control plane available for rollback. Before crossing a boundary, define route provenance, import and export filters, loop prevention, ownership of each prefix and withdrawal behaviour. Test rollback under partition and restart. Do not enable unrestricted mutual redistribution. These are proposed prerequisites, not implemented capabilities.

## 10. What would justify further protocol work?

The [published PRP-09 text](../draft/draft-kapiyoldas-prp-09.txt) adds the requested problem statement and hypotheses with rejection rules, and states that no replacement architecture is proposed.

**Decision as of this review.** The case for replacing existing protocols remains unproven. The [exit experiments](prp-exit-lab.md) address H4. The next comparison concerns steering an indivisible flow with a deployed IGP. [Test design and rejection criteria](prp-comparison-plan.md).

The [decision criteria](prp-architecture.md#decision-criteria-and-work-plan) separate a useful steering policy from a requirement for a new protocol. The pilot rejects a uniform advantage for the optional load term. The class-specific simulation now supplies a counterexample. The five-router packet trials leave combined failures, independent replication and a matched steering experiment open.

Section 18 of revision 08 (Section 21 of revision 09) also calls for independent interoperability, bounded route changes, absence of persistent loops after failures and real topologies of at least 100 routers. The [historical topology runs and test peer](prp-post09.md) extend coverage. Independent interoperability and stability under varied demand remain open. Meeting the implementation objectives would still leave the architectural question to be answered.

If existing mechanisms suffice, publish the comparative findings as research and retain PRP as a reproducible test vehicle. Reconsider a change to the protocol mechanisms only if reviewers can identify the contribution, reproduce it and explain why a smaller extension or composition would be inadequate.
