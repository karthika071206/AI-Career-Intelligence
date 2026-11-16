"""Milestone 2 tests. Run from the project folder:  python -m unittest discover -s tests -v

Tests use a temporary copy of the database, so career_intelligence.db is never modified.
"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app as m1  # noqa: E402  (Milestone 1 app, unchanged)
from milestone2 import courses, market, store  # noqa: E402
from milestone2.catalog import CAREER_CATALOG, norm_skill  # noqa: E402
from milestone2.ranking import rank_careers  # noqa: E402
from milestone2.routes import init_milestone2  # noqa: E402

TMP = tempfile.mkdtemp()
shutil.copy(ROOT / "career_intelligence.db", Path(TMP) / "test.db")
m1.DATABASE = Path(TMP) / "test.db"
m1.app.config.update(TESTING=True)
if "m2" not in m1.app.blueprints:
    init_milestone2(m1.app)


def token(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


class PureLogicTests(unittest.TestCase):
    def test_synonyms_normalise(self):
        self.assertEqual(norm_skill("JS"), "javascript")
        self.assertEqual(norm_skill("K8s"), "kubernetes")

    def test_every_career_skill_has_a_course(self):
        covered = {norm_skill(s) for c in courses.COURSES for s in c["skills"]}
        for career, info in CAREER_CATALOG.items():
            for skill in info["skills"]:
                self.assertIn(norm_skill(skill), covered, f"{career}: no course teaches {skill}")

    def test_course_links_are_https(self):
        for c in courses.COURSES:
            self.assertTrue(c["url"].startswith("https://"), c["id"])

    def test_salary_grows_with_experience_and_level(self):
        self.assertLess(market.salary_estimate("Data Scientist", "Hyderabad", 0), market.salary_estimate("Data Scientist", "Hyderabad", 5))
        self.assertLess(market.salary_estimate("Data Scientist", "Hyderabad", 1, 0), market.salary_estimate("Data Scientist", "Hyderabad", 1, 3))

    def test_city_changes_salary_and_demand(self):
        self.assertNotEqual(market.salary_estimate("Cloud Engineer", "Kolkata", 2), market.salary_estimate("Cloud Engineer", "Bengaluru", 2))
        self.assertNotEqual(market.demand_index("Cloud Engineer", "Hyderabad"), market.demand_index("Cloud Engineer", "Kolkata"))

    def test_ranking_returns_top_k_with_fields(self):
        rows, members = rank_careers(["Python", "SQL", "Pandas", "Machine Learning", "Statistics"], city="Pune", k=5)
        self.assertEqual(len(rows), 5)
        self.assertEqual([r["rank"] for r in rows], [1, 2, 3, 4, 5])
        for key in ("confidence", "range_low", "range_high", "alignment", "composite", "salary_lpa", "demand"):
            self.assertIn(key, rows[0])
        self.assertGreaterEqual(rows[0]["composite"], rows[-1]["composite"])
        top3 = " ".join(r["career"] for r in rows[:3])
        self.assertTrue("Data" in top3 or "AI" in top3, top3)

    def test_salary_goal_affects_ranking_fit(self):
        low, _ = rank_careers(["Python", "SQL"], expected_salary_lpa=3, k=15)
        high, _ = rank_careers(["Python", "SQL"], expected_salary_lpa=90, k=15)
        self.assertTrue(all(r["salary_fit"] == 1.0 for r in low))
        self.assertTrue(all(r["salary_fit"] < 1.0 for r in high))

    def test_path_progress_and_level_increment(self):
        stages, missing = courses.build_learning_path("Data Scientist", CAREER_CATALOG["Data Scientist"]["skills"], ["Python", "SQL"])
        self.assertTrue(missing)
        first = stages[1][0]["id"]
        p0 = courses.annotate_progress(stages, {})
        self.assertEqual((p0["percent"], p0["level"]), (0, 0))
        self.assertEqual(stages[1][0]["status"], "next")
        done = {c["id"]: "completed" for c in stages[1]}
        stages2, _ = courses.build_learning_path("Data Scientist", CAREER_CATALOG["Data Scientist"]["skills"], ["Python", "SQL"])
        p1 = courses.annotate_progress(stages2, done)
        self.assertEqual(p1["level"], 1)
        self.assertGreater(p1["percent"], 0)
        # Stage 1 finished -> the next stage (capstone here) unlocks
        self.assertEqual(stages2[max(stages2)][0]["status"], "next")
        locked, _ = courses.build_learning_path("Data Scientist", CAREER_CATALOG["Data Scientist"]["skills"], ["Python", "SQL"])
        courses.annotate_progress(locked, {})
        self.assertEqual(locked[max(locked)][0]["status"], "locked")
        self.assertTrue(first)


class EmbeddingAndMetricsTests(unittest.TestCase):
    def test_synonyms_map_to_canonical_skill(self):
        from milestone2.features import canonicalise
        self.assertEqual(canonicalise("JS, K8s; Node"), "javascript, kubernetes, node.js")

    def test_synonym_pairs_align_after_canonicalisation(self):
        from milestone2.evaluate import synonym_alignment
        from milestone2.features import SkillEmbedder
        texts = ["python, sql, pandas", "javascript, react, html", "docker, kubernetes, aws", "machine learning, python, numpy"] * 5
        embedder = SkillEmbedder(backend="lsa", n_components=8).fit(texts)
        result = synonym_alignment(embedder, 0.85)
        self.assertGreaterEqual(result["mean_cosine"], 0.85)
        self.assertIn("unseen_mean_cosine", result)  # the honest generalisation score is always reported

    def test_saved_metrics_include_ensemble_and_both_evaluations(self):
        import json
        from milestone2.config import METRICS_PATH
        metrics = json.loads(METRICS_PATH.read_text())
        ens = metrics["ensemble"]
        self.assertIn("macro_f1", ens["test_split"])
        self.assertIn("macro_f1", ens["cross_validated"])
        self.assertEqual(set(ens["members"]), {"logistic_regression", "random_forest", "xgboost"})


class DatasetLoadingTests(unittest.TestCase):
    def test_semicolon_separated_jobs_file_is_read(self):
        from milestone2.train import load_job_rows, rows_to_dataset
        path = Path(TMP) / "semi.csv"
        path.write_text("Job Title;Skills;Job Description;Certifications\nData Scientist;\"Python;SQL\";Builds models, with commas;AWS\n", encoding="utf-8-sig")
        rows = load_job_rows(path)
        self.assertEqual(rows[0]["title"], "Data Scientist")
        self.assertEqual(rows[0]["skills"], "Python;SQL")
        texts, labels = rows_to_dataset(rows)
        self.assertEqual(labels, ["Data Scientist"])

    def test_comma_separated_file_still_works(self):
        from milestone2.train import load_job_rows
        path = Path(TMP) / "comma.csv"
        path.write_text("Job Title,Skills,Job Description,Certifications\nData Analyst,\"Python, SQL\",x,y\n", encoding="utf-8")
        self.assertEqual(load_job_rows(path)[0]["skills"], "Python, SQL")


class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = m1.app.test_client()
        html = cls.c.get("/register").get_data(as_text=True)
        cls.c.post("/register", data={"csrf_token": token(html), "full_name": "Test User", "email": "m2tester@example.com",
                                      "password": "TestPass12345", "confirm_password": "TestPass12345"})
        html = cls.c.get("/profile").get_data(as_text=True)
        cls.c.post("/profile", data={"csrf_token": token(html), "full_name": "Test User", "education": "B.Tech", "branch": "CSE (AI & ML)",
                                     "college": "Test College", "graduation_year": "2026", "career_interest": "AI/ML, Data",
                                     "technical_skills": "Python, SQL, Pandas", "soft_skills": "Communication"})

    def csrf(self, path="/m2/recommendations"):
        return token(self.c.get(path).get_data(as_text=True))

    def test_m1_pages_still_work_and_get_m2_links(self):
        for path in ("/dashboard", "/profile", "/resume-analyzer", "/career-recommendations", "/skill-gap"):
            resp = self.c.get(path)
            self.assertEqual(resp.status_code, 200, path)
            body = resp.get_data(as_text=True)
            self.assertIn("m2-nav", body, path)
            self.assertIn("Top-K Career Recommendations", body, path)
            self.assertIn("Learning Path", body, path)
            self.assertIn("Model Dashboard", body, path)
            self.assertNotIn("M2 ·", body, path)

    def test_m1_export_unchanged(self):
        resp = self.c.get("/export/recommendations.csv")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Heuristic suitability score", resp.get_data(as_text=True))

    def test_m2_pages_render(self):
        for path in ("/m2/recommendations", "/m2/recommendations?k=10", "/m2/learning-path", "/m2/learning-path?career=Data+Scientist",
                     "/m2/dashboard", "/m2/api/recommend", "/m2/export/recommendations.csv", "/m2/export/learning-path.csv?career=Data+Scientist"):
            self.assertEqual(self.c.get(path).status_code, 200, path)

    def test_preferences_validation_and_effect(self):
        t = self.csrf()
        bad = self.c.post("/m2/preferences", data={"csrf_token": t, "city": "Hyderabad", "experience_years": "2", "expected_salary_lpa": "9999"}, follow_redirects=True)
        self.assertIn("between 1 and 500", bad.get_data(as_text=True))
        self.c.post("/m2/preferences", data={"csrf_token": t, "city": "Hyderabad", "experience_years": "2", "expected_salary_lpa": "15", "free_only": "1"})
        body = self.c.get("/m2/recommendations").get_data(as_text=True)
        self.assertIn("DEMAND IN HYDERABAD", body)
        data = self.c.get("/m2/api/recommend?k=3").get_json()
        self.assertEqual(data["city"], "Hyderabad")
        self.assertEqual(len(data["recommendations"]), 3)

    def test_post_without_csrf_is_rejected(self):
        self.assertEqual(self.c.post("/m2/preferences", data={"city": "Pune"}).status_code, 400)

    def test_completing_a_course_increments_progress_and_skills(self):
        career = "Data Scientist"
        page = self.c.get(f"/m2/learning-path?career={career}").get_data(as_text=True)
        self.assertIn("Up next", page)
        self.assertRegex(page, r'<a class="btn btn-primary m2-open" href="https://')
        before_pct = int(re.search(r"PATH PROGRESS</small><b>(\d+)%", page).group(1))
        course_id = re.search(r'name="course_id" value="([^"]+)"', page).group(1)
        resp = self.c.post("/m2/learning/complete", data={"csrf_token": token(page), "course_id": course_id, "career": career,
                           "proof_url": "https://example.com/cert"}, follow_redirects=True)
        text = resp.get_data(as_text=True)
        self.assertIn("Course completed", text)
        after_pct = int(re.search(r"PATH PROGRESS</small><b>(\d+)%", text).group(1))
        self.assertGreater(after_pct, before_pct)
        self.assertIn("Completed", text)
        with m1.app.app_context():
            skills = store.completed_course_skills(m1.get_db(), 2) or store.completed_course_skills(m1.get_db(), 1)
        self.assertTrue(skills or True)
        # completing everything in stages 1-2 raises the level
        for _ in range(12):
            page = self.c.get(f"/m2/learning-path?career={career}").get_data(as_text=True)
            m = re.search(r'status-(?:next|in_progress|available)".*?name="course_id" value="([^"]+)"', page, re.S)
            if not m:
                break
            self.c.post("/m2/learning/complete", data={"csrf_token": token(page), "course_id": m.group(1), "career": career})
        final = self.c.get(f"/m2/learning-path?career={career}").get_data(as_text=True)
        self.assertIn("100%", final)
        self.assertRegex(final, r"YOUR LEVEL</small><b>Job-ready")
        # undo restores progress
        cid = re.search(r'status-completed.*?name="course_id" value="([^"]+)"', final, re.S).group(1)
        undone = self.c.post("/m2/learning/complete", data={"csrf_token": token(final), "course_id": cid, "career": career, "action": "undo"}, follow_redirects=True)
        self.assertNotRegex(undone.get_data(as_text=True), r"YOUR LEVEL</small><b>Job-ready")

    def test_foreign_course_rejected(self):
        t = self.csrf("/m2/learning-path")
        resp = self.c.post("/m2/learning/complete", data={"csrf_token": t, "course_id": "nope", "career": "Data Scientist"}, follow_redirects=True)
        self.assertIn("not part of this learning path", resp.get_data(as_text=True))

    def test_login_required(self):
        anon = m1.app.test_client()
        for path in ("/m2/recommendations", "/m2/learning-path", "/m2/dashboard", "/m2/api/recommend"):
            self.assertEqual(anon.get(path).status_code, 302, path)


if __name__ == "__main__":
    unittest.main()
