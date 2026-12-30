# PRP write-ahead recovery: bounded reference model

`src/prp_wal.py` models an append-only sequence of INTENT/COMMIT
pairs over integrity-checked full coordinator snapshots. Recovery
checks the record sequence, hash linkage, checkpoint integrity,
transition consistency, available capacity, and monotonic recovery
epoch. It rebinds any pending transition to a new epoch and clears
pre-crash forwarding evidence.

A trailing INTENT without COMMIT is **ambiguous**: the model fails
closed rather than assuming that an externally visible activation
did not occur. A complete COMMIT can be replayed conservatively.
`tests/test_prp_wal.py` covers committed replay, incomplete intent,
corruption, missing commit, reordered records, unjournaled mutation
and empty-journal recovery.

## Critical limitations

This is **not a production durable WAL**. No fsync, atomic append,
transactional coupling to external forwarding changes, authenticated
log, leader fencing, or stable-storage implementation exists.
The journal uses full-state records to make recovery invariants
testable; it does not prove that a real crash cannot lose the latest
record. A truncated *complete* suffix (an entire intent/commit pair)
cannot be detected without an independently durable high-water mark
or external reconciliation. A malicious actor can recompute plain
SHA-256 hashes. The caller must guarantee authoritative, complete
records and fencing before accepting new admission.

The protocol requirement is stronger than this model: a coordinator
MUST NOT authorize externally visible forwarding activation before
its corresponding safety-critical reservation is durably committed.
If durability or completeness is uncertain, recovery MUST retain or
reconstruct all potentially active reservations before admitting
more traffic.

This milestone remains deterministic and simulation-only, with no
physical router or OS network testing.
