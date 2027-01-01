import unittest

from benchmarks.prp_ordered_fib import ranks, run
from prpd.sim import Network


class OrderedFibTests(unittest.TestCase):
    def test_routers_farthest_from_the_failure_rank_lowest(self):
        net = Network(1)
        for router in (1, 2, 3, 4):
            net.router(router)
        for a, b in ((1, 2), (2, 3), (3, 4)):
            net.link(a, b)
        net.start()
        net.run(3.0)
        live = {r: net.routers[r].fib for r in net.routers}
        # Link 3-4 fails: 1 changes first, then 2, then the adjacent router 3.
        rank = ranks(net, live, (3, 4))
        self.assertEqual([rank[r] for r in (1, 2, 3)], [0, 1, 2])

    def test_ordered_maintenance_has_no_loop_or_loss(self):
        result = run(8, 0.0, True, True, count=10, failures=2)
        self.assertEqual(
            (result["loops"], result["unreachable"], result["stale"]), (0, 0, 0)
        )


if __name__ == "__main__":
    unittest.main()
