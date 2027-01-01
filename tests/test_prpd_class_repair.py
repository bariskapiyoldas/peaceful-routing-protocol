"""Check all-branch diagnostics and replay the published cross-class counterexample."""
import csv
from itertools import product
from pathlib import Path
import unittest

from benchmarks.prpd_class_repair import run
from prpd.diagnostics import Reachability, inspect_paths
from prpd.metrics import CLASSES


class ClassRepairTests(unittest.TestCase):
    def test_overlapping_outcomes(self):
        graph = {1: [(4, 1), (2, 2), None], 2: [(1, 2), (4, 5)]}
        self.assertEqual(inspect_paths(graph, 1, 4), Reachability(True, True, 7))
        graph[1].reverse()
        self.assertEqual(inspect_paths(graph, 1, 4), Reachability(True, True, 7))

    def test_converging_branches_are_not_cycles(self):
        graph = {1: [(2, 2), (3, 1)], 2: [(4, 3)], 3: [(4, 1)], 4: [(5, 1)]}
        self.assertEqual(inspect_paths(graph, 1, 5), Reachability(False, False, 6))
        self.assertEqual(inspect_paths({}, 1, 2), Reachability(False, True, None))
        self.assertEqual(inspect_paths({}, 1, 1), Reachability(False, False, 0))

    def test_matrix_and_replay(self):
        path = Path(__file__).resolve().parents[1] / "results/prpd-class-repair.csv"
        with path.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        keys = set(product(range(1, 5), ("1-5", "2-3"), (0, 1), (0, 300), CLASSES))
        for row in rows:
            keys.remove((int(row["seed"]), row["cut"], int(row["lfa"]),
                         int(row["delay_ms"]), row["traffic_class"]))
            self.assertEqual(int(row["final_affected"]), 0)
        self.assertFalse(keys)
        example = list(run(1, (2, 3), True, 300))
        self.assertEqual([r["loop_samples"] for r in example], [0, 22, 0])
        for row in example:
            self.assertIn({k: str(v) for k, v in row.items()}, rows)
