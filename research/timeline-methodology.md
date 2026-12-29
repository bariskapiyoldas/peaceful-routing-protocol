# Time-indexed recovery experiment (v0)

Run:

```sh
python3 -m unittest tests.test_research_timeline -v
python3 -m research.capacity_timeline --seed 2027 --cases 1000 --steps 12 --output /tmp/research-timeline.csv
```

The synthetic model has one shared resource, a 1-second accounting interval, background 57 Gbit/s, new demand 20 Gbit/s and old rate at most 38 Gbit/s. A finite old-path contribution persists for a sampled number of steps after path selection. The drain observer reports completion after an additional sampled delay (0–3 steps). A trusted partial upper bound is assumed available from the start; it always dominates the actual old contribution.

Three policies see the **same exogenous old-load schedule** for each case. A policy admits the new 20 Gbit/s flow at most once. `over_capacity` records any interval with actual offered load greater than 100 Gbit/s. The model is deliberately simplified: no actual packets, queues, link sharing, dynamic route updates, losses, uncertain observations, or physical hardware. The persistent old load represents a synthetic residual contribution, **not a modeled queue in bytes**.

This demonstrates only internal behavior under its chosen bounds. It cannot estimate how often overload occurs in operational networks. In particular, the partial-bound policy receives an oracle-quality upper bound and must not be compared as though the evidence were free or implementable. Future experiments must model the cost, staleness and error of obtaining that evidence.

Do not label these outputs empirical network measurements or claim they validate an IETF protocol.
