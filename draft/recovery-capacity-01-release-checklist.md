# Candidate -01: change record and release gate

**Local source only.** This is not yet a Datatracker submission, IETF consensus, or an RFC.

- `draft-kapiyoldas-teas-recovery-capacity-01.xml` is a proposed successor to the already published `-00` Internet-Draft.
- The abstract now centers on the old-path evidence threshold and explicitly distinguishes selected-path state from downstream drain.
- Existing-work discussion recognizes overlap with the Zhao/Zhang PCEP recovery-admission proposal, including retained uncertain claims and epoch reconciliation.
- The document remains **Informational** with no new wire format or IANA requests.

## Pre-submission release gates

1. Verify all reference metadata and current I-D versions against Datatracker.
2. Run `xml2rfc` v3 rendering and `idnits` on the exact -01 file; basic XML parsing is not enough.
3. Confirm all implementation-experience numbers from a reproducible command or qualify/remove unsupported claims.
4. Obtain independent technical review of overlap, traffic bounds, and operational usefulness.
5. Confirm author approves the precise -01 content before any Datatracker upload.

No outreach or upload has been performed by creating this file.
