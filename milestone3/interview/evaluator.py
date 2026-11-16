"""Answer evaluation.

Engine "ai": the Claude API scores free-text answers when ANTHROPIC_API_KEY is set.
Engine "offline": a built-in NLP scorer (concept coverage + model-answer overlap + depth, STAR structure for HR).
Aptitude answers are checked exactly, coding answers are run against the test cases.
Offline scores are an estimate of answer quality, not a hiring decision.
"""
import re

from . import llm
from .runner import run_tests

STOP = set("a an the and or of to in on for with is are was were be been it its this that these those as at by from how what why when which "
           "do does did can could should would will you your i we they he she them their our not no yes if then than so such also into over "
           "about between using use used each other any more most some many very".split())
ACTIONS = r"\b(led|built|created|decided|worked|organi[sz]ed|implemented|learned|asked|talked|planned|developed|fixed|resolved|helped|took|designed|wrote|presented|analy[sz]ed|improved|proposed|set up|divided|coordinated|tested|reviewed|negotiated|explained)\b"
RESULTS = r"\b(result|outcome|achieved|improved|increased|reduced|delivered|successfully|completed|finished|saved|resolved|won|learned|%|percent)\b"
SITUATION = r"\b(when|during|while|project|team|situation|college|internship|company|once|last year|semester|assignment|client|deadline|task)\b"
LESSON = r"\b(learned|learnt|realized|realised|lesson|since then|now i|going forward|next time|takeaway)\b"
VERDICTS = [(8.5, "Excellent"), (7, "Good"), (5, "Fair"), (3, "Weak"), (0, "Needs work")]


def verdict(score):
    return next(label for limit, label in VERDICTS if score >= limit)


def _norm(text):
    return " " + re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#.]+", " ", str(text or "").lower())).strip() + " "


def _stem(word):
    for suffix in ("ations", "ation", "ings", "ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def _tokens(text):
    return [t for t in re.findall(r"[a-z0-9+#]+", str(text or "").lower())]


def concept_hit(concept, answer_norm, answer_stems):
    """A concept is a list of alternatives separated by '/'. Any alternative matching counts."""
    for alt in str(concept).split("/"):
        alt_norm = _norm(alt).strip()
        if not alt_norm:
            continue
        parts = alt_norm.split()
        if len(parts) == 1:
            if _stem(parts[0]) in answer_stems or f" {alt_norm} " in answer_norm:
                return True
        elif f" {alt_norm} " in answer_norm or all(_stem(p) in answer_stems for p in parts if p not in STOP):
            return True
    return False


def _label(concept):
    return str(concept).split("/")[0].strip()


def _spam(tokens):
    return len(tokens) > 10 and len(set(tokens)) / len(tokens) < 0.35


def _base(q, score, feedback, covered=(), missing=(), engine="offline", extra=None):
    out = {"score": round(max(0.0, min(10.0, score)), 1), "max": 10, "feedback": list(feedback), "covered": list(covered), "missing": list(missing),
           "engine": engine, "reference": q.get("reference", ""), "answered": True}
    out["verdict"] = verdict(out["score"])
    if extra:
        out.update(extra)
    return out


def _blank(q):
    out = _base(q, 0, ["No answer was submitted for this question."], missing=[_label(c) for c in q.get("concepts", [])], extra={"answered": False})
    if q.get("kind") == "mcq":
        out["feedback"].append(q.get("reference", ""))
    return out


def evaluate_text(q, answer):
    tokens = _tokens(answer)
    words = len(tokens)
    norm = _norm(answer)
    stems = {_stem(t) for t in tokens}
    concepts = q.get("concepts", [])
    hits = [c for c in concepts if concept_hit(c, norm, stems)]
    misses = [c for c in concepts if c not in hits]
    coverage = len(hits) / len(concepts) if concepts else 0.0
    ref_words = {_stem(w) for w in _tokens(q.get("reference", "")) if len(w) > 3 and w not in STOP}
    recall = len(ref_words & stems) / len(ref_words) if ref_words else 0.0
    overlap = min(1.0, recall / 0.6)
    depth = min(1.0, words / 35)
    example = 1.0 if re.search(r"\b(for example|e\.g\.|such as|for instance|because|in practice|real[- ]world)\b", str(answer).lower()) else 0.0
    score = 10 * (0.62 * coverage + 0.18 * overlap + 0.15 * depth + 0.05 * example)
    notes = []
    if words < 5:
        score, notes = min(score, 1.0), ["The answer is far too short to assess."]
    elif words < 12:
        score = min(score, 4.0)
        notes.append("Very short answer. Explain the idea in 3-5 sentences.")
    elif _spam(tokens):
        score = min(score, 2.0)
        notes.append("The answer repeats the same words. Write a clear explanation instead.")
    if hits:
        notes.append("Covered: " + ", ".join(_label(c) for c in hits) + ".")
    if misses:
        notes.append("Also mention: " + ", ".join(_label(c) for c in misses[:5]) + ".")
    if words >= 12 and not example:
        notes.append("Add a short example or reason to make the answer concrete.")
    return _base(q, score, notes, [_label(c) for c in hits], [_label(c) for c in misses])


def evaluate_hr(q, answer):
    text = str(answer or "")
    tokens = _tokens(text)
    words = len(tokens)
    norm = _norm(text)
    stems = {_stem(t) for t in tokens}
    concepts = q.get("concepts", [])
    hits = [c for c in concepts if concept_hit(c, norm, stems)]
    misses = [c for c in concepts if c not in hits]
    topical = len(hits) / len(concepts) if concepts else 0.0
    lower = text.lower()
    star = {"Situation": bool(re.search(SITUATION, lower)), "Action": bool(re.search(ACTIONS, lower)) and bool(re.search(r"\b(i|my|me)\b", lower)),
            "Result": bool(re.search(RESULTS, lower)), "Learning": bool(re.search(LESSON, lower))}
    structure = sum(star.values()) / 4
    length = 1.0 if words >= 50 else 0.7 if words >= 30 else 0.4 if words >= 15 else 0.1
    specific = 1.0 if re.search(r"\d", text) else 0.5 if len(re.findall(r"\b[A-Z][a-z]{2,}\b", text)) > 2 else 0.0
    score = 10 * (0.30 * topical + 0.32 * structure + 0.23 * length + 0.15 * specific)
    notes = []
    if words < 8:
        score = min(score, 1.0)
        notes.append("The answer is too short. Aim for 60-120 words using the STAR method.")
    elif _spam(tokens):
        score = min(score, 2.0)
        notes.append("The answer repeats the same words. Tell a clear story instead.")
    else:
        missing_star = [k for k, v in star.items() if not v]
        if missing_star:
            notes.append("Strengthen the STAR structure. Missing: " + ", ".join(missing_star) + ".")
        else:
            notes.append("Good STAR structure: situation, action, result and learning are all present.")
        if words < 50:
            notes.append("Add more detail (aim for 60-120 words).")
        if not re.search(r"\d", text):
            notes.append("Add a measurable result (a number, percentage or time saved).")
        if misses:
            notes.append("Also touch on: " + ", ".join(_label(c) for c in misses[:4]) + ".")
    return _base(q, score, notes, [_label(c) for c in hits], [_label(c) for c in misses], extra={"star": star})


def evaluate_mcq(q, answer):
    try:
        chosen = int(str(answer).strip())
    except (TypeError, ValueError):
        return _blank(q)
    correct = chosen == q.get("answer_index")
    options = q.get("options", [])
    fb = ["Correct!" if correct else f"Incorrect. You chose {options[chosen] if 0 <= chosen < len(options) else '?'}."]
    fb.append(q.get("reference", ""))
    return _base(q, 10 if correct else 0, fb, extra={"correct": correct})


def evaluate_code(q, answer):
    code = str(answer or "")
    result = run_tests(code, q["func"], q["tests"])
    if not result["ran"]:
        has = bool(re.search(rf"def\s+{q['func']}\s*\(", code)) and "return" in code
        score = 4.0 if has else 0.0
        return _base(q, score, [result["message"], "Not executed, so this score only checks that a function with a return statement exists."], extra={"tests": result})
    score = 10 * result["passed"] / result["total"] if result["total"] else 0
    notes = [result["message"]]
    shown = 0
    for (args, expected), detail in zip(q["tests"], result["details"]):
        if not detail["ok"] and shown < 2:
            shown += 1
            got = detail.get("error") or f"returned {detail.get('got')!r}"
            notes.append(f"Failed: {q['func']}({', '.join(repr(a) for a in args)}) should return {expected!r} but {got}.")
    if result["passed"] == result["total"] and result["total"]:
        notes.append("All test cases passed. Also think about time and space complexity.")
    return _base(q, score, notes, extra={"tests": result})


def evaluate_offline(q, answer):
    if not str(answer or "").strip():
        return _blank(q)
    if q["kind"] == "mcq":
        return evaluate_mcq(q, answer)
    if q["kind"] == "code":
        return evaluate_code(q, answer)
    return evaluate_hr(q, answer) if q["type"] == "hr" else evaluate_text(q, answer)


def _ai_batch(items):
    """items: list of (index, question, answer). Returns {index: evaluation} for the ones the model scored."""
    payload = [{"i": i, "type": q["type"], "question": q["question"], "key_points": q.get("concepts", []), "model_answer": q.get("reference", ""), "candidate_answer": a[:2500]}
               for i, q, a in items]
    system = ("You are a fair, strict interview evaluator. Score each candidate answer from 0 to 10 against the key points and model answer; for HR answers also "
              "judge STAR structure. Reply with JSON only: an array of objects {\"i\": number, \"score\": number, \"strengths\": [short strings], \"improve\": [short strings]}.")
    import json
    data = llm.extract_json(llm.call_llm(system, json.dumps(payload), max_tokens=4500))
    out = {}
    if isinstance(data, list):
        lookup = {i: q for i, q, _ in items}
        for row in data:
            try:
                idx, score = int(row["i"]), float(row["score"])
            except (KeyError, TypeError, ValueError):
                continue
            if idx in lookup and 0 <= score <= 10:
                notes = [f"Strength: {s}" for s in row.get("strengths", [])[:3]] + [f"Improve: {s}" for s in row.get("improve", [])[:3]]
                out[idx] = _base(lookup[idx], score, notes or ["Scored by the AI evaluator."], engine="ai")
    return out


def evaluate_session(questions, answers, use_llm=True):
    """Evaluate every question. ``answers`` maps question index -> answer text (or option index for MCQ)."""
    results = {}
    ai_items = []
    for i, q in enumerate(questions):
        answer = answers.get(i, "")
        if use_llm and llm.available() and q["kind"] == "text" and str(answer).strip() and len(_tokens(answer)) >= 5:
            ai_items.append((i, q, str(answer)))
        results[i] = evaluate_offline(q, answer)
    for start in range(0, len(ai_items), 12):
        for idx, ev in _ai_batch(ai_items[start:start + 12]).items():
            ev["missing"] = results[idx]["missing"]   # keep the offline concept check as extra guidance
            ev["covered"] = results[idx]["covered"]
            results[idx] = ev
    return [results[i] for i in range(len(questions))]
