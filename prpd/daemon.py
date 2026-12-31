"""PRP routing daemon for Linux: UDP on each link, routes installed with iproute2.

    python3 -m prpd.daemon config.json      (needs CAP_NET_ADMIN)

Balanced routes go to the main table. Packets with TOS 0x10 use the latency
table and TOS 0x08 the bulk table.
"""
import ipaddress
import json
import os
import selectors
import signal
import socket
import struct
import subprocess
import sys
import time

from prpd import trust
from prpd.engine import Interface, Router

GROUP, PORT, PROTO = "239.21.3.89", 5879, "199"
TABLES = {"balanced": "254", "latency": "101", "bulk": "102"}
TOS = {"latency": "0x10", "bulk": "0x08"}


def open_socket(name):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, name.encode() + b"\0")
    s.bind((GROUP, PORT))
    index = socket.if_nametoindex(name)
    mreq = struct.pack("4s4si", socket.inet_aton(GROUP), socket.inet_aton("0.0.0.0"), index)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, mreq)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 0)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0xC0)  # network control
    s.setblocking(False)
    return s


class Kernel:
    """Apply only the difference between the wanted and installed routes."""

    def __init__(self):
        self.installed = {}

    @staticmethod
    def ip(lines):
        if lines:
            done = subprocess.run(["ip", "-force", "-batch", "-"], input="\n".join(lines) + "\n",
                                  text=True, capture_output=True)
            if done.returncode:
                print(done.stderr, file=sys.stderr, end="")

    def install(self, fib):
        wanted = {}
        for cls, table in fib.items():
            for (net, plen), hops in table.items():
                wanted[(TABLES[cls], f"{ipaddress.ip_address(net)}/{plen}")] = hops
        lines = [f"route del {p} table {t} proto {PROTO}" for t, p in self.installed if (t, p) not in wanted]
        for (t, p), hops in wanted.items():
            if self.installed.get((t, p)) != hops:
                via = " ".join(f"nexthop via {a} dev {i} onlink" for a, i in hops)
                lines.append(f"route replace {p} table {t} proto {PROTO} {via}")
        self.ip(lines)
        self.installed = wanted

    def forget_interface(self, name):
        """The kernel drops routes of a dead link itself; do not assume they are still there."""
        self.installed = {k: v for k, v in self.installed.items() if all(h[1] != name for h in v)}


def counter(name, what):
    try:
        with open(f"/sys/class/net/{name}/statistics/{what}") as f:
            return int(f.read())
    except OSError:
        return 0


def parse_interface(config, default_key=""):
    """Validate the per-link configuration before opening sockets."""
    name = config["name"]
    if config.get("external", "") not in ("", "customer", "peer", "provider"):
        raise SystemExit(f"{name}: external must be customer, peer, or provider")
    if not config.get("bandwidth_mbps", 1000) >= 0.001:
        raise SystemExit(f"{name}: bandwidth_mbps must be at least 0.001")
    delay = config.get("delay_us", 0)
    if type(delay) is not int or not 0 <= delay < 2**32:
        raise SystemExit(f"{name}: delay_us must be an integer of microseconds")
    link = Interface(
        name=name,
        key=bytes.fromhex(config.get("key", default_key)),
        bandwidth_kbps=int(config.get("bandwidth_mbps", 1000) * 1000),
        external=config.get("external", ""),
        delay_us=config.get("delay_us", 0),
        accept_keys=tuple(bytes.fromhex(k) for k in config.get("accept_keys", ())),
    )
    if any(len(k) < 32 for k in (link.key,) + link.accept_keys):
        raise SystemExit(f"{name}: each link key must contain at least 32 octets")
    if "max_prefixes" in config:
        limit = config["max_prefixes"]
        if type(limit) is not int or limit < 1:
            raise SystemExit(f"{name}: max_prefixes must be a positive integer")
        link.max_prefixes = limit
    if "sync_window" in config:
        window = config["sync_window"]
        if type(window) is not int or window < 1:
            raise SystemExit(f"{name}: sync_window must be a positive integer")
        link.sync_window = window
    if "segment_rate" in config:
        rate = config["segment_rate"]
        if type(rate) is not int or rate < 0:
            raise SystemExit(f"{name}: segment_rate must be zero or a positive integer")
        link.segment_rate = rate
    return link


def main(path):
    global PORT
    with open(path) as f:
        cfg = json.load(f)
    PORT = cfg.get("port", PORT)
    interfaces = [parse_interface(i, cfg.get("key", "")) for i in cfg["interfaces"]]
    with open(cfg["directory"]) as f:
        data = json.load(f)
        directory = trust.Directory(data["routers"], data.get("route_origins", ()))
    signing_key = trust.private_key(bytes.fromhex(cfg["signing_key"]))
    boot = trust.next_boot(cfg.get("state_file", f"{path}.boot"), time.time())
    sockets = {i.name: open_socket(i.name) for i in interfaces}
    kernel = Kernel()

    def send(name, packet):
        try:
            sockets[name].sendto(packet, (GROUP, PORT))
        except OSError:
            pass  # link state is learned from the monitor and from hello timeouts

    router = Router(trust.router_id(cfg["id"]), cfg["domain"], interfaces, cfg.get("prefixes", ()),
                    boot=boot, send=send, install=kernel.install,
                    packet_version=cfg.get("packet_version", 2),
                    load_metric=cfg.get("load_metric", False),
                    local_delay=cfg.get("local_delay_ms", 0) / 1000,
                    signing_key=signing_key, directory=directory,
                    hello=cfg.get("hello_ms", 50) / 1000, dead=cfg.get("dead_ms", 200) / 1000,
                    min_metric_interval=cfg.get("min_metric_interval", 5.0))
    for cls, tos in TOS.items():
        Kernel.ip([f"rule add tos {tos} table {TABLES[cls]} priority 1000"])

    monitor = subprocess.Popen(["ip", "-o", "monitor", "link"], stdout=subprocess.PIPE)
    sel = selectors.DefaultSelector()
    for name, s in sockets.items():
        sel.register(s, selectors.EVENT_READ, name)
    sel.register(monitor.stdout.fileno(), selectors.EVENT_READ, None)
    running = [True]
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: running.clear())

    last_load, octets = time.monotonic(), {}
    while running:
        for key, _ in sel.select(0.005):
            if key.data is None:
                for line in os.read(key.fd, 65536).decode(errors="replace").splitlines():
                    parts = line.split()
                    if len(parts) < 3:
                        continue
                    name = parts[1].rstrip(":").split("@")[0]
                    if name not in sockets:
                        continue
                    flags = parts[2].strip("<>").split(",")
                    if "LOWER_UP" in flags and "UP" in flags:
                        router.link_up(name, time.monotonic())
                    else:
                        kernel.forget_interface(name)
                        router.link_down(name, time.monotonic())
                continue
            while True:
                try:
                    packet, source = key.fileobj.recvfrom(65535)
                except (BlockingIOError, OSError):
                    break
                router.receive(key.data, packet, source[0], time.monotonic())
        now = time.monotonic()
        router.tick(now)
        if now - last_load >= 5:
            for i in interfaces:
                total = counter(i.name, "tx_bytes")
                if i.name in octets:
                    rate = (total - octets[i.name]) * 8 / (now - last_load)
                    router.set_utilization(i.name, rate / (i.bandwidth_kbps * 1000), now)
                octets[i.name] = total
            last_load = now

    monitor.kill()
    kernel.install({})
    for cls, tos in TOS.items():
        Kernel.ip([f"rule del tos {tos} table {TABLES[cls]} priority 1000"])


if __name__ == "__main__":
    main(sys.argv[1])
