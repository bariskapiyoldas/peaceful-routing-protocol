"""End-to-end PRP research experiment: topology, failure and capacity admission.

Combines in-process HELLO/LSDB discovery with multi-ingress reservations.
No packet forwarding, real telemetry or authenticated release evidence.
"""
from dataclasses import dataclass
from typing import Dict, Tuple

from src.prp_adjacency import AdjacencyLab
from src.prp_multimetric import Link
from src.prp_topology import discover_paths
from src.prp_transition import Coordinator, Flow, Grant


@dataclass(frozen=True)
class ExperimentResult:
    before: Tuple[str, ...]
    after: Tuple[str, ...]
    failed_link: Tuple[str, str]
    grant: Grant
    reserved_before_release: Dict[Tuple[str, str], int]
    reserved_after_release: Dict[Tuple[str, str], int]


def run_failure_recovery_experiment() -> ExperimentResult:
    """Demonstrate topology withdrawal and evidence-gated alternative path.

    The physical link failure is modeled after an independent forwarding
    transition decision. Old-path release is an explicit simulated oracle,
    NOT proof that a real failed link can be safely reused.
    """
    lab = AdjacencyLab(dead_interval=3)
    for name in ("a", "b", "c", "d"):
        lab.add(name)
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {}
    for a, b in pairs:
        for x, y in ((a, b), (b, a)):
            links[x, y] = Link(x, y, 100, 0, 10 if x in ("a", "b") else 20,
                               0, 1500)
        lab.connect(a, b, links[a, b], links[b, a])
    lab.step()
    lab.step()
    initial = lab.select("a", "d", 30, 1400)
    if initial is None:
        raise AssertionError("initial topology did not converge")
    before = initial.candidate.nodes
    coordinator = Coordinator(links)
    coordinator.register(Flow("ingress-a", 30, before, 1400))
    lab.block("b", "d")
    lab.block("d", "b")
    for _ in range(4):
        lab.step()
    current = lab.select("a", "d", 30, 1400)
    if current is None or current.candidate.nodes == before:
        raise AssertionError("failure did not produce alternative path")
    after = current.candidate.nodes
    grant = coordinator.prepare("ingress-a", after)
    reserved_before = coordinator.utilization()
    coordinator.commit(grant, new_path_verified=True, old_path_released=True)
    return ExperimentResult(before, after, ("b", "d"), grant,
                            reserved_before, coordinator.utilization())
