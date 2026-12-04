# Skill Gap Analyzer

A resume-based tool for CSE students. Upload a resume and the system finds the
best-suited company type, lists the skills that company type needs, and shows
which skills you already have and which you are missing, with a learning roadmap.

## Features
- Resume parsing (PDF and DOCX) and skill extraction
- Match percentage for 6 company types (Product, Service, Startup, Data/AI, Cybersecurity, Cloud/DevOps)
- Skill gap report: skills you have vs skills you lack
- Learning suggestions and week-by-week roadmap
- Resume score and ATS check
- Student login, admin panel, placement cell dashboard

## Tech stack
Python, Flask, SQLite, pdfplumber, python-docx, Chart.js, HTML/CSS/JS

## How it works
1. Extract text from the resume and detect known skills (data/skills.json).
2. Compare them with each company type's weighted required skills (data/company_types.json).
3. Match % = (weight of skills you have / total weight of required skills) x 100.
4. Missing skills = required skills - your skills, sorted by weight.

## Setup
```
git clone https://github.com/<your-username>/skill-gap-analyzer.git
cd skill-gap-analyzer
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac/Linux
pip install -r requirements.txt
python -m core.skill_extractor
```

## Project structure
```
skill-gap-analyzer/
  core/        skill extraction, resume reader, matching engine
  data/        skills.json, company_types.json
  app/         Flask app and templates
  uploads/     uploaded resumes (not tracked by git)
```

## Status
- [x] Skills database and skill extractor
- [ ] Resume reader (PDF/DOCX)
- [ ] Matching engine and skill gap report
- [ ] Web app, login, database
- [ ] Roadmap and resume score
- [ ] Admin panel and placement dashboard

## Future scope
Job-description matching, live job listings, ML-based skill ranking.
