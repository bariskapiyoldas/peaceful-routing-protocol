"""Independent exhaustive oracle and adversarial exact-selection cases."""
from itertools import permutations
from unittest import TestCase
from benchmarks.prp_exact_selection import dense, grid
from src.prp_exact_selection import SearchLimit, SearchLimits, select_exact
from src.prp_multimetric import Link, Profile
from src.prp_topology import DiscoveryLimits, select_topology_path


def graph(rows):
    return {(a,b): Link(a,b,100,20,d,l,1500) for a,b,d,l in rows}


class ExactSelection(TestCase):
    def test_grid(self):
        result = grid()
        self.assertEqual(result["cases"],1600)
        self.assertEqual(result["exact_matches"],1600)
        self.assertGreater(result["no_feasible_path"],0)
        self.assertGreater(result["complete_topology_paths_enumerated"],0)
        print("PRP exact grid:", result)

    def test_dense(self):
        results = dense()
        self.assertEqual(len(results),6)
        self.assertEqual(results[-1]["nodes"],24)
        self.assertEqual(results[-1]["exact_candidate_evaluations"],1)
        self.assertGreater(results[-1]["simple_paths_analytic"],1000000)
        self.assertEqual([r["exact_work_units"] for r in results],
                         [366,904,1810,3180,7696,26520])
        print("PRP exact dense:", results)

    def test_capped_loss_requires_second_additive_branch(self):
        links = graph((("a","b",1,800000),("b","z",1,800000),
                       ("a","c",10,500000),("c","z",10,500000)))
        result = select_exact(links,"a","z",10,1400,profile=Profile(1,1,0,0))
        self.assertEqual(result.evaluation.candidate.nodes,("a","b","z"))
        self.assertEqual(result.evaluation.score,1000002)

    def test_utilization_threshold_and_additive_tradeoff(self):
        links = graph((("a","b",1,0),("b","z",1,0),("a","c",20,0),("c","z",20,0)))
        links["a","b"] = Link("a","b",100,80,1,0,1500)
        for weight in (0,1,100000):
            profile = Profile(weight,0,1,0)
            self.assertEqual(select_exact(links,"a","z",10,1400,profile=profile).evaluation,
                select_topology_path(links,"a","z",10,1400,profile=profile))

    def test_zero_cost_cycles_hop_limit_and_lex_path(self):
        nodes = ("a","b","c","z")
        links = graph((a,b,0,0) for a,b in permutations(nodes,2))
        profile = Profile(0,0,0,0)
        for hops, expected in ((1,("a","z")),(2,("a","b","z")),(3,("a","b","c","z"))):
            value = select_exact(links,"a","z",10,1400,profile=profile,
                                 limits=SearchLimits(max_hops=hops)).evaluation
            self.assertEqual(value.candidate.nodes,expected)
        active = ("a","z")
        self.assertEqual(select_exact(links,"a","z",10,1400,profile=profile,
                                      active=active).evaluation.candidate.nodes,active)
        reversed_links = dict(reversed(list(links.items())))
        self.assertEqual(select_exact(links,"a","z",10,1400,profile=profile).evaluation,
                         select_exact(reversed_links,"a","z",10,1400,profile=profile).evaluation)

    def test_explicit_policy_tier_precedes_score_and_denies_other_paths(self):
        links = graph((("a","z",0,0),("a","b",100,0),("b","z",100,0)))
        value = select_exact(links,"a","z",10,1400,
            policy_tiers={("a","z"):100,("a","b","z"):200}).evaluation
        self.assertEqual(value.candidate.nodes,("a","b","z"))
        self.assertIsNone(select_exact(links,"a","z",10,1400,policy_tiers={}).evaluation)

    def test_work_exhaustion_returns_no_partial_result(self):
        links = graph((a,b,1,0) for a,b in permutations(("a","b","c","z"),2))
        with self.assertRaises(SearchLimit):
            select_exact(links,"a","z",10,1400,active=("a","z"),
                         limits=SearchLimits(max_work=len(links)+1))
        with self.assertRaises(SearchLimit):
            select_exact(links,"a","z",10,1400,limits=SearchLimits(max_edges=1))
        with self.assertRaises(SearchLimit):
            select_exact(links,"a","z",10,1400,
                         policy_tiers={("a","z"):1,("a","b","z"):2},
                         limits=SearchLimits(max_policy_paths=1))

    def test_disconnected_graph_and_faults(self):
        links = graph((("a","b",1,0),("b","c",1,0),("c","a",1,0),
                       ("b","z",1,0),("c","z",1,0)))
        for failed in ((),(("b","z"),),(("b","z"),("c","z"))):
            remaining = {e:l for e,l in links.items() if e not in failed}
            self.assertEqual(select_exact(remaining,"a","z",10,1400).evaluation,
                             select_topology_path(remaining,"a","z",10,1400))

    def test_stale_metric_and_active_shared_edge(self):
        links = {("a","b"):Link("a","b",100,100,1,0,1500,measured_round=10),
                 ("b","z"):Link("b","z",100,100,1,0,1500,measured_round=10)}
        profile = Profile(1,0,0,0,max_measurement_age_rounds=1)
        active = ("a","b","z")
        self.assertIsNotNone(select_exact(links,"a","z",10,1400,
                             profile=profile,current_round=11,active=active).evaluation)
        self.assertIsNone(select_exact(links,"a","z",10,1400,
                             profile=profile,current_round=12,active=active).evaluation)
        self.assertIsNone(select_exact(links,"a","z",10,1400,
                             profile=profile,current_round=11).evaluation)
