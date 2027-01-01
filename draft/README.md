# Internet-Draft sources

**Barış Kapıyoldaş** is the protocol designer, project owner, and author of the PRP specification.

| Source | Content | State on 2027-01-01 |
|---|---|---|
| [draft-kapiyoldas-prp-06.xml](draft-kapiyoldas-prp-06.xml) | The PRP routing protocol | Published individual Internet-Draft (historical revision) |
| [draft-kapiyoldas-prp-07.xml](draft-kapiyoldas-prp-07.xml) | Routing protocol with optional segmentation | Published individual Internet-Draft (historical revision) |
| [draft-kapiyoldas-prp-08.xml](draft-kapiyoldas-prp-08.xml) | Synchronization, segment pacing, reordering and local convergence delay | Published individual Internet-Draft · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/08/) |
| [draft-kapiyoldas-prp-09.xml](draft-kapiyoldas-prp-09.xml) · [Text](draft-kapiyoldas-prp-09.txt) | Architectural review, four hypotheses, ordered updates and FRRouting exit trials | Published individual Internet-Draft · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/09/) |
| [draft-kapiyoldas-prp-capacity-00.xml](draft-kapiyoldas-prp-capacity-00.xml) | Capacity-safe path transition (optional) | Not submitted |
| [Recovery capacity -01](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/01/) | Capacity reuse after coordinator change | Published individual Internet-Draft. The repository's earlier -01 working copy differs from the archive. |
| [Recovery capacity -02](draft-kapiyoldas-teas-recovery-capacity-02.xml) · [Text](draft-kapiyoldas-teas-recovery-capacity-02.txt) | Byte counts, telemetry and admission controls E10–E15 | Published individual Internet-Draft · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/02/) |

See [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) for publication status and [review notes](../docs/prp-rfc-review.md) for the evidence required before considering publication. The [architectural response](../docs/prp-architecture-response.md) addresses Sections 1, 2 and 18 of revision 08. Revision 09 records the response in Sections 2–4, 12.1, 19 and 21. The Independent Stream request remains on hold.

The [revision 09 source](draft-kapiyoldas-prp-09.src) regenerates the archived XML. Specify the revision explicitly because the generator defaults to 08. Run from the repository root.

```sh
python3 draft/make_core.py --revision 09
git diff --exit-code -- draft/draft-kapiyoldas-prp-09.xml
xml2rfc --text --no-network --out /tmp/prp-09.txt draft/draft-kapiyoldas-prp-09.xml
idnits --mode submission --fail-on errors draft/draft-kapiyoldas-prp-09.xml
go run verification/prp_vectors.go draft/draft-kapiyoldas-prp-09.xml
python3 -m unittest discover -s tests -t .
python3 draft/check_examples.py
```

## Recovery capacity review

See the [post-publication experiments and reviewer questions](../docs/teas-02-review.md) for the two-ingress UDP lab, packet counts and telemetry checks.

The [handover experiment](../verification/teas_handover.py) uses SQLite on one host. The [tests](../tests/test_teas_handover.py) run separate processes against one reservation database. All byte amounts refer to a sliding millisecond. The successor advances the generation in a transaction that also blocks new allocations. It rebuilds both budgets from supplied bounds and subtracts committed allocations before reopening admission. A negative balance requires reconciliation. The ledger retains committed requests even while admission is blocked.

The experiment assumes one authorized writer per generation, a single old operation, and trusted inputs for the counter errors, fencing status and elapsed time. The initial state represents an already validated generation. The generation check applies at the database, with no claim that it blocks commands already queued on a router.

| Case | Test | Expected result |
| --- | --- | --- |
| Handover | Pause a writer, advance the generation, revalidate, then resume the writer. | Reject its delayed request even when capacity is available. |
| E05–E07 | Supply evidence for another operation, omit a fencing confirmation or leave an installation pending. | Block new allocations. |
| E09 | Two processes each request 1,500,000 bytes from 2,500,000 at A. | One commits. The other defers. |
| E10–E11 | Raise possible downstream overcount from 100 to 101 bytes. | Defer a new exact-fit request. If it already committed, retain it and flag reconciliation. |
| E12–E13 | Shorten the scheduled delay to 1,024 microseconds or lose counter continuity. | Withhold capacity on both resources. |
| E14 | A request needs 2,500,000 bytes each at A and B. B has only 2,375,000. | Neither balance changes. A smaller request can commit at both resources. |
| E15 | Exit after a debit or after inserting the request, before committing. | Recovery rolls back both the reservation and the operation record. |
| E15 | Exit after commit, before returning the result. | The original request remains charged once. A changed retry conflicts. A competing 1,500,000-byte request defers. Rebuilding twice after handover preserves the original debit. |

Run `python3 -m unittest discover -s tests -p test_teas_handover.py -v` from the repository root. The experiment covers process termination and local transaction recovery. It does not exercise power loss, distributed consensus, device fencing or forwarding-plane drain.


Use the [archived -01](https://www.ietf.org/archive/id/draft-kapiyoldas-teas-recovery-capacity-01.xml) as the comparison baseline. Revision -02 is a separate Informational document from the PRP specification. The numerical checks exercise the accounting assumptions. They do not establish counter accuracy, distributed exclusion or hardware behavior.

```sh
python3 draft/check_examples.py
xml2rfc --text --no-network --out /tmp/teas-02.txt draft/draft-kapiyoldas-teas-recovery-capacity-02.xml
idnits --mode submission --fail-on errors draft/draft-kapiyoldas-teas-recovery-capacity-02.xml
```
