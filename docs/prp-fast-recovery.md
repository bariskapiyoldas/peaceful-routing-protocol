# PRP Fast Recovery: event-driven design and measurement boundaries

The **fast path** uses an already reserved and (externally) preinstalled
edge-disjoint backup. A local failure signal triggers an O(1) cached decision,
without waiting for LSDB flooding, global convergence or a new path search.
The **slow path** updates the topology and selects/coordinates a permanent route.

## Deterministic timeline

`src/prp_event_engine.py` models three separate delays in microseconds:

- Local detection delay (default 1,000 us, *assumed*, not measured).
- Local switch decision delay (default 100 us, *assumed*, not measured).
- Control-plane reconvergence delay (default 10,000 us, *assumed*, not measured).

The simulated recovery time is detection plus switch delay, **not** real
packet-loss duration. Preinstallation is represented by a caller-supplied
boolean, not a FIB acknowledgement. With no preinstallation, fast switching
fails closed. The model deliberately retains old and new reservations until
an external verification/release process completes.

Run the scenario tests:

```sh
python3 -m unittest tests.test_prp_event_engine tests.test_prp_fast_protection -v
```

Measure only cached Python decision overhead:

```sh
python3 -m benchmarks.prp_fast_protection
```

## Safety and performance design rules

1. Never perform path enumeration or LSDB synchronization on the local
   failure trigger path.
2. Pre-reserve alternate capacity; do not double-count shared path edges.
3. Invalidate only backups affected by a newly unavailable edge. Keep
   unrelated backup grants hot to avoid unnecessary recalculation.
4. Hold in-flight reservations until verified forwarding and old-path release
   evidence; never infer this from a timer or route-computation completion.
5. Separate simulated logical time, Python decision latency, control-plane
   convergence, FIB programming and actual packet interruption in reporting.
6. Do not claim sub-50ms failover without hardware or packet-level evidence.

## Missing before real-network performance claims

Authenticated failure signaling; BFD or equivalent detection integration;
FIB preinstallation and acknowledgement; link/node/SRLG disjointness;
restart-safe durable grants; high-concurrency scheduler; packet replay and
reordering checks; controlled traffic generation and packet-capture timestamp
analysis; p50/p95/p99 failover and loss measurements across topology sizes.
