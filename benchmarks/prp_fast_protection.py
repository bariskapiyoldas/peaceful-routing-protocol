"""Repeatable PRP control-decision microbenchmark (not forwarding latency).

Run: python3 -m benchmarks.prp_fast_protection
"""
import json
import statistics
from time import perf_counter_ns

from src.prp_fast_protection import FastProtection
from src.prp_multimetric import Link
from src.prp_transition import Flow


def sample(iterations=10000):
    if iterations < 100:
        raise ValueError("at least 100 iterations required")
    links = {(a, b): Link(a, b, 1000, 0, 10, 0, 1500)
             for a, b in (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))}
    engine = FastProtection(links)
    engine.register(Flow("flow", 100, ("a", "b", "d"), 1400))
    engine.arm("flow")
    elapsed = []
    for _ in range(iterations):
        t0 = perf_counter_ns()
        engine.trigger("flow", ("b", "d"))
        elapsed.append(perf_counter_ns() - t0)
    elapsed.sort()
    return {
        "operation": "cached local trigger decision",
        "iterations": iterations,
        "median_ns": int(statistics.median(elapsed)),
        "p95_ns": elapsed[int(0.95 * (iterations - 1))],
        "p99_ns": elapsed[int(0.99 * (iterations - 1))],
        "max_ns": elapsed[-1],
        "scope": "Python in-process control-decision only; not packet failover",
    }


if __name__ == "__main__":
    print(json.dumps(sample(), indent=2))
