"""Does load-dependent cost oscillate? Fixed demands on the deterministic simulator.

    python3 -m benchmarks.prpd_stability

Utilization is computed from the installed routes and fed back every 5 s, as the
daemon does. Equal-cost paths share a demand equally.
"""
from prpd.sim import Network

SAMPLE, DURATION = 5.0, 600.0


def carried(net, src, dst):
    """Fraction of one demand on every directed link, splitting over equal-cost hops."""
    prefix, shares, todo = net.routers[dst].prefixes[0], {}, [(src, 1.0, 0)]
    while todo:
        node, share, depth = todo.pop()
        if node == dst or depth > 32:
            continue
        hops = net.routers[node].fib.get("balanced", {}).get(prefix, ())
        for _, name in hops:
            shares[(node, name)] = shares.get((node, name), 0) + share / len(hops)
            todo.append((net.links[(node, name)]["peer"], share / len(hops), depth + 1))
    return shares


def run(demand, second_path_delay=1000, duration=DURATION, **options):
    """Two paths from router 1 to router 4, links of 1 Gbit/s, one demand in Mbit/s."""
    net = Network()
    for r in (1, 2, 3, 4):
        net.router(r)
    net.link(1, 2), net.link(2, 4)
    net.link(1, 3, delay_us=second_path_delay), net.link(3, 4, delay_us=second_path_delay)
    net.start(hello=1.0, dead=4.0, jitter=lambda: 0.0, **options)
    net.run(8, step=0.05)
    previous, changes, peak = None, [], 0.0
    start = net.now
    while net.now - start < duration:
        load = {k: share * demand for k, share in carried(net, 1, 4).items()}
        first = tuple(sorted(h[1] for h in net.routers[1].fib["balanced"][net.routers[4].prefixes[0]]))
        if previous is not None and first != previous:
            changes.append(round(net.now - start))
        previous = first
        for rid, router in net.routers.items():
            for name, itf in router.interfaces.items():
                use = load.get((rid, name), 0) / (itf.bandwidth_kbps / 1000)
                peak = max(peak, use)
                router.set_utilization(name, use, net.now)
        net.run(SAMPLE, step=0.05)
    return changes


def main():
    for title, options in (("load metric on", {"load_metric": True}), ("load metric off (default)", {})):
        for demand, delay in ((800, 1300), (800, 1000), (1500, 1300), (1100, 1300)):
            changes = run(demand, delay, **options)
            late = sum(1 for t in changes if t > DURATION / 2)
            print(f"{title:28} demand={demand} Mbit/s path2_delay={delay}us  route changes in "
                  f"{int(DURATION)} s: {len(changes):3}  in last half: {late}")


if __name__ == "__main__":
    main()
