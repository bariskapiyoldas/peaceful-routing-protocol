"""Generate a peer-review-safe evidence report from actual simulator output.

No fixed numbers are embedded: all metrics are computed at runtime.
"""
import argparse
import csv
import json
from pathlib import Path

from research.capacity_timeline import simulate
from research.summarize_timeline import summarize


def report(seed=2027, cases=1000, steps=12):
    rows = simulate(seed, cases, steps)
    summary = summarize(rows)
    by_policy = {item["policy"]: item for item in summary}
    assert len(rows) == cases * steps * 3
    assert all(item["cases"] == cases for item in summary)
    assert all(item["over_capacity_intervals"] == 0 for item in summary[1:])
    assert by_policy["selected_path"]["admitted_cases"] == cases
    assert by_policy["partial_bound"]["admitted_cases"] >= by_policy["binary_drain"]["admitted_cases"]
    return {"seed": seed, "cases": cases, "steps": steps, "summary": summary}


def markdown(reports):
    lines = ["# Recomputed model results", "",
             "Synthetic offered-rate model, **not measured network performance**.",
             "Partial-bound observations are assumed correct (oracle).", ""]
    for r in reports:
        lines += [f"## Seed {r['seed']}, horizon {r['steps']}, {r['cases']} cases", "",
                  "| Policy | Over-capacity intervals | Cases with over-capacity | Admitted | Never admitted | Mean admission step (conditional) |",
                  "|---|---:|---:|---:|---:|---:|"]
        for s in r["summary"]:
            lines.append(f"| {s['policy']} | {s['over_capacity_intervals']} | {s['cases_with_over_capacity']} | {s['admitted_cases']} | {s['never_admitted_cases']} | {s['mean_first_admission_second']} |")
        lines.append("")
    lines += ["## Interpretation", "",
              "The selected-path policy intentionally drops the old claim immediately.",
              "The two conservative policies are safe under the assumed truthful bounds;",
              "this is a model invariant, not independent empirical validation.",
              "The simulation draws are arbitrary and do not support field-risk estimates.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("results/research"))
    args = parser.parse_args()
    configs = [(2027, 1000, 12), (2028, 1000, 12),
               (2029, 1000, 12), (2027, 1000, 24)]
    reports = [report(*cfg) for cfg in configs]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "verified-results.json").write_text(
        json.dumps(reports, indent=2) + "\n", encoding="utf-8")
    (args.output_dir / "verified-results.md").write_text(
        markdown(reports), encoding="utf-8")
    print(markdown(reports))


if __name__ == "__main__":
    main()
