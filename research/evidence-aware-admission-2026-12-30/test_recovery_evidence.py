import unittest
from recovery_evidence import *

class EvidenceTests(unittest.TestCase):
    def test_not_oracle(self):
        c = Controller("validated_bound")
        self.assertEqual(c.step(0,[],0),(38,False))
        # A zero observation is useless until received.
        self.assertEqual(c.step(1,[Report(0,2,"link-A",0,1,0)],None),(38,False))
        self.assertEqual(c.step(2,[],2),(19,True))
    def test_bad_reports(self):
        for r in [Report(0,1,"link-A",0,0,0),
                  Report(0,2,"link-B",0,0,0),
                  Report(0,2,"link-A",1,0,0),
                  Report(0,2,"link-A",0,0,0,False)]:
            c=Controller("validated_bound")
            self.assertEqual(c.step(0,[r],0),(38,False))
    def test_unchecked_counterexample(self):
        tr=Trace([38], [Report(i,1,"link-A",-1,0,0) for i in (0,1)], 0)
        self.assertEqual(evaluate(tr,"unchecked_bound")["exceed"],1)
        self.assertEqual(evaluate(tr,"validated_bound")["exceed"],0)
    def test_monotonic_and_missing(self):
        c=Controller("validated_bound")
        self.assertEqual(c.step(1,[Report(0,2,"link-A",0,1,4)],0),(23,True))
        self.assertEqual(c.step(2,[Report(0,2,"link-A",0,2,18)],0),(23,True))
    def test_paired_safety_and_dominance(self):
        for cfg in CONFIGS:
            for k in range(100):
                tr=generate(k,cfg)
                a,c,b=(evaluate(tr,p) for p in ("validated_bound","component_drain","drain"))
                self.assertEqual(a["bad_bound"],0)
                self.assertEqual(b["bad_bound"],0)
                self.assertEqual(a["exceed"]+b["exceed"]+c["exceed"],0)
                self.assertEqual(c["bad_bound"],0)
                self.assertLessEqual(a["wait"],c["wait"])
                self.assertLessEqual(c["wait"],b["wait"])
                self.assertLessEqual(a["wait"],b["wait"])

if __name__=="__main__": unittest.main()
