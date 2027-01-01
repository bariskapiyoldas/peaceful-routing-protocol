# SPF scheduling during an exit change

The [dual-exit experiment](prp-boundary.md) showed routers 2 and 3 forwarding to each other for 80 samples. Which router's schedule mattered? With the same event sequence, advancing route computation on router 2 alone left all 80 samples in place. Advancing it on router 3 alone removed the sampled loop after link loss and left one loop sample after a live withdrawal.

## Intervention

The [simulator experiment](../benchmarks/prp_spf_timing.py) changes scheduling after warm-up. It leaves packet processing, route ranking and export rules in the PRP implementation intact. The baseline uses the existing shortest-path first (SPF) scheduler. It increases the interval between computations during repeated changes. The r2, r3 and both controls schedule the specified routers at the next simulator tick whenever computation is requested. These controls locate a timing dependency and require prior knowledge of the topology.

Two further rules use only local observations on routers 1, 2 and 3. A router first processes a link-state advertisement normally. If its direct neighbor has removed a prefix and at least one traffic class still forwards that prefix over the receiving interface, the **withdrawal** rule advances a pending SPF calculation to the current tick. The **standby** rule also requires the router to have a local external candidate for that prefix. Both rules preserve the normal SPF hold state. Neither changes the selected path directly.

The additional condition limits reactions to unrelated withdrawals. A local candidate does not guarantee successful forwarding through the external network. The prototype scans prefix sets and consults external routes. Its processing cost under sustained changes remains unmeasured.

## Results

The [CSV](../results/prp-spf-timing.csv) covers 672 runs. The main sweep uses boot 1, twelve gaps from 5 to 100 ms, two failure modes, background changes on or off, six scheduling modes and two delays on link 2–3. Boots 2 and 3 repeat the 75 ms case only. All other links retain 1 ms delay. Changing link delay also changes the advertised metric, so comparisons between schedulers hold delay fixed.

Each table entry counts **1 ms forwarding snapshots** for the balanced class across 24 runs per scheduler and row (12 gaps × two background settings, boot 1). Loop and unreachable counts are separate. The maximum is the largest loop count in a single run under the standby rule.

| Link 2–3 | Event | Baseline loops | Standby loops | Baseline unreachable | Standby unreachable | Standby maximum |
|---|---|---:|---:|---:|---:|---:|
| 1 ms | Link down | 80 | 0 | 253 | 24 | 0 |
| 1 ms | Live withdrawal | 86 | 7 | 0 | 0 | 1 |
| 5 ms | Link down | 126 | 54 | 260 | 114 | 5 |
| 5 ms | Live withdrawal | 135 | 66 | 24 | 24 | 6 |

Accelerating the wrong router can increase looping. In the first row the r2 control accumulated 309 loop samples and 24 unreachable samples. Accelerating both routers in the last row produced 144 loop samples against 135 for the baseline. An earlier switch at the old exit can point traffic back towards a neighbor that still uses that exit.

In all 112 matched baseline and standby pairs, no class had more loop samples, more unreachable samples or later final path installation under standby. Per-router SPF invocation counts and outbound ROUTES byte counts matched in every pair. The broader withdrawal rule increased outbound ROUTES bytes from 7,966 to 8,266 in the first row. Invocation counts omit the cost of the additional checks.

Class differences matter. At 5 ms with a live withdrawal at 75 ms and background changes, standby recorded six loop samples in every class. Balanced and latency each had one unreachable sample while bulk had none. No pending computation was advanced in this case. The rule cannot eliminate every interval of disagreement.

## Reproduction

Run the following commands from the repository root with the PRP dependencies installed.

```sh
python -m benchmarks.prp_spf_timing > /tmp/prp-spf-timing.csv
diff -u results/prp-spf-timing.csv /tmp/prp-spf-timing.csv
python -m unittest discover -s tests -p test_prp_spf_timing.py
```

The gap is measured from the internal failure. The live flag selects withdrawal over an established session. The burst flag selects the six background changes in the original experiment. Each class has its own outcome counts and first sample of the final uninterrupted path. The SPF columns count computations after warm-up, advanced counts timer interventions and route_bytes counts outbound domain 1 ROUTES bytes. Observations follow the first installed next hop for one destination over one second.

## Architectural implications

This result identifies a scheduling dependency in one implementation. A separate IGP and BGP stack could also prioritize a reachable alternative after an exit withdrawal. The next comparison should apply the same event sequence to that stack, record installation order, and measure packet delivery and CPU cost. A [follow-up study](prp-spf-stress.md) varies path structure, control-message loss and local prefix changes. Loop counts remained unchanged in all 216 follow-up pairs. Sustained inbound update rates and alternative availability require separate controls. These results establish neither general loop freedom nor a need to combine the protocols. The scheduling rules remain confined to the simulator.
