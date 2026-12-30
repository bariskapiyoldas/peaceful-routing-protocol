# PRP canonical-state safety exploration

PRP now has two complementary deterministic model-checking approaches:

1. **Fixed-length event enumeration:** 65,536 four-event sequences for
   two flows sharing an oversubscribed backup, including restart and
   epoch reconciliation.
2. **Canonical-state breadth-first exploration:** Follow each reachable
   unique model state for up to six control events, merging traces
   with identical active flows, grants, epochs, evidence, reservations
   and transition phases.

The BFS checker is `tests/test_prp_state_space.py`. It checks capacity
invariants and fail-closed rejected operations after each transition.
If an invariant fails, the assertion includes the concrete event trace.
The state limit is explicit and causes a test failure rather than silently
reporting incomplete exploration as success.

The bounded checker is deliberately small and reproducible. It does not
claim an unbounded proof, distributed agreement, durable crash recovery,
authenticated independent evidence or packet-level convergence.

### Why canonical states matter

Two event sequences may differ in the order of rejected, duplicated or
independent control messages while ending in the same modeled state.
Exploring that state once reduces redundant work and enables deeper
investigation of the interplay between **pre-reserved fast reroute**
and **safe old-path capacity release**.

Run:

```sh
python3 -m unittest tests.test_prp_state_space -v
```

Next: introduce explicit queued control messages and non-FIFO delivery
into the abstract model, then add a crash/restart snapshot protocol.
These are simulation-only milestones; real-network testing is not part
of the pre-RFC plan.
