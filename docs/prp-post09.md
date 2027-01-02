# PRP after revision 09

**Barış Kapıyoldaş** · Protocol designer and draft author

The [published Internet-Draft](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/09/) is the baseline for the following experiments. The [archive check](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/53180678512) verified the repository XML against the IETF copy. No packet changes are proposed here.

## Historical carrier graphs

The [Internet Topology Zoo inputs](../benchmarks/data/README.md) preserve the connectivity of two historical maps after simplifying parallel links. Each graph node represents one simulated router. Original traffic matrices, link characteristics, policy, hardware and operational failure histories are unavailable in this experiment.

The [experiment](../benchmarks/prp_zoo.py) runs packet version 3 with a 100 ms hello interval, 600 ms dead interval, fixed 1 ms delay per link, 1 Gbit/s bandwidth and no random loss. All nodes belong to one domain. At 8 seconds it takes a snapshot, then cuts the non-bridge edge with the longest surviving detour, breaking ties by ascending endpoint IDs. Both ends detect the cut immediately. Further snapshots follow five seconds after the cut and five seconds after restoration.

For each destination a breadth-first search computes hop distances on the intended graph independently of PRP's routing code. Every installed first hop must reduce distance by one, and every such neighbor must appear. With equal costs this checks the whole equal-cost set, including omitted branches. The all-pairs result applies to these snapshots only.

| Input | Nodes | Links | Cut | Surviving detour | Directed pairs per class per snapshot |
| --- | ---: | ---: | --- | ---: | ---: |
| [Colt](../results/prp-colt-2010.csv) | 153 | 177 | 13–31 | 13 hops | 23,256 |
| [Cogentco](../results/prp-cogentco.csv) | 197 | 243 | 4–5 | 12 hops | 38,612 |

All 556,812 source–destination, class and snapshot checks matched the expected next-hop sets. The three classes use the same cost ordering here. The count measures coverage, not independent observations. This experiment cannot establish absence of transient loops, stability under feedback or performance on live carrier networks.

## Border peer exercise

The [Node.js peer](../verification/prp_border_peer.mjs) uses its own binary encoder, decoder and session state. The [test driver](../tests/test_prp_border_peer.py) exchanges whole packets with the Python engine over pipes. Matching packet versions 2 and 3 reach FULL and mismatches stay down. The peer checks a Python-originated prefix, advertises 160 prefixes, repeats a snapshot after a deliberately dropped acknowledgment, withdraws the table and resends an older version. The Python engine must keep the routes withdrawn. The version 3 run delivers three segments in reverse order and checks that a partial table remains invisible.

The restart test terminates the Node.js process with an active table and starts a fresh process with a higher boot number and a new session. The Python router removes the 160 learned routes in all three classes. With version 3 it also clears a partial snapshot. After the next HELLO exchange the test delivers packets retained from the earlier session, verifies their rejection and checks installation of 80 new routes. This tests a remote restart on the scripted link. It leaves local durable-state recovery and independent interoperability open.

The peer has fixed laboratory identities. It implements a subset of border behavior, with a scripted retry. It does not run an internal link-state database, install kernel routes or provide independent external validation. The signed-LSP example checker remains separate.

## Research plan

| Priority | Experiment | Evidence needed for a decision |
| --- | --- | --- |
| 1 | Reproduce the [exit measurements](prp-exit-lab.md) with aligned observation clocks. [First withdrawal trials](prp-exit-lab.md#route-withdrawal) keep the BGP session up but trigger the two sides differently; match the triggers and explain the remaining delay. | Archive raw attempts, local send errors, receive timestamps, confirmed failure times, negotiated timers and installed routes. Retain trials that fail to converge. Separate the influence of each wait from batching cost at larger prefix counts. |
| 2 | Run the indivisible-flow comparison on a live IGP. | Apply identical traffic and measurement schedules to fixed costs, a saturation rule, external steering and PRP. Report excess volume, switching frequency, observation age and installation latency together. Reconcile the [proposed baseline contract](https://github.com/bariskapiyoldas/peaceful-routing-protocol/pull/14) with the published revision before adopting it. |
| 3 | Extend interoperability and fault coverage. | Exchange signed LSPs with a separate peer. Test local restart, expiry, withdrawal during internal repair, and prohibited exports. Obtain reproduction by an implementer outside the project using the published specification. |
| 4 | Reassess publication after technical feedback. | Record open review questions, reproducible negative results and the specific knowledge contributed beyond existing techniques. If existing mechanisms suffice, publish the comparison and retain the laboratory vehicle. Revisit an Independent Stream request only with a defensible experimental contribution. |

## Reproduction

Use Python 3.12 with the repository dependencies and Node.js. Run from the repository root.

```sh
python3 -m benchmarks.prp_zoo colt-2010 > /tmp/prp-colt-2010.csv
diff -u results/prp-colt-2010.csv /tmp/prp-colt-2010.csv
python3 -m benchmarks.prp_zoo cogentco > /tmp/prp-cogentco.csv
diff -u results/prp-cogentco.csv /tmp/prp-cogentco.csv
python3 -m benchmarks.exit_summary > /tmp/prp-exit-summary.csv
diff -u results/prp-exit-summary.csv /tmp/prp-exit-summary.csv
python3 -m unittest discover -s tests -p test_prp_border_peer.py
python3 -m unittest discover -s tests -p test_prp_zoo.py
```

The routine test suite checks archived rows, fixture connectivity and a deliberately incomplete equal-cost set. The two full simulations above are separate, longer runs.
