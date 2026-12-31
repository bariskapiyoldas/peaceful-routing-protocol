# Internet-Draft sources

**Barış Kapıyoldaş** is the protocol designer, project owner, and author of the PRP specification.

| Source | Content | State on 2026-12-31 |
|---|---|---|
| [draft-kapiyoldas-prp-06.xml](draft-kapiyoldas-prp-06.xml) | The PRP routing protocol | Published individual Internet-Draft (historical revision) |
| [draft-kapiyoldas-prp-07.xml](draft-kapiyoldas-prp-07.xml) | Routing protocol with optional segmentation | Published individual Internet-Draft (current Datatracker revision as of 2026-12-31) |
| [draft-kapiyoldas-prp-08.xml](draft-kapiyoldas-prp-08.xml) | Initial synchronization window and editorial updates | Working draft, not submitted |
| [draft-kapiyoldas-prp-capacity-00.xml](draft-kapiyoldas-prp-capacity-00.xml) | Capacity-safe path transition (optional) | Not submitted |
| [draft-kapiyoldas-teas-recovery-capacity-01.xml](draft-kapiyoldas-teas-recovery-capacity-01.xml) | Capacity reuse after coordinator change | Published individual draft; see [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) |

`draft-kapiyoldas-prp-00` to `-06` are earlier published revisions, kept for history. `-07` is the latest published revision as of 2026-12-31. `-08` remains a working draft and MUST NOT be described as published until Datatracker accepts it. See [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) for authoritative publication status.

`draft-kapiyoldas-prp-08.xml` is generated from `draft-kapiyoldas-prp-08.src`. Run these checks from the repository root.

```sh
python3 draft/make_core.py
xml2rfc --text draft/draft-kapiyoldas-prp-08.xml
idnits --offline draft/draft-kapiyoldas-prp-08.xml
python3 -m unittest discover -s tests -t .
python3 draft/check_examples.py
```
