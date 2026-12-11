"""Run with:  python -m unittest discover tests

Checks the skill extractor against 11 different resumes in tests/samples
(messy layouts, spelling variations, and one resume full of tricky words).
For each resume, expected.json lists skills that MUST be found and skills that must NOT be.
"""
import json
import unittest
from pathlib import Path

from core.resume_reader import parse_text

SAMPLES = Path(__file__).resolve().parent / "samples"
EXPECTED = json.loads((SAMPLES / "expected.json").read_text(encoding="utf-8"))


class TestSampleResumes(unittest.TestCase):
    def parse(self, name):
        return parse_text((SAMPLES / name).read_text(encoding="utf-8"))

    def test_every_sample_file_has_expectations(self):
        files = {p.name for p in SAMPLES.glob("*.txt")}
        self.assertEqual(files, set(EXPECTED))
        self.assertGreaterEqual(len(files), 10)

    def test_expected_skills_are_found_and_wrong_ones_are_not(self):
        for name, expect in EXPECTED.items():
            with self.subTest(resume=name):
                found = set(self.parse(name)["skills"])
                self.assertEqual(sorted(set(expect["must"]) - found), [], "skills that were missed")
                self.assertEqual(sorted(set(expect["must_not"]) & found), [], "skills found by mistake")

    def test_sections_are_detected(self):
        for name, expect in EXPECTED.items():
            for section in expect.get("sections", []):
                with self.subTest(resume=name, section=section):
                    self.assertIn(section, self.parse(name)["sections"])

    def test_contact_details_are_detected(self):
        for name, expect in EXPECTED.items():
            contact = self.parse(name)["contact"]
            for key in expect.get("contact", []):
                with self.subTest(resume=name, contact=key):
                    self.assertTrue(contact[key])

    def test_overall_accuracy_summary(self):
        wanted = hits = checked = wrong = 0
        for name, expect in EXPECTED.items():
            found = set(self.parse(name)["skills"])
            wanted += len(expect["must"])
            hits += len(set(expect["must"]) & found)
            checked += len(expect["must_not"])
            wrong += len(set(expect["must_not"]) & found)
        self.assertEqual(hits, wanted)          # every expected skill found
        self.assertEqual(wrong, 0)              # no forbidden skill found
        print(f"\n[samples] found {hits}/{wanted} expected skills, "
              f"{wrong}/{checked} forbidden skills wrongly found")


if __name__ == "__main__":
    unittest.main()