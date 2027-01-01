"""Controlled two-path routing study. No changes to the PRP implementation."""
import csv
import sys
from itertools import groupby

from prpd.sim import Network

CAPACITY = 1000  # Mbit/s per path
STEP = 5
SAMPLES = 120
DEMANDS = (400, 600, 800)
PATTERNS = ("quiet", "busy_a", "busy_b", "swap", "bursts")
POLICIES = ("fixed_a", "fixed_b", "saturation", "fit", "prp_default", "prp_load")


def background(pattern, i):
    if pattern == "quiet":
        return (0, 0)
    if pattern == "busy_a":
        return (500, 0)
    if pattern == "busy_b":
        return (0, 500)
    if pattern == "swap":
        return (500, 0) if i < SAMPLES // 2 else (0, 500)
    if pattern == "bursts":
        return (500, 0) if (i // 2) % 2 == 0 else (0, 500)
    raise ValueError(pattern)


def network(load):
    net = Network()
    for rid in range(1, 5):
        net.router(rid)
    for via, delay in ((2, 1000), (3, 1300)):
        net.link(1, via, delay_us=delay)
        net.link(via, 4, delay_us=delay)
    net.start(hello=1.0, dead=4.0, jitter=lambda: 0.0, load_metric=load)
    net.run(8, step=0.05)
    return net


def fit(current, offered, demand):
    """Use the last sample and known flow rate. No prediction of the next sample."""
    other = 1 - current
    if offered[current] > CAPACITY and offered[other] + demand <= CAPACITY:
        return other
    return current


def trace(pattern, demand, policy):
    if policy not in POLICIES:
        raise ValueError(policy)
    net = network(policy == "prp_load") if policy.startswith("prp_") else None
    path = int(policy == "fixed_b")
    for i in range(SAMPLES):
        if net:
            route = net.path(1, 4, cls="balanced")
            if route not in ([1, 2, 4], [1, 3, 4]):
                raise ValueError(route)
            path = route[1] - 2
        offered = list(background(pattern, i))
        offered[path] += demand
        yield path, max(0, max(offered) - CAPACITY)
        if policy == "saturation" and offered[path] >= CAPACITY and offered[1 - path] < CAPACITY:
            path = 1 - path
        if policy == "fit":
            path = fit(path, offered, demand)
        if net:
            for j, rate in enumerate(offered):
                via = j + 2
                utilization = min(rate / CAPACITY, 1.0)
                net.routers[1].set_utilization(f"to{via}", utilization, net.now)
                net.routers[via].set_utilization("to4", utilization, net.now)
            net.run(STEP, step=0.05)


def row(pattern, demand, policy):
    observations = list(trace(pattern, demand, policy))
    paths, excess = zip(*observations)
    switches = [i for i in range(1, len(paths)) if paths[i] != paths[i - 1]]
    return dict(pattern=pattern, demand_mbps=demand, policy=policy,
                excess_mbit=sum(excess) * STEP,
                overloaded_seconds=sum(x > 0 for x in excess) * STEP,
                changes=len(switches),
                last_half_changes=sum(i >= SAMPLES // 2 for i in switches),
                path_runs=" ".join("AB"[p] + str(len(list(run)))
                                   for p, run in groupby(paths)))


def main():
    writer = csv.DictWriter(sys.stdout, fieldnames=list(row("quiet", 400, "fixed_a")),
                            lineterminator="\n")
    writer.writeheader()
    for pattern in PATTERNS:
        for demand in DEMANDS:
            for policy in POLICIES:
                writer.writerow(row(pattern, demand, policy))


if __name__ == "__main__":
    main()
