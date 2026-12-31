"""Check the rendered examples' inputs against the RFCXML and archived lab data."""
from fractions import Fraction as F
import json
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent


class ReviewExamples(unittest.TestCase):
    def test_admission_table(self):
        for revision in ("00", "01", "02"):
            with self.subTest(revision=revision):
                self.check_admission_table(revision)

    def check_admission_table(self, revision):
        document = ET.parse(HERE / f"draft-kapiyoldas-teas-recovery-capacity-{revision}.xml")
        table = document.find(".//section[@anchor='tests']//table")
        self.assertEqual(table.findtext("name"), "Admission with B = 57, N = 20, and C = 100")
        background, incoming, capacity = 95 - 38, 20, 100
        rows = table.findall("./tbody/tr")
        self.assertEqual(len(rows), 4)
        for row, residual in zip(rows, [38, 24, 23, 0]):
            evidence, total, choice = [cell.text for cell in row.findall("td")]
            self.assertEqual(evidence.split()[-1], str(residual) if residual else "zero")
            self.assertEqual(int(total), background + residual + incoming)
            self.assertEqual(choice, "Admit" if residual <= capacity - background - incoming else "Defer")

    def test_candidate_revision_metadata_and_scope(self):
        source = HERE / "draft-kapiyoldas-teas-recovery-capacity-02.xml"
        root = ET.parse(source).getroot()
        self.assertEqual(root.attrib["docName"], source.stem)
        self.assertEqual(root.attrib["category"], "info")
        self.assertEqual(root.findtext("./middle/section[@anchor='iana']/t"),
                         "This document has no IANA actions.")
        self.assertEqual(len(root.findall("./front/author")), 1)
        abstract = " ".join(root.find("./front/abstract").itertext())
        self.assertIn("no protocol extensions", abstract)
        text = " ".join(root.itertext())
        self.assertIn("Conditional recovery admission", text)
        self.assertIn("This document has no IANA actions.", text)

    def test_references_and_telemetry(self):
        doc = ET.parse(HERE / "draft-kapiyoldas-teas-recovery-capacity-02.xml")
        anchors = [node.attrib["anchor"] for node in doc.findall(".//*[@anchor]")]
        self.assertEqual(len(anchors), len(set(anchors)))
        targets = {node.attrib["target"] for node in doc.findall(".//xref")}
        self.assertFalse(targets - set(anchors))
        refs = {node.attrib["anchor"] for node in doc.findall(".//reference")}
        self.assertFalse(refs - targets)
        section = doc.find(".//section[@anchor='telemetry']")
        self.assertTrue({"RFC6241", "RFC8341", "RFC8641"} <=
                        {node.attrib["target"] for node in section.findall(".//xref")})

    def test_observation_window(self):
        root = ET.parse(HERE / "draft-kapiyoldas-teas-recovery-capacity-02.xml")
        section = root.find(".//section[@anchor='window-example']")
        prose = " ".join(section.itertext())
        # Integrate the saturating arrival trace in microseconds. One
        # Gbit/s for one microsecond is 125 bytes.
        remaining = 10_000_000 - 7_125_000
        end = F(remaining, 38 * 125)
        self.assertIn(f"{remaining:,} bytes", prose)

        def average(start, guard):
            stop = start + 1000
            old = max(0, min(end, stop) - start)
            new = max(0, stop - max(start, guard))
            return 57 + F(38 * old + 20 * new, 1000)

        def worst(guard):
            # Slopes change only as either edge crosses a rate change.
            return max(average(t - shift, guard)
                       for t in (end, guard) for shift in (0, 1000))

        self.assertEqual(average(0, 0), 100)
        self.assertEqual(average(-500, 0), 105)
        self.assertIn("105 Gbit/s", prose)
        threshold = F(27, 76)
        self.assertIn(str(threshold), prose)
        self.assertEqual(worst(1000 * threshold), 100)
        self.assertGreater(worst(355), 100)
        self.assertLessEqual(worst(356), 100)
        for guard in (355, 356):
            self.assertIn(f"{guard} microseconds", prose)

    def test_burst_and_start_uncertainty(self):
        root = ET.parse(HERE / "draft-kapiyoldas-teas-recovery-capacity-02.xml")
        prose = " ".join(root.find(".//section[@anchor='window-burst']").itertext())
        self.assertIn("min(40*y, 20*y + 1, 20)", prose)
        self.assertIn("431 microseconds", prose)
        # Microseconds and kilobits. Check every slope change in the
        # crossing-window envelope, including the peak and rolling cap.
        end = F(23000, 38)
        def worst(start):
            cuts = {F(0), F(1000), end, start, start+50, start+950}
            def total(t):
                y = max(0, t-start)
                return 57000 + 38*(1000-t) + min(23000, 38*t) + min(40*y, 20*y+1000, 20000)
            return max(total(t) for t in cuts if 0 <= t <= 1000)

        self.assertEqual(worst(end-200), 100000)
        for error in (0, 5, 25, 50):
            first = 406 + error
            self.assertGreater(worst(first-1-error), 100000)
            self.assertLessEqual(worst(first-error), 100000)
        self.assertGreater(worst(356), 100000)
        # A finite variable-rate witness. Inspect all sliding windows
        # by shifting each rate-change point onto each window edge.
        def replay(start):
            segments = [(start, start+50, 40), (start+50, start+201, 20)]
            def total(t):
                left = t-1000
                old = 38*max(0, min(t, end)-left)
                new = sum(rate*max(0, min(t,b)-max(left,a)) for a,b,rate in segments)
                return 57000 + old + new
            return max(total(e+offset) for e in (end,start,start+50,start+201)
                       for offset in (0,1000))
        self.assertEqual(replay(405), F(95000)+2000+20*(end-455))
        self.assertGreater(replay(405), 100000)
        self.assertLessEqual(replay(406), 100000)

    def test_delayed_residual_without_rolling_cap(self):
        # Move both finite traces together to any later 1 ms window.
        # Old sends its entire budget at 38 Gbit/s, new uses the burst
        # allowance then continues at 20 Gbit/s through the window.
        old = min(38*1000, 23000)
        new = 40*50 + 20*950
        self.assertEqual(57000 + old + new, 101000)
        self.assertEqual(57000 + old + min(new, 20000), 100000)

    def test_byte_controls(self):
        root = ET.parse(HERE / "draft-kapiyoldas-teas-recovery-capacity-02.xml")
        rows = root.findall(".//table[@anchor='byte-controls']/tbody/tr")
        expected = {r[0].text: r[2].text.split()[0].rstrip(".") for r in rows}
        self.assertEqual(list(expected), [f"E{i}" for i in range(10, 16)])
        budget = 100_000_000_000 // 8 // 1000
        background = 57_000_000_000 // 8 // 1000

        def margin(error=100, delay=1025, baseline=True, observed=7_125_100,
                   reserved=0, request=2_500_000):
            upper = 9_999_500 + 500
            lower = observed - error
            if not baseline or delay - 25 < 1000 or not 0 <= lower <= upper:
                return None
            return budget - background - (upper - lower) - reserved - request

        first = margin(request=1_500_000)
        self.assertEqual(first, 1_000_000)
        cases = {
            "E10": margin(),
            "E11": margin(error=101),
            "E12": margin(delay=1024),
            "E13": margin(baseline=False),
            "E14": min(margin(), margin(observed=7_000_000, error=0)),
            "E15": margin(reserved=1_500_000, request=1_500_000),
        }
        self.assertEqual(list(cases.values()), [0, -1, None, None, -125_000, -500_000])
        for case, remaining in cases.items():
            with self.subTest(case=case):
                admit = remaining is not None and remaining >= 0
                self.assertEqual(expected[case], "Admit" if admit else "Defer")

    def test_stored_negative_controls(self):
        runs = json.loads((HERE.parent / "results/v08-packets.json").read_text())
        self.assertEqual(len(runs), 12)
        controls = [run for run in runs if run["inject"]]
        self.assertEqual(len(controls), 3)
        for run in controls:
            self.assertEqual(len(run["steps"]), 1)
            move = run["steps"][0]
            self.assertNotEqual(move["old"], run["failed"])
            self.assertGreater(move["first_new_ms"], 0)
            self.assertEqual(move["missing"], 1)
            self.assertFalse(move["verified"])
            self.assertIsNone(move["drain_ms"])


if __name__ == "__main__":
    unittest.main()
