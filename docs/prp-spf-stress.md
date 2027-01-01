# Exit changes across multiple internal paths

## Experiment

The [earlier study](prp-spf-timing.md) observed fewer loops when a router with an external alternative advanced a pending SPF computation after a directly adjacent origin withdrew an installed prefix. The [stress experiment](../benchmarks/prp_spf_stress.py) asks whether the effect persists when a withdrawal can reach the alternate exit by different paths.

The network has nine routers. Domain 1 contains routers 1, 2, 3, 8 and 9. The external links and relationships follow the [dual-exit fixture](prp-boundary.md). Router 1 reaches the prefix of router 4 through peer 2–4 before the failure and provider 3–5 afterwards. Each internal topology includes links 1–2 and 1–3 plus the following bidirectional links.

| Topology | Additional links | Feature |
|---|---|---|
| Mesh | 2–3, 2–8, 8–3, 8–9, 9–1, 9–3 | Direct and indirect paths between exits |
| Relay | 2–8, 8–3, 2–9, 9–3, 8–9 | Both exits separated by transit routers after the cut |
| Parallel | 2–3, 2–8, 1–8, 3–9, 8–9 | Equal-cost branches from ingress after the cut |

All links have 1 ms delay and 1 Gbit/s capacity. After two seconds of loss-free warm-up, both ends detect loss of 1–2 at time zero. After 25, 75 or 150 ms, link 2–4 fails or router 4 withdraws its advertisement to router 2. Router 5 either leaves its own prefix unchanged or alternately withdraws and restores it every 10 or 50 ms for 400 ms. The destination prefix remains available via router 5.

The loss model marks either zero or 5% of directed link-time slots in expectation. A deterministic hash of seed, sender, interface and millisecond selects the slots. Messages sent in one slot share its fate. Paired runs see the same loss schedule even if the scheduler changes transmission times. This affects simulated control messages only. The experiment sends no data packets.

The [archive](../results/prp-spf-stress.csv) pairs baseline and standby across three topologies, three gaps, two exit events, three update schedules, two loss settings and two seeds. Each run samples all installed next hops recursively from router 1 for each traffic class every millisecond for 1.5 seconds. The loop and missing columns count snapshots with at least one looping branch or at least one branch with a missing route or failed link. The unsafe column counts their union. A snapshot can exhibit both outcomes. These counts measure exposure without assuming a traffic split. The final column gives the start of the last uninterrupted sequence in which every branch reaches the provider path. A value of 1500 indicates an unresolved case at the last sample.

## Findings

Standby produced exactly the same loop counts in every pair. Only the mesh showed a reduction in missing branches. The following totals cover 72 trials per topology per mode. Each cell lists baseline followed by standby. All three classes had identical counts, so the table shows one class.

| Topology | Loop snapshots | Missing snapshots | Union | Trials with timer advanced |
|---|---:|---:|---:|---:|
| Mesh | 16 → 16 | 288 → 36 | 304 → 52 | 30 |
| Relay | 48 → 48 | 388 → 388 | 436 → 436 | 0 |
| Parallel | 100 → 100 | 664 → 664 | 736 → 736 | 30 |

In 16 of 216 pairs, all involving physical peer link loss in the mesh, standby reduced snapshots with a missing branch. The largest reduction was 32 snapshots. No pair exhibited an increase in either failure count. The final provider path became stable earlier in 30 mesh pairs. All trials reached that path within the observation window. Across the five internal routers the total SPF invocation count rose from 4,109 to 4,131. In 22 pairs standby required one extra computation.

The relay case exposes a limitation of the trigger. The old exit and the router with an alternative are separated by transit routers. The rule requires the withdrawing origin to be the immediate next hop. In the parallel network the rule activated in 30 trials without reducing the measured exposure. In one baseline example (25 ms, physical failure, no changes or loss, seed 1), seven snapshots contained a loop and eight contained a missing branch, with eight in their union. A first-hop-only check could overlook one of the outcomes.

The 5% slot schedule dropped 8,588 of 181,014 control transmissions. Router 5 issued 40 local prefix changes at 10 ms intervals, yet only two ROUTES transmissions to router 3 were observed per run. Eight changes at 50 ms intervals produced four or five transmissions including retries. The second interval was added after the first sweep. This tests coalescing under frequent input changes. Sustained high inbound table rates remain untested.

## Resource measurements

The [profile](../results/prp-spf-profile.csv) covers the complete simulated mesh trial with a live withdrawal at 25 ms, 10 ms changes, 5% slot loss and seed 1. The rule fires once. On x86-64 Linux with Python 3.12.16 and cryptography 50.0.0, six alternating-order pairs after warm-up gave median process CPU times of 587.9 ms for baseline and 592.3 ms for standby. Their observed ranges overlapped (536.8–638.1 and 567.1–599.2 ms). Six separate pairs with allocation tracing gave median peak traced Python allocations of 335,304 and 337,897 bytes respectively.

These measurements include setup, virtual time, all routers and path enumeration. Other work ran on the host during measurement. Traced allocations exclude some native memory. The figures cannot isolate the cost of the rule or predict daemon resource usage.

## Reproduction and decision

Run with the PRP Python dependencies installed. The [profile program](../benchmarks/prp_spf_profile.py) produces machine-dependent observations.

```sh
python -m benchmarks.prp_spf_stress > /tmp/prp-spf-stress.csv
diff -u results/prp-spf-stress.csv /tmp/prp-spf-stress.csv
python -m benchmarks.prp_spf_profile > /tmp/prp-spf-profile.csv
python -m unittest discover -s tests -p test_prp_spf_stress.py
```

Keep standby experimental. The direct-neighbor condition limits its reach, and fewer loops in the earlier topology did not carry over to these three fixtures. A comparison with a separate routing stack should preserve the relay and parallel cases, record actual update rates and probe every forwarding branch. These trials provide no evidence that integration is required.
