"""Three-node laboratory regression tests: no production forwarding."""
import unittest
from src.prp_three_node_v6 import ThreeNodeLab
from src.prp_wire_v6 import FULL, DOWN, UPDATE


class ThreeNodeExchange(unittest.TestCase):
    def test_adjacencies_and_route_exchange(self):
        lab = ThreeNodeLab()
        self.assertEqual(lab.converge(), (2, 1))
        for a, b in ((1, 2), (2, 1), (2, 3), (3, 2)):
            self.assertEqual(lab.nodes[a].peers[b].state, FULL)

    def test_link_failure_invalidates_direct_neighbor_routes(self):
        lab = ThreeNodeLab()
        lab.converge()
        lab.fail_link(1, 2)
        self.assertEqual(lab.nodes[1].peers[2].state, DOWN)
        self.assertNotIn(3, lab.nodes[1].routes)

    def test_reject_route_update_before_full(self):
        lab = ThreeNodeLab()
        with self.assertRaises(ValueError):
            lab.deliver(2, 1, UPDATE, {"destination": 3, "cost": 1}, 1)
        self.assertEqual(lab.nodes[1].routes, {})

    def test_invalid_route_is_not_installed(self):
        lab = ThreeNodeLab()
        lab.establish(1, 2)
        with self.assertRaises(ValueError):
            lab.deliver(2, 1, UPDATE, {"destination": 3, "cost": -1}, 4)
        self.assertNotIn(3, lab.nodes[1].routes)


if __name__ == "__main__":
    unittest.main()
