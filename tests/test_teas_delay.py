"""Check the decision against event order, independently of the report builder."""
import unittest

from verification.teas_delay import explore, schedules, trial


class DelayTests(unittest.TestCase):
    def test_all_orders(self):
        orders = set(schedules())
        self.assertEqual(len(orders), 180)
        for order in orders:
            pos = order.index
            complete = max(pos("deliver_west"), pos("deliver_east")) < pos("decide")
            fenced = pos("east") < pos("install")
            for lost in ((), ("west",), ("east",), ("west", "east")):
                with self.subTest(order=order, lost=lost):
                    result = trial(order, lost)
                    self.assertEqual(result["admitted"], complete and fenced and not lost)
                    self.assertFalse(result["unsafe"])

    def test_controls(self):
        for lost, admitted, missing, pending in (
                ((), 26, 45, 10), (("west",), 0, 45, 0),
                (("east",), 0, 60, 0), (("west", "east"), 0, 60, 0)):
            self.assertEqual(explore(lost), dict(
                orders=180, admitted=admitted, unsafe=0,
                unsafe_without_barrier=missing, unsafe_ignoring_pending=pending))

    def test_hidden_installation(self):
        order = ("west", "deliver_west", "install", "east", "decide", "deliver_east")
        self.assertTrue(trial(order)["unsafe_without_barrier"])
        self.assertFalse(trial(order)["unsafe_ignoring_pending"])
