# PRP experimental publication review

**Author and protocol designer** — Barış Kapıyoldaş
**Proposed category** — Experimental, Independent Stream  
**Scope** — [Repository text](../draft/draft-kapiyoldas-prp-08.txt) · [RFCXML](../draft/draft-kapiyoldas-prp-08.xml) · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/)

The [archive verification run](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/53021769518) confirmed that the IETF archive and [repository XML](https://github.com/bariskapiyoldas/peaceful-routing-protocol/blob/baf66028504681148655892bfdc9067d8549ea1e/draft/draft-kapiyoldas-prp-08.xml) match byte for byte. SHA-256 `0d65027c0e42e6580e2de1607028a6f59b8ebcccea14aa92dc6354299b46ee56`.

## Publication decision on hold

The [architectural review](prp-architecture.md) takes priority over the publication checklist below. The current experiment does not establish a need for a separate routing architecture. Reassess the draft cover email only after the comparative work and external review.

## Why study this experiment?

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

## Processing cost

The [LSP benchmark](../benchmarks/prpd_lsp_cost.py) uses one link, one authorized IPv4 aggregate, one signing key and distinct /24 prefixes. Each call operates on the same in-memory advertisement for that size. The 6,000-prefix advertisement requires version 3 segmentation on the wire. The benchmark operates on the complete message and excludes transport, reassembly, decoding and SPF. There is no traffic load or timer in this CPU measurement.

| Prefixes | Sign (µs) | Verify signature (µs) | Verify and authorize all prefixes (µs) |
| ---: | ---: | ---: | ---: |
| 1 | 19.8 | 62.5 | 64.2 |
| 100 | 21.8 | 61.9 | 282.9 |
| 1,000 | 38.9 | 71.6 | 2,397.9 |
| 6,000 | 132.7 | 121.6 | 14,415.3 |

These are median process CPU times on one Linux x86-64 host. The last column includes verification. [Raw results](../results/prpd-lsp-cost.txt) include the 95th percentile and software versions. Prefix authorization dominated the large-message check. Repeat with representative directory sizes before estimating router capacity.

## Reviewer exercise

1. Reproduce the XML examples without importing the Python codec. Check field order, lifetime normalization, domain binding and the envelope tag.
2. Using a separately developed peer, establish a two-way adjacency for each packet version. Record whether mixed versions stay down. Exchange a signed LSP, drop an acknowledgment and verify eventual database agreement.
3. Exercise a version 3 segmented snapshot with loss. Record any forwarding change before complete reassembly. Withdraw the snapshot and check that both peers remove it.
4. Report precise draft sections that required assumptions, the implementation revision, link conditions and observed packet traces. Redact operational keys and personal data.

Run from the repository root with the Python dependencies in prpd/requirements.txt and Go installed.

```sh
go run verification/prp_vectors.go draft/draft-kapiyoldas-prp-08.xml
python3 -m benchmarks.prpd_lsp_cost
python3 -m benchmarks.prpd_microloops
python3 -m benchmarks.prpd_stability
python3 -m benchmarks.prpd_sim_scale 20 50 100
```

## Independent Stream preparation

Use the [ISE checklist](https://www.rfc-editor.org/authors/ise/ise-checklist/) and the exact posted Internet-Draft filename. Confirm the posted text contains the procedures being submitted for review. Record prior working group or IESG discussions accurately, including any scope or venue feedback. Confirm the IANA statement and review the IPR and derivative-work provisions personally. Identify potential independent reviewers and provide appropriate contact information directly to the editor. No reviewer endorsement or rights declaration is implied by these notes.

The experiment's success criteria describe goals for evaluation. Publishing an Internet-Draft does not satisfy those criteria or initiate Independent Stream review.

### Suggested cover email for the author

Before sending, add a public archive link to the RTGWG request if available. Summarize any replies, chair guidance or IESG discussion and explain how the author addressed substantive comments. Complete the bracketed items and personally confirm the rights statement before sending. If a review is already open, update that correspondence instead.

> **To** rfc-ise@rfc-editor.org  
> **Subject** Request for Independent Stream review of draft-kapiyoldas-prp-08 (Experimental)
>
> Dear Independent Submissions Editor,
>
> Please consider draft-kapiyoldas-prp-08, “The Peaceful Routing Protocol (PRP)”, for publication as an Experimental RFC in the Independent Stream.
>
> The specification gives routing implementers and laboratory operators a common way to evaluate signed link-state distribution, class-specific forwarding and inter-domain policy within a single IPv4 protocol. In particular, the experiment asks when a measured link cost produces unstable route choices. The reference implementation reproduces that behavior with an indivisible flow and leaves load-sensitive routing disabled by default. Independent interoperability and evaluation on a real topology of at least 100 routers remain open.
>
> The document requests no IANA action and requires no allocation subject to IETF Review or Standards Action.
>
> I asked the Routing Area Working Group (RTGWG) chairs for scope guidance on revision -02. For revision -08, I sent a technical review request to the RTGWG mailing list. I asked about forwarding loops during local repair with per-class routing, stability under measured link metrics, and origin authentication and replay protection, including the segment receive window. I made clear that I am pursuing Experimental publication in the Independent Stream and did not request working group adoption.
>
> At the time of that request, PRP had one implementation, tested in simulation and in Linux network namespaces on a single host. No independent review had taken place. The draft acknowledges AI assistance with the text and implementation.
>
> [Confirm or adapt before sending] I acknowledge the applicable IPR provisions of RFC 4846 and RFC 5744, including the default permission to create derivative works in whole or in part.
>
> Potential independent reviewers — [names, relevant experience and contact details].
>
> Draft — https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/08/  
> Experimental evidence — https://github.com/bariskapiyoldas/peaceful-routing-protocol/blob/main/docs/prp-rfc-review.md
>
> Kind regards,  
> Barış Kapıyoldaş
