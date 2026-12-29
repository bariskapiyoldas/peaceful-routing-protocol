# Capacity reuse after coordinator change

[Read the draft](draft-kapiyoldas-teas-recovery-capacity-00.txt) · [Standalone RFCXML](draft-kapiyoldas-teas-recovery-capacity-00.xml)

[Published as individual Internet-Draft revision 00 on 29 December 2026](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/). Intended status: Informational. This publication does not imply TEAS working-group adoption, IETF consensus or RFC status. Technical feedback from [TEAS](https://datatracker.ietf.org/wg/teas/about/) is welcome.

## Review questions

1. Which existing PCEP reports can establish a quantitative upper bound on residual traffic after a path switch?
2. What evidence could safely survive a coordinator change when a path identifier is reused?
3. Under what assumptions could an implementation omit an ingress from reconciliation?

## Reproduce

From this directory with xml2rfc 3.35.0 and idnits 3.4.0 installed, run

```sh
xml2rfc --no-network --text draft-kapiyoldas-teas-recovery-capacity-00.xml
idnits --mode submission draft-kapiyoldas-teas-recovery-capacity-00.xml
idnits --mode submission draft-kapiyoldas-teas-recovery-capacity-00.txt
```

Local rendering to text and HTML succeeded on 29 December 2026. Both submission-mode runs printed FAIL with comments only, without error or warning findings. The XML lookup timed out and the text lookup returned HTTP 403. Revision and stream checks remain open. The other comment concerned the author's Turkish name.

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
| 54 unit tests, including [handover cases](../tests/test_commit.py) | Mixed generations, conflicting replies and incorrect owners rejected. A predecessor drain cannot complete a successor step. | Callers still check the expected epoch. The model receives trusted drain events. |
| Two [document checks](check_examples.py) | Table arithmetic at 23 and 24 Gbit/s and three withheld-packet runs matched the text. | Checks stored data, without repeating packet trials. |
| [Delayed command](../verification/verify_epoch.py) | 70 Gbit/s with the promise and 110 when deliberately forgotten. | Alternative assignments in a constructed topology. |
| [Bounded exploration](../verification/verify_commit.py) | No overload in runs of 219476, 28985 and 518211 states. Disabling drain wait or ignoring outstanding claims yielded 115 and 133 Gbit/s respectively. | Finite model with fixed demands, membership and a single failed transit. |
| [Packet experiment](../docs/v08.md) | New delivery observed while old sequence incomplete in three negative controls. | One host. Missing packets do not prove queues are occupied. |

The live lab defers a new generation while draining. The abstract model allows a new promise while retaining the old claim. Neither validates hardware queue bounds. A useful follow-up would restart a coordinator with an installation already accepted, delay its completion and compare admissions before and after confirmed cancellation. This scenario remains a proposed test.

## For future revisions

- Ask an independent TEAS or PCE reviewer whether an existing report already gives the required guarantees. If it does, document the mapping and reconsider a separate draft.
- Recheck references, author details, date and contribution rights. Update the source and regenerate the text if needed.
- Check the revision and stream for any future update with the [submission tool](https://datatracker.ietf.org/submit/) following the [author instructions](https://authors.ietf.org/submitting-your-internet-draft). A successful format check says nothing about working group adoption.

Suggested review question for discussion

> After a coordinator change, two routers may report the same active path even though one still has a pending installation or queued traffic on the old path. Which existing report or implementation guarantee would let you safely reuse that capacity? I'd welcome pointers to any procedure that already covers both cases.
