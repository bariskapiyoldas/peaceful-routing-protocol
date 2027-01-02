"""One ingress is wrong: can the successor still avoid overcommitment?

Extends the two-ingress cut with a faulty East and an observer at the shared
resource. An installation can be accepted (it will take effect) before it
carries any traffic. Synthetic event orders, no probabilities.
"""
import json
from itertools import permutations

from verification.teas_cut import FREE, MEMBERS, SIZE, decide

EVENTS = ("west", "east", "install", "activate", "decide")
FAULTS = ("none", "hides_pending", "ignores_fence")
RULES = ("trust_reports", "with_observer", "one_may_be_wrong")


def schedules():
    for order in permutations(EVENTS):
        if order.index("install") < order.index("activate"):
            yield order


def trial(order, fault, rule, free=FREE):
    position = order.index
    # A correct ingress rejects the old command once it has promised.
    accepted = fault == "ignores_fence" or position("install") < position("east")
    seen = [name for name in MEMBERS if position(name) < position("decide")]
    reports = []
    for name in seen:
        pending = 0
        if name == "east" and fault != "hides_pending":
            pending = SIZE if position("install") < position("east") else 0
        reports.append(dict(ingress=name, epoch=2, owner="successor",
                            members=list(MEMBERS), status="promised", pending=pending))
    claimed = sum(r["pending"] for r in reports)
    complete = len(reports) == len(MEMBERS)
    admitted = complete and SIZE + claimed <= free
    if free == FREE:
        assert admitted == (decide(reports) == "admit")
    if rule == "with_observer":
        carrying = accepted and position("activate") < position("decide")
        admitted = admitted and SIZE + max(claimed, SIZE if carrying else 0) <= free
    elif rule == "one_may_be_wrong":
        # Replace any one report by the largest claim that ingress could hold.
        worst = max((claimed - r["pending"] + SIZE for r in reports), default=SIZE)
        admitted = complete and SIZE + worst <= free
    return admitted, admitted and accepted and 2 * SIZE > free


def explore(free=FREE):
    return {fault: {rule: dict(zip(("admitted", "overcommit"), map(sum, zip(
        *(trial(order, fault, rule, free) for order in schedules())))))
        for rule in RULES} for fault in FAULTS}


if __name__ == "__main__":
    print(json.dumps({str(free): explore(free) for free in (FREE, 2 * SIZE)}, indent=2))
