# Can an ingress policy reproduce the PRP load decision?

[Design recorded before measurement](https://github.com/bariskapiyoldas/peaceful-routing-protocol/blob/717ac0cc910448b1871e0ede2fa9a785cba57ec6/docs/prp-policy-transfer.md) · [Architectural question 8](prp-architecture-response.md) · [Comparison plan](prp-comparison-plan.md)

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

## Results

**A standalone policy reproduced the sampled choices.** Across 12 runs, the selector matched PRP load at all 1,440 observation points in replay. With feedback from its own path choices it also matched at all 1,440 points. Both comparisons use the same 12 workloads and clocks. They are not independent observations. Each trace includes a common initial path.

The [ingress policy](../verification/ingress_policy.py) uses only the Python standard library. It has one load state per path because both hops have identical fixed characteristics and see the same utilisation. The balanced cost uses quantised per-hop delays of 1,024 and 1,280 microseconds, known bandwidth, zero loss and the level multipliers from Section 9. The selector implements the hold rules locally. It receives two utilisation values and a time, with no topology flooding, sessions, packet parsing or signing.

The [harness](../benchmarks/prp_policy_transfer.py) runs the reference routers separately for the default and load configurations. Each measurement caps utilisation at one. The replay selector receives the load run's observations while the closed-loop selector calculates its own. Background traffic and sample times are common to all arms. With an extra five seconds of lag, the first interval has no available report. The experiment samples paths every five seconds, so changes between observations can escape detection.

### Excess offered volume and path changes

Each cell gives excess Mbit / sampled changes during 600 seconds. The [CSV](../results/prp-policy-transfer.csv) retains separate columns for PRP load and the standalone policy plus all path sequences. Each character denotes one five-second interval. The replay column is a shadow decision and never drives traffic.

| Case | Extra lag (s) | PRP default | PRP load and standalone | Saturation |
| --- | ---: | ---: | ---: | ---: |
| exact | 0 | 0 / 0 | 0 / 7 | 0 / 1 |
| exact | 5 | 0 / 0 | 0 / 7 | 0 / 1 |
| both | 0 | 30,000 / 0 | 12,500 / 12 | 2,000 / 4 |
| both | 5 | 30,000 / 0 | 19,000 / 12 | 4,000 / 4 |
| asymmetric | 0 | 45,000 / 0 | 15,750 / 10 | 4,500 / 6 |
| asymmetric | 5 | 45,000 / 0 | 24,750 / 10 | 9,000 / 6 |
| neither | 0 | 60,000 / 0 | 61,250 / 10 | 75,000 / 119 |
| neither | 5 | 60,000 / 0 | 62,500 / 10 | 75,000 / 59 |
| short | 0 | 60,000 / 0 | 58,000 / 10 | 40,000 / 40 |
| short | 5 | 60,000 / 0 | 63,000 / 10 | 80,000 / 40 |
| recovery | 0 | 75,000 / 0 | 73,750 / 10 | 67,500 / 60 |
| recovery | 5 | 75,000 / 0 | 72,000 / 14 | 67,500 / 30 |

Relative to saturation, the load rule produced less excess volume in three cases, more in seven and equal volume in two. It changed paths less often in six and more often in six. Considering both measures together, the load rule dominated in three cases, saturation dominated in six and the remaining three involved a trade-off. Against the default the load rule reduced excess in seven cases, tied in two and increased it in three. It changed paths more often in all twelve.

Two cases explain why protocol choice cannot be inferred from a comparison with one steering rule.

- **Neither path fits.** Saturation keeps switching because the unused path appears to have space. Damping limits reversals, but staying on A yields less excess and fewer changes than either reactive rule. A path change cannot create the missing capacity.
- **Short bursts.** Adding one observation interval reverses the ordering of the two reactive rules on excess volume. Measurement age is part of the operational comparison. Damping cannot be evaluated in isolation from that delay.

## Implication for the architecture

For this application, a site that already has two steerable paths and suitable telemetry can reproduce the decision locally. The next engineering question concerns the cost and freshness of acquiring those observations, the ability to realise the chosen path, and the behaviour during failures. A routing protocol replacement is not justified by these measurements.

The exercise assumes a pair of symmetric two-hop paths, fixed delay and loss, one movable flow and a shared virtual clock. It does not measure per-packet throughput, control traffic saved, end-to-end loss or the cost of distributing measurements. The standalone selector is a same-project implementation of one decision rule. It cannot establish independent protocol interoperability. No live IGP or BGP trial is included. See the [remaining comparisons](prp-comparison-plan.md).

## Reproduce

Use Python 3.12 and the dependencies from `prpd/requirements.txt` at the repository root.

```sh
python3 -m benchmarks.prp_policy_transfer > /tmp/prp-policy-transfer.csv
diff -u results/prp-policy-transfer.csv /tmp/prp-policy-transfer.csv
python3 -m unittest discover -s tests -p 'test_prp_policy_transfer.py' -v
```

The [checks](../tests/test_prp_policy_transfer.py) recompute volume and switch counts from each path string, verify the complete case matrix, test feedback thresholds and replay the delayed asymmetric case.
