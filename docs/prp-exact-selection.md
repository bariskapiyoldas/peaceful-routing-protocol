# Exact multi-metric selection with a bounded work budget

> The search procedure below is an alternative research model. The [current routing implementation](../prpd/spf.py) uses shortest paths and loop-free alternates.

The [reference selector](../src/prp_exact_selection.py) implements the same
local objective and feasibility tests as [Profile 0](prp-metric-profiles.md).
It replaces exhaustive candidate enumeration in the bounded topology-freshness
profile. Candidate selection never creates a grant. The capacity coordinator
must separately validate and reserve the selected path.

## Objective and reduction

For a feasible simple path p, let U(p) be the maximum projected link
utilization in parts per million, A(p) the sum of weighted delay and jitter,
and Q(p) the sum of link loss penalties before capping. Set C = 1000000.
All weights and link contributions are nonnegative integers. The score is

```
F(p) = W_util * U(p) + A(p) + W_loss * min(C, Q(p)).
```

Capacity, MTU, freshness, a forbidden-node set and endpoint constraints
are hard filters. The demand contributes no additional load on edges of its
already charged active path. It contributes its declared rate on other edges.
Policy precedes metric ranking. If a path-specific policy map is configured,
only its explicitly listed paths are eligible and the selector evaluates
them directly while ranking by policy tier before numeric score.

For equal administrative preference, enumerate the distinct projected
utilizations of the feasible edges. At each threshold u, permit only edges
with projected utilization at most u. Since a path's maximum is always the
utilization of an edge, an optimum is represented at its exact threshold.
For each threshold, solve two additive objectives over paths of at most H hops:

```
G1(p,u) = W_util * u + A(p) + W_loss * Q(p)
G2(p,u) = W_util * u + A(p) + W_loss * C
```

Both are upper bounds on the actual F(p) for a path admitted by u. The
minimum of the two equals F(p) when u = U(p). Therefore minimizing over p,
u and the two branches recovers the exact minimum. In each branch,
the fixed utilization and, for G2, fixed loss term have no effect on
the additive shortest path calculation. If W_util is zero, one threshold
is sufficient; if W_loss is zero, one branch is sufficient.

A hop-bounded Bellman recurrence computes minimum additive walk cost. Start
with zero cost at the target and no finite value at other vertices. In each
of H iterations, preserve shorter walks and consider extending a previous
walk by one permitted edge. Every simple path is a walk, and each permitted
walk with a repeated vertex can have its cycle removed without increasing
its nonnegative additive cost or hop count. Thus this minimum is also
attainable by a simple path.

For ties, reconstruct the lexicographically smallest optimum: examine next
vertices in lexical order and choose the first whose edge cost plus the
least suffix cost equals the remaining optimum. Exclude all already used
vertices in each suffix computation. Cycle removal guarantees a feasible
simple suffix whenever the walk optimum fits. This also handles zero-cost
edges and cycles. It is not sufficient to apply a tie-break to only one
arbitrary shortest walk. Evaluate each reconstructed path with the original
capped score and actual bottleneck, then keep the best. Separately evaluate
the active path (if eligible) so it wins any exact score tie. This implements
the existing lexicographic and active-path preference order.

Thresholds whose utilization term alone exceeds a known feasible score
cannot contain an improving path with that exact bottleneck. Skip an
additive branch whose minimum surrogate exceeds a known feasible score.
Neither pruning rule discards a necessary representative of an optimum,
since every optimum has a representative with equal surrogate at its
own bottleneck. Equality is not pruned, so tie-breaking remains correct.

## Bounds and limits

At most E distinct thresholds exist for E feasible edges. The recurrence
requires at most H edge passes per call. Reconstruction makes at most E
suffix queries per branch because it visits each prefix vertex once and
checks each of its outgoing edges at most once. This is a polynomial bound
in E and H for this specific objective and a fixed graph. It does not extend
to arbitrary multi-constrained or path-dependent objectives. Dense graphs
with many distinct utilization values can still be expensive; the bound
is not a latency guarantee or claim of universal improvement.

The work budget charges examined preprocessing, graph-building, DP and
reconstruction edges and candidate-evaluation edges, plus each policy entry.
It does not count allocations, sorting comparisons, integer bit complexity,
or real CPU time. Explicit edge and policy-entry limits and the hop limit
further bound the experiment. If that budget is exceeded the algorithm
raises SearchLimit rather than using an unproved incumbent. A caller may
retain an independently valid existing path or hold new admission. No
capacity release follows from failure to compute an optimum. For an
explicit allowlist, only its paths are visited.

## Reproduction and comparison

```sh
python3 -m benchmarks.prp_exact_selection
python3 -m unittest tests.test_prp_exact_selection -v
```

The first experiment compares the full Evaluation object with the
historical exhaustive selector on 1600 deterministic cases: 80 generated
directed graphs, five metric profiles including zero weights and freshness,
two packet sizes, and implicit or explicit path policy. Hop limits,
active demand, forbidden vertices, high loss, stale samples, and missing
directed links vary. The exhaustive oracle is independently implemented.

The second experiment uses homogeneous complete directed graphs, constant
projected load, unit delay, zero loss weight, and at most eight hops.
The unique score optimum is the direct edge. Counts of simple paths are
analytical, using the sum of permutations of the intermediate vertices.
The two smallest graphs are also exhaustively evaluated; larger graphs
are checked against the analytical optimum. Predicted exact work units
for this specific implementation are shown below and checked by the
regressions.

| Routers | Directed edges | Hop bound | Simple paths (analytic) | Exact work units |
| ---: | ---: | ---: | ---: | ---: |
| 6 | 30 | 5 | 65 | 366 |
| 8 | 56 | 7 | 1957 | 904 |
| 10 | 90 | 8 | 69281 | 1810 |
| 12 | 132 | 8 | 792101 | 3180 |
| 16 | 240 | 8 | 19726085 | 7696 |
| 24 | 552 | 8 | 916608485 | 26520 |

The columns measure different quantities, not a CPU speedup ratio. Only one
candidate evaluation is needed per homogeneous graph, but the computation
still costs graph scanning and dynamic programming. Performance on
asymmetric networks with numerous thresholds requires further work.
Multi-hop forwarding consistency and asynchronous failure recovery are
separate problems. A simple selected path alone does not ensure that
routers using different topology views install a loop-free forwarding state.

## Scope of contribution

This is a reduction for the existing PRP prototype score and a reproducible,
budgeted implementation. The shortest-path recurrence and threshold
enumeration are established algorithmic techniques; no first-of-its-kind
or standards-level performance claim is made. The result does not apply
to arbitrary loss probabilities, multiple additive constraints, arbitrary
policy path ordering, uncertain measured metrics, or concurrent capacity
admissions. The existing authenticated recovery and retirement evidence
still gate reuse of capacity.
