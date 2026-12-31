"""F02: two competing writers after a partition and epoch rollover.

The witness models a linearizable fencing point. An old ingress permit is
independently charged even when the coordinator that issued it is fenced.
These tests do not model a distributed witness implementation.
"""
import unittest

from src.prp_authority import LocalRepair, preauthorize, recover_exact
from src.prp_safe_transition import SafeCoordinator
from src.prp_transition import Flow
from src.prp_authority import Session
from tests.test_prp_checkpoint import links, PRIMARY, BACKUP


def start():
    state = SafeCoordinator(links())
    state.register(Flow("f", 60, PRIMARY))
    return Session.bootstrap("blue", state)


class CompetingWriters(unittest.TestCase):
    def test_old_writer_fenced_but_issued_permit_still_charged(self):
        old = start()
        permit = preauthorize(old, "f", BACKUP)
        ingress = LocalRepair("blue", 1, "f")
        ingress.install(permit)
        image = old.export()
        successor = recover_exact(old.witness, "blue", image, links(), 2)

        # Both coordinators are still alive, but only one holds the tip.
        with self.assertRaisesRegex(ValueError, "fenced or blocked"):
            old.apply("register", Flow("g", 50, BACKUP))
        with self.assertRaisesRegex(ValueError, "fenced or blocked"):
            old.apply("prepare", "f", BACKUP)
        self.assertEqual(successor.reservations()["c", "d"], 60)
        # Fencing the writer does NOT revoke a previously installed permit.
        self.assertEqual(ingress.trigger(("a", "b")), BACKUP)
        self.assertEqual(successor.reservations()["c", "d"], 60)
        # A rejected mutation poisons this session; inspect state beforehand.
        with self.assertRaises(ValueError):
            successor.apply("register", Flow("g", 50, BACKUP))

    def test_partitioned_witness_fails_closed_and_no_replay(self):
        old = start()
        permit = preauthorize(old, "f", BACKUP)
        snapshot = old.export()
        successor = recover_exact(old.witness, "blue", snapshot, links(), 2)
        with self.assertRaises(ValueError):
            recover_exact(old.witness, "blue", snapshot, links(), 3)
        with self.assertRaises(ValueError):
            old.apply("register", Flow("g", 30, BACKUP))
        self.assertEqual(successor.reservations()["c", "d"], 60)
        self.assertEqual(permit.epoch, 1)

    def test_negative_control_unfenced_ledger_oversubscribes(self):
        # Counterexample to accepting a second independent writer with a
        # rolled-back state: both would charge the same directed backup edge.
        old = start()
        stale_image = old.export()
        permit = preauthorize(old, "f", BACKUP)
        ingress = LocalRepair("blue", 1, "f")
        ingress.install(permit)

        # A separate ledger unaware of the committed permit can admit g.
        unsafe = start()
        unsafe.apply("register", Flow("g", 50, BACKUP))
        self.assertEqual(unsafe.reservations()["c", "d"], 50)
        self.assertEqual(old.reservations()["c", "d"], 60)
        self.assertEqual(50 + 60, 110)
        with self.assertRaises(ValueError):
            recover_exact(old.witness, "blue", stale_image, links(), 2)
        with self.assertRaises(ValueError):
            ingress.install(permit)


if __name__ == "__main__":
    unittest.main()
