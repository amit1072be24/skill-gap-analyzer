"""Small security helpers: CSRF protection and safe redirects."""
import secrets
from urllib.parse import urlparse

from flask import abort, request, session


def csrf_token() -> str:
    """Random token stored in the session and placed in every form."""
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def check_csrf():
    """Reject any POST that does not carry the session's token."""
    if request.method == "POST":
        sent = request.form.get("_csrf", "").encode()
        expected = session.get("_csrf", "").encode()
        if not expected or not secrets.compare_digest(sent, expected):
            abort(400)


def safe_next(target, default="/"):
    """Only allow redirects to a path on this site (blocks open redirects)."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return default
    parts = urlparse(target)
    if parts.scheme or parts.netloc:
        return default
    return target