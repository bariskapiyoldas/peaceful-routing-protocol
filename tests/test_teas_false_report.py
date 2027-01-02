"""Check the faulty-ingress counts against the event order itself."""
import unittest

from verification.teas_false_report import explore, schedules, trial


class FalseReportTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(list(schedules())), 60)
        counts = explore()
        for fault, trusted, observed in (("none", (9, 0), (9, 0)),
                                         ("hides_pending", (20, 11), (12, 3)),
                                         ("ignores_fence", (9, 9), (5, 5))):
            for rule, expected in (("trust_reports", trusted), ("with_observer", observed),
                                   ("one_may_be_wrong", (0, 0))):
                with self.subTest(fault=fault, rule=rule):
                    self.assertEqual((counts[fault][rule]["admitted"],
                                      counts[fault][rule]["overcommit"]), expected)

    def test_what_the_observer_misses_carries_no_traffic_at_decision_time(self):
        for fault in ("hides_pending", "ignores_fence"):
            for order in schedules():
                if trial(order, fault, "with_observer")[1]:
                    self.assertLess(order.index("decide"), order.index("activate"), order)


if __name__ == "__main__":
    unittest.main()
