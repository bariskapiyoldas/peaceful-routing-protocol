"""Single-host reservation experiment for TEAS recovery capacity -02.

All amounts are bytes per sliding millisecond. A single logical writer
per generation and a shared, durable SQLite file are assumed.
"""
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass


@dataclass(frozen=True)
class Evidence:
    generation: int
    resource: str
    downstream: int
    operation: str = "move-1"
    injected: int = 9_999_500
    ingress_error: int = 500
    downstream_error: int = 100
    continuous: bool = True
    fenced: bool = True
    pending_install: bool = False
    elapsed_us: int = 1025
    early_us: int = 25

    def headroom(self, generation, resource):
        """Return a byte bound for this fixed experiment, or None if unusable."""
        counts = (self.injected, self.ingress_error, self.downstream,
                  self.downstream_error, self.elapsed_us, self.early_us)
        if (self.operation != "move-1" or self.resource != resource
                or self.generation != generation or self.continuous is not True
                or self.fenced is not True or self.pending_install is not False
                or any(type(n) is not int or n < 0 for n in counts)
                or self.elapsed_us - self.early_us < 1000):
            return None
        upper = self.injected + self.ingress_error
        lower = self.downstream - self.downstream_error
        if not 0 <= lower <= upper:
            return None
        return 12_500_000 - 7_125_000 - (upper - lower)


def handover(path, expected):
    """Fence the old generation and block new spending until revalidation."""
    with closing(sqlite3.connect(path)) as db, db:
        changed = db.execute(
            "UPDATE authority SET generation=generation+1 WHERE generation=?", (expected,))
        if changed.rowcount != 1:
            return False
        db.execute("UPDATE resources SET available=0")
        return True


def revalidate(path, generation, reports):
    """Rebuild both budgets atomically, retaining all committed reservations."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT generation FROM authority").fetchone() != (generation,):
            return "fenced"
        db.execute("UPDATE resources SET available=0")
        if set(reports) != {"A", "B"}:
            return "defer"
        balances = {}
        for name in ("A", "B"):
            report = reports[name]
            if not isinstance(report, Evidence):
                return "defer"
            bound = report.headroom(generation, name)
            if bound is None:
                return "defer"
            balances[name] = bound
        for payload, in db.execute("SELECT payload FROM requests"):
            names, amount = json.loads(payload)
            for name in names:
                balances[name] -= amount
        if min(balances.values()) < 0:
            return "reconcile"
        db.executemany("UPDATE resources SET available=? WHERE name=?",
                       [(amount, name) for name, amount in balances.items()])
        return "ready"


def initialize(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE authority (generation INTEGER NOT NULL);
            INSERT INTO authority VALUES (1);
            CREATE TABLE resources (name TEXT PRIMARY KEY, available INTEGER NOT NULL);
            CREATE TABLE requests (operation TEXT PRIMARY KEY, payload TEXT NOT NULL);
        """)
        for resource, observed in (("A", 7_125_000), ("B", 7_000_000)):
            remaining = 12_500_000 - 7_125_000 - (10_000_000 - observed)
            db.execute("INSERT INTO resources VALUES (?, ?)", (resource, remaining))


def reserve(path, operation, resources, amount, checkpoint=lambda phase: None, *, generation=1):
    """Return an admission decision. A retry reuses the original operation ID."""
    names = sorted(set(resources))
    if not operation or not names or type(amount) is not int or amount <= 0:
        raise ValueError("invalid reservation")
    payload = json.dumps([names, amount])
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT generation FROM authority").fetchone() != (generation,):
            return "fenced"
        previous = db.execute("SELECT payload FROM requests WHERE operation=?",
                              (operation,)).fetchone()
        if previous:
            return "replay" if previous[0] == payload else "conflict"
        for name in names:
            changed = db.execute(
                "UPDATE resources SET available=available-? WHERE name=? AND available>=?",
                (amount, name, amount))
            if changed.rowcount != 1:
                db.rollback()
                return "defer"
            checkpoint("after-debit")
        db.execute("INSERT INTO requests VALUES (?, ?)", (operation, payload))
        checkpoint("before-commit")
        db.commit()
        checkpoint("after-commit")
        return "admit"
