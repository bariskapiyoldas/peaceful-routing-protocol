"""Deterministic SPF with equal-cost paths and loop-free alternates (RFC 5286)."""
import heapq


def graph(lsdb, cls_cost):
    """Directed edges, kept only when both ends report the link."""
    reported = {origin: {l[0] for l in lsp.links} for origin, lsp in lsdb.items()}
    out = {}
    for origin, lsp in lsdb.items():
        for neighbor, *attrs in lsp.links:
            if origin in reported.get(neighbor, ()):
                c = cls_cost(*attrs)
                edges = out.setdefault(origin, {})
                edges[neighbor] = min(c, edges.get(neighbor, c))
    return out


def dijkstra(edges, source):
    """Return (distance, first hops) for every reachable node."""
    dist, hops = {source: 0}, {source: frozenset()}
    heap = [(0, source)]
    done = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        for v, c in edges.get(u, {}).items():
            nd = d + c
            via = frozenset((v,)) if u == source else hops[u]
            if v not in dist or nd < dist[v]:
                dist[v], hops[v] = nd, via
                heapq.heappush(heap, (nd, v))
            elif nd == dist[v]:
                hops[v] = hops[v] | via
    return dist, hops


def routes(edges, source):
    """node -> (distance, primary first hops, loop-free backup or None)."""
    dist, hops = dijkstra(edges, source)
    neighbor_dist = {n: dijkstra(edges, n)[0] for n in edges.get(source, {})}
    table = {}
    for d in dist:
        if d == source:
            continue
        best = None
        for n, nd in neighbor_dist.items():
            if n in hops[d] or d not in nd or source not in nd:
                continue
            if nd[d] < nd[source] + dist[d]:  # loop-free condition
                # Prefer node-protecting alternates, then total cost.
                protecting = all(h == d or (h in nd and nd[d] < nd[h] + neighbor_dist[h].get(d, 2**62))
                                 for h in hops[d])
                key = (not protecting, edges[source][n] + nd[d], n)
                if best is None or key < best[0]:
                    best = (key, n)
        table[d] = (dist[d], hops[d], best[1] if best else None)
    return table
