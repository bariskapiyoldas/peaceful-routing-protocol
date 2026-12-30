"""Local UDP lab tests. Uses ephemeral localhost ports only."""
import unittest

from benchmarks.prp_udp_lab import experiment


class TestUDPLab(unittest.TestCase):
    def test_preinstalled_backup_recovers(self):
        result = experiment(count=35, fail_after=10, interval_ms=2,
                            detection_delay_ms=5, preinstalled=True)
        self.assertEqual(result.packets_sent, 35)
        self.assertGreater(result.packets_received, 10)
        self.assertIsNotNone(result.first_backup_packet_ms)
        self.assertGreaterEqual(result.packets_lost, 1)

    def test_without_backup_never_recovers(self):
        result = experiment(count=35, fail_after=10, interval_ms=2,
                            detection_delay_ms=5, preinstalled=False)
        self.assertIsNone(result.first_backup_packet_ms)
        self.assertEqual(result.packets_received, 10)
        self.assertEqual(result.packets_lost, 25)

    def test_rejects_invalid_parameters(self):
        with self.assertRaises(ValueError):
            experiment(count=10, fail_after=10)
        with self.assertRaises(ValueError):
            experiment(interval_ms=0)


if __name__ == "__main__":
    unittest.main()
