"""Additive SQLite tables for Milestone 2. Milestone 1 tables are never altered."""
import json
from datetime import datetime

from .courses import COURSE_BY_ID
from .market import DEFAULT_CITY, normalise_city

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS m2_preferences (
        user_id INTEGER PRIMARY KEY, city TEXT NOT NULL DEFAULT 'Remote (India)',
        experience_years REAL, expected_salary_lpa REAL, free_only INTEGER NOT NULL DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS m2_course_progress (
        user_id INTEGER NOT NULL, course_id TEXT NOT NULL, career TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'in_progress', proof_url TEXT NOT NULL DEFAULT '',
        started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, completed_at TIMESTAMP,
        PRIMARY KEY (user_id, course_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS m2_recommendation_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, city TEXT,
        top_career TEXT, payload_json TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
]


def ensure_tables(db):
    for statement in SCHEMA:
        db.execute(statement)
    db.commit()


def default_experience(graduation_year):
    try:
        return max(0.0, datetime.now().year - int(graduation_year))
    except (TypeError, ValueError):
        return 0.0


def get_preferences(db, user_id, profile=None):
    row = db.execute("SELECT * FROM m2_preferences WHERE user_id=?", (user_id,)).fetchone()
    grad = profile["graduation_year"] if profile is not None else None
    if row is None:
        return {"city": DEFAULT_CITY, "experience_years": min(default_experience(grad), 3.0) if grad and grad <= datetime.now().year else 0.0,
                "expected_salary_lpa": None, "free_only": False, "saved": False}
    return {"city": normalise_city(row["city"]), "experience_years": row["experience_years"] or 0.0,
            "expected_salary_lpa": row["expected_salary_lpa"], "free_only": bool(row["free_only"]), "saved": True}


def save_preferences(db, user_id, city, experience_years, expected_salary_lpa, free_only):
    db.execute("""INSERT INTO m2_preferences (user_id, city, experience_years, expected_salary_lpa, free_only, updated_at)
                  VALUES (?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(user_id) DO UPDATE SET
                  city=excluded.city, experience_years=excluded.experience_years,
                  expected_salary_lpa=excluded.expected_salary_lpa, free_only=excluded.free_only,
                  updated_at=CURRENT_TIMESTAMP""",
               (user_id, normalise_city(city), experience_years, expected_salary_lpa, 1 if free_only else 0))
    db.commit()


def course_status_map(db, user_id):
    rows = db.execute("SELECT course_id, status FROM m2_course_progress WHERE user_id=?", (user_id,)).fetchall()
    return {r["course_id"]: r["status"] for r in rows}


def set_course_status(db, user_id, course_id, career, status, proof_url=""):
    if status == "completed":
        db.execute("""INSERT INTO m2_course_progress (user_id, course_id, career, status, proof_url, completed_at)
                      VALUES (?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(user_id, course_id) DO UPDATE SET
                      status='completed', proof_url=excluded.proof_url, completed_at=CURRENT_TIMESTAMP""",
                   (user_id, course_id, career, status, proof_url))
    elif status == "in_progress":
        db.execute("""INSERT INTO m2_course_progress (user_id, course_id, career, status) VALUES (?,?,?,?)
                      ON CONFLICT(user_id, course_id) DO UPDATE SET
                      status=CASE WHEN status='completed' THEN status ELSE 'in_progress' END""",
                   (user_id, course_id, career, status))
    else:  # reset
        db.execute("DELETE FROM m2_course_progress WHERE user_id=? AND course_id=?", (user_id, course_id))
    db.commit()


def completed_course_skills(db, user_id):
    """Skills gained from completed courses (capstones add no new skill labels)."""
    skills = []
    for course_id, status in course_status_map(db, user_id).items():
        if status == "completed" and course_id in COURSE_BY_ID:
            skills.extend(COURSE_BY_ID[course_id]["skills"])
    return list(dict.fromkeys(skills))


def log_recommendations(db, user_id, city, rows):
    if not rows:
        return
    last = db.execute("SELECT top_career, city, created_at FROM m2_recommendation_log WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()
    payload = [{"career": r["career"], "composite": r["composite"], "confidence": r["confidence"]} for r in rows]
    if last and last["top_career"] == rows[0]["career"] and last["city"] == city:
        return  # don't spam the history with identical views
    db.execute("INSERT INTO m2_recommendation_log (user_id, city, top_career, payload_json) VALUES (?,?,?,?)",
               (user_id, city, rows[0]["career"], json.dumps(payload)))
    db.commit()
