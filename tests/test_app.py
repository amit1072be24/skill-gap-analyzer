"""Run with:  python -m unittest discover tests"""
import io
import unittest

from tests.helpers import login, make_app, post, register

RESUME = """Asha Verma
asha@example.com
TECHNICAL SKILLS
Python, Java, SQL, React.js, Node.js, MongoDB, Git, Docker
PROJECTS
Chat app using Node.js and MongoDB
"""


class TestWebApp(unittest.TestCase):
    def setUp(self):
        self.client = make_app().test_client()
        register(self.client)          # analysing needs an account
        login(self.client)

    def test_home_page(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Analyse your resume", r.data)

    def test_pasted_text(self):
        r = post(self.client, "/analyze", {"resume_text": RESUME})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Best fit for your resume", r.data)
        self.assertIn(b"Saved to your history", r.data)

    def test_txt_upload(self):
        r = post(self.client, "/analyze", {"resume_file": (io.BytesIO(RESUME.encode()), "resume.txt")},
                 content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Your learning roadmap", r.data)
        self.assertIn(b"Resume score and ATS check", r.data)

    def test_empty_submission(self):
        r = post(self.client, "/analyze", {})
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"upload a resume file or paste", r.data)

    def test_wrong_file_type(self):
        r = post(self.client, "/analyze", {"resume_file": (io.BytesIO(b"x"), "photo.png")},
                 content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"Unsupported file type", r.data)

    def test_text_without_skills(self):
        r = post(self.client, "/analyze", {"resume_text": "I like cooking and music."})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"No known skills found", r.data)

    def test_script_in_resume_is_escaped(self):
        r = post(self.client, "/analyze", {"resume_text": "<script>alert(1)</script> Python"})
        self.assertNotIn(b"<script>alert(1)</script>", r.data)

    def test_security_headers(self):
        r = self.client.get("/")
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")


if __name__ == "__main__":
    unittest.main()