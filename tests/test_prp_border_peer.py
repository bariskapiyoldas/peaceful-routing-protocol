"""Two processes exchanging binary PRP messages via a deterministic test transport."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from prpd import trust
from prpd.engine import Interface, Router
from prpd.metrics import CLASSES

PEER = Path(__file__).resolve().parents[1] / "verification/prp_border_peer.mjs"


@unittest.skipUnless(shutil.which("node"), "Node.js needed for the second peer")
class PeerTests(unittest.TestCase):
    def exercise(self, local, remote, restart=False):
        queue = []
        link = Interface("border", b"Z"*32, 1000000, "peer", 1000)
        router = Router(1, 65001, [link], ["192.0.2.0/24"], boot=1,
                        send=lambda name, data: queue.append(data.hex()), install=lambda fib: None,
                        signing_key=trust.private_key(bytes(range(32))), directory=trust.Directory({}),
                        packet_version=local, random=lambda: 101, jitter=lambda: 0)
        def spawn(boot):
            child = subprocess.Popen(["node", str(PEER), str(remote), str(boot)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            self.addCleanup(child.stdout.close)
            self.addCleanup(child.stdin.close)
            self.addCleanup(child.wait, timeout=5)
            self.addCleanup(child.terminate)
            return child

        proc = spawn(1)

        def exchange(**args):
            print(json.dumps(args), file=proc.stdin, flush=True)
            return json.loads(proc.stdout.readline())

        def deliver(messages, now):
            for message in messages:
                router.receive("border", bytes.fromhex(message), "192.0.2.2", now)
            router.tick(now)

        def flush(now):
            state = exchange(rx=queue)
            queue.clear()
            deliver(state["packets"], now)
            return state

        router.tick(1)
        for i in range(5):
            state = flush(1.001 + i * 0.001)
        if local != remote:
            self.assertFalse(state["full"])
            self.assertNotEqual(link.state, "FULL")
            self.assertFalse(link.learned)
            return
        self.assertEqual(link.state, "FULL")
        self.assertTrue(state["full"] and state["learned"])
        self.assertGreater(link.routes_acked, 0)
        messages = exchange(count=160, revision=1)["packets"]
        if local == 3:
            self.assertEqual(len(messages), 3)
            deliver(messages[:0:-1], 1.01)
            self.assertFalse(link.learned)
        deliver(messages[:1], 1.03)
        self.assertEqual(len(link.learned), 160)
        for cls in CLASSES:
            self.assertEqual(len(router.fib[cls]), 160)
        if restart:
            delayed = exchange(count=161, revision=2)["packets"]
            if local == 3:
                deliver(delayed[:1], 1.031)
                self.assertTrue(router.assembly["border"].pending)
            queue.clear()
            proc.terminate()
            proc.wait(timeout=5)
            proc = spawn(2)
            deliver(exchange(start=True)["packets"], 1.032)
            self.assertFalse(link.learned)
            for cls in CLASSES:
                self.assertFalse(router.fib[cls])
            if local == 3:
                self.assertFalse(router.assembly["border"].pending)
            for i in range(4):
                state = flush(1.055 + i * 0.001)
            self.assertEqual(link.state, "FULL")
            self.assertTrue(state["full"] and state["learned"])
            self.assertEqual(link.peer_session, 9002)
            rejected = router.stats["rejected"]
            deliver(delayed, 1.065)
            self.assertEqual(router.stats["rejected"] - rejected, len(delayed))
            self.assertFalse(link.learned)
            deliver(exchange(count=80, revision=1)["packets"], 1.07)
            self.assertEqual(flush(1.071)["ack"], 1)
            deliver([], 1.18)
            for cls in CLASSES:
                self.assertEqual(len(router.fib[cls]), 80)
            return
        queue.clear()  # Deliberately lose the first acknowledgment.
        deliver(exchange(count=160, revision=1)["packets"], 1.04)
        self.assertEqual(flush(1.041)["ack"], 1)
        deliver(exchange(count=0, revision=2)["packets"], 1.06)
        self.assertEqual(flush(1.061)["ack"], 2)
        self.assertFalse(link.learned)
        deliver(exchange(count=160, revision=1)["packets"], 1.09)
        self.assertFalse(link.learned)
        for cls in CLASSES:
            self.assertFalse(router.fib[cls])

    def test_peer(self):
        for versions in ((2, 2), (3, 3), (2, 3), (3, 2)):
            with self.subTest(versions=versions):
                self.exercise(*versions)

    def test_remote_process_restart(self):
        for version in (2, 3):
            with self.subTest(version=version):
                self.exercise(version, version, restart=True)
