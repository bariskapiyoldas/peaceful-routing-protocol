"""Exhaustive model of the draft-06 protected-transition state table.

One flow over two edge-disjoint paths (0 and 1). The model tracks protocol
state and ground truth (where traffic really is). The safety property is:
every path that carries or still buffers traffic is charged in the ledger.
Per-link capacity safety follows because admission only charges within capacity.

Assumptions modeled: truthful observations that stay valid through publication,
a durable ledger, one writer at a time, and a durable ingress floor.
The ``flaw`` argument removes one rule to show that the rule is needed.
"""
from collections import deque
from typing import NamedTuple, Optional

IDLE, PREPARED, ACTIVATED = "IDLE", "PREPARED", "ACTIVATED"
FLAWS = (None, "no_receipt", "no_drain", "lost_floor", "cancel_activated")


class State(NamedTuple):
    phase: str = IDLE
    primary: int = 0
    gen: int = 0
    receipt: bool = False           # current-generation retirement receipt held
    armed: Optional[int] = None     # generation installed at the ingress
    floor: int = 0                  # highest generation accepted or retired
    wire: frozenset = frozenset()   # (generation, backup path) permits in flight
    sending: int = 0                # path the ingress sends on
    buffered: frozenset = frozenset()  # paths with residual traffic


def charged(s):
    return {0, 1} if s.phase != IDLE else {s.primary}


def safe(s):
    return ({s.sending} | s.buffered) <= charged(s)


def steps(s, max_gen, flaw):
    backup = 1 - s.primary
    if s.phase == IDLE and s.gen < max_gen:
        yield "PREPARE", s._replace(phase=PREPARED, gen=s.gen + 1, receipt=False)
    if s.phase == PREPARED:
        yield "CANCEL", s._replace(phase=IDLE)
        yield "ACTIVATE", s._replace(phase=ACTIVATED)
    if s.phase == ACTIVATED:
        yield "SEND_ARM", s._replace(wire=s.wire | {(s.gen, backup)})
        floor = max(s.floor, s.gen)
        yield "RETIRE", s._replace(receipt=True, armed=None, floor=floor)
        if flaw == "cancel_activated":
            yield "CANCEL_ACTIVATED", s._replace(phase=IDLE)
        ready = s.receipt or flaw == "no_receipt"
        for name, keep in (("FINISH", backup), ("KEEP_PRIMARY", s.primary)):
            drained = (1 - keep) not in s.buffered or flaw == "no_drain"
            if ready and s.sending == keep and drained:
                yield name, s._replace(phase=IDLE, primary=keep, receipt=False)
    for gen, path in s.wire:
        if gen > s.floor:
            yield "DELIVER_ARM", s._replace(armed=gen, floor=gen)
    if s.armed is not None:
        path = next(p for g, p in s.wire if g == s.armed)
        yield "FAILURE_SWITCH", s._replace(
            armed=None, sending=path, buffered=s.buffered | {s.sending})
    for p in s.buffered:
        yield "DRAIN", s._replace(buffered=s.buffered - {p})
    if s.phase != IDLE and s.gen < max_gen:
        # Writer restart: new epoch, new generation, both paths stay charged.
        yield "RECOVER", s._replace(phase=ACTIVATED, gen=s.gen + 1, receipt=False)
    yield "INGRESS_REBOOT", s._replace(
        armed=None, floor=0 if flaw == "lost_floor" else s.floor)


def explore(max_gen=3, flaw=None):
    """Return (states visited, shortest unsafe trace or None)."""
    if flaw not in FLAWS:
        raise ValueError("unknown flaw")
    start = State()
    parent = {start: None}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        for event, n in steps(s, max_gen, flaw):
            if n in parent:
                continue
            parent[n] = (s, event)
            if not safe(n):
                trace = []
                while parent[n]:
                    n, e = parent[n]
                    trace.append(e)
                return len(parent), trace[::-1]
            queue.append(n)
    return len(parent), None


if __name__ == "__main__":
    for f in FLAWS:
        print(f, explore(flaw=f))
