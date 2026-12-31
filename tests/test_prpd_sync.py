"""Initial database exchange and independent live flooding."""
import unittest

from prpd import wire
from prpd.daemon import parse_interface
from prpd.sim import KEY, Network


def lab(window=2, size=12, version=2):
    n = Network()
    for rid in range(1, size + 1):
        n.router(rid)
    for peer in range(2, size + 1):
        n.link(1, peer)
    n.cut(1, 2)
    n.start(packet_version=version, dead=2)
    a = n.routers[1]
    a.interfaces["to2"].sync_window = window
    n.run(1.2)
    assert len(a.lsdb) == size - 1
    return n, a, a.interfaces["to2"]


class InitialDatabase(unittest.TestCase):
    def test_config(self):
        cfg = {"name": "lab", "key": KEY.hex()}
        self.assertEqual(parse_interface(cfg).sync_window, 8)
        self.assertEqual(parse_interface(dict(cfg, sync_window=1)).sync_window, 1)
        for bad in (0, -1, 2.5, True, "2"):
            with self.assertRaises(SystemExit):
                parse_interface(dict(cfg, sync_window=bad))

    def test_ack_advances_once(self):
        n, a, link = lab()
        sent = []
        a.send_raw = lambda name, packet: sent.append(packet) if name == "to2" else None
        link.state, link.neighbor = "FULL", 2
        a._adjacency_up(link, n.now)
        self.assertEqual(len(sent), 2)
        self.assertEqual(len(link.sync_queue), 9)
        origin = next(iter(link.sync_active))
        seq = a.lsdb[origin].seq
        for packet_id, acked, expected in [(1, seq - 1, 2), (2, seq, 3), (3, seq, 3)]:
            packet = wire.seal(KEY, wire.ACK, 2, 1, packet_id, wire.LSP_ID.pack(origin, acked))
            a.receive("to2", packet, "peer", n.now)
            self.assertEqual(len(sent), expected)
            self.assertEqual(len(link.sync_active), 2)

    def test_live_update_and_teardown(self):
        n, a, link = lab(1)
        link.state, link.neighbor = "FULL", 2
        a._adjacency_up(link, n.now)
        origin = next(iter(link.sync_queue))
        a._flood(origin, n.now)
        self.assertIn(("to2", origin), a.unacked)
        self.assertNotIn(origin, link.sync_queue)
        self.assertEqual(len(link.sync_active), 1)
        a.link_down("to2", n.now)
        self.assertFalse(link.sync_queue or link.sync_active)
        self.assertFalse(any(name == "to2" for name, _ in a.unacked))

    def test_expiry_releases_credit(self):
        n, a, link = lab(2)
        link.state, link.neighbor, link.last_heard = "FULL", 2, n.now
        a._adjacency_up(link, n.now)
        active = next(x for x in link.sync_active if x != 1)
        queued = next(iter(link.sync_queue))
        a.lsdb[active].expires = a.lsdb[queued].expires = n.now
        a.tick(n.now)
        self.assertEqual(len(link.sync_active), 2)
        for rid in (active, queued):
            self.assertNotIn(rid, link.sync_active)
            self.assertNotIn(rid, link.sync_queue)
            self.assertNotIn(("to2", rid), a.unacked)

    def test_late_join_and_lost_ack(self):
        for version in (2, 3):
            with self.subTest(version=version):
                n, a, link = lab(1, version=version)
                for rid, name in ((1, "to2"), (2, "to1")):
                    n.links[(rid, name)]["cut"] = False
                b = n.routers[2]
                send, dropped = b.send_raw, []
                def drop_first_ack(name, packet):
                    if packet[5] == wire.ACK and not dropped:
                        dropped.append(packet)
                    else:
                        send(name, packet)
                b.send_raw = drop_first_ack
                for _ in range(200):
                    n.run(0.01)
                    self.assertLessEqual(len(link.sync_active), 1)
                self.assertEqual(len(dropped), 1)
                self.assertFalse(link.sync_queue or link.sync_active)
                self.assertEqual(set(b.lsdb), set(n.routers))
                self.assertEqual(n.path(2, 12), [2, 1, 12])
