"""One-way exit-loss pilot. Run as root only on an isolated Linux lab host."""
from datetime import datetime
import json
import os
from pathlib import Path
import socket
import struct
import subprocess as sp
import sys
import tempfile
import time

from benchmarks.prpd_netns import keys
from benchmarks.exit_withdrawal import bgp_session

NODES = range(1, 6)
EDGES = [(1, 2), (1, 3), (2, 3), (2, 4), (3, 5), (4, 5)]
AS = {1: 65001, 2: 65001, 3: 65001, 4: 65004, 5: 65005}
ROLES = {(2, 4): "peer", (4, 2): "peer", (3, 5): "provider", (5, 3): "customer",
         (5, 4): "customer", (4, 5): "provider"}
DEST = "10.255.0.4"
# Which failure is injected, and the interface that should deliver afterwards.
EVENTS = {"exit-link": "to5", "internal-link": "to2", "silent-exit": "to5"}
LIVE = {"withdraw", "internal-first", "withdraw-first"}
EVENTS.update(dict.fromkeys(LIVE, "to5"))
EVENT = os.environ.get("LAB_EVENT", "exit-link")
BFD = EVENT == "silent-exit"  # 50 ms x 4, the same 200 ms as PRP's dead interval.
PYTHON = [sys.executable, "-m", "benchmarks.exit_lab"]
FRR = os.environ.get("FRR_DIR", "/usr/lib/frr")  # another build, for diagnosis


def addr(n, peer):
    a, b = sorted((n, peer))
    return f"10.{a}{b}.0.{1 if n == a else 2}"


def peers(n):
    return [a + b - n for a, b in EDGES if n in (a, b)]


def config(n, daemon, addpath=False):
    rid = f"10.255.0.{n}"
    lines = ["log stdout"]
    if daemon == "zebra" and os.environ.get("LAB_ZEBRA_WQ_MS"):
        lines += ["zebra work-queue " + os.environ["LAB_ZEBRA_WQ_MS"]]
    if daemon == "bgpd":
        lines += [f"router bgp {AS[n]}", f" bgp router-id {rid}", " no bgp ebgp-requires-policy",
                  " no bgp default ipv4-unicast"]
        neighbors = []
        for p in peers(n):
            internal = AS[n] == AS[p]
            ip = f"10.255.0.{p}" if internal else addr(p, n)
            lines += [f" neighbor {ip} remote-as {AS[p]}", f" neighbor {ip} timers connect 1"]
            if internal:
                lines += [f" neighbor {ip} update-source lo"]
            neighbors.append((ip, p, internal))
        lines += [" address-family ipv4 unicast"]
        if n == 4:
            lines += [f"  network {DEST}/32"]
        for ip, p, internal in neighbors:
            lines += [f"  neighbor {ip} activate"]
            if BFD and not internal:
                lines.insert(lines.index(" address-family ipv4 unicast"),
                             f" neighbor {ip} bfd 4 50 50")
            if internal:
                lines += [f"  neighbor {ip} next-hop-self"]
                if addpath:  # RFC 7911: the alternate exit is known before the loss.
                    lines += [f"  neighbor {ip} addpath-tx-all-paths"]
            if n in (2, 3) and not internal:
                lines += [f"  neighbor {ip} route-map BLOCK out"]
                if n == 2:
                    lines += [f"  neighbor {ip} route-map PRIMARY in"]
        lines += [" exit-address-family", "exit", "route-map BLOCK deny 10",
                  "exit", "route-map PRIMARY permit 10", " set local-preference 200", "exit"]
    elif daemon in ("ospfd", "isisd"):
        if daemon == "ospfd":
            lines += ["router ospf", f" ospf router-id {rid}", "exit"]
        else:
            lines += ["router isis LAB", f" net 49.0001.0000.0000.000{n}.00",
                      " is-type level-2-only", " metric-style wide", "exit"]
        for dev in ["lo"] + [f"to{p}" for p in peers(n) if p <= 3]:
            lines += [f"interface {dev}"]
            if daemon == "ospfd":
                lines += [" ip ospf area 0"]
                if dev != "lo":
                    lines += [" ip ospf network point-to-point", " ip ospf cost 10"]
            else:
                lines += [" ip router isis LAB", " isis passive" if dev == "lo"
                          else " isis network point-to-point"]
            lines += ["exit"]
    return "\n".join(lines) + "\n"


def probe(receive):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if receive:
        sock.setsockopt(socket.IPPROTO_IP, 8, 1)  # Linux IP_PKTINFO
        sock.bind((DEST, 39600))
        while True:
            data, ancillary, _, _ = sock.recvmsg(64, 128)
            dev = socket.if_indextoname(struct.unpack_from("i", ancillary[0][2])[0])
            print(*struct.unpack("!QQ", data), time.monotonic_ns(), dev, flush=True)
    else:
        seq = 0
        while True:
            now = time.monotonic_ns()
            try:
                sock.sendto(struct.pack("!QQ", seq, now), (DEST, 39600))
                error = 0
            except OSError as exc:
                error = exc.errno or -1
            print(seq, now, error, flush=True)
            seq += 1
            time.sleep(0.005)


def summarize(tx, rx, cut, expected, minimum=200):
    """Use the continuous suffix of probe attempts, excluding the final shutdown race."""
    attempts = [tuple(map(int, line.split())) for line in tx.splitlines()]
    if any(len(row) != 3 or row[0] != i for i, row in enumerate(attempts)):
        raise ValueError("invalid sender trace")
    post = {seq: (stamp, error) for seq, stamp, error in attempts[:-1] if stamp >= cut}
    received = {}
    for line in rx.splitlines():
        seq, stamp, arrival, dev = line.split()
        seq = int(seq)
        if seq not in post:
            continue
        if post[seq] != (int(stamp), 0) or int(arrival) < int(stamp) or seq in received:
            raise ValueError("inconsistent receiver trace")
        received[seq] = dev
    stable = []
    for seq in reversed(post):
        if received.get(seq) != expected:
            break
        stable.append(seq)
    if len(stable) < minimum:
        raise RuntimeError("alternate not stable")
    errors = sum(error != 0 for _, error in post.values())
    return (round((post[stable[-1]][0] - cut) / 1e6, 3), len(post) - len(received),
            len(post), errors)


def route_change(log, wall):
    """Milliseconds from the cut to the first change of the route to DEST."""
    for line in log.read_text().splitlines():
        if line.startswith("[") and DEST in line:
            stamp = datetime.fromisoformat(line[1:line.index("]")]).timestamp()
            if stamp >= wall:
                return round((stamp - wall) * 1000, 1)
    return ""


def run(out, mode, rep, root):
    ns = {n: f"ex{os.getpid()}r{n}" for n in NODES}
    made, procs = [], []
    igp, addpath = mode.split("-")[0], mode.endswith("-addpath")

    def command(n, *args):
        return ["ip", "netns", "exec", ns[n], *args]

    def launch(n, label, args):
        with (out / label).open("w") as log:
            procs.append(sp.Popen(command(n, *args), stdout=log, stderr=sp.STDOUT))

    def wait(check, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if any(p.poll() is not None for p in procs):
                raise RuntimeError("daemon stopped")
            if check():
                return
            time.sleep(0.1)
        raise RuntimeError("convergence timeout")

    def paths(n):  # BGP paths router n holds for DEST.
        return sp.run(command(n, "vtysh", "--vty_socket", str(root / str(n)), "-d", "bgpd",
                              "-c", f"show bgp ipv4 unicast {DEST}/32"),
                      text=True, capture_output=True).stdout

    def ready():  # Router 3 has its own exit; router 2 knows it only with ADD-PATH.
        return mode == "prp" or (
            "Paths: (2 available" in paths(3)
            and f"Paths: ({2 if addpath else 1} available" in paths(2))

    def cli(*commands):
        args = ["vtysh", "--vty_socket", str(root / "4"), "-d", "bgpd"]
        for line in commands:
            args.extend(["-c", line])
        return sp.run(command(4, *args), check=True, text=True, stdout=sp.PIPE).stdout

    def session(label):
        if mode == "prp":
            output = (root / "4/session").read_text()
            states = [json.loads(line) for line in output.splitlines()]
            record = states[-1]
            if record[2] != "FULL" or (label == "after" and record[0] != "withdraw"):
                raise RuntimeError("PRP withdrawal session invalid")
            token = record[1]
        else:
            output = cli("show bgp neighbors 10.24.0.1")
            token = bgp_session(output)
        (out / ("session-" + label)).write_text(output)
        return token

    def withdraw():
        if mode == "prp":
            (root / "4/withdraw").touch()
        else:
            cli("configure terminal", "router bgp 65004", "address-family ipv4 unicast",
                "neighbor 10.24.0.1 route-map BLOCK out", "end",
                "clear bgp ipv4 unicast 10.24.0.1 soft out")

    def route(n):
        return sp.run(command(n, "ip", "route", "get", DEST), text=True,
                      capture_output=True).stdout.split()

    try:
        for n in NODES:
            sp.run(["ip", "netns", "add", ns[n]], check=True)
            made.append(n)
            for args in (["ip", "link", "set", "lo", "up"],
                         ["ip", "addr", "add", f"10.255.0.{n}/32", "dev", "lo"],
                         ["sysctl", "-qw", "net.ipv4.ip_forward=1", "net.ipv4.conf.all.rp_filter=0",
                          "net.ipv4.conf.default.rp_filter=0"]):
                sp.run(command(n, *args), check=True)
        for a, b in EDGES:
            sp.run(["ip", "link", "add", f"to{b}", "netns", ns[a], "type", "veth",
                    "peer", "name", f"to{a}", "netns", ns[b]], check=True)
            for n, p in ((a, b), (b, a)):
                sp.run(command(n, "ip", "addr", "add", addr(n, p) + "/30", "dev", f"to{p}"), check=True)
                sp.run(command(n, "ip", "link", "set", f"to{p}", "up"), check=True)
        for n in NODES:
            d = root / str(n)
            d.mkdir()
            if mode == "prp":
                directory = {p: dict(keys=[keys(p)[1]], border=p != 1,
                                     prefixes=[DEST + "/32"] if p == 4 else [])
                             for p in NODES if AS[p] == AS[n]}
                (d / "dir").write_text(json.dumps(dict(routers=directory)))
                cfg = dict(id=n, domain=AS[n], packet_version=3, key="5a"*32,
                           signing_key=keys(n)[0], directory=str(d / "dir"),
                           prefixes=directory[n]["prefixes"], interfaces=[
                               dict(name=f"to{p}", delay_us=1000, external=ROLES.get((n, p), ""))
                               for p in peers(n)])
                (d / "cfg").write_text(json.dumps(cfg))
                module = "benchmarks.exit_withdrawal" if n == 4 and EVENT in LIVE else "prpd.daemon"
                launch(n, f"{n}-prp", [sys.executable, "-m", module, str(d / "cfg")])
            else:
                import shutil
                shutil.chown(d, user="frr", group="frr")
                for name in (["zebra"] + (["bfdd"] if BFD else []) +
                             ([igp] if n <= 3 else []) + ["bgpd"]):
                    cfg = d / (name + ".conf")
                    cfg.write_text(config(n, name, addpath))
                    extra = (["--bfdctl", str(d / "bfdd.sock")] if name == "bfdd" else [])
                    launch(n, f"{n}-{name}", [f"{FRR}/{name}", "-f", str(cfg),
                           "-i", str(d / (name + ".pid")), "-z", str(d / "zserv.api"),
                           "--vty_socket", str(d), *extra])
                    time.sleep(0.15)
        wait(lambda: "to2" in route(1) and "to4" in route(2) and "to4" in route(5) and ready(), 100)
        for n in (1, 2, 3):  # Kernel route changes, stamped in wall-clock time.
            launch(n, f"{n}-mon", ["ip", "-ts", "monitor", "route"])
        launch(4, "rx", PYTHON + ["rx"])
        time.sleep(0.3)
        launch(1, "tx", PYTHON + ["tx"])
        time.sleep(35 if EVENT in ("internal-link", "internal-first", "withdraw-first")
                   else 3)  # let IGP rate limits expire before an internal change
        before = (out / "rx").read_text().splitlines()
        if len(before) < 200 or any(not line.endswith(" to2") for line in before[-200:]):
            raise RuntimeError("unstable primary")
        if mode != "prp":  # Record which paths router 2 holds before the loss.
            (out / "paths").write_text(paths(2))
            if not ready():
                raise RuntimeError("unexpected backup state")
        if EVENT in LIVE:
            initial = session("before")
        wall, cut = time.time(), time.monotonic_ns()
        if EVENT in LIVE:
            def internal():
                sp.run(command(1, "ip", "link", "set", "to2", "down"), check=True)

            actions = {"withdraw": [withdraw], "internal-first": [internal, withdraw],
                       "withdraw-first": [withdraw, internal]}[EVENT]
            timing = {}
            for index, action in enumerate(actions):
                if index:
                    time.sleep(max(0, (cut + 75000000 - time.monotonic_ns()) / 1e9))
                start = time.monotonic_ns()
                action()
                timing[action.__name__] = [start, time.monotonic_ns()]
            (out / "requests.json").write_text(json.dumps(timing))
        elif EVENT == "exit-link":
            sp.run(command(2, "ip", "link", "set", "to4", "down"), check=True)
        elif EVENT == "internal-link":
            sp.run(command(1, "ip", "link", "set", "to2", "down"), check=True)
        else:  # Packets vanish in both directions while the carrier stays up.
            for n, dev in ((2, "to4"), (4, "to2")):
                for chain, way in (("INPUT", "-i"), ("FORWARD", "-i"),
                                   ("FORWARD", "-o"), ("OUTPUT", "-o")):
                    sp.run(command(n, "iptables", "-I", chain, way, dev, "-j", "DROP"),
                           check=True)
        done = time.monotonic_ns()
        (out / "event").write_text(f"{cut} {done}\n")
        time.sleep(12)
        procs[-1].terminate()  # Stop the sender, then let the last packets arrive.
        procs[-1].wait(timeout=3)
        time.sleep(0.5)
        if EVENT in LIVE:
            if initial != session("after") or "to4" in route(2) or "to4" not in route(5):
                raise RuntimeError("session changed or unexpected exit after withdrawal")
            if any(p.poll() is not None for p in procs[:-1]):
                raise RuntimeError("lab process stopped")
        moved = ("to3" in route(1) if EVENT == "internal-link"
                 else "to3" in route(1) and "to5" in route(3))
        if not moved:
            raise RuntimeError("alternate missing")
        recovery, lost, sent, local_errors = summarize(
            (out / "tx").read_text(), (out / "rx").read_text(), cut, EVENTS[EVENT])
        if EVENT in LIVE:
            withdraw_at = timing["withdraw"][0]
            internal_at = timing.get("internal", [0])[0]
            gap = round((internal_at - withdraw_at) / 1e6, 3) if internal_at else ""
            print("WITHDRAW_RESULT", EVENT, mode, rep, recovery, lost, sent, local_errors,
                  gap, round((timing["withdraw"][1] - withdraw_at) / 1e6, 3),
                  sep=",", flush=True)
        changed = [route_change(out / f"{n}-mon", wall) for n in (1, 2, 3)]
        print("EXIT_RESULT", mode, rep, recovery, lost, sent,
              round((done-cut)/1e6, 3), *changed, local_errors,
              sep=",", flush=True)
    except Exception:
        for n in made:
            sp.run(command(n, "ip", "route"))
        for f in out.iterdir():
            if "-" in f.name:
                print(f.name, f.read_text()[-500:], flush=True)
        raise
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=3)
            except sp.TimeoutExpired:
                p.kill()
                p.wait()
        for n in made:
            sp.run(["ip", "netns", "del", ns[n]], check=True)


if __name__ == "__main__":
    if sys.argv[1] in ("rx", "tx"):
        probe(sys.argv[1] == "rx")
    else:
        if EVENT not in EVENTS:
            raise ValueError("unknown LAB_EVENT")
        print("EXIT_RESULT,mode,rep,recovery_ms,lost,sent,cut_ms,route1_ms,route2_ms,route3_ms,local_send_errors")
        modes = (sys.argv[3].split(",") if len(sys.argv) > 3
                 else ["prp", "ospfd", "isisd", "ospfd-addpath", "isisd-addpath"])
        reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        for rep in range(reps):
            first = rep % len(modes)
            for mode in modes[first:] + modes[:first]:
                out = Path(sys.argv[1]) / f"{mode}-{rep}"
                out.mkdir()
                with tempfile.TemporaryDirectory() as temp:
                    os.chmod(temp, 0o711)
                    run(out, mode, rep, Path(temp))
