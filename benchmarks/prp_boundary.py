"""Observe PRP exports and installed paths during overlapping failures."""
import csv
import sys
from collections import Counter

from prpd import wire
from prpd.metrics import CLASSES
from prpd.sim import KEY, Network

EVENTS = {
    "control": {},
    "internal": {0: "I"},
    "external": {0: "E"},
    "internal_first": {0: "I", 25: "E"},
    "external_first": {0: "E", 25: "I"},
    "same_IE": {0: "IE"},
    "same_EI": {0: "EI"},
}
for gap in (5, 10, 15, 20, 30, 35, 40, 45, 50, 75, 100):
    EVENTS[f"internal_first_{gap}"] = {0: "I", gap: "E"}
BORDERS = {(2, 4), (3, 5), (1, 6), (1, 7)}
TARGET = (0x0A000400, 24)


def permitted(neighbor, prefix, path):
    # Explicit fixture policy, independent of the router's ranking and export code.
    routes = {1: (1,), 2: (1,), 3: (1,), 7: (1, 7)}
    if neighbor == 7:
        routes = {1: (1,), 2: (1,), 3: (1,), 5: (1, 5), 6: (1, 6)}
        if prefix == TARGET:
            return path in ((1, 4), (1, 5, 4))
    return any(prefix == (0x0A000000 + i * 256, 24) and path == p
               for i, p in routes.items())


class Monitor(Network):
    def __init__(self, seed):
        super().__init__(seed)
        self.counts = Counter()


    def _send(self, rid, name, packet):
        peer = self.links[rid, name]["peer"]
        if (rid, peer) == (5, 3):
            if wire.open_(KEY, packet, expected_version=3)[0] == wire.ROUTES:
                self.counts["incoming"] += 1
        if (rid, peer) in BORDERS:
            kind, _, _, _, body = wire.open_(KEY, packet, expected_version=3)
            if kind == wire.ROUTES:
                count, _ = wire.LSP_ID.unpack_from(body)
                entries, end = wire.unpack_prefixes(body, wire.LSP_ID.size, count)
                if end != len(body):
                    raise ValueError("invalid table length")
                self.counts[peer] += 1
                self.counts["bytes"] += len(packet)
                for net, plen, _, _, path in entries:
                    if not permitted(peer, (net, plen), path):
                        raise AssertionError((self.now, rid, peer, net, plen, path))
            elif kind not in (wire.HELLO, wire.ROUTES_ACK):
                raise AssertionError(("unexpected boundary packet", rid, peer, kind))
        super()._send(rid, name, packet)


def withdraw(network):
    """Fixture policy on router 4 only. Keep the route towards provider 5."""
    origin = network.routers[4]
    normal = origin._export_table

    def filtered(itf):
        table = normal(itf)
        if itf.name == "to2":
            return tuple(entry for entry in table if entry[0] != TARGET)
        return table

    origin._export_table = filtered
    origin._export(network.now)


def run(case, boot=1, burst=False, trace=None, live=False, setup=None, delay_us=1000):
    network = Monitor(seed=1)
    for rid in range(1, 8):
        network.router(rid, domain=1 if rid <= 3 else rid)
    network.link(1, 2)
    network.link(1, 3)
    network.link(2, 3, delay_us=delay_us)
    network.link(2, 4, relation="peer")
    network.link(3, 5, relation="provider")
    network.link(5, 4, relation="customer")
    network.link(1, 6, relation="peer")
    network.link(1, 7, relation="customer")
    network.start(packet_version=3, boot=boot)
    network.run(2, step=0.001)
    for cls in CLASSES:
        if network.path(1, 4, cls) != [1, 2, 4]:
            raise AssertionError("primary path missing")
    if not all(network.counts[p] for _, p in BORDERS):
        raise AssertionError("missing initial export")
    network.counts.clear()
    if setup is not None:
        setup(network)
    if live:
        peer = network.routers[2].interfaces["to4"]
        original_session = (peer.session, peer.peer_session)
        if TARGET not in peer.learned:
            raise AssertionError("missing initial peer advertisement")
    provider = network.routers[5]
    own = provider.prefixes[:]
    samples = {cls: Counter() for cls in CLASSES}
    last_bad = dict.fromkeys(CLASSES, -1)
    expected = [1, 3, 5, 4] if "E" in "".join(EVENTS[case].values()) else (
        [1, 3, 2, 4] if case == "internal" else [1, 2, 4])
    previous = None
    for ms in range(1000):
        for event in EVENTS[case].get(ms, ""):
            if live and event == "E":
                withdraw(network)
                continue
            edge = (1, 2) if event == "I" else (2, 4)
            network.cut(*edge, detected=True)
        if burst and ms in (0, 10, 20, 30, 40, 50):
            provider.prefixes = [] if ms % 20 == 0 else own[:]
            provider.originate(network.now)
        if trace is not None:
            hops = tuple(tuple(h[1] for h in network.routers[r].fib["balanced"].get(TARGET, ()))
                         for r in (1, 2, 3))
            if hops != previous:
                trace.append((ms, *hops))
                previous = hops
        for cls in CLASSES:
            try:
                path = network.path(1, 4, cls)
                outcome = "peer" if path[-2] == 2 else "provider"
            except LookupError:
                path, outcome = None, "unreachable"
            except RuntimeError:
                path, outcome = None, "loop"
            samples[cls][outcome] += 1
            if path != expected:
                last_bad[cls] = ms
        network.run(0.001, step=0.001)
    if live:
        session = network.routers[2].interfaces["to4"]
        if (session.state != "FULL" or TARGET in session.learned
                or (session.session, session.peer_session) != original_session):
            raise AssertionError("expected withdrawal on an established session")
    customer = network.routers[7].interfaces["to1"].learned
    if customer.get(TARGET) != ((1, 5, 4) if expected[-2] == 5 else (1, 4)):
        raise AssertionError("customer did not learn final path")
    for cls in CLASSES:
        if last_bad[cls] >= 999:
            raise AssertionError((case, cls, "wrong final path"))
        yield dict(case=case, boot=boot, burst=int(burst), traffic=cls,
                   **{key: samples[cls][key] for key in ("peer", "provider", "unreachable", "loop")},
                   final_from_ms=last_bad[cls] + 1,
                   **{f"tables_to_{p}": network.counts[p] for p in (4, 5, 6, 7)},
                   route_bytes=network.counts["bytes"], tables_from_5=network.counts["incoming"])


if __name__ == "__main__":
    rows = [row for case in EVENTS for boot in (1, 2, 3) for burst in (False, True)
            for row in run(case, boot, burst)]
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
