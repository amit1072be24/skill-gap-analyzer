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
- Student login with saved history
- Admin panel to manage skills, company types and weights (no code changes needed)
- Admins can block and unblock student accounts
- Placement cell dashboard with batch-wide skill gaps (combined numbers only)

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
python -m core.resume_reader path/to/your_resume.pdf
python -m core.matcher sample_resume.txt
python run.py          # then open http://127.0.0.1:5000
python -m unittest discover tests
```

## Admin and dashboard
```
python createadmin.py                # create a separate owner/admin account (asks name, email, password)
python promote.py --list             # show every account and its role
python promote.py you@example.com    # or upgrade an account that is already registered
python demodata.py                   # add 24 fake demo students for the dashboard
python demodata.py --remove          # delete the demo students
```
Log in again, then open **Admin** in the top menu. Every change keeps the previous file as `data/*.bak`.

## Project structure
```
skill-gap-analyzer/
  core/        skill extraction, resume reader, matching engine
  data/        skills.json, company_types.json
  app/         Flask app: routes, login, database, templates, styles
  run.py       starts the web app
  tests/       unit tests
  uploads/     uploaded resumes (not tracked by git)
```

## Status
- [x] Skills database and skill extractor
- [x] Resume reader (PDF/DOCX/TXT), section detection, contact extraction
- [x] Matching engine and skill gap report
- [x] Web app: upload page, result page, charts, skill gap for any company type
- [x] Login system and SQLite database (register, login, saved history, progress chart)
- [x] Learning roadmap (week by week, prerequisites first) and resume score with ATS check
- [x] Admin panel (skills, company types, learning resources, audit log) and placement dashboard

## Security
- Passwords are hashed (never stored as plain text) and checked in constant time
- CSRF token on every form, session cookie is HttpOnly and SameSite
- All database queries are parameterised (no SQL injection)
- Users can only open or delete their own saved analyses
- Login attempts are limited (5 wrong tries per 5 minutes)
- Uploaded resumes are deleted straight after analysis
- Admin pages need the admin role (others get 403); every admin change is validated and written to an audit log
- The dashboard shows combined numbers only and stays hidden until at least 3 students have data
- Set `SECRET_KEY` (and `HTTPS_ONLY=1` when deployed with https) as environment variables in production

## Future scope
Job-description matching, live job listings, ML-based skill ranking.