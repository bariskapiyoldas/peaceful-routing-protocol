"""PRP v0.6. Epoch-fenced, one-step-at-a-time plan execution. Model only.

Ingress routers are the sole authority on their own flows. A coordinator needs a
PROMISE from EVERY ingress for its epoch, so any two coordinators meet at every
ingress. No step is sent until the previous one is reported drained.

Messages (epochs are unique, ordered (number, coordinator) pairs):
  PREPARE epoch
  PROMISE epoch ingress paths draining
  COMMIT  epoch index flow old new
  DONE    epoch index
Ingress state must survive restarts.
"""
from typing import NamedTuple

from sim import F, I, load


class Ingress(NamedTuple):
    id: int
    paths: tuple            # ((flow, transit), ...) for this ingress
    promised: tuple = (0, 0)
    applied: int = -1       # highest step index applied in `promised`
    draining: tuple = ()    # ((flow, old_transit),)


def ingress(i, current):
    return Ingress(i, tuple(sorted((f, m) for f, m in current.items() if f[0] == i)))


def on_prepare(s, epoch):
    """Return (state, reply or None)."""
    if epoch < s.promised:
        return s, None
    if epoch > s.promised:
        s = s._replace(promised=epoch, applied=-1)
    return s, ('PROMISE', epoch, s.id, s.paths, s.draining)


def on_commit(s, epoch, index, flow, old, new):
    if epoch != s.promised or flow[0] != s.id:
        return s, None
    if index == s.applied:                       # retransmission
        return s, None if s.draining else ('DONE', epoch, index)
    paths = dict(s.paths)
    if index < s.applied or s.draining or paths.get(flow) != old:
        return s, None
    paths[flow] = new
    return s._replace(paths=tuple(sorted(paths.items())), applied=index,
                      draining=((flow, old),)), None


def on_drained(s):
    """Call only on positive evidence that the old path is empty. No timeouts."""
    if not s.draining:
        return s, None
    return s._replace(draining=()), ('DONE', s.promised, s.applied)


def view(promises, failed):
    """Combine PROMISE replies. None means this epoch must not issue steps."""
    if {p[2] for p in promises} != set(I):
        return None
    current = {}
    for _, _, _, paths, draining in promises:
        # A drain from a failed transit uses no surviving link.
        if any(old != failed for _, old in draining):
            return None
        current.update(paths)
    return current if set(current) == set(F) else None


def occupancy(links, demand, states, failed):
    """Ground truth for tests: a draining flow loads both old and new paths."""
    live = {e: v for e, v in links.items() if failed not in e}
    paths = {f: m for s in states for f, m in s.paths}
    used = load(live, demand, {f: m for f, m in paths.items() if m != failed})
    for s in states:
        for (i, d), old in s.draining:
            if old != failed:
                used[i, old] += demand[i, d]
                used[old, d] += demand[i, d]
    return used
