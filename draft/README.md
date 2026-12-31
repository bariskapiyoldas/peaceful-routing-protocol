# Internet-Draft sources

| Source | Content | State on 2026-12-31 |
|---|---|---|
| [draft-kapiyoldas-prp-06.xml](draft-kapiyoldas-prp-06.xml) | The PRP routing protocol | Published individual Internet-Draft |
| [draft-kapiyoldas-prp-07.xml](draft-kapiyoldas-prp-07.xml) | The PRP routing protocol, next revision | Not submitted |
| [draft-kapiyoldas-prp-capacity-00.xml](draft-kapiyoldas-prp-capacity-00.xml) | Capacity-safe path transition (optional) | Not submitted |
| [draft-kapiyoldas-teas-recovery-capacity-01.xml](draft-kapiyoldas-teas-recovery-capacity-01.xml) | Capacity reuse after coordinator change | Published individual draft; see [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) |

`draft-kapiyoldas-prp-00` to `-05` are earlier revisions, kept for history. The latest on [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) is -06.

`draft-kapiyoldas-prp-07.xml` is generated; edit `draft-kapiyoldas-prp-07.src`, then run from the repository root:

```sh
python3 draft/make_core.py
xml2rfc --text draft/draft-kapiyoldas-prp-07.xml
idnits --mode submission draft/draft-kapiyoldas-prp-07.xml
python3 -m unittest discover -s tests -t .
python3 draft/check_examples.py
```
