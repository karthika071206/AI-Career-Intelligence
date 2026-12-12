"""Milestone 4 tests: Account Settings, Security Settings (password, sessions) and Help & Support, on a throw-away database."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-secret")

import app as m1  # noqa: E402
from milestone2.routes import init_milestone2  # noqa: E402
from milestone2 import store as m2_store  # noqa: E402
from milestone3.routes import init_milestone3  # noqa: E402
from notifications import store as notif_store  # noqa: E402
from notifications.routes import init_notifications  # noqa: E402
from milestone4 import routes as m4_routes, store  # noqa: E402
from milestone4.routes import init_milestone4  # noqa: E402

for name, init in (("m2", init_milestone2), ("m3", init_milestone3), ("notif", init_notifications), ("m4", init_milestone4)):
    if name not in m1.app.blueprints:
        init(m1.app)
m1.app.config["TESTING"] = True

PW = "Passw0rdTest1"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.old_db, self.old_dir = m1.DATABASE, m4_routes.AVATAR_DIR
        m1.DATABASE = self.tmp / "test.db"
        m4_routes.AVATAR_DIR = self.tmp / "avatars"
        m4_routes._FAILS.clear()
        with m1.app.app_context():
            m1.init_db()
            db = m1.get_db()
            m2_store.ensure_tables(db)
            notif_store.ensure_tables(db)
            store.ensure_tables(db)

    def tearDown(self):
        m1.DATABASE, m4_routes.AVATAR_DIR = self.old_db, self.old_dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def token(self, c):
        c.get("/login")
        with c.session_transaction() as s:
            return s["csrf_token"]

    def post(self, c, url, data=None, **kw):
        data = dict(data or {})
        data["csrf_token"] = self.token(c)
        return c.post(url, data=data, **kw)

    def signup(self, email="a@example.com"):
        c = m1.app.test_client()
        r = self.post(c, "/register", {"full_name": "Asha Rao", "email": email, "password": PW, "confirm_password": PW})
        self.assertEqual(r.status_code, 302)
        return c

    def login(self, email="a@example.com", password=PW):
        c = m1.app.test_client()
        self.post(c, "/login", {"email": email, "password": password})
        return c

    def user(self, email="a@example.com"):
        with m1.app.app_context():
            return m1.get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()


class PagesTests(Base):
    def test_login_required(self):
        c = m1.app.test_client()
        self.assertEqual(c.get("/dashboard/settings").status_code, 302)
        self.assertEqual(c.get("/dashboard/support").status_code, 302)

    def test_pages_and_sidebar_links(self):
        c = self.signup()
        for url in ("/dashboard/settings", "/dashboard/settings?tab=security", "/dashboard/support"):
            r = c.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertIn(b"Help &amp; Support", r.data)
        self.assertIn(b"m4-nav", c.get("/dashboard").data)        # link injected into earlier-milestone pages
        self.assertIn(b"Login session management", c.get("/dashboard/settings?tab=security").data)
        self.assertNotIn(b"Privacy", c.get("/dashboard/settings").data.split(b"m4-tabs")[1].split(b"</nav>")[0])


class AccountTests(Base):
    def form(self, **over):
        d = {"full_name": "Asha K Rao", "preferred_role": "AI/ML Engineer", "preferred_location": "Pune", "education": "BCA", "mobile": "+91 98765 43210"}
        d.update(over)
        return d

    def test_save_profile(self):
        c = self.signup()
        self.post(c, "/dashboard/settings/profile", self.form())
        with m1.app.app_context():
            db = m1.get_db()
            acct = store.get_account(db, self.user()["id"])
            self.assertEqual((acct["full_name"], acct["role"], acct["education"], acct["mobile"]), ("Asha K Rao", "AI/ML Engineer", "BCA", "+91 98765 43210"))
            self.assertEqual(m2_store.get_preferences(db, acct["id"])["city"], "Pune")
            self.assertEqual(db.execute("SELECT career_interest FROM profiles WHERE user_id=?", (acct["id"],)).fetchone()[0], "AI/ML Engineer")

    def test_validation(self):
        c = self.signup()
        for bad in (self.form(mobile="abc"), self.form(full_name=" "), self.form(preferred_role="Wizard"), self.form(preferred_location="Atlantis"), self.form(education="")):
            self.post(c, "/dashboard/settings/profile", bad)
        self.assertEqual(self.user()["full_name"], "Asha Rao")

    def test_email_change(self):
        c = self.signup()
        self.signup("b@example.com")
        self.post(c, "/dashboard/settings/email", {"email": "new@example.com", "current_password": "wrong"})
        self.assertEqual(self.user()["email"], "a@example.com")
        self.post(c, "/dashboard/settings/email", {"email": "b@example.com", "current_password": PW})
        self.assertEqual(self.user()["email"], "a@example.com")           # already taken
        self.post(c, "/dashboard/settings/email", {"email": "new@example.com", "current_password": PW})
        self.assertIsNotNone(self.user("new@example.com"))
        self.assertIsNone(self.user("a@example.com"))

    def test_avatar(self):
        c = self.signup()
        self.post(c, "/dashboard/settings/avatar", {"avatar": (__import__("io").BytesIO(b"not an image"), "x.png")}, content_type="multipart/form-data")
        self.assertEqual(c.get("/dashboard/avatar").status_code, 404)
        self.post(c, "/dashboard/settings/avatar", {"avatar": (__import__("io").BytesIO(PNG), "me.png")}, content_type="multipart/form-data")
        r = c.get("/dashboard/avatar")
        self.assertEqual((r.status_code, r.data[:4]), (200, PNG[:4]))
        r.close()
        self.assertEqual(m1.app.test_client().get("/dashboard/avatar").status_code, 302)   # not public
        self.post(c, "/dashboard/settings/avatar/remove")
        self.assertEqual(c.get("/dashboard/avatar").status_code, 404)


class SecurityTests(Base):
    def change(self, c, cur=PW, new="NewPassw0rd99", conf=None):
        return self.post(c, "/dashboard/settings/password", {"current_password": cur, "new_password": new, "confirm_password": new if conf is None else conf})

    def test_password_rules(self):
        c = self.signup()
        for kw in ({"new": "short1"}, {"new": "onlyletterspassword"}, {"conf": "Different123456"}, {"cur": "wrongpass123"}, {"new": PW}):
            self.change(c, **kw)
        self.assertEqual(self.login().get("/dashboard").status_code, 200)    # old password still works

    def test_password_change(self):
        c = self.signup()
        self.change(c)
        self.assertEqual(self.login(password="NewPassw0rd99").get("/dashboard").status_code, 200)
        self.assertEqual(self.login(password=PW).get("/dashboard").status_code, 302)

    def test_lockout(self):
        c = self.signup()
        for _ in range(5):
            self.change(c, cur="wrongpass123")
        self.change(c)                                                      # right password, but locked
        self.assertEqual(self.login().get("/dashboard").status_code, 200)

    def test_sessions(self):
        a, b = self.signup(), self.login()
        a.get("/dashboard"); b.get("/dashboard")
        with m1.app.app_context():
            self.assertEqual(len(store.list_sessions(m1.get_db(), self.user()["id"])), 2)
        self.post(a, "/dashboard/settings/sessions/revoke-others")
        self.assertEqual(b.get("/dashboard").status_code, 302)               # b was signed out
        self.assertEqual(a.get("/dashboard").status_code, 200)

    def test_password_change_signs_out_other_devices(self):
        a, b = self.signup(), self.login()
        a.get("/dashboard"); b.get("/dashboard")
        self.change(a)
        self.assertEqual(b.get("/dashboard").status_code, 302)
        self.assertEqual(a.get("/dashboard").status_code, 200)

    def test_logout_all(self):
        a, b = self.signup(), self.login()
        a.get("/dashboard"); b.get("/dashboard")
        self.post(a, "/dashboard/settings/logout-all")
        self.assertEqual(a.get("/dashboard").status_code, 302)
        self.assertEqual(b.get("/dashboard").status_code, 302)


class SupportTests(Base):
    def test_send_and_list(self):
        c = self.signup()
        self.post(c, "/dashboard/support", {"topic": "Bug report", "message": "The Learning Path page shows an error."})
        page = c.get("/dashboard/support").data
        self.assertIn(b"The Learning Path page shows an error.", page)
        self.assertIn(b"Bug report", page)

    def test_validation_and_rate_limit(self):
        c = self.signup()
        self.post(c, "/dashboard/support", {"topic": "Bug report", "message": "hi"})
        self.post(c, "/dashboard/support", {"topic": "Hacking", "message": "long enough message"})
        self.post(c, "/dashboard/support", {"topic": "Bug report", "message": "x" * 3001})
        with m1.app.app_context():
            self.assertEqual(store.requests_last_hour(m1.get_db(), self.user()["id"]), 0)
        for i in range(7):
            self.post(c, "/dashboard/support", {"topic": "General feedback", "message": f"feedback number {i}"})
        with m1.app.app_context():
            self.assertEqual(store.requests_last_hour(m1.get_db(), self.user()["id"]), 5)

    def test_requests_are_private(self):
        a = self.signup(); b = self.signup("b@example.com")
        self.post(a, "/dashboard/support", {"topic": "Bug report", "message": "secret message of user a"})
        self.assertNotIn(b"secret message of user a", b.get("/dashboard/support").data)


if __name__ == "__main__":
    unittest.main()
