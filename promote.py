"""Make a registered user an admin (or turn them back into a student).

    python promote.py you@example.com
    python promote.py you@example.com --remove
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


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    role = "student" if "--remove" in sys.argv else "admin"
    if set_role(create_app(), args[0], role):
        print(f"{args[0]} is now: {role}")
    else:
        print(f"No user found with email {args[0]}. Register on the website first.")
        sys.exit(1)