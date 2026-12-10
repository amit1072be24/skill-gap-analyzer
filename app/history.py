"""Saved analyses: list, view, delete (only the owner can see their own)."""
import json

from flask import Blueprint, abort, flash, g, redirect, render_template, url_for

from .auth import login_required
from .db import get_db
from .results import result_context

bp = Blueprint("history", __name__, url_prefix="/history")


def _own_row(analysis_id):
    row = get_db().execute("SELECT * FROM analyses WHERE id = ? AND user_id = ?",
                           (analysis_id, g.user["id"])).fetchone()
    if row is None:
        abort(404)
    return row


def _with_resume_score(row):
    """Older saved rows have no resume score, so this stays None for them."""
    try:
        row["resume_score"] = (json.loads(row.pop("data")).get("resume_score") or {}).get("score")
    except (ValueError, AttributeError):
        row["resume_score"] = None
    return row


@bp.route("/")
@login_required
def list_history():
    rows = get_db().execute(
        "SELECT id, source_name, best_company, best_score, skill_count, created_at, data "
        "FROM analyses WHERE user_id = ? ORDER BY id DESC", (g.user["id"],)).fetchall()
    rows = [_with_resume_score(dict(r)) for r in rows]
    points = [{"label": f"{r['created_at'][:10]} {r['best_company']}", "score": r["best_score"]}
              for r in reversed(rows)]
    return render_template("history.html", rows=rows, points=points)


@bp.route("/<int:analysis_id>")
@login_required
def view(analysis_id):
    row = _own_row(analysis_id)
    try:
        data = json.loads(row["data"])
        ctx = result_context(data["result"], data["checks"], data["sections"], data["categories"],
                             data.get("resume_score"))
    except (ValueError, KeyError, TypeError):
        abort(404)
    return render_template("result.html", view_only=True, created=row["created_at"][:10], **ctx)


@bp.post("/<int:analysis_id>/delete")
@login_required
def delete(analysis_id):
    _own_row(analysis_id)
    db = get_db()
    db.execute("DELETE FROM analyses WHERE id = ? AND user_id = ?", (analysis_id, g.user["id"]))
    db.commit()
    flash("Analysis deleted.", "info")
    return redirect(url_for("history.list_history"))