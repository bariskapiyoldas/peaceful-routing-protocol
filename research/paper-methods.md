# Methods — initial synthetic timeline comparison

> Historical method note, written before results were generated. Its Results section was not completed here.

## Study design

This exploratory study compares three admission rules for a **single resource** under a fixed background load. Capacity is 100 Gbit/s, background is 57 Gbit/s, the pending new demand is 20 Gbit/s, and the old contribution is bounded by 38 Gbit/s. A discrete time step represents one second of average offered load. The selected-path rule releases the old claim immediately; binary drain waits for an observed completion; partial-bound uses a trusted per-interval upper bound.

The scenario generator samples the old contribution's duration uniformly from 0 to the simulation horizon (inclusive), old rate uniformly from 1 to 38 Gbit/s, drain-observation lag from 0 to 3 seconds, and bound slack from 0 to 38 minus the sampled rate. All three policies receive the same exogenous traffic trace for each case. Randomness uses Python's `random.Random(seed)`; default seed 2027, 1,000 cases, 12 steps.

## Outcomes

Primary: number of resource-time intervals in which admitted offered load exceeds capacity, and number of cases with at least one such interval. Secondary: number of cases admitting the new demand within the horizon, number never admitting, and mean time to first admission **conditional on admission**. The conditional mean is not directly comparable without the never-admitted count.

## Reproduction

```sh
python3 -m unittest discover -s tests -t . -v
python3 -m research.summarize_timeline --seed 2027 --cases 1000 --steps 12 --output-dir results/research
```

The CI workflow runs this command and publishes `timeline-raw.csv` and `timeline-summary.csv` as downloadable artifacts. These files are generated, not claimed to be real-world observations.

## Validity limits

This is a deliberately simplified analytical time series, not a packet/queue simulator. The residual old load is exogenous, constant until its sampled end, and independent of admission. No queue sizes in bytes, microbursts, burst envelopes, link-sharing correlations, clock skew, adversarial evidence, or real PCEP operations are represented. The partial-bound rule assumes **oracle-quality evidence** and its validity is not established by the experiment. Synthetic case frequencies do not estimate deployment risk. No peer review or external validation has been performed.

## Results

**Pending generated artifacts and independent review.** Do not fill this section with invented measurements. Report exact CSV aggregates, horizon sensitivity, and uncertainty across independent seeds before drawing substantive conclusions.
