"""Read-only forwarding diagnostics for small PRP lab snapshots."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Reachability:
    loop: bool
    unreachable: bool
    longest_us: int | None


def inspect_paths(graph, source, destination):
    """Follow all ECMP branches. Edges are (peer, propagation_us) or None if down.

    A branch stops at first revisit, dead end or destination. Flags may overlap.
    Enumeration can be exponential and is intended only for small offline graphs.
    """
    loop = unreachable = False
    longest = None
    stack = [(source, frozenset(), 0)]
    while stack:
        node, visited, delay = stack.pop()
        if node == destination:
            longest = delay if longest is None else max(longest, delay)
        elif node in visited:
            loop = True
        elif not graph.get(node):
            unreachable = True
        else:
            for edge in graph[node]:
                if edge is None:
                    unreachable = True
                else:
                    peer, us = edge
                    stack.append((peer, visited | {node}, delay + us))
    return Reachability(loop, unreachable, longest)
