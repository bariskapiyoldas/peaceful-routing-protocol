import tempfile
import unittest
from pathlib import Path

import commit as c
from protocol import encode, stress
from recovery import search
from transport import Endpoint, seal, unseal, store, read_state


class TestTransport(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.secret=bytes(range(32))
        self.path=self.root/'ingress-1.json'
        store(self.path,c.ingress(1,stress(0)[2]))
        self.restart()
        self.epoch=(1,11)
        self.cmd=('COMMIT',self.epoch,0,(1,9),5,6)

    def restart(self):
        self.endpoint=Endpoint(self.root,1,'session',self.secret)
        self.endpoint.binding='view'
        self.endpoint.proposal=dict(failed=7, **search(*stress(0),7))

    def packet(self,msg,token='view'):
        return seal(self.secret,b'PRP/exec/request/',encode(['session',1,token,msg]))

    def prepare(self):
        raw=self.packet(('PREPARE',self.epoch))
        self.assertIsNotNone(self.endpoint.accept(raw))

    def test_wrong_key_and_direction(self):
        raw=self.packet(('PREPARE',self.epoch))
        self.assertIsNone(unseal(bytes(32),b'PRP/exec/request/',raw))
        self.assertIsNone(unseal(self.secret,b'PRP/exec/reply/',raw))

    def test_unsigned_truncated_and_modified(self):
        raw=self.packet(('PREPARE',self.epoch))
        for bad in [raw[32:],raw[:-1],raw[:-1]+b'!',raw+bytes(4096)]:
            self.assertIsNone(self.endpoint.accept(bad))
        self.assertEqual(read_state(self.path).promised,(0,0))

    def test_stale_view(self):
        self.assertIsNone(self.endpoint.accept(self.packet(('PREPARE',self.epoch),'previous')))
        self.assertEqual(read_state(self.path).promised,(0,0))

    def test_restart_mid_step(self):
        self.prepare()
        raw=self.packet(self.cmd)
        self.assertIsNone(self.endpoint.accept(raw))
        self.restart()
        self.assertEqual(self.endpoint.s.draining,(((1,9),5),))
        self.assertIsNone(self.endpoint.accept(raw))
        self.assertIsNotNone(self.endpoint.accept(self.packet(('LAB_DRAIN',*self.cmd[1:]))))
        self.restart()
        self.assertIsNotNone(self.endpoint.accept(raw))
        self.assertFalse(read_state(self.path).draining)

    def test_superseded_command(self):
        self.prepare()
        self.endpoint.accept(self.packet(('PREPARE',(2,11))))
        self.restart()
        self.assertIsNone(self.endpoint.accept(self.packet(self.cmd)))
        self.assertEqual(read_state(self.path).applied,-1)

    def test_wrong_step(self):
        self.prepare()
        self.endpoint.accept(self.packet((*self.cmd[:-1],7)))
        self.assertEqual(read_state(self.path).applied,-1)

    def test_old_drain(self):
        self.prepare()
        self.endpoint.accept(self.packet(self.cmd))
        self.endpoint.accept(self.packet(('LAB_DRAIN',self.epoch,1,(1,9),5,6)))
        self.assertTrue(read_state(self.path).draining)

    def test_epoch_cross_plan(self):
        from verify_epoch import witness
        self.assertEqual(witness(),(70,110))

    def test_binding_persisted(self):
        self.prepare()
        self.restart()
        self.endpoint.binding='other'
        self.assertIsNone(self.endpoint.accept(self.packet(self.cmd,'other')))
        self.assertEqual(read_state(self.path).applied,-1)

    def test_no_takeover_during_drain(self):
        self.prepare()
        self.endpoint.accept(self.packet(self.cmd))
        self.assertIsNone(self.endpoint.accept(self.packet(('PREPARE',(2,11)))))
        self.assertEqual(read_state(self.path).promised,self.epoch)

    def test_packet_mode_rejects_synthetic_drain(self):
        self.prepare()
        self.endpoint.drain_kind='RX_DRAIN'
        self.endpoint.accept(self.packet(self.cmd))
        self.assertIsNone(self.endpoint.accept(self.packet(('LAB_DRAIN',*self.cmd[1:]))))
        self.assertTrue(read_state(self.path).draining)
        self.assertIsNotNone(self.endpoint.accept(self.packet(('RX_DRAIN',*self.cmd[1:]))))
