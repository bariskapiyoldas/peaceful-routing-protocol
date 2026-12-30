"""HELLO/adjacency model regression tests."""
import unittest

from src.prp_adjacency import AdjacencyLab
from src.prp_multimetric import Link


def link(a, b):
    return Link(a, b, 100, 20, 10, 0, 1500)


class TestAdjacency(unittest.TestCase):
    def setUp(self):
        self.lab = AdjacencyLab(dead_interval=3)
        for name in ("a", "b", "c"):
            self.lab.add(name)
        self.lab.connect("a", "b", link("a", "b"), link("b", "a"))
        self.lab.connect("b", "c", link("b", "c"), link("c", "b"))

    def advance(self, rounds):
        for _ in range(rounds):
            self.lab.step()

    def test_requires_bidirectional_hello(self):
        self.advance(1)
        self.assertIsNone(self.lab.select("a", "c", 10, 1400))
        self.advance(1)
        self.assertEqual(self.lab.select("a", "c", 10, 1400).candidate.nodes,
                         ("a", "b", "c"))

    def test_hello_timeout_withdraws_links(self):
        self.advance(2)
        self.lab.block("b", "c")
        self.lab.block("c", "b")
        self.advance(3)
        self.assertIsNone(self.lab.select("a", "c", 10, 1400))
        self.assertEqual(self.lab.linkstate.nodes["b"].database["b"].links,
                         (link("b", "a"),))

    def test_one_way_failure_not_accepted(self):
        self.advance(2)
        self.lab.block("b", "c")
        self.advance(3)
        self.assertIsNone(self.lab.select("a", "c", 10, 1400))

    def test_recovery_after_hello_returns(self):
        self.advance(2)
        self.lab.block("b", "c")
        self.lab.block("c", "b")
        self.advance(3)
        self.lab.block("b", "c", False)
        self.lab.block("c", "b", False)
        self.advance(2)
        self.assertEqual(self.lab.select("a", "c", 10, 1400).candidate.nodes,
                         ("a", "b", "c"))

    def test_stale_hello_cannot_roll_back_timestamp(self):
        self.advance(2)
        node = self.lab.nodes["b"]
        node.receive_hello("a", 0, True)
        self.assertEqual(node.neighbors["a"].last_hello_round, 2)

    def test_periodic_refresh_prevents_false_expiration(self):
        self.advance(25)
        self.assertEqual(self.lab.select("a", "c", 10, 1400).candidate.nodes,
                         ("a", "b", "c"))
        self.assertIn("c", self.lab.linkstate.nodes["a"].database)

    def test_partition_ages_unreachable_origin(self):
        self.advance(2)
        self.lab.block("b", "c")
        self.lab.block("c", "b")
        self.advance(15)
        self.assertNotIn("c", self.lab.linkstate.nodes["a"].database)
        self.assertIsNone(self.lab.select("a", "c", 10, 1400))

    def test_partition_recovery_restores_newer_lsa(self):
        self.advance(2)
        self.lab.block("b", "c")
        self.lab.block("c", "b")
        self.advance(15)
        self.lab.block("b", "c", False)
        self.lab.block("c", "b", False)
        self.advance(3)
        self.assertIn("c", self.lab.linkstate.nodes["a"].database)
        self.assertEqual(self.lab.select("a", "c", 10, 1400).candidate.nodes,
                         ("a", "b", "c"))

    def test_bad_dead_interval(self):
        with self.assertRaises(ValueError):
            AdjacencyLab(dead_interval=0)


if __name__ == "__main__":
    unittest.main()
