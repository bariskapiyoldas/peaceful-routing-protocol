"""PRP v0.5. Search feasible serialized moves, followed by restorations."""
from collections import deque

from protocol import key
from sim import F, M, cost, legs, load, spines


def search(links, demand, current, failed, limit=12):
    """Maximize restored rate, then minimize displaced healthy flows.

    Each healthy demand may change once. No traffic splitting or preemption.
    A MOVE requires positive confirmation of drain before the next step.
    """
    if failed not in M or not 0 <= limit <= len(F):
        raise ValueError('invalid failure or budget')
    net = {e: v for e, v in links.items() if failed not in e}
    options = {f: spines(f, net) for f in F}
    fixed = {f: current[f] for f in F if current[f] != failed}
    if any(m not in options[f] for f, m in fixed.items()):
        return None
    start = load(net, demand, fixed)
    if any(start[e] > v.cap for e, v in net.items()):
        return None

    def order(f):
        return -demand[f], f

    lost = sorted(set(F) - fixed.keys(), key=order)
    movable = sorted((f for f in fixed if len(options[f]) == 2), key=order)
    remaining = [sum(demand[f] for f in lost[i:]) for i in range(len(lost)+1)]
    best = None
    score = (-1, 0)
    queue = deque([(fixed, start, ())])
    seen = {frozenset()}

    def fits(u, f, m):
        return all(u[e] + demand[f] <= net[e].cap for e in legs(f, m))

    def restore(index, rate, paths, u, moves):
        nonlocal best, score
        if (rate + remaining[index], -len(moves)) <= score:
            return
        if index == len(lost):
            score = rate, -len(moves)
            best = paths.copy(), moves, max(u.values())
            return
        f = lost[index]
        for m in sorted(options[f], key=lambda x: (round(cost(f,x,net,u,demand[f]),9),x)):
            if not fits(u, f, m):
                continue
            paths[f] = m
            for e in legs(f, m):
                u[e] += demand[f]
            restore(index+1, rate+demand[f], paths, u, moves)
            for e in legs(f, m):
                u[e] -= demand[f]
            del paths[f]
        restore(index+1, rate, paths, u, moves)

    while queue:
        paths, u, moves = queue.popleft()
        restore(0, 0, paths, u, moves)
        if score[0] == remaining[0]:
            break
        if len(moves) == limit:
            continue
        for f in movable:
            if f in moves:
                continue
            state = frozenset((*moves, f))
            if state in seen:
                continue
            m = next(x for x in options[f] if x != current[f])
            if not fits(u, f, m):
                continue
            # Old load remains while the new path is reserved.
            next_u = u.copy()
            for e in legs(f, m):
                next_u[e] += demand[f]
            # The successor models the state AFTER old-path drain confirmation.
            for e in legs(f, current[f]):
                next_u[e] -= demand[f]
            seen.add(state)
            queue.append(({**paths, f:m}, next_u, (*moves, f)))

    paths, moves, peak = best
    pending = [key(f) for f in lost if f not in paths]
    steps = [dict(op='MOVE', flow=key(f), old=current[f], via=paths[f],
                  require='DRAIN_CONFIRMED') for f in moves]
    steps.extend(dict(op='RESTORE', flow=key(f), via=paths[f]) for f in lost if f in paths)
    return dict(paths={key(f):m for f,m in paths.items()}, peak=peak, steps=steps,
                pending=pending, restored=score[0], affected=remaining[0], moves=len(moves))
