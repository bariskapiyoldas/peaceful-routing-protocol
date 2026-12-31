# Experimental recovery record, version 1

The [RFCXML candidate](../draft/draft-kapiyoldas-prp-03.xml) defines the byte format for the bounded recovery profile. [Python reference](../src/prp_recovery_wire.py) · [Independent JavaScript codec](../verification/prp_recovery_codec.mjs) · [Tests](../tests/test_prp_recovery_wire.py).

Run these commands from the repository root:

```sh
python3 -m unittest tests.test_prp_recovery_wire -v
node verification/prp_recovery_codec.mjs
```

## Authorization and ordering

Provision a writer, ingress and two observation roles within one domain. Supply a distinct 32-byte secret for each directed peer pair. The receiver selects the key using the expected authenticated channel identity and checks the identities inside the record. Keys for different roles are not interchangeable. The fixtures use public deterministic test keys and provide no security outside the tests.

The writer issues ARM only after it has charged both paths and published activation in the authoritative journal. The ingress checks its local fence and generation floor. It can accept a delayed ARM in its current epoch even when the writer has recovered in a higher epoch. This behavior is intentional: both reservations must be held until the remote slot is fenced or retired. No per-packet query of the journal is required.

RETIRE and RETIRED bind the current witness reference, a barrier identifier, and the two paths. The assurance service opens the observation interval after retirement. One delivery observation and one quiescence observation, both from their configured sources and bound to the exact same reference and barrier, are required. FINISH and KEEP_PRIMARY are local conditional journal operations. No unauthenticated completion command is needed. Duplicate retirement can repeat a receipt; duplicate ARM cannot rearm. Duplicate or mixed observation batches do not complete.

The reference codec covers one-shot permits at the sender and receiver and the two completion directions. Trust in the coordinator, observer truth, the generation floor and the authoritative witness remains an external prerequisite. An authenticated lie is still a lie. Pairwise HMAC does not give third parties non-repudiation, does not encrypt the payload and cannot tolerate a compromised endpoint. Reprovisioning keys does not by itself prove quiescence.

## Interoperability evidence

The [fixed record](../verification/prp_recovery_vector.hex) uses a key containing octets 0 through 31, type NEW_FORWARDING, domain blue, writer epoch 2, journal pair count 3, permit generation 4, barrier 5, digest of 32 octets 0xab, identities delivery and writer, flow x, and paths a-b-d and a-e-d. The [grid](../verification/prp_recovery_grid.hex) contains 14 additional complete frames covering each type with 1 and the maximum unsigned 64-bit value in the integer fields. ARM uses barrier zero in both cases.

Both implementations encode and decode all 15 frames and reject a single-bit mutation at each byte of the fixed record. Python also tests authenticated malformed records, invalid roles and context, old epochs, invalid retirement, incomplete and mixed batches, and exact replays after completion. Two codecs agreeing on fixtures is limited interoperability evidence. There is no independent routing or recovery-state-machine implementation yet.

## Transport boundaries

The format is a bounded record for offline exchange. No port, discovery, session negotiation, datagram retransmission schedule, congestion control, fragmentation mechanism, or Internet transport has been allocated or specified. A transport carrying this record must supply its exact length and deliver complete records without truncation. Reject invalid records before mutation. Frame loss can prevent progress without freeing reservations. The broader routing architecture still lacks interoperable reachability and policy exchanges.

## Lost retirement requests and receipts

The [writer retry model](../src/prp_retirement_retry.py) repeats the original
RETIRE bytes within a caller-supplied attempt budget. Stop sending after the
first matching RETIRED or exhaustion. A delayed response can still arrive
after the final send while the same exchange remains active. Discard the
exchange if the writer or witness reference changes. A receipt only confirms
retirement. The assurance service must still establish a fresh observation
interval and the writer must validate both observations through completion.

Run `python3 -m unittest tests.test_prp_retirement_retry -v`. The test enumerates
27 three-position input sequences, each position selecting request loss,
receipt loss or delivery. Unused suffixes after success count separately.
19 sequences deliver a receipt and 8 exhaust the budget without one. Both
reservations remain charged in all 27. The ingress restarts with its floor
after each delivered request, then rejects a delayed ARM. Separate tests
cover a wrong barrier, a delayed receipt and writer replacement. These counts
describe the input grid, not measured availability. Timers, persistence of
retry state and reliable transport remain outside the experiment.
