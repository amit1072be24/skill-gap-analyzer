"""Flask web app: upload a resume, see the match and skill gap, save your history."""
import os
import secrets
import uuid
from pathlib import Path

from flask import Flask, g, render_template, request
from werkzeug.utils import secure_filename

from core.matcher import analyze
from core.resume_reader import SUPPORTED, parse_resume, parse_text
from core.resume_score import score_resume

from . import admin, auth, db, history
from .auth import login_required
from .results import group_by_category, result_context, save_analysis
from .sample import SAMPLE_RESUME
from .security import check_csrf, csrf_token

ROOT = Path(__file__).resolve().parent.parent
UPLOAD_DIR = ROOT / "uploads"
MAX_MB = 5


def _load_secret_key(app) -> str:
    """Use SECRET_KEY from the environment, or create one and keep it in instance/."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    folder = Path(app.instance_path)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "secret_key"
    if path.exists():
        return path.read_text().strip()
    key = secrets.token_hex(32)
    path.write_text(key)
    return key


def create_app(config=None):
    app = Flask(__name__, instance_path=str(ROOT / "instance"))
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_MB * 1024 * 1024,
        DATABASE=str(Path(app.instance_path) / "skillgap.db"),
        DASHBOARD_MIN_STUDENTS=3,        # dashboard stays hidden until this many students have data
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("HTTPS_ONLY") == "1",   # set when deployed with https
    )
    if config:
        app.config.update(config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _load_secret_key(app)

    UPLOAD_DIR.mkdir(exist_ok=True)
    db.init_db(app)
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["sample_resume"] = SAMPLE_RESUME
    app.before_request(check_csrf)
    app.register_blueprint(auth.bp)
    app.register_blueprint(history.bp)
    app.register_blueprint(admin.bp)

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
    @login_required
    def analyze_resume():
        file = request.files.get("resume_file")
        pasted = request.form.get("resume_text", "").strip()
        try:
            if file and file.filename:
                source_name = secure_filename(file.filename)[:80] or "resume"
                parsed = parse_upload(file)
            elif pasted:
                source_name = "Pasted text"
                parsed = parse_text(pasted)
            else:
                return show_error("Please upload a resume file or paste your resume text.")
        except ValueError as e:
            return show_error(str(e))
        except Exception:
            app.logger.exception("Could not read resume")
            return show_error("Sorry, this file could not be read. Try another file or paste the text.")

        result = analyze(parsed["skills"])
        contact = parsed["contact"]
        checks = [("Email", bool(contact["email"])), ("Phone", bool(contact["phone"])),
                  ("GitHub", bool(contact["github"])), ("LinkedIn", bool(contact["linkedin"]))]
        sections = [s for s in parsed["sections"] if s != "header"]
        categories = group_by_category(parsed["skills"])
        resume_score = score_resume(parsed)

        saved = False
        if result["best"]:          # nothing useful to save when no skills were found
            save_analysis(g.user["id"], source_name, result, checks, sections, categories, resume_score)
            saved = True
        return render_template("result.html", saved=saved,
                               **result_context(result, checks, sections, categories, resume_score))

    @app.after_request
    def add_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if g.get("user") and request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"   # private pages are not cached
        return response

    @app.errorhandler(400)
    def bad_request(_):
        return show_error("Your session expired or the form was invalid. Please try again.", 400)

    @app.errorhandler(413)
    def too_large(_):
        return show_error(f"File is too large. Maximum size is {MAX_MB} MB.", 413)

    @app.errorhandler(403)
    def forbidden(_):
        return render_template("error.html", message="You do not have permission to open this page."), 403

    @app.errorhandler(500)
    def server_error(_):
        # The real error is logged for the developer; the visitor never sees technical details
        return render_template("error.html", message="Something went wrong on our side. Please try again."), 500

    @app.errorhandler(404)
    def not_found(_):
        return render_template("error.html", message="Page not found."), 404

    return app