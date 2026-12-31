# PRP standardization readiness

Updated 2026-12-31. Datatracker shows -05; -06 and capacity-00 are not submitted.

| Area | State | Still missing |
|---|---|---|
| Specification | Packet formats, procedures, metrics, test vectors | A reader other than the author implementing from the text |
| Origin authentication | Ed25519 per LSP, prefix authorization | Directory distribution, rate limits, path validation between domains |
| Replay and keys | Session echo, durable boot number, link key change | Review by a security reviewer |
| Scale | Route computation timed to 500 routers | Areas, summarization, large inter-domain tables, message size |
| IPv6 | None | Addressing and dual stack |
| Convergence | Loop-free alternates | Micro-loop prevention |
| Interoperability | One Python implementation | Independent implementation |
| IETF process | Individual drafts | Submission, outside review, choice of venue or Independent Stream |
| Name | PRP kept by the author | Abbreviation also used by IEC 62439-3 |
