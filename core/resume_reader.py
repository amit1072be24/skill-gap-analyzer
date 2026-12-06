"""Part 2: read a resume file (PDF / DOCX / TXT), split it into sections,
pull out contact details and detect skills."""
import re
import sys
from pathlib import Path

from core.skill_extractor import extract_skills

SUPPORTED = {".pdf", ".docx", ".txt"}

# Heading keywords -> canonical section name
SECTION_HEADINGS = {
    "summary": ["summary", "professional summary", "career objective", "objective", "profile", "about me"],
    "education": ["education", "academic background", "academics", "qualification", "qualifications"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack", "tools and technologies"],
    "projects": ["projects", "academic projects", "personal projects", "key projects", "project work"],
    "experience": ["experience", "work experience", "internship", "internships", "internship experience",
                   "professional experience", "training", "work history"],
    "certifications": ["certifications", "certificates", "certification", "courses", "licenses",
                       "licenses and certifications"],
    "achievements": ["achievements", "awards", "honors", "extracurricular", "extracurricular activities",
                     "positions of responsibility", "leadership", "accomplishments"],
}
HEADING_LOOKUP = {h: name for name, heads in SECTION_HEADINGS.items() for h in heads}

# Skills that are also normal English words / letters: trust them only
# when they appear in the Skills section (fixes "go-getter" -> Go).
AMBIGUOUS_SKILLS = {"go", "c"}


# ---------- 1. Reading files ----------
def read_pdf(path) -> str:
    import pdfplumber
    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return "\n".join(pages)


def read_docx(path) -> str:
    import docx
    document = docx.Document(path)
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:           # many resumes put skills in tables
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def read_resume(path) -> str:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"Unsupported file type '{ext}'. Use PDF, DOCX or TXT.")
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    if ext == ".pdf":
        text = read_pdf(path)
    elif ext == ".docx":
        text = read_docx(path)
    else:
        text = path.read_text(encoding="utf-8", errors="ignore")
    if not text.strip():
        raise ValueError("No text found. The file may be a scanned image; use a text-based PDF/DOCX.")
    return text


# ---------- 2. Section detection ----------
def _heading_name(line: str):
    """Return the canonical section name if the line looks like a heading."""
    cleaned = re.sub(r"[^a-zA-Z& ]", " ", line).strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned).replace("&", "and")
    if not cleaned or len(line.strip()) > 45:
        return None
    return HEADING_LOOKUP.get(cleaned)


def split_sections(text: str) -> dict:
    """Return {section_name: text}. Text before the first heading is 'header'."""
    sections = {"header": []}
    current = "header"
    for line in text.splitlines():
        name = _heading_name(line)
        if name:
            current = name
            sections.setdefault(current, [])
        else:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


# ---------- 3. Contact details ----------
def extract_contact(text: str) -> dict:
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    phone = re.search(r"(?:\+?\d{1,3}[\s-]?)?\b\d{10}\b|\+?\d[\d\s-]{9,14}\d", text)
    github = re.search(r"github\.com/[\w-]+", text, re.I)
    linkedin = re.search(r"linkedin\.com/in/[\w-]+", text, re.I)
    return {
        "email": email.group(0) if email else None,
        "phone": phone.group(0).strip() if phone else None,
        "github": github.group(0) if github else None,
        "linkedin": linkedin.group(0) if linkedin else None,
    }


# ---------- 4. Put it all together ----------
def parse_text(text: str) -> dict:
    """Analyse resume text that is already loaded (also used for pasted text)."""
    sections = split_sections(text)
    # Ignore the header block (name, email, github.com/... link) when
    # detecting skills, otherwise a GitHub URL would count as the GitHub skill.
    body = "\n".join(v for k, v in sections.items() if k != "header") if len(sections) > 1 else text
    skills = extract_skills(body)

    # Keep ambiguous skills (go, c) only if listed in the Skills section
    if "skills" in sections:
        listed = extract_skills(sections["skills"])
        for s in AMBIGUOUS_SKILLS:
            if s in skills and s not in listed:
                del skills[s]

    return {
        "text": text,
        "sections": sections,
        "contact": extract_contact(text),
        "skills": skills,
        "skills_in_skills_section": sorted(extract_skills(sections.get("skills", ""))),
        "skills_from_projects": sorted(
            set(extract_skills(sections.get("projects", "") + "\n" + sections.get("experience", "")))
        ),
    }


def parse_resume(path) -> dict:
    """Read a PDF / DOCX / TXT file and analyse it."""
    return parse_text(read_resume(path))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m core.resume_reader <resume.pdf|resume.docx|resume.txt>")
        sys.exit(1)
    result = parse_resume(sys.argv[1])
    print("Sections found :", ", ".join(result["sections"]))
    print("Contact        :", result["contact"])
    print(f"Skills ({len(result['skills'])}) :", ", ".join(sorted(result["skills"])))
    print("Projects/experience show:", ", ".join(result["skills_from_projects"]) or "none")