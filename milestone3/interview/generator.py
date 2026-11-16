"""Build a 25-35 question interview for a job role and interview type.

Technical / HR questions come from the Claude API when ANTHROPIC_API_KEY is set (engine "ai"), otherwise from the
built-in role-aware question bank (engine "bank"). Aptitude and coding questions are always built locally because
they need answers that can be checked exactly (computed answers, executable test cases).
"""
import math
import random
import re

from milestone2.catalog import norm_skill

from .. import config
from ..roles import ROLES, resolve_role
from . import llm
from .aptitude import generate_aptitude
from .coding_bank import CODING
from .hr_bank import HR
from .knowledge import CODING_THEORY, FUNDAMENTALS, TECH

DATA_ROLES = {"Data Analyst", "Data Scientist", "Data Engineer", "AI / ML Engineer", "AI Researcher"}
TYPE_LABELS = config.INTERVIEW_TYPES + [config.MIXED]


def clamp_count(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = config.QUESTIONS_DEFAULT
    return max(config.QUESTIONS_MIN, min(config.QUESTIONS_MAX, number))


def _concepts(spec):
    return [c.strip() for c in spec.split(";") if c.strip()]


def _text_q(qtype, topic, question, concepts, reference, source="bank"):
    return {"type": qtype, "kind": "text", "topic": topic, "question": question, "concepts": _concepts(concepts) if isinstance(concepts, str) else list(concepts),
            "reference": reference, "points": 10, "source": source}


# ------------------------------------------------------------------ technical ----
def _display_skill(key):
    return {"ci/cd": "CI/CD", "sql": "SQL", "aws": "AWS", "rest api": "REST API", "html": "HTML", "css": "CSS", "etl": "ETL", "siem": "SIEM",
            "mlflow": "MLflow", "numpy": "NumPy", "pytorch": "PyTorch", "tensorflow": "TensorFlow", "javascript": "JavaScript", "typescript": "TypeScript",
            "node.js": "Node.js", "c++": "C++", "git": "Git"}.get(key, key.title())


def _technical_pool(role, rng):
    """Ordered, de-duplicated candidate questions: role skills first, then related skills, then fundamentals."""
    role_keys = [norm_skill(s) for s in ROLES[role]["skills"]]
    role_set = set(role_keys)
    pool, seen = [], set()

    def add(skill_key, entry):
        if entry[0] in seen:
            return
        seen.add(entry[0])
        pool.append(_text_q("technical", _display_skill(skill_key), entry[0], entry[1], entry[2]))

    depth = max((len(TECH.get(k, [])) for k in role_keys), default=0)
    for level in range(depth):          # round-robin so every skill is represented before a skill repeats
        for key in role_keys:
            entries = TECH.get(key, [])
            if level < len(entries):
                add(key, entries[level])
    related = {}
    for other, info in ROLES.items():
        if other == role:
            continue
        keys = [norm_skill(s) for s in info["skills"]]
        overlap = len(role_set & set(keys))
        for k in keys:
            if k not in role_set:
                related[k] = max(related.get(k, 0), overlap)
    for key in sorted(related, key=lambda k: (-related[k], k)):
        for entry in TECH.get(key, []):
            add(key, entry)
    fundamentals = FUNDAMENTALS[:]
    rng.shuffle(fundamentals)
    for entry in fundamentals:
        add("general", entry)
    for q in pool:
        if q["topic"] == "General":
            q["topic"] = "Core fundamentals"
    return pool


def _ai_questions(role, qtype, count):
    """Ask Claude for ``count`` questions. Returns a validated list or [] on any problem."""
    skills = ", ".join(ROLES[role]["skills"])
    if qtype == "technical":
        brief = f"technical interview questions that test practical understanding of: {skills}"
    else:
        brief = "HR and behavioural interview questions (use the STAR method for assessment)"
    system = ("You write realistic interview questions for students and early-career candidates. Reply with JSON only: an array of objects with keys "
              "'topic' (short string), 'question' (string), 'concepts' (3 to 6 short key points a good answer must mention) and 'reference' (a model answer of 2 sentences).")
    user = f"Write {count} distinct {brief}. Job role: {role}. Mix easy, medium and hard. No numbering."
    data = llm.extract_json(llm.call_llm(system, user, max_tokens=7000))
    out = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and isinstance(item.get("question"), str) and isinstance(item.get("concepts"), list) and isinstance(item.get("reference"), str) and item["question"].strip():
                concepts = [str(c) for c in item["concepts"] if str(c).strip()][:8]
                if concepts:
                    out.append(_text_q(qtype, str(item.get("topic") or ("Behavioural" if qtype == "hr" else "Technical"))[:40], item["question"].strip()[:400], concepts, item["reference"].strip()[:700], source="ai"))
    return out[:count]


def technical_questions(role, count, rng, use_llm=True):
    chosen = _ai_questions(role, "technical", count) if use_llm and llm.available() else []
    if len(chosen) < count:
        seen = {q["question"] for q in chosen}
        for q in _technical_pool(role, rng):
            if len(chosen) >= count:
                break
            if q["question"] not in seen:
                chosen.append(q)
                seen.add(q["question"])
    rng.shuffle(chosen)
    return chosen[:count]


# ------------------------------------------------------------------------- HR ----
def hr_questions(role, count, rng, use_llm=True):
    chosen = _ai_questions(role, "hr", count) if use_llm and llm.available() else []
    if len(chosen) < count:
        bank = HR[:]
        rng.shuffle(bank)
        seen = {q["question"] for q in chosen}
        for question, concepts, tip in bank:
            if len(chosen) >= count:
                break
            text = question.replace("{role}", role)
            if text not in seen:
                chosen.append(_text_q("hr", "Behavioural", text, concepts, tip))
                seen.add(text)
    return chosen[:count]


# --------------------------------------------------------------------- coding ----
def _starter(problem):
    match = re.match(r"def\s+(\w+)\((.*?)\):", problem["solution"])
    signature = f"def {match.group(1)}({match.group(2)}):" if match else f"def {problem['func']}():"
    return f"{signature}\n    # write your solution here\n    pass\n"


def coding_split(count):
    theory = min(len(CODING_THEORY), count - math.ceil(count * 0.6))
    return count - theory, theory


def coding_questions(role, count, rng, theory_share=True):
    coding_n, theory_n = coding_split(count) if theory_share else (count, 0)
    coding_n = min(coding_n, len(CODING))
    tag = "data" if role in DATA_ROLES else "security" if role == "Cyber Security Analyst" else "general"
    problems = CODING[:]
    rng.shuffle(problems)
    problems.sort(key=lambda p: 0 if tag in p["tags"] else 1)
    picked = problems[:coding_n]
    rng.shuffle(picked)
    out = [{"type": "coding", "kind": "code", "topic": p["title"], "question": p["prompt"], "func": p["func"], "starter": _starter(p),
            "tests": p["tests"], "points": 10, "source": "bank"} for p in picked]
    theory = CODING_THEORY[:]
    rng.shuffle(theory)
    for question, concepts, ref in theory[:theory_n]:
        out.append(_text_q("coding", "Algorithms and complexity", question, concepts, ref))
    rng.shuffle(out)
    return out


# ------------------------------------------------------------------- aptitude ----
def aptitude_questions(count, rng):
    return [{"type": "aptitude", "kind": "mcq", "topic": item["topic"], "question": item["question"], "options": item["options"],
             "answer_index": item["answer_index"], "reference": item["reference"], "points": 10, "source": "generated"}
            for item in generate_aptitude(count, rng)]


# ---------------------------------------------------------------------- build ----
def build_interview(role, interview_type, count=None, seed=None, use_llm=True):
    """Return a list of exactly ``count`` (25-35) question dictionaries."""
    name = resolve_role(role)
    if name is None:
        raise ValueError(f"Unknown job role: {role!r}")
    kind = next((t for t in TYPE_LABELS if t.casefold() == str(interview_type or "").strip().casefold()), None)
    if kind is None:
        raise ValueError(f"Unknown interview type: {interview_type!r}")
    n = clamp_count(count)
    rng = random.Random(seed)
    if kind == "Technical":
        questions = technical_questions(name, n, rng, use_llm)
    elif kind == "HR":
        questions = hr_questions(name, n, rng, use_llm)
    elif kind == "Aptitude":
        questions = aptitude_questions(n, rng)
    elif kind == "Coding":
        questions = coding_questions(name, n, rng)
    else:  # Mixed: all four types
        hr_n, apt_n = round(n * 0.2), round(n * 0.2)
        code_n = round(n * 0.2)
        tech_n = n - hr_n - apt_n - code_n
        questions = (hr_questions(name, hr_n, rng, use_llm) + aptitude_questions(apt_n, rng)
                     + technical_questions(name, tech_n, rng, use_llm) + coding_questions(name, code_n, rng))
    if len(questions) < n:  # extremely defensive: top up with fundamentals so the count is always honoured
        extra = _technical_pool(name, rng)
        have = {q["question"] for q in questions}
        questions += [q for q in extra if q["question"] not in have][: n - len(questions)]
    questions = questions[:n]
    for index, q in enumerate(questions):
        q["id"] = index
    return questions


def public_view(question):
    """The question without answer keys, safe to render in the browser."""
    hidden = {"answer_index", "reference", "concepts", "tests"}
    return {k: v for k, v in question.items() if k not in hidden}
