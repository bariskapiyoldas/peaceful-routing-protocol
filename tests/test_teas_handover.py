"""Recovery-capacity controls E09, E14, E15 with real process exits."""
import multiprocessing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing

from verification.teas_handover import initialize, reserve


def interrupt(path, phase):
    def checkpoint(current):
        if current == phase:
            os._exit(73)
    reserve(path, "first", ["A"], 1_500_000, checkpoint)


def compete(path, identifier, gate, results):
    gate.wait(timeout=15)
    results.put(reserve(path, identifier, ["A"], 1_500_000))


class HandoverTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "claims.db")
        initialize(self.path)
        self.ctx = multiprocessing.get_context("spawn")

    def snapshot(self):
        with closing(sqlite3.connect(self.path)) as db:
            return (dict(db.execute("SELECT * FROM resources")),
                    db.execute("SELECT count(*) FROM requests").fetchone()[0])

    def start(self, target, *args):
        child = self.ctx.Process(target=target, args=(self.path, *args))
        child.start()
        self.addCleanup(self.stop, child)
        return child

    @staticmethod
    def stop(child):
        if child.is_alive():
            child.kill()
        child.join(5)
        child.close()

    def crash(self, phase):
        child = self.start(interrupt, phase)
        child.join(20)
        self.assertEqual(child.exitcode, 73)

    def test_e09_concurrent_admission(self):
        gate = self.ctx.Barrier(2)
        results = self.ctx.Queue()
        self.addCleanup(results.close)
        children = [self.start(compete, op, gate, results) for op in ("one", "two")]
        for child in children:
            child.join(25)
            self.assertEqual(child.exitcode, 0)
        self.assertCountEqual([results.get(timeout=5) for _ in children], ["admit", "defer"])
        self.assertEqual(self.snapshot(), ({"A": 1_000_000, "B": 2_375_000}, 1))

    def test_e14_rollback_partial_debit(self):
        self.assertEqual(reserve(self.path, "both", ["A", "B"], 2_500_000), "defer")
        self.assertEqual(self.snapshot(), ({"A": 2_500_000, "B": 2_375_000}, 0))
        self.assertEqual(reserve(self.path, "fits", ["B", "A"], 2_375_000), "admit")
        self.assertEqual(self.snapshot(), ({"A": 125_000, "B": 0}, 1))

    def test_uncommitted_work_after_exit(self):
        for phase in ("after-debit", "before-commit"):
            with self.subTest(phase=phase):
                self.crash(phase)
                self.assertEqual(self.snapshot(), ({"A": 2_500_000, "B": 2_375_000}, 0))
        self.assertEqual(reserve(self.path, "first", ["A"], 1_500_000), "admit")

    def test_e15_lost_reply(self):
        self.crash("after-commit")
        self.assertEqual(reserve(self.path, "second", ["A"], 1_500_000), "defer")
        self.assertEqual(reserve(self.path, "first", ["A"], 1_500_000), "replay")
        self.assertEqual(reserve(self.path, "first", ["A"], 1_000_000), "conflict")
        self.assertEqual(reserve(self.path, "first", ["B"], 1_500_000), "conflict")
        self.assertEqual(self.snapshot(), ({"A": 1_000_000, "B": 2_375_000}, 1))
