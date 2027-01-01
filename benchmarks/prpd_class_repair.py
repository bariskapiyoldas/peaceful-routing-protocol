"""Paired single-link failures using the unmodified PRP-08 routing engine."""
import csv
import random
import sys
from itertools import product

from prpd.diagnostics import inspect_paths
from prpd.metrics import CLASSES
from prpd.sim import Network

NODES = range(1, 9)
RING = [(r, r % 8 + 1) for r in NODES]
CHORDS = [(1, 5), (2, 6), (3, 7), (4, 8)]
STEP_MS = 5
SAMPLES = 200


def build(seed, delay):
    net = Network(seed)
    rng = random.Random(seed)
    for r in NODES:
        net.router(r)
    for a, b in RING + CHORDS:
        net.link(a, b, delay_us=rng.choice((500, 1000, 2000, 4000)),
                 bandwidth=rng.choice((100_000, 1_000_000)))
    net.start(hello=0.1, dead=0.6, local_delay=delay / 1000)
    net.run(1.5, step=STEP_MS / 1000)
    return net


def snapshot(fib):
    return {cls: dict(table) for cls, table in fib.items()}


def assess(net, live, cls):
    loops, drops, worst, branching = set(), set(), 0, 0
    for dst in NODES:
        prefix = net.routers[dst].prefixes[0]
        graph = {}
        for r in NODES:
            edges = []
            for _, interface in live[r][cls].get(prefix, ()):
                link = net.links[r, interface]
                edges.append(None if link["cut"] else
                             (link["peer"], round(link["delay"] * 1_000_000)))
            graph[r] = edges
            branching += len(edges) > 1
        for src in NODES:
            if src == dst:
                continue
            result = inspect_paths(graph, src, dst)
            if result.loop:
                loops.add((src, dst))
            if result.unreachable:
                drops.add((src, dst))
            worst = max(worst, result.longest_us or 0)
    return loops, drops, worst, branching


def run(seed, cut, lfa, delay):
    net = build(seed, delay)
    rng = random.Random(1000 + seed)
    lag = {r: rng.randint(1, 20) * STEP_MS / 1000 for r in NODES}
    live = {r: snapshot(router.fib) for r, router in net.routers.items()}
    pending = {}
    for cls in CLASSES:
        if any(assess(net, live, cls)[:2]):
            raise RuntimeError("Incomplete warm-up")
    for r, router in net.routers.items():
        def install(fib, r=r):
            pending[r] = (net.now + lag[r], snapshot(fib))
        router.install = install
    # Only the failed endpoints invoke immediate repair on this detected cut.
    # Keep surviving ECMP next hops in both controls.
    for r in cut:
        if not lfa:
            net.routers[r].backup.clear()
    net.cut(*cut, detected=True)
    for r in cut:
        pending.pop(r, None)
        live[r] = snapshot(net.routers[r].fib)

    totals = {c: dict(loop_samples=0, dead_samples=0, max_loop_ms=0,
                      max_dead_ms=0, worst_success_us=0, ecmp_samples=0) for c in CLASSES}
    streak = {}
    changed = True
    for sample in range(SAMPLES):
        if sample:
            net.run(STEP_MS / 1000, step=STEP_MS / 1000)
        for r, (due, fib) in list(pending.items()):
            if due <= net.now + 1e-9:
                live[r] = fib
                del pending[r]
                changed = True
        if changed:
            states = {c: assess(net, live, c) for c in CLASSES}
            changed = False
        for cls, (loops, drops, worst, branching) in states.items():
            row = totals[cls]
            row["worst_success_us"] = max(row["worst_success_us"], worst)
            row["ecmp_samples"] += branching
            for name, pairs in (("loop", loops), ("dead", drops)):
                row[name + "_samples"] += len(pairs)
                prev = streak.get((cls, name), {})
                active = {p: prev.get(p, 0) + STEP_MS for p in pairs}
                streak[cls, name] = active
                key = "max_" + name + "_ms"
                row[key] = max(row[key], max(active.values(), default=0))
    for cls in CLASSES:
        loops, drops, _, _ = states[cls]
        yield dict(seed=seed, cut=f"{cut[0]}-{cut[1]}", lfa=int(lfa), delay_ms=delay,
                   traffic_class=cls, **totals[cls], final_affected=len(loops | drops))


def matrix():
    for seed, cut, lfa, delay in product(range(1, 5), ((1, 5), (2, 3)),
                                         (False, True), (0, 300)):
        yield from run(seed, cut, lfa, delay)


if __name__ == "__main__":
    writer = None
    for record in matrix():
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=list(record), lineterminator="\n")
            writer.writeheader()
        writer.writerow(record)
