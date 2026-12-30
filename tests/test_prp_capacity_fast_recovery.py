"""Unified PRP fast reaction and safe capacity reuse tests."""
import unittest

from src.prp_capacity_fast_recovery import CapacitySafeFastRecovery
from src.prp_multimetric import Link
from src.prp_safe_transition import Evidence
from src.prp_transition import Flow


def lab(backup_capacity=100):
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {(a, b): Link(a, b, backup_capacity if a == "c" or b == "c"
                          else 100, 0, 10, 0, 1500) for a, b in pairs}
    return CapacitySafeFastRecovery(links)


class TestCapacityFastRecovery(unittest.TestCase):
    def test_fast_switch_keeps_old_capacity_until_both_evidences(self):
        system = lab()
        system.register(Flow("f", 60, ("a", "b", "d")))
        armed = system.arm("f")
        self.assertEqual(armed.backup, ("a", "c", "d"))
        self.assertEqual(system.fail("f", ("b", "d")), ("a", "c", "d"))
        self.assertEqual(system.coordinator.reservations()[("b", "d")], 60)
        with self.assertRaises(ValueError):
            system.cancel("f")
        with self.assertRaises(ValueError):
            system.finish("f")
        system.attest(Evidence("f", 1, 1, "new_forwarding"))
        with self.assertRaises(ValueError):
            system.finish("f")
        system.attest(Evidence("f", 1, 1, "old_quiescent"))
        system.finish("f")
        self.assertEqual(system.coordinator.reservations()[("b", "d")], 0)
        self.assertEqual(system.coordinator.reservations()[("c", "d")], 60)

    def test_unavailable_backup_fails_before_arming(self):
        system = lab(backup_capacity=20)
        system.register(Flow("f", 60, ("a", "b", "d")))
        with self.assertRaises(ValueError):
            system.arm("f")
        self.assertEqual(system.coordinator.reservations()[("c", "d")], 0)

    def test_other_flows_cannot_steal_reserved_backup(self):
        system = lab(backup_capacity=70)
        system.register(Flow("f", 60, ("a", "b", "d")))
        system.arm("f")
        with self.assertRaises(ValueError):
            system.register(Flow("other", 20, ("a", "c", "d")))
        system.coordinator.assert_capacity()

    def test_cancel_before_failure_releases_backup(self):
        system = lab()
        system.register(Flow("f", 60, ("a", "b", "d")))
        system.arm("f")
        system.cancel("f")
        self.assertEqual(system.coordinator.reservations()[("c", "d")], 0)
        with self.assertRaises(ValueError):
            system.fail("f", ("b", "d"))

    def test_replay_failure_is_rejected(self):
        system = lab()
        system.register(Flow("f", 60, ("a", "b", "d")))
        system.arm("f")
        system.fail("f", ("b", "d"))
        with self.assertRaises(ValueError):
            system.fail("f", ("b", "d"))
        system.coordinator.assert_capacity()


if __name__ == "__main__":
    unittest.main()
