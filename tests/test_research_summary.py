import unittest
from research.capacity_timeline import simulate
from research.summarize_timeline import summarize


class SummaryTests(unittest.TestCase):
    def test_counts_and_policy_order(self):
        rows = summarize(simulate(2027, 10, 12))
        self.assertEqual([r["policy"] for r in rows],
                         ["selected_path", "binary_drain", "partial_bound"])
        for row in rows:
            self.assertEqual(row["cases"], 10)
            self.assertEqual(row["admitted_cases"] + row["never_admitted_cases"], 10)

    def test_conservative_policies_zero_overload(self):
        rows = summarize(simulate(2027, 100, 12))
        for row in rows[1:]:
            self.assertEqual(row["over_capacity_intervals"], 0)


if __name__ == "__main__":
    unittest.main()
