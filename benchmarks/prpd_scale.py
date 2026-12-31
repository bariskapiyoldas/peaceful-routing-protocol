"""Time of one full route computation (all three classes) on random networks.

    python3 benchmarks/prpd_scale.py
"""
import random
import statistics
import time

from prpd import trust, wire
from prpd.engine import Interface, Lsp, Router

for size in (20, 50, 100, 200, 500):
    rng = random.Random(size)
    edges = {(r, rng.randint(1, r - 1)) for r in range(2, size + 1)}
    while len(edges) < size * 2:
        a, b = rng.sample(range(1, size + 1), 2)
        if (b, a) not in edges:
            edges.add((a, b))
    links = {r: [] for r in range(1, size + 1)}
    for a, b in sorted(edges):
        attrs = (rng.choice((500, 1000, 5000)), 0, rng.choice((100_000, 1_000_000)), 0)
        links[a].append((b,) + attrs)
        links[b].append((a,) + attrs)
    interfaces = [Interface(f"to{l[0]}", b"k" * 32, state="FULL", neighbor=l[0], address="x") for l in links[1]]
    router = Router(1, 1, interfaces, ["10.0.1.0/24"], boot=1, send=lambda *a: None, install=lambda f: None,
                    signing_key=trust.private_key(b"s" * 32), directory=trust.Directory({}))
    for r in links:
        prefix = [((10 << 24) | (r << 8), 24, 0, 0, ())]
        router.lsdb[r] = Lsp(1, 1e9, links[r], prefix, wire.pack_lsp(r, 1, 60, links[r], prefix))
    samples = []
    for i in range(3):
        start = time.perf_counter()
        router.compute(float(i))
        samples.append((time.perf_counter() - start) * 1000)
    print(f"routers={size:4} links={len(edges):5} router-1 degree={len(links[1]):2} "
          f"compute_ms={statistics.median(samples):8.1f}", flush=True)
