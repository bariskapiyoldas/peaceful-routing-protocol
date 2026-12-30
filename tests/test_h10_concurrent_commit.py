"""Concurrent same-generation COMMIT race across independent processes.

This checks atomic file-backed admission at one ingress. It does not model
physical forwarding, network partition, or distributed capacity safety.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

import commit as c
from protocol import stress
from transport import read_state, store

ROOT = Path(__file__).resolve().parents[1]
CHILD = r"""
import json, sys, time
from pathlib import Path
from transport import commit_locked
state, ready, go, new = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4])
ready.touch()
deadline = time.monotonic() + 10
while not go.exists():
    if time.monotonic() > deadline:
        sys.exit(70)
    time.sleep(.002)
s, reply = commit_locked(state, (1, 11), 0, (1, 9), 5, new)
print(json.dumps({'paths': list(s.paths), 'draining': list(s.draining), 'reply': reply}))
"""


class TestH10ConcurrentCommit(unittest.TestCase):
    def test_competing_commits_do_not_both_apply(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / 'ingress-1.json'
            original = c.ingress(1, stress(0)[2])
            self.assertEqual(dict(original.paths)[(1, 9)], 5)
            promised, _ = c.on_prepare(original, (1, 11))
            store(path, promised)
            env = dict(os.environ)
            env['PYTHONPATH'] = str(ROOT / 'src') + os.pathsep + env.get('PYTHONPATH', '')
            children = []
            try:
                for value in (6, 8):
                    ready = root / f'ready-{value}'
                    go = root / 'go'
                    p = subprocess.Popen(
                        [sys.executable, '-c', CHILD, str(path), str(ready), str(go), str(value)],
                        cwd=ROOT, env=env, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, text=True)
                    children.append((p, ready))
                deadline = time.monotonic() + 10
                while not all(ready.exists() for _, ready in children):
                    self.assertTrue(all(p.poll() is None for p, _ in children),
                                    'child exited before barrier')
                    if time.monotonic() > deadline:
                        self.fail('children did not reach barrier')
                    time.sleep(.002)
                (root / 'go').touch()
                for p, _ in children:
                    out, err = p.communicate(timeout=10)
                    self.assertEqual(p.returncode, 0, err)
                    self.assertIn('paths', json.loads(out))
                state = read_state(path)
                self.assertEqual(state.promised, (1, 11))
                self.assertEqual(state.applied, 0)
                self.assertEqual(state.draining, (((1, 9), 5),))
                self.assertIn(dict(state.paths)[(1, 9)], (6, 8))
            finally:
                for p, _ in children:
                    if p.poll() is None:
                        p.kill()
                    p.communicate()


if __name__ == '__main__':
    unittest.main()
