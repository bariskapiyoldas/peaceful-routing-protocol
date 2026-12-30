import csv
from bisect import bisect_left
from pathlib import Path
import unittest

from research.window_replay import GUARDS, WINDOW, peak, schedule, summarize


class WindowReplayTests(unittest.TestCase):
    def test_half_open(self):
        self.assertEqual(peak([]), 0)
        self.assertEqual(peak([0, WINDOW]), 1)
        self.assertEqual(peak([0, 0, WINDOW-1, WINDOW]), 3)

    def test_scaled_schedule(self):
        for guard, expected in zip(GUARDS, (1015, 1000, 1000, 994)):
            events = schedule(guard)
            self.assertEqual(len(events), 2520)
            self.assertEqual(peak([t for t, _ in events]), expected)
            self.assertEqual(sum(t >= 0 and k == 'O' for t, k in events), 230)

    def test_archived_counts_and_contributors(self):
        path = Path(__file__).resolve().parents[1]/'results/window-replay.csv'
        by_guard = {g: [] for g in GUARDS}
        with path.open(newline='') as f:
            for row in csv.reader(f):
                trial, guard, *times = map(int, row)
                self.assertEqual(trial, len(by_guard[guard])+1)
                result = summarize(trial, guard, times)
                # Independent scan anchored at left edges, not right edges.
                size, start = max((bisect_left(times, t+WINDOW)-i, i)
                                  for i,t in enumerate(times))
                self.assertEqual(size, result[4])
                by_guard[guard].append(size)
                if guard == 431 and size > 1000:
                    tags = [k for _, k in schedule(guard)[start:start+size]]
                    self.assertTrue(tags.count('B') > 570 or tags.count('O') > 380)
        for guard, (lo, hi, over) in zip(GUARDS, (
                (1015,1017,6), (1000,1002,5), (1000,1005,5), (995,1000,0))):
            values = by_guard[guard]
            self.assertEqual(len(values), 6)
            self.assertEqual((min(values), max(values), sum(v > 1000 for v in values)),
                             (lo, hi, over))
