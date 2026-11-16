"""CareerCast REST API (FastAPI).

    uvicorn milestone3.api:app --port 8000          # then open http://127.0.0.1:8000/docs  (Swagger UI)

Stateless: it does not touch the web app's database. Set CAREERCAST_API_KEY to require an `X-API-Key` header.
"""
import hmac
import os
import random
import threading
import time
from collections import deque
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

from milestone2.catalog import CAREERS, CAREER_CATALOG, norm_skill
from milestone2.courses import STAGE_NAMES, build_learning_path
from milestone2.market import CITIES, DEFAULT_CITY, normalise_city
from milestone2.ranking import rank_careers

from . import __version__, config, registry, skillgap
from .interview.evaluator import evaluate_session
from .interview.generator import TYPE_LABELS, build_interview, public_view
from .interview.performance import analyze
from .roles import ROLE_NAMES, ROLES, resolve_role

app = FastAPI(title="CareerCast API", version=__version__,
              description="Career prediction, Top-K recommendations, skill gap reports and interview practice.")

@app.on_event("startup")
def warm_up():
    """Load the models once at start-up so the first real request is not slow."""
    try:
        rank_careers(["Python"], "", DEFAULT_CITY, 0, None, None, 1, "")
    except Exception:  # the API still starts; /predict reports a clear error if models are missing
        pass


_latencies = deque(maxlen=2000)
_lock = threading.Lock()
INFERENCE_PATHS = {"/predict", "/recommend", "/gap-report"}


@app.middleware("http")
async def timing(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-ms"] = f"{elapsed:.1f}"
    if request.url.path in INFERENCE_PATHS:
        with _lock:
            _latencies.append(elapsed)
    return response


def require_key(x_api_key: Optional[str] = Header(default=None)):
    expected = os.getenv("CAREERCAST_API_KEY")
    if expected and not hmac.compare_digest(x_api_key or "", expected):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header.")


# ------------------------------------------------------------------- schemas ----
class SkillsIn(BaseModel):
    skills: List[str] = Field(..., min_length=1, max_length=80, examples=[["Python", "SQL", "PyTorch"]])
    certifications: str = Field("", max_length=500)


class RecommendIn(SkillsIn):
    k: int = Field(5, ge=1, le=len(CAREERS))
    city: str = Field(DEFAULT_CITY, max_length=60)
    experience_years: float = Field(0, ge=0, le=40)
    expected_salary_lpa: Optional[float] = Field(None, ge=1, le=500)
    free_courses_only: bool = False


class GapIn(BaseModel):
    skills: List[str] = Field(default_factory=list, max_length=80)
    role: str = Field(..., examples=["AI / ML Engineer"])
    weak_topics: List[str] = Field(default_factory=list, max_length=20)


class QuestionsIn(BaseModel):
    role: str = Field(..., examples=["Python Developer"])
    interview_type: str = Field("Technical", examples=["Technical"])
    count: int = Field(config.QUESTIONS_DEFAULT, ge=config.QUESTIONS_MIN, le=config.QUESTIONS_MAX)
    seed: Optional[int] = None


class EvaluateIn(BaseModel):
    role: str
    interview_type: str
    count: int = Field(config.QUESTIONS_DEFAULT, ge=config.QUESTIONS_MIN, le=config.QUESTIONS_MAX)
    seed: int = Field(..., description="The seed returned by /interview/questions, used to rebuild the same questions and answer keys.")
    answers: Dict[int, str] = Field(default_factory=dict, description="Question index (0-based) -> answer text, or option index for multiple choice.")


def _clean_skills(skills):
    cleaned = [s.strip() for s in skills if s and s.strip()]
    if not cleaned:
        raise HTTPException(status_code=422, detail="Provide at least one non-empty skill.")
    return cleaned


# ----------------------------------------------------------------- endpoints ----
@app.get("/health", tags=["system"])
def health():
    reg = registry.read_registry()
    return {"status": "ok", "version": __version__, "careers": len(CAREERS), "roles": len(ROLES),
            "production_model": (reg or {}).get("production", {}) and reg["production"].get("display_name")}


@app.post("/predict", tags=["prediction"], summary="Predict job role", dependencies=[Depends(require_key)])
def predict(body: SkillsIn):
    """Return the most likely job role and the full probability distribution (ensemble mean over the models)."""
    skills = _clean_skills(body.skills)
    rows, members = rank_careers(skills, body.certifications, DEFAULT_CITY, 0, None, None, len(CAREERS), "")
    if not members:
        raise HTTPException(status_code=503, detail="No trained model is available. Run: python -m milestone2.train")
    ranked = sorted(rows, key=lambda r: r["confidence"], reverse=True)
    return {"prediction": ranked[0]["career"], "probability": round(ranked[0]["confidence"] / 100, 4), "models": members,
            "top_skills": ranked[0]["matched"][:5],
            "probabilities": [{"career": r["career"], "probability": round(r["confidence"] / 100, 4), "agreement_range": [r["range_low"], r["range_high"]]} for r in ranked]}


@app.post("/recommend", tags=["recommendation"], summary="Recommend Top-K careers and learning paths", dependencies=[Depends(require_key)])
def recommend(body: RecommendIn):
    skills = _clean_skills(body.skills)
    city = normalise_city(body.city)
    rows, members = rank_careers(skills, body.certifications, city, body.experience_years, body.expected_salary_lpa, None, body.k, "")
    out = []
    for r in rows:
        stages, _ = build_learning_path(r["career"], CAREER_CATALOG[r["career"]]["skills"], skills, body.free_courses_only)
        out.append({"rank": r["rank"], "career": r["career"], "composite_score": r["composite"], "confidence": r["confidence"],
                    "agreement_range": [r["range_low"], r["range_high"]], "skill_alignment": r["alignment"], "demand_index": r["demand"],
                    "salary_lpa": r["salary_lpa"], "matched_skills": r["matched"], "missing_skills": r["missing"],
                    "learning_path": [{"stage": STAGE_NAMES[lvl], "courses": [{"title": c["title"], "provider": c["provider"], "url": c["url"], "hours": c["hours"], "cost": c["cost"]} for c in items]}
                                      for lvl, items in stages.items()]})
    return {"city": city, "models": members, "k": body.k, "recommendations": out}


@app.post("/gap-report", tags=["skill gap"], summary="Generate skill gap report", dependencies=[Depends(require_key)])
def gap_report(body: GapIn):
    if resolve_role(body.role) is None:
        raise HTTPException(status_code=404, detail=f"Unknown role. Choose one of: {', '.join(ROLE_NAMES)}")
    return skillgap.analyze(body.skills, body.role, body.weak_topics)


@app.post("/interview/questions", tags=["interview"], summary="Generate 25-35 interview questions", dependencies=[Depends(require_key)])
def interview_questions(body: QuestionsIn):
    seed = body.seed if body.seed is not None else random.SystemRandom().randint(1, 10 ** 9)
    try:
        questions = build_interview(body.role, body.interview_type, body.count, seed=seed, use_llm=False)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{exc}. Roles: {', '.join(ROLE_NAMES)}. Types: {', '.join(TYPE_LABELS)}.")
    return {"seed": seed, "role": resolve_role(body.role), "interview_type": body.interview_type, "count": len(questions),
            "questions": [public_view(q) for q in questions]}


@app.post("/interview/evaluate", tags=["interview"], summary="Evaluate answers and return performance analysis", dependencies=[Depends(require_key)])
def interview_evaluate(body: EvaluateIn):
    try:
        questions = build_interview(body.role, body.interview_type, body.count, seed=body.seed, use_llm=False)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    answers = {int(i): a for i, a in body.answers.items() if 0 <= int(i) < len(questions)}
    evaluations = evaluate_session(questions, answers, use_llm=False)
    return {"analysis": analyze(questions, evaluations),
            "evaluations": [{"index": i, "type": q["type"], "topic": q["topic"], "score": e["score"], "verdict": e["verdict"], "feedback": e["feedback"]}
                            for i, (q, e) in enumerate(zip(questions, evaluations))]}


@app.get("/registry", tags=["mlops"], summary="Model registry")
def model_registry():
    reg = registry.read_registry()
    if reg is None:
        raise HTTPException(status_code=404, detail="No registry yet. Run: python -m milestone3.registry")
    return {**reg, "ci_gate": registry.gate_status()}


@app.get("/metrics/latency", tags=["mlops"], summary="Inference latency percentiles")
def latency():
    with _lock:
        data = sorted(_latencies)
    if not data:
        return {"requests": 0, "target_p95_ms": config.API_P95_TARGET_MS}
    pick = lambda q: round(data[min(len(data) - 1, int(q * len(data)))], 1)
    return {"requests": len(data), "p50_ms": pick(0.50), "p95_ms": pick(0.95), "max_ms": round(data[-1], 1), "target_p95_ms": config.API_P95_TARGET_MS,
            "meets_target": pick(0.95) <= config.API_P95_TARGET_MS}
