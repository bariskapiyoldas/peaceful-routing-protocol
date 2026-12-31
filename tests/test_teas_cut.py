import tempfile
import unittest
from itertools import permutations

from verification.teas_cut import Lab, decide, explore, run_writer
from verification.teas_queue import trial


class CutTests(unittest.TestCase):
    def lab(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        lab = Lab(directory.name).__enter__()
        self.addCleanup(lab.close)
        return lab

    def test_selective_partition(self):
        lab = self.lab()

        def command(writer, action, epoch):
            reader, sender = lab.ctx.Pipe(False)
            proc = lab.ctx.Process(target=run_writer, args=(
                lab.clients[writer], lab.nodes["east"][1], [action, epoch, writer], sender))
            proc.start()
            sender.close()
            try:
                with reader:
                    self.assertTrue(reader.poll(10))
                    result = reader.recv()
                proc.join(5)
                self.assertEqual(proc.exitcode, 0)
                return result
            finally:
                if proc.is_alive():
                    proc.kill()
                    proc.join()
                proc.close()

        west = lab.send("west")
        lab.isolated["east"].set()
        self.assertIsNone(command("successor", "promise", 2))
        self.assertEqual(decide([west]), "defer")
        self.assertEqual(command("prior", "install", 1)["status"], "accepted")
        lab.isolated["east"].clear()
        east = command("successor", "promise", 2)
        self.assertEqual(decide([west, east]), "defer")
        self.assertEqual(command("prior", "install", 1)["status"], "fenced")

    def test_partial_cut_and_lost_install_reply(self):
        lab = self.lab()
        west = lab.send("west")
        self.assertEqual(decide([west, west]), "defer")
        self.assertEqual(lab.send("west", "install", 1, "prior")["status"], "fenced")
        self.assertIsNone(lab.send("east", "install", 1, "prior", lose_reply=True))
        lab.stop("east")
        lab.start("east")
        east = lab.send("east")
        self.assertEqual(east["pending"], 1_500_000)
        self.assertEqual(decide([west, east]), "defer")

    def test_restart_and_rival(self):
        lab = self.lab()
        west = lab.send("west")
        lab.stop("west")
        lab.start("west")
        self.assertEqual(lab.send("west", writer="rival")["status"], "fenced")
        self.assertEqual(lab.send("west", "install", 1, "prior")["status"], "fenced")
        self.assertEqual(lab.send("west"), west)
        self.assertEqual(decide([west, lab.send("east")]), "admit")

    def test_conflicting_writers(self):
        lab = self.lab()
        west = lab.send("west")
        rival = lab.send("east", writer="rival")
        self.assertEqual(decide([west, rival]), "reconcile")
        self.assertEqual(decide([west, lab.send("east")]), "reconcile")

    def test_inconsistent_reports(self):
        lab = self.lab()
        west, east = lab.send("west"), lab.send("east")
        for change in (dict(epoch=1), dict(members=["west"]), dict(pending=-1),
                       dict(ingress="other"), dict(pending=1_500_000)):
            self.assertEqual(decide([west, east, dict(west, **change)]), "reconcile")

    def test_all_orders_on_loopback(self):
        admissions = unsafe = 0
        for order in permutations(("west", "east", "install", "decide")):
            with self.subTest(order=order), tempfile.TemporaryDirectory() as root, Lab(root) as lab:
                reports = []
                for event in order:
                    if event == "install":
                        prior = lab.send("east", "install", 1, "prior")
                        self.assertIn(prior["status"], ("accepted", "fenced"))
                    elif event == "decide":
                        decision = decide(reports)
                    else:
                        reports.append(lab.send(event))
                accepted = order.index("install") < order.index("east")
                self.assertEqual(prior["status"] == "accepted", accepted)
                full = max(order.index("west"), order.index("east")) < order.index("decide")
                self.assertEqual(decision, "admit" if full and not accepted else "defer")
                admissions += decision == "admit"
                unsafe += decision == "admit" and accepted
        self.assertEqual((admissions, unsafe), (5, 0))

    def test_missing_fields(self):
        self.assertEqual(decide([{}]), "reconcile")
        self.assertEqual(decide([None]), "reconcile")

    def test_order_controls(self):
        self.assertEqual(explore(), dict(orders=24, admitted=5, unsafe=0,
                                        unsafe_without_barrier=8,
                                        unsafe_ignoring_pending=3))

    def test_new_path_before_old_socket_drain(self):
        for size in (1, 8, 16, 32):
            result = trial(size)
            self.assertTrue(result["complete"])
            self.assertEqual(result["old_reads_after_switch"], size)

    def test_unobserved_sequence(self):
        self.assertEqual(trial(missing=3)["unconfirmed_bytes"], 1000)

    def test_equal_counts_cannot_prove_completion(self):
        normal, duplicate = trial(), trial(missing=3, duplicate=4)
        self.assertEqual(normal["old_reads_after_switch"], duplicate["old_reads_after_switch"])
        self.assertFalse(duplicate["complete"])
        self.assertEqual(duplicate["unique"], 15)
