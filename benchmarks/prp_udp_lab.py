"""Loopback UDP PRP fast-protection experiment (not a router or wire protocol).

A sender emits sequenced UDP datagrams. Two independent receiver sockets model
primary/backup forwarding targets. A synthetic primary failure stops delivery
at the primary; a prearmed backup can be selected after a detection delay.
Actual monotonic timestamps and observed sequence gaps are reported. The OS
scheduler, Python threads and loopback network are part of the measurement.
"""
import argparse
import json
import socket
import threading
import time
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class Result:
    packets_sent: int
    packets_received: int
    packets_lost: int
    first_backup_packet_ms: float | None
    observed_gap_ms: float | None
    detection_delay_ms: float
    preinstalled: bool
    note: str = "localhost UDP process-level experiment, not hardware forwarding"


def experiment(*, count=150, interval_ms=2.0, fail_after=40,
               detection_delay_ms=5.0, preinstalled=True):
    if not (count > 2 and 0 < fail_after < count and interval_ms > 0
            and detection_delay_ms >= 0):
        raise ValueError("invalid experiment parameters")
    receivers = []
    for _ in range(2):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(0.03)
        receivers.append(sock)
    tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    stop = threading.Event()
    lock = threading.Lock()
    received = {}

    def listen(sock, name):
        while not stop.is_set():
            try:
                payload, _ = sock.recvfrom(128)
            except socket.timeout:
                continue
            except OSError:
                return
            seq = int(payload)
            with lock:
                received.setdefault(seq, (name, time.perf_counter_ns()))

    threads = [threading.Thread(target=listen, args=(sock, name), daemon=True)
               for sock, name in zip(receivers, ("primary", "backup"))]
    for thread in threads:
        thread.start()
    sent = []
    fail_time = None
    try:
        for seq in range(count):
            now = time.perf_counter_ns()
            if seq == fail_after:
                fail_time = now
            use_backup = (preinstalled and fail_time is not None and
                          now - fail_time >= detection_delay_ms * 1_000_000)
            # During the simulated failure, packets on the primary are dropped.
            if seq < fail_after or use_backup:
                target = receivers[1 if use_backup else 0].getsockname()
                tx.sendto(str(seq).encode("ascii"), target)
            sent.append(now)
            time.sleep(interval_ms / 1000)
        time.sleep(max(0.05, interval_ms * 3 / 1000))
    finally:
        stop.set()
        for sock in receivers:
            sock.close()
        tx.close()
        for thread in threads:
            thread.join(timeout=0.2)
    backup = [(seq, ts) for seq, (name, ts) in received.items()
              if name == "backup"]
    first_backup = min((ts for _, ts in backup), default=None)
    primary_before = [ts for seq, (name, ts) in received.items()
                      if name == "primary" and seq < fail_after]
    last_primary = max(primary_before, default=None)
    return Result(
        packets_sent=count,
        packets_received=len(received),
        packets_lost=count - len(received),
        first_backup_packet_ms=(round((first_backup - fail_time) / 1e6, 3)
                                if first_backup is not None else None),
        observed_gap_ms=(round((first_backup - last_primary) / 1e6, 3)
                         if first_backup is not None and last_primary is not None else None),
        detection_delay_ms=detection_delay_ms,
        preinstalled=preinstalled,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=150)
    parser.add_argument("--interval-ms", type=float, default=2)
    parser.add_argument("--fail-after", type=int, default=40)
    parser.add_argument("--detection-delay-ms", type=float, default=5)
    parser.add_argument("--no-preinstall", action="store_true")
    args = parser.parse_args()
    print(json.dumps(asdict(experiment(
        count=args.count, interval_ms=args.interval_ms,
        fail_after=args.fail_after,
        detection_delay_ms=args.detection_delay_ms,
        preinstalled=not args.no_preinstall)), indent=2))


if __name__ == "__main__":
    main()
