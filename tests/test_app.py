"""Run with:  python -m unittest discover tests"""
import io
import unittest

from app import create_app

RESUME = """Asha Verma
asha@example.com
TECHNICAL SKILLS
Python, Java, SQL, React.js, Node.js, MongoDB, Git, Docker
PROJECTS
Chat app using Node.js and MongoDB
"""


class TestWebApp(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_home_page(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Analyse your resume", r.data)

    def test_pasted_text(self):
        r = self.client.post("/analyze", data={"resume_text": RESUME})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Best fit for your resume", r.data)

    def test_txt_upload(self):
        data = {"resume_file": (io.BytesIO(RESUME.encode()), "resume.txt")}
        r = self.client.post("/analyze", data=data, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"What to learn first", r.data)

    def test_empty_submission(self):
        r = self.client.post("/analyze", data={})
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"upload a resume file or paste", r.data)

    def test_wrong_file_type(self):
        data = {"resume_file": (io.BytesIO(b"x"), "photo.png")}
        r = self.client.post("/analyze", data=data, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"Unsupported file type", r.data)

    def test_text_without_skills(self):
        r = self.client.post("/analyze", data={"resume_text": "I like cooking and music."})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"No known skills found", r.data)

    def test_script_in_resume_is_escaped(self):
        r = self.client.post("/analyze", data={"resume_text": "<script>alert(1)</script> Python"})
        self.assertNotIn(b"<script>alert(1)</script>", r.data)


if __name__ == "__main__":
    unittest.main()