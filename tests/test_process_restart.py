"""Subprocess crash-boundary checks for durable ingress promises and pending claims.

These are ingress process tests, not coordinator recovery or hardware FIB tests.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import commit as c
from protocol import stress
from transport import read_state, store

ROOT = Path(__file__).resolve().parents[1]


class TestProcessRestart(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'ingress-1.json'
        store(self.path, c.ingress(1, stress(0)[2]))

    def child(self, operation):
        script = '''
import os, sys
from pathlib import Path
import commit as c
from transport import read_state, store
path = Path(sys.argv[1])
s = read_state(path)
if sys.argv[2] == "promise":
    s, _ = c.on_prepare(s, (2, 11))
elif sys.argv[2] == "pending":
    s, _ = c.on_prepare(s, (1, 11))
    s, _ = c.on_commit(s, (1, 11), 0, (1, 9), 5, 6)
else:
    raise ValueError("invalid operation")
store(path, s)
os._exit(17)
'''
        env = dict(os.environ)
        env['PYTHONPATH'] = os.pathsep.join([str(ROOT / 'src'), env.get('PYTHONPATH', '')])
        result = subprocess.run([sys.executable, '-c', script, str(self.path), operation],
                                cwd=ROOT, env=env, timeout=10, check=False)
        self.assertEqual(result.returncode, 17)

    def test_h05_promise_survives_abrupt_process_exit(self):
        self.child('promise')
        state = read_state(self.path)
        self.assertEqual(state.promised, (2, 11))
        unchanged, reply = c.on_commit(state, (1, 11), 0, (1, 9), 5, 6)
        self.assertEqual((unchanged, reply), (state, None))

    def test_h02_pending_claim_survives_abrupt_process_exit(self):
        self.child('pending')
        state = read_state(self.path)
        self.assertEqual(dict(state.paths)[(1, 9)], 6)
        self.assertEqual(state.draining, (((1, 9), 5),))
        unchanged, reply = c.on_commit(state, (1, 11), 0, (1, 9), 5, 6)
        self.assertEqual((unchanged, reply), (state, None))


if __name__ == '__main__':
    unittest.main()
