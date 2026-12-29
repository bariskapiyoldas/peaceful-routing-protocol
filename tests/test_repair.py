import unittest
from itertools import combinations
from protocol import stress
from router import R, ballot, decision, neighbors, solve
from repair import repair
from verify_repair import allowed, possible


def fixture(*absent):
    l,d,p = stress(0)
    return {i: dict(links={str(b):list(v) for (a,b),v in l.items() if a==i},
                    flows={str(b):[v,p[a,b]] for (a,b),v in d.items() if a==i},
                    up=[j for j in neighbors(i) if j not in absent])
            for i in R if i not in absent}


class TestRepair(unittest.TestCase):
    def test_precomputed(self):
        expected = solve(fixture())['backups']['6']
        new = solve(fixture(6))
        self.assertEqual(expected['paths'],new['paths'])
        self.assertNotIn(6,new['paths'].values())
        self.assertEqual(new['peak'],95)

    def test_incomplete_witness(self):
        db = fixture(6)
        db[8]['up'].append(6)
        self.assertIsNone(solve(db))

    def test_edge_missing(self):
        for i in (1,2,3,4,8,9,10):
            self.assertIsNone(solve(fixture(i)))

    def test_two_down(self):
        for pair in combinations(R,2):
            self.assertIsNone(solve(fixture(*pair)))

    def test_no_capacity(self):
        for m in (5,7):
            self.assertTrue(solve(fixture(m))['moves'])
            self.assertFalse(possible(*stress(0),m))

    def test_generation(self):
        proposal = solve(fixture(6))
        versions = {i: 100 for i in R if i != 6}
        received = {i:ballot(proposal,versions) for i in R}
        self.assertEqual(decision(proposal,versions,received)[0],'REPAIR_MATCH')
        versions[1] += 1
        self.assertEqual(decision(proposal,versions,received),('WAIT',[]))
        received = {i:ballot(proposal,versions) for i in R if i != 8}
        self.assertEqual(decision(proposal,versions,received)[0],'WAIT')

    def test_order(self):
        db = fixture(6)
        self.assertEqual(solve(db),solve(dict(reversed(list(db.items())))))

    def test_reference(self):
        for seed in range(50):
            case = stress(seed)
            if case is None:
                continue
            for m in (5,6,7):
                q = repair(*case,m)
                self.assertEqual(q is not None,possible(*case,m))
                if q is not None:
                    self.assertTrue(allowed(*case,q,m))
