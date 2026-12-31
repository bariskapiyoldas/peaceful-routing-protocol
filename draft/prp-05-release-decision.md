# PRP -05 release decision record

## Candidate

- Internet-Draft: `draft-kapiyoldas-prp-05`
- Source: [RFCXML](draft-kapiyoldas-prp-05.xml)
- Intended status: Experimental
- Author: Barış Kapıyoldaş, Independent
- Release workflow: [PRP -05 Internet-Draft release checks](../.github/workflows/prp-05-release.yml)

## Validated evidence

- [PRP -05 release workflow run 52955943587](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52955943587): success for the initial -05 source.
- [PRP general validation run 52956413425](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52956413425): success after correcting the F02 test ordering.
- Subsequent RFCXML editorial changes require a new successful release workflow run; previous success does not automatically validate later commits.

## Protocol scope

The draft defines PRP as a routing protocol and specifies bounded adjacency and topology exchange semantics, multi-metric path eligibility and selection, and capacity-safe transitions. Its named exchange operations are logical messages; the full octet encoding, transport, authentication negotiation, inter-domain exchange, and interoperable implementation remain incomplete. The existing HELLO/link-state and REPORT/VOTE code paths are separate reference models.

## Publication gates

- [ ] Confirm a successful PRP -05 release run against the **latest** RFCXML commit.
- [ ] Inspect the generated TXT and HTML artifact and all idnits diagnostics.
- [ ] Verify the latest published revision of `draft-kapiyoldas-prp` in the signed-in Datatracker account. Repository history claims -03 was posted, but a prior public page lookup displayed -02; do not assume -05 is the accepted next revision.
- [ ] Resolve any revision-number gap before submission. Renumber source and rerun checks if required by Datatracker.
- [ ] Confirm author identity, date, intended status, and IPR declaration.
- [ ] Obtain author's final approval and submit via https://datatracker.ietf.org/submit/ as a revision of the existing document.
- [ ] Verify the published revision and update README publication metadata.

No Datatracker submission has been performed by this repository update.
