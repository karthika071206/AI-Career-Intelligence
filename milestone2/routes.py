"""Milestone 2 web routes (Flask blueprint). Registered by run_milestone2.py."""
import csv
import io
import json
import re

from flask import (Blueprint, Response, flash, jsonify, make_response, redirect, render_template,
                   request, session, url_for)

from app import CAREER_PROFILES, get_db, get_user_and_profile, login_required  # Milestone 1 helpers (read-only use)

from . import store
from .catalog import CAREERS, CAREER_CATALOG, extra_skills_from_text
from .config import DEFAULT_K, METRICS_PATH, EMBEDDING_2D_PATH, TARGETS
from .courses import STAGE_NAMES, annotate_progress, build_learning_path
from .market import CITIES, LEVEL_NAMES, LEVEL_UPLIFT, market_snapshot
from .models import load_ensemble
from .ranking import rank_careers

bp = Blueprint("m2", __name__, url_prefix="/m2", template_folder="templates", static_folder="static", static_url_path="/static")


# ------------------------------------------------------------------ helpers ----
def _split(value):
    return [p.strip() for p in re.split(r"[,;\n]", value or "") if p.strip()]


def _read_json(path):
    try:
        return json.loads(path.read_text()) if path.exists() else None
    except (OSError, ValueError):
        return None


def collect_user_context():
    """Gather skills (without and with course-earned skills) plus preferences."""
    db = get_db()
    user_id = session["user_id"]
    user, profile = get_user_and_profile()
    base = _split(profile["technical_skills"] if profile else "") + _split(profile["soft_skills"] if profile else "")
    base += list(session.get("resume_skills", []))
    row = db.execute("SELECT resume_text FROM resume_context WHERE user_id=?", (user_id,)).fetchone()
    if row and row["resume_text"]:
        base += extra_skills_from_text(row["resume_text"])
    base = list(dict.fromkeys(s for s in base if s))
    course_skills = store.completed_course_skills(db, user_id)
    prefs = store.get_preferences(db, user_id, profile)
    return {"user": user, "profile": profile, "base_skills": base, "course_skills": course_skills,
            "all_skills": list(dict.fromkeys(base + course_skills)), "prefs": prefs,
            "certifications": ", ".join(session.get("resume_certifications", [])),
            "interest": (profile["career_interest"] if profile else "") or ""}


def career_levels(ctx, careers):
    """Learning level (0-3) reached per career from completed courses."""
    statuses = store.course_status_map(get_db(), session["user_id"])
    levels = {}
    for career in careers:
        stages, _ = build_learning_path(career, CAREER_CATALOG[career]["skills"], ctx["base_skills"], ctx["prefs"]["free_only"])
        levels[career] = annotate_progress(stages, statuses)["level"]
    return levels


def run_ranking(ctx, k):
    levels = career_levels(ctx, CAREERS)
    prefs = ctx["prefs"]
    rows, members = rank_careers(ctx["all_skills"], ctx["certifications"], prefs["city"], prefs["experience_years"],
                                 prefs["expected_salary_lpa"], levels, k, ctx["interest"])
    return rows, members


def _float(value, low, high):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if low <= number <= high else None


# ------------------------------------------------------------------- pages -----
@bp.route("/dashboard")
@login_required
def dashboard():
    ctx = collect_user_context()
    rows, members = run_ranking(ctx, DEFAULT_K) if ctx["all_skills"] else ([], [])
    metrics = _read_json(METRICS_PATH)
    scatter = _read_json(EMBEDDING_2D_PATH)
    return render_template("m2_dashboard.html", full_name=ctx["user"]["full_name"], metrics=metrics, scatter=scatter,
                           top_rows=rows, members=members, targets=TARGETS, ensemble_loaded=bool(load_ensemble()))


@bp.route("/recommendations")
@login_required
def recommendations():
    ctx = collect_user_context()
    k = request.args.get("k", DEFAULT_K, type=int)
    k = k if k in (3, 5, 8, 10, 15) else DEFAULT_K
    rows, members = ([], [])
    if ctx["all_skills"]:
        rows, members = run_ranking(ctx, k)
        store.log_recommendations(get_db(), session["user_id"], ctx["prefs"]["city"], rows)
    metrics = _read_json(METRICS_PATH)
    return render_template("m2_recommendations.html", full_name=ctx["user"]["full_name"], rows=rows, members=members,
                           prefs=ctx["prefs"], cities=list(CITIES), k=k, skills=ctx["all_skills"],
                           course_skills=ctx["course_skills"], synthetic=bool(metrics and metrics.get("synthetic")),
                           m1_profiles=set(CAREER_PROFILES), level_names=LEVEL_NAMES)


@bp.route("/preferences", methods=["POST"])
@login_required
def preferences():
    city = request.form.get("city", "")
    experience = _float(request.form.get("experience_years"), 0, 40)
    salary_raw = request.form.get("expected_salary_lpa", "").strip()
    salary = _float(salary_raw, 1, 500) if salary_raw else None
    if salary_raw and salary is None:
        flash("Expected salary must be between 1 and 500 LPA.", "error")
    elif experience is None:
        flash("Experience must be between 0 and 40 years.", "error")
    else:
        store.save_preferences(get_db(), session["user_id"], city, experience, salary, request.form.get("free_only") == "1")
        flash("Location and salary preferences saved. Rankings and learning paths are updated.", "success")
    target = request.form.get("next") or ""
    if target.startswith("/m2/") and "//" not in target:
        return redirect(target)
    return redirect(url_for("m2.recommendations"))


@bp.route("/learning-path")
@login_required
def learning_path():
    ctx = collect_user_context()
    prefs = ctx["prefs"]
    career = request.args.get("career", "")
    if career not in CAREER_CATALOG:
        rows, _ = run_ranking(ctx, 1) if ctx["all_skills"] else ([], [])
        career = rows[0]["career"] if rows else "Software Developer"
    stages, missing = build_learning_path(career, CAREER_CATALOG[career]["skills"], ctx["base_skills"], prefs["free_only"])
    statuses = store.course_status_map(get_db(), session["user_id"])
    progress = annotate_progress(stages, statuses)
    exp = prefs["experience_years"]
    now = market_snapshot(career, prefs["city"], exp, progress["level"])
    base = market_snapshot(career, prefs["city"], exp, 0)
    projections = [{"level": lvl, "name": LEVEL_NAMES[lvl], "salary": market_snapshot(career, prefs["city"], exp, lvl)["salary_lpa"],
                    "reached": progress["level"] >= lvl} for lvl in (0, 1, 2, 3)]
    expected = prefs["expected_salary_lpa"]
    reach = next((p["name"] for p in projections if expected and p["salary"] >= expected), None)
    stage_view = [{"level": lvl, "name": STAGE_NAMES[lvl], "courses": courses} for lvl, courses in stages.items()]
    return render_template("m2_learning_path.html", full_name=ctx["user"]["full_name"], career=career, careers=CAREERS,
                           summary=CAREER_CATALOG[career]["summary"], stages=stage_view, missing=missing,
                           required=CAREER_CATALOG[career]["skills"], progress=progress, level_name=LEVEL_NAMES[progress["level"]],
                           market=now, base_market=base, projections=projections, prefs=prefs, cities=list(CITIES),
                           reach=reach, uplift=LEVEL_UPLIFT, level_names=LEVEL_NAMES, course_skills=ctx["course_skills"])


@bp.route("/learning/start", methods=["POST"])
@login_required
def learning_start():
    from .courses import COURSE_BY_ID
    course_id = request.form.get("course_id", "")
    career = request.form.get("career", "")
    course = COURSE_BY_ID.get(course_id)
    if course is None:
        return redirect(url_for("m2.learning_path", career=career))
    store.set_course_status(get_db(), session["user_id"], course_id, career, "in_progress")
    if request.form.get("ajax") == "1":
        return ("", 204)  # the page's link already opens the course in a new tab
    return redirect(course["url"])


@bp.route("/learning/complete", methods=["POST"])
@login_required
def learning_complete():
    course_id = request.form.get("course_id", "")
    career = request.form.get("career", "")
    action = request.form.get("action", "complete")
    if career not in CAREER_CATALOG:
        return redirect(url_for("m2.learning_path"))
    ctx = collect_user_context()
    stages, _ = build_learning_path(career, CAREER_CATALOG[career]["skills"], ctx["base_skills"], ctx["prefs"]["free_only"])
    valid_ids = {c["id"] for items in stages.values() for c in items}
    if course_id not in valid_ids:
        flash("That course is not part of this learning path.", "error")
        return redirect(url_for("m2.learning_path", career=career))
    db = get_db()
    before = annotate_progress(build_learning_path(career, CAREER_CATALOG[career]["skills"], ctx["base_skills"], ctx["prefs"]["free_only"])[0],
                               store.course_status_map(db, session["user_id"]))
    if action == "undo":
        store.set_course_status(db, session["user_id"], course_id, career, "reset")
        flash("Course marked as not completed.", "success")
        return redirect(url_for("m2.learning_path", career=career))
    proof = request.form.get("proof_url", "").strip()[:300]
    if proof and not re.match(r"^https?://", proof):
        proof = ""
    store.set_course_status(db, session["user_id"], course_id, career, "completed", proof)
    stages_after, _ = build_learning_path(career, CAREER_CATALOG[career]["skills"], ctx["base_skills"], ctx["prefs"]["free_only"])
    after = annotate_progress(stages_after, store.course_status_map(db, session["user_id"]))
    next_up = next((c for items in stages_after.values() for c in items if c.get("status") == "next"), None)
    message = f"Course completed. Progress {before['percent']}% → {after['percent']}%."
    if after["level"] > before["level"]:
        message += f" Level up: {LEVEL_NAMES[after['level']]}!"
    if next_up:
        message += f" Next up: {next_up['title']}."
    elif after["percent"] == 100:
        message += " You finished the whole path."
    flash(message, "success")
    return redirect(url_for("m2.learning_path", career=career))


# ------------------------------------------------------------- API & export ----
@bp.route("/api/recommend")
@login_required
def api_recommend():
    ctx = collect_user_context()
    k = request.args.get("k", DEFAULT_K, type=int) or DEFAULT_K
    rows, members = run_ranking(ctx, min(max(k, 1), len(CAREERS))) if ctx["all_skills"] else ([], [])
    return jsonify({"city": ctx["prefs"]["city"], "members": members, "recommendations": rows})


def _csv_response(rows, header, filename):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows(rows)
    resp = make_response("\ufeff" + out.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = f"attachment; filename={filename}"
    return resp


@bp.route("/export/recommendations.csv")
@login_required
def export_recommendations():
    ctx = collect_user_context()
    rows, _ = run_ranking(ctx, 15) if ctx["all_skills"] else ([], [])
    data = [[r["rank"], r["career"], r["composite"], r["confidence"], f"{r['range_low']}-{r['range_high']}", r["alignment"],
             r["demand"], r["city"], r["salary_lpa"], ", ".join(r["matched"]), ", ".join(r["missing"])] for r in rows]
    return _csv_response(data, ["Rank", "Career", "Composite score", "Model confidence %", "Model agreement range %", "Skill alignment %",
                                "Demand index (city)", "City", "Indicative salary LPA", "Matched skills", "Skills to develop"],
                         "careercast_m2_recommendations.csv")


@bp.route("/export/learning-path.csv")
@login_required
def export_learning_path():
    ctx = collect_user_context()
    career = request.args.get("career", "")
    if career not in CAREER_CATALOG:
        return redirect(url_for("m2.learning_path"))
    stages, _ = build_learning_path(career, CAREER_CATALOG[career]["skills"], ctx["base_skills"], ctx["prefs"]["free_only"])
    annotate_progress(stages, store.course_status_map(get_db(), session["user_id"]))
    data = [[STAGE_NAMES[lvl], c["title"], c["provider"], c["hours"], c["cost"], ", ".join(c["skills"]), c.get("status", ""), c["url"]]
            for lvl, items in stages.items() for c in items]
    return _csv_response(data, ["Stage", "Course", "Provider", "Hours", "Cost", "Skills gained", "Status", "Link"],
                         "careercast_learning_path_" + re.sub(r"\W+", "_", career.lower()) + ".csv")


# --------------------------------------------------------- M1 nav injection ----
NAV_HTML = (
    '<a class="nav-link m2-nav" href="{rec}"><span>★</span> Top-K Career Recommendations</a>'
    '<a class="nav-link m2-nav" href="{path}"><span>⇪</span> Learning Path</a>'
    '<a class="nav-link m2-nav" href="{dash}"><span>▥</span> Model Dashboard</a>'
)


def init_milestone2(flask_app):
    """Register the blueprint, create additive tables and add M2 links to Milestone 1's sidebar."""
    flask_app.register_blueprint(bp)
    with flask_app.app_context():
        store.ensure_tables(get_db())

    @flask_app.after_request
    def add_m2_links(response):
        try:
            if (response.mimetype == "text/html" and not response.direct_passthrough and "user_id" in session):
                body = response.get_data()
                if b'class="side-nav"' in body and b"m2-nav" not in body and b"</nav>" in body:
                    links = NAV_HTML.format(rec=url_for("m2.recommendations"), path=url_for("m2.learning_path"), dash=url_for("m2.dashboard"))
                    response.set_data(body.replace(b"</nav>", links.encode("utf-8") + b"</nav>", 1))
        except Exception:  # never break a Milestone 1 page because of the add-on links
            flask_app.logger.exception("Could not inject Milestone 2 links")
        return response

    return flask_app
