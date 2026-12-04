"""Part 1: find known skills inside plain resume text."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# Alternative spellings -> canonical skill name
ALIASES = {
    "reactjs": "react", "react.js": "react",
    "nodejs": "node.js", "node": "node.js",
    "expressjs": "express.js", "express": "express.js",
    "socketio": "socket.io",
    "ml": "machine learning", "dl": "deep learning",
    "cpp": "c++", "postgres": "postgresql", "os": "operating system",
    "cn": "computer networks", "data structure": "data structures",
    "database systems": "dbms", "database management": "dbms",
    "restful": "rest api", "restful api": "rest api",
    "k8s": "kubernetes", "natural language processing": "nlp", "cicd": "ci/cd",
    "tailwind": "tailwind css",
}

# If the key skill is found, the value skills are implied
IMPLIES = {
    "data structures": ["dsa"],
    "algorithms": ["dsa"],
    "react": ["javascript"],
    "angular": ["javascript"],
    "node.js": ["javascript"],
    "express.js": ["node.js", "javascript"],
    "mysql": ["sql"],
    "postgresql": ["sql"],
    "github": ["git"],
    "deep learning": ["machine learning"],
}


def load_skills():
    with open(DATA / "skills.json", encoding="utf-8") as f:
        groups = json.load(f)
    return {s: cat for cat, skills in groups.items() for s in skills}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower())


def _found(skill: str, text: str) -> bool:
    # Skills of 3+ characters may end in a plural "s" or a version number
    # (REST APIs, HTML5, CSS3, Python3). Short ones like "c" or "go" may not,
    # otherwise "CS" would match "c".
    suffix = r"(?:s|es)?\d*" if len(skill) >= 3 else ""
    pattern = r"(?<![a-z0-9+#])" + re.escape(skill) + suffix + r"(?![a-z0-9+#])"
    return re.search(pattern, text) is not None


def extract_skills(resume_text: str):
    """Return {skill: category} for every known skill found in the text."""
    text = normalize(resume_text)
    known = load_skills()
    found = {s: c for s, c in known.items() if _found(s, text)}
    for alias, canonical in ALIASES.items():
        if canonical in known and _found(alias, text):
            found[canonical] = known[canonical]
    # Apply implications until nothing new is added
    changed = True
    while changed:
        changed = False
        for skill, implied in IMPLIES.items():
            if skill in found:
                for extra in implied:
                    if extra in known and extra not in found:
                        found[extra] = known[extra]
                        changed = True
    return found


if __name__ == "__main__":
    # Paste your resume text into sample_resume.txt (same folder as README.md)
    path = ROOT / "sample_resume.txt"
    if path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        text = ("Skills: Python, Java, SQL, HTML5, CSS3, ReactJS, Git. "
                "Chat app using Node and MongoDB. Studied data structures and OOP.")
    by_category = {}
    for skill, cat in extract_skills(text).items():
        by_category.setdefault(cat, []).append(skill)
    for cat in sorted(by_category):
        print(f"{cat}: {', '.join(sorted(by_category[cat]))}")
    print(f"\nTotal skills found: {sum(len(v) for v in by_category.values())}")