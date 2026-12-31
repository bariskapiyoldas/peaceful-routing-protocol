"""End-to-end packet exchange with bounded PRP-07 reassembly."""
import heapq
import unittest

from prpd import segments, wire
from prpd.engine import SEGMENT_WINDOW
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

    def test_reordered_segments_are_accepted_once_within_the_session(self):
        a, b, sent, replies = self.pair()
        a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(6000)]
        a.originate(0.5)
        for p in reversed(sent):
            b.receive("to1", p, "a", 0.51)
        self.assertEqual(b.lsdb[1].prefixes, a.lsdb[1].prefixes)
        self.assertEqual(len(replies), 1)
        rejected = b.stats["rejected"]
        for p in sent:  # every number has been used
            b.receive("to1", p, "a", 0.52)
        self.assertEqual(b.stats["rejected"], rejected + len(sent))

    def test_segments_of_an_earlier_adjacency_are_refused(self):
        a, b, sent, _ = self.pair()
        a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(6000)]
        a.originate(0.5)
        old = list(sent)
        sent.clear()
        b._adjacency_down(b.interfaces["to1"], 0.6)
        for _ in range(3):
            a._send_hello(a.interfaces["to2"], 0.7)
            b._send_hello(b.interfaces["to1"], 0.7)
            for p in [p for p in sent if p[5] == 1]:
                b.receive("to1", p, "a", 0.7)
        a.send_raw = lambda _, p: sent.append(p)
        for p in old:
            b.receive("to1", p, "a", 0.8)
        self.assertFalse(b.assembly["to1"].pending)

    def test_segments_from_before_a_neighbor_restart_are_refused(self):
        n = Network()
        n.router(1, 1, "10.0.0.0/8")
        n.router(2)
        n.link(1, 2)
        n.start(packet_version=3, boot=1)
        n.run(0.5)
        old = []
        n.routers[1].send_raw = lambda name, p: old.append(p)
        n.routers[1].prefixes = [(0x0a000000 + i * 256, 24) for i in range(600)]
        n.routers[1].originate(n.now)
        kept = n.routers[2]
        n.start(packet_version=3, boot=2)  # router 1 restarts with a higher boot number
        restarted, n.routers[2] = n.routers[1], kept  # router 2 keeps running
        n.run(1)
        b = n.routers[2]
        self.assertGreater(restarted.interfaces["to2"].tx_seq, 2 << 32)
        self.assertEqual(b.interfaces["to1"].state, "FULL")
        rejected = b.stats["rejected"]
        for p in old:
            b.receive("to1", p, "a", n.now)
        self.assertEqual(b.stats["rejected"], rejected + len(old))
        self.assertFalse(b.assembly["to1"].pending)

    def test_a_segment_delayed_beyond_the_window_is_refused(self):
        a, b, sent, _ = self.pair()
        a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(600)]
        a.originate(0.5)
        late = sent[0]
        sent.clear()
        a.interfaces["to2"].tx_seq += SEGMENT_WINDOW
        a.unacked.clear()
        a.originate(0.6)
        for p in sent:
            b.receive("to1", p, "a", 0.61)
        rejected = b.stats["rejected"]
        b.receive("to1", late, "a", 0.62)
        self.assertEqual(b.stats["rejected"], rejected + 1)

    def test_a_link_that_reorders_still_delivers_large_messages(self):
        n = Network()
        n.router(1, 1, "10.0.0.0/8")
        n.router(2)
        n.link(1, 2)

        def send(rid, name, packet):
            link = n.links[(rid, name)]
            n.counter += 1
            heapq.heappush(n.queue, (n.now + link["delay"] + n.random.random() * 0.005, n.counter,
                                     link["peer"], link["name"], packet, "a"))

        n._send = send
        n.start(packet_version=3, hello=0.05, dead=1.0)
        n.run(1)
        a, b = n.routers[1], n.routers[2]
        a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(6000)]
        a.originate(n.now)
        n.run(1)
        self.assertEqual(len(b.lsdb[1].prefixes), 6000)
        self.assertEqual(b.interfaces["to1"].state, "FULL")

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
