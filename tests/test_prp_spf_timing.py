import csv
import unittest
from pathlib import Path

from benchmarks.prp_spf_timing import matrix, trial
from prpd.metrics import CLASSES


class TimingTests(unittest.TestCase):
    def test_matrix(self):
        path = Path(__file__).resolve().parents[1] / "results/prp-spf-timing.csv"
        remaining = set(matrix())
        with path.open(newline="") as source:
            for row in csv.DictReader(source):
                remaining.remove((int(row["gap_ms"]), int(row["live"]), int(row["burst"]),
                                  row["mode"], int(row["boot"]), int(row["delay_us"])))
                for cls in CLASSES:
                    lost = int(row[cls + "_unreachable"]) + int(row[cls + "_loop"])
                    self.assertLessEqual(lost, int(row[cls + "_final_from_ms"]))
                    self.assertLess(int(row[cls + "_final_from_ms"]), 1000)
                if row["mode"] not in ("withdrawal", "standby"):
                    self.assertEqual(int(row["advanced"]), 0)
        self.assertFalse(remaining)

    def test_isolated_scheduler(self):
        for mode, expected in (("baseline", 80), ("r2", 80), ("r3", 0), ("both", 0)):
            row = trial(75, False, True, mode)
            for cls in CLASSES:
                self.assertEqual(row[cls + "_loop"], expected)
                self.assertEqual(row[cls + "_unreachable"], 1)

    def test_standby_pair(self):
        for live in (0, 1):
            row = trial(75, live, True, "standby")
            self.assertGreater(row["advanced"], 0)
            for cls in CLASSES:
                self.assertEqual(row[cls + "_loop"], live)
                self.assertEqual(row[cls + "_unreachable"], 1 - live)
                self.assertEqual(row[cls + "_final_from_ms"], 76 + live)

    def test_longer_link_preserves_class_difference(self):
        row = trial(75, True, True, "standby", delay_us=5000)
        self.assertEqual(row["balanced_loop"], 6)
        self.assertEqual(row["balanced_unreachable"], 1)
        self.assertEqual(row["bulk_unreachable"], 0)
        self.assertEqual(row["advanced"], 0)
