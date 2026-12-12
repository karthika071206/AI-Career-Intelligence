"""Additive SQLite tables for Milestone 4. Existing tables are never altered (only read / updated by value)."""
import secrets

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS m4_user_settings (
        user_id INTEGER PRIMARY KEY, mobile TEXT NOT NULL DEFAULT '', preferred_location TEXT NOT NULL DEFAULT '',
        preferred_role TEXT NOT NULL DEFAULT '', avatar_file TEXT NOT NULL DEFAULT '', updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS m4_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, sid TEXT NOT NULL UNIQUE,
        device TEXT NOT NULL DEFAULT '', ip TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP, revoked INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS m4_support_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, topic TEXT NOT NULL, message TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Open', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
]


def ensure_tables(db):
    for statement in SCHEMA:
        db.execute(statement)
    db.execute("DELETE FROM m4_sessions WHERE last_seen < datetime('now','-30 days')")
    db.commit()


# ------------------------------------------------------------------ account
def get_account(db, user_id):
    user = db.execute("SELECT id, full_name, email FROM users WHERE id=?", (user_id,)).fetchone()
    prof = db.execute("SELECT education, career_interest FROM profiles WHERE user_id=?", (user_id,)).fetchone()
    extra = db.execute("SELECT * FROM m4_user_settings WHERE user_id=?", (user_id,)).fetchone()
    return {
        "id": user["id"], "full_name": user["full_name"], "email": user["email"],
        "education": prof["education"] if prof else "",
        "role": (extra["preferred_role"] if extra and extra["preferred_role"] else (prof["career_interest"] if prof else "")) or "",
        "location": extra["preferred_location"] if extra else "",
        "mobile": extra["mobile"] if extra else "",
        "avatar_file": extra["avatar_file"] if extra else "",
    }


def _ensure_row(db, user_id):
    db.execute("INSERT OR IGNORE INTO m4_user_settings (user_id) VALUES (?)", (user_id,))


def save_profile(db, user_id, name, role, location, education, mobile):
    db.execute("UPDATE users SET full_name=? WHERE id=?", (name, user_id))
    db.execute("INSERT OR IGNORE INTO profiles (user_id) VALUES (?)", (user_id,))
    db.execute("UPDATE profiles SET education=?, career_interest=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?", (education, role, user_id))
    _ensure_row(db, user_id)
    db.execute("UPDATE m4_user_settings SET mobile=?, preferred_location=?, preferred_role=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?",
               (mobile, location, role, user_id))
    db.commit()


def set_avatar(db, user_id, filename):
    _ensure_row(db, user_id)
    db.execute("UPDATE m4_user_settings SET avatar_file=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?", (filename, user_id))
    db.commit()


# ------------------------------------------------------------------ sessions
def new_sid():
    return secrets.token_urlsafe(24)


def register_session(db, user_id, sid, device, ip):
    db.execute("INSERT OR IGNORE INTO m4_sessions (user_id, sid, device, ip) VALUES (?,?,?,?)", (user_id, sid, device[:120], ip[:64]))
    db.commit()


def session_state(db, sid):
    """Return (row or None). A revoked or unknown sid means the browser must sign in again."""
    return db.execute("SELECT id, user_id, revoked, CAST((julianday('now') - julianday(last_seen)) * 86400 AS INTEGER) AS idle FROM m4_sessions WHERE sid=?", (sid,)).fetchone()


def touch_session(db, sid):
    db.execute("UPDATE m4_sessions SET last_seen=CURRENT_TIMESTAMP WHERE sid=?", (sid,))
    db.commit()


def list_sessions(db, user_id, max_idle_hours=8):
    return db.execute("""SELECT id, sid, device, ip, created_at, last_seen FROM m4_sessions
                         WHERE user_id=? AND revoked=0 AND last_seen > datetime('now', ?) ORDER BY last_seen DESC""",
                      (user_id, f"-{int(max_idle_hours)} hours")).fetchall()


def revoke(db, user_id, row_id=None, except_sid=None):
    """Revoke one session (row_id) or every session except the current one. Returns how many were revoked."""
    if row_id is not None:
        cur = db.execute("UPDATE m4_sessions SET revoked=1 WHERE id=? AND user_id=? AND sid<>? AND revoked=0", (row_id, user_id, except_sid or ""))
    else:
        cur = db.execute("UPDATE m4_sessions SET revoked=1 WHERE user_id=? AND sid<>? AND revoked=0", (user_id, except_sid or ""))
    db.commit()
    return cur.rowcount


def revoke_sid(db, sid):
    db.execute("UPDATE m4_sessions SET revoked=1 WHERE sid=?", (sid,))
    db.commit()


# ------------------------------------------------------------------ support
def add_request(db, user_id, topic, message):
    cur = db.execute("INSERT INTO m4_support_requests (user_id, topic, message) VALUES (?,?,?)", (user_id, topic, message))
    db.commit()
    return cur.lastrowid


def recent_requests(db, user_id, limit=10):
    return db.execute("SELECT id, topic, message, status, created_at FROM m4_support_requests WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)).fetchall()


def requests_last_hour(db, user_id):
    return db.execute("SELECT COUNT(*) FROM m4_support_requests WHERE user_id=? AND created_at > datetime('now','-1 hour')", (user_id,)).fetchone()[0]
