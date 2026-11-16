"""Additive SQLite tables for Milestone 3 (interview practice). Milestones 1 and 2 tables are never altered."""
import json

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS m3_interview_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, role TEXT NOT NULL, interview_type TEXT NOT NULL,
        question_count INTEGER NOT NULL, questions_json TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'in_progress',
        score REAL, max_score REAL, percent REAL, grade TEXT, analysis_json TEXT, engine TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, submitted_at TIMESTAMP, duration_seconds INTEGER,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS m3_interview_answers (
        session_id INTEGER NOT NULL, question_index INTEGER NOT NULL, answer TEXT NOT NULL DEFAULT '',
        evaluation_json TEXT, score REAL, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (session_id, question_index),
        FOREIGN KEY (session_id) REFERENCES m3_interview_sessions(id) ON DELETE CASCADE)""",
]


def ensure_tables(db):
    for statement in SCHEMA:
        db.execute(statement)
    db.commit()


def create_session(db, user_id, role, interview_type, questions):
    cur = db.execute("INSERT INTO m3_interview_sessions (user_id, role, interview_type, question_count, questions_json) VALUES (?,?,?,?,?)",
                     (user_id, role, interview_type, len(questions), json.dumps(questions)))
    db.commit()
    return cur.lastrowid


def get_session(db, user_id, session_id):
    row = db.execute("SELECT * FROM m3_interview_sessions WHERE id=? AND user_id=?", (session_id, user_id)).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["questions"] = json.loads(data.pop("questions_json"))
    data["analysis"] = json.loads(data["analysis_json"]) if data.get("analysis_json") else None
    return data


def save_answer(db, session_id, index, answer):
    db.execute("""INSERT INTO m3_interview_answers (session_id, question_index, answer, updated_at) VALUES (?,?,?,CURRENT_TIMESTAMP)
                  ON CONFLICT(session_id, question_index) DO UPDATE SET answer=excluded.answer, updated_at=CURRENT_TIMESTAMP""",
               (session_id, index, answer))
    db.commit()


def get_answers(db, session_id):
    rows = db.execute("SELECT question_index, answer FROM m3_interview_answers WHERE session_id=?", (session_id,)).fetchall()
    return {r["question_index"]: r["answer"] for r in rows}


def get_evaluations(db, session_id):
    rows = db.execute("SELECT question_index, evaluation_json FROM m3_interview_answers WHERE session_id=? AND evaluation_json IS NOT NULL", (session_id,)).fetchall()
    return {r["question_index"]: json.loads(r["evaluation_json"]) for r in rows}


def finish_session(db, session_id, evaluations, analysis, engine, seconds):
    for index, ev in enumerate(evaluations):
        db.execute("""INSERT INTO m3_interview_answers (session_id, question_index, answer, evaluation_json, score) VALUES (?,?,?,?,?)
                      ON CONFLICT(session_id, question_index) DO UPDATE SET evaluation_json=excluded.evaluation_json, score=excluded.score""",
                   (session_id, index, "", json.dumps(ev), ev["score"]))
    db.execute("""UPDATE m3_interview_sessions SET status='submitted', score=?, max_score=?, percent=?, grade=?, analysis_json=?, engine=?,
                  submitted_at=CURRENT_TIMESTAMP, duration_seconds=? WHERE id=?""",
               (analysis["total"], analysis["max"], analysis["percent"], analysis["grade"], json.dumps(analysis), engine, seconds, session_id))
    db.commit()


def history(db, user_id, limit=50):
    rows = db.execute("""SELECT id, role, interview_type, question_count, status, percent, grade, score, max_score, created_at, submitted_at, duration_seconds, engine
                         FROM m3_interview_sessions WHERE user_id=? ORDER BY id DESC LIMIT ?""", (user_id, limit)).fetchall()
    return [dict(r) for r in rows]


def weak_topics(db, user_id, limit=6):
    """Topics the user scored under 60% on in their most recent submitted interviews."""
    rows = db.execute("SELECT analysis_json FROM m3_interview_sessions WHERE user_id=? AND status='submitted' ORDER BY id DESC LIMIT 5", (user_id,)).fetchall()
    scores = {}
    for row in rows:
        try:
            for topic in json.loads(row["analysis_json"] or "{}").get("weaknesses", []):
                scores.setdefault(topic["topic"], topic["percent"])
        except ValueError:
            continue
    return [t for t, _ in sorted(scores.items(), key=lambda kv: kv[1])][:limit]
