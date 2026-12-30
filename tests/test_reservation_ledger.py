"""Deterministic local reservation contention and release controls."""
import threading
import unittest
from reservation_ledger import ReservationLedger


class TestReservationLedger(unittest.TestCase):
    def test_two_admissions_cannot_both_consume_same_headroom(self):
        ledger = ReservationLedger(100, background=57)
        barrier = threading.Barrier(3)
        results = []
        results_lock = threading.Lock()

        def worker(operation):
            barrier.wait()
            accepted = ledger.reserve(operation, 20, residual_bound=23,
                                      evidence_complete=True)
            with results_lock:
                results.append(accepted)

        threads = [threading.Thread(target=worker, args=(f"op-{i}",))
                   for i in range(2)]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(len(ledger.snapshot()), 1)

    def test_exact_boundary_and_missing_evidence(self):
        ledger = ReservationLedger(100, background=57)
        self.assertFalse(ledger.reserve("too-large", 20, residual_bound=24,
                                        evidence_complete=True))
        self.assertFalse(ledger.reserve("unknown", 20, residual_bound=23))
        self.assertTrue(ledger.reserve("accepted", 20, residual_bound=23,
                                       evidence_complete=True))
        self.assertFalse(ledger.reserve("accepted", 20, residual_bound=0,
                                        evidence_complete=True))
        self.assertFalse(ledger.reserve("other", 1, residual_bound=23,
                                        evidence_complete=True))

    def test_release_requires_explicit_confirmation(self):
        ledger = ReservationLedger(100, background=57)
        self.assertTrue(ledger.reserve("first", 20, residual_bound=23,
                                       evidence_complete=True))
        self.assertFalse(ledger.release("first"))
        self.assertFalse(ledger.reserve("second", 20, residual_bound=23,
                                        evidence_complete=True))
        self.assertTrue(ledger.release("first", completion_confirmed=True))
        self.assertFalse(ledger.release("first", completion_confirmed=True))
        self.assertTrue(ledger.reserve("second", 20, residual_bound=23,
                                       evidence_complete=True))

    def test_reject_invalid_values(self):
        ledger = ReservationLedger(100)
        for value in (-1, float("nan"), float("inf"), True, "20"):
            with self.subTest(value=value):
                self.assertFalse(ledger.reserve("op", value, residual_bound=0,
                                                evidence_complete=True))
                self.assertFalse(ledger.reserve("op", 20, residual_bound=value,
                                                evidence_complete=True))
        with self.assertRaises(ValueError):
            ReservationLedger(float("nan"))


if __name__ == "__main__":
    unittest.main()
