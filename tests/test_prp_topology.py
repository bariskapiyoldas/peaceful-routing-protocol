"""Regression tests for bounded PRP topology discovery and metric integration."""
import unittest
from dataclasses import replace

from src.prp_multimetric import Link, Profile
from src.prp_topology import DiscoveryLimits, discover_paths, select_topology_path


class TestTopology(unittest.TestCase):
    def setUp(self):
        self.links = {
            ("a", "b"): Link("a", "b", 100, 30, 100, 10, 1500, measured_round=5),
            ("b", "d"): Link("b", "d", 100, 30, 100, 10, 1500, measured_round=5),
            ("a", "c"): Link("a", "c", 100, 20, 400, 10, 1500, measured_round=5),
            ("c", "d"): Link("c", "d", 100, 20, 400, 10, 1500, measured_round=5),
            ("b", "a"): Link("b", "a", 100, 0, 1, 0, 1500, measured_round=5),
        }

    def test_deterministic_loop_free_paths(self):
        self.assertEqual(discover_paths(self.links, "a", "d"),
                         (("a", "b", "d"), ("a", "c", "d")))

    def test_delay_profile_prefers_fast_path(self):
        profile = Profile(1, 0, 0, 0, max_measurement_age_rounds=2)
        result = select_topology_path(self.links, "a", "d", 10, 1400,
                                      profile=profile, current_round=6)
        self.assertEqual(result.candidate.nodes, ("a", "b", "d"))

    def test_link_failure_selects_alternative(self):
        links = dict(self.links)
        del links[("b", "d")]
        result = select_topology_path(links, "a", "d", 10, 1400)
        self.assertEqual(result.candidate.nodes, ("a", "c", "d"))

    def test_policy_denies_unauthorized_paths(self):
        result = select_topology_path(
            self.links, "a", "d", 10, 1400,
            policy_tiers={("a", "c", "d"): 200})
        self.assertEqual(result.candidate.nodes, ("a", "c", "d"))
        self.assertIsNone(select_topology_path(
            self.links, "a", "d", 10, 1400, policy_tiers={}))

    def test_stale_metric_fails_closed(self):
        profile = Profile(max_measurement_age_rounds=0)
        self.assertIsNone(select_topology_path(
            self.links, "a", "d", 10, 1400,
            profile=profile, current_round=6))

    def test_candidate_limit_rejects_partial_search(self):
        with self.assertRaises(ValueError):
            discover_paths(self.links, "a", "d", DiscoveryLimits(max_candidates=1))

    def test_hop_limit_and_forbidden_nodes(self):
        self.assertEqual(discover_paths(self.links, "a", "d",
                                        DiscoveryLimits(max_hops=1)), ())
        self.assertEqual(discover_paths(self.links, "a", "d",
                                        forbidden_nodes={"b"}),
                         (("a", "c", "d"),))

    def test_link_identity_rejected(self):
        bad = dict(self.links)
        bad[("a", "b")] = replace(bad[("a", "b")], source="x")
        with self.assertRaises(ValueError):
            discover_paths(bad, "a", "d")


if __name__ == "__main__":
    unittest.main()
