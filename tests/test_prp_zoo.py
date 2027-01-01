import csv
from pathlib import Path
import unittest

from benchmarks.prp_zoo import check, distances, topology
from prpd.sim import Network


class HistoricalTopologyTests(unittest.TestCase):
    def test_inputs_and_archive(self):
        for name, count, links, cut in (("colt-2010", 153, 177, (13, 31)),
                                        ("cogentco", 197, 243, (4, 5))):
            edges = topology(name)
            self.assertEqual(len(set(edges)), links)
            self.assertIn(cut, edges)
            self.assertEqual(len(distances([e for e in edges if e != cut], 1)), count)
            archive = Path(__file__).resolve().parents[1] / "results" / f"prp-{name}.csv"
            with archive.open(newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 9)
            self.assertEqual({(r["phase"], r["traffic"]) for r in rows},
                             {(p, c) for p in ("initial", f"cut-{cut[0]}-{cut[1]}", "restored")
                              for c in ("balanced", "latency", "bulk")})
            for row in rows:
                self.assertEqual(int(row["pairs"]), count * (count - 1))
                self.assertGreater(int(row["ecmp_pairs"]), 0)
                self.assertEqual([int(row[k]) for k in ("missing", "invalid", "mismatched")],
                                 [0, 0, 0])

    def test_missing_ecmp_member_is_detected(self):
        edges = [(1, 2), (1, 3), (2, 4), (3, 4)]
        net = Network()
        for n in range(1, 5):
            net.router(n)
        for edge in edges:
            net.link(*edge)
        net.start(packet_version=3)
        net.run(2)
        self.assertTrue(all(row[-1] == 0 for row in check(net, edges, "before")))
        table = net.routers[1].fib["balanced"]
        prefix = net.routers[4].prefixes[0]
        table[prefix] = table[prefix][:1]
        self.assertEqual(next(check(net, edges, "after"))[-1], 1)
