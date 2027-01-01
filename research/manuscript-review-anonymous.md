# When Is Old-Path Capacity Safe to Reuse? Evidence-Aware Admission During Network Recovery

> Historical record of 30 December 2026, kept unchanged below. A different, later letter was submitted to *IEEE Networking Letters*; see the [article repository](https://github.com/bariskapiyoldas/evidence-aware-admission).

**Anonymous submission for double-blind review**  
**Manuscript status:** double-blind preparation draft; not submitted, accepted, or peer-reviewed.  
**Draft date:** 30 December 2026

## Abstract

A network recovery coordinator may observe a new selected forwarding path before traffic admitted to the old path has ceased contributing load to a shared resource. Releasing the old capacity claim at path-selection time can therefore admit operations whose overlapping offered load exceeds capacity. This paper studies the distinction between forwarding-state confirmation and residual-load evidence using a deliberately minimal, reproducible discrete-time model. We compare three admission rules: immediate release on selected-path confirmation, retention of the entire old claim until a drain observation, and release based on a trusted upper bound on residual contribution. Across 1,000 synthetically generated 12-step scenarios (seed 2027), immediate release led to at least one modeled over-capacity interval in 365 cases; the two conservative rules led to none under their explicit evidence assumptions. The binary and partial-bound rules admitted the new demand in 841 and 878 cases, respectively, within the horizon. Additional random seeds and a longer horizon preserved the qualitative trade-off. The results are a model consistency and sensitivity study, **not evidence that real networks can cheaply obtain trustworthy partial bounds**, nor a measurement of PCEP implementation behavior. We identify the evidence-generation and uncertainty questions required for an operational evaluation.

**Keywords:** traffic engineering; recovery; capacity admission; coordinator handover; evidence provenance; reproducible simulation.

## 1. Introduction

Traffic-engineering changes can be individually feasible yet temporarily unsafe when their effects overlap. Consider a resource of 100 Gbit/s capacity, 57 Gbit/s continuing background load, a 38 Gbit/s old-path contribution, and a planned new 20 Gbit/s contribution. After the old load disappears, 77 Gbit/s is feasible; if both contributions coexist, offered load can reach 115 Gbit/s. A coordinator change complicates the decision because a successor may know which path is selected without knowing whether previously admitted packets or pending commands can still affect the old resource.

The operational question is not simply whether the new path is active. It is **which defensible evidence supports reducing the outstanding old-path capacity claim**, for a particular resource and accounting interval. This work examines that question with explicit assumptions and reproducible counterfactuals. It does not introduce a new wire protocol, claim to replace stateful PCEP, or establish an implementation-ready method for collecting evidence.

Contributions are: (1) a minimal capacity and evidence model; (2) three precisely defined admission baselines; (3) an open, deterministic comparative experiment with exact reproduction commands; and (4) an explicit account of where model guarantees stop short of operational evidence.

## 2. Background and Related Work

RSVP-TE describes traffic-engineering reservations and make-before-break rerouting [1]. Stateful PCEP defines delegation and LSP state reporting [2], with synchronization optimizations described separately [3]. These mechanisms matter to authority and forwarding-state reconstruction but do not, without additional assumptions, turn a selected-path report into a bound on all traffic already admitted to a downstream resource.

The individual Internet-Draft *Reusing Link Capacity after a Change of Traffic Engineering Coordinator* [4] motivates the old-path evidence question and presents conservative examples. The Zhao/Zhang recovery-admission Internet-Draft [5] already considers overlapping resource claims, uncertainty and reconciliation. Our work is therefore framed as a **narrow comparative evidence study**, not as the discovery of an unaddressed recovery-admission problem. SWAN [6] discusses managing the uncertainty of update ordering with capacity headroom. An up-to-date, systematic review of peer-reviewed work and of the current revision of [5] remains necessary before journal or conference submission.

## 3. Model and Admission Rules

We consider one resource with capacity C=100 Gbit/s and a one-second average-rate accounting interval. Continuing load B=57 Gbit/s and pending incremental load N=20 Gbit/s are fixed. The old-path rate O(t) is between zero and 38 Gbit/s. A sufficient conservative admission test for each interval is

**B + U(t) + N <= C,**

where U(t) is a justified upper bound on O(t). This arithmetic does not guarantee absence of subsecond bursts, buffer overflow or packet loss.

The three policies are:

- **Selected-path:** set the old claim to zero immediately after a new path is selected. This intentionally optimistic baseline may admit overlapping load.
- **Binary drain:** retain a 38 Gbit/s claim until complete drain is reported; then set it to zero.
- **Partial bound:** use a trusted interval-specific upper bound U(t), with 0 <= O(t) <= U(t) <= 38. This is an **oracle-quality information assumption**; the experiment does not implement a device measurement or evidence exchange.

Each policy sees the same old-load schedule in each case. Once the new demand is admitted, it remains admitted for the remainder of the horizon. In the experiment, admission decisions are instantaneous at step boundaries. There is no explicit command queue, packet queue, clock skew or resource contention feedback.

## 4. Methods

The discrete-time generator samples: old-path duration uniformly from integers 0..H, old-path offered rate uniformly from 1..38 Gbit/s, observation lag uniformly from 0..3 steps, and partial-bound slack uniformly from 0..(38 minus sampled old rate). Before drain is observed, the partial upper bound equals old rate plus slack; after observation, it is zero. Actual old contribution equals the sampled old rate for t < duration and zero thereafter. These assumptions deliberately make the bound valid.

We generate 1,000 cases for H=12 with Python `random.Random(2027)`, and evaluate all three policies for every case. Outcomes are (i) intervals where admitted total offered load exceeds C, (ii) cases with any such interval, (iii) cases in which the new demand is admitted by the horizon, (iv) cases never admitted, and (v) mean time to first admission **among admitted cases only**. Seeds 2028 and 2029 and H=24 provide sensitivity checks. Random draws are synthetic and do not represent a measured distribution of network faults.

**Reproducibility.** Reproduction code will be supplied through an anonymized artifact if permitted by the venue. The public author-identifying repository is intentionally not linked in this review copy. Run from the artifact root:

```sh
python3 -m unittest discover -s tests -t . -v
python3 -m research.summarize_timeline --seed 2027 --cases 1000 --steps 12 --output-dir results/research
python3 -m research.summarize_timeline --seed 2028 --cases 1000 --steps 12 --output-dir /tmp/research-2028
python3 -m research.summarize_timeline --seed 2029 --cases 1000 --steps 12 --output-dir /tmp/research-2029
python3 -m research.summarize_timeline --seed 2027 --cases 1000 --steps 24 --output-dir /tmp/research-24
```

The output includes raw scenario-by-interval CSV and an aggregate summary CSV. Results below were calculated from the committed algorithm, with independent local execution of the same scenario-generation and policy logic; CI artifacts provide an additional reproducibility route.

## 5. Results

**Table 1 — 1,000 cases, H=12, seed 2027.** The over-capacity count is a number of modeled one-second intervals, not lost packets.

| Policy | Over-capacity intervals | Cases with over-capacity | Cases admitted | Never admitted | Mean admission step, admitted only |
|---|---:|---:|---:|---:|---:|
| Selected-path | 2266 | 365 | 1000 | 0 | 0.0000 |
| Binary drain | 0 | 0 | 841 | 159 | 6.1034 |
| Partial bound | 0 | 0 | 878 | 122 | 4.4579 |

**Table 2 — Sensitivity checks (1,000 cases per configuration).** Each cell is cases with over-capacity / cases admitted.

| Seed | Horizon | Selected-path | Binary drain | Partial bound |
|---|---:|---:|---:|---:|
| 2027 | 12 | 365 / 1000 | 0 / 841 | 0 / 878 |
| 2028 | 12 | 379 / 1000 | 0 / 799 | 0 / 847 |
| 2029 | 12 | 378 / 1000 | 0 / 801 | 0 / 858 |
| 2027 | 24 | 377 / 1000 | 0 / 923 | 0 / 938 |

Within the 12-step default sample, the partial-bound policy admitted 37 more cases than binary drain. Among cases it admitted, its mean first-admission step was 4.4579 versus 6.1034 for binary drain. This conditional average must be interpreted alongside the different admission counts. Both conservative policies avoided over-capacity intervals **by construction of their valid bounds**. The selected-path baseline admitted all cases immediately, but produced over-capacity intervals whenever old residual traffic exceeded the available 23 Gbit/s headroom for the new demand.

The seed checks show the same qualitative ordering but are not a confidence interval for deployment risk. A longer horizon changes admission opportunity and the sampled old-path duration distribution simultaneously, so its figures are not a controlled time-horizon effect estimate.

## 6. Discussion

The experiment separates an optimistic admission rule from two conservative accounting rules. Its most important insight is epistemic: a path-selection acknowledgement is not, by itself, a residual-load upper bound. Binary drain avoids reliance on finer-grained evidence at the cost of delaying some feasible admissions. Partial bounds may recover some of that opportunity **only if** the upper bound is valid for the relevant interval and resource.

However, the assumed partial-bound oracle is the largest unresolved challenge. Obtaining a trustworthy bound would require specifying where observations originate, whether all relevant ingress paths and queued packets are covered, how stale measurements are handled, whether commands from earlier generations remain executable, and how clock and counter uncertainty affect the bound. The model tests none of these operational conditions. A proof that the arithmetic is safe when the bound is valid does not prove that such evidence can be obtained in practice.

## 7. Threats to Validity

**Construct validity:** Offered-rate exceedance is not packet loss or throughput degradation. One-second average rates do not bound microbursts. The model contains no byte-level queue, physical link, routing convergence, PCEP message exchange, or measured forwarding hardware.

**Internal validity:** The partial upper bound is derived from the same sampled true old rate used by the simulator. This is intentional oracle information and cannot serve as independent evidence of measurement accuracy. Binary drain also receives correct completion observations.

**External validity:** Uniform synthetic parameters are not an empirical distribution of recovery incidents. The topology is a single shared resource and one new admission; multiple competing demands, common links, duplicated traffic, repeated failures, and malicious or stale evidence are absent.

**Statistical validity:** Repeating pseudo-random seeds provides basic sensitivity checks but not a representative confidence interval for field operation. Differences in mean admission time are conditional on admission and should not be interpreted as unconditional latency improvement.

**Prior-art limitation:** The related-work discussion is selective. A systematic peer-reviewed literature search and independent PCE/TEAS review are required to assess novelty and proper publication venue.

## 8. Future Work

A next experiment should explicitly simulate a finite byte queue, variable service rate, bounded ingress bursts, delayed or reordered coordinator commands, incomplete ingress reports and stale drain observations. It should evaluate evidence production cost, false confidence, blocking duration and packet-level outcomes. Independent re-execution, multiple traffic distributions, paired comparisons with uncertainty estimates, and a real implementation or emulation environment would substantially strengthen the evidence. The research should also test whether the narrow question is better addressed within existing PCE recovery-admission work rather than as a separate protocol proposal.

## 9. Conclusion

A selected forwarding path and a safe old-path capacity release are different propositions. In a minimal reproducible model, immediate release can admit overlapping load beyond a resource's capacity, while full-drain and valid partial-bound accounting prevent modeled exceedance. Partial bounds improve admission opportunity under ideal evidence assumptions, but the experiment does not show that those assumptions hold in operational networks. The next research step is not stronger claims from the same toy model; it is measurement and validation of residual-load evidence under realistic recovery conditions.

## References

[1] Awduche et al., *RSVP-TE: Extensions to RSVP for LSP Tunnels*, RFC 3209, 2001. https://www.rfc-editor.org/rfc/rfc3209

[2] Crabbe et al., *PCEP Extensions for Stateful PCE*, RFC 8231, 2017. https://www.rfc-editor.org/rfc/rfc8231

[3] Crabbe et al., *Optimizations of Label Switched Path State Synchronization Procedures for a Stateful PCE*, RFC 8232, 2017. https://www.rfc-editor.org/rfc/rfc8232

[4] Kapıyoldaş, *Reusing Link Capacity after a Change of Traffic Engineering Coordinator*, individual Internet-Draft (not RFC), 2026. https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/

[5] Zhao and Zhang, *PCEP Recovery Admission* (individual Internet-Draft; version/status must be rechecked before submission). https://datatracker.ietf.org/doc/draft-zhao-pce-recovery-admission/

[6] Hong et al., *Achieving High Utilization with Software-Driven WAN*, ACM SIGCOMM, 2013. Bibliographic details and DOI to be verified against publisher record before submission.

---

**Submission checklist (not completed):** current-reference verification; independent literature/novelty review; reviewer feedback; stronger queue/evidence experiments; manuscript format for chosen venue; author approval; authorship and affiliation check. This manuscript is a **complete first draft**, not a claim of journal-ready experimental validation.

**Double-blind warning:** Reference [4] is public and can reveal author identity through its title; retain relevant self-citation in third person as required by the venue, but obtain a venue-specific anonymity assessment. This review copy still requires IEEE formatting, metadata scrubbing, and verified CI results before submission.
