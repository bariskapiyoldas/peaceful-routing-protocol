# Crash recovery: versioned coordinator checkpoint

PRP now has a deterministic checkpoint serialization and restore model:
`src/prp_checkpoint.py`. The model captures active flows, admission
demands, generation counters, pending transition paths and phases,
and coordinator epoch in canonical JSON with a SHA-256 integrity
checksum.

## Recovery rules

1. The recovery epoch MUST be strictly greater than the checkpoint
   epoch. Old grants and evidence are fenced.
2. Restore MUST re-establish both active and pending target capacity
   reservations before the coordinator can accept new transitions.
3. Every pending transition, including one recorded as PREPARED or
   VERIFIED, is conservatively reconciled as ACTIVATED in the new
   epoch with a new generation.
4. No pre-crash evidence is trusted after restart. Fresh
   NEW_FORWARDING and OLD_QUIESCENT observations are required to
   finish and release old-path capacity.
5. Invalid checksums, unsupported versions, inconsistent records,
   impossible paths and capacity violations MUST fail restore.
   Recovery MUST NOT silently discard a pending reservation.

## Test coverage

`tests/test_prp_checkpoint.py` checks prepared and verified
transition recovery, multi-flow reservations, corrupted checkpoints,
epoch monotonicity, changed capacity and completed transitions.

## Limitations and threat model

The SHA-256 checksum is **not** a MAC or signature; it detects
accidental corruption, not malicious alteration. The model assumes
a trustworthy checkpoint and authoritative epoch allocation.
It does not provide durable disk writes, atomic fsync/rename,
transactional persistence, distributed leader fencing, real
forwarding observation or a protocol for discovering state lost
between the last checkpoint and a crash. A stale checkpoint can
understate reservations; a production design MUST prevent stale
snapshot reuse through a durable write-ahead log or equivalent
conservative external reconciliation before admitting traffic.

This milestone validates *recovery from a complete, trustworthy
snapshot* only. It is not a claim of crash-consistent deployment
or a distributed safety proof.
