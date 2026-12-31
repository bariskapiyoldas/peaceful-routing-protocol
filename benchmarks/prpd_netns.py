"""PRP against FRR OSPF on real Linux kernel forwarding in network namespaces.

        r2
       /    \\          primary  r1-r2-r4
     r1      r4         backup   r1-r3-r4 (higher cost)
       \\    /
        r3

Measures the longest loss of a 200 packet/s UDP round trip from r1 to r4 after a failure.
Needs root, iproute2, nftables and FRR (root in the frr and frrvty groups).
    python3 benchmarks/prpd_netns.py [trials] [prp|ospf-default|tuned|lossy]
PRP uses hello 50 ms / dead 150 ms; tuned OSPF uses BFD 50 ms x 3.
"""
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

from cryptography.hazmat.primitives import serialization

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from prpd import trust  # noqa: E402

LINKS = [(1, 2, 12, 1000), (2, 4, 24, 1000), (1, 3, 13, 100), (3, 4, 34, 100)]  # a, b, subnet, Mbit/s
NODES = (1, 2, 3, 4)


def sh(cmd, ns=None, check=True):
    if ns:
        cmd = f"ip netns exec r{ns} {cmd}"
    return subprocess.run(cmd, shell=True, check=check, capture_output=True, text=True).stdout


def build():
    teardown()
    for n in NODES:
        sh(f"ip netns add r{n}")
        sh("ip link set lo up", n)
        sh(f"ip addr add 10.255.0.{n}/32 dev lo", n)
        sh("sysctl -qw net.ipv4.ip_forward=1 net.ipv4.conf.all.rp_filter=0 net.ipv4.conf.default.rp_filter=0", n)
    for a, b, net, _ in LINKS:
        sh(f"ip link add to{b} netns r{a} type veth peer name to{a} netns r{b}")
        for x, y, host in ((a, b, 1), (b, a, 2)):
            sh(f"ip addr add 10.{net}.0.{host}/30 dev to{y}", x)
            sh(f"ip link set to{y} up", x)


def teardown():
    for n in NODES:
        sh(f"ip netns pids r{n} 2>/dev/null | xargs -r kill -9", check=False)
        sh(f"ip netns del r{n}", check=False)


def neighbors(n):
    for a, b, net, mbps in LINKS:
        if n in (a, b):
            yield (b if n == a else a), mbps


def keys(n):
    """Fresh deterministic lab keys; never use these outside the test namespaces."""
    seed = hashlib.sha256(f"netns-lab-{n}".encode()).digest()
    public = trust.private_key(seed).public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return seed.hex(), public.hex()


def start_prp(tmp):
    with open(f"{tmp}/directory.json", "w") as f:
        json.dump({"routers": {n: {"keys": [keys(n)[1]], "prefixes": [f"10.255.0.{n}/32"]}
                               for n in NODES}}, f)
    for n in NODES:
        cfg = {"id": n, "domain": 65000, "key": "5a" * 32, "prefixes": [f"10.255.0.{n}/32"],
               "hello_ms": 50, "dead_ms": 150,
               "signing_key": keys(n)[0], "directory": f"{tmp}/directory.json",
               "interfaces": [{"name": f"to{p}", "bandwidth_mbps": m} for p, m in neighbors(n)]}
        with open(f"{tmp}/r{n}.json", "w") as f:
            json.dump(cfg, f)
        subprocess.Popen(["ip", "netns", "exec", f"r{n}", sys.executable, "-m", "prpd.daemon",
                          f"{tmp}/r{n}.json"], cwd=ROOT, stderr=open(f"{tmp}/r{n}.log", "w"))


def start_ospf(tmp, mode):
    for n in NODES:
        d = f"{tmp}/r{n}"
        os.makedirs(d)
        os.chmod(d, 0o777)
        conf = ["interface lo\n ip ospf area 0\n"]
        for p, mbps in neighbors(n):
            c = [f"interface to{p}", " ip ospf area 0", " ip ospf network point-to-point",
                 f" ip ospf cost {10 if mbps == 1000 else 100}"]
            if mode == "tuned":
                c += [" ip ospf bfd"]
            conf.append("\n".join(c) + "\n")
        router = ["router ospf", f" ospf router-id 10.255.0.{n}"]
        if mode == "tuned":
            router += [" timers throttle spf 10 50 1000", " timers throttle lsa all 0", " timers lsa min-arrival 0"]
        conf.append("\n".join(router) + "\n")
        bfd = ""
        if mode == "tuned":
            bfd = "bfd\n" + "".join(
                f" peer 10.{net}.0.{2 if n == a else 1} interface to{b if n == a else a}\n"
                f"  receive-interval 50\n  transmit-interval 50\n  detect-multiplier 3\n exit\n"
                for a, b, net, _ in LINKS if n in (a, b))
            conf.append(bfd)
        with open(f"{d}/ospfd.conf", "w") as f:
            f.write("\n".join(conf))
        open(f"{d}/zebra.conf", "w").close()
        with open(f"{d}/bfdd.conf", "w") as f:
            f.write(bfd)
        for name in ["zebra", "ospfd"] + (["bfdd"] if mode == "tuned" else []):
            extra = f"--bfdctl {d}/bfdctl.sock" if name == "bfdd" else ""
            sh(f"/usr/lib/frr/{name} -d -u root -g root -f {d}/{name}.conf -i {d}/{name}.pid "
               f"-z {d}/zserv.api --vty_socket {d} {extra}", n)
            time.sleep(0.2)


def wait_converged(timeout=90):
    end = time.time() + timeout
    while time.time() < end:
        if "10.12.0.2" in sh("ip route get 10.255.0.4", 1, check=False) and \
           "10.24.0.1" in sh("ip route get 10.255.0.1", 4, check=False):
            return
        time.sleep(0.2)
    raise RuntimeError("did not converge: " + sh("ip route", 1))


def outage(fail, seconds):
    probe = os.path.join(ROOT, "benchmarks", "probe.py")
    echo = subprocess.Popen(["ip", "netns", "exec", "r4", sys.executable, probe, "echo", "10.255.0.4"])
    time.sleep(0.3)
    send = subprocess.Popen(["ip", "netns", "exec", "r1", sys.executable, probe, "send", "10.255.0.1",
                             "10.255.0.4", str(seconds)], stdout=subprocess.PIPE, text=True)
    time.sleep(1.5)
    fail()
    value = float(send.communicate()[0])
    echo.kill()
    return value


def link_down():
    sh("ip link set to1 down", 2)


def nft(n, rules):
    """Load a whole ruleset in one atomic transaction."""
    subprocess.run(["ip", "netns", "exec", f"r{n}", "nft", "-f", "-"], input=rules, text=True, check=True)


def blackhole():
    """Drop everything on r2's side of r1-r2 while the carrier stays up."""
    nft(2, """table inet f {
      chain i { type filter hook prerouting priority -300; iifname "to1" drop; }
      chain o { type filter hook postrouting priority 300; oifname "to1" drop; }
    }""")


def lossy_link_test(tmp):
    """20% loss on r1-r2: seconds until PRP moves to the clean path."""
    build()
    start_prp(tmp)
    wait_converged()
    time.sleep(3)
    for n, peer in ((1, "to2"), (2, "to1")):
        nft(n, f"""table inet f {{
          chain i {{ type filter hook prerouting priority -300; iifname "{peer}" numgen random mod 100 < 20 drop; }}
        }}""")
    start = time.time()
    while time.time() - start < 40:
        if "10.13.0.2" in sh("ip route get 10.255.0.4", 1, check=False):
            return round(time.time() - start, 1)
        time.sleep(0.2)
    return None


def main(trials, modes):
    results = {}
    for mode in [m for m in ("prp", "ospf-default", "tuned") if m in modes]:
        label = {"tuned": "ospf-bfd-tuned"}.get(mode, mode)
        for failure in (link_down, blackhole):
            values = []
            slow = mode == "ospf-default" and failure is blackhole
            for _ in range(1 if slow else trials):
                tmp = tempfile.mkdtemp()
                os.chmod(tmp, 0o755)
                build()
                start_prp(tmp) if mode == "prp" else start_ospf(tmp, mode)
                wait_converged()
                time.sleep(2 if mode == "prp" else 6)
                values.append(outage(failure, 50 if slow else 6))
                teardown()
                shutil.rmtree(tmp, ignore_errors=True)
            results[f"{label} {failure.__name__}"] = {
                "trials": len(values), "median_ms": round(statistics.median(values)),
                "min_ms": round(min(values)), "max_ms": round(max(values))}
            print(f"{label:16} {failure.__name__:10}", results[f"{label} {failure.__name__}"], flush=True)
    moves = []
    for _ in range(trials if "lossy" in modes else 0):
        tmp = tempfile.mkdtemp()
        moves.append(lossy_link_test(tmp))
        teardown()
        shutil.rmtree(tmp, ignore_errors=True)
    if moves:
        results["prp seconds to leave a 20% lossy link"] = moves
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    try:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 5,
             sys.argv[2:] or ["prp", "ospf-default", "tuned", "lossy"])
    finally:
        teardown()
