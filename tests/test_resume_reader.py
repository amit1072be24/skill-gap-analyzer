"""Run with:  python -m unittest discover tests"""
import tempfile
import unittest
from pathlib import Path

from core.resume_reader import split_sections, extract_contact, read_resume, parse_resume
from core.skill_extractor import extract_skills

SAMPLE = """Asha Verma
asha@example.com | 9876543210 | github.com/asha-v | linkedin.com/in/asha-v
PROFESSIONAL SUMMARY
A go-getter CS student.
EDUCATION
B.E. Computer Science, 2028
TECHNICAL SKILLS
Python, Java, C++, HTML5, REST APIs, MySQL
PROJECTS
Chat app using Node.js and MongoDB
INTERNSHIPS
Web intern: built dashboards with React
CERTIFICATIONS
AWS Cloud Practitioner
"""


class TestSkills(unittest.TestCase):
    def test_suffixes_and_aliases(self):
        found = extract_skills("HTML5, CSS3, REST APIs, Python3, ReactJS")
        for s in ["html", "css", "rest api", "python", "react", "javascript"]:
            self.assertIn(s, found)

    def test_cs_is_not_c(self):
        self.assertNotIn("c", extract_skills("Computer Science (CS) student"))


class TestSections(unittest.TestCase):
    def test_sections_detected(self):
        sec = split_sections(SAMPLE)
        for name in ["header", "summary", "education", "skills", "projects", "experience", "certifications"]:
            self.assertIn(name, sec)

    def test_contact(self):
        c = extract_contact(SAMPLE)
        self.assertEqual(c["email"], "asha@example.com")
        self.assertEqual(c["github"], "github.com/asha-v")


class TestFiles(unittest.TestCase):
    def test_txt_parse_and_go_fix(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.txt"
            p.write_text(SAMPLE, encoding="utf-8")
            result = parse_resume(p)
            self.assertNotIn("go", result["skills"])     # "go-getter" ignored
            self.assertIn("mongodb", result["skills_from_projects"])

    def test_bad_extension(self):
        with self.assertRaises(ValueError):
            read_resume("resume.png")


if __name__ == "__main__":
    unittest.main()