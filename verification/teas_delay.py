"""Separate local fencing from delivery of each snapshot in the two-ingress lab."""
import json
from itertools import permutations

from verification.teas_cut import FREE, MEMBERS, SIZE, decide

EVENTS = ("west", "east", "deliver_west", "deliver_east", "install", "decide")


def schedules():
    for order in permutations(EVENTS):
        if all(order.index(m) < order.index("deliver_" + m) for m in MEMBERS):
            yield order


def trial(order, lost=()):
    snapshots = {}
    received = []
    accepted = False
    for event in order:
        if event in MEMBERS:
            snapshots[event] = dict(ingress=event, members=list(MEMBERS), epoch=2,
                                    owner="successor", status="promised",
                                    pending=SIZE if event == "east" and accepted else 0)
        elif event.startswith("deliver_"):
            member = event.removeprefix("deliver_")
            if member not in lost:
                received.append(snapshots[member])
        elif event == "install":
            accepted = "east" not in snapshots
        elif event == "decide":
            admission = decide(received)
            ignore_missing = SIZE + sum(r["pending"] for r in received) <= FREE
            ignore_pending = len(received) == len(MEMBERS)
    # Count predecessor work accepted even after the successor made its decision.
    conflict = accepted and 2 * SIZE > FREE
    return dict(orders=1, admitted=admission == "admit",
                unsafe=conflict and admission == "admit",
                unsafe_without_barrier=conflict and ignore_missing,
                unsafe_ignoring_pending=conflict and ignore_pending)


def explore(lost=()):
    totals = {}
    for order in schedules():
        for key, value in trial(order, lost).items():
            totals[key] = totals.get(key, 0) + value
    return totals


if __name__ == "__main__":
    print(json.dumps({"delivered": explore(), "drop_west": explore(("west",)),
                      "drop_east": explore(("east",)), "drop_both": explore(MEMBERS)},
                     indent=2, sort_keys=True))
