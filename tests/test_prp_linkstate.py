"""Tests for the PRP bounded link-state dissemination model."""
import unittest

from src.prp_linkstate import LSA, LinkStateLab, MAX_LSA_SEQUENCE
from src.prp_multimetric import Link, Profile


def link(a, b, delay=10):
    return Link(a, b, 100, 20, delay, 0, 1500, measured_round=3)


class TestLinkState(unittest.TestCase):
    def setUp(self):
        self.lab = LinkStateLab()
        for name in ("a", "b", "c", "d"):
            self.lab.add(name)
        for a, b in (("a", "b"), ("b", "c"), ("c", "d")):
            self.lab.connect(a, b)
        self.lab.nodes["a"].originate((link("a", "b"),))
        self.lab.nodes["b"].originate((link("b", "c"),))
        self.lab.nodes["c"].originate((link("c", "d"),))
        self.lab.nodes["d"].originate(())

    def test_flood_reaches_all_nodes(self):
        self.lab.flood()
        for node in self.lab.nodes.values():
            self.assertEqual(set(node.database), {"a", "b", "c", "d"})

    def test_route_selection_after_flood(self):
        self.lab.flood()
        result = self.lab.nodes["a"].select(
            "d", 10, 1400,
            profile=Profile(1, 0, 0, 0, max_measurement_age_rounds=1),
            current_round=4)
        self.assertEqual(result.candidate.nodes, ("a", "b", "c", "d"))

    def test_new_sequence_replaces_old_links(self):
        self.lab.flood()
        self.lab.nodes["b"].originate(())
        self.lab.flood()
        self.assertIsNone(self.lab.nodes["a"].select("d", 10, 1400))

    def test_stale_lsa_cannot_overwrite_new(self):
        node = self.lab.nodes["a"]
        old = node.database["a"]
        node.originate(())
        self.assertFalse(node.install(old))
        self.assertEqual(node.database["a"].links, ())

    def test_conflicting_sequence_is_rejected(self):
        self.lab.flood()
        node = self.lab.nodes["b"]
        with self.assertRaises(ValueError):
            node.install(LSA("a", 1, (link("a", "c"),)))

    def test_origin_cannot_advertise_another_nodes_links(self):
        with self.assertRaises(ValueError):
            LSA("a", 2, (link("b", "c"),))

    def test_partition_does_not_claim_global_convergence(self):
        self.lab.disconnect("b", "c")
        self.lab.flood()
        self.assertNotIn("d", self.lab.nodes["a"].database)
        self.assertNotIn("a", self.lab.nodes["d"].database)

    def test_restart_incarnation_supersedes_old_sequence(self):
        self.lab.flood()
        old = self.lab.nodes["b"].database["b"]
        restarted = self.lab.nodes["b"].restart(1)
        self.assertEqual(restarted.links, ())
        self.lab.flood()
        for node in self.lab.nodes.values():
            self.assertEqual(node.database["b"].incarnation, 1)
            self.assertEqual(node.database["b"].links, ())
            self.assertFalse(node.install(old))

    def test_restart_requires_monotonic_incarnation(self):
        node = self.lab.nodes["a"]
        node.restart(1)
        with self.assertRaises(ValueError):
            node.restart(1)
        with self.assertRaises(ValueError):
            node.restart(0)

    def test_old_epoch_high_sequence_cannot_overwrite_restart(self):
        node = self.lab.nodes["a"]
        node.restart(2)
        self.assertFalse(node.install(LSA("a", 99999, (link("a", "b"),), 1)))
        self.assertEqual(node.database["a"].incarnation, 2)

    def test_aging_expires_remote_lsa_without_expiring_local(self):
        self.lab.flood()
        node = self.lab.nodes["a"]
        self.assertIn("d", node.database)
        expired = node.age(5, max_age=5)
        self.assertIn("d", expired)
        self.assertEqual(set(node.database), {"a"})
        self.assertIn("a", node.database)

    def test_expired_lsa_cannot_be_replayed(self):
        self.lab.flood()
        node = self.lab.nodes["a"]
        old = node.database["b"]
        node.age(5, max_age=5)
        self.assertFalse(node.install(old))
        self.assertNotIn("b", node.database)
        newer = LSA("b", old.sequence + 1, old.links, old.incarnation)
        self.assertTrue(node.install(newer))

    def test_duplicate_flood_does_not_reset_lsa_age(self):
        self.lab.flood()
        node = self.lab.nodes["a"]
        old = node.database["b"]
        node.age(3, max_age=5)
        self.assertFalse(node.install(old))
        self.assertEqual(node.installed_at["b"], 0)
        self.assertIn("b", node.age(5, max_age=5))

    def test_aging_rejects_clock_rollback(self):
        node = self.lab.nodes["a"]
        node.age(3, max_age=5)
        with self.assertRaises(ValueError):
            node.age(2, max_age=5)

    def test_sequence_exhaustion_requires_fenced_restart(self):
        node = self.lab.nodes["a"]
        node.local_sequence = MAX_LSA_SEQUENCE
        with self.assertRaises(OverflowError):
            node.originate(())
        self.assertEqual(node.database["a"].sequence, 1)
        node.restart(1)
        self.assertEqual(node.database["a"].sequence, 1)
        self.assertEqual(node.database["a"].incarnation, 1)

    def test_out_of_range_lsa_sequence_rejected(self):
        with self.assertRaises(ValueError):
            LSA("a", MAX_LSA_SEQUENCE + 1, ())

    def test_sync_requires_mutual_adjacency(self):
        self.lab.disconnect("a", "b")
        with self.assertRaises(ValueError):
            self.lab.synchronize("a", "b")

    def test_sync_transfers_newer_versions(self):
        self.assertEqual(self.lab.synchronize("a", "b"), 2)
        self.assertIn("a", self.lab.nodes["b"].database)
        self.assertIn("b", self.lab.nodes["a"].database)
        self.assertEqual(self.lab.synchronize("a", "b"), 0)

    def test_sync_respects_expired_version_floor(self):
        self.lab.synchronize("a", "b")
        receiver = self.lab.nodes["a"]
        receiver.age(5, 5)
        self.assertEqual(self.lab.synchronize("a", "b"), 0)
        self.assertNotIn("b", receiver.database)
        self.lab.nodes["b"].originate((link("b", "c"),))
        self.assertEqual(self.lab.synchronize("a", "b"), 1)
        self.assertIn("b", receiver.database)

    def test_invalid_round_limit(self):
        with self.assertRaises(ValueError):
            self.lab.flood(0)


if __name__ == "__main__":
    unittest.main()
