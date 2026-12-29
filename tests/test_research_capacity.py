"""Checks for the bounded analytical experiment, not real packet measurements."""
import unittest

from research.capacity_baselines import evaluate, run


class CapacityBaselinesTests(unittest.TestCase):
    def test_known_counterexample(self):
        results = {r["strategy"]: r for r in evaluate(38, 38, False)}
        self.assertEqual(results["selected_path"]["unsafe_admission"], 1)
        self.assertEqual(results["binary_drain"]["admitted"], 0)
        self.assertEqual(results["partial_bound"]["admitted"], 0)

    def test_partial_bound_advantage(self):
        results = {r["strategy"]: r for r in evaluate(15, 20, False)}
        self.assertEqual(results["binary_drain"]["admitted"], 0)
        self.assertEqual(results["partial_bound"]["admitted"], 1)
        self.assertEqual(results["partial_bound"]["unsafe_admission"], 0)

    def test_partial_bound_safety_for_all_integer_cases(self):
        for upper in range(39):
            for actual in range(upper + 1):
                partial = evaluate(actual, upper, False)[2]
                self.assertEqual(partial["unsafe_admission"], 0)

    def test_seeded_reproducibility(self):
        self.assertEqual(run(2027, 50), run(2027, 50))
        self.assertEqual(len(run(2027, 50)), 150)

    def test_reject_inconsistent_evidence(self):
        with self.assertRaises(ValueError):
            evaluate(10, 5, False)
        with self.assertRaises(ValueError):
            evaluate(1, 1, True)


if __name__ == "__main__":
    unittest.main()
