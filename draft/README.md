# Internet-Draft sources

**Barış Kapıyoldaş** is the protocol designer, project owner, and author of the PRP specification.

| Source | Content | State on 2026-12-31 |
|---|---|---|
| [draft-kapiyoldas-prp-06.xml](draft-kapiyoldas-prp-06.xml) | The PRP routing protocol | Published individual Internet-Draft (historical revision) |
| [draft-kapiyoldas-prp-07.xml](draft-kapiyoldas-prp-07.xml) | Routing protocol with optional segmentation | Published individual Internet-Draft |
| [draft-kapiyoldas-prp-08.xml](draft-kapiyoldas-prp-08.xml) | Synchronization, segment pacing, reordering and local convergence delay | Published individual Internet-Draft · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/08/) |
| [draft-kapiyoldas-prp-capacity-00.xml](draft-kapiyoldas-prp-capacity-00.xml) | Capacity-safe path transition (optional) | Not submitted |
| [Recovery capacity -01](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/01/) | Capacity reuse after coordinator change | Published individual Internet-Draft. The repository's earlier -01 working copy differs from the archive. |
| [Recovery capacity -02](draft-kapiyoldas-teas-recovery-capacity-02.xml) · [Text](draft-kapiyoldas-teas-recovery-capacity-02.txt) | Byte counts, telemetry and admission controls E10–E15 | Unsubmitted Informational candidate |

See [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) for publication status and [review notes](../docs/prp-rfc-review.md) for the proposed Experimental RFC.

`draft-kapiyoldas-prp-08.xml` is generated from `draft-kapiyoldas-prp-08.src`. Run these checks from the repository root.

```sh
python3 draft/make_core.py
xml2rfc --text draft/draft-kapiyoldas-prp-08.xml
idnits --offline draft/draft-kapiyoldas-prp-08.xml
go run verification/prp_vectors.go draft/draft-kapiyoldas-prp-08.xml
python3 -m unittest discover -s tests -t .
python3 draft/check_examples.py
```

## Recovery capacity review

Use the [archived -01](https://www.ietf.org/archive/id/draft-kapiyoldas-teas-recovery-capacity-01.xml) as the comparison baseline. Revision -02 is a separate Informational document from the PRP specification. The numerical checks exercise the accounting assumptions. They do not establish counter accuracy, distributed exclusion or hardware behavior.

```sh
python3 draft/check_examples.py
xml2rfc --text --no-network --out /tmp/teas-02.txt draft/draft-kapiyoldas-teas-recovery-capacity-02.xml
idnits --mode submission --fail-on errors draft/draft-kapiyoldas-teas-recovery-capacity-02.xml
```
