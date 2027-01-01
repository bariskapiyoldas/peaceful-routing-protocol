import csv
import unittest

from benchmarks.exit_summary import RESULTS, summarize


class ExitSummaryTests(unittest.TestCase):
    def test_archived_medians_and_counts(self):
        with (RESULTS / "prp-exit-summary.csv").open(newline="") as source:
            rows = list(csv.reader(source))[1:]
        self.assertEqual(rows, [list(map(str, row)) for row in summarize()])
        self.assertEqual(len(rows), 28)
        self.assertEqual(sum(int(row[4]) for row in rows), 200)
        for study, event, build, mode, n, low, center, high, cut, lost in rows:
            expected = 3 if event == "internal-link" else (
                5 if event == "silent-exit" or build == "source-build" else 10)
            self.assertEqual(int(n), expected)
            self.assertLessEqual(float(low), float(center))
            self.assertLessEqual(float(center), float(high))
