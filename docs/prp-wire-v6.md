# PRP v6 experimental wire profile

> The v6 label belongs to an earlier framing experiment. PRP revisions 07 to 09 use packet versions 2 and 3. See the [laboratory guide](prpd-lab.md).

This is an **internal laboratory framing profile**, not an IANA-registered transport, a completed PRP wire specification, or a claim of interoperability.

The `src/prp_wire_v6.py` envelope uses network byte order and consists of:
- 4 octets magic `PRP6`
- 1 octet version (1)
- 1 octet message kind
- 2 octets canonical JSON body length
- 8 octets each: area, sender, recipient, boot incarnation
- 8 octets sequence number
- 0–4096 octets canonical ASCII JSON object
- 32 octets HMAC-SHA256 over all preceding bytes

Message kinds: 1 HELLO, 2 SUMMARY, 3 REQUEST, 4 UPDATE, 5 ACK, 6 WITHDRAW. These are **private experimental codes**, not IANA assignments. The caller provisions a unique shared key per peer relationship; there is no automated key exchange or key rotation.

A `NeighborSession` moves to INIT on an authenticated HELLO that does not yet list the receiver, to SYNC on a HELLO that does, and to FULL after a SUMMARY with a database generation followed by an ACK with explicit synchronization confirmation. A later one-way HELLO returns the peer to INIT. A rejected frame changes no state. A newer incarnation is adopted only from an accepted HELLO. Peer incarnation increases reset the adjacency. Stale incarnation, duplicate or out-of-order sequence, wrong area, wrong sender/receiver, malformed frames and failed HMAC are rejected. A logical dead interval returns the peer to DOWN.

**Limitations:** This reference implementation does not provide reliable retransmission, database synchronization verification, flooding, prefix-route processing, transport sessions, authorization of forwarded topology contents, or a durable anti-replay floor across process restarts. Its logical timers are driven by a test harness. A fresh process must obtain a trustworthy incarnation/sequence floor before accepting traffic. HMAC does not protect against a compromised authenticated peer. No packet should trigger forwarding or release reserved capacity without the separately defined PRP admission and retirement evidence.

Tests: `python -m unittest tests.test_prp_wire_v6 -v` (from a checkout configured to import `src`).
