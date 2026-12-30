import itertools
import unittest
from dataclasses import replace

from prp_round import Checkpoint, Round, Report, propose, matches
from tests.test_prp_selection import LARGE, SMALL, C, B, view

LINKS = tuple(replace(e, capacity=90, background=24) if 4 in (e.source, e.target)
              else e for e in view(8))
CTX = Round(17, 3, 8, (1, 2, 3, 4, 5), tuple((e.source, e.target) for e in LINKS),
            ((10, 1), (20, 1)))
REPORTS = tuple((m, Report(17, 3, 8, 1, tuple(e for e in LINKS if e.source == m),
                           tuple(replace(d, winner=C, hits=2) for d in (LARGE, SMALL))
                           if m == 1 else ())) for m in CTX.members)


PREVIOUS = Checkpoint(17, 3, 7, REPORTS[0][1].demands)


def snapshot(reports=REPORTS, ctx=CTX, previous=PREVIOUS):
    return propose(ctx, previous, reports, settled=True)


def change(**kw):
    return ((1, replace(REPORTS[0][1], **kw)), *REPORTS[1:])


class Manifest(unittest.TestCase):
    def test_vector_and_all_arrival_orders(self):
        proposal = snapshot()
        self.assertEqual([d.active for d in proposal.decisions], [C, B])
        self.assertEqual(proposal.record, VECTOR)
        rep = REPORTS[0][1]
        batch = change(links=rep.links[::-1], demands=tuple(
            replace(d, paths=d.paths[::-1]) for d in rep.demands[::-1]))
        for order in itertools.permutations(batch):
            self.assertEqual(snapshot(order), proposal)

    def test_bad_batches(self):
        rep = REPORTS[0][1]
        for batch in [REPORTS[:-1], REPORTS + REPORTS[:1], change(domain=18),
                      change(generation=2), change(number=7), change(version=True),
                      change(links=rep.links[:-1]), change(demands=rep.demands[:1]),
                      change(links=rep.links + (LINKS[1],)), change(demands=rep.demands*2)]:
            with self.assertRaises(ValueError):
                snapshot(batch)
        for ctx in [replace(CTX, owners=((10, 2), (20, 1))),
                    replace(CTX, members=(1, 2, 3, 4, 5, 5)), replace(CTX, edges=())]:
            with self.assertRaises(ValueError):
                snapshot(ctx=ctx)

    def test_same_plan_different_input(self):
        local = snapshot()
        rep = REPORTS[0][1]
        for other in (snapshot(change(version=2)), snapshot(change(links=(
                replace(rep.links[0], delay_us=11), *rep.links[1:])))):
            self.assertEqual(local.decisions, other.decisions)
            self.assertFalse(matches(local, [(i, other.record if i == 3 else local.record)
                                             for i in CTX.members]))

    def test_comparison(self):
        p = snapshot()
        obs = [(i, p.record) for i in CTX.members]
        self.assertTrue(matches(p, reversed(obs)))
        for batch in (obs[:-1], obs + obs[:1], obs + [(9, p.record)],
                      obs[:-1] + [(5, p.record + b' ')], [(True, p.record)] + obs[1:]):
            self.assertFalse(matches(p, batch))


VECTOR = (
    b'[1,17,3,8,[[1,1],[2,1],[3,1],[4,1],[5,1]],[[1,2,100,50,1500,10,1,8],[1,3,100'
    b',50,1500,10,1,8],[1,4,90,24,1500,10,1,8],[2,5,100,50,1500,10,1,8],[3,5,100,5'
    b'0,1500,10,1,8],[4,5,90,24,1500,10,1,8]],[[10,7,30,1450,50,[[1,3,5],[1,4,5]],'
    b'[1,3,5],0,[1,4,5],2],[20,0,40,1500,0,[[1,2,5],[1,4,5]],[1,2,5],0,[1,4,5],2]]'
    b',[[20,[1,4,5],8,[],0],[10,[1,3,5],0,[],0]]]'
)


class DraftConsistency(unittest.TestCase):
    def test_draft_matches_model(self):
        import xml.etree.ElementTree as ET
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / 'draft'
        xml = ET.parse(root / 'draft-kapiyoldas-prp-00.xml')
        sample = xml.find(".//artwork[@name='profile-1-vector']").text
        self.assertEqual(sample.replace('\n', '').encode('ascii'), snapshot().record)
        rendered = (root / 'draft-kapiyoldas-prp-00.txt').read_text()
        for line in sample.strip().splitlines():
            self.assertIn(line, rendered)

    def test_two_real_ingress_owners(self):
        # Ingress 6 reaches the same bottleneck via its own edge to node 4.
        nodes = (*CTX.members, 6)
        y = replace(SMALL, active=(6, 3, 5), paths=((6, 3, 5), (6, 4, 5)),
                    winner=(6, 4, 5), hits=2)
        links = tuple(replace(e, source=6) for e in LINKS if e.source == 1 and e.target in (3, 4))
        ctx = replace(CTX, members=nodes, owners=((10, 6), (20, 1)),
                      edges=CTX.edges + ((6, 3), (6, 4)))
        reports = change(demands=REPORTS[0][1].demands[:1]) + ((6, Report(17, 3, 8, 1, links, (y,))),)
        previous = replace(PREVIOUS, decisions=(REPORTS[0][1].demands[0], y))
        p = snapshot(reports, ctx, previous)
        self.assertEqual([d.active for d in p.decisions], [C, (6, 3, 5)])
        self.assertTrue(matches(p, [(m, snapshot(reports[m:]+reports[:m], ctx, previous).record)
                                    for m in nodes]))


class History(unittest.TestCase):
    def test_changed_authorization_cannot_reuse_wins(self):
        x, y = PREVIOUS.decisions
        for altered in (replace(x, paths=(*x.paths, B)), replace(x, rate=39),
                        replace(x, packet=1499), replace(x, scope=9)):
            for win, hits in ((C, 2), ((), 0)):
                result = snapshot(change(demands=(replace(altered, winner=win, hits=hits), y)))
                self.assertEqual(result.decisions[0].active, x.active)
                self.assertEqual(result.decisions[0].hits, 1)

    def test_false_history_and_wrong_checkpoint(self):
        x, y = PREVIOUS.decisions
        for bad in (replace(x, hits=1), replace(x, active=C), replace(x, installed=1)):
            with self.assertRaises(ValueError):
                snapshot(change(demands=(bad, y)))
        for bad in (None, 7, replace(PREVIOUS, number=6), replace(PREVIOUS, generation=4),
                    replace(PREVIOUS, decisions=(x,)), replace(PREVIOUS, domain=1)):
            with self.assertRaises(ValueError):
                snapshot(previous=bad)
