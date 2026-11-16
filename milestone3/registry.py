"""Model registry (MLflow) and the CI accuracy gate.

    python -m milestone3.registry              # register the trained Milestone 2 models, promote the best one
    python -m milestone3.registry --gate       # exit code 1 when macro F1 < 78% or it regressed (used by CI)

Every registration is written to models/m3_registry.json (read by the web UI and the API) and, when the
``mlflow`` package is installed, also logged to a local MLflow store (mlruns/) with the model registry
CareerCast_Recommender. The best model that meets the F1 threshold gets the alias "production"; older
versions are marked Archived.
"""
import argparse
import json
import sys
from datetime import datetime

from . import config

ENDPOINTS = [
    ("POST", "/predict", "Predict job role", "Top-1 job role with class probabilities for a skill list"),
    ("POST", "/recommend", "Recommend learning paths", "Top-K careers (confidence, alignment, demand) and a staged learning path"),
    ("POST", "/gap-report", "Generate skill gap report", "Matched and missing skills with priorities, practice tasks and courses"),
    ("POST", "/interview/questions", "Generate interview questions", "25-35 questions for a role and interview type"),
    ("POST", "/interview/evaluate", "Evaluate interview answers", "Score answers and return the performance analysis"),
    ("GET", "/registry", "Model registry", "Registered model versions and the production model"),
    ("GET", "/metrics/latency", "Latency", "p50 / p95 latency of recent inference requests"),
    ("GET", "/health", "Health check", "Service status"),
]


# ------------------------------------------------------------------ helpers ----
def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    except (OSError, ValueError):
        return None


def read_registry():
    return _read(config.REGISTRY_JSON)


def read_benchmark():
    return _read(config.API_BENCHMARK_JSON)


def read_metrics():
    from milestone2.config import METRICS_PATH
    return _read(METRICS_PATH)


# --------------------------------------------------------------------- gate ----
def evaluate_gate(metrics, baseline=None, threshold=None, tolerance=None):
    """Decide whether the trained models pass the CI accuracy gate."""
    threshold = config.MIN_MACRO_F1 if threshold is None else threshold
    tolerance = config.MAX_REGRESSION if tolerance is None else tolerance
    if not metrics or not metrics.get("models"):
        return {"passed": False, "f1": None, "threshold": threshold, "baseline": baseline, "message": "No evaluation metrics found. Run: python -m milestone2.train",
                "best_model": None, "checks": []}
    best = max(metrics["models"], key=lambda m: m["macro_f1"])
    f1 = float(best["macro_f1"])
    checks = [{"name": f"Best model macro F1 >= {threshold:.2f}", "ok": f1 >= threshold, "detail": f"{best['display_name']}: {f1:.4f}"}]
    if baseline is not None:
        checks.append({"name": f"No regression vs baseline ({baseline:.4f}, tolerance {tolerance:.2f})", "ok": f1 >= baseline - tolerance, "detail": f"{f1:.4f}"})
    top5 = metrics.get("ensemble", {}).get("test_split", {}).get("top5_recall")
    if top5 is not None:
        checks.append({"name": "Ensemble Top-5 recall >= 0.90", "ok": top5 >= 0.90, "detail": f"{top5:.4f}"})
    passed = all(c["ok"] for c in checks)
    failed = [c["name"] for c in checks if not c["ok"]]
    note = " (trained on synthetic data, not a real result)" if metrics.get("synthetic") else ""
    return {"passed": passed, "f1": f1, "threshold": threshold, "baseline": baseline, "best_model": best["display_name"], "checks": checks,
            "message": ("Gate passed" if passed else "Gate FAILED: " + "; ".join(failed)) + note}


def gate_status():
    baseline = (_read(config.CI_BASELINE_JSON) or {}).get("macro_f1")
    return evaluate_gate(read_metrics(), baseline)


# ----------------------------------------------------------------- registry ----
def _params(value):
    return {str(k): str(v) for k, v in (value or {}).items()}


def _log_to_mlflow(models, ensemble, metrics, best_name):
    """Log runs and register model versions in MLflow. Returns a dict describing what happened."""
    try:
        import mlflow
        import mlflow.sklearn
        from mlflow.tracking import MlflowClient
    except Exception as exc:  # mlflow not installed
        return {"enabled": False, "error": f"mlflow not installed ({exc.__class__.__name__}); JSON registry only"}
    result = {"enabled": True, "tracking_uri": config.MLFLOW_URI, "versions": {}}
    try:
        config.MLFLOW_DIR.mkdir(exist_ok=True)
        mlflow.set_tracking_uri(config.MLFLOW_URI)
        mlflow.set_experiment("CareerCast")
        client = MlflowClient()
        for entry in models:
          try:
            with mlflow.start_run(run_name=entry["display_name"]) as run:
                mlflow.log_params(_params(entry["best_params"]))
                mlflow.log_params({"model": entry["name"], "dataset": metrics.get("data_source", ""), "rows": metrics.get("rows", 0)})
                mlflow.log_metrics({k: float(entry[k]) for k in ("accuracy", "macro_precision", "macro_recall", "macro_f1", "top3_recall", "top5_recall", "cv_macro_f1")})
                mlflow.set_tag("trained_at", metrics.get("trained_at", ""))
                pipeline = (ensemble or {}).get("members", {}).get(entry["name"])
                logged = False
                if pipeline is not None:
                    for kwargs in ({"name": "model", "serialization_format": "cloudpickle"}, {"artifact_path": "model", "serialization_format": "cloudpickle"},
                                   {"artifact_path": "model"}):
                        try:
                            mlflow.sklearn.log_model(pipeline, **kwargs)
                            logged = True
                            break
                        except TypeError:       # this MLflow version does not know the keyword; try the next spelling
                            continue
                        except Exception as exc:
                            result.setdefault("warnings", []).append(f"{entry['name']}: model artifact not logged ({str(exc)[:120]})")
                            break
                else:                           # Milestone 1 baseline: its pipeline lives in models/, load and log it too
                    try:
                        import joblib
                        from milestone2.config import MODELS_DIR
                        baseline = joblib.load(MODELS_DIR / "career_multifeature_model.joblib")
                        baseline = baseline.get("pipeline", baseline.get("model", baseline)) if isinstance(baseline, dict) else baseline
                        mlflow.sklearn.log_model(baseline, name="model", serialization_format="cloudpickle")
                        logged = True
                    except Exception as exc:
                        result.setdefault("warnings", []).append(f"{entry['name']}: baseline logged with metrics only ({str(exc)[:100]})")
                uri = f"runs:/{run.info.run_id}/model" if logged else None
                entry["mlflow_run_id"] = run.info.run_id
                if uri:
                    version = mlflow.register_model(uri, config.MODEL_NAME)
                    entry["mlflow_version"] = int(version.version)
                    client.set_model_version_tag(config.MODEL_NAME, version.version, "macro_f1", f"{entry['macro_f1']:.4f}")
                    if entry["name"] == best_name:
                        client.set_registered_model_alias(config.MODEL_NAME, "production", version.version)
                    result["versions"][entry["name"]] = int(version.version)
          except Exception as exc:
            result.setdefault("warnings", []).append(f"{entry['name']}: {exc.__class__.__name__}: {str(exc)[:120]}")
    except Exception as exc:
        result["error"] = f"{exc.__class__.__name__}: {exc}"
    return result


def register_all(force=False, use_mlflow=True):
    """Register the models in models/m2_metrics.json. Safe to call repeatedly (skips when nothing changed)."""
    metrics = read_metrics()
    if not metrics or not metrics.get("models"):
        raise RuntimeError("No trained models found. Run: python -m milestone2.train")
    current = read_registry() or {"model_name": config.MODEL_NAME, "versions": []}
    if not force and current["versions"] and current["versions"][-1].get("trained_at") == metrics["trained_at"]:
        return current
    best = max(metrics["models"], key=lambda m: m["macro_f1"])
    eligible = best["macro_f1"] >= config.MIN_MACRO_F1
    ensemble = None
    if use_mlflow:
        try:
            from milestone2.models import load_ensemble
            ensemble = load_ensemble()
        except Exception:
            ensemble = None
    batch = [dict(m) for m in metrics["models"]]
    mlflow_info = _log_to_mlflow(batch, ensemble, metrics, best["name"] if eligible else None) if use_mlflow else {"enabled": False, "error": "disabled"}
    number = max((v["version"] for v in current["versions"]), default=0)
    for old in current["versions"]:
        if old["status"] == "Production":
            old["status"] = "Archived"
    for entry in sorted(batch, key=lambda m: m["macro_f1"]):
        number += 1
        status = "Production" if (eligible and entry["name"] == best["name"]) else "Archived"
        current["versions"].append({"version": number, "model": entry["name"], "display_name": entry["display_name"], "status": status, "macro_f1": entry["macro_f1"],
                                    "top5_recall": entry["top5_recall"], "accuracy": entry["accuracy"], "best_params": entry["best_params"],
                                    "trained_at": metrics["trained_at"], "data_source": metrics.get("data_source"), "synthetic": bool(metrics.get("synthetic")),
                                    "mlflow_run_id": entry.get("mlflow_run_id"), "mlflow_version": entry.get("mlflow_version")})
    current.update(model_name=config.MODEL_NAME, updated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), mlflow=mlflow_info, min_macro_f1=config.MIN_MACRO_F1,
                   production=next((v for v in reversed(current["versions"]) if v["status"] == "Production"), None))
    config.MODELS_DIR.mkdir(exist_ok=True)
    config.REGISTRY_JSON.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current


def ensure_registry():
    """Called at startup: registers the models once per training run. Never raises."""
    try:
        if read_metrics():
            return register_all()
    except Exception as exc:  # the web app must start even if MLflow misbehaves
        print(f"[CareerCast] Model registry skipped: {exc}")
    return None


def update_baseline(f1):
    config.CI_BASELINE_JSON.write_text(json.dumps({"macro_f1": round(float(f1), 4), "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}, indent=2), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="CareerCast model registry and CI gate")
    parser.add_argument("--gate", action="store_true", help="evaluate the CI accuracy gate and exit 1 on failure")
    parser.add_argument("--update-baseline", action="store_true", help="after a passing gate, store the new macro F1 as the baseline")
    parser.add_argument("--force", action="store_true", help="register even if this training run is already registered")
    parser.add_argument("--no-mlflow", action="store_true", help="write only the JSON registry")
    args = parser.parse_args(argv)
    if args.gate:
        status = gate_status()
        print(status["message"])
        for check in status["checks"]:
            print(("  PASS  " if check["ok"] else "  FAIL  ") + check["name"] + "  ->  " + check["detail"])
        if status["passed"] and args.update_baseline:
            update_baseline(status["f1"])
            print("Baseline updated.")
        return 0 if status["passed"] else 1
    registry = register_all(force=args.force, use_mlflow=not args.no_mlflow)
    prod = registry.get("production")
    print(f"Registered {len(registry['versions'])} model versions in {config.MODEL_NAME}.")
    print("Production:", f"v{prod['version']} {prod['display_name']} (macro F1 {prod['macro_f1']})" if prod else "none (no model met the F1 threshold)")
    info = registry.get("mlflow", {})
    print("MLflow:", "logged to " + info["tracking_uri"] if info.get("enabled") and not info.get("error") else info.get("error", "disabled"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
