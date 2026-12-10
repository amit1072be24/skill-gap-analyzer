"""Create (or remove) fake demo students so the placement dashboard has data to show.

    python demodata.py            add 24 demo students
    python demodata.py --remove   delete all demo students
Demo students use emails ending in @demo.local and cannot be logged into.
"""
import random
import secrets
import sys

from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db
from app.results import group_by_category, save_analysis
from core.matcher import analyze
from core.resume_reader import parse_text
from core.resume_score import score_resume

DEMO_LIKE = "%@demo.local"
FIRST = ["Aarav", "Diya", "Rohan", "Ananya", "Kabir", "Meera", "Vikram", "Isha", "Arjun", "Neha",
         "Aditya", "Priya", "Karan", "Sneha", "Rahul", "Pooja"]
LAST = ["Sharma", "Verma", "Thakur", "Gupta", "Singh", "Mehta", "Kapoor", "Joshi", "Patel", "Nair"]
POOLS = {
    "web": ["html", "css", "javascript", "react", "node.js", "express.js", "mongodb", "rest api",
            "git", "github", "redux", "tailwind css", "docker"],
    "service": ["java", "sql", "mysql", "oop", "dbms", "html", "css", "python", "communication",
                "teamwork", "aptitude"],
    "data": ["python", "pandas", "numpy", "machine learning", "statistics", "sql",
             "data visualization", "deep learning", "tensorflow"],
    "security": ["networking", "linux", "python", "ethical hacking", "cryptography", "wireshark",
                 "burp suite", "git"],
    "devops": ["linux", "docker", "aws", "git", "github", "ci/cd", "python", "kubernetes", "networking"],
    "product": ["c++", "java", "python", "dsa", "algorithms", "oop", "dbms", "operating system",
                "system design", "competitive programming", "problem solving"],
}


def _resume_text(rng, name, email, skills):
    lines = [name, email]
    if rng.random() < 0.8:
        lines.append("98765%05d" % rng.randint(0, 99999))
    if rng.random() < 0.6:
        lines.append("github.com/" + name.lower().replace(" ", ""))
    if rng.random() < 0.5:
        lines.append("linkedin.com/in/" + name.lower().replace(" ", "-"))
    if rng.random() < 0.5:
        lines += ["SUMMARY", "Computer science student who enjoys building software."]
    lines += ["EDUCATION", "B.E. Computer Science, 2028", "TECHNICAL SKILLS", ", ".join(skills)]
    if rng.random() < 0.8:
        lines.append("PROJECTS")
        for _ in range(rng.randint(1, 3)):
            used = rng.sample(skills, k=min(len(skills), rng.randint(2, 4)))
            lines.append(f"- Built a project using {', '.join(used)} for 100+ users")
    if rng.random() < 0.4:
        lines += ["INTERNSHIPS", f"- Developed features using {rng.choice(skills)}"]
    if rng.random() < 0.3:
        lines += ["CERTIFICATIONS", "Online course certificate"]
    return "\n".join(lines)


def remove_demo_students(app) -> int:
    with app.app_context():
        db = get_db()
        cur = db.execute("DELETE FROM users WHERE email LIKE ?", (DEMO_LIKE,))
        db.commit()
        return cur.rowcount


def add_demo_students(app, count=24, seed=42) -> int:
    rng = random.Random(seed)
    remove_demo_students(app)
    with app.app_context():
        db = get_db()
        for i in range(count):
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            email = f"{name.lower().replace(' ', '.')}{i}@demo.local"
            cur = db.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                             (name, email, generate_password_hash(secrets.token_hex(16))))
            user_id = cur.lastrowid
            pool = POOLS[rng.choice(list(POOLS))]
            skills = rng.sample(pool, k=rng.randint(3, min(9, len(pool))))
            extras = [s for s in ["python", "java", "sql", "git", "c++"] if s not in skills]
            for attempt, days_ago in enumerate(sorted(rng.sample(range(1, 30), k=rng.randint(1, 3)), reverse=True)):
                if attempt:                       # later analyses show some progress
                    skills = skills + rng.sample(extras, k=min(len(extras), rng.randint(1, 2)))
                    extras = [s for s in extras if s not in skills]
                parsed = parse_text(_resume_text(rng, name, email, skills))
                result = analyze(parsed["skills"])
                if not result["best"]:
                    continue
                contact = parsed["contact"]
                checks = [("Email", bool(contact["email"])), ("Phone", bool(contact["phone"])),
                          ("GitHub", bool(contact["github"])), ("LinkedIn", bool(contact["linkedin"]))]
                sections = [s for s in parsed["sections"] if s != "header"]
                analysis_id = save_analysis(user_id, "Demo resume", result, checks, sections,
                                            group_by_category(parsed["skills"]), score_resume(parsed))
                db.execute("UPDATE analyses SET created_at = datetime('now', ?) WHERE id = ?",
                           (f"-{days_ago} days", analysis_id))
                db.commit()
        return count


if __name__ == "__main__":
    app = create_app()
    if "--remove" in sys.argv:
        print(f"Removed {remove_demo_students(app)} demo students.")
    else:
        print(f"Added {add_demo_students(app)} demo students. Open the admin dashboard to see them.")