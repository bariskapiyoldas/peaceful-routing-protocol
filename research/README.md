# Capacity baseline experiment — analytical prototype

This is a **deterministic bounded-rate counterfactual**, not a network simulator, empirical throughput study, or evidence that any PCEP implementation behaves this way.

Run from the repository root:

```sh
python3 -m unittest tests.test_research_capacity -v
python3 -m research.capacity_baselines --seed 2027 --cases 1000 --output /tmp/capacity-baselines.csv
```

One resource has capacity 100 Gbit/s, background 57 Gbit/s, new demand 20 Gbit/s, and old claim up to 38 Gbit/s. Each case samples an upper bound for old residual rate and an actual rate no greater than that bound. All rates apply to the **same fixed accounting interval**. We do not model queues, burst timing, packet loss, topology, actual devices or correlated observations.

Three rules: `selected_path` releases the entire old claim on path selection (an intentionally unsafe baseline); `binary_drain` retains the original 38 Gbit/s until independent complete-drain confirmation; `partial_bound` uses a *trusted* upper bound on the old residual contribution. The partial upper bound is assumed given and valid; this experiment **does not establish how a network obtains it**.

`unsafe_admission` means the rule admitted even though synthetic actual total exceeds capacity. `false_block` means it refused although synthetic actual total is within capacity. The output is not a statistical estimate of production incidence; the synthetic sampling distribution is arbitrary. The partial-bound rule's safety follows from the assumption that the upper bound dominates actual old load, so its success here is an internal consistency check, **not independent validation**.

Next: introduce time-dependent packet/queue dynamics, command delays, and a measurement process that can be wrong or stale. Use common seeds across strategies and quantify uncertainty before drawing publishable conclusions.
