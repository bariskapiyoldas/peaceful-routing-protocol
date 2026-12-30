"""Fail-closed write-ahead replay model regression tests."""
import json
import unittest

from src.prp_wal import Journal, recover
from src.prp_safe_transition import Evidence
from tests.test_prp_checkpoint import BACKUP, PRIMARY, links, prepared


class TestWriteAheadRecovery(unittest.TestCase):
    def test_committed_prepare_survives_stale_base(self):
        c, initial = prepared()
        # Base is taken with the first pending transition present.
        journal = Journal(c)
        journal.intent(c, "activate")
        c.activate(initial.grant)
        journal.commit(c)
        restored = recover(journal.export(), links(), 2)
        self.assertEqual(restored.flows["f"].active, PRIMARY)
        self.assertEqual(restored.transitions["f"].phase, "activated")
        self.assertEqual(restored.reservations()[("b", "d")], 60)
        self.assertEqual(restored.reservations()[("c", "d")], 60)

    def test_pending_intent_blocks_recovery(self):
        c, _ = prepared()
        journal = Journal(c)
        journal.intent(c, "activate")
        with self.assertRaises(ValueError):
            recover(journal.export(), links(), 2)

    def test_committed_finish_restores_new_active_path(self):
        c, t = prepared()
        journal = Journal(c)
        journal.intent(c, "complete")
        c.activate(t.grant)
        c.attest(Evidence("f", t.grant.generation, 1, "new_forwarding"))
        c.attest(Evidence("f", t.grant.generation, 1, "old_quiescent"))
        c.finish(t.grant)
        journal.commit(c)
        recovered = recover(journal.export(), links(), 2)
        self.assertEqual(recovered.flows["f"].active, BACKUP)
        self.assertEqual(recovered.reservations()[("b", "d")], 0)

    def test_corrupt_committed_state_fails_closed(self):
        c, t = prepared()
        journal = Journal(c)
        journal.intent(c, "activate")
        c.activate(t.grant)
        journal.commit(c)
        document = json.loads(journal.export())
        document["records"][-1]["state"]["payload"]["flows"][0]["demand_kbps"] = 1
        with self.assertRaises(ValueError):
            recover(json.dumps(document).encode(), links(), 2)

    def test_missing_commit_is_rejected(self):
        c, t = prepared()
        journal = Journal(c)
        journal.intent(c, "activate")
        c.activate(t.grant)
        journal.commit(c)
        document = json.loads(journal.export())
        document["records"].pop()
        with self.assertRaises(ValueError):
            recover(json.dumps(document).encode(), links(), 2)

    def test_reordered_records_are_rejected(self):
        c, t = prepared()
        journal = Journal(c)
        journal.intent(c, "activate")
        c.activate(t.grant)
        journal.commit(c)
        journal.intent(c, "duplicate-safe")
        journal.commit(c)
        document = json.loads(journal.export())
        document["records"][0], document["records"][2] = (
            document["records"][2], document["records"][0])
        with self.assertRaises(ValueError):
            recover(json.dumps(document).encode(), links(), 2)

    def test_unjournaled_mutation_cannot_start_new_intent(self):
        c, t = prepared()
        journal = Journal(c)
        c.activate(t.grant)
        with self.assertRaises(ValueError):
            journal.intent(c, "late")

    def test_empty_journal_recovers_base(self):
        c, _ = prepared()
        journal = Journal(c)
        recovered = recover(journal.export(), links(), 2)
        self.assertEqual(recovered.reservations()[("c", "d")], 60)
        self.assertEqual(recovered.transitions["f"].phase, "activated")


if __name__ == "__main__":
    unittest.main()
