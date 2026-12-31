"""Deterministic PRP admission and ingress-restart experiments. No network I/O."""
import json
from collections import Counter
from itertools import permutations, product

from src.prp_authority import LocalRepair, Session, preauthorize, recover_exact
from src.prp_multimetric import Link
from src.prp_safe_transition import SafeCoordinator
from src.prp_transition import Flow

BACKUP = ("a", "e", "d")
PRIMARY = ("a", "b", "d")
EDGE = ("a", "b")


def initial(x, y, background):
    edges = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"),
             ("a", "e"), ("e", "d"))
    links = {(i, j): Link(i, j, 100, background if (i, j) == ("e", "d") else 0,
                          10, 0, 1500) for i, j in edges}
    c = SafeCoordinator(links)
    c.register(Flow("x", x, PRIMARY))
    c.register(Flow("y", y, ("a", "c", "d")))
    return links, Session.bootstrap("blue", c)


def admission_grid():
    totals = Counter()
    rates = range(10, 101, 10)
    for x, y, background, order in product(rates, rates, range(0, 81, 20), ("xy", "yx")):
        links, s = initial(x, y, background)
        expected = background
        for epoch, flow in enumerate(order, 2):
            demand = x if flow == "x" else y
            image = s.export()
            if expected + demand <= 100:
                preauthorize(s, flow, BACKUP)
                expected += demand
                image = s.export()
                totals["accepted"] += 1
            else:
                try:
                    preauthorize(s, flow, BACKUP)
                except ValueError as error:
                    if str(error) != "transition capacity exceeded":
                        raise
                    totals["refused"] += 1
                else:
                    raise AssertionError("excess demand admitted")
            s = recover_exact(s.witness, "blue", image, links, epoch)
            charged = s.reservations()
            if charged["e", "d"] != expected or max(charged.values()) > 100:
                raise AssertionError((x, y, background, order, epoch, charged))
            totals["recoveries"] += 1
        totals["cases"] += 1
    return dict(totals)


def _reject(call, *args):
    try:
        call(*args)
    except ValueError:
        return
    raise AssertionError("unexpected acceptance of a stale operation")


def restart_orders():
    """A permit has been installed. Its duplicate may arrive at any time."""
    totals = Counter()
    for order in permutations(("reboot", "restore", "fence", "trigger", "retry", "replay")):
        if (order.index("restore") > order.index("fence") or
                order.index("trigger") > order.index("retry")):
            continue
        links, s = initial(60, 40, 0)
        permit = preauthorize(s, "x", BACKUP)
        slot = LocalRepair("blue", 1, "x")
        slot.install(permit)
        eligible = True
        for event in order:
            if event == "restore":
                s = recover_exact(s.witness, "blue", s.export(), links, 2)
            elif event == "reboot":
                old = slot
                slot = slot.restart()
                _reject(old.trigger, EDGE)
                eligible = False
            elif event == "fence":
                slot.fence(2)
                eligible = False
            elif event == "replay":
                _reject(slot.install, permit)
                totals["replays_rejected"] += 1
            elif eligible:
                if slot.trigger(EDGE) != BACKUP:
                    raise AssertionError(order)
                eligible = False
                totals["first_trigger_succeeded"] += 1
            else:
                _reject(slot.trigger, EDGE)
                totals["triggers_rejected"] += 1
            charged = s.reservations()
            if charged["e", "d"] != 60 or charged["a", "b"] != 60:
                raise AssertionError(("lost charge", order, event))
        totals["orders"] += 1
    return dict(totals)


if __name__ == "__main__":
    print(json.dumps({"admission": admission_grid(), "restart": restart_orders()},
                     sort_keys=True, indent=2))
