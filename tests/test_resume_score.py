"""Run with:  python -m unittest discover tests"""
import unittest

from core.resume_reader import parse_text
from core.resume_score import score_resume

STRONG = """Asha Verma
asha@example.com | 9876543210 | github.com/asha-v | linkedin.com/in/asha-v
SUMMARY
Final year CSE student who builds full stack web applications.
EDUCATION
B.E. Computer Science, Chitkara University, 2028
TECHNICAL SKILLS
Python, Java, C++, SQL, JavaScript, React.js, Node.js, Express.js, MongoDB, MySQL, Git, Docker, AWS, Linux
PROJECTS
Chat App
- Built a real-time chat app using Node.js, Express.js, Socket.IO and MongoDB
- Deployed on AWS with Docker, serving 200+ users
- Implemented JWT authentication and REST APIs
Portfolio Site
- Designed a responsive site with React.js and Tailwind CSS
- Improved load time by 30% by optimizing images
INTERNSHIPS
Web Developer Intern
- Developed dashboards in React.js and integrated REST APIs
- Automated report generation with Python, reduced effort by 40%
- Collaborated with a team of 5 using Git and GitHub
CERTIFICATIONS
AWS Cloud Practitioner
ACHIEVEMENTS
Won a college hackathon
""" + "\n".join(f"- Worked on feature number {i} for the project and wrote notes about it" for i in range(12))

WEAK = "Rahul\nI am a hard working student and I like computers.\nSkills: Java\n"


class TestResumeScore(unittest.TestCase):
    def test_strong_resume_scores_high(self):
        result = score_resume(parse_text(STRONG))
        self.assertGreaterEqual(result["score"], 80)
        self.assertEqual(result["grade"], "Strong")

    def test_weak_resume_scores_low_and_gets_tips(self):
        result = score_resume(parse_text(WEAK))
        self.assertLess(result["score"], 40)
        self.assertEqual(len(result["top_tips"]), 3)

    def test_points_never_exceed_limits(self):
        for text in (STRONG, WEAK, "x"):
            result = score_resume(parse_text(text))
            self.assertTrue(all(0 <= c["points"] <= c["max"] for c in result["checks"]))
            self.assertEqual(sum(c["max"] for c in result["checks"]), 100)
            self.assertEqual(result["score"], sum(c["points"] for c in result["checks"]))
            self.assertLessEqual(result["score"], 100)

    def test_adding_contact_links_raises_the_score(self):
        before = score_resume(parse_text(WEAK))["score"]
        after = score_resume(parse_text(WEAK + "me@example.com github.com/rahul linkedin.com/in/rahul"))["score"]
        self.assertGreater(after, before)

    def test_tip_only_appears_for_lost_points(self):
        for c in score_resume(parse_text(STRONG))["checks"]:
            self.assertEqual(bool(c["tip"]), c["points"] < c["max"])


if __name__ == "__main__":
    unittest.main()