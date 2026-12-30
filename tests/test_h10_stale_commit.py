"""H10 regression: a stale endpoint cannot commit after a higher promise.

This tests the authenticated Endpoint path, not merely the standalone
prepare_locked/commit_locked helpers. No network partition is simulated.
"""
import tempfile
import unittest
from pathlib import Path

import commit as c
from protocol import encode, stress
from recovery import search
from transport import Endpoint, read_state, seal, store


class TestH10StaleCommit(unittest.TestCase):
    def test_delayed_commit_rejected_after_successor_prepare(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'ingress-1.json'
            initial = c.ingress(1, stress(0)[2])
            store(path, initial)
            secret = bytes(range(32))
            old = Endpoint(folder, 1, 'session', secret)
            successor = Endpoint(folder, 1, 'session', secret)
            proposal = dict(failed=7, **search(*stress(0), 7))
            for endpoint in (old, successor):
                endpoint.binding = 'view'
                endpoint.proposal = proposal

            def send(endpoint, message):
                raw = encode(['session', 1, 'view', message])
                return endpoint.accept(seal(secret, b'PRP/exec/request/', raw))

            self.assertIsNotNone(send(old, ('PREPARE', (1, 11))))
            self.assertIsNotNone(send(successor, ('PREPARE', (2, 11))))
            fenced = read_state(path)
            self.assertEqual(fenced.promised, (2, 11))
            self.assertIsNone(send(old, ('COMMIT', (1, 11), 0, (1, 9), 5, 6)))
            self.assertEqual(read_state(path), fenced)
            self.assertFalse(read_state(path).draining)

    def test_repeated_lower_prepare_cannot_regress_durable_epoch(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'ingress-1.json'
            store(path, c.ingress(1, stress(0)[2]))
            secret = bytes(range(32))
            stale = Endpoint(folder, 1, 'session', secret)
            current = Endpoint(folder, 1, 'session', secret)
            proposal = dict(failed=7, **search(*stress(0), 7))
            for endpoint in (stale, current):
                endpoint.binding = 'view'
                endpoint.proposal = proposal

            def prepare(endpoint, epoch):
                raw = encode(['session', 1, 'view', ('PREPARE', epoch)])
                return endpoint.accept(seal(secret, b'PRP/exec/request/', raw))

            self.assertIsNotNone(prepare(current, (3, 11)))
            for _ in range(3):
                self.assertIsNone(prepare(stale, (1, 11)))
                self.assertEqual(read_state(path).promised, (3, 11))


if __name__ == '__main__':
    unittest.main()
