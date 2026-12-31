"""Tests for release authority, exact scope, interruption and freshness."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
from src.prp_authority import LocalRepair, preauthorize, recover_exact
from src.prp_release import Policy, Observation, release
from tests.test_prp_authority import start
from tests.test_prp_checkpoint import links, PRIMARY, BACKUP


class Release(TestCase):
    def setUp(self):
        self.s = start()
        p = preauthorize(self.s, "f", BACKUP)
        slot = LocalRepair("blue", 1, "f")
        slot.install(p)
        slot.trigger(("a", "b"))
        self.receipt = ("ingress", slot.retire(1, 1))
        self.policy = Policy("ingress", "monitor", "drain")
        self.g = self.s.pending("f").grant
        self.tip = self.s.witness.current
        self.batch = [(who, Observation(self.tip, "f", 1, PRIMARY, BACKUP, kind, 9))
                      for who, kind in (("monitor", "new_forwarding"), ("drain", "old_quiescent"))]

    def submit(self, obs):
        release(self.s, self.policy, self.g, self.receipt, obs, barrier=9)

    def unchanged(self):
        self.assertEqual(self.s.witness.current, self.tip)
        self.assertEqual(self.s.reservations()["a", "b"], 60)

    def test_reject_aliases_and_duplicates(self):
        with self.assertRaises(ValueError):
            Policy("a", "x", "x")
        for obs in ([], self.batch[:1], self.batch*2,
                    [self.batch[0], ("monitor", self.batch[1][1])],
                    [("ingress", self.batch[0][1]), self.batch[1]]):
            with self.assertRaises(ValueError):
                self.submit(obs)
            self.unchanged()
        self.receipt = ("drain", self.receipt[1])
        with self.assertRaises(ValueError):
            self.submit(self.batch)
        self.unchanged()

    def test_scope_mutations(self):
        for i in range(2):
            for mutation in (dict(scope=replace(self.tip, epoch=2)),
                             dict(scope=replace(self.tip, domain="other")),
                             dict(scope=replace(self.tip, digest="different")),
                             dict(flow="g"), dict(generation=True), dict(generation=2), dict(barrier=8),
                             dict(target=PRIMARY), dict(old_path=BACKUP),
                             dict(kind=self.batch[1-i][1].kind)):
                batch = self.batch.copy()
                name, o = batch[i]
                batch[i] = name, replace(o, **mutation)
                with self.assertRaises(ValueError):
                    self.submit(batch)
                self.unchanged()

    def test_release_requires_checked_batch(self):
        for operation in ("finish", "attest"):
            with self.assertRaises(ValueError):
                self.s.apply(operation, self.g)
        self.unchanged()
        self.submit(reversed(self.batch))
        self.assertEqual(self.s.reservations()["a", "b"], 0)
        self.assertEqual(self.s.reservations()["c", "d"], 60)

    def test_later_cut_rejects_matching_but_expired_batch(self):
        with self.assertRaises(ValueError):
            release(self.s, self.policy, self.g, self.receipt, self.batch, barrier=10)
        self.unchanged()
        release(self.s, self.policy, self.g, self.receipt,
                [(sender, replace(o, barrier=10)) for sender, o in self.batch], barrier=10)
        self.assertEqual(self.s.reservations()["a", "b"], 0)

    def test_crash_between_observations(self):
        apply = self.s._apply
        def interrupt(op, event, **kw):
            if event.kind == "old_quiescent":
                raise OSError("simulated crash")
            apply(op, event, **kw)
        with patch.object(self.s, "_apply", interrupt):
            with self.assertRaises(OSError):
                self.submit(self.batch)
        self.s = recover_exact(self.s.witness, "blue", self.s.export(), links(), 2)
        self.g = self.s.pending("f").grant
        self.receipt = ("ingress", LocalRepair("blue", 2, "f").retire(2, 2))
        with self.assertRaises(ValueError):
            self.submit(self.batch)
        self.assertEqual(self.s.reservations()["a", "b"], 60)
