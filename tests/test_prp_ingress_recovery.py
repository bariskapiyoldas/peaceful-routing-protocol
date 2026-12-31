"""Reboot, retirement and recovery of a preauthorized protection slot."""
from dataclasses import replace
from unittest import TestCase

from benchmarks.prp_recovery_grid import (BACKUP, EDGE, PRIMARY, admission_grid,
                                          initial, restart_orders)
from src.prp_authority import (LocalRepair, PrimaryOnly, preauthorize, reauthorize,
                               recover_exact)


class IngressRecovery(TestCase):
    def setUp(self):
        self.links, self.s = initial(60, 40, 0)
        self.p = preauthorize(self.s, "x", BACKUP)
        self.slot = LocalRepair("blue", 1, "x")

    def test_negative_control_reset_to_zero_reopens_retired_permit(self):
        self.slot.retire(1, 1)
        # Wrong implementation: treating restart as a new bootstrap.
        unsafe = LocalRepair("blue", 1, "x")
        unsafe.install(self.p)
        self.assertEqual(unsafe.trigger(EDGE), BACKUP)
        recovered = self.slot.restart()
        with self.assertRaises(ValueError):
            recovered.install(self.p)

    def test_floor_loss_isolates_every_operation(self):
        self.slot.install(self.p)
        with self.assertRaises(ValueError):
            self.slot.restart(floor_available=False)
        for op, args in ((self.slot.fence, (2,)), (self.slot.install, (self.p,)),
                         (self.slot.trigger, (EDGE,)), (self.slot.retire, (1, 1)),
                         (self.slot.restart, ())):
            with self.assertRaises(ValueError):
                op(*args)
        self.assertEqual(self.s.reservations()["e", "d"], 60)

    def test_delayed_first_install_before_fence_is_still_covered(self):
        # A reboot alone cannot revoke a permit never delivered to this slot.
        local = self.slot.restart()
        local.install(self.p)
        self.assertEqual(local.trigger(EDGE), BACKUP)
        self.assertEqual(self.s.reservations()["a", "b"], 60)
        self.assertEqual(self.s.reservations()["e", "d"], 60)

    def test_rearm_barriers(self):
        self.slot.install(self.p)
        local = self.slot.restart()
        s = recover_exact(self.s.witness, "blue", self.s.export(), self.links, 2)
        obs = PrimaryOnly(s.witness.current, "x", 2, PRIMARY, BACKUP)
        with self.assertRaises(ValueError):
            reauthorize(s, local, obs)
        local.fence(2)
        for invalid in (None, replace(obs, generation=1), replace(obs, flow="y"),
                        replace(obs, primary=BACKUP), replace(obs, backup=PRIMARY),
                        replace(obs, scope=replace(obs.scope, epoch=1))):
            with self.assertRaises(ValueError):
                reauthorize(s, local, invalid)
        before = s.reservations()
        reauthorize(s, local, obs)
        self.assertEqual(local.trigger(EDGE), BACKUP)
        with self.assertRaises(ValueError):
            reauthorize(s, local.restart(), obs)
        self.assertEqual(s.reservations(), before)

    def test_bootstrap_is_not_reconciliation(self):
        from src.prp_authority import Session
        bootstrap = Session.bootstrap("blue", self.s._state)
        obs = PrimaryOnly(bootstrap.witness.current, "x", 1, PRIMARY, BACKUP)
        with self.assertRaises(ValueError):
            reauthorize(bootstrap, self.slot, obs)

    def test_rearm_after_later_mutation_rejected(self):
        local = self.slot.restart()
        local.fence(2)
        s = recover_exact(self.s.witness, "blue", self.s.export(), self.links, 2)
        s.apply("prepare", "y", BACKUP)
        with self.assertRaises(ValueError):
            reauthorize(s, local, PrimaryOnly(s.witness.current, "x", 2, PRIMARY, BACKUP))

    def test_permit_validation(self):
        for bad in (replace(self.p, generation=True), replace(self.p, epoch=True),
                    replace(self.p, backup=("a", "z", "e"))):
            with self.assertRaises(ValueError):
                self.slot.install(bad)

    def test_grid(self):
        self.assertEqual(admission_grid(), dict(cases=1000, accepted=950,
                                                refused=1050, recoveries=2000))

    def test_event_orders(self):
        self.assertEqual(restart_orders(), dict(orders=180, first_trigger_succeeded=108,
                                                triggers_rejected=252, replays_rejected=180))
