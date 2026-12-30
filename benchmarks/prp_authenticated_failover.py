"""End-to-end authenticated UDP failure signal driving PRP fast protection.

All endpoints are localhost. The receiver only switches a *logical*
preinstalled forwarding target after an authenticated, fresh, authorized
failure notification. It does not alter kernel routes.
"""
import json
import socket
import threading
import time
from dataclasses import asdict, dataclass
from typing import Optional

from src.prp_failure_wire import FailureReceiver, FailureSignal, send_signal
from src.prp_fast_protection import FastProtection
from src.prp_multimetric import Link
from src.prp_transition import Flow


@dataclass(frozen=True)
class ControlResult:
    accepted: bool
    switched: bool
    elapsed_ms: Optional[float]
    primary: tuple
    selected: tuple


def run_authenticated_failover(*, key: bytes = b"prp-local-research-key-32-bytes!!",
                               sequence: int = 1,
                               sender: str = "node-b") -> ControlResult:
    pairs = (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))
    links = {(a, b): Link(a, b, 100, 0, 10, 0, 1500) for a, b in pairs}
    engine = FastProtection(links)
    engine.register(Flow("f", 30, ("a", "b", "d"), 1400))
    protection = engine.arm("f")
    receiver = FailureReceiver({"node-b": key}, frozenset({("b", "d")}))
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(2)
    result = {}
    ready = threading.Event()

    def handle():
        ready.set()
        try:
            datagram, _ = sock.recvfrom(512)
            accepted = receiver.accept(datagram)
            selected = engine.trigger("f", accepted.edge)
            result["backup"] = selected.backup
            result["time"] = time.perf_counter_ns()
        except (ValueError, socket.timeout) as exc:
            result["error"] = str(exc)

    thread = threading.Thread(target=handle)
    thread.start()
    try:
        ready.wait(2)
        start = time.perf_counter_ns()
        send_signal(sock.getsockname(), FailureSignal(sender, 1, sequence,
                                                     ("b", "d")), key)
        thread.join(timeout=3)
        if thread.is_alive():
            raise TimeoutError("failure notification handler did not exit")
        return ControlResult("backup" in result, "backup" in result,
                             round((result["time"] - start) / 1e6, 3)
                             if "backup" in result else None,
                             protection.primary,
                             result.get("backup", protection.primary))
    finally:
        sock.close()
        if thread.is_alive():
            thread.join(timeout=1)


if __name__ == "__main__":
    print(json.dumps(asdict(run_authenticated_failover()), indent=2))
