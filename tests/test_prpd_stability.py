"""Damping, rate limits, backoff, and segmented transfer under loss."""
import unittest

from prpd import segments, wire
from prpd.engine import LOAD_HOLD, ORIGINATE_BURST, RETRY_MAX
from prpd.sim import Network


def pair(**options):
    n = Network()
    n.router(1, 1, "10.0.0.0/8")
    n.router(2)
    n.link(1, 2)
    n.start(**options)
    n.run(0.5)
    return n


class Load(unittest.TestCase):
    def test_off_by_default(self):
        r = pair().routers[1]
        r.set_utilization("to2", 0.99, 1.0)
        self.assertEqual(r.interfaces["to2"].load, 0)

    def test_rises_at_once_falls_late_and_backs_off(self):
        r = pair(load_metric=True).routers[1]
        link = r.interfaces["to2"]
        r.set_utilization("to2", 0.95, 10)
        self.assertEqual(link.load, 3)
        r.set_utilization("to2", 0.0, 15)
        r.set_utilization("to2", 0.0, 15 + LOAD_HOLD - 1)
        self.assertEqual(link.load, 3)
        r.set_utilization("to2", 0.0, 15 + LOAD_HOLD)
        self.assertEqual(link.load, 2)
        r.set_utilization("to2", 0.95, 20 + LOAD_HOLD)   # back soon after falling
        self.assertEqual((link.load, link.load_hold), (3, 2 * LOAD_HOLD))


class Rates(unittest.TestCase):
    def test_origination_is_limited_and_the_last_state_still_goes_out(self):
        n = pair()
        r = n.routers[1]
        first = r.lsp_seq
        for _ in range(100):
            r.originate(n.now)
        self.assertLessEqual(r.lsp_seq - first, ORIGINATE_BURST)
        self.assertTrue(r.originate_pending)
        r.prefixes.append((0x0a050000, 16))  # inside the allowed 10.0.0.0/8
        r.originate(n.now)
        n.run(2.5)
        self.assertFalse(r.originate_pending)
        self.assertIn((0x0a050000, 16), [p[:2] for p in n.routers[2].lsdb[1].prefixes])

    def test_unanswered_lsp_is_retried_less_and_less_often(self):
        n = pair(dead=1000)
        a = n.routers[1]
        sent = []
        a.send_raw = lambda name, packet: sent.append(packet[5])
        a.originate(n.now)
        n.run(10)
        self.assertLess(sent.count(wire.LSP), 20)    # fixed 100 ms would give 100
        self.assertLessEqual(a.unacked[("to2", 1)][1], RETRY_MAX)


class LossyTransfer(unittest.TestCase):
    def test_lifetime_change_does_not_restart_reassembly(self):
        body = bytearray(wire.pack_lsp(1, 1, 60, [], [(i << 8, 24, 0, 0, ()) for i in range(300)]))
        first = [d for _, d in segments.split(wire.LSP, bytes(body))]
        body[12:14] = (59).to_bytes(2, "big")
        second = [d for _, d in segments.split(wire.LSP, bytes(body))]
        receiver = segments.Receiver()
        for data in first[1:]:
            self.assertIsNone(receiver.accept(wire.LSP, data, 0))
        self.assertEqual(wire.unpack_lsp(receiver.accept(wire.LSP, second[0], 0.1))[2], 59)

    def test_large_signed_lsp_arrives_over_a_lossy_link(self):
        for seed in range(5):
            n = Network(seed)
            n.router(1, 1, "10.0.0.0/8")
            n.router(2)
            n.link(1, 2)
            n.start(packet_version=3, hello=0.1, dead=2.0)
            n.run(1)
            for link in n.links.values():
                link["loss"] = 0.05
            a = n.routers[1]
            a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(6000)]  # ~90 kB, ~80 segments
            a.originate(n.now)
            n.run(8)
            self.assertEqual(len(n.routers[2].lsdb[1].prefixes), 6000, f"seed {seed}")
