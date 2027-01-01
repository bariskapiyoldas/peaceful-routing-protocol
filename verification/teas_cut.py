"""Two-ingress handover lab. Fixed participants, fixed workload, no wire proposal."""
import json
import multiprocessing as mp
import socket
import sqlite3
import time
from contextlib import closing
from itertools import permutations
from pathlib import Path

MEMBERS = ("west", "east")
SIZE = 1_500_000
FREE = 2_500_000


def decide(reports):
    """Apply the successor's all-ingress barrier to the fixed trial."""
    by_name = {}
    for report in reports:
        if not isinstance(report, dict) or not {
                "ingress", "epoch", "members", "owner", "status", "pending"} <= report.keys():
            return "reconcile"
        name = report["ingress"]
        if (name not in MEMBERS or report["epoch"] != 2
                or report["members"] != list(MEMBERS)
                or report["owner"] != "successor"
                or report["status"] != "promised"
                or type(report["pending"]) is not int
                or report["pending"] not in (0, SIZE)
                or by_name.get(name, report) != report):
            return "reconcile"
        by_name[name] = report
    if set(by_name) != set(MEMBERS):
        return "defer"
    return "admit" if SIZE + sum(r["pending"] for r in by_name.values()) <= FREE else "defer"


def apply(db, command):
    """Serialize the local cut and one possible predecessor installation."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        epoch, owner, pending = db.execute("SELECT * FROM state").fetchone()
        action, generation, writer = command
        if action == "promise":
            if generation < epoch or (generation == epoch and writer != owner):
                return "fenced", epoch, owner, pending
            if generation > epoch:
                epoch, owner = generation, writer
                db.execute("UPDATE state SET epoch=?, owner=?", (epoch, owner))
            return "promised", epoch, owner, pending
        if action != "install" or (generation, writer) != (epoch, owner):
            return "fenced", epoch, owner, pending
        if generation != 1:
            return "unsupported", epoch, owner, pending
        db.execute("UPDATE state SET pending=?", (SIZE,))
        return "accepted", epoch, owner, SIZE


def _serve(path, name, ready, allowed, new, isolated):
    with closing(sqlite3.connect(path)) as db, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        db.execute("PRAGMA synchronous=FULL")
        if new:
            with db:
                db.execute("CREATE TABLE state (epoch INTEGER, owner TEXT, pending INTEGER)")
                db.execute("INSERT INTO state VALUES (1, 'prior', 0)")
        db.execute("SELECT * FROM state").fetchone()
        sock.bind(("127.0.0.1", 0))
        ready.send(sock.getsockname())
        ready.close()
        while True:
            data, source = sock.recvfrom(2048)
            if source not in allowed:
                continue
            if isolated.is_set() and allowed[source] == "successor":
                continue
            request_id, command = json.loads(data)
            if allowed[source] != command[2]:
                continue
            status, epoch, owner, pending = apply(db, command)
            reply = dict(ingress=name, members=list(MEMBERS), epoch=epoch,
                         owner=owner, pending=pending, status=status)
            sock.sendto(json.dumps([request_id, reply]).encode(), source)


class Lab:
    """Loopback clients represent writers. Each ingress has a private database."""
    def __init__(self, directory):
        self.directory = Path(directory)
        self.ctx = mp.get_context("spawn")
        self.clients = {}
        self.nodes = {}
        self.isolated = {name: self.ctx.Event() for name in MEMBERS}
        self.sequence = 0

    def __enter__(self):
        try:
            for writer in ("prior", "successor", "rival"):
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.clients[writer] = sock
                sock.bind(("127.0.0.1", 0))
                sock.settimeout(2)
            for name in MEMBERS:
                self.start(name, True)
            return self
        except BaseException:
            self.close()
            raise

    def start(self, name, new=False):
        reader, sender = self.ctx.Pipe(False)
        allowed = {s.getsockname(): w for w, s in self.clients.items()}
        path = self.directory / (name + ".db")
        if not new and not path.exists():
            raise FileNotFoundError(path)
        args = (path, name, sender, allowed, new, self.isolated[name])
        proc = self.ctx.Process(target=_serve, args=args)
        proc.start()
        sender.close()
        self.nodes[name] = (proc, None)
        with reader:
            if not reader.poll(10):
                raise TimeoutError(name)
            self.nodes[name] = (proc, reader.recv())

    def stop(self, name):
        proc, _ = self.nodes.pop(name)
        if proc.is_alive():
            proc.kill()
        proc.join(5)
        proc.close()

    def close(self):
        for name in list(self.nodes):
            self.stop(name)
        for sock in self.clients.values():
            sock.close()

    def __exit__(self, *exc):
        self.close()

    def send(self, name, action="promise", epoch=2, writer="successor", lose_reply=False):
        sock = self.clients[writer]
        address = self.nodes[name][1]
        self.sequence += 1
        return exchange(sock, address, self.sequence, [action, epoch, writer], lose_reply)


def exchange(sock, address, sequence, command, lose_reply=False):
    sock.sendto(json.dumps([sequence, command]).encode(), address)
    # The lab uses one outstanding request per socket and increasing integer IDs.
    # A previous round can finish after its caller has timed out.
    timeout = sock.gettimeout()
    deadline = time.monotonic() + timeout if timeout else None
    try:
        while True:
            if deadline is not None:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("no matching reply")
                sock.settimeout(left)
            data, source = sock.recvfrom(2048)
            request_id, report = json.loads(data)
            if type(request_id) is int and type(sequence) is int and request_id < sequence:
                continue
            if (source != address or type(request_id) is not type(sequence)
                    or request_id != sequence):
                raise RuntimeError("unmatched reply")
            return None if lose_reply else report
    finally:
        sock.settimeout(timeout)


def run_writer(sock, address, command, output):
    """Run a single coordinator action in its own process."""
    sock.settimeout(1)
    try:
        output.send(exchange(sock, address, "child", command))
    except socket.timeout:
        output.send(None)
    finally:
        output.close()
        sock.close()


def explore():
    """Enumerate all orders of two promises, one east install and one decision."""
    counts = dict(orders=0, admitted=0, unsafe=0, unsafe_without_barrier=0,
                  unsafe_ignoring_pending=0)
    for order in permutations(("west", "east", "install", "decide")):
        counts["orders"] += 1
        reports = []
        accepted = order.index("install") < order.index("east")
        for name in order[:order.index("decide")]:
            if name in MEMBERS:
                reports.append(dict(ingress=name, epoch=2, owner="successor",
                                    members=list(MEMBERS), status="promised",
                                    pending=SIZE if name == "east" and accepted else 0))
        admitted = decide(reports) == "admit"
        overload = accepted and SIZE * 2 > FREE
        counts["admitted"] += admitted
        counts["unsafe"] += admitted and overload
        counts["unsafe_without_barrier"] += overload and not any(r["pending"] for r in reports)
        counts["unsafe_ignoring_pending"] += overload and len(reports) == 2
    return counts


if __name__ == "__main__":
    print(json.dumps(explore(), sort_keys=True))
