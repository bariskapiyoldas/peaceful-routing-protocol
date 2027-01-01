import csv
import unittest
from itertools import product
from pathlib import Path

from benchmarks.prp_boundary import EVENTS, TARGET, permitted, run
from prpd.metrics import CLASSES


class BoundaryTests(unittest.TestCase):
    def test_export_policy(self):
        for neighbor in (4, 5, 6):
            self.assertFalse(permitted(neighbor, TARGET, (1, 4)))
            self.assertFalse(permitted(neighbor, TARGET, (1, 5, 4)))
            self.assertTrue(permitted(neighbor, (0x0A000700, 24), (1, 7)))
        self.assertTrue(permitted(7, TARGET, (1, 5, 4)))
        self.assertFalse(permitted(7, TARGET, (1, 5)))
        self.assertFalse(permitted(7, (TARGET[0], 16), (1, 4)))

    def test_matrix_and_paired_replay(self):
        path = Path(__file__).resolve().parents[1] / "results/prp-boundary.csv"
        with path.open(newline="") as f:
            rows = list(csv.DictReader(f))
        remaining = set(product(EVENTS, range(1, 4), (0, 1), CLASSES))
        for row in rows:
            remaining.remove((row["case"], int(row["boot"]), int(row["burst"]), row["traffic"]))
            self.assertEqual(sum(int(row[k]) for k in ("peer", "provider", "unreachable", "loop")), 1000)
            self.assertEqual(int(row["tables_from_5"]) > 0, bool(int(row["burst"])))
        self.assertFalse(remaining)
        for burst in (0, 1):
            for actual in run("internal_first", burst=burst):
                self.assertIn({k: str(v) for k, v in actual.items()}, rows)

    def test_recorded_loop_witness(self):
        # Characterize the frozen implementation. Revisit when testing a mitigation.
        trace = []
        rows = list(run("internal_first_75", burst=True, trace=trace))
        self.assertEqual([r["loop"] for r in rows], [80] * len(CLASSES))
        self.assertIn((76, ("to3",), ("to3",), ("to2",)), trace)
        self.assertEqual(trace[-1], (156, ("to3",), ("to3",), ("to5",)))
        self.assertTrue(all(r["loop"] == 0 for r in run("internal_first_75")))

    def test_live_withdrawal_pair(self):
        for boot in (1, 2, 3):
            for burst, end in ((False, 77), (True, 156)):
                with self.subTest(boot=boot, burst=burst):
                    trace = []
                    rows = list(run("internal_first_75", boot, burst, trace, live=True))
                    self.assertEqual(trace, [
                        (0, ("to3",), ("to4",), ("to2",)),
                        (76, ("to3",), ("to3",), ("to2",)),
                        (end, ("to3",), ("to3",), ("to5",)),
                    ])
                    for row in rows:
                        self.assertEqual(row["loop"], end - 76)
                        self.assertEqual(row["unreachable"], 0)
                        self.assertEqual(row["final_from_ms"], end)
