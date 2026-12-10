"""Build the result page data and save analyses to the database."""
import json

from core.roadmap import build_roadmap

from .db import get_db

MAX_SAVED = 50   # keep only the newest 50 analyses per user


def group_by_category(skills: dict) -> dict:
    grouped = {}
    for skill, category in skills.items():
        grouped.setdefault(category, []).append(skill)
    return {c: sorted(v) for c, v in sorted(grouped.items())}


def result_context(result, checks, sections, categories, resume_score=None) -> dict:
    roadmaps = {r["company_type"]: build_roadmap(r["missing"]) for r in result["ranking"]}
    return {
        "result": result, "roadmaps": roadmaps, "checks": checks, "sections": sections,
        "skills_by_category": categories, "resume_score": resume_score,
        "active": (result["best"] or result["ranking"][0])["company_type"],
    }


def save_analysis(user_id, source_name, result, checks, sections, categories, resume_score=None) -> int:
    best = result["best"]
    payload = json.dumps({"result": result, "checks": checks,
                          "sections": sections, "categories": categories,
                          "resume_score": resume_score})
    db = get_db()
    cur = db.execute(
        "INSERT INTO analyses (user_id, source_name, best_company, best_score, skill_count, data) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, source_name, best["company_type"], best["score"], len(result["skills"]), payload),
    )
    db.execute(
        "DELETE FROM analyses WHERE user_id = ? AND id NOT IN "
        "(SELECT id FROM analyses WHERE user_id = ? ORDER BY id DESC LIMIT ?)",
        (user_id, user_id, MAX_SAVED),
    )
    db.commit()
    return cur.lastrowid