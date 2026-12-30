"""H07/H10 partial-view admission reference tests.

A local fence is not a distributed consensus service. These checks prove only
that a coordinator using the explicit all-ingress report gate fails closed.
"""
import unittest

import commit as c
from evidence import AdmissionFence
from protocol import stress
from sim import I


def reconcile_and_authorize(fence, epoch, reports, failed, external_authorization):
    """Model-only admission gate; no network or hardware operation."""
    view = c.view(reports, failed)
    if view is None:
        return False
    return fence.authorize(epoch, bool(external_authorization))


class TestH07PartialViewAdmission(unittest.TestCase):
    def setUp(self):
        self.current = stress(0)[2]
        self.failed = 7
        self.epoch = (2, 11)
        self.reports = [
            c.on_prepare(c.ingress(i, self.current), self.epoch)[1]
            for i in I
        ]

    def test_missing_each_ingress_blocks_admission(self):
        for missing in range(len(self.reports)):
            with self.subTest(missing=missing):
                fence = AdmissionFence()
                self.assertTrue(fence.promise(self.epoch))
                reports = self.reports[:missing] + self.reports[missing + 1:]
                self.assertFalse(reconcile_and_authorize(
                    fence, self.epoch, reports, self.failed, True))
                self.assertFalse(fence.may_admit(self.epoch, False))

    def test_conflicting_epoch_and_conflicting_duplicate_block_admission(self):
        conflicting = list(self.reports)
        altered = list(conflicting[0])
        altered[1] = (3, 12)
        conflicting[0] = tuple(altered)
        duplicate = list(self.reports)
        altered_duplicate = list(duplicate[0])
        altered_duplicate[3] = ()  # Same owner and epoch, conflicting path report.
        for reports in (conflicting, self.reports + [tuple(altered_duplicate)]):
            with self.subTest(reports=reports):
                fence = AdmissionFence()
                self.assertTrue(fence.promise(self.epoch))
                self.assertFalse(reconcile_and_authorize(
                    fence, self.epoch, reports, self.failed, True))
                self.assertFalse(fence.may_admit(self.epoch, False))

    def test_identical_duplicate_is_idempotent(self):
        fence = AdmissionFence()
        self.assertTrue(fence.promise(self.epoch))
        self.assertTrue(reconcile_and_authorize(
            fence, self.epoch, self.reports + self.reports[:1], self.failed, True))
        self.assertTrue(fence.may_admit(self.epoch, False))

    def test_complete_view_requires_external_authorization(self):
        fence = AdmissionFence()
        self.assertTrue(fence.promise(self.epoch))
        self.assertFalse(reconcile_and_authorize(
            fence, self.epoch, self.reports, self.failed, False))
        self.assertFalse(fence.may_admit(self.epoch, False))
        self.assertTrue(reconcile_and_authorize(
            fence, self.epoch, self.reports, self.failed, True))
        self.assertTrue(fence.may_admit(self.epoch, False))
        self.assertFalse(fence.may_admit(self.epoch, True))


if __name__ == '__main__':
    unittest.main()
