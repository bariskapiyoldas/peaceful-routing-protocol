# Can a balanced route hide a loop in another traffic class?

**Yes, in this simulation.** With seed 1, failure of link 2–3, precomputed alternates enabled and a 300 ms local delay, the balanced and bulk tables showed no looping pair-samples. The latency table showed 22. Monitoring the balanced table alone would have missed that exposure.

This is a counterexample to using one class as a proxy for all three. It neither establishes a new convergence algorithm nor demonstrates an advantage over an existing IGP. The [architectural response](prp-architecture-response.md) explains the distinction.

## What changed in the implementation?

The [read-only diagnostic](../prpd/diagnostics.py) follows every next hop in a small forwarding snapshot. It keeps the visited set local to each path. When two branches meet, the common node alone does not constitute a cycle. The observer records a loop on a repeated node, a dead branch on a failed link or missing next hop, and the largest configured propagation sum among successful branches.

The [experiment](../benchmarks/prpd_class_repair.py) attaches this observer to the existing PRP simulator. No protocol messages, cost rules, default settings or installed routes on the host change. Enumerating every simple branch can take exponential time. Keep the observer off the live forwarding and packet reception paths.

## Matched experiment

- Eight simulated routers form a ring with chords 1–5, 2–6, 3–7 and 4–8. Seeds 1 through 4 select link delays of 0.5, 1, 2 or 4 ms and bandwidths of 100 or 1,000 Mbit/s. There is no injected packet loss or utilisation feedback.
- Each trial starts from a fresh network. After 1.5 seconds of warm-up, every class must reach all 56 ordered pairs without a loop or a dead branch. The harness then signals a single failure immediately at both endpoints, either 1–5 or 2–3.
- Precomputed loop-free alternates (LFA) are available or withheld at the failing endpoints. Both cases remove the failed next hop and preserve surviving equal-cost next hops. A second switch selects 0 or 300 ms of local convergence delay.
- Immediate repairs take effect at the failure. Later forwarding-table updates use per-router installation lags of 5 to 100 ms in 5 ms steps, seeded by 1000 plus the topology seed. A newer pending update supersedes an older one. The same lag schedule applies to each matched configuration.
- Each trial observes 200 snapshots from 0 to 995 ms at 5 ms intervals. The simulator advances in 5 ms steps. Each class and setting therefore represents 8 failures × 56 pairs × 200 snapshots = 89,600 pair-samples. The [96 CSV rows](../results/prpd-class-repair.csv) represent 32 trials observed in three classes.

## Results

Each cell gives **looping pair-samples / dead-branch pair-samples**. A pair with any affected branch counts once per outcome per snapshot, even if another path succeeds. The outcomes can overlap.

| LFA | Local delay | Balanced | Latency | Bulk |
| --- | ---: | ---: | ---: | ---: |
| Off | 0 ms | 230 / 1,227 | 149 / 1,144 | 254 / 1,109 |
| Off | 300 ms | 230 / 1,227 | 149 / 1,144 | 254 / 1,109 |
| On | 0 ms | 230 / 473 | 149 / 434 | 254 / 474 |
| On | 300 ms | 170 / 473 | 61 / 434 | 164 / 474 |

The delay reduced aggregate loop exposure only in the runs with alternates. With alternates enabled, the longest sampled loop streak fell from 75 to 50 ms for balanced and bulk. For latency it remained 55 ms despite the reduction from 149 to 61 observations. An aggregate improvement can coexist with an unchanged worst case.

Every final snapshot had zero affected pairs. This finite observation window cannot prove eventual convergence. One pair affected for three samples contributes three observations. A branch that a flow hash would never select can still be counted. The experiment measures potential exposure, not the frequency of packet loss.

## Reading the data

The CSV records the seed, failed edge, alternate setting, delay and traffic class. The two streak fields give the maximum consecutive affected samples for any one pair multiplied by 5 ms. The field `worst_success_us` gives a maximum propagation sum over successful paths. It excludes queues and processing. The field `ecmp_samples` counts forwarding entries with multiple next hops over time. The last field counts the union of affected pairs in the final snapshot.

The [earlier study](../results/prpd-microloops.txt) used a different topology and one usable next hop. Its totals cannot be pooled with these counts. The balanced table provides a shared-route reference within the same run. The simulator still computes all three tables. A separate single-table implementation, measured packet delays and an existing IGP comparison remain outstanding.

## Reproduction

From the repository root with Python 3.12 and the dependencies in `prpd/requirements.txt`, run the following.

```sh
python3 -m benchmarks.prpd_class_repair > /tmp/prpd-class-repair.csv
diff -u results/prpd-class-repair.csv /tmp/prpd-class-repair.csv
python3 -m unittest discover -s tests -p 'test_prpd_class_repair.py' -v
```

The [regression tests](../tests/test_prpd_class_repair.py) exercise branching, cycles, dead ends, complete matrix coverage and the seed 1 counterexample. A separate operator can challenge the result by replaying that failure with recorded hardware installation times and reporting class, forwarding entries, next-hop selection and observed loss.
