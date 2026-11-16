# CareerCast: Milestones 1 + 2 + 3

Milestones 1 and 2 are **untouched**. Milestone 3 is purely additive (`milestone3/`, `run_milestone3.py`, `ci/`, `.github/`).
Everything runs on the **same URL: http://127.0.0.1:5000**, with the same login and the same database.

| Command | What runs |
|---|---|
| `python app.py` | Milestone 1 only |
| `python run_milestone2.py` | Milestones 1 + 2 |
| `python run_milestone3.py` | Milestones 1 + 2 + 3 (web app) |
| `python run_milestone3.py --all` | the above + REST API (http://127.0.0.1:8000/docs) + Streamlit UI (http://127.0.0.1:8501) |

## Setup (Windows / VS Code)
```
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-milestone3.txt
python -m spacy download en_core_web_sm        # only if you don't have it
copy .env.example .env                          # then set a long random SECRET_KEY
python run_milestone3.py --all
```
First run: the Milestone 2 models train automatically if needed (a few minutes, once), then they are registered in MLflow.
Three new sidebar links appear on every page: **Interview Practice**, **Skill Gap Report**, **API & Model Registry**.

## Milestone 3 requirements and where they are
| PDF requirement | Where |
|---|---|
| FastAPI REST service: prediction, recommendation, gap-report | `milestone3/api.py`: `POST /predict`, `/recommend`, `/gap-report` (plus `/interview/questions`, `/interview/evaluate`, `/registry`, `/metrics/latency`, `/health`). Swagger UI at `/docs` |
| Skill gap analysis with actionable improvement suggestions | `milestone3/skillgap.py`, page **Skill Gap Report** (priority, reason, practice task, courses, hours, CSV + PDF export) |
| MLflow model registry | `milestone3/registry.py` (`python -m milestone3.registry`). Model `CareerCast_Recommender`; the best model gets alias `production`. Browse with `mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db` |
| GitHub Actions CI with automated accuracy gate | `.github/workflows/ci.yml` + `ci/accuracy_gate.py` (fails when macro F1 < 78% or drops more than 1 point vs the baseline) |
| Streamlit review UI: probability visualisation + report export | `milestone3/streamlit_app.py` (Plotly charts, accept/save, compare careers, CSV + PDF) |
| p95 latency <= 300 ms | `python -m milestone3.benchmark` (API running). The result is shown on **API & Model Registry** |

## Interview Practice (the feature from your screenshot)
| Submodule | What it does |
|---|---|
| 1. Job Role Selection | 16 roles, e.g. Python Developer, Data Analyst, Cyber Security Analyst |
| 2. Interview Type | Technical, HR, Aptitude, Coding (plus Mixed) |
| 3. AI Question Generation | 25 to 35 questions (slider, default 30) built for the chosen role and type |
| 4. Interview Practice | One question at a time, timer, question palette, progress saved automatically |
| 5. Answer Submission | Type or record answers (browser speech-to-text), review screen, submit |
| 6. AI Answer Evaluation | Every answer scored 0-10 with feedback and a model answer |
| 7. Performance Analysis | Overall %, grade, score by type and topic, strengths, weak topics, tips, history and trend, CSV export |

**Two engines (the page shows which one is active):**
* **Offline (default, no key needed).** Technical/HR questions come from a built-in role-aware bank. Aptitude questions are generated with random numbers so the answers are computed. The 36 coding problems are run against test cases. Free-text answers are scored by concept coverage, overlap with a model answer, depth and (for HR) STAR structure. This is a rule-based estimate, not a language model.
* **AI mode.** Set `ANTHROPIC_API_KEY` in `.env`: technical/HR questions are then written, and free-text answers scored, by the Claude API. Any failure falls back to the offline engine automatically. This path is covered by mocked tests only; it has not been run against the live API.

**Coding safety:** submitted Python runs in a separate time-limited process with blocked imports. That is a best-effort safeguard for a *local* practice tool, not a hardened sandbox. Do not expose it publicly. `CAREERCAST_RUN_CODE=0` disables execution.

## Tests
```
python -m pytest tests -q          # 21 Milestone 2 tests + 26 Milestone 3 tests
python ci/accuracy_gate.py         # what CI runs
```

## What is real and what is still an estimate
* The accuracy gate and the registry read the metrics written by `milestone2.train`, so they report your real numbers.
* Skill gap requirements are a curated checklist, not live job postings. Course hours are rough estimates.
* Interview scores measure answer quality against key concepts. They do not predict hiring outcomes.
* Latency depends on your computer. In a 1-CPU test environment p95 was about 210 ms with 10 concurrent clients (target 300 ms).
