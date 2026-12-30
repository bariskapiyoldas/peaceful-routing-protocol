"""Small, deterministic comparison on two ingress demands and a shared bottleneck."""
from collections import Counter
from dataclasses import replace
from itertools import product
from time import perf_counter_ns
import sys

from prp_selection import Demand, Link, edges, select


def scenario(x, y, background, delay, loss):
    demands = tuple(Demand(i, i-1, rate, 1450, 50, ((i, i+2, 6), (i, 5, 6)),
                           (i, i+2, 6), 0) for i, rate in enumerate((x, y), 1))
    links = {}
    for d in demands:
        for path in d.paths:
            for u, v in edges(path):
                shared = v == 6 and u == 5
                private = v == 6 and u != 5
                links[u, v] = Link(u, v, 100, background if shared else 40 if private else 0,
                                   1500, delay if shared else 10000 if private else 100,
                                   loss if shared else 0, 1)
    return links, demands


def metrics(links, ds, paths):
    load = {e: l.background for e, l in links.items()}
    latency = 0
    for d, path in zip(ds, paths):
        for e in edges(path):
            load[e] += d.rate
            latency += links[e].delay_us
    return max(load.values()), latency, sum(p != d.active for d,p in zip(ds, paths))


def choose(method, links, ds):
    if method == 'PRP':
        for r in range(1, 9):
            ds = select(r, r-1, [replace(e, sample_round=r) for e in links.values()],
                        ds, settled=True)
        return tuple(d.active for d in sorted(ds, key=lambda d: d.identifier))
    if method == 'Central':
        return min(product(*(d.paths for d in ds)), key=lambda p: metrics(links, ds, p))
    paths = []
    for d in ds:
        choices = d.paths
        if method == 'CSPF':
            # Each ingress sees the initial assignment and tests its own move alone.
            choices = [p for p in choices if metrics(links, ds, tuple(
                p if o == d else o.active for o in ds))[0] <= 100]
        paths.append(min(choices, key=lambda p: sum(links[e].delay_us for e in edges(p))))
    return tuple(paths)


def benchmark():
    totals, ns = {}, Counter()
    for args in product(range(10, 61, 10), range(10, 61, 10),
                        range(0, 81, 20), (1000, 12000), (0, 50000)):
        links, ds = scenario(*args)
        for method in ('SPF', 'CSPF', 'Central', 'PRP'):
            start = perf_counter_ns()
            paths = choose(method, links, ds)
            ns[method] += perf_counter_ns() - start
            peak, latency, moves = metrics(links, ds, paths)
            row = totals.setdefault(method, Counter())
            row.update(cases=1, overload=int(peak > 100), peak=peak,
                       delay=latency, moves=moves)
    return totals, ns


if __name__ == '__main__':
    totals, ns = benchmark()
    for method, row in totals.items():
        n = row['cases']
        print(method, n, row['overload'], round(row['peak']/n, 2),
              round(row['delay']/n/2, 2), row['moves'],
              f"{ns[method]/n/1000:.1f} us/case" if '--time' in sys.argv else '')
