import unittest

import commit as c
from protocol import stress
from sim import I
from verify_commit import EPOCHS, explore

FLOW = (1, 9)


class TestCommit(unittest.TestCase):
    def setUp(self):
        _, _, self.current = stress(0)
        self.old = self.current[FLOW]
        self.new = 6 if self.old != 6 else 5
        self.s, _ = c.on_prepare(c.ingress(1, self.current), (1, 5))

    def commit(self, s, epoch=(1, 5), index=0):
        return c.on_commit(s, epoch, index, FLOW, self.old, self.new)

    def test_stale_epoch_is_fenced(self):
        s, _ = c.on_prepare(self.s, (2, 8))
        self.assertEqual(self.commit(s), (s, None))
        self.assertEqual(c.on_prepare(s, (1, 5)), (s, None))

    def test_done_only_after_drain(self):
        s, reply = self.commit(self.s)
        self.assertIsNone(reply)
        self.assertEqual(self.commit(s), (s, None))        # retransmission
        s, reply = c.on_drained(s)
        self.assertEqual(reply, ('DONE', (1, 5), 0))
        self.assertEqual(self.commit(s), (s, reply))       # lost DONE

    def test_all_ingresses_required(self):
        promises = [c.on_prepare(c.ingress(i, self.current), (1, 5))[1] for i in I]
        self.assertIsNotNone(c.view(promises, 7))
        self.assertIsNone(c.view(promises[1:], 7))

    def test_draining_flow_blocks_new_epoch(self):
        s, _ = self.commit(self.s)
        promises = [c.on_prepare(s, (2, 8))[1]]
        promises += [c.on_prepare(c.ingress(i, self.current), (2, 8))[1] for i in I[1:]]
        self.assertIsNone(c.view(promises, 7))

    def test_every_interleaving(self):
        self.assertTrue(explore(0, 7, epochs=EPOCHS[:2])['safe'])

    def test_checker_catches_early_advance(self):
        self.assertFalse(explore(0, 7, 'no_drain_wait', EPOCHS[:2])['safe'])
