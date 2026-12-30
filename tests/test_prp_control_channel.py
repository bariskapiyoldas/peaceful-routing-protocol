"""Adversarial delivery-order and replay checks for PRP capacity safety."""
import itertools
import unittest

from src.prp_control_channel import (
    UnreliableControlChannel, message_for,
)
from src.prp_multimetric import Link
from src.prp_safe_transition import SafeCoordinator
from src.prp_transition import Flow

PRIMARY = ("a", "b", "d")
BACKUP = ("a", "c", "d")
KINDS = ("ACTIVATE", "NEW_FORWARDING", "OLD_QUIESCENT", "FINISH")


def setup():
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {(a, b): Link(a, b, 100, 0, 10, 0, 1500)
             for a, b in pairs}
    coordinator = SafeCoordinator(links)
    coordinator.register(Flow("f", 60, PRIMARY))
    transition = coordinator.prepare("f", BACKUP)
    return coordinator, transition, UnreliableControlChannel(coordinator)


class TestAdversarialControlDelivery(unittest.TestCase):
    def test_all_permutations_fail_closed(self):
        for order in itertools.permutations(KINDS):
            coordinator, transition, channel = setup()
            for kind in order:
                channel.enqueue(message_for(kind, transition))
            for _ in order:
                channel.deliver()
                coordinator.assert_capacity()
                if coordinator.flows["f"].active == PRIMARY:
                    self.assertEqual(
                        coordinator.reservations()[("b", "d")], 60)
            # Only activation followed by both evidence types and FINISH
            # can move the active path and free the old reservation.
            expected = (order[0] == "ACTIVATE" and order[-1] == "FINISH")
            self.assertEqual(
                coordinator.flows["f"].active == BACKUP, expected,
                "unexpected completion for delivery order %r" % (order,))

    def test_dropped_old_quiescence_never_releases_capacity(self):
        coordinator, transition, channel = setup()
        for kind in KINDS:
            channel.enqueue(message_for(kind, transition))
        channel.drop(2)
        for _ in range(3):
            channel.deliver()
        self.assertEqual(coordinator.flows["f"].active, PRIMARY)
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)
        self.assertEqual(coordinator.reservations()[("c", "d")], 60)

    def test_duplicate_finish_cannot_double_release(self):
        coordinator, transition, channel = setup()
        for kind in KINDS:
            channel.enqueue(message_for(kind, transition))
        channel.duplicate(3)
        for _ in range(5):
            channel.deliver()
        self.assertEqual(coordinator.flows["f"].active, BACKUP)
        self.assertEqual(coordinator.reservations()[("b", "d")], 0)
        self.assertEqual(len(channel.rejected), 1)

    def test_delayed_old_epoch_messages_cannot_release_after_restart(self):
        coordinator, transition, channel = setup()
        for kind in KINDS:
            channel.enqueue(message_for(kind, transition))
        self.assertTrue(channel.deliver())  # ACTIVATE
        coordinator.restart(2)
        renewed = coordinator.reconcile("f")
        for _ in range(3):
            self.assertFalse(channel.deliver())
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)
        self.assertEqual(coordinator.reservations()[("c", "d")], 60)
        for kind in ("NEW_FORWARDING", "OLD_QUIESCENT", "FINISH"):
            channel.enqueue(message_for(kind, renewed))
        for _ in range(3):
            self.assertTrue(channel.deliver())
        self.assertEqual(coordinator.flows["f"].active, BACKUP)

    def test_delayed_generation_cannot_authorize_next_transition(self):
        coordinator, old, channel = setup()
        channel.enqueue(message_for("OLD_QUIESCENT", old))
        coordinator.cancel(old.grant)
        new = coordinator.prepare("f", BACKUP)
        coordinator.activate(new.grant)
        self.assertFalse(channel.deliver())
        self.assertEqual(coordinator.reservations()[("b", "d")], 60)
        self.assertEqual(coordinator.reservations()[("c", "d")], 60)


if __name__ == "__main__":
    unittest.main()
