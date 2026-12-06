"""Part 4: Flask web app - upload a resume, see the match and skill gap."""
import uuid
from pathlib import Path

from flask import Flask, render_template, request
from werkzeug.utils import secure_filename

from core.matcher import analyze, suggestions
from core.resume_reader import SUPPORTED, parse_resume, parse_text

ROOT = Path(__file__).resolve().parent.parent
UPLOAD_DIR = ROOT / "uploads"
MAX_MB = 5


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024
    UPLOAD_DIR.mkdir(exist_ok=True)

    def show_error(message, status=400):
        return render_template("index.html", error=message), status

    def parse_upload(file):
        """Save the upload under a random name, analyse it, then delete it."""
        ext = Path(secure_filename(file.filename)).suffix.lower()
        if ext not in SUPPORTED:
            raise ValueError("Unsupported file type. Please upload a PDF, DOCX or TXT file.")
        path = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
        file.save(path)
        try:
            return parse_resume(path)
        finally:
            path.unlink(missing_ok=True)   # do not keep personal resumes on disk

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.post("/analyze")
    def analyze_resume():
        file = request.files.get("resume_file")
        pasted = request.form.get("resume_text", "").strip()
        try:
            if file and file.filename:
                parsed = parse_upload(file)
            elif pasted:
                parsed = parse_text(pasted)
            else:
                return show_error("Please upload a resume file or paste your resume text.")
        except ValueError as e:
            return show_error(str(e))
        except Exception:
            app.logger.exception("Could not read resume")
            return show_error("Sorry, this file could not be read. Try another file or paste the text.")

        result = analyze(parsed["skills"])
        plans = {r["company_type"]: suggestions(r["missing"]) for r in result["ranking"]}
        contact = parsed["contact"]
        checks = [
            ("Email", bool(contact["email"])), ("Phone", bool(contact["phone"])),
            ("GitHub", bool(contact["github"])), ("LinkedIn", bool(contact["linkedin"])),
        ]
        return render_template(
            "result.html", result=result, plans=plans, checks=checks,
            sections=[s for s in parsed["sections"] if s != "header"],
            skills_by_category=_group_by_category(parsed["skills"]),
            active=(result["best"] or result["ranking"][0])["company_type"],
        )

    @app.errorhandler(413)
    def too_large(_):
        return show_error(f"File is too large. Maximum size is {MAX_MB} MB.", 413)

    return app


def _group_by_category(skills: dict) -> dict:
    grouped = {}
    for skill, category in skills.items():
        grouped.setdefault(category, []).append(skill)
    return {c: sorted(v) for c, v in sorted(grouped.items())}