"""Guard the evidence and unchanged examples in the PRP-09 review candidate."""
import csv
from itertools import product
from pathlib import Path
from statistics import median
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def records(name):
    with (ROOT / "results" / name).open(newline="") as source:
        return list(csv.DictReader(source))


class Revision09Tests(unittest.TestCase):
    def test_revision_and_examples(self):
        old, new = [ET.parse(ROOT / "draft" / f"draft-kapiyoldas-prp-{n}.xml").getroot()
                    for n in ("08", "09")]
        self.assertEqual(new.get("docName"), "draft-kapiyoldas-prp-09")
        self.assertEqual(new.get("docName"), new.find("front/seriesInfo").get("value"))
        self.assertEqual(new.get("category"), "exp")
        self.assertEqual(new.get("submissionType"), "independent")
        path = ".//section[@anchor='vectors']/sourcecode"
        self.assertEqual(len(new.findall(path)), 3)
        self.assertEqual([x.text for x in old.findall(path)], [x.text for x in new.findall(path)])
        anchors = [x.get("anchor") for x in new.iter() if x.get("anchor")]
        self.assertEqual(len(anchors), len(set(anchors)))
        for link in new.iter("xref"):
            self.assertIn(link.get("target"), anchors)
        outcomes = new.findall(".//section[@anchor='hypotheses']/table[1]/tbody/tr")
        self.assertEqual(len(outcomes), 4)
        self.assertTrue(outcomes[-1].findall("td")[-1].text.startswith("Not supported."))

    def test_policy_evidence(self):
        rows = records("prp-policy-transfer.csv")
        self.assertEqual(len({(r["case"], r["extra_lag_s"]) for r in rows}), 12)
        self.assertEqual(len(rows), 12)
        delta = [int(r["prp_load_excess_mbit"]) - int(r["saturation_excess_mbit"]) for r in rows]
        self.assertEqual((sum(d < 0 for d in delta), sum(d > 0 for d in delta), delta.count(0)),
                         (3, 7, 2))
        for row in rows:
            self.assertEqual(len(row["prp_load"]), 120)
            self.assertEqual(row["prp_load"], row["ingress"])
            self.assertEqual(row["prp_load"], row["replay"])

    def test_exit_evidence(self):
        rows = records("prp-exit-lab.csv")
        modes = ("prp", "ospfd", "isisd", "ospfd-addpath", "isisd-addpath")
        self.assertEqual({(r["mode"], int(r["rep"])) for r in rows},
                         set(product(modes, range(10))))
        self.assertEqual(len(rows), 50)
        medians = {m: median(float(r["recovery_ms"]) for r in rows if r["mode"] == m)
                   for m in modes}
        self.assertEqual(round(medians["prp"]), 12)
        self.assertEqual({round(medians[m]) for m in ("ospfd", "isisd")}, {177})
        self.assertTrue(all(125.5 <= medians[m] < 127 for m in modes[3:]))

    def test_exit_timer_and_event_evidence(self):
        timers = records("prp-exit-timers.csv")
        events = records("prp-exit-events.csv")

        def middle(rows, **wanted):
            return median(float(r["recovery_ms"]) for r in rows
                          if all(r[k] == v for k, v in wanted.items()))

        fast = "bgp-and-zebra-wait-0"
        for mode in ("ospfd-addpath", "isisd-addpath"):
            self.assertTrue(6 <= middle(timers, frr=fast, mode=mode) <= 7.5)
            self.assertTrue(297 <= middle(events, frr="stock", event="silent-exit", mode=mode) < 301)
            self.assertTrue(182 <= middle(events, frr=fast, event="silent-exit", mode=mode) < 185)
        self.assertEqual(round(middle(events, event="silent-exit", mode="prp")), 175)
        self.assertEqual(round(middle(events, frr=fast, event="internal-link", mode="ospfd-addpath")), 4)
        self.assertEqual(round(middle(events, event="internal-link", mode="prp")), 4)
        self.assertEqual(round(middle(events, frr=fast, event="internal-link", mode="isisd-addpath")), 124)

    def test_ordering_evidence(self):
        rows = records("prp-ordered-fib.csv")
        expected = set(product(("maintenance", "failure"),
                               ("none", "local_delay", "ordered", "ordered_and_delay"),
                               range(1, 13)))
        for row in rows:
            expected.remove((row["scenario"], row["arm"], int(row["seed"])))
            self.assertEqual(int(row["stale"]), 0)
        self.assertFalse(expected)
        for scenario, absent, ranked in (("maintenance", 21, 0), ("failure", 2120, 10098)):
            for arm, loops, missing in (("none", 2003, absent), ("local_delay", 994, absent),
                                        ("ordered", 0, ranked)):
                group = [r for r in rows if r["scenario"] == scenario and r["arm"] == arm]
                self.assertEqual(sum(int(r["loops"]) for r in group), loops)
                self.assertEqual(sum(int(r["unreachable"]) for r in group), missing)
