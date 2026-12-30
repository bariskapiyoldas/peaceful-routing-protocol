# RFC publication track: technical review package

Review opened in [GitHub issue #3](https://github.com/bariskapiyoldas/peaceful-routing-protocol/issues/3). The [candidate text](draft-kapiyoldas-teas-recovery-capacity-01.txt) and [review packet](external-review-packet-01.md) are available on GitHub. The publication route remains open.

## Scope and distinctive contribution

Current individual Informational draft: [draft-kapiyoldas-teas-recovery-capacity-00](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/). It describes resource accounting after coordinator change; it defines no protocol messages or IANA allocations.

Adjacent work: [draft-zhao-pce-recovery-admission-00](https://datatracker.ietf.org/doc/draft-zhao-pce-recovery-admission/00/) specifies candidate stateful PCEP extensions for conditional recovery admission, including an uncertain admission state and synchronization. Our document must not claim those concepts are absent. Its narrower question is **when an earlier forwarding action's old-path contribution may safely be subtracted from the resource bound**, especially if a delayed command or downstream queued traffic can still contribute.

## Reviewer questions requiring explicit answers

1. Do RFC 8231, RFC 8281, RFC 3209, or current PCE drafts already supply an observation with the exact operation identity and bounded downstream residual traffic required for the accounting claim? Cite exact sections if yes.
2. Is the two-history counterexample sound: same selected path, different outstanding old-path load, hence different admissibility? Identify the forwarding and traffic assumptions that make it valid or invalid.
3. Does the bound B + O + N <= C double-count any shared-link traffic under make-before-break or RSVP-TE shared reservations? Which accounting units, windows, and peak-rate enforcement are necessary?
4. Does the generation-cut description assume stronger PCC persistence or authority enforcement than current PCEP guarantees? Mark it as an illustrative conservative procedure, not a normative PCEP requirement.
5. Are the lab claims reproducible from committed code and named commands? Distinguish modeled outcomes, user-space datagrams, and actual network hardware evidence.
6. Is this contribution useful as a standalone Informational RFC, or should it be a short implementation/operational considerations section of existing PCE work? Request a candid answer rather than assuming WG adoption.

## Publication decision gates

- Verify reference accuracy and the existing-work comparison, including Zhao/Zhang's admission-lifecycle and UNCERTAIN semantics.
- Ensure every implementation-experience number is traceable to a reproducible test, otherwise remove or qualify it.
- Validate RFCXML and idnits on the exact proposed revision, and review terminology and security limitations.
- Request review from relevant PCE and TEAS participants; preserve reviewer objections and revise before asking for sponsorship or adoption.
- If WG interest is absent, consider the Independent Submission Stream only if the topic is suitable and the Independent Submission Editor agrees to consider it. Informational status is not automatic publication.
- **Do not submit a new Datatracker revision, email external reviewers, or request ISE review without explicit user approval.**

## Verified overlap assessment (2026-12-29)

Review of the publicly available [draft-zhao-pce-recovery-admission-00](https://datatracker.ietf.org/doc/html/draft-zhao-pce-recovery-admission-00) shows that it **already** describes per-resource residual capacity U[r], pending and applied holds H[r], incremental demand D[o,r], and explicit retention of ACTIVE/UNCERTAIN claims until confirmed absent or reconciled into baseline resource state (Sections 4.1 and 4.3). It also addresses epoch changes, retained LSP state, and reconciliation after PCEP session failure (Sections 5.2, 5.4, and 6.1). Therefore, our draft must **not** present conservative claim retention, epoch tagging, or restart reconciliation as absent from that proposal.

A possible narrower difference remains the *evidence threshold* for subtracting old-path contributions when the installed selected path no longer uses a resource but in-flight or queued packets might still reach it. Zhao/Zhang explicitly distinguishes installed LSP state from measured traffic and service performance. **This is a review hypothesis, not a verified protocol gap**; reviewers should check whether its existing accounting rules already cover the relevant case, or whether the concern belongs in its Security/Operational Considerations.

Recommended editorial change for a future -01 revision: state the overlap explicitly; make the two-history counterexample and assumptions the central contribution; avoid describing a new protocol extension or suggesting that an installed-path report proves drain. The current -00 draft remains unchanged until review and source verification are complete.

**Evidence needed before asserting novelty:** an exact section-by-section mapping of RFC 8231/8281 and Zhao/Zhang to (a) old-path queued traffic, (b) pending installation, (c) operation-bound evidence, and (d) source and lifetime of residual-load bounds. A reviewer finding an existing solution should be recorded as a successful correction, not dismissed.
