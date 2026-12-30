"""Deterministic model tests for the draft's E01–E09 examples.

Evidence is an assumed input, not a measured or authenticated device signal.
"""
import unittest
from capacity_admission import ResidualEvidence, may_admit


BASE = dict(resource="R1-R5", direction="R1->R5",
            interval="t0-t1", epoch=(2, 11), operation_id="move-7",
            background=57, new_demand=20, capacity=100, serialized=True)


def evidence(bound=23, **changes):
    values = dict(resource=BASE["resource"], direction=BASE["direction"],
                  interval=BASE["interval"], epoch=BASE["epoch"],
                  operation_id=BASE["operation_id"], upper_bound=bound,
                  complete_contributors=True, authorized=True,
                  old_actions_fenced=True, residence_bounded=True)
    values.update(changes)
    return ResidualEvidence(**values)


class TestCapacityEvidenceMatrix(unittest.TestCase):
    def test_e01_selected_path_alone_is_insufficient(self):
        self.assertFalse(may_admit(**BASE, selected_path_reported=True))
        self.assertFalse(may_admit(**BASE, evidence=evidence(38),
                                   selected_path_reported=True))

    def test_e02_bound_above_headroom(self):
        self.assertFalse(may_admit(**BASE, evidence=evidence(24)))

    def test_e03_exact_boundary(self):
        self.assertTrue(may_admit(**BASE, evidence=evidence(23)))

    def test_e04_nonzero_residual_can_be_admitted(self):
        self.assertTrue(may_admit(**BASE, evidence=evidence(20)))

    def test_e05_replayed_evidence_for_reused_path(self):
        for field, value in (("epoch", (1, 11)),
                             ("operation_id", "previous-move"),
                             ("interval", "previous-interval"),
                             ("resource", "other-link"),
                             ("direction", "reverse")):
            with self.subTest(field=field):
                self.assertFalse(may_admit(**BASE, evidence=evidence(**{field: value})))

    def test_e06_incomplete_contributors(self):
        self.assertFalse(may_admit(**BASE, evidence=evidence(complete_contributors=False)))

    def test_e07_pending_old_action(self):
        self.assertFalse(may_admit(**BASE, evidence=evidence(old_actions_fenced=False)))

    def test_e08_zero_counter_does_not_prove_drain(self):
        self.assertFalse(may_admit(**BASE, zero_counter_delta=True))
        self.assertFalse(may_admit(**BASE, evidence=evidence(residence_bounded=False),
                                   zero_counter_delta=True))

    def test_e09_no_serialized_reservation(self):
        self.assertFalse(may_admit(**{**BASE, "serialized": False}, evidence=evidence()))

    def test_evidence_authorization_and_invalid_bounds(self):
        self.assertFalse(may_admit(**BASE, evidence=evidence(authorized=False)))
        for bound in (-1, float("nan"), float("inf"), "23", True):
            with self.subTest(bound=bound):
                self.assertFalse(may_admit(**BASE, evidence=evidence(bound)))
        self.assertFalse(may_admit(**{**BASE, "capacity": float("nan")},
                                   evidence=evidence()))


if __name__ == "__main__":
    unittest.main()
