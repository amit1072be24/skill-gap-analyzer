"""Run with:  python -m unittest discover tests"""
import unittest

from core.matcher import analyze
from core.roadmap import build_roadmap


def names(plan):
    return [s["skill"] for s in plan["steps"]]


class TestRoadmap(unittest.TestCase):
    def test_empty_when_nothing_is_missing(self):
        plan = build_roadmap([])
        self.assertEqual(plan["steps"], [])
        self.assertEqual(plan["total_weeks"], 0)

    def test_prerequisite_comes_first_even_if_less_important(self):
        # react (weight 5) needs javascript (weight 1): javascript must still come first
        plan = build_roadmap([("react", 5, "High"), ("javascript", 1, "Low")])
        self.assertEqual(names(plan), ["javascript", "react"])

    def test_more_important_skill_comes_first_when_independent(self):
        plan = build_roadmap([("git", 2, "Low"), ("aws", 5, "High"), ("mongodb", 3, "Medium")])
        self.assertEqual(names(plan), ["aws", "mongodb", "git"])

    def test_weeks_follow_each_other_without_gaps(self):
        plan = build_roadmap([("sql", 4, "High"), ("git", 3, "Medium"), ("html", 2, "Low")])
        expected_start = 1
        for step in plan["steps"]:
            self.assertEqual(step["start_week"], expected_start)
            expected_start = step["end_week"] + 1
        self.assertEqual(plan["total_weeks"], expected_start - 1)
        self.assertEqual(plan["total_weeks"], sum(s["weeks"] for s in plan["steps"]))

    def test_unknown_skill_gets_default_weeks(self):
        plan = build_roadmap([("made-up-skill", 3, "Medium")])
        self.assertEqual(plan["steps"][0]["weeks"], 2)

    def test_every_company_type_gets_a_valid_roadmap(self):
        for r in analyze({"python"})["ranking"]:
            plan = build_roadmap(r["missing"])
            self.assertEqual(len(plan["steps"]), len(r["missing"]))


if __name__ == "__main__":
    unittest.main()