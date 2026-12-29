"""Reproducible aggregate tables from the synthetic timeline experiment."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

from research.capacity_timeline import POLICIES, simulate


def summarize(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["policy"]].append(row)
    result = []
    for policy in POLICIES:
        group = grouped[policy]
        cases = sorted({r["case_id"] for r in group})
        first_admission = []
        blocked = 0
        for case in cases:
            times = [r["second"] for r in group if r["case_id"] == case and r["new_admitted"]]
            if times:
                first_admission.append(min(times))
            else:
                blocked += 1
        result.append({
            "policy": policy,
            "cases": len(cases),
            "over_capacity_intervals": sum(r["over_capacity"] for r in group),
            "cases_with_over_capacity": len({r["case_id"] for r in group if r["over_capacity"]}),
            "admitted_cases": len(first_admission),
            "never_admitted_cases": blocked,
            "mean_first_admission_second": (
                f"{sum(first_admission) / len(first_admission):.4f}"
                if first_admission else "NA"
            ),
        })
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--cases", type=int, default=1000)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--output-dir", type=Path, default=Path("results/research"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = simulate(args.seed, args.cases, args.steps)
    summary = summarize(rows)
    for filename, data in (("timeline-raw.csv", rows), ("timeline-summary.csv", summary)):
        with (args.output_dir / filename).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
    for item in summary:
        print(item)


if __name__ == "__main__":
    main()
