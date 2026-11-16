"""Inference helpers: load the Milestone 2 ensemble and reuse the Milestone 1 model."""
import logging
from collections import OrderedDict

import numpy as np

from .catalog import CAREERS, CAREER_CATALOG
from .config import ENSEMBLE_PATH

log = logging.getLogger(__name__)
_ensemble_cache = {"loaded": False, "value": None}

DISPLAY_NAMES = {
    "m1_logistic_regression": "Logistic Regression (Milestone 1 model)",
    "random_forest": "Random Forest",
    "xgboost": "XGBoost",
}


def load_ensemble(force=False):
    """Load models/m2_ensemble.joblib once. Returns None when missing or unreadable."""
    if _ensemble_cache["loaded"] and not force:
        return _ensemble_cache["value"]
    value = None
    if ENSEMBLE_PATH.exists():
        try:
            import joblib
            value = joblib.load(ENSEMBLE_PATH)
        except Exception:
            log.exception("Could not load %s. Re-run: python -m milestone2.train", ENSEMBLE_PATH)
    _ensemble_cache.update(loaded=True, value=value)
    return value


def m1_probabilities(skills_text, certifications_text=""):
    """Milestone 1's 118-class model, folded into catalogue careers (renormalised to sum 1)."""
    try:
        from ml.predict_multifeature import predict_careers as m1_predict
        results = m1_predict(skills=skills_text, job_description="", certifications=certifications_text, top_k=500)
    except Exception:
        log.exception("Milestone 1 model unavailable")
        return None
    if not results:
        return None
    by_label = {str(r["career"]): float(r["score"]) / 100.0 for r in results}
    vector = np.array([sum(by_label.get(lbl, 0.0) for lbl in CAREER_CATALOG[c]["model_labels"]) for c in CAREERS])
    total = vector.sum()
    return vector / total if total > 0 else None


def member_probabilities(skills_text, certifications_text=""):
    """Return OrderedDict(member name -> probability vector aligned to CAREERS)."""
    members = OrderedDict()
    m1 = m1_probabilities(skills_text, certifications_text)
    if m1 is not None:
        members["m1_logistic_regression"] = m1
    ensemble = load_ensemble()
    if ensemble:
        text = " ".join(x for x in (skills_text, certifications_text) if x).strip()
        classes = list(ensemble["classes"])
        for name, pipeline in ensemble["members"].items():
            try:
                raw = pipeline.predict_proba([text])[0]
            except Exception:
                log.exception("Member %s failed", name)
                continue
            lookup = dict(zip(classes, raw))
            vector = np.array([lookup.get(c, 0.0) for c in CAREERS])
            total = vector.sum()
            if total > 0:
                members[name] = vector / total
    return members


def member_display_name(name):
    ensemble = load_ensemble()
    if ensemble and name in ensemble.get("display", {}):
        return ensemble["display"][name]
    return DISPLAY_NAMES.get(name, name)
