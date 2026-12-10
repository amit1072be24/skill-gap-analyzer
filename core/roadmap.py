"""Part 6: turn the missing skills into an ordered, week-by-week learning roadmap."""
from core.matcher import load_json

# Learn the left skill first if both are missing (e.g. JavaScript before React)
PREREQS = {
    "react": ["javascript"], "node.js": ["javascript"], "rest api": ["javascript"],
    "machine learning": ["python", "statistics"], "pandas": ["python"], "numpy": ["python"],
    "data visualization": ["pandas"],
    "deep learning": ["machine learning"], "tensorflow": ["machine learning"],
    "pytorch": ["machine learning"],
    "kubernetes": ["docker"], "docker": ["linux"], "ci/cd": ["git"],
    "competitive programming": ["dsa"], "algorithms": ["dsa"], "system design": ["dsa", "dbms"],
    "wireshark": ["networking"], "burp suite": ["networking"],
    "ethical hacking": ["networking", "linux"], "cryptography": ["networking"],
}

DEFAULT_WEEKS = 2   # used when a skill has no estimate in resources.json


def _order(items):
    """Most important first, but never before a prerequisite that is also missing."""
    pending = sorted(items, key=lambda i: (-i["weight"], i["weeks"], i["skill"]))
    names = {i["skill"] for i in items}
    placed, ordered = set(), []
    while pending:
        for item in pending:
            waiting = [p for p in PREREQS.get(item["skill"], []) if p in names and p not in placed]
            if not waiting:
                break
        else:                       # safety net: should never happen with the table above
            item = pending[0]
        pending.remove(item)
        ordered.append(item)
        placed.add(item["skill"])
    return ordered


def build_roadmap(missing) -> dict:
    """missing: list of (skill, weight, priority) as produced by core.matcher."""
    resources = load_json("resources.json")
    items = []
    for skill, weight, priority in missing:
        info = resources.get(skill, {})
        items.append({
            "skill": skill, "weight": weight, "priority": priority,
            "weeks": int(info.get("weeks", DEFAULT_WEEKS)),
            "learn": info.get("learn", ""), "practice": info.get("practice", ""),
        })

    steps, week = [], 1
    for item in _order(items):
        start, end = week, week + item["weeks"] - 1
        label = f"Week {start}" if start == end else f"Weeks {start}-{end}"
        steps.append({**item, "start_week": start, "end_week": end, "label": label})
        week = end + 1
    total = week - 1
    return {"steps": steps, "total_weeks": total, "total_months": round(total / 4.3, 1)}