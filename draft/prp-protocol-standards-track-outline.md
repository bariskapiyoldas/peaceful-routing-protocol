# Peaceful Routing Protocol (PRP): Standards-Track protocol specification work item

**Status:** design work in progress; **not submitted to IETF**; **not an RFC**. This is a proposed separate protocol specification, not a revision of the posted Informational individual draft `draft-kapiyoldas-teas-recovery-capacity-00`.

The [PRP working draft](draft-kapiyoldas-prp-00.txt) specifies path selection and a bounded REPORT/VOTE exchange. This outline covers the proposed transition layer. The earlier coordinated-transition XML is a requirements sketch.

## 1. Scope and applicability

The transition layer aims to coordinate changes in traffic-engineered forwarding paths without reusing link capacity that may still be occupied by outstanding installations or traffic on the old path. The initial profile assumes known topology and authorized paths. Its relationship to existing PCEP and RSVP-TE mechanisms requires explicit review before protocol standardization.

## 2. Protocol roles

* **Ingress:** authority for the flows it originates; persists accepted generation and unresolved transition claims.
* **Coordinator:** proposes an epoch and a series of path transitions; must reconcile all relevant ingress reports before dependent admissions.
* **Observer/assurance source:** supplies evidence of installation and old-path release. Evidence semantics and trust boundaries remain to be specified.

## 3. Candidate message taxonomy (NOT a wire format)

| Message | Direction | Purpose |
| --- | --- | --- |
| PREPARE | Coordinator to ingress | Request fencing of older epochs and report of current state. |
| PROMISE | Ingress to coordinator | Return highest accepted epoch, active path and outstanding claims. |
| COMMIT | Coordinator to ingress | Request an identified transition within an epoch. |
| ACK_PENDING | Ingress to coordinator | Report accepted operation without asserting old capacity release. |
| DRAIN_EVIDENCE | Evidence source to ingress | Report proof bound to the specific operation and old path. |
| DONE | Ingress to coordinator | Report completed transition only after evidence validation. |
| ABORT/RECONCILE | Both | Candidate recovery procedures; semantics unresolved. |

Existing laboratory message names do not constitute an interoperable on-the-wire specification. In particular, the lab's `LAB_DRAIN` and `RX_DRAIN` are trusted test oracles, **not** standardized evidence formats.

## 4. Safety requirements to specify normatively

1. An ingress MUST NOT apply a command for an epoch older than its durably accepted epoch.
2. A coordinator MUST NOT treat missing ingress reports as proof of zero outstanding load.
3. Old-path capacity MUST NOT be released merely because a new path is installed or receiving packets.
4. A drain assertion MUST be tied to a unique operation identifier, epoch, flow and old-path instance; stale evidence MUST NOT complete a different operation.
5. A duplicate command MUST NOT cause a second forwarding transition or erase an outstanding claim.
6. When ownership or evidence is ambiguous, admission MUST fail closed until reconciliation or a separately justified conservative capacity bound is established.

These are **candidate normative requirements**, not claims of implemented behavior in the present repository.

## 5. Open protocol design decisions

* **Transport:** whether to reuse PCEP extensions or define a separate session; no port, framing, version or IANA code point is selected.
* **Encoding:** canonical field types, sizes, operation IDs, path identities, error handling, extensibility and version negotiation.
* **Security:** authenticated peers, authorization by role, replay resistance, key rollover, transport confidentiality, denial-of-service bounds and downgrade behavior.
* **Durability:** crash-consistent operation journal, write ordering, idempotency across restart, replay and hardware-install reconciliation.
* **Handover:** coordinator election or external leader authority, split-brain fencing, partitions, and liveness.
* **Evidence:** verifiable old-path drain guarantees, hardware support, stale/partial observations and timeouts.
* **Interoperability:** mapping to existing PCEP state reports and delegation, including compatibility and failure modes.
* **Manageability:** YANG/telemetry, counters, diagnostics, and operational security.

## 6. Required before IETF Standards Track submission

- [ ] Determine whether this belongs as a PCEP extension rather than a new routing protocol; solicit PCE/TEAS review.
- [ ] Define complete interoperable wire encoding, session lifecycle, errors and security mechanisms.
- [ ] Define and implement crash-consistent coordinator and ingress state machines.
- [ ] Execute H01–H10, including negative controls, process crash/restart, split-brain and stale evidence.
- [ ] Produce two independent implementations or a credible interoperability plan.
- [x] Write initial selection RFCXML Internet-Draft with Security Considerations, IANA Considerations, Manageability, examples and references.
- [ ] Request author approval before any Datatracker submission.

## 7. Relationship to existing publication

The posted [individual Informational draft](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) describes the capacity-accounting problem. This separate work item may eventually define protocol mechanisms, subject to architectural review. Neither IETF consensus nor RFC publication is implied.
