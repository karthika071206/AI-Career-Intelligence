"""Notifications web routes (Flask blueprint). Registered by run_notifications.py on the same app and URL."""
from datetime import datetime, timedelta

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for

from app import get_db, login_required                      # Milestone 1 helpers (read-only use)
from milestone2.routes import collect_user_context, run_ranking
from milestone2 import store as m2_store

from . import config, matching, providers, service, store

bp = Blueprint("notif", __name__, url_prefix="/notifications", template_folder="templates", static_folder="static", static_url_path="/static")


def _ensure_recommendations(db):
    """If the user never opened the recommendation page, compute and save their ranking so there is something to watch."""
    uid = session["user_id"]
    if matching.user_careers(db, uid):
        return
    try:
        ctx = collect_user_context()
        if ctx["all_skills"]:
            rows, _ = run_ranking(ctx, config.TOP_CAREERS)
            m2_store.log_recommendations(db, uid, ctx["prefs"]["city"], rows)
    except Exception:                                       # noqa: BLE001 - recommendations are optional here
        pass


def _stale(last_checked):
    try:
        return datetime.utcnow() - datetime.strptime(str(last_checked)[:19], "%Y-%m-%d %H:%M:%S") > timedelta(minutes=config.PAGE_REFRESH_MIN)
    except ValueError:
        return True


@bp.route("/")
@login_required
def center():
    db, uid = get_db(), session["user_id"]
    _ensure_recommendations(db)
    settings = store.get_settings(db, uid)
    if settings["enabled"] and _stale(settings["last_checked"]):
        service.refresh_in_background(uid)                  # network work happens off the request thread
    show = "unread" if request.args.get("show") == "unread" else "all"
    careers = matching.user_careers(db, uid)
    city = service._city(db, uid)
    watched = [{"career": c, "links": matching.board_links(c, city)} for c in careers]
    ctx = collect_user_context()
    return render_template("notif_center.html", full_name=ctx["user"]["full_name"], items=store.list_items(db, uid, show == "unread"),
                           unread=store.unread_count(db, uid), show=show, settings=settings, watched=watched, city=city,
                           sources=config.PROVIDERS, adzuna=bool(config.ADZUNA_APP_ID and config.ADZUNA_APP_KEY), interval=config.CHECK_INTERVAL_MIN)


@bp.route("/go/<int:item_id>")
@login_required
def go(item_id):
    """Mark the alert as read and send the user to the job's application page."""
    db, uid = get_db(), session["user_id"]
    item = store.get_item(db, uid, item_id)
    if item is None or not str(item["url"]).lower().startswith(("http://", "https://")):
        abort(404)
    store.mark_read(db, uid, item_id)
    return redirect(item["url"])


@bp.route("/api/unread")
@login_required
def api_unread():
    db, uid = get_db(), session["user_id"]
    latest = store.list_items(db, uid, True, 3)
    return jsonify(unread=store.unread_count(db, uid),
                   latest=[{"id": i["id"], "title": i["title"], "company": i["company"], "career": i["career"]} for i in latest],
                   url=url_for("notif.center"))


@bp.route("/check", methods=["POST"])
@login_required
def check():
    db, uid = get_db(), session["user_id"]
    _ensure_recommendations(db)
    created, message = service.refresh_user(db, uid)
    flash(message, "success" if created else "info")
    return redirect(url_for("notif.center"))


@bp.route("/demo", methods=["POST"])
@login_required
def demo():
    db, uid = get_db(), session["user_id"]
    _ensure_recommendations(db)
    created = service.add_demo_alert(db, uid)
    flash("Simulated job alert added. Its Apply button opens a real job-search page." if created
          else "Open Top-K Career Recommendations first so there is a career to alert you about.", "success" if created else "error")
    return redirect(url_for("notif.center"))


@bp.route("/read-all", methods=["POST"])
@login_required
def read_all():
    store.mark_read(get_db(), session["user_id"])
    return redirect(url_for("notif.center"))


@bp.route("/<int:item_id>/dismiss", methods=["POST"])
@login_required
def dismiss(item_id):
    store.dismiss(get_db(), session["user_id"], item_id)
    return redirect(url_for("notif.center", show=request.args.get("show", "all")))


@bp.route("/settings", methods=["POST"])
@login_required
def settings():
    store.save_settings(get_db(), session["user_id"], request.form.get("enabled") == "1", request.form.get("any_location") == "1")
    flash("Notification settings saved.", "success")
    return redirect(url_for("notif.center"))


# --------------------------------------------------------------- injection into every page ----
NAV_HTML = '<a class="nav-link notif-nav" href="{url}"><span>🔔</span> Notifications<b class="notif-count" id="notif-count"{hide}>{n}</b></a>'
SCRIPT_HTML = ('<script id="notif-poll" data-url="{api}">(function(){var el=document.getElementById("notif-poll"),last=null;'
               'function tick(){fetch(el.dataset.url,{credentials:"same-origin"}).then(function(r){return r.ok?r.json():null}).then(function(d){'
               'if(!d)return;var b=document.getElementById("notif-count");if(b){b.textContent=d.unread;b.hidden=!d.unread}'
               'if(last!==null&&d.unread>last&&d.latest.length){var t=document.createElement("a");t.className="notif-toast";t.href=d.url;'
               't.textContent="🔔 New job for you: "+d.latest[0].title+(d.latest[0].company?" at "+d.latest[0].company:"");document.body.appendChild(t);'
               'setTimeout(function(){t.remove()},9000)}last=d.unread}).catch(function(){})}tick();setInterval(tick,60000)})();</script>')


def init_notifications(flask_app):
    """Register the blueprint, create additive tables and add the Notifications link to every sidebar."""
    flask_app.register_blueprint(bp)
    with flask_app.app_context():
        store.ensure_tables(get_db())

    @flask_app.after_request
    def add_notification_ui(response):
        try:
            if response.mimetype == "text/html" and not response.direct_passthrough and "user_id" in session:
                body = response.get_data()
                changed = False
                if b'class="side-nav"' in body and b"notif-nav" not in body and b"</nav>" in body:
                    n = store.unread_count(get_db(), session["user_id"])
                    link = NAV_HTML.format(url=url_for("notif.center"), n=n, hide="" if n else " hidden")
                    body = body.replace(b"</nav>", link.encode("utf-8") + b"</nav>", 1)
                    changed = True
                if b"notif-nav" in body and b"notif-poll" not in body and b"</body>" in body:
                    css = f'<link rel="stylesheet" href="{url_for("notif.static", filename="notif.css")}">'
                    body = body.replace(b"</body>", (css + SCRIPT_HTML.replace("{api}", url_for("notif.api_unread"))).encode("utf-8") + b"</body>", 1)
                    changed = True
                if changed:
                    response.set_data(body)
        except Exception:  # never break an earlier page because of the add-on link
            flask_app.logger.exception("Could not inject the Notifications link")
        return response

    return flask_app
