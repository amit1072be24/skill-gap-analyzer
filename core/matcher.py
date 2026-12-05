"""Part 3: match a student's skills against each company type and
produce a skill gap report."""
import json
import sys
from pathlib import Path

from core.skill_extractor import extract_skills

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def load_json(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)


def priority(weight: int) -> str:
    return "High" if weight >= 4 else "Medium" if weight == 3 else "Low"


def match_company(name: str, company: dict, have: set) -> dict:
    """Weighted match: score = weight of skills you have / total weight * 100."""
    required = company["skills"]
    total = sum(required.values())
    got = {s: w for s, w in required.items() if s in have}
    missing = {s: w for s, w in required.items() if s not in have}
    score = round(100 * sum(got.values()) / total, 1) if total else 0.0
    return {
        "company_type": name,
        "examples": company.get("examples", []),
        "score": score,
        "have": sorted(got, key=lambda s: -got[s]),
        # most important missing skills first
        "missing": [(s, w, priority(w)) for s, w in sorted(missing.items(), key=lambda x: -x[1])],
    }


def analyze(skills) -> dict:
    """skills: dict or set of skill names. Returns ranking of all company types."""
    have = set(skills)
    companies = load_json("company_types.json")
    ranking = [match_company(n, c, have) for n, c in companies.items()]
    ranking.sort(key=lambda r: (-r["score"], len(r["missing"])))
    best = ranking[0] if have and ranking[0]["score"] > 0 else None
    return {"skills": sorted(have), "ranking": ranking, "best": best}


def suggestions(missing, limit=5) -> list:
    """Learning resources for the most important missing skills."""
    resources = load_json("resources.json")
    out = []
    for skill, weight, prio in missing[:limit]:
        info = resources.get(skill, {})
        out.append({"skill": skill, "priority": prio, **info})
    return out


def format_report(result: dict) -> str:
    if result["best"] is None:
        return "No known skills were found in this resume, so no match can be made."
    lines = ["COMPANY TYPE MATCH", "-" * 40]
    for r in result["ranking"]:
        bar = "#" * int(r["score"] // 5)
        lines.append(f"{r['company_type']:<15} {r['score']:>5.1f}%  {bar}")
    best = result["best"]
    lines += ["", f"BEST FIT: {best['company_type']} ({best['score']}%)"]
    if best["examples"]:
        lines.append("Examples: " + ", ".join(best["examples"]))
    lines.append("Skills you have : " + (", ".join(best["have"]) or "none"))
    if best["missing"]:
        lines.append("Skills you lack :")
        for skill, _, prio in best["missing"]:
            lines.append(f"  - {skill} ({prio} priority)")
        lines += ["", "WHAT TO LEARN FIRST"]
        for s in suggestions(best["missing"]):
            lines.append(f"  {s['skill']}: {s.get('learn', '-')}  | practice: {s.get('practice', '-')}"
                         f"  | about {s.get('weeks', '?')} weeks")
    else:
        lines.append("You have every skill required for this company type.")
    return "\n".join(lines)


def load_skills_from(path: Path) -> dict:
    ext = path.suffix.lower()
    if ext in (".pdf", ".docx"):
        from core.resume_reader import parse_resume   # needs Part 2 files
        return parse_resume(path)["skills"]
    return extract_skills(path.read_text(encoding="utf-8", errors="ignore"))


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "sample_resume.txt"
    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)
    print(format_report(analyze(load_skills_from(path))))