# PRP profile 1 experiments

> This PRP-00 voting experiment predates the [routing daemon](prpd-lab.md). The historical profile number does not identify the three-class packet metric profile.

The [working specification](../draft/draft-kapiyoldas-prp-00.txt) describes selection and a small authenticated exchange. The older router laboratory uses a different planner. Neither experiment changes operating system routes.

Run these commands from the repository root on Linux or macOS with Python 3.12.

```sh
python3 -m unittest tests.test_prp_round tests.test_prp_exchange -v
python3 src/prp_benchmark.py
python3 src/prp_benchmark.py --time
```

## What a vote means

Each peer holds a trusted checkpoint for the preceding settled round. Adding an authorized candidate, changing the traffic contract or changing scope clears the streak before scoring. Supplying a different installed path or fabricated wins for unchanged inputs stops selection. The checkpoint is an external input. The caller must preserve it separately from the vote database and must not create it from unconfirmed decisions.

The loopback test binds five UDP sockets in one process. It exchanges 20 REPORT and 20 VOTE datagrams using ten randomly generated pairwise keys. It checks each peer against the round-eight example. Separate tests cover missing, duplicate, early and conflicting contributions, damaged frames, an old round and opening the same SQLite journal in a new peer object. This last test is a logical restart, not a power-loss test. Reusing the journal is required. An operator must fence a member with lost storage.

A chosen plan only proves local receipt of matching durable votes under the stated assumptions. The caller must independently confirm installation and drain. No production key exchange, confidentiality, membership change, automatic retry scheduler or failure recovery is provided. Full records grow with the topology. Reject oversized messages and keep experiments on loopback.

## Comparing selection policies

Two ingresses each choose between a private two-hop path and a two-hop path using the same final link. Rates are in kbit/s. Every directed link has capacity 100 and MTU 1500. Private final links have background 40 and delay 10000 microseconds. First hops have delay 100 microseconds and no background. Only the shared final link can have nonzero loss. All paths meet packet size constraints. The Cartesian product gives 720 static cases.

- Each demand independently takes values 10 through 60 in increments of 10.
- Shared background takes values 0 through 80 in increments of 20.
- Shared delay is 1000 or 12000 microseconds. Shared loss is 0 or 50000 parts per million.

Both demands start on private paths. SPF minimizes delay. Independent CSPF filters paths by testing each ingress alone against the starting assignment and then minimizes delay. The central reference enumerates all four assignments, minimizing peak load, then total delay, then moves. PRP applies its weighted policy for eight consecutive rounds with fixed measurements and initial streaks of zero. The first possible move is in the last round. No baseline models a vendor implementation.

| Policy | Cases above capacity | Mean peak (%) | Mean path delay (microseconds) | Path changes |
|---|---:|---:|---:|---:|
| SPF | 198 | 97.89 | 5600.00 | 720 |
| Independent CSPF | 94 | 89.72 | 6500.00 | 576 |
| Central enumeration | 0 | 78.39 | 8380.56 | 456 |
| PRP | 0 | 80.10 | 9384.72 | 288 |

Peak is the highest final link utilization per case, averaged over all cases. Delay is the unweighted mean of configured path delays, including overloaded cases. It omits queueing. Changes count final paths differing from the initial ones. The central reference achieved lower mean peak and delay than PRP. PRP moved fewer demands. No throughput or latency advantage follows from these results.

The optional timer reports local Python computation per case, including eight PRP rounds versus one decision by each baseline. It excludes transport, agreement, installation and drain. These enumerated cases are neither deployment frequencies nor a benchmark of convergence speed. They do not cover arbitrary topologies, time-varying loads or scaling.
