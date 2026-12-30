"""Bounded retry safety and progress checks for the PRP abstract channel."""
import unittest

from src.prp_control_channel import message_for
from src.prp_control_retry import BoundedControlRetry
from tests.test_prp_control_channel import (
    BACKUP, KINDS, PRIMARY, setup,
)


def supplied(transition, kinds=KINDS):
    return tuple(message_for(kind, transition) for kind in kinds)


class TestBoundedControlRetry(unittest.TestCase):
    def test_single_lost_evidence_recovers_on_retransmission(self):
        coordinator, transition, channel = setup()
        result = BoundedControlRetry(channel, max_attempts=3).run(
            supplied(transition), lost_first=("OLD_QUIESCENT",))
        self.assertTrue(result.completed)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(coordinator.flows["f"].active, BACKUP)
        self.assertEqual(coordinator.reservations()[("b", "d")], 0)

    def test_missing_evidence_is_never_fabricated(self):
        coordinator, transition, channel = setup()
        result = BoundedControlRetry(channel, max_attempts=3).run(
            supplied(transition, ("ACTIVATE", "NEW_FORWARDING", "FINISH")))
        self.assertFalse(result.completed)
        self.assertIn("OLD_QUIESCENT", result.missing)
        self.assertEqual(coordinator.flows["f"].active, PRIMARY)
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)
        self.assertEqual(coordinator.reservations()[("c", "d")], 60)

    def test_single_attempt_loss_preserves_old_reservation(self):
        coordinator, transition, channel = setup()
        result = BoundedControlRetry(channel, max_attempts=1).run(
            supplied(transition), lost_first=("OLD_QUIESCENT",))
        self.assertFalse(result.completed)
        self.assertEqual(coordinator.flows["f"].active, PRIMARY)
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)

    def test_fenced_epoch_rejects_all_old_retries(self):
        coordinator, transition, channel = setup()
        coordinator.restart(2)
        result = BoundedControlRetry(channel, max_attempts=3).run(
            supplied(transition))
        self.assertFalse(result.completed)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)
        self.assertEqual(coordinator.reservations()[("c", "d")], 60)

    def test_reconciled_epoch_requires_fresh_evidence(self):
        coordinator, transition, channel = setup()
        coordinator.activate(transition.grant)
        coordinator.restart(2)
        renewed = coordinator.reconcile("f")
        result = BoundedControlRetry(channel).run(
            supplied(renewed, ("NEW_FORWARDING", "FINISH")))
        self.assertFalse(result.completed)
        self.assertEqual(coordinator.flows["f"].active, PRIMARY)
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)
        result = BoundedControlRetry(channel).run(
            supplied(renewed, ("NEW_FORWARDING", "OLD_QUIESCENT", "FINISH")))
        self.assertTrue(result.completed)
        self.assertEqual(coordinator.flows["f"].active, BACKUP)

    def test_reject_mixed_transition_messages(self):
        coordinator, transition, channel = setup()
        coordinator.restart(2)
        renewed = coordinator.reconcile("f")
        with self.assertRaises(ValueError):
            BoundedControlRetry(channel).run(
                (message_for("FINISH", transition),
                 message_for("OLD_QUIESCENT", renewed)))


if __name__ == "__main__":
    unittest.main()
