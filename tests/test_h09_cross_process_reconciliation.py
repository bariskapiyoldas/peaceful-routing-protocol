"""H09 precursor: reconcile coordinator intent with independently persisted ingress state.

No physical hardware, independent drain measurement, or network partition.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import commit as c
from journal import Journal
from protocol import stress
from transport import read_state, store

ROOT = Path(__file__).resolve().parents[1]


class TestH09CrossProcessReconciliation(unittest.TestCase):
    def test_coordinator_restart_preserves_unresolved_old_path_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            journal_path = Path(directory) / "coordinator.json"
            ingress_path = Path(directory) / "ingress-1.json"
            store(ingress_path, c.ingress(1, stress(0)[2]))
            child = """
import os, sys
from pathlib import Path
import commit as c
from journal import Journal
from transport import read_state, store
j=Journal(sys.argv[1]); p=Path(sys.argv[2])
j.intent('op-42', (1,11), (1,9), 5, 6)
s=read_state(p)
s,_=c.on_prepare(s,(1,11))
s,_=c.on_commit(s,(1,11),0,(1,9),5,6)
store(p,s)
os._exit(42)
"""
            env = dict(os.environ)
            env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
            result = subprocess.run(
                [sys.executable, "-c", child, str(journal_path), str(ingress_path)],
                cwd=ROOT, env=env, timeout=10, capture_output=True, text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 42, result.stderr)
            restarted = Journal(journal_path)
            pending = restarted.pending_reconciliation()
            self.assertIn("op-42", pending)
            self.assertEqual(pending["op-42"]["status"], "PENDING")
            ingress = read_state(ingress_path)
            self.assertEqual(dict(ingress.paths)[(1,9)], 6)
            self.assertEqual(ingress.draining, (((1,9),5),))
            # A new-path observation alone is not independent hardware verification.
            self.assertFalse(restarted.installed("op-42", independently_verified=False))
            self.assertIn("op-42", restarted.pending_reconciliation())
            # Replaying the same commit must not erase the old-path claim.
            repeated, reply = c.on_commit(ingress, (1,11), 0, (1,9), 5, 6)
            self.assertEqual(repeated, ingress)
            self.assertEqual(read_state(ingress_path).draining, (((1,9),5),))


if __name__ == "__main__":
    unittest.main()
