import unittest
from protocol import *
class Check(unittest.TestCase):
    def setUp(self):
        self.l,self.d,self.p=stress(0)
        self.m=message(1,0,snapshot(self.l,self.d,self.p),self.p)
        self.raw=[encode(dict(self.m,origin=j)) for j in R[1:]]
    def test_order(self):
        self.assertTrue(ready(1,self.m,self.raw[::-1]))
    def test_stale(self):
        self.assertFalse(ready(1,self.m,self.raw[1:]+[encode(dict(self.m,epoch=5,origin=2))]))
    def test_duplicate_missing(self):
        self.assertFalse(ready(1,self.m,self.raw[1:]+self.raw[1:]))
    def test_disagree(self):
        for k in ['view','plan']:
            self.assertFalse(ready(1,self.m,self.raw[1:]+[encode(dict(self.m,origin=2,**{k:'bad'}))]))
    def test_counterexample(self):
        l,d,p=self.l,self.d,self.p
        for guard,v in [(False,108),(True,93)]:
            q=plan(l,d,p,guard)
            self.assertEqual(load(l,d,apply(p,q,{2,3,4}))[5,10],v)
    def test_bad_start(self):
        self.l[5,10]=self.l[5,10]._replace(bg=80)
        with self.assertRaises(ValueError):plan(self.l,self.d,self.p,True)
    def test_partial(self):
        for seed in range(100):
            case=stress(seed)
            if case is None:continue
            l,d,p=case
            q=plan(l,d,p,True)
            self.assertEqual(q,plan(l,d,dict(reversed(list(p.items()))),True))
            for s in masks():self.assertLessEqual(peak(l,d,apply(p,q,s)),100)
