"""Deterministic safety exploration for evidence-gated PRP recovery."""
import itertools
import unittest

from src.prp_multimetric import Link
from src.prp_safe_transition import Evidence, SafeCoordinator
from src.prp_transition import Flow


def coordinator(capacity=100, backup_capacity=None):
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {(a, b): Link(a, b, (backup_capacity if backup_capacity is not None else capacity)
                             if (a, b) in {('a', 'c'), ('c', 'd')} else capacity,
                             0, 10, 0, 1500)
             for a, b in pairs}
    return SafeCoordinator(links)


PRIMARY = ("a", "b", "d")
BACKUP = ("a", "c", "d")


class TestSafeTransition(unittest.TestCase):
    def test_reserve_activate_verify_finish(self):
        lab = coordinator()
        lab.register(Flow("f", 60, PRIMARY))
        transition = lab.prepare("f", BACKUP)
        self.assertEqual(lab.reservations()[("b", "d")], 60)
        self.assertEqual(lab.reservations()[("c", "d")], 60)
        lab.activate(transition.grant)
        with self.assertRaises(ValueError):
            lab.cancel(transition.grant)
        with self.assertRaises(ValueError):
            lab.finish(transition.grant)
        lab.attest(Evidence("f", 1, 1, "new_forwarding"))
        with self.assertRaises(ValueError):
            lab.finish(transition.grant)
        lab.attest(Evidence("f", 1, 1, "old_quiescent"))
        lab.finish(transition.grant)
        self.assertEqual(lab.reservations()[("b", "d")], 0)
        self.assertEqual(lab.flows["f"].active, BACKUP)

    def test_cancel_only_before_activation(self):
        lab = coordinator()
        lab.register(Flow("f", 60, PRIMARY))
        first = lab.prepare("f", BACKUP)
        lab.cancel(first.grant)
        self.assertEqual(lab.reservations()[("c", "d")], 0)
        second = lab.prepare("f", BACKUP)
        with self.assertRaises(ValueError):
            lab.activate(first.grant)
        self.assertEqual(second.grant.generation, 2)

    def test_capacity_admission_serialized(self):
        lab = coordinator(backup_capacity=80)
        lab.register(Flow("one", 60, PRIMARY))
        lab.register(Flow("two", 40, PRIMARY))
        first = lab.prepare("one", BACKUP)
        with self.assertRaises(ValueError):
            lab.prepare("two", BACKUP)
        lab.assert_capacity()
        lab.cancel(first.grant)
        lab.prepare("two", BACKUP)
        lab.assert_capacity()

    def test_restart_fences_old_grant_and_preserves_capacity(self):
        lab = coordinator()
        lab.register(Flow("f", 60, PRIMARY))
        transition = lab.prepare("f", BACKUP)
        lab.activate(transition.grant)
        lab.restart(2)
        self.assertEqual(lab.reservations()[("c", "d")], 60)
        with self.assertRaises(ValueError):
            lab.finish(transition.grant)
        with self.assertRaises(ValueError):
            lab.attest(Evidence("f", 1, 1, "old_quiescent"))

    def test_stale_evidence_rejected(self):
        lab = coordinator()
        lab.register(Flow("f", 60, PRIMARY))
        transition = lab.prepare("f", BACKUP)
        lab.activate(transition.grant)
        with self.assertRaises(ValueError):
            lab.attest(Evidence("f", 1, 0, "old_quiescent"))
        with self.assertRaises(ValueError):
            lab.attest(Evidence("f", 2, 1, "old_quiescent"))
        self.assertEqual(lab.reservations()[("b", "d")], 60)

    def test_exhaustive_small_event_sequences_preserve_capacity(self):
        actions = ("activate", "cancel", "new", "old", "finish", "restart")
        explored = 0
        for sequence in itertools.product(actions, repeat=4):
            lab = coordinator()
            lab.register(Flow("f", 40, PRIMARY))
            transition = lab.prepare("f", BACKUP)
            for action in sequence:
                try:
                    if action == "activate":
                        lab.activate(transition.grant)
                    elif action == "cancel":
                        lab.cancel(transition.grant)
                    elif action == "new":
                        lab.attest(Evidence("f", 1, 1, "new_forwarding"))
                    elif action == "old":
                        lab.attest(Evidence("f", 1, 1, "old_quiescent"))
                    elif action == "finish":
                        lab.finish(transition.grant)
                    else:
                        if lab.epoch == 1:
                            lab.restart(2)
                except ValueError:
                    pass  # invalid actions are expected to fail closed
                lab.assert_capacity()
                if "f" in lab.transitions:
                    transition_state = lab.transitions["f"]
                    if transition_state.phase in {"activated", "verified"}:
                        self.assertGreaterEqual(
                            lab.reservations()[("b", "d")], 40)
            explored += 1
        self.assertEqual(explored, 1296)


if __name__ == "__main__":
    unittest.main()
