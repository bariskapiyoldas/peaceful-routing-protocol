"""Measure initial LSP bursts to one joining neighbor on a virtual link."""
from prpd import wire
from prpd.sim import Network


def measure(window, version, size=100):
    n = Network()
    for rid in range(1, size + 1):
        n.router(rid)
    n.link(1, 2)
    n.start(packet_version=version)
    sender, peer = n.routers[1], n.routers[2]
    # Preload signed, unexpired entries. This tests replication, not reachability.
    for rid in range(3, size + 1):
        r = n.routers[rid]
        r.originate(0.0)
        sender.lsdb[rid] = r.lsdb[rid]
    link = sender.interfaces["to2"]
    link.sync_window = window
    packets = []
    send = sender.send_raw

    def record(name, data):
        if data[5] == wire.LSP:
            packets.append(n.now)
        send(name, data)

    sender.send_raw = record
    for _ in range(5000):
        n.run(0.001, step=0.001)
        if (len(peer.lsdb) == size and not link.sync_active and not link.sync_queue
                and not sender.unacked):
            return packets.count(packets[0]), len(packets), round(n.now * 1000)
    raise RuntimeError("initial synchronization timed out")


if __name__ == "__main__":
    for version in (2, 3):
        for window in (100, 8, 1):
            first, total, ms = measure(window, version)
            print(f"version={version} window={window} first_tick={first} total={total} elapsed_ms={ms}")
