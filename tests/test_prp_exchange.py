import os
import socket
import unittest
from contextlib import ExitStack
from dataclasses import replace
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

from prp_exchange import Peer, REPORT, VOTE, pack, unpack, LABEL
from transport import seal
from tests.test_prp_round import CTX, REPORTS, PREVIOUS, VECTOR


class Exchange(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.keys = {pair: os.urandom(32) for pair in combinations(CTX.members, 2)}
        self.peers = {m: self.new(m) for m in CTX.members}

    def new(self, m, local=None):
        keys = {n: self.keys[tuple(sorted((m, n)))] for n in CTX.members if n != m}
        return Peer(CTX, m, PREVIOUS, local or dict(REPORTS)[m], keys,
                    self.base / str(m), settled=True)

    def fill(self, peer):
        for n in peer.keys:
            peer.receive(n, self.peers[n].send(peer.member, REPORT))

    def test_loopback(self):
        with ExitStack() as stack:
            sockets = {}
            for i in self.peers:
                s = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
                s.bind(('127.0.0.1', 0))
                s.settimeout(3)
                sockets[i] = s
            for kind in (REPORT, VOTE):
                for i, p in self.peers.items():
                    for j in p.keys:
                        frame = p.send(j, kind)
                        sockets[i].sendto(frame, sockets[j].getsockname())
                        data, addr = sockets[j].recvfrom(4097)
                        self.assertEqual(addr, sockets[i].getsockname())
                        self.peers[j].receive(i, data)
                for p in self.peers.values():
                    if kind == REPORT:
                        p.prepare()
                    else:
                        self.assertEqual(p.chosen().record, VECTOR)

    def test_early_duplicate_and_missing(self):
        p = self.peers[1]
        with self.assertRaises(ValueError):
            p.prepare()
        for i in range(2, 6):
            q = self.peers[i]
            self.fill(q)
            q.prepare()
            if i != 5:
                for _ in range(2):
                    p.receive(i, q.send(1, VOTE))
        self.fill(p)
        self.fill(p)
        p.prepare()
        with self.assertRaises(ValueError):
            p.chosen()
        p.receive(5, self.peers[5].send(1, VOTE))
        self.assertEqual(p.chosen().record, VECTOR)

    def test_restart_same_or_conflicting_vote(self):
        for _ in range(2):
            p = self.new(1)
            self.fill(p)
            p.prepare()
        other = self.new(1, replace(dict(REPORTS)[1], version=2))
        self.fill(other)
        with self.assertRaises(ValueError):
            other.prepare()
        with self.assertRaises(ValueError):
            other.send(2, VOTE)

    def test_conflicting_input(self):
        for kind in (REPORT, VOTE):
            p = self.new(2)
            self.fill(p)
            p.prepare()
            q = self.new(1, replace(dict(REPORTS)[1], version=3))
            self.fill(q)
            q.prepare()
            with self.assertRaises(ValueError):
                p.receive(1, q.send(2, kind))
            self.assertTrue(p.blocked)

    def test_envelope(self):
        key = self.keys[1, 2]
        msg = self.peers[1].send(2, REPORT)
        for raw in (msg[:-1], msg + b'a', b'', seal(key, LABEL, b'[true]'),
                    seal(key, LABEL, b'[1,17,3,8,1,2,1,[0,[],[[]]]]'),
                    seal(key, LABEL, b'[1,17,3,8,1,2,2,[]] '),
                    seal(key, LABEL, b'['*1200 + b']'*1200)):
            with self.assertRaises(ValueError):
                unpack(CTX, 1, 2, raw, key)
        for ctx, sender, target, secret in ((CTX, 3, 2, key), (CTX, 1, 3, key),
                                            (replace(CTX, number=9), 1, 2, key),
                                            (CTX, 1, 2, os.urandom(32))):
            with self.assertRaises(ValueError):
                unpack(ctx, sender, target, msg, secret)
        for body in ([0]*3000, [2**63]):
            with self.assertRaises(ValueError):
                pack(CTX, 1, 2, VOTE, body, key)


class Comparison(unittest.TestCase):
    def test_bounded_grid(self):
        from prp_benchmark import benchmark
        totals, _ = benchmark()
        self.assertEqual({m: (v['cases'], v['overload'], v['moves'])
                          for m, v in totals.items()},
                         {'SPF': (720, 198, 720), 'CSPF': (720, 94, 576),
                          'Central': (720, 0, 456), 'PRP': (720, 0, 288)})
        self.assertLessEqual(totals['Central']['peak'], totals['PRP']['peak'])
