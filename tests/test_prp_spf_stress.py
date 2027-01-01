import csv
import unittest
from pathlib import Path

from benchmarks.prp_spf_stress import CLASSES, WINDOW, matrix, trial


class StressTests(unittest.TestCase):
    def test_pairs_and_replay(self):
        path = Path(__file__).resolve().parents[1] / "results/prp-spf-stress.csv"
        with path.open(newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(rows), 432)
        for args, row in zip(matrix(), rows, strict=True):
            self.assertEqual(list(map(str, args)), list(row.values())[:7])
            if not args[4]:
                self.assertEqual(row["dropped"], "0")
            if not args[-1]:
                self.assertEqual(row["advanced"], "0")
            for cls in CLASSES:
                loop, missing, unsafe, final = (int(row[f"{cls}_{k}"])
                                                for k in ("loop", "missing", "unsafe", "final"))
                self.assertLessEqual(max(loop, missing), unsafe)
                self.assertLessEqual(unsafe, loop + missing)
                self.assertLessEqual(unsafe, final)
                self.assertLessEqual(final, WINDOW)
            if args[:6] == ("mesh", 25, 0, 10, 5, 1):
                self.assertEqual(row, {k: str(v) for k, v in trial(*args).items()})
                self.assertEqual(int(row["balanced_unsafe"]), 1 if args[-1] else 8)

    def test_parallel_branches_overlap(self):
        row = trial("parallel", 25, 0, 0, 0, 1, 0)
        self.assertEqual(row["balanced_loop"], 7)
        self.assertEqual(row["balanced_missing"], 8)
        self.assertEqual(row["balanced_unsafe"], 8)

    def test_relay_without_direct_neighbor(self):
        row = trial("relay", 75, 1, 10, 5, 2, 1)
        self.assertEqual(row["advanced"], 0)
