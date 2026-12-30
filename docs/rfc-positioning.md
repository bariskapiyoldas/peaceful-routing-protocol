# RFC positioning and review questions — recovery-capacity draft

Status: working analysis for technical review; **not** a standards claim, WG consensus, or proof of novelty. The current source is `draft/draft-kapiyoldas-teas-recovery-capacity-01.xml`.

## Narrow contribution

The draft asks an operational evidence question: **after a coordinator change, what justifies reducing a resource's outstanding old-path traffic bound when the selected forwarding path has already changed?** A selected-path report alone does not distinguish an empty old queue from a queue still capable of supplying load, nor does it exclude an accepted command awaiting installation.

The proposed contribution is *not* a new routing protocol, a PCEP extension, a coordinator election method, or a new reservation protocol. It is a conservative, interval-specific accounting test and a set of falsifiable implementation test cases.

## Relationship to existing mechanisms

| Work | Established scope described in current draft | What this draft must avoid claiming | Specific review question |
| --- | --- | --- | --- |
| RFC 3209 (RSVP-TE) | Make-before-break rerouting and sharing on links common to the same tunnel's old and new paths. | That resource overlap or make-before-break accounting is new. | Does any existing reservation accounting already supply the needed old-path residual bound in the intended deployments? |
| RFC 8231 (stateful PCEP) | LSP delegation, withdrawal and LSP-state reporting. | That PCEP permits an old delegate to continue updating after authority withdrawal. | Which existing state reports distinguish installed state, pending work and traffic already admitted downstream? |
| RFC 8232 (PCEP synchronization) | Optimizations for synchronizing LSP state. | That a controller restart necessarily loses all state or that synchronization is absent. | Which synchronized fields, if any, justify release of old-path capacity rather than merely identifying the selected LSP? |
| draft-zhao-pce-recovery-admission-00 (referenced in -01) | Conditional admission, uncertain claims, epochs and reconciliation are already discussed. | That retaining uncertain claims, epoch fencing, or recovery admission are unique to PRP. | Is the old-path *evidence sufficiency* problem already addressed? If yes, should the present text be contributed to that work instead of published separately? |
| SWAN (2013) | Spare headroom accommodates uncertain ordering of updates. | That safe update ordering under capacity constraints is novel. | When is independently established residual-load evidence useful compared with simply retaining headroom for every possible ordering? |

This matrix summarizes the **existing draft's descriptions**, not an independently completed clause-by-clause standards survey. A full prior-art assessment must verify current revisions and relevant additional RFCs before any uniqueness claim.

## Falsifiable claim and counterexample

Let `B` be continuing/background load, `O` the defensible upper bound on outstanding old-path load, `N` the incremental new load, and `C` the resource capacity, all on the same resource and interval. The conservative sufficient admission condition is:

`B + O + N <= C`

For the draft's example, `B=57`, `N=20`, `C=100`. An unverified old contribution `O=38` yields 115 and must block. An independently justified bound `O<=23` permits admission; `O=24` does not. The claim is **conditional** on sound bounds, closed contributor membership and serialized competing reservations. It does not guarantee physical packet delivery, zero loss, or protection against malicious devices.

The strongest negative control is a pair of executions with the **same selected-path report** but different remaining old-path load. Any implementation that releases the old claim solely because the selected path changed should fail the unsafe execution.

## Evidence needed before requesting publication

1. Verify the prior-art comparison against actual standards text and the latest related Internet-Draft revisions; explicitly record overlap and non-overlap.
2. Demonstrate the two-history counterexample with reproducible inputs and independent checks of the stated accounting assumptions.
3. Record process-level coordinator handover, delayed command, missing-ingress and competing-admission traces, distinguishing model proofs from laboratory observations.
4. Specify precisely what counts as drain evidence, including observation interval, provenance, old operation identity, outstanding hardware actions and failure conditions.
5. Identify at least one real deployment context where existing telemetry can provide a defensible residual bound; otherwise clearly present the procedure as a research question.
6. Request focused TEAS/PCE technical review: **Is this evidence-sufficiency question already covered, and is standalone Informational guidance useful?** Be prepared to merge the material into existing work if reviewers prefer.

## Publication discipline

- A passing CI run establishes only that the checked source, tests and rendering succeeded.
- An individual Internet-Draft is not an RFC, a WG adoption, or IETF endorsement.
- Keep the draft Informational and avoid normative interoperability claims until a genuine wire protocol is specified and reviewed.
- Do not submit a new Datatracker revision without author approval.

## Source-checked overlap assessment (30 December 2026)

Sources inspected:

- [RFC 8231, Section 5.6 (State Synchronization) and Section 5.7 (LSP Delegation)](https://www.rfc-editor.org/rfc/rfc8231.html): state synchronization supplies a checkpoint-in-time replica of PCC LSP state; delegation governs the PCE's temporary authority to update LSP attributes. **Neither should be described as absent or broken.** The RFC's stated synchronization purpose does not itself constitute a measurement of packets already admitted to downstream queues.
- [draft-zhao-pce-recovery-admission-00, Sections 3.2.2, 4, 6.3 and 6.6](https://datatracker.ietf.org/doc/html/draft-zhao-pce-recovery-admission-00): explicitly covers uncertain claims, recovery epochs, admission IDs, serializing competing resource holds, restart reconciliation, and the distinction between an installed LSP and guaranteed data-plane traffic behavior. It also requires a claim not be freed solely because a session or timer expires. **These topics are overlapping prior work, not novel PRP contributions.**

**Provisional differentiation, subject to PCE/TEAS review:** a *resource- and interval-specific evidentiary criterion* for reducing the bound on **traffic already admitted to an old path**, with a two-history indistinguishability test and explicit treatment of pending future injections. The cited recovery-admission draft already requires confirming absence of resource occupation or reconciling it into the baseline. The remaining question is whether specifying sufficient observations for that confirmation provides useful independent guidance. This is an **open question**, not a verified novelty finding.

**Decision gate:** if reviewers identify an existing specification that already provides adequate residual-traffic evidence requirements, avoid a standalone novelty claim; propose an implementation-experience contribution or integration into existing PCE recovery-admission work instead.
