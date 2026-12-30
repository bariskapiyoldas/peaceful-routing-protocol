"""Logical packet-level outage and incremental event timing regressions."""
import unittest

from src.prp_packet_trace import trace_packets
from src.prp_event_engine import EventDrivenPRP
from src.prp_multimetric import Link
from src.prp_transition import Flow


def engine(*, preinstalled=True, detect=1000, switch=100, converge=10000):
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {(a, b): Link(a, b, 100, 0, 10, 0, 1500) for a, b in pairs}
    lab = EventDrivenPRP(links, local_detection_us=detect,
                         switch_us=switch, control_reconvergence_us=converge)
    lab.register_and_arm(Flow("f", 30, ("a", "b", "d"), 1400),
                         forwarding_preinstalled=preinstalled)
    return lab


class TestPacketTrace(unittest.TestCase):
    def test_preinstalled_backup_reduces_sampled_loss(self):
        lab = engine(detect=1000, switch=100, converge=10000)
        report = trace_packets(lab, "f", ("b", "d"),
                               duration_us=5000, packet_interval_us=100)
        self.assertEqual(report.packets, 50)
        self.assertEqual(report.lost, 11)
        self.assertEqual(report.delivered, 39)
        self.assertEqual(report.first_recovered_at_us, 1100)
        self.assertEqual(report.longest_loss_burst, 11)
        self.assertEqual(report.interruption_upper_bound_us, 1100)

    def test_without_preinstallation_all_packets_fail(self):
        lab = engine(preinstalled=False)
        report = trace_packets(lab, "f", ("b", "d"),
                               duration_us=5000, packet_interval_us=100)
        self.assertEqual(report.lost, 50)
        self.assertIsNone(report.first_recovered_at_us)

    def test_incremental_events_do_not_jump_into_future(self):
        lab = engine()
        lab.fail("f", ("b", "d"))
        self.assertIsNone(lab.run_until(999)["f"].local_switch_at_us)
        self.assertIsNone(lab.run_until(1000)["f"].local_switch_at_us)
        self.assertEqual(lab.run_until(1100)["f"].local_switch_at_us, 1100)
        self.assertIsNone(lab.recovery["f"].control_reconverged_at_us)
        self.assertEqual(lab.run_until(10000)["f"].control_reconverged_at_us, 10000)

    def test_cannot_rewind_logical_clock(self):
        lab = engine()
        lab.run_until(100)
        with self.assertRaises(ValueError):
            lab.run_until(99)

    def test_invalid_packet_interval(self):
        with self.assertRaises(ValueError):
            trace_packets(engine(), "f", ("b", "d"), packet_interval_us=0)


if __name__ == "__main__":
    unittest.main()
