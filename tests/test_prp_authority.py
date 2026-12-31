"""Small exhaustive cut points and controls for bounded recovery."""
import json
import unittest

from src.prp_authority import Session, recover_exact, LocalRepair, preauthorize
from src.prp_safe_transition import Evidence, SafeCoordinator
from src.prp_transition import Flow
from src.prp_wal import recover
from tests.test_prp_checkpoint import links, PRIMARY, BACKUP


def start():
    c = SafeCoordinator(links())
    c.register(Flow("f", 60, PRIMARY))
    return Session.bootstrap("blue", c)


def history():
    s = start()
    snapshots = [s.export()]
    grant = s._apply("prepare", "f", BACKUP).grant
    snapshots.append(s.export())
    for op, argument in (("activate", grant), ("attest", Evidence("f", 1, 1, "new_forwarding")),
                         ("attest", Evidence("f", 1, 1, "old_quiescent")), ("finish", grant)):
        s._apply(op, argument, retirement=LocalRepair("blue", 1, "f").retire(1, 1) if op == "finish" else None)
        snapshots.append(s.export())
    return s, snapshots


class Authority(unittest.TestCase):
    def test_loss_of_complete_pairs_negative_control(self):
        s = start()
        old = s.export()
        s._apply("prepare", "f", BACKUP)
        # A local repair could already be using this grant.
        stale = recover(old, links(), 2)
        stale.register(Flow("g", 50, BACKUP))
        self.assertEqual(60 + stale.reservations()["c", "d"], 110)
        with self.assertRaises(ValueError):
            recover_exact(s.witness, "blue", old, links(), 2)
        fresh = recover_exact(s.witness, "blue", s.export(), links(), 2)
        self.assertEqual(fresh.reservations()["c", "d"], 60)
        with self.assertRaises(ValueError):
            fresh._apply("register", Flow("g", 50, BACKUP))
        self.assertTrue(fresh.blocked)

    def test_every_cut_at_each_published_tip(self):
        for count in range(6):
            s = start()
            g = None
            for op in ("prepare", "activate", "new_forwarding", "old_quiescent", "finish")[:count]:
                if op == "prepare":
                    g = s._apply(op, "f", BACKUP).grant
                elif op in ("activate", "finish"):
                    s._apply(op, g, retirement=LocalRepair("blue", 1, "f").retire(1, 1) if op == "finish" else None)
                else:
                    s._apply("attest", Evidence("f", 1, 1, op))
            data = s.export()
            before = s.reservations()
            for n in range(2*count):
                obj = json.loads(data)
                obj["records"] = obj["records"][:n]
                cut = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
                with self.assertRaises(ValueError):
                    recover_exact(s.witness, "blue", cut, links(), 2)
            restarted = recover_exact(s.witness, "blue", data, links(), 2)
            self.assertEqual(restarted.reservations(), before)
            if 0 < count < 5:
                t = restarted.pending("f")
                self.assertEqual((t.phase, t.epoch, t.grant.generation), ("activated", 2, 2))

    def test_wrong_domain_missing_authority_and_replay(self):
        s, images = history()
        for w, domain, data, epoch in ((None, "blue", images[-1], 2),
                                       (s.witness, "red", images[-1], 2),
                                       (s.witness, "blue", images[-1], 1),
                                       (s.witness, "blue", images[-1]+b" ", 2)):
            with self.assertRaises(ValueError):
                recover_exact(w, domain, data, links(), epoch)
        new = recover_exact(s.witness, "blue", images[-1], links(), 2)
        with self.assertRaises(ValueError):
            recover_exact(s.witness, "blue", images[-1], links(), 3)
        with self.assertRaises(ValueError):
            s._apply("prepare", "f", PRIMARY)
        self.assertEqual(new.reservations()["a", "b"], 0)

    def test_fresh_evidence_and_second_crash(self):
        s = start()
        t = s._apply("prepare", "f", BACKUP)
        s._apply("activate", t.grant)
        for kind in ("new_forwarding", "old_quiescent"):
            s._apply("attest", Evidence("f", 1, 1, kind))
        for epoch in (2, 3):
            s = recover_exact(s.witness, "blue", s.export(), links(), epoch)
            self.assertEqual(s.pending("f").phase, "activated")
            self.assertEqual(s.reservations()["a", "b"], 60)
            s._apply("attest", Evidence("f", epoch, epoch, "new_forwarding"))
        s._apply("attest", Evidence("f", 3, 3, "old_quiescent"))
        with self.assertRaises(ValueError):
            s._apply("finish", s.pending("f").grant)
        slot = LocalRepair("blue", 1, "f")
        slot.fence(3)
        s._apply("finish", s.pending("f").grant, retirement=slot.retire(3, 3))
        self.assertEqual(s.reservations()["a", "b"], 0)

    def test_same_length_alternative_history(self):
        a, b = start(), start()
        a._apply("prepare", "f", BACKUP)
        b._apply("register", Flow("g", 50, BACKUP))
        self.assertEqual(a.witness.current.pairs, b.witness.current.pairs)
        with self.assertRaises(ValueError):
            recover_exact(a.witness, "blue", b.export(), links(), 2)


class LocalProtection(unittest.TestCase):
    def test_interleavings(self):
        from itertools import permutations
        schedules = accepted = 0
        for order in permutations(("crash", "restart", "fence", "trigger", "repeat")):
            if not (order.index("crash") < order.index("restart") < order.index("fence")
                    and order.index("trigger") < order.index("repeat")):
                continue
            s = start()
            p = preauthorize(s, "f", BACKUP)
            slot = LocalRepair("blue", 1, "f")
            slot.install(p)
            schedules += 1
            fired = fenced = False
            for event in order:
                if event == "crash":
                    witness, data = s.witness, s.export()
                    s = None
                elif event == "restart":
                    s = recover_exact(witness, "blue", data, links(), 2)
                elif event == "fence":
                    slot.fence(2)
                    fenced = True
                elif fired or fenced:
                    with self.assertRaises(ValueError):
                        slot.trigger(("a", "b"))
                else:
                    self.assertEqual(slot.trigger(("a", "b")), BACKUP)
                    fired = True
                    accepted += 1
                if s is not None:
                    self.assertEqual(set(s.reservations().values()), {60})
            with self.assertRaises(ValueError):
                slot.install(p)
        self.assertEqual((schedules, accepted), (10, 9))

    def test_no_permit_on_witness_failure(self):
        from unittest.mock import patch
        s = start()
        publish = s.witness._advance

        def fault(prev, new):
            if new.pairs == 2:
                raise OSError("lost witness")
            publish(prev, new)

        with patch.object(s.witness, "_advance", fault):
            with self.assertRaises(OSError):
                preauthorize(s, "f", BACKUP)
        self.assertTrue(s.blocked)
        self.assertEqual(s.witness.current.pairs, 1)
        with self.assertRaises(ValueError):
            recover_exact(s.witness, "blue", s.export(), links(), 2)

    def test_trigger_is_local_and_one_shot(self):
        s = start()
        permit = preauthorize(s, "f", BACKUP)
        local = LocalRepair("blue", 1, "f")
        local.install(permit)
        del s
        with self.assertRaises(ValueError):
            local.trigger(("a", "c"))
        self.assertEqual(local.trigger(("a", "b")), BACKUP)
        with self.assertRaises(ValueError):
            local.install(permit)

    def test_retire_blocks_late_arm_and_cannot_replace_observations(self):
        s = start()
        p = preauthorize(s, "f", BACKUP)
        local = LocalRepair("blue", 1, "f")
        receipt = local.retire(1, 1)
        with self.assertRaises(ValueError):
            local.install(p)
        with self.assertRaises(ValueError):
            s._apply("finish", s.pending("f").grant, retirement=receipt)

    def test_retirement_and_observations_release_only_once(self):
        s = start()
        p = preauthorize(s, "f", BACKUP)
        local = LocalRepair("blue", 1, "f")
        local.install(p)
        g = s.pending("f").grant
        for kind in ("new_forwarding", "old_quiescent"):
            s._apply("attest", Evidence("f", 1, 1, kind))
        with self.assertRaises(ValueError):
            s._apply("finish", g, retirement=LocalRepair("red", 1, "f").retire(1, 1))
        receipt = local.retire(1, 1)
        s._apply("finish", g, retirement=receipt)
        with self.assertRaises(ValueError):
            local.trigger(("a", "b"))
        s._apply("register", Flow("g", 80, PRIMARY))
        self.assertEqual(s.reservations()["b", "d"], 80)
        with self.assertRaises(ValueError):
            s._apply("finish", g, retirement=receipt)
