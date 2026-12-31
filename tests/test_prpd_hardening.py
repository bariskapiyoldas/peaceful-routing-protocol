"""Receiver and sender checks that keep one bad value from spreading or crashing a router."""
import os
import tempfile
import unittest

from prpd import daemon, metrics, trust, wire
from prpd.sim import Network


def adjacent():
    n = Network()
    n.router(1), n.router(2)
    n.link(1, 2)
    n.start()
    n.run(3)
    router = n.routers[2]
    return n, router, next(iter(router.interfaces))


class Hardening(unittest.TestCase):
    def test_hello_counter_wraps(self):
        n, router, name = adjacent()
        for r in n.routers.values():
            for i in r.interfaces.values():
                i.hello_tx = 2**32 - 3
        n.run(2)
        itf = router.interfaces[name]
        self.assertEqual(itf.state, "FULL")
        self.assertGreater(itf.hello_tx, 2**32)
        self.assertLess(itf.hello_seq, 1000)
        self.assertNotIn(0, itf.hellos[-20:])

    def test_oversized_measurement_fits_the_field(self):
        delay, _, bandwidth = metrics.quantize(2**33, 0, 10**12)
        wire.LINK.pack(2, delay, 0, bandwidth, 0)

    def test_routes_ack_for_an_unsent_version_is_ignored(self):
        n = Network()
        n.router(1), n.router(2, 2)
        n.link(1, 2, relation="peer")
        n.start()
        n.run(2)
        router = n.routers[1]
        name, itf = next(iter(router.interfaces.items()))
        peer = n.routers[2]
        other = next(iter(peer.interfaces.values()))
        sent = itf.routes_version
        for version, seq in ((sent + 1000, other.tx_seq + 1), (2**64 - 1, other.tx_seq + 2)):
            packet = wire.seal(other.key, wire.ROUTES_ACK, peer.id, peer.domain, seq,
                               wire.LSP_ID.pack(0, version))
            router.receive(name, packet, "10.0.0.1", n.now)
        self.assertLessEqual(itf.routes_acked, sent)

    def test_boot_state_that_cannot_be_trusted_stops_the_router(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "boot")
            for stored in ("", "not a number", str(2**32 - 1)):
                with open(path, "w") as f:
                    f.write(stored)
                with self.assertRaises(ValueError, msg=stored):
                    trust.next_boot(path, 1000)
            with self.assertRaises(OSError):
                trust.next_boot(os.path.join(directory, "missing", "boot"), 1000)

    def test_bad_interface_settings_are_refused(self):
        for bad in ({"external": "friend"}, {"bandwidth_mbps": 0}, {"delay_us": -1}, {"delay_us": 2**32}):
            with self.assertRaises(SystemExit, msg=bad):
                daemon.parse_interface(dict({"name": "e0", "key": "00" * 32}, **bad))


if __name__ == "__main__":
    unittest.main()
