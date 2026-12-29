import unittest
from research.capacity_timeline import simulate


class TimelineTests(unittest.TestCase):
    def test_determinism(self):
        self.assertEqual(simulate(2027, 10, 12), simulate(2027, 10, 12))

    def test_conservative_rules_never_overload_under_assumptions(self):
        rows = simulate(2027, 100, 12)
        for row in rows:
            if row["policy"] in ("binary_drain", "partial_bound"):
                self.assertEqual(row["over_capacity"], 0)

    def test_all_policies_share_identical_exogenous_traffic(self):
        rows = simulate(2027, 10, 12)
        for case in range(10):
            for second in range(12):
                group = [r for r in rows if r["case_id"] == case and r["second"] == second]
                self.assertEqual(len({r["old_actual"] for r in group}), 1)
                self.assertEqual(len(group), 3)

    def test_reject_invalid_input(self):
        with self.assertRaises(ValueError):
            simulate(2027, 0, 12)


if __name__ == "__main__":
    unittest.main()
