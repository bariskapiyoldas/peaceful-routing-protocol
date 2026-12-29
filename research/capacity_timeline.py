"""Discrete-time, single-resource recovery experiment with a finite old-path queue.

Synthetic toy model: no physical packet simulation, PCEP, or measured throughput.
One step is one second and one load unit is Gbit/s averaged over that step.
"""
import argparse
import csv
import random
from pathlib import Path

CAPACITY = 100
BACKGROUND = 57
NEW = 20
OLD_LIMIT = 38
POLICIES = ("selected_path", "binary_drain", "partial_bound")


def simulate(seed, cases, steps):
    if cases < 1 or steps < 1:
        raise ValueError("cases and steps must be positive")
    rng = random.Random(seed)
    rows = []
    for case_id in range(cases):
        # Exogenous old-path offered rate and queue-drain schedule, shared by policies.
        old_steps = rng.randint(0, steps)
        old_rate = rng.randint(1, OLD_LIMIT)
        observation_lag = rng.randint(0, 3)
        # Independent upper-bound evidence may be conservative and delayed.
        upper_slack = rng.randint(0, OLD_LIMIT - old_rate)
        for policy in POLICIES:
            admitted = False
            for t in range(steps):
                old_actual = old_rate if t < old_steps else 0
                # Selected-path acknowledgement is available immediately.
                # Complete-drain observation arrives after old traffic ends + lag.
                drain_observed = t >= old_steps + observation_lag
                # This trusted observation is for the CURRENT interval only.
                # Before a complete drain report, it bounds old load by rate+slack.
                observed_upper = 0 if drain_observed else old_rate + upper_slack
                claim = (0 if policy == "selected_path" else
                         (0 if drain_observed else OLD_LIMIT) if policy == "binary_drain" else
                         observed_upper)
                if not admitted and BACKGROUND + NEW + claim <= CAPACITY:
                    admitted = True
                actual_total = BACKGROUND + old_actual + (NEW if admitted else 0)
                rows.append({
                    "case_id": case_id, "policy": policy, "second": t,
                    "old_steps": old_steps, "old_rate": old_rate,
                    "observation_lag": observation_lag, "upper_slack": upper_slack,
                    "old_actual": old_actual, "old_claim": claim,
                    "new_admitted": int(admitted), "actual_total": actual_total,
                    "over_capacity": int(actual_total > CAPACITY),
                })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--cases", type=int, default=1000)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--output", type=Path, default=Path("results/research-timeline.csv"))
    args = parser.parse_args()
    rows = simulate(args.seed, args.cases, args.steps)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for policy in POLICIES:
        subset = [r for r in rows if r["policy"] == policy]
        print(policy, "over_capacity_steps=", sum(r["over_capacity"] for r in subset),
              "admitted_cases=", len({r["case_id"] for r in subset if r["new_admitted"]}))


if __name__ == "__main__":
    main()
