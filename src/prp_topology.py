"""Bounded intra-domain topology path discovery for PRP research.

This module enumerates simple directed paths from an explicit topology snapshot
and hands them to the policy-first multi-metric selector. It does not implement
link-state flooding, distributed consensus, or FIB installation.
"""
from dataclasses import dataclass
from typing import Dict, Iterable, Optional, Tuple

from src.prp_multimetric import Candidate, Evaluation, Link, Profile, best_path

Edge = Tuple[str, str]


@dataclass(frozen=True)
class DiscoveryLimits:
    max_hops: int = 8
    max_candidates: int = 256

    def __post_init__(self):
        if self.max_hops < 1 or self.max_candidates < 1:
            raise ValueError("discovery limits must be positive")


def discover_paths(
    links: Dict[Edge, Link],
    source: str,
    target: str,
    limits: DiscoveryLimits = DiscoveryLimits(),
    forbidden_nodes: Iterable[str] = (),
) -> Tuple[Tuple[str, ...], ...]:
    """Enumerate simple paths in deterministic order; reject truncated search.

    A path has at most max_hops directed links. max_candidates is a strict
    bound: exceeding it raises ValueError instead of silently excluding a
    potentially better path. The caller must supply a trusted topology.
    """
    if not source or not target or source == target:
        raise ValueError("distinct nonempty endpoints required")
    forbidden = set(forbidden_nodes)
    if source in forbidden or target in forbidden:
        return ()
    neighbors: Dict[str, set] = {}
    for (a, b), link in links.items():
        if (a, b) != (link.source, link.target):
            raise ValueError("topology link identity mismatch")
        neighbors.setdefault(a, set()).add(b)

    paths = []

    def walk(path: Tuple[str, ...]) -> None:
        if path[-1] == target:
            paths.append(path)
            if len(paths) > limits.max_candidates:
                raise ValueError("candidate limit exceeded; incomplete search")
            return
        if len(path) - 1 >= limits.max_hops:
            return
        for nxt in sorted(neighbors.get(path[-1], ())):
            if nxt not in path and nxt not in forbidden:
                walk(path + (nxt,))

    walk((source,))
    return tuple(sorted(paths))


def select_topology_path(
    links: Dict[Edge, Link],
    source: str,
    target: str,
    demand_kbps: int,
    packet_octets: int,
    *,
    active: Optional[Tuple[str, ...]] = None,
    profile: Profile = Profile(),
    current_round: Optional[int] = None,
    limits: DiscoveryLimits = DiscoveryLimits(),
    forbidden_nodes: Iterable[str] = (),
    policy_tiers: Optional[Dict[Tuple[str, ...], int]] = None,
) -> Optional[Evaluation]:
    """Select a path from discovered topology, honoring explicit policy.

    If policy_tiers is provided, absent paths are denied (fail closed).
    Candidate selection alone never authorizes concurrent migrations.
    """
    paths = discover_paths(links, source, target, limits, forbidden_nodes)
    candidates = [
        Candidate(nodes, policy_tier=policy_tiers[nodes] if policy_tiers is not None else 100)
        for nodes in paths
        if policy_tiers is None or nodes in policy_tiers
    ]
    return best_path(candidates, links, demand_kbps, packet_octets,
                     active=active, profile=profile, current_round=current_round)
