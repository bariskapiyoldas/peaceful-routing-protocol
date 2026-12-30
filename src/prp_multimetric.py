"""PRP multi-metric path-selection research component.

Deterministic, policy-first candidate evaluation with hard capacity/MTU
constraints. This is not a wire protocol or an Internet-scale optimizer.
"""
from dataclasses import dataclass
from typing import Dict, Iterable, Optional, Tuple


@dataclass(frozen=True)
class Link:
    source: str
    target: str
    capacity_kbps: int
    load_kbps: int
    delay_us: int
    loss_ppm: int
    mtu: int
    jitter_us: int = 0
    measured_round: Optional[int] = None

    def __post_init__(self):
        if (self.capacity_kbps <= 0 or self.load_kbps < 0
                or self.load_kbps > self.capacity_kbps or self.delay_us < 0
                or not 0 <= self.loss_ppm <= 1_000_000
                or self.mtu <= 0 or self.jitter_us < 0
                or (self.measured_round is not None and self.measured_round < 0)
                or self.source == self.target):
            raise ValueError("invalid link metrics")


@dataclass(frozen=True)
class Candidate:
    nodes: Tuple[str, ...]
    policy_tier: int = 100  # Higher is preferred; never traded for metrics.

    def __post_init__(self):
        if len(self.nodes) < 2 or len(self.nodes) != len(set(self.nodes)):
            raise ValueError("path must be simple and contain at least two nodes")


@dataclass(frozen=True)
class Profile:
    delay_weight: int = 1
    loss_weight: int = 1
    utilization_weight: int = 1
    jitter_weight: int = 0
    max_measurement_age_rounds: Optional[int] = None

    def __post_init__(self):
        if min(self.delay_weight, self.loss_weight,
               self.utilization_weight, self.jitter_weight) < 0:
            raise ValueError("weights must be nonnegative")
        if (self.max_measurement_age_rounds is not None
                and self.max_measurement_age_rounds < 0):
            raise ValueError("maximum measurement age must be nonnegative")


@dataclass(frozen=True)
class Evaluation:
    candidate: Candidate
    score: int
    peak_utilization_ppm: int
    total_delay_us: int
    loss_penalty_ppm: int
    total_jitter_us: int


def evaluate(
    candidate: Candidate,
    links: Dict[Tuple[str, str], Link],
    demand_kbps: int,
    packet_octets: int,
    active: Optional[Tuple[str, ...]] = None,
    profile: Profile = Profile(),
    current_round: Optional[int] = None,
) -> Optional[Evaluation]:
    """Return None for infeasible paths.

    When active is provided, its demand is already included in link load.
    New-path edges reserve additional capacity; shared active edges do not.
    All integer arithmetic is exact. Loss uses a bounded sum as an explicit
    *ranking penalty*, not an estimate of end-to-end delivery probability.
    """
    if current_round is not None and current_round < 0:
        raise ValueError("current round must be nonnegative")
    if profile.max_measurement_age_rounds is not None and current_round is None:
        raise ValueError("freshness policy requires current_round")
    if active is not None and (len(active) < 2 or len(active) != len(set(active))):
        raise ValueError("active path must be simple")
    if active is not None and (candidate.nodes[0], candidate.nodes[-1]) != (active[0], active[-1]):
        return None
    if demand_kbps <= 0 or packet_octets <= 0:
        raise ValueError("demand and packet size must be positive")
    active_edges = set(zip(active, active[1:])) if active else set()
    peak = delay = loss = jitter = 0
    for edge in zip(candidate.nodes, candidate.nodes[1:]):
        link = links.get(edge)
        if link is None or (link.source, link.target) != edge or packet_octets > link.mtu:
            return None
        if profile.max_measurement_age_rounds is not None:
            if (link.measured_round is None or link.measured_round > current_round
                    or current_round - link.measured_round > profile.max_measurement_age_rounds):
                return None
            return None
        extra = 0 if edge in active_edges else demand_kbps
        if link.load_kbps + extra > link.capacity_kbps:
            return None
        peak = max(peak, (1_000_000 * (link.load_kbps + extra))
                   // link.capacity_kbps)
        delay += link.delay_us
        loss = min(1_000_000, loss + link.loss_ppm)
        jitter += link.jitter_us
    score = (profile.utilization_weight * peak
             + profile.delay_weight * delay
             + profile.loss_weight * loss
             + profile.jitter_weight * jitter)
    return Evaluation(candidate, score, peak, delay, loss, jitter)


def best_path(
    candidates: Iterable[Candidate],
    links: Dict[Tuple[str, str], Link],
    demand_kbps: int,
    packet_octets: int,
    active: Optional[Tuple[str, ...]] = None,
    profile: Profile = Profile(),
    current_round: Optional[int] = None,
) -> Optional[Evaluation]:
    """Policy tier precedes numeric score; active path wins exact ties."""
    results = [
        result for candidate in candidates
        if (result := evaluate(candidate, links, demand_kbps,
                               packet_octets, active, profile, current_round)) is not None
    ]
    if not results:
        return None
    return min(results, key=lambda r: (
        -r.candidate.policy_tier, r.score,
        0 if r.candidate.nodes == active else 1, r.candidate.nodes
    ))
