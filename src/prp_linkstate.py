"""PRP bounded link-state dissemination research model.

A synchronous, explicitly authorized adjacency simulator. This is not a
wire protocol, authenticated transport, or production failure detector.
"""
from dataclasses import dataclass, field
from typing import Dict, Optional, Set, Tuple

from src.prp_multimetric import Evaluation, Link, Profile
from src.prp_topology import select_topology_path

Edge = Tuple[str, str]
MAX_LSA_SEQUENCE = (1 << 31) - 1


@dataclass(frozen=True)
class LSA:
    origin: str
    sequence: int
    links: Tuple[Link, ...]
    incarnation: int = 0

    def __post_init__(self):
        if (not self.origin or not 0 <= self.sequence <= MAX_LSA_SEQUENCE
                or self.incarnation < 0):
            raise ValueError("invalid LSA identity or sequence")
        if len({(x.source, x.target) for x in self.links}) != len(self.links):
            raise ValueError("duplicate advertised links")
        if any(link.source != self.origin for link in self.links):
            raise ValueError("LSA can advertise only its origin's outgoing links")


@dataclass
class Node:
    name: str
    peers: Set[str] = field(default_factory=set)
    database: Dict[str, LSA] = field(default_factory=dict)
    local_sequence: int = 0
    local_incarnation: int = 0
    # Local reception clock for each installed origin; same-version flooding
    # never refreshes the age. Local LSAs are maintained by their origin.
    installed_at: Dict[str, int] = field(default_factory=dict)
    # Highest expired version: a delayed replay must not revive old links.
    expired_floor: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    clock: int = 0

    def originate(self, links: Tuple[Link, ...]) -> LSA:
        if self.local_sequence >= MAX_LSA_SEQUENCE:
            raise OverflowError("LSA sequence exhausted; fenced incarnation restart required")
        self.local_sequence += 1
        lsa = LSA(self.name, self.local_sequence, links, self.local_incarnation)
        self.database[self.name] = lsa
        self.installed_at[self.name] = self.clock
        return lsa

    def restart(self, new_incarnation: int) -> LSA:
        """Explicit externally fenced restart epoch, never a random local reset.

        The caller must persist/coordinate monotonically increasing epochs.
        This model does not implement that external fencing service.
        """
        if new_incarnation <= self.local_incarnation:
            raise ValueError("restart incarnation must increase")
        self.local_incarnation = new_incarnation
        self.local_sequence = 0
        return self.originate(())  # withdraw old links until revalidated

    def age(self, now: int, max_age: int) -> Set[str]:
        """Expire remote LSAs using a monotonic local logical clock.

        Expiration does not assert that a remote origin is dead; it simply
        removes unrefreshed evidence. A same-version replay cannot restore it.
        """
        if now < self.clock or max_age < 1:
            raise ValueError("invalid clock or maximum age")
        self.clock = now
        expired = set()
        for origin, lsa in list(self.database.items()):
            if origin == self.name:
                continue
            if now - self.installed_at.get(origin, now) >= max_age:
                version = (lsa.incarnation, lsa.sequence)
                self.expired_floor[origin] = max(
                    version, self.expired_floor.get(origin, (-1, -1)))
                del self.database[origin]
                self.installed_at.pop(origin, None)
                expired.add(origin)
        return expired

    def install(self, lsa: LSA) -> bool:
        version = (lsa.incarnation, lsa.sequence)
        if lsa.origin == self.name:
            # Never accept an external replacement for locally owned state.
            return False
        if version <= self.expired_floor.get(lsa.origin, (-1, -1)):
            return False
        previous = self.database.get(lsa.origin)
        if previous is not None:
            if (lsa.incarnation, lsa.sequence) < (previous.incarnation, previous.sequence):
                return False
            if (lsa.incarnation, lsa.sequence) == (previous.incarnation, previous.sequence):
                if lsa != previous:
                    raise ValueError("conflicting LSA for the same origin and sequence")
                return False
        self.database[lsa.origin] = lsa
        self.installed_at[lsa.origin] = self.clock
        return True

    def summary(self) -> Dict[str, Tuple[int, int]]:
        """Compact LSDB version summary, including expired replay floors."""
        versions = dict(self.expired_floor)
        for origin, lsa in self.database.items():
            version = (lsa.incarnation, lsa.sequence)
            versions[origin] = max(version, versions.get(origin, (-1, -1)))
        return versions

    def topology(self) -> Dict[Edge, Link]:
        links = {}
        for lsa in self.database.values():
            for link in lsa.links:
                links[(link.source, link.target)] = link
        return links

    def select(self, target: str, demand_kbps: int, packet_octets: int,
               *, profile: Profile = Profile(),
               current_round: Optional[int] = None) -> Optional[Evaluation]:
        return select_topology_path(self.topology(), self.name, target,
                                    demand_kbps, packet_octets,
                                    profile=profile, current_round=current_round)


class LinkStateLab:
    """Round-based flood simulation with explicit neighbor authorization."""

    def __init__(self):
        self.nodes: Dict[str, Node] = {}

    def add(self, name: str) -> Node:
        if not name or name in self.nodes:
            raise ValueError("invalid or duplicate node")
        node = Node(name)
        self.nodes[name] = node
        return node

    def connect(self, a: str, b: str) -> None:
        if a == b:
            raise ValueError("self adjacency")
        self.nodes[a].peers.add(b)
        self.nodes[b].peers.add(a)

    def disconnect(self, a: str, b: str) -> None:
        self.nodes[a].peers.discard(b)
        self.nodes[b].peers.discard(a)

    def synchronize(self, a: str, b: str) -> int:
        """Exchange newer records over a currently authorized mutual adjacency.

        A peer's expired floor cannot supply an LSA; its origin must issue a
        newer record. No transport authentication is provided by this model.
        """
        if (b not in self.nodes[a].peers or a not in self.nodes[b].peers):
            raise ValueError("LSDB sync requires mutual adjacency")
        left, right = self.nodes[a], self.nodes[b]
        updates = []
        for source, destination in ((left, right), (right, left)):
            summary = destination.summary()
            for origin, lsa in source.database.items():
                if origin == destination.name:
                    continue
                if (lsa.incarnation, lsa.sequence) > summary.get(origin, (-1, -1)):
                    updates.append((destination, lsa))
        count = 0
        for destination, lsa in updates:
            count += int(destination.install(lsa))
        return count

    def flood(self, max_rounds: int = 100) -> int:
        if max_rounds < 1:
            raise ValueError("max_rounds must be positive")
        for round_number in range(1, max_rounds + 1):
            incoming = {name: {} for name in self.nodes}
            for name, node in sorted(self.nodes.items()):
                for peer in sorted(node.peers):
                    for origin, lsa in node.database.items():
                        existing = incoming[peer].get(origin)
                        if existing is None or (lsa.incarnation, lsa.sequence) > (existing.incarnation, existing.sequence):
                            incoming[peer][origin] = lsa
                        elif (lsa.incarnation, lsa.sequence) == (existing.incarnation, existing.sequence) and lsa != existing:
                            raise ValueError("conflicting same-sequence LSA")
            changed = False
            for name, received in incoming.items():
                for lsa in received.values():
                    changed = self.nodes[name].install(lsa) or changed
            if not changed:
                return round_number
        raise RuntimeError("link-state flood did not converge")
