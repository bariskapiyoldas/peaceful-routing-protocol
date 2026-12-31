# PRP -04 Datatracker submission checklist

Candidate: [draft-kapiyoldas-prp-04.xml](draft-kapiyoldas-prp-04.xml)
Author: Barış Kapıyoldaş (Independent)
Intended status: Experimental

## Automated checks

[PRP -04 release workflow](../.github/workflows/prp-04-release.yml) runs RFCXML parsing, revision metadata and xref checks, xml2rfc text/HTML rendering, and idnits submission lint. Its Actions artifact is the candidate package. **A workflow being queued or created is not evidence that these checks passed.**

## Author review before submission

- [ ] Confirm the latest posted Datatracker revision. The publicly retrieved page on 31 December 2026 displayed **-02**, while repository notes claim **-03** was posted. Resolve this discrepancy using the signed-in Datatracker submission history before uploading. Do not skip a required sequential revision number.
- [ ] Confirm the submitted revision filename and XML `docName` / `seriesInfo` match the next revision accepted by Datatracker. If the latest posted revision is -02, reconcile -03 status before using -04.
- [ ] Confirm the title, author spelling and contact, intended Experimental category, copyright/IPR status, and document date.
- [ ] Inspect the generated TXT and HTML for section numbering, line wrapping, reference rendering, artwork and readability.
- [ ] Inspect idnits warnings and informational findings; resolve substantive issues.
- [ ] Review every normative MUST/SHOULD against the defined scope; distinguish bounded recovery records from the still-unspecified full routing exchanges.
- [ ] Review routing-protocol novelty and overlap with OSPF, IS-IS, BGP, PCEP and RSVP-TE; confirm security and IANA sections.
- [ ] Verify no claim implies independent interoperability or physical convergence measurements without evidence.
- [ ] Confirm that publication of this revision is authorized by the author.

## Submission

1. Download the XML source or the validated TXT from the successful GitHub Actions artifact.
2. Sign in at https://datatracker.ietf.org/submit/.
3. Submit as a **revision of draft-kapiyoldas-prp**, not a new document.
4. Inspect Datatracker validation output and the rendered draft; complete the author confirmation steps.
5. After posting, verify the new revision on https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/ and update this repository's release notes.

**Current release state:** Source candidate committed to GitHub. Datatracker submission and final author approval are pending. No publication is asserted by this checklist.
