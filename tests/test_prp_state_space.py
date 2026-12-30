"""Deduplicated bounded state-space exploration for PRP safe recovery.

Uses breadth-first search with canonical state fingerprints. This extends
fixed-length event enumeration to longer sequences while avoiding repeated
states. Entirely deterministic; no real-network testing.
"""
from collections import deque
from copy import deepcopy
import itertools
import unittest

from tests.test_prp_two_flow_model_check import (
    ACTIONS, apply, fingerprint, new_model, verify_state,
)

ALPHABET = tuple(itertools.product(("f1", "f2"), ACTIONS))
MAX_DEPTH = 6
MAX_STATES = 12000


def explore():
    initial = new_model()
    start = fingerprint(initial)
    queue = deque([(initial, 0, ())])
    seen = {start}
    transitions = 0
    rejected = 0
    deepest = 0
    while queue:
        model, depth, trace = queue.popleft()
        deepest = max(deepest, depth)
        verify_state(model)
        if depth >= MAX_DEPTH:
            continue
        for flow, action in ALPHABET:
            candidate = deepcopy(model)
            before = fingerprint(candidate)
            try:
                apply(candidate, flow, action)
            except ValueError:
                rejected += 1
                if fingerprint(candidate) != before:
                    raise AssertionError(
                        "rejected operation mutated state: %r" %
                        (trace + ((flow, action),))
                    )
            transitions += 1
            try:
                verify_state(candidate)
            except AssertionError as exc:
                raise AssertionError(
                    "safety violation after trace %r" %
                    (trace + ((flow, action),))
                ) from exc
            key = fingerprint(candidate)
            if key in seen:
                continue
            if len(seen) >= MAX_STATES:
                raise AssertionError(
                    "state exploration limit reached; increase MAX_STATES"
                )
            seen.add(key)
            queue.append((candidate, depth + 1,
                          trace + ((flow, action),)))
    return len(seen), transitions, rejected, deepest


class TestPRPDeduplicatedStateSpace(unittest.TestCase):
    def test_bfs_two_flow_recovery_and_restart(self):
        states, transitions, rejected, depth = explore()
        self.assertGreater(states, 10)
        self.assertGreater(transitions, states)
        self.assertGreater(rejected, 0)
        self.assertEqual(depth, MAX_DEPTH)


if __name__ == "__main__":
    unittest.main()
