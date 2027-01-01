# Peer-review submission gate — 30 December 2026

> Historical record of 30 December 2026, kept unchanged below. A different, later letter was submitted to *IEEE Networking Letters*; see the [article repository](https://github.com/bariskapiyoldas/evidence-aware-admission).

## Target venues and deadlines (verify again before submission)

- IFIP Networking 2027: abstract registration 15 Jan; full paper 22 Jan 2027; 9 pages including references/appendices; IEEE format; double-blind; EDAS; in-person author presentation expected. https://networking.ifip.org/2027/index.php/author-info/call-for-papers
- IEEE LCN 2027: paper registration 25 Apr; full submission 2 May 2027; full paper 8 pages plus references/appendices; short paper 6 pages plus references/appendices; remote presentation option for additional fee. https://ieeelcn.org/Author_CfP.html

## Mandatory blockers before a genuine peer-reviewed submission

- [ ] Confirm novelty with a structured search of peer-reviewed work on consistent network updates, resource accounting, traffic-engineering recovery, stateful PCEP and residual traffic.
- [ ] Validate every numeric manuscript table against generated `verified-results.md` and raw CSV; amend any mismatch. CI output is authoritative over prose.
- [ ] Add packet/byte-queue dynamics and realistic evidence staleness/error; current model uses oracle-quality upper bounds.
- [ ] Evaluate realistic baselines, ablations, paired-seed uncertainty and workload sensitivity. Explain why the research advances prior work.
- [ ] Obtain critical review from at least one independent network researcher or engineer.
- [ ] Format IEEE two-column PDF to chosen venue's exact page limit.
- [ ] Anonymize review copy, source artifact, filenames and PDF metadata; cite prior own work in third person without deleting references.
- [ ] Check self-identifying Internet-Draft citation and public code against the venue's double-blind policy.
- [ ] Confirm authorship, affiliation, institutional/IP permissions and conflicts of interest.
- [ ] Do not submit simultaneously to multiple venues.
- [ ] Obtain explicit author approval for the exact PDF and venue before EDAS submission.

**Current status:** draft manuscript and synthetic model exist. The work is **not** ready to claim peer-reviewed publication or conference acceptance.
