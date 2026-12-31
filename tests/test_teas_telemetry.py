import unittest
from dataclasses import replace

from verification.teas_telemetry import diagnostic_delta, parse_reply

SAMPLE = """<rpc-reply xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="7">
<data><interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">
<interface><name>eth1</name><statistics>
<discontinuity-time>2026-12-31T10:00:00Z</discontinuity-time>
<in-octets>7125000</in-octets><out-octets>10000000</out-octets>
</statistics></interface></interfaces></data></rpc-reply>"""


def read(sample=SAMPLE, direction="in"):
    return parse_reply(sample, device="east", interface="eth1", direction=direction,
                       message_id="7")


class CounterTests(unittest.TestCase):
    def test_continuous_and_zero_delta(self):
        self.assertEqual(read(direction="out").octets, 10_000_000)
        self.assertEqual(diagnostic_delta(read(), read()), 0)
        self.assertEqual(diagnostic_delta(read(), read(SAMPLE.replace("7125000", "7125100"))), 100)

    def test_discontinuity_even_if_counter_increases(self):
        newer = SAMPLE.replace("10:00:00", "10:01:00").replace("7125000", "9000000")
        with self.assertRaises(ValueError):
            diagnostic_delta(read(), read(newer))

    def test_scope_and_wrap(self):
        for change in (dict(device="west"), dict(interface="eth2"), dict(direction="out"),
                       dict(octets=0)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                diagnostic_delta(read(), replace(read(), **change))

    def test_incomplete_reply(self):
        for sample in (SAMPLE.replace("eth1", "eth0"), SAMPLE.replace('id="7"', 'id="9"'),
                       SAMPLE.replace("<data>", "<rpc-error/><data>"),
                       SAMPLE.replace("in-octets", "unknown"),
                       SAMPLE.replace("discontinuity-time", "unknown"),
                       SAMPLE.replace("</statistics>", "<in-octets>0</in-octets></statistics>"),
                       SAMPLE.replace("ietf-interfaces", "other"), SAMPLE[:-10]):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                read(sample)

    def test_bounds(self):
        self.assertEqual(read(SAMPLE.replace("7125000", str(2**64-1))).octets, 2**64-1)
        for invalid in ("-1", "NaN", str(2**64), "1.5", ""):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                read(SAMPLE.replace("7125000", invalid))
