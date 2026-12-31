"""Protocol convergence on larger simulated topologies, with loss and link failures.

    python3 -m benchmarks.prpd_sim_scale 20 50 100

Ring plus random chords (average degree 4). Times are virtual; wall time shows cost.
Every ordered pair is followed hop by hop to find loops and black holes.
"""
import random
import sys
import time

from prpd.sim import Network

LOSS = 0.02


def build(count, seed):
    rng = random.Random(seed)
    net = Network(seed)
    for r in range(1, count + 1):
        net.router(r)
    links = {(r, r + 1) for r in range(1, count)} | {(1, count)}
    while len(links) < 2 * count:
        a, b = rng.sample(range(1, count + 1), 2)
        links.add((min(a, b), max(a, b)))
    for a, b in sorted(links):
        net.link(a, b, delay_us=rng.randrange(200, 5000))
    return net, sorted(links), rng


def broken_pairs(net):
    bad = 0
    for a in net.routers:
        for b in net.routers:
            if a != b:
                try:
                    net.path(a, b)
                except (LookupError, RuntimeError):
                    bad += 1
    return bad


def until_whole(net, limit=30.0):
    start = net.now
    while net.now - start < limit:
        net.run(0.1, step=0.01)
        if not broken_pairs(net):
            return round(net.now - start, 1)
    return None


def main(count, seed=1):
    wall = time.time()
    net, links, rng = build(count, seed)
    net.start(hello=0.1, dead=0.6)
    for link in net.links.values():
        link["loss"] = LOSS
    start = until_whole(net, 60)
    net.run(3, step=0.01)
    recoveries = []
    for a, b in rng.sample([l for l in links if abs(l[0] - l[1]) not in (1, count - 1)], 5):
        net.cut(a, b, detected=False)   # silent failure: only HELLO timeout sees it
        net.run(0.3, step=0.01)
        recoveries.append(until_whole(net))
        net.run(1, step=0.01)
    stats = {k: sum(r.stats[k] for r in net.routers.values()) for k in ("rate_limited", "deferred")}
    print(f"routers={count:4} links={len(links):4} loss={LOSS:.0%} full reachability after {start} s; "
          f"after silent failures {recoveries} s (+0.3); broken pairs now {broken_pairs(net)}; "
          f"rate_limited={stats['rate_limited']} deferred={stats['deferred']} wall={time.time() - wall:.0f} s",
          flush=True)


if __name__ == "__main__":
    for n in map(int, sys.argv[1:] or ("20", "50", "100")):
        main(n)
