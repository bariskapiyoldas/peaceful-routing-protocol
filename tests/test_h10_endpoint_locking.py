"""H10 endpoint regression: independent endpoint objects share durable ingress state."""
import tempfile
import unittest
from pathlib import Path

import commit as c
from protocol import encode, stress
from recovery import search
from transport import Endpoint, read_state, seal, store


class TestH10EndpointLocking(unittest.TestCase):
    def test_stale_endpoint_cannot_overwrite_higher_promise(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'ingress-1.json'
            store(path, c.ingress(1, stress(0)[2]))
            secret = bytes(range(32))
            endpoints = [Endpoint(folder, 1, 'session', secret) for _ in range(2)]
            proposal = dict(failed=7, **search(*stress(0), 7))
            for endpoint in endpoints:
                endpoint.binding = 'view'
                endpoint.proposal = proposal

            def send(endpoint, kind, epoch):
                msg = encode(['session', 1, 'view', [kind, epoch]])
                return endpoint.accept(seal(secret, b'PRP/exec/request/', msg))

            self.assertIsNotNone(send(endpoints[1], 'PREPARE', (2, 11)))
            self.assertEqual(read_state(path).promised, (2, 11))
            # The other object still has an older cached state.
            self.assertEqual(endpoints[0].s.promised, (0, 0))
            self.assertIsNone(send(endpoints[0], 'PREPARE', (1, 11)))
            self.assertEqual(read_state(path).promised, (2, 11))


if __name__ == '__main__':
    unittest.main()
