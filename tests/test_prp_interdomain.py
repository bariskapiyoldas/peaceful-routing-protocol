"""Inter-domain reachability regression tests for the PRP research model."""
import unittest
from src.prp_interdomain import Network, Route


def topology():
    n = Network()
    for name, asn in (
        ("r1", 65001), ("r2", 65001), ("r3", 65002),
        ("r4", 65002), ("r5", 65003), ("r6", 65003)
    ):
        n.add(name, asn)
    for a, b in (("r1", "r2"), ("r2", "r3"), ("r3", "r4"),
                 ("r4", "r5"), ("r5", "r6"), ("r2", "r5")):
        n.connect(a, b)
    n.routers["r1"].originate("10.1.0.0/24")
    n.routers["r6"].originate("10.3.0.0/24")
    return n


class TestPRPInterdomain(unittest.TestCase):
    def test_three_as_six_router_reachability(self):
        n = topology()
        n.converge()
        for router in n.routers.values():
            self.assertIn("10.1.0.0/24", router.best)
            self.assertIn("10.3.0.0/24", router.best)

    def test_session_failure_reconverges(self):
        n = topology()
        n.converge()
        n.disconnect("r2", "r5")
        n.converge()
        self.assertIn("10.3.0.0/24", n.routers["r1"].best)
        self.assertIn("10.1.0.0/24", n.routers["r6"].best)

    def test_withdrawal_after_isolation(self):
        n = topology()
        n.converge()
        n.disconnect("r1", "r2")
        n.converge()
        for name in ("r2", "r3", "r4", "r5", "r6"):
            self.assertNotIn("10.1.0.0/24", n.routers[name].best)

    def test_import_policy(self):
        n = topology()
        n.routers["r3"].import_deny.add("10.3.0.0/24")
        n.converge()
        self.assertNotIn("10.3.0.0/24", n.routers["r3"].best)

    def test_reject_bad_route(self):
        with self.assertRaises(ValueError):
            Route("10.0.0.0/24", 65001, (65002,), "r2")

    def test_no_route_reflection_to_source(self):
        n = topology()
        n.converge()
        self.assertEqual(n.routers["r1"].best["10.1.0.0/24"].next_hop, "r1")


if __name__ == "__main__":
    unittest.main()
