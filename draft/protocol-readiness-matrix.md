# PRP protocol standardization readiness matrix

Status: working notes, not submitted. Updated 2026-12-30.

| Area | Existing repository evidence | Missing for interoperable Standards Track protocol | Gate |
|---|---|---|---|
| Path selection | [Initial PRP profile](draft-kapiyoldas-prp-00.txt), [offline tests](../tests/test_prp_selection.py) | Production transport, installation and forwarding integration | Open |
| Round comparison | [Profile 1 records](../src/prp_round.py), [worked vector and disagreement tests](../tests/test_prp_round.py) | Trusted inventory distribution and independent implementation | Open |
| Problem and motivation | Posted individual Informational I-D; PRP model | Clear applicability boundary and comparison to stateful PCEP | Open |
| Checkpoint and vote | [History reset](../src/prp_round.py), [restart and disagreement tests](../tests/test_prp_exchange.py) | Checkpoint authority, storage loss, membership change, partition recovery | Open |
| Epoch fencing | `src/commit.py`; model tests H01/H06/H07 | Persistent operation identifiers, competing coordinator authorization | Open |
| Ingress persistence | `src/transport.py` file-backed state; subprocess exit tests | Atomic write failure injection, durable coordinator journal, hardware reconciliation | Open |
| Duplicate handling | Existing COMMIT retransmission tests | Payload fingerprint and idempotence across distinct operations/reused identifiers | Open |
| Drain evidence | Trusted `LAB_DRAIN` / `RX_DRAIN` test hooks | Independently verifiable, operation-bound evidence; negative controls H08 | Open |
| Split brain | Epoch-ordering model | H10 coordinator partition and external leader/fencing mechanism | Open |
| Wire encoding | [Profile 1 UDP framing](../src/prp_exchange.py), bounded loopback tests | Negotiation, scalable transport, error recovery, extensions | Open |
| Transport security | Pairwise HMAC-SHA256 in profile 1 | Identity, authorization, replay protection, key rotation, confidentiality, DoS bounds | Open |
| Interoperability | Single Python research codebase | Independent implementation and interop testing | Open |
| IETF process | Related individual Informational I-D posted | Architectural review, Standards Track consensus path, complete validated RFCXML | Open |

## Protocol versus existing IETF mechanisms

- RFC 8231 already defines stateful PCEP concepts; the draft must show which additional safety state is needed, and why existing state reports/delegation do not suffice.
- RFC 8281 describes PCE-initiated LSP setup; the draft must distinguish a path-installation command from confirmed old-path resource release.
- RFC 3209 defines RSVP-TE signaling; the draft must not equate a signaling response with independently verified drain completion.
- No new PCEP object, TLV, error code, port, or IANA value is proposed until that analysis is complete.

See [the focused PCEP comparison](pcep-gap-analysis.md) for the architectural decision gate.

## Transition signaling decision

Prefer a focused **PCEP extension feasibility analysis** before choosing a new standalone protocol. If existing mechanisms fully address the issue, narrow the document to operational requirements or clarification rather than inventing duplicate protocol semantics.

## Validation statement

A successful GitHub Actions run means the checked-in tests passed on that run. It does not establish correctness under hardware failure, asynchronous multi-node crashes, arbitrary partitions, or interoperability.
