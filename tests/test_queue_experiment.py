import unittest
from research.queue_experiment import run_case


class QueueExperimentTests(unittest.TestCase):
    def test_conservative_policies_safe(self):
        for queue in (0, 20, 80, 160, 320, 480):
            for rate in (10, 20, 30, 38):
                for lag in (0, 1, 3, 5):
                    rows = run_case(queue, rate, lag)
                    for r in rows:
                        if r["policy"] in ("drain_confirmed", "fresh_bound"):
                            self.assertEqual(r["over_capacity"], 0)

    def test_stale_zero_can_be_unsafe(self):
        rows = run_case(160, 38, 3)
        self.assertTrue(any(r["over_capacity"] for r in rows
                            if r["policy"] == "stale_telemetry"))

    def test_empty_queue(self):
        rows = run_case(0, 38, 3)
        self.assertTrue(all(not r["over_capacity"] for r in rows))


if __name__ == "__main__":
    unittest.main()
