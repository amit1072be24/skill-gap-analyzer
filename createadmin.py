"""Create a separate owner/admin account directly on the server.

    python createadmin.py

You are asked for a name, an email and a password. The account is created with the
admin role straight away, so it never has to be registered on the website. Students
keep using normal accounts; only this account can open the admin panel.
"""
import getpass
import sqlite3
import sys

from werkzeug.security import generate_password_hash

from app import create_app
from app.auth import EMAIL_RE
from app.db import get_db


def create_admin(app, name, email, password):
    """Create an admin user. Raises ValueError with a clear message if something is wrong."""
    name, email = name.strip(), email.strip().lower()
    if not 2 <= len(name) <= 60:
        raise ValueError("Name must be 2 to 60 characters.")
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise ValueError("Please enter a valid email address.")
    if not 8 <= len(password) <= 128:
        raise ValueError("Password must be 8 to 128 characters.")
    if password.lower() == email:
        raise ValueError("Password must be different from the email.")
    with app.app_context():
        db = get_db()
        try:
            db.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
                       (name, email, generate_password_hash(password)))
            db.commit()
        except sqlite3.IntegrityError:
            raise ValueError("An account with this email already exists. "
                             "To upgrade it, use: python promote.py " + email) from None


if __name__ == "__main__":
    print("Create the owner/admin account (use a different email from your student account).")
    name = input("Name: ")
    email = input("Email: ")
    password = getpass.getpass("Password (nothing shows while you type): ")
    if password != getpass.getpass("Confirm password: "):
        print("Passwords do not match.")
        sys.exit(1)
    try:
        create_admin(create_app(), name, email, password)
    except ValueError as e:
        print(f"Could not create the account: {e}")
        sys.exit(1)
    print(f"Admin account created for {email.strip().lower()}. Log in on the website to use it.")