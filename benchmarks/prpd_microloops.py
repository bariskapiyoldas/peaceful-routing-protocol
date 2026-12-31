"""Transient loops after link failures, with and without the local delay.

    python3 -m benchmarks.prpd_microloops

Each router takes its own fixed 0 to 100 ms to program a newly computed table (slow and
fast routers); a precomputed alternate takes effect at once. Every 5 ms all pairs are followed
through the tables in effect at that moment. One unit is one looping pair for 5 ms.
"""
import random

from benchmarks.prpd_sim_scale import build

STEP = 0.005


def run(seed, local_delay, count=20, failures=8):
    net, links, rng = build(count, seed)
    lag = random.Random(seed * 7)
    live, pending = {r: {} for r in net.specs}, []
    net.start(hello=0.1, dead=0.6, local_delay=local_delay)
    speed = {r: lag.random() * 0.1 for r in net.specs}  # slow and fast routers
    for rid, router in net.routers.items():
        def install(fib, rid=rid):
            pending.append((net.now + speed[rid], rid, {c: dict(t) for c, t in fib.items()}))

        def repair(name, rid=rid, router=router, original=router._fast_reroute):
            original(name)  # the alternate is precomputed: it takes effect at once
            pending[:] = [p for p in pending if p[1] != rid]
            live[rid] = {c: dict(t) for c, t in router.fib.items()}

        router.install, router._fast_reroute = install, repair

    def settle(seconds):
        loops = lost = 0
        end = net.now + seconds
        while net.now < end:
            net.run(STEP, step=STEP)
            for item in sorted([p for p in pending if p[0] <= net.now], key=lambda p: p[0]):
                live[item[1]] = item[2]
                pending.remove(item)
            for a in net.routers:
                for b in net.routers:
                    if a != b:
                        outcome = follow(net, live, a, b)
                        loops += outcome == "loop"
                        lost += outcome == "lost"
        return loops, lost

    settle(1.0)
    total = [0, 0]
    chosen = rng.sample([l for l in links if abs(l[0] - l[1]) not in (1, count - 1)], failures)
    for a, b in chosen:
        net.cut(a, b, detected=True)
        loops, lost = settle(1.5)
        total[0] += loops
        total[1] += lost
        for x, y in ((a, b), (b, a)):  # repair the link and let the network settle
            net.links[(x, f"to{y}")]["cut"] = False
            net.routers[x].link_up(f"to{y}", net.now)
        settle(1.5)
    return total


def follow(net, live, a, b):
    """Where a packet goes under the tables in effect now."""
    prefix, node, seen = net.routers[b].prefixes[0], a, {a}
    while node != b:
        hops = live[node].get("balanced", {}).get(prefix, ())
        usable = [h for h in hops if not net.links[(node, h[1])]["cut"]]
        if not usable:
            return "lost"
        node = net.links[(node, usable[0][1])]["peer"]
        if node in seen:
            return "loop"
        seen.add(node)
    return "ok"


def main():
    totals = {}
    for delay in (0.0, 0.3):
        results = [run(seed, delay) for seed in range(1, 13)]
        totals[delay] = [sum(x) for x in zip(*results)]
        print(f"local_delay={delay * 1000:.0f} ms: looping pair-samples={totals[delay][0]} "
              f"unreachable pair-samples={totals[delay][1]}  per seed loops={[r[0] for r in results]}",
              flush=True)


if __name__ == "__main__":
    main()
