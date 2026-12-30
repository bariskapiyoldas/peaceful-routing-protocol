"""Capacity-safety and evidence-gated PRP transition regression tests."""
import unittest
from src.prp_multimetric import Link
from src.prp_transition import Coordinator, Flow


def link(a, b):
    return Link(a, b, 100, 0, 10, 0, 1500)


class TestTransition(unittest.TestCase):
    def setUp(self):
        pairs = (("a","x"),("x","z"),("b","y"),("y","z"),
                 ("a","w"),("b","w"),("w","z"))
        self.c = Coordinator({(a,b): link(a,b) for a,b in pairs})
        self.c.register(Flow("one", 60, ("a","x","z")))
        self.c.register(Flow("two", 60, ("b","y","z")))

    def test_concurrent_migration_cannot_oversubscribe_shared_link(self):
        self.c.prepare("one", ("a","w","z"))
        with self.assertRaises(ValueError):
            self.c.prepare("two", ("b","w","z"))
        self.assertEqual(self.c.utilization()[("w","z")], 60)

    def test_old_capacity_held_until_both_evidence_checks(self):
        grant = self.c.prepare("one", ("a","w","z"))
        with self.assertRaises(ValueError):
            self.c.commit(grant, new_path_verified=True, old_path_released=False)
        self.assertEqual(self.c.utilization()[("x","z")], 60)
        self.c.commit(grant, new_path_verified=True, old_path_released=True)
        self.assertEqual(self.c.utilization()[("x","z")], 0)

    def test_abort_releases_target_reservation(self):
        grant = self.c.prepare("one", ("a","w","z"))
        self.c.abort(grant)
        self.assertEqual(self.c.utilization()[("w","z")], 0)
        with self.assertRaises(ValueError):
            self.c.commit(grant, new_path_verified=True, old_path_released=True)

    def test_stale_grant_cannot_commit_after_reprepare(self):
        old = self.c.prepare("one", ("a","w","z"))
        self.c.abort(old)
        new = self.c.prepare("one", ("a","w","z"))
        self.assertGreater(new.generation, old.generation)
        with self.assertRaises(ValueError):
            self.c.commit(old, new_path_verified=True, old_path_released=True)

    def test_invalid_endpoints_and_duplicate_flow(self):
        with self.assertRaises(ValueError):
            self.c.prepare("one", ("b","y","z"))
        with self.assertRaises(ValueError):
            self.c.register(Flow("one", 1, ("a","x","z")))


if __name__ == "__main__":
    unittest.main()
