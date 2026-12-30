"""Deterministic event-driven PRP fast-reroute tests."""
import unittest
from src.prp_event_engine import EventDrivenPRP
from src.prp_multimetric import Link
from src.prp_transition import Flow


def engine(*, preinstalled=True, detect=1000, switch=100, converge=10000):
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {(a, b): Link(a, b, 100, 0, 10, 0, 1500)
             for a, b in pairs}
    lab = EventDrivenPRP(links, local_detection_us=detect,
                         switch_us=switch,
                         control_reconvergence_us=converge)
    lab.register_and_arm(Flow("f", 30, ("a", "b", "d"), 1400),
                         forwarding_preinstalled=preinstalled)
    return lab


class TestEventDrivenPRP(unittest.TestCase):
    def test_fast_switch_precedes_control_convergence(self):
        lab = engine()
        lab.fail("f", ("b", "d"))
        result = lab.run()["f"]
        self.assertEqual(result.local_switch_at_us, 1100)
        self.assertEqual(result.control_reconverged_at_us, 10000)
        self.assertEqual(result.active, ("a", "c", "d"))
        self.assertEqual(result.status, "protected")
        self.assertEqual(lab.protection.coordinator.utilization()[("b", "d")], 30)

    def test_no_preinstall_fails_closed(self):
        lab = engine(preinstalled=False)
        lab.fail("f", ("b", "d"))
        result = lab.run()["f"]
        self.assertIsNone(result.local_switch_at_us)
        self.assertEqual(result.status, "no_preinstalled_backup")
        self.assertEqual(result.active, ("a", "b", "d"))

    def test_zero_delay_events(self):
        lab = engine(detect=0, switch=0, converge=0)
        lab.fail("f", ("b", "d"))
        result = lab.run()["f"]
        self.assertEqual(result.local_switch_at_us, 0)
        self.assertEqual(result.control_reconverged_at_us, 0)

    def test_duplicate_failure_is_rejected(self):
        lab = engine()
        lab.fail("f", ("b", "d"))
        with self.assertRaises(ValueError):
            lab.fail("f", ("b", "d"))

    def test_invalid_failure_is_rejected(self):
        lab = engine()
        with self.assertRaises(ValueError):
            lab.fail("f", ("a", "c"))

    def test_negative_delay_is_rejected(self):
        with self.assertRaises(ValueError):
            engine(detect=-1)


if __name__ == "__main__":
    unittest.main()
