"""Behaviour of the PRP routing core on a virtual-time network."""
import os
import random
import tempfile
import ipaddress
import unittest

from prpd.daemon import parse_interface
from prpd.engine import VERIFY_BURST, Interface, Router
from prpd import metrics, trust, wire
from prpd.engine import Interface
from prpd.sim import KEY, Network


def square(**kw):
    n = Network()
    for r in (1, 2, 3, 4):
        n.router(r)
    n.link(1, 2, 1000)
    n.link(2, 4, 1000)
    n.link(1, 3, 3000)
    n.link(3, 4, 3000)
    n.start(**kw)
    n.run(2)
    return n


class IntraDomain(unittest.TestCase):
    def test_lowest_delay_path_and_alternate(self):
        n = square()
        self.assertEqual(n.path(1, 4), [1, 2, 4])
        self.assertTrue(n.routers[1].backup["balanced"])

    def test_classes_pick_different_paths(self):
        n = Network()
        for r in (1, 2, 3, 4):
            n.router(r)
        n.link(1, 2, 500, bandwidth=10_000)
        n.link(2, 4, 500, bandwidth=10_000)
        n.link(1, 3, 5000, bandwidth=10_000_000)
        n.link(3, 4, 5000, bandwidth=10_000_000)
        n.start()
        n.run(2)
        self.assertEqual(n.path(1, 4, "latency"), [1, 2, 4])
        self.assertEqual(n.path(1, 4, "bulk"), [1, 3, 4])

    def test_silent_failure_is_repaired(self):
        n = square()
        n.cut(1, 2)
        n.run(0.6)
        self.assertEqual(n.path(1, 4), [1, 3, 4])

    def test_alternate_is_used_the_instant_the_link_drops(self):
        n = square()
        n.cut(1, 2, detected=True)  # no time passes, no SPF runs
        self.assertEqual(n.path(1, 4), [1, 3, 4])

    def test_recovery_returns_to_best_path(self):
        n = square()
        n.cut(1, 2)
        n.run(1)
        for x, y in ((1, 2), (2, 1)):
            n.links[(x, f"to{y}")]["cut"] = False
        n.run(2)
        self.assertEqual(n.path(1, 4), [1, 2, 4])

    def test_lossy_link_is_avoided(self):
        n = Network(seed=7)
        for r in (1, 2, 3, 4):
            n.router(r)
        n.link(1, 2, 1000, loss=0.15)
        n.link(2, 4, 1000)
        n.link(1, 3, 3000)
        n.link(3, 4, 3000)
        n.start(dead=1.0, min_metric_interval=1.0)
        n.run(20)
        self.assertEqual(n.path(1, 4), [1, 3, 4])

    def test_flooding_survives_packet_loss(self):
        n = Network(seed=3)
        for r in range(1, 7):
            n.router(r)
        for r in range(1, 7):
            n.link(r, r % 6 + 1, loss=0.05)
        n.start(dead=1.0)
        n.run(10)
        for a in range(1, 7):
            for b in range(1, 7):
                if a != b:
                    n.path(a, b)

    def test_random_topologies_have_no_loops_after_failures(self):
        for seed in range(12):
            rng = random.Random(seed)
            n = Network(seed)
            size = 10
            for r in range(1, size + 1):
                n.router(r)
            edges = {(r, rng.randint(1, r - 1)) for r in range(2, size + 1)}
            while len(edges) < 18:
                a, b = rng.sample(range(1, size + 1), 2)
                if (a, b) not in edges and (b, a) not in edges:
                    edges.add((a, b))
            for a, b in sorted(edges):
                n.link(a, b, rng.choice((500, 1000, 5000)), rng.choice((100_000, 1_000_000)))
            n.start()
            n.run(2)
            for a, b in rng.sample(sorted(edges), 2):
                n.cut(a, b)
            n.run(1.5)
            reach = {r: {r} for r in range(1, size + 1)}
            alive = [e for e in edges if not n.links[(e[0], f"to{e[1]}")]["cut"]]
            for _ in range(size):
                for a, b in alive:
                    reach[a] = reach[b] = reach[a] | reach[b]
            for cls in metrics.CLASSES:
                for a in reach:
                    for b in reach[a] - {a}:
                        with self.subTest(seed=seed, cls=cls, a=a, b=b):
                            n.path(a, b, cls)

    def test_restarted_router_supersedes_its_old_state(self):
        n = square()
        old = n.routers[4]
        fresh = type(old)(4, 1, list(n.specs[4][2]), ["10.0.4.0/24"], boot=2,
                          send=old.send_raw, install=old.install,
                          signing_key=old.signing_key, directory=old.directory)
        for i in fresh.interfaces.values():
            i.neighbor, i.state, i.advertised, i.peer_session, i.hello_tx = 0, "DOWN", (), -1, 0
        n.routers[4] = fresh
        n.run(2)
        self.assertEqual(n.routers[1].lsdb[4].seq >> 32, 2)
        self.assertEqual(n.path(1, 4), [1, 2, 4])


class Regressions(unittest.TestCase):
    def test_healthy_multi_interface_router_reports_no_loss(self):
        n = square()
        n.run(5)
        for r in n.routers.values():
            for link in r.lsdb[r.id].links:
                self.assertEqual(link[2], 0)

    def test_one_sided_drop_resynchronizes_external_routes(self):
        n = Network()
        n.router(1, 10)
        n.router(2, 20)
        n.link(1, 2, relation="customer")
        n.start()
        n.run(2)
        a = n.routers[1]
        itf = a.interfaces["to2"]
        a._adjacency_down(itf, n.now)  # only one side notices
        itf.neighbor = 2
        n.run(2)
        self.assertEqual(n.path(1, 2), [1, 2])

    def test_dead_router_state_ages_out_despite_new_adjacencies(self):
        n = square(lifetime=3)
        for x in (2, 3):
            n.cut(x, 4)
        del n.routers[4]
        n.links = {k: v for k, v in n.links.items() if k[0] != 4}
        for k, v in n.links.items():
            if v["peer"] == 4:
                v["cut"], v["peer"] = True, 1
        n.run(8)
        for r in n.routers.values():
            self.assertNotIn(4, r.lsdb)


class Security(unittest.TestCase):
    def forge(self, n, origin, signer, links=(), prefixes=(), seq=2**63):
        """A packet from neighbor 2 (valid link key) carrying an LSP signed by `signer`."""
        body = wire.pack_lsp(origin, seq, 60, list(links), list(prefixes))
        lsp = trust.sign(Network.signing_key(signer), 1, body)
        number = n.routers[2].interfaces["to1"].tx_seq + 1000
        return wire.seal(KEY, wire.LSP, 2, 1, number, lsp)

    def assert_rejected(self, n, packet):
        router = n.routers[1]
        before = ({k: v.raw for k, v in router.lsdb.items()}, router.lsp_seq, router.stats["rejected"])
        router.receive("to2", packet, "x", n.now)
        self.assertEqual({k: v.raw for k, v in router.lsdb.items()}, before[0])
        self.assertEqual(router.lsp_seq, before[1])
        self.assertEqual(router.stats["rejected"], before[2] + 1)

    def test_neighbor_cannot_speak_for_another_router(self):
        n = square()
        self.assert_rejected(n, self.forge(n, origin=4, signer=2))
        self.assert_rejected(n, self.forge(n, origin=1, signer=2))  # nor raise our own sequence
        self.assert_rejected(n, self.forge(n, origin=99, signer=99))  # unknown origin

    def test_origin_cannot_claim_foreign_prefixes_or_external_routes(self):
        n = square()
        stolen = [(0x0A000400, 24, 0, 0, ())]        # 10.0.4.0/24 belongs to router 4
        self.assert_rejected(n, self.forge(n, 2, 2, prefixes=stolen))
        external = [(0xC0000200, 24, 0, 1, (65001,))]  # router 2 is not a border router
        self.assert_rejected(n, self.forge(n, 2, 2, prefixes=external))

    def test_altered_lsp_is_rejected_but_lifetime_may_change(self):
        n = square()
        directory = n.routers[1].directory
        body = wire.pack_lsp(2, 9, 60, [], [])
        signature = trust.sign(Network.signing_key(2), 1, body)[-64:]
        directory.check(1, 2, wire.pack_lsp(2, 9, 5, [], []), signature, [])
        for domain, altered in ((2, body), (1, wire.pack_lsp(2, 10, 60, [], []))):
            with self.assertRaises(ValueError):
                directory.check(domain, 2, altered, signature, [])

    def test_recorded_packets_cannot_bring_up_adjacency_after_restart(self):
        n = square()
        recorded = []
        original = n.routers[2].send_raw
        n.routers[2].send_raw = lambda name, p: (recorded.append((name, p)), original(name, p))
        n.run(1)
        old = n.routers[1]
        fresh = type(old)(1, 1, [Interface("to2", KEY), Interface("to3", KEY)], ["10.0.1.0/24"], boot=2,
                          send=lambda *a: None, install=lambda f: None,
                          signing_key=old.signing_key, directory=old.directory)
        for name, packet in recorded:
            if name == "to1":
                fresh.receive("to2", packet, "x", 100.0)
        self.assertNotEqual(fresh.interfaces["to2"].state, "FULL")
        self.assertEqual(set(fresh.lsdb), set())

    def test_link_key_change_without_losing_adjacency(self):
        n = square()
        new = b"new-link-key-0123456789abcdef!!!"
        a, b = n.routers[1].interfaces["to2"], n.routers[2].interfaces["to1"]
        a.accept_keys = b.accept_keys = (new,)
        n.run(0.5)
        a.key, a.accept_keys = new, (KEY,)
        n.run(0.5)
        b.key, b.accept_keys = new, (KEY,)
        n.run(0.5)
        a.accept_keys = b.accept_keys = ()
        n.run(0.5)
        self.assertEqual((a.state, b.state), ("FULL", "FULL"))
        self.assertEqual(n.path(1, 2), [1, 2])

    def test_boot_counter_survives_clock_going_backwards(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "boot")
            first = trust.next_boot(path, 1_000_000)
            self.assertEqual(trust.next_boot(path, 5), first + 1)


class Draft(unittest.TestCase):
    def test_published_test_vectors_match_the_code(self):
        import runpy
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        hello, public, lsp = runpy.run_path(os.path.join(root, "draft", "vectors.py"))["vectors"]()
        for revision in ("07", "08"):
            with self.subTest(revision=revision):
                path = os.path.join(root, "draft", f"draft-kapiyoldas-prp-{revision}.xml")
                with open(path, encoding="utf-8") as f:
                    text = f.read().replace("\n", "")
                for value in (hello, public, lsp):
                    self.assertIn(value, text)


class Limits(unittest.TestCase):
    def router(self, origins=()):
        sent = []
        r = Router(1, 65000, [Interface("e", bytes(32), external="peer"), Interface("n", bytes(32))],
                   ["10.0.0.0/24"], boot=1, send=lambda name, data: sent.append(data), install=lambda fib: None,
                   signing_key=trust.private_key(bytes(32)), directory=trust.Directory({}, origins))
        for name, neighbor, domain in (("e", 2, 65001), ("n", 3, 65000)):
            itf = r.interfaces[name]
            itf.state, itf.neighbor, itf.neighbor_domain = "FULL", neighbor, domain
        return r, sent

    def routes(self, r, entries, version=1):
        body = wire.LSP_ID.pack(len(entries), version) + b"".join(map(wire.pack_prefix, entries))
        r._on_routes(r.interfaces["e"], body, 1.0)
        return r.interfaces["e"].learned

    def test_interface_configuration(self):
        config = {"name": "e", "external": "peer"}
        key = "ab" * 32
        self.assertEqual(parse_interface(config, key).max_prefixes, 1000)
        for value in (0, -1, 1.5, True, "10", None):
            with self.subTest(value=value), self.assertRaises(SystemExit):
                parse_interface(dict(config, max_prefixes=value), key)
        with self.assertRaises(SystemExit):
            parse_interface(dict(config, accept_keys=["cd" * 31]), key)
        link = parse_interface(dict(config, key=key, accept_keys=["cd" * 32]))
        self.assertEqual(link.accept_keys, (bytes.fromhex("cd" * 32),))

    def test_configured_limit_and_recovery(self):
        r, _ = self.router()
        link = parse_interface({"name": "e", "key": "ab" * 32, "external": "peer",
                                "max_prefixes": 1})
        link.state, link.neighbor, link.neighbor_domain = "FULL", 2, 65001
        r.interfaces["e"] = link
        entries = [(n << 8, 24, 0, 0, (65001,)) for n in (1, 2)]
        self.assertEqual(len(self.routes(r, entries[:1])), 1)
        self.assertEqual(self.routes(r, entries, version=2), {})
        self.assertEqual(self.routes(r, entries[:1], version=1), {})
        self.assertEqual(len(self.routes(r, entries[:1], version=3)), 1)

    def test_oversized_table_does_not_stop_the_router(self):
        r, _ = self.router()
        r.interfaces["e"].learned = {(n << 8, 24): (65001,) for n in range(1, 5000)}
        r.originate(1.0)
        self.assertGreater(r.stats["truncated"], 0)
        self.assertLessEqual(len(r.lsdb[1].raw), wire.MAX)
        self.assertEqual(r.lsdb[1].prefixes[0][:2], (int(ipaddress.ip_address("10.0.0.0")), 24))

    def test_neighbor_over_the_prefix_limit_is_ignored(self):
        r, _ = self.router()
        r.interfaces["e"].max_prefixes = 2
        entry = lambda n: (n << 8, 24, 0, 0, (65001,))
        self.assertEqual(len(self.routes(r, [entry(1), entry(2)])), 2)
        self.assertEqual(self.routes(r, [entry(1), entry(2), entry(3)], version=2), {})
        self.assertEqual(r.stats["over_limit"], 1)

    def test_signature_checks_are_rate_limited_per_neighbor(self):
        r, _ = self.router()
        link = r.interfaces["n"]
        forged = wire.pack_lsp(9, 1, 60, [], []) + bytes(trust.SIGNATURE)
        for _ in range(VERIFY_BURST):
            with self.assertRaisesRegex(ValueError, "unknown origin"):
                r._on_lsp(link, forged, 1.0)
        with self.assertRaisesRegex(ValueError, "rate"):
            r._on_lsp(link, forged, 1.0)
        with self.assertRaisesRegex(ValueError, "unknown origin"):
            r._on_lsp(link, forged, 1.1)  # the bucket refills
        self.assertEqual(r.stats["rate_limited"], 1)

    def test_route_origin_validation(self):
        r, _ = self.router([{"prefix": "10.2.0.0/16", "max_length": 24, "domain": 65002}])
        net = lambda a: int(ipaddress.ip_address(a))
        learned = self.routes(r, [
            (net("10.2.1.0"), 24, 0, 0, (65001, 65002)),    # valid
            (net("10.2.2.0"), 24, 0, 0, (65001,)),          # wrong origin domain
            (net("10.2.3.0"), 25, 0, 0, (65001, 65002)),    # too specific
            (net("10.9.0.0"), 24, 0, 0, (65001,)),          # not covered
            (net("10.9.1.1"), 24, 0, 0, (65001,))])         # host bits set
        self.assertEqual(sorted(learned), [(net("10.2.1.0"), 24), (net("10.9.0.0"), 24)])
        self.assertEqual(r.stats["bad_origin"], 2)


class InterDomain(unittest.TestCase):
    def test_policy_and_reachability(self):
        # Domain 10 is provider of 20 and 30. Domains 20 and 30 peer.
        # Domain 40 is a customer of both 20 and 30.
        n = Network()
        for rid, dom in ((1, 10), (2, 20), (3, 30), (4, 40), (5, 20)):
            n.router(rid, dom)
        n.link(1, 2, relation="customer")
        n.link(1, 3, relation="customer")
        n.link(2, 5)
        n.link(5, 3, relation="peer")
        n.link(2, 4, relation="customer")
        n.link(3, 4, relation="customer")
        n.start()
        n.run(3)
        self.assertEqual(n.path(2, 3), [2, 5, 3])      # peer beats provider
        self.assertEqual(n.path(1, 4)[-1], 4)
        self.assertEqual(n.path(4, 1)[-1], 1)
        # A customer must never be used as transit between its providers.
        for a, b in ((2, 3), (3, 2), (1, 2), (1, 3)):
            self.assertNotIn(4, n.path(a, b))
        n.cut(5, 3)
        n.run(2)
        self.assertEqual(n.path(2, 3), [2, 1, 3])      # falls back to the provider


class Wire(unittest.TestCase):
    def test_tamper_and_replay_are_rejected(self):
        packet = wire.seal(KEY, wire.HELLO, 2, 1, 5, b"x")
        for bad in (packet[:-1], packet[:-17] + b"y" + packet[-16:]):
            with self.assertRaises(ValueError):
                wire.open_(KEY, bad)
        with self.assertRaises(ValueError):
            wire.open_(b"z" * 32, packet)
        n = square()
        sent = []
        original = n.routers[2].send_raw
        n.routers[2].send_raw = lambda name, p: (sent.append((name, p)), original(name, p))
        n.run(0.2)
        old = next(p for name, p in sent if name == "to1")
        before = n.routers[1].stats["rejected"]
        n.routers[1].receive("to2", old, "x", n.now)
        self.assertEqual(n.routers[1].stats["rejected"], before + 1)

    def test_random_bytes_never_crash_the_engine(self):
        n = square()
        rng = random.Random(5)
        state = n.routers[1].fib
        for i in range(2000):
            body = rng.randbytes(rng.randint(0, 80))
            packet = rng.randbytes(60) if i % 2 else wire.seal(KEY, rng.randint(1, 6), 2, 1, 2**62 + i, body)
            n.routers[1].receive("to2", packet, "x", n.now)
        self.assertEqual(n.routers[1].fib, state)

    def test_metric_steps_and_load_hysteresis(self):
        self.assertEqual(metrics.quantize(10_000, 100, 1000), metrics.quantize(10_200, 200, 1000))
        self.assertEqual(metrics.load_level(0.72, 0), 2)
        self.assertEqual(metrics.load_level(0.65, 2), 2)
        self.assertEqual(metrics.load_level(0.55, 2), 1)


if __name__ == "__main__":
    unittest.main()
