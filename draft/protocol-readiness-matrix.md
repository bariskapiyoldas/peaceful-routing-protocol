# PRP standardization readiness

Updated 2026-12-31. [PRP -07](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) is the latest published individual Internet-Draft; -08 is a working copy. The optional capacity-00 companion remains a working copy.

| Area | State | Still missing |
|---|---|---|
| Specification | Packet formats, procedures, metrics, test vectors | A reader other than the author implementing from the text |
| Origin authentication | Ed25519 per LSP, prefix authorization | Directory distribution, rate limits, path validation between domains |
| Replay and keys | Session echo, durable boot number, link key change, segment receive window | Review by a security reviewer |
| Transport of large messages | Segmentation, reordering window (simulated to 5 ms of jitter), limit of 8 incomplete messages per interface | Congestion control; fairness (the segment queue is first in, first out, with no priority among messages); measurement on real reordering links |
| Scale | Computation to 500 routers, protocol runs to 100 | Areas, summarization, large inter-domain tables, receiver flow control |
| Initial synchronization | Per-interface acknowledgment window, default 8 origins | Segment pacing and physical link measurements |
| IPv6 | None | Addressing and dual stack |
| Load-aware routing | Optional, damped | Stable design for indivisible flows |
| Convergence | Loop-free alternates, 50 real and 100 simulated routers | Micro-loop prevention |
| Interoperability | One Python implementation | Independent implementation |
| IETF process | PRP -07 published as an individual Internet-Draft, no RFC stream assigned | External review and selection of a publication path |
| Name | PRP kept by the author | Abbreviation also used by IEC 62439-3 |

Segment pacing and an optional RFC 8333 local delay are implemented. Still missing: congestion control and complete microloop prevention.
