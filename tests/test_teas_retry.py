import json
import socket
import tempfile
import unittest
from itertools import product
from unittest.mock import Mock, patch

from verification.teas_cut import Lab, MEMBERS, SIZE, exchange
from verification.teas_delay import schedules
from verification.teas_retry import LOSSES, explore, recover, trial


def snapshot(member, pending=0):
    return dict(ingress=member, members=list(MEMBERS), epoch=2,
                owner="successor", status="promised", pending=pending)


class RetryTests(unittest.TestCase):
    def test_all_loss_patterns(self):
        for order in schedules():
            safe = order.index("east") < order.index("install")
            ready = all(order.index("deliver_" + m) < order.index("decide")
                        for m in MEMBERS)
            for losses in product(LOSSES, repeat=3):
                first = next((i for i, loss in enumerate(losses, 1)
                              if not loss and (i > 1 or ready)), None)
                expected = "admit" if safe and first else "defer"
                self.assertEqual(trial(order, losses), (expected, first or 3),
                                 (order, losses))
        self.assertEqual(explore(), dict(orders=11520, round_1=416, round_2=1816,
                                         round_3=1362, deferred=7926, unsafe=0))

    def test_no_mix_across_attempts(self):
        def alternating(number, member):
            if member == MEMBERS[number % 2]:
                return snapshot(member)
            raise TimeoutError
        self.assertEqual(recover(alternating), ("defer", 3))

    def test_limits_and_conflicts(self):
        for count in (0, 4, True, 1.0):
            with self.assertRaises(ValueError):
                recover(lambda *_: None, count)
        for change in (dict(epoch=2.0), dict(epoch=1), dict(owner="rival"),
                       dict(ingress="east"), dict(pending=-1), dict(members=[])):
            def read(number, member):
                return dict(snapshot("west"), **change) if member == "west" else None
            self.assertEqual(recover(read), ("reconcile", 1))

    def test_pending_is_not_a_timeout(self):
        read = Mock(side_effect=[snapshot("west"), snapshot("east", SIZE)])
        self.assertEqual(recover(read), ("defer", 1))
        self.assertEqual(read.call_count, 2)

    def test_late_reply_on_loopback(self):
        with tempfile.TemporaryDirectory() as root, Lab(root) as lab:
            sock = lab.clients["successor"]
            # Leave the East reply unread, then query West on the same socket.
            sock.sendto(json.dumps([0, ["promise", 2, "successor"]]).encode(),
                        lab.nodes["east"][1])
            self.assertTrue(sock.recvfrom(2048, socket.MSG_PEEK)[0])
            self.assertEqual(recover(lambda _, m: lab.send(m)), ("admit", 1))
            self.assertEqual(sock.gettimeout(), 2)

    def test_old_replies_do_not_extend_deadline(self):
        sock = Mock()
        sock.gettimeout.return_value = 1
        sock.recvfrom.return_value = (b'[1, {}]', ("127.0.0.1", 9999))
        with patch("verification.teas_cut.time.monotonic", side_effect=[0, 0.1, 0.8, 1.1]):
            with self.assertRaises(TimeoutError):
                exchange(sock, ("127.0.0.1", 9999), 2, [])
        self.assertEqual(sock.recvfrom.call_count, 2)
        sock.settimeout.assert_called_with(1)

    def test_restart_after_lost_reply(self):
        for pending in (False, True):
            with tempfile.TemporaryDirectory() as root, Lab(root) as lab:
                if pending:
                    lab.send("east", "install", 1, "prior")

                def read(number, member):
                    lost = number == 1 and member == "east"
                    report = lab.send(member, lose_reply=lost)
                    if lost:
                        lab.stop(member)
                        lab.start(member)
                    return report

                self.assertEqual(recover(read), ("defer" if pending else "admit", 2))

    def test_partition_heals(self):
        for pending in (False, True):
            with tempfile.TemporaryDirectory() as root, Lab(root) as lab:
                lab.clients["successor"].settimeout(0.5)
                lab.isolated["east"].set()

                def read(number, member):
                    if number == 2 and member == "west":
                        if pending:
                            prior = lab.send("east", "install", 1, "prior")
                            self.assertEqual(prior["status"], "accepted")
                        lab.isolated["east"].clear()
                    return lab.send(member)

                self.assertEqual(recover(read), ("defer" if pending else "admit", 2))
                late = lab.send("east", "install", 1, "prior")
                self.assertEqual(late["status"], "fenced")

    def test_writer_changes_between_attempts(self):
        with tempfile.TemporaryDirectory() as root, Lab(root) as lab:
            def read(number, member):
                if number == 2 and member == "west":
                    lab.send("west", epoch=3, writer="rival")
                return lab.send(member, lose_reply=number == 1 and member == "east")
            self.assertEqual(recover(read), ("reconcile", 2))
