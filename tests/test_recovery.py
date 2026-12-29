import unittest
from protocol import stress
from recovery import search
from verify_recovery import replay, reference
from router import decision, solve, ballot
from tests.test_repair import fixture


class TestRecovery(unittest.TestCase):
    def test_move_then_restore(self):
        case = stress(0)
        self.assertTrue(search(*case,7,0)['pending'])
        plan = search(*case,7,1)
        self.assertEqual((plan['moves'],plan['restored'],plan['pending']),(1,56,[]))
        self.assertEqual(plan['steps'][0]['flow'],'1-9')
        self.assertLessEqual(replay(*case,7,plan),100)
        self.assertIsNone(replay(*case,7,plan,confirmed=False))

    def test_reversed_sequence_exceeds_capacity(self):
        case = stress(0)
        plan = search(*case,7)
        plan['steps'].reverse()
        with self.assertRaises(AssertionError):
            replay(*case,7,plan)

    def test_partial_vote(self):
        db = fixture(5)
        plan = solve(db)
        self.assertEqual(plan['pending'],['1-10'])
        versions = {i:1 for i in db}
        votes = {i:ballot(plan,versions) for i in db}
        self.assertEqual(decision(plan,versions,votes)[0],'PARTIAL_MATCH')
        del votes[1]
        self.assertEqual(decision(plan,versions,votes)[0],'WAIT')

    def test_five_moves(self):
        case = stress(66)
        p = search(*case,5)
        self.assertEqual((p['restored'],p['moves']),(145,5))
        self.assertTrue(search(*case,5,4)['pending'])
        self.assertLessEqual(replay(*case,5,p),100)

    def test_no_gain(self):
        r = search(*stress(8),5)
        self.assertEqual((r['restored'],r['steps']),(0,[]))

    def test_permutation(self):
        l,d,p = stress(66)
        self.assertEqual(search(l,d,p,5),search(l,d,dict(reversed(list(p.items()))),5))

    def test_budgets(self):
        for s in range(12):
            case = stress(s)
            if not case:
                continue
            for m in [5,6,7]:
                for budget,score in zip((0,1,12),reference(*case,m)):
                    r = search(*case,m,budget)
                    self.assertEqual((r['restored'],-r['moves']),score)
                    self.assertLessEqual(replay(*case,m,r),100)
