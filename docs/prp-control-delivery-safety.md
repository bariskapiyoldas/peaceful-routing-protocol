# PRP control delivery: reordering, loss and replay

This abstract reference model adds a bounded non-FIFO channel to the
capacity-safe recovery state machine. The channel may reorder, duplicate
or drop ACTIVATE, NEW_FORWARDING, OLD_QUIESCENT and FINISH messages.

## Safety rule

A message MUST identify a flow, target, generation and coordinator
epoch. The coordinator MUST reject any message for an absent, stale or
fenced transition. FINISH MUST NOT release old-path capacity unless
the current generation has already been activated and both evidence
classes have been recorded.

## Executable verification

`src/prp_control_channel.py` provides the explicit queue and delivery
operations. `tests/test_prp_control_channel.py` explores all 24
permutations of four distinct messages and targeted adversarial cases:
lost OLD_QUIESCENT, duplicate FINISH, stale messages after epoch
reconciliation and late evidence after grant cancellation/reissue.

The model rejects an out-of-order event rather than buffering it.
Retransmission and liveness are separate protocol requirements: safety
may hold even if a missing message prevents completion indefinitely.

**Security boundary:** The control channel is a deterministic abstract
message model. It does not implement wire authentication, independent
attestation of forwarding state, persistent crash storage or distributed
leader consensus. Its results do not establish physical convergence
time or end-to-end security.

No physical-router or real-network tests are required as pre-RFC
milestones.
