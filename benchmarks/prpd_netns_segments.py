"""A large signed LSP through three real routers with packet loss (PRP-07).

    python3 benchmarks/prpd_netns_segments.py          (root, iproute2, nftables)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import prpd_netns as lab
import prpd_netns_scale as scale

sh = lab.sh
COUNT, LOSS = 6000, 5


def main():
    tmp = tempfile.mkdtemp()
    os.chmod(tmp, 0o755)
    links = [(1, 2), (2, 3)]
    try:
        scale.build(3, links)
        for n in (1, 2, 3):
            sh(f"""printf 'table inet f {{\\n chain i {{ type filter hook prerouting priority -300;
                 udp dport 5879 numgen random mod 100 < {LOSS} drop; }}\\n}}\\n' | ip netns exec r{n} nft -f -""")
        large = [f"172.16.{i >> 8}.{i & 255}/32" for i in range(COUNT)]
        with open(f"{tmp}/directory.json", "w") as f:
            json.dump({"routers": {n: {"keys": [lab.keys(n)[1]], "prefixes": [f"{scale.loopback(n)}/32",
                                   "172.16.0.0/12"]} for n in (1, 2, 3)}}, f)
        started = time.time()
        for n in (1, 2, 3):
            cfg = {"id": n, "domain": 65000, "key": "5a" * 32, "packet_version": 3,
                   "prefixes": [f"{scale.loopback(n)}/32"] + (large if n == 1 else []),
                   "hello_ms": 200, "dead_ms": 2000, "signing_key": lab.keys(n)[0],
                   "directory": f"{tmp}/directory.json",
                   "interfaces": [{"name": f"to{b if n == a else a}"} for a, b in links if n in (a, b)]}
            with open(f"{tmp}/r{n}.json", "w") as f:
                json.dump(cfg, f)
            subprocess.Popen(["ip", "netns", "exec", f"r{n}", sys.executable, "-m", "prpd.daemon",
                              f"{tmp}/r{n}.json"], cwd=lab.ROOT, stderr=open(f"{tmp}/r{n}.log", "w"))
        have = 0
        while have < COUNT and time.time() - started < 90:
            time.sleep(0.5)
            have = sh("ip route show table main", 3).count("172.16.")
        print(f"{have} of {COUNT} prefixes installed two hops away after {time.time() - started:.1f} s "
              f"with {LOSS}% loss on PRP packets")
        errors = "".join(open(f"{tmp}/r{n}.log").read() for n in (1, 2, 3))
        print("daemon errors:", errors[-600:] or "none")
    finally:
        scale.teardown(3)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
