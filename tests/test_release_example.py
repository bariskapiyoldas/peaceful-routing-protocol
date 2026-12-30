import unittest
from dataclasses import replace
from research.release_example import Scope, Evidence, evaluate


class ReleaseExample(unittest.TestCase):
    def setUp(self):
        self.scope = Scope('epoch1/R1/move7/pathA', 'R5->R8/gold/entry', 'IP', 1_000_000)
        self.e = Evidence(self.scope, 10_000_000, 7_125_000, 1_025_000, 25_000,
                          continuous=True, injection_closed=True, coverage_verified=True)

    def check(self, claims=0, **changes):
        return evaluate(self.scope, replace(self.e, **changes), budget=12_500_000,
                        background=7_125_000, other_claims=claims, requested=2_500_000)

    def test_exact_fit_retains_old_bytes(self):
        self.assertEqual(self.check(), ('fits', 2_875_000))

    def test_one_byte_or_one_more_reservation(self):
        self.assertEqual(self.check(passed_lower=7_124_999), ('insufficient', 2_875_001))
        self.assertEqual(self.check(claims=1), ('insufficient', 2_875_000))

    def test_time_alone_cannot_release(self):
        self.assertEqual(self.check(elapsed_ns=10**12, passed_lower=0)[0], 'insufficient')
        self.assertEqual(self.check(elapsed_ns=10**12, injection_closed=False), ('pending', None))

    def test_crossing_even_with_zero_remaining(self):
        self.assertEqual(self.check(elapsed_ns=1_024_999, passed_lower=10_000_000),
                         ('crossing', None))

    def test_counter_reset_and_aggregate(self):
        self.assertEqual(self.check(continuous=False), ('unverified', None))
        self.assertEqual(self.check(coverage_verified=False), ('unverified', None))
        self.assertEqual(self.check(passed_lower=10_000_001), ('inconsistent', None))

    def test_wrong_scope(self):
        for key, value in [('operation', 'epoch2/R1/move7/pathA'),
                           ('resource', 'R8->R5/gold/entry'), ('accounting', 'framed'),
                           ('window_ns', 999_999)]:
            self.assertEqual(self.check(scope=replace(self.scope, **{key:value})), ('scope', None))

    def test_malformed_bounds(self):
        for n in (None, -1, 1.5, True):
            self.assertEqual(self.check(passed_lower=n), ('invalid', None))
