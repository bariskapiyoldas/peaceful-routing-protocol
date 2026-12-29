import unittest
from forwarding import Forwarding, MissingEvidence
from protocol import stress


class TestForwarding(unittest.TestCase):
    def setup_lab(self,inject=False):
        data=Forwarding(stress(0)[2],delay_ms=12,inject=inject)
        self.addCleanup(data.close)
        data.fail(7)
        return data

    def test_old_sequence_complete(self):
        data=self.setup_lab()
        data.switch((1,9),5,6)
        step=data.steps[0]
        self.assertEqual(step['required'],step['last_old']+1)
        self.assertEqual(step['missing'],0)
        self.assertGreaterEqual(step['drain_ms'],12)
        self.assertIsNotNone(step['first_new_ms'])

    def test_new_delivery_cannot_clear_hole(self):
        data=self.setup_lab(True)
        with self.assertRaises(MissingEvidence):
            data.switch((1,9),5,6,timeout=.25)
        step=data.steps[0]
        self.assertEqual(step['missing'],1)
        self.assertIsNotNone(step['first_new_ms'])
        self.assertFalse(step['verified'])

    def test_failed_transit_requires_new_delivery(self):
        data=self.setup_lab()
        data.switch((2,10),7,6)
        self.assertIsNone(data.steps[0]['drain_ms'])
        self.assertGreater(data.steps[0]['first_new_ms'],0)

    def test_invalid_transition(self):
        data=self.setup_lab()
        for old,new in [(5,5),(5,7),(6,5)]:
            with self.assertRaises(ValueError):
                data.switch((1,9),old,new)
        self.assertEqual(data.steps,[])

    def test_all_streams_accounted(self):
        data=self.setup_lab()
        report=data.finish()
        self.assertEqual(len(report['flows']),12)
        for row in report['flows']:
            self.assertEqual(row['sent'],row['received']+row['lost_failed']+row['lost_other'])
