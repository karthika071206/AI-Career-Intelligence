"""Milestone 4 web routes (Flask blueprint): Account Settings, Security Settings and Help & Support.

Registered by run_milestone4.py on the same app and URL. Pages: /dashboard/settings and /dashboard/support.
"""
import re
import secrets
import sqlite3
import time
from pathlib import Path

from flask import (Blueprint, abort, flash, make_response, redirect, render_template, request, send_from_directory,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from app import BASE_DIR, get_db, login_required                 # Milestone 1 helpers (read-only use)
from milestone2 import store as m2_store
from milestone2.market import CITIES

from . import config, store

bp = Blueprint("m4", __name__, url_prefix="/dashboard", template_folder="templates", static_folder="static", static_url_path="/m4-static")

AVATAR_DIR = Path(BASE_DIR) / "user_uploads" / "avatars"
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
_FAILS = {}            # user_id -> [timestamps of wrong current-password attempts]


# ------------------------------------------------------------------ helpers
def device_label(ua):
    ua = ua or ""
    browser = ("Edge" if "Edg/" in ua else "Opera" if "OPR/" in ua else "Chrome" if "Chrome/" in ua
               else "Firefox" if "Firefox/" in ua else "Safari" if "Safari/" in ua else "Browser")
    system = ("Windows" if "Windows" in ua else "Android" if "Android" in ua else "iOS" if ("iPhone" in ua or "iPad" in ua)
              else "macOS" if "Mac OS X" in ua else "Linux" if "Linux" in ua else "Unknown OS")
    return f"{browser} on {system}"


def password_problem(pw):
    if len(pw) < config.MIN_PASSWORD_LEN or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return f"Use at least {config.MIN_PASSWORD_LEN} characters, including letters and numbers."
    return None


def _locked(uid):
    now = time.time()
    recent = [t for t in _FAILS.get(uid, []) if now - t < config.PASSWORD_LOCK_MIN * 60]
    _FAILS[uid] = recent
    return len(recent) >= config.PASSWORD_ATTEMPTS


def _verify_current(db, uid, password):
    """True when the typed current password is right. Repeated failures lock this check for a while."""
    if _locked(uid):
        flash(f"Too many incorrect attempts. Try again in {config.PASSWORD_LOCK_MIN} minutes.", "error")
        return False
    row = db.execute("SELECT password_hash FROM users WHERE id=?", (uid,)).fetchone()
    if row and check_password_hash(row["password_hash"], password):
        _FAILS.pop(uid, None)
        return True
    _FAILS.setdefault(uid, []).append(time.time())
    flash("Your current password is incorrect.", "error")
    return False


def _unread(db, uid):
    try:
        from notifications import store as nstore
        return nstore.unread_count(db, uid)
    except Exception:                                            # noqa: BLE001 - Notifications is optional here
        return 0


def _common(db, uid, active):
    acct = store.get_account(db, uid)
    return {"acct": acct, "active": active, "unread": _unread(db, uid), "support_email": config.SUPPORT_EMAIL,
            "initial": (acct["full_name"][:1] or "?").upper(), "avatar_v": acct["avatar_file"]}


def _sniff_image(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _go(tab="account"):
    return redirect(url_for("m4.settings", tab=tab))


# ------------------------------------------------------------------ Settings page
@bp.route("/settings")
@login_required
def settings():
    db, uid = get_db(), session["user_id"]
    tab = request.args.get("tab", "account")
    tab = tab if tab in ("account", "security") else "account"
    ctx = _common(db, uid, "settings")
    prefs = m2_store.get_preferences(db, uid)
    roles = list(config.ROLES)
    if ctx["acct"]["role"] and ctx["acct"]["role"] not in roles:
        roles.insert(0, ctx["acct"]["role"])                      # keep the value already saved on the profile page
    current_sid = session.get("m4_sid")
    sessions = [{"id": s["id"], "device": s["device"], "ip": s["ip"], "created_at": s["created_at"], "last_seen": s["last_seen"],
                 "current": s["sid"] == current_sid} for s in store.list_sessions(db, uid)]
    return render_template("m4_settings.html", tab=tab, roles=roles, cities=list(CITIES), city=prefs["city"], sessions=sessions,
                           min_len=config.MIN_PASSWORD_LEN, **ctx)


@bp.route("/settings/profile", methods=["POST"])
@login_required
def save_profile():
    db, uid = get_db(), session["user_id"]
    current = store.get_account(db, uid)
    name = request.form.get("full_name", "").strip()
    role = request.form.get("preferred_role", "").strip()
    city = request.form.get("preferred_location", "").strip()
    education = request.form.get("education", "").strip()
    mobile = request.form.get("mobile", "").strip()
    digits = re.sub(r"\D", "", mobile)
    if not name or len(name) > 100:
        flash("Enter your name (up to 100 characters).", "error")
    elif role not in config.ROLES and role != current["role"]:
        flash("Choose a preferred role from the list.", "error")
    elif city not in CITIES:
        flash("Choose a preferred location from the list.", "error")
    elif not education or len(education) > 100:
        flash("Enter your education (up to 100 characters).", "error")
    elif mobile and (not re.fullmatch(r"\+?[0-9][0-9\s\-]{5,19}", mobile) or not 7 <= len(digits) <= 15):
        flash("Enter a valid mobile number, for example +91 98765 43210.", "error")
    else:
        try:
            prefs = m2_store.get_preferences(db, uid)
            m2_store.save_preferences(db, uid, city, prefs["experience_years"], prefs["expected_salary_lpa"], prefs["free_only"])
            store.save_profile(db, uid, name, role, city, education, mobile)
            flash("Profile details saved.", "success")
        except sqlite3.Error:
            db.rollback()
            flash("Could not save your details. Check the VS Code terminal for details.", "error")
    return _go("account")


@bp.route("/settings/email", methods=["POST"])
@login_required
def update_email():
    db, uid = get_db(), session["user_id"]
    new = request.form.get("email", "").strip().lower()
    if not EMAIL_RE.fullmatch(new) or len(new) > 254:
        flash("Enter a valid email address.", "error")
    elif new == store.get_account(db, uid)["email"]:
        flash("That is already your email address.", "info")
    elif _verify_current(db, uid, request.form.get("current_password", "")):
        try:
            db.execute("UPDATE users SET email=? WHERE id=?", (new, uid))
            db.commit()
            flash("Email address updated. Use it the next time you sign in.", "success")
        except sqlite3.IntegrityError:
            db.rollback()
            flash("Another account already uses that email address.", "error")
    return _go("account")


@bp.route("/settings/avatar", methods=["POST"])
@login_required
def upload_avatar():
    db, uid = get_db(), session["user_id"]
    file = request.files.get("avatar")
    data = file.read(config.MAX_AVATAR_BYTES + 1) if file and file.filename else b""
    ext = _sniff_image(data) if data else None
    if not data:
        flash("Choose an image to upload.", "error")
    elif len(data) > config.MAX_AVATAR_BYTES:
        flash("The picture must be 2 MB or smaller.", "error")
    elif ext is None:
        flash("Upload a PNG, JPG or WEBP image.", "error")
    else:
        AVATAR_DIR.mkdir(parents=True, exist_ok=True)
        name = f"u{uid}_{secrets.token_hex(6)}.{ext}"
        (AVATAR_DIR / name).write_bytes(data)
        _delete_avatar(store.get_account(db, uid)["avatar_file"])
        store.set_avatar(db, uid, name)
        flash("Profile picture updated.", "success")
    return _go("account")


def _delete_avatar(name):
    if name and re.fullmatch(r"u\d+_[0-9a-f]+\.(png|jpg|webp)", name):
        try:
            (AVATAR_DIR / name).unlink()
        except OSError:
            pass


@bp.route("/settings/avatar/remove", methods=["POST"])
@login_required
def remove_avatar():
    db, uid = get_db(), session["user_id"]
    _delete_avatar(store.get_account(db, uid)["avatar_file"])
    store.set_avatar(db, uid, "")
    flash("Profile picture removed.", "success")
    return _go("account")


@bp.route("/avatar")
@login_required
def avatar():
    """Serve only the signed-in user's own picture."""
    name = store.get_account(get_db(), session["user_id"])["avatar_file"]
    if not name or not re.fullmatch(r"u\d+_[0-9a-f]+\.(png|jpg|webp)", name) or not (AVATAR_DIR / name).exists():
        abort(404)
    resp = make_response(send_from_directory(AVATAR_DIR, name))
    resp.headers["Cache-Control"] = "private, max-age=3600"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


# ------------------------------------------------------------------ Security
@bp.route("/settings/password", methods=["POST"])
@login_required
def change_password():
    db, uid = get_db(), session["user_id"]
    current, new, confirm = (request.form.get(k, "") for k in ("current_password", "new_password", "confirm_password"))
    problem = password_problem(new)
    if not current or not new or not confirm:
        flash("Please complete every password field.", "error")
    elif problem:
        flash(problem, "error")
    elif new != confirm:
        flash("The new passwords do not match.", "error")
    elif new == current:
        flash("Choose a password different from your current one.", "error")
    elif _verify_current(db, uid, current):
        db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new), uid))
        db.commit()
        ended = store.revoke(db, uid, except_sid=session.get("m4_sid"))
        flash("Password changed." + (f" {ended} other device{'s were' if ended != 1 else ' was'} signed out." if ended else ""), "success")
    return _go("security")


@bp.route("/settings/sessions/<int:row_id>/revoke", methods=["POST"])
@login_required
def revoke_session(row_id):
    ok = store.revoke(get_db(), session["user_id"], row_id=row_id, except_sid=session.get("m4_sid"))
    flash("That device was signed out." if ok else "Session not found.", "success" if ok else "error")
    return _go("security")


@bp.route("/settings/sessions/revoke-others", methods=["POST"])
@login_required
def revoke_others():
    n = store.revoke(get_db(), session["user_id"], except_sid=session.get("m4_sid"))
    flash(f"Signed out of {n} other device{'s' if n != 1 else ''}." if n else "There are no other active sessions.", "success" if n else "info")
    return _go("security")


@bp.route("/settings/logout-all", methods=["POST"])
@login_required
def logout_all():
    db, uid = get_db(), session["user_id"]
    store.revoke(db, uid, except_sid=session.get("m4_sid"))
    if session.get("m4_sid"):
        store.revoke_sid(db, session["m4_sid"])
    session.clear()
    flash("You were signed out of every device.", "success")
    return redirect(url_for("login"))


# ------------------------------------------------------------------ Help & Support
_FAQ_LINKS = {"m1_resume": "resume_analyzer", "m2_learning": "m2.learning_path", "m3_interview": "m3.interview_home",
              "notif": "notif.center", "m4_settings": "m4.settings"}


@bp.route("/support", methods=["GET", "POST"])
@login_required
def support():
    db, uid = get_db(), session["user_id"]
    topic, message = config.TOPICS[0], ""
    if request.method == "POST":
        topic = request.form.get("topic", "")
        message = request.form.get("message", "").strip()
        if topic not in config.TOPICS:
            flash("Choose a topic.", "error")
            topic = config.TOPICS[0]
        elif not config.SUPPORT_MIN_CHARS <= len(message) <= config.SUPPORT_MAX_CHARS:
            flash(f"Your message must be {config.SUPPORT_MIN_CHARS}-{config.SUPPORT_MAX_CHARS} characters.", "error")
        elif store.requests_last_hour(db, uid) >= config.MAX_SUPPORT_PER_HOUR:
            flash("You have sent several requests in the last hour. Please wait a little before sending another.", "error")
        else:
            rid = store.add_request(db, uid, topic, message)
            flash(f"Request #{rid} sent. You can follow it under Your recent requests.", "success")
            return redirect(url_for("m4.support"))
    faqs = [{"q": q, "a": a, "url": url_for(_FAQ_LINKS[k]), "label": label} for q, a, k, label in config.FAQS]
    return render_template("m4_support.html", topics=config.TOPICS, topic=topic, message=message, faqs=faqs,
                           requests=store.recent_requests(db, uid), max_chars=config.SUPPORT_MAX_CHARS,
                           **_common(db, uid, "support"))


def _track(db, endpoint):
    """Record this browser as an active session; end it when it was revoked from another device."""
    uid, sid = session["user_id"], session.get("m4_sid")
    if endpoint == "logout" and request.method == "POST":
        if sid:
            store.revoke_sid(db, sid)
        return None
    if sid:
        row = store.session_state(db, sid)
        if row is None or row["revoked"] or row["user_id"] != uid:
            session.clear()
            flash("You were signed out because this session was ended from another device.", "error")
            return redirect(url_for("login"))
        if (row["idle"] or 0) >= config.SESSION_TOUCH_SECONDS:
            store.touch_session(db, sid)
    else:
        sid = store.new_sid()
        store.register_session(db, uid, sid, device_label(request.headers.get("User-Agent", "")), request.remote_addr or "")
        session["m4_sid"] = sid
    return None


# ------------------------------------------------------------------ wiring into the existing app
NAV_HTML = ('<a class="nav-link m4-nav" href="{settings}"><span>⚙</span> Settings</a>'
            '<a class="nav-link m4-nav" href="{support}"><span>?</span> Help &amp; Support</a>')


SIDEBAR_FIX = ('<style id="m4-scroll">.sidebar{overflow-y:auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:#4a5075 transparent}'
               '.sidebar::-webkit-scrollbar{width:6px}.sidebar::-webkit-scrollbar-thumb{background:#4a5075;border-radius:6px}'
               '.sidebar .sidebar-bottom{flex:none;padding-top:12px}</style>')


def init_milestone4(flask_app):
    """Register the blueprint, create additive tables, track sign-in sessions and add Settings / Help & Support to every sidebar."""
    flask_app.register_blueprint(bp)
    with flask_app.app_context():
        store.ensure_tables(get_db())

    @flask_app.before_request
    def track_session():
        endpoint = request.endpoint or ""
        if not session.get("user_id") or endpoint.endswith("static"):
            return None
        db = get_db()
        try:
            return _track(db, endpoint)
        except sqlite3.OperationalError:                         # tables missing (e.g. a fresh database file): create them and retry once
            store.ensure_tables(db)
            return _track(db, endpoint)

    @flask_app.after_request
    def add_settings_links(response):
        try:
            if response.mimetype == "text/html" and not response.direct_passthrough and "user_id" in session:
                body = response.get_data()
                changed = False
                if b'class="side-nav"' in body and b"m4-nav" not in body and b"</nav>" in body:
                    link = NAV_HTML.format(settings=url_for("m4.settings"), support=url_for("m4.support"))
                    body = body.replace(b"</nav>", link.encode("utf-8") + b"</nav>", 1)
                    changed = True
                if b'class="sidebar"' in body and b"m4-scroll" not in body and b"</body>" in body:
                    body = body.replace(b"</body>", SIDEBAR_FIX.encode("utf-8") + b"</body>", 1)   # long menu scrolls instead of being cut off
                    changed = True
                if changed:
                    response.set_data(body)
        except Exception:                                        # never break an earlier page because of the add-on links
            flask_app.logger.exception("Could not inject the Settings links")
        return response

    return flask_app
