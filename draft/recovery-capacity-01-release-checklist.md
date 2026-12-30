# Recovery Capacity revision 01 — author review

The [published individual draft](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) was at revision 00 on 30 December 2026. This package targets the next individual revision with intended status Informational. It does not define a new routing protocol or request IANA assignments.

## Candidate

- [Standalone RFCXML](draft-kapiyoldas-teas-recovery-capacity-01.xml) and [rendered text](draft-kapiyoldas-teas-recovery-capacity-01.txt)
- XML SHA-256 `126c96b47ed9334cb71c00ecd0506649ee442f1eae10562d7911d3dd9c27d59f`
- Author: Barış Kapıyoldaş, Independent
- Changes since revision 00 include a refined two-history decision boundary, sliding windows, burst allowances, a counter-based procedure, management telemetry limitations and reproducible packet observations.

## Verification

The local run covered 132 tests, seven draft checks, the delayed-command comparison and offline text and HTML rendering with xml2rfc 3.35.0. The local idnits lookup received HTTP 403. Check the [validation log for this commit](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/workflows/ci.yml) for the online submission-mode result. Recheck the source digest before relying on a prior result.

## Author decision

1. Review Sections 5 and 6, especially the counting boundary and the conditions for retaining a claim. The packet replay does not establish a safe timer for deployed routers.
2. Confirm the author information, contribution rights and exact XML. Use the [submission tool](https://datatracker.ietf.org/submit/) for the next revision of the same document. Leave the replacement field empty.
3. Verify the posted revision and compare the resulting rendering with the candidate. Update repository status only after the Datatracker record changes.

## Publication questions

[Issue 3](https://github.com/bariskapiyoldas/peaceful-routing-protocol/issues/3) had no independent reply at the review snapshot. The [review packet](external-review-packet-01.md) asks whether the guidance belongs in existing PCE work or merits separate publication. A successful draft submission does not resolve that question or imply IETF consensus.
