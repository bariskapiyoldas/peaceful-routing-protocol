"""H09 subprocess recovery precursor: intent survives abrupt coordinator exit.

This is not hardware verification, power-loss simulation, or full handover.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from journal import Journal

ROOT = Path(__file__).resolve().parents[1]


class TestH09CoordinatorRestart(unittest.TestCase):
    def test_abrupt_exit_after_durable_intent_requires_reconciliation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "coordinator.json"
            script = """
import os, sys
from journal import Journal
Journal(sys.argv[1]).intent('op-42', (2, 12), (1, 9), 5, 6)
os._exit(42)
"""
            env = dict(os.environ)
            env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
            result = subprocess.run(
                [sys.executable, "-c", script, str(path)],
                cwd=ROOT, env=env, capture_output=True, text=True,
                timeout=10, check=False,
            )
            self.assertEqual(result.returncode, 42)
            recovered = Journal(path)
            self.assertEqual(recovered.read()["op-42"]["status"], "PENDING")
            self.assertIn("op-42", recovered.pending_reconciliation())
            self.assertFalse(recovered.installed("op-42"))
            self.assertEqual(recovered.read()["op-42"]["status"], "PENDING")
            # Same command is idempotent across coordinator object restart.
            recovered.intent("op-42", (2, 12), (1, 9), 5, 6)
            self.assertEqual(len(recovered.read()), 1)
            # Reusing an operation ID with different payload must fail closed.
            with self.assertRaises(ValueError):
                recovered.intent("op-42", (2, 12), (1, 9), 5, 7)
            self.assertEqual(recovered.read()["op-42"]["status"], "PENDING")


if __name__ == "__main__":
    unittest.main()
