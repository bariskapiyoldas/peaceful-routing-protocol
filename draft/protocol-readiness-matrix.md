# PRP experimental evaluation and publication readiness

See the [publication record](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) and [review notes](../docs/prp-rfc-review.md). The optional capacity-00 companion remains a working copy.

| Area | State | Still missing |
|---|---|---|
| Architectural need | [Review](../docs/prp-architecture-response.md) and [successful transfer of a two-path policy](../docs/prp-policy-transfer.md) | No demonstrated need to replace an existing IGP or BGP. Run the [matched trials](../docs/prp-comparison-plan.md). |
| Specification | [Revision 09](draft-kapiyoldas-prp-09.xml) retains the revision 08 procedures and vectors | A reader other than the author implementing from the text |
| Origin authentication | Ed25519 per LSP, prefix authorization | Directory distribution and path validation between domains |
| Replay and keys | Session echo, durable boot number, link key change, segment receive window | Review by a security reviewer |
| Transport of large messages | Segmentation, reordering window (simulated to 5 ms of jitter), limit of 8 incomplete messages per interface | Congestion control; fairness (the segment queue is first in, first out, with no priority among messages); measurement on real reordering links |
| Scale | Computation to 500 routers, [protocol simulation on 153 and 197 nodes](../docs/prp-post09.md) | Areas, summarization, large inter-domain tables, receiver flow control |
| Initial synchronization | Per-interface acknowledgment window, default 8 origins | Receiver feedback and physical link measurements |
| IPv6 | None | Addressing and dual stack |
| Load-aware routing | Optional, damped | Stable design for indivisible flows |
| Convergence | [All-class observer](../docs/prp-class-repair.md) found transient exposure missed by the balanced class | All-branch packet measurements, single-table comparison and a general prevention argument |
| Interoperability | Python daemon, Go examples and a [JavaScript border test peer](../docs/prp-post09.md) | Independently developed peer implementation |
| Publication | Revision 09 posted and archive verified. Independent Stream request on hold | Comparative evidence, independent replication and a new publication decision |
| Name | PRP kept by the author | Abbreviation also used by IEC 62439-3 |

Segment pacing and an optional RFC 8333 local delay are implemented. Still missing: congestion control and complete microloop prevention.
