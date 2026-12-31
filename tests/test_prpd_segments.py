"""End-to-end packet exchange with bounded PRP-07 reassembly."""
import unittest

from prpd import segments, wire
from prpd.sim import Network


class Segmentation(unittest.TestCase):
    def pair(self, external=False):
        n = Network()
        n.router(1, 1, "10.0.0.0/8")
        n.router(2, 2 if external else 1)
        n.link(1, 2, relation="peer" if external else "")
        n.start(packet_version=3)
        n.run(0.5)
        a, b = n.routers.values()
        self.assertEqual(b.interfaces["to1"].state, "FULL")
        for link in a.interfaces.values():
            link.segment_rate = 0
        sent, replies = [], []
        a.send_raw = lambda _, p: sent.append(p)
        b.send_raw = lambda _, p: replies.append(p)
        return a, b, sent, replies

    def test_signed_lsp_atomic_after_loss_and_retry(self):
        a, b, sent, replies = self.pair()
        a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(6000)]
        a.originate(0.5)
        self.assertGreater(len(a.lsdb[1].raw), wire.MAX)
        self.assertLessEqual(max(map(len, sent)), 1200)
        old = b.lsdb[1]
        for p in sent[:3] + sent[4:]:
            b.receive("to1", p, "a", 0.51)
        self.assertIs(b.lsdb[1], old)
        self.assertFalse(replies)
        sent.clear()
        a.tick(0.61)
        for p in sent:
            b.receive("to1", p, "a", 0.62)
        self.assertEqual(b.lsdb[1].prefixes, a.lsdb[1].prefixes)
        for p in replies:
            a.receive("to2", p, "b", 0.63)
        self.assertNotIn(("to2", 1), a.unacked)

    def test_external_snapshot_and_withdrawal(self):
        a, b, sent, replies = self.pair(True)
        link = b.interfaces["to1"]
        link.max_prefixes = 5000
        a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(5000)]
        a.originate(0.5)
        a.compute(0.5)
        old = link.learned.copy()
        self.assertGreater(len(sent), 60)
        for p in sent[:-1]:
            b.receive("to1", p, "a", 0.51)
        self.assertEqual(link.learned, old)
        self.assertFalse(replies)
        b.receive("to1", sent[-1], "a", 0.52)
        self.assertEqual(set(link.learned), set(a.prefixes))
        sent.clear()
        a.prefixes = []
        a.originate(0.6)
        a.compute(0.6)
        for p in sent:
            b.receive("to1", p, "a", 0.61)
        self.assertFalse(link.learned)

    def test_duplicate_expiration_and_limit(self):
        receiver = segments.Receiver()
        for i in range(segments.MAX_PENDING):
            first = next(segments.split(wire.ROUTES, bytes([i]) * 1200))[1]
            self.assertIsNone(receiver.accept(wire.ROUTES, first, 0))
            self.assertIsNone(receiver.accept(wire.ROUTES, first, 1))
        extra = next(segments.split(wire.ROUTES, b"x" * 1200))[1]
        with self.assertRaises(ValueError):
            receiver.accept(wire.ROUTES, extra, 1)
        receiver.expire(segments.TIMEOUT)
        self.assertFalse(receiver.pending)

    def test_mixed_versions_do_not_form_adjacency(self):
        n = Network()
        n.router(1)
        n.router(2)
        n.link(1, 2)
        n.start(packet_version=3)
        n.routers[1].packet_version = 2
        n.run(0.5)
        self.assertEqual(n.routers[2].interfaces["to1"].state, "DOWN")

    def test_integrity_and_role(self):
        receiver = segments.Receiver()
        first, last = [data for _, data in segments.split(wire.ROUTES, b"x" * 1200)]
        with self.assertRaises(ValueError):
            receiver.accept(wire.LSP, first, 0)
        receiver.accept(wire.ROUTES, first, 0)
        with self.assertRaises(ValueError):
            receiver.accept(wire.ROUTES, last[:-1] + b"y", 0)
        self.assertFalse(receiver.pending)
