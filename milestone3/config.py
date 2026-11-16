"""Paths and constants for Milestone 3."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"

REGISTRY_JSON = MODELS_DIR / "m3_registry.json"          # always written, read by the web UI and API
CI_BASELINE_JSON = MODELS_DIR / "m3_ci_baseline.json"    # last accepted macro F1 (regression gate)
API_BENCHMARK_JSON = MODELS_DIR / "m3_api_benchmark.json"
MLFLOW_DIR = BASE_DIR / "mlruns"
MLFLOW_URI = "sqlite:///" + (MLFLOW_DIR / "mlflow.db").as_posix()
MODEL_NAME = "CareerCast_Recommender"

MIN_MACRO_F1 = 0.78            # PDF: CI pipeline enforces macro F1 >= 78%
MAX_REGRESSION = 0.01          # blocks a drop of more than 1 point against the baseline
API_P95_TARGET_MS = 300        # PDF: 95th percentile inference <= 300 ms

QUESTIONS_MIN, QUESTIONS_MAX, QUESTIONS_DEFAULT = 25, 35, 30
INTERVIEW_TYPES = ["Technical", "HR", "Aptitude", "Coding"]
MIXED = "Mixed"

# Optional real-AI mode: set ANTHROPIC_API_KEY (and optionally CAREERCAST_LLM_MODEL).
LLM_MODEL = os.getenv("CAREERCAST_LLM_MODEL", "claude-sonnet-5-5")
LLM_TIMEOUT_S = 90
# Coding answers are executed in a restricted subprocess. Set CAREERCAST_RUN_CODE=0 to turn that off.
RUN_CODE = os.getenv("CAREERCAST_RUN_CODE", "1") == "1"
