"""Check the rendered examples' inputs against the RFCXML and archived lab data."""
from fractions import Fraction as F
import json
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent


class ReviewExamples(unittest.TestCase):
    def test_admission_table(self):
        for revision in ("00", "01"):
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
        source = HERE / "draft-kapiyoldas-teas-recovery-capacity-01.xml"
        root = ET.parse(source).getroot()
        self.assertEqual(root.attrib["docName"], source.stem)
        self.assertEqual(root.attrib["category"], "info")
        self.assertEqual(root.findtext("./middle/section[@anchor='iana']/t"), None)
        self.assertEqual(len(root.findall("./front/author")), 1)
        abstract = " ".join(root.find("./front/abstract").itertext())
        self.assertIn("no protocol extensions", abstract)
        text = " ".join(root.itertext())
        self.assertIn("Conditional recovery admission", text)
        self.assertIn("This document has no IANA actions.", text)

    def test_observation_window(self):
        root = ET.parse(HERE / "draft-kapiyoldas-teas-recovery-capacity-01.xml")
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
