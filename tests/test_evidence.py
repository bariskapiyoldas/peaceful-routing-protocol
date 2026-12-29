import unittest
from evidence import Claim, Evidence, Ledger, AdmissionFence


class TestEvidence(unittest.TestCase):
    def test_h08_stale_evidence_cannot_release_reused_path(self):
        ledger = Ledger({'assurance'})
        first = Claim((1, 11), 'op-1', (1, 9), 'path-A')
        second = Claim((2, 11), 'op-2', (1, 9), 'path-A')
        ledger.reserve(first)
        self.assertTrue(ledger.release(Evidence(*first.__dict__.values(), 'assurance')))
        ledger.reserve(second)
        self.assertFalse(ledger.release(Evidence(*first.__dict__.values(), 'assurance')))
        self.assertEqual(ledger.outstanding, {second})
        self.assertFalse(ledger.release(Evidence(*second.__dict__.values(), 'untrusted')))
        self.assertTrue(ledger.release(Evidence(*second.__dict__.values(), 'assurance')))

    def test_duplicate_completion_does_not_release_new_claim(self):
        ledger = Ledger({'assurance'})
        claim = Claim((1, 11), 'op-1', (1, 9), 'path-A')
        evidence = Evidence((1, 11), 'op-1', (1, 9), 'path-A', 'assurance')
        ledger.reserve(claim)
        self.assertTrue(ledger.release(evidence))
        self.assertFalse(ledger.release(evidence))
        with self.assertRaises(ValueError):
            ledger.reserve(claim)

    def test_h10_old_epoch_cannot_admit_after_higher_promise(self):
        fence = AdmissionFence()
        self.assertTrue(fence.promise((1, 11)))
        self.assertTrue(fence.authorize((1, 11), True))
        self.assertTrue(fence.may_admit((1, 11), False))
        self.assertTrue(fence.promise((2, 12)))
        self.assertFalse(fence.may_admit((1, 11), False))
        self.assertFalse(fence.may_admit((2, 12), False))
        self.assertFalse(fence.authorize((2, 12), False))
        self.assertTrue(fence.authorize((2, 12), True))
        self.assertFalse(fence.may_admit((2, 12), True))
        self.assertTrue(fence.may_admit((2, 12), False))


if __name__ == '__main__':
    unittest.main()
