"""Shared helpers for tests: a fresh app with its own empty database."""
import os
import shutil
import tempfile
from pathlib import Path

from app import auth, create_app
from core import matcher, skill_extractor

TOKEN = "test-token"


def make_app():
    auth._FAILS.clear()
    folder = tempfile.mkdtemp()
    return create_app({"TESTING": True, "SECRET_KEY": "test-secret",
                       "DATABASE": os.path.join(folder, "test.db")})


def isolate_data(case):
    """Give a test its own copy of the data/ folder so admin edits never touch the real files."""
    folder = Path(tempfile.mkdtemp()) / "data"
    shutil.copytree(matcher.DATA, folder)
    old = matcher.DATA, skill_extractor.DATA
    matcher.DATA = skill_extractor.DATA = folder

    def restore():
        matcher.DATA, skill_extractor.DATA = old
    case.addCleanup(restore)
    return folder


def post(client, url, data=None, **kwargs):
    """POST with a valid CSRF token (set in the session before sending)."""
    with client.session_transaction() as s:
        s["_csrf"] = TOKEN
    payload = dict(data or {})
    payload.setdefault("_csrf", TOKEN)
    return client.post(url, data=payload, **kwargs)


def register(client, name="Asha", email="asha@example.com", password="StrongPass1"):
    return post(client, "/register", {"name": name, "email": email,
                                      "password": password, "confirm": password})


def login(client, email="asha@example.com", password="StrongPass1", **extra):
    return post(client, "/login", {"email": email, "password": password, **extra})