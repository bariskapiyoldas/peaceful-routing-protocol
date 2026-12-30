"""Crash/restart tests for the single-writer durable admission model."""
import json
import tempfile
import unittest
from pathlib import Path
from durable_reservation import DurableReservationLedger


class TestDurableReservation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "reservations.json"

    def open(self):
        return DurableReservationLedger(self.path, capacity=100, background=57)

    def test_restart_retains_reserved_headroom(self):
        first = self.open()
        self.assertTrue(first.reserve("op-1", 20, residual_bound=23,
                                      evidence_complete=True))
        second = self.open()  # new instance models process restart
        self.assertEqual(second.snapshot()["active"], {"op-1": 20})
        self.assertFalse(second.reserve("op-2", 20, residual_bound=23,
                                        evidence_complete=True))
        self.assertFalse(second.release("op-1"))
        self.assertTrue(second.release("op-1", completion_confirmed=True))
        third = self.open()
        self.assertEqual(third.snapshot()["active"], {})
        self.assertIn("op-1", third.snapshot()["completed"])
        self.assertFalse(third.reserve("op-1", 20, residual_bound=0,
                                       evidence_complete=True))
        self.assertTrue(third.reserve("op-2", 20, residual_bound=23,
                                      evidence_complete=True))

    def test_corrupt_journal_fails_closed(self):
        ledger = self.open()
        self.assertTrue(ledger.reserve("op-1", 20, residual_bound=23,
                                       evidence_complete=True))
        self.path.write_text("{corrupt")
        with self.assertRaises(ValueError):
            self.open()
        with self.assertRaises(ValueError):
            ledger.reserve("op-2", 1, residual_bound=0, evidence_complete=True)

    def test_tampered_oversubscription_fails_closed(self):
        self.open()
        self.path.write_text(json.dumps(dict(capacity=100, background=57,
                                             active={"a": 50}, completed=[])))
        with self.assertRaises(ValueError):
            self.open()

    def test_configuration_change_is_rejected(self):
        self.open()
        with self.assertRaises(ValueError):
            DurableReservationLedger(self.path, capacity=101, background=57)

    def test_incomplete_evidence_never_persists(self):
        ledger = self.open()
        self.assertFalse(ledger.reserve("op", 20, residual_bound=23))
        self.assertEqual(self.open().snapshot()["active"], {})


if __name__ == "__main__":
    unittest.main()
