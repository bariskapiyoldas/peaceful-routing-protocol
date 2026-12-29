"""Paired comparison of synthetic recovery policies with uncertainty summaries.

Confidence intervals describe variability under the *chosen synthetic generator*
only; they do not estimate operational network failure rates.
"""
import argparse
import csv
import math
from pathlib import Path
from research.capacity_timeline import simulate

POLICIES = ("selected_path", "binary_drain", "partial_bound")


def analyze(seed=2027, cases=1000, steps=12):
    rows = simulate(seed, cases, steps)
    records = {}
    for row in rows:
        key = (row["case_id"], row["policy"])
        item = records.setdefault(key, {"over": 0, "admit": 0, "first": None})
        item["over"] = max(item["over"], row["over_capacity"])
        if row["new_admitted"]:
            item["admit"] = 1
            if item["first"] is None:
                item["first"] = row["second"]
    result = []
    for policy in POLICIES:
        outcomes = [records[(i, policy)] for i in range(cases)]
        for metric in ("over", "admit"):
            values = [r[metric] for r in outcomes]
            p = sum(values) / cases
            # Wilson score interval; meaningful only for this synthetic sampling scheme.
            z = 1.96
            denom = 1 + z*z/cases
            center = (p + z*z/(2*cases)) / denom
            margin = z*math.sqrt((p*(1-p)+z*z/(4*cases))/cases)/denom
            result.append(dict(seed=seed, cases=cases, steps=steps, policy=policy,
                               metric=metric, count=sum(values), proportion=f"{p:.5f}",
                               wilson_low=f"{center-margin:.5f}",
                               wilson_high=f"{center+margin:.5f}"))
    # Paired difference: both policies receive identical scenarios.
    for a, b in (("partial_bound", "binary_drain"),
                 ("binary_drain", "selected_path")):
        diffs = [records[(i, a)]["admit"]-records[(i, b)]["admit"]
                 for i in range(cases)]
        mean = sum(diffs)/cases
        variance = sum((d-mean)**2 for d in diffs)/(cases-1) if cases>1 else 0
        margin = 1.96*math.sqrt(variance/cases)
        result.append(dict(seed=seed, cases=cases, steps=steps, policy=f"{a} minus {b}",
                           metric="paired_admission_difference", count=sum(diffs),
                           proportion=f"{mean:.5f}",
                           wilson_low=f"{mean-margin:.5f}",
                           wilson_high=f"{mean+margin:.5f}"))
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("results/research/paired-comparisons.csv"))
    args=p.parse_args()
    rows=[]
    for seed in (2027,2028,2029):
        rows.extend(analyze(seed))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(row)


if __name__=="__main__":
    main()
