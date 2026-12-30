# Authenticated local fast-failure notification

This milestone connects a **real localhost UDP control datagram** to the
existing pre-reserved PRP FastProtection engine. Unlike the packet-only
experiment, a receiver validates a network message and uses it to select
the prearmed backup route.

## Research wire envelope

`src/prp_failure_wire.py` implements a bounded datagram:
2-byte network-order payload length, canonical UTF-8 JSON payload and
32-byte HMAC-SHA256. Payload fields are sender ID, epoch, sequence and
failed directed edge. Each receiver enforces a configured sender-key
allowlist, approved link set and per-sender epoch/sequence high-water mark.
A replay, stale epoch, invalid MAC, unknown sender or unapproved edge
is rejected before any protection trigger.

Run:

```sh
python3 -m benchmarks.prp_authenticated_failover
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

## Security limitations and future requirements

- Keys are pre-shared in memory. The demo key is public test material and
  **must never be used in a deployed network**.
- Replay state is memory-only. Restart without persisted high-water marks,
  trusted fresh epochs or key rotation **can permit replay**. This must be
  fixed before untrusted networks or production deployment.
- No sender authorization beyond static allowlists, no key negotiation,
  message confidentiality, acknowledgements, rate limiting or DoS controls.
- Authentication proves possession of a key, not that a link is actually
  failed. Trusted failure evidence remains a separate requirement.
- The receiver is a local thread, not a standalone router daemon. The
  result is a logical path decision, **not** kernel FIB installation or
  measured end-to-end packet recovery.
- A single authenticated message can be lost over UDP; retransmission,
  deduplication and idempotent state transitions remain future work.

The next stage should combine independent-process control and packet planes,
persist replay protection and capacity grants across restart, and use Linux
network namespaces and packet capture for actual forwarding measurements.
