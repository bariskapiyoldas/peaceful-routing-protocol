# PRP coordinator fencing and recovery contract

Status: research design note, 31 December 2026. This note defines a testable safety contract for the existing coordinator, witness, journal and ingress models. It does not define a new wire message or allocate protocol code points.

## Safety objective

For every directed resource `e` with capacity `C(e)`, admission must preserve:

`committed_load(e) + outstanding_possible_activation(e) <= C(e)`

An outstanding activation remains charged until its authority is revoked **and** evidence establishes that it can no longer cause traffic on the resource. A disconnected ingress is not evidence of revocation.

## Authority and identity

Each mutating operation is identified by `(domain, writer_epoch, operation_id, flow_id, generation)`. The tuple must be bound to the exact reservation, ingress, path and requested transition. A new writer obtains an externally fenced epoch; its local clock or a recovered journal sequence number is insufficient proof of exclusive authority.

The durable authority reference must bind the exact committed journal image (or an equivalent non-rollback commit position), not merely a valid checksum. After a crash, an incomplete INTENT or an unverifiable complete suffix leaves the affected capacity charged until reconciliation.

## Admission rules

1. **Before activation:** Persist the reservation and authoritative commit reference before issuing any activation permission.
2. **During failover:** The successor first fences the predecessor and reconciles the authoritative journal. It must preserve reservations for permits that could already be installed or delayed in flight.
3. **At ingress:** Reject permits below the persisted generation floor or from a fenced writer. Reboot without a recoverable floor requires isolation and a new fence before rearming.
4. **At retirement:** Receipt of a retirement command is not proof that packets and delayed activations have ceased. Release requires operation-bound retirement evidence and independent observations covering the relevant interval.
5. **On uncertainty:** If witness, journal, ingress floor, or required observation cannot be trusted, withhold new admission for the potentially affected capacity. Do not infer safety from silence, timeout, or a successful control-plane acknowledgment.

## Required adversarial scenarios

| ID | Sequence to explore | Required invariant |
|---|---|---|
| F01 | Old writer commits permit; packet delayed; successor acquires epoch; competing flow requests capacity | Outstanding old permit remains charged until fence and retirement evidence permit release |
| F02 | Old and new writers overlap across partition; old writer attempts post-fence commit | No conflicting authoritative commit is accepted |
| F03 | Valid journal image rolled back by one complete INTENT/COMMIT pair | Witness mismatch prevents admission |
| F04 | Crash after INTENT but before COMMIT; forwarding outcome unknown | Reservation is retained or reconciliation blocks admission |
| F05 | Ingress reboots with missing generation floor; old permit is replayed | Old permit cannot arm; ingress remains isolated |
| F06 | Retirement receipt arrives before delayed activation permit | Late permit rejected; receipt alone does not release reservation |
| F07 | Observation from wrong flow, generation, interval, path or role | Release denied |
| F08 | Second coordinator restart interrupts reconciliation | Previous unresolved claims remain charged |
| F09 | Witness unavailable during commit | No activation authorization escapes |
| F10 | Permanent ingress partition | Safety preserved, even if admission remains blocked |

## Trace evidence required for a passing test

For each explored event, record writer epoch, operation identity, authoritative journal reference, ingress generation floor, installed or potentially installed permits, outstanding resource charges and the admission decision. Assert the capacity invariant after **every** event, not only at the end.

Negative controls should intentionally remove one safety condition (e.g. count silence as revocation, omit the witness high-water mark or accept a replayed permit) and produce a counterexample. Passing deterministic simulations is evidence for the bounded model only; external fencing, durable storage and independent observer behavior still require separate implementations.

## Existing repository coverage

- [Recovery authority](../docs/prp-recovery-authority.md): journal witness, ingress reboot and partition-order exploration.
- [Write-ahead recovery](../docs/prp-write-ahead-recovery.md): incomplete INTENT, committed replay and rollback limitations.
- [Release model](../src/prp_release.py): evidence-bound capacity release.
- [Partition tests](../tests/test_prp_partition.py): delayed permit and competing admission.
- [Ingress recovery tests](../tests/test_prp_ingress_recovery.py): generation floor and replay.
- [WAL tests](../tests/test_prp_wal.py): recovery and record corruption.

F02 (competing live writers under partition) and implementation-grade durability remain open; the existing finite tests must not be interpreted as covering them.
