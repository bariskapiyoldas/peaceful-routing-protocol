"""Safety of the draft-06 state table, with negative controls."""
import unittest
from src.prp_statemachine import FLAWS, explore


class StateTable(unittest.TestCase):
    def test_specified_rules_are_safe_in_every_reachable_state(self):
        for generations in (1, 2, 3, 4):
            self.assertIsNone(explore(generations)[1])

    def test_each_removed_rule_produces_a_counterexample(self):
        for flaw in FLAWS[1:]:
            with self.subTest(flaw=flaw):
                self.assertIsNotNone(explore(3, flaw)[1])


if __name__ == "__main__":
    unittest.main()
