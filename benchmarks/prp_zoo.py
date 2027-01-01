"""Check every installed branch on a historical Internet Topology Zoo graph."""
import csv
import sys
from collections import deque
from pathlib import Path

from prpd.metrics import CLASSES
from prpd.sim import Network

DATA = Path(__file__).parent / "data"


def topology(name):
    with (DATA / (name + ".csv")).open() as stream:
        return [(int(row["a"]), int(row["b"])) for row in csv.DictReader(stream)]


def distances(edges, dst):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    queue, cost = deque([dst]), {dst: 0}
    while queue:
        node = queue.popleft()
        for other in adj.get(node, []):
            if other not in cost:
                cost[other] = cost[node] + 1
                queue.append(other)
    return cost


def check(net, edges, phase):
    # All synthetic link attributes are equal. Independently derive every
    # permissible first hop from unweighted graph distances.
    neighbors = {n: set() for n in net.routers}
    for a, b in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    for cls in CLASSES:
        wrong = missing = invalid = total = ecmp = 0
        for dst, router in net.routers.items():
            costs = distances(edges, dst)
            if len(costs) != len(neighbors):
                raise ValueError("disconnected fixture")
            prefix = router.prefixes[0]
            for src, node in net.routers.items():
                if src == dst:
                    continue
                expected = {p for p in neighbors[src] if costs[p] == costs[src] - 1}
                actual = {net.links[src, name]["peer"] for _, name in node.fib.get(cls, {}).get(prefix, ())}
                total += 1
                ecmp += len(expected) > 1
                missing += not actual
                invalid += bool(actual - expected)
                wrong += actual != expected
        yield phase, cls, total, ecmp, missing, invalid, wrong


def run(name):
    edges = topology(name)
    nodes = sorted({v for pair in edges for v in pair})
    net = Network(seed=1)
    for n in nodes:
        net.router(n)
    for a, b in edges:
        net.link(a, b)
    net.start(packet_version=3, hello=0.1, dead=0.6)
    net.run(8)
    yield from check(net, edges, "initial")
    # Largest endpoint detour among non-bridges, tie by ascending node IDs.
    choices = []
    for edge in edges:
        a, b = edge
        cost = distances([e for e in edges if e != edge], a)
        if b in cost:
            choices.append((-cost[b], edge))
    _, edge = min(choices)
    a, b = edge
    net.cut(a, b, detected=True)
    net.run(5)
    yield from check(net, [e for e in edges if e != edge], f"cut-{a}-{b}")
    for x, y in ((a, b), (b, a)):
        net.links[x, f"to{y}"]["cut"] = False
        net.routers[x].link_up(f"to{y}", net.now)
    net.run(5)
    yield from check(net, edges, "restored")


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["phase", "traffic", "pairs", "ecmp_pairs", "missing", "invalid", "mismatched"])
    for row in run(sys.argv[1]):
        writer.writerow(row)
        sys.stdout.flush()
