"""Stress the simulation-only standby rule with time-indexed loss and ECMP."""
import csv
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import blake2s
from itertools import product

from benchmarks.prp_boundary import TARGET, withdraw
from benchmarks.prp_spf_timing import expedited
from prpd import wire
from prpd.metrics import CLASSES
from prpd.sim import Network

EDGES = {
    "mesh": [(2, 3), (2, 8), (8, 3), (8, 9), (9, 1), (9, 3)],
    "relay": [(2, 8), (8, 3), (2, 9), (9, 3), (8, 9)],
    "parallel": [(2, 3), (2, 8), (1, 8), (3, 9), (8, 9)],
}
INTERNAL = (1, 2, 3, 8, 9)
WINDOW = 1500


class Slots(Network):
    active = False

    def _send(self, rid, name, packet):
        link = self.links[rid, name]
        if self.active and not link["cut"]:
            self.sent += 1
            if rid == 5 and name == "to3" and wire.HEADER.unpack_from(packet)[2] == wire.ROUTES:
                self.tables += 1
            if self.loss:
                slot = round(self.now * 1000)
                key = f"{self.seed}/{rid}/{name}/{slot}".encode()
                if int.from_bytes(blake2s(key, digest_size=4).digest(), "big") < 2**32 * self.loss / 100:
                    self.dropped += 1
                    return
        super()._send(rid, name, packet)


def paths(net, cls, rid=1, seen=()):
    """Union over all installed next hops. A mixed result can include a loop and delivery."""
    if rid == 4:
        return {"peer" if seen[-1] == 2 else "provider"}
    if rid in seen:
        return {"loop"}
    choices = net.routers[rid].fib.get(cls, {}).get(TARGET, ())
    outcomes = set()
    for _, name in choices:
        link = net.links[rid, name]
        if link["cut"]:
            outcomes.add("missing")
        else:
            outcomes.update(paths(net, cls, link["peer"], seen + (rid,)))
    return outcomes or {"missing"}


def trial(topology, gap, live, churn, loss, seed, standby):
    net = Slots()
    for rid in range(1, 10):
        net.router(rid, 1 if rid in INTERNAL else rid)
    for edge in [(1, 2), (1, 3)] + EDGES[topology]:
        net.link(*edge)
    for a, b, relation in ((2, 4, "peer"), (3, 5, "provider"), (5, 4, "customer"),
                           (1, 6, "peer"), (1, 7, "customer")):
        net.link(a, b, relation=relation)
    net.start(packet_version=3, boot=seed)
    net.run(2, step=0.001)
    if any(paths(net, cls) != {"peer"} for cls in CLASSES):
        raise AssertionError("unexpected initial paths")
    stats = {"advanced": 0}
    routers = [net.routers[r] for r in INTERNAL]
    initial = sum(r.stats["spf"] for r in routers)
    if standby:
        for router in routers:
            expedited(router, stats, True)
    net.seed, net.loss = seed, loss
    net.sent = net.dropped = net.tables = 0
    net.active = True
    provider = net.routers[5]
    own = provider.prefixes[:]
    samples = {cls: Counter() for cls in CLASSES}
    last = dict.fromkeys(CLASSES, -1)
    net.cut(1, 2, detected=True)
    for ms in range(WINDOW):
        if ms == gap:
            if live:
                withdraw(net)
            else:
                net.cut(2, 4, detected=True)
        if churn and ms < 400 and ms % churn == 0:
            provider.prefixes = [] if ms % (2 * churn) == 0 else own[:]
            provider.originate(net.now)
        for cls in CLASSES:
            outcomes = paths(net, cls)
            samples[cls].update(outcomes)
            if "loop" in outcomes or "missing" in outcomes:
                samples[cls]["unsafe"] += 1
            if outcomes != {"provider"}:
                last[cls] = ms
        net.run(0.001, step=0.001)
    row = dict(topology=topology, gap=gap, live=live, interval_ms=churn, loss=loss, seed=seed,
               standby=standby, sent=net.sent, dropped=net.dropped, tables=net.tables, advanced=stats["advanced"],
               spf=sum(r.stats["spf"] for r in routers) - initial)
    for cls in CLASSES:
        for key in ("loop", "missing", "unsafe"):
            row[f"{cls}_{key}"] = samples[cls][key]
        row[f"{cls}_final"] = last[cls] + 1
    return row


def matrix():
    return product(EDGES, (25, 75, 150), (0, 1), (0, 10, 50), (0, 5), (1, 2), (0, 1))


def execute(args):
    return trial(*args)


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(execute, matrix()))
    writer = csv.DictWriter(sys.stdout, records[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
