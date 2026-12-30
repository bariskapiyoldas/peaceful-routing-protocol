# Candidate -01: change record and release gate

Public review is open in [GitHub issue #3](https://github.com/bariskapiyoldas/peaceful-routing-protocol/issues/3). The candidate is hosted on GitHub. The submitted revision remains -00.

- `draft-kapiyoldas-teas-recovery-capacity-01.xml` is a proposed successor to the already published `-00` Internet-Draft.
- The abstract now centers on the old-path evidence threshold and explicitly distinguishes selected-path state from downstream drain.
- Existing-work discussion recognizes overlap with the Zhao/Zhang PCEP recovery-admission proposal, including retained uncertain claims and epoch reconciliation.
- The document remains **Informational** with no new wire format or IANA requests.

## Checks on 30 December 2026

- The published [Recovery Capacity](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) and [Zhao and Zhang](https://datatracker.ietf.org/doc/draft-zhao-pce-recovery-admission/) drafts were both at -00. Both editors of the latter are identified in the candidate bibliography.
- At `90b1292`, both GitHub workflows succeeded. Local reproduction covered 122 tests, three document checks and the delayed-command example. The 70 and 110 Gbit/s results are constructed model outcomes. The twelve archived packet trials include three negative controls. Checking the records does not repeat the trials.
- The candidate date and reference metadata changed after that run. The revised XML rendered locally with xml2rfc 3.35.0 in text and HTML. Local idnits 3.4.0 could not complete its Datatracker lookup. Verify the current revision and submission type before upload.
- [Validation run 76](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52781258632) records a historical lint result for `7720bbd`. Use the [current workflow results](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions) for subsequent changes.

## Open items

1. Record independent technical feedback on the [two histories and the evidence threshold](external-review-packet-01.md). Decide whether to retain a standalone document or contribute operational text to the existing PCE work.
2. Recheck reference versions, date, author details, contribution rights and submission checks on the final XML.
3. Obtain author approval for that revision before posting to Datatracker. No approval for posting is implied by the GitHub review request.
