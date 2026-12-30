# PRP two-flow bounded safety exploration

This verification milestone expands PRP's single-flow transition tests to
**two competing flows** with 100 kbps primary-edge capacity and only
80 kbps backup-edge capacity. The flows demand 60 and 40 kbps, so both
may occupy the primary but cannot both reserve the same backup.

The deterministic model enumerates **65,536 ordered four-event
interleavings**, using 16 possible operations (eight actions for each of
two flows): PREPARE, ACTIVATE, NEW_FORWARDING, OLD_QUIESCENT, FINISH,
CANCEL, RESTART, and RECONCILE.

After every operation the checker verifies:

- No link's total reserved plus exogenous load exceeds capacity.
- Rejected operations do not mutate any modeled transition, generation,
  evidence, reservation, or flow state.
- A transition keeps its original path until a verified finish.
- A verified transition has both evidence classes.
- An activated or verified transition conservatively retains capacity
  on both its primary and backup edges.
- A stale epoch never permits unsafe release, and reconciliation
  requires new generation-bound evidence.

The test also explicitly checks competing backup admission before and
after the first flow's completion. After completion the first flow
still occupies the backup, so the second flow remains inadmissible.

Run `python3 -m unittest tests.test_prp_two_flow_model_check -v` or
the repository's main PRP validation workflow.

**Scope:** This is bounded exhaustive exploration of a deterministic,
single-writer model, not a proof for unbounded executions or arbitrary
topologies. It does not simulate actual forwarding or independently
authenticate evidence, nor does it establish distributed coordinator
agreement. The next research steps are arbitrary-length state exploration
with canonical-state deduplication, persistent checkpoints and explicit
message delivery/reordering models. No real-network tests are a pre-RFC
milestone.
