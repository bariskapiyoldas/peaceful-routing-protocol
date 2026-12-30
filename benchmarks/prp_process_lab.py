"""Independent-process localhost UDP failover experiment (no kernel FIB).

Sender and two UDP receivers run in separate OS processes. A controller
signals primary receiver shutdown and, after a synthetic detection delay,
switches the sender to an already-bound backup receiver. Actual monotonic
receiver timestamps and sequence gaps are collected. No external targets.
"""
import argparse
import json
import multiprocessing as mp
import queue
import socket
import statistics
import time
from dataclasses import asdict, dataclass


def _receiver(ports, reports, stop, label):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(.02)
    ports.put((label, sock.getsockname()[1]))
    while not stop.is_set():
        try:
            payload, _ = sock.recvfrom(256)
        except socket.timeout:
            continue
        except OSError:
            break
        reports.put((int(payload), label, time.perf_counter_ns()))
    sock.close()


def _sender(switch_event, ready, primary_port, backup_port, count, interval_ns):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ready.set()
    next_send = time.perf_counter_ns()
    for seq in range(count):
        while time.perf_counter_ns() < next_send:
            time.sleep(0)
        port = backup_port if switch_event.is_set() else primary_port
        sock.sendto(str(seq).encode("ascii"), ("127.0.0.1", port))
        next_send += interval_ns
    sock.close()


@dataclass(frozen=True)
class Trial:
    sent: int
    received: int
    lost: int
    first_backup_after_signal_ms: float | None
    last_primary_to_first_backup_ms: float | None
    mode: str


def trial(*, count=100, interval_ms=2., fail_after_ms=60.,
          detection_ms=5., preinstalled=True):
    if (count < 10 or interval_ms <= 0 or detection_ms < 0
            or fail_after_ms <= 0 or fail_after_ms >= count * interval_ms):
        raise ValueError("invalid experiment parameters")
    ctx = mp.get_context("spawn")
    ports, reports = ctx.Queue(), ctx.Queue()
    stop_primary, stop_backup, ready = ctx.Event(), ctx.Event(), ctx.Event()
    primary = ctx.Process(target=_receiver, args=(ports, reports, stop_primary, "primary"))
    backup = ctx.Process(target=_receiver, args=(ports, reports, stop_backup, "backup"))
    primary.start()
    backup.start()
    sender = None
    try:
        mapping = dict(ports.get(timeout=5) for _ in range(2))
        switch_event = ctx.Event()
        sender = ctx.Process(target=_sender,
                             args=(switch_event, ready, mapping["primary"],
                                   mapping["backup"], count, int(interval_ms * 1e6)))
        sender.start()
        if not ready.wait(5):
            raise RuntimeError("sender failed to start")
        time.sleep(fail_after_ms / 1000)
        signal_ns = time.perf_counter_ns()
        stop_primary.set()
        # Do not block waiting for process teardown on the failover path.
        time.sleep(detection_ms / 1000)
        if preinstalled:
            switch_event.set()
        sender.join(timeout=max(5, count * interval_ms / 1000 + 2))
        if sender.is_alive():
            raise TimeoutError("sender did not complete")
        time.sleep(.1)
        received = {}
        while True:
            try:
                seq, label, stamp = reports.get_nowait()
            except queue.Empty:
                break
            received.setdefault(seq, (label, stamp))
        backups = [t for label, t in received.values() if label == "backup"]
        primaries = [t for label, t in received.values() if label == "primary"]
        first = min(backups, default=None)
        last = max(primaries, default=None)
        return Trial(count, len(received), count - len(received),
                     round((first - signal_ns) / 1e6, 3) if first else None,
                     round((first - last) / 1e6, 3) if first and last else None,
                     "preinstalled" if preinstalled else "no_backup")
    finally:
        stop_primary.set()
        stop_backup.set()
        for process in (sender, primary, backup):
            if process is not None and process.pid is not None:
                process.join(timeout=.5)
                if process.is_alive():
                    process.terminate()
                    process.join()
        ports.close()
        reports.close()


def sample(runs=5, **kwargs):
    if runs < 1:
        raise ValueError("runs must be positive")
    trials = [asdict(trial(**kwargs)) for _ in range(runs)]
    values = sorted(t["first_backup_after_signal_ms"] for t in trials
                    if t["first_backup_after_signal_ms"] is not None)
    return {
        "runs": runs, "trials": trials,
        "median_first_backup_ms": statistics.median(values) if values else None,
        "p95_first_backup_ms": values[min(len(values)-1, int(.95*len(values)))] if values else None,
        "scope": "independent localhost OS processes, synthetic failure, not network FIB",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--no-preinstall", action="store_true")
    args = parser.parse_args()
    print(json.dumps(sample(runs=args.runs, preinstalled=not args.no_preinstall), indent=2))


if __name__ == "__main__":
    main()
