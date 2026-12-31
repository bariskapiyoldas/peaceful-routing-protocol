"""Evidence-gated PRP transition model for capacity-safe fast recovery.

This research reference model makes the critical distinction between
"reservation prepared" and "backup could already be forwarding".
After activation, abort is forbidden; both paths remain charged until
independent evidence establishes old-path quiescence. All operations are
serialized in a single coordinator. This is not distributed consensus.
"""
from dataclasses import dataclass
from typing import Dict, FrozenSet, Tuple

from src.prp_multimetric import Link
from src.prp_transition import Flow, Grant, edges

Edge = Tuple[str, str]
Path = Tuple[str, ...]


@dataclass(frozen=True)
class Transition:
    grant: Grant
    phase: str  # prepared, activated, verified
    old_path: Path
    target: Path
    epoch: int


@dataclass(frozen=True)
class Evidence:
    flow: str
    generation: int
    epoch: int
    kind: str  # new_forwarding or old_quiescent


class SafeCoordinator:
    """Single-writer, fail-closed capacity reservation state machine."""

    def __init__(self, links: Dict[Edge, Link], epoch: int = 1):
        if epoch < 1:
            raise ValueError("invalid coordinator epoch")
        self.links = dict(links)
        if any(e != (link.source, link.target) for e, link in links.items()):
            raise ValueError("link identity mismatch")
        self.epoch = epoch
        self.flows: Dict[str, Flow] = {}
        self.transitions: Dict[str, Transition] = {}
        self.generation: Dict[str, int] = {}
        self.evidence: Dict[str, FrozenSet[str]] = {}

    def _validate_path(self, path: Path, packet_octets: int):
        for edge in edges(path):
            link = self.links.get(edge)
            if link is None or packet_octets > link.mtu:
                raise ValueError("missing link or insufficient MTU")

    def reservations(self) -> Dict[Edge, int]:
        used = {e: link.load_kbps for e, link in self.links.items()}
        for name, flow in self.flows.items():
            occupied = set(edges(flow.active))
            transition = self.transitions.get(name)
            if transition is not None:
                occupied.update(edges(transition.target))
            for edge in occupied:
                used[edge] += flow.demand_kbps
        return used

    def assert_capacity(self):
        used = self.reservations()
        if any(used[e] > link.capacity_kbps or used[e] < 0
               for e, link in self.links.items()):
            raise AssertionError("INV-CAP violated")

    def register(self, flow: Flow):
        if flow.name in self.flows:
            raise ValueError("duplicate flow")
        self._validate_path(flow.active, flow.packet_octets)
        current = self.reservations()
        if any(current[e] + flow.demand_kbps > self.links[e].capacity_kbps
               for e in edges(flow.active)):
            raise ValueError("initial capacity exceeded")
        self.flows[flow.name] = flow
        self.generation[flow.name] = 0
        self.assert_capacity()

    def prepare(self, name: str, target: Path) -> Transition:
        if name not in self.flows or name in self.transitions:
            raise ValueError("unknown flow or pending transition")
        flow = self.flows[name]
        if (target == flow.active or target[0] != flow.active[0]
                or target[-1] != flow.active[-1]):
            raise ValueError("invalid endpoints")
        self._validate_path(target, flow.packet_octets)
        occupied = edges(flow.active)
        used = self.reservations()
        if any(used[e] + flow.demand_kbps > self.links[e].capacity_kbps
               for e in edges(target) - occupied):
            raise ValueError("transition capacity exceeded")
        gen = self.generation[name] + 1
        transition = Transition(Grant(name, target, gen), "prepared",
                                flow.active, target, self.epoch)
        self.generation[name] = gen
        self.transitions[name] = transition
        self.evidence[name] = frozenset()
        self.assert_capacity()
        return transition

    def _require(self, grant: Grant) -> Transition:
        transition = self.transitions.get(grant.flow)
        if transition is None or transition.grant != grant:
            raise ValueError("stale grant")
        if transition.epoch != self.epoch:
            raise ValueError("stale coordinator epoch")
        return transition

    def activate(self, grant: Grant):
        transition = self._require(grant)
        if transition.phase != "prepared":
            raise ValueError("not prepared")
        self.transitions[grant.flow] = Transition(
            grant, "activated", transition.old_path, transition.target,
            transition.epoch)
        self.assert_capacity()

    def cancel(self, grant: Grant):
        transition = self._require(grant)
        if transition.phase != "prepared":
            raise ValueError("activated reservation cannot be canceled")
        del self.transitions[grant.flow]
        del self.evidence[grant.flow]
        self.assert_capacity()

    def attest(self, evidence: Evidence):
        transition = self._require(Grant(
            evidence.flow, self.transitions[evidence.flow].target,
            evidence.generation)) if evidence.flow in self.transitions else None
        if transition is None or evidence.epoch != transition.epoch:
            raise ValueError("stale evidence")
        if evidence.kind not in {"new_forwarding", "old_quiescent"}:
            raise ValueError("unknown evidence")
        if transition.phase != "activated":
            raise ValueError("evidence before activation")
        self.evidence[evidence.flow] = self.evidence[evidence.flow] | {evidence.kind}
        if self.evidence[evidence.flow] == {"new_forwarding", "old_quiescent"}:
            self.transitions[evidence.flow] = Transition(
                transition.grant, "verified", transition.old_path,
                transition.target, transition.epoch)

    def finish(self, grant: Grant):
        transition = self._require(grant)
        if transition.phase != "verified":
            raise ValueError("missing independent release evidence")
        flow = self.flows[grant.flow]
        self.flows[grant.flow] = Flow(flow.name, flow.demand_kbps,
                                     transition.target, flow.packet_octets)
        del self.transitions[grant.flow]
        del self.evidence[grant.flow]
        self.assert_capacity()

    def _keep_primary(self, grant: Grant):
        """Internal terminal action after verified target retirement and drain."""
        transition = self._require(grant)
        if transition.phase != "activated" or self.evidence[grant.flow]:
            raise ValueError("conflicting or incomplete transition decision")
        del self.transitions[grant.flow]
        del self.evidence[grant.flow]
        self.assert_capacity()

    def reconcile(self, name: str) -> Transition:
        """Rebind a fenced transition to this coordinator epoch.

        Reconciliation does not release capacity or trust pre-restart
        evidence. A new generation and two fresh evidence classes are
        required before FINISH can free the old path.
        """
        transition = self.transitions.get(name)
        if transition is None or transition.epoch >= self.epoch:
            raise ValueError("no fenced transition")
        generation = self.generation[name] + 1
        grant = Grant(name, transition.target, generation)
        self.generation[name] = generation
        # A prepared transition might have been activated immediately
        # before the crash; conservatively assume forwarding may occur.
        recovered = Transition(grant, "activated", transition.old_path,
                               transition.target, self.epoch)
        self.transitions[name] = recovered
        self.evidence[name] = frozenset()
        self.assert_capacity()
        return recovered

    def restart(self, next_epoch: int):
        """Fail closed: keep all reservations and fence old grants.

        Active transition records remain held but cannot be completed with
        previous-epoch evidence. A separate reconciliation protocol is needed.
        """
        if next_epoch <= self.epoch:
            raise ValueError("epoch must increase")
        self.epoch = next_epoch
        self.assert_capacity()
