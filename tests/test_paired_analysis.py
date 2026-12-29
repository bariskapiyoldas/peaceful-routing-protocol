import unittest
from research.paired_analysis import analyze


class PairedAnalysisTests(unittest.TestCase):
    def test_reproducibility(self):
        self.assertEqual(analyze(2027, 20, 12), analyze(2027, 20, 12))

    def test_intervals_and_counts(self):
        rows = analyze(2027, 20, 12)
        for row in rows:
            if row["metric"] in ("admit", "over"):
                self.assertGreaterEqual(float(row["wilson_low"]), 0)
                self.assertLessEqual(float(row["wilson_high"]), 1)
                self.assertLessEqual(row["count"], row["cases"])

    def test_pairing(self):
        rows = analyze(2027, 20, 12)
        self.assertEqual(len(rows), 8)


if __name__ == "__main__":
    unittest.main()
