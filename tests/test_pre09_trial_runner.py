import unittest
from unittest.mock import patch
from io import StringIO
from contextlib import redirect_stdout
from research import pre09_trial_runner

class TrialRunnerTests(unittest.TestCase):
    def test_dry_run_does_not_invoke_system_commands(self):
        with patch("sys.argv",["trial","--output","/tmp/prp09-unused.json"]), patch.object(pre09_trial_runner,"run") as command:
            with redirect_stdout(StringIO()) as out:
                pre09_trial_runner.main()
            command.assert_not_called()
            self.assertIn("DRY RUN",out.getvalue())
    def test_explicit_execute_refuses_non_linux(self):
        with patch("sys.argv",["trial","--output","/tmp/prp09-unused.json","--execute"]), patch.object(pre09_trial_runner.platform,"system",return_value="Darwin"):
            with self.assertRaises(SystemExit):
                pre09_trial_runner.main()
