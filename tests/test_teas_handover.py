"""Recovery-capacity controls with real process exits."""
import multiprocessing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing

from dataclasses import replace
from verification.teas_handover import Evidence, handover, initialize, reserve, revalidate


def delayed_writer(path, ready, resume, results):
    ready.set()
    if not resume.wait(15):
        raise TimeoutError("successor did not resume writer")
    results.put(reserve(path, "late", ["A"], 1, generation=1))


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

    def reports(self, **changes):
        return {"A": replace(Evidence(2, "A", 7_125_100), **changes),
                "B": Evidence(2, "B", 7_000_100)}

    def test_delayed_writer_after_handover(self):
        ready, resume = self.ctx.Event(), self.ctx.Event()
        results = self.ctx.Queue()
        self.addCleanup(results.close)
        child = self.start(delayed_writer, ready, resume, results)
        self.assertTrue(ready.wait(15))
        self.assertTrue(handover(self.path, 1))
        self.assertFalse(handover(self.path, 1))
        self.assertEqual(reserve(self.path, "early", ["A"], 1, generation=2), "defer")
        self.assertEqual(revalidate(self.path, 2, self.reports()), "ready")
        resume.set()
        child.join(20)
        self.assertEqual(child.exitcode, 0)
        self.assertEqual(results.get(timeout=5), "fenced")
        self.assertEqual(revalidate(self.path, 1, {}), "fenced")
        self.assertEqual(self.snapshot(), ({"A": 2_500_000, "B": 2_375_000}, 0))

    def test_e05_e06_e07_e12_e13_invalid_evidence(self):
        self.assertTrue(handover(self.path, 1))
        for fault in ({"operation": "prior"}, {"generation": 1}, {"resource": "B"},
                      {"fenced": False}, {"pending_install": True}, {"elapsed_us": 1024},
                      {"continuous": False}, {"downstream": 11_000_000},
                      {"ingress_error": -1}, {"downstream": None}):
            with self.subTest(fault=fault):
                self.assertEqual(revalidate(self.path, 2, self.reports()), "ready")
                self.assertEqual(revalidate(self.path, 2, self.reports(**fault)), "defer")
                self.assertEqual(self.snapshot(), ({"A": 0, "B": 0}, 0))
        self.assertEqual(revalidate(self.path, 2, {"A": self.reports()["A"]}), "defer")

    def test_e10_e11_one_byte_and_reconciliation(self):
        self.assertTrue(handover(self.path, 1))
        uncertain = self.reports(downstream_error=101)
        self.assertEqual(revalidate(self.path, 2, uncertain), "ready")
        self.assertEqual(reserve(self.path, "new", ["A"], 2_500_000, generation=2), "defer")
        self.assertEqual(revalidate(self.path, 2, self.reports()), "ready")
        self.assertEqual(reserve(self.path, "new", ["A"], 2_500_000, generation=2), "admit")
        self.assertEqual(revalidate(self.path, 2, uncertain), "reconcile")
        self.assertEqual(self.snapshot(), ({"A": 0, "B": 0}, 1))

    def test_e15_successor_preserves_debits(self):
        self.crash("after-commit")
        self.assertTrue(handover(self.path, 1))
        for _ in range(2):
            self.assertEqual(revalidate(self.path, 2, self.reports()), "ready")
            self.assertEqual(reserve(self.path, "first", ["A"], 1_500_000, generation=2),
                             "replay")
            self.assertEqual(self.snapshot(), ({"A": 1_000_000, "B": 2_375_000}, 1))
