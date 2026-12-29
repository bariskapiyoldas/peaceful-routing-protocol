"""Precursor checks for handover invariants; no OS crash or durable restart."""
import unittest

import commit as c
from protocol import stress
from sim import I


class TestHandoverModel(unittest.TestCase):
    def setUp(self):
        self.current = stress(0)[2]
        self.flow = (1, 9)
        self.old = self.current[self.flow]
        self.new = 6 if self.old != 6 else 5
        self.first = (1, 5)
        self.second = (2, 8)

    def test_h01_higher_epoch_fences_lower_epoch(self):
        state = c.ingress(1, self.current)
        state, _ = c.on_prepare(state, self.first)
        state, _ = c.on_prepare(state, self.second)
        unchanged, reply = c.on_commit(state, self.first, 0, self.flow, self.old, self.new)
        self.assertEqual(unchanged, state)
        self.assertIsNone(reply)
        advanced, reply = c.on_commit(state, self.second, 0, self.flow, self.old, self.new)
        self.assertIsNone(reply)
        self.assertEqual(dict(advanced.paths)[self.flow], self.new)
        self.assertTrue(advanced.draining)

    def test_h06_delayed_predecessor_commit_is_rejected(self):
        state, _ = c.on_prepare(c.ingress(1, self.current), self.first)
        state, _ = c.on_prepare(state, self.second)
        after, reply = c.on_commit(state, self.first, 0, self.flow, self.old, self.new)
        self.assertEqual((after, reply), (state, None))

    def test_h07_missing_ingress_prevents_reconciliation(self):
        reports = [c.on_prepare(c.ingress(i, self.current), self.second)[1] for i in I]
        self.assertEqual(c.view(reports, 7), self.current)
        for index in range(len(reports)):
            self.assertIsNone(c.view(reports[:index] + reports[index+1:], 7))


if __name__ == '__main__':
    unittest.main()
