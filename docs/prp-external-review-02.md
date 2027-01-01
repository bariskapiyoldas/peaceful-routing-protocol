# PRP -02 — External technical review packet

> This packet concerns revision 02 and capacity coordination. Consult the [current response](prp-architecture-response.md) for the architectural questions about revision 08.

**Status:** [draft-kapiyoldas-prp-02](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) was posted on 30 December 2026 as an individual Internet-Draft.

## Review objective

Request independent technical feedback on the problem statement, overlap with existing IETF mechanisms, safety invariants, failure semantics and appropriate Working Group scope. A scope-guidance request has been sent to the RTGWG chairs; no response or WG commitment is claimed here.

## Research question

Can a bounded coordination domain prevent transient oversubscription during simultaneous path transitions by reserving capacity for every path that might still forward, while permitting fast local repair using pre-authorized backups?

PRP also describes a **broader, exploratory** unified intra-domain/inter-domain routing architecture. These are different maturity levels: the capacity-transition reference models are more developed than the routing exchange specification. The draft does **not** define interoperable wire messages or a production routing protocol.

## Candidate safety properties

- **INV-CAP:** Exogenous load plus reservations for potentially forwarding paths must fit directed-link capacity, assuming correct rate envelopes and load data. Shared old/new edges of one flow are charged once.
- **INV-ARM:** A backup must not be armed without a valid reservation grant.
- **INV-OLD:** Old-path reservations cannot be released until trustworthy evidence proves quiescence; timeout alone is insufficient.
- **INV-EPOCH:** Stale generations/epochs cannot authorize forwarding or capacity release.
- **INV-FAIL:** Uncertain coordinator state or incomplete journal history must fail closed for new admissions.
- **INV-REPAIR:** Immediate local protection uses an eligible precomputed backup rather than a fresh global search.

## Implementation and evidence

- [Transition coordinator](../src/prp_safe_transition.py)
- [Unreliable control channel](../src/prp_control_channel.py) and [bounded retry](../src/prp_control_retry.py)
- [Checkpoint model](../src/prp_checkpoint.py) and [abstract write-ahead journal](../src/prp_wal.py)
- [Readiness matrix](../draft/protocol-readiness-matrix.md) and [routing architecture](prp-unified-routing-vision.md)
- [CI validation #193](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52835754216) — passed repository tests and RFCXML rendering/lint

These are bounded software models. They do **not** demonstrate authenticated independent forwarding observations, fsync/atomic persistence, complete journal truncation detection, distributed leader fencing, physical queue drain, or measured network convergence.

## Prior-art questions — not claims of novelty

Reviewers are asked to compare the proposal with established traffic-engineering reservation and path-computation mechanisms (including RSVP-TE, PCEP and stateful PCE), existing fast-reroute approaches, and prior work on make-before-break, shared capacity and coordinator recovery. The authors have **not** demonstrated that these mechanisms cannot already satisfy the proposed requirements. The routing-architecture layer also needs comparison with OSPF, IS-IS and BGP rather than a claim to replace them.

## Specific questions for reviewers

1. Is transient reservation of both potentially forwarding paths a distinct missing safety requirement, or already specified by existing mechanisms?
2. What independently verifiable evidence can establish old-path quiescence without conflating control-plane acknowledgment and physical forwarding state?
3. How should a crashed/restarted coordinator fence stale grants and preserve reservation authority when complete trailing journal records may be lost?
4. What failure/partition and concurrent-flow counterexamples would invalidate INV-CAP or INV-OLD under the stated assumptions?
5. Should bounded capacity coordination be a separate document from the proposed unified routing architecture? Which WG is the appropriate forum?
6. Which minimum wire semantics, security requirements and comparison experiments would make a subsequent revision useful?

## Reproduce

```sh
python3 -m unittest discover -s tests -t . -v
xml2rfc --text --no-network --out /tmp/prp-02.txt draft/draft-kapiyoldas-prp-02.xml
idnits --mode submission draft/draft-kapiyoldas-prp-02.xml
```

Please file a GitHub issue for each distinct concern, cite the relevant draft section or model path, and describe a counterexample or concrete standards overlap where possible. Review is welcome; no formal IETF endorsement is implied.
