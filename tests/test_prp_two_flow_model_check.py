"""Bounded two-flow adversarial state-space exploration for PRP.

Explores interleavings of two flows sharing backup capacity. No real
network or wall-clock timing is involved. Rejected operations must be
side-effect free and all reachable states must respect capacity safety.
"""
import itertools
import unittest

from src.prp_multimetric import Link
from src.prp_safe_transition import Evidence, SafeCoordinator
from src.prp_transition import Flow

PRIMARY = ("a", "b", "d")
BACKUP = ("a", "c", "d")
ACTIONS = ("prepare", "activate", "new", "old", "finish", "cancel",
           "restart", "reconcile")


def new_model():
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {(a, b): Link(a, b, 80 if "c" in (a, b) else 100,
                          0, 10, 0, 1500) for a, b in pairs}
    model = SafeCoordinator(links)
    model.register(Flow("f1", 60, PRIMARY))
    model.register(Flow("f2", 40, PRIMARY))
    return model


def apply(model, flow, action):
    if action == "restart":
        model.restart(model.epoch + 1)
        return
    if action == "prepare":
        model.prepare(flow, BACKUP)
        return
    if action == "reconcile":
        model.reconcile(flow)
        return
    transition = model.transitions.get(flow)
    if transition is None:
        raise ValueError("transition missing")
    grant = transition.grant
    if action == "activate":
        model.activate(grant)
    elif action == "new":
        model.attest(Evidence(flow, grant.generation, model.epoch,
                              "new_forwarding"))
    elif action == "old":
        model.attest(Evidence(flow, grant.generation, model.epoch,
                              "old_quiescent"))
    elif action == "finish":
        model.finish(grant)
    elif action == "cancel":
        model.cancel(grant)
    else:
        raise ValueError("unknown action")


def fingerprint(model):
    return (model.epoch,
            tuple(sorted((k, v.active) for k, v in model.flows.items())),
            tuple(sorted((k, t.grant.generation, t.epoch, t.phase,
                          t.old_path, t.target)
                         for k, t in model.transitions.items())),
            tuple(sorted((k, tuple(sorted(v)))
                         for k, v in model.evidence.items())),
            tuple(sorted(model.generation.items())),
            tuple(sorted(model.reservations().items())))


def verify_state(model):
    model.assert_capacity()
    used = model.reservations()
    assert used[("a", "b")] <= 100
    assert used[("b", "d")] <= 100
    assert used[("a", "c")] <= 80
    assert used[("c", "d")] <= 80
    for name, transition in model.transitions.items():
        flow = model.flows[name]
        assert flow.active == transition.old_path
        assert transition.grant.flow == name
        assert transition.grant.target == transition.target
        assert transition.grant.generation == model.generation[name]
        assert transition.epoch <= model.epoch
        if transition.phase == "verified":
            assert model.evidence[name] == {
                "new_forwarding", "old_quiescent"}
        if transition.phase in {"activated", "verified"}:
            for edge in (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d")):
                if edge in {("a", "b"), ("b", "d")}:
                    assert used[edge] >= flow.demand_kbps
                if edge in {("a", "c"), ("c", "d")}:
                    assert used[edge] >= flow.demand_kbps


class TestTwoFlowModelChecking(unittest.TestCase):
    def test_all_two_flow_interleavings_length_four(self):
        alphabet = tuple(itertools.product(("f1", "f2"), ACTIONS))
        checked = 0
        for sequence in itertools.product(alphabet, repeat=4):
            model = new_model()
            verify_state(model)
            for flow, action in sequence:
                before = fingerprint(model)
                try:
                    apply(model, flow, action)
                except ValueError:
                    self.assertEqual(
                        fingerprint(model), before,
                        "rejected operation mutated state: %r" % (sequence,))
                verify_state(model)
            checked += 1
        self.assertEqual(checked, 65536)

    def test_simultaneous_backup_reservations_are_serialized(self):
        model = new_model()
        first = model.prepare("f1", BACKUP)
        with self.assertRaises(ValueError):
            model.prepare("f2", BACKUP)
        model.activate(first.grant)
        model.attest(Evidence("f1", 1, 1, "new_forwarding"))
        with self.assertRaises(ValueError):
            model.prepare("f2", BACKUP)
        model.attest(Evidence("f1", 1, 1, "old_quiescent"))
        model.finish(first.grant)
        # f1 still occupies backup; f2 cannot overbook it.
        with self.assertRaises(ValueError):
            model.prepare("f2", BACKUP)
        verify_state(model)


if __name__ == "__main__":
    unittest.main()
