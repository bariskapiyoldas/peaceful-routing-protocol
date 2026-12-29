import tempfile
import unittest
from pathlib import Path
from journal import Journal


class TestJournal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'coordinator.json'
        self.journal = Journal(self.path)

    def test_h09_intent_not_hardware_completion(self):
        self.journal.intent('op-1', (1, 11), (1, 9), 5, 6)
        restarted = Journal(self.path)
        self.assertEqual(restarted.pending_reconciliation()['op-1']['status'], 'PENDING')
        self.assertFalse(restarted.installed('op-1'))
        self.assertEqual(restarted.pending_reconciliation()['op-1']['status'], 'PENDING')
        self.assertTrue(restarted.installed('op-1', independently_verified=True))
        self.assertEqual(Journal(self.path).pending_reconciliation()['op-1']['status'], 'INSTALLED_UNDRAINED')

    def test_duplicate_operation_id_rejects_conflicting_payload(self):
        self.journal.intent('op-1', (1, 11), (1, 9), 5, 6)
        self.journal.intent('op-1', (1, 11), (1, 9), 5, 6)
        with self.assertRaises(ValueError):
            self.journal.intent('op-1', (1, 11), (1, 9), 5, 7)
        self.assertEqual(len(self.journal.read()), 1)

    def test_unknown_operation_cannot_be_confirmed(self):
        self.assertFalse(self.journal.installed('missing', independently_verified=True))


if __name__ == '__main__':
    unittest.main()
