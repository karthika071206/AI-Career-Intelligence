"""Milestone 3 web routes (Flask blueprint). Registered by run_milestone3.py on the same app and the same URL."""
import json
from datetime import datetime

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, session, url_for

from app import get_db, login_required  # Milestone 1 helpers (read-only use)
from milestone2.routes import collect_user_context  # Milestone 2 helper: the user's skills and preferences

from . import config, registry, reports, skillgap, store
from .interview import llm
from .interview.evaluator import evaluate_session
from .interview.generator import TYPE_LABELS, build_interview, clamp_count, public_view
from .interview.performance import analyze, trend
from .roles import ROLE_NAMES, ROLES, resolve_role

bp = Blueprint("m3", __name__, url_prefix="/m3", template_folder="templates", static_folder="static", static_url_path="/static")

TYPE_INFO = {
    "Technical": "Concept questions on the skills your role needs.",
    "HR": "Behavioural questions answered with the STAR method.",
    "Aptitude": "Quantitative and logical reasoning (multiple choice).",
    "Coding": "Python problems checked against test cases, plus algorithm questions.",
    "Mixed": "A balanced round: HR, aptitude, technical and coding.",
}


def _session_or_404(session_id):
    data = store.get_session(get_db(), session["user_id"], session_id)
    if data is None:
        abort(404)
    return data


def _seconds_since(timestamp):
    try:
        started = datetime.strptime(str(timestamp)[:19], "%Y-%m-%d %H:%M:%S")
        return max(0, int((datetime.utcnow() - started).total_seconds()))
    except ValueError:
        return 0


# ----------------------------------------------------------- interview practice ----
@bp.route("/interview")
@login_required
def interview_home():
    ctx = collect_user_context()
    history = store.history(get_db(), session["user_id"], 8)
    default_role = resolve_role(ctx["interest"]) or "Python Developer"
    for name in ROLE_NAMES:                       # pre-select a role that matches the profile's career interest
        if ctx["interest"] and ctx["interest"].casefold() in name.casefold():
            default_role = name
    return render_template("m3_interview_home.html", full_name=ctx["user"]["full_name"], roles=ROLE_NAMES, types=TYPE_LABELS, type_info=TYPE_INFO,
                           default_role=request.args.get("role") or default_role, default_type=request.args.get("type") or "Technical",
                           default_count=clamp_count(request.args.get("count", config.QUESTIONS_DEFAULT)), qmin=config.QUESTIONS_MIN, qmax=config.QUESTIONS_MAX,
                           history=history, ai_mode=llm.available(), run_code=config.RUN_CODE)


@bp.route("/interview/start", methods=["POST"])
@login_required
def interview_start():
    role = resolve_role(request.form.get("role"))
    itype = next((t for t in TYPE_LABELS if t == request.form.get("interview_type")), None)
    if role is None or itype is None:
        flash("Choose a job role and an interview type to begin.", "error")
        return redirect(url_for("m3.interview_home"))
    count = clamp_count(request.form.get("count"))
    questions = build_interview(role, itype, count)
    sid = store.create_session(get_db(), session["user_id"], role, itype, questions)
    return redirect(url_for("m3.interview_practice", session_id=sid, q=1))


@bp.route("/interview/<int:session_id>")
@login_required
def interview_practice(session_id):
    data = _session_or_404(session_id)
    if data["status"] == "submitted":
        return redirect(url_for("m3.interview_results", session_id=session_id))
    total = len(data["questions"])
    number = min(max(request.args.get("q", 1, type=int), 1), total)
    index = number - 1
    question = public_view(data["questions"][index])
    answers = store.get_answers(get_db(), session_id)
    saved = answers.get(index, "")
    if question["kind"] == "code" and not saved:
        saved = question.get("starter", "")
    answered = {i for i, a in answers.items() if str(a).strip() and not (data["questions"][i]["kind"] == "code" and str(a).strip() == data["questions"][i].get("starter", "").strip())}
    return render_template("m3_interview_practice.html", full_name="", data=data, question=question, number=number, total=total, saved=saved,
                           answered=answered, elapsed=_seconds_since(data["created_at"]))


@bp.route("/interview/<int:session_id>/answer", methods=["POST"])
@login_required
def interview_answer(session_id):
    data = _session_or_404(session_id)
    if data["status"] == "submitted":
        return redirect(url_for("m3.interview_results", session_id=session_id))
    total = len(data["questions"])
    current = min(max(request.form.get("q", 1, type=int), 1), total)
    kind = data["questions"][current - 1]["kind"]
    answer = (request.form.get("answer") or "").strip()[:6000]
    if kind == "code" and answer == data["questions"][current - 1].get("starter", "").strip():
        answer = ""
    store.save_answer(get_db(), session_id, current - 1, answer)
    action = request.form.get("action", "next")
    if action == "submit":
        return redirect(url_for("m3.interview_submit_page", session_id=session_id))
    goto = request.form.get("goto", type=int)
    if goto:
        target = goto
    elif action == "prev":
        target = current - 1
    else:
        target = current + 1
    return redirect(url_for("m3.interview_practice", session_id=session_id, q=min(max(target, 1), total)))


@bp.route("/interview/<int:session_id>/review")
@login_required
def interview_submit_page(session_id):
    data = _session_or_404(session_id)
    if data["status"] == "submitted":
        return redirect(url_for("m3.interview_results", session_id=session_id))
    answers = store.get_answers(get_db(), session_id)
    rows = []
    for i, q in enumerate(data["questions"]):
        text = str(answers.get(i, "")).strip()
        rows.append({"number": i + 1, "type": q["type"], "topic": q["topic"], "answered": bool(text)})
    return render_template("m3_interview_review.html", data=data, rows=rows, unanswered=sum(1 for r in rows if not r["answered"]))


@bp.route("/interview/<int:session_id>/submit", methods=["POST"])
@login_required
def interview_submit(session_id):
    data = _session_or_404(session_id)
    if data["status"] == "submitted":
        return redirect(url_for("m3.interview_results", session_id=session_id))
    db = get_db()
    answers = store.get_answers(db, session_id)
    evaluations = evaluate_session(data["questions"], answers)
    seconds = _seconds_since(data["created_at"])
    analysis = analyze(data["questions"], evaluations, seconds)
    engine = "ai" if any(e["engine"] == "ai" for e in evaluations) else "offline"
    store.finish_session(db, session_id, evaluations, analysis, engine, seconds)
    flash(f"Interview submitted. You scored {analysis['percent']}% ({analysis['grade']}).", "success")
    return redirect(url_for("m3.interview_results", session_id=session_id))


@bp.route("/interview/<int:session_id>/results")
@login_required
def interview_results(session_id):
    data = _session_or_404(session_id)
    if data["status"] != "submitted":
        return redirect(url_for("m3.interview_practice", session_id=session_id, q=1))
    db = get_db()
    evaluations = [store.get_evaluations(db, session_id).get(i) for i in range(len(data["questions"]))]
    answers = store.get_answers(db, session_id)
    submitted = [h for h in reversed(store.history(db, session["user_id"], 50)) if h["status"] == "submitted"]
    items = []
    for i, (q, ev) in enumerate(zip(data["questions"], evaluations)):
        shown = answers.get(i, "")
        if q["kind"] == "mcq" and str(shown).isdigit() and int(shown) < len(q["options"]):
            shown = q["options"][int(shown)]
        items.append({"number": i + 1, "q": q, "ev": ev, "answer": shown})
    return render_template("m3_interview_results.html", data=data, analysis=data["analysis"], items=items, note=trend(submitted),
                           engine=data["engine"], role_known=data["role"] in ROLES)


@bp.route("/interview/<int:session_id>/export.csv")
@login_required
def interview_export(session_id):
    data = _session_or_404(session_id)
    if data["status"] != "submitted":
        return redirect(url_for("m3.interview_practice", session_id=session_id, q=1))
    db = get_db()
    evaluations = [store.get_evaluations(db, session_id).get(i) for i in range(len(data["questions"]))]
    body = reports.interview_csv(data, evaluations, store.get_answers(db, session_id))
    return Response(body, mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename=careercast_interview_{session_id}.csv"})


@bp.route("/interview/history")
@login_required
def interview_history():
    rows = store.history(get_db(), session["user_id"], 100)
    done = [r for r in reversed(rows) if r["status"] == "submitted"]
    best = max((r["percent"] for r in done), default=None)
    average = round(sum(r["percent"] for r in done) / len(done), 1) if done else None
    return render_template("m3_interview_history.html", rows=rows, done=done, best=best, average=average, note=trend(done))


# ------------------------------------------------------------------ skill gap ----
def _gap_for_request():
    ctx = collect_user_context()
    role = resolve_role(request.values.get("role")) or resolve_role(ctx["interest"]) or "Python Developer"
    weak = store.weak_topics(get_db(), session["user_id"])
    return ctx, skillgap.analyze(ctx["all_skills"], role, weak), weak


@bp.route("/skill-gap", methods=["GET", "POST"])
@login_required
def skill_gap():
    ctx, report, weak = _gap_for_request()
    return render_template("m3_skill_gap.html", full_name=ctx["user"]["full_name"], report=report, roles=ROLE_NAMES, weak=weak, skills=ctx["all_skills"])


@bp.route("/export/skill-gap.csv")
@login_required
def skill_gap_csv():
    _, report, _ = _gap_for_request()
    return Response(reports.gap_csv(report), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=careercast_skill_gap_" + report["role"].lower().replace(" ", "_").replace("/", "") + ".csv"})


@bp.route("/export/skill-gap.pdf")
@login_required
def skill_gap_pdf():
    ctx, report, _ = _gap_for_request()
    try:
        pdf = reports.gap_pdf(report, ctx["user"]["full_name"])
    except ImportError:
        flash("PDF export needs the reportlab package: pip install reportlab", "error")
        return redirect(url_for("m3.skill_gap", role=report["role"]))
    return Response(pdf, mimetype="application/pdf", headers={"Content-Disposition": "attachment; filename=careercast_skill_gap.pdf"})


# ------------------------------------------------------------ API and registry ----
@bp.route("/platform")
@login_required
def platform():
    ctx = collect_user_context()
    return render_template("m3_platform.html", full_name=ctx["user"]["full_name"], registry=registry.read_registry(), gate=registry.gate_status(),
                           benchmark=registry.read_benchmark(), endpoints=registry.ENDPOINTS, min_f1=config.MIN_MACRO_F1, p95=config.API_P95_TARGET_MS,
                           ai_mode=llm.available())


# --------------------------------------------------------------- nav injection ----
NAV_HTML = (
    '<a class="nav-link m3-nav" href="{interview}"><span>🎤</span> Interview Practice</a>'
    '<a class="nav-link m3-nav" href="{gap}"><span>⌁</span> Skill Gap Report</a>'
    '<a class="nav-link m3-nav" href="{platform}"><span>⚙</span> API &amp; Model Registry</a>'
)


def init_milestone3(flask_app):
    """Register the blueprint, create additive tables and add the Milestone 3 links to every sidebar."""
    flask_app.register_blueprint(bp)
    with flask_app.app_context():
        store.ensure_tables(get_db())

    @flask_app.after_request
    def add_m3_links(response):
        try:
            if response.mimetype == "text/html" and not response.direct_passthrough and "user_id" in session:
                body = response.get_data()
                if b'class="side-nav"' in body and b"m3-nav" not in body and b"</nav>" in body:
                    links = NAV_HTML.format(interview=url_for("m3.interview_home"), gap=url_for("m3.skill_gap"), platform=url_for("m3.platform"))
                    response.set_data(body.replace(b"</nav>", links.encode("utf-8") + b"</nav>", 1))
        except Exception:  # never break an earlier page because of the add-on links
            flask_app.logger.exception("Could not inject Milestone 3 links")
        return response

    return flask_app
