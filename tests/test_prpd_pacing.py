"""Segment pacing and the local convergence delay."""
import unittest

from prpd import wire
from prpd.engine import SEGMENT_BURST, SEGMENT_RATE
from prpd.sim import Network


class Pacing(unittest.TestCase):
    def test_large_message_is_spread_over_time_and_arrives(self):
        n = Network()
        n.router(1, 1, "10.0.0.0/8")
        n.router(2)
        n.link(1, 2)
        n.start(packet_version=3, hello=0.1, dead=2.0)
        n.run(1)
        a, b = n.routers[1], n.routers[2]
        times, send = [], a.send_raw

        def record(name, packet):
            if packet[5] == 6:  # SEGMENT
                times.append(n.now)
            send(name, packet)

        a.send_raw = record
        a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(20000)]  # about 270 segments
        a.originate(n.now)
        self.assertLessEqual(len(times), SEGMENT_BURST)
        n.run(2)
        self.assertEqual(len(b.lsdb[1].prefixes), 20000)
        worst = max(sum(1 for t in times if start <= t < start + 0.1) for start in times)
        self.assertLessEqual(worst, SEGMENT_BURST + SEGMENT_RATE // 10 + 10)
        self.assertEqual(b.interfaces["to1"].state, "FULL")  # HELLOs were not held up
        self.assertFalse(a.interfaces["to2"].segment_queue)


def square(**options):
    """1-2 is the direct link; 1-3-2 is a loop-free alternate; 4 hangs behind 2."""
    n = Network()
    for r in (1, 2, 3, 4):
        n.router(r)
    n.link(1, 2), n.link(1, 3), n.link(3, 2), n.link(2, 4)
    n.start(**options)
    n.run(2)
    return n


class LocalDelay(unittest.TestCase):
    def test_protected_routes_stay_on_the_alternate_until_the_delay_ends(self):
        n = square(local_delay=0.5)
        r = n.routers[1]
        prefix = n.routers[4].prefixes[0]
        n.cut(1, 2, detected=True)
        repaired = r.fib["balanced"][prefix]
        self.assertEqual([h[1] for h in repaired], ["to3"])
        self.assertIsNotNone(r.delay_until)
        n.run(0.2)
        self.assertEqual(r.fib["balanced"][prefix], repaired)
        n.run(0.6)
        self.assertIsNone(r.delay_until)
        self.assertEqual(n.path(1, 4), [1, 3, 2, 4])

    def test_an_unrelated_change_ends_the_delay(self):
        n = square(local_delay=5)
        r = n.routers[1]
        n.cut(1, 2, detected=True)
        n.run(0.2)
        self.assertIsNotNone(r.delay_until)
        n.cut(2, 4, detected=True)
        n.run(0.2)
        self.assertIsNone(r.delay_until)
        with self.assertRaises(LookupError):
            n.path(1, 4)

    def test_off_by_default_and_bounded(self):
        n = square()
        n.cut(1, 2, detected=True)
        self.assertIsNone(n.routers[1].delay_until)
        with self.assertRaises(ValueError):
            square(local_delay=60)
