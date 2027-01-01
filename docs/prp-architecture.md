# Does the experiment require a new routing protocol?

**Research decision** · Keep PRP as an experimental vehicle. This study called for no new packet format or publication request. It was conducted against [revision 08](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/08/); [revision 09](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/09/) later recorded its findings and kept the same packet formats. Section numbers below refer to revision 08.

The [response to architectural review section 2.1](prp-architecture-response.md) covers the application, prior work, IGP and EGP separation, coexistence and the conditions for revisiting this decision.

## Application and problem

Consider an operator with two paths across one administrative domain and a large flow that must stay on a single path. A change in background traffic can make the preferred path too small. Moving the flow changes the next measurement and can reverse the decision. The operator needs to know when a move prevents overload and how often that choice will be reversed.

The first question is whether the optional utilisation term reduces excess offered traffic at an acceptable cost in route changes. The next question is whether class-specific forwarding or local repair changes that trade-off during failures. Processing cost and origin authentication are separate controls. No new convergence algorithm or solution to feedback instability is claimed.

## Existing mechanisms and alternatives

- [Khanna and Zinky, 1989](https://pdos.csail.mit.edu/archive/decouto/papers/khanna89.pdf) describe oscillations in the ARPANET and changes to the routing metric. Reproducing oscillation or reducing its frequency alone does not establish novelty.
- [Kandula et al., 2005](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/sigcomm05_kandula.pdf) study responsive traffic engineering with traffic splitting. The restriction to an indivisible flow matters. Splittable traffic needs its own comparator.
- [OSPF](https://www.rfc-editor.org/rfc/rfc7471.html) and [IS-IS](https://www.rfc-editor.org/rfc/rfc8570.html) already support performance advertisements. [Flexible Algorithm](https://www.rfc-editor.org/rfc/rfc9350.html) provides a basis for multiple path computations. Compare configured costs, a supported delay metric and an external steering policy before attributing a gain to a new wire format. Document differences in metric semantics.
- [Loop-free alternates](https://www.rfc-editor.org/rfc/rfc5286.html), [microloop analysis](https://www.rfc-editor.org/rfc/rfc5715.html) and [local convergence delay](https://www.rfc-editor.org/rfc/rfc8333.html) provide the failure-recovery baseline. A locally valid alternate alone cannot establish loop freedom during asynchronous installation.

## Architectural boundary

PRP shares an implementation and packet header across internal and external routing. This simplifies experimental instrumentation. There is no demonstrated operational benefit from coupling the two. The applications above require no inter-domain exchange. Keep commercial policy, authority, trust and topology disclosure separate. Use [BGP](https://www.rfc-editor.org/rfc/rfc4271.html) and [BGP Roles](https://www.rfc-editor.org/rfc/rfc9234.html) as the external baseline if a boundary-specific question arises.

No requirement has been identified that existing protocols plus a controller cannot reasonably meet. Deployments remain limited to isolated experiments. Any wider proposal would need a mixed-network design, policy isolation, route-leak and loop controls, rollback and incremental migration evidence. PRP does not currently interoperate with those protocols.

## Decision criteria and work plan

These are exploratory criteria, formulated alongside the first study. Use fresh workloads for confirmation.

| Stage | Testable proposition | Decision rule |
| --- | --- | --- |
| 1. Single flow | The load option reduces excess offered volume without extra route changes relative to simple reactive steering. | Compare both measures on each matched trace. A counterexample rejects a uniform advantage. See the pilot below. |
| 2. Existing protocols | A gain persists against a configured IGP with the same observations and steering policy. | Run OSPF or IS-IS on the same links. Match failure detection, measurement cadence, demands and timers. Record CPU, update volume, forwarding interruption and path delay. Reproduce any gain with another implementation or operator. |
| 3. Class interaction and repair | Three classes reduce latency-class delay without increasing overload, looping or unreachable traffic compared with one shared route. | Replay identical failures, traffic and installation lags with one and three classes, repair on and off, and local delay on and off. Include every ECMP next hop. Compare per-class loop duration, unreachable time and delivered delay. Reject the claim where any safety measure worsens. |
| 4. Architecture | A benefit requires a PRP-specific mechanism. | Remove that mechanism while holding the policy fixed. If an existing stack reproduces the result, report the policy finding and favour composition. Require a separate boundary experiment before claiming any benefit from integrating IGP and EGP. |

**Publication decision.** Resolve the problem statement and comparison with reviewers before expanding the implementation. Document negative results and remaining limitations. A future revision is optional even after these checks. Reconsider it only after external review, a reproducible contribution and an explicit scope decision. The independent implementation and real-topology objectives of Section 18 remain unmet.

### Progress on class interaction and repair

The [paired failure study](prp-class-repair.md) completes the all-branch exposure check for the simulator. It rejects the use of balanced-class reachability as a proxy for all classes. The end-to-end delay and single-table comparisons remain open. The [existing-protocol comparison plan](prp-comparison-plan.md) fixes the controls before collecting new results.

## Pilot study

The [benchmark](../benchmarks/prp_architecture.py) runs a four-router diamond with two 1 Gbit/s paths. Path A has two 1 ms links and B two 1.3 ms links. Each 600-second trace uses a single balanced-class flow of 400, 600 or 800 Mbit/s. Background demand is zero, 500 Mbit/s on A or B, or 500 Mbit/s switching paths once at 300 seconds or every 10 seconds starting on A. The background is pinned independently of the test flow.

Every five seconds the harness records the current path and charges one interval of offered traffic to it. The resulting sample informs the next decision. Excess volume counts each path once, summing five seconds times the positive part of offered rate minus capacity. Path changes count differences between consecutive samples. A run such as A3 B2 represents three samples on A and two on B.

- **Fixed A and B** represent two administrative choices. Neither uses future information.
- **Saturation** switches when the current path is full and the other is below capacity. It needs no estimate of the flow rate.
- **Fit** switches only if the current path is overloaded and the flow fits on the other. The two reactive controls agree on this grid because the other path always fits when a move is needed and the grid avoids exact saturation.
- **PRP default and PRP load** use the existing simulator with configured link delays, no loss, eight seconds of warm-up, a 50 ms simulation step, one-second HELLOs, a four-second dead interval and zero jitter. Only the load option differs. Both links on a path receive the same utilisation estimate capped at one. The experiment holds delay and loss constant to isolate the explicit load term.

### Results at 800 Mbit/s

Each cell gives seconds above capacity / sampled route changes. [All 90 runs](../results/prp-architecture.csv) include excess volume and path sequences.

| Background | Fixed A or PRP default | Fixed B | Saturation or fit | PRP load |
| --- | ---: | ---: | ---: | ---: |
| None | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 10 |
| A | 600 / 0 | 0 / 0 | 5 / 1 | 25 / 9 |
| B | 0 / 0 | 600 / 0 | 0 / 0 | 20 / 8 |
| One switch | 300 / 0 | 300 / 0 | 10 / 2 | 40 / 14 |
| Every 10 seconds | 300 / 0 | 300 / 0 | 300 / 60 | 300 / 10 |

When B alone carries background traffic, the default route already fits. The load option moves the flow onto B and introduces 20 seconds of overload. With rapid alternation, damping saves changes relative to saturation steering, but fixed A gives the same overload with no changes. Compared with the default, PRP load reduces excess volume on four traces, ties on ten and increases it on one. Compared with saturation steering, PRP load ties on ten traces and increases excess on five. The pilot provides no evidence for a uniform advantage or a requirement for a new protocol.

These are deterministic scenarios. The controls assume direct steering and omit protocol overhead. Offered excess does not measure packet loss, queueing or delivered throughput. Five-second snapshots can miss transient switches. The simulation clock is too coarse for millisecond convergence claims. No OSPF, IS-IS, BGP or controller implementation ran in this study.

### Joint comparison of excess volume and path changes

A control dominates the load option on a trace if it has no greater excess volume and no more path changes, with a strict improvement on at least one measure. The default or saturation control dominates on 11 of 15 traces. On the other four, both controls match the load option on both measures. The choice of comparator varies by trace. This retrospective check does not establish a single deployable policy that always wins.

| Controls dominating the load option | Matched traces |
| --- | ---: |
| Both default and saturation | 5 |
| Default alone | 2 |
| Saturation alone | 4 |
| Neither, both tied | 4 |

The [follow-up study](prp-policy-transfer.md) selected saturation control before measuring fresh traces. It introduced exact saturation, unequal capacities, delayed observations and periods when neither path could carry the flow. The load rule reduced excess volume in three of twelve comparisons with saturation. A local selector reproduced all sampled decisions without PRP messages, given the same path choices and measurements. The results support investigating existing steering mechanisms first.

## Reproduction

Use Python 3.12 and the repository's cryptography dependency at the repository root.

```sh
python3 -m benchmarks.prp_architecture > /tmp/prp-architecture.csv
diff -u results/prp-architecture.csv /tmp/prp-architecture.csv
python3 -m unittest discover -s tests -p 'test_prp_architecture.py' -v
```

To reproduce the joint comparison from the archived CSV, run the following from the repository root.

```sh
python3 - <<'PY'
import csv
from collections import Counter, defaultdict

traces = defaultdict(dict)
with open("results/prp-architecture.csv", newline="") as stream:
    for row in csv.DictReader(stream):
        key = row["pattern"], row["demand_mbps"]
        traces[key][row["policy"]] = int(row["excess_mbit"]), int(row["changes"])

counts = Counter()
for policies in traces.values():
    load = policies["prp_load"]
    controls = tuple(policies[k] for k in ("prp_default", "saturation"))
    dominates = tuple(c != load and c[0] <= load[0] and c[1] <= load[1] for c in controls)
    if not any(dominates):
        assert all(c == load for c in controls)
    counts[dominates] += 1
print(counts)
PY
```
