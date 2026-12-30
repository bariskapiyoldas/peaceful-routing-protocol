# PRP epoch reconciliation and safe fast recovery

## Coordinator restart safety

The single-writer reference model now supports explicit reconciliation
after an epoch change. A transition prepared before a crash may have
already reached forwarding activation even if that fact was not persisted.
Therefore, the coordinator MUST conservatively retain the **union** of
old-path and backup-path reservations.

The `reconcile(flow)` operation:

1. Requires an existing transition fenced by an older coordinator epoch.
2. Allocates a fresh grant generation in the new epoch.
3. Conservatively enters the `activated` phase, including when the old
   transition was only `prepared`.
4. Discards pre-restart evidence and keeps both path reservations.
5. Requires new `new_forwarding` and `old_quiescent` evidence bound
   to the new generation and epoch before old capacity can be freed.

A second reconciliation in the same epoch is rejected. Stale grants
cannot mutate a reconciled transition. A failed reconciliation cannot
release reserved capacity.

## Bounded verification

`tests/test_prp_epoch_reconciliation.py` checks crash-after-activation,
crash-after-prepare, stale evidence rejection, idempotence fencing and
the unified `CapacitySafeFastRecovery` path.

The model intentionally uses no physical router, kernel forwarding
table, network namespace or real-network performance requirement.

## Remaining limitations

This is **logical** epoch reconciliation within a single in-memory
coordinator. It is not persistent storage, quorum agreement, leader
election or an authenticated distributed recovery protocol. Evidence
objects are caller assertions; the model does not independently verify
that forwarding has stopped. A process crash that destroys all state
requires a durable checkpoint or safe external state reconstruction.
The reference model therefore proves neither distributed safety nor
actual fast-failover latency.

Next research steps: durable abstract state snapshots, crash-state
reconstruction with adversarial event exploration, multiple overlapping
flow transitions and a specification-level state-machine trace.
