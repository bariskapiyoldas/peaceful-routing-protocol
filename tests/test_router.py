import unittest
from router import *
from protocol import stress
class TestRouter(unittest.TestCase):
    def setUp(self):
        l,d,p=stress(0)
        self.db={i:dict(links={str(b):list(v) for (a,b),v in l.items() if a==i},
            flows={str(b):[v,p[a,b]] for (a,b),v in d.items() if a==i},up=neighbors(i)) for i in R}
    def test_graph(self):
        self.assertEqual(sum(len(neighbors(i)) for i in R),42)
        self.assertTrue(all(valid(i,self.db[i]) for i in R))
    def test_one_way(self):
        self.db[5]['up'].remove(1)
        self.assertIsNone(solve(self.db))
    def test_missing(self):
        del self.db[6]
        self.assertIsNone(solve(self.db))
    def test_invalid(self):
        for n in [float('nan'),-1,False,'30',None]:
            self.db[1]['links']['5'][3]=n
            self.assertFalse(valid(1,self.db[1]))
    def test_metric(self):
        self.assertEqual(solve(self.db)['paths']['1-9'],5)
        self.db[1]['links']['5'][3]=40
        self.assertEqual(solve(self.db)['paths']['1-9'],7)
    def test_unsafe(self):
        self.db[1]['links']['5'][0]=1
        self.assertIsNone(solve(self.db))
    def test_packets(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as a,socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as b:
            for s in [a,b]:s.bind((HOST,0));s.settimeout(1)
            n=Node.__new__(Node);n.i=1;n.run='A';n.sock=a;n.live={};n.high={};n.rx=0
            n.coord=-1;n.group=bytes(32)
            n.peers={b.getsockname()[1]:5}
            t=time.monotonic_ns()
            for raw in (b'?',encode([6,'A','HELLO',5,t-3000000000,None]),encode([6,'B','HELLO',5,t,None]),encode([6,'A','HELLO',6,t,None])):
                b.sendto(seal(n.group,b'PRP/control/',raw),a.getsockname());n.receive()
            self.assertEqual(n.rx,0)
            for seq in [t,t,t-1]:
                b.sendto(seal(n.group,b'PRP/control/',encode([6,'A','HELLO',5,seq,None])),a.getsockname());n.receive()
            self.assertEqual(n.rx,1)
