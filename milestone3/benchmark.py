"""Measure REST API latency under concurrent load.

    python -m milestone3.benchmark [--url http://127.0.0.1:8000] [--requests 200] [--concurrency 10]

Start the API first. Writes models/m3_api_benchmark.json (shown on the API & Model Registry page).
Target from the project PDF: p95 <= 300 ms.
"""
import argparse
import json
import statistics
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from . import config

SAMPLES = [{"skills": ["Python", "SQL", "Pandas", "Statistics"]}, {"skills": ["Python", "Machine Learning", "PyTorch", "NumPy"]},
           {"skills": ["HTML", "CSS", "JavaScript", "React"]}, {"skills": ["Linux", "Networking", "Security", "SIEM"]},
           {"skills": ["Java", "Kotlin", "Android"]}, {"skills": ["Docker", "Kubernetes", "AWS", "CI/CD"]}]
PATHS = ["/predict", "/recommend", "/gap-report"]


def _post(base, path, payload):
    body = dict(payload)
    if path == "/gap-report":
        body["role"] = "Data Scientist"
    start = time.perf_counter()
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()
        ok = resp.status == 200
    return (time.perf_counter() - start) * 1000, ok


def run(base="http://127.0.0.1:8000", requests=200, concurrency=10):
    for path in PATHS:                      # warm-up so model loading is not counted
        _post(base, path, SAMPLES[0])
    jobs = [(PATHS[i % 3], SAMPLES[i % len(SAMPLES)]) for i in range(requests)]
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(lambda j: _post(base, *j), jobs))
    wall = time.perf_counter() - t0
    times = sorted(r[0] for r in results)
    p95 = times[min(len(times) - 1, int(0.95 * len(times)))]
    report = {"requests": len(times), "concurrency": concurrency, "errors": sum(1 for r in results if not r[1]), "p50_ms": round(statistics.median(times), 1),
              "p95_ms": round(p95, 1), "max_ms": round(times[-1], 1), "throughput_rps": round(len(times) / wall, 1), "target_ms": config.API_P95_TARGET_MS,
              "meets_target": p95 <= config.API_P95_TARGET_MS, "measured_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    config.MODELS_DIR.mkdir(exist_ok=True)
    config.API_BENCHMARK_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--requests", type=int, default=200)
    ap.add_argument("--concurrency", type=int, default=10)
    a = ap.parse_args()
    print(json.dumps(run(a.url, a.requests, a.concurrency), indent=2))
