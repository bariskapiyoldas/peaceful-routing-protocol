# PRP metric profiles and path selection (research specification)

> The experimental selector in this note uses feasibility filters and weights distinct from the [PRP-09 cost implementation](../prpd/metrics.py). Its capacity checks do not run in the routing daemon.

**Status:** Prototype semantics. Not an IETF-agreed protocol profile. Reference implementation: `src/prp_multimetric.py`.

## Decision stages

1. **Reachability:** derive candidate paths from topology/reachability information. The metric engine does not discover paths.
2. **Policy:** filter unauthorized routes and group remaining candidates into administrative preference tiers. A lower-priority tier cannot beat a higher-priority tier merely by offering lower delay.
3. **Hard feasibility:** require known directed links, no node loops, adequate effective MTU and capacity. Demand rates must include encapsulation overhead at the selected accounting layer.
4. **Multi-metric ranking:** evaluate only feasible paths in the highest available policy tier.
5. **Stability and installation:** use deterministic tie-breaking; a production protocol will require hysteresis, measurement freshness, rate envelopes, independent drain evidence and safe rollback. These are **not implemented** by the current selector.

## Profile 0 (prototype; not a registered wire identifier)

All values are nonnegative integers. The current code uses capacity and load in kbit/s, delay and jitter in microseconds, and loss in parts per million. Peak utilization is floor(1,000,000 * projected_load / capacity), evaluated per directed edge. Path delay and jitter are sums. Loss is capped sum of link loss parts-per-million, a **ranking penalty only**, not end-to-end probability.

```text
score = W_util * peak_utilization_ppm
      + W_delay * sum_delay_us
      + W_loss * min(1000000, sum_link_loss_ppm)
      + W_jitter * sum_jitter_us
```

The formula uses exact integer arithmetic. The weights are profile parameters and must be distributed/configured consistently where deterministic equality is required. Units are not inherently interchangeable; operators must select profiles deliberately.

Tie-break order: (1) highest policy tier; (2) lowest numeric score; (3) current active path if otherwise tied; (4) lexicographically smallest node sequence. This is an experimental local selector, not a standardized route selection rule.

## Capacity safety

For each path edge, projected load includes existing traffic. If the edge is on the active path, the same demand is not charged twice. If it is not, the new demand requires additional capacity. Old-path reservations are **not released** simply because a new path is proposed. This checks one candidate against a supplied snapshot; it does **not** by itself protect against multiple independently computed concurrent migrations. The PRP-00 round coordinator explores that separate problem.

## Measurement and trust

The prototype now supports optional fail-closed measurement age checking via `Profile.max_measurement_age_rounds` and `current_round`. When enabled, every traversed link must have a sample round within the inclusive age limit; missing or future-dated samples make a candidate infeasible. A current round is required whenever freshness checking is enabled. Directed link identity must match its topology key, and a replacement candidate must retain the active path endpoints. The default profile leaves freshness checking disabled for compatibility with earlier experiments. This is a local round counter, not a wall-clock synchronization or authenticated telemetry protocol. Measurements still need source authentication, smoothing, confidence, and failure handling. Cross-AS utilization and loss cannot be presumed truthful or comparable. Missing metrics should trigger an explicit policy fallback rather than being silently treated as zero.

## Planned profiles

- **Low latency:** prioritize delay and jitter after feasibility and policy.
- **Bulk throughput:** prioritize spare capacity and projected utilization.
- **Loss sensitive:** prioritize bounded loss penalty and stability.
- **Balanced:** configurable profile; not a universal objective.

Future research must test route oscillation, link failures, stale metrics, parallel links, shared-risk groups, policy loops, per-traffic-class RIBs and safe multi-ingress transitions.

## Exact bounded search

The [exact selector](prp-exact-selection.md) reduces Profile 0 to bottleneck thresholds and two hop-bounded additive searches per threshold, preserving feasibility, policy and deterministic ties. It is integrated into the bounded freshness profile. The historical exhaustive discovery model remains an independent comparison oracle. Search exhaustion returns no proven optimum and never releases a reservation.
