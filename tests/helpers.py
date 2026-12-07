"""Shared helpers for tests: a fresh app with its own empty database."""
import os
import tempfile

from app import auth, create_app

TOKEN = "test-token"


def make_app():
    auth._FAILS.clear()
    folder = tempfile.mkdtemp()
    return create_app({"TESTING": True, "SECRET_KEY": "test-secret",
                       "DATABASE": os.path.join(folder, "test.db")})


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