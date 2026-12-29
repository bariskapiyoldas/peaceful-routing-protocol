import unittest
from research.verify_paper_results import report, markdown


class ResearchPaperResultTests(unittest.TestCase):
    def test_recompute_and_format(self):
        result = report(seed=2027, cases=25, steps=12)
        self.assertEqual(result["summary"][0]["admitted_cases"], 25)
        self.assertIn("Seed 2027", markdown([result]))

    def test_same_seed_same_summary(self):
        self.assertEqual(report(2027, 25, 12), report(2027, 25, 12))


if __name__ == "__main__":
    unittest.main()
