"""Performance analysis for a finished interview, and progress across interviews."""
from collections import defaultdict

from .evaluator import verdict

TYPE_NAMES = {"technical": "Technical", "hr": "HR", "aptitude": "Aptitude", "coding": "Coding"}


def _pct(score, maximum):
    return round(score / maximum * 100, 1) if maximum else 0.0


def analyze(questions, evaluations, seconds=None):
    total = sum(e["score"] for e in evaluations)
    maximum = sum(e["max"] for e in evaluations)
    percent = _pct(total, maximum)
    answered = sum(1 for e in evaluations if e.get("answered"))

    by_type, by_topic = defaultdict(lambda: [0.0, 0, 0, 0]), defaultdict(lambda: [0.0, 0, 0])
    for q, e in zip(questions, evaluations):
        t = by_type[q["type"]]
        t[0] += e["score"]; t[1] += e["max"]; t[2] += 1; t[3] += 1 if e.get("answered") else 0
        topic = by_topic[q["topic"]]
        topic[0] += e["score"]; topic[1] += e["max"]; topic[2] += 1
    types = [{"type": TYPE_NAMES.get(k, k), "key": k, "score": round(v[0], 1), "max": v[1], "percent": _pct(v[0], v[1]), "questions": v[2], "answered": v[3]}
             for k, v in by_type.items()]
    topics = sorted(({"topic": k, "score": round(v[0], 1), "max": v[1], "percent": _pct(v[0], v[1]), "questions": v[2]} for k, v in by_topic.items()),
                    key=lambda r: (r["percent"], r["topic"]))
    strengths = [t for t in reversed(topics) if t["percent"] >= 70][:4]
    weaknesses = [t for t in topics if t["percent"] < 60][:5]

    mcq = [e for q, e in zip(questions, evaluations) if q["kind"] == "mcq"]
    code = [e for q, e in zip(questions, evaluations) if q["kind"] == "code"]
    extras = {}
    if mcq:
        extras["aptitude_correct"] = sum(1 for e in mcq if e.get("correct"))
        extras["aptitude_total"] = len(mcq)
    if code:
        ran = [e["tests"] for e in code if e.get("tests", {}).get("ran")]
        extras["tests_passed"] = sum(t["passed"] for t in ran)
        extras["tests_total"] = sum(t["total"] for t in ran)
        extras["coding_solved"] = sum(1 for e in code if e["score"] >= 9.99)
        extras["coding_total"] = len(code)

    tips = []
    if answered < len(evaluations):
        tips.append(f"You left {len(evaluations) - answered} question(s) unanswered. Attempt every question, a partial answer still earns marks.")
    for w in weaknesses[:3]:
        tips.append(f"Revise {w['topic']} (scored {w['percent']}%). Review the model answers below and try a mock round on this topic.")
    if percent >= 80:
        tips.append("You are interview-ready for this role. Practise a Mixed round and time yourself to stay sharp.")
    elif percent >= 60:
        tips.append("You are close. Focus on the weakest topics above, then retake the interview to measure progress.")
    else:
        tips.append("Build fundamentals first using the Learning Path and Skill Gap Report, then retake this interview.")

    return {"total": round(total, 1), "max": maximum, "percent": percent, "grade": verdict(percent / 10), "answered": answered, "questions": len(evaluations),
            "by_type": types, "by_topic": topics, "strengths": strengths, "weaknesses": weaknesses, "extras": extras, "tips": tips, "seconds": seconds}


def trend(history):
    """history: list of dicts with 'percent' oldest->newest. Returns a short progress note."""
    if len(history) < 2:
        return "Complete more interviews to see your progress trend."
    delta = round(history[-1]["percent"] - history[-2]["percent"], 1)
    best = max(h["percent"] for h in history)
    direction = "up" if delta > 0 else "down" if delta < 0 else "unchanged"
    return f"Your latest score is {direction} {abs(delta)} points compared with the previous interview. Best so far: {best}%."
