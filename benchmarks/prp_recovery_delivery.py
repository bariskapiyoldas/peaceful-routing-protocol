"""Finite loss/order experiment and exact record sizes. No network I/O."""
import json
from collections import Counter
from itertools import permutations, product
from hashlib import sha256

from benchmarks.prp_recovery_grid import initial, PRIMARY, BACKUP, EDGE
from src.prp_authority import LocalRepair, Tip, preauthorize
from src.prp_recovery_delivery import Collector
from src.prp_recovery_wire import (Channel, Kind, Message, encode, issue_arm,
                                   accept_arm, acknowledge_retirement)
from src.prp_release import Policy

POLICY = Policy("ingress", "delivery", "drain")


def fixture(keep=False, attempts=3, barrier=9):
    links, session = initial(60, 50, 0)
    pairs = [("writer", "ingress"), ("ingress", "writer"),
             ("delivery", "writer"), ("drain", "writer")]
    keys = {p: sha256("/".join(p).encode()).digest() for p in pairs}
    c = {n: Channel(n, {p:k for p,k in keys.items() if n in p})
         for n in ("writer", "ingress", "delivery", "drain")}
    permit = preauthorize(session, "x", BACKUP)
    slot = LocalRepair("blue", 1, "x")
    accept_arm(slot, c["ingress"], "writer",
               issue_arm(session, c["writer"], "ingress", permit))
    actual = PRIMARY if keep else slot.trigger(EDGE)
    collector = Collector(session, c["writer"], POLICY, "x", barrier,
                          keep=keep, attempts=attempts)
    return links, session, c, slot, collector, actual


def observe(collector, channels, actual, retired):
    """Fixture oracle, not an algorithm for obtaining forwarding evidence.

    The simulated flow actually uses one path and retirement excludes all
    further repair. The modeled cut begins after retirement, including when
    the corresponding receipt was lost in delivery.
    """
    if not retired:
        raise ValueError("external cut cannot start before retirement")
    if actual != (PRIMARY if collector.keep else BACKUP):
        raise ValueError("outcome inconsistent with modeled forwarding")
    return {name: channels[name].send(collector.expected[name])
            for name in (POLICY.forwarding, POLICY.quiescence)}


def grid():
    totals = Counter()
    roles = (POLICY.ingress, POLICY.forwarding, POLICY.quiescence)
    for keep, drops, order in product((True, False), product((False, True), repeat=4),
                                       permutations(roles)):
        _, s, c, slot, collector, actual = fixture(keep)
        first_dropped = dict(zip(("request", *roles), drops))
        cached = {}
        retired = False
        for round_number in (1, 2, 3):
            request = collector.request()
            if request is not None:
                totals["records_sent"] += 1
                totals["octets_sent"] += len(request)
                if not (round_number == 1 and first_dropped["request"]):
                    cached[POLICY.ingress] = acknowledge_retirement(
                        slot, c["ingress"], "writer", request)
                    retired = True
                    cached.update(observe(collector, c, actual, retired))
            for role in order:
                if role not in cached:
                    continue
                packet = cached[role]
                # Ingress emits a receipt only for each delivered request;
                # observers repeat their original records during the valid cut.
                if role == POLICY.ingress and (request is None or
                        (round_number == 1 and first_dropped["request"])):
                    continue
                totals["records_sent"] += 1
                totals["octets_sent"] += len(packet)
                if round_number == 1 and first_dropped[role]:
                    continue
                collector.receive(role, packet)
                assert not collector.receive(role, packet)
                totals["duplicates_checked"] += 1
            assert s.reservations()["a", "b"] == s.reservations()["e", "d"] == 60
            if collector.ready:
                collector.finish(stable=True)
                totals["round_" + str(round_number)] += 1
                break
        else:
            raise AssertionError("bounded transient loss prevented completion")
        assert s.reservations()["a", "b"] == (60 if keep else 0)
        assert s.reservations()["e", "d"] == (0 if keep else 60)
        totals["cases"] += 1
    return dict(totals)


def record_sizes():
    # 64-octet identifiers, simple edge-disjoint paths with 16 nodes each.
    name = lambda n: str(n).zfill(64)
    primary = tuple(name(n) for n in range(16))
    target = (primary[0], *(name(n) for n in range(16, 30)), primary[-1])
    max_record = Message(Kind.RETIRED, Tip(name(30), 1, 0, "00"*32), 1, 1,
                         name(31), name(32), name(33), primary, target)
    _, _, _, _, collector, _ = fixture()
    return {"maximum_octets": len(encode(max_record, bytes(32))),
            "example_retire_octets": len(collector.retire),
            "example_complete_batch_octets": sum(len(encode(m, bytes(32)))
                                                for m in collector.expected.values())}


if __name__ == "__main__":
    print(json.dumps({"delivery": grid(), "record_sizes": record_sizes()},
                     indent=2, sort_keys=True))
