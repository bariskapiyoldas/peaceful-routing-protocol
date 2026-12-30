# External technical review packet — candidate -01

Status: **review preparation only** (30 December 2026). Not submitted to Datatracker, circulated to reviewers, endorsed by a working group, or published as an RFC.

## Materials

- Candidate source: [draft-kapiyoldas-teas-recovery-capacity-01.xml](draft-kapiyoldas-teas-recovery-capacity-01.xml).
- Published predecessor: https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/
- Adjacent PCE proposal: https://datatracker.ietf.org/doc/draft-zhao-pce-recovery-admission/
- Evidence and implementation limits: [evidence matrix](../docs/evidence-matrix-coverage.md).
- Reproduction entry points: `python draft/check_examples.py`, `PYTHONPATH=src:verification python -m unittest discover -s tests -t . -v`, `python run.py verify_epoch`, `PYTHONHASHSEED=0 python run.py verify_commit`.

## Review thesis

The candidate does **not** introduce a new PCEP extension, election algorithm, or admission ledger. It asks whether an installed/selected-path report is sufficient to release a resource claim when old-path traffic or pending instructions may still contribute. The testable distinction is two histories with the same reported path and different residual contributions. The rule `B + O + N <= C` is elementary; the technical issue is obtaining a defensible upper bound `O` for a particular resource and interval.

## Existing-work comparison (questions, not novelty claims)

| Topic | Zhao/Zhang -00 | Candidate -01 | Independent reviewer should decide |
|---|---|---|---|
| Concurrent recovery admissions | Explicit resource ledger and serialized admission; Section 4.1 | Assumes atomic competing admission | No new claim here |
| Pending/uncertain claims | ACTIVE/UNCERTAIN claims retained until confirmed absent or reconciled; Sections 4.3, 6 | Requires conservative retention | Whether the candidate merely restates existing requirements |
| Session loss and new epoch | Reconciliation without automatic release; Sections 5–6 | Generation cut and outstanding-action reconciliation | Whether PCEP procedures already cover all relevant command histories |
| Installed state versus traffic | APPLIED means reported installation, not measured traffic | Selected path does not prove old-path drain | Whether a separate operational evidence test is useful |
| Old-path residual-load bound | Resource accounting is specified; physical drain measurement is not promised | Defines a conditional bound for resource/direction/interval | Whether existing mechanisms already establish that bound or make the issue irrelevant |

The Zhao/Zhang draft is an individual Internet-Draft, not an approved standard. Compare exact sections and subsequent revisions again before external circulation.

## Three adversarial review examples

1. **Same path, different residual load:** B=57, N=20, C=100 Gbit/s. Selected path is identical; O=38 implies 115 (defer), O=23 implies 100 (conditionally admit). Explain what independent observation could establish the second bound.
2. **Delayed command:** Two distinct individually feasible assignments give 70 versus 110 Gbit/s when a predecessor command is accepted after a successor promise. This is a model counterexample, not router throughput.
3. **Old datagram withheld:** In three archived negative controls, new-path delivery occurred without a complete old sequence. This demonstrates conservative blocking, not that missing packets remain queued.

## Specific review requests

1. Identify exact RFC or Internet-Draft sections that already answer the old-path residual-evidence question, including data-plane buffering and delayed accepted operations.
2. Challenge the assumptions behind a nonzero bound `O`: measurement window, burst allowance, maximum residence time, packet duplication, background accounting and independently acting protection.
3. Determine whether the two-history example adds a distinct, implementable operational test or belongs in the existing PCE recovery-admission draft.
4. Review the generation-cut description for implicit assumptions about PCC persistence, fencing and distributed authority.
5. Mark any implementation-experience statements that cannot be reproduced from the archived inputs and executable code.
6. Recommend one publication route: independent Informational guidance, contribution to existing PCE work, or no separate publication.

## Internal readiness gates

- [x] Candidate -01 RFCXML is present in the public repository.
- [x] Overlap with Zhao/Zhang is explicitly acknowledged.
- [x] Draft distinguishes analytical rate bounds from packet and hardware observations.
- [x] Model-level E01–E09 examples and separate single-writer restart experiments are documented with limitations.
- [x] At commit `7720bbd`, RFCXML rendering and `idnits 3.4.0 --mode submission` completed; the lint log reports `PASS No nit found for this document` ([validation #76](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52781258632)).
- [ ] Confirm every bibliography entry and exact current Internet-Draft revision.
- [x] Validation #76 passed its full job, including unit tests, example checks, and research recomputation; Ubuntu regression #38 passed. macOS regression was still queued at last inspection. See [CI run](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52781258551).
- [ ] Obtain at least one independent PCE/TEAS technical critique and log disagreements.
- [ ] Obtain explicit author approval before outreach or Datatracker submission.

## Decision rule

If independent reviewers find that existing PCE work already supplies the required evidence semantics, do **not** present this as a new standardization gap. Prefer a focused contribution to that work. If a distinct operational gap remains, narrow -01 to the two-history counterexample, the assumptions needed for a resource-specific residual bound, and reproducible tests.

No messages have been sent and no submission has been made as part of this packet.
