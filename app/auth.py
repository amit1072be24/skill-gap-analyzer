"""Register, log in and log out."""
import functools
import re
import sqlite3
import time

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .security import safe_next

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Used so a wrong email takes as long to check as a wrong password
DUMMY_HASH = generate_password_hash("not-a-real-password")

MAX_FAILS, WINDOW = 5, 300          # 5 wrong tries per 5 minutes
_FAILS = {}                          # (ip, email) -> list of timestamps


def _too_many_attempts(key) -> bool:
    now = time.time()
    recent = [t for t in _FAILS.get(key, []) if now - t < WINDOW]
    _FAILS[key] = recent
    return len(recent) >= MAX_FAILS


def _record_fail(key):
    if len(_FAILS) > 10000:
        _FAILS.clear()
    _FAILS.setdefault(key, []).append(time.time())


@bp.before_app_request
def load_user():
    g.user = None
    user_id = session.get("user_id")
    if user_id is not None:
        row = get_db().execute(
            "SELECT id, name, email, role, blocked FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            session.clear()
        elif row["blocked"]:
            session.clear()                      # blocked while logged in: logged out on the next click
            flash("Your account has been blocked. Please contact the administrator.", "error")
        else:
            g.user = dict(row)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "info")
            nxt = request.path if request.method == "GET" else None
            return redirect(url_for("auth.login", next=nxt))
        return view(*args, **kwargs)
    return wrapped


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        error = None
        if not 2 <= len(name) <= 60:
            error = "Name must be 2 to 60 characters."
        elif len(email) > 254 or not EMAIL_RE.match(email):
            error = "Please enter a valid email address."
        elif not 8 <= len(password) <= 128:
            error = "Password must be 8 to 128 characters."
        elif password.lower() == email:
            error = "Password must be different from your email."
        elif password != confirm:
            error = "Passwords do not match."

        if error is None:
            try:
                db = get_db()
                db.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                           (name, email, generate_password_hash(password)))
                db.commit()
            except sqlite3.IntegrityError:
                error = "An account with this email already exists. Try logging in."
            else:
                flash("Account created. Please log in.", "success")
                return redirect(url_for("auth.login"))
        return render_template("register.html", error=error, name=name, email=email), 400
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    nxt = request.values.get("next", "")
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        key = (request.remote_addr, email)

        if _too_many_attempts(key):
            return render_template("login.html", error="Too many failed attempts. "
                                   "Please wait a few minutes and try again.", email=email, next=nxt), 429

        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        password_ok = check_password_hash(user["password_hash"] if user else DUMMY_HASH, password)
        if user and password_ok and user["blocked"]:
            return render_template("login.html", email=email, next=nxt,
                                   error="This account has been blocked. Please contact the administrator."), 403
        if user and password_ok:
            _FAILS.pop(key, None)
            session.clear()                       # new session after login
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(safe_next(nxt))
        _record_fail(key)
        return render_template("login.html", error="Invalid email or password.",
                               email=email, next=nxt), 400
    return render_template("login.html", next=nxt)


@bp.post("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))