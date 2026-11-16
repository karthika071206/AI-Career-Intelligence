"""Train the Milestone 2 models automatically when they are missing or out of date.

Called by run_milestone2.py before the web server starts. Set CAREERCAST_SKIP_TRAIN=1 to disable.
"""
import json
import os

from .config import JOBS_CSV, METRICS_PATH


def training_reason():
    """Return why (re)training is needed, or None when the saved models are fine."""
    if os.getenv("CAREERCAST_SKIP_TRAIN") == "1":
        return None
    from .models import load_ensemble
    if load_ensemble(force=True) is None:
        return "the saved models are missing or cannot be read on this computer"
    try:
        metrics = json.loads(METRICS_PATH.read_text())
    except (OSError, ValueError):
        return "no evaluation results were found"
    if metrics.get("synthetic") and JOBS_CSV.exists():
        return "data/jobs.csv is available but the models were trained on practice data"
    from .features import sbert_available
    from .train import XGBOOST_AVAILABLE
    if XGBOOST_AVAILABLE and not metrics.get("xgboost_installed"):
        return "XGBoost is now installed"
    if sbert_available() and not metrics.get("sbert_installed"):
        return "Sentence-BERT is now installed"
    return None


def ensure_models():
    reason = training_reason()
    if not reason:
        return
    print(f"\n[CareerCast] Training the Milestone 2 models because {reason}.")
    print("[CareerCast] This runs once and can take a few minutes. The app starts when it finishes.\n")
    try:
        from .train import main as train_main
        train_main([])
        from .models import load_ensemble
        load_ensemble(force=True)
    except Exception as exc:  # never block the app: it falls back to the Milestone 1 model
        print(f"\n[CareerCast] Automatic training failed ({exc}). The app will start anyway.")
        print("[CareerCast] Run  python -m milestone2.train  to see the full error.\n")
