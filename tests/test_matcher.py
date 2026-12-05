"""Run with:  python -m unittest discover tests"""
import unittest

from core.matcher import analyze, match_company, load_json


class TestMatcher(unittest.TestCase):
    def test_full_match_is_100(self):
        companies = load_json("company_types.json")
        all_skills = set(companies["Startup"]["skills"])
        r = match_company("Startup", companies["Startup"], all_skills)
        self.assertEqual(r["score"], 100.0)
        self.assertEqual(r["missing"], [])

    def test_no_skills_is_zero_and_no_best(self):
        result = analyze(set())
        self.assertIsNone(result["best"])
        self.assertTrue(all(r["score"] == 0 for r in result["ranking"]))

    def test_data_skills_pick_data_ai(self):
        skills = {"python", "machine learning", "pandas", "numpy", "statistics", "sql"}
        self.assertEqual(analyze(skills)["best"]["company_type"], "Data/AI")

    def test_missing_sorted_by_importance(self):
        r = analyze({"python"})["ranking"][0]
        weights = [w for _, w, _ in r["missing"]]
        self.assertEqual(weights, sorted(weights, reverse=True))

    def test_every_required_skill_has_a_resource(self):
        resources = load_json("resources.json")
        for name, c in load_json("company_types.json").items():
            for skill in c["skills"]:
                self.assertIn(skill, resources, f"{skill} ({name}) has no learning resource")


if __name__ == "__main__":
    unittest.main()