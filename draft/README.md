# Internet-Draft candidates in this repository

**Publication update (31 December 2026):** [PRP -03](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) was posted as an individual Internet-Draft. Datatracker submission validation completed (zero blocking errors; non-ASCII author-name warning/informational notes).


## Peaceful Routing Protocol (PRP)

PRP is a routing protocol under development. The RFCXML documents specify its architecture and bounded protocol mechanisms; full routing exchange interoperability remains a development objective.


**Previously submitted source (repository record; verify Datatracker):** [PRP -03 RFCXML](draft-kapiyoldas-prp-03.xml) · [Recovery experiment](../docs/prp-recovery-authority.md)

**Previous revisions:** [PRP -02 RFCXML](draft-kapiyoldas-prp-02.xml) · [historical -01 RFCXML](draft-kapiyoldas-prp-01.xml) · [historical -00 RFCXML](draft-kapiyoldas-prp-00.xml) · [Datatracker record](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/).

The -03 revision extends the unified routing protocol architecture and a more precise *bounded capacity-coordination* component: reservation admission, PREPARED/ACTIVATED/VERIFIED transitions, independent evidence requirements, bounded retry, epoch fencing, checkpoint restoration and an abstract intent/commit journal. The source does not specify interoperable transport or message encoding, authenticated evidence, durable leader fencing or measured physical convergence. Revision -03 was posted to IETF Datatracker on 31 December 2026 as an individual Internet-Draft.

**Current development revision:** [PRP -05 RFCXML](draft-kapiyoldas-prp-05.xml) · [release validation](../.github/workflows/prp-05-release.yml). The -05 revision defines an experimental routing exchange profile and clarifies implementation boundaries. It is not yet posted to Datatracker.

Reproduce the current development revision from the repository root:

```sh
python3 -m unittest discover -s tests -t . -v
xml2rfc --text --no-network --out /tmp/prp-05.txt draft/draft-kapiyoldas-prp-05.xml
idnits --mode submission draft/draft-kapiyoldas-prp-05.xml
```

See [RFC-readiness gates](../docs/prp-rfc-readiness.md), [bounded retry](../docs/prp-bounded-retransmission.md), [checkpoint recovery](../docs/prp-checkpoint-recovery.md), and [journal limitations](../docs/prp-write-ahead-recovery.md). PRP validation run #214 passed on the merged restart/receipt-loss regression baseline.

---

# Capacity reuse after coordinator change

[Read candidate -01](draft-kapiyoldas-teas-recovery-capacity-01.txt) · [RFCXML](draft-kapiyoldas-teas-recovery-capacity-01.xml) · [Review packet](external-review-packet-01.md) · [GitHub issue #3](https://github.com/bariskapiyoldas/peaceful-routing-protocol/issues/3)

The [published revision -00](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) is an individual Internet-Draft with intended status Informational. Revision -01 is under public review on GitHub. It has not been submitted to Datatracker.

## Review questions

1. Which existing PCEP reports can establish a quantitative upper bound on residual traffic after a path switch?
2. What evidence could safely survive a coordinator change when a path identifier is reused?
3. Under what assumptions could an implementation omit an ingress from reconciliation?

## Reproduce

From this directory with xml2rfc 3.35.0 and idnits 3.4.0 installed, run

```sh
xml2rfc --no-network --text draft-kapiyoldas-teas-recovery-capacity-01.xml
idnits --mode submission draft-kapiyoldas-teas-recovery-capacity-01.xml
idnits --mode submission draft-kapiyoldas-teas-recovery-capacity-01.txt
```

See the [candidate checklist](recovery-capacity-01-release-checklist.md) for the scope and limitations of the checks.

## Technical review record

The draft asks when an operator can reuse capacity across a handover. It neither defines a routing protocol on the wire nor proposes a recovery time objective. [RFC 8231](https://www.rfc-editor.org/rfc/rfc8231.html) describes delegation. [Conditional recovery admission](https://datatracker.ietf.org/doc/html/draft-zhao-pce-recovery-admission-00) covers overlapping reservations and reconciliation. A useful review would determine whether the paired histories and the distinction between pending installation and residual packets add enough operational guidance for a standalone document.

Run these checks from the repository root.

```sh
python3 -m unittest discover -s tests -t . -q
python3 draft/check_examples.py
python3 run.py verify_epoch
PYTHONHASHSEED=0 python3 run.py verify_commit
```

| Evidence | Result | Limit |
|---|---|---|
| 132 tests, including [handover cases](../tests/test_commit.py) | Mixed generations, conflicting replies and incorrect owners rejected. A predecessor drain cannot complete a successor step. | Callers still check the expected epoch. The model receives trusted drain events. |
| Seven [document checks](check_examples.py) | References, candidate metadata, sliding-window boundary, burst and timing limits, table arithmetic at 23 and 24 Gbit/s and three withheld-packet runs matched the text. | Checks stored data, without repeating packet trials. |
| [Delayed command](../verification/verify_epoch.py) | 70 Gbit/s with the promise and 110 when deliberately forgotten. | Alternative assignments in a constructed topology. |
| [Bounded exploration](../verification/verify_commit.py) | No overload in runs of 219476, 28985 and 518211 states. Disabling drain wait or ignoring outstanding claims yielded 115 and 133 Gbit/s respectively. | Finite model with fixed demands, membership and a single failed transit. |
| [Packet experiment](../docs/v08.md) | New delivery observed while old sequence incomplete in three negative controls. | One host. Missing packets do not prove queues are occupied. |

The live lab defers a new generation while draining. The abstract model allows a new promise while retaining the old claim. Neither validates hardware queue bounds. A useful follow-up would restart a coordinator with an installation already accepted, delay its completion and compare admissions before and after confirmed cancellation. This scenario remains a proposed test.

## For future revisions

- Ask an independent TEAS or PCE reviewer whether an existing report already gives the required guarantees. If it does, document the mapping and reconsider a separate draft.
- Recheck references, author details, date and contribution rights. Update the source and regenerate the text if needed.
- Check the revision and stream for any future update with the [submission tool](https://datatracker.ietf.org/submit/) following the [author instructions](https://authors.ietf.org/submitting-your-internet-draft).
