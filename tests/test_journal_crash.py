"""Fault-injection tests of journal write ordering; local filesystem only.

These tests do not simulate power loss or device hardware completion.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from journal import Journal

ROOT = Path(__file__).resolve().parents[1]


class TestJournalCrash(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'coordinator.json'
        Journal(self.path).intent('base', (1, 11), (1, 9), 5, 6)

    def inject(self, boundary):
        script = '''
import os, sys
from journal import Journal
from pathlib import Path
p = Path(sys.argv[1]); boundary = sys.argv[2]
if boundary == 'before_replace':
    def abort_replace(*args): os._exit(21)
    os.replace = abort_replace
elif boundary == 'after_replace':
    original = os.replace
    def abort_after(*args):
        original(*args)
        os._exit(22)
    os.replace = abort_after
Journal(p).intent('new', (2, 12), (1, 9), 6, 7)
'''
        env = dict(os.environ)
        env['PYTHONPATH'] = str(ROOT / 'src') + os.pathsep + env.get('PYTHONPATH', '')
        run = subprocess.run([sys.executable, '-c', script, str(self.path), boundary],
                             cwd=ROOT, env=env, timeout=10, check=False)
        self.assertEqual(run.returncode, 21 if boundary == 'before_replace' else 22)

    def test_h09_abort_before_atomic_replace_keeps_old_journal(self):
        self.inject('before_replace')
        records = Journal(self.path).read()
        self.assertEqual(set(records), {'base'})
        self.assertEqual(records['base']['status'], 'PENDING')

    def test_h09_abort_after_replace_exposes_pending_not_installed(self):
        self.inject('after_replace')
        records = Journal(self.path).read()
        self.assertEqual(set(records), {'base', 'new'})
        self.assertEqual(records['new']['status'], 'PENDING')
        self.assertEqual(set(Journal(self.path).pending_reconciliation()), {'base', 'new'})


if __name__ == '__main__':
    unittest.main()
