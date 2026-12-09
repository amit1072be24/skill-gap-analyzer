"""Part 6: rule-based resume score (a simple ATS-style check, out of 100)."""
import re

ACTION_VERBS = {
    "built", "developed", "designed", "implemented", "created", "led", "optimized", "optimised",
    "improved", "deployed", "automated", "integrated", "reduced", "increased", "managed",
    "collaborated", "analyzed", "analysed", "engineered", "launched", "migrated", "tested",
    "delivered", "architected", "maintained",
}
BULLET_RE = re.compile(r"^\s*[•\-*–·▪●◦]\s*\S", re.M)
METRIC_RE = re.compile(
    r"\d+(?:\.\d+)?\s?(?:%|\+|x\b|k\b|ms\b|users|requests|records|customers|students|downloads|"
    r"clients|hours|seconds|endpoints|apis|tests)", re.I)


def _check(group, name, got, maximum, tip):
    got = max(0, min(maximum, round(got)))
    return {"group": group, "name": name, "points": got, "max": maximum,
            "tip": "" if got >= maximum else tip}


def _grade(score):
    return "Strong" if score >= 80 else "Good" if score >= 60 else "Needs work" if score >= 40 else "Weak"


def score_resume(parsed: dict) -> dict:
    """parsed: the dict returned by core.resume_reader.parse_text / parse_resume."""
    text, sections = parsed["text"], parsed["sections"]
    contact, skills = parsed["contact"], parsed["skills"]
    words = re.findall(r"[A-Za-z0-9+#.]+", text)
    verbs = {w.lower() for w in words} & ACTION_VERBS
    metrics = len(METRIC_RE.findall(text))
    bullets = len(BULLET_RE.findall(text))
    categories = len(set(skills.values()))
    from_projects = len(parsed.get("skills_from_projects", []))

    c = []
    # Contact details (15)
    c.append(_check("Contact", "Email address", 5 if contact["email"] else 0, 5,
                    "Add a professional email address at the top."))
    c.append(_check("Contact", "Phone number", 4 if contact["phone"] else 0, 4,
                    "Add a phone number so recruiters can call you."))
    c.append(_check("Contact", "GitHub link", 3 if contact["github"] else 0, 3,
                    "Add your GitHub profile link to show your projects."))
    c.append(_check("Contact", "LinkedIn link", 3 if contact["linkedin"] else 0, 3,
                    "Add your LinkedIn profile link."))

    # Key sections (20)
    for key, pts, label, tip in [
        ("skills", 6, "Skills section", "Add a clear 'Skills' heading with your technologies."),
        ("education", 5, "Education section", "Add an 'Education' section with degree, college and year."),
        ("projects", 5, "Projects section", "Add a 'Projects' section with 2 to 3 projects."),
        ("experience", 4, "Experience / internship section",
         "Add internships, training or work experience (even small ones)."),
    ]:
        c.append(_check("Sections", label, pts if key in sections else 0, pts, tip))

    # Extra sections (10)
    for key, pts, label, tip in [
        ("summary", 3, "Summary / objective", "Add a 2 to 3 line summary at the top."),
        ("certifications", 4, "Certifications / courses", "Add certifications or online courses you completed."),
        ("achievements", 3, "Achievements / activities", "Add achievements, awards or club activities."),
    ]:
        c.append(_check("Extra sections", label, pts if key in sections else 0, pts, tip))

    # Skills (15)
    c.append(_check("Skills", "Number of recognised skills", min(10, len(skills) * 10 / 12), 10,
                    "List more relevant technical skills (12 or more recognised skills gives full marks)."))
    breadth = 5 if categories >= 4 else 3 if categories == 3 else 1 if categories == 2 else 0
    c.append(_check("Skills", "Variety of skill areas", breadth, 5,
                    "Show skills from more areas, such as web, database, cloud and core CS."))

    # Proof of skills (15)
    c.append(_check("Evidence", "Skills used in projects and experience", min(15, 15 * from_projects / 6), 15,
                    "Mention the technologies you used inside each project and internship, not only in the skills list."))

    # Impact (15)
    c.append(_check("Impact", "Action verbs (built, developed, deployed...)", min(8, 8 * len(verbs) / 6), 8,
                    "Start bullet points with action verbs like built, developed, designed, deployed."))
    c.append(_check("Impact", "Numbers and results", 7 if metrics >= 2 else 4 if metrics == 1 else 0, 7,
                    "Add numbers to show impact, for example 'reduced load time by 30%' or 'used by 200 students'."))

    # Format (10)
    n = len(words)
    length_pts = 6 if 250 <= n <= 800 else 3 if 150 <= n < 250 or 800 < n <= 1000 else 0
    c.append(_check("Format", "Length (250 to 800 words)", length_pts, 6,
                    "Aim for one page: about 250 to 800 words."))
    c.append(_check("Format", "Bullet points", 4 if bullets >= 5 else 2 if bullets >= 2 else 0, 4,
                    "Use bullet points (at least 5) instead of long paragraphs."))

    score = sum(x["points"] for x in c)
    lost = sorted((x for x in c if x["tip"]), key=lambda x: x["points"] - x["max"])
    tips = [f"{x['tip']} (+{x['max'] - x['points']} points)" for x in lost[:3]]
    return {"score": score, "max": 100, "grade": _grade(score), "checks": c,
            "top_tips": tips, "word_count": n}