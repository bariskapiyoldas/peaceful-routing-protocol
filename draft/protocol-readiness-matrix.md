# PRP protocol standardization readiness matrix

Status: working notes. Updated 2026-12-31. PRP revision -03 was posted on the IETF Datatracker as an Individual Submission on 2026-12-31. GitHub Actions PRP validation run #214 passed after merging PR #6. Posting does not imply IETF consensus, Standards Track readiness, or interoperability.

| Area | Existing repository evidence | Missing for interoperable Standards Track protocol | Gate |
|---|---|---|---|
| Path selection | [Initial PRP profile](draft-kapiyoldas-prp-00.txt), [offline tests](../tests/test_prp_selection.py) | Production transport, installation and forwarding integration | Open |
| Round comparison | [Profile 1 records](../src/prp_round.py), [worked vector and disagreement tests](../tests/test_prp_round.py) | Trusted inventory distribution and independent implementation | Open |
| Problem and motivation | Posted individual Informational I-D; PRP model | Clear applicability boundary and comparison to stateful PCEP | Open |
| Checkpoint and vote | [History reset](../src/prp_round.py), [restart and disagreement tests](../tests/test_prp_exchange.py) | Checkpoint authority, storage loss, membership change, partition recovery | Open |
| Epoch fencing | `src/commit.py`; model tests H01/H06/H07 | Persistent operation identifiers, competing coordinator authorization | Open |
| Ingress persistence | `src/transport.py` file-backed state; subprocess exit tests; PR #6 ingress restart and lost retirement receipt test coverage | Atomic write failure injection, durable coordinator journal, hardware reconciliation | Open |
| Duplicate handling | Existing COMMIT retransmission tests | Payload fingerprint and idempotence across distinct operations/reused identifiers | Open |
| Drain evidence | Trusted `LAB_DRAIN` / `RX_DRAIN` test hooks | Independently verifiable, operation-bound evidence; negative controls H08 | Open |
| Split brain | Epoch-ordering model | H10 coordinator partition and external leader/fencing mechanism | Open |
| Wire encoding | [Profile 1 UDP framing](../src/prp_exchange.py), bounded loopback tests | Negotiation, scalable transport, error recovery, extensions | Open |
| Transport security | Pairwise HMAC-SHA256 in profile 1 | Identity, authorization, replay protection, key rotation, confidentiality, DoS bounds | Open |
| Interoperability | Single Python research codebase | Independent implementation and interop testing | Open |
| IETF process | PRP -03 RFCXML present in repository; CI run #214 successful | Independent xml2rfc/idnits validation, Datatracker submission by author, architectural review and Standards Track consensus path | Open |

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

## Revision -03 release gate (2026-12-31)

- [x] Merge PR #6 (restart and lost retirement receipt regression coverage), squash commit `67d7f4657aab91334e21c2ecae2fd989114f99a0`.
- [x] Confirm PRP validation run #214 completed successfully on the merge commit.
- [x] Confirm `draft/draft-kapiyoldas-prp-03.xml` includes changes since -02, Security Considerations, IANA Considerations, and known gaps.
- [x] Datatracker accepted the rendered -03 submission and completed submission validation checks (22 pages, posted 2026-12-31). Independent local `xml2rfc` execution was not recorded.
- [x] Datatracker submission checks: idnits 2.17.1 reported 0 errors, 0 flaws, 1 warning (non-ASCII author name); idnits3 3.3.0 reported 0 errors, 0 warnings, 2 informational comments.
- [x] Revision -03 accepted and marked **Posted** as an Individual Submission on 2026-12-31; author performed the upload. Document: https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/ .

These are publication hygiene gates for an experimental individual Internet-Draft, not a claim of deployable routing interoperability. The unclosed security, authority, split-brain, and independent implementation gates above remain research priorities.
