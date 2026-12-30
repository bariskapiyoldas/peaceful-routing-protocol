"""Unified PRP fast-repair and capacity-safe recovery reference model.

Critical failure path only activates a pre-admitted transition. No new
topology search or capacity admission takes place after failure. Old
reservations remain until evidence-gated finish. Single-writer research
model; no physical forwarding or independent evidence validation.
"""
from dataclasses import dataclass
from typing import Dict, Tuple

from src.prp_multimetric import Link
from src.prp_topology import DiscoveryLimits, discover_paths
from src.prp_safe_transition import Evidence, SafeCoordinator, Transition
from src.prp_transition import Flow, edges

Edge = Tuple[str, str]
Path = Tuple[str, ...]


@dataclass(frozen=True)
class ArmedRecovery:
    flow: str
    primary: Path
    backup: Path
    transition: Transition


class CapacitySafeFastRecovery:
    def __init__(self, links: Dict[Edge, Link]):
        self.coordinator = SafeCoordinator(links)
        self.armed: Dict[str, ArmedRecovery] = {}
        self.triggered = set()

    def register(self, flow: Flow):
        self.coordinator.register(flow)

    def arm(self, flow_name: str, *, max_hops: int = 8,
            max_candidates: int = 256) -> ArmedRecovery:
        if flow_name in self.armed:
            raise ValueError("already armed")
        flow = self.coordinator.flows[flow_name]
        candidates = discover_paths(self.coordinator.links, flow.active[0],
                                    flow.active[-1],
                                    DiscoveryLimits(max_hops, max_candidates))
        eligible = [path for path in candidates
                    if not (edges(path) & edges(flow.active))]
        eligible.sort(key=lambda path: (
            sum(self.coordinator.links[e].delay_us for e in edges(path)), path))
        for path in eligible:
            try:
                transition = self.coordinator.prepare(flow_name, path)
            except ValueError:
                continue
            armed = ArmedRecovery(flow_name, flow.active, path, transition)
            self.armed[flow_name] = armed
            return armed
        raise ValueError("no capacity-admitted edge-disjoint backup")

    def fail(self, flow_name: str, failed_edge: Edge) -> Path:
        armed = self.armed.get(flow_name)
        if armed is None or failed_edge not in edges(armed.primary):
            raise ValueError("failure not covered by prepared backup")
        if flow_name in self.triggered:
            raise ValueError("duplicate failure trigger")
        self.coordinator.activate(armed.transition.grant)
        self.triggered.add(flow_name)
        return armed.backup

    def attest(self, evidence: Evidence):
        if evidence.flow not in self.triggered:
            raise ValueError("flow not triggered")
        self.coordinator.attest(evidence)

    def finish(self, flow_name: str):
        if flow_name not in self.triggered:
            raise ValueError("flow not triggered")
        armed = self.armed[flow_name]
        self.coordinator.finish(armed.transition.grant)
        self.triggered.remove(flow_name)
        del self.armed[flow_name]

    def reconcile(self, flow_name: str) -> ArmedRecovery:
        """Rearm a fenced recovery without relinquishing capacity.

        Reconciliation conservatively treats a pre-crash prepared
        transition as potentially activated. It does not run path search
        or perform new admission; fresh evidence is required for finish.
        """
        old = self.armed.get(flow_name)
        if old is None:
            raise ValueError("unknown armed flow")
        transition = self.coordinator.reconcile(flow_name)
        renewed = ArmedRecovery(flow_name, old.primary, old.backup, transition)
        self.armed[flow_name] = renewed
        self.triggered.add(flow_name)
        return renewed

    def cancel(self, flow_name: str):
        if flow_name in self.triggered:
            raise ValueError("cannot cancel after failover")
        armed = self.armed[flow_name]
        self.coordinator.cancel(armed.transition.grant)
        del self.armed[flow_name]
