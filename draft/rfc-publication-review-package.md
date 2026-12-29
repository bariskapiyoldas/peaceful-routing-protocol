# RFC publication track: technical review package

Status: internal review material; **not** an IETF submission or endorsement. Primary goal: publish a technically defensible RFC with Barış Kapıyoldaş as author. This package is for soliciting technical critique before deciding on an IETF-stream or Independent Submission path.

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

## Draft outreach message (not sent)

Subject: Request for technical review: coordinator handover and old-path capacity claims

Hello PCE/TEAS colleagues,

I would appreciate technical feedback on my individual Informational Internet-Draft, *Reusing Link Capacity after a Change of Traffic Engineering Coordinator*:
https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/

The narrow question is when a successor coordinator can safely reduce an old-path resource claim after a forwarding change, particularly when pending commands or downstream traffic may still consume capacity. The draft proposes no PCEP extension and aims to complement, rather than duplicate, existing stateful PCEP and recovery-admission work.

I would particularly value pointers to existing protocol mechanisms or text that already establish the necessary evidence, as well as criticism of the two-history test and its assumptions. I am also interested in whether this material is useful as a standalone operational document or belongs in existing work.

Thank you for your time.
