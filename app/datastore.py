"""Safe reading and writing of the JSON data files (skills, company types, resources).

Every change is validated, written atomically, and the previous version is kept
as a .bak file next to the original, so a mistake can always be undone.
"""
import json
import os
import re
import shutil
import tempfile
import threading
from pathlib import Path

from core import matcher

_LOCK = threading.RLock()
SKILL_RE = re.compile(r"^[a-z0-9][a-z0-9 +#./-]{0,39}$")
COMPANY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 /&+.-]{1,29}$")
MAX_COMPANIES = 20


def _path(name):
    return Path(matcher.DATA) / name


def read(name):
    with open(_path(name), encoding="utf-8") as f:
        return json.load(f)


def write(name, obj):
    """Write to a temporary file first, keep a .bak copy, then swap it in."""
    path = _path(name)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
        if path.exists():
            shutil.copy2(path, str(path) + ".bak")
        os.replace(tmp, path)
    except Exception:
        Path(tmp).unlink(missing_ok=True)
        raise


def clean_text(value, limit=200):
    text = re.sub(r"[\x00-\x1f\x7f]", " ", value or "")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        raise ValueError(f"Text is too long (maximum {limit} characters).")
    return text


def skill_categories() -> dict:
    """{skill: category} for every skill in skills.json."""
    return {s: c for c, items in read("skills.json").items() for s in items}


# ---------- skills and learning resources ----------
def _build_resource(learn, practice, weeks, required):
    learn, practice = clean_text(learn), clean_text(practice)
    weeks = (weeks or "").strip()
    if not (learn or practice or weeks):
        if required:
            raise ValueError("Please enter the number of weeks.")
        return None
    try:
        count = int(weeks)
    except ValueError:
        raise ValueError("Weeks must be a whole number from 1 to 52.") from None
    if not 1 <= count <= 52:
        raise ValueError("Weeks must be a whole number from 1 to 52.")
    return {"learn": learn, "practice": practice, "weeks": count}


def add_skill(name, category, learn="", practice="", weeks=""):
    name = re.sub(r"\s+", " ", (name or "").strip().lower())
    if not SKILL_RE.match(name):
        raise ValueError("Skill name must be 1 to 40 characters: letters, digits, spaces and + # . / - only.")
    with _LOCK:
        groups = read("skills.json")
        if category not in groups:
            raise ValueError("Please choose a valid category.")
        if name in skill_categories():
            raise ValueError(f"'{name}' already exists.")
        resource = _build_resource(learn, practice, weeks, required=False)
        groups[category].append(name)
        write("skills.json", groups)
        if resource:
            resources = read("resources.json")
            resources[name] = resource
            write("resources.json", resources)
    return name


def delete_skill(name):
    with _LOCK:
        groups = read("skills.json")
        category = skill_categories().get(name)
        if category is None:
            raise ValueError("Skill not found.")
        used = [c for c, v in read("company_types.json").items() if name in v["skills"]]
        if used:
            raise ValueError(f"Cannot delete '{name}': it is required by {', '.join(used)}. Remove it there first.")
        groups[category].remove(name)
        write("skills.json", groups)
        resources = read("resources.json")
        if name in resources:
            del resources[name]
            write("resources.json", resources)


def set_resource(skill, learn, practice, weeks):
    with _LOCK:
        if skill not in skill_categories():
            raise ValueError("Skill not found.")
        resource = _build_resource(learn, practice, weeks, required=True)
        resources = read("resources.json")
        resources[skill] = resource
        write("resources.json", resources)


# ---------- company types ----------
def _validate_company_skills(skills):
    known = skill_categories()
    if not skills:
        raise ValueError("A company type needs at least one required skill.")
    clean = {}
    for skill, weight in skills.items():
        if skill not in known:
            raise ValueError(f"Unknown skill: {skill}")
        try:
            weight = int(weight)
        except (TypeError, ValueError):
            raise ValueError(f"Weight for '{skill}' must be a whole number from 1 to 5.") from None
        if not 1 <= weight <= 5:
            raise ValueError(f"Weight for '{skill}' must be a whole number from 1 to 5.")
        clean[skill] = weight
    return clean


def _clean_examples(text):
    items = [clean_text(x, 40) for x in (text or "").split(",")]
    items = [x for x in items if x]
    if len(items) > 8:
        raise ValueError("Use at most 8 example companies.")
    return items


def save_company(name, examples_text, skills):
    with _LOCK:
        companies = read("company_types.json")
        if name not in companies:
            raise ValueError("Company type not found.")
        companies[name]["skills"] = _validate_company_skills(skills)
        companies[name]["examples"] = _clean_examples(examples_text)
        write("company_types.json", companies)


def create_company(name, first_skill, weight):
    name = re.sub(r"\s+", " ", (name or "").strip())
    if not COMPANY_RE.match(name):
        raise ValueError("Name must be 2 to 30 characters: letters, digits, spaces and / & + . - only.")
    with _LOCK:
        companies = read("company_types.json")
        if name.lower() in (n.lower() for n in companies):
            raise ValueError(f"'{name}' already exists.")
        if len(companies) >= MAX_COMPANIES:
            raise ValueError(f"At most {MAX_COMPANIES} company types are allowed.")
        companies[name] = {"examples": [], "skills": _validate_company_skills({first_skill: weight})}
        write("company_types.json", companies)
    return name


def delete_company(name):
    with _LOCK:
        companies = read("company_types.json")
        if name not in companies:
            raise ValueError("Company type not found.")
        if len(companies) <= 1:
            raise ValueError("At least one company type must remain.")
        del companies[name]
        write("company_types.json", companies)