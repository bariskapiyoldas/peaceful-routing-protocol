"""Security and integration tests for PRP authenticated failure signals."""
import unittest

from src.prp_failure_wire import (FailureReceiver, FailureSignal,
                                  decode, encode)
from benchmarks.prp_authenticated_failover import run_authenticated_failover

KEY = b"test-research-key-32-bytes-long!!"
EDGE = ("b", "d")


class TestFailureWire(unittest.TestCase):
    def setUp(self):
        self.receiver = FailureReceiver({"node-b": KEY}, frozenset({EDGE}))

    def signal(self, seq=1, epoch=1, edge=EDGE, sender="node-b"):
        return encode(FailureSignal(sender, epoch, seq, edge), KEY)

    def test_authenticated_round_trip(self):
        self.assertEqual(decode(self.signal(), KEY).edge, EDGE)
        self.assertEqual(self.receiver.accept(self.signal()).sequence, 1)

    def test_replay_is_rejected(self):
        self.receiver.accept(self.signal())
        with self.assertRaises(ValueError):
            self.receiver.accept(self.signal())

    def test_out_of_order_sequence_is_rejected(self):
        self.receiver.accept(self.signal(3))
        with self.assertRaises(ValueError):
            self.receiver.accept(self.signal(2))

    def test_epoch_fencing(self):
        self.receiver.accept(self.signal(10, epoch=1))
        self.receiver.accept(self.signal(1, epoch=2))
        with self.assertRaises(ValueError):
            self.receiver.accept(self.signal(11, epoch=1))

    def test_tampered_datagram_is_rejected(self):
        data = bytearray(self.signal())
        data[10] ^= 1
        with self.assertRaises(ValueError):
            self.receiver.accept(bytes(data))

    def test_unknown_sender_is_rejected(self):
        with self.assertRaises(ValueError):
            self.receiver.accept(self.signal(sender="rogue"))

    def test_unknown_edge_is_rejected(self):
        with self.assertRaises(ValueError):
            self.receiver.accept(self.signal(edge=("a", "c")))

    def test_wrong_key_is_rejected(self):
        with self.assertRaises(ValueError):
            decode(self.signal(), b"different-key-32-bytes-long!!!!")

    def test_malformed_datagram_is_rejected(self):
        with self.assertRaises(ValueError):
            self.receiver.accept(b"garbage")

    def test_authenticated_udp_switches_prearmed_backup(self):
        result = run_authenticated_failover()
        self.assertTrue(result.accepted)
        self.assertEqual(result.selected, ("a", "c", "d"))

    def test_unknown_sender_does_not_switch(self):
        result = run_authenticated_failover(sender="rogue")
        self.assertFalse(result.switched)
        self.assertEqual(result.selected, result.primary)


if __name__ == "__main__":
    unittest.main()
