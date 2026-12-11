"""Admin panel (skills, company types, learning resources) and the placement dashboard."""
import functools

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, url_for)

from . import datastore
from .db import get_db
from .stats import dashboard_stats

bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "info")
            nxt = request.path if request.method == "GET" else None
            return redirect(url_for("auth.login", next=nxt))
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def log_action(action, detail=""):
    db = get_db()
    db.execute("INSERT INTO admin_log (user_id, action, detail) VALUES (?, ?, ?)",
               (g.user["id"], action, detail[:200]))
    db.commit()


def _fail(message, endpoint, **values):
    flash(message, "error")
    return redirect(url_for(endpoint, **values))


@bp.route("/")
@admin_required
def home():
    db = get_db()
    counts = {
        "skills": len(datastore.skill_categories()),
        "companies": len(datastore.read("company_types.json")),
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "analyses": db.execute("SELECT COUNT(*) FROM analyses").fetchone()[0],
    }
    log = db.execute(
        "SELECT l.action, l.detail, l.created_at, u.name FROM admin_log l "
        "LEFT JOIN users u ON u.id = l.user_id ORDER BY l.id DESC LIMIT 15").fetchall()
    return render_template("admin/home.html", counts=counts, log=[dict(r) for r in log])


@bp.route("/dashboard")
@admin_required
def dashboard():
    stats = dashboard_stats(current_app.config.get("DASHBOARD_MIN_STUDENTS", 3))
    return render_template("admin/dashboard.html", stats=stats)


# ---------- skills ----------
@bp.route("/skills")
@admin_required
def skills():
    groups = datastore.read("skills.json")
    used = {}
    for company, info in datastore.read("company_types.json").items():
        for skill in info["skills"]:
            used.setdefault(skill, []).append(company)
    return render_template("admin/skills.html", groups=groups, categories=list(groups),
                           resources=datastore.read("resources.json"), used=used)


@bp.post("/skills/add")
@admin_required
def add_skill():
    f = request.form
    try:
        name = datastore.add_skill(f.get("name"), f.get("category"), f.get("learn"),
                                   f.get("practice"), f.get("weeks"))
    except ValueError as e:
        return _fail(str(e), "admin.skills")
    log_action("Added skill", name)
    flash(f"Skill '{name}' added.", "success")
    return redirect(url_for("admin.skills"))


@bp.post("/skills/delete")
@admin_required
def delete_skill():
    name = request.form.get("skill", "")
    try:
        datastore.delete_skill(name)
    except ValueError as e:
        return _fail(str(e), "admin.skills")
    log_action("Deleted skill", name)
    flash(f"Skill '{name}' deleted.", "success")
    return redirect(url_for("admin.skills"))


@bp.route("/resource", methods=["GET", "POST"])
@admin_required
def resource():
    skill = request.values.get("skill", "")
    if skill not in datastore.skill_categories():
        abort(404)
    if request.method == "POST":
        f = request.form
        try:
            datastore.set_resource(skill, f.get("learn"), f.get("practice"), f.get("weeks"))
        except ValueError as e:
            return _fail(str(e), "admin.resource", skill=skill)
        log_action("Updated learning resource", skill)
        flash(f"Learning resource for '{skill}' saved.", "success")
        return redirect(url_for("admin.skills"))
    return render_template("admin/resource.html", skill=skill,
                           info=datastore.read("resources.json").get(skill, {}))


# ---------- company types ----------
@bp.route("/companies")
@admin_required
def companies():
    return render_template("admin/companies.html", companies=datastore.read("company_types.json"),
                           skills=sorted(datastore.skill_categories()))


@bp.post("/company/new")
@admin_required
def new_company():
    f = request.form
    try:
        name = datastore.create_company(f.get("name"), f.get("skill"), f.get("weight"))
    except ValueError as e:
        return _fail(str(e), "admin.companies")
    log_action("Created company type", name)
    flash(f"Company type '{name}' created. Now add its other required skills.", "success")
    return redirect(url_for("admin.company", name=name))


@bp.post("/company/delete")
@admin_required
def delete_company():
    name = request.form.get("name", "")
    try:
        datastore.delete_company(name)
    except ValueError as e:
        return _fail(str(e), "admin.companies")
    log_action("Deleted company type", name)
    flash(f"Company type '{name}' deleted.", "success")
    return redirect(url_for("admin.companies"))


@bp.route("/company", methods=["GET", "POST"])
@admin_required
def company():
    name = request.values.get("name", "")
    companies = datastore.read("company_types.json")
    if name not in companies:
        abort(404)
    if request.method == "POST":
        f = request.form
        skills_in, weights = f.getlist("skill"), f.getlist("weight")
        if len(skills_in) != len(weights):
            abort(400)
        remove = set(f.getlist("remove"))
        new = {s: w for s, w in zip(skills_in, weights) if s not in remove}
        extra = f.get("new_skill", "").strip()
        try:
            if extra:
                if extra in new:
                    raise ValueError(f"'{extra}' is already in this company type.")
                new[extra] = f.get("new_weight", "")
            datastore.save_company(name, f.get("examples"), new)
        except ValueError as e:
            return _fail(str(e), "admin.company", name=name)
        log_action("Updated company type", f"{name}: {len(new)} skills")
        flash(f"'{name}' saved. New analyses use the new weights straight away.", "success")
        return redirect(url_for("admin.company", name=name))

    info = companies[name]
    rows = sorted(info["skills"].items(), key=lambda kv: (-kv[1], kv[0]))
    available = sorted(set(datastore.skill_categories()) - set(info["skills"]))
    return render_template("admin/company.html", name=name, rows=rows, available=available,
                           examples=", ".join(info.get("examples", [])))


# ---------- users: block and unblock students ----------
@bp.route("/users")
@admin_required
def users():
    q = request.args.get("q", "").strip()[:100]
    sql = ("SELECT u.id, u.name, u.email, u.role, u.blocked, u.created_at, "
           "(SELECT COUNT(*) FROM analyses a WHERE a.user_id = u.id) AS analyses FROM users u")
    params = []
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        sql += " WHERE u.email LIKE ? ESCAPE '\\' OR u.name LIKE ? ESCAPE '\\'"
        params = [like, like]
    sql += " ORDER BY u.id DESC LIMIT 100"
    rows = [dict(r) for r in get_db().execute(sql, params).fetchall()]
    return render_template("admin/users.html", rows=rows, q=q)


def _set_blocked(blocked):
    q = request.form.get("q") or None
    try:
        user_id = int(request.form.get("user_id", ""))
    except ValueError:
        return _fail("Invalid user.", "admin.users", q=q)
    db = get_db()
    row = db.execute("SELECT id, email, role FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        return _fail("User not found.", "admin.users", q=q)
    if blocked and row["role"] != "student":
        return _fail("Only student accounts can be blocked. Change an admin to a student first.",
                     "admin.users", q=q)
    db.execute("UPDATE users SET blocked = ? WHERE id = ?", (1 if blocked else 0, user_id))
    db.commit()
    log_action("Blocked student" if blocked else "Unblocked student", row["email"])
    flash(f"{row['email']} {'blocked' if blocked else 'unblocked'}.", "success")
    return redirect(url_for("admin.users", q=q))


@bp.post("/users/block")
@admin_required
def block_user():
    return _set_blocked(True)


@bp.post("/users/unblock")
@admin_required
def unblock_user():
    return _set_blocked(False)