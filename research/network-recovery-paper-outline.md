# Research manuscript plan — safe old-path capacity reuse

> Historical record of 30 December 2026, kept unchanged below. A different, later letter was submitted to *IEEE Networking Letters*; see the [article repository](https://github.com/bariskapiyoldas/evidence-aware-admission).

**Status:** research design, not a submitted, accepted, or peer-reviewed paper. Do not reuse the Internet-Draft as a paper without substantial new analysis and original experiments.

## Working title

**When Is Old-Path Capacity Safe to Reuse? Evidence-Aware Admission During Network Recovery**

## Research question

Under what observation and traffic-bound assumptions can a recovery coordinator safely subtract an old-path contribution after a forwarding change, and how does conservative evidence gating affect recovery liveness?

## Testable hypotheses

- H1 (safety): a selected-path-only release rule can admit a later operation that violates a conservative peak-load bound when residual old-path traffic persists.
- H2 (liveness): a receiver-sequence completion rule avoids that release in the finite, nonduplicated packet model but may indefinitely block on a lost packet.
- H3 (trade-off): a justified partial residual-load bound can admit some operations sooner than binary drain evidence without exceeding the stated bound.

These are **hypotheses**, not demonstrated general conclusions.

## Experimental design

1. Define an explicit traffic envelope, per-resource observation windows, and whether packets can be duplicated or re-routed.
2. Implement three strategies in the same simulator: (A) release on selected-path acknowledgement, (B) retain full old claim until complete drain evidence, (C) reduce claims only when a validated partial upper bound exists.
3. Vary old queue size, enforced rate, command delay, loss, observer delay, number of ingresses, and background load. Record seeds and configuration for every run.
4. Primary safety outcome: number of admitted steps for which actual peak load exceeds resource capacity in the simulator. Secondary outcomes: time to next admissible step, blocked operations, utilization and false blocking.
5. Run repeated trials with fixed seed sets; report distributions and uncertainty, not only a single example. Distinguish mathematical counterexamples, discrete-event simulation, user-space UDP experiments, and real network hardware (not tested).
6. Add ablations: without durable generation promise, without operation-bound evidence, and with packet loss. Compare against existing PCEP recovery-admission semantics rather than claiming they do not exist.

## Existing evidence, with strict limits

- `draft/draft-kapiyoldas-teas-recovery-capacity-01.xml`: 57 + 38 + 20 = 115 > 100 and 57 + 23 + 20 = 100; **analytical examples** only.
- `results/v08-packets.json` and `docs/v08.md`: 12 archived user-space UDP trials, including three injected missing-old-packet cases; not independent physical-link bandwidth measurements.
- `draft/check_examples.py`: checks admission arithmetic and archived negative-control record consistency; does not rerun the original packet experiments.
- `verification/verify_epoch.py` and `verification/verify_commit.py`: model verification sources to inspect and cite only after their assumptions and run outputs have been checked.
- `docs/v08.md` reports 39 completed steps in normal failure runs, but no statistically representative deployment evaluation.

## Paper structure

1. Introduction and contributions (narrow operational evidence question)
2. Related work (RSVP-TE, RFC 8231, RFC 8232, RFC 8281, Zhao/Zhang recovery admission, SWAN)
3. System model and failure/observation assumptions
4. Admission accounting and evidence provenance
5. Counterexamples and testable hypotheses
6. Experimental setup, baselines and reproducibility
7. Results (leave blank until fresh runs)
8. Threats to validity, operational implications, ethics
9. Conclusion

## Submission readiness gates

- Literature review against current peer-reviewed papers and IETF work, with exact citations.
- New reproducible experiments, raw outputs, scripts, fixed seed list, plots and statistical uncertainty.
- Accurate authorship, institutional permission if needed, no confidential employer data.
- Venue selection and its page limits, anonymization, simultaneous-submission and preprint policies.
- Independent critical review; no invented acceptance dates or fabricated results.

**Next implementation target:** write a deterministic comparative experiment harness with explicit bounded traffic and a public reproducibility command. Keep paper results marked pending until the harness has been executed and reviewed.
