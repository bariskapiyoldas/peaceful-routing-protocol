# Candidate -01: change record and release gate

**Local source only.** This is not yet a Datatracker submission, IETF consensus, or an RFC.

- `draft-kapiyoldas-teas-recovery-capacity-01.xml` is a proposed successor to the already published `-00` Internet-Draft.
- The abstract now centers on the old-path evidence threshold and explicitly distinguishes selected-path state from downstream drain.
- Existing-work discussion recognizes overlap with the Zhao/Zhang PCEP recovery-admission proposal, including retained uncertain claims and epoch reconciliation.
- The document remains **Informational** with no new wire format or IANA requests.

## External-review preparation update (30 December 2026)

An adversarial, section-oriented [external review packet](external-review-packet-01.md) now accompanies the candidate. The live Datatracker pages checked on 30 December still list the published predecessor as `-00` and Zhao/Zhang's conditional recovery-admission draft as `-00`. Neither is an adopted RFC. This confirms the comparison target for this review snapshot, **not** the correctness of every bibliography field.

**Next gate:** capture an exact-commit `xml2rfc` / `idnits` result and full test run, then obtain independent review. Do not infer completion from a historical workflow result. Outreach and submission still require explicit author approval.

## Exact-commit CI verification (30 December 2026)

For commit `5221b4b`, [PRP validation run #73](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52780766314) completed successfully: RFCXML text rendering, unit tests, draft examples, epoch verification and research recomputation passed. [Python regression run #35](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52780766268) passed on Ubuntu; macOS was still queued at the time of inspection. These are the actual observed states, not a claim about later commits.

Commit `4065f58` adds a submission-mode `idnits` CI step and archives its output. **Its result has not yet been verified.** If it fails, inspect the diagnostics and fix the source or tooling before marking the gate complete.

## Verified submission-format check (30 December 2026)

At commit `7720bbd`, [PRP validation #76](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52781258632) completed successfully. The job rendered the candidate RFCXML, ran unit and example checks, recomputed research results, and executed `idnits 3.4.0 --mode submission` against the exact `-01.xml`. Its log states **"PASS No nit found for this document."** This verifies the formatting gate for that exact commit; it does **not** constitute independent technical review or acceptance by Datatracker. The [idnits artifact](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52781258632) is archived with the run. Ubuntu regression #38 succeeded; the macOS runner was queued when checked.

The next blocking gate is independent technical feedback on overlap and the resource-specific residual-load evidence assumption. The author must approve external outreach and submission separately.

## Pre-submission release gates

1. Verify all reference metadata and current I-D versions against Datatracker.
2. Run `xml2rfc` v3 rendering and `idnits` on the exact -01 file; basic XML parsing is not enough.
3. Confirm all implementation-experience numbers from a reproducible command or qualify/remove unsupported claims.
4. Obtain independent technical review of overlap, traffic bounds, and operational usefulness.
5. Confirm author approves the precise -01 content before any Datatracker upload.

No outreach or upload has been performed by creating this file.

## Evidence provenance audit

- The capacity arithmetic in the draft's admission table is checked against both `-00` and `-01` by `python draft/check_examples.py`.
- The twelve packet trials and three injected negative controls are checked against committed `results/v08-packets.json` by the same script. This validates **archived record consistency**, not independent re-execution of packet trials.
- The 70/110 Gbit/s delayed-command comparison is a constructed model counterexample; it is **not** a measured router throughput result.
- The current `xml2rfc` CI step verifies successful text rendering, **not** idnits acceptance, IETF technical consensus, or independent experimental reproducibility.
- Before external circulation, a reviewer should verify the 70/110 Gbit/s claim against the executable model and the provenance of the twelve recorded packet trials. Claims unsupported by retained evidence should be removed or explicitly labeled illustrative.

## Outstanding external gates

Independent technical review and author-approved Datatracker submission remain outstanding. Neither can be represented as completed by repository CI alone.

## Reviewable rendering artifact

GitHub Actions now renders the candidate using `xml2rfc --text --no-network` and archives `recovery-capacity-01-rendered` for 30 days. Inspect the artifact from the latest successful CI run, including the title page, author, pagination, references, and table layout. Successful rendering does not imply successful idnits or technical acceptance.

## External action boundary

The reviewer outreach draft in `rfc-publication-review-package.md` has **not** been sent. The author must explicitly approve outreach and any Datatracker upload. Until then, all actions are limited to GitHub source and CI.
