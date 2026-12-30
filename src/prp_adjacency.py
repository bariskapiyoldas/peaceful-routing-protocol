"""Deterministic PRP HELLO/adjacency research simulation.

No sockets, cryptographic authentication, wall-clock timers, or production
failure detection. HELLO delivery is an explicit test-harness operation.
"""
from dataclasses import dataclass, field
from typing import Dict, Optional, Set, Tuple

from src.prp_linkstate import LinkStateLab
from src.prp_multimetric import Link


@dataclass
class Neighbor:
    last_hello_round: int
    seen_us: bool = False


@dataclass
class AdjacencyNode:
    name: str
    dead_interval: int = 3
    neighbors: Dict[str, Neighbor] = field(default_factory=dict)

    def __post_init__(self):
        if self.dead_interval < 1:
            raise ValueError("dead interval must be positive")

    def receive_hello(self, sender: str, round_no: int,
                      sender_sees_us: bool) -> None:
        if not sender or sender == self.name or round_no < 0:
            raise ValueError("invalid HELLO")
        old = self.neighbors.get(sender)
        if old is not None and round_no < old.last_hello_round:
            return  # stale delivery cannot revive an expired neighbor
        self.neighbors[sender] = Neighbor(round_no, sender_sees_us)

    def alive(self, peer: str, round_no: int) -> bool:
        state = self.neighbors.get(peer)
        return bool(state and state.seen_us and
                    0 <= round_no - state.last_hello_round < self.dead_interval)

    def expire(self, round_no: int) -> Set[str]:
        expired = {peer for peer, state in self.neighbors.items()
                   if round_no - state.last_hello_round >= self.dead_interval}
        for peer in expired:
            del self.neighbors[peer]
        return expired


class AdjacencyLab:
    """Explicit HELLO rounds feeding local LSA withdrawals and flooding.

    A directed link is advertised only when *both* endpoints have received
    recent, bidirectional HELLOs. The physical link metric is a supplied
    snapshot; a HELLO cannot authenticate its origin in this model.
    """

    def __init__(self, dead_interval: int = 3, lsa_max_age: int = 12,
                 lsa_refresh_interval: int = 4):
        if (dead_interval < 1 or lsa_refresh_interval < 1
                or lsa_max_age <= lsa_refresh_interval):
            raise ValueError("invalid adjacency or LSA timing")
        self.dead_interval = dead_interval
        self.lsa_max_age = lsa_max_age
        self.lsa_refresh_interval = lsa_refresh_interval
        self.round_no = 0
        self.linkstate = LinkStateLab()
        self.nodes: Dict[str, AdjacencyNode] = {}
        self.physical: Dict[Tuple[str, str], Link] = {}
        self.blocked: Set[Tuple[str, str]] = set()

    def add(self, name: str) -> None:
        self.linkstate.add(name)
        self.nodes[name] = AdjacencyNode(name, self.dead_interval)
        self.linkstate.nodes[name].originate(())

    def connect(self, a: str, b: str, ab: Link, ba: Link) -> None:
        if a == b or (ab.source, ab.target) != (a, b) or (ba.source, ba.target) != (b, a):
            raise ValueError("invalid physical adjacency")
        if a not in self.nodes or b not in self.nodes:
            raise ValueError("unknown node")
        self.physical[a, b] = ab
        self.physical[b, a] = ba
        self.linkstate.connect(a, b)

    def block(self, a: str, b: str, enabled: bool = True) -> None:
        if (a, b) not in self.physical:
            raise ValueError("unknown directed link")
        if enabled:
            self.blocked.add((a, b))
        else:
            self.blocked.discard((a, b))

    def step(self) -> None:
        """Deliver HELLOs on unblocked directions and refresh local LSAs."""
        self.round_no += 1
        incoming = []
        for a, b in sorted(self.physical):
            if (a, b) not in self.blocked:
                sender_sees_receiver = (b in self.nodes[a].neighbors and
                    self.round_no - self.nodes[a].neighbors[b].last_hello_round < self.dead_interval)
                incoming.append((b, a, sender_sees_receiver))
        for receiver, sender, sees_us in incoming:
            self.nodes[receiver].receive_hello(sender, self.round_no, sees_us)
        for node in self.nodes.values():
            node.expire(self.round_no)
        for name, node in sorted(self.nodes.items()):
            self.linkstate.nodes[name].age(self.round_no, self.lsa_max_age)
            active = tuple(sorted(
                (link for (a, b), link in self.physical.items()
                 if a == name and node.alive(b, self.round_no)
                 and self.nodes[b].alive(a, self.round_no)),
                key=lambda x: x.target
            ))
            previous = self.linkstate.nodes[name].database[name].links
            local = self.linkstate.nodes[name]
            if (active != previous or
                    self.round_no - local.installed_at[name] >= self.lsa_refresh_interval):
                local.originate(active)
        # Model transport sends only across mutually live adjacencies.
        for a, b in self.physical:
            self.linkstate.nodes[a].peers.discard(b)
        for a, b in self.physical:
            if self.nodes[a].alive(b, self.round_no) and self.nodes[b].alive(a, self.round_no):
                self.linkstate.nodes[a].peers.add(b)
        self.linkstate.flood()

    def select(self, source: str, target: str, demand_kbps: int,
               packet_octets: int):
        """Use only bidirectionally confirmed edges in the local LSDB."""
        local = self.linkstate.nodes[source]
        confirmed = local.topology()
        # A stale remote LSA may remain in the LSDB after a partition.
        # Require reciprocal advertisements before treating an edge as usable.
        filtered = {(a, b): link for (a, b), link in confirmed.items()
                    if (b, a) in confirmed}
        from src.prp_topology import select_topology_path
        return select_topology_path(filtered, source, target,
                                    demand_kbps, packet_octets)
