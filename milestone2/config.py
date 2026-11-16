"""Paths and tunable constants for Milestone 2."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"

ENSEMBLE_PATH = MODELS_DIR / "m2_ensemble.joblib"
METRICS_PATH = MODELS_DIR / "m2_metrics.json"
EMBEDDING_2D_PATH = MODELS_DIR / "m2_embedding_2d.json"
SBERT_FINETUNED_DIR = MODELS_DIR / "sbert_finetuned"
JOBS_CSV = DATA_DIR / "jobs.csv"                      # optional: your M1 training data
TRANSITIONS_CSV = DATA_DIR / "career_transitions_sample.csv"
EXTERNAL_BENCHMARK_CSV = DATA_DIR / "external_benchmark.csv"  # optional SemEval / LinkedIn export

DEFAULT_K = 5
RANDOM_STATE = 42
SBERT_BASE_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# Composite ranking weights (renormalised automatically when a signal is missing).
WEIGHTS = {"model": 0.50, "alignment": 0.25, "demand": 0.15, "salary": 0.10}

# Targets taken from the Milestone 2 evaluation criteria in the project PDF.
TARGETS = {"xgboost_macro_f1": 0.80, "top5_recall": 0.90, "synonym_alignment": 0.85}
