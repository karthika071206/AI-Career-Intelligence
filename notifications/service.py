"""Checks job sources for each user's recommended careers and files new alerts."""
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone

from . import config, matching, providers, store


def connect():
    """Own database connection (used by the background thread, which has no Flask request)."""
    import app as m1                      # read the path at call time so tests / deployments can change it
    db = sqlite3.connect(m1.DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def _city(db, user_id):
    row = db.execute("SELECT city FROM m2_preferences WHERE user_id=?", (user_id,)).fetchone()
    return (row["city"] if row else "") or "Remote (India)"


def _fresh(job):
    if not job.get("posted_at"):
        return True
    try:
        posted = datetime.strptime(job["posted_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return True
    return datetime.now(timezone.utc) - posted <= timedelta(days=config.MAX_JOB_AGE_DAYS)


def _location_ok(job, city, any_location):
    if any_location or job.get("remote") or job["source"] in ("Adzuna", "Demo"):
        return True
    place = (job.get("location") or "").casefold()
    return not place or (city and "remote" not in city.casefold() and city.casefold().split(",")[0] in place)


def file_alerts(db, user_id, jobs, careers, city, any_location=False):
    """Match jobs to the user's careers and store alerts. Returns the number of new alerts."""
    per_career, created = {}, 0
    jobs = sorted(jobs, key=lambda j: j.get("posted_at") or "", reverse=True)       # newest first
    for job in jobs:
        if created >= config.MAX_PER_CHECK:
            break
        career = job.get("searched_for") if job.get("searched_for") in careers else matching.match_career(job["title"], careers, job.get("tags", ""))
        if not career or not _fresh(job) or not _location_ok(job, city, any_location):
            continue
        if per_career.get(career, 0) >= config.MAX_PER_CAREER:
            continue
        job_id = store.upsert_job(db, job)
        if store.add_notification(db, user_id, job_id, career):
            per_career[career] = per_career.get(career, 0) + 1
            created += 1
    db.commit()
    return created


def refresh_user(db, user_id, provider_names=None, extra_jobs=None):
    """One check for one user. Returns (new_alerts, message)."""
    settings = store.get_settings(db, user_id)
    if not settings["enabled"]:
        return 0, "Job alerts are switched off."
    careers = matching.user_careers(db, user_id)
    if not careers:
        store.set_checked(db, user_id, "No recommendations yet")
        return 0, "Open Top-K Career Recommendations first, so CareerCast knows which careers to watch."
    city = _city(db, user_id)
    jobs, problems = providers.collect(careers, city, provider_names)
    jobs += extra_jobs or []
    created = file_alerts(db, user_id, jobs, careers, city, settings["any_location"])
    status = f"{len(jobs)} postings scanned, {created} new" + (f" ({'; '.join(problems)})" if problems else "")
    store.set_checked(db, user_id, status)
    if created:
        return created, f"{created} new job alert{'s' if created != 1 else ''} for your recommended careers."
    if problems and not jobs:
        return 0, "Could not reach the job sources right now (" + "; ".join(problems) + "). Try again later."
    return 0, "No new matching jobs right now. You will be notified as soon as one appears."


def add_demo_alert(db, user_id):
    careers = matching.user_careers(db, user_id)
    if not careers:
        return 0
    return file_alerts(db, user_id, providers.demo_jobs(careers, _city(db, user_id)), careers, _city(db, user_id), True)


def refresh_all():
    """Check every user who has recommendations. Used by the background scheduler."""
    db = connect()
    try:
        store.ensure_tables(db)
        ids = [r["user_id"] for r in db.execute("SELECT DISTINCT user_id FROM m2_recommendation_log").fetchall()]
        total = 0
        for uid in ids:
            total += refresh_user(db, uid)[0]
        return total
    finally:
        db.close()


def refresh_in_background(user_id):
    def work():
        db = connect()
        try:
            refresh_user(db, user_id)
        except Exception:                 # noqa: BLE001 - never crash a worker thread silently into the web app
            pass
        finally:
            db.close()
    threading.Thread(target=work, daemon=True).start()


_scheduler = {"started": False}


def start_scheduler(logger=None):
    """Daemon thread: checks all users every CAREERCAST_NOTIFY_INTERVAL_MIN minutes (first check after one minute)."""
    if _scheduler["started"]:
        return
    _scheduler["started"] = True

    def loop():
        time.sleep(60)
        while True:
            try:
                refresh_all()
            except Exception as exc:      # noqa: BLE001
                if logger:
                    logger.warning("Job alert check failed: %s", exc)
            time.sleep(max(1, config.CHECK_INTERVAL_MIN) * 60)
    threading.Thread(target=loop, name="careercast-job-alerts", daemon=True).start()
