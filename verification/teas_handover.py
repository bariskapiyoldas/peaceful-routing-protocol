"""Single-host reservation experiment for TEAS recovery capacity -02.

All amounts are bytes per sliding millisecond. The timing, fencing and
measurement preconditions are assumed to hold before the experiment starts.
"""
import json
import sqlite3
from contextlib import closing


def initialize(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE resources (name TEXT PRIMARY KEY, available INTEGER NOT NULL);
            CREATE TABLE requests (operation TEXT PRIMARY KEY, payload TEXT NOT NULL);
        """)
        for resource, observed in (("A", 7_125_000), ("B", 7_000_000)):
            remaining = 12_500_000 - 7_125_000 - (10_000_000 - observed)
            db.execute("INSERT INTO resources VALUES (?, ?)", (resource, remaining))


def reserve(path, operation, resources, amount, checkpoint=lambda phase: None):
    """Return an admission decision. A retry reuses the original operation ID."""
    names = sorted(set(resources))
    if not operation or not names or type(amount) is not int or amount <= 0:
        raise ValueError("invalid reservation")
    payload = json.dumps([names, amount])
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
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
