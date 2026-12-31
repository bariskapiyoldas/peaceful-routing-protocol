"""Exact bounded search for the existing PRP multi-metric objective.

A result is a candidate, never an admission grant. The reduction requires
nonnegative additive terms, one bottleneck term, and capped additive loss.
"""
from dataclasses import dataclass
from typing import Optional

from src.prp_multimetric import Candidate, Evaluation, Link, Profile, evaluate


class SearchLimit(ValueError):
    """No exact answer was established within the configured work bound."""


@dataclass(frozen=True)
class SearchLimits:
    max_hops: int = 8
    max_edges: int = 4096
    max_policy_paths: int = 4096
    max_work: int = 5_000_000

    def __post_init__(self):
        if any(type(v) is not int or v < 1 for v in
               (self.max_hops, self.max_edges, self.max_policy_paths, self.max_work)):
            raise ValueError("positive integer search limits required")


@dataclass
class Work:
    units: int = 0
    thresholds: int = 0
    dp_calls: int = 0
    edge_scans: int = 0
    candidate_evaluations: int = 0


@dataclass(frozen=True)
class Result:
    evaluation: Optional[Evaluation]
    work: Work


def select_exact(links, source, target, demand_kbps, packet_octets, *,
                 active=None, profile=Profile(), current_round=None,
                 limits=SearchLimits(), forbidden_nodes=(), policy_tiers=None):
    """Find the exact optimum over feasible simple paths up to max_hops.

    Work units bound examined edges and candidate evaluations, not actual CPU
    time or memory. An explicit path policy can be evaluated directly.
    """
    w = Work()

    def spend(amount=1):
        if w.units + amount > limits.max_work:
            raise SearchLimit("work budget exhausted; no proven optimum")
        w.units += amount

    def valid_int(value, minimum=0):
        return type(value) is int and value >= minimum

    if (not isinstance(limits, SearchLimits) or not isinstance(profile, Profile) or
            not all(type(n) is str and n for n in (source, target)) or source == target or
            not valid_int(demand_kbps, 1) or not valid_int(packet_octets, 1) or
            (current_round is not None and not valid_int(current_round)) or
            any(not valid_int(x) for x in (profile.delay_weight, profile.loss_weight,
                profile.utilization_weight, profile.jitter_weight)) or
            (profile.max_measurement_age_rounds is not None and
             (not valid_int(profile.max_measurement_age_rounds) or current_round is None))):
        raise ValueError("invalid selection context")
    if len(links) > limits.max_edges:
        raise SearchLimit("edge bound exceeded")
    if policy_tiers is not None and len(policy_tiers) > limits.max_policy_paths:
        raise SearchLimit("policy path bound exceeded")

    forbidden = set(forbidden_nodes)
    if active is not None:
        if (not isinstance(active, tuple) or len(active) < 2 or
                not all(type(n) is str and n for n in active) or
                len(active) != len(set(active))):
            raise ValueError("active path must be simple")
        if (active[0], active[-1]) != (source, target):
            return Result(None, w)
    active_edges = set(zip(active, active[1:])) if active else set()
    feasible = {}
    nodes = {source, target}
    for edge, link in links.items():
        spend()
        if (not isinstance(link, Link) or edge != (link.source, link.target) or
                not all(type(n) is str and n for n in edge) or
                any(not valid_int(v) for v in (link.capacity_kbps, link.load_kbps,
                    link.delay_us, link.loss_ppm, link.mtu, link.jitter_us)) or
                (link.measured_round is not None and not valid_int(link.measured_round))):
            raise ValueError("invalid topology edge")
        if forbidden.intersection(edge) or packet_octets > link.mtu:
            continue
        if profile.max_measurement_age_rounds is not None:
            if (link.measured_round is None or link.measured_round > current_round or
                    current_round - link.measured_round > profile.max_measurement_age_rounds):
                continue
        load = link.load_kbps + (0 if edge in active_edges else demand_kbps)
        if load > link.capacity_kbps:
            continue
        peak = (1_000_000 * load) // link.capacity_kbps
        additive = profile.delay_weight * link.delay_us + profile.jitter_weight * link.jitter_us
        feasible[edge] = (peak, additive, profile.loss_weight * link.loss_ppm)
        nodes.update(edge)
    if source in forbidden or target in forbidden:
        return Result(None, w)

    hops = min(limits.max_hops, len(nodes) - 1)
    best = None

    def rank(value):
        return (-value.candidate.policy_tier, value.score,
                0 if value.candidate.nodes == active else 1, value.candidate.nodes)

    def consider(path, tier=100):
        nonlocal best
        if len(path) - 1 > hops or (path[0], path[-1]) != (source, target):
            return
        spend(len(path) - 1)
        if any(edge not in feasible for edge in zip(path, path[1:])):
            return
        candidate = Candidate(path, tier)
        w.candidate_evaluations += 1
        value = evaluate(candidate, links, demand_kbps, packet_octets,
                         active=active, profile=profile, current_round=current_round)
        if value is not None and (best is None or rank(value) < rank(best)):
            best = value

    if policy_tiers is not None:
        for path, tier in policy_tiers.items():
            spend()
            if (not isinstance(path, tuple) or len(path) < 2 or
                    not all(type(n) is str and n for n in path) or
                    len(path) != len(set(path)) or type(tier) is not int):
                raise ValueError("invalid explicit path policy")
            consider(path, tier)
        return Result(best, w)

    if active is not None:
        consider(active)
    thresholds = sorted({v[0] for v in feasible.values()})
    if thresholds and profile.utilization_weight == 0:
        thresholds = thresholds[-1:]

    def suffix_cost(graph, start, budget, excluded):
        """Least additive cost over walks with at most budget edges."""
        w.dp_calls += 1
        distances = {target: 0}
        if start == target:
            return 0
        for _ in range(budget):
            next_distances = dict(distances)
            for a, b, cost in graph:
                spend()
                w.edge_scans += 1
                if a in excluded or b in excluded or b not in distances:
                    continue
                value = cost + distances[b]
                if a not in next_distances or value < next_distances[a]:
                    next_distances[a] = value
            if next_distances == distances:
                break
            distances = next_distances
        return distances.get(start)

    for threshold in thresholds:
        w.thresholds += 1
        if best is not None and profile.utilization_weight * threshold > best.score:
            break
        # min(A + W_loss * sum(loss), A + W_loss * cap).
        # Solve both additive branches; with zero loss weight they coincide.
        for raw in ((True, False) if profile.loss_weight else (True,)):
            graph = []
            by_source = {}
            for (a, b), (peak, additive, loss) in sorted(feasible.items()):
                spend()
                if peak > threshold:
                    continue
                cost = additive + (loss if raw else 0)
                graph.append((a, b, cost))
                by_source.setdefault(a, []).append((b, cost))
            optimum = suffix_cost(graph, source, hops, set())
            if optimum is None:
                continue
            bound = (profile.utilization_weight * threshold + optimum +
                     (0 if raw else profile.loss_weight * 1_000_000))
            if best is not None and bound > best.score:
                continue
            # Find the lexicographically least simple optimum. Exclude prefix
            # vertices. Nonnegative costs permit cycle removal in suffix walks.
            path = [source]
            used = {source}
            remaining, remaining_cost = hops, optimum
            while path[-1] != target:
                if remaining <= 0:
                    raise AssertionError("missing optimum suffix")
                for nxt, cost in by_source.get(path[-1], ()):
                    spend()
                    if nxt in used or cost > remaining_cost:
                        continue
                    tail = suffix_cost(graph, nxt, remaining - 1, used)
                    if tail is not None and cost + tail == remaining_cost:
                        path.append(nxt)
                        used.add(nxt)
                        remaining -= 1
                        remaining_cost -= cost
                        break
                else:
                    raise AssertionError("failed exact reconstruction")
            consider(tuple(path))
    return Result(best, w)
