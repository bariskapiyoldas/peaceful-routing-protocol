"""Exhaust every three-attempt loss trace. A receipt alone never releases."""
from itertools import product
from unittest import TestCase

from benchmarks.prp_recovery_grid import BACKUP, initial
from src.prp_authority import LocalRepair, preauthorize, recover_exact
from src.prp_recovery_wire import (accept_arm, acknowledge_retirement,
                                   issue_arm, request_retirement)
from src.prp_recovery_delivery import Collector
from src.prp_release import Policy
from tests.test_prp_recovery_wire import topology


class Retirement(TestCase):
    def setup_exchange(self):
        self.links, self.s = initial(60, 50, 0)
        c = topology()
        self.w, self.i = c["writer"], c["ingress"]
        self.slot = LocalRepair("blue", 1, "x")
        permit = preauthorize(self.s, "x", BACKUP)
        self.arm = issue_arm(self.s, self.w, "ingress", permit)
        policy = Policy("ingress", "delivery", "drain")
        return Collector(self.s, self.w, policy, "x", 9, attempts=3)

    def respond(self, request):
        return acknowledge_retirement(self.slot, self.i, "writer", request)

    def test_loss_grid(self):
        # 0 = request lost, 1 = response lost, 2 = response delivered.
        successes = 0
        for trace in product(range(3), repeat=3):
            with self.subTest(trace=trace):
                retry = self.setup_exchange()
                before = self.s.witness.current
                expected = request_retirement(self.s, self.w, "ingress", "x", 9)
                for outcome in trace:
                    request = retry.request()
                    self.assertEqual(request, expected)
                    if outcome == 0:
                        continue
                    answer = self.respond(request)
                    self.slot = self.slot.restart()
                    with self.assertRaises(ValueError):
                        accept_arm(self.slot, self.i, "writer", self.arm)
                    if outcome == 2:
                        self.assertTrue(retry.receive("ingress", answer))
                        self.assertFalse(retry.receive("ingress", self.respond(request)))
                        successes += 1
                        break
                self.assertIsNone(retry.request())
                self.assertFalse(retry.ready)
                with self.assertRaises(ValueError):
                    retry.finish(stable=True)
                self.assertEqual(self.s.witness.current, before)
                for edge in (("a", "b"), ("e", "d")):
                    self.assertEqual(self.s.reservations()[edge], 60)
        self.assertEqual(successes, 19)

    def test_late_response_and_wrong_barrier(self):
        retry = self.setup_exchange()
        other = self.respond(request_retirement(self.s, self.w, "ingress", "x", 10))
        answer = self.respond(retry.request())
        with self.assertRaises(ValueError):
            retry.receive("ingress", other)
        for _ in range(2):
            self.assertIsNotNone(retry.request())
        self.assertIsNone(retry.request())
        self.assertFalse(retry.ready)
        self.assertTrue(retry.receive("ingress", answer))

    def test_writer_replaced(self):
        retry = self.setup_exchange()
        answer = self.respond(retry.request())
        fresh = recover_exact(self.s.witness, "blue", self.s.export(), self.links, 2)
        with self.assertRaises(ValueError):
            retry.receive("ingress", answer)
        with self.assertRaises(ValueError):
            retry.request()
        with self.assertRaises(ValueError):
            retry.finish(stable=True)
        self.assertEqual(fresh.reservations()["e", "d"], 60)
