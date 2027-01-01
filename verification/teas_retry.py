"""Bounded retries for a single admission in the fixed two-ingress TEAS lab."""
import json
from collections import Counter
from itertools import product

from verification.teas_cut import MEMBERS, SIZE, decide
from verification.teas_delay import schedules

LOSSES = ((), ("west",), ("east",), MEMBERS)


def recover(read, attempts=3):
    """Call read(round_number, member) serially. Never carry evidence across rounds."""
    if type(attempts) is not int or attempts not in range(1, 4):
        raise ValueError("The experiment allows one to three rounds")
    for number in range(1, attempts + 1):
        reports = []
        for member in MEMBERS:
            try:
                report = read(number, member)
            except TimeoutError:
                continue
            if report is None:
                continue
            if (not isinstance(report, dict) or report.get("ingress") != member
                    or type(report.get("epoch")) is not int):
                return "reconcile", number
            reports.append(report)
            if decide(reports) == "reconcile":
                return "reconcile", number
        decision = decide(reports)
        if decision != "defer" or len(reports) == len(MEMBERS):
            return decision, number
    return "defer", attempts


def trial(order, losses):
    """Subsequent rounds start after all first-round events have taken place."""
    accepted = order.index("install") < order.index("east")

    def read(number, member):
        if member in losses[number - 1]:
            return None
        if number == 1 and order.index("deliver_" + member) > order.index("decide"):
            return None
        return dict(ingress=member, members=list(MEMBERS), epoch=2,
                    owner="successor", status="promised",
                    pending=SIZE if member == "east" and accepted else 0)

    return recover(read, len(losses))


def explore():
    counts = Counter(orders=0, unsafe=0, deferred=0)
    for order in schedules():
        for losses in product(LOSSES, repeat=3):
            counts["orders"] += 1
            decision, number = trial(order, losses)
            if decision == "admit":
                counts[f"round_{number}"] += 1
                counts["unsafe"] += order.index("install") < order.index("east")
            elif decision == "defer":
                counts["deferred"] += 1
            else:
                raise ValueError("Unexpected conflict in fixed-writer experiment")
    return dict(counts)


if __name__ == "__main__":
    print(json.dumps(explore(), sort_keys=True))
