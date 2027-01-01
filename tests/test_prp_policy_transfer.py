import csv
import unittest
from itertools import product
from pathlib import Path

from benchmarks.prp_policy_transfer import CASES, POLICIES, run, saturation
from verification.ingress_policy import Ingress, Level


class TransferTests(unittest.TestCase):
    def test_threshold_and_backoff(self):
        level = Level()
        self.assertEqual(level.observe(0.7, 0), 3)
        self.assertEqual(level.observe(0.6, 5), 3)
        self.assertEqual(level.observe(0.59, 10), 3)
        self.assertEqual(level.observe(0.59, 39), 3)
        self.assertEqual(level.observe(0.59, 40), 1)
        self.assertEqual(level.observe(0.90, 45), 9)
        self.assertEqual(level.hold, 60)
        self.assertEqual(level.observe(0.8, 50), 9)

    def test_load_saturation_and_delayed_sample(self):
        self.assertEqual(saturation(0, 0, (1, 0.9)), 1)
        self.assertEqual(saturation(1, 0, (1, 0.9)), 1)
        self.assertEqual(saturation(0, 0, (1, 1)), 0)
        self.assertEqual(Ingress((1000, 800)).select((0.9, 0.5), 8), 1)

    def test_archive_accounting(self):
        csv_path = Path(__file__).resolve().parents[1] / "results/prp-policy-transfer.csv"
        with csv_path.open(newline="") as f:
            records = list(csv.DictReader(f))
        expected = set(product(CASES, (0, 5)))
        for record in records:
            case, lag = record["case"], int(record["extra_lag_s"])
            expected.remove((case, lag))
            caps, first, second, seconds = CASES[case]
            for policy in (*POLICIES, "replay"):
                trace = record[policy]
                self.assertEqual(len(trace), 120)
                self.assertTrue(set(trace) <= {"A", "B"})
                self.assertTrue(trace.startswith("A" * (1 + lag // 5)))
                if policy in ("ingress", "replay"):
                    differences = sum(a != b for a, b in zip(trace, record["prp_load"]))
                    self.assertEqual(differences, int(record[policy + "_differences"]))
                if policy == "replay":
                    continue
                # Background alone is always below capacity on either path.
                excess = switches = 0
                for i, choice in enumerate(trace):
                    bg = (first, second)[(i // (seconds // 5)) % 2]
                    j = "AB".index(choice)
                    excess += max(0, bg[j] + 600 - caps[j]) * 5
                    switches += i > 0 and choice != trace[i-1]
                self.assertEqual(int(record[policy + "_excess_mbit"]), excess)
                self.assertEqual(int(record[policy + "_changes"]), switches)
            if case == "asymmetric" and lag == 5:
                self.assertEqual(record, {k: str(v) for k, v in run(case, 1).items()})
        self.assertFalse(expected)
