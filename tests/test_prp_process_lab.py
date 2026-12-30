"""Smoke and negative tests for independent-process UDP lab."""
import unittest
from benchmarks.prp_process_lab import trial, sample


class TestProcessLab(unittest.TestCase):
    def test_preinstalled_backup_receives_real_udp(self):
        result = trial(count=100, interval_ms=3, fail_after_ms=60,
                       detection_ms=5, preinstalled=True)
        self.assertEqual(result.sent, 100)
        self.assertIsNotNone(result.first_backup_after_signal_ms)
        self.assertGreater(result.received, 0)
        self.assertLess(result.lost, result.sent)

    def test_without_preinstall_no_backup_packet(self):
        result = trial(count=100, interval_ms=3, fail_after_ms=60,
                       detection_ms=5, preinstalled=False)
        self.assertEqual(result.sent, 100)
        self.assertIsNone(result.first_backup_after_signal_ms)
        self.assertGreater(result.lost, 0)

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            trial(count=1)
        with self.assertRaises(ValueError):
            sample(runs=0)


if __name__ == "__main__":
    unittest.main()
