# Transient forwarding loops during an exit change

A customer can receive the expected domain path while internal routers disagree about the next hop. In a seven-router PRP simulation, a burst of updates to an unrelated prefix coincided with an 80 ms forwarding loop during failover. The paired run without those updates had one unreachable sample and no observed loop. Both runs ended on the same permitted provider path.

This case gives a separate IGP and BGP implementation a concrete comparison to run. It leaves open whether the shared PRP implementation contributes to the loop or whether separate protocols with comparable scheduling would behave similarly.

## Topology and policy

Routers 1, 2 and 3 form a triangle in domain 1. Router 1 is the observation point. Every other router has its own domain, numbered by router ID. Router 4 originates 10.0.4.0/24. Domain 1 prefers the direct peer route at router 2 over the provider route at router 3 via domain 5. Router 4 is a customer of router 5. Router 1 also connects to peer 6 and customer 7. Each router originates 10.0.R.0/24 where R is its ID.

The monitor decodes outbound PRP packets from domain 1 on all four external links, including startup. It permits local prefixes and customer 7's prefix towards peers and the provider. Customer 7 may receive local prefixes, the peer 6 and provider 5 prefixes and the destination via domain paths (1, 4) or (1, 5, 4). Every prefix length and path must match the fixture. The monitor rejects unexpected message types, including external link-state advertisements. All tables fit in single packets. No forbidden export was observed. These checks cover the listed routes and message types only.

## A reproducible loop

After two seconds of warm-up, both endpoints detect the loss of link 1–2 at time zero. The preferred exit remains reachable via router 3. At 75 ms both endpoints detect loss of the peering link 2–4. The table shows installed next hops for 10.0.4.0/24 in the balanced class with background updates.

| Virtual time (ms) | Router 1 | Router 2 | Router 3 | Path from router 1 |
|---|---|---|---|---|
| 0–74 | 3 | 4 | 2 | 1 → 3 → 2 → 4 |
| 75 | 3 | absent | 2 | Stops at 2 |
| 76–155 | 3 | 3 | 2 | 1 → 3 → 2 → 3 |
| 156–999 | 3 | 3 | 5 | 1 → 3 → 5 → 4 |

Without background updates router 3 switches to 5 at 76 ms. With updates, the two routers install their new next hops at different times. The test records this ordering. Isolating the contribution of SPF scheduling requires a separate intervention.

## Paired trials

Router 5 withdraws its own prefix at 0, 20 and 40 ms and restores it at 10, 30 and 50 ms. Its route to router 4 stays available. Six local changes produce three ROUTES transmissions from 5 to 3 in each burst trial. The control omits all six changes.

| Gap from internal to external failure (ms) | Unreachable samples without burst | Unreachable samples with burst | Loop samples with burst |
|---|---|---|---|
| 5 / 10 | 7 / 2 | 7 / 2 | 0 / 0 |
| 15 / 20 / 25 / 30 | 1 / 1 / 1 / 1 | 18 / 13 / 8 / 3 | 0 throughout |
| 35 / 40 / 45 / 50 | 1 / 1 / 1 / 1 | 39 / 34 / 29 / 24 | 0 throughout |
| 75 / 100 | 1 / 1 | 1 / 56 | 80 / 0 |

The sweep followed an initial observation at 25 ms. Only the 75 ms burst case produced a sampled loop. The matrix also includes no failure, either failure alone, external failure first by 25 ms and both callback orders at the same instant. No control without background changes produced a sampled loop. All cases reached the expected path by the end of the observation window.

## Withdrawal with the peering session up

A separate [paired test](../tests/test_prp_boundary.py) repeats the 75 ms case while keeping link 2–4 up. A fixture on router 4 filters the destination only from its exports to router 2. The normal sender transmits a replacement table. Router 5 retains its route. The test checks that router 2 loses the peer route and the session identifiers remain unchanged.

| Event at 75 ms | Background changes | Unreachable samples | Loop samples | Final path from (ms) |
|---|---|---:|---:|---:|
| Link down | None | 1 | 0 | 76 |
| Link down | Six | 1 | 80 | 156 |
| Live withdrawal | None | 0 | 1 | 77 |
| Live withdrawal | Six | 0 | 80 | 156 |

In both live trials router 2 switches at 76 ms. Router 3 switches at 77 or 156 ms. A burst is therefore unnecessary for a loop in this fixture. Its presence extends the observed disagreement by 79 samples in the live pair. This is a targeted follow-up selected after the sweep. The six additional simulations (two settings and three boots) are reproduced by the unit test and excluded from the sweep CSV.

## Reproduction and limits

Run from the repository root with the PRP Python dependencies installed.

```sh
python -m benchmarks.prp_boundary > /tmp/prp-boundary.csv
diff -u results/prp-boundary.csv /tmp/prp-boundary.csv
python -m unittest discover -s tests -p test_prp_boundary.py
```

The [experiment](../benchmarks/prp_boundary.py) uses packet version 3, 1 ms links, 1 Gbit/s, no random loss, load feedback off, zero local delay and simulator seed 1. Boot values 1–3 vary session and jitter sequences. The [archive](../results/prp-boundary.csv) contains 18 schedules × two burst settings × three boots = 108 simulations. Each has three class rows with identical outcome counts across classes and boots for each setting. They are correlated observations.

Each millisecond from 0 through 999, after local events and before the next simulator step, the observer follows the first installed next hop from 1 to 4. Peer, provider, unreachable and loop counts sum to 1,000 per row. The final_from_ms field gives the first sample of the uninterrupted final path through the end of the window. Table counts and outbound ROUTES bytes exclude warm-up and repeat across class rows. Count them once per simulation. The [regression test](../tests/test_prp_boundary.py) preserves the observed failure for comparison with future repairs.

These are virtual forwarding snapshots. They cannot establish packet loss, loop frequency in operational networks or a speed advantage. Physical adjacency loss here differs from receiving a withdrawal over a live session. Next controls include a wider live-withdrawal sweep, an identical separate-stack trial, packet probes, CPU and memory measurements and independent replication.
