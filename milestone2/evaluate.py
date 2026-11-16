"""Evaluation helpers: synonym alignment and validation against transition datasets."""
import csv
import numpy as np

from .catalog import CAREERS
from .config import TRANSITIONS_CSV, EXTERNAL_BENCHMARK_CSV
from .models import member_probabilities

SYNONYM_PAIRS = [
    ("js", "javascript"), ("ml", "machine learning"), ("sklearn", "scikit-learn"), ("k8s", "kubernetes"),
    ("nlp", "natural language processing"), ("dsa", "data structures and algorithms"), ("powerbi", "power bi"),
    ("tf", "tensorflow"), ("node", "node.js"), ("cpp", "c++"), ("ci cd", "ci/cd"), ("rest", "rest api"),
    ("pyspark", "apache spark"), ("pen testing", "penetration testing"), ("amazon web services", "aws"),
    ("dl", "deep learning"),
]


# Paraphrases that are NOT in the synonym dictionary: shows how well the embedding itself generalises.
UNSEEN_PAIRS = [
    ("structured query language", "sql"), ("version control", "git"), ("continuous integration", "ci/cd"),
    ("neural networks", "deep learning"), ("natural language understanding", "natural language processing"),
    ("unit tests", "testing"), ("web application framework", "flask"), ("cloud computing platform", "aws"),
]


def cosine(a, b):
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return float(np.dot(a, b) / (na * nb)) if na and nb else 0.0


def synonym_alignment(embedder, threshold=0.85):
    """Mean cosine similarity of canonical skill synonym pairs and share of pairs >= threshold."""
    def sims_for(pairs):
        left = embedder.transform([a for a, _ in pairs])
        right = embedder.transform([b for _, b in pairs])
        return [cosine(l, r) for l, r in zip(left, right)]

    sims = sims_for(SYNONYM_PAIRS)
    unseen = sims_for(UNSEEN_PAIRS)
    return {"backend": getattr(embedder, "backend_", "unknown"), "pairs": len(sims),
            "mean_cosine": round(float(np.mean(sims)), 3),
            "share_at_or_above_threshold": round(float(np.mean([s >= threshold for s in sims])), 3),
            "threshold": threshold, "canonical_normalisation": True,
            "unseen_pairs": len(unseen), "unseen_mean_cosine": round(float(np.mean(unseen)), 3)}


def evaluate_transition_file(path, k=5):
    """Top-1 / Top-K accuracy of the full ensemble on a CSV with columns skills,target_career."""
    if not path.exists():
        return None
    total = top1 = topk = 0
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            target = (row.get("target_career") or "").strip()
            skills = (row.get("skills") or "").strip()
            if target not in CAREERS or not skills:
                continue
            members = member_probabilities(skills, "")
            if not members:
                return None
            mean = np.vstack(list(members.values())).mean(axis=0)
            order = [CAREERS[i] for i in np.argsort(mean)[::-1]]
            total += 1
            top1 += order[0] == target
            topk += target in order[:k]
    if not total:
        return None
    return {"file": path.name, "rows": total, "top1_accuracy": round(top1 / total, 3), f"top{k}_recall": round(topk / total, 3)}


def run_benchmarks():
    return {"curated_transitions": evaluate_transition_file(TRANSITIONS_CSV),
            "external_benchmark": evaluate_transition_file(EXTERNAL_BENCHMARK_CSV)}


if __name__ == "__main__":
    import json
    print(json.dumps(run_benchmarks(), indent=2))
