"""PRP v6 laboratory wire and adjacency security regression tests."""
import unittest
from src.prp_wire_v6 import (encode, decode, NeighborSession, HELLO, SUMMARY, ACK,
                             UPDATE, FULL, DOWN, INIT, SYNC)

KEY = b"k" * 32


def frame(kind, seq, body, incarnation=1, key=KEY, area=9, sender=2, recipient=1):
    return encode(key, area, sender, recipient, incarnation, seq, kind, body)


class WireV6(unittest.TestCase):
    def test_roundtrip_and_fsm(self):
        peer = NeighborSession(9, 1, 2, KEY)
        self.assertEqual(peer.receive(frame(HELLO, 1, {"sees": 1}), 1), SYNC)
        self.assertEqual(peer.receive(frame(SUMMARY, 2, {"generation": 7}), 2), SYNC)
        self.assertEqual(peer.receive(frame(ACK, 3, {"synchronized": True}), 3), FULL)
        self.assertEqual(decode(KEY, frame(UPDATE, 4, {"links": []}), 9, 2, 1)[2], UPDATE)
        self.assertTrue(peer.expire(9, 4))
        self.assertEqual(peer.state, DOWN)

    def test_tamper_wrong_peer_and_truncation(self):
        original = frame(HELLO, 1, {"sees": 1})
        for packet in (original[:-1], original + b"x", original[:-33] + b"x" + original[-32:]):
            with self.assertRaises(ValueError):
                decode(KEY, packet, 9, 2, 1)
        for args in ((KEY, original, 10, 2, 1), (KEY, original, 9, 3, 1),
                     (b"x" * 32, original, 9, 2, 1)):
            with self.assertRaises(ValueError):
                decode(*args)

    def test_replay_restart_and_out_of_order(self):
        peer = NeighborSession(9, 1, 2, KEY)
        hello = frame(HELLO, 1, {"sees": 1})
        peer.receive(hello, 1)
        with self.assertRaises(ValueError):
            peer.receive(hello, 2)
        with self.assertRaises(ValueError):
            peer.receive(frame(ACK, 2, {"synchronized": True}), 2)
        self.assertEqual(peer.receive(frame(HELLO, 1, {"sees": 1}, 2), 3), SYNC)
        with self.assertRaises(ValueError):
            peer.receive(frame(HELLO, 50, {"sees": 1}, 1), 4)

    def test_no_data_before_hello(self):
        peer = NeighborSession(9, 1, 2, KEY)
        with self.assertRaises(ValueError):
            peer.receive(frame(UPDATE, 1, {}), 1)
        self.assertEqual(peer.receive(frame(HELLO, 1, {"sees": 99}), 1), INIT)
        with self.assertRaises(ValueError):
            peer.receive(frame(SUMMARY, 2, {"generation": 0}), 2)

    def test_cold_start_between_two_honest_speakers(self):
        a, b = NeighborSession(9, 1, 2, KEY), NeighborSession(9, 2, 1, KEY)
        to_a = lambda n, body: frame(HELLO, n, body)
        to_b = lambda n, body: frame(HELLO, n, body, sender=1, recipient=2)
        self.assertEqual(b.receive(to_b(1, {}), 1), INIT)
        self.assertEqual(a.receive(to_a(1, {"sees": 1}), 2), SYNC)
        self.assertEqual(b.receive(to_b(2, {"sees": 2}), 3), SYNC)

    def test_rejected_frame_does_not_change_state(self):
        peer = NeighborSession(9, 1, 2, KEY)
        peer.receive(frame(HELLO, 1, {"sees": 1}), 1)
        peer.receive(frame(SUMMARY, 2, {"generation": 0}), 2)
        peer.receive(frame(ACK, 3, {"synchronized": True}), 3)
        before = (peer.state, peer.incarnation, peer.sequence, peer.last_seen)
        with self.assertRaises(ValueError):
            peer.receive(frame(UPDATE, 1, {}, incarnation=2), 4)
        self.assertEqual((peer.state, peer.incarnation, peer.sequence, peer.last_seen), before)

    def test_one_way_hello_drops_full_adjacency(self):
        peer = NeighborSession(9, 1, 2, KEY)
        peer.receive(frame(HELLO, 1, {"sees": 1}), 1)
        peer.receive(frame(SUMMARY, 2, {"generation": 0}), 2)
        peer.receive(frame(ACK, 3, {"synchronized": True}), 3)
        self.assertEqual(peer.receive(frame(HELLO, 4, {"sees": 1}), 4), FULL)
        self.assertEqual(peer.receive(frame(HELLO, 5, {}), 5), INIT)

    def test_ack_needs_summary(self):
        peer = NeighborSession(9, 1, 2, KEY)
        peer.receive(frame(HELLO, 1, {"sees": 1}), 1)
        with self.assertRaises(ValueError):
            peer.receive(frame(ACK, 2, {"synchronized": True}), 2)

    def test_oversize_and_invalid_values(self):
        with self.assertRaises(ValueError):
            frame(HELLO, 1, {"padding": "x" * 4096})
        with self.assertRaises(ValueError):
            encode(KEY, -1, 2, 1, 1, 1, HELLO, {})
        with self.assertRaises(ValueError):
            frame(HELLO, 1, {"nan": float("nan")})


if __name__ == "__main__":
    unittest.main()
