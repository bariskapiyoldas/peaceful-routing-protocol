"""Large messages over links that reorder packets, in the simulator.

    python3 benchmarks/prpd_sim_reorder.py
"""
import heapq
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from prpd.sim import Network

def run(jitter, prefixes, version=3, limit=60):
    n = Network()
    n.router(1, 1, "10.0.0.0/8"); n.router(2); n.router(3)
    n.link(1, 2); n.link(2, 3)
    def send(rid, name, packet):
        l = n.links[(rid, name)]
        n.counter += 1
        heapq.heappush(n.queue, (n.now + l["delay"] + n.random.random() * jitter, n.counter, l["peer"], l["name"], packet, "a"))
    n._send = send
    n.start(packet_version=version, hello=0.05, dead=1.0)
    n.run(20, 0.0005 if jitter else 0.001)
    flaps = sum(i.state != "FULL" for r in n.routers.values() for i in r.interfaces.values())
    loss = max((i.advertised[1] for r in n.routers.values() for i in r.interfaces.values() if i.advertised), default=0)
    a, c = n.routers[1], n.routers[3]
    a.prefixes = [(0x0a000000 + i * 256, 24) for i in range(prefixes)]
    start = n.now; a.originate(n.now)
    while n.now - start < limit and len(c.lsdb[1].prefixes if 1 in c.lsdb else ()) != prefixes:
        n.run(0.05, 0.0005 if jitter else 0.001)
    took = n.now - start if 1 in c.lsdb and len(c.lsdb[1].prefixes) == prefixes else None
    print(f"jitter {jitter*1000:4.1f} ms, {prefixes:5d} prefixes: " + (f"arrived after {took:.2f} s" if took is not None else f"NOT arrived in {limit} s")
          + f"; not full {flaps}; advertised loss {loss} ppm; discarded {sum(r.stats['rejected'] for r in n.routers.values())}", flush=True)

for j in (0.0, 0.0002, 0.001, 0.005):
    for p in (100, 1000, 6000, 20000):
        run(j, p)
