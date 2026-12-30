"""PRP precomputed local protection and deterministic failover research model.

Protection is armed only after its backup path's additional capacity has
been reserved. Failover does not wait for HELLO expiry or LSDB flooding.
This models control decisions, not physical forwarding latency or hardware.
"""
from dataclasses import dataclass, replace
from typing import Dict, Optional, Tuple

from src.prp_multimetric import Link, Profile
from src.prp_topology import DiscoveryLimits, discover_paths
from src.prp_transition import Coordinator, Flow, Grant, edges

Edge = Tuple[str, str]
Path = Tuple[str, ...]


@dataclass(frozen=True)
class Protection:
    flow: str
    primary: Path
    backup: Path
    grant: Grant
    topology_generation: int = 0


class FastProtection:
    """Reserve a precomputed backup; switch on a local failure signal."""

    def __init__(self, links: Dict[Edge, Link]):
        self.coordinator = Coordinator(links)
        self.armed: Dict[str, Protection] = {}
        self.failed: Dict[str, Edge] = {}
        self.topology_generation = 0
        self.unavailable_edges = set()

    def register(self, flow: Flow) -> None:
        self.coordinator.register(flow)

    def arm(self, flow_name: str, *,
            forbidden_edges: Tuple[Edge, ...] = (),
            max_hops: int = 8, max_candidates: int = 256) -> Protection:
        if flow_name in self.armed:
            raise ValueError("protection already armed")
        flow = self.coordinator.flows[flow_name]
        primary_edges = edges(flow.active)
        forbidden = set(forbidden_edges) | self.unavailable_edges
        if any(edge not in self.coordinator.links for edge in forbidden):
            raise ValueError("unknown forbidden edge")
        candidates = discover_paths(
            {e: l for e, l in self.coordinator.links.items() if e not in forbidden},
            flow.active[0], flow.active[-1],
            DiscoveryLimits(max_hops, max_candidates))
        # A full end-to-end edge-disjoint backup tolerates any single primary
        # link failure; this deliberately sacrifices some backup availability.
        backups = [p for p in candidates if not (edges(p) & primary_edges)]
        backups.sort(key=lambda p: (
            sum(self.coordinator.links[e].delay_us for e in edges(p)), p))
        for path in backups:
            try:
                grant = self.coordinator.prepare(flow_name, path)
            except ValueError:
                continue
            protection = Protection(flow_name, flow.active, path, grant,
                                    self.topology_generation)
            self.armed[flow_name] = protection
            return protection
        raise ValueError("no capacity-feasible edge-disjoint backup")

    def trigger(self, flow_name: str, failed_edge: Edge) -> Protection:
        """O(1) armed lookup; no path search, flooding or HELLO timer wait.

        Returns a pre-authorized target. Forwarding must still be installed
        and independently verified before old reservations are released.
        """
        protection = self.armed.get(flow_name)
        if (protection is None or failed_edge not in edges(protection.primary)
                or protection.topology_generation != self.topology_generation
                or edges(protection.backup) & self.unavailable_edges):
            raise ValueError("failure is not protected")
        self.failed[flow_name] = failed_edge
        return protection

    def update_topology(self, unavailable_edges: Tuple[Edge, ...]) -> int:
        """Invalidate only backup grants intersecting unavailable links.

        Preserve unaffected prepared backups; invalidate affected and release their
        *untriggered* backup reservation. Triggered transitions retain
        reservations until independent release evidence or reconciliation.
        """
        new = set(unavailable_edges)
        if not new <= self.coordinator.links.keys():
            raise ValueError("unknown unavailable edge")
        if new == self.unavailable_edges:
            return 0
        self.unavailable_edges = new
        self.topology_generation += 1
        invalidated = 0
        for name, protection in list(self.armed.items()):
            if name in self.failed:
                continue  # never free potentially in-flight capacity
            if edges(protection.backup) & new:
                self.coordinator.abort(protection.grant)
                del self.armed[name]
                invalidated += 1
            else:
                # Unrelated changes must not force expensive backup searches.
                self.armed[name] = replace(
                    protection, topology_generation=self.topology_generation)
        return invalidated

    def finish(self, flow_name: str, *,
               new_path_verified: bool, old_path_released: bool) -> None:
        protection = self.armed.get(flow_name)
        if protection is None or flow_name not in self.failed:
            raise ValueError("no triggered protection")
        self.coordinator.commit(protection.grant,
                                new_path_verified=new_path_verified,
                                old_path_released=old_path_released)
        del self.armed[flow_name]
        del self.failed[flow_name]
