"""Make a registered user an admin (or turn them back into a student).

    python promote.py --list                     show every account and its role
    python promote.py you@example.com            make this account an admin
    python promote.py you@example.com --remove   make this account a student again
"""
import sys

from app import create_app
from app.db import get_db


def set_role(app, email, role):
    """Return True if a user with this email exists and was updated."""
    with app.app_context():
        db = get_db()
        cur = db.execute("UPDATE users SET role = ? WHERE email = ?", (role, email.strip().lower()))
        db.commit()
        return cur.rowcount == 1


def list_users(app):
    """Return [(email, role), ...] for every account, oldest first."""
    with app.app_context():
        rows = get_db().execute("SELECT email, role FROM users ORDER BY id").fetchall()
        return [(r["email"], r["role"]) for r in rows]


if __name__ == "__main__":
    app = create_app()
    if "--list" in sys.argv:
        users = list_users(app)
        if not users:
            print("No accounts yet. Register on the website or run: python createadmin.py")
        for email, role in users:
            print(f"{email:40} {role}")
        sys.exit(0)

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    role = "student" if "--remove" in sys.argv else "admin"
    if set_role(app, args[0], role):
        print(f"{args[0].strip().lower()} is now: {role}")
    else:
        print(f"No account found with email '{args[0]}'.")
        print("Type the email exactly as registered. To see all accounts, run: python promote.py --list")
        sys.exit(1)