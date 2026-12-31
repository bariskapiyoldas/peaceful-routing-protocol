# PRP experimental publication review

**Author and protocol designer** — Barış Kapıyoldaş
**Proposed category** — Experimental, Independent Stream  
**Scope** — [Repository text](../draft/draft-kapiyoldas-prp-08.txt) · [RFCXML](../draft/draft-kapiyoldas-prp-08.xml) · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/)

## Why publish this experiment?

PRP gives implementers one IPv4 control plane in which to evaluate how signed link-state flooding, three forwarding classes and domain policy interact. A reproducible negative result motivates the work. When two routes compete for one indivisible flow, using measured load as a link cost can repeatedly reverse the selected route. The specification describes the feedback mechanism and disables it by default. Implementers can compare other policies under the same traffic and failure conditions.

The intended readers are routing implementers and operators of isolated test networks. The experiment makes no comparative speed claim. It defines no interoperation with deployed routing protocols and requests no IANA action. Reviewers should examine whether the scope is sufficiently distinct from existing routing work and whether the experimental transport settings are adequately contained.

## Evidence and remaining questions

| Question | Reproducible evidence | Limit |
| --- | --- | --- |
| Can another codec reproduce the examples? | The [Go checker](../verification/prp_vectors.go) encodes HELLO, calculates its tag and reproduces the public key and signed LSP using the XML examples and standard libraries. | Same project. No peer adjacency or independent implementation claim. |
| Does the local delay remove transient loops? | [12-seed simulation](../results/prpd-microloops.txt) sampled ordered pairs every 5 ms. Looping pair-samples fell from 2,003 to 994 at 300 ms delay. Unreachable pair-samples remained at 2,120. | A pair-sample is one ordered pair at one observation. Counts are neither distinct failures nor outage times. |
| Does load damping stabilize the tested flow? | [Laboratory guide](prpd-lab.md) records 10 changes with damping and zero with load disabled in 600 seconds. | Oscillation remains possible. |
| What scale was exercised? | [50 Linux namespaces](../results/prpd-netns-scale.txt) on one host and [100 simulated routers](../results/prpd-sim-scale.txt). | No evidence of a physical 100-router deployment. |
| How does the sender handle bursts? | Initial synchronization limits unacknowledged origins. Packet version 3 paces segments per interface. | No receiver-advertised window or adaptive congestion control. |

The [transport review](../draft/prp-08-normative-review.md) covers restart and replay behavior. In the [reordering simulation](../results/prpd-sim-reorder.txt), the 20,000-prefix case completed after 0.15 s at 5 ms jitter. This result describes one simulated link.

## Reviewer exercise

1. Reproduce the XML examples without importing the Python codec. Check field order, lifetime normalization, domain binding and the envelope tag.
2. Using a separately developed peer, establish a two-way adjacency for each packet version. Record whether mixed versions stay down. Exchange a signed LSP, drop an acknowledgment and verify eventual database agreement.
3. Exercise a version 3 segmented snapshot with loss. Record any forwarding change before complete reassembly. Withdraw the snapshot and check that both peers remove it.
4. Report precise draft sections that required assumptions, the implementation revision, link conditions and observed packet traces. Redact operational keys and personal data.

Run from the repository root with the Python dependencies in prpd/requirements.txt and Go installed.

```sh
go run verification/prp_vectors.go draft/draft-kapiyoldas-prp-08.xml
python3 -m benchmarks.prpd_microloops
python3 -m benchmarks.prpd_stability
python3 -m benchmarks.prpd_sim_scale 20 50 100
```

## Independent Stream preparation

Use the [ISE checklist](https://www.rfc-editor.org/authors/ise/ise-checklist/) and the exact posted Internet-Draft filename. Confirm the posted text contains the procedures being submitted for review. Record prior working group or IESG discussions accurately, including any scope or venue feedback. Confirm the IANA statement and review the IPR and derivative-work provisions personally. Identify potential independent reviewers and provide appropriate contact information directly to the editor. No reviewer endorsement or rights declaration is implied by these notes.

The experiment's success criteria describe goals for evaluation. Publishing an Internet-Draft does not satisfy those criteria or initiate Independent Stream review.
