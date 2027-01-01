# Existing-protocol comparison plan

**Status** · [Decision-rule replay and closed-loop simulation completed](prp-policy-transfer.md). The [five-router exit trials](prp-exit-lab.md) tested H4 with Linux namespaces. Matched operational steering trials for H1 and H2 remain open. [Review questions](prp-architecture-response.md) · [Simulation evidence](prp-architecture.md) · [Class-specific observations](prp-class-repair.md)

## Decision to make

Can an operator meet the same forwarding objective with an existing IGP and an ingress policy? Start with configured costs and add only the components the application needs. Retain separate internal and external routing unless an experiment identifies an unmet requirement. Revision 09 retained the revision 08 packet procedures. The [next experiments](prp-post09.md) keep those procedures fixed.

## A. Indivisible flow

Rebuild the two-path diamond described in the [pilot](prp-architecture.md#pilot-study) in isolated routing instances. Run the same endpoints, packet sizes and offered traffic schedule against each candidate. Use a conventional OSPF or IS-IS implementation with fixed administrative costs as the first baseline. Record its exact build and configuration. A change of IGP weights is distinct from steering a single flow at ingress.

| Arm | Mechanism | Attribution question |
| --- | --- | --- |
| A | Existing IGP, fixed costs, one preferred path | How often is action necessary? |
| B | Same IGP with an ingress saturation rule | What can simple steering achieve with link observations alone? |
| C | Same IGP with an external controller using PRP's cost and hold rules | Can the observed result be reproduced without new routing messages? |
| D | PRP default, then PRP with explicit load feedback | Does distribution inside PRP change the result after aligning policy and timing? |

First replay identical recorded observations to isolate decisions. Then close the feedback loop separately for each arm, holding background traffic constant and allowing measured utilisation to diverge. Use five-second sampling in the primary runs. Record observation age and installation time rather than assuming instantaneous steering. A flow-size-aware controller belongs in a separate arm because it receives additional information.

Use fresh inputs that include a path exactly at capacity, unequal capacities, background traffic on both paths and a period when neither path fits. Record how long each regime lasts and release the input trace and decision rules before comparing outcomes. Randomise run order within each matched topology. Report every arm even when it fails. Do not select the best control after observing each trace.

## B. Failure and class interaction

Use the same topology, cut and repair schedule for all candidates. First inject the failure indication at the same logical instant. In a separate trial, enable native detection and report detection time independently. Compare a single shared route with per-class routing. Where supported, configure Flexible Algorithm and document how traffic maps to its topologies. Unsupported combinations must be identified explicitly.

Vary alternates and local convergence delay separately. Keep installation traces paired. Record per-class delivered delay, time without a viable next hop, any branch that loops, longest consecutive loop interval, drops, control traffic and CPU. Report packet observations separately from snapshot exposure. The [eight-router experiment](prp-class-repair.md) supplies a counterexample to replay, not the result of this comparison.

A simulator study of [ordered forwarding updates](prp-ordered-fib.md) adds RFC 6976 ordering as a control. Any proposed loop-prevention change has to improve on it for the same topologies and failures.

## C. Internal and external policy

Revision 09 hypothesis H4 asks whether integration shortens recovery after exit loss. For each matched trial measure from the physical cut or the transmission of the withdrawal to the first time all observed branches use a permitted surviving exit continuously through the end of the observation window. Report detection time separately. Fix probe frequency, observation window and clock uncertainty before each trial. Retain unresolved trials as censored observations. Compare paired times separately for each event type and report the spread. A tie within timing resolution gives no evidence of a speed advantage.

The [PRP simulation](prp-boundary.md) covers adjacency failures and unrelated prefix changes. Preserve its 75 ms case as a paired control. The targeted live-session withdrawal at 75 ms also reproduced a loop. The [scheduling study](prp-spf-timing.md) covers twelve offsets and two link delays. Include the [relay and parallel paths](prp-spf-stress.md) where the standby rule failed to reduce loop exposure. Match transmitted update rates as well as local input changes. Compare both failure modes against a separate stack with normal and prioritized exit processing. Record the FIB installation order at routers 2 and 3.

[Measurements](prp-exit-lab.md) cover exit loss with carrier detection, silent exit loss and an internal link failure. [Withdrawal and two combined orders](prp-exit-lab.md#route-withdrawal) have first measurements with unmatched triggers. A matched withdrawal trigger, restart and update bursts remain open.

Use two exits, a permitted primary route and an alternate learned under a different relationship. Record an explicit allow-list of permitted exports and keep it identical for the separate IGP/BGP and PRP trials. Run withdrawal alone, internal failure alone, both event orders and a simultaneous case. Include external update bursts during internal repair.

Capture selected exits, advertisements at each boundary, internal repair latency, memory and update volume. A single forbidden export or disclosure of private topology fails the policy check. A faster decision cannot compensate for a policy violation. Report any difference in filtering semantics before attributing timing to integration.

## D. Interpretation and deployment

- A benefit common to C and D supports the steering policy. Prefer composition if the established stack meets the objective.
- A result unique to D warrants isolating the distribution or timing mechanism, then reproducing it with a separate implementation. It does not by itself establish a need for a new protocol.
- If the current controls perform as well, retain the experimental results and stop the replacement proposal. Report cases where overload and route changes trade off without combining them into an arbitrary score.
- Keep security and simplification claims separate. Compare signing and verification cost at matched rates and document trust distribution, configuration steps, failure isolation and rollback before claiming operational savings.
- No production migration follows from these experiments. Require offline replay, shadow decisions, isolated test prefixes and demonstrated rollback before considering coexistence. Neither unrestricted redistribution nor direct protocol interoperability is assumed.

For every run retain source revision, topology, costs, timers, seed, interface counters, clock precision, route and failure timestamps, packet observations and rejected routes. Publish synthetic inputs and anonymised results only. Independent replication, real topologies and reviewer assessment remain prerequisites for reconsidering publication.
