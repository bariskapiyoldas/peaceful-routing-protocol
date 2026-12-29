"""Durable ingress-state precursor checks for H02-H05 (not coordinator crash tests)."""
import tempfile
import unittest
from pathlib import Path

import commit as c
from protocol import stress
from recovery import search
from transport import Endpoint, read_state, seal, store
from protocol import encode


class TestHandoverPersistence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.secret = bytes(range(32))
        self.path = self.folder / 'ingress-1.json'
        store(self.path, c.ingress(1, stress(0)[2]))
        self.epoch = (1, 11)
        self.flow = (1, 9)
        self.old, self.new = 5, 6
        self.restart()

    def restart(self):
        self.endpoint = Endpoint(self.folder, 1, 'session', self.secret)
        self.endpoint.binding = 'view'
        self.endpoint.proposal = dict(failed=7, **search(*stress(0), 7))

    def send(self, msg):
        payload = encode(['session', 1, 'view', msg])
        return self.endpoint.accept(seal(self.secret, b'PRP/exec/request/', payload))

    def prepare(self):
        self.assertIsNotNone(self.send(('PREPARE', self.epoch)))

    def commit(self):
        return self.send(('COMMIT', self.epoch, 0, self.flow, self.old, self.new))

    def test_h02_pending_commit_survives_endpoint_restart(self):
        self.prepare()
        self.assertIsNone(self.commit())
        before = read_state(self.path)
        self.assertEqual(before.draining, ((self.flow, self.old),))
        self.restart()
        self.assertEqual(read_state(self.path), before)
        self.assertIsNone(self.commit())
        self.assertEqual(read_state(self.path), before)

    def test_h03_new_path_does_not_clear_old_claim(self):
        self.prepare()
        self.commit()
        self.restart()
        self.assertEqual(dict(read_state(self.path).paths)[self.flow], self.new)
        self.assertEqual(read_state(self.path).draining, ((self.flow, self.old),))
        self.assertIsNone(self.commit())
        self.assertTrue(read_state(self.path).draining)

    def test_h04_duplicate_commit_after_drain_is_idempotent(self):
        self.prepare()
        self.commit()
        self.assertIsNotNone(self.send(('LAB_DRAIN', self.epoch, 0, self.flow, self.old, self.new)))
        completed = read_state(self.path)
        self.assertFalse(completed.draining)
        self.restart()
        self.assertIsNotNone(self.commit())
        self.assertEqual(read_state(self.path), completed)

    def test_h05_persisted_promise_fences_old_commit_after_restart(self):
        self.prepare()
        self.assertIsNotNone(self.send(('PREPARE', (2, 11))))
        self.restart()
        before = read_state(self.path)
        self.assertEqual(before.promised, (2, 11))
        self.assertIsNone(self.commit())
        self.assertEqual(read_state(self.path), before)


if __name__ == '__main__':
    unittest.main()
