# CareerCast: Milestone 1 + Milestone 2

**Milestone 1 is untouched.** `app.py`, `ml/`, `templates/`, `static/`, `models/*` (original files) and
`career_intelligence.db` are byte-for-byte the files you supplied. Milestone 2 is purely additive.

| Start command | What runs |
|---|---|
| `python app.py` | Milestone 1 exactly as before |
| `python run_milestone2.py` | Milestone 1 **plus** the Milestone 2 pages (same login, same database) |

## Setup (Windows / VS Code)
```
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-milestone2.txt
python -m spacy download en_core_web_sm        # only if you don't already have it
copy .env.example .env                          # then set a long random SECRET_KEY
python run_milestone2.py
```
**First run:** the Milestone 2 models are trained automatically from `data/jobs.csv` (a few minutes, once). The app starts when
training finishes. It retrains by itself if the saved models cannot be read on your computer, or after you install XGBoost /
Sentence-BERT. To skip this, set `CAREERCAST_SKIP_TRAIN=1`.

Open http://127.0.0.1:5000. Three new sidebar links appear on every page: **Top-K Career Recommendations**,
**Learning Path** and **Model Dashboard**. (Your existing `.venv` works too: just run
`pip install -r requirements-milestone2.txt` inside it.)

## What Milestone 2 adds (mapped to the PDF)
| PDF requirement | Where |
|---|---|
| Random Forest + XGBoost with cross-validated hyperparameter tuning | `milestone2/train.py` (GridSearchCV, scoring = macro F1) |
| Skill embeddings (Sentence-BERT fine-tuned on job descriptions) | `milestone2/features.py`, `milestone2/finetune.py` |
| Top-K ranking with confidence + skill alignment | `milestone2/ranking.py`, page **Top-K Career Recommendations** |
| Validate against SemEval / LinkedIn transition data | `milestone2/evaluate.py` + `data/` (see below) |
| Market demand signals in the composite score | `milestone2/market.py` |
| Model dashboard (F1 comparison, Top-5, t-SNE) | page **Model Dashboard** |

### Learning path (location, salary and level progression)
Page **Learning Path** builds a staged course path (Beginner → Intermediate → Advanced + capstone) for any career:
* **Links:** every course shows a real link and an *Open course* button (opens in a new tab and marks it *in progress*).
* **Completion → increment:** *Mark completed* records the course (optional certificate link), adds its skills to your
  ranking, raises **path progress %**, unlocks the **next course**, advances your **level**
  (Starter → Foundation → Practitioner → Job-ready) when a stage is finished, and increases the **salary outlook**.
  *Undo* reverses a mistaken completion.
* **Location & salary:** choose a city, years of experience and expected salary (₹ LPA), and optionally "free courses only".
  These change demand scores, salary estimates, the projected salary at each level, whether your target is reachable,
  the career ranking, and which provider is preferred (India-based providers first).
* Export the path as CSV.

## Training the models
```
python -m milestone2.train                 # uses data/jobs.csv
python -m milestone2.finetune              # OPTIONAL: fine-tune Sentence-BERT (needs requirements-sbert.txt)
python -m milestone2.train --embedding sbert
python -m milestone2.evaluate              # re-run the validation sets
python -m unittest discover -s tests -v    # 16 tests
```

## What is real and what is still an estimate
1. **Training data.** `data/jobs.csv` (your dataset, semicolon-separated: `Job Title;Skills;Job Description;Certifications`) is included and
   used for training. Of its 2,458 rows, the ones whose job title matches one of the 15 careers (about 915 rows) are used. The loader detects
   the `;` or `,` separator automatically. If the file is missing, the models fall back to synthetic practice data and the dashboard says so.
2. **XGBoost.** Real XGBoost is used when the `xgboost` package is installed (`requirements-milestone2.txt`). Without it, scikit-learn
   Gradient Boosting stands in and is labelled "XGBoost fallback". The packaged results were produced without XGBoost; the first run on a
   computer with XGBoost retrains automatically.
3. **Target "XGBoost ensemble macro F1 >= 80%".** This is measured on the *ensemble* (Logistic Regression + Random Forest + XGBoost,
   probabilities averaged, the same blend the recommendations use). The dashboard shows it two ways: on the single held-out split and with
   5-fold cross-validation over all rows (the more reliable figure, because some careers have only a few test examples).
4. **Target "synonym alignment >= 85%".** Skills are mapped to their canonical taxonomy name before embedding ("JS" -> "javascript"), so the
   canonical synonym pairs align by design. This normalisation is also useful for real user input. The dashboard additionally reports the
   score on *unseen* paraphrases (the embedding on its own), which is lower with the offline fallback. Sentence-BERT
   (`requirements-sbert.txt`) is the upgrade for that number.
5. **SemEval / LinkedIn benchmarks** are not bundled. `data/career_transitions_sample.csv` is a 30-row hand-written sample. Put real
   exports in `data/external_benchmark.csv` (`skills,target_career`) to have them evaluated.
6. **Market data** (salary bands, city multipliers, demand index) are *indicative planning estimates* in `milestone2/market.py`, not live data.
7. **Course links** point to official course pages or provider search pages. Spot-check them. Completion is self-reported.
8. **Model confidence range** is the min-max spread across models (agreement), not a statistical confidence interval.

## Not in Milestone 2 (planned for Milestone 3+ in the PDF)
FastAPI service, MLflow registry, GitHub Actions gate, Streamlit UI, PostgreSQL. (A small JSON endpoint exists at `/m2/api/recommend`.)

## Database
Milestone 2 adds three tables to the same SQLite file the first time you start `run_milestone2.py`
(`m2_preferences`, `m2_course_progress`, `m2_recommendation_log`). Existing tables and rows are not altered. Back up the DB first if you wish.
