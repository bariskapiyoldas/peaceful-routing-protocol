import unittest

from benchmarks.exit_lab import summarize


class TraceTests(unittest.TestCase):
    tx = "0 0 0\n1 1000000 101\n2 2000000 0\n3 3000000 0\n4 4000000 0\n5 5000000 0"
    rx = "0 0 2 to2\n3 3000000 3100000 to5\n4 4000000 4100000 to5"

    def test_attempts_include_local_errors(self):
        self.assertEqual(summarize(self.tx, self.rx, 500000, "to5", 2), (2.5, 2, 4, 1))

    def test_wrong_exit_breaks_suffix(self):
        with self.assertRaises(RuntimeError):
            summarize(self.tx, self.rx.replace("to5", "to2", 1), 500000, "to5", 2)

    def test_bad_observation(self):
        for extra in ("1 1000000 1100000 to5", "3 3000000 3200000 to5", "2 2000000 1000000 to5"):
            with self.assertRaises(ValueError):
                summarize(self.tx, self.rx + "\n" + extra, 500000, "to5", 2)
