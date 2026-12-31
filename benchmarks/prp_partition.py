"""Explore delayed first delivery, partition healing and competing admission."""
from collections import Counter
from copy import deepcopy
from itertools import permutations
import json

from benchmarks.prp_recovery_grid import initial, BACKUP, PRIMARY, EDGE
from src.prp_authority import LocalRepair, preauthorize, recover_exact
from src.prp_release import Observation, Policy, keep_primary, release


POLICY = Policy("ingress-x", "delivery", "drain")


def batch(session, switched, barrier=1):
    t = session.pending("x")
    kinds = (("new_forwarding", "old_quiescent") if switched else
             ("primary_forwarding", "target_quiescent"))
    return [(sender, Observation(session.witness.current, "x", t.grant.generation,
                                 PRIMARY, BACKUP, kind, barrier))
            for sender, kind in zip(("delivery", "drain"), kinds)]


def exercise(events):
    links, s = initial(60, 50, 0)
    permit = preauthorize(s, "x", BACKUP)
    s = recover_exact(s.witness, "blue", s.export(), links, 2)
    slot = LocalRepair("blue", 1, "x")
    # Only the ingress can see the in-flight permit before a new fence.
    # The coordinator cannot see whether a trigger has occurred.
    switched = closed = admitted = False
    receipt = None
    stats = Counter()
    for event in events:
        if event == "deliver":
            if slot.epoch == permit.epoch:
                slot.install(permit)
            else:
                try:
                    slot.install(permit)
                except ValueError:
                    stats["stale_delivery"] += 1
                else:
                    raise AssertionError("stale permit armed")
        elif event == "fail":
            try:
                switched = slot.trigger(EDGE) == BACKUP
            except ValueError:
                pass
            # The failure indication is transient. If protection did not
            # trigger, primary service is restored before observation.
        elif event == "reboot":
            slot = slot.restart()
        elif event == "heal":
            slot.fence(2)
        elif event == "retire":
            receipt = ("ingress-x", slot.retire(2, s.pending("x").grant.generation))
        elif event == "observe":
            if receipt is None:
                raise AssertionError("unconfirmed retirement")
            action = release if switched else keep_primary
            action(s, POLICY, s.pending("x").grant, receipt, batch(s, switched), barrier=1)
            closed = True
        elif event == "request":
            # Preflight the capacity check on a copy of the ledger only.
            # A successful probe still requires the live writer to authorize it.
            probe = deepcopy(s._state)
            try:
                probe.prepare("y", BACKUP)
            except ValueError as exc:
                if str(exc) != "transition capacity exceeded":
                    raise
            else:
                admitted = True
                preauthorize(s, "y", BACKUP)
            if admitted != (closed and not switched):
                raise AssertionError(("wrong admission", events))
        else:
            raise AssertionError(event)
        # Independently count possible users, including an undelivered permit.
        required = (60 if switched or not closed else 0) + 50 * admitted
        if s.reservations()["e", "d"] != required or required > 100:
            raise AssertionError(("incorrect shared charge", events, event))
        if s.reservations()["a", "b"] != (0 if closed and switched else 60):
            raise AssertionError(("incorrect primary charge", events, event))
    # Independent event-order oracle, without using the slot or coordinator.
    d, f, h, b = map(events.index, ("deliver", "fail", "heal", "reboot"))
    expect_switch = d < f < h and not d < b < f
    expect_admit = not expect_switch and events.index("request") > events.index("observe")
    if (switched, admitted) != (expect_switch, expect_admit):
        raise AssertionError(("wrong final result", events, switched, admitted))
    stats["orders"] += 1
    stats["switched" if switched else "kept_primary"] += 1
    stats["admitted" if admitted else "refused"] += 1
    return stats


def explore():
    totals = Counter()
    for order in permutations(("deliver", "fail", "reboot", "heal", "retire", "observe", "request")):
        if order.index("heal") < order.index("retire") < order.index("observe"):
            totals.update(exercise(order))
    return dict(totals)


if __name__ == "__main__":
    print(json.dumps(explore(), indent=2, sort_keys=True))
