"""Single transit loss. Keep all surviving flows pinned to their declared paths."""
from sim import F, M, cost, legs, load, spines
from protocol import key, peak


def repair(links, demand, current, failed):
    if failed not in M:
        raise ValueError("expected one transit")
    active = {e: v for e, v in links.items() if failed not in e}
    fixed = {f: m for f, m in current.items() if m != failed}
    if any(m not in spines(f, active) for f, m in fixed.items()):
        return None
    used = load(active, demand, fixed)
    if any(used[e] > link.cap for e, link in active.items()):
        return None
    lost = sorted((f for f in F if current[f] == failed),
                  key=lambda f: (-demand[f], f))

    def assign(index):
        if index == len(lost):
            return dict(fixed)
        f = lost[index]
        rate = demand[f]
        ranked = sorted(spines(f, active),
                        key=lambda m: (round(cost(f, m, active, used, rate), 9), m))
        for m in ranked:
            edges = legs(f, m)
            if any(used[e] + rate > active[e].cap for e in edges):
                continue
            fixed[f] = m
            for e in edges:
                used[e] += rate
            result = assign(index + 1)
            if result is not None:
                return result
            for e in edges:
                used[e] -= rate
            del fixed[f]
        return None

    return assign(0)


def backup(links, demand, current, failed):
    paths = repair(links, demand, current, failed)
    if paths is None:
        return None
    active = {e: v for e, v in links.items() if failed not in e}
    return dict(paths={key(f): paths[f] for f in F}, peak=peak(active, demand, paths))
