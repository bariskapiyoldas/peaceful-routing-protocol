# Finite-backlog evidence experiment

A discrete-time **fluid backlog** extension is provided in `research/queue_experiment.py`. It differs from the prior exogenous-duration experiment by decrementing a finite outstanding backlog by a capped per-step service amount. Queue units are equivalent to Gbit sent during a one-second interval, not bytes in an actual router. This is still not packet-level queue simulation.

Four policies are compared: immediate path acknowledgement; confirmed zero after the final busy step plus telemetry lag; a deliberately invalid stale-zero report; and an oracle-quality fresh bound computed from known initial backlog and drain rate. The stale-zero policy is an unsafe **negative control**, not a real protocol behavior claim. A fresh bound requires assumptions that are unavailable to many deployed observers.

Reproduce:
```sh
python3 -m unittest tests.test_queue_experiment -v
python3 -m research.queue_experiment --output /tmp/queue-experiment.csv
```

The parameter grid has six initial backlog values, four service rates and four observation lags (96 cases), each run for 20 one-second steps. This is a deterministic grid, not a random sample. A reviewer should not generalize its event frequencies to field networks.

**Scientific limitations:** one resource, fixed background, deterministic service, no stochastic arrivals, no packet drops, no cross traffic variation, no independent telemetry measurement, and no hardware. The existing manuscript's original result tables are **not** replaced by this new experiment until outputs have been verified and discussed.
