"""Crash recovery checkpoint safety and corruption regression tests."""
import json
import unittest

from src.prp_checkpoint import checkpoint, restore
from src.prp_control_channel import UnreliableControlChannel, message_for
from src.prp_multimetric import Link
from src.prp_safe_transition import Evidence, SafeCoordinator
from src.prp_transition import Flow

PRIMARY = ("a", "b", "d")
BACKUP = ("a", "c", "d")


def links():
    return {(a, b): Link(a, b, 100, 0, 10, 0, 1500)
            for a, b in (("a", "b"), ("b", "d"),
                         ("a", "c"), ("c", "d"))}


def prepared():
    c = SafeCoordinator(links())
    c.register(Flow("f", 60, PRIMARY))
    t = c.prepare("f", BACKUP)
    return c, t


class TestCheckpointRecovery(unittest.TestCase):
    def test_prepared_checkpoint_recovers_conservatively(self):
        c, t = prepared()
        recovered = restore(checkpoint(c), links(), next_epoch=2)
        new = recovered.transitions["f"]
        self.assertEqual(new.phase, "activated")
        self.assertEqual(new.epoch, 2)
        self.assertGreater(new.grant.generation, t.grant.generation)
        self.assertEqual(recovered.flows["f"].active, PRIMARY)
        self.assertEqual(recovered.reservations()[("b", "d")], 60)
        self.assertEqual(recovered.reservations()[("c", "d")], 60)
        self.assertEqual(recovered.evidence["f"], frozenset())

    def test_verified_before_crash_does_not_release_capacity(self):
        c, t = prepared()
        c.activate(t.grant)
        c.attest(Evidence("f", t.grant.generation, 1, "new_forwarding"))
        c.attest(Evidence("f", t.grant.generation, 1, "old_quiescent"))
        self.assertEqual(c.transitions["f"].phase, "verified")
        recovered = restore(checkpoint(c), links(), next_epoch=2)
        renewed = recovered.transitions["f"]
        self.assertEqual(renewed.phase, "activated")
        self.assertEqual(recovered.evidence["f"], frozenset())
        channel = UnreliableControlChannel(recovered)
        channel.enqueue(message_for("FINISH", t))
        self.assertFalse(channel.deliver())
        channel.enqueue(message_for("FINISH", renewed))
        self.assertFalse(channel.deliver())
        self.assertEqual(recovered.reservations()[("b", "d")], 60)
        recovered.attest(Evidence("f", renewed.grant.generation, 2,
                                  "new_forwarding"))
        recovered.attest(Evidence("f", renewed.grant.generation, 2,
                                  "old_quiescent"))
        recovered.finish(renewed.grant)
        self.assertEqual(recovered.flows["f"].active, BACKUP)
        self.assertEqual(recovered.reservations()[("b", "d")], 0)

    def test_multi_flow_reservations_survive_restore(self):
        c = SafeCoordinator(links())
        c.register(Flow("f1", 40, PRIMARY))
        c.register(Flow("f2", 40, PRIMARY))
        c.prepare("f1", BACKUP)
        c.prepare("f2", BACKUP)
        recovered = restore(checkpoint(c), links(), next_epoch=4)
        self.assertEqual(recovered.reservations()[("b", "d")], 80)
        self.assertEqual(recovered.reservations()[("c", "d")], 80)
        self.assertEqual(set(recovered.transitions), {"f1", "f2"})
        self.assertEqual(recovered.epoch, 4)

    def test_tampered_checksum_rejected(self):
        c, _ = prepared()
        blob = json.loads(checkpoint(c))
        blob["payload"]["flows"][0]["demand_kbps"] = 1
        with self.assertRaises(ValueError):
            restore(json.dumps(blob).encode(), links(), next_epoch=2)

    def test_epoch_must_advance(self):
        c, _ = prepared()
        with self.assertRaises(ValueError):
            restore(checkpoint(c), links(), next_epoch=1)

    def test_changed_capacity_rejected_without_partial_restore(self):
        c, _ = prepared()
        smaller = links()
        smaller[("a", "c")] = Link("a", "c", 50, 0, 10, 0, 1500)
        with self.assertRaises(AssertionError):
            restore(checkpoint(c), smaller, next_epoch=2)

    def test_finished_transition_restores_only_active_backup(self):
        c, t = prepared()
        c.activate(t.grant)
        c.attest(Evidence("f", t.grant.generation, 1, "new_forwarding"))
        c.attest(Evidence("f", t.grant.generation, 1, "old_quiescent"))
        c.finish(t.grant)
        recovered = restore(checkpoint(c), links(), next_epoch=2)
        self.assertEqual(recovered.flows["f"].active, BACKUP)
        self.assertEqual(recovered.transitions, {})
        self.assertEqual(recovered.reservations()[("b", "d")], 0)


if __name__ == "__main__":
    unittest.main()
