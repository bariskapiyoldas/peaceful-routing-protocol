"""Paired replay and closed-loop comparison. See docs/prp-policy-transfer.md."""
import csv
import sys
from itertools import product

from prpd.sim import Network
from verification.ingress_policy import Ingress

CASES = {
    "exact": ((1000, 1000), (400, 0), (400, 0), 600),
    "both": ((1000, 1000), (500, 200), (200, 500), 150),
    "asymmetric": ((1000, 800), (550, 100), (100, 350), 100),
    "neither": ((1000, 800), (500, 350), (500, 350), 600),
    "short": ((1000, 1000), (600, 100), (100, 600), 15),
    "recovery": ((1000, 800), (650, 400), (100, 100), 60),
}
POLICIES = ("prp_default", "prp_load", "ingress", "saturation")


def network(capacities, enabled):
    net = Network()
    for rid in range(1, 5):
        net.router(rid)
    for via, delay, rate in zip((2, 3), (1000, 1300), capacities):
        net.link(1, via, delay_us=delay, bandwidth=rate * 1000)
        net.link(via, 4, delay_us=delay, bandwidth=rate * 1000)
    net.start(hello=1.0, dead=4.0, jitter=lambda: 0.0, load_metric=enabled)
    net.run(8, step=0.05)
    return net


def measure(capacity, background, path):
    rates = [bg + 600 * int(path == i) for i, bg in enumerate(background)]
    use = tuple(min(1.0, r / cap) for r, cap in zip(rates, capacity))
    return use, 5 * sum(max(0, r - cap) for r, cap in zip(rates, capacity))


def saturation(current, reported, use):
    if current == reported and use[current] >= 1 and use[1 - current] < 1:
        return 1 - current
    return current


def observe(net, use):
    for via, value in enumerate(use, 2):
        net.routers[1].set_utilization(f"to{via}", value, net.now)
        net.routers[via].set_utilization("to4", value, net.now)


def run(case, lag):
    caps, first, second, period = CASES[case]
    nets = {p: network(caps, p == "prp_load") for p in POLICIES[:2]}
    replay, ingress = Ingress(caps), Ingress(caps)
    paths = dict.fromkeys((*POLICIES, "replay"), 0)
    history = {p: [] for p in paths}
    excess = dict.fromkeys(POLICIES, 0)
    for i in range(120):
        for p, net in nets.items():
            route = net.path(1, 4)
            if route not in ([1, 2, 4], [1, 3, 4]):
                raise ValueError(route)
            paths[p] = route[1] - 2
        background = (first, second)[(5 * i // period) % 2]
        for p, path in paths.items():
            use, volume = measure(caps, background, path)
            history[p].append((path, use))
            if p in excess:
                excess[p] += volume
        if i >= lag:
            observations = {p: history[p][i - lag] for p in POLICIES}
            now = nets["prp_load"].now
            paths["replay"] = replay.select(observations["prp_load"][1], now)
            paths["ingress"] = ingress.select(observations["ingress"][1], now)
            paths["saturation"] = saturation(paths["saturation"], *observations["saturation"])
            for p, net in nets.items():
                observe(net, observations[p][1])
        for net in nets.values():
            net.run(5, step=0.05)
    traces = {p: "".join("AB"[path] for path, _ in data) for p, data in history.items()}
    result = dict(case=case, extra_lag_s=5 * lag)
    for p in POLICIES:
        trace = traces[p]
        result[p + "_excess_mbit"] = excess[p]
        result[p + "_changes"] = sum(a != b for a, b in zip(trace, trace[1:]))
    for p in ("replay", "ingress"):
        result[p + "_differences"] = sum(a != b for a, b in zip(traces[p], traces["prp_load"]))
    result.update(traces)
    return result


def main():
    writer = None
    for case, lag in product(CASES, (0, 1)):
        result = run(case, lag)
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=list(result), lineterminator="\n")
            writer.writeheader()
        writer.writerow(result)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
