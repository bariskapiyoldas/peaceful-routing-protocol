"""Deterministic exact-selector comparison; no wall-clock or network claims."""
from collections import Counter
from itertools import permutations, product
from math import perm
import json
import random

from src.prp_exact_selection import SearchLimits, select_exact
from src.prp_multimetric import Link, Profile
from src.prp_topology import DiscoveryLimits, discover_paths, select_topology_path


def grid():
    rng = random.Random(4271)
    totals = Counter()
    profiles = (Profile(1,0,0,0), Profile(1,1,1,1),
                Profile(0,1,0,0), Profile(0,0,0,0),
                Profile(2,3,1,4,max_measurement_age_rounds=2))
    for n, trial in product(range(4,8), range(20)):
        nodes = tuple(chr(97+i) for i in range(n))
        source, target = nodes[0], nodes[-1]
        links = {}
        for a,b in permutations(nodes,2):
            if rng.randrange(100) < 65:
                links[a,b] = Link(a,b,100,rng.randrange(0,91,10),
                    rng.randrange(0,8),rng.choice((0,1,50_000,600_000,900_000)),
                    rng.choice((1280,1500)),rng.randrange(0,5),
                    rng.choice((None,2,4,5,6)))
        hops = rng.randrange(1,n)
        active = (source,nodes[1],target) if trial % 2 == 0 else None
        forbidden = {nodes[2]} if trial % 3 == 0 else set()
        paths = discover_paths(links,source,target,DiscoveryLimits(hops,10000),
                               forbidden_nodes=forbidden)
        policy = {p: rng.choice((-1,100,200)) for p in paths if rng.randrange(2)}
        for profile, packet, explicit in product(profiles,(1200,1400),(False,True)):
            context = dict(active=active,profile=profile,current_round=5,
                           forbidden_nodes=forbidden,policy_tiers=policy if explicit else None)
            old = select_topology_path(links,source,target,10,packet,
                 limits=DiscoveryLimits(hops,10000),**context)
            new = select_exact(links,source,target,10,packet,
                 limits=SearchLimits(max_hops=hops),**context)
            assert old == new.evaluation, (n,trial,profile,packet,explicit,old,new)
            totals["cases"] += 1
            totals["no_feasible_path"] += int(old is None)
            totals["exact_matches"] += 1
            totals["complete_topology_paths_enumerated"] += len(paths)
            totals["exact_candidate_evaluations"] += new.work.candidate_evaluations
            totals["exact_work_units"] += new.work.units
    return dict(totals)


def dense():
    results = []
    # All links have equal projected load and positive delay. The unique
    # optimal answer is the direct edge. The baseline path count is analytic.
    for n in (6,8,10,12,16,24):
        nodes = ("a", *(f"m{i:02}" for i in range(n-2)), "z")
        links = {(a,b):Link(a,b,100,20,1,0,1500) for a,b in permutations(nodes,2)}
        hops = min(8,n-1)
        answer = select_exact(links,"a","z",10,1400,profile=Profile(1,0,1,0),
                              limits=SearchLimits(max_hops=hops))
        count = sum(perm(n-2,k) for k in range(hops))
        assert answer.evaluation.candidate.nodes == ("a","z")
        if n <= 8:
            exhaustive = select_topology_path(links,"a","z",10,1400,
                profile=Profile(1,0,1,0),limits=DiscoveryLimits(hops,count))
            assert exhaustive == answer.evaluation
        results.append({"nodes":n,"edges":len(links),"max_hops":hops,
                        "simple_paths_analytic":count,
                        "exhaustive_checked":n<=8,
                        "exact_candidate_evaluations":answer.work.candidate_evaluations,
                        "exact_work_units":answer.work.units,
                        "exact_dp_edge_scans":answer.work.edge_scans})
    return results


if __name__ == "__main__":
    print(json.dumps({"grid":grid(),"homogeneous_complete_graphs":dense()},indent=2,
                     sort_keys=True))
