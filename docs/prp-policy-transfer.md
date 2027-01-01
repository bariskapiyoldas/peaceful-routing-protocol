# Can an ingress policy reproduce the PRP load decision?

**Design record before measurement** · [Architectural question 8](prp-architecture-response.md) · [Comparison plan](prp-comparison-plan.md)

## Application

A site has two pre-established paths to one destination and must keep one 600 Mbit/s flow intact. An operator can change the selected path at ingress. The decision is whether PRP's explicit utilisation feedback provides a benefit that requires distributed routing messages. Path discovery, failure detection, admission guarantees and external reachability are outside this trial.

## Decisions fixed before the run

- Use the four-router diamond and balanced class from the pilot. Both hops of A have a configured delay of 1 ms and both hops of B have 1.3 ms. Warm up for eight seconds. Measure 120 five-second intervals with no loss, no jitter and a 50 ms simulator step.
- Run each workload with zero or one extra sample of observation lag. Until the first observation arrives, use A. A measurement from one interval can affect only a subsequent interval. Preserve the simulator's sample timestamps for both implementations.
- Compare PRP default, PRP with the load option, a standalone ingress implementation of the balanced cost and hold rules, and a preselected saturation policy. Saturation switches only if the path in the most recent report is still selected, it was full and the alternative was below capacity. No policy sees the next demand sample.
- First check the standalone selector on the measurement stream produced by PRP load. Compare the path in use for every sample. Then feed the selector measurements from its own decisions and compare the complete path sequence again. Record disagreements even if excess volumes match.
- Record total excess offered Mbit across paths and sampled route changes for all four policies. The primary operational control is saturation. Report wins, losses and ties separately. A uniform benefit requires no regression on either measure and a strict improvement on at least one. One counterexample rejects a uniform benefit.

## Workloads

All values are Mbit/s. Each phase gives background rates on A and B. Alternate the two phases at the indicated interval, starting with the first. Background traffic is pinned.

| Case | Capacity A / B | First phase | Second phase | Phase duration (s) |
| --- | --- | --- | --- | ---: |
| exact | 1000 / 1000 | 400 / 0 | 400 / 0 | 600 |
| both | 1000 / 1000 | 500 / 200 | 200 / 500 | 150 |
| asymmetric | 1000 / 800 | 550 / 100 | 100 / 350 | 100 |
| neither | 1000 / 800 | 500 / 350 | 500 / 350 | 600 |
| short | 1000 / 1000 | 600 / 100 | 100 / 600 | 15 |
| recovery | 1000 / 800 | 650 / 400 | 100 / 100 | 60 |

## Interpretation

Agreement would show that the sampled choices can be reproduced given two installed paths and timely measurements. It would not show that a controller can obtain those inputs, install paths or match the distributed system's overhead in production. A disagreement calls for inspection of timing, rounding and propagation before any claim about architectural necessity. These are deterministic cases, not a population estimate. This study does not run OSPF, IS-IS or BGP.
