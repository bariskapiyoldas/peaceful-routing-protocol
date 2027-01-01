"""Aggregate the three original exit studies without pooling configurations."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys

RESULTS = Path(__file__).resolve().parents[1] / "results"


def summarize():
    for study in ("lab", "timers", "events"):
        trials = defaultdict(dict)
        with (RESULTS / f"prp-exit-{study}.csv").open(newline="") as stream:
            for row in csv.DictReader(stream):
                mode = row["mode"]
                build = row.get("frr", "none" if mode == "prp" else "stock")
                group = (row.get("event", "exit-link"), build, mode)
                rep = int(row["rep"])
                if rep in trials[group] or not 0 <= int(row["lost"]) <= int(row["sent"]):
                    raise ValueError((group, rep))
                trials[group][rep] = row
        for (event, build, mode), samples in sorted(trials.items()):
            n = len(samples)
            if set(samples) != set(range(n)):
                raise ValueError("nonconsecutive repetitions")
            times = [float(row["recovery_ms"]) for row in samples.values()]
            yield (study, event, build, mode, n, min(times), round(median(times), 4), max(times),
                   round(median(float(row["cut_ms"]) for row in samples.values()), 4),
                   median(int(row["lost"]) for row in samples.values()))


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("study event build mode n min_ms median_ms max_ms median_cut_ms median_missing".split())
    writer.writerows(summarize())
