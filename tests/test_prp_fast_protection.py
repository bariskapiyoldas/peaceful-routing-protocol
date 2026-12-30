"""Regression tests for PRP pre-reserved fast protection."""
import unittest

from src.prp_fast_protection import FastProtection
from src.prp_multimetric import Link
from src.prp_transition import Flow


def link(a, b, capacity=100):
    return Link(a, b, capacity, 0, 10, 0, 1500)


class TestFastProtection(unittest.TestCase):
    def setUp(self):
        pairs = (("a","b"),("b","d"),("a","c"),("c","d"),
                 ("x","c"))
        self.engine = FastProtection({(a,b): link(a,b) for a,b in pairs})
        self.engine.register(Flow("one", 60, ("a","b","d"), 1400))

    def test_precomputed_backup_is_edge_disjoint(self):
        protection = self.engine.arm("one")
        self.assertEqual(protection.backup, ("a","c","d"))
        self.assertEqual(self.engine.coordinator.utilization()[("c","d")], 60)

    def test_local_failure_uses_prepared_grant(self):
        self.engine.arm("one")
        selected = self.engine.trigger("one", ("b","d"))
        self.assertEqual(selected.backup, ("a","c","d"))
        self.assertEqual(self.engine.coordinator.utilization()[("b","d")], 60)
        self.engine.finish("one", new_path_verified=True,
                           old_path_released=True)
        self.assertEqual(self.engine.coordinator.flows["one"].active,
                         ("a","c","d"))
        self.assertEqual(self.engine.coordinator.utilization()[("b","d")], 0)

    def test_no_release_without_evidence(self):
        self.engine.arm("one")
        self.engine.trigger("one", ("b","d"))
        with self.assertRaises(ValueError):
            self.engine.finish("one", new_path_verified=True,
                               old_path_released=False)
        self.assertEqual(self.engine.coordinator.utilization()[("b","d")], 60)

    def test_unprotected_failure_rejected(self):
        self.engine.arm("one")
        with self.assertRaises(ValueError):
            self.engine.trigger("one", ("x","c"))

    def test_insufficient_backup_capacity_fails_closed(self):
        links = self.engine.coordinator.links
        links[("c","d")] = link("c","d", 50)
        with self.assertRaises(ValueError):
            self.engine.arm("one")

    def test_topology_change_invalidates_armed_backup(self):
        self.engine.arm("one")
        self.assertEqual(self.engine.update_topology((("c", "d"),)), 1)
        self.assertEqual(self.engine.coordinator.utilization()[("c", "d")], 0)
        with self.assertRaises(ValueError):
            self.engine.trigger("one", ("b", "d"))
        with self.assertRaises(ValueError):
            self.engine.arm("one")

    def test_identical_topology_update_does_not_invalidate(self):
        self.engine.arm("one")
        self.assertEqual(self.engine.update_topology(()), 0)
        self.assertEqual(self.engine.trigger("one", ("b", "d")).backup,
                         ("a", "c", "d"))

    def test_unrelated_topology_change_keeps_backup_hot(self):
        self.engine.arm("one")
        self.assertEqual(self.engine.update_topology((("x", "c"),)), 0)
        self.assertEqual(self.engine.trigger("one", ("b", "d")).backup,
                         ("a", "c", "d"))
        self.assertEqual(self.engine.coordinator.utilization()[("c", "d")], 60)

    def test_triggered_reservation_survives_topology_change(self):
        self.engine.arm("one")
        self.engine.trigger("one", ("b", "d"))
        self.assertEqual(self.engine.update_topology((("c", "d"),)), 0)
        self.assertEqual(self.engine.coordinator.utilization()[("c", "d")], 60)
        self.engine.finish("one", new_path_verified=True,
                           old_path_released=True)

    def test_shared_backup_reservation_prevents_oversubscription(self):
        self.engine.register(Flow("two", 50, ("x","c"), 1400))
        self.engine.arm("one")
        with self.assertRaises(ValueError):
            self.engine.arm("two")


if __name__ == "__main__":
    unittest.main()
