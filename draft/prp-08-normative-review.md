# PRP-08 normative review — packet transport and replay

Status: OPEN REVIEW (not a claim of implementation correctness). Revision remains `-08`. The published `-07` is untouched.

## Source inspected

- `draft/draft-kapiyoldas-prp-08.src`, sections “Protocol Packet Formats”, “Segmentation (Version 3)” and “Neighbor Discovery and Adjacency”.
- Generated `draft/draft-kapiyoldas-prp-08.txt`.
- `draft/make_core.py` (source-to-RFCXML generator).

## Finding R1 — strict packet-number ordering versus UDP reordering (high priority)

The receiver rejects any packet with a number <= the last accepted packet from the sender on that interface. Segment packets carry independent numbers. A segment received after a higher-numbered segment is therefore discarded even when it belongs to a legitimate outstanding message. The draft acknowledges that retransmission is required. **This is a documented availability/interoperability limitation, not evidence of an exploitable vulnerability.**

Decision required: retain strict ordering and explicitly measure retransmission/convergence costs, or define a bounded anti-replay window with precise accepted-number bitmap semantics. A window must be keyed to authenticated peer identity, interface and boot epoch, with unambiguous reset/eviction rules. Do not change wire behavior until tests exist.

## Finding R2 — replay state and restart invariants (high priority)

The boot number is specified as a strictly increasing 32-bit value; the packet number combines it with a 32-bit counter. The text must specify what happens on boot-number exhaustion, counter exhaustion, loss/corruption of durable boot state, and authenticated neighbor restart. Restart handling must never silently allow an older epoch to be replayed. Review whether the receive-side “last accepted” state survives adjacency loss and interface restart.

## Finding R3 — reassembly resource limits (high priority)

The specification permits 8 incomplete messages per interface, each up to 524288 bytes (up to 4 MiB of message data per interface before metadata and packet buffers). Confirm actual memory caps, duplicate handling, expiry and eviction behavior, including multiple authenticated senders or session changes. Define which pending assembly is evicted at capacity, or explicitly state the deterministic implementation policy.

## Finding R4 — pacing and transport guidance (medium priority)

A sender SHOULD pace segments; the reference behavior is a burst of up to 64 followed by 2000 packets/s. A fixed per-interface rate is not automatically congestion control under RFC 8085. Document test conditions, fairness, queue limits, and the effect on HELLO processing. Do not claim general Internet-safe congestion behavior without evidence.

## Finding R5 — source-of-truth and publication (medium priority)

`-08.src` is the editable source; `make_core.py` generates `-08.xml`. Generated XML and text must be regenerated after normative edits. No Datatracker upload until source, generated artifacts, test vectors, and documented implementation behavior agree.

## Acceptance tests to add

1. In-order segmentation and successful single acknowledgment.
2. Two reordered segments, with observed retransmission and no false ACK.
3. Duplicate and stale packet numbers; no protocol-state mutation.
4. Delayed segment after adjacency reset; old session not accepted.
5. Boot/counter exhaustion and persistent-state failure behavior.
6. Eight incomplete assemblies, ninth incoming assembly, and expiry.
7. Segment pacing under simultaneous HELLO and LSP traffic.
8. Packet version 2 versus 3 mismatch and malformed segment boundaries.

## Exit criteria

- Every normative requirement has a deterministic pass/fail test or an explicitly documented unimplemented limitation.
- No silent change to the on-wire protocol.
- Generated RFCXML and text match the source.
- Unit/integration tests and `idnits` results are recorded with commands, environment, and date.
- Independent review remains required before claiming interoperability or RFC readiness.
