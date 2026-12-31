"""Adversarial delivery tests for the bounded collector."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from benchmarks.prp_recovery_delivery import POLICY, fixture, grid, observe, record_sizes
from benchmarks.prp_recovery_grid import BACKUP, EDGE
from src.prp_authority import LocalRepair, Permit, Session, preauthorize, recover_exact
from src.prp_recovery_wire import acknowledge_retirement
from src.prp_recovery_delivery import Collector


class Delivery(TestCase):
    def prepared(self, keep=False, attempts=3):
        links, s, c, slot, batch, actual = fixture(keep, attempts)
        packet = batch.request()
        receipt = acknowledge_retirement(slot, c["ingress"], "writer", packet)
        packets = observe(batch, c, actual, True)
        packets[POLICY.ingress] = receipt
        return links, s, c, slot, batch, packets

    def test_transient_loss_orders(self):
        self.assertEqual(grid(), {
            "cases": 192, "records_sent": 1128, "octets_sent": 157644,
            "duplicates_checked": 648, "round_1": 12, "round_2": 180})
        self.assertEqual(record_sizes(), {"maximum_octets": 2446,
                                        "example_retire_octets": 140,
                                        "example_complete_batch_octets": 419})

    def test_permanent_request_or_response_loss(self):
        for drop in ("request", POLICY.ingress, POLICY.forwarding, POLICY.quiescence):
            _, s, c, slot, b, actual = fixture(attempts=2)
            before = s.witness.current
            for _ in range(5):
                request = b.request()
                if request is not None and drop != "request":
                    receipt = acknowledge_retirement(slot, c["ingress"], "writer", request)
                    packets = observe(b, c, actual, True)
                    packets[POLICY.ingress] = receipt
                    for role, packet in packets.items():
                        if role != drop:
                            b.receive(role, packet)
                with self.assertRaises(ValueError):
                    b.finish(stable=True)
            self.assertIsNone(b.request())
            self.assertFalse(b.ready)
            self.assertEqual(s.witness.current, before)
            self.assertEqual(s.reservations()["e", "d"], 60)
            with self.assertRaises(ValueError):
                preauthorize(s, "y", BACKUP)

    def test_exact_retry_even_if_receipt_lost(self):
        _, s, c, slot, b, _ = fixture(attempts=2)
        first = b.request()
        r1 = acknowledge_retirement(slot, c["ingress"], "writer", first)
        second = b.request()
        self.assertEqual(first, second)
        r2 = acknowledge_retirement(slot, c["ingress"], "writer", second)
        self.assertEqual(r1, r2)
        self.assertIsNone(b.request())
        self.assertTrue(b.receive(POLICY.ingress, r2))
        self.assertFalse(b.receive(POLICY.ingress, r1))
        self.assertEqual(s.reservations()["e", "d"], 60)

    def test_wrong_context_duplicate_and_expired_cut(self):
        _, s, c, _, b, packets = self.prepared(keep=True)
        before = s.witness.current
        wrong = replace(b.expected[POLICY.forwarding], barrier=b.barrier+1)
        with self.assertRaises(ValueError):
            b.receive(POLICY.forwarding, c[POLICY.forwarding].send(wrong))
        with self.assertRaises(ValueError):
            b.receive("rogue", packets[POLICY.ingress])
        with self.assertRaises(ValueError):
            b.receive(POLICY.forwarding, packets[POLICY.quiescence])
        frame = packets[POLICY.forwarding]
        with self.assertRaises(ValueError):
            b.receive(POLICY.forwarding, frame[:-1]+bytes([frame[-1]^1]))
        for sender, packet in packets.items():
            self.assertTrue(b.receive(sender, packet))
            self.assertFalse(b.receive(sender, packet))
        self.assertTrue(b.ready)
        with self.assertRaises(ValueError):
            b.finish(stable=False)
        self.assertTrue(b.closed)
        self.assertFalse(b.ready)
        with self.assertRaises(ValueError):
            b.finish(stable=True)
        self.assertEqual(s.witness.current, before)
        self.assertEqual(s.reservations()["e", "d"], 60)

    def test_recovery_and_new_barrier_reject_old_collector(self):
        links, s, c, slot, b, packets = self.prepared()
        for sender, packet in packets.items():
            b.receive(sender, packet)
        recovered = recover_exact(s.witness, "blue", s.export(), links, 2)
        slot.fence(2)
        with self.assertRaises(ValueError):
            b.finish(stable=True)
        fresh = Collector(recovered, c["writer"], POLICY, "x", 10)
        for sender, packet in packets.items():
            with self.assertRaises(ValueError):
                fresh.receive(sender, packet)
        self.assertEqual(recovered.reservations()["e", "d"], 60)

    def test_unrelated_update_invalidates_batch(self):
        from src.prp_transition import Flow
        _, s, _, _, b, packets = self.prepared()
        for sender, packet in packets.items():
            b.receive(sender, packet)
        s.apply("register", Flow("z", 1, ("a", "c", "d")))
        current = s.witness.current
        with self.assertRaises(ValueError):
            b.finish(stable=True)
        self.assertEqual(s.witness.current, current)
        self.assertEqual(s.reservations()["e", "d"], 60)

    def test_success_is_one_shot(self):
        for keep in (False, True):
            _, s, _, _, b, packets = self.prepared(keep)
            for sender, packet in packets.items():
                b.receive(sender, packet)
            b.finish(stable=True)
            before = s.witness.current
            with self.assertRaises(ValueError):
                b.finish(stable=True)
            with self.assertRaises(ValueError):
                b.receive(POLICY.ingress, packets[POLICY.ingress])
            self.assertEqual(s.witness.current, before)

    def test_trigger_uses_no_journal_or_search(self):
        for hops in (2, 4, 8, 15):
            primary = ("a", *(f"p{i}" for i in range(hops-1)), "z")
            target = ("a", *(f"b{i}" for i in range(hops-1)), "z")
            slot = LocalRepair("blue", 1, "x")
            slot.install(Permit("blue", 1, "x", 1, primary, target))
            # Neither the journal check nor the path-to-edge expansion can be
            # called at failure time. The precomputed tuple is returned by identity.
            with patch.object(Session, "_check", side_effect=AssertionError("journal")), \
                    patch("src.prp_transition.edges", side_effect=AssertionError("search")):
                self.assertIs(slot.trigger((primary[-2], primary[-1])), target)
                with self.assertRaises(ValueError):
                    slot.trigger(EDGE)
