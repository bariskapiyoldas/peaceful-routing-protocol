"""Retiring an unused backup while an old arm message may still arrive."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from benchmarks.prp_partition import batch, explore, POLICY
from benchmarks.prp_recovery_grid import BACKUP, EDGE, initial
from src.prp_authority import LocalRepair, preauthorize, recover_exact
from src.prp_release import keep_primary, release


class Partition(TestCase):
    def setUp(self):
        self.links, self.s = initial(60, 50, 0)
        self.p = preauthorize(self.s, "x", BACKUP)
        self.slot = LocalRepair("blue", 1, "x")
        self.receipt = ("ingress-x", self.slot.retire(1, 1))
        self.g = self.s.pending("x").grant
        self.obs = batch(self.s, False)

    def keep(self, receipt, obs):
        keep_primary(self.s, POLICY, self.g, receipt, obs, barrier=1)

    def test_timeout_only_negative_control(self):
        # Counterfactual: a second ledger simply forgot an unreachable ingress.
        _, unsafe = initial(60, 50, 0)
        later = preauthorize(unsafe, "y", BACKUP)
        # Separate pre-retirement history. No receipt is available here.
        _, isolated = initial(60, 50, 0)
        delayed = preauthorize(isolated, "x", BACKUP)
        remote = LocalRepair("blue", 1, "x")
        remote.install(delayed)
        self.assertEqual(remote.trigger(EDGE), later.backup)
        self.assertEqual(60 + unsafe.reservations()["e", "d"], 110)
        with self.assertRaises(ValueError):
            keep_primary(isolated, POLICY, isolated.pending("x").grant,
                         ("ingress-x", None), batch(isolated, False), barrier=1)
        self.assertEqual(isolated.reservations()["e", "d"], 60)

    def test_distinct_outcomes_cannot_share_observations(self):
        wrong = batch(self.s, True)
        original = self.s.witness.current
        for invalid in (wrong, self.obs[:1], self.obs*2, self.obs[:1]+wrong[1:],
                        [("delivery", self.obs[0][1]), ("delivery", self.obs[1][1])]):
            with self.assertRaises(ValueError):
                self.keep(self.receipt, invalid)
        with self.assertRaises(ValueError):
            release(self.s, POLICY, self.g, self.receipt, self.obs, barrier=1)
        with self.assertRaises(ValueError):
            self.keep(("ingress-x", replace(self.receipt[1], generation=3)), self.obs)
        self.assertEqual(self.s.witness.current, original)
        self.assertEqual(self.s.reservations()["e", "d"], 60)

    def test_crash_before_publication(self):
        before = self.s.export()
        with patch.object(self.s.witness, "_advance", side_effect=OSError("partition")):
            with self.assertRaises(OSError):
                self.keep(self.receipt, self.obs)
        self.assertTrue(self.s.blocked)
        with self.assertRaises(ValueError):
            recover_exact(self.s.witness, "blue", self.s.export(), self.links, 2)
        new = recover_exact(self.s.witness, "blue", before, self.links, 2)
        self.assertEqual(new.reservations()["e", "d"], 60)

    def test_crash_after_publication(self):
        previous = self.s.export()
        self.keep(self.receipt, reversed(self.obs))
        with self.assertRaises(ValueError):
            recover_exact(self.s.witness, "blue", previous, self.links, 2)
        new = recover_exact(self.s.witness, "blue", self.s.export(), self.links, 2)
        self.assertEqual(new.reservations()["a", "b"], 60)
        self.assertEqual(new.reservations()["e", "d"], 0)
        preauthorize(new, "y", BACKUP)
        self.assertEqual(new.reservations()["e", "d"], 50)
        with self.assertRaises(ValueError):
            self.slot.restart().install(self.p)

    def test_duplicate_completion_rejected(self):
        self.keep(self.receipt, self.obs)
        with self.assertRaises(ValueError):
            self.keep(self.receipt, self.obs)
        with self.assertRaises(ValueError):
            self.s.apply("_keep_primary", self.g)
        self.assertEqual(self.s.reservations()["a", "b"], 60)

    def test_schedules(self):
        self.assertEqual(explore(), dict(orders=840, admitted=204, refused=636,
                                         switched=35, kept_primary=805, stale_delivery=630))
