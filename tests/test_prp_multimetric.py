import unittest

from src.prp_multimetric import Candidate, Link, Profile, best_path, evaluate


class TestMultiMetric(unittest.TestCase):
    def setUp(self):
        self.links = {
            ("a", "b"): Link("a", "b", 100, 70, 100, 200, 1500, 20),
            ("b", "d"): Link("b", "d", 100, 70, 100, 200, 1500, 20),
            ("a", "c"): Link("a", "c", 100, 20, 300, 10, 1500, 5),
            ("c", "d"): Link("c", "d", 100, 20, 300, 10, 1500, 5),
        }
        self.fast = Candidate(("a", "b", "d"))
        self.spare = Candidate(("a", "c", "d"))

    def test_utilization_selects_spare_path(self):
        winner = best_path([self.fast, self.spare], self.links, 10, 1400)
        self.assertEqual(winner.candidate.nodes, self.spare.nodes)

    def test_delay_only_selects_fast_path(self):
        profile = Profile(delay_weight=1, loss_weight=0,
                          utilization_weight=0)
        winner = best_path([self.fast, self.spare], self.links, 10,
                           1400, profile=profile)
        self.assertEqual(winner.candidate.nodes, self.fast.nodes)

    def test_policy_overrides_metric_score(self):
        high_policy = Candidate(("a", "b", "d"), policy_tier=200)
        winner = best_path([high_policy, self.spare], self.links, 10, 1400)
        self.assertEqual(winner.candidate.nodes, high_policy.nodes)

    def test_capacity_admission(self):
        self.assertIsNone(evaluate(self.fast, self.links, 31, 1400))

    def test_mtu_admission(self):
        self.assertIsNone(evaluate(self.fast, self.links, 10, 1501))

    def test_old_path_capacity_reserved(self):
        # Active path demand is already accounted for; it must not be
        # double charged on shared links.
        self.assertIsNotNone(evaluate(self.fast, self.links, 30, 1400,
                                      active=self.fast.nodes))
        # Moving onto another nearly full path would require spare capacity.
        self.assertIsNone(evaluate(self.fast, self.links, 31, 1400,
                                   active=self.spare.nodes))

    def test_stable_tie_break(self):
        profile = Profile(0, 0, 0, 0)
        winner = best_path([self.fast, self.spare], self.links, 10, 1400,
                           active=self.spare.nodes, profile=profile)
        self.assertEqual(winner.candidate.nodes, self.spare.nodes)

    def test_freshness_rejects_missing_and_stale_samples(self):
        from dataclasses import replace
        profile = Profile(max_measurement_age_rounds=2)
        self.assertIsNone(best_path([self.fast], self.links, 10, 1400,
                                    profile=profile, current_round=10))
        fresh = {edge: replace(link, measured_round=9)
                 for edge, link in self.links.items()}
        self.assertIsNotNone(best_path([self.fast], fresh, 10, 1400,
                                      profile=profile, current_round=10))
        stale = {edge: replace(link, measured_round=7)
                 for edge, link in self.links.items()}
        self.assertIsNone(best_path([self.fast], stale, 10, 1400,
                                    profile=profile, current_round=10))
        future = {edge: replace(link, measured_round=11)
                  for edge, link in self.links.items()}
        self.assertIsNone(best_path([self.fast], future, 10, 1400,
                                    profile=profile, current_round=10))

    def test_freshness_requires_round(self):
        with self.assertRaises(ValueError):
            best_path([self.fast], self.links, 10, 1400,
                      profile=Profile(max_measurement_age_rounds=2))

    def test_rejects_inconsistent_link_identity(self):
        bad = dict(self.links)
        bad[("a", "b")] = Link("x", "b", 100, 20, 100, 1, 1500)
        self.assertIsNone(evaluate(self.fast, bad, 10, 1400))

    def test_active_path_endpoints_must_match(self):
        self.assertIsNone(evaluate(self.fast, self.links, 10, 1400,
                                   active=("a", "c")))

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            Link("a", "b", 100, 101, 1, 0, 1500)


if __name__ == "__main__":
    unittest.main()
