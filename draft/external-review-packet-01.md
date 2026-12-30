# External technical review packet — candidate -01

Public review opened on 30 December 2026 in [GitHub issue #3](https://github.com/bariskapiyoldas/peaceful-routing-protocol/issues/3). Please post counterexamples and section references there. The [readable candidate](draft-kapiyoldas-teas-recovery-capacity-01.txt) is hosted on GitHub. Only revision -00 has been submitted to Datatracker.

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

## Five adversarial review examples

1. **Same path, different residual load:** B=57, N=20, C=100 Gbit/s. Selected path is identical; O=38 implies 115 (defer), O=23 implies 100 (conditionally admit). Explain what independent observation could establish the second bound.
2. **Delayed command:** Two distinct individually feasible assignments give 70 versus 110 Gbit/s when a predecessor command is accepted after a successor promise. This is a model counterexample, not router throughput.
3. **Old datagram withheld:** In three archived negative controls, new-path delivery occurred without a complete old sequence. This demonstrates conservative blocking, not that missing packets remain queued.
4. **Sliding window:** A residual budget of 2,875,000 bytes fits the first full millisecond after observation. A crossing window can still average 105 Gbit/s. Can the assumed arrival envelopes be enforced at the resource, and what burst allowance would a packetized deployment require? The 356 microsecond guard is specific to the fluid example.
5. **Burst and timing uncertainty:** Section 5.2 permits a 125,000-byte burst with a separate sliding cap. With 25 microseconds of possible early arrival, 430 microseconds can fail and 431 suffices under the example assumptions. Which measurement or enforcement mechanism establishes the independent rolling cap? Without that cap, a delayed residual can coincide with a later burst regardless of the scheduled guard.

## Packet replay and scope

The [scaled replay](../docs/window-replay.md) separates scheduled traffic from application receipts. Which observation at a protected resource could supply a defensible upper bound on arrivals when the remaining margin is smaller than one packet?

[RFC 8231, Section 6.2](https://www.rfc-editor.org/rfc/rfc8231.html#section-6.2) describes reporting old-path removal. [Zhao and Zhang, Section 4.3](https://datatracker.ietf.org/doc/html/draft-zhao-pce-recovery-admission-00#section-4.3) already cover confirmation or reconciliation of outstanding resource use. The open question is how to substantiate that confirmation for a sliding interval. The replay does not test either protocol.

## Operational example for review

Section 6.4 considers a dedicated aggregate at an ingress and a protected queue entrance. Could an operator identify the same unique bytes at both boundaries across a handover? In particular, what would invalidate the lower bound after a counter reset or a change in encapsulation?

The [offline calculation](../research/release_example.py) checks supplied bounds for one resource. Run `python3 -m unittest tests.test_release_example` from the repository root. The [tests](../tests/test_release_example.py) cover the one-byte decision boundary and the earliest possible activation. The calculator does not obtain counters, establish authority or perform the atomic reservation. Its result applies to arrivals at the counting point, not to downstream queue occupancy.

## Specific review requests

1. Identify exact RFC or Internet-Draft sections that already answer the old-path residual-evidence question, including data-plane buffering and delayed accepted operations.
2. Challenge the assumptions behind a nonzero bound `O`: measurement window, burst allowance, maximum residence time, packet duplication, background accounting and independently acting protection.
3. Determine whether the two-history example adds a distinct, implementable operational test or belongs in the existing PCE recovery-admission draft.
4. Review the generation-cut description for implicit assumptions about PCC persistence, fencing and distributed authority.
5. Mark any implementation-experience statements that cannot be reproduced from the archived inputs and executable code.
6. Recommend one publication route: independent Informational guidance, contribution to existing PCE work, or no separate publication.

## Verification and open questions

See the [release checklist](recovery-capacity-01-release-checklist.md) for the exact scope of validation. Independent technical review is still needed. A public request alone does not establish agreement.

## Decision rule

If independent reviewers find that existing PCE work already supplies the required evidence semantics, do **not** present this as a new standardization gap. Prefer a focused contribution to that work. If a distinct operational gap remains, narrow -01 to the two-history counterexample, the assumptions needed for a resource-specific residual bound, and reproducible tests.
