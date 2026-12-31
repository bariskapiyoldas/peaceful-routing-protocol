"""Deterministic virtual-time network for tests and scale experiments."""
import hashlib
import heapq
import random

from cryptography.hazmat.primitives import serialization

from prpd import trust
from prpd.engine import Interface, Router

KEY = b"lab-only-key-0123456789abcdef!!!"


class Network:
    def __init__(self, seed=1):
        self.routers, self.links, self.queue = {}, {}, []
        self.now, self.counter, self.random = 0.0, 0, random.Random(seed)
        self.specs = {}

    def router(self, rid, domain=1, prefix=None):
        self.specs[rid] = (domain, prefix or f"10.{rid >> 8}.{rid & 255}.0/24", [])

    def link(self, a, b, delay_us=1000, bandwidth=1_000_000, loss=0.0, relation=""):
        """relation: what b is to a ("customer", "peer", "provider") for domain borders."""
        reverse = {"customer": "provider", "provider": "customer", "peer": "peer", "": ""}
        for x, y, rel in ((a, b, relation), (b, a, reverse[relation])):
            name = f"to{y}"
            self.specs[x][2].append(Interface(name, KEY, bandwidth, rel, delay_us))
            self.links[(x, name)] = {"peer": y, "name": f"to{x}", "delay": delay_us / 1e6,
                                     "loss": loss, "cut": False}

    @staticmethod
    def signing_key(rid):
        return trust.private_key(hashlib.sha256(f"sim-router-{rid}".encode()).digest())

    def directory(self, domain):
        entries = {}
        for rid, (d, prefix, interfaces) in self.specs.items():
            if d == domain:
                public = self.signing_key(rid).public_key().public_bytes(
                    serialization.Encoding.Raw, serialization.PublicFormat.Raw)
                entries[rid] = {"keys": [public.hex()], "prefixes": [prefix],
                                "border": any(i.external for i in interfaces)}
        return trust.Directory(entries)

    def start(self, boot=1, **kw):
        sessions = random.Random(boot)
        jitters = random.Random(boot + 1)
        kw.setdefault("jitter", jitters.random)
        for rid, (domain, prefix, interfaces) in self.specs.items():
            self.routers[rid] = Router(rid, domain, interfaces, [prefix], boot=boot,
                                       send=lambda n, p, r=rid: self._send(r, n, p),
                                       install=lambda fib: None,
                                       signing_key=self.signing_key(rid), directory=self.directory(domain),
                                       random=lambda: sessions.getrandbits(64) or 1, **kw)

    def _send(self, rid, name, packet):
        link = self.links[(rid, name)]
        if link["cut"] or self.random.random() < link["loss"]:
            return
        self.counter += 1
        heapq.heappush(self.queue, (self.now + link["delay"], self.counter, link["peer"],
                                    link["name"], packet, f"10.255.0.{rid & 255}"))

    def run(self, seconds, step=0.005):
        end = self.now + seconds
        while self.now < end - 1e-9:
            self.now += step
            while self.queue and self.queue[0][0] <= self.now:
                _, _, rid, name, packet, src = heapq.heappop(self.queue)
                self.routers[rid].receive(name, packet, src, self.now)
            for r in self.routers.values():
                r.tick(self.now)

    def cut(self, a, b, detected=False):
        for x, y in ((a, b), (b, a)):
            self.links[(x, f"to{y}")]["cut"] = True
            if detected:
                self.routers[x].link_down(f"to{y}", self.now)

    def path(self, src, dst, cls="balanced", limit=64):
        """Follow installed tables hop by hop. Raises on loops and black holes."""
        prefix = self.routers[dst].prefixes[0]
        seen, current = [src], src
        while current != dst:
            hops = self.routers[current].fib.get(cls, {}).get(prefix)
            if not hops:
                raise LookupError(f"no route at {current}: {seen}")
            current = self.links[(current, hops[0][1])]["peer"]
            if current in seen or len(seen) > limit:
                raise RuntimeError(f"loop: {seen + [current]}")
            if self.links[(seen[-1], hops[0][1])]["cut"]:
                raise LookupError(f"black hole at {seen[-1]}")
            seen.append(current)
        return seen
