"""Notifications tests: matching, alert filing, providers (mocked network) and the Flask pages."""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-secret")

import app as m1  # noqa: E402
from milestone2.routes import init_milestone2  # noqa: E402
from milestone3.routes import init_milestone3  # noqa: E402
from notifications import matching, providers, service, store  # noqa: E402
from notifications.routes import init_notifications  # noqa: E402

if "m2" not in m1.app.blueprints:
    init_milestone2(m1.app)
if "m3" not in m1.app.blueprints:
    init_milestone3(m1.app)
if "notif" not in m1.app.blueprints:
    init_notifications(m1.app)
m1.app.config["TESTING"] = True

CAREERS = ["Data Analyst", "Backend Developer", "DevOps Engineer"]


def job(title, ext, **kw):
    base = {"source": "Test", "external_id": ext, "title": title, "company": "Acme", "location": "Hyderabad", "remote": False,
            "url": f"https://jobs.example.com/{ext}", "posted_at": "2999-01-01 00:00:00", "tags": ""}
    base.update(kw)
    return base


class MatchingTests(unittest.TestCase):
    def test_title_matching_follows_recommendation_order(self):
        self.assertEqual(matching.match_career("Senior Data Analyst (BI)", CAREERS), "Data Analyst")
        self.assertEqual(matching.match_career("Back-end Developer - Python", CAREERS), "Backend Developer")
        self.assertEqual(matching.match_career("Site Reliability Engineer", CAREERS), "DevOps Engineer")
        self.assertIsNone(matching.match_career("Marketing Manager", CAREERS))
        self.assertIsNone(matching.match_career("Data Scientist", CAREERS))          # not one of this user's careers

    def test_board_links_are_http_pages(self):
        links = matching.board_links("AI / ML Engineer", "Hyderabad")
        self.assertEqual(len(links), 3)
        self.assertTrue(all(u.startswith("https://") for _, u in links))
        self.assertIn("hyderabad", links[1][1])


class ProviderTests(unittest.TestCase):
    def setUp(self):
        providers.clear_cache()

    def test_arbeitnow_and_remoteok_parsing(self):
        feeds = {"arbeitnow": {"data": [{"slug": "a1", "title": "Data Engineer", "company_name": "X", "location": "Berlin", "remote": True,
                                         "url": "https://www.arbeitnow.com/jobs/a1", "created_at": 1893456000, "tags": []},
                                        {"slug": "bad", "title": "No url", "url": "javascript:alert(1)"}]},
                 "remoteok": [{"legal": "x"}, {"id": 7, "position": "DevOps Engineer", "company": "Y", "url": "https://remoteok.com/7", "epoch": 1893456000, "tags": ["aws"]}]}

        def fake(url, headers=None):
            return feeds["arbeitnow"] if "arbeitnow" in url else feeds["remoteok"]
        with mock.patch.object(providers, "_get_json", side_effect=fake):
            jobs, problems = providers.collect(["Data Engineer"], "Remote (India)", ["arbeitnow", "remoteok"])
        self.assertEqual(problems, [])
        self.assertEqual(sorted(j["title"] for j in jobs), ["Data Engineer", "DevOps Engineer"])      # unsafe URL dropped

    def test_network_failure_is_reported_not_raised(self):
        import urllib.error
        with mock.patch.object(providers, "_get_json", side_effect=urllib.error.URLError("offline")):
            jobs, problems = providers.collect(["Data Analyst"], "x", ["remoteok"])
        self.assertEqual(jobs, [])
        self.assertIn("offline", problems[0])

    def test_adzuna_needs_keys_then_parses(self):
        self.assertEqual(providers.collect(["Data Analyst"], "Hyderabad", ["adzuna"]), ([], []))
        payload = {"results": [{"id": 5, "title": "Analyst", "company": {"display_name": "Z"}, "location": {"display_name": "Hyderabad"},
                                "redirect_url": "https://www.adzuna.in/land/5", "created": "2026-11-06T08:00:00Z"}]}
        with mock.patch.object(providers.config, "ADZUNA_APP_ID", "id"), mock.patch.object(providers.config, "ADZUNA_APP_KEY", "key"), \
                mock.patch.object(providers, "_get_json", return_value=payload):
            jobs, _ = providers.collect(["Data Analyst"], "Hyderabad", ["adzuna"])
        self.assertEqual(jobs[0]["searched_for"], "Data Analyst")
        self.assertEqual(jobs[0]["company"], "Z")


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.old_db = m1.DATABASE
        m1.DATABASE = Path(cls.tmp) / "test.db"
        with m1.app.app_context():
            m1.init_db()
            from milestone2 import store as s2
            from milestone3 import store as s3
            s2.ensure_tables(m1.get_db())
            s3.ensure_tables(m1.get_db())
            store.ensure_tables(m1.get_db())
        cls.client = m1.app.test_client()
        page = cls.client.get("/register").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        cls.client.post("/register", data={"csrf_token": token, "full_name": "Test User", "email": "n@example.com", "password": "Passw0rd!x", "confirm_password": "Passw0rd!x"})
        with cls.client.session_transaction() as s:
            cls.token, cls.uid = s["csrf_token"], s["user_id"]
        with m1.app.app_context():
            m1.get_db().execute("INSERT INTO m2_recommendation_log (user_id, city, top_career, payload_json) VALUES (?,?,?,?)",
                                (cls.uid, "Hyderabad", "Data Analyst", json.dumps([{"career": c} for c in CAREERS])))
            m1.get_db().commit()

    @classmethod
    def tearDownClass(cls):
        m1.DATABASE = cls.old_db
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def post(self, url, **data):
        return self.client.post(url, data={"csrf_token": self.token, **data}, follow_redirects=False)

    def test_1_filing_dedup_and_caps(self):
        db = service.connect()
        jobs = [job("Data Analyst", "1"), job("Data Analyst II", "2"), job("Data Analyst III", "3"), job("Data Analyst IV", "4"),
                job("Chef", "5"), job("Backend Developer", "6", location="Berlin"), job("DevOps Engineer", "7", location="Berlin", remote=True),
                job("Backend Developer", "8", posted_at="2000-01-01 00:00:00")]
        n = service.file_alerts(db, self.uid, jobs, CAREERS, "Hyderabad")
        self.assertEqual(n, 4)                                       # 3 Data Analyst (cap) + 1 remote DevOps; Chef/Berlin/old skipped
        self.assertEqual(service.file_alerts(db, self.uid, jobs, CAREERS, "Hyderabad"), 1)      # the one held back by the per-check cap
        self.assertEqual(service.file_alerts(db, self.uid, jobs, CAREERS, "Hyderabad"), 0)      # never announced twice
        self.assertEqual(store.unread_count(db, self.uid), 5)
        db.close()

    def test_2_pages_badge_and_redirect(self):
        r = self.client.get("/notifications/")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Apply now", html)
        self.assertEqual(html.count("notif-nav"), 1)                  # sidebar link present exactly once
        for url in ("/dashboard", "/m2/dashboard", "/m3/interview"):
            page = self.client.get(url).get_data(as_text=True)
            self.assertIn("notif-nav", page, url)
            self.assertIn("Interview Practice", page, url)            # earlier milestones' links still there
        with m1.app.app_context():
            item = store.list_items(m1.get_db(), self.uid)[0]
        go = self.client.get(f"/notifications/go/{item['id']}")
        self.assertEqual(go.status_code, 302)
        self.assertEqual(go.headers["Location"], item["url"])
        with m1.app.app_context():
            self.assertEqual(store.unread_count(m1.get_db(), self.uid), 4)
        self.assertEqual(self.client.get("/notifications/api/unread").get_json()["unread"], 4)

    def test_3_actions(self):
        self.assertEqual(self.post("/notifications/demo").status_code, 302)
        with m1.app.app_context():
            items = store.list_items(m1.get_db(), self.uid)
        self.assertTrue(any(i["source"] == "Demo" for i in items))
        self.assertEqual(self.post(f"/notifications/{items[0]['id']}/dismiss").status_code, 302)
        self.assertEqual(self.post("/notifications/read-all").status_code, 302)
        self.assertEqual(self.client.get("/notifications/api/unread").get_json()["unread"], 0)
        self.assertEqual(self.post("/notifications/settings", enabled="1", any_location="1").status_code, 302)
        self.assertEqual(self.client.post("/notifications/read-all", data={}).status_code, 400)        # CSRF enforced

    def test_4_check_now_uses_providers(self):
        feed = [job("Backend Developer", "live-1", remote=True)]
        with mock.patch.object(providers, "collect", return_value=(feed, [])):
            self.post("/notifications/check")
        with m1.app.app_context():
            self.assertTrue(any(i["title"] == "Backend Developer" for i in store.list_items(m1.get_db(), self.uid)))

    def test_5_privacy_and_login(self):
        other = m1.app.test_client()
        self.assertEqual(other.get("/notifications/").status_code, 302)
        self.assertEqual(other.get("/notifications/go/1").status_code, 302)
        page = other.get("/register").get_data(as_text=True)
        tok = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        other.post("/register", data={"csrf_token": tok, "full_name": "Other", "email": "o@example.com", "password": "Passw0rd!x", "confirm_password": "Passw0rd!x"})
        with m1.app.app_context():
            any_id = m1.get_db().execute("SELECT id FROM notif_items LIMIT 1").fetchone()["id"]
        self.assertEqual(other.get(f"/notifications/go/{any_id}").status_code, 404)        # another user's alert


if __name__ == "__main__":
    unittest.main()
