"""Compare ordered FIB updates (after RFC 6976) with PRP's local delay.

    python3 -m benchmarks.prp_ordered_fib > results/prp-ordered-fib.csv

Same topologies, failures, programming lags and observer as prpd_microloops.
The ordered arm holds each router's new table until rank * HOLD after the
failure. The rank is the height of the router's subtree in the forwarding
trees that cross the failed link: routers farthest from the failure change
first. This is a model of the ordering rule only. It computes ranks from a
global view, has no completion messages and covers loss of a single link.

Two scenarios are measured. In "failure" the link stops forwarding at once and
PRP's precomputed alternates, which do not cover every destination, protect
it. In "maintenance" the routers withdraw the link but it keeps forwarding
until every table is installed, the planned change that ordering suits best.
"""
import argparse
import random

from benchmarks.prpd_microloops import STEP, follow
from benchmarks.prpd_sim_scale import build

SLOWEST = 0.1          # every router programs a table within this time
HOLD = 0.1 + 2 * STEP  # one rank: programming bound plus observation margin
ARMS = (("none", 0.0, False), ("local_delay", 0.3, False),
        ("ordered", 0.0, True), ("ordered_and_delay", 0.3, True))


def ranks(net, live, failed):
    """Rank of each router for the loss of the link `failed` = (a, b)."""
    a, b = failed
    result = {r: 0 for r in net.specs}
    for destination in net.specs:
        prefix = net.routers[destination].prefixes[0]
        children = {r: set() for r in net.specs}
        parents = {}
        for node in net.specs:
            if node == destination:
                continue
            for hop in live[node].get("balanced", {}).get(prefix, ()):
                peer = net.links[(node, hop[1])]["peer"]
                children[peer].add(node)
                parents.setdefault(node, set()).add(peer)
        # Routers with a branch towards the destination that uses the failed link.
        affected = {x for x, y in ((a, b), (b, a)) if y in parents.get(x, ())}
        queue = list(affected)
        while queue:
            for child in children[queue.pop()]:
                if child not in affected:
                    affected.add(child)
                    queue.append(child)
        heights = {}

        def height(node, path=()):
            if node not in heights:
                below = [1 + height(c, path + (node,))
                         for c in children[node] if c not in path]
                heights[node] = max(below, default=0)
            return heights[node]

        for node in affected:
            result[node] = max(result[node], height(node))
    return result


def follow_planned(net, live, a, b):
    """As `follow`, but a withdrawn link still carries packets."""
    prefix, node, seen = net.routers[b].prefixes[0], a, {a}
    while node != b:
        hops = live[node].get("balanced", {}).get(prefix, ())
        if not hops:
            return "lost"
        node = net.links[(node, hops[0][1])]["peer"]
        if node in seen:
            return "loop"
        seen.add(node)
    return "ok"


def run(seed, local_delay, ordered, planned, count=20, failures=8):
    net, links, rng = build(count, seed)
    lag = random.Random(seed * 7)
    live, pending = {r: {} for r in net.specs}, []
    order = {"start": 0.0, "rank": {}}
    net.start(hello=0.1, dead=0.6, local_delay=local_delay)
    speed = {r: lag.random() * SLOWEST for r in net.specs}
    for rid, router in net.routers.items():
        def install(fib, rid=rid):
            due = max(net.now, order["start"] + order["rank"].get(rid, 0) * HOLD)
            pending[:] = [p for p in pending if p[1] != rid or p[0] <= net.now]
            pending.append((due + speed[rid], rid,
                            {c: dict(t) for c, t in fib.items()}))

        def repair(name, rid=rid, router=router, original=router._fast_reroute,
                   install=install):
            original(name)
            if planned:  # Nothing is broken yet: the change waits its turn.
                install(router.fib)
                return
            pending[:] = [p for p in pending if p[1] != rid]
            live[rid] = {c: dict(t) for c, t in router.fib.items()}

        router.install, router._fast_reroute = install, repair

    def settle(seconds, observe=follow):
        loops = lost = 0
        last_loop = None
        start, end = net.now, net.now + seconds
        while net.now < end:
            net.run(STEP, step=STEP)
            for item in sorted([p for p in pending if p[0] <= net.now],
                               key=lambda p: p[0]):
                live[item[1]] = item[2]
                pending.remove(item)
            for a in net.routers:
                for b in net.routers:
                    if a != b:
                        outcome = observe(net, live, a, b)
                        loops += outcome == "loop"
                        lost += outcome == "lost"
                        if outcome != "ok":
                            last_loop = net.now - start
        return loops, lost, last_loop or 0.0

    settle(1.0)
    loops = lost = stale = 0
    slowest = 0.0
    top = 0
    chosen = rng.sample([l for l in links if abs(l[0] - l[1]) not in (1, count - 1)],
                        failures)
    for a, b in chosen:
        rank = ranks(net, live, (a, b)) if ordered else {}
        top = max([top, *rank.values()])
        order.update(start=net.now, rank=rank)
        net.cut(a, b, detected=True)
        window = 1.5 + max(rank.values(), default=0) * HOLD
        new_loops, new_lost, healed = settle(
            window, follow_planned if planned else follow)
        # The link must be unused once the window ends, in either scenario.
        stale += sum(
            1 for node in net.specs for hops in live[node].get("balanced", {}).values()
            if any(net.links[(node, h[1])]["cut"] for h in hops[:1]))
        loops, lost, slowest = loops + new_loops, lost + new_lost, max(slowest, healed)
        order.update(start=0.0, rank={})
        for x, y in ((a, b), (b, a)):
            net.links[(x, f"to{y}")]["cut"] = False
            net.routers[x].link_up(f"to{y}", net.now)
        settle(1.5)
    return {"loops": loops, "unreachable": lost,
            "healed_ms": round(slowest * 1000), "max_rank": top, "stale": stale}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=12)
    parser.add_argument("--scenario", choices=("failure", "maintenance"), action="append")
    args = parser.parse_args()
    print("scenario,arm,seed,loops,unreachable,healed_ms,max_rank,stale", flush=True)
    for scenario in args.scenario or ("failure", "maintenance"):
        for name, delay, ordered in ARMS:
            for seed in range(1, args.seeds + 1):
                row = run(seed, delay, ordered, scenario == "maintenance")
                print(scenario, name, seed, *row.values(), sep=",", flush=True)


if __name__ == "__main__":
    main()
