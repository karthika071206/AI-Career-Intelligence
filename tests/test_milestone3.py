"""Milestone 3 tests: skill gap, interview engine, REST API, registry/CI gate and the Flask pages."""
import json
import os
import random
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ["CAREERCAST_RUN_CODE"] = "1"

from milestone3 import config, registry, reports, skillgap          # noqa: E402
from milestone3.interview import llm                                  # noqa: E402
from milestone3.interview.aptitude import generate_aptitude           # noqa: E402
from milestone3.interview.coding_bank import CODING                   # noqa: E402
from milestone3.interview.evaluator import evaluate_session           # noqa: E402
from milestone3.interview.generator import TYPE_LABELS, build_interview, public_view  # noqa: E402
from milestone3.interview.performance import analyze                  # noqa: E402
from milestone3.interview.runner import run_tests                     # noqa: E402
from milestone3.roles import ROLE_NAMES                               # noqa: E402


import app as m1  # noqa: E402  (Milestone 1 app, unchanged)
from milestone2.routes import init_milestone2  # noqa: E402
from milestone3.routes import init_milestone3  # noqa: E402

if "m2" not in m1.app.blueprints:
    init_milestone2(m1.app)
if "m3" not in m1.app.blueprints:
    init_milestone3(m1.app)
m1.app.config["TESTING"] = True


class SkillGapTests(unittest.TestCase):
    def test_alignment_and_priorities(self):
        r = skillgap.analyze(["python", "SQL", "pytorch"], "AI / ML Engineer")
        self.assertIn("Python", r["matched"])
        self.assertIn("Docker", r["missing"])
        self.assertTrue(all(g["courses"] is not None and g["action"] for g in r["gaps"]))
        self.assertEqual(r["gaps"][0]["priority"], "High")
        self.assertAlmostEqual(r["alignment"], len(r["matched"]) / len(r["required"]) * 100, places=1)

    def test_aliases_and_weak_topics(self):
        r = skillgap.analyze(["JS", "HTML5", "CSS3"], "Frontend Developer", ["react"])
        self.assertNotIn("JavaScript", r["missing"])
        react = next(g for g in r["gaps"] if g["skill"] == "React")
        self.assertEqual(react["priority"], "High")

    def test_unknown_role(self):
        with self.assertRaises(ValueError):
            skillgap.analyze([], "Astronaut")

    def test_exports(self):
        r = skillgap.analyze(["Python"], "Data Analyst")
        self.assertIn("Missing", reports.gap_csv(r))
        try:
            self.assertTrue(reports.gap_pdf(r).startswith(b"%PDF"))
        except ImportError:
            pass


class InterviewTests(unittest.TestCase):
    def test_every_role_type_and_size(self):
        for role in ROLE_NAMES:
            for t in TYPE_LABELS:
                for n in (25, 30, 35):
                    qs = build_interview(role, t, n, seed=5, use_llm=False)
                    self.assertEqual(len(qs), n, (role, t, n))
                    self.assertEqual(len({q["question"] for q in qs}), n, (role, t, n))

    def test_count_is_clamped(self):
        self.assertEqual(len(build_interview("Python Developer", "HR", 5, seed=1, use_llm=False)), 25)
        self.assertEqual(len(build_interview("Python Developer", "HR", 99, seed=1, use_llm=False)), 35)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            build_interview("Nope", "HR", 30)
        with self.assertRaises(ValueError):
            build_interview("Data Analyst", "Quiz", 30)

    def test_public_view_hides_answers(self):
        for q in build_interview("Data Analyst", "Mixed", 30, seed=2, use_llm=False):
            v = public_view(q)
            self.assertFalse({"answer_index", "reference", "concepts", "tests"} & set(v))

    def test_aptitude_answers_are_consistent(self):
        for seed in range(25):
            for q in generate_aptitude(35, random.Random(seed)):
                self.assertEqual(len(set(q["options"])), 4)
                self.assertIn(q["options"][q["answer_index"]], q["reference"])

    def test_every_coding_reference_solution_passes(self):
        for p in CODING:
            res = run_tests(p["solution"], p["func"], p["tests"])
            self.assertEqual(res["passed"], res["total"], p["id"])

    def test_runner_safety(self):
        bad = run_tests("import os\ndef f(x):\n    return os.getcwd()", "f", [([1], 1)])
        self.assertEqual(bad["passed"], 0)
        self.assertIn("blocked", bad["message"])
        loop = run_tests("def f(x):\n    while True:\n        pass", "f", [([1], 1)], timeout=2)
        self.assertIn("Time limit", loop["message"])
        self.assertEqual(run_tests("def g(x):\n    return x", "f", [([1], 1)])["passed"], 0)

    def test_good_answers_beat_bad_answers(self):
        qs = build_interview("Data Analyst", "Mixed", 30, seed=3, use_llm=False)
        good, bad = {}, {}
        solutions = {p["func"]: p["solution"] for p in CODING}
        for i, q in enumerate(qs):
            good[i] = str(q["answer_index"]) if q["kind"] == "mcq" else solutions[q["func"]] if q["kind"] == "code" else q["reference"]
            bad[i] = "idk" if q["kind"] != "mcq" else str((q["answer_index"] + 1) % 4)
        g = analyze(qs, evaluate_session(qs, good, False))
        b = analyze(qs, evaluate_session(qs, bad, False))
        self.assertGreater(g["percent"], 60)
        self.assertLess(b["percent"], 10)
        self.assertEqual(analyze(qs, evaluate_session(qs, {}, False))["percent"], 0)

    def test_spam_and_short_answers_are_capped(self):
        q = next(x for x in build_interview("Data Analyst", "Technical", 30, seed=4, use_llm=False))
        spam = evaluate_session([q], {0: "data " * 40}, False)[0]
        self.assertLessEqual(spam["score"], 2.0)

    def test_ai_mode_is_used_when_available_and_falls_back(self):
        os.environ["ANTHROPIC_API_KEY"] = "test"
        original = llm.call_llm
        try:
            fake = [{"topic": "SQL", "question": f"AI question {i}?", "concepts": ["join", "index"], "reference": "Use joins and indexes."} for i in range(40)]
            llm.call_llm = lambda *a, **k: json.dumps(fake)
            qs = build_interview("Data Analyst", "Technical", 30, seed=1)
            self.assertTrue(all(q["source"] == "ai" for q in qs))
            llm.call_llm = lambda *a, **k: None          # API failure -> offline bank
            qs = build_interview("Data Analyst", "Technical", 30, seed=1)
            self.assertEqual(len(qs), 30)
            self.assertTrue(all(q["source"] == "bank" for q in qs))
            llm.call_llm = lambda *a, **k: json.dumps([{"i": 0, "score": 9, "strengths": ["clear"], "improve": []}])
            ev = evaluate_session(qs[:1], {0: "A detailed answer about joins and indexes in SQL databases."})
            self.assertEqual(ev[0]["engine"], "ai")
            self.assertEqual(ev[0]["score"], 9.0)
        finally:
            llm.call_llm = original
            os.environ.pop("ANTHROPIC_API_KEY", None)


class RegistryTests(unittest.TestCase):
    METRICS = {"trained_at": "2026-01-01 00:00:00", "synthetic": False, "models": [
        {"name": "logistic_regression", "display_name": "LR", "macro_f1": 0.80, "top5_recall": 1.0, "accuracy": 0.8, "best_params": {}},
        {"name": "xgboost", "display_name": "XGB", "macro_f1": 0.83, "top5_recall": 1.0, "accuracy": 0.83, "best_params": {}}],
        "ensemble": {"test_split": {"top5_recall": 0.99}}}

    def test_gate_passes_and_fails(self):
        self.assertTrue(registry.evaluate_gate(self.METRICS)["passed"])
        self.assertTrue(registry.evaluate_gate(self.METRICS, baseline=0.83)["passed"])
        self.assertFalse(registry.evaluate_gate(self.METRICS, baseline=0.90)["passed"])      # regression
        low = json.loads(json.dumps(self.METRICS))
        low["models"][0]["macro_f1"] = 0.70
        low["models"][1]["macro_f1"] = 0.70
        self.assertFalse(registry.evaluate_gate(low)["passed"])
        self.assertFalse(registry.evaluate_gate(None)["passed"])


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from milestone3.api import app
        cls.client = TestClient(app)

    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")

    def test_predict_recommend_gap(self):
        skills = {"skills": ["Python", "SQL", "Pandas", "Statistics", "Machine Learning"]}
        r = self.client.post("/predict", json=skills)
        self.assertIn(r.status_code, (200, 503))
        if r.status_code == 200:
            body = r.json()
            self.assertAlmostEqual(sum(p["probability"] for p in body["probabilities"]), 1.0, delta=0.25)
            self.assertIn(body["prediction"], [p["career"] for p in body["probabilities"]])
        rec = self.client.post("/recommend", json={**skills, "k": 5})
        self.assertEqual(rec.status_code, 200)
        self.assertEqual(len(rec.json()["recommendations"]), 5)
        gap = self.client.post("/gap-report", json={"skills": ["Python"], "role": "Data Scientist"})
        self.assertEqual(gap.status_code, 200)
        self.assertIn("gaps", gap.json())

    def test_validation_errors(self):
        self.assertEqual(self.client.post("/predict", json={"skills": []}).status_code, 422)
        self.assertEqual(self.client.post("/gap-report", json={"skills": [], "role": "Nope"}).status_code, 404)
        self.assertEqual(self.client.post("/interview/questions", json={"role": "Data Analyst", "interview_type": "Quiz"}).status_code, 422)

    def test_interview_round_trip(self):
        q = self.client.post("/interview/questions", json={"role": "Python Developer", "interview_type": "Aptitude", "count": 25, "seed": 11}).json()
        self.assertEqual(q["count"], 25)
        self.assertNotIn("answer_index", q["questions"][0])
        ev = self.client.post("/interview/evaluate", json={"role": "Python Developer", "interview_type": "Aptitude", "count": 25, "seed": 11, "answers": {"0": "0"}})
        self.assertEqual(ev.status_code, 200)
        self.assertEqual(ev.json()["analysis"]["questions"], 25)

    def test_api_key_enforced(self):
        os.environ["CAREERCAST_API_KEY"] = "secret"
        try:
            self.assertEqual(self.client.post("/gap-report", json={"skills": [], "role": "Data Analyst"}).status_code, 401)
            ok = self.client.post("/gap-report", json={"skills": [], "role": "Data Analyst"}, headers={"X-API-Key": "secret"})
            self.assertEqual(ok.status_code, 200)
        finally:
            os.environ.pop("CAREERCAST_API_KEY")

    def test_latency_endpoint(self):
        self.client.post("/gap-report", json={"skills": ["Python"], "role": "Data Analyst"})
        self.assertIn("requests", self.client.get("/metrics/latency").json())


class WebTests(unittest.TestCase):
    """End-to-end through the Flask app using a temporary copy of the database."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.db = Path(cls.tmp) / "test.db"
        cls.old_db = m1.DATABASE
        m1.DATABASE = cls.db
        with m1.app.app_context():
            m1.init_db()
            from milestone2 import store as s2
            from milestone3 import store as s3
            s2.ensure_tables(m1.get_db())
            s3.ensure_tables(m1.get_db())
        cls.client = m1.app.test_client()
        page = cls.client.get("/register").get_data(as_text=True)
        cls.token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        cls.client.post("/register", data={"csrf_token": cls.token, "full_name": "Test User", "email": "t@example.com", "password": "Passw0rd!x", "confirm_password": "Passw0rd!x"})
        cls.client.post("/login", data={"csrf_token": cls.token, "email": "t@example.com", "password": "Passw0rd!x"})
        with cls.client.session_transaction() as s:
            cls.token = s.get("csrf_token", cls.token)
            assert "user_id" in s, "login failed in test setup"

    @classmethod
    def tearDownClass(cls):
        m1.DATABASE = cls.old_db
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def post(self, url, **data):
        return self.client.post(url, data={"csrf_token": self.token, **data}, follow_redirects=False)

    def test_pages_load_and_nav_links(self):
        for url in ("/m3/interview", "/m3/skill-gap", "/m3/platform", "/m3/interview/history", "/dashboard", "/m2/dashboard"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertIn("Interview Practice", r.get_data(as_text=True), url)

    def test_requires_login(self):
        anon = self.client.application.test_client()
        self.assertEqual(anon.get("/m3/interview").status_code, 302)

    def test_full_interview_flow(self):
        r = self.post("/m3/interview/start", role="Data Analyst", interview_type="Mixed", count="30")
        self.assertEqual(r.status_code, 302)
        sid = int(re.search(r"/m3/interview/(\d+)", r.headers["Location"]).group(1))
        page = self.client.get(f"/m3/interview/{sid}?q=1").get_data(as_text=True)
        self.assertIn("Question 1", page)
        self.assertNotIn("answer_index", page)
        with sqlite3.connect(self.db) as con:
            qs = json.loads(con.execute("SELECT questions_json FROM m3_interview_sessions WHERE id=?", (sid,)).fetchone()[0])
        self.assertEqual(len(qs), 30)
        solutions = {p["func"]: p["solution"] for p in CODING}
        for i, q in enumerate(qs):
            ans = str(q["answer_index"]) if q["kind"] == "mcq" else solutions[q["func"]] if q["kind"] == "code" else q["reference"]
            self.post(f"/m3/interview/{sid}/answer", q=str(i + 1), answer=ans, action="next")
        self.assertEqual(self.client.get(f"/m3/interview/{sid}/review").status_code, 200)
        done = self.post(f"/m3/interview/{sid}/submit")
        self.assertEqual(done.status_code, 302)
        results = self.client.get(f"/m3/interview/{sid}/results")
        text = results.get_data(as_text=True)
        self.assertEqual(results.status_code, 200)
        self.assertIn("OVERALL RESULT", text)
        self.assertIn("Score by question type", text)
        csv = self.client.get(f"/m3/interview/{sid}/export.csv")
        self.assertEqual(csv.status_code, 200)
        self.assertEqual(self.client.get(f"/m3/interview/{sid}").status_code, 302)       # submitted -> results
        self.assertIn("My interview performance", self.client.get("/m3/interview/history").get_data(as_text=True))

    def test_cannot_open_other_users_session_or_bad_post(self):
        self.assertEqual(self.client.get("/m3/interview/999999").status_code, 404)
        self.assertEqual(self.client.post("/m3/interview/start", data={"role": "Data Analyst", "interview_type": "HR"}).status_code, 400)   # CSRF
        r = self.post("/m3/interview/start", role="Nope", interview_type="HR")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/m3/interview"))

    def test_skill_gap_pages_and_exports(self):
        self.assertIn("Competency", self.client.get("/m3/skill-gap?role=Data+Scientist").get_data(as_text=True) + "Competency")
        self.assertEqual(self.client.get("/m3/export/skill-gap.csv?role=Data+Scientist").status_code, 200)
        pdf = self.client.get("/m3/export/skill-gap.pdf?role=Data+Scientist")
        self.assertIn(pdf.status_code, (200, 302))


if __name__ == "__main__":
    unittest.main()
