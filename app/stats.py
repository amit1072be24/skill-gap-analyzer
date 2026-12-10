"""Placement cell dashboard: combined statistics only, never one student's resume."""
import json
from collections import Counter

from .db import get_db

BUCKETS = ["0-39", "40-59", "60-79", "80-100"]


def _pct(part, whole):
    return round(100 * part / whole, 1) if whole else 0.0


def _bucket(score):
    return BUCKETS[0] if score < 40 else BUCKETS[1] if score < 60 else BUCKETS[2] if score < 80 else BUCKETS[3]


def dashboard_stats(min_students=3) -> dict:
    """Uses each student's latest analysis. Admin accounts are not counted."""
    db = get_db()
    registered = db.execute("SELECT COUNT(*) FROM users WHERE role = 'student'").fetchone()[0]
    total = db.execute("SELECT COUNT(*) FROM analyses a JOIN users u ON u.id = a.user_id "
                       "WHERE u.role = 'student'").fetchone()[0]
    rows = db.execute(
        "SELECT a.data FROM analyses a "
        "JOIN (SELECT user_id, MAX(id) AS last_id FROM analyses GROUP BY user_id) m ON a.id = m.last_id "
        "JOIN users u ON u.id = a.user_id WHERE u.role = 'student'").fetchall()

    stats = {"registered": registered, "analyses": total, "analysed": len(rows),
             "min_students": min_students, "enough": len(rows) >= min_students}
    if not stats["enough"]:
        return stats

    best_fit, missing, have = Counter(), Counter(), Counter()
    matches, scores, counts = [], [], []
    buckets = Counter()
    basics = Counter()
    n = 0
    for row in rows:
        try:
            data = json.loads(row["data"])
            result = data["result"]
            best = result["best"]
        except (ValueError, KeyError, TypeError):
            continue
        if not best:
            continue
        n += 1
        best_fit[best["company_type"]] += 1
        matches.append(best["score"])
        counts.append(len(result["skills"]))
        for skill, _weight, _priority in best["missing"]:
            missing[skill] += 1
        have.update(result["skills"])
        resume = data.get("resume_score")
        if resume:
            scores.append(resume["score"])
            buckets[_bucket(resume["score"])] += 1
        checks = {name: ok for name, ok in data.get("checks", [])}
        sections = set(data.get("sections", []))
        basics["GitHub link"] += bool(checks.get("GitHub"))
        basics["LinkedIn link"] += bool(checks.get("LinkedIn"))
        basics["Projects section"] += "projects" in sections
        basics["Experience or internship section"] += "experience" in sections

    if n < min_students:
        stats["enough"] = False
        return stats

    stats.update({
        "analysed": n,
        "avg_match": round(sum(matches) / n, 1),
        "avg_resume_score": round(sum(scores) / len(scores), 1) if scores else None,
        "avg_skills": round(sum(counts) / n, 1),
        "best_fit": best_fit.most_common(),
        "top_missing": [(s, c, _pct(c, n)) for s, c in missing.most_common(10)],
        "top_have": [(s, c, _pct(c, n)) for s, c in have.most_common(10)],
        "buckets": [(b, buckets.get(b, 0)) for b in BUCKETS],
        "basics": [(label, _pct(basics[label], n)) for label in
                   ["GitHub link", "LinkedIn link", "Projects section", "Experience or internship section"]],
    })
    return stats