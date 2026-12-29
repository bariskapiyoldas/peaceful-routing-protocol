# Technical appendix: admission invariant and counterexamples

## A. Scope and definitions

For a resource and an accounting interval t, let C be usable capacity, B(t) continuing load, N(t) proposed incremental load, and O(t) outstanding old contribution. Assume each is a nonnegative upper bound on *offered rate over the same interval* except O(t), which is the actual old contribution. Let U(t) be a defensible bound satisfying O(t) <= U(t). The admission condition is B(t)+U(t)+N(t) <= C. A zero U(t) requires evidence covering every relevant old contribution and pending action for that interval; a selected forwarding path alone does not establish it.

## B. Elementary safety proposition

**Proposition.** If (i) the continuing and new contributions do not exceed B(t) and N(t), (ii) O(t) <= U(t), (iii) all contributions are measured on the same resource, direction, traffic class and interval, and (iv) admission and reservation are serialized against competing operations, then admitting under B(t)+U(t)+N(t) <= C cannot produce an offered-rate sum above C in that interval.

**Proof.** Actual offered rate <= B(t)+O(t)+N(t) <= B(t)+U(t)+N(t) <= C. This proves only a bound on the *accounted interval's offered rate*, not queue occupancy, packet loss, delay, or shorter-timescale peaks. QED.

The result is a direct arithmetic invariant, **not a novel theorem**. The substantive research question is whether and how a system can establish trustworthy U(t) during coordinator recovery.

## C. Counterexample to selected-path-only release

Take C=100, B=57, N=20 and O=38 Gbit/s. If a selected-path report sets U=0, the admission check sees 77 <= 100. But the actual offered load can be 115 > 100. The report is consistent both with O=0 and O=38; therefore no rule using that report alone can distinguish these histories without additional assumptions.

## D. Counterexample to stale zero evidence

A report of O=0 from a previous generation, a different resource, or an interval before a delayed command takes effect is not a valid bound on the current O(t). Substituting it into the inequality violates assumption (ii). The queue experiment includes stale-zero as a deliberately invalid negative control. It does not show that any named PCEP implementation accepts such a report.

## E. Temporal limitation

A rate bound for a one-second interval does not imply a bound for every subsecond window. A backlog of Q bytes and an enforced service cap R bits/s can bound average transmitted residual rate over a T-second future interval by min(R, 8Q/T), provided no new injections, no replication, and the observation precedes the interval. This bound is not valid for an interval straddling the observation without accounting for earlier traffic. A real proof must state queue placement, clocks, traffic envelopes, control action order, and the measurement trust model.

## F. Research hypotheses requiring independent tests

- H1: A path-selection-only admission rule can produce offered-rate exceedance when old traffic persists (constructed counterexample).
- H2: Complete-drain gating is safe under complete and truthful drain evidence but can reduce admission opportunity.
- H3: Valid partial upper bounds can admit some additional feasible steps, but only when evidence accuracy, provenance, freshness and collection cost are justified.
- H4 (not yet tested): Realistic telemetry delays, sampling gaps and unobserved queues materially affect the practicality of H3.

## G. Reproducibility and interpretation

The current models are deterministic or seeded synthetic programs. No claim is made about empirical field prevalence, real router queue behavior, PCEP compliance, or a new protocol extension. Evidence that would change that status includes an independently validated emulator/hardware experiment, reproducible traffic traces, adversarial/stale evidence ablations, and systematic prior-art review.
