import random
import unittest
from dataclasses import replace
from itertools import product

from prp_selection import Link, Demand, edges, select

A, B, C = (1, 2, 5), (1, 3, 5), (1, 4, 5)
LARGE = Demand(20, 0, 40, 1500, 0, (A, C), A, 0)
SMALL = Demand(10, 7, 30, 1450, 50, (B, C), B, 0)


def view(r):
    return [Link(u, v, 100, {2: 50, 3: 50, 4: 40}[p[1]], 1500, 10, 1, r)
            for p in (A, B, C) for u, v in edges(p)]


def run(r, flows, links=None):
    return select(r, r-1, view(r) if links is None else links, flows, settled=True)


class Selection(unittest.TestCase):
    def test_competing_scopes(self):
        flows = (SMALL, LARGE)
        for r in range(1, 9):
            links = [replace(e, background=24 if 4 in (e.source, e.target) else 50)
                     for e in view(r)]
            links = [replace(e, capacity=90) if 4 in (e.source, e.target) else e
                     for e in links]
            flows = run(r, flows, links)
            self.assertEqual([f.identifier for f in flows], [20, 10])
            self.assertEqual([f.active for f in flows], [A if r < 8 else C, B])
            self.assertEqual(flows[0].hits, {6: 1, 7: 2}.get(r, 0))
            self.assertEqual(flows[1].hits, {6: 1, 7: 2}.get(r, 0))

    def test_replica_permutations(self):
        import sim
        results = []
        for replica in range(10):
            rng = random.Random(replica)
            states = []
            history = []
            for r in range(1, 21):
                topology, rates = sim.make('steady', 1, r)
                links = [Link(u, v, e.cap, e.bg, e.mtu, round(e.delay*1000),
                              round(e.loss*1_000_000), r) for (u, v), e in topology.items()]
                if not states:
                    for i, f in enumerate(sim.F):
                        paths = tuple((f[0], m, f[1]) for m in sim.spines(f, topology))
                        states.append(Demand(i, i%2, rates[f], sim.SERVICE[sim.CLASS[f]][0],
                                             0, paths, paths[0], 0))
                rng.shuffle(links)
                rng.shuffle(states)
                for i, d in enumerate(states):
                    states[i] = replace(d, paths=tuple(rng.sample(d.paths, len(d.paths))))
                states = list(run(r, states, links))
                history.append([(d.identifier, d.active, d.winner, d.hits) for d in states])
            results.append(history)
        self.assertTrue(all(h == results[0] for h in results))
        self.assertNotEqual(results[0][0], results[0][-1])

    def test_overhead_and_threshold(self):
        for overhead, bg, expected in [(50, 33, 1), (51, 33, 0), (50, 34, 0)]:
            links = [replace(e, background=bg) if 4 in (e.source, e.target) else
                     replace(e, mtu=9000) for e in view(6)]
            d = replace(SMALL, overhead=overhead)
            self.assertEqual(run(6, [d], links)[0].hits, expected)

    def test_latency_and_loss_reset_streak(self):
        for metric in ('delay_us', 'loss_ppm'):
            links = [replace(e, background=0, **{metric: 200000})
                     if 4 in (e.source, e.target) else e for e in view(8)]
            self.assertEqual(run(8, [replace(LARGE, winner=C, hits=2)], links), (LARGE,))

    def test_release_is_not_credit(self):
        x = replace(LARGE, winner=C, hits=2)
        y = replace(SMALL, paths=(B, A), winner=A, hits=2)
        links = [replace(e, background=0) if 4 in (e.source, e.target) else
                 replace(e, background=35) if 2 in (e.source, e.target) else
                 replace(e, background=70) for e in view(8)]
        self.assertEqual([s.active for s in run(8, [x, y], links)], [C, B])

    def test_bad_snapshots(self):
        for links in (view(7), view(8)*2, view(8)[:-1], [replace(e, capacity=89) for e in view(8)]):
            with self.assertRaises(ValueError):
                run(8, [LARGE], links)
        for flows in ([LARGE]*2, [replace(LARGE, rate=0.5)], [replace(LARGE, paths=(A, (1,2,1,5)))],
                      [replace(LARGE, hits=2)], [replace(LARGE, active=())]):
            with self.assertRaises(ValueError):
                run(8, flows)
        for previous, settled in [(6, True), (7, False), (8, True)]:
            with self.assertRaises(ValueError):
                select(8, previous, view(8), [LARGE], settled=settled)

    def test_equal_rates_and_capacity_invariant(self):
        for a, b, bg in product(range(10, 51, 10), range(10, 51, 10), range(0, 101, 10)):
            links = [replace(e, background=bg) if 4 in (e.source, e.target) else e for e in view(8)]
            before = [replace(d, rate=n, winner=C, hits=2) for d,n in ((LARGE,a),(SMALL,b))]
            after = run(8, before, links)
            if a == b:
                self.assertEqual(after[0].identifier, 10)
            for mixed in product(*[(d.active, s.active) for d,s in zip(
                    sorted(before, key=lambda f: (-f.rate, f.identifier)), after)]):
                for e in links:
                    total = e.background + sum(s.rate for s,p in zip(after,mixed)
                                               if (e.source,e.target) in edges(p))
                    self.assertLessEqual(total, e.capacity)

    def test_shared_edge_and_lexical_tie(self):
        old, left, right = (0, *C), (0, *A), (0, *B)
        links = [replace(e, background=60 if 4 in (e.source, e.target) else 0)
                 for e in view(8)]
        links.append(Link(0, 1, 60, 0, 1500, 0, 0, 8))
        flow = replace(LARGE, active=old, paths=(right, old, left), winner=left, hits=2)
        self.assertEqual(run(8, [flow], links)[0].active, left)
        self.assertEqual(run(8, [replace(flow, winner=right)], links)[0].hits, 1)
