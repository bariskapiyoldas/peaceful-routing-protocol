"""Deterministic analytical counterfactuals for old-path capacity release.

Not a packet simulator or a measurement of actual throughput. All loads are
bounded offered rates (Gbit/s) on one resource for one fixed interval.
"""
import argparse
import csv
import random
from pathlib import Path

CAPACITY = 100.0
BACKGROUND = 57.0
NEW = 20.0
OLD_BOUND = 38.0
STRATEGIES = ("selected_path", "binary_drain", "partial_bound")


def evaluate(old_actual, residual_upper, drain_confirmed):
    """Evaluate three release rules against a known scenario's actual load."""
    if not (0 <= old_actual <= residual_upper <= OLD_BOUND):
        raise ValueError("Require 0 <= actual <= residual upper <= old bound")
    actual_total = BACKGROUND + NEW + old_actual
    bounds = {
        "selected_path": 0.0,  # deliberately unsafe baseline
        "binary_drain": 0.0 if drain_confirmed else OLD_BOUND,
        "partial_bound": residual_upper,
    }
    if drain_confirmed and old_actual != 0:
        raise ValueError("Drain confirmation inconsistent with actual residual")
    result = []
    for strategy in STRATEGIES:
        claimed = bounds[strategy]
        admitted = BACKGROUND + NEW + claimed <= CAPACITY
        result.append({
            "strategy": strategy,
            "actual_old": old_actual,
            "residual_upper": residual_upper,
            "drain_confirmed": int(drain_confirmed),
            "claimed_old": claimed,
            "admitted": int(admitted),
            "actual_total": actual_total,
            "unsafe_admission": int(admitted and actual_total > CAPACITY),
            "false_block": int(not admitted and actual_total <= CAPACITY),
        })
    return result


def scenarios(seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        # Synthetic upper bounds and actual rates, not observations from devices.
        upper = rng.randint(0, int(OLD_BOUND))
        actual = rng.randint(0, upper)
        # Zero residual is assumed proven only in a subset of zero-load cases.
        confirmed = actual == 0 and rng.choice((False, True))
        yield actual, upper, confirmed


def run(seed, count):
    if count < 1:
        raise ValueError("count must be positive")
    rows = []
    for case_id, (actual, upper, confirmed) in enumerate(scenarios(seed, count)):
        for row in evaluate(actual, upper, confirmed):
            rows.append({"case_id": case_id, **row})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--cases", type=int, default=1000)
    parser.add_argument("--output", type=Path, default=Path("results/research-capacity-baselines.csv"))
    args = parser.parse_args()
    rows = run(args.seed, args.cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for strategy in STRATEGIES:
        subset = [row for row in rows if row["strategy"] == strategy]
        print(strategy, "admitted=", sum(r["admitted"] for r in subset),
              "unsafe=", sum(r["unsafe_admission"] for r in subset),
              "false_block=", sum(r["false_block"] for r in subset))


if __name__ == "__main__":
    main()
