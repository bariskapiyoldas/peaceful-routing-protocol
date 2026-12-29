# Capacity reuse after coordinator change

[Read the eight-page draft](draft-kapiyoldas-teas-recovery-capacity-00.txt) · [Standalone RFCXML](draft-kapiyoldas-teas-recovery-capacity-00.xml)

Individual contribution under preparation for technical review in [TEAS](https://datatracker.ietf.org/wg/teas/about/). Intended status is Informational. This repository records a proposal. No IETF submission, adoption or publication is claimed.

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

The local render completed without warnings. Submission-mode checks reported comments only. Datatracker lookups returned HTTP 403, leaving revision and stream checks outstanding. Non-ASCII characters in the text are in the author's name. Validate the XML again in the [submission tool](https://datatracker.ietf.org/submit/) before posting. Confirm author details, date, contribution rights and technical claims. [Submission instructions](https://authors.ietf.org/submitting-your-internet-draft).

The delayed-command example is executable in [verify_epoch.py](../verify_epoch.py). [Lab notes](../docs/v07.md) separate simulated evidence from forwarding-plane measurements.
