"""Find known skills inside plain resume text."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# Other spellings -> canonical skill name (matched anywhere in the text)
ALIASES = {
    "reactjs": "react", "react js": "react", "react.js": "react",
    "nodejs": "node.js", "node js": "node.js",
    "expressjs": "express.js", "express js": "express.js",
    "socketio": "socket.io", "socket io": "socket.io",
    "es6": "javascript", "ecmascript": "javascript",
    "ml": "machine learning", "dl": "deep learning",
    "natural language processing": "nlp",
    "scikit learn": "machine learning", "sklearn": "machine learning",
    "keras": "deep learning",
    "matplotlib": "data visualization", "seaborn": "data visualization",
    "power bi": "data visualization", "tableau": "data visualization",
    "cpp": "c++", "postgres": "postgresql",
    "os": "operating system", "computer network": "computer networks", "cn": "computer networks",
    "data structure": "data structures", "algorithm": "algorithms",
    "object oriented programming": "oop", "object oriented": "oop",
    "database systems": "dbms", "database management": "dbms",
    "restful": "rest api", "restful api": "rest api",
    "k8s": "kubernetes", "amazon web services": "aws",
    "cicd": "ci/cd", "ci cd": "ci/cd", "jenkins": "ci/cd", "github actions": "ci/cd", "gitlab ci": "ci/cd",
    "tailwind": "tailwind css",
    "nmap": "networking", "kali linux": "ethical hacking", "metasploit": "ethical hacking",
    "penetration testing": "ethical hacking", "pentesting": "ethical hacking",
}

# Short words that are also normal English ("express", "node"). They only count when they
# stand alone in a list, such as "Skills: React, Node, Express" or "Node/Express".
LIST_ONLY_ALIASES = {"node": "node.js", "express": "express.js"}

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

_SEPARATORS = r"[,;|/•·:()]"


def load_skills():
    with open(DATA / "skills.json", encoding="utf-8") as f:
        groups = json.load(f)
    return {s: cat for cat, skills in groups.items() for s in skills}


def _soften(text: str) -> str:
    """rest-api and problem_solving become 'rest api' and 'problem solving'."""
    return re.sub(r"(?<=[a-z0-9])[-_](?=[a-z0-9])", " ", text)


def normalize(text: str) -> str:
    """Lower case, one long line (so phrases broken across lines still match)."""
    return re.sub(r"\s+", " ", _soften(text.lower()))


def _normalize_lines(text: str) -> str:
    """Lower case, but keep the line breaks (used for list-only aliases)."""
    return re.sub(r"[ \t\r\f\v]+", " ", _soften(text.lower()))


def _found(term: str, text: str) -> bool:
    # Terms of 3+ characters may end in a plural "s" or a version number
    # (REST APIs, HTML5, CSS3, Python3). Short ones like "c" or "go" may not,
    # otherwise "CS" would match "c".
    term = _soften(term)
    suffix = r"(?:s|es)?\d*" if len(term) >= 3 else ""
    pattern = r"(?<![a-z0-9+#])" + re.escape(term) + suffix + r"(?![a-z0-9+#])"
    return re.search(pattern, text) is not None


def _found_in_list(word: str, text: str) -> bool:
    pattern = rf"(?:^|{_SEPARATORS}\s*){re.escape(word)}(?:\s*{_SEPARATORS}|\s*$)"
    return re.search(pattern, text, re.M) is not None


def find_skills(resume_text: str) -> dict:
    """Direct matches only: {skill: category}. Implied skills are added by apply_implications."""
    flat = normalize(resume_text)
    lines = _normalize_lines(resume_text)
    known = load_skills()
    found = {s: c for s, c in known.items() if _found(s, flat)}
    for alias, canonical in ALIASES.items():
        if canonical in known and _found(alias, flat):
            found[canonical] = known[canonical]
    for word, canonical in LIST_ONLY_ALIASES.items():
        if canonical in known and _found_in_list(word, lines):
            found[canonical] = known[canonical]
    return found


def apply_implications(found: dict) -> dict:
    """Add skills that follow from the ones found (React implies JavaScript)."""
    known = load_skills()
    result = dict(found)
    changed = True
    while changed:
        changed = False
        for skill, implied in IMPLIES.items():
            if skill in result:
                for extra in implied:
                    if extra in known and extra not in result:
                        result[extra] = known[extra]
                        changed = True
    return result


def extract_skills(resume_text: str) -> dict:
    """Return {skill: category} for every known skill found in the text."""
    return apply_implications(find_skills(resume_text))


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