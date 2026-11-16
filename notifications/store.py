"""Additive SQLite tables for Notifications. Existing tables are never altered."""
SCHEMA = [
    """CREATE TABLE IF NOT EXISTS notif_settings (
        user_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 1, any_location INTEGER NOT NULL DEFAULT 0,
        last_checked TIMESTAMP, last_status TEXT NOT NULL DEFAULT '',
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS notif_jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, external_id TEXT NOT NULL, title TEXT NOT NULL,
        company TEXT NOT NULL DEFAULT '', location TEXT NOT NULL DEFAULT '', url TEXT NOT NULL, posted_at TIMESTAMP,
        first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP, UNIQUE (source, external_id))""",
    """CREATE TABLE IF NOT EXISTS notif_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, job_id INTEGER NOT NULL, career TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, read_at TIMESTAMP, dismissed INTEGER NOT NULL DEFAULT 0,
        UNIQUE (user_id, job_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (job_id) REFERENCES notif_jobs(id) ON DELETE CASCADE)""",
]


def ensure_tables(db):
    for statement in SCHEMA:
        db.execute(statement)
    db.commit()


def get_settings(db, user_id):
    row = db.execute("SELECT * FROM notif_settings WHERE user_id=?", (user_id,)).fetchone()
    if row is None:
        return {"enabled": True, "any_location": False, "last_checked": None, "last_status": ""}
    return {"enabled": bool(row["enabled"]), "any_location": bool(row["any_location"]),
            "last_checked": row["last_checked"], "last_status": row["last_status"]}


def save_settings(db, user_id, enabled, any_location):
    db.execute("""INSERT INTO notif_settings (user_id, enabled, any_location) VALUES (?,?,?)
                  ON CONFLICT(user_id) DO UPDATE SET enabled=excluded.enabled, any_location=excluded.any_location""",
               (user_id, int(enabled), int(any_location)))
    db.commit()


def set_checked(db, user_id, status):
    db.execute("""INSERT INTO notif_settings (user_id, last_checked, last_status) VALUES (?,CURRENT_TIMESTAMP,?)
                  ON CONFLICT(user_id) DO UPDATE SET last_checked=CURRENT_TIMESTAMP, last_status=excluded.last_status""", (user_id, status[:300]))
    db.commit()


def upsert_job(db, job):
    db.execute("""INSERT OR IGNORE INTO notif_jobs (source, external_id, title, company, location, url, posted_at)
                  VALUES (?,?,?,?,?,?,?)""", (job["source"], job["external_id"], job["title"], job["company"], job["location"], job["url"], job["posted_at"]))
    row = db.execute("SELECT id FROM notif_jobs WHERE source=? AND external_id=?", (job["source"], job["external_id"])).fetchone()
    return row["id"]


def add_notification(db, user_id, job_id, career):
    """True when this is a new alert for the user (a job is never announced twice)."""
    cur = db.execute("INSERT OR IGNORE INTO notif_items (user_id, job_id, career) VALUES (?,?,?)", (user_id, job_id, career))
    return cur.rowcount == 1


_SELECT = """SELECT i.id, i.career, i.created_at, i.read_at, j.title, j.company, j.location, j.url, j.source, j.posted_at
             FROM notif_items i JOIN notif_jobs j ON j.id = i.job_id WHERE i.user_id=? AND i.dismissed=0"""


def list_items(db, user_id, unread_only=False, limit=100):
    sql = _SELECT + (" AND i.read_at IS NULL" if unread_only else "") + " ORDER BY i.id DESC LIMIT ?"
    return [dict(r) for r in db.execute(sql, (user_id, limit)).fetchall()]


def get_item(db, user_id, item_id):
    row = db.execute(_SELECT + " AND i.id=?", (user_id, item_id)).fetchone()
    return dict(row) if row else None


def unread_count(db, user_id):
    return db.execute("SELECT COUNT(*) FROM notif_items WHERE user_id=? AND read_at IS NULL AND dismissed=0", (user_id,)).fetchone()[0]


def mark_read(db, user_id, item_id=None):
    sql = "UPDATE notif_items SET read_at=CURRENT_TIMESTAMP WHERE user_id=? AND read_at IS NULL"
    args = [user_id]
    if item_id is not None:
        sql += " AND id=?"
        args.append(item_id)
    db.execute(sql, args)
    db.commit()


def dismiss(db, user_id, item_id):
    db.execute("UPDATE notif_items SET dismissed=1, read_at=COALESCE(read_at, CURRENT_TIMESTAMP) WHERE user_id=? AND id=?", (user_id, item_id))
    db.commit()
