"""Run with:  python -m unittest discover tests

Checks that broken, empty, oversized and tricky files never crash the app and never leak details.
"""
import io
import os
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

import app as app_module
from app import UPLOAD_DIR, create_app
from core import resume_reader
from core.resume_reader import parse_text, read_resume
from tests.helpers import login, make_app, post, register

try:
    import reportlab  # noqa: F401
    from reportlab.pdfgen import canvas
    HAVE_REPORTLAB = True
except ImportError:                                  # PDF generation tests are skipped without it
    HAVE_REPORTLAB = False

GOOD = "TECHNICAL SKILLS\nPython, Java, SQL, Git, React.js, Node.js\n"


def upload(client, content, filename):
    return post(client, "/analyze", {"resume_file": (io.BytesIO(content), filename)},
                content_type="multipart/form-data")


class RobustnessCase(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.client = self.app.test_client()
        register(self.client)
        login(self.client)


class TestBadFiles(RobustnessCase):
    def test_corrupt_pdf(self):
        r = upload(self.client, b"this is not really a pdf", "resume.pdf")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"could not be read", r.data)

    def test_corrupt_docx(self):
        r = upload(self.client, b"this is not a zip file", "resume.docx")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"not a valid Word", r.data)

    def test_empty_file(self):
        r = upload(self.client, b"", "resume.txt")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"No text found", r.data)

    def test_blank_pasted_text(self):
        r = post(self.client, "/analyze", {"resume_text": "   \n  "})
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"upload a resume file or paste", r.data)

    def test_binary_file_with_txt_name_does_not_crash(self):
        r = upload(self.client, b"\x89PNG\r\n\x1a\n" + os.urandom(2000), "resume.txt")
        self.assertIn(r.status_code, (200, 400))

    def test_file_that_is_too_large(self):
        small = create_app({"TESTING": True, "SECRET_KEY": "k", "MAX_CONTENT_LENGTH": 2000,
                            "DATABASE": os.path.join(tempfile.mkdtemp(), "t.db")})
        client = small.test_client()
        register(client)
        login(client)
        r = upload(client, b"x" * 5000, "resume.txt")
        self.assertEqual(r.status_code, 413)
        self.assertIn(b"too large", r.data)

    def test_tricky_file_names(self):
        for name in ["../../evil.txt", "..\\..\\evil.txt", "resume.txt.exe", "résumé final.txt", "x" * 300 + ".txt"]:
            r = upload(self.client, GOOD.encode(), name)
            self.assertIn(r.status_code, (200, 400), name)

    def test_uploaded_files_are_always_deleted(self):
        before = set(os.listdir(UPLOAD_DIR))
        upload(self.client, GOOD.encode(), "good.txt")
        upload(self.client, b"not a pdf", "bad.pdf")
        upload(self.client, b"", "empty.txt")
        self.assertEqual(set(os.listdir(UPLOAD_DIR)), before)

    def test_unicode_resume(self):
        text = "TECHNICAL SKILLS\nपायथन, Python, 日本語, Java, SQL 😀\n"
        r = post(self.client, "/analyze", {"resume_text": text})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Best fit for your resume", r.data)

    def test_very_large_text_is_still_fast(self):
        started = time.time()
        result = parse_text("python java sql git react node.js docker aws " * 25000)
        self.assertLess(time.time() - started, 15)
        self.assertIn("python", result["skills"])


class TestFileLimits(unittest.TestCase):
    def test_docx_that_expands_too_much_is_refused(self):
        import docx
        path = Path(tempfile.mkdtemp()) / "big.docx"
        document = docx.Document()
        document.add_paragraph("Python " * 500)
        document.save(path)
        old = resume_reader.MAX_DOCX_UNCOMPRESSED
        resume_reader.MAX_DOCX_UNCOMPRESSED = 100
        self.addCleanup(setattr, resume_reader, "MAX_DOCX_UNCOMPRESSED", old)
        with self.assertRaises(ValueError) as ctx:
            read_resume(path)
        self.assertIn("too large", str(ctx.exception))

    def test_docx_with_skills_in_a_table_is_read(self):
        import docx
        path = Path(tempfile.mkdtemp()) / "table.docx"
        document = docx.Document()
        document.add_paragraph("Technical Skills")
        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Languages"
        table.rows[0].cells[1].text = "Python, SQL"
        document.save(path)
        skills = parse_text(read_resume(path))["skills"]
        self.assertIn("python", skills)
        self.assertIn("sql", skills)

    def test_zip_that_is_not_a_docx_is_refused(self):
        path = Path(tempfile.mkdtemp()) / "fake.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("notes.txt", "hello")
        # a zip is not automatically a Word file: python-docx must reject it, and we must not crash
        with self.assertRaises(Exception):
            read_resume(path)


@unittest.skipUnless(HAVE_REPORTLAB, "reportlab is not installed")
class TestPdfFiles(unittest.TestCase):
    def make_pdf(self, pages):
        path = Path(tempfile.mkdtemp()) / "r.pdf"
        c = canvas.Canvas(str(path))
        for text in pages:
            if text:
                c.drawString(72, 750, text)
            c.showPage()
        c.save()
        return path

    def test_pdf_without_text_gives_a_clear_message(self):
        with self.assertRaises(ValueError) as ctx:
            read_resume(self.make_pdf([""]))
        self.assertIn("No text found", str(ctx.exception))

    def test_only_the_first_pages_are_read(self):
        pages = ["Python developer"] + ["filler text"] * 11 + ["Kubernetes expert"]
        text = read_resume(self.make_pdf(pages))
        self.assertIn("Python", text)
        self.assertNotIn("Kubernetes", text)


class TestPolish(RobustnessCase):
    def test_home_page_has_sample_button_and_size_check(self):
        page = self.client.get("/")
        self.assertIn(b"Fill with a sample resume", page.data)
        self.assertIn(b"MAX_BYTES", page.data)

    def test_sample_resume_gives_a_good_result(self):
        from app.sample import SAMPLE_RESUME
        r = post(self.client, "/analyze", {"resume_text": SAMPLE_RESUME})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Print / save as PDF", r.data)
        self.assertIn(b"Resume score and ATS check", r.data)

    def test_server_error_page_hides_technical_details(self):
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        self.app.logger.disabled = True          # the deliberate error should not fill the test output

        def explode(_skills):
            raise RuntimeError("secret internal detail")
        old = app_module.analyze
        app_module.analyze = explode
        self.addCleanup(setattr, app_module, "analyze", old)
        r = post(self.client, "/analyze", {"resume_text": GOOD})
        self.assertEqual(r.status_code, 500)
        self.assertIn(b"Something went wrong", r.data)
        self.assertNotIn(b"secret internal detail", r.data)
        self.assertNotIn(b"Traceback", r.data)

    def test_unknown_page_gives_a_friendly_404(self):
        r = self.client.get("/no/such/page")
        self.assertEqual(r.status_code, 404)
        self.assertIn(b"Page not found", r.data)


if __name__ == "__main__":
    unittest.main()