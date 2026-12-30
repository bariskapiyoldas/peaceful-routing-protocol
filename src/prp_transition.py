"""Single-coordinator multi-ingress make-before-break admission research model.

Link.load_kbps is exogenous traffic, excluding registered flow reservations.
No distributed consensus, forwarding installation, or authenticated evidence.
"""
from dataclasses import dataclass
from typing import Dict, Tuple
from src.prp_multimetric import Link

Path = Tuple[str, ...]
Edge = Tuple[str, str]


def edges(path: Path):
    if len(path) < 2 or len(path) != len(set(path)):
        raise ValueError("path must be simple")
    return frozenset(zip(path, path[1:]))


@dataclass(frozen=True)
class Flow:
    name: str
    demand_kbps: int
    active: Path
    packet_octets: int = 1500

    def __post_init__(self):
        if not self.name or self.demand_kbps <= 0 or self.packet_octets <= 0:
            raise ValueError("invalid flow")
        edges(self.active)


@dataclass(frozen=True)
class Grant:
    flow: str
    target: Path
    generation: int


class Coordinator:
    """Serial admission; reserve both paths until old-path release evidence."""

    def __init__(self, links: Dict[Edge, Link]):
        self.links = dict(links)
        if any(k != (v.source, v.target) for k, v in self.links.items()):
            raise ValueError("link identity mismatch")
        self.flows: Dict[str, Flow] = {}
        self.pending: Dict[str, Grant] = {}
        self.generation: Dict[str, int] = {}

    def _check_path(self, path: Path, packet_octets: int):
        for edge in edges(path):
            link = self.links.get(edge)
            if link is None or link.mtu < packet_octets:
                raise ValueError("missing link or MTU violation")

    def utilization(self) -> Dict[Edge, int]:
        used = {edge: link.load_kbps for edge, link in self.links.items()}
        for flow in self.flows.values():
            for edge in edges(flow.active):
                used[edge] += flow.demand_kbps
        for name, grant in self.pending.items():
            flow = self.flows[name]
            for edge in edges(grant.target) - edges(flow.active):
                used[edge] += flow.demand_kbps
        return used

    def register(self, flow: Flow) -> None:
        if flow.name in self.flows:
            raise ValueError("duplicate flow")
        self._check_path(flow.active, flow.packet_octets)
        used = self.utilization()
        if any(used[e] + flow.demand_kbps > self.links[e].capacity_kbps
               for e in edges(flow.active)):
            raise ValueError("insufficient initial capacity")
        self.flows[flow.name] = flow
        self.generation[flow.name] = 0

    def prepare(self, name: str, target: Path) -> Grant:
        if name not in self.flows or name in self.pending:
            raise ValueError("unknown flow or existing grant")
        flow = self.flows[name]
        if (target == flow.active or target[0] != flow.active[0]
                or target[-1] != flow.active[-1]):
            raise ValueError("invalid transition endpoints")
        self._check_path(target, flow.packet_octets)
        used = self.utilization()
        if any(used[e] + flow.demand_kbps > self.links[e].capacity_kbps
               for e in edges(target) - edges(flow.active)):
            raise ValueError("insufficient transition capacity")
        grant = Grant(name, target, self.generation[name] + 1)
        self.pending[name] = grant
        self.generation[name] = grant.generation
        return grant

    def abort(self, grant: Grant) -> None:
        if self.pending.get(grant.flow) != grant:
            raise ValueError("stale or unknown grant")
        del self.pending[grant.flow]

    def commit(self, grant: Grant, *, new_path_verified: bool,
               old_path_released: bool) -> None:
        """Booleans represent externally verified evidence, not raw ACKs."""
        if self.pending.get(grant.flow) != grant:
            raise ValueError("stale or unknown grant")
        if not new_path_verified or not old_path_released:
            raise ValueError("missing forwarding or release evidence")
        flow = self.flows[grant.flow]
        self.flows[grant.flow] = Flow(flow.name, flow.demand_kbps,
                                     grant.target, flow.packet_octets)
        del self.pending[grant.flow]
