# PRP experimental publication review

**Author and protocol designer** — Barış Kapıyoldaş
**Possible publication route, on hold** — Experimental, Independent Stream  
**Published baseline** — [Repository text](../draft/draft-kapiyoldas-prp-09.txt) · [RFCXML](../draft/draft-kapiyoldas-prp-09.xml) · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/)

For revision 08, the [archive verification run](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/53021769518) confirmed that the IETF archive and [repository XML](https://github.com/bariskapiyoldas/peaceful-routing-protocol/blob/baf66028504681148655892bfdc9067d8549ea1e/draft/draft-kapiyoldas-prp-08.xml) match byte for byte. SHA-256 `0d65027c0e42e6580e2de1607028a6f59b8ebcccea14aa92dc6354299b46ee56`.

## Revision 09

[Published XML](../draft/draft-kapiyoldas-prp-09.xml) · [Reading copy](../draft/draft-kapiyoldas-prp-09.txt) · [Source and build instructions](../draft/README.md)

Revision 09 is the published response to architectural review. It preserves the packet formats, procedures, and examples in revision 08. It describes the application in Section 2, the hypotheses in Section 3, alternatives in Section 4, the ordered-update comparison in Section 12.1, coexistence in Section 19 and evaluation in Section 21.

| Question | Evidence and remaining uncertainty |
| --- | --- |
| H1. Does the load metric consistently improve on simple steering? | [Twelve comparisons](prp-policy-transfer.md) yielded less excess volume in three cases, more in seven and equal volume in two. |
| H2. Does the decision require a PRP router? | A separate selector matched all 1,440 observations given the same paths and measurements. The cost of acquiring those inputs remains open. |
| H3. Does local delay match ordered updates on loop exposure? | [The ordering model](prp-ordered-fib.md) reduced 994 looping samples to zero. On sudden failure the unreachable count rose from 2,120 to 10,098. These are balanced-class snapshots with one branch selected. |
| H4. Does integration shorten recovery after exit loss? | Not supported. [Recovery tests](prp-exit-lab.md): PRP was faster than packaged FRR, but not after removing two FRR internal waits (carrier loss), and only marginally after silent loss. |

The [archive verification](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/53180678512) confirmed that the Datatracker API reported revision 09 and that both revisions 08 and 09 matched their respective IETF archive files byte for byte. The published revision 09 XML has SHA-256 `32681ac46bb2817638493fb2aae3a0ac756a088358758ad49e2c284061c2d933`.

The [evidence checks](../tests/test_prp09_evidence.py) cover the stored trial matrix, vector continuity, and internal references. See the [acknowledgments](../draft/draft-kapiyoldas-prp-09.txt) for the contribution record and the [post-publication plan](prp-post09.md) for follow-up experiments.

## Independent Stream decision on hold

The [response to review section 2.1](prp-architecture-response.md) records the current position. No PRP-specific architectural advantage has been demonstrated. An Independent Stream submission is on hold. The [comparison plan](prp-comparison-plan.md) sets out what would change that decision.

## Why study this experiment?

PRP gives implementers one IPv4 control plane in which to evaluate how signed link-state flooding, three forwarding classes and domain policy interact. A reproducible negative result motivates the work. When two routes compete for one indivisible flow, using measured load as a link cost can repeatedly reverse the selected route. The specification describes the feedback mechanism and disables it by default. Implementers can compare other policies under the same traffic and failure conditions.

The intended readers are routing implementers and operators of isolated test networks. The experiment makes no comparative speed claim. It defines no interoperation with deployed routing protocols and requests no IANA action. Reviewers should examine whether the scope is sufficiently distinct from existing routing work and whether the experimental transport settings are adequately contained.

## Evidence and remaining questions

| Question | Reproducible evidence | Limit |
| --- | --- | --- |
| Does the two-path load decision require a new protocol? | [Policy transfer](prp-policy-transfer.md) reproduced all 1,440 sample choices with a standalone selector. | Requires pre-existing paths and telemetry. The experiment did not run an operational IGP. |
| Can another codec reproduce the examples? | The [Go checker](../verification/prp_vectors.go) encodes HELLO, calculates its tag and reproduces the public key and signed LSP using the XML examples and standard libraries. | The Go check covers example values. A [JavaScript test peer](prp-post09.md) now exchanges external routes. Both are same-project checks. |
| Does the local delay remove transient loops? | [12-seed simulation](../results/prpd-microloops.txt) sampled ordered pairs every 5 ms. Looping pair-samples fell from 2,003 to 994 at 300 ms delay. Unreachable pair-samples remained at 2,120. | A pair-sample is one ordered pair at one observation. Counts are neither distinct failures nor outage times. |
| Does load damping stabilize the tested flow? | [Laboratory guide](prpd-lab.md) records 10 changes with damping and zero with load disabled in 600 seconds. | Oscillation remains possible. |
| Does a clean balanced table imply loop freedom for other classes? | [Matched failure study](prp-class-repair.md) found 22 latency-class looping pair-samples in a case with zero in the other classes. | Snapshot exposure on eight simulated routers. No packet-loss inference. |
| What scale was exercised? | [50 Linux namespaces](../results/prpd-netns-scale.txt) on one host and [simulated routing on historical graphs of 153 and 197 nodes](prp-post09.md). | No evidence of a physical 100-router deployment. |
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

## Review priorities

Use the [matched comparison plan](prp-comparison-plan.md) to separate the effects of the algorithm, measurement source, repair and protocol implementation.

1. **Revision 08 Section 1, application.** Can a conventional IGP and an ingress steering policy address the indivisible-flow problem under the same information and timing constraints? Identify a concrete operational requirement if they cannot.
2. **Revision 08 Section 2, alternatives.** Specify an existing implementation and configuration for a matched trial. Separate the benefits of a policy from the effects of its transport, failure detector and forwarding hardware.
3. **Revision 08 Section 18, evaluation.** Identify a trace on which a preselected alternative fails. Report the traffic class, excess volume, route changes, worst loop duration and reachability. Include negative results and the exact conditions needed to reproduce them.

An external architectural review has raised these questions. Independent replication of the experiments and independent protocol interoperability remain outstanding. Revision 09 records the review response while the implementation remains fixed.

## Additional implementation exercises

1. Reproduce the XML examples without importing the Python codec. Check field order, lifetime normalization, domain binding and the envelope tag.
2. Using a separately developed peer, establish a two-way adjacency for each packet version. Record whether mixed versions stay down. Exchange a signed LSP, drop an acknowledgment and verify eventual database agreement.
3. Exercise a version 3 segmented snapshot with loss. Record any forwarding change before complete reassembly. Withdraw the snapshot and check that both peers remove it.
4. Report precise draft sections that required assumptions, the implementation revision, link conditions and observed packet traces. Redact operational keys and personal data.

Run from the repository root with Python 3.12, the cryptography package and Go installed.

```sh
go run verification/prp_vectors.go draft/draft-kapiyoldas-prp-08.xml draft/draft-kapiyoldas-prp-09.xml
python3 -m benchmarks.prpd_lsp_cost
python3 -m benchmarks.prpd_microloops
python3 -m benchmarks.prpd_stability
python3 -m benchmarks.prpd_sim_scale 20 50 100
```

## Independent Stream preparation

Use the [ISE checklist](https://www.rfc-editor.org/authors/ise/ise-checklist/) and the exact posted Internet-Draft filename. Confirm the posted text contains the procedures being submitted for review. Record prior working group or IESG discussions accurately, including any scope or venue feedback. Confirm the IANA statement and review the IPR and derivative-work provisions personally. Identify potential independent reviewers and provide appropriate contact information directly to the editor. No reviewer endorsement or rights declaration is implied by these notes.

The experiment's success criteria describe goals for evaluation. Publishing an Internet-Draft does not satisfy those criteria or initiate Independent Stream review.

### Publication record

The author requested technical feedback from RTGWG on revision 08 without requesting working group adoption. The architectural review challenged the need for a new protocol, the value of coupling internal and external routing, and the distinction between a laboratory experiment and a deployment proposal. The [response](prp-architecture-response.md) and [matched experiments](prp-architecture.md#pilot-study) document the current answers. The author subsequently replied to the architectural review with the revision 09 findings and requested detailed technical questions. No endorsement or further response is assumed.

Before reconsidering submission, record the public discussion where available, the unresolved objections, the strongest existing-protocol alternative and the evidence supporting a publication decision. Prepare any future cover letter against that record and the exact revision under consideration.
