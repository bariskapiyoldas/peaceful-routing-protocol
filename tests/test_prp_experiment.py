"""End-to-end PRP failure-to-transition experiment regression tests."""
import unittest
from src.prp_experiment import run_failure_recovery_experiment


class TestPRPExperiment(unittest.TestCase):
    def test_failure_switches_path_and_preserves_old_reservation_until_release(self):
        result = run_failure_recovery_experiment()
        self.assertEqual(result.before, ("a", "b", "d"))
        self.assertEqual(result.after, ("a", "c", "d"))
        self.assertEqual(result.reserved_before_release[("b", "d")], 30)
        self.assertEqual(result.reserved_before_release[("c", "d")], 30)
        self.assertEqual(result.reserved_after_release[("b", "d")], 0)
        self.assertEqual(result.reserved_after_release[("c", "d")], 30)


if __name__ == "__main__":
    unittest.main()
