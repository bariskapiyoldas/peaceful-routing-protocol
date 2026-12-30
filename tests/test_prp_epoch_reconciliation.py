"""Crash/epoch reconciliation safety tests for PRP capacity-safe FRR."""
import unittest

from src.prp_capacity_fast_recovery import CapacitySafeFastRecovery
from src.prp_multimetric import Link
from src.prp_safe_transition import Evidence, SafeCoordinator
from src.prp_transition import Flow

PRIMARY = ("a", "b", "d")
BACKUP = ("a", "c", "d")


def links():
    return {(a, b): Link(a, b, 100, 0, 10, 0, 1500)
            for a, b in (("a", "b"), ("b", "d"),
                         ("a", "c"), ("c", "d"))}


class TestEpochReconciliation(unittest.TestCase):
    def test_activated_restart_requires_fresh_evidence(self):
        coordinator = SafeCoordinator(links())
        coordinator.register(Flow("f", 60, PRIMARY))
        old = coordinator.prepare("f", BACKUP)
        coordinator.activate(old.grant)
        coordinator.attest(Evidence("f", 1, 1, "new_forwarding"))
        coordinator.restart(2)
        with self.assertRaises(ValueError):
            coordinator.finish(old.grant)
        renewed = coordinator.reconcile("f")
        self.assertEqual(renewed.grant.generation, 2)
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)
        self.assertEqual(coordinator.reservations()[("c", "d")], 60)
        with self.assertRaises(ValueError):
            coordinator.attest(Evidence("f", 1, 1, "old_quiescent"))
        with self.assertRaises(ValueError):
            coordinator.finish(renewed.grant)
        coordinator.attest(Evidence("f", 2, 2, "old_quiescent"))
        with self.assertRaises(ValueError):
            coordinator.finish(renewed.grant)
        coordinator.attest(Evidence("f", 2, 2, "new_forwarding"))
        coordinator.finish(renewed.grant)
        self.assertEqual(coordinator.reservations()[("b", "d")], 0)

    def test_prepared_restart_conservatively_assumes_activation(self):
        coordinator = SafeCoordinator(links())
        coordinator.register(Flow("f", 60, PRIMARY))
        old = coordinator.prepare("f", BACKUP)
        coordinator.restart(2)
        renewed = coordinator.reconcile("f")
        self.assertEqual(renewed.phase, "activated")
        with self.assertRaises(ValueError):
            coordinator.cancel(renewed.grant)
        with self.assertRaises(ValueError):
            coordinator.activate(old.grant)
        coordinator.assert_capacity()

    def test_reconcile_cannot_repeat_without_restart(self):
        coordinator = SafeCoordinator(links())
        coordinator.register(Flow("f", 60, PRIMARY))
        coordinator.prepare("f", BACKUP)
        with self.assertRaises(ValueError):
            coordinator.reconcile("f")
        coordinator.restart(2)
        coordinator.reconcile("f")
        with self.assertRaises(ValueError):
            coordinator.reconcile("f")

    def test_unified_fast_recovery_survives_epoch_change(self):
        system = CapacitySafeFastRecovery(links())
        system.register(Flow("f", 60, PRIMARY))
        system.arm("f")
        system.fail("f", ("b", "d"))
        system.coordinator.restart(2)
        with self.assertRaises(ValueError):
            system.finish("f")
        renewed = system.reconcile("f")
        self.assertEqual(renewed.transition.epoch, 2)
        self.assertEqual(system.coordinator.reservations()[("b", "d")], 60)
        system.attest(Evidence("f", 2, 2, "new_forwarding"))
        system.attest(Evidence("f", 2, 2, "old_quiescent"))
        system.finish("f")
        self.assertEqual(system.coordinator.flows["f"].active, BACKUP)


if __name__ == "__main__":
    unittest.main()
