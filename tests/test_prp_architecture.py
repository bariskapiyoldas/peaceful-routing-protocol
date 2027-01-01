"""Sanity checks and an accounting replay of every archived routing decision."""
import csv
import unittest
from pathlib import Path
from itertools import product
from benchmarks.prp_architecture import DEMANDS, PATTERNS, POLICIES, background, fit, row

RESULT = Path(__file__).resolve().parents[1] / "results" / "prp-architecture.csv"


class ArchitectureTests(unittest.TestCase):
    def test_fit_boundary(self):
        self.assertEqual(fit(0, [1000, 0], 600), 0)
        self.assertEqual(fit(0, [1001, 400], 600), 1)
        self.assertEqual(fit(0, [1001, 401], 600), 0)
        self.assertEqual(fit(1, [0, 1300], 800), 0)

    def test_archive(self):
        expected = set(product(PATTERNS, DEMANDS, POLICIES))
        with RESULT.open(newline="") as stream:
            for item in csv.DictReader(stream):
                pattern, demand, policy = item["pattern"], int(item["demand_mbps"]), item["policy"]
                expected.remove((pattern, demand, policy))
                paths = "".join(r[0] * int(r[1:]) for r in item["path_runs"].split())
                self.assertEqual(len(paths), 120)
                self.assertLessEqual(set(paths), {"A", "B"})
                changes = [i for i in range(1, 120) if paths[i] != paths[i-1]]
                self.assertEqual(len(changes), int(item["changes"]))
                self.assertEqual(sum(i >= 60 for i in changes), int(item["last_half_changes"]))
                overloads = sum(demand + background(pattern, i)["AB".index(p)] > 1000
                                for i, p in enumerate(paths))
                self.assertEqual(overloads * 5, int(item["overloaded_seconds"]))
                self.assertEqual(overloads * 5 * max(0, demand - 500), int(item["excess_mbit"]))
                if policy in ("fixed_a", "prp_default", "fixed_b"):
                    self.assertEqual(paths, ("B" if policy == "fixed_b" else "A") * 120)
                if policy in ("fit", "saturation"):
                    # The grid never hits exactly 1 Gbit/s and the idle path always fits.
                    self.assertEqual(paths, self.fit_paths(pattern, demand))
                if pattern == "quiet" and demand == 800 and policy == "prp_load":
                    self.assertEqual({k: str(v) for k, v in row(pattern, demand, policy).items()}, item)
        self.assertFalse(expected)

    def test_reported_comparisons(self):
        with RESULT.open(newline="") as stream:
            volumes = {(r["pattern"], r["demand_mbps"], r["policy"]): int(r["excess_mbit"])
                       for r in csv.DictReader(stream)}
        for control, expected in (("prp_default", (4, 10, 1)), ("saturation", (0, 10, 5))):
            differences = [volumes[p, d, "prp_load"] - volumes[p, d, control]
                           for p, d, policy in volumes if policy == control]
            self.assertEqual((sum(x < 0 for x in differences), differences.count(0),
                              sum(x > 0 for x in differences)), expected)

    @staticmethod
    def fit_paths(pattern, demand):
        path, result = 0, ""
        for i in range(120):
            result += "AB"[path]
            if background(pattern, i)[path] + demand > 1000:
                path = 1 - path
        return result
