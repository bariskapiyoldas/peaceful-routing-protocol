"""Offline PRP selection profile. Inputs are authenticated and complete by assumption."""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Link:
    source: int
    target: int
    capacity: int
    background: int
    mtu: int
    delay_us: int
    loss_ppm: int
    sample_round: int


@dataclass(frozen=True)
class Demand:
    identifier: int
    scope: int
    rate: int
    packet: int
    overhead: int
    paths: tuple[tuple[int, ...], ...]
    active: tuple[int, ...]
    installed: int
    winner: tuple[int, ...] = ()
    hits: int = 0


def require(ok):
    if not ok:
        raise ValueError("Invalid PRP selection snapshot")


def natural(*values):
    return all(type(x) is int and x >= 0 for x in values)


def edges(path):
    return tuple(zip(path, path[1:]))


def select(round_id, previous, links, demands, *, settled):
    """Return proposed next states in decision order. Never install them here."""
    require(settled is True and natural(round_id, previous) and round_id == previous + 1)
    graph = {}
    for link in links:
        edge = (link.source, link.target)
        require(natural(*vars(link).values()) and link.source != link.target
                and edge not in graph and link.capacity and link.mtu
                and link.loss_ppm <= 1_000_000 and link.sample_round == round_id)
        graph[edge] = link

    load = {e: link.background for e, link in graph.items()}
    seen = set()
    demands = list(demands)
    for d in demands:
        require(natural(d.identifier, d.scope, d.rate, d.packet, d.overhead,
                        d.installed, d.hits) and d.rate and d.packet
                and d.identifier not in seen and d.installed <= previous)
        seen.add(d.identifier)
        require(type(d.active) is tuple and natural(*d.active)
                and type(d.winner) is tuple and natural(*d.winner)
                and type(d.paths) is tuple and d.active in d.paths)
        for p in d.paths:
            require(type(p) is tuple and len(p) >= 2 and natural(*p)
                    and len(set(p)) == len(p) and p[0] == d.active[0]
                    and p[-1] == d.active[-1] and all(e in graph for e in edges(p)))
        require(len(set(d.paths)) == len(d.paths))
        require((d.hits == 0 and not d.winner) or
                (1 <= d.hits <= 2 and d.winner in d.paths and d.winner != d.active
                 and previous - d.installed >= 5 + d.hits))
        for e in edges(d.active):
            require(graph[e].mtu >= d.packet + d.overhead)
            load[e] += d.rate
    require(all(load[e] <= graph[e].capacity for e in graph))

    reserved = load.copy()
    result = []
    for d in sorted(demands, key=lambda x: (-x.rate, x.identifier)):
        old = set(edges(d.active))
        state = replace(d, winner=(), hits=0)
        if round_id - d.installed >= 6:
            scores = {}
            for path in d.paths:
                hops = edges(path)
                if any(graph[e].mtu < d.packet + d.overhead or
                       reserved[e] + (0 if e in old else d.rate) > graph[e].capacity
                       for e in hops):
                    continue
                peak = max((load[e] + (0 if e in old else d.rate)) * 1_000_000
                           // graph[e].capacity for e in hops)
                scores[path] = (peak + sum(graph[e].delay_us for e in hops)
                                + min(1_000_000, sum(graph[e].loss_ppm for e in hops)))
            best = min(scores, key=lambda p: (scores[p], p != d.active, p))
            if best != d.active and 5 * scores[best] <= 4 * scores[d.active]:
                hits = d.hits + 1 if best == d.winner else 1
                if hits == 3:
                    new = set(edges(best))
                    for e in new - old:
                        load[e] += d.rate
                        reserved[e] += d.rate
                    for e in old - new:
                        load[e] -= d.rate
                    state = replace(state, active=best, installed=round_id)
                else:
                    state = replace(state, winner=best, hits=hits)
        result.append(state)
    return tuple(result)
