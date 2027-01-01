"""Single-process measurements for the nine-router fixture."""
import csv
import gc
import sys
import tracemalloc
from time import process_time_ns

from benchmarks.prp_spf_stress import trial


def measure(repeat, mode, memory):
    gc.collect()
    if memory:
        tracemalloc.start()
    start = process_time_ns()
    result = trial("mesh", 25, 1, 10, 5, 1, mode)
    elapsed = process_time_ns() - start
    if memory:
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    return dict(repeat=repeat, standby=mode, cpu_ms="" if memory else round(elapsed / 1e6, 3),
                python_peak_bytes=peak if memory else "", advanced=result["advanced"])


if __name__ == "__main__":
    for mode in (0, 1):
        measure(0, mode, False)
    rows = [measure(i, mode, memory) for memory in (False, True)
            for i in range(1, 7) for mode in ((0, 1) if i % 2 else (1, 0))]
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
