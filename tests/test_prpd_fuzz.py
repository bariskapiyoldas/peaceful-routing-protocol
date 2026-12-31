"""An authenticated but hostile or broken neighbor must not be able to stop a router."""
import random
import unittest

from prpd import segments, trust, wire
from prpd.engine import MAX_PATH
from prpd.sim import KEY, Network

ROUNDS = 1500


def network(version=2):
    """1 - 2 - 3 in domain 1; 4 (domain 2) peers with 3 and with 1."""
    n = Network()
    for r in (1, 2, 3):
        n.router(r)
    n.router(4, 2)
    n.link(1, 2), n.link(2, 3)
    n.link(3, 4, relation="peer"), n.link(1, 4, relation="peer")
    n.start(packet_version=version)
    n.run(2)
    return n


def mutate(rng, data):
    data = bytearray(data)
    for _ in range(rng.randrange(1, 8)):
        choice = rng.randrange(5)
        if choice == 0 and data:
            data[rng.randrange(len(data))] = rng.randrange(256)
        elif choice == 1 and data:
            del data[rng.randrange(len(data)):]
        elif choice == 2:
            data += rng.randbytes(rng.randrange(1, 40))
        elif choice == 3 and len(data) >= 4:
            at = rng.randrange(len(data) - 3)
            data[at:at + 4] = rng.choice((bytes(4), b"\xff" * 4, b"\x7f\xff\xff\xff"))
        elif data:
            data.insert(rng.randrange(len(data)), rng.randrange(256))
    return bytes(data)


def random_prefix(rng):
    plen = rng.choice((0, 8, 24, 32))
    net = rng.getrandbits(32)
    if rng.random() < 0.7:
        net &= ~((1 << (32 - plen)) - 1) & 0xffffffff
    path = tuple(rng.randrange(1, 6) for _ in range(rng.choice((0, 1, 2, 31, 32, 33, 254, 255))))
    return net, plen, rng.choice((0, 1, 2**32 - 1)), rng.randrange(4), path


class Fuzz(unittest.TestCase):
    def inject(self, n, victim, name, kind, body, packet_version):
        router = n.routers[victim]
        link = router.interfaces[name]
        seq = router.highwater.get((name, link.neighbor), 0) + 1
        packet = wire.seal(KEY, kind, link.neighbor, link.neighbor_domain, seq, body[:wire.MAX],
                           version=packet_version)
        router.receive(name, packet, "10.255.0.9", n.now)

    def test_mutated_packets(self):
        for version in (2, 3):
            n = network(version)
            captured = []
            for rid, router in n.routers.items():
                def record(name, packet, rid=rid, send=router.send_raw):
                    link = n.links[(rid, name)]
                    captured.append((link["peer"], link["name"], packet[5], packet[24:-16]))
                    send(name, packet)
                router.send_raw = record
            for rid in n.routers:
                n.routers[rid].originate(n.now)
            n.run(1)
            self.assertTrue({wire.HELLO, wire.ACK} <= {c[2] for c in captured})
            rng = random.Random(version)
            for i in range(ROUNDS):
                victim, name, kind, body = rng.choice(captured)
                if rng.random() < 0.1:
                    kind = rng.randrange(0, 9)
                self.inject(n, victim, name, kind, mutate(rng, body), version)
                if i % 50 == 0:
                    n.run(0.05)
            n.run(3)
            self.assertEqual(n.path(1, 3), [1, 2, 3])

    def test_signed_but_nonsensical_advertisements(self):
        """A compromised border router signs whatever it likes."""
        rng = random.Random(7)
        n = network()
        evil, victim = n.routers[3], n.routers[2]
        key = Network.signing_key(3)
        for i in range(400):
            links = [(rng.choice((1, 2, 3, 99)), rng.getrandbits(32), rng.getrandbits(32),
                      rng.choice((0, 1, 2**32 - 1)), rng.randrange(256)) for _ in range(rng.randrange(4))]
            prefixes = [random_prefix(rng) for _ in range(rng.randrange(6))]
            evil.lsp_seq += 1
            body = trust.sign(key, 1, wire.pack_lsp(3, evil.lsp_seq, rng.choice((0, 1, 60, 65535)), links, prefixes))
            try:
                victim._on_lsp(victim.interfaces["to3"], body, n.now)
            except ValueError:
                pass  # what receive() would count as rejected
            n.run(0.02)
        n.run(2)
        for router in n.routers.values():
            for table in router.fib.values():
                for net, plen in table:
                    self.assertFalse(net & ((1 << (32 - plen)) - 1))
            for link in router.interfaces.values():
                self.assertTrue(all(len(path) <= MAX_PATH + 1 for _, path in link.sent_table))

    def test_random_segments(self):
        rng = random.Random(11)
        n = network(3)
        for _ in range(ROUNDS):
            victim, name = rng.choice(((2, "to3"), (3, "to4")))
            header = segments.HEADER.pack(rng.choice((2, 4, 0, 9)), rng.choice((0, 1101, 2200, 2**32 - 1)),
                                          rng.randrange(3), rng.randbytes(32))
            self.inject(n, victim, name, segments.SEGMENT, header + rng.randbytes(rng.choice((0, 1, 1100))), 3)
        for router in n.routers.values():
            for receiver in router.assembly.values():
                self.assertLessEqual(len(receiver.pending), segments.MAX_PENDING)
