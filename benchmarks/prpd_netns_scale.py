"""Many real prpd daemons on the Linux kernel, one network namespace each.

    python3 benchmarks/prpd_netns_scale.py 20 50          (root, iproute2)

Ring plus random chords. Reports the time until every router's installed route to
every other loopback leads there, and again after links lose carrier.
"""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

import prpd_netns as lab

sh = lab.sh


def topology(count, seed=1):
    rng = random.Random(seed)
    links = {(r, r + 1) for r in range(1, count)} | {(1, count)}
    while len(links) < count * 3 // 2:
        a, b = rng.sample(range(1, count + 1), 2)
        links.add((min(a, b), max(a, b)))
    return sorted(links), rng


def loopback(n):
    return f"10.255.{n >> 8}.{n & 255}"


def build(count, links):
    teardown(count)
    for n in range(1, count + 1):
        sh(f"ip netns add r{n}")
        sh("ip link set lo up", n)
        sh(f"ip addr add {loopback(n)}/32 dev lo", n)
        sh("sysctl -qw net.ipv4.ip_forward=1", n)
    peers = {}
    for k, (a, b) in enumerate(links):
        sh(f"ip link add to{b} netns r{a} type veth peer name to{a} netns r{b}")
        for x, y, host in ((a, b, 1), (b, a, 2)):
            address = f"10.{1 + k // 250}.{k % 250}.{host}"
            sh(f"ip addr add {address}/30 dev to{y}", x)
            sh(f"ip link set to{y} up", x)
            peers[address] = x
    return peers


def teardown(count):
    for n in range(1, count + 1):
        sh(f"ip netns pids r{n} 2>/dev/null | xargs -r kill -9", check=False)
        sh(f"ip netns del r{n}", check=False)


def start(count, links, tmp):
    with open(f"{tmp}/directory.json", "w") as f:
        json.dump({"routers": {n: {"keys": [lab.keys(n)[1]], "prefixes": [f"{loopback(n)}/32"]}
                               for n in range(1, count + 1)}}, f)
    for n in range(1, count + 1):
        cfg = {"id": n, "domain": 65000, "key": "5a" * 32, "prefixes": [f"{loopback(n)}/32"],
               "hello_ms": 200, "dead_ms": 1000, "signing_key": lab.keys(n)[0],
               "directory": f"{tmp}/directory.json",
               "interfaces": [{"name": f"to{b if n == a else a}", "bandwidth_mbps": 1000}
                              for a, b in links if n in (a, b)]}
        with open(f"{tmp}/r{n}.json", "w") as f:
            json.dump(cfg, f)
        subprocess.Popen(["ip", "netns", "exec", f"r{n}", sys.executable, "-m", "prpd.daemon",
                          f"{tmp}/r{n}.json"], cwd=lab.ROOT, stderr=open(f"{tmp}/r{n}.log", "w"))


def broken(count, peers):
    """Follow kernel routes hop by hop for every ordered pair."""
    tables = {}
    for n in range(1, count + 1):
        tables[n] = {}
        for line in sh("ip -4 route show table main", n).splitlines():
            words = line.split()
            if words[0].startswith("10.255."):
                if "via" in words:
                    tables[n][words[0]] = words[words.index("via") + 1]
            elif words[0] == "nexthop" and "via" in words and last and last not in tables[n]:
                tables[n][last] = words[words.index("via") + 1]
            last = words[0] if words[0].startswith("10.255.") else (last if words[0] == "nexthop" else None)
    bad = 0
    for a in tables:
        for b in tables:
            seen, node = {a}, a
            while node != b:
                via = tables[node].get(loopback(b))
                if via is None or peers[via] in seen:
                    bad += 1
                    break
                node = peers[via]
                seen.add(node)
    return bad


def until_whole(count, peers, limit=120):
    start_at = time.time()
    while time.time() - start_at < limit:
        if not broken(count, peers):
            return round(time.time() - start_at, 1)
        time.sleep(0.2)
    return None


def cpu_ticks(count):
    total = 0
    for n in range(1, count + 1):
        for pid in sh(f"ip netns pids r{n}").split():
            with open(f"/proc/{pid}/stat") as f:
                fields = f.read().rsplit(")", 1)[1].split()
            total += int(fields[11]) + int(fields[12])
    return total


def main(count):
    links, rng = topology(count)
    tmp = tempfile.mkdtemp()
    os.chmod(tmp, 0o755)
    try:
        peers = build(count, links)
        start(count, links, tmp)
        first = until_whole(count, peers)
        time.sleep(5)
        before = cpu_ticks(count)
        time.sleep(10)
        cpu = (cpu_ticks(count) - before) / os.sysconf("SC_CLK_TCK") / 10
        chords = [l for l in links if l[1] - l[0] not in (1, count - 1)]
        recoveries = []
        for a, b in rng.sample(chords, 5):
            sh(f"ip link set to{b} down", a)
            recoveries.append(until_whole(count, peers))
            time.sleep(1)
        print(f"routers={count:3} links={len(links):3} all routes correct after {first} s; "
              f"after 5 link failures {recoveries} s; idle CPU {cpu:.2f} cores of {os.cpu_count()}",
              flush=True)
    finally:
        teardown(count)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    for n in map(int, sys.argv[1:] or ("20", "50")):
        main(n)
