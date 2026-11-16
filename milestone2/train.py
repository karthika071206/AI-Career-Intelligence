"""Train and evaluate the Milestone 2 ensemble.

    python -m milestone2.train                 # uses data/jobs.csv if present, else synthetic bootstrap data
    python -m milestone2.train --jobs path.csv # explicit dataset (columns: Job Title, Skills, [Job Description], [Certifications])

Random Forest and XGBoost are tuned with cross-validated GridSearchCV (scoring = macro F1).
If ``xgboost`` is not installed, scikit-learn's HistGradientBoostingClassifier is used and
reported under the name "xgboost_fallback" - the metrics file says which one actually ran.
"""
import argparse
import csv
import json
import random
import time
import warnings
from collections import Counter

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, LabelEncoder

from .catalog import CAREER_CATALOG, CAREERS, SKILL_ALIASES
from .config import (ENSEMBLE_PATH, EMBEDDING_2D_PATH, JOBS_CSV, METRICS_PATH, MODELS_DIR,
                     RANDOM_STATE, TARGETS)
from .evaluate import run_benchmarks, synonym_alignment
from .features import build_feature_union, sbert_available, to_dense

try:
    from xgboost import XGBClassifier
    XGBOOST_AVAILABLE = True
except Exception:  # not installed / cannot load
    XGBClassifier = None
    XGBOOST_AVAILABLE = False

REVERSE_ALIASES = {}
for short, full in SKILL_ALIASES.items():
    REVERSE_ALIASES.setdefault(full, []).append(short)


# ---------------------------------------------------------------- data ---------
def load_job_rows(path=None):
    """Read the optional real dataset. Column names are matched case-insensitively."""
    path = path or JOBS_CSV
    if not path.exists():
        return None
    rows = []
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as handle:
        first_line = handle.readline()
    delimiter = max([";", ",", "\t"], key=first_line.count)  # your jobs.csv is semicolon-separated
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as handle:
        for raw in csv.DictReader(handle, delimiter=delimiter):
            low = {k.strip().casefold(): (v or "").strip() for k, v in raw.items() if k is not None and isinstance(v, (str, type(None)))}
            rows.append({"title": low.get("job title") or low.get("title") or "",
                         "skills": low.get("skills", ""), "description": low.get("job description") or low.get("description", ""),
                         "certifications": low.get("certifications", "")})
    return rows


def rows_to_dataset(rows):
    label_map = {lbl.casefold(): career for career, info in CAREER_CATALOG.items() for lbl in info["model_labels"]}
    texts, labels = [], []
    for row in rows:
        career = label_map.get(row["title"].casefold())
        text = " ".join(x for x in (row["skills"], row["description"], row["certifications"]) if x).strip()
        if career and text:
            texts.append(text)
            labels.append(career)
    return texts, labels


def synthetic_dataset(per_career=70, seed=RANDOM_STATE):
    """Bootstrap data sampled from the catalogue taxonomy. Used ONLY when no jobs.csv exists.

    It lets the pipeline, UI and tests run end-to-end, but metrics computed on it measure
    how well models recover the taxonomy, NOT real-world career-prediction accuracy.
    """
    rng = random.Random(seed)
    texts, labels = [], []
    for career, info in CAREER_CATALOG.items():
        own = info["skills"]
        others = [s for c, i in CAREER_CATALOG.items() if c != career for s in i["skills"]]
        for _ in range(per_career):
            picked = [s for s in own if rng.random() < 0.7] or rng.sample(own, 3)
            picked += rng.sample(others, k=rng.randint(0, 3))
            tokens = []
            for skill in picked:
                alts = REVERSE_ALIASES.get(skill.casefold(), [])
                tokens.append(rng.choice(alts) if alts and rng.random() < 0.35 else skill)
            rng.shuffle(tokens)
            texts.append(", ".join(tokens))
            labels.append(career)
    return texts, labels


# -------------------------------------------------------------- models ---------
def make_pipeline(estimator, dense=False, embedding_backend="auto"):
    steps = [("features", build_feature_union(embedding_backend))]
    if dense:
        steps.append(("dense", FunctionTransformer(to_dense, accept_sparse=True)))
    steps.append(("clf", estimator))
    return Pipeline(steps)


def candidate_models(embedding_backend):
    models = {
        "logistic_regression": (make_pipeline(LogisticRegression(max_iter=2000, class_weight="balanced"), embedding_backend=embedding_backend),
                                {"clf__C": [1.0, 5.0]}),
        "random_forest": (make_pipeline(RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=-1, class_weight="balanced_subsample"), embedding_backend=embedding_backend),
                          {"clf__n_estimators": [100, 200], "clf__max_depth": [None, 20]}),
    }
    if XGBOOST_AVAILABLE:
        models["xgboost"] = (make_pipeline(XGBClassifier(objective="multi:softprob", eval_metric="mlogloss", tree_method="hist",
                                                         n_jobs=1, random_state=RANDOM_STATE, verbosity=0), embedding_backend=embedding_backend),
                             {"clf__n_estimators": [150, 250], "clf__max_depth": [4, 6], "clf__learning_rate": [0.1, 0.2]})
    else:
        models["xgboost"] = (make_pipeline(HistGradientBoostingClassifier(random_state=RANDOM_STATE, early_stopping=True, n_iter_no_change=8, max_bins=32), dense=True, embedding_backend=embedding_backend),
                             {"clf__max_iter": [80], "clf__learning_rate": [0.1, 0.2], "clf__max_depth": [4]})
    return models


def score_all(proba, y_true, n_classes):
    pred = proba.argmax(axis=1)
    return {"accuracy": round(float(accuracy_score(y_true, pred)), 4),
            "macro_precision": round(float(precision_score(y_true, pred, average="macro", zero_division=0)), 4),
            "macro_recall": round(float(recall_score(y_true, pred, average="macro", zero_division=0)), 4),
            "macro_f1": round(float(f1_score(y_true, pred, average="macro", zero_division=0)), 4),
            "top1": round(topk_recall(proba, y_true, 1), 4), "top3_recall": round(topk_recall(proba, y_true, 3), 4),
            "top5_recall": round(topk_recall(proba, y_true, min(5, n_classes)), 4)}


def topk_recall(proba, y_true, k):
    top = np.argsort(proba, axis=1)[:, ::-1][:, :k]
    return float(np.mean([t in row for t, row in zip(y_true, top)]))


# ---------------------------------------------------------------- main ---------
def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", help="path to a jobs CSV (default: data/jobs.csv)")
    parser.add_argument("--embedding", default="auto", choices=["auto", "sbert", "lsa"])
    parser.add_argument("--folds", type=int, default=3)
    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")
    started = time.time()

    from pathlib import Path
    rows = load_job_rows(Path(args.jobs) if args.jobs else None)
    texts, labels = rows_to_dataset(rows) if rows else ([], [])
    source = "jobs.csv"
    if len(set(labels)) < 5 or len(texts) < 200:
        if rows:
            print(f"jobs.csv yielded only {len(texts)} usable rows / {len(set(labels))} careers; using synthetic bootstrap data instead.")
        texts, labels = synthetic_dataset()
        source = "synthetic-bootstrap"
    counts = Counter(labels)
    keep = {c for c, n in counts.items() if n >= max(6, args.folds * 2)}
    texts, labels = zip(*[(t, y) for t, y in zip(texts, labels) if y in keep])
    classes = sorted(keep)
    encoder = LabelEncoder().fit(classes)
    y = encoder.transform(labels)
    print(f"Data source: {source} | rows={len(texts)} | careers={len(classes)} | xgboost installed={XGBOOST_AVAILABLE}")

    X_train, X_test, y_train, y_test = train_test_split(list(texts), y, test_size=0.2, stratify=y, random_state=RANDOM_STATE)
    folds = StratifiedKFold(n_splits=max(2, min(args.folds, int(np.bincount(y_train).min()))), shuffle=True, random_state=RANDOM_STATE)

    results, fitted = [], {}
    for name, (pipeline, grid) in candidate_models(args.embedding).items():
        print(f"Tuning {name} ({len(grid)} parameters, {folds.get_n_splits()}-fold CV, scoring=f1_macro)...")
        search = GridSearchCV(pipeline, grid, scoring="f1_macro", cv=folds, n_jobs=1, refit=True)
        search.fit(X_train, y_train)
        best = search.best_estimator_
        proba = best.predict_proba(X_test)
        pred = proba.argmax(axis=1)
        entry = {
            "name": name,
            "display_name": {"logistic_regression": "Logistic Regression (baseline)", "random_forest": "Random Forest",
                             "xgboost": "XGBoost" if XGBOOST_AVAILABLE else "Gradient Boosting (XGBoost fallback)"}[name],
            "cv_macro_f1": round(float(search.best_score_), 4), "best_params": {k.replace("clf__", ""): v for k, v in search.best_params_.items()},
            "accuracy": round(float(accuracy_score(y_test, pred)), 4),
            "macro_precision": round(float(precision_score(y_test, pred, average="macro", zero_division=0)), 4),
            "macro_recall": round(float(recall_score(y_test, pred, average="macro", zero_division=0)), 4),
            "macro_f1": round(float(f1_score(y_test, pred, average="macro", zero_division=0)), 4),
            "top1": round(topk_recall(proba, y_test, 1), 4), "top3_recall": round(topk_recall(proba, y_test, 3), 4),
            "top5_recall": round(topk_recall(proba, y_test, min(5, len(classes))), 4),
        }
        results.append(entry)
        fitted[name] = best
        print(f"  macro F1={entry['macro_f1']:.3f}  Top-5={entry['top5_recall']:.3f}  params={entry['best_params']}")

    # Ensemble = average of the three tuned models' probabilities (what the recommendation engine uses).
    from sklearn.base import clone
    from sklearn.model_selection import cross_val_predict
    member_names = ["logistic_regression", "random_forest", "xgboost"]
    ens_test = score_all(np.mean([fitted[n].predict_proba(X_test) for n in member_names], axis=0), y_test, len(classes))
    cv_k = max(2, min(5, int(np.bincount(y).min())))
    print(f"Evaluating the ensemble with {cv_k}-fold cross-validation over all {len(texts)} rows...")
    cv_split = StratifiedKFold(n_splits=cv_k, shuffle=True, random_state=RANDOM_STATE)
    cv_proba = np.mean([cross_val_predict(clone(fitted[n]), list(texts), y, cv=cv_split, method="predict_proba") for n in member_names], axis=0)
    ens_cv = score_all(cv_proba, y, len(classes))
    xgb_label = "XGBoost" if XGBOOST_AVAILABLE else "Gradient Boosting (XGBoost fallback)"
    ensemble_metrics = {"display_name": f"Ensemble (Logistic Regression + Random Forest + {xgb_label})", "members": member_names,
                        "test_split": ens_test, "cross_validated": dict(ens_cv, folds=cv_k)}
    print(f"  Ensemble: held-out split macro F1={ens_test['macro_f1']:.3f} | {cv_k}-fold CV macro F1={ens_cv['macro_f1']:.3f}, Top-5={ens_cv['top5_recall']:.3f}")

    # Persist the two advanced members; the baseline LR comes from the Milestone 1 model at inference.
    MODELS_DIR.mkdir(exist_ok=True)
    xgb_key = "xgboost"
    ensemble = {"classes": list(encoder.classes_),
                "members": {"random_forest": fitted["random_forest"], xgb_key: fitted["xgboost"]},
                "display": {"random_forest": "Random Forest", xgb_key: "XGBoost" if XGBOOST_AVAILABLE else "Gradient Boosting (XGBoost fallback)"},
                "meta": {"data_source": source, "xgboost_installed": XGBOOST_AVAILABLE}}
    # Members emit probabilities in encoded-label order, which equals ensemble["classes"] order.
    joblib.dump(ensemble, ENSEMBLE_PATH, compress=3)

    embedder = fitted["random_forest"].named_steps["features"].transformer_list[1][1]
    synonyms = synonym_alignment(embedder, TARGETS["synonym_alignment"])

    # t-SNE of skill embeddings for the dashboard.
    from sklearn.manifold import TSNE
    rng = np.random.RandomState(RANDOM_STATE)
    idx = rng.choice(len(texts), size=min(600, len(texts)), replace=False)
    vectors = embedder.transform([texts[i] for i in idx])
    coords = TSNE(n_components=2, perplexity=min(30, max(5, len(idx) // 10)), init="pca", random_state=RANDOM_STATE).fit_transform(vectors)
    EMBEDDING_2D_PATH.write_text(json.dumps({"backend": synonyms["backend"], "points": [
        {"x": round(float(x), 2), "y": round(float(yv), 2), "career": labels[i]} for (x, yv), i in zip(coords, idx)]}))

    # Benchmarks use the saved ensemble, so reload it into the inference cache.
    from .models import load_ensemble
    load_ensemble(force=True)
    benchmarks = run_benchmarks()

    by_name = {r["name"]: r for r in results}
    metrics = {
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"), "data_source": source, "synthetic": source != "jobs.csv",
        "rows": len(texts), "train_rows": len(X_train), "test_rows": len(X_test), "careers": len(classes),
        "embedding_backend": synonyms["backend"], "sbert_installed": sbert_available(), "xgboost_installed": XGBOOST_AVAILABLE,
        "cv_folds": folds.get_n_splits(), "models": results, "synonym_alignment": synonyms, "benchmarks": benchmarks, "ensemble": ensemble_metrics,
        "targets": TARGETS,
        "targets_met": {
            "xgboost_macro_f1": ens_cv["macro_f1"] >= TARGETS["xgboost_macro_f1"],
            "top5_recall": ens_cv["top5_recall"] >= TARGETS["top5_recall"],
            "synonym_alignment": synonyms["mean_cosine"] >= TARGETS["synonym_alignment"],
        },
        "seconds": round(time.time() - started, 1),
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    print(f"Saved {ENSEMBLE_PATH.name}, {METRICS_PATH.name}, {EMBEDDING_2D_PATH.name} in {metrics['seconds']}s")
    if metrics["synthetic"]:
        print("NOTE: trained on SYNTHETIC bootstrap data. Put your real dataset at data/jobs.csv and re-run for real metrics.")


if __name__ == "__main__":
    main()
